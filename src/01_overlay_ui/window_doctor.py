# window_doctor.py — the window is never left black (Windows).
#
# The window is WebView2, Microsoft's viewer, and there are computers where it does
# not start or does not draw: the frame opens and stays black, without a word.
#
#   - Two programs cannot share a WebView2 profile with different settings: an older
#     DanOverlay still open (or a piece of it that never closed) kept this one from
#     starting (0x8007139F).  Each way of drawing has a profile of its own now.
#   - With some drivers and systems one way of drawing gives nothing.
#
#   - On others WebView2 takes the order and never answers, not even with an error
#     (Windows 10, one of the testers).
#
# So each window is looked at once it is open, and says what it is doing meanwhile.
# It may also close by itself, or hang and take this window with it, then or later:
# the first is told by WebView2 (_died), the second is seen from outside (_watch).
# A slow computer is not a broken one (it is given time while the viewer works), nor is
# a dark skin (a mark is drawn in the page and looked for).
# If the viewer failed, does not answer, or what it shows is all black, the window
# opens again drawn in the next way, and the one that works is remembered.  The last
# one does not use WebView2 at all: a window of Chrome or Edge without its bars
# (app_window.py).  The setup page has a button for the same, by hand, and what was
# seen stays in window.log, next to the settings.

import ctypes
import json
import logging
import os
import threading
import time
import zlib
from ctypes import wintypes as W
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# The first is the lightest: everything on the processor and one process less.  The
# next leaves WebView2 its own way of doing without a graphics card; the last uses it.
WAYS = {
    "cpu": ("--disable-gpu --disable-gpu-compositing --disable-software-rasterizer --disable-gpu-sandbox "
            "--no-sandbox --in-process-gpu --allow-file-access-from-files"),
    "plain": "--disable-gpu --allow-file-access-from-files",
    "gpu": "--allow-file-access-from-files",
}
BROWSER = "browser"   # not WebView2
ORDER = tuple(WAYS) + (BROWSER,)

# How long WebView2 has to answer: the first time;  a way that had already worked here,
# and the most that any has while its processes are still working (a slow computer);
# and the ones tried after the first gave nothing
START_S, KNOWN_S, NEXT_S = 20.0, 60.0, 12.0
STILL_S = 6.0        # without doing anything for this long, it is not starting
SAY_S = 2.5          # and by then the window says something
BLACK_S = 7.0        # seen and black for this long
LOOK_S = 1.0
DARK = 26            # of 255: a pixel over this is something drawn
# The window does not answer (Windows says so after 5 s): looks, one a second, with its
# viewer doing nothing;  and with it working
HUNG_IDLE, HUNG_BUSY = 5, 25

_folder_is_ours = True          # not set by the person


# ── how it is drawn ──────────────────────────────────────────────────────────

def current_way() -> str:
    import platform_compat
    prefs = platform_compat.load_prefs()
    way = prefs.get("window_draw")
    if way == BROWSER and prefs.get("window_draw_for") != platform_compat.APP_VERSION:
        return ORDER[0]                  # a new version, or a repaired WebView2: another chance
    return way if way in ORDER else ORDER[0]


def _remember(way: str) -> None:
    import platform_compat
    prefs = platform_compat.load_prefs()
    if prefs.get("window_draw") != way or prefs.get("window_draw_for") != platform_compat.APP_VERSION:
        try:
            platform_compat.save_prefs(window_draw=way, window_draw_for=platform_compat.APP_VERSION)
        except OSError as exc:
            logger.warning("the way of drawing the window could not be saved: %s", exc)


def next_way(way: str) -> str:
    return ORDER[(ORDER.index(way) + 1) % len(ORDER)] if way in ORDER else ORDER[0]


def prepare(way: str) -> None:
    """WebView2 reads both from the environment when a window is created."""
    global _folder_is_ours
    args = WAYS[way]
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = args
    if os.environ.get("WEBVIEW2_USER_DATA_FOLDER") and not os.environ.get("DANOVERLAY_WV2_OURS"):
        _folder_is_ours = False
        return
    name = "WebView2-%s-%08x" % (way, zlib.crc32(args.encode()))         # other settings, another profile
    if os.environ.get("DANOVERLAY_ALLOW_MULTI", "").strip() == "1":
        import tempfile
        folder = Path(tempfile.gettempdir()) / ("DanOverlay_WV2_%d" % os.getpid()) / name
    else:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if not base:
            return
        folder = Path(base) / "DanOverlay" / name
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    os.environ["WEBVIEW2_USER_DATA_FOLDER"] = str(folder)
    os.environ["DANOVERLAY_WV2_OURS"] = "1"


