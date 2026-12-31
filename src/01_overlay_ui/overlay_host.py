# overlay_host.py — Main overlay host window launcher.
#
# Execution path:
#   live source (tosu_source) -> analysis_coordinator -> bridge -> overlay.js
#   audio_service -> bridge -> overlay.js
#
# Decoupled design: the frontend is source-agnostic (WebSocket, local stream, or server).
# Changing the event source only requires modifying the event producer rather than the UI.
# Replaces old legacy coupling between _BridgeRuntime and ui.py.

import logging
import json
import os
import sys
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)

# Resolve base directory for HTML assets.
if getattr(sys, "frozen", False):
    _BASE_DIR = Path(sys._MEIPASS)
else:
    _BASE_DIR = Path(__file__).resolve().parent

_WEB_DIR = _BASE_DIR / "web"

# Ensure src directories are importable
_SRC = str(Path(__file__).resolve().parent.parent)
for _sub in ("", "02_runtime_bridge", "07_model", "01_overlay_ui", os.path.join("03_engine_reference", "sr_core")):
    _p = os.path.join(_SRC, _sub) if _sub else _SRC
    if _p not in sys.path:
        sys.path.insert(0, _p)


# ── Startup validation ──────────────────────────────────────────────────

def _get_settings_path() -> Path:
    """Returns %APPDATA%\\DanOverlay\\settings.json on Windows,
    ~/.danoverlay/settings.json elsewhere."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        base = Path.home() / ".config"
    settings_dir = base / "DanOverlay"
    settings_dir.mkdir(parents=True, exist_ok=True)
    return settings_dir / "settings.json"

_REQUIRED_CONFIG = [
    "config/role_scales.json",
    "config/skin_dimensions.json",
]


def _resolve(rel):
    """Resolve a path relative to the install root (frozen or dev)."""
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).resolve().parents[2]  # repo root
    return base / rel


def _validate_startup():
    """Check required files exist.  Returns list of missing path strings."""
    missing = []
    for rel in _REQUIRED_CONFIG:
        p = _resolve(rel)
        if not p.exists():
            missing.append(rel)
    return missing


# ── Skin dimensions ─────────────────────────────────────────────────────
#
# One table for both window styles.  `window_outer` is the size that includes
# the OS border and title bar, which is what the window needs in framed mode;
# `frameless` is the same content area with no chrome.  Keeping both in one
# place stops the numbers from drifting between the JS and the host.

def _load_skin_dimensions():
    try:
        with open(_resolve("config/skin_dimensions.json"),
                  encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        logger.warning("skin dimensions unavailable: %s", exc)
        return {"skins": {}}
    return data


_SKIN_DIMENSIONS = _load_skin_dimensions()


def get_skin_dimensions():
    """Return the per-skin size table so the UI can size the window correctly.

    Each entry is `{skin: {"layouts": {layout: {"viewport": {...}, "window_outer": {...}}}}}`.
    """
    return _SKIN_DIMENSIONS


def get_skin_canonical_window_size(skin_id: str, layout: str = "") -> tuple[int, int]:
    """Get the canonical (outer_w, outer_h) for a skin to size the Win32 window (collapsed by default)."""
    skin_str = str(skin_id)
    skin_meta = _SKIN_DIMENSIONS.get("skins", {}).get(skin_str)
    if not skin_meta:
        return 700, 320
    layouts = skin_meta.get("layouts", {})
    target_layout = layout
    if not target_layout or target_layout not in layouts:
        if "collapsed" in layouts:
            target_layout = "collapsed"
        elif "compact" in layouts and skin_str == "9":
            target_layout = "compact"
        elif "complete" in layouts:
            target_layout = "complete"
        elif "default" in layouts:
            target_layout = "default"
        else:
            target_layout = next(iter(layouts.keys()))

    spec = layouts.get(target_layout, {})
    outer = spec.get("window_outer", {})
    w = outer.get("w", 700)
    h = outer.get("h", 320)
    return int(w), int(h)


# ── Window modes ────────────────────────────────────────────────────────

# Opened on first launch; user picks resize behavior in the UI.
import platform_compat as _platform_compat
_APP_VERSION = _platform_compat.APP_VERSION
_APP_TITLE = f"DanOverlay {_APP_VERSION} — by 8DOUL (discord: agent_ale)"
_DEFAULT_MODE = {
    "label":    f"DanOverlay {_APP_VERSION}",
    "width":    700, "height": 320, "min_size": (250, 100),
}

# Aspect ratio (width / height) locked when the user picks the "Locked" mode.
_ASPECT_RATIO = _DEFAULT_MODE["width"] / _DEFAULT_MODE["height"]  # 700/320 â‰ˆ 2.1875

# Module-level list: keeps WndProc callbacks alive to prevent GC
_aspect_wndproc_ref: list = []
# Module-level dict: maps HWND -> original WndProc address for uninstall
_aspect_orig_proc: dict[int, int] = {}
# Module-level dict: maps HWND -> active aspect ratio float
_aspect_ratios: dict[int, float] = {}


def _install_aspect_ratio_lock(hwnd: int, ratio: float) -> None:
    """Subclass the Win32 window procedure to enforce a fixed width/height ratio
    during user-driven resize.  Intercepts WM_SIZING and adjusts the proposed
    RECT so that width/height == ratio at all times.

    Only relevant on Windows.  Safe to call from a non-UI thread after the
    window has been fully created.
    """
    _aspect_ratios[hwnd] = ratio
    if hwnd in _aspect_orig_proc:
        logger.info("Updated aspect-ratio lock on HWND %s (ratio=%.4f)", hwnd, ratio)
        return

    import ctypes
    import ctypes.wintypes as W

    WM_SIZING        = 0x0214
    GWLP_WNDPROC     = -4
    WMSZ_LEFT        = 1
    WMSZ_RIGHT       = 2
    WMSZ_TOP         = 3
    WMSZ_TOPLEFT     = 4
    WMSZ_TOPRIGHT    = 5
    WMSZ_BOTTOM      = 6
    WMSZ_BOTTOMLEFT  = 7
    WMSZ_BOTTOMRIGHT = 8

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left",   ctypes.c_long),
            ("top",    ctypes.c_long),
            ("right",  ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    LRESULT = ctypes.c_longlong
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

    user32 = ctypes.windll.user32
    user32.SetWindowLongPtrW.restype  = ctypes.c_longlong
    user32.SetWindowLongPtrW.argtypes = [W.HWND, ctypes.c_int, ctypes.c_longlong]
    user32.CallWindowProcW.restype    = ctypes.c_longlong
    user32.CallWindowProcW.argtypes   = [
        ctypes.c_longlong, W.HWND, W.UINT, W.WPARAM, W.LPARAM
    ]

    orig_proc: list[int] = [0]

    def _wndproc(hwnd_val, msg, wparam, lparam) -> int:
        if msg == WM_SIZING:
            active_ratio = _aspect_ratios.get(hwnd_val, ratio)
            rect_ptr = ctypes.cast(lparam, ctypes.POINTER(RECT))
            r = rect_ptr.contents
            w = r.right  - r.left
            h = r.bottom - r.top

            if wparam in (WMSZ_LEFT, WMSZ_RIGHT):
                # Horizontal drag — width is primary, adjust height downward
                r.bottom = r.top + max(1, round(w / active_ratio))
            elif wparam in (WMSZ_TOP, WMSZ_BOTTOM):
                # Vertical drag — height is primary, adjust width rightward
                r.right = r.left + max(1, round(h * active_ratio))
            elif wparam in (WMSZ_TOPLEFT, WMSZ_TOPRIGHT):
                # Corner drag from top — width is primary, adjust top edge
                r.top = r.bottom - max(1, round(w / active_ratio))
            else:  # BOTTOMLEFT, BOTTOMRIGHT
                # Corner drag from bottom — width is primary, adjust bottom edge
                r.bottom = r.top + max(1, round(w / active_ratio))

            return 1  # TRUE — message handled

        return user32.CallWindowProcW(orig_proc[0], hwnd_val, msg, wparam, lparam)

    proc = WNDPROC(_wndproc)
    _aspect_wndproc_ref.append(proc)  # prevent GC
    proc_addr = ctypes.cast(proc, ctypes.c_void_p).value
    orig_proc[0] = user32.SetWindowLongPtrW(W.HWND(hwnd), GWLP_WNDPROC, proc_addr)
    _aspect_orig_proc[hwnd] = orig_proc[0]  # save for uninstall
    logger.info("Aspect-ratio lock installed on HWND %s (ratio=%.4f)", hwnd, ratio)


def _show_error_dialog(title, message):
    """Show a native error dialog without requiring a console window."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)  # MB_ICONERROR
    # On other platforms we have no console either — log is already on disk.


