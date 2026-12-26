# osu_clients.py — osu! stable and lazer open at the same time: which one counts.
#
# tosu only sends one game.  On Windows it is the one in use, so going from one to
# the other changed the map in the window and in OBS.  They keep to the game that was
# opened first, and go to the other one when it is closed.
#
# Two exceptions:
#   - with DanOverlay inside the game (tosu's own overlay) the game in use is always
#     the right one;
#   - on Linux tosu does not know which game is in use: it already sends the first
#     one until it is closed, and holding anything back would only show nothing.

import logging
import sys
import time

logger = logging.getLogger(__name__)

_CHECK_S = 1.0


def _opened() -> dict:
    """{"stable": when it was opened, "lazer": ...} of the ones running now.
    As tosu tells them apart: both are osu!.exe, and lazer is the 64-bit one."""
    import ctypes
    from ctypes import wintypes as wt

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("pid", wt.DWORD), ("heap", ctypes.c_size_t),
                    ("module", wt.DWORD), ("threads", wt.DWORD), ("parent", wt.DWORD), ("priority", wt.LONG),
                    ("flags", wt.DWORD), ("exe", wt.WCHAR * 260)]

    k32 = ctypes.WinDLL("kernel32")
    for name, res, args in (("CreateToolhelp32Snapshot", wt.HANDLE, [wt.DWORD, wt.DWORD]),
                            ("Process32FirstW", wt.BOOL, [wt.HANDLE, ctypes.POINTER(Entry)]),
                            ("Process32NextW", wt.BOOL, [wt.HANDLE, ctypes.POINTER(Entry)]),
                            ("OpenProcess", wt.HANDLE, [wt.DWORD, wt.BOOL, wt.DWORD]),
                            ("IsWow64Process", wt.BOOL, [wt.HANDLE, ctypes.POINTER(wt.BOOL)]),
                            ("GetProcessTimes", wt.BOOL, [wt.HANDLE] + [ctypes.POINTER(ctypes.c_uint64)] * 4),
                            ("CloseHandle", wt.BOOL, [wt.HANDLE])):
        fn = getattr(k32, name)
        fn.restype, fn.argtypes = res, args
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return {}
    pids, entry = [], Entry()
    entry.dwSize = ctypes.sizeof(Entry)
    try:
        more = k32.Process32FirstW(snap, ctypes.byref(entry))
        while more:
            if entry.exe.lower() in ("osu!.exe", "osulazer.exe"):
                pids.append(entry.pid)
            more = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    out = {}
    for pid in pids:
        handle = k32.OpenProcess(0x1000, False, pid)        # QUERY_LIMITED_INFORMATION
        if not handle:
            continue
        try:
            is32, times = wt.BOOL(), [ctypes.c_uint64() for _ in range(4)]
            if k32.IsWow64Process(handle, ctypes.byref(is32)) and k32.GetProcessTimes(handle, *map(ctypes.byref, times)):
                client = "stable" if is32.value else "lazer"
                out[client] = min(out.get(client, times[0].value), times[0].value)
        finally:
            k32.CloseHandle(handle)
    return out


class FirstOpened:
    """takes(client): is this message of tosu's, about that game, to be shown?

    `in_game()`: DanOverlay is open inside the game."""

    def __init__(self, in_game=lambda: False, opened=None):
        self._in_game = in_game
        self._opened = opened or (_opened if sys.platform == "win32" else None)
        self.shown = ""
        self._seen = (0.0, {})

    def _running(self) -> dict:
        at, games = self._seen
        if not at or time.monotonic() - at >= _CHECK_S:
            try:
                games = self._opened()
            except Exception:  # noqa: BLE001  then it is as before: what tosu sends
                logger.debug("osu_clients: games not read", exc_info=True)
                games = {}
            self._seen = (time.monotonic(), games)
        return games

    def takes(self, client) -> bool:
        client = str(client or "").lower()
        if not client or client == self.shown:
            return True
        # the processes are only looked at while tosu sends another game
        if self.shown and self._opened is not None and not self._in_game():
            games = self._running()
            if client in games and games.get(self.shown, float("inf")) < games[client]:
                return False
        if self.shown:
            logger.info("osu! %s -> %s", self.shown, client)
        self.shown = client
        self._seen = (0.0, {})
        return True
