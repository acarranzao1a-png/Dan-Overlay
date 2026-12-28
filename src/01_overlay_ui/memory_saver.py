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

logger = logging.getLogger(__name__)

QUIET_S = 12.0       # since the last map or analysis, for the window's browser
OWN_QUIET_S = 5.0    # for the program itself: giving it back costs a few milliseconds
CHECK_S = 2.0
GROWN_MB = 8.0       # over what it had after the last time: it is given back again
BUSY_MB, BUSY_EVERY_S = 60.0, 6.0      # going through songs (Windows): the most it may keep


_MADV_PAGEOUT = 21       # Linux 5.4+
_STEP, _PAUSE_S = 2**20, 0.01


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


def _page_out_self(libc, gently=False) -> bool:
    """The Linux counterpart of emptying the working set.  It only moves pages:
    what is touched again comes back by itself.  Gently, for a process that is
    drawing: a little at a time, or the picture stands still for 0.3 s."""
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
        step = _STEP if gently else end - start
        for at in range(start, end, step):
            done = libc.madvise(at, min(step, end - at), _MADV_PAGEOUT) == 0 or done
            if gently and end - start >= 262144:
                time.sleep(_PAUSE_S)
    return done


def trim_process(pid: int | None = None, gently: bool = False) -> bool:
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
            _page_out_self(libc, gently)
            return True
    except (OSError, AttributeError, ValueError) as exc:
        logger.debug("memory_saver: not available: %s", exc)
    return False


def _reclaim_window() -> bool:
    """Linux: the window's browser runs in processes that only the kernel can page
    out.  A program started from the menu has a control group of its own (systemd),
    and there the kernel takes what is asked for, starting with what was used least.
    Not all of it: what is being drawn stays.  Nothing when others share the
    group (a terminal) or without a quick swap."""
    wish = os.environ.get("DANOVERLAY_PAGE_OUT", "")
    if wish == "0" or not (wish == "1" or _swap_is_quick()):
        return False
    try:
        with open("/proc/self/cgroup", encoding="ascii") as fh:
            group = next(line for line in fh.read().splitlines() if line.startswith("0::"))[3:]
        folder = "/sys/fs/cgroup" + group.rstrip("/")
        with open(folder + "/cgroup.procs", encoding="ascii") as fh:
            members = {int(x) for x in fh.read().split()}
        parents = {}
        for pid in members:
            with open("/proc/%d/stat" % pid, encoding="utf-8", errors="replace") as fh:
                parents[pid] = int(fh.read().rsplit(")", 1)[1].split()[1])
        # the program, its loader (one-file) and what they started; nobody else's
        ours, grown = {os.getpid()}, True
        if getattr(sys, "frozen", False):
            ours.add(os.getppid())
        while grown:
            more = {p for p, parent in parents.items() if parent in ours} - ours
            grown = bool(more)
            ours |= more
        if not members or members - ours:
            return False
        with open(folder + "/memory.current", encoding="ascii") as fh:
            most = int(fh.read()) * 4 // 5
        gate = os.open(folder + "/memory.reclaim", os.O_WRONLY)
        try:
            for _ in range(most // _STEP):          # little by little, as above
                os.write(gate, b"%d" % _STEP)
                time.sleep(_PAUSE_S)
        finally:
            os.close(gate)
        return True
    except BlockingIOError:
        return True                 # it had no more to give
    except (OSError, ValueError, IndexError, StopIteration) as exc:
        logger.debug("memory_saver: the window's group was left alone: %s", exc)
        return False


def trim_webview(window) -> bool:
    """WebView2's own low-memory level: scripts, timers and drawing go on as
    before, its caches are dropped.  Asked again after each busy moment."""
    if window is not None and hasattr(window, "trim"):       # Linux (app_window.py)
        window.trim()
        return _reclaim_window()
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


def resident_mb() -> float:
    """What this process holds in RAM now; 0 when the system does not say."""
    try:
        if sys.platform == "win32":
            class Counters(ctypes.Structure):
                _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32), ("peak", ctypes.c_size_t),
                            ("now", ctypes.c_size_t), ("rest", ctypes.c_size_t * 6)]
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
            c = Counters(cb=ctypes.sizeof(Counters))
            ok = k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
            return c.now / 2**20 if ok else 0.0
        with open("/proc/self/statm", encoding="ascii") as fh:
            return int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    except (OSError, AttributeError, ValueError, IndexError):
        return 0.0


class MemorySaver:
    """Trims after every busy moment: at start, and after the last of a series
    of maps.  In the middle of browsing songs, only the program and only when it
    has grown a lot; never the window's browser.

    What comes back later with no map in between (a play, the setup page, the
    window being closed) is given back too: it used to stay until the next map.
    At most once a minute, and half as often each time that it returns."""

    def __init__(self, event_bus, stop_event, window=lambda: None):
        # (here: the Linux window, a process of its own, uses this file without them)
        from events import ANALYSIS_COMPLETE, ANALYSIS_EXTRAS, ANALYSIS_STARTED, AUDIO_ENVELOPE, MAP_CHANGED
        self._window = window
        self._stop = stop_event
        self._busy_at = time.monotonic()
        self._due = self._web_due = True
        self._low = 0.0             # what is left after a trim (0: not looked at yet)
        self._again_at = self._wait = self._busy_trim_at = 0.0
        self._settled = False       # the modules and the engine are out of gc's way
        for event in (MAP_CHANGED, ANALYSIS_STARTED, ANALYSIS_COMPLETE, ANALYSIS_EXTRAS, AUDIO_ENVELOPE):
            event_bus.subscribe(event, self._on_busy)

    def again(self):
        """Something big just ended (the window closed): trim once it is quiet."""
        self._on_busy()

    def _on_busy(self, _data=None):
        self._busy_at = time.monotonic()
        self._due = self._web_due = True

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="memory-saver").start()

    def _run(self):
        while not self._stop.wait(CHECK_S):
            quiet = time.monotonic() - self._busy_at
            if self._due and quiet >= OWN_QUIET_S:
                self._due = False
                self._wait = 60.0
                self._again_at = time.monotonic() + self._wait
                self._trim()
            elif not self._due:
                self._look()
            elif (sys.platform == "win32" and time.monotonic() - self._busy_trim_at >= BUSY_EVERY_S
                    and resident_mb() > BUSY_MB):
                # Song after song it only grew, up to 125 MB.  This takes 5 ms and the next dan
                # is as fast; not on Linux, where it would be written to the swap each time
                self._busy_trim_at = time.monotonic()
                trim_process()
            if self._web_due and quiet >= QUIET_S:
                self._web_due = False
                trim_webview(self._window())

    def _trim(self):
        gc.collect()
        if not self._settled:
            # What is loaded by now stays for good.  Left to gc, each of its rounds
            # walks through all of it and brings those pages back
            self._settled = True
            gc.freeze()
        trim_process()
        self._low = 0.0

    def _look(self):
        """Has it grown since the last trim, with no map in between?"""
        now = resident_mb()
        if not self._low:
            self._low = now         # (seconds after it: what it really uses has come back)
        elif now > self._low + GROWN_MB and time.monotonic() >= self._again_at:
            self._wait *= 2
            self._again_at = time.monotonic() + self._wait
            self._trim()
