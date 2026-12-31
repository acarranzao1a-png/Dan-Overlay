# course_data.py — the chart's timeline for the Course skin (ui-14): note
# density over time and, for Dan ~ REFORM ~ marathons, where each stage
# starts and ends.  Read straight from the .osu; nothing here touches the
# estimation engine.
#
# A stage boundary is a break period followed by a new uninherited timing
# point at or before the next note: every Reform marathon starts each song
# with its own timing, while a break inside a song (Thaumiel's FINAL ETA and
# ZETA) has none.  A chart counts as a marathon when its difficulty name says
# "marathon" and the rule finds at least two stages (the 16 known marathons
# all give exactly four).
#
# Edited copies of a Reform pack ("~ EXTRA-BETA ~ (Nerfed)") may leave the word
# out, keep one timing for all the songs and lose some breaks.  For a Reform
# title, or one of its "feng" remakes, the songs are told apart by the rest between them instead (_songs).
# One lost break in a marathon is made up for by the new tempo (_lost_breaks).
#
# Times are song time (the .osu's own milliseconds); the page scales by the
# rate for DT/HT.  Judgement counts per stage are given both ways: osu!stable
# judges a long note once, osu!lazer judges its head and its tail.

import logging
import math
import os
import re
import threading
import time

from events import MAP_CHANGED, COURSE_DATA
from map_pace import PACE

logger = logging.getLogger(__name__)

STEP_MS = 100          # density sample spacing
WINDOW_MS = 1000       # notes counted in a 1 s window centred on each sample
SMOOTH_SIGMA = 1.5     # gaussian smoothing of the samples, in samples
LATE_RED_MS = 15        # _stages: how late the new timing of a song can be (some start 8 ms before it)
REST_MS = 3500         # _songs: the shortest rest between two songs
SONG_MS = 45000        # ... the shortest song
SONG_NOTES = 300       # ... and its fewest notes
# Reform, and its remakes named after a dan: Epsifeng, Deltafeng, SiFeng
_COURSE = re.compile(r"reform|feng\b", re.IGNORECASE)
_CACHE_MAX = 8


def parse_osu(path: str) -> dict | None:
    """Notes, breaks and uninherited timing points of a .osu, or None."""
    section = ""
    version = title = ""
    notes: list[tuple[int, int]] = []
    breaks: list[tuple[int, int]] = []
    reds: list[float] = []
    grid: list[tuple[float, float, int]] = []      # (time, beat length, meter) of each red line
    effects: list[tuple[float, bool]] = []          # (time, kiai on) of every timing point
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("//"):
                    continue
                if line[0] == "[" and line[-1] == "]":
                    section = line[1:-1]
                    continue
                if section == "Metadata":
                    if line.startswith("Version:"):
                        version = line.split(":", 1)[1].strip()
                    elif line.startswith("Title:"):
                        title = line.split(":", 1)[1].strip()
                elif section == "Events":
                    p = line.split(",")
                    if p[0] in ("2", "Break") and len(p) >= 3:
                        breaks.append((int(float(p[1])), int(float(p[2]))))
                elif section == "TimingPoints":
                    p = line.split(",")
                    if len(p) < 2:
                        continue
                    t = float(p[0])
                    if (len(p) < 7 or p[6].strip() == "1") and float(p[1]) > 0:
                        reds.append(t)
                        meter = int(p[2]) if len(p) > 2 and p[2].strip().isdigit() and int(p[2]) > 0 else 4
                        grid.append((t, float(p[1]), meter))
                    if len(p) > 7 and p[7].strip().lstrip("-").isdigit():
                        effects.append((t, bool(int(p[7]) & 1)))
                elif section == "HitObjects":
                    p = line.split(",")
                    if len(p) < 4:
                        continue
                    t, kind = int(float(p[2])), int(p[3])
                    end = t
                    if kind & 128 and len(p) > 5:
                        end = int(float(p[5].split(":")[0]))
                    notes.append((t, max(t, end)))
    except (OSError, ValueError) as exc:
        logger.debug("course_data: cannot read %s: %s", path, exc)
        return None
    if not notes:
        return None
    notes.sort()
    breaks.sort()
    reds.sort()
    grid.sort()
    effects.sort(key=lambda e: e[0])
    return {"version": version, "title": title, "notes": notes, "breaks": breaks, "reds": reds,
            "grid": grid, "effects": effects}


