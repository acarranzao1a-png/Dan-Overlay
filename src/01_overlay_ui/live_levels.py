# live_levels.py — how hard is what has been played so far (skin 14, Settings > Visual >
# Live Performance > Played part).
#
# The live view adds the accuracy to a dan.  With the whole map's, an easy beginning
# played well said a level that nobody had shown yet.  Here the chart is given to the
# engine cut where the play goes, as if the map ended there: the first point is the dan of
# its first seconds, the last one the dan of the map.  The engine is used as it is.
#
# A page asks for it when a play starts (LEVELS_WANTED).  The points are worked out in
# order, some 0.1 s each, on a thread of the lowest priority, and sent as they come: they
# go well ahead of the play.  In a marathon each song has its own, from its first note.
#
# Before them, in a marathon, "own": the dan of each song alone, as if it were a map (skins
# 14 and 15 add the accuracy of a song to it, and not to the dan of the whole marathon).
# On the 28 songs of 7 marathons that are also maps, both ways agree within 0.03.

import logging
import os
import sys
import tempfile
import threading
import time

from events import LEVELS_WANTED, LIVE_LEVELS, MAP_CHANGED

logger = logging.getLogger(__name__)

POINTS = 24            # for the whole chart
GAP_S = 5.0            # and no closer than this, in the time of the play
MIN_NOTES = 20         # the engine says nothing of fewer
SEND_EVERY = 3         # points
_CACHE_MAX = 6


def cuts(stages, speed=1.0) -> list[list[int]]:
    """For each stage, the song times up to which it is measured."""
    whole = sum(max(1, s["end"] - s["start"]) for s in stages) or 1
    out = []
    for s in stages:
        span = max(1, s["end"] - s["start"])
        n = max(1, min(round(POINTS * span / whole), int(span / (GAP_S * 1000 * (speed or 1)))))
        out.append([round(s["start"] + span * (k + 1) / n) for k in range(n)])
    return out


def _split(path: str) -> tuple[str, list[tuple[int, str]]]:
    """A .osu as what goes before its notes, and the notes by time."""
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()
    head, _, body = text.partition("[HitObjects]")
    notes = []
    for line in body.splitlines():
        part = line.split(",", 3)
        try:
            notes.append((int(float(part[2])), line))
        except (IndexError, ValueError):
            continue
    notes.sort(key=lambda n: n[0])
    return head, notes


def _step_aside() -> None:
    """This thread only gets what the game does not want."""
    try:
        if sys.platform == "win32":
            import ctypes
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentThread.restype = ctypes.c_void_p
            k32.SetThreadPriority.argtypes = [ctypes.c_void_p, ctypes.c_int]
            k32.SetThreadPriority(k32.GetCurrentThread(), -2)        # LOWEST
        else:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 15)
    except (OSError, AttributeError) as exc:
        logger.debug("live_levels: priority: %s", exc)


