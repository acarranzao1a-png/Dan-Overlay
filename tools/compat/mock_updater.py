"""mock_updater.py -- local stand-in for GitHub Releases to test the auto-updater.

Serves the exact GitHub Releases endpoints DanOverlay's updater reads:
  GET /repos/<owner>/<repo>/releases/latest
  GET /repos/<owner>/<repo>/releases
  GET /download/<filename>   -> 302 redirect to /objects/<filename> (increments download_count)
  GET /objects/<filename>    -> streams the test binary (or checksums.txt)

Standard library only. Binds to 127.0.0.1 only.

Examples:
    # 1. Start the mock server (serves a valid synthetic .exe or a real built .exe):
    python tools/compat/mock_updater.py --version 4.1 --port 24099
    python tools/compat/mock_updater.py --version 4.1 --exe "dist\\DanOverlay 4.0.exe" --throttle-kbps 8192

    # 2. CLOSE the DanOverlay you have open, then run it against the mock server
    #    from another terminal (PowerShell).  From source it only shows the
    #    notice: installing needs a COPY of the built .exe, in a folder of its own.
    $env:DANOVERLAY_UPDATE_API_BASE="http://127.0.0.1:24099"
    $env:DANOVERLAY_UPDATE_CURRENT_VERSION="4.0"
    & "C:\\test\\DanOverlay 4.0.exe"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

_DEFAULT_REPO = "acarranzao1a-png/Dan-Overlay"


def _synthetic_mz_payload(version: str, size_bytes: int = 512 * 1024) -> bytes:
    """Create a synthetic payload with valid MZ header for dry-run verification."""
    header = b"MZ\x90\x00" + f"DANOVERLAY-MOCK-UPDATE-{version}\x00".encode("ascii")
    pad = max(0, int(size_bytes) - len(header))
    return header + (b"\x00" * pad)


def create_mock_server(
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    repo: str = _DEFAULT_REPO,
    version: str = "4.1",
    prerelease: bool = False,
    notes: str = "- Simulated update from mock_updater.py\n- Tests download, SHA-256 check, and atomic swap.",
    asset_name: str | None = None,
    payload_bytes: bytes | None = None,
    include_binary: bool = True,
    include_checksum: bool = True,
    corrupt_checksum: bool = False,
    throttle_kbps: float = 0.0,
) -> tuple[ThreadingHTTPServer, dict]:
    """Start a local mock GitHub Releases server on an ephemeral or fixed port."""
    name = asset_name or f"DanOverlay.{version}.exe"
    data = payload_bytes if payload_bytes is not None else _synthetic_mz_payload(version)
    sha256_hex = hashlib.sha256(data).hexdigest()
    if corrupt_checksum:
        sha256_hex = ("0" if sha256_hex[0] != "0" else "1") + sha256_hex[1:]
    checksum_bytes = f"{sha256_hex}  {name}\n".encode("utf-8")

    state = {
        "repo": repo,
        "version": version,
        "prerelease": prerelease,
        "asset_name": name,
        "sha256": sha256_hex,
        "size": len(data),
        "download_count": 0,
        "api_hits": 0,
        "lock": threading.Lock(),
    }

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            pass

        def _base(self) -> str:
            h, p = self.server.server_address[:2]
            return f"http://{h}:{p}"

        def _build_release(self) -> dict:
            base = self._base()
            assets = []
            if include_binary:
                with state["lock"]:
                    dl_count = state["download_count"]
                assets.append({
                    "name": name,
                    "size": len(data),
                    "digest": "sha256:" + sha256_hex,       # as GitHub publishes it
                    "download_count": dl_count,
                    "browser_download_url": f"{base}/download/{name}",
                })
                if include_checksum:
                    assets.append({
                        "name": "checksums.txt",
                        "size": len(checksum_bytes),
                        "download_count": 0,
                        "browser_download_url": f"{base}/objects/checksums.txt",
                    })
            return {
                "tag_name": version,
                "name": f"DanOverlay {version}",
                "body": notes,
                "draft": False,
                "prerelease": bool(prerelease),
                "published_at": "2026-12-19T20:00:00Z",
                "html_url": f"{base}/releases/tag/{version}",
                "assets": assets,
            }

        def _send_json(self, code: int, obj) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == f"/repos/{repo}/releases/latest":
                with state["lock"]:
                    state["api_hits"] += 1
                if prerelease:
                    return self._send_json(404, {"message": "Not Found"})
                return self._send_json(200, self._build_release())

            if path == f"/repos/{repo}/releases":
                with state["lock"]:
                    state["api_hits"] += 1
                return self._send_json(200, [self._build_release()])

            if path == f"/download/{name}" and include_binary:
                with state["lock"]:
                    state["download_count"] += 1
                    cnt = state["download_count"]
                print(f"[mock_updater] GET /download/{name} -> 302 redirect (download_count={cnt})", flush=True)
                self.send_response(302)
                self.send_header("Location", f"{self._base()}/objects/{name}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            if path == f"/objects/{name}" and include_binary:
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                chunk_size = 64 * 1024
                delay = (chunk_size / (throttle_kbps * 1024.0)) if throttle_kbps > 0 else 0.0
                for off in range(0, len(data), chunk_size):
                    self.wfile.write(data[off:off + chunk_size])
                    self.wfile.flush()
                    if delay > 0:
                        time.sleep(delay)
                return

            if path == "/objects/checksums.txt" and include_checksum:
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(checksum_bytes)))
                self.end_headers()
                self.wfile.write(checksum_bytes)
                return

            self.send_response(404)
            self.send_header("Content-Length", "9")
            self.end_headers()
            self.wfile.write(b"not found")

    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    return httpd, state


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Local mock GitHub Releases server for testing DanOverlay auto-updater.")
    ap.add_argument("--port", type=int, default=24099, help="Port to bind on 127.0.0.1 (default 24099)")
    ap.add_argument("--version", default="4.1", help="Simulated release tag (default 4.1)")
    ap.add_argument("--prerelease", action="store_true", help="Mark the simulated release as a prerelease")
    ap.add_argument("--exe", default="", help="Path to a real .exe to serve instead of a synthetic test payload")
    ap.add_argument("--size-mb", type=float, default=2.0, help="Synthetic payload size in MB if --exe is not given")
    ap.add_argument("--throttle-kbps", type=float, default=2048.0, help="Download speed limit in KB/s (0 = unlimited)")
    ap.add_argument("--no-binary", action="store_true", help="Serve a docs-only release with no binary asset")
    args = ap.parse_args(argv)

    payload = None
    asset_name = None
    if args.exe:
        p = Path(args.exe)
        if not p.is_file():
            print(f"[ERROR] File not found: {p}", file=sys.stderr)
            return 2
        payload = p.read_bytes()
        asset_name = p.name.replace(" ", ".")
    else:
        payload = _synthetic_mz_payload(args.version, int(max(0.05, args.size_mb) * 1024 * 1024))

    httpd, state = create_mock_server(
        port=args.port,
        version=args.version,
        prerelease=args.prerelease,
        asset_name=asset_name,
        payload_bytes=payload,
        include_binary=not args.no_binary,
        throttle_kbps=args.throttle_kbps,
    )
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    print(f"Mock GitHub Releases server listening at {url}", flush=True)
    print(f"  Release : v{state['version']} ({'prerelease' if args.prerelease else 'stable'})", flush=True)
    print(f"  Asset   : {state['asset_name']} ({state['size']:,} bytes, sha256={state['sha256'][:12]}...)", flush=True)
    print("\nRun DanOverlay against this server in PowerShell:", flush=True)
    print(f'  $env:DANOVERLAY_UPDATE_API_BASE="{url}"', flush=True)
    print('  $env:DANOVERLAY_UPDATE_CURRENT_VERSION="4.0"', flush=True)
    print("  (close the DanOverlay you have open first; installing needs a copy of the built .exe)", flush=True)
    print("  python src/01_overlay_ui/main.py\n", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