def drop_old_profile() -> None:
    """The profile that older versions shared (some 30 MB), unless one is using it."""
    base = os.environ.get("LOCALAPPDATA")
    if not base or not _folder_is_ours or os.environ.get("DANOVERLAY_ALLOW_MULTI", "") == "1":
        return
    old, gone = Path(base) / "DanOverlay" / "WebView2", Path(base) / "DanOverlay" / "WebView2.old"
    try:
        import shutil
        if old.is_dir():
            os.replace(old, gone)                 # not possible while it is in use
        if gone.is_dir():
            shutil.rmtree(gone, ignore_errors=True)
    except OSError:
        pass


# ── did the viewer start? ────────────────────────────────────────────────────

def listen() -> None:
    """What pywebview does not look after: that WebView2 failed, closed or hung."""
    try:
        from webview.platforms import edgechromium
    except Exception as exc:  # noqa: BLE001
        logger.debug("window_doctor: %s", exc)
        return
    cls = edgechromium.EdgeChrome
    if getattr(cls, "_dan_listens", False):
        return
    init, ready, clear = cls.__init__, cls.on_webview_ready, cls.clear_user_data

    def __init__(self, *args, **kwargs):
        import System.Windows.Forms as Forms
        self.dan_dead, self.dan_error = threading.Event(), ""
        Forms.Application.ThreadException += _net_error        # one for each window's thread
        init(self, *args, **kwargs)

    def on_webview_ready(self, sender, args):
        if not args.IsSuccess:           # told to the person only if no other way works
            self.dan_error = str(args.InitializationException).strip()
            self.dan_started = False
            logger.info("WebView2 did not start: %s", self.dan_error)
            return None
        self.dan_started = True
        try:
            sender.CoreWebView2.ProcessFailed += lambda _core, what: _process_failed(self, what)
        except Exception as exc:  # noqa: BLE001
            logger.debug("window_doctor: %s", exc)
        return ready(self, sender, args)

    # pywebview asks the viewer which process it is and looks for it: with none, or one
    # that is gone, that was an error in the middle of closing, and nothing came after
    def clear_user_data(self):
        try:
            if not self.dan_dead.is_set() and self.webview.CoreWebView2 is not None:
                return clear(self)
        except Exception as exc:  # noqa: BLE001
            logger.info("the viewer was gone when its window closed: %s", str(exc).strip().splitlines()[0])
        try:
            self.webview.Dispose()
        except Exception as exc:  # noqa: BLE001
            logger.debug("window_doctor: %s", exc)
        return None

    # pywebview's waits for the page's answer for ever: a viewer that closed with one
    # pending would leave the thread that brings the game's news waiting too
    def evaluate_js(self, script, parse_json):
        from System import Action, Func, Object, String
        from System.Threading.Tasks import Task
        done, out = threading.Event(), []

        def answered(task):
            try:
                value = json.loads(task.Result)
                if parse_json and value is not None:
                    try:
                        value = json.loads(value)
                    except Exception:  # noqa: BLE001  it is not JSON: as it is
                        pass
                out.append(value)
            except Exception as exc:  # noqa: BLE001
                logger.debug("window_doctor: no answer from the page: %s", exc)
            finally:
                done.set()

        if self.dan_dead.is_set():
            return None
        try:
            self.webview.Invoke(Func[Object](lambda: self.webview.ExecuteScriptAsync(script).ContinueWith(
                Action[Task[String]](answered), self.syncContextTaskScheduler)))
        except Exception:  # noqa: BLE001
            if not self.dan_dead.is_set():
                edgechromium.logger.exception("Error occurred in script")
            return None
        while not done.wait(1.0):
            if self.dan_dead.is_set() or self.webview.IsDisposed:
                break
        return out[0] if out else None

    cls.__init__ = __init__
    cls.on_webview_ready = on_webview_ready
    cls.clear_user_data = clear_user_data
    cls.evaluate_js = evaluate_js
    cls._dan_listens = True


def _net_error(_sender, args) -> None:
    """.NET's own dialog (Continue / Quit) stops everything behind it until somebody
    answers: here it goes to the error report and the window goes on."""
    logger.error("in the window: %s", args.Exception)


