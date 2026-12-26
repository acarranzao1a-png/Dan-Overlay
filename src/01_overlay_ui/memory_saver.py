# memory_saver.py — gives back the memory that is only used now and then.
#
# Starting up and analysing a map touch a lot of memory that is not needed while
# someone plays: import-time code, the engine's work buffers, .NET's start-up, the
# page's scripts.  It stays resident for nothing, next to the game.  Once nothing
# has been analysed for a moment, those pages go back to the system:
#
#   Windows   the process's working set is emptied (what is really in use comes
#             straight back) and WebView2 is told to stay small;
#   Linux     glibc returns its free heap (malloc_trim) and the process pages
#             itself out: code goes back to its file, data to the swap, which on
#             most distributions is compressed RAM (zram).  Without swap only the
#             code leaves.  DANOVERLAY_PAGE_OUT=0 turns it off, 1 forces it.
#
# Nothing is unloaded and no result changes.  Pages needed again are mapped back
# from RAM, unless the system was so short of it that it used them for the game.

import ctypes
import gc
import logging
import os
import sys
import threading
import time

from events import ANALYSIS_COMPLETE, ANALYSIS_EXTRAS, ANALYSIS_STARTED, AUDIO_ENVELOPE, MAP_CHANGED

logger = logging.getLogger(__name__)

QUIET_S = 12.0       # since the last map or analysis
CHECK_S = 3.0


_MADV_PAGEOUT = 21       # Linux 5.4+


def _swap_is_quick() -> bool:
    """Is there swap to come back from at once?  Not a spinning disk, where
    reading it again would show as a pause on the overlay."""
    try:
        with open("/proc/swaps", encoding="ascii", errors="replace") as fh:
            rows = [line.split() for line in fh.read().splitlines()[1:]]
        rows = [r for r in rows if len(r) >= 5 and int(r[2]) - int(r[3]) > 128 * 1024]    # free, in KB
        if not rows:
            return False
        path = max(rows, key=lambda r: int(r[4]))[0]                  # the one used first
        if "zram" in path:
            return True
        info = os.stat(path)
        dev = info.st_rdev or info.st_dev                             # a partition, or a file on one
        block = os.path.realpath("/sys/dev/block/%d:%d" % (os.major(dev), os.minor(dev)))
        for folder in (block, os.path.dirname(block)):
            try:
                with open(os.path.join(folder, "queue", "rotational"), encoding="ascii") as fh:
                    return fh.read().strip() == "0"
            except OSError:
                continue
    except (OSError, ValueError, IndexError) as exc:
        logger.debug("memory_saver: swap unknown: %s", exc)
    return False


def _page_out_self(libc) -> bool:
    """The Linux counterpart of emptying the working set.  It only moves pages:
    what is touched again comes back by itself."""
    wish = os.environ.get("DANOVERLAY_PAGE_OUT", "")
    if wish == "0":
        return False
    data_too = wish == "1" or _swap_is_quick()
    libc.madvise.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    with open("/proc/self/maps", encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    done = False
    for line in lines:
        part = line.split(None, 5)
        name = part[5] if len(part) > 5 else ""
        if name.startswith("[v") or not (data_too or (name.startswith("/") and "w" not in part[1])):
            continue
        start, end = (int(x, 16) for x in part[0].split("-"))
        done = libc.madvise(start, end - start, _MADV_PAGEOUT) == 0 or done
    return done


def trim_process(pid: int | None = None) -> bool:
    """This process, or one of its own (WebView2's), given by its id."""
    try:
        if sys.platform == "win32":
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
            k32.OpenProcess.restype = ctypes.c_void_p
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            k32.K32EmptyWorkingSet.argtypes = [ctypes.c_void_p]
            if pid is None:
                return bool(k32.K32EmptyWorkingSet(k32.GetCurrentProcess()))
            handle = k32.OpenProcess(0x0100 | 0x1000, 0, pid)   # SET_QUOTA, QUERY_LIMITED_INFORMATION
            if not handle:
                return False
            try:
                return bool(k32.K32EmptyWorkingSet(handle))
            finally:
                k32.CloseHandle(handle)
        if sys.platform.startswith("linux"):
            libc = ctypes.CDLL(None)
            if hasattr(libc, "malloc_trim"):          # not in musl
                libc.malloc_trim(0)
            _page_out_self(libc)
            return True
    except (OSError, AttributeError, ValueError) as exc:
        logger.debug("memory_saver: not available: %s", exc)
    return False


def trim_webview(window) -> bool:
    """WebView2's own low-memory level: scripts, timers and drawing go on as
    before, its caches are dropped.  Asked again after each busy moment."""
    if sys.platform != "win32" or window is None:
        return False
    try:
        from System import Func, Type
        helpers: list[int] = []

        def low():
            core = window.native.browser.webview.CoreWebView2
            level = type(core.MemoryUsageTargetLevel)
            core.MemoryUsageTargetLevel = level.Normal
            core.MemoryUsageTargetLevel = level.Low
            # its browser and helper processes, idle nearly all the time
            for info in core.Environment.GetProcessInfos():
                if str(info.Kind) != "Renderer":
                    helpers.append(int(info.ProcessId))

        window.native.Invoke(Func[Type](low))
        for pid in helpers:
            trim_process(pid)
        return True
    except Exception as exc:  # noqa: BLE001  an older runtime, or the window is closing
        logger.debug("memory_saver: WebView2 level not set: %s", exc)
        return False


class MemorySaver:
    """Trims once after every busy moment: at start, and after the last of a
    series of maps.  Never in the middle of browsing songs."""

    def __init__(self, event_bus, stop_event, window=lambda: None):
        self._window = window
        self._stop = stop_event
        self._busy_at = time.monotonic()
        self._due = True
        for event in (MAP_CHANGED, ANALYSIS_STARTED, ANALYSIS_COMPLETE, ANALYSIS_EXTRAS, AUDIO_ENVELOPE):
            event_bus.subscribe(event, self._on_busy)

    def again(self):
        """Something big just ended (the window closed): trim once it is quiet."""
        self._on_busy()

    def _on_busy(self, _data=None):
        self._busy_at = time.monotonic()
        self._due = True

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="memory-saver").start()

    def _run(self):
        while not self._stop.wait(CHECK_S):
            if not self._due or time.monotonic() - self._busy_at < QUIET_S:
                continue
            self._due = False
            gc.collect()
            trim_webview(self._window())
            trim_process()
