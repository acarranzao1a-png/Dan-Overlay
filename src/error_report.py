# error_report.py -- when something fails, a text file in the program's own folder.
#
# What counts as an error: an exception nobody caught (any thread), anything our
# own code logs as an error, and JavaScript errors of the skins.  The first one
# of a session writes "DanOverlay error <date>.txt" in the folder "error logs", next
# to the settings (the control panel opens it); the next different ones are added to
# the same file.  The user is told once, with buttons to send it.
#
# An error that is already in one of the files kept is not written again, nor told:
# something that fails at every start made a new file each time.  The last ten stay.
#
# Nothing leaves the computer by itself: the file is sent by the user, on
# Discord.  (A webhook inside a public program could be read by anyone and used
# to post anything in that channel.)  The user's name and home folder are taken
# out of the text.
#
# Standard library only; Windows and Linux.

from __future__ import annotations

import collections
import datetime
import hashlib
import json
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
from pathlib import Path

CONTACT = "agent_ale"                                  # who to send it to, on Discord
DISCORD_URL = "https://discord.com/channels/@me"       # the user's own messages
FOLDER = "DanOverlay error logs"                        # until 4.0.3 it was on the desktop
_KEEP = 10                                             # files
_INDEX = "seen.json"                                   # which error is in which file
_MAX_ERRORS = 15                                       # per file
_IGNORED_LOGGERS = ("websocket", "urllib3", "asyncio", "PIL", "matplotlib")
_IGNORED_JS = ("ResizeObserver loop", "chrome-extension://", "Script error.")

_lock = threading.RLock()
_log_tail: collections.deque = collections.deque(maxlen=60)
_seen: set[str] = set()
_state = {"path": None, "version": "", "mode": "", "closing": False, "notify": None, "count": 0, "context": None}
logger = logging.getLogger(__name__)


def desktop_dir() -> Path:
    """The user's desktop (moved to OneDrive, or with a localized name on Linux)."""
    custom = os.environ.get("DANOVERLAY_REPORT_DIR")
    if custom:
        return Path(custom)
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                found = Path(os.path.expandvars(winreg.QueryValueEx(key, "Desktop")[0]))
        else:
            out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=3).stdout.strip()
            found = Path(out) if out else Path.home() / "Desktop"
        if found.is_dir():
            return found
    except Exception:  # noqa: BLE001
        pass
    desktop = Path.home() / "Desktop"
    return desktop if desktop.is_dir() else Path.home()


def reports_dir() -> Path:
    if os.environ.get("DANOVERLAY_REPORT_DIR"):
        return desktop_dir() / FOLDER                  # tests
    import platform_compat
    return platform_compat.settings_dir() / "error logs"


def _files(folder: Path) -> list[Path]:
    """The reports of a folder, oldest first (their names are their dates)."""
    try:
        return sorted(folder.glob("DanOverlay error *.txt"))
    except OSError:
        return []


def _index(folder: Path) -> dict:
    """What is already written there: {error: file}, only of the files that are left."""
    try:
        known = json.loads((folder / _INDEX).read_text(encoding="utf-8"))
        return {k: v for k, v in known.items() if (folder / str(v)).is_file()}
    except (OSError, ValueError, AttributeError):
        return {}


def _move_old_reports() -> None:
    """The ones that older versions left on the desktop, and their folder if nothing else is in it."""
    if os.environ.get("DANOVERLAY_REPORT_DIR"):
        return
    try:
        for old in {desktop_dir() / FOLDER, Path.home() / FOLDER}:
            if not old.is_dir():
                continue
            new = reports_dir()
            new.mkdir(parents=True, exist_ok=True)
            for path in _files(old):
                shutil.move(str(path), str(new / path.name))
            if not any(old.iterdir()):
                old.rmdir()
        for path in _files(reports_dir())[:-_KEEP]:
            path.unlink()
    except Exception:  # noqa: BLE001 - open somewhere: the next start tries again
        logger.debug("old reports not moved", exc_info=True)


def _scrub(text: str) -> str:
    home = str(Path.home())
    for h in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        if len(h) > 3:
            text = re.sub(re.escape(h), "~", text, flags=re.IGNORECASE)
    for name in {os.environ.get("USERNAME"), os.environ.get("USER")}:
        if name and len(name) > 2:
            text = re.sub(r"\b%s\b" % re.escape(name), "<user>", text, flags=re.IGNORECASE)
    return text