def _process_failed(browser, what) -> None:
    kind = str(what.ProcessFailedKind)
    try:
        kind += ", %s, code %d" % (what.Reason, what.ExitCode)
    except Exception:  # noqa: BLE001  an older WebView2 does not tell
        pass
    logger.info("WebView2: %s", kind)
    if kind.startswith(("BrowserProcessExited", "RenderProcessExited")):      # the others come back alone
        browser.dan_error = browser.dan_error or "WebView2 closed by itself (%s)" % kind
        browser.dan_dead.set()


# ── is something drawn? ──────────────────────────────────────────────────────

def _pixels(hwnd: int, from_screen: bool) -> bytes:
    """The inside of the window, small, as BGRX bytes; b"" if it cannot be read."""
    u32, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    h, i, u = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
    for lib, name, args, res in (
            (u32, "GetClientRect", [h, ctypes.POINTER(W.RECT)], i), (u32, "ClientToScreen", [h, ctypes.POINTER(W.POINT)], i),
            (u32, "GetDC", [h], h), (u32, "ReleaseDC", [h, h], i), (u32, "PrintWindow", [h, h, u], i),
            (gdi, "CreateCompatibleDC", [h], h), (gdi, "CreateCompatibleBitmap", [h, i, i], h), (gdi, "SelectObject", [h, h], h),
            (gdi, "BitBlt", [h, i, i, i, i, h, i, i, ctypes.c_ulong], i), (gdi, "GetBitmapBits", [h, ctypes.c_long, h], ctypes.c_long),
            (gdi, "DeleteObject", [h], i), (gdi, "DeleteDC", [h], i)):
        fn = getattr(lib, name)
        fn.argtypes, fn.restype = args, res
    r = W.RECT()
    if not u32.GetClientRect(hwnd, ctypes.byref(r)) or r.right < 20 or r.bottom < 20:
        return b""
    w, hh = r.right, r.bottom
    screen = u32.GetDC(None)
    dc = gdi.CreateCompatibleDC(screen)
    bmp = gdi.CreateCompatibleBitmap(screen, w, hh)
    try:
        old = gdi.SelectObject(dc, bmp)
        if from_screen:
            at = W.POINT(0, 0)
            u32.ClientToScreen(hwnd, ctypes.byref(at))
            done = gdi.BitBlt(dc, 0, 0, w, hh, screen, at.x, at.y, 0x00CC0020)       # SRCCOPY
        else:
            done = u32.PrintWindow(hwnd, dc, 3)                # its inside, whoever draws it
        gdi.SelectObject(dc, old)
        if not done:
            return b""
        buf = ctypes.create_string_buffer(w * hh * 4)
        got = gdi.GetBitmapBits(bmp, len(buf), buf)
        return buf.raw[:got]
    finally:
        gdi.DeleteObject(bmp)
        gdi.DeleteDC(dc)
        u32.ReleaseDC(None, screen)


def black(hwnd: int) -> bool | None:
    """Is all of it black, asked to the window and on the screen?  None: not known."""
    seen = False
    for from_screen in (False, True):
        px = _pixels(hwnd, from_screen)
        if not px:
            continue
        seen = True
        if max(px[0::4]) > DARK or max(px[1::4]) > DARK or max(px[2::4]) > DARK:
            return False
    return True if seen else None


MARK = ("(()=>{let m=document.getElementById('danMark');if(%s){if(!m){m=document.createElement('i');m.id='danMark';"
        "m.style.cssText='position:fixed;left:4px;top:4px;width:6px;height:6px;border-radius:3px;background:#8a93a6;"
        "z-index:2147483647';document.documentElement.append(m)}}else if(m)m.remove()})()")


def _mark(window, on: bool) -> None:
    from System import Func, Type
    window.native.Invoke(Func[Type](
        lambda: window.native.browser.webview.ExecuteScriptAsync(MARK % ("true" if on else "false")) and None))


def _only_dark(window, hwnd: int) -> bool:
    """All black, but because there is nothing to show yet: a dot drawn in the page is seen."""
    try:
        _mark(window, True)
        for _look in range(4):
            time.sleep(0.5)
            if black(hwnd) is False:
                return True
        return False
    finally:
        _mark(window, False)


# ── is it starting, only slowly? ─────────────────────────────────────────────

def _viewer_pids() -> set[int]:
    """The WebView2 processes of this program: its browser, and what that one opens."""
    import platform_compat
    ours = {os.getpid()}
    rows = platform_compat.win32_processes() or []
    for _level in range(3):
        ours |= {pid for name, pid, parent in rows if parent in ours and name == "msedgewebview2.exe"}
    return ours - {os.getpid()}