class LiveLevels:

    def __init__(self, event_bus, engine=lambda: "isor"):
        self._bus = event_bus
        self._engine = engine
        self._lock = threading.Lock()
        self._map = None
        self._job = None                       # key of what is being worked out; the last one: with the points?
        self._cache: dict[tuple, dict] = {}
        event_bus.subscribe(MAP_CHANGED, self._on_map)
        event_bus.subscribe(LEVELS_WANTED, self._on_wanted)

    def _on_map(self, map_info):
        self._map = map_info

    def _key(self, info) -> tuple:
        chart = getattr(info, "chart_id", "") or getattr(info, "version", "") or ""
        return (getattr(info, "md5", "") or "", getattr(info, "path", "") or "", chart,
                getattr(info, "mod_label", "") or "", round(float(getattr(info, "mod_speed", 1.0) or 1.0), 4),
                self._engine())

    def _on_wanted(self, data=None):
        info = self._map
        if info is None or getattr(info, "unsupported", "") or not os.path.isfile(getattr(info, "path", "") or ""):
            return
        base = self._key(info)
        key = (*base, bool((data or {}).get("part", True)))
        with self._lock:
            ready = self._cache.get((*base, True)) or self._cache.get(key)
            if ready is None:
                if self._job in (key, (*base, True)):       # with the points comes the rest too
                    return
                self._job = key
        if ready is not None:
            self._bus.emit(LIVE_LEVELS, ready)
            return
        threading.Thread(target=self._work, args=(key,), daemon=True, name="live-levels").start()

    def _work(self, key):
        _step_aside()
        path, temp = key[1], False
        try:
            from pipeline import _ensure_osu_path_for_c_engines
            path, temp = _ensure_osu_path_for_c_engines(key[1], difficulty=key[2])      # .sm, and lazer's own files
            done = self._measure(key, path)
            with self._lock:
                if done is not None:
                    self._cache[key] = done
                    while len(self._cache) > _CACHE_MAX:
                        self._cache.pop(next(iter(self._cache)))
        except Exception:  # noqa: BLE001  the page stays with the dan of the whole map
            logger.debug("live_levels failed", exc_info=True)
        finally:
            with self._lock:
                if self._job == key:
                    self._job = None
            if temp:
                self._remove(path)

    def _measure(self, key, path) -> dict | None:
        from course_data import build_course, parse_osu, parse_sm
        md5, own, chart, mod, speed, engine, part = key
        ext = os.path.splitext(own)[1].lower()
        info = parse_sm(own, chart) if ext in (".sm", ".ssc") else parse_osu(path)
        if info is None:
            return None
        stages = build_course(info)["stages"]
        head, notes = _split(path)
        out = [[] for _ in stages]
        payload = {"md5": md5, "mod_speed": speed, "stages": out, "own": [None] * len(stages), "done": False}
        for k, s in enumerate(stages if len(stages) > 1 else []):
            if self._job != key:
                return None
            alone = list(payload["own"])
            alone[k] = self._dan(head, [line for t, line in notes if s["start"] <= t <= s["end"]], mod, speed, engine)
            payload = {**payload, "own": alone, "done": not part and k == len(stages) - 1}
            self._bus.emit(LIVE_LEVELS, payload)
        if not part:
            return payload
        plan = [(k, s["start"], ms) for k, s in enumerate(stages) for ms in cuts(stages, speed)[k]]
        for i, (k, start, ms) in enumerate(plan):
            if self._job != key:
                return None                    # another map is played now
            t0 = time.monotonic()
            dan = self._dan(head, [line for t, line in notes if start <= t <= ms], mod, speed, engine)
            if dan is not None:
                out[k].append([ms, dan])
            if i % SEND_EVERY == SEND_EVERY - 1 or i == len(plan) - 1:
                payload = {**payload, "stages": [list(s) for s in out], "done": i == len(plan) - 1}
                self._bus.emit(LIVE_LEVELS, payload)
            # The first ones are needed now.  After them, as much rest as work: each point is
            # good for 5 s of the play or more
            if i < len(plan) - 1:
                time.sleep(0.02 if i < SEND_EVERY else max(0.15, time.monotonic() - t0))
        return payload

    def _dan(self, head, lines, mod, speed, engine) -> float | None:
        if len(lines) < MIN_NOTES:
            return None
        from pipeline import analyze_map
        fd, name = tempfile.mkstemp(suffix=".osu", prefix="danoverlay_part_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(head + "[HitObjects]\n" + "\n".join(lines) + "\n")
            res = analyze_map(name, mod=mod or "NM", rate=speed, engine=engine, display=False)
            dan = float(res.get("dp") or 0.0)
            return round(dan, 2) if dan > 0 and not res.get("error") else None
        finally:
            self._remove(name)

    @staticmethod
    def _remove(path):
        try:
            os.remove(path)
        except OSError:
            pass