# ── Overlay launcher ────────────────────────────────────────────────────

def _find_webview2_runtime() -> str | None:
    """Scan common WebView2 install locations and return the versioned path.

    Some users have Edge/WebView2 installed under Program Files (x86) or in a
    per-user location. pywebview respects WEBVIEW2_RUNTIME_PATH if we set it
    before the window is created. We only set it when it isn't already provided
    by the environment (so a manual override still works).
    """
    if sys.platform != "win32":
        return None

    import glob

    search_roots = [
        r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application",
        r"C:\Program Files\Microsoft\EdgeWebView\Application",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\EdgeWebView\Application"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\Edge\Application"),
    ]

    candidates: list[tuple[tuple[int, ...], str]] = []
    for root in search_roots:
        for entry in glob.glob(os.path.join(root, "*")):
            if not os.path.isdir(entry):
                continue
            # Versioned dirs look like "146.0.3856.109"
            parts = os.path.basename(entry).split(".")
            if len(parts) == 4 and all(p.isdigit() for p in parts):
                candidates.append((tuple(int(p) for p in parts), entry))

    if not candidates:
        return None

    # Return the highest version found
    candidates.sort(reverse=True)
    return candidates[0][1]


def _is_webview2_installed() -> bool:
    """Check whether WebView2 Runtime is registered in the Windows registry.

    This is the authoritative check used before creating the window.  The
    filesystem scan in _find_webview2_runtime() can miss per-machine installs
    that live in non-standard locations but are properly registered.
    """
    if sys.platform != "win32":
        return True  # non-Windows: assume OK, pywebview uses a different backend

    import winreg

    # WebView2 Runtime GUID — same for all versions
    _WV2_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    _REG_PATHS = [
        # Per-machine install (most common)
        rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{_WV2_GUID}",
        rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{_WV2_GUID}",
        # Per-user install
        rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{_WV2_GUID}",
    ]
    _HIVES = [
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_READ | winreg.KEY_WOW64_32KEY),
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_READ | winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_CURRENT_USER,  winreg.KEY_READ),
    ]

    for hive, flags in _HIVES:
        for path in _REG_PATHS:
            try:
                key = winreg.OpenKey(hive, path, 0, flags)
                winreg.CloseKey(key)
                return True
            except OSError:
                continue

    # Also accept if Edge itself is installed — it bundles WebView2
    _EDGE_PATHS = [
        rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{{56EB18F8-B008-4CBD-B6D2-8C97FE7E9062}}",  # Edge stable
    ]
    for hive, flags in _HIVES:
        for path in _EDGE_PATHS:
            try:
                key = winreg.OpenKey(hive, path, 0, flags)
                winreg.CloseKey(key)
                return True
            except OSError:
                continue

    return False


