"""
chart_parser.py -- Fast 7K .osu chart parser with exact left-right mirror symmetry.

Parses osu!mania 7K charts into structured note and row arrays, applies exact
rate scaling, classifies Regular (ln_ratio <= 0.18) vs LN (> 0.18), and exposes
the exact mirror symmetry (col c -> 6 - c) for invariance testing and canonicalization.

Zero external runtime dependencies beyond NumPy.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import List, Optional, Tuple

import numpy as np

# 7K finger/hand layout:
#   col 0: left ring    | col 1: left middle  | col 2: left index
#   col 3: thumb (center)
#   col 4: right index  | col 5: right middle | col 6: right ring
# Exact valid physical symmetry in 7K is ONLY left-right mirror (c -> 6 - c).
MIRROR_PERM_7K: Tuple[int, ...] = (6, 5, 4, 3, 2, 1, 0)

# Maximum LN ratio covered by ISOR 7K Regular (strictly <= 18%).
MAX_REGULAR_LN_RATIO: float = 0.18

# Precomputed popcount for 7-bit masks 0..127.
POP7 = np.array([bin(m).count("1") for m in range(128)], dtype=np.int32)

# Precomputed mirror lookup table for 7-bit masks 0..127 (O(R) canonicalization).
_MIRROR_MASK_LUT = np.zeros(128, dtype=np.uint8)
for _m in range(128):
    _nm = 0
    for _c in range(7):
        if _m & (1 << _c):
            _nm |= 1 << (6 - _c)
    _MIRROR_MASK_LUT[_m] = _nm

_MIRROR_COL_LUT = np.asarray(MIRROR_PERM_7K, dtype=np.uint8)


@dataclass
class Chart7K:
    """Canonical in-memory representation of a 7K osu!mania chart at a given rate."""
    # Metadata
    title: str
    artist: str
    version: str
    creator: str
    od: float
    rate: float
    source_path: str

    # Per-note arrays (sorted by time_ms, col; deduplicated per column within 2 ms)
    note_times: np.ndarray      # float64 (N,) in ms after rate scaling, origin shifted to 0.0
    note_cols: np.ndarray       # int32   (N,) in {0..6}
    note_is_ln: np.ndarray      # bool    (N,)
    note_end_times: np.ndarray  # float64 (N,) == note_times for rice

    # Row-grouped arrays (simultaneous notes within row_tol_ms)
    row_times: np.ndarray       # float64 (R,) in ms after rate scaling
    row_masks: np.ndarray       # int32   (R,) 7-bit mask 1..127 (bit c = column c)

    # Summary statistics
    n_notes: int
    n_rows: int
    n_lns: int
    ln_ratio: float
    duration_s: float
    active_duration_s: float
    geometry_hash: str
    mirror_geometry_hash: str

    @property
    def chart_class(self) -> str:
        """Classify chart into 'regular' (rice), 'hybrid' (<= 18% LN), or 'ln' (> 18% LN)."""
        if self.ln_ratio < 0.05:
            return "regular"
        if self.ln_ratio <= MAX_REGULAR_LN_RATIO:
            return "hybrid"
        return "ln"

    @property
    def is_supported_7k_regular(self) -> bool:
        """ISOR 7K Regular scope: 7K charts with ln_ratio <= 18% and >= 10 notes."""
        return self.ln_ratio <= MAX_REGULAR_LN_RATIO and self.n_notes >= 10


def _build_rows_7k(
    note_times: np.ndarray,
    note_cols: np.ndarray,
    row_tol_ms: float = 2.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Group sorted notes into simultaneous chord rows within row_tol_ms."""
    n = len(note_times)
    if n == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.int32)

    row_times: List[float] = []
    row_masks: List[int] = []

    cur_t = float(note_times[0])
    cur_m = 1 << int(note_cols[0])
    for i in range(1, n):
        t = float(note_times[i])
        bit = 1 << int(note_cols[i])
        if (t - cur_t) <= row_tol_ms and not (cur_m & bit):
            cur_m |= bit
        else:
            row_times.append(cur_t)
            row_masks.append(cur_m)
            cur_t = t
            cur_m = bit
    row_times.append(cur_t)
    row_masks.append(cur_m)

    return np.asarray(row_times, dtype=np.float64), np.asarray(row_masks, dtype=np.int32)


