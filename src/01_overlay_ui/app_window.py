# app_window.py — "The window" on Linux.
#
# The Linux build has no desktop window of its own (no WebView in it).  Its
# window is the overlay opened as an app window of a Chromium-family browser
# the computer already has: no address bar, no tabs, its own profile, so it is
# one process that can be closed again from the menu.  The page is the same one
# OBS gets, served by the local server, which therefore stays on.

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import time

import platform_compat

logger = logging.getLogger(__name__)

_BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
             "brave-browser", "brave", "microsoft-edge", "microsoft-edge-stable", "vivaldi")
# A browser that hands the page to a copy already running exits at once.
_HANDED_OFF_S = 2.0


def find_browser() -> list[str] | None:
    custom = os.environ.get("DANOVERLAY_BROWSER", "").strip()
    if custom:
        return custom.split()
    for name in _BROWSERS:
        path = shutil.which(name)
        if path:
            return [path]
    return None


def window_problem() -> str:
    if find_browser():
        return ""
    return ("On Linux the window opens in Chrome, Chromium, Brave or Edge, and none is installed. "
            "OBS and tosu work without it.")


class AppWindow:
    """Enough of a window for live_session: where it is, and a way to close it."""

    def __init__(self, proc: subprocess.Popen):
        self.proc = proc
        self.x = self.y = None

    def destroy(self):
        if self.proc.poll() is None:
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
        first = next(iter(layouts.values()))["viewport"]
        return int(first["w"]), int(first["h"])
    except Exception:  # noqa: BLE001
        return 700, 320


def open_window(session) -> bool:
    """Show the overlay in an app window and return when it is closed.
    False when it could not be shown (no browser, or it went to another copy)."""
    browser = find_browser()
    server = session._server
    if not browser or server is None:
        return False
    w, h = _size()
    profile = platform_compat.settings_dir() / "window"
    profile.mkdir(parents=True, exist_ok=True)
    cmd = browser + ["--app=%s?app=1" % server.url, "--user-data-dir=%s" % profile,
                     "--window-size=%d,%d" % (w, h), "--no-first-run", "--no-default-browser-check",
                     "--class=DanOverlay"]
    started = time.monotonic()
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as exc:
        logger.warning("the window could not be opened: %s", exc)
        return False
    window = AppWindow(proc)
    session.window_opened(window, external=True)
    proc.wait()
    if time.monotonic() - started < _HANDED_OFF_S and not session.hiding_window:
        logger.warning("the browser closed at once (%s): no window", browser[0])
        return False
    return True