def _kernel32():
    k32 = ctypes.WinDLL("kernel32")
    k32.OpenProcess.argtypes, k32.OpenProcess.restype = [W.DWORD, W.BOOL, W.DWORD], W.HANDLE
    k32.GetProcessTimes.argtypes = [W.HANDLE] + [ctypes.POINTER(W.FILETIME)] * 4
    k32.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
    k32.CloseHandle.argtypes = [W.HANDLE]
    return k32


def _viewer_work() -> tuple[int, float]:
    """How many WebView2 processes this program has, and the processor time they used (s)."""
    count, total, k32 = 0, 0.0, _kernel32()
    for pid in _viewer_pids():
        count += 1
        handle = k32.OpenProcess(0x1000, False, pid)          # only to ask for its times
        if not handle:
            continue
        t = [W.FILETIME() for _ in range(4)]
        if k32.GetProcessTimes(handle, *map(ctypes.byref, t)):
            total += sum((x.dwHighDateTime << 32) + x.dwLowDateTime for x in t[2:]) / 1e7
        k32.CloseHandle(handle)
    return count, total


def _close_viewer() -> None:
    k32 = _kernel32()
    for pid in _viewer_pids():
        handle = k32.OpenProcess(0x0001, False, pid)
        if handle:
            k32.TerminateProcess(handle, 1)
            k32.CloseHandle(handle)


def _starts(window, here, patience: float, tried: bool):
    """Waits for WebView2's answer.  (True, False or None if there was none, words were put)"""
    t0 = moved = checked = time.monotonic()
    work, said = (0, 0.0), False
    while here():
        time.sleep(0.2)
        browser = getattr(window.native, "browser", None)
        started = getattr(browser, "dan_started", None)
        if started is None and browser is not None and browser.dan_dead.is_set():
            started = False
        if started is not None:
            return started, said
        now = time.monotonic()
        if not said and now - t0 > SAY_S:
            said = True
            _say(window, "This computer's WebView2 did not work that way.\nTrying another one…" if tried
                 else "Opening the window…")
        if said and now - checked >= 1.0:
            checked, new = now, _viewer_work()
            if new[0] != work[0] or new[1] - work[1] > 0.03:
                work, moved = new, now
        if now - t0 >= KNOWN_S or (now - t0 >= patience and now - moved >= STILL_S):
            break
    return None, said


# ── the visit ────────────────────────────────────────────────────────────────

def visit(session, window, way: str) -> None:
    threading.Thread(target=_visit, args=(session, window, way), daemon=True, name="window-doctor").start()
    threading.Thread(target=_watch, args=(window, way), daemon=True, name="window-watch").start()


def _watch(window, way) -> None:
    """A viewer that hangs takes this window with it, and whoever asks it anything
    (_visit too): neither closes nor answers.  This one only looks from outside, and
    closes the hung viewer; the window is free again and _visit opens another.
    Looks are counted, not seconds: the computer may have been asleep."""
    u32 = ctypes.WinDLL("user32")
    u32.IsWindow.argtypes = u32.IsHungAppWindow.argtypes = [W.HWND]
    for _look in range(300):                 # this starts before the window is made
        browser = getattr(window.native, "browser", None)
        if browser is not None:
            break
        time.sleep(0.2)
    else:
        return
    try:
        hwnd = window.native.Handle.ToInt64()
    except Exception as exc:  # noqa: BLE001  it closed already
        logger.debug("window_doctor: %s", exc)
        return
    idle = busy = 0
    work = None
    while u32.IsWindow(hwnd):
        time.sleep(LOOK_S)
        if not u32.IsHungAppWindow(hwnd):
            idle = busy = 0
            work = None
            continue
        new = _viewer_work()
        still = work is not None and new[0] == work[0] and new[1] - work[1] <= 0.03
        work = new
        idle, busy = idle + 1 if still else 0, busy + 1
        if not new[0] or (idle < HUNG_IDLE and busy < HUNG_BUSY):       # without a viewer it is not its fault
            continue
        logger.info("the window hangs with its viewer (%s): the viewer is closed", way)
        browser.dan_hung = True
        browser.dan_error = "WebView2 stopped answering (its processes: %d, %.1f s of work)" % new
        after = next_way(way)            # should the person have to end the program first
        import platform_compat
        try:
            platform_compat.save_prefs(window_draw=after, window_draw_for=platform_compat.APP_VERSION if after == BROWSER else "")
        except OSError:
            pass
        _close_viewer()
        browser.dan_dead.set()
        return