def parse_sm(path: str, chart: str) -> dict | None:
    """The same as parse_osu for a chart of an Etterna simfile: its beats come
    from the file's own BPMs and stops.  It has no breaks and no kiai."""
    try:
        try:
            from etterna.sm_parser import parse_simfile
        except ImportError:
            from sm_parser import parse_simfile
        parsed = parse_simfile(path, difficulty=chart)
    except Exception as exc:  # noqa: BLE001
        logger.debug("course_data: cannot read %s: %s", path, exc)
        return None
    if parsed.get("rejected") or not parsed.get("notes"):
        return None
    ends = {(e["time_ms"], e["col"]): e["ln_end_ms"]
            for e in parsed["note_events"] if e["event_type"] == "ln_start"}
    notes = sorted((t, ends.get((t, col), t)) for t, col in parsed["notes"])
    return {"version": "", "notes": notes, "breaks": [], "reds": [],
            "grid": parsed.get("timing") or [], "effects": []}


def _kiai(effects, last_ms) -> list[list[int]]:
    """Kiai sections (the mapper's own marks for the loud parts) as [start, end]."""
    out, start = [], None
    for t, on in effects:
        if on and start is None:
            start = t
        elif not on and start is not None:
            if t > start:
                out.append([int(start), int(t)])
            start = None
    if start is not None:
        out.append([int(start), int(last_ms)])
    return out


def _drops(starts, grid, stages, last_ms) -> list[int]:
    """For a chart whose mapper marked no kiai: the bars where the notes jump
    sharply to well above the rest of the chart.  Few and nearly sure, rather
    than all: on 126 charts with kiai, 2 of every 3 picks fall on its start."""
    from bisect import bisect_left

    def nps(a, b):
        a, b = max(0.0, a), min(float(last_ms), b)
        return (bisect_left(starts, b) - bisect_left(starts, a)) * 1000 / max(100.0, b - a)
    mean = nps(0, last_ms)
    if mean <= 0 or not grid:
        return []
    steps = [nps(t - 500, t + 500) for t in range(0, last_ms, 500)]
    dev = math.sqrt(sum((v - mean) ** 2 for v in steps) / len(steps)) or 1.0
    found = []
    for j, (t0, beat, _m) in enumerate(grid):
        end = min(grid[j + 1][0] if j + 1 < len(grid) else last_ms, last_ms - 10000)
        bar = beat * 4
        if not 10 <= bar < 60000:
            continue
        while bar < 900:
            bar *= 2
        while bar > 4000:
            bar /= 2
        k = max(0, math.ceil((0.12 * last_ms - t0) / bar))
        while t0 + k * bar < end - 1:
            t = t0 + k * bar
            k += 1
            if any(abs(t - s["start"]) < 3000 for s in stages):
                continue                  # a marathon's stage begins: not a drop
            after, prior = nps(t, t + 8000), nps(t - 8000, t)
            near, close = nps(t, t + 1500), nps(t - 1500, t)
            if after < 2.2 * max(0.5, prior) or after < 1.3 * mean or near < 1.5 * max(0.5, close):
                continue
            found.append((0.6 * (after - mean) / dev + 0.4 * (after - prior) / dev + 0.4 * (near - close) / dev, t))
    out = []
    found.sort(reverse=True)
    for score, t in found:
        if len(out) >= 4 or score < 0.6 * found[0][0]:
            break
        if all(abs(t - u) > 15000 for u in out):
            out.append(t)
    return sorted(int(round(t)) for t in out)


