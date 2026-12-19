import sys
import os
import traceback
import datetime
import platform

# Cap BLAS/OpenMP thread pools before numpy loads. Default OpenBLAS reserves
# ~350 MB of virtual/private buffers across CPU cores for tiny ISOR matrices.
for _blas_var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_blas_var, "1")

# Real entry point for the compiled executable. Handles startup,
# crash logging, and debugging output when outside an IDE environment.

# Ensure script directory is in sys.path so imports work across all invokers
_SELF_DIR = os.path.dirname(os.path.abspath(__file__))
if _SELF_DIR not in sys.path:
    sys.path.insert(0, _SELF_DIR)

# Log file is saved next to the executable (frozen) or at repo root (dev).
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
    """The same error as a report on the desktop.  Returns its path, or None."""
    try:
        sys.path.insert(0, os.path.dirname(_SELF_DIR)) if os.path.dirname(_SELF_DIR) not in sys.path else None
        import error_report
        return error_report.record_exception(exc_type, exc, tb, where)
    except Exception:  # noqa: BLE001
        return None


def _crash_dialog(error, path):
    """The program cannot go on: say where the report is and offer to send it."""
    text = "DanOverlay closed because of an error.\n\n%s\n\n" % error
    if not path:
        return _show_error_dialog("DanOverlay", text + "Details: %s" % _CRASH_LOG)
    text += "A report was saved on your desktop:\n%s\n\n" % path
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
    _write_crash_log(exc_type, exc_value, exc_tb, extra_msg="Excepcion no controlada (excepthook)")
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
    says (Windows: window + local web server by default; Linux: no window)."""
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
        return platform_compat.load_prefs()
    except Exception:  # noqa: BLE001
        return {"start": "window" if sys.platform == "win32" else "background",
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
    the tosu button).  Afterwards only when started without a window and
    without a console (double-click), where it is the only sign of life,
    and only if that option is on.  Never at login (--autostart)."""
    if args.no_open or args.autostart:
        return False
    if args.open or not prefs.get("welcomed", True):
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


def main():
    try:
        args = _parse_args(sys.argv[1:])
        prefs = _prefs()
        if not _want_window(args, prefs):
            _exit_clean(_run_headless(args, _open_setup_page(args, prefs, headless=True)))
        try:
            import webview  # noqa: F401  (window mode needs pywebview)
        except ImportError:
            print("pywebview is not installed: starting without a window.", file=sys.stderr)
            _exit_clean(_run_headless(args, _open_setup_page(args, prefs, headless=True)))
        # Actual launcher logic is in overlay_host.launch().
        from overlay_host import launch
        want_srv = _want_server(args, prefs)
        launch(server_host=args.host if want_srv else None, server_port=args.port,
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
        _write_crash_log(*sys.exc_info(), extra_msg="Missing module at launch")
        _crash_dialog(e, _report(*sys.exc_info(), where="start"))
        sys.exit(1)
    except Exception as e:
        _write_crash_log(*sys.exc_info(), extra_msg="Crash in overlay_host.launch()")
        _crash_dialog(e, _report(*sys.exc_info(), where="running"))
        sys.exit(1)


if __name__ == "__main__":
    main()

# Original Author: 8DOUL (Discord: agent_ale)
