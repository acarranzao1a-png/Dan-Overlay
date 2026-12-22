# web_server.py — serves the overlay skins to any browser (OBS, tosu, a tab).
#
# The skins are the same files the window loads.  Python pushes the same
# payloads the window receives, over Server-Sent Events, and the page calls the
# same functions it calls through pywebview, over plain HTTP.  A small script
# (web_compat/shim.js), injected into every HTML page served from here, makes
# the page believe it is inside pywebview, so overlay.js and the skins
# run unchanged.
#
# Only the standard library is used: no new dependency, same code on Windows
# and Linux.  The server listens on 127.0.0.1 unless told otherwise.

from __future__ import annotations

import json
import logging
import mimetypes
import os
import queue
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

logger = logging.getLogger(__name__)

DEFAULT_PORT = 24051
_PING_SECONDS = 15.0
_CLIENT_QUEUE_MAX = 512
_MAX_BODY = 32 * 1024 * 1024  # chart PNGs arrive as base64

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/x-icon", ".ico")
mimetypes.add_type("image/webp", ".webp")


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)))
    return Path(__file__).resolve().parent


WEB_DIR = _base_dir() / "web"
COMPAT_DIR = _base_dir() / "web_compat"

# skin id -> page path (relative to WEB_DIR), mirroring overlay_host.
# Found on disk, so a new skin folder needs no change here.
def _find_skin_pages() -> dict:
    pages = {"1": "index.html"}
    found = []
    for page in WEB_DIR.glob("ui-*/index.html"):
        number = page.parent.name[3:]
        if number.isdigit():
            found.append(int(number))
    pages.update({str(n): "ui-%d/index.html" % n for n in sorted(found)})
    return pages


SKIN_PAGES = _find_skin_pages()
_SKIN_PAGE_SET = frozenset(SKIN_PAGES.values())


class ClientHub:
    """Fan-out of payloads to every connected browser page."""

    def __init__(self):
        self._lock = threading.Lock()
        self._clients: list[queue.Queue] = []
        self._places: dict[int, str] = {}       # which menu's page each one is

    def connect(self, place: str = "") -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=_CLIENT_QUEUE_MAX)
        with self._lock:
            self._clients.append(q)
            self._places[id(q)] = place
        return q

    def disconnect(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)
                self._places.pop(id(q), None)

    def count(self) -> int:
        with self._lock:
            return len(self._clients)

    def places(self) -> dict:
        """How many pages of OBS, of tosu and elsewhere are open now, for the
        control panel (without its own previews)."""
        with self._lock:
            seen = list(self._places.values())
        out = {"obs": seen.count("obs"), "tosu": seen.count("tosu")}
        out["other"] = len(seen) - sum(out.values()) - seen.count("preview")
        return out

    def broadcast(self, payload: dict) -> None:
        with self._lock:
            clients = list(self._clients)
        if not clients:
            return
        data = json.dumps(payload, ensure_ascii=False)
        for q in clients:
            try:
                q.put_nowait(data)
            except queue.Full:
                # A stalled page (hidden OBS source) must neither hold memory
                # nor lose a map change at random: throw its backlog away and
                # have it re-sent the current state when it reads again.
                _reset_to_resync(q)

    def resync_all(self, lead: dict | None = None) -> None:
        """Every page gets `lead` (if any) and then the current state again
        (OBS / tosu turned back on).  What was waiting in the queues is dropped."""
        data = json.dumps(lead, ensure_ascii=False) if lead is not None else None
        with self._lock:
            clients = list(self._clients)
        for q in clients:
            _drain(q)
            try:
                if data is not None:
                    q.put_nowait(data)
                q.put_nowait(RESYNC)
            except queue.Full:
                pass

    def close_all(self) -> None:
        """Wake every stream so its thread ends now, not at the next ping."""
        with self._lock:
            clients = list(self._clients)
        for q in clients:
            _drain(q)
            try:
                q.put_nowait(STOP)
            except queue.Full:
                pass


# Markers travelling in a client's queue next to JSON strings.
RESYNC = object()
STOP = object()


def _drain(q: queue.Queue) -> None:
    try:
        while True:
            q.get_nowait()
    except queue.Empty:
        pass


def _reset_to_resync(q: queue.Queue) -> None:
    _drain(q)
    try:
        q.put_nowait(RESYNC)
    except queue.Full:
        pass


class _QuietHTTPServer(ThreadingHTTPServer):
    """A page closing mid-stream (OBS hiding a source, a tab closed) is normal:
    do not print a traceback for it."""
    # Python's own limit is 5: two pages loading together (OBS and the game's)
    # had connections refused, and a page without one of its scripts is broken
    request_queue_size = 128

    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError,
                            TimeoutError)):
            return
        logger.debug("web server error from %s", client_address, exc_info=True)