def _stages(notes, breaks, reds, grid=()) -> list[dict]:
    starts = [n[0] for n in notes]
    cuts = []
    for bs, be in breaks:
        nxt = next((t for t in starts if t >= be), None)
        if nxt is None:
            continue
        if any(bs <= r <= nxt + LATE_RED_MS for r in reds):
            cuts.append((bs, nxt))
    if cuts:
        cuts = _lost_breaks(notes, cuts, grid)
    return _split(notes, cuts)


def _lost_breaks(notes, cuts, grid) -> list[tuple[int, int]]:
    """A reupload can lose the break between two songs (Zeta Sample Dan v2): in
    a marathon, a rest whose next note comes with another tempo ends a song too."""
    tempo = [(t, beat) for k, (t, beat, _m) in enumerate(grid)
             if k and abs(beat - grid[k - 1][1]) > 0.01 * beat]
    out, end = list(cuts), notes[0][1]
    for t, e in notes[1:]:
        if t - end >= REST_MS and any(abs(t - r) <= 5 for r, _beat in tempo) \
                and not any(bs < t and end < nxt for bs, nxt in out):
            more = sorted(out + [(t, t)])
            parts = _split(notes, more)
            if len(parts) == len(more) + 1 and all(
                    p["end"] - p["start"] >= SONG_MS and p["n"] >= SONG_NOTES
                    for p in parts if p["end"] == end or p["start"] == t):
                out = more
        end = max(end, e)
    return out


def _songs(notes, breaks, reds) -> list[dict]:
    """The four songs of a Reform course by the rests between them, or [].

    A rest between songs lasts about 5 s and nearly always has a break or a new
    timing; a rest inside a song has at most one of the three."""
    rests, end = [], notes[0][1]
    for t, e in notes[1:]:
        if t - end >= REST_MS:
            signs = (any(end <= (b0 + b1) / 2 <= t for b0, b1 in breaks)
                     + any(end <= r <= t + 2500 for r in reds)
                     + (abs(t - end - 5000) <= 250))
            if signs:
                rests.append((-signs, end, t))
        end = max(end, e)
    cuts, first = [], notes[0][0]
    for _signs, a, b in sorted(rests):
        if len(cuts) < 3 and a - first >= SONG_MS and end - b >= SONG_MS \
                and all(a - d >= SONG_MS or c - b >= SONG_MS for c, d in cuts):
            cuts.append((a, b))
    songs = _split(notes, [(b, b) for _a, b in sorted(cuts)])
    return songs if len(songs) == 4 and min(s["n"] for s in songs) >= SONG_NOTES else []


def _split(notes, cuts) -> list[dict]:
    out, i = [], 0
    bounds = cuts + [(None, None)]
    for bs, nxt in bounds:
        seg = []
        while i < len(notes) and (bs is None or notes[i][0] < bs):
            seg.append(notes[i])
            i += 1
        if seg:
            lns = sum(1 for s, e in seg if e > s)
            out.append({"start": seg[0][0], "end": max(e for _s, e in seg),
                        "n": len(seg), "n_lazer": len(seg) + lns})
        if nxt is not None:
            while i < len(notes) and notes[i][0] < nxt:
                i += 1
    return out


def _density(starts: list[int], last_ms: int) -> list[int]:
    """Notes per second around every STEP_MS, smoothed; values x10, rounded."""
    count = last_ms // STEP_MS + 12
    raw = [0] * count
    half = WINDOW_MS // 2
    a = b = 0
    for k in range(count):
        t = k * STEP_MS
        while b < len(starts) and starts[b] < t + half:
            b += 1
        while a < b and starts[a] < t - half:
            a += 1
        raw[k] = b - a
    r = max(1, int(SMOOTH_SIGMA * 3))
    w = [math.exp(-(i * i) / (2 * SMOOTH_SIGMA * SMOOTH_SIGMA)) for i in range(-r, r + 1)]
    ws = sum(w)
    out = []
    for k in range(count):
        s = 0.0
        for i in range(-r, r + 1):
            j = k + i
            if 0 <= j < count:
                s += raw[j] * w[i + r]
        out.append(int(round(s / ws / (WINDOW_MS / 1000) * 10)))
    return out