def _compute_geometry_hashes_7k(
    row_times: np.ndarray,
    row_masks: np.ndarray,
) -> Tuple[str, str]:
    """Return (exact_geometry_hash, mirror_invariant_geometry_hash) invariant to leading silence."""
    if len(row_times) == 0:
        return "empty", "empty"
    t0 = row_times[0]
    rel = np.round(row_times - t0).astype(np.int64)
    rel_bytes = rel.tobytes()

    m_u8 = row_masks.astype(np.uint8)
    mm_u8 = _MIRROR_MASK_LUT[m_u8]

    h_id = hashlib.sha1()
    h_id.update(rel_bytes)
    h_id.update(m_u8.tobytes())
    exact_hex = h_id.hexdigest()[:16]

    h_mir = hashlib.sha1()
    h_mir.update(rel_bytes)
    h_mir.update(mm_u8.tobytes())
    mir_hex = h_mir.hexdigest()[:16]

    return exact_hex, (exact_hex if exact_hex <= mir_hex else mir_hex)


def build_chart_7k_from_notes(
    note_times: np.ndarray,
    note_cols: np.ndarray,
    note_is_ln: Optional[np.ndarray] = None,
    note_end_times: Optional[np.ndarray] = None,
    *,
    od: float = 8.0,
    rate: float = 1.0,
    title: str = "",
    artist: str = "",
    version: str = "",
    creator: str = "",
    source_path: str = "",
    row_tol_ms: float = 2.0,
) -> Chart7K:
    """Construct a Chart7K directly from note arrays (used for marathons and synthetic checks)."""
    nt = np.asarray(note_times, dtype=np.float64)
    nc = np.asarray(note_cols, dtype=np.int32)
    nl = np.zeros(len(nt), dtype=bool) if note_is_ln is None else np.asarray(note_is_ln, dtype=bool)
    ne = nt.copy() if note_end_times is None else np.asarray(note_end_times, dtype=np.float64)

    if len(nt) > 0:
        order = np.lexsort((nc, nt))
        nt = nt[order]
        nc = nc[order]
        nl = nl[order]
        ne = ne[order]
        t0 = nt[0]
        nt = nt - t0
        ne = np.maximum(nt, ne - t0)

    rt, rm = _build_rows_7k(nt, nc, row_tol_ms=row_tol_ms)
    n_notes = len(nt)
    n_rows = len(rt)
    n_lns = int(nl.sum())
    ln_ratio = float(n_lns) / float(max(1, n_notes))

    if n_notes >= 2:
        duration_s = float(max(ne[-1], nt[-1]) - nt[0]) / 1000.0
        gaps = np.diff(rt)
        active_duration_s = float(np.sum(np.minimum(gaps, 2000.0))) / 1000.0
    else:
        duration_s = 0.0
        active_duration_s = 0.0

    geom_hash, mir_hash = _compute_geometry_hashes_7k(rt, rm)
    return Chart7K(
        title=title,
        artist=artist,
        version=version,
        creator=creator,
        od=float(od),
        rate=float(rate),
        source_path=source_path,
        note_times=nt,
        note_cols=nc,
        note_is_ln=nl,
        note_end_times=ne,
        row_times=rt,
        row_masks=rm,
        n_notes=n_notes,
        n_rows=n_rows,
        n_lns=n_lns,
        ln_ratio=ln_ratio,
        duration_s=max(duration_s, 1e-3),
        active_duration_s=max(active_duration_s, 1e-3),
        geometry_hash=geom_hash,
        mirror_geometry_hash=mir_hash,
    )


