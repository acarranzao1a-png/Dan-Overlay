import sys
import os

if len(sys.argv) > 2 and sys.argv[1] == "--window-process":
    # Linux: this copy is only the window of the one that started it
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import qt_window
    sys.exit(qt_window.main(sys.argv[2:]))

import traceback
import datetime
import platform

# Cap BLAS/OpenMP thread pools before numpy loads. Default OpenBLAS reserves
# ~350 MB of virtual/private buffers across CPU cores for tiny ISOR matrices.
for _blas_var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_blas_var, "1")

if sys.platform.startswith("linux"):
    # glibc keeps a heap per thread and holds on to freed memory: two heaps, and
    # big blocks go straight back.  Same speed, about 15 MB less.
    try:
        import ctypes
        _libc = ctypes.CDLL(None)
        for _option, _value in ((-8, 2), (-1, 128 * 1024), (-3, 128 * 1024)):   # M_ARENA_MAX, M_TRIM_, M_MMAP_THRESHOLD
            _libc.mallopt(_option, _value)
    except (OSError, AttributeError):   # not glibc
        pass

# Real entry point for the compiled executable. Handles startup,
# crash logging, and debugging output when outside an IDE environment.

# Ensure script directory is in sys.path so imports work across all invokers
_SELF_DIR = os.path.dirname(os.path.abspath(__file__))
if _SELF_DIR not in sys.path:
    sys.path.insert(0, _SELF_DIR)

# Only for an error that error_report.py could not save: next to the executable
# (frozen) or at the repo root (dev).
if getattr(sys, "frozen", False):
    _EXE_DIR = os.path.dirname(sys.executable)
else:
    _EXE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_CRASH_LOG = os.path.join(_EXE_DIR, "DanOverlay_error.txt")