def build_course(info: dict) -> dict:
    notes, breaks, reds = info["notes"], info["breaks"], info["reds"]
    stages = _stages(notes, breaks, reds, info.get("grid", []))
    marathon = "marathon" in info["version"].lower() and len(stages) >= 2
    # a Reform course has four songs: with fewer, two of them were left together
    if (not marathon or len(stages) < 4) and _COURSE.search(info.get("title", "") + " " + info["version"]):
        songs = _songs(notes, breaks, reds)
        if songs:
            stages, marathon = songs, True
    if not marathon:
        lns = sum(1 for s, e in notes if e > s)
        stages = [{"start": notes[0][0], "end": max(e for _s, e in notes),
                   "n": len(notes), "n_lazer": len(notes) + lns}]
    last_ms = max(e for _s, e in notes)
    kiai = _kiai(info.get("effects", []), last_ms)
    return {
        "available": True,
        "marathon": marathon,
        "step_ms": STEP_MS,
        "nps": _density([s for s, _e in notes], last_ms),
        "first_ms": notes[0][0],
        "last_ms": last_ms,
        "stages": stages,
        "breaks": [list(b) for b in breaks],
        # beat grid for the pulses: [time ms, beat length ms, beats per bar]
        "timing": [[round(t, 1), round(bl, 4), m] for t, bl, m in info.get("grid", [])],
        "kiai": kiai,
        "drops": [] if kiai else _drops([s for s, _e in notes], info.get("grid", []), stages, last_ms),
    }


class CourseData:
    """Sends COURSE_DATA for every selected map (.osu, and Etterna's .sm / .ssc)."""

    def __init__(self, event_bus):
        self._bus = event_bus
        self._lock = threading.Lock()
        self._gen = 0
        self._cache: dict[tuple, dict] = {}
        event_bus.subscribe(MAP_CHANGED, self._on_map_changed)

    def _on_map_changed(self, map_info):
        md5 = getattr(map_info, "md5", "") or ""
        # nothing is drawn of a map without a dan (map_format.py)
        path = "" if getattr(map_info, "unsupported", "") else getattr(map_info, "path", "") or ""
        # a simfile holds several charts: which one is selected
        chart = getattr(map_info, "chart_id", "") or getattr(map_info, "version", "") or ""
        with self._lock:
            self._gen += 1
            gen = self._gen
        # Always from a thread: the page gets the map first, then this
        threading.Thread(target=self._work, args=(gen, md5, path, chart, PACE.hold(map_info)),
                         daemon=True, name="course-data").start()

    def _work(self, gen, md5, path, chart, hold=0.0):
        data = None
        if hold > 0:                # going through the song list: the one the player stops at
            time.sleep(hold)
            if gen != self._gen:
                return
        ext = os.path.splitext(path)[1].lower() if path else ""
        # By file too, not only by md5: tosu can name the new map while its path is
        # still the last one's, and a marathon's stages stayed on a single song
        key = (md5, path, chart)
        if path and os.path.isfile(path):
            with self._lock:
                data = self._cache.get(key)
            if data is None:
                info = parse_sm(path, chart) if ext in (".sm", ".ssc") else parse_osu(path)
                if info is not None:
                    try:
                        data = build_course(info)
                    except Exception:  # noqa: BLE001
                        logger.debug("course_data: build failed", exc_info=True)
                        data = None
                if data is not None and md5:
                    with self._lock:
                        self._cache[key] = data
                        while len(self._cache) > _CACHE_MAX:
                            self._cache.pop(next(iter(self._cache)))
        with self._lock:
            if gen != self._gen:
                return          # another map was selected meanwhile
        payload = {"md5": md5}
        payload.update(data if data is not None else {"available": False})
        self._bus.emit(COURSE_DATA, payload)