def parse_osu_7k_text(
    text: str,
    rate: float = 1.0,
    source_path: str = "",
    row_tol_ms: float = 2.0,
    dedup_ms: float = 2.0,
) -> Optional[Chart7K]:
    """Parse raw .osu file text into a Chart7K object. Returns None if not 7K osu!mania."""
    if rate <= 0.0:
        raise ValueError(f"rate must be > 0, got {rate}")

    mode = 3
    cs: Optional[float] = None
    od = 8.0
    title = ""
    artist = ""
    version = ""
    creator = ""

    ho_idx = text.find("[HitObjects]")
    if ho_idx < 0:
        return None
    header_text = text[:ho_idx]
    ho_text = text[ho_idx + 12:]

    section = ""
    for raw_line in header_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        if line[0] == "[" and line[-1] == "]":
            section = line[1:-1].strip()
            continue
        if section == "General":
            if line.startswith("Mode:"):
                try:
                    mode = int(line[5:].strip())
                except ValueError:
                    pass
        elif section == "Metadata":
            if line.startswith("Title:"):
                title = line[6:].strip()
            elif line.startswith("Artist:"):
                artist = line[7:].strip()
            elif line.startswith("Version:"):
                version = line[8:].strip()
            elif line.startswith("Creator:"):
                creator = line[8:].strip()
        elif section == "Difficulty":
            if line.startswith("CircleSize:"):
                try:
                    cs = float(line[11:].strip())
                except ValueError:
                    pass
            elif line.startswith("OverallDifficulty:"):
                try:
                    od = float(line[18:].strip())
                except ValueError:
                    pass

    if mode != 3:
        return None
    if cs is None or abs(cs - 7.0) > 1e-3:
        return None

    raw_notes: List[Tuple[float, int, bool, float]] = []
    append_note = raw_notes.append
    scale_x = 7.0 / 512.0
    for raw_line in ho_text.splitlines():
        line = raw_line.strip()
        if not line or line[0] == "/":
            continue
        if line[0] == "[":
            break
        parts = line.split(",", 5)
        if len(parts) < 5:
            continue
        try:
            x = float(parts[0])
            t = float(parts[2])
            obj_type = int(parts[3])
        except ValueError:
            continue
        col = int(x * scale_x) if x >= 0.0 else 0
        if col > 6:
            col = 6
        is_ln = bool(obj_type & 128)
        end_t = t
        if is_ln and len(parts) >= 6:
            p5 = parts[5]
            colon = p5.find(":")
            try:
                end_cand = float(p5[:colon] if colon >= 0 else p5)
                if end_cand > t:
                    end_t = end_cand
                else:
                    is_ln = False
            except ValueError:
                is_ln = False
        append_note((t, col, is_ln, end_t))

    if not raw_notes:
        return None

    raw_notes.sort(key=lambda item: (item[0], item[1]))
    inv_rate = 1.0 / float(rate)

    last_col_t = [-1e18] * 7
    nt: List[float] = []
    nc: List[int] = []
    nl: List[bool] = []
    ne: List[float] = []

    for t, col, is_ln, end_t in raw_notes:
        ts = t * inv_rate
        es = end_t * inv_rate
        if (ts - last_col_t[col]) < dedup_ms:
            continue
        last_col_t[col] = ts
        nt.append(ts)
        nc.append(col)
        nl.append(is_ln)
        ne.append(es)

    return build_chart_7k_from_notes(
        np.asarray(nt, dtype=np.float64),
        np.asarray(nc, dtype=np.int32),
        np.asarray(nl, dtype=bool),
        np.asarray(ne, dtype=np.float64),
        od=od,
        rate=rate,
        title=title,
        artist=artist,
        version=version,
        creator=creator,
        source_path=source_path,
        row_tol_ms=row_tol_ms,
    )


