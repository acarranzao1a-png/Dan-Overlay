"""
sm_parser.py — StepMania / Etterna (.sm and .ssc) chart parser for DanOverlay.

Parses .sm and .ssc simfiles into DanOverlay's unified chart representation:
  - notes: [(time_ms, col), ...]
  - rows:  [{"t": time_ms, "cols": (col, ...)}, ...]
  - BPM profile, drain duration, LN stats, and metadata.

Supports:
  - Global and chart-specific (SSC split timing) BPMs, STOPS, DELAYS, and OFFSETS.
  - Multi-chart selection by difficulty ("Challenge", "Hard", etc.), meter, description, or index.
  - 4K dance-single note extraction (1=tap, 2=hold start, 4=roll start).
"""

import math
import os
import re
from pathlib import Path


def _read_file_text(path: str | Path) -> str:
    with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
        return f.read()


def _strip_sm_comments(text: str) -> str:
    """Strip StepMania // line comments while preserving URLs like http:// or https://."""
    return re.sub(r"(?<!:)//[^\r\n]*", "", text)


def _read_tag(text: str, tag: str) -> str | None:
    """Extract StepMania/SSC tag value (#TAG:value;). Returns None if tag is missing."""
    match = re.search(rf"#{re.escape(tag)}\s*:", text, flags=re.IGNORECASE)
    return text[match.end():_value_end(text, match.end())].strip() if match else None


_NEXT_TAG = re.compile(r"\n[ \t]*#")


def _value_end(text: str, start: int) -> int:
    """Where a tag's value ends: at its ';' or, when the file forgot it, at the
    next line that starts with '#', as the game reads it.  Without this a missing
    ';' after #BPMS loses the BPM and the whole chart plays at 120."""
    end = text.find(";", start)
    if end < 0:
        end = len(text)
    nxt = _NEXT_TAG.search(text, start, end)
    return nxt.start() if nxt else end


def _row_beat(beat: float) -> float:
    """The game places notes and timing changes on rows of 1/48 of a beat, so a
    stop written at 238.667 falls on the note at 238.6667, not before it."""
    return round(beat * 48.0) / 48.0


def _norm_stepstype(raw: str) -> str:
    """'StepsType_Dance_Single' (what the game's Lua gives) -> 'dance-single'."""
    st = (raw or "").strip().lower().replace("_", "-")
    return st[len("stepstype-"):] if st.startswith("stepstype-") else st


def _parse_float(raw: str | None, default: float = 0.0) -> float:
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _parse_timing_pairs(raw: str | None) -> list[tuple[float, float]]:
    """Parse comma-separated 'beat=val' timing list (e.g. '0.000=180.000,64.000=200.000')."""
    if not raw:
        return []
    result = []
    for item in raw.split(","):
        item = item.strip()
        if not item or "=" not in item:
            continue
        left, right = item.split("=", 1)
        try:
            result.append((_row_beat(float(left.strip())), float(right.strip())))
        except ValueError:
            continue
    result.sort(key=lambda x: x[0])
    return result


def _parse_measure_rows(note_data: str) -> list[tuple[float, str]]:
    """Parse comma-separated measures into [(beat, '1000'), ...] tuples."""
    # Strip // comments BEFORE splitting on ',' so commas inside measure
    # comments (e.g. "// measure 12, chorus") never inject phantom measures.
    cleaned_data = re.sub(r"//[^\r\n]*", "", note_data)
    measures = cleaned_data.split(",")
    rows = []
    measure_start_beat = 0.0

    for measure in measures:
        clean_lines = []
        for line in measure.splitlines():
            line = line.strip()
            if line:
                clean_lines.append(line)

        if not clean_lines:
            measure_start_beat += 4.0
            continue

        row_count = len(clean_lines)
        beat_step = 4.0 / row_count

        for i, row in enumerate(clean_lines):
            beat = _row_beat(measure_start_beat + i * beat_step)
            rows.append((beat, row))

        measure_start_beat += 4.0

    return rows


