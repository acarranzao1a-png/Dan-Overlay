# cover_watch.py — the window does not draw for nobody (Windows).
#
# WebView2 goes on drawing 60 frames a second behind a full-screen game, up to a
# whole core taken from the game for something that nobody sees.  When the window
# in use covers DanOverlay entirely, or DanOverlay is minimised, its page is told
# that it is hidden (WebView2's own IsVisible): it keeps receiving everything and
# only stops drawing.  Uncovered, it is back within a quarter of a second.
#
# It stays as it was, drawing always, when
#   - it is pinned on top of the game (Tab);
#   - a streaming program runs: it may be capturing the covered window.
# DANOVERLAY_DRAW_ALWAYS=1 turns this off.

import ctypes
import logging
import os
import re
import sys
import threading
import time

logger = logging.getLogger(__name__)

SEEN_S, COVERED_S = 1.0, 0.25          # how often it looks, drawing and not
CAPTURE_S = 5.0                        # and for a streaming program
_CAPTURE = re.compile(r"^(obs(32|64)?|.*streamlabs.*|xsplit.*|vmix(64)?|.*twitch ?studio.*|.*live ?studio.*"
                      r"|wirecast.*|meld.*|bandicam.*|action)\.exe$")

_TOPMOST, _TRANSPARENT, _LAYERED, _NO_BITMAP = 0x8, 0x20, 0x80000, 0x200000
_CLOAKED, _FRAME = 14, 9               # DWMWA_CLOAKED, DWMWA_EXTENDED_FRAME_BOUNDS


class _Rect(ctypes.Structure):
    _fields_ = [(n, ctypes.c_long) for n in ("left", "top", "right", "bottom")]


def _apis():
    u32, dwm = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
    h = ctypes.c_void_p
    for name, args, res in (("GetForegroundWindow", [], h), ("GetWindow", [h, ctypes.c_uint], h),
                            ("GetWindowLongW", [h, ctypes.c_int], ctypes.c_long), ("IsIconic", [h], ctypes.c_int),
                            ("IsWindowVisible", [h], ctypes.c_int), ("GetWindowRgnBox", [h, ctypes.POINTER(_Rect)], ctypes.c_int)):
        fn = getattr(u32, name)
        fn.argtypes, fn.restype = args, res
    dwm.DwmGetWindowAttribute.argtypes = [h, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    return u32, dwm


def _frame(dwm, hwnd):
    r = _Rect()
    if dwm.DwmGetWindowAttribute(hwnd, _FRAME, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        return None
    return r


def covered(u32, dwm, hwnd) -> bool:
    """Is nothing of this window to be seen?  Only what is certain counts: one
    opaque window, the one in use, over all of it."""
    if u32.IsIconic(hwnd):
        return True
    if u32.GetWindowLongW(hwnd, -20) & _TOPMOST:
        return False
    over = u32.GetForegroundWindow()
    if not over or over == hwnd or not u32.IsWindowVisible(over) or u32.IsIconic(over):
        return False
    if u32.GetWindowLongW(over, -20) & (_TRANSPARENT | _LAYERED | _NO_BITMAP):
        return False
    if u32.GetWindowRgnBox(over, ctypes.byref(_Rect())):          # not a rectangle
        return False
    cloaked = ctypes.c_int()
    if dwm.DwmGetWindowAttribute(over, _CLOAKED, ctypes.byref(cloaked), 4) == 0 and cloaked.value:
        return False
    a, b = _frame(dwm, over), _frame(dwm, hwnd)
    if not a or not b or a.left > b.left or a.top > b.top or a.right < b.right or a.bottom < b.bottom:
        return False
    # above it?  The desktop is "in use" too, and it is under everything
    at, steps = u32.GetWindow(hwnd, 3), 0                         # GW_HWNDPREV
    while at and steps < 2000:
        if at == over:
            return True
        at, steps = u32.GetWindow(at, 3), steps + 1
    return False


class CoverWatch:

    def __init__(self, stop_event, window=lambda: None):
        self._stop = stop_event
        self._window = window
        self._capture = (0.0, False)
        self._hidden = None               # the window whose page is hidden now

    def start(self):
        if sys.platform != "win32" or os.environ.get("DANOVERLAY_DRAW_ALWAYS", "") == "1":
            return
        threading.Thread(target=self._run, daemon=True, name="cover-watch").start()

    def _streaming(self) -> bool:
        at, on = self._capture
        if not at or time.monotonic() - at > CAPTURE_S:
            import platform_compat
            on = any(_CAPTURE.match(n.lower()) for n in platform_compat.running_process_names())
            self._capture = (time.monotonic(), on)
        return on

    @staticmethod
    def _set_visible(window, on: bool) -> bool:
        try:
            from System import Func, Type

            def switch():
                window.native.browser.webview.Visible = on

            window.native.Invoke(Func[Type](switch))
            return True
        except Exception as exc:  # noqa: BLE001  the window is closing, or not ready yet
            logger.debug("cover_watch: %s", exc)
            return False

    def _run(self):
        try:
            u32, dwm = _apis()
        except (OSError, AttributeError) as exc:
            logger.debug("cover_watch: not available: %s", exc)
            return
        seen_covered = False
        while not self._stop.wait(COVERED_S if self._hidden is not None else SEEN_S):
            window = self._window()
            if window is not self._hidden:
                if self._hidden is not None:      # closed, or another one
                    self._hidden = None
                if window is None:
                    seen_covered = False
                    continue
            try:
                hwnd = window.native.Handle.ToInt64()
                now = covered(u32, dwm, hwnd)
                if now and not u32.IsIconic(hwnd) and self._streaming():
                    now = False
            except Exception as exc:  # noqa: BLE001
                logger.debug("cover_watch: %s", exc)
                continue
            if self._hidden is None:
                if now and seen_covered and self._set_visible(window, False):      # for a second at least
                    self._hidden = window
                seen_covered = now
            elif not now and self._set_visible(window, True):
                self._hidden, seen_covered = None, False