def extract_bpm_stats_from_osu_text(text: str, rate: float = 1.0) -> Tuple[float, float, float]:
    """Extract (bpm_common, bpm_min, bpm_max) from [TimingPoints], scaled by rate."""
    tp_idx = text.find("[TimingPoints]")
    if tp_idx < 0:
        return 0.0, 0.0, 0.0
    tp_body = text[tp_idx + 14:]
    bpms: List[Tuple[float, float]] = []
    for raw_line in tp_body.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        if line[0] == "[":
            break
        parts = line.split(",")
        if len(parts) < 2:
            continue
        try:
            t_ms = float(parts[0])
            beat_len = float(parts[1])
            uninherited = int(parts[6]) if len(parts) > 6 else (1 if beat_len > 0 else 0)
        except ValueError:
            continue
        if uninherited == 1 and beat_len > 1e-3:
            bpm = 60000.0 / beat_len
            if 10.0 <= bpm <= 2000.0:
                bpms.append((t_ms, bpm))
    if not bpms:
        return 0.0, 0.0, 0.0
    bpms.sort(key=lambda x: x[0])
    r = float(rate)
    vals = [b * r for _, b in bpms]
    b_min = min(vals)
    b_max = max(vals)
    # Duration-weighted common BPM (last point weight = median duration or 1s fallback)
    if len(bpms) == 1:
        return vals[0], b_min, b_max
    dur_by_bpm: dict = {}
    for k in range(len(bpms)):
        b_key = round(vals[k], 1)
        dt = (bpms[k + 1][0] - bpms[k][0]) if k + 1 < len(bpms) else 10000.0
        dur_by_bpm[b_key] = dur_by_bpm.get(b_key, 0.0) + max(0.0, dt)
    b_common = max(dur_by_bpm.items(), key=lambda kv: kv[1])[0]
    return float(b_common), float(b_min), float(b_max)


def inspect_osu_7k_text(
    text: str,
    rate: float = 1.0,
    source_path: str = "",
    row_tol_ms: float = 2.0,
    dedup_ms: float = 2.0,
) -> Tuple[Optional[Chart7K], Optional[str], dict]:
    """
    Parse raw .osu text with explicit error diagnostics (never raises on malformed input).
    Returns (chart_or_None, error_code_or_None, info_dict).
      Error codes: "invalid_rate", "parse_error", "not_7k", "empty_chart".
    """
    try:
        r_val = float(rate)
    except (TypeError, ValueError):
        return None, "invalid_rate", {}
    if not np.isfinite(r_val) or r_val <= 0.0:
        return None, "invalid_rate", {}

    if not isinstance(text, str) or not text.strip():
        return None, "parse_error", {"reason": "empty_file"}

    ho_idx = text.find("[HitObjects]")
    if ho_idx < 0:
        return None, "parse_error", {"reason": "missing_hitobjects"}

    header_text = text[:ho_idx]
    mode = 3
    cs: Optional[float] = None
    od = 8.0
    title = ""
    artist = ""
    version = ""
    creator = ""

    section = ""
    for raw_line in header_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        if line[0] == "[" and line[-1] == "]":
            section = line[1:-1].strip()
            continue
        if section == "General" and line.startswith("Mode:"):
            try:
                mode = int(line[5:].strip())
            except ValueError:
                pass
        elif section == "Metadata":
            if line.startswith("Title:"):
                title = line[6:].strip()
            elif line.startswith("Artist:"):
                artist = line[7:].strip()
            elif line.startswith("Version:"):
                version = line[8:].strip()
            elif line.startswith("Creator:"):
                creator = line[8:].strip()
        elif section == "Difficulty":
            if line.startswith("CircleSize:"):
                try:
                    cs = float(line[11:].strip())
                except ValueError:
                    pass
            elif line.startswith("OverallDifficulty:"):
                try:
                    od = float(line[18:].strip())
                except ValueError:
                    pass

    info = {
        "osu_mode": mode,
        "key_count": cs,
        "od": od,
        "title": title,
        "artist": artist,
        "version": version,
        "creator": creator,
    }
    if mode != 3:
        return None, "not_7k", {**info, "reason": f"osu_mode={mode} (expected 3=mania)"}
    if cs is None or abs(cs - 7.0) > 1e-3:
        return None, "not_7k", {**info, "reason": f"key_count={cs} (expected 7)"}

    # Parse at native rate=1.0 first so dedup_ms never drops notes at high DT/2.0x rates,
    # then rescale cleanly to rate_eff (bit-identical to parse_osu_7k_text at rate=1.0!).
    chart_1x = parse_osu_7k_text(text, rate=1.0, source_path=source_path, row_tol_ms=row_tol_ms, dedup_ms=dedup_ms)
    if chart_1x is None or chart_1x.n_notes == 0:
        return None, "empty_chart", {**info, "reason": "no_hit_objects"}

    chart = chart_1x if abs(r_val - 1.0) <= 1e-12 else rescale_chart_rate_7k(chart_1x, r_val)
    b_com, b_min, b_max = extract_bpm_stats_from_osu_text(text, rate=r_val)
    info.update({"bpm_common": b_com, "bpm_min": b_min, "bpm_max": b_max})
    return chart, None, info