def _visible(window) -> bool | None:
    """Its page is to be seen: not minimised, nor put to sleep by cover_watch."""
    from System import Func, Type
    out = []
    window.native.Invoke(Func[Type](lambda: out.append(
        bool(window.native.browser.webview.Visible) and int(window.native.WindowState) != 1)))
    return out[0] if out else None


def _say(window, text: str | None) -> None:
    """Words in the window while there is no page in it; None: away with them."""
    from System import Func, Type

    def write():
        import System.Windows.Forms as Forms
        from System.Drawing import Color, ContentAlignment, Font
        form = window.native
        label = getattr(window, "dan_label", None)
        if text is None:
            if label is not None:
                window.dan_label = None
                form.Controls.Remove(label)
                label.Dispose()
            return
        if label is None:
            label = window.dan_label = Forms.Label()
            label.Dock = Forms.DockStyle.Fill
            label.BackColor, label.ForeColor = Color.FromArgb(5, 10, 24), Color.FromArgb(214, 222, 238)
            label.TextAlign, label.Font = ContentAlignment.MiddleCenter, Font("Segoe UI", 10.5)
            form.Controls.Add(label)
            label.BringToFront()
        label.Text = text

    try:
        window.native.Invoke(Func[Type](write))
    except Exception as exc:  # noqa: BLE001  it is closing
        logger.debug("window_doctor: %s", exc)


def _visit(session, window, way):
    here = lambda: session._window is window and not session.hiding_window  # noqa: E731
    import platform_compat
    tried = session.runtime.get("window_ways") or []
    prefs = platform_compat.load_prefs()
    known = prefs.get("window_draw_for") and prefs.get("window_draw") == way
    patience = NEXT_S if tried else KNOWN_S if known else START_S
    worked = False
    try:
        t0 = time.monotonic()
        started, said = _starts(window, here, patience, bool(tried))
        if not here():
            return
        browser = window.native.browser
        if not started:
            error = browser.dan_error if started is False else ""
            why = "WebView2 did not start: " + error if error else "WebView2 did not answer in %d s (its processes: %d, %.1f s of work)" % (
                (time.monotonic() - t0,) + _viewer_work())
            return _again(session, window, way, why, no_runtime="compatible Webview2 Runtime" in error)
        if said:
            _say(window, None)
        since = None
        while here():
            if browser.dan_dead.wait(LOOK_S):
                return _died(session, window, way, worked)
            if worked or not here():
                continue
            if not _visible(window):
                since = None
                continue
            now = black(window.native.Handle.ToInt64())
            if now is None:
                worked = True            # it cannot be known: only whether it dies
                continue
            since = since or time.monotonic()
            if now and time.monotonic() - since >= BLACK_S:
                if _only_dark(window, window.native.Handle.ToInt64()):
                    now = False
                elif browser.dan_dead.is_set():
                    continue
                elif _visible(window):
                    return _again(session, window, way, "the page is there and the window is black")
                else:
                    since = None
                    continue
            if not now:
                worked = True
                note("%s: it works (%.1f s)" % (way, time.monotonic() - t0))
                _remember(way)
                session.runtime.pop("window_ways", None)
                drop_old_profile()
    except Exception as exc:  # noqa: BLE001  the window is closing, or its viewer just did
        logger.debug("window_doctor: %s", exc)
        browser = getattr(window.native, "browser", None)
        if browser is not None and browser.dan_dead.wait(3.0) and here():
            _died(session, window, way, worked)


def _died(session, window, way, worked):
    """The viewer closed by itself, or hung and was closed.  Once may be an accident: the
    window comes back the same.  Twice, hung, or without having drawn: another way."""
    # a new window may take the keys from the game: not in the middle of a play
    while worked and session.in_a_play:
        time.sleep(0.5)
    if session._window is not window or session.hiding_window:
        return
    browser, deaths = window.native.browser, session.runtime.setdefault("window_deaths", {})
    deaths[way] = deaths.get(way, 0) + 1
    why = browser.dan_error or "WebView2 closed by itself"
    if worked and deaths[way] == 1 and not getattr(browser, "dan_hung", False):
        note("%s: %s; it opens again the same" % (way, why.strip().splitlines()[0]))
        session.runtime["window_way"] = way
        _keep_pin(session, window)
        session.reopen_window()
        return
    bad = session.runtime.setdefault("window_bad", [])       # not to be tried again in this run
    if way not in bad:
        bad.append(way)
    _keep_pin(session, window)
    _again(session, window, way, why)