def _header() -> str:
    now = datetime.datetime.now()
    lines = ["DanOverlay error report", "Send this file to %s on Discord." % CONTACT, "",
             "Date       %s" % now.strftime("%Y-%m-%d %H:%M:%S"),
             "Version    %s (%s)" % (_state["version"] or "?", "program" if getattr(sys, "frozen", False) else "source"),
             "Mode       %s" % (_state["mode"] or "?"),
             "System     %s" % platform.platform(),
             "Python     %s" % sys.version.split()[0]]
    if callable(_state["context"]):
        try:
            lines += ["%-10s %s" % (k, v) for k, v in (_state["context"]() or {}).items() if v]
        except Exception:  # noqa: BLE001
            pass
    return "\n".join(lines) + "\n"


def record(summary: str, detail: str = "") -> str | None:
    """Write one error to the report.  Returns the file's path, or None."""
    try:
        with _lock:
            if _state["closing"]:
                return None
            # the same error again (numbers and addresses aside) is not news
            key = re.sub(r"0x[0-9a-f]+|\d+", "#", (summary + detail[-600:]).lower())
            if key in _seen or _state["count"] >= _MAX_ERRORS:
                return _state["path"]
            _seen.add(key)
            mark = hashlib.sha1(("%s|%s" % (_state["version"], key)).encode("utf-8", "replace")).hexdigest()[:16]
            folder = Path(_state["path"]).parent if _state["path"] else reports_dir()
            known = _index(folder)
            if mark in known:                          # another day's: it is there, and it was told
                return str(folder / known[mark])
            first = _state["path"] is None
            if first:
                name = "DanOverlay error %s.txt" % datetime.datetime.now().strftime("%Y-%m-%d %H-%M-%S")
                body = _header()
                for folder in (folder, Path(tempfile.gettempdir()) / FOLDER):
                    try:
                        folder.mkdir(parents=True, exist_ok=True)
                        path = folder / name
                        path.write_text(_scrub(body), encoding="utf-8")
                        _state["path"] = str(path)
                        break
                    except OSError:
                        continue
                if _state["path"] is None:
                    return None
            _state["count"] += 1
            tail = "\n".join(_log_tail)
            with open(_state["path"], "a", encoding="utf-8") as fh:
                fh.write(_scrub("\n%s\nERROR %d   %s\n%s\n\n%s\n%s" % (
                    "=" * 70, _state["count"], datetime.datetime.now().strftime("%H:%M:%S"), summary, detail.strip(),
                    ("\nLast messages before it:\n" + tail + "\n") if tail else "")))
            _log_tail.clear()
            path = _state["path"]
            folder = Path(path).parent
            try:
                for old in _files(folder)[:-_KEEP]:
                    old.unlink()
                (folder / _INDEX).write_text(json.dumps({**_index(folder), mark: os.path.basename(path)}), encoding="utf-8")
            except OSError:
                pass
        if first:
            threading.Thread(target=_tell, args=(path, summary), daemon=True, name="error-report").start()
        return path
    except Exception:  # noqa: BLE001 - reporting an error must never cause another
        return None


def record_js(message: str, where: str = "") -> str | None:
    text = str(message)
    if any(s in text for s in _IGNORED_JS):
        return None
    return record("JavaScript error%s" % (" in " + where if where else ""), text[:6000])


def last_report() -> dict | None:
    path = _state["path"]
    return {"path": path, "file": os.path.basename(path), "contact": CONTACT} if path else None


def _tell(path: str, summary: str) -> None:
    notify = _state["notify"]
    if callable(notify):
        try:
            notify({"type": "error_report", "summary": _scrub(summary)[:160], **(last_report() or {})})
        except Exception:  # noqa: BLE001
            pass
    _system_notification("DanOverlay had an error", "A report was saved. The control panel opens it: Settings, Open error logs.")


def _system_notification(title: str, text: str) -> None:
    """A normal notification of the system: never takes the focus from the game."""
    if os.environ.get("DANOVERLAY_REPORT_DIR"):
        return                                         # tests
    try:
        if sys.platform == "win32":
            _windows_balloon(title, text)
        else:
            subprocess.run(["notify-send", "-a", "DanOverlay", "-i", "dialog-error", title, text], timeout=4,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:  # noqa: BLE001
        pass


def _windows_balloon(title: str, text: str) -> None:
    import ctypes
    import time
    from ctypes import wintypes as w

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT),
                    ("uCallbackMessage", w.UINT), ("hIcon", w.HICON), ("szTip", w.WCHAR * 128),
                    ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256),
                    ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                    ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", w.HICON)]

    user, shell = ctypes.WinDLL("user32"), ctypes.WinDLL("shell32")
    user.CreateWindowExW.restype = w.HWND
    user.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
    user.LoadIconW.restype = w.HICON
    user.LoadIconW.argtypes = [w.HINSTANCE, ctypes.c_void_p]
    hwnd = user.CreateWindowExW(0, "STATIC", "DanOverlay", 0, 0, 0, 0, 0, None, None, None, None)
    data = NOTIFYICONDATAW(cbSize=ctypes.sizeof(NOTIFYICONDATAW), hWnd=hwnd, uID=1, uFlags=0x2 | 0x4 | 0x10,
                           hIcon=user.LoadIconW(None, 32513), szTip="DanOverlay", szInfo=text[:255],
                           szInfoTitle=title[:63], dwInfoFlags=0x3)
    shell.Shell_NotifyIconW(0, ctypes.byref(data))
    time.sleep(12)
    shell.Shell_NotifyIconW(2, ctypes.byref(data))
    user.DestroyWindow(hwnd)