def parse_osu_7k_file(
    path: str,
    rate: float = 1.0,
    row_tol_ms: float = 2.0,
) -> Optional[Chart7K]:
    """Read and parse a 7K .osu file from disk."""
    with open(path, "r", encoding="utf-8", errors="ignore") as fh:
        text = fh.read()
    return parse_osu_7k_text(text, rate=rate, source_path=path, row_tol_ms=row_tol_ms)


def mirror_chart_7k(chart: Chart7K) -> Chart7K:
    """Apply exact left-right mirror symmetry (col c -> 6 - c) to a Chart7K."""
    new_cols = (6 - chart.note_cols).astype(np.int32)
    order = np.lexsort((new_cols, chart.note_times))
    nt = chart.note_times[order]
    nc = new_cols[order]
    nl = chart.note_is_ln[order]
    ne = chart.note_end_times[order]
    rt, rm = _build_rows_7k(nt, nc)
    geom_hash, mir_hash = _compute_geometry_hashes_7k(rt, rm)
    return Chart7K(
        title=chart.title,
        artist=chart.artist,
        version=chart.version,
        creator=chart.creator,
        od=chart.od,
        rate=chart.rate,
        source_path=chart.source_path,
        note_times=nt,
        note_cols=nc,
        note_is_ln=nl,
        note_end_times=ne,
        row_times=rt,
        row_masks=rm,
        n_notes=chart.n_notes,
        n_rows=len(rt),
        n_lns=chart.n_lns,
        ln_ratio=chart.ln_ratio,
        duration_s=chart.duration_s,
        active_duration_s=chart.active_duration_s,
        geometry_hash=geom_hash,
        mirror_geometry_hash=mir_hash,
    )


def canonicalize_chart_7k(chart: Chart7K) -> Chart7K:
    """Map a Chart7K to its unique deterministic representative under {identity, mirror}.

    Strictly invariant to rate rescaling and break removal, guaranteeing exact 0.000000
    left-right mirror drift across every downstream layer.
    """
    if chart.n_rows == 0:
        return chart
    rm_u8 = chart.row_masks.astype(np.uint8)
    nc_u8 = chart.note_cols.astype(np.uint8)
    key_id = (rm_u8.tobytes(), nc_u8.tobytes())
    key_mir = (_MIRROR_MASK_LUT[rm_u8].tobytes(), _MIRROR_COL_LUT[nc_u8].tobytes())
    if key_mir < key_id:
        return mirror_chart_7k(chart)
    return chart


def rescale_chart_rate_7k(chart: Chart7K, new_rate: float) -> Chart7K:
    """Rescale an already-parsed Chart7K from chart.rate to new_rate cleanly."""
    if new_rate <= 0.0:
        raise ValueError(f"new_rate must be > 0, got {new_rate}")
    factor = chart.rate / float(new_rate)
    nt = chart.note_times * factor
    ne = chart.note_end_times * factor
    return build_chart_7k_from_notes(
        nt,
        chart.note_cols,
        chart.note_is_ln,
        ne,
        od=chart.od,
        rate=new_rate,
        title=chart.title,
        artist=chart.artist,
        version=chart.version,
        creator=chart.creator,
        source_path=chart.source_path,
    )