class OverlayWebServer:
    """HTTP + SSE server.  `api` maps call names to Python callables."""

    def __init__(self, hub: ClientHub, api: dict, snapshot, host: str = "127.0.0.1",
                 port: int = DEFAULT_PORT, current_skin=None, obs_options=None, build: str = ""):
        self.hub = hub
        self.api = api
        self.snapshot = snapshot          # () -> list[payload]
        self.current_skin = current_skin or (lambda: "1")
        self.obs_options = obs_options or (lambda profile="obs": {})   # the OBS / tosu menus
        self.build = build                # pages reload when it changes (an update)
        self.pages_on = True              # False: OBS / tosu pages are blank ("The window")
        self.host = host
        self.port = port
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.stopping = threading.Event()

    # The handler reaches the server through this attribute.
    def start(self) -> bool:
        handler = _make_handler(self)
        try:
            self._httpd = _QuietHTTPServer((self.host, self.port), handler)
        except OSError as exc:
            logger.warning("web server: cannot listen on %s:%s (%s)", self.host, self.port, exc)
            return False
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True,
                                        name="overlay-web-server")
        self._thread.start()
        logger.info("web server: http://%s:%s/", self.host, self.port)
        return True

    def stop(self) -> None:
        self.stopping.set()
        self.hub.close_all()
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:  # noqa: BLE001
                pass

    @property
    def url(self) -> str:
        host = "127.0.0.1" if self.host in ("0.0.0.0", "") else self.host
        return "http://%s:%s/" % (host, self.port)


def _inject_shim(html: str) -> str:
    tag = '<script src="/__compat/shim.js"></script>'
    low = html.lower()
    i = low.find("<head")
    if i != -1:
        j = low.find(">", i)
        if j != -1:
            return html[: j + 1] + tag + html[j + 1:]
    return tag + html