def _beat_to_seconds(beat: float, bpms: list[tuple[float, float]],
                     stops: list[tuple[float, float]],
                     delays: list[tuple[float, float]],
                     offset: float) -> float:
    """Calculate exact timestamp in seconds for a given beat in StepMania timing."""
    if not bpms:
        current_time = -offset
        current_bpm = 120.0
    else:
        current_time = -offset
        current_beat = 0.0
        current_bpm = bpms[0][1]

        for change_beat, new_bpm in bpms:
            if change_beat <= 0:
                current_bpm = new_bpm
                continue
            if change_beat >= beat:
                break
            beat_delta = change_beat - current_beat
            current_time += (beat_delta * 60.0 / current_bpm) if current_bpm > 0 else 0.0
            current_beat = change_beat
            current_bpm = new_bpm

        remaining_beats = beat - current_beat
        current_time += (remaining_beats * 60.0 / current_bpm) if current_bpm > 0 else 0.0

    for stop_beat, duration in stops:
        if stop_beat < beat:
            current_time += duration

    for delay_beat, duration in delays:
        if delay_beat <= beat:
            current_time += duration

    return current_time


def _song_clock(bpms: list[tuple[float, float]], stops: list[tuple[float, float]],
                delays: list[tuple[float, float]], warps: list[tuple[float, float]],
                offset: float):
    """The song time (seconds) of a beat, as a function to be called with beats in
    ascending order: it walks the sorted timing lists once."""

    def played(a: float, b: float) -> float:
        """Beats in [a, b] that are not skipped by a warp."""
        if b <= a:
            return 0.0
        if not warps:
            return b - a
        warped = 0.0
        for wb, wl in warps:
            we = wb + wl
            if we <= a:
                continue
            if wb >= b:
                break
            warped += max(0.0, min(b, we) - max(a, wb))
        return max(0.0, (b - a) - warped)

    bpm_i = stop_i = delay_i = 0
    total = -offset
    at_beat = 0.0
    bpm = bpms[0][1] if bpms else 120.0

    def seconds_at(beat: float) -> float:
        nonlocal bpm_i, stop_i, delay_i, total, at_beat, bpm
        while bpm_i + 1 < len(bpms) and bpms[bpm_i + 1][0] <= beat:
            next_beat, next_bpm = bpms[bpm_i + 1]
            if bpm > 0:
                total += played(at_beat, next_beat) * 60.0 / bpm
            at_beat, bpm = next_beat, next_bpm
            bpm_i += 1
        while stop_i < len(stops) and stops[stop_i][0] < beat:       # a stop comes after its beat
            total += stops[stop_i][1]
            stop_i += 1
        while delay_i < len(delays) and delays[delay_i][0] <= beat:  # a delay before it
            total += delays[delay_i][1]
            delay_i += 1
        return total + (played(at_beat, beat) * 60.0 / bpm if bpm > 0 else 0.0)

    return seconds_at