def _keep_pin(session, window) -> None:
    """Pinned over the game (Tab): the next window too."""
    try:
        u32 = ctypes.WinDLL("user32")
        u32.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]
        if u32.GetWindowLongW(window.native.Handle.ToInt64(), -20) & 0x8:
            session.runtime["window_pinned"] = True
    except Exception as exc:  # noqa: BLE001
        logger.debug("window_doctor: %s", exc)


def _again(session, window, way, why, no_runtime=False):
    tried = session.runtime.setdefault("window_ways", [])
    if way not in tried:
        tried.append(way)
    bad = session.runtime.get("window_bad") or []
    left = [BROWSER] if no_runtime else [w for w in ORDER if w not in tried and w not in bad]
    note("%s: %s" % (way, why.strip().splitlines()[0]), first=len(tried) == 1 and not session.runtime.get("window_deaths"))
    logger.info("%s (%s): it opens again, as %s", why, way, left[0] if left else "nothing else")
    if left:
        session.runtime["window_way"] = left[0]
        session.reopen_window()


def browser_ends(session, shown: bool) -> None:
    """The window without WebView2 opened, or not even that one did."""
    tried = session.runtime.pop("window_ways", None)
    note("%s: %s" % (BROWSER, "it opened" if shown else "no Chrome, Edge, Brave or Vivaldi could open it"))
    if shown:
        _remember(BROWSER)
    if tried or not shown:                # once, with what a report needs
        import error_report
        error_report.record("The window does not work with this computer's WebView2" +
                            ("; it opens with your browser now" if shown else ""), log_text())


# ── what was seen ────────────────────────────────────────────────────────────

def _log_path() -> Path:
    import platform_compat
    return platform_compat.settings_dir() / "window.log"


def note(text: str, first: bool = False) -> None:
    """window.log: short, begun again with each trouble, and told in the reports."""
    path = _log_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fresh = first or not path.is_file() or path.stat().st_size > 20_000
        with open(path, "w" if fresh else "a", encoding="utf-8") as fh:
            if fresh:
                fh.write(system() + "\n\n")
            fh.write("%s  %s\n" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def log_text() -> str:
    try:
        return _log_path().read_text(encoding="utf-8")
    except OSError:
        return system()


def _registry(hive, path, name=None):
    import winreg
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view) as key:
                if name is not None:
                    return str(winreg.QueryValueEx(key, name)[0])
                return {winreg.EnumValue(key, k)[0]: str(winreg.EnumValue(key, k)[1])[:120] for k in range(winreg.QueryInfoKey(key)[1])}
        except OSError:
            continue
    return None


def system() -> str:
    """The computer, as far as WebView2 is concerned."""
    import platform
    import winreg
    LM, CU = winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER
    out = ["Windows: %s (%s)" % (platform.platform(), _registry(LM, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "DisplayVersion") or "?")]
    client = r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    out.append("WebView2 installed: %s (all users), %s (this user)" % (_registry(LM, client, "pv"), _registry(CU, client, "pv")))
    try:
        import overlay_host
        out.append("WebView2 found in: %s" % overlay_host._find_webview2_runtime())
    except Exception as exc:  # noqa: BLE001
        out.append("WebView2 found in: ? (%s)" % exc)
    try:
        from Microsoft.Web.WebView2.Core import CoreWebView2Environment
        out.append("WebView2 answers: %s" % CoreWebView2Environment.GetAvailableBrowserVersionString(None))
    except Exception as exc:  # noqa: BLE001
        out.append("WebView2 answers: no (%s)" % str(exc).splitlines()[0][:160])
    # what "tweaked" Windows and some antivirus leave behind
    out.append("blocked by the system: %s" % (_registry(LM, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\msedgewebview2.exe") or "no"))
    out.append("policies: %s" % (_registry(LM, r"SOFTWARE\Policies\Microsoft\Edge\WebView2") or _registry(LM, r"SOFTWARE\Policies\Microsoft\Edge") or "none"))
    try:
        out.append("as administrator: %s" % bool(ctypes.windll.shell32.IsUserAnAdmin()))
        import platform_compat
        out.append("WebView2 programs running now: %s" % ("yes" if "msedgewebview2.exe" in platform_compat.running_process_names() else "none"))
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(out)