def window_problem() -> str:
    """Why the window cannot be opened on this computer, or an empty text."""
    missing = _validate_startup()
    if missing:
        return ("Missing required files:\n\n" + "\n".join("  - %s" % m for m in missing) +
                "\n\nPlease make sure you downloaded the full distribution.")
    # A blank white window is almost always caused by WebView2 not being
    # installed.  Check the registry before even trying to create the window so
    # we can show an actionable message instead of a silent blank screen.
    if not _is_webview2_installed():
        return ("The overlay requires Microsoft WebView2 Runtime to run.\n\n"
                "If you see a blank window or the overlay doesn't open, "
                "install WebView2 Runtime from:\n\n"
                "  https://go.microsoft.com/fwlink/p/?LinkId=2124703\n\n"
                "(It's free and takes under a minute. "
                "Most PCs already have it if Microsoft Edge is installed.)")
    try:
        import webview  # noqa: F401
    except ImportError:
        return "pywebview is not installed, so there is no window."
    return ""


def launch(server_host="127.0.0.1", server_port=24051, open_panel=False, server=True, control=True):
    """Start DanOverlay with its window.

    server: also start the local web server that serves the same skins to OBS /
    tosu / a browser.  Both can be switched later, while running.
    """
    problem = window_problem()
    if problem:
        _show_error_dialog("DanOverlay — Startup Error", problem)
        return
    from live_session import LiveSession
    LiveSession(server_host, server_port).run(window=True, server=server, control=control,
                                              open_panel=open_panel)


def _prepare_webview(way: str):
    """WebView2 settings, read from the environment when a window is created."""
    # Auto-detect WebView2 runtime when the user hasn't set the path manually.
    # Fixes black-screen issues on machines where Edge/WebView2 lives in a
    # non-default location (e.g. Program Files (x86) instead of Program Files).
    if not os.environ.get("WEBVIEW2_RUNTIME_PATH"):
        detected = _find_webview2_runtime()
        if detected:
            os.environ["WEBVIEW2_RUNTIME_PATH"] = detected
            logger.info("WebView2 runtime auto-detected: %s", detected)

    # Its profile (per user, never next to the executable, which would block updates)
    # and how it is drawn: on the processor, for OBS and for problematic drivers
    import window_doctor
    window_doctor.prepare(way)


def _build_overlay_url() -> str:
    """Read 'skin' from settings.json and return the corresponding HTML URL.
    skin "2"  â†’ ui-2/index.html (classic horizontal design)
    skin "3"  â†’ ui-3/index.html (density graph design)
    skin "4"  â†’ ui-4/index.html (ring monolith design)
    skin "5"  â†’ ui-5/index.html (broadcast bar design)
    skin "6"  â†’ ui-6/index.html (big type design)
    anything else â†’ index.html (default design)
    """
    skin = _platform_compat.DEFAULT_SKIN
    try:
        path = _get_settings_path()
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            skin = str(data.get("skin") or _platform_compat.DEFAULT_SKIN)
    except Exception:
        pass

    if skin == "2":
        html_file = _WEB_DIR / "ui-2" / "index.html"
    elif skin == "3":
        html_file = _WEB_DIR / "ui-3" / "index.html"
    elif skin == "4":
        html_file = _WEB_DIR / "ui-4" / "index.html"
    elif skin == "5":
        html_file = _WEB_DIR / "ui-5" / "index.html"
    elif skin == "6":
        html_file = _WEB_DIR / "ui-6" / "index.html"
    elif skin == "7":
        html_file = _WEB_DIR / "ui-7" / "index.html"
    elif skin == "8":
        html_file = _WEB_DIR / "ui-8" / "index.html"
    elif skin == "9":
        html_file = _WEB_DIR / "ui-9" / "index.html"
    elif skin == "10":
        html_file = _WEB_DIR / "ui-10" / "index.html"
    elif skin == "11":
        html_file = _WEB_DIR / "ui-11" / "index.html"
    elif skin == "12":
        html_file = _WEB_DIR / "ui-12" / "index.html"
    elif skin == "13":
        html_file = _WEB_DIR / "ui-13" / "index.html"
    elif skin == "14":
        html_file = _WEB_DIR / "ui-14" / "index.html"
    elif skin == "15":
        html_file = _WEB_DIR / "ui-15" / "index.html"
    elif skin == "16":
        html_file = _WEB_DIR / "ui-16" / "index.html"
    else:
        html_file = _WEB_DIR / "index.html"

    return "file:///" + str(html_file).replace("\\", "/")


