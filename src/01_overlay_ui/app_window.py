# app_window.py — "The window" on Linux, and on Windows where WebView2 does not work
# (window_doctor.py: there, the browser's app window).
#
# Its window is a process of its own (qt_window.py, carried by the build) that
# shows the pages of the local server.  A copy without Qt in it, or a computer
# where it cannot open, uses an app window of a Chromium-family browser
# instead: no address bar, no tabs, its own profile.

from __future__ import annotations

import importlib.util
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import platform_compat

logger = logging.getLogger(__name__)

WINDOW_FLAG = "--window-process"          # main.py hands it to qt_window.main()

_BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
             "brave-browser", "brave", "microsoft-edge", "microsoft-edge-stable", "vivaldi")
# Windows writes where each program is
_BROWSERS_WINDOWS = ("chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "chromium.exe")
# A browser that hands the page to a copy already running exits at once.
_HANDED_OFF_S = 2.0


def has_display() -> bool:
    return platform_compat.IS_WINDOWS or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def has_own_window() -> bool:
    if platform_compat.IS_WINDOWS or os.environ.get("DANOVERLAY_BROWSER", "").strip():
        return False                      # someone asks for that browser
    try:
        return importlib.util.find_spec("PySide6.QtWebEngineWidgets") is not None
    except (ImportError, ValueError):
        return False


def find_browser() -> list[str] | None:
    custom = os.environ.get("DANOVERLAY_BROWSER", "").strip()
    if custom:
        return [custom] if os.path.isfile(custom) else custom.split()
    if platform_compat.IS_WINDOWS:
        return _find_browser_windows()
    for name in _BROWSERS:
        path = shutil.which(name)
        if path:
            return [path]
    return None


def _find_browser_windows() -> list[str] | None:
    import winreg
    for name in _BROWSERS_WINDOWS:
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\%s" % name, 0,
                                        winreg.KEY_READ | view) as key:
                        path = os.path.expandvars(str(winreg.QueryValueEx(key, "")[0])).strip('"')
                except OSError:
                    continue
                if os.path.isfile(path):
                    return [path]
    return None


def window_problem() -> str:
    if not has_display():
        return "There is no desktop here to open a window on. OBS works without it."
    if has_own_window() or find_browser():
        return ""
    return ("This copy has no window of its own, and no Chrome, Chromium, Brave or Edge to open one with. "
            "OBS works without it.")


class AppWindow:
    """Enough of a window for live_session: show it, and close it."""

    def __init__(self, proc: subprocess.Popen, own: bool = False):
        self.proc = proc
        self.own = own                    # ours (Qt), not a browser's
        self.x = self.y = None

    def _tell(self, word: str) -> None:
        if self.own and self.proc.stdin:
            try:
                self.proc.stdin.write(word + "\n")
                self.proc.stdin.flush()
            except (OSError, ValueError):
                pass

    def bring(self) -> None:
        self._tell("show")

    def trim(self) -> None:
        self._tell("trim")                # memory_saver.py

    def destroy(self):
        if self.proc.poll() is not None:
            return
        if self.own and self.proc.stdin:  # it saves its place and goes
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=1.5)
                return
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
        self.proc.terminate()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def _size() -> tuple[int, int]:
    """The current skin's normal size, as the Windows window opens."""
    try:
        from headless_host import current_skin
        from headless_host import _resolve
        dims = json.loads(_resolve("config/skin_dimensions.json").read_text(encoding="utf-8"))
        layouts = dims["skins"][current_skin()]["layouts"]
        for name in ("collapsed", "complete", "default", "compact"):
            if name in layouts:
                break
        else:
            name = next(iter(layouts))
        view = layouts[name]["viewport"]
        return int(view["w"]), int(view["h"])
    except Exception:  # noqa: BLE001
        return 700, 320


def _own_command(server, software: bool) -> list[str]:
    w, h = _size()
    web = Path(__file__).resolve().parent / "web"
    if getattr(sys, "frozen", False):
        web = Path(sys._MEIPASS) / "web"
    opt = {"url": "%s?frame=1&desk=1" % server.url, "width": w, "height": h,
           "title": "DanOverlay %s — by 8DOUL (discord: agent_ale)" % platform_compat.APP_VERSION,
           "data": str(platform_compat.settings_dir() / "window"), "icon": str(web / "logo.ico"),
           "software": software}
    return platform_compat.launch_command() + [WINDOW_FLAG, json.dumps(opt)]