# ── what the buttons do ──────────────────────────────────────────────────────

def _copy(value: str, as_file: bool) -> bool:
    try:
        if sys.platform == "win32":
            env = dict(os.environ, DANOVERLAY_COPY=value)
            command = "Set-Clipboard -LiteralPath $env:DANOVERLAY_COPY" if as_file else "Set-Clipboard -Value $env:DANOVERLAY_COPY"
            return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command], env=env,
                                  timeout=15, creationflags=0x08000000).returncode == 0
        kind = ["-t", "text/uri-list"] if as_file else []
        text = Path(value).as_uri() if as_file else value
        for cmd in (["wl-copy"] + kind, ["xclip", "-selection", "clipboard"] + kind):
            try:
                if subprocess.run(cmd, input=text, text=True, timeout=4, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL).returncode == 0:
                    return True
            except (OSError, subprocess.SubprocessError):
                continue
    except Exception:  # noqa: BLE001
        pass
    return False


def _open(target: str) -> None:
    import platform_compat
    platform_compat.open_url(target)


def open_folder() -> str:
    """The control panel's button.  Returns what to write under it."""
    folder = reports_dir()
    if not _files(folder):
        return "No errors saved."
    if sys.platform == "win32":
        os.startfile(str(folder))                      # noqa: S606
    else:
        _open(str(folder))
    return ""


def action(name: str) -> str:
    """One of the report's buttons.  Returns what to write on it."""
    path = _state["path"]
    if not path:
        return ""
    if name == "path":
        return "Path copied" if _copy(path, as_file=False) else path
    if name == "folder":
        if sys.platform == "win32":
            subprocess.Popen('explorer /select,"%s"' % path)
        else:
            _open(os.path.dirname(path))
        return "Opened"
    if name == "discord":
        copied = _copy(path, as_file=True)
        _open(DISCORD_URL)
        return "File copied: press Ctrl+V in the chat with %s" % CONTACT if copied else "Drag the file to the chat with %s" % CONTACT
    return ""


# ── hooks ────────────────────────────────────────────────────────────────────

class _Handler(logging.Handler):
    def emit(self, rec):
        try:
            if rec.name.split(".")[0] in _IGNORED_LOGGERS:
                return
            message = rec.getMessage()
            if rec.levelno < logging.ERROR:
                _log_tail.append("%s %-7s %s: %s" % (datetime.datetime.now().strftime("%H:%M:%S"), rec.levelname, rec.name, message[:300]))
                return
            detail = "".join(traceback.format_exception(*rec.exc_info)) if rec.exc_info and rec.exc_info[0] else ""
            record("%s: %s" % (rec.name, message[:1500]), detail)
        except Exception:  # noqa: BLE001
            pass


def record_exception(exc_type, exc, tb, where: str = "") -> str | None:
    return record("%s: %s%s" % (exc_type.__name__, exc, " (%s)" % where if where else ""),
                  "".join(traceback.format_exception(exc_type, exc, tb)))


def install(version: str = "", mode: str = "", notify=None, context=None) -> None:
    """Start listening.  Safe to call again to fill in what was not known yet."""
    for key, value in (("version", version), ("mode", mode), ("notify", notify), ("context", context)):
        if value:
            _state[key] = value
    root = logging.getLogger()
    if any(isinstance(h, _Handler) for h in root.handlers):
        return
    threading.Thread(target=_move_old_reports, daemon=True, name="old-reports").start()
    if not root.handlers and sys.stderr is not None:   # keep warnings on the console
        console = logging.StreamHandler()
        console.setLevel(logging.WARNING)
        root.addHandler(console)
    root.addHandler(_Handler(level=logging.WARNING))
    previous = threading.excepthook

    def thread_hook(args):
        if args.exc_type is not SystemExit:
            record_exception(args.exc_type, args.exc_value, args.exc_traceback, "thread %s" % getattr(args.thread, "name", "?"))
        previous(args)
    threading.excepthook = thread_hook


def closing() -> None:
    """The program is ending: errors from here on are only the noise of it."""
    _state["closing"] = True


def is_closing() -> bool:
    return _state["closing"]