def _make_handler(server: OverlayWebServer):

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "DanOverlay"

        def log_message(self, fmt, *args):  # quiet: no console spam
            logger.debug("web %s - %s", self.address_string(), fmt % args)

        def parse_request(self):
            # A page may keep its connection open; after "OBS / tosu off" it must
            # not go on answering as if it were on.
            if not super().parse_request():
                return False
            if server.stopping.is_set():
                self.close_connection = True
                return False
            return True

        # ── helpers ────────────────────────────────────────────────────
        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _same_origin(self) -> bool:
            """Reject state-changing calls coming from other web sites."""
            origin = self.headers.get("Origin")
            if not origin or origin == "null":
                return True
            try:
                o = urlparse(origin)
            except ValueError:
                return False
            if o.hostname in ("127.0.0.1", "localhost", "::1"):
                return True
            # Same page, reached by IP (e.g. --host 0.0.0.0 from another PC).
            # A domain name is refused: that is what a DNS-rebinding page uses.
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            try:
                import ipaddress
                ipaddress.ip_address(host)
            except ValueError:
                return False
            return o.hostname == host

        def _serve_file(self, root: Path, rel: str, inject: bool = False):
            try:
                path = (root / rel).resolve()
                path.relative_to(root.resolve())
            except (ValueError, OSError):
                return self._send(403, b"forbidden", "text/plain")
            if path.is_dir():
                path = path / "index.html"
            if not path.is_file():
                return self._send(404, b"not found", "text/plain")
            ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            data = path.read_bytes()
            if ctype == "text/html" and inject:
                data = _inject_shim(data.decode("utf-8", errors="replace")).encode("utf-8")
                ctype = "text/html; charset=utf-8"
            elif ctype.startswith("text/") or ctype == "application/javascript":
                ctype += "; charset=utf-8"
            self._send(200, data, ctype)

        # ── routes ─────────────────────────────────────────────────────
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            url = urlparse(self.path)
            path = unquote(url.path)
            qs = parse_qs(url.query)

            if path == "/obs":
                return self._obs(qs)
            if path == "/tosu":
                return self._obs(qs, "tosu")
            if path == "/":
                pinned = (qs.get("skin") or [None])[0]
                skin = pinned or str(server.current_skin() or "1")
                page = SKIN_PAGES.get(str(skin), "index.html")
                params = {k: v[0] for k, v in qs.items() if k not in ("skin", "follow")}
                if not pinned:
                    # Opened at "/": keep following the skin chosen in the app.
                    params["follow"] = "1"
                from urllib.parse import urlencode
                rest = urlencode(params)
                loc = "/" + page + ("?" + rest if rest else "")
                return self._send(302, b"", "text/plain", {"Location": loc})
            if path == "/events":
                return self._events((qs.get("from") or [""])[0])
            if path == "/api/status":
                return self._json(200, {"ok": True, "build": server.build, "clients": server.hub.count(),
                                        "pages": server.hub.places(),
                                        "skins": SKIN_PAGES, "skin": server.current_skin()})
            if path == "/favicon.ico":
                return self._serve_file(WEB_DIR, "logo.ico")
            if path.startswith("/__compat/"):
                return self._serve_file(COMPAT_DIR, path[len("/__compat/"):])
            # A skin page is first served as the "window" it lives in (stage),
            # which then loads the real page with ?frame=1.
            rel = path.lstrip("/")
            if rel.endswith("/"):
                rel += "index.html"
            if rel in _SKIN_PAGE_SET and (qs.get("frame") or [""])[0] != "1":
                return self._serve_file(COMPAT_DIR, "stage.html")
            return self._serve_file(WEB_DIR, path.lstrip("/"), inject=True)

        def do_POST(self):
            url = urlparse(self.path)
            if not url.path.startswith("/api/call/"):
                return self._send(404, b"not found", "text/plain")
            if not self._same_origin():
                return self._json(403, {"error": "origin not allowed"})
            name = url.path[len("/api/call/"):]
            fn = server.api.get(name)
            if fn is None:
                return self._json(404, {"error": "unknown call %s" % name})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length > _MAX_BODY:
                return self._json(413, {"error": "too large"})
            raw = self.rfile.read(length) if length else b"[]"
            try:
                args = json.loads(raw.decode("utf-8") or "[]")
                if not isinstance(args, list):
                    args = [args]
            except ValueError:
                return self._json(400, {"error": "bad json"})
            try:
                result = fn(*args)
            except Exception as exc:  # noqa: BLE001
                logger.warning("api %s failed: %s", name, exc)
                return self._json(500, {"error": str(exc)})
            return self._json(200, {"result": result})

        def _obs(self, qs=None, profile="obs"):
            """The OBS source (/obs) or the tosu overlay (/tosu): one fixed
            address that shows what its menu on the setup page (or the OBS dock)
            says.  The page comes back here by itself when the menu changes
            (shim.js, "obs_updated")."""
            from urllib.parse import urlencode
            opt = server.obs_options(profile) or {}
            # tosu=1: the stage keeps tosu's Interact sizes; menu=tosu: follow /tosu
            params = {"obs": "1"} if profile == "obs" else {"tosu": "1", "menu": "tosu"}
            if ((qs or {}).get("preview") or [""])[0] == "1":
                params["preview"] = "1"          # the setup page's preview: no spectrum
            background = {"transparent": "1", "text": "text"}.get(opt.get("background"))
            if background:
                params["transparent"] = background
            if opt.get("scale") in ("locked", "fill"):
                params["scale"] = opt["scale"]
            if opt.get("layout") in ("expanded", "simplified", "compact"):
                params["layout"] = opt["layout"]
            # always given, so the window's own choice never decides for OBS / tosu
            params["show"] = opt.get("show") if opt.get("show") in ("select", "play") else "always"
            if "preview" in params:              # a preview that hides itself explains nothing
                params["show"] = "always"
            skin = str(opt.get("skin") or "")
            if skin not in SKIN_PAGES:            # "same as DanOverlay"
                skin = str(server.current_skin() or "1")
                params["follow"] = "1"
            page = SKIN_PAGES.get(skin, "index.html")
            return self._send(302, b"", "text/plain", {"Location": "/%s?%s" % (page, urlencode(params))})

        def _events(self, place=""):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            # When this stream ends, so does its connection: that is how the page
            # knows, and starts asking for a new one.
            self.close_connection = True
            q = server.hub.connect(place)

            def state_chunks():
                return "".join("data: %s\n\n" % json.dumps(p, ensure_ascii=False)
                               for p in (server.snapshot() or []))

            try:
                # Each page gets its own init + the last known state, so the
                # other pages do not replay their transitions.
                if server.pages_on:
                    first = "data: %s\n\n" % json.dumps({"type": "bridge-init", "build": server.build}) + state_chunks()
                else:
                    first = "data: %s\n\n" % json.dumps({"type": "server_off"})
                self.wfile.write(first.encode("utf-8"))
                self.wfile.flush()
                while not server.stopping.is_set():
                    try:
                        item = q.get(timeout=_PING_SECONDS)
                    except queue.Empty:
                        item = None
                    if item is STOP:
                        break
                    if item is None:
                        chunk = ": ping %d\n\n" % int(time.time())
                    elif item is RESYNC:
                        chunk = state_chunks()
                    else:
                        chunk = "data: %s\n\n" % item
                    self.wfile.write(chunk.encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                server.hub.disconnect(q)

    return Handler