def _place_again(spot) -> dict:
    """Where the window was when it was hidden, as create_window() arguments;
    nothing if that place is not on a screen any more (or it was minimized)."""
    if not spot or sys.platform != "win32":
        return {}
    try:
        import ctypes
        import ctypes.wintypes as W
        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.argtypes = [W.POINT, W.DWORD]
        user32.MonitorFromPoint.restype = ctypes.c_void_p
        x, y = int(spot[0]), int(spot[1])
        if not user32.MonitorFromPoint(W.POINT(x + 60, y + 15), 0):
            return {}
        scale = ctypes.windll.shcore.GetScaleFactorForDevice(0) / 100 or 1
        return {"x": round(x / scale), "y": round(y / scale)}
    except Exception:  # noqa: BLE001
        return {}


def open_window(session):
    """Open the window of a running session (live_session.py) and return when it
    is gone.  Main thread only; it can be called again to open another one."""
    import webview
    from events import NOTIFICATION
    import platform_compat

    import window_doctor
    way = session.runtime.pop("window_way", None) or window_doctor.current_way()
    _prepare_webview(way)
    window_doctor.listen()
    cfg = _DEFAULT_MODE
    overlay_url = _build_overlay_url()
    late = session.is_late_window
    bridge = session.bridge
    event_bus = session.event_bus
    runtime = session.runtime
    chart_state, state_lock = session.chart_state, session.state_lock

    # Read settings from settings.json to start the window with exact skin/custom dimensions.
    # This prevents size flashes or timing bugs on first load before JS is ready.
    _start_w = cfg["width"]
    _start_h = cfg["height"]
    try:   # a new install opens with the main skin, at its size
        _start_w, _start_h = get_skin_canonical_window_size(_platform_compat.DEFAULT_SKIN)
    except Exception:  # noqa: BLE001
        pass
    try:
        _settings_path = _get_settings_path()
        if _settings_path.exists():
            _saved = json.loads(_settings_path.read_text(encoding="utf-8"))
            _skin = str(_saved.get("skin") or _platform_compat.DEFAULT_SKIN)
            runtime["current_skin"] = _skin
            # Always initialize the window with the canonical dimensions of the active skin (collapsed by default)
            _start_w, _start_h = get_skin_canonical_window_size(_skin)
    except Exception as exc:
        logger.warning("Failed to load initial window size from settings: %s", exc)
    except Exception as exc:
        logger.warning("Failed to load initial window size from settings: %s", exc)

    pinned = bool(runtime.pop("window_pinned", False))      # opened again: as it was (Tab)
    window = webview.create_window(
        title=_APP_TITLE,
        url=overlay_url,
        width=_start_w,
        height=_start_h,
        min_size=cfg["min_size"],
        resizable=True,
        on_top=pinned,  # manual overlay pin toggle via Tab
        background_color="#000000",
        text_select=False,
        **_place_again(runtime.get("window_at")),
    )
    # First the bridge stops sending to a window that is being destroyed; the rest
    # runs on another thread so the Win32 message loop never stalls.
    window.events.closing += session.window_closing

    def on_start(_window):
        # Single bridge channel to execute JS calls sequentially on the webview thread.
        session.window_opened(_window)
        session.runtime["window_way_now"] = way
        window_doctor.visit(session, _window, way)      # it is never left black

        def on_generate_chart():
            from chart_export import generate_chart_from_state
            import json as _json
            import threading as _thr

            print("[CHART-PY] on_generate_chart called")
            result = generate_chart_from_state(chart_state, state_lock=state_lock)
            status = result.get("status")
            message = result.get("message", "")
            chart_payload = result.get("payload")

            if status != "ok" or chart_payload is None:
                print(f"[CHART-PY] failed: status={status}, message={message}")
                if status == "busy":
                    event_bus.emit(NOTIFICATION, {"message": message or "Already generating"})
                elif status == "error":
                    event_bus.emit(NOTIFICATION, {"message": f"Error: {message}" if message else "Could not generate image"})
                return {"status": status, "message": message}

            # Push the payload to JS via evaluate_js from a background thread.
            # We CANNOT return the payload through pywebview's return value
            # because nps_data can be huge (thousands of entries) and
            # pywebview silently fails on large return values.
            # We also CANNOT call evaluate_js from inside this callback
            # because it would deadlock the pywebview UI thread.
            # Solution: spawn a thread, let this callback return first,
            # then push the data.
            def _push():
                import time
                from pathlib import Path
                time.sleep(0.1)  # let the JS callback return first
                try:
                    js_payload = _json.dumps(chart_payload, ensure_ascii=False)
                    
                    # 1. Read the autonomous chart renderer script
                    renderer_path = Path(__file__).parent / "web" / "graph" / "chart_renderer.js"
                    renderer_code = renderer_path.read_text(encoding="utf-8")
                    
                    # 2. Inject the function definition into the WebView
                    _window.evaluate_js(renderer_code)
                    
                    # 3. Store payload to avoid inline JSON size limits
                    _window.evaluate_js(f"window.__chartPayload = {js_payload};")
                    
                    # 4. Execute the render process
                    _window.evaluate_js("renderExportChart(window.__chartPayload)")
                    print("[CHART-PY] Autonomous renderExportChart executed successfully")
                except Exception as exc:
                    import traceback
                    print(f"[CHART-PY] evaluate_js error: {exc}")
                    traceback.print_exc()

            _thr.Thread(target=_push, daemon=True).start()
            print("[CHART-PY] background push scheduled")
            return {"status": "ok", "message": "Generando..."}

        _window.expose(on_generate_chart)

        _last_save_time = [0.0]
        def save_chart(base64_image: str, map_name: str) -> dict:
            """Called by JS after rendering the chart canvas to save the PNG."""
            import time
            now = time.time()
            if now - _last_save_time[0] < 1.0:
                print(f"[CHART-PY] save_chart ignored (duplicate call within 1s)")
                return {"status": "ok", "message": "Ignored duplicate"}
            _last_save_time[0] = now
            print(f"[CHART-PY] save_chart called, map_name={map_name}, b64_len={len(base64_image)}")
            result = bridge.save_chart(base64_image, map_name)
            print(f"[CHART-PY] save_chart result: {result}")
            return result

        _window.expose(save_chart)

        def log_js_error(msg: str):
            import error_report
            error_report.record_js(msg, "the window")

        def report_action(name: str) -> str:
            import error_report
            return error_report.action(str(name))

        _window.expose(report_action)
        _window.expose(log_js_error)

        def load_settings() -> str:
            """Return the saved settings JSON string, or empty string if none."""
            try:
                path = _get_settings_path()
                if path.is_file():
                    return path.read_text(encoding="utf-8")
            except Exception as exc:
                logger.warning("load_settings failed: %s", exc)
            return ""

        def save_settings(data: str) -> None:
            """Persist settings JSON to %APPDATA%/DanOverlay/settings.json."""
            try:
                parsed = json.loads(data)  # validate before writing
                _get_settings_path().write_text(data, encoding="utf-8")
                try:
                    import display_scores
                    display_scores._settings_cache["at"] = 0.0
                except Exception:
                    pass
                if "coordinator" in runtime:
                    if "engine" in parsed:
                        runtime["coordinator"].set_engine(parsed["engine"])
                    runtime["coordinator"].display_setting_changed()
                # Push live visual/skin updates to any connected OBS/tosu/browser pages.
                bridge._send_to_sinks({"type": "settings_updated", "settings": parsed})
            except Exception as exc:
                logger.warning("save_settings failed: %s", exc)

        _window.expose(load_settings)
        _window.expose(save_settings)

        # Wait for the page to fully load before sending events to JS.
        # Poll evaluate_js until window.__overlayFromPython is functional.
        # During this delay all bridge._send() calls are silently buffered.
        def _wait_for_js_ready():
            import time
            waited = 0.0
            max_wait = 8.0
            while waited < max_wait:
                # Check if the JS function exists by evaluating a no-op call.
                # A try-catch inside JS will report back via pywebview's error
                # mechanism if the function doesn't exist yet.
                try:
                    ok = _window.evaluate_js(
                        "typeof window.__overlayFromPython === 'function'"
                    )
                    if ok:
                        if late:          # boot() clears the page: let it run first
                            time.sleep(0.8)
                        bridge.window_ready(_window, late)
                        logger.info("bridge ready after %.1f s", waited)
                        return
                except Exception:
                    pass
                if bridge._window is not _window:
                    return                # closed before it was ready
                time.sleep(0.10)
                waited += 0.10
            logger.warning(
                "bridge: page not ready after %.1f s — forcing ready", max_wait
            )
            bridge.window_ready(_window, late)
        threading.Thread(
            target=_wait_for_js_ready, daemon=True, name="bridge-ready"
        ).start()

        def _screen_scale() -> float:
            """Pixels of the screen for each one of a page (1.25 at 125 %)."""
            if sys.platform != "win32":
                return 1.0
            import ctypes
            try:
                return (ctypes.windll.user32.GetDpiForWindow(ctypes.c_void_p(_window.native.Handle.ToInt64())) or 96) / 96
            except Exception:  # noqa: BLE001  Windows older than 10
                return 1.0

        def set_window_size_outer(w: int, h: int):
            if sys.platform != "win32":
                try:
                    _window.resize(int(w), int(h))
                except Exception:
                    pass
                return
            import ctypes
            import ctypes.wintypes as W
            try:
                hwnd_val = ctypes.windll.user32.FindWindowW(None, _APP_TITLE)
                if not hwnd_val:
                    return
                user32 = ctypes.windll.user32
                if hwnd_val in _aspect_orig_proc and h > 0:
                    _aspect_ratios[hwnd_val] = float(w) / float(h)
                SWP_NOMOVE = 0x0002
                SWP_NOZORDER = 0x0004
                SWP_NOACTIVATE = 0x0010
                user32.SetWindowPos(
                    W.HWND(hwnd_val), 0, 0, 0,
                    int(w), int(h),
                    SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE)
            except Exception as exc:
                logger.warning("set_window_size_outer failed: %s", exc)

        _window.expose(set_window_size_outer)

        def switch_skin(skin_id: str) -> None:
            """Navigate the webview to the correct skin HTML.

            Returns immediately so that pywebview can deliver the JS return-value
            callback before the page is destroyed.  The actual load_url() runs in
            a daemon thread a moment later.
            """
            runtime["current_skin"] = str(skin_id)
            def _navigate():
                time.sleep(0.05)
                # Apply canonical collapsed window dimensions for the new skin immediately
                cw, ch = get_skin_canonical_window_size(skin_id)
                scale = _screen_scale()
                set_window_size_outer(round(cw * scale), round(ch * scale))
                time.sleep(0.08)

                if skin_id == "2":
                    html_file = _WEB_DIR / "ui-2" / "index.html"
                elif skin_id == "3":
                    html_file = _WEB_DIR / "ui-3" / "index.html"
                elif skin_id == "4":
                    html_file = _WEB_DIR / "ui-4" / "index.html"
                elif skin_id == "5":
                    html_file = _WEB_DIR / "ui-5" / "index.html"
                elif skin_id == "6":
                    html_file = _WEB_DIR / "ui-6" / "index.html"
                elif skin_id == "7":
                    html_file = _WEB_DIR / "ui-7" / "index.html"
                elif skin_id == "8":
                    html_file = _WEB_DIR / "ui-8" / "index.html"
                elif skin_id == "9":
                    html_file = _WEB_DIR / "ui-9" / "index.html"
                elif skin_id == "10":
                    html_file = _WEB_DIR / "ui-10" / "index.html"
                elif skin_id == "11":
                    html_file = _WEB_DIR / "ui-11" / "index.html"
                elif skin_id == "12":
                    html_file = _WEB_DIR / "ui-12" / "index.html"
                elif skin_id == "13":
                    html_file = _WEB_DIR / "ui-13" / "index.html"
                elif skin_id == "14":
                    html_file = _WEB_DIR / "ui-14" / "index.html"
                elif skin_id == "15":
                    html_file = _WEB_DIR / "ui-15" / "index.html"
                elif skin_id == "16":
                    html_file = _WEB_DIR / "ui-16" / "index.html"
                else:
                    html_file = _WEB_DIR / "index.html"
                new_url = "file:///" + str(html_file).replace("\\", "/")
                logger.info("switch_skin -> %s", new_url)
                if bridge._window is not _window:
                    return                # the window was closed in the meantime
                _window.load_url(new_url)
                # Wait for the new page to finish loading, then initialise it.
                time.sleep(0.8)
                bridge._send({"type": "bridge-init"})
                # Re-send last-known tosu/map state so the fresh page has
                # something to show without waiting for the next change event.
                time.sleep(0.08)
                bridge.resync()

            threading.Thread(target=_navigate, daemon=True, name="switch-skin").start()

        _window.expose(switch_skin)
        runtime["switch_skin"] = switch_skin      # a skin chosen on a web page

        # Resize mode toggle: "free" = unrestricted, "locked" = aspect-ratio enforced.
        def set_resize_mode(mode: str, ratio: float = 0.0):
            if sys.platform != "win32":
                return
            import ctypes
            import ctypes.wintypes as W
            try:
                hwnd_val = ctypes.windll.user32.FindWindowW(
                    None,
                    _APP_TITLE,
                )
                if not hwnd_val:
                    logger.warning("set_resize_mode: HWND not found")
                    return

                if mode == "locked":
                    if ratio and float(ratio) > 0:
                        lock_ratio = float(ratio)
                    else:
                        import ctypes as _ct
                        import ctypes.wintypes as _W
                        class _RECT(_ct.Structure):
                            _fields_ = [("left",_ct.c_long),("top",_ct.c_long),
                                        ("right",_ct.c_long),("bottom",_ct.c_long)]
                        _r = _RECT()
                        _ct.windll.user32.GetWindowRect(_W.HWND(hwnd_val), _ct.byref(_r))
                        _cw = _r.right - _r.left
                        _ch = _r.bottom - _r.top
                        lock_ratio = (_cw / _ch) if _ch > 0 else _ASPECT_RATIO
                    _install_aspect_ratio_lock(hwnd_val, lock_ratio)
                else:
                    # Restore the original WndProc saved when lock was installed.
                    _aspect_ratios.pop(hwnd_val, None)
                    orig = _aspect_orig_proc.pop(hwnd_val, None)
                    if orig:
                        user32 = ctypes.windll.user32
                        user32.SetWindowLongPtrW.restype  = ctypes.c_longlong
                        user32.SetWindowLongPtrW.argtypes = [W.HWND, ctypes.c_int, ctypes.c_longlong]
                        GWLP_WNDPROC = -4
                        user32.SetWindowLongPtrW(W.HWND(hwnd_val), GWLP_WNDPROC, orig)
                        _aspect_wndproc_ref.clear()
                        logger.info("Aspect-ratio lock removed from HWND %s", hwnd_val)
            except Exception as exc:
                logger.warning("set_resize_mode %s failed: %s", mode, exc)

        _window.expose(set_resize_mode)

        # Reset the window to its default 700Ã—320 size and remove any aspect lock.
        def reset_window_size():
            if sys.platform == "win32":
                import ctypes
                import ctypes.wintypes as W
                try:
                    hwnd_val = ctypes.windll.user32.FindWindowW(
                        None,
                        _APP_TITLE,
                    )
                    if hwnd_val:
                        _aspect_ratios.pop(hwnd_val, None)
                        orig = _aspect_orig_proc.pop(hwnd_val, None)
                        if orig:
                            u32 = ctypes.windll.user32
                            u32.SetWindowLongPtrW.restype  = ctypes.c_longlong
                            u32.SetWindowLongPtrW.argtypes = [W.HWND, ctypes.c_int, ctypes.c_longlong]
                            u32.SetWindowLongPtrW(W.HWND(hwnd_val), -4, orig)
                            _aspect_wndproc_ref.clear()
                except Exception as exc:
                    logger.warning("reset_window_size (win32) failed: %s", exc)
            try:
                _window.resize(_DEFAULT_MODE["width"], _DEFAULT_MODE["height"])
            except Exception as exc:
                logger.warning("reset_window_size resize failed: %s", exc)

        _window.expose(reset_window_size)

        # Resize the window to an explicit (width, height) — used by layout mode changes.
        # Pass w=-1 to keep the current width unchanged (only adjust height).
        spot = {}       # the window as it was before the settings: its place and its size

        def set_window_size(w: int, h: int, scale: float = 0, whole: bool = False,
                            least_w: int = 0, least_h: int = 0):
            """Resize so the page is exactly w x h, in its own pixels.

            Every number in skin_dimensions.json is a viewport size (see
            docs/skin-dimensions.md): the frame plus title bar are added on top with
            AdjustWindowRectEx.  `scale` is how many pixels of the screen each of the
            page's takes (its devicePixelRatio): 1.25 with Windows' display scale at
            125 %.  Without it the window came out smaller than its skin, and smaller
            again each time the settings closed.
            whole: all of it on the screen (the settings and their Save button).  The next
            change of size takes it back to where it was, and to exactly the size it
            had if that is what is asked: the page only knows it rounded.
            least_w, least_h: the smallest size it can be dragged to.
            """
            target_w, target_h = int(w), int(h)
            if sys.platform != "win32":
                try:
                    _window.resize(target_w, target_h)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("set_window_size fallback failed: %s", exc)
                return
            import ctypes
            import ctypes.wintypes as W
            try:
                user32 = ctypes.WinDLL("user32")
                hwnd = W.HWND(_window.native.Handle.ToInt64())
                user32.GetWindowLongPtrW.restype = ctypes.c_longlong
                user32.MonitorFromWindow.restype = ctypes.c_void_p
                user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
                k = float(scale) if scale and 0.2 < float(scale) < 10 else _screen_scale()

                def outer(width, height):
                    r = W.RECT(0, 0, width, height)
                    user32.AdjustWindowRectEx(ctypes.byref(r), user32.GetWindowLongPtrW(hwnd, -16), False,
                                              user32.GetWindowLongPtrW(hwnd, -20))
                    return r.right - r.left, r.bottom - r.top

                def screen(v):
                    return max(1, round(v * k))

                if least_w > 0 and least_h > 0:
                    from System import Func, Type
                    from System.Drawing import Size
                    small = Size(*outer(screen(least_w), screen(least_h)))

                    def keep():
                        if _window.native.MinimumSize != small:
                            _window.native.MinimumSize = small
                    _window.native.Invoke(Func[Type](keep))

                now, at = W.RECT(), W.RECT()
                user32.GetClientRect(hwnd, ctypes.byref(now))
                user32.GetWindowRect(hwnd, ctypes.byref(at))
                before = dict(spot)
                spot.clear()
                inner = (max(1, now.right) if target_w < 0 else screen(target_w),
                         max(1, now.bottom) if target_h < 0 else screen(target_h))
                if before and all(abs(a - b) <= k + 1 for a, b in zip(inner, before["size"])):
                    inner = before["size"]
                final_w, final_h = outer(*inner)
                x, y = at.left, at.top
                if before and before["put"] == (x, y):
                    x, y = before["at"]
                if whole:
                    spot.update(size=(now.right, now.bottom), at=(x, y))
                    info = (W.DWORD * 10)(40)             # MONITORINFO: size, all of it, the part for windows, flags
                    if user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, 2), info):
                        left, top, right, bottom = (ctypes.c_long(v).value for v in info[5:9])
                        final_w, final_h = min(final_w, right - left), min(final_h, bottom - top)
                        x, y = max(left, min(x, right - final_w)), max(top, min(y, bottom - final_h))
                    spot["put"] = (x, y)

                if hwnd.value in _aspect_orig_proc and final_h > 0:
                    _aspect_ratios[hwnd.value] = float(final_w) / float(final_h)
                user32.SetWindowPos(hwnd, None, x, y, int(final_w), int(final_h), 0x0004 | 0x0010)   # NOZORDER, NOACTIVATE
            except Exception as exc:  # noqa: BLE001
                logger.warning("set_window_size (win32) failed: %s", exc)

        _window.expose(set_window_size)
        _window.expose(get_skin_dimensions)

        # The size each skin was left at (compat.json, not the settings: those also tell
        # every OBS and tosu page, and this changes each time the window is dragged)
        def window_size_of(skin="") -> list:
            return _platform_compat.window_size(skin)

        def keep_window_size(skin="", w=0, h=0, zoom=1) -> bool:
            return _platform_compat.keep_window_size(skin, w, h, zoom)
        _window.expose(window_size_of)
        _window.expose(keep_window_size)

        # Heartbeat of a skin that draws the 128-band spectrum (Pulse), or only
        # the bars ("bands")
        def want_spectrum(kind="spectrum") -> bool:
            from events import SPECTRUM_WANTED
            event_bus.emit(SPECTRUM_WANTED, {"kind": str(kind)})
            return True
        _window.expose(want_spectrum)

        # A play started: the dan of each song of a marathon and, if the live view
        # shows it, the level of the part played
        def want_levels(part=True) -> bool:
            from events import LEVELS_WANTED
            event_bus.emit(LEVELS_WANTED, {"part": bool(part)})
            return True
        _window.expose(want_levels)

        # The live performance is shown (or no longer): Etterna counts the judgements for it
        def want_hits(on=True) -> bool:
            from events import HITS_WANTED
            event_bus.emit(HITS_WANTED, {"on": bool(on)})
            return True
        _window.expose(want_hits)

        def get_map_picture(width=1920, height=1080) -> str:
            return bridge.map_picture(width, height)
        _window.expose(get_map_picture)

        # Return the current window height so JS can save the real size before
        # expanding for the settings panel.
        def get_window_height() -> int:
            try:
                return int(_window.height)
            except Exception:
                return _DEFAULT_MODE["height"]

        _window.expose(get_window_height)

        def get_window_width() -> int:
            try:
                return int(_window.width)
            except Exception:
                return _DEFAULT_MODE["width"]

        _window.expose(get_window_width)



        def check_osu_running() -> dict:
            """Check whether osu! or Etterna processes are currently running."""
            try:
                import platform_compat
                return platform_compat.game_running()
            except Exception:
                return {"osu": False, "etterna": False, "running": False}

        _window.expose(check_osu_running)

        # Toggle whether the overlay stays pinned above osu.
        # Unlike click-through, the window remains fully interactive in both states.
        _overlay_pin_state = {"active": pinned}

        def toggle_overlay_pin() -> bool:
            """Toggle whether the overlay stays pinned above other windows.

            True  = pinned above osu/desktop windows.
            False = normal window z-order.
            The overlay remains interactive in both states.
            Returns the new pinned state.
            """
            if sys.platform != "win32":
                _overlay_pin_state["active"] = not _overlay_pin_state["active"]
                return _overlay_pin_state["active"]

            import ctypes
            import ctypes.wintypes as W

            HWND_TOPMOST   = -1
            HWND_NOTOPMOST = -2
            SWP_NOMOVE     = 0x0002
            SWP_NOSIZE     = 0x0001
            SWP_NOACTIVATE = 0x0010

            try:
                hwnd_val = ctypes.windll.user32.FindWindowW(
                    None,
                    _APP_TITLE,
                )
                if not hwnd_val:
                    logger.warning("toggle_overlay_pin: HWND not found")
                    return _overlay_pin_state["active"]

                new_active = not _overlay_pin_state["active"]
                insert_after = ctypes.c_void_p(HWND_TOPMOST if new_active else HWND_NOTOPMOST)
                flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE

                ctypes.windll.user32.SetWindowPos(
                    W.HWND(hwnd_val),
                    insert_after,
                    0, 0, 0, 0,
                    flags,
                )

                _overlay_pin_state["active"] = new_active
                logger.info("toggle_overlay_pin -> %s", "PINNED" if new_active else "UNPINNED")
            except Exception as exc:
                logger.warning("toggle_overlay_pin failed: %s", exc)

            return _overlay_pin_state["active"]

        _window.expose(toggle_overlay_pin)

        # Auto-updater (GitHub Releases only)
        import updater as _updater
        _upd = _updater.get_manager()

        def get_update_state() -> dict:
            return _upd.get_state()

        def check_for_updates(manual: bool = True) -> dict:
            return _upd.check_for_updates(manual=bool(manual))

        def start_update_download() -> dict:
            return _upd.start_download_and_install()

        def cancel_update_download() -> dict:
            return _upd.cancel_download()

        def skip_update_version(version: str = "") -> dict:
            return _upd.skip_version(str(version or ""))

        def set_update_prefs(changes: dict) -> dict:
            return _upd.set_prefs(changes or {})

        def open_release_page(url: str = "") -> dict:
            return _upd.open_release_page(str(url or ""))

        _window.expose(get_update_state)
        _window.expose(check_for_updates)
        _window.expose(start_update_download)
        _window.expose(cancel_update_download)
        _window.expose(skip_update_version)
        _window.expose(set_update_prefs)
        _window.expose(open_release_page)

        # Window / OBS + tosu / both, while running (live_session.py)
        def get_run_mode() -> dict:
            return session.state()

        def set_run_mode(mode: str) -> dict:
            hides_window = mode == "background"
            answer = session.set_mode(str(mode))
            if hides_window and answer.get("status") == "ok":
                session.open_panel()      # the way back to the window
            return answer

        def open_control_panel() -> dict:
            return session.open_panel()

        _window.expose(get_run_mode)
        _window.expose(set_run_mode)
        _window.expose(open_control_panel)

        # The engine, the game readers and the server start behind the first window.
        if not late:
            session.first_window_ready()

        # Re-register console stop handlers after WinForms/WebView2 initializes so
        # our Win32 SetConsoleCtrlHandler stays on top of .NET's handler chain.
        platform_compat.install_stop_handlers(session.request_stop)
        logger.info("window ready (%s)", "opened while running" if late else "first")

    # debug must stay False in a shipped build: pywebview maps it straight onto
    # WebView2's AreDevToolsEnabled / AreBrowserAcceleratorKeysEnabled, and with it
    # on the Edge DevTools window docks itself over the overlay.
    webview.start(on_start, window, debug=False, icon=str(_WEB_DIR / "logo.ico"))
    # The window is gone; the next one has another handle.
    _aspect_ratios.clear()
    _aspect_orig_proc.clear()
    _aspect_wndproc_ref.clear()
