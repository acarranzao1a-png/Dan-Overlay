"""mock_tosu.py -- a stand-in for tosu, to test DanOverlay without osu! running.

Serves the parts of tosu DanOverlay reads (HTTP /json, WebSocket /ws and
/websocket/v2) and walks through a folder of .osu files, selecting the next one
every few seconds, optionally cycling HT / NM / DT.  Standard library only.

    python tools/compat/mock_tosu.py --songs path/to/folder/with/osu/files
    python tools/compat/mock_tosu.py --songs DIR --interval 6 --mods NM,DT,HT --port 24050

It is a test tool: it never talks to osu! or to the real tosu, and it binds to
127.0.0.1 only.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import socket
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_MOD_BITS = {"NM": 0, "DT": 64, "HT": 256, "NC": 512 | 64}


def _osu_meta(path: str) -> dict:
    meta = {"artist": "", "title": "", "version": "", "mapper": "", "bg": "", "cs": 4}
    section = ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("[") and line.endswith("]"):
                    section = line
                    continue
                if section == "[Metadata]" and ":" in line:
                    k, v = line.split(":", 1)
                    key = {"Artist": "artist", "Title": "title", "Version": "version",
                           "Creator": "mapper"}.get(k.strip())
                    if key:
                        meta[key] = v.strip()
                elif section == "[Difficulty]" and line.startswith("CircleSize:"):
                    try:
                        meta["cs"] = int(float(line.split(":", 1)[1]))
                    except ValueError:
                        pass
                elif section == "[Events]" and line.startswith("0,0,"):
                    parts = line.split(",")
                    if len(parts) >= 3:
                        meta["bg"] = parts[2].strip().strip('"')
                elif section == "[HitObjects]":
                    break
    except OSError:
        pass
    return meta


class State:
    def __init__(self, songs: str, files: list[str], mods: list[str], interval: float):
        self.songs = songs
        self.files = files
        self.mods = mods
        self.interval = interval
        self.index = 0
        self.mod_index = 0
        self.started = time.time()
        self.selected_at = time.time()
        self.lock = threading.Lock()
        self.setting_overrides: dict = {}
        self.command_clients: list = []   # open settings sockets (for relaying)
        # Songs folder reported to clients; set to an unreadable path to test
        # the fallback that fetches the .osu from /files/beatmap/file.
        self.reported_songs: str = ""

    def advance(self):
        with self.lock:
            self.mod_index += 1
            if self.mod_index >= len(self.mods):
                self.mod_index = 0
                self.index = (self.index + 1) % len(self.files)
            self.selected_at = time.time()

    def payload(self) -> dict:
        with self.lock:
            path = self.files[self.index]
            mod = self.mods[self.mod_index]
            selected_at = self.selected_at
        rel = os.path.relpath(path, self.songs)
        folder, fname = os.path.split(rel)
        meta = _osu_meta(path)
        with open(path, "rb") as fh:
            md5 = hashlib.md5(fh.read()).hexdigest()
        elapsed = int((time.time() - selected_at) * 1000)
        return {
            "client": "stable",
            "settings": {"folders": {"songs": self.reported_songs or self.songs}},
            "menu": {
                "state": 5,
                "mods": {"num": _MOD_BITS.get(mod, 0), "str": mod},
                "bm": {
                    "md5": md5,
                    "path": {"folder": folder, "file": fname, "bg": meta["bg"]},
                    "metadata": {"artist": meta["artist"], "title": meta["title"],
                                 "version": meta["version"], "difficulty": meta["version"],
                                 "mapper": meta["mapper"]},
                    "stats": {"fullSR": 0.0, "CS": meta["cs"]},
                    "time": {"current": elapsed, "mp3": 180000},
                },
            },
            "gameplay": {},
            "resultsScreen": {},
        }


def _ws_frame(text: str) -> bytes:
    data = text.encode("utf-8")
    head = bytearray([0x81])
    n = len(data)
    if n < 126:
        head.append(n)
    elif n < 65536:
        head.append(126)
        head += struct.pack(">H", n)
    else:
        head.append(127)
        head += struct.pack(">Q", n)
    return bytes(head) + data


def _overlay_settings(static_dir: str, folder: str) -> dict:
    """Values tosu would hand an overlay: the defaults in its settings.json."""
    try:
        with open(os.path.join(static_dir, folder, "settings.json"), encoding="utf-8") as fh:
            return {s["uniqueID"]: s.get("value") for s in json.load(fh) if "uniqueID" in s}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _make_handler(state: State, static_dir: str | None = None):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_a):
            pass

        def _static(self, path: str) -> bool:
            if not static_dir:
                return False
            from urllib.parse import unquote
            rel = unquote(path).lstrip("/")
            full = os.path.realpath(os.path.join(static_dir, rel))
            if not full.startswith(os.path.realpath(static_dir)):
                return False
            if os.path.isdir(full):
                full = os.path.join(full, "index.html")
            if not os.path.isfile(full):
                return False
            ctype = {".html": "text/html", ".js": "application/javascript", ".css": "text/css",
                     ".json": "application/json"}.get(os.path.splitext(full)[1], "application/octet-stream")
            with open(full, "rb") as fh:
                body = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return True

        def do_GET(self):
            path = urlparse(self.path).path
            if self.headers.get("Upgrade", "").lower() == "websocket":
                return self._websocket(path)
            if path not in ("/json", "/json/v2") and self._static(path):
                return
            if path == "/files/beatmap/file":
                with state.lock:
                    current = state.files[state.index]
                with open(current, "rb") as fh:
                    body = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path in ("/json", "/json/v2"):
                body = json.dumps(state.payload()).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _websocket(self, path):
            key = self.headers.get("Sec-WebSocket-Key", "")
            accept = base64.b64encode(hashlib.sha1((key + _GUID).encode()).digest()).decode()
            self.send_response(101)
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.send_header("Sec-WebSocket-Accept", accept)
            self.end_headers()
            sock: socket.socket = self.connection
            alive = threading.Event()
            alive.set()
            lock = threading.Lock()

            def reader():
                # Answer pings, notice closes; payloads from the client are ignored.
                try:
                    while alive.is_set():
                        hdr = self.rfile.read(2)
                        if len(hdr) < 2:
                            break
                        opcode, ln = hdr[0] & 0x0F, hdr[1] & 0x7F
                        if ln == 126:
                            ln = struct.unpack(">H", self.rfile.read(2))[0]
                        elif ln == 127:
                            ln = struct.unpack(">Q", self.rfile.read(8))[0]
                        mask = self.rfile.read(4) if hdr[1] & 0x80 else b"\0\0\0\0"
                        raw = self.rfile.read(ln)
                        data = bytes(b ^ mask[i % 4] for i, b in enumerate(raw))
                        if opcode == 0x8:
                            break
                        if opcode == 0x9:
                            with lock:
                                sock.sendall(bytes([0x8A, len(data)]) + data)
                except OSError:
                    pass
                alive.clear()

            if path == "/websocket/commands":
                return self._commands(sock, alive, lock)
            threading.Thread(target=reader, daemon=True).start()
            try:
                while alive.is_set():
                    if path == "/websocket/v2":
                        msg = json.dumps({"menu": {"mods": {}}})
                    else:
                        msg = json.dumps(state.payload())
                    with lock:
                        sock.sendall(_ws_frame(msg))
                    time.sleep(0.25)
            except OSError:
                pass
            alive.clear()
            self.close_connection = True

        def _commands(self, sock, alive, lock):
            """tosu's settings socket.

            getSettings:<folder>           -> {"command": "getSettings", "message": {id: value}}
            saveSettings:<folder>:<json>   -> stored, and relayed to every *other*
                                              copy as {"command": "updateSettings",
                                              "message": [{uniqueID, value}]}, like tosu
            """
            me = (sock, lock)
            with state.lock:
                state.command_clients.append(me)
            try:
                while True:
                    hdr = self.rfile.read(2)
                    if len(hdr) < 2:
                        break
                    opcode, ln = hdr[0] & 0x0F, hdr[1] & 0x7F
                    if ln == 126:
                        ln = struct.unpack(">H", self.rfile.read(2))[0]
                    elif ln == 127:
                        ln = struct.unpack(">Q", self.rfile.read(8))[0]
                    mask = self.rfile.read(4) if hdr[1] & 0x80 else b"\0\0\0\0"
                    raw = self.rfile.read(ln)
                    text = bytes(b ^ mask[i % 4] for i, b in enumerate(raw)).decode("utf-8", "replace")
                    if opcode == 0x8:
                        break
                    if opcode == 0x1 and text.startswith("getSettings:"):
                        from urllib.parse import unquote
                        folder = unquote(text.split(":", 1)[1])
                        values = _overlay_settings(static_dir or "", folder)
                        values.update(state.setting_overrides)
                        with lock:
                            sock.sendall(_ws_frame(json.dumps({"command": "getSettings",
                                                               "message": values})))
                    elif opcode == 0x1 and text.startswith("saveSettings:"):
                        _cmd, _folder, payload = text.split(":", 2)
                        try:
                            items = json.loads(payload)
                        except ValueError:
                            continue
                        for item in items if isinstance(items, list) else []:
                            if isinstance(item, dict) and "uniqueID" in item:
                                state.setting_overrides[item["uniqueID"]] = item.get("value")
                        frame = _ws_frame(json.dumps({"command": "updateSettings", "message": items}))
                        with state.lock:
                            others = [c for c in state.command_clients if c is not me]
                        for other_sock, other_lock in others:
                            try:
                                with other_lock:
                                    other_sock.sendall(frame)
                            except OSError:
                                pass
            except OSError:
                pass
            with state.lock:
                if me in state.command_clients:
                    state.command_clients.remove(me)
            self.close_connection = True

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--songs", required=True, help="folder searched recursively for .osu files")
    ap.add_argument("--interval", type=float, default=8.0, help="seconds per selection")
    ap.add_argument("--mods", default="NM", help="comma list cycled per map: NM,DT,HT,NC")
    ap.add_argument("--limit", type=int, default=0, help="only the first N maps")
    ap.add_argument("--port", type=int, default=24050)
    ap.add_argument("--static", help="folder of overlays served like tosu's static/ folder")
    ap.add_argument("--report-songs", default="",
                    help="songs folder to report instead of the real one (e.g. an unreadable "
                         "Wine path), to test the /files/beatmap/file fallback")
    ap.add_argument("--setting", action="append", default=[],
                    help="override an overlay setting: key=value (repeatable)")
    args = ap.parse_args()

    songs = os.path.abspath(args.songs)
    files = sorted(os.path.join(r, f) for r, _d, fs in os.walk(songs)
                   for f in fs if f.lower().endswith(".osu"))
    if args.limit:
        files = files[: args.limit]
    if not files:
        print("no .osu files under", songs)
        return 1
    mods = [m.strip().upper() for m in args.mods.split(",") if m.strip()] or ["NM"]
    state = State(songs, files, mods, args.interval)
    state.reported_songs = args.report_songs
    for item in args.setting:
        k, _, v = item.partition("=")
        state.setting_overrides[k.strip()] = (v.lower() == "true") if v.lower() in ("true", "false") else v

    static_dir = os.path.abspath(args.static) if args.static else None
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), _make_handler(state, static_dir))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    print("mock tosu on http://127.0.0.1:%d  (%d maps, mods %s, %.0fs each)"
          % (args.port, len(files), "/".join(mods), args.interval), flush=True)
    try:
        while True:
            p = state.payload()["menu"]
            print("  selected: %s  [%s]" % (p["bm"]["path"]["file"], p["mods"]["str"]), flush=True)
            time.sleep(args.interval)
            state.advance()
    except KeyboardInterrupt:
        pass
    httpd.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