def _write_crash_log(exc_type=None, exc_value=None, exc_tb=None, extra_msg=""):
    """Writes diagnostic info to DanOverlay_error.txt for end-user debugging."""
    try:
        with open(_CRASH_LOG, "w", encoding="utf-8") as f:
            f.write("=== DAN OVERLAY — ERROR LOG ===\n")
            f.write(f"Date/time  : {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"OS         : {platform.platform()}\n")
            f.write(f"Python     : {sys.version}\n")
            f.write(f"Ejecutable : {sys.executable}\n")
            f.write(f"Frozen     : {getattr(sys, 'frozen', False)}\n")
            f.write(f"Args       : {sys.argv}\n")
            if getattr(sys, "frozen", False):
                f.write(f"_MEIPASS   : {getattr(sys, '_MEIPASS', 'N/A')}\n")
            f.write("\n")
            if extra_msg:
                f.write(f"[Contexto] {extra_msg}\n\n")
            if exc_type is not None:
                f.write("=== TRACEBACK ===\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
            else:
                f.write("(No hay traceback disponible)\n")
    except Exception:
        pass  # Prevent blocking if writing fails


def _report(exc_type, exc, tb, where=""):
    """Saves a fatal error in the reports' folder, or next to the
    program if that cannot be done.  Returns the report's path, or None."""
    path = None
    try:
        sys.path.insert(0, os.path.dirname(_SELF_DIR)) if os.path.dirname(_SELF_DIR) not in sys.path else None
        import error_report
        if error_report.is_closing():
            return None                                # only the noise of ending
        path = error_report.record_exception(exc_type, exc, tb, where)
    except Exception:  # noqa: BLE001
        pass
    if not path:
        _write_crash_log(exc_type, exc, tb, extra_msg=where)
    return path


def _crash_dialog(error, path):
    """The program cannot go on: say where the report is and offer to send it."""
    text = "DanOverlay closed because of an error.\n\n%s\n\n" % error
    if not path:
        return _show_error_dialog("DanOverlay", text + "Details: %s" % _CRASH_LOG)
    text += "A report was saved here:\n%s\n\n" % path
    if sys.platform != "win32":
        return _show_error_dialog("DanOverlay", text + "Please send it to the developer on Discord.")
    import ctypes
    yes = ctypes.windll.user32.MessageBoxW(
        0, text + "Copy it and open Discord to send it? (then press Ctrl+V in the chat)", "DanOverlay", 0x10 | 0x4) == 6
    if yes:
        import error_report
        error_report.action("discord")


# Global exception hook to capture unhandled errors
def _global_excepthook(exc_type, exc_value, exc_tb):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    _report(exc_type, exc_value, exc_tb)
    sys.__excepthook__(exc_type, exc_value, exc_tb)

sys.excepthook = _global_excepthook


# --- CLR / Pythonnet PyInstaller Windows Fix ---
# PyInstaller puts Python DLLs inside the '_internal' folder, causing
# pythonnet to throw "Failed to resolve Python.Runtime.Loader.Initialize"
# because P/Invoke searches in the application base dir.
# We override the path manually to point to sys._MEIPASS.
if sys.platform == "win32" and getattr(sys, "frozen", False):
    os.environ["PATH"] = sys._MEIPASS + os.pathsep + os.environ.get("PATH", "")
    try:
        os.add_dll_directory(sys._MEIPASS)
    except AttributeError:
        pass

    py_dll = os.path.join(sys._MEIPASS, "python313.dll")
    if os.path.exists(py_dll):
        os.environ["PYTHONNET_PYDLL"] = py_dll
    else:
        # Fallback for other versions
        os.environ["PYTHONNET_PYDLL"] = os.path.join(sys._MEIPASS, "python3.dll")


def _show_error_dialog(title, message):
    """Show a native error dialog without requiring a console window."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)  # MB_ICONERROR
    else:
        print("%s\n%s" % (title, message), file=sys.stderr)


def _parse_args(argv):
    """Command-line options.  With none, DanOverlay starts the way the setup page
    says (Windows: no window by default; Linux: window + local web server)."""
    import argparse
    ap = argparse.ArgumentParser(prog="DanOverlay", add_help=True)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--no-window", "--headless", dest="headless", action="store_true",
                      help="no window: serve the overlay to OBS / tosu / a browser only")
    mode.add_argument("--window", dest="window", action="store_true",
                      help="force the desktop window + local server (needs pywebview)")
    mode.add_argument("--window-only", dest="window_only", action="store_true",
                      help="desktop window only: do not start the local OBS/tosu web server")
    ap.add_argument("--host", default=os.environ.get("DANOVERLAY_HOST", "127.0.0.1"),
                    help="address the web server listens on (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=int(os.environ.get("DANOVERLAY_PORT", "24051")),
                    help="web server port (default 24051)")
    ap.add_argument("--no-server", action="store_true",
                    help="window mode only: do not start the local web server")
    ap.add_argument("--open", action="store_true",
                    help="open the setup page in the browser")
    ap.add_argument("--no-open", action="store_true",
                    help="never open the setup page")
    ap.add_argument("--autostart", action="store_true",
                    help="started at login: never open the setup page")
    # PyInstaller/pywebview may pass extra arguments; never fail on them.
    args, _unknown = ap.parse_known_args(argv)
    return args


def _prefs() -> dict:
    try:
        sys.path.insert(0, os.path.dirname(_SELF_DIR))
        import platform_compat
        platform_compat.first_linux_window()
        return platform_compat.load_prefs()
    except Exception:  # noqa: BLE001
        return {"start": "background",
                "open_panel": True, "welcomed": True}


def _want_window(args, prefs) -> bool:
    if args.headless:
        return False
    if args.window or getattr(args, "window_only", False):
        return True
    # A plain double-click follows the choice made on the setup page.
    return prefs.get("start") in ("window", "window_only")


def _want_server(args, prefs) -> bool:
    if args.no_server:
        return False
    if args.open:
        return True
    if getattr(args, "window_only", False):
        return False
    if args.window or args.headless:
        return True
    return prefs.get("start") != "window_only"


def _has_console() -> bool:
    try:
        return bool(sys.stdout) and sys.stdout.isatty()
    except Exception:  # noqa: BLE001
        return False


def _open_setup_page(args, prefs, headless: bool) -> bool:
    """When to show the setup page in the browser.

    Always on the very first start (that is how people find the OBS link and
    the tosu button), and on the first start of 4.0 (it says what is new).
    Afterwards only when started without a window and without a console
    (double-click), where it is the only sign of life, and only if that
    option is on.  Never at login (--autostart)."""
    if args.no_open or args.autostart:
        return False
    if args.open or not prefs.get("welcomed", True) or not prefs.get("welcomed_40", True):
        return True
    return headless and not _has_console() and bool(prefs.get("open_panel", True))


def _run_headless(args, open_page: bool) -> int:
    from headless_host import run as run_headless
    rc = run_headless(host=args.host, port=args.port, open_browser=open_page)
    if rc == 2 and not _has_console():  # with a console, the console already says it
        _show_error_dialog(
            "DanOverlay",
            "Port %s is already in use: DanOverlay may already be running.\n\n"
            "Close the other copy, or start this one with --port <number>." % args.port)
    return rc


def _exit_clean(code: int = 0):
    """Flush streams and exit immediately without hanging on pool atexit joins."""
    try:
        import logging
        logging.shutdown()
    except Exception:
        pass
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream:
                stream.flush()
        except Exception:
            pass
    os._exit(int(code))


_INSTANCE_MUTEX = None


def _focus_existing_window() -> bool:
    """Try to bring an already-running DanOverlay desktop window to the foreground."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        import ctypes.wintypes as wt

        user32 = ctypes.windll.user32
        found = [0]
        EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        @EnumWindowsProc
        def _cb(hwnd, _lp):
            if not user32.IsWindowVisible(hwnd):
                return True
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            title = buf.value or ""
            if title.startswith("DanOverlay ") and "by 8DOUL" in title:
                found[0] = hwnd
                return False
            return True

        user32.EnumWindows(_cb, 0)
        if found[0]:
            SW_RESTORE = 9
            user32.ShowWindow(wt.HWND(found[0]), SW_RESTORE)
            user32.SetForegroundWindow(wt.HWND(found[0]))
            return True
    except Exception:
        pass
    return False


def _older_copy_closed(args) -> bool:
    """Another copy runs and it is an older version (one that Windows started, or a file
    that stayed after a download by hand): it closes, and this one goes on in its place.
    Until 4.5 the one that was open won, and a new version seemed to go back."""
    if os.environ.get("DANOVERLAY_ALLOW_MULTI", "").strip() == "1":
        return False
    import json
    import time
    import urllib.request
    import updater
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open    # never through a proxy

    def call(name):
        req = urllib.request.Request("http://127.0.0.1:%s/api/call/%s" % (args.port, name), data=b"[]", method="POST")
        with ask(req, timeout=2) as r:
            return json.loads(r.read().decode("utf-8"))["result"]
    try:
        other = call("get_update_state")
        if other.get("state") in ("downloading", "verifying", "installing") \
                or not updater.is_newer_version(updater.current_version(), str(other.get("current_version") or "")) \
                or call("quit").get("status") != "stopping":
            return False
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False                                # nobody there, or not a DanOverlay 4
    for _ in range(50):                             # 10 s to close
        time.sleep(0.2)
        try:
            call("get_update_state")
        except (OSError, ValueError, KeyError):
            return True
    return False


def _show_running_copy(args) -> None:
    """Opened twice: bring the copy that is running, instead of doing nothing."""
    if _focus_existing_window():
        return
    # it runs without a window: its setup page is the way in
    try:
        import urllib.request
        import platform_compat
        base = "http://127.0.0.1:%s" % args.port
        urllib.request.urlopen(base + "/api/status", timeout=2).close()
        if not args.autostart:
            platform_compat.open_url(base + "/__compat/panel.html")
    except Exception:  # noqa: BLE001
        _show_error_dialog("DanOverlay", "DanOverlay is already running.\n\n"
                           "If you do not see it, close it in the Task Manager and open it again.")


def _shown_by_running_copy(args) -> bool:
    """Linux: DanOverlay was opened while it already runs (its menu entry is
    clicked again because nothing is in sight).  That copy shows its window."""
    if args.headless or args.autostart or os.environ.get("DANOVERLAY_ALLOW_MULTI", "").strip() == "1":
        return False
    import json
    import urllib.request
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open    # never through a proxy
    base = "http://127.0.0.1:%s" % args.port
    try:
        with ask(base + "/api/status", timeout=1.5) as r:
            if "clients" not in json.loads(r.read().decode("utf-8")):
                return False
        ask(urllib.request.Request(base + "/api/call/show_window", data=b"[]", method="POST"), timeout=5).close()
        return True
    except (OSError, ValueError, TypeError):
        return False


def _acquire_single_instance(args, after_update: bool = False) -> bool:
    """Prevent accidental duplicate DanOverlay windows when double-clicked twice.

    Skipped when DANOVERLAY_ALLOW_MULTI=1 or when running on a non-default port.
    """
    global _INSTANCE_MUTEX
    if os.environ.get("DANOVERLAY_ALLOW_MULTI", "").strip() == "1":
        return True
    if getattr(args, "port", 24051) != 24051:
        return True
    if sys.platform == "win32":
        try:
            import ctypes
            import ctypes.wintypes as wt
            import time

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
            k32.CreateMutexW.restype = wt.HANDLE
            ERROR_ALREADY_EXISTS = 183

            deadline = time.monotonic() + (10.0 if after_update else 0.0)
            while True:
                handle = k32.CreateMutexW(None, False, "Local\\DanOverlay_SingleInstance_v1")
                err = ctypes.get_last_error()
                if not handle:
                    return True
                if err != ERROR_ALREADY_EXISTS:
                    _INSTANCE_MUTEX = handle
                    return True
                k32.CloseHandle(handle)
                if time.monotonic() >= deadline:
                    return False
                time.sleep(0.15)
        except Exception:
            return True
    return True


def main():
    try:
        args = _parse_args(sys.argv[1:])
        after_update = False
        try:
            import updater
            after_update = updater.wait_for_previous_copy()
            if after_update and updater.settle_name():
                _exit_clean(0)                          # goes on with its own version in the name
        except Exception:  # noqa: BLE001
            updater = None
        if not _acquire_single_instance(args, after_update):
            if not (_older_copy_closed(args) and _acquire_single_instance(args, True)):
                _show_running_copy(args)
                _exit_clean(0)
        if updater is not None:
            updater.cleanup_stale_update_files(delay_s=20.0)
            import shortcuts
            shortcuts.start_the_newest()
        prefs = _prefs()
        if sys.platform != "win32" and not after_update and not _older_copy_closed(args) \
                and _shown_by_running_copy(args):
            _exit_clean(0)
        if sys.platform != "win32" and _want_window(args, prefs) \
                and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            # Linux: the window is a process of its own next to the server (app_window.py)
            from live_session import LiveSession
            _exit_clean(LiveSession(args.host, args.port).run(
                window=True, open_panel=_open_setup_page(args, prefs, headless=False)))
        if not _want_window(args, prefs):
            _exit_clean(_run_headless(args, _open_setup_page(args, prefs, headless=True)))
        try:
            import webview  # noqa: F401  (window mode needs pywebview)
        except ImportError:
            print("pywebview is not installed: starting without a window.", file=sys.stderr)
            _exit_clean(_run_headless(args, _open_setup_page(args, prefs, headless=True)))
        # The window itself is in overlay_host.py, what runs behind it in live_session.py.
        from overlay_host import launch
        want_srv = _want_server(args, prefs)
        launch(server_host=args.host, server_port=args.port, server=want_srv, control=not args.no_server,
               open_panel=(want_srv and _open_setup_page(args, prefs, headless=False)))
        _exit_clean(0)
    except KeyboardInterrupt:
        _exit_clean(0)
    except SystemExit:
        raise
    except ImportError as e: 
        if not getattr(sys, "frozen", False):
            venv_py = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                   ".venv", "Scripts", "python.exe")
            if os.path.isfile(venv_py) and os.path.normcase(os.path.abspath(sys.executable)) != os.path.normcase(os.path.abspath(venv_py)):
                msg = (f"Missing dependency ({e.name}) in {sys.executable}.\n"
                       f"Run with the project's .venv Python instead:\n  \"{venv_py}\" \"{_SELF_DIR}\\main.py\"")
                print(msg, file=sys.stderr)
                sys.exit(1)
        _crash_dialog(e, _report(*sys.exc_info(), where="start"))
        sys.exit(1)
    except Exception as e:
        _crash_dialog(e, _report(*sys.exc_info(), where="running"))
        sys.exit(1)


if __name__ == "__main__":
    main()

# Original Author: 8DOUL (Discord: agent_ale)