def _open_own(session, server, software: bool) -> str:
    """The Qt window, until it is gone: "closed" by hand, "hidden" by the mode,
    "failed" before it was seen or "crashed" after."""
    log = platform_compat.settings_dir() / "window.log"
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        errors = open(log, "w", encoding="utf-8", errors="replace")
    except OSError:
        errors = subprocess.DEVNULL
    try:
        # The environment stays as it is: the copy of a one-file program finds
        # there what the first one already unpacked.
        proc = subprocess.Popen(_own_command(server, software), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=errors, text=True, encoding="utf-8", start_new_session=True)
    except OSError as exc:
        logger.warning("the window could not be started: %s", exc)
        return "failed"
    finally:
        if errors is not subprocess.DEVNULL:
            errors.close()
    window = AppWindow(proc, own=True)
    said = set()

    def listen():
        for line in proc.stdout:
            said.add(line.strip())
    ears = threading.Thread(target=listen, daemon=True, name="window-says")
    ears.start()
    session.window_opened(window, external=True)
    proc.wait()
    ears.join(1.0)
    if session.hiding_window or session.stop_event.is_set():
        return "hidden"
    if "closed" in said or proc.returncode == 0:
        return "closed"
    logger.warning("the window %s (code %s), see %s",
                   "ended by itself" if "ready" in said else "did not open", proc.returncode, log)
    return "crashed" if "ready" in said else "failed"


def _open_own_or_retry(session, server) -> str:
    """A graphics driver that brings the window down does it every time, so the
    next try draws without the graphics card, and that is remembered."""
    mark = platform_compat.settings_dir() / "window" / "software-drawing"
    software = mark.is_file()
    for _try in range(4):
        opened = time.monotonic()
        end = _open_own(session, server, software)
        if end in ("closed", "hidden"):
            return end
        if software and time.monotonic() - opened < 60:
            mark.unlink(missing_ok=True)      # it does not help: not remembered
            return "failed"
        if not software and time.monotonic() - opened < 60:
            software = True
            try:
                mark.parent.mkdir(parents=True, exist_ok=True)
                mark.touch()
            except OSError:
                pass
    return "failed"


def _open_browser(session, server) -> bool:
    browser = find_browser()
    if not browser:
        return False
    w, h = _size()
    if platform_compat.IS_WINDOWS:           # --window-size counts its frame and title too
        w, h = w + 16, h + 39
    profile = platform_compat.settings_dir() / "window"
    if platform_compat.IS_WINDOWS:           # a browser's profile does not travel with the user
        profile = Path(os.environ.get("LOCALAPPDATA") or profile.parent) / "DanOverlay" / "window-browser"
    profile.mkdir(parents=True, exist_ok=True)
    cmd = browser + ["--app=%s?app=1" % server.url, "--user-data-dir=%s" % profile,
                     "--window-size=%d,%d" % (w, h), "--no-first-run", "--no-default-browser-check",
                     # nothing of its own over the overlay (its offer to restore the last
                     # time; the one to translate is turned off in the pages)
                     "--hide-crash-restore-bubble",
                     "--class=DanOverlay"]
    started = time.monotonic()
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True,
                                env=platform_compat.system_env())
    except OSError as exc:
        logger.warning("the window could not be opened: %s", exc)
        return False
    session.window_opened(AppWindow(proc), external=True)
    if platform_compat.IS_WINDOWS:
        threading.Timer(_HANDED_OFF_S + 1, lambda: proc.poll() is None and _tell_doctor(session)).start()
    proc.wait()
    if time.monotonic() - started < _HANDED_OFF_S and not session.hiding_window:
        logger.warning("the browser closed at once (%s): no window", browser[0])
        return False
    return True


def _tell_doctor(session) -> None:
    import window_doctor
    window_doctor.browser_ends(session, True)


def open_window(session) -> str:
    """Show the overlay in a window and return when it is gone:
    "closed"   its own window, closed by hand (or by itself): the program ends, like on Windows
    "browser"  a browser's window, closed by hand
    "hidden"   closed because the mode changed
    "failed"   nothing could be shown"""
    server = session._server
    if server is None or not has_display():
        return "failed"
    if has_own_window():
        end = _open_own_or_retry(session, server)
        if end != "failed":
            return end
    shown = _open_browser(session, server)
    if session.hiding_window:
        return "hidden"
    return "browser" if shown else "failed"