def _beat_grid(seconds_at, last_beat: float) -> list[tuple[float, float, int]]:
    """Where the beats fall, as an .osu writes it: (time ms, beat length ms, beats
    per bar), a new entry only where the beat changes.  Bars are of 4 beats, so
    an entry in the middle of one counts what is left of it."""
    bars = max(1, int(last_beat // 4) + 2)
    ms = [seconds_at(float(b)) * 1000.0 for b in range(bars * 4 + 1)]
    grid: list[tuple[float, float, int]] = []

    def add(t: float, length: float, meter: int):
        if length <= 1.0:                        # beats a warp skips
            return
        if grid and meter == 4 and grid[-1][2] == 4:
            t0, len0, _m = grid[-1]
            n = round((t - t0) / len0)
            if n % 4 == 0 and abs(t0 + n * len0 - t) <= 2.0 and abs(length - len0) <= 0.25:
                return                           # the running beat already says so
        grid.append((t, length, meter))

    for bar in range(bars):
        b = ms[bar * 4:bar * 4 + 5]
        even = (b[4] - b[0]) / 4.0
        if all(abs(b[0] + i * even - b[i]) <= 1.5 for i in range(1, 4)):
            add(b[0], even, 4)
            continue
        for i in range(4):
            if i == 0 or abs((b[i + 1] - b[i]) - (b[i] - b[i - 1])) > 0.5:
                add(b[i], b[i + 1] - b[i], 4 - i)
    return grid


def _build_rows(notes: list[tuple[int, int]], tolerance_ms: float = 2.0) -> list[dict]:
    """Group sorted notes into rows: [{'t': ms, 'cols': (c1, ...)}, ...]."""
    if not notes:
        return []
    ordered = sorted(notes, key=lambda n: (n[0], n[1]))
    rows = []
    t0 = ordered[0][0]
    cols = {ordered[0][1]}

    for t, c in ordered[1:]:
        if abs(t - t0) <= tolerance_ms:
            cols.add(c)
        else:
            rows.append({"t": t0, "cols": tuple(sorted(cols))})
            t0 = t
            cols = {c}
    rows.append({"t": t0, "cols": tuple(sorted(cols))})
    return rows


_STEPSTYPE_KEYS = {
    "dance-single": 4,
    "maniax-single": 4,
    "pump-single": 5,
    "dance-solo": 6,
    "kb7-single": 7,
    "dance-double": 8,
    "dance-couple": 8,
    "dance-routine": 8,
    "pump-double": 10,
}


def _infer_keycount(stepstype: str, note_rows: list[tuple[float, str]]) -> int:
    """Resolve keycount from StepMania stepstype, falling back to first note row width."""
    st = _norm_stepstype(stepstype)
    if st in _STEPSTYPE_KEYS:
        return _STEPSTYPE_KEYS[st]
    for _beat, row_str in note_rows:
        if row_str and all(ch in "01234MLFKmlfk" for ch in row_str):
            return len(row_str)
    return 4


# ── .SM and .SSC Chart Parsers ───────────────────────────────────────────────

def _parse_sm_charts(text: str) -> list[dict]:
    """Extract all #NOTES:...; blocks from a .sm file."""
    clean_text = _strip_sm_comments(text)
    blocks = [clean_text[m.end():_value_end(clean_text, m.end())]
              for m in re.finditer(r"#NOTES\s*:", clean_text, flags=re.IGNORECASE)]
    charts = []
    for i, block in enumerate(blocks):
        parts = block.split(":", 5)
        if len(parts) < 6:
            continue
        charts.append({
            "index": i,
            "stepstype": parts[0].strip(),
            "description": parts[1].strip(),
            "difficulty": parts[2].strip(),
            "meter": parts[3].strip(),
            "radar": parts[4].strip(),
            "note_data": parts[5].strip(),
        })
    return charts


def _parse_ssc_charts(text: str) -> tuple[str, list[dict]]:
    """Extract header and all #NOTEDATA blocks from a .ssc file."""
    clean_text = _strip_sm_comments(text)
    matches = list(re.finditer(r"#NOTEDATA\s*:\s*;", clean_text, flags=re.IGNORECASE))
    if not matches:
        return clean_text, []

    header = clean_text[:matches[0].start()]
    charts = []

    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(clean_text)
        block = clean_text[start:end]

        stepstype = (_read_tag(block, "STEPSTYPE") or "").strip()
        description = (_read_tag(block, "DESCRIPTION") or _read_tag(block, "CHARTNAME") or "").strip()
        difficulty = (_read_tag(block, "DIFFICULTY") or "").strip()
        meter = (_read_tag(block, "METER") or "").strip()
        credit = (_read_tag(block, "CREDIT") or "").strip()
        note_data = _read_tag(block, "NOTES")

        if note_data is None:
            continue

        bpms_tag = _read_tag(block, "BPMS")
        stops_tag = _read_tag(block, "STOPS")
        delays_tag = _read_tag(block, "DELAYS")
        warps_tag = _read_tag(block, "WARPS")
        fakes_tag = _read_tag(block, "FAKES")
        offset_tag = _read_tag(block, "OFFSET")

        bpms = _parse_timing_pairs(bpms_tag if bpms_tag is not None else _read_tag(header, "BPMS"))
        stops = _parse_timing_pairs(stops_tag if stops_tag is not None else _read_tag(header, "STOPS"))
        delays = _parse_timing_pairs(delays_tag if delays_tag is not None else _read_tag(header, "DELAYS"))
        warps = _parse_timing_pairs(warps_tag if warps_tag is not None else _read_tag(header, "WARPS"))
        fakes = _parse_timing_pairs(fakes_tag if fakes_tag is not None else _read_tag(header, "FAKES"))
        offset = _parse_float(offset_tag if offset_tag is not None else _read_tag(header, "OFFSET"), 0.0)

        charts.append({
            "index": i,
            "stepstype": stepstype,
            "description": description,
            "difficulty": difficulty,
            "meter": meter,
            "credit": credit,
            "note_data": note_data.strip(),
            "bpms": bpms,
            "stops": stops,
            "delays": delays,
            "warps": warps,
            "fakes": fakes,
            "offset": offset,
        })

    return header, charts


# ── Chart Selector ───────────────────────────────────────────────────────────

def _normalize_diff_str(s: str) -> str:
    """Normalize difficulty names for matching (e.g. 'Difficulty_Challenge' -> 'challenge')."""
    if not s:
        return ""
    clean = (
        s.lower()
        .replace("[", "")
        .replace("]", "")
        .replace("(", "")
        .replace(")", "")
        .replace("difficulty_", "")
        .replace("difficulty", "")
        .replace("-", " ")
        .replace("_", " ")
        .strip()
    )
    return clean


def _extract_diff_tokens(raw_str: str) -> tuple[str, str]:
    """Extract difficulty name (e.g. 'hard') and meter (e.g. '21') from a version string."""
    if not raw_str:
        return "", ""
    norm = _normalize_diff_str(raw_str)
    
    # Extract meter digits if present
    meter_match = re.search(r"\b(\d+)\b", norm)
    extracted_meter = meter_match.group(1) if meter_match else ""
    
    # Extract difficulty name without the meter
    diff_name = re.sub(r"\b\d+\b", "", norm).strip()
    
    # Common StepMania difficulty synonyms / keywords
    KNOWN_DIFFS = ["challenge", "expert", "oni", "hard", "maniac", "another", "medium", "trick", "basic", "easy", "beginner", "edit"]
    for kd in KNOWN_DIFFS:
        if kd in diff_name:
            diff_name = kd
            break
            
    return diff_name, extracted_meter


def _select_best_chart(charts: list[dict], difficulty: str = "", meter: str = "",
                       description: str = "", stepstype: str = "") -> dict | None:
    """Find the chart matching requested stepstype, difficulty, meter, or description."""
    if not charts:
        return None

    req_st = _norm_stepstype(stepstype)
    pool = [c for c in charts if _norm_stepstype(c.get("stepstype", "")) == req_st] if req_st else []
    if not pool:
        # Prefer 4K (dance-single), then 7K (kb7-single), before falling back to all charts
        single_charts = [c for c in charts if c.get("stepstype", "").lower() in ("dance-single", "")]
        if single_charts:
            pool = single_charts
        else:
            kb7_charts = [c for c in charts if c.get("stepstype", "").lower() == "kb7-single"]
            pool = kb7_charts if kb7_charts else charts

    # "[Edit 5] Hard version": the description must not be read as the difficulty
    head, _, tail = (difficulty or "").partition("]")
    req_diff_name, req_diff_meter = _extract_diff_tokens(head)
    target_meter = str(meter).strip() if meter else req_diff_meter
    target_diff = req_diff_name if req_diff_name else _normalize_diff_str(head)
    target_desc = str(description).strip().lower() if description else ""

    # If difficulty string carries a description suffix (e.g. "[Edit 1] MyEdit"), keep it as fallback hint
    if not target_desc:
        target_desc = tail.strip().lower()

    # 1. Exact match on diff + meter + description
    if target_diff and target_meter and target_desc:
        for c in pool:
            c_diff = _normalize_diff_str(c.get("difficulty", ""))
            c_meter = str(c.get("meter", "")).strip()
            c_desc = c.get("description", "").lower()
            if (target_diff in c_diff or c_diff in target_diff) and c_meter == target_meter and c_desc == target_desc:
                return c

    # 2. Match on diff + meter
    if target_diff and target_meter:
        for c in pool:
            c_diff = _normalize_diff_str(c.get("difficulty", ""))
            c_meter = str(c.get("meter", "")).strip()
            if (target_diff in c_diff or c_diff in target_diff) and c_meter == target_meter:
                return c

    # 3. Match on meter alone (if meter was specified or extracted)
    if target_meter:
        for c in pool:
            if str(c.get("meter", "")).strip() == target_meter:
                return c

    # 4. Match on diff alone
    if target_diff:
        for c in pool:
            c_diff = _normalize_diff_str(c.get("difficulty", ""))
            if target_diff == c_diff or target_diff in c_diff or c_diff in target_diff:
                return c

    # 5. Match on description
    if target_desc:
        for c in pool:
            if target_desc in c.get("description", "").lower():
                return c

    # Fallback to highest meter or last chart in single_charts
    return pool[-1]


# ── Public API ───────────────────────────────────────────────────────────────

def parse_simfile(file_path: str | Path, difficulty: str = "", meter: str = "",
                  description: str = "", chart_index: int | None = None,
                  stepstype: str = "") -> dict:
    """Parses a .sm or .ssc file and returns a DanOverlay unified `parsed` structure.

    Parameters
    ----------
    file_path : str | Path
        Path to .sm or .ssc file.
    difficulty : str
        Target difficulty name ('Challenge', 'Hard', etc.).
    meter : str
        Target difficulty meter (e.g. '26').
    description : str
        Target chart description.
    chart_index : int | None
        Explicit chart index if known.
    stepstype : str
        Optional explicit StepMania StepsType (e.g. 'dance-single', 'kb7-single').

    Returns
    -------
    dict conforming to DanOverlay's `parsed` format (identical to `parsear_osu_v2`).
    """
    path = Path(file_path)
    typed = re.search(r"@([a-z0-9]+-[a-z0-9-]+)$", difficulty or "")
    if typed:       # '[Difficulty_Hard 12]@dance-solo', see MapInfo.chart_id
        difficulty = difficulty[:typed.start()]
        stepstype = stepstype or typed.group(1)
    if not path.is_file():
        return {
            "notes": [],
            "note_events": [],
            "rows": [],
            "mode": 3,
            "keycount_native": 0,
            "keycount_output": 0,
            "rejected": True,
            "warnings": [f"File not found: {path}"],
        }

    ext = path.suffix.lower()
    text = _read_file_text(path)
    clean_text = _strip_sm_comments(text)

    title = _read_tag(clean_text, "TITLE") or path.stem
    artist = _read_tag(clean_text, "ARTIST") or ""
    subtitle = _read_tag(clean_text, "SUBTITLE") or ""
    credit = _read_tag(clean_text, "CREDIT") or ""
    bg_file = _read_tag(clean_text, "BACKGROUND") or ""
    banner_file = _read_tag(clean_text, "BANNER") or ""
    offset = _parse_float(_read_tag(clean_text, "OFFSET"), 0.0)
    bpms = _parse_timing_pairs(_read_tag(clean_text, "BPMS"))
    stops = _parse_timing_pairs(_read_tag(clean_text, "STOPS"))
    delays = _parse_timing_pairs(_read_tag(clean_text, "DELAYS"))
    warps = _parse_timing_pairs(_read_tag(clean_text, "WARPS"))

    if ext == ".ssc":
        header, charts = _parse_ssc_charts(clean_text)
    else:
        charts = _parse_sm_charts(clean_text)

    if not charts:
        return {
            "notes": [],
            "note_events": [],
            "rows": [],
            "mode": 3,
            "keycount_native": 0,
            "keycount_output": 0,
            "rejected": True,
            "warnings": ["No chart note data found in simfile"],
        }

    if chart_index is not None and 0 <= chart_index < len(charts):
        chosen_chart = charts[chart_index]
    else:
        chosen_chart = _select_best_chart(
            charts,
            difficulty=difficulty,
            meter=meter,
            description=description,
            stepstype=stepstype,
        )

    if not chosen_chart:
        chosen_chart = charts[-1]

    # Chart-level timing overrides (for SSC split timing)
    chart_bpms = chosen_chart.get("bpms", bpms) or bpms
    chart_stops = chosen_chart.get("stops", stops) or stops
    chart_delays = chosen_chart.get("delays", delays) or delays
    chart_warps = chosen_chart.get("warps", warps) or warps
    chart_offset = chosen_chart.get("offset", offset) if "offset" in chosen_chart else offset

    note_rows = _parse_measure_rows(chosen_chart.get("note_data", ""))
    keycount = _infer_keycount(chosen_chart.get("stepstype", ""), note_rows)

    # Pre-sort timing lists for single-pass O(N) cursor advancement
    bpms_list = sorted(chart_bpms or [(0.0, 120.0)], key=lambda x: x[0])
    stops_list = sorted(chart_stops or [], key=lambda x: x[0])
    delays_list = sorted(chart_delays or [], key=lambda x: x[0])
    warps_list = sorted([(b, l) for b, l in (chart_warps or []) if l > 0.0], key=lambda x: x[0])

    # Notes under a warp or a fake segment pass by without being played
    skipped = [(b, b + l) for b, l in warps_list + (chosen_chart.get("fakes") or []) if l > 0.0]

    seconds_at = _song_clock(bpms_list, stops_list, delays_list, warps_list, chart_offset)

    raw_notes = []
    note_events = []
    ln_count = 0
    object_count = 0
    hold_starts = [None] * keycount

    for beat, row_str in note_rows:
        if len(row_str) != keycount:
            continue

        t_ms = int(round(seconds_at(beat) * 1000.0))

        unplayed = any(a <= beat < b for a, b in skipped)
        for col, sym in enumerate(row_str):
            if unplayed and sym != "3":
                continue
            if sym == "1":  # Tap
                raw_notes.append((t_ms, col))
                note_events.append({"time_ms": t_ms, "col": col, "event_type": "tap", "is_ln": False})
                object_count += 1
            elif sym in ("2", "4"):  # Hold start (2) or Roll start (4)
                raw_notes.append((t_ms, col))
                hold_starts[col] = t_ms
                ln_count += 1
                object_count += 1
            elif sym == "3":  # Hold / roll release tail
                start_ms = hold_starts[col]
                if start_ms is not None and t_ms > start_ms:
                    note_events.append({
                        "time_ms": start_ms,
                        "col": col,
                        "event_type": "ln_start",
                        "is_ln": True,
                        "ln_start_ms": start_ms,
                        "ln_end_ms": t_ms,
                        "duration_ms": t_ms - start_ms,
                    })
                    note_events.append({
                        "time_ms": t_ms,
                        "col": col,
                        "event_type": "ln_end",
                        "is_ln": True,
                        "ln_start_ms": start_ms,
                        "ln_end_ms": t_ms,
                        "duration_ms": t_ms - start_ms,
                    })
                    hold_starts[col] = None

    # Deduplicate and sort notes
    notes_sorted = sorted(raw_notes, key=lambda n: (n[0], n[1]))
    deduped = []
    prev = None
    for n in notes_sorted:
        if prev == n:
            continue
        deduped.append(n)
        prev = n

    rows = _build_rows(deduped, tolerance_ms=2.0)

    first_ms = deduped[0][0] if deduped else 0
    last_ms = deduped[-1][0] if deduped else 0
    drain_time_s = max(0.0, (last_ms - first_ms) / 1000.0)

    # BPM stats (ignore non-positive gimmick/warp BPMs)
    bpm_values = [bpm_val for _, bpm_val in (chart_bpms or []) if bpm_val > 0]
    if not bpm_values:
        bpm_values = [120.0]
    bpm_base = bpm_values[0]
    bpm_min = min(bpm_values)
    bpm_max = max(bpm_values)
    bpm_common = bpm_base

    chart_diff = chosen_chart.get("difficulty", "")
    chart_meter = chosen_chart.get("meter", "")
    chart_desc = chosen_chart.get("description", "")
    chart_credit = chosen_chart.get("credit", "")
    creator = chart_credit or chart_desc or credit or subtitle
    if not creator and path.parent:
        folder_match = re.search(r"\(([^)]+)\)$", path.parent.name)
        if folder_match:
            creator = folder_match.group(1).strip()
    creator = creator or ""
    version_label = f"[{chart_diff} {chart_meter}]".strip() if (chart_diff or chart_meter) else ""

    pack = ""
    if len(path.parents) >= 2:
        cand_pack = path.parents[1].name
        if cand_pack.lower() not in ("songs", "songs_current", "tests", "etterna maps", "test", "d:", "c:", ""):
            pack = cand_pack

    return {
        "notes": deduped,
        "note_events": sorted(note_events, key=lambda e: (int(e.get("time_ms", 0)), int(e.get("col", 0)))),
        "rows": rows,
        "bpm": bpm_base,
        "bpm_min": bpm_min,
        "bpm_max": bpm_max,
        "bpm_common": bpm_common,
        "od": 8.0,
        "hp": 8.0,
        "drain_time_s": drain_time_s,
        "offset": chart_offset,
        # beat grid for the skins' pulses: (time ms, beat length ms, beats per bar)
        "timing": _beat_grid(
            _song_clock(bpms_list, stops_list, delays_list, warps_list, chart_offset),
            note_rows[-1][0] if note_rows else 0.0),
        "note_count": len(deduped),
        "ln_count": ln_count,
        "ln_ratio": (ln_count / max(object_count, 1)) if object_count else 0.0,
        "metadata": {
            "title": title,
            "artist": artist,
            "version": version_label or chart_desc,
            "creator": creator,
            "difficulty": chart_diff,
            "meter": chart_meter,
            "pack": pack,
            "bg_file": bg_file,
            "banner_file": banner_file,
        },
        "mode": 3,
        "keycount_native": keycount,
        "keycount_output": keycount,
        "is_7k": (keycount == 7),
        "rejected": False,
        "warnings": [],
        "format": ext.replace(".", ""),
    }
