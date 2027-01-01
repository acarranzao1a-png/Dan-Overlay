"""
engine.py -- ISOR 7K Regular Self-Contained Pure-NumPy Inference Engine.

Clean, standalone production runtime for osu!mania 7K Regular (ln_ratio <= 0.18):
  - Pure NumPy only (zero MinaCalc, zero Sunny SR, zero PyTorch, zero SciPy, zero sklearn).
  - Zero imports from research/ or 4K isor_v4 / isor_core.
  - Strictly monotone general Dan combiner (CleanMinMaxNet7K, W >= 0 -> 0 inversions by construction)
    + 4 strictly monotone skillset heads (jack, tech, speed, stream)
    + mirror-invariant primary-type classifier + Mahalanobis/ensemble OOD confidence.
  - Two-scale contract:
      * Internal `dan`: integer is center of tier (0th=0.0, ..., Gamma=11.0, Stellium=14.0).
      * Display `dp_7k`: `dan + 0.5` (0th=[0.00, 0.99], ..., Gamma=[11.00, 11.99], Stellium=[14.00, 14.99]).
  - Marathon rule: applies ONLY to true multi-song marathons (>= 4 constituent songs AND >= 360 s total duration).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
import os
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .chart_parser import (
    Chart7K,
    MAX_REGULAR_LN_RATIO,
    build_chart_7k_from_notes,
    inspect_osu_7k_text,
    mirror_chart_7k,
    rescale_chart_rate_7k,
)
from .motor_physics import (
    CHANNEL_NAMES_7K,
    MotorPhysics7KParams,
    PATTERN_FEATURE_NAMES_7K,
    evaluate_chart_7k_multichannel,
)

TIER_NAMES_7K: Tuple[str, ...] = (
    "0th", "1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th",
    "Gamma", "Azimuth", "Zenith", "Stellium",
)
TYPE_ORDER_7K: Tuple[str, ...] = ("jack", "tech", "speed", "stream")
DEFAULT_SCALE_7K: str = "course"

_BUILTIN_SCALES_CONFIG: Dict[str, Any] = {
    "default_scale": "course",
    "scales": {
        "course": {
            "tier_names": list(TIER_NAMES_7K),
            "dan_suffix_up_to_idx": 10,
            "beyond_name": "Beyond Stellium",
            "centers": [float(i) for i in range(15)],
            "edges": [i - 0.5 for i in range(16)],
        },
        "rework": {
            "tier_names": [
                "0th", "1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th",
                "Gamma", "Azimuth", "Zenith", "Aphelion", "Stellium", "Aeternium",
            ],
            "dan_suffix_up_to_idx": 10,
            "beyond_name": "Beyond Aeternium",
            "centers": [0.0, 0.73, 1.73, 2.71, 3.57, 4.54, 5.43, 6.37, 8.0, 8.96, 10.0, 11.05, 11.88, 12.6, 13.26, 13.88, 14.5],
            "edges": [-0.365, 0.365, 1.23, 2.22, 3.14, 4.055, 4.985, 5.9, 7.185, 8.48, 9.48, 10.525, 11.465, 12.24, 12.93, 13.57, 14.19, 14.81],
        },
    },
}


def load_scales_config(scales_path: Optional[str] = None) -> Dict[str, Any]:
    """Load 7K Dan scale definitions from external JSON config (allows cutoff edits without code changes)."""
    if scales_path is None:
        scales_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "isor_7k_scales.json")
    if scales_path and os.path.isfile(scales_path):
        with open(scales_path, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        if isinstance(cfg, dict) and isinstance(cfg.get("scales"), dict):
            return cfg
    return _BUILTIN_SCALES_CONFIG


def _resolve_scale_edges(spec: Dict[str, Any]) -> List[float]:
    names = spec["tier_names"]
    n_tiers = len(names)
    edges = spec.get("edges")
    if isinstance(edges, list) and len(edges) == n_tiers + 1:
        return [float(x) for x in edges]
    centers = [float(x) for x in spec["centers"]]
    if len(centers) != n_tiers:
        raise ValueError(f"Scale centers length {len(centers)} != tier_names length {n_tiers}")
    mids = [0.5 * (centers[i] + centers[i + 1]) for i in range(n_tiers - 1)]
    lo_0 = centers[0] - (mids[0] - centers[0])
    hi_last = centers[-1] + (centers[-1] - mids[-1])
    return [lo_0] + mids + [hi_last]

# True marathon segmentation guardrails:
# Primary pass (>= 5.0s breaks) prevents over-splitting marathons whose songs have internal 3-4.9s breaks;
# Fallback pass (>= 3.0s breaks) catches tightly-spaced marathons (e.g. 3.0-4.9s breaks) while keeping
# 0 / 7,754 normal single songs split and 0 / 200 lengthen_chart inversions.
MARATHON_MIN_DURATION_S: float = 360.0
MARATHON_MIN_SONGS: int = 4
MARATHON_MIN_GAP_MS: float = 5000.0
MARATHON_FALLBACK_GAP_MS: float = 3000.0
MARATHON_MIN_SEG_S: float = 60.0
MARATHON_MIN_SEG_NOTES: int = 200


# ── Two-Scale Display Formatter ───────────────────────────────────────────────

def _trunc2(val: float) -> float:
    """Truncate a non-negative float to 2 decimal places without rounding up across tier boundaries."""
    v = max(0.0, float(val))
    return math.floor(v * 100.0 + 1e-12) / 100.0


def _sublevel_from_frac(frac: float) -> str:
    if frac <= 0.20:
        return "Low"
    if frac <= 0.40:
        return "Mid-Low"
    if frac <= 0.60:
        return "Mid"
    if frac <= 0.80:
        return "Mid-High"
    return "High"


def format_dan_7k_display(
    dan: float,
    scale: str = DEFAULT_SCALE_7K,
    scales_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Two-scale contract:
      - `scale == "course"` (default): bit-identical to v1 (`dp_raw = max(0.0, dan + 0.5)`,
        Gamma=[11.00, 11.99], Stellium=[14.00, 14.99], >=15.00 = Beyond Stellium).
      - `scale == "rework"` (or any scale defined in `isor_7k_scales.json`): piecewise-linear
        mapping across the configured tier edges so 10th=[10.00, 10.99], Gamma=11, Azimuth=12,
        Zenith=13, Aphelion=14, Stellium=15, Aeternium=16, >=17.00 = Beyond Aeternium.
    Tier is always decided from unrounded `dp_raw` and `dp_7k` is truncated to 2 decimals.
    """
    scale_key = str(scale or DEFAULT_SCALE_7K).strip().lower()
    if scale_key == "course":
        dp_raw = max(0.0, float(dan) + 0.5)
        if dp_raw >= 15.0:
            return {
                "dan": round(float(dan), 4),
                "dp_7k": _trunc2(dp_raw),
                "tier_idx": 15,
                "tier_7k": "Beyond Stellium",
                "sublevel_7k": "Beyond",
            }
        tier_idx = max(0, min(14, int(math.floor(dp_raw))))
        dp_7k = min(tier_idx + 0.99, _trunc2(dp_raw))
        frac = round(dp_7k - tier_idx, 2)
        tname = TIER_NAMES_7K[tier_idx]
        tier_7k = f"{tname} Dan" if tier_idx <= 10 else tname
        return {
            "dan": round(float(dan), 4),
            "dp_7k": dp_7k,
            "tier_idx": tier_idx,
            "tier_7k": tier_7k,
            "sublevel_7k": _sublevel_from_frac(frac),
        }

    cfg = scales_config if scales_config is not None else load_scales_config()
    scales_map = cfg.get("scales", {})
    if scale_key not in scales_map:
        raise ValueError(f"Unknown 7K Dan scale: {scale!r} (available: {sorted(scales_map.keys())})")
    spec = scales_map[scale_key]
    tier_names = spec["tier_names"]
    n_tiers = len(tier_names)
    dan_suffix_max = int(spec.get("dan_suffix_up_to_idx", 10))
    beyond_name = str(spec.get("beyond_name", f"Beyond {tier_names[-1]}"))
    edges = _resolve_scale_edges(spec)

    d_val = float(dan)
    if d_val < edges[0]:
        tname = tier_names[0]
        tier_7k = f"{tname} Dan" if 0 <= dan_suffix_max else tname
        return {
            "dan": round(d_val, 4),
            "dp_7k": 0.0,
            "tier_idx": 0,
            "tier_7k": tier_7k,
            "sublevel_7k": "Low",
        }
    if d_val >= edges[-1]:
        span = max(edges[-1] - edges[-2], 1e-9)
        dp_raw = float(n_tiers) + (d_val - edges[-1]) / span
        return {
            "dan": round(d_val, 4),
            "dp_7k": _trunc2(dp_raw),
            "tier_idx": n_tiers,
            "tier_7k": beyond_name,
            "sublevel_7k": "Beyond",
        }

    tier_idx = n_tiers - 1
    dp_raw = float(n_tiers - 1) + 0.99
    for idx in range(n_tiers):
        if edges[idx] <= d_val < edges[idx + 1]:
            span = max(edges[idx + 1] - edges[idx], 1e-9)
            tier_idx = idx
            dp_raw = float(idx) + (d_val - edges[idx]) / span
            break
    dp_7k = min(tier_idx + 0.99, _trunc2(dp_raw))
    frac = round(dp_7k - tier_idx, 2)
    tname = tier_names[tier_idx]
    tier_7k = f"{tname} Dan" if tier_idx <= dan_suffix_max else tname
    return {
        "dan": round(d_val, 4),
        "dp_7k": dp_7k,
        "tier_idx": tier_idx,
        "tier_7k": tier_7k,
        "sublevel_7k": _sublevel_from_frac(frac),
    }


# ── Pure-NumPy Strictly-Monotone Model Evaluators ─────────────────────────────

def eval_monotone_model_np(md: Dict[str, Any], X_raw: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Pure-NumPy inference for exported MonotoneLinearSpline7K, CleanMinMaxNet7K, or MonotoneNet7K."""
    X = np.atleast_2d(np.asarray(X_raw, dtype=np.float64))
    mu = np.asarray(md["mu"], dtype=np.float64)
    if X.shape[1] > len(mu):
        X = X[:, :len(mu)]
    sd = np.maximum(np.asarray(md["sd"], dtype=np.float64), 1e-6)
    xs = (X - mu) / sd
    kind = md["kind"]
    if kind == "monotone_linear_spline":
        z = xs @ np.asarray(md["w"], dtype=np.float64)
    elif kind == "clean_minmax_net_7k":
        wf = np.asarray(md["w_full"], dtype=np.float64)
        z_full = xs[:, md["full_cols"]] @ wf
        lanes = []
        for j, cols in enumerate(md["spec_cols"]):
            wj = np.asarray(md["w_specs"][j], dtype=np.float64)
            lanes.append(float(md["spec_scales"][j]) * (xs[:, cols] @ wj) + float(md["spec_shifts"][j]))
        L = np.column_stack(lanes)
        tx = float(md["smax_tau"])
        ax = tx * L
        mx = np.max(ax, axis=1, keepdims=True)
        z_spec = (mx[:, 0] + np.log(np.sum(np.exp(ax - mx), axis=1))) / tx
        tm = float(md["smin_tau"])
        pair = np.column_stack([z_full, z_spec + float(md["smin_delta"])])
        am = -tm * pair
        mm = np.max(am, axis=1, keepdims=True)
        z_cap = -(mm[:, 0] + np.log(np.sum(np.exp(am - mm), axis=1))) / tm
        a_f = float(md["blend_a_full"])
        W1 = np.asarray(md["W1"], dtype=np.float64)
        b1 = np.asarray(md["b1"], dtype=np.float64)
        w2 = np.asarray(md["w2"], dtype=np.float64)
        z_mlp = np.tanh(xs @ W1.T + b1) @ w2
        z = (1.0 - a_f) * z_cap + a_f * z_full + z_mlp
    else:
        w_sk = np.asarray(md["w_skip"], dtype=np.float64)
        W1 = np.asarray(md["W1"], dtype=np.float64)
        b1 = np.asarray(md["b1"], dtype=np.float64)
        w2 = np.asarray(md["w2"], dtype=np.float64)
        z_lin = xs @ w_sk
        z_mlp = np.tanh(xs @ W1.T + b1) @ w2
        cols = md["smin_cols"]
        tau = float(md["smin_tau"])
        lpi = np.asarray(md["smin_log_pi"], dtype=np.float64)
        sh = np.asarray(md["smin_shifts"], dtype=np.float64)
        arg = lpi[None, :] - tau * (xs[:, cols] + sh[None, :])
        m_a = np.max(arg, axis=1, keepdims=True)
        z_smin = -(m_a[:, 0] + np.log(np.sum(np.exp(arg - m_a), axis=1))) / tau
        a_sm = float(md["smin_a"])
        a_sx = float(md.get("smax_a", 0.0))
        if a_sx > 0.0:
            cols_x = md["smax_cols"]
            tau_x = float(md["smax_tau"])
            lpix = np.asarray(md["smax_log_pi"], dtype=np.float64)
            shx = np.asarray(md["smax_shifts"], dtype=np.float64)
            argx = lpix[None, :] + tau_x * (xs[:, cols_x] + shx[None, :])
            m_x = np.max(argx, axis=1, keepdims=True)
            z_smax = (m_x[:, 0] + np.log(np.sum(np.exp(argx - m_x), axis=1))) / tau_x
        else:
            z_smax = 0.0
        z = (1.0 - a_sm - a_sx) * z_lin + a_sm * z_smin + a_sx * z_smax + z_mlp

    kx = np.asarray(md["kx"], dtype=np.float64)
    ky = np.asarray(md["ky"], dtype=np.float64)
    sl_lo = (ky[1] - ky[0]) / max(kx[1] - kx[0], 1e-9)
    sl_hi = (ky[-1] - ky[-2]) / max(kx[-1] - kx[-2], 1e-9)
    dan = np.interp(z, kx, ky)
    dan = np.where(z < kx[0], ky[0] + sl_lo * (z - kx[0]), dan)
    dan = np.where(z > kx[-1], ky[-1] + sl_hi * (z - kx[-1]), dan)
    return z, dan


def eval_skillset_head_np(hd: Dict[str, Any], X_all: np.ndarray) -> np.ndarray:
    X = np.atleast_2d(np.asarray(X_all, dtype=np.float64))
    _, dan = eval_monotone_model_np(hd, X[:, hd["cols"]])
    return dan


def build_enriched_type_features_np(P_pat: np.ndarray, X_ch: np.ndarray) -> np.ndarray:
    """Build 32 strictly mirror-invariant physical + pattern features for primary-type classification."""
    P = np.atleast_2d(np.asarray(P_pat, dtype=np.float64))
    X = np.atleast_2d(np.asarray(X_ch, dtype=np.float64))
    c_rel = np.column_stack([
        X[:, 2] - X[:, 0], X[:, 3] - X[:, 0], X[:, 4] - X[:, 0], X[:, 5] - X[:, 0], X[:, 6] - X[:, 0],
        X[:, 5] - X[:, 6], X[:, 2] - X[:, 6], X[:, 4] - X[:, 5],
    ])
    ratios = np.column_stack([
        P[:, 4] / (P[:, 3] + 0.15), P[:, 1] * P[:, 3], P[:, 0] * (1.0 - P[:, 3]),
        P[:, 6] * P[:, 12], P[:, 6] / (P[:, 4] + 0.05), P[:, 12] / (P[:, 14] + 0.15),
        P[:, 3] / (P[:, 2] + 0.5), np.log1p(P[:, 0]) - np.log1p(P[:, 1]),
    ])
    return np.hstack([P, ratios, c_rel])


def predict_primary_type_np(clf: Dict[str, Any], excess_4: np.ndarray, P_feat: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    X = np.hstack([np.atleast_2d(excess_4), np.atleast_2d(P_feat)]) if clf.get("use_patterns", True) else np.atleast_2d(excess_4)
    mu = np.asarray(clf["mu"], dtype=np.float64)
    sd = np.maximum(np.asarray(clf["sd"], dtype=np.float64), 1e-5)
    W = np.asarray(clf["W"], dtype=np.float64)
    b = np.asarray(clf["b"], dtype=np.float64)
    logits = ((X - mu) / sd) @ W.T + b
    logits -= np.max(logits, axis=1, keepdims=True)
    probs = np.exp(logits)
    probs /= np.sum(probs, axis=1, keepdims=True)
    return np.argmax(probs, axis=1), probs


def eval_confidence_np(
    conf_m: Dict[str, Any],
    X: np.ndarray,
    P: np.ndarray,
    ensemble_std: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return (confidence in [0.05, 0.99], mahalanobis_dist)."""
    Z = np.hstack([np.atleast_2d(X), np.atleast_2d(P)]).astype(np.float64)
    mu = np.asarray(conf_m["mu"], dtype=np.float64)
    sd = np.maximum(np.asarray(conf_m["sd"], dtype=np.float64), 1e-4)
    inv_cov = np.asarray(conf_m["inv_cov"], dtype=np.float64)
    Zn = (Z - mu) / sd
    d2 = np.einsum("ij,jk,ik->i", Zn, inv_cov, Zn)
    dist = np.sqrt(np.maximum(d2, 0.0))
    d_p50 = float(conf_m["d_p50"])
    d_p99 = max(float(conf_m["d_p99"]), d_p50 + 1.0)
    z_ood = np.maximum(0.0, (dist - d_p50) / (d_p99 - d_p50))
    c_ood = np.exp(-0.55 * (z_ood ** 1.6))
    if ensemble_std is not None:
        c_ens = np.exp(-1.1 * np.asarray(ensemble_std, dtype=np.float64))
        conf = np.clip(c_ood * c_ens, 0.05, 0.99)
    else:
        conf = np.clip(c_ood, 0.05, 0.99)
    return conf, dist


# ── True Multi-Song Marathon Rule (>= 4 songs AND >= 6 minutes) ───────────────

def _split_marathon_single_pass_7k(
    chart: Chart7K,
    min_total_s: float,
    min_songs: int,
    min_gap_ms: float,
    min_seg_s: float,
    min_seg_notes: int,
) -> List[Tuple[Chart7K, float]]:
    """Single-pass marathon splitter returning [(segment_chart, start_offset_ms_relative_to_first_note), ...]."""
    rate_scale = max(1e-6, float(chart.rate))
    dur_1x = chart.duration_s * rate_scale
    if dur_1x < min_total_s or chart.n_rows < 20 or chart.n_notes < min_songs * min_seg_notes:
        return [(chart, 0.0)]
    rt = chart.row_times
    gap_thresh_ms = min_gap_ms / rate_scale
    gap_idxs = np.where(np.diff(rt) >= gap_thresh_ms)[0]
    if len(gap_idxs) < (min_songs - 1):
        return [(chart, 0.0)]

    # Build raw contiguous row spans separated by >= min_gap_ms (1.0x), then coalesce short spans (< min_seg_s)
    # into their adjacent span across the smaller gap so no notes are ever discarded.
    bounds = [0] + [int(g) + 1 for g in gap_idxs] + [len(rt)]
    spans: List[List[int]] = [[bounds[k], bounds[k + 1]] for k in range(len(bounds) - 1)]

    def _span_valid(a: int, b: int) -> bool:
        dur_s_1x = (rt[b - 1] - rt[a]) * 1e-3 * rate_scale
        if dur_s_1x < min_seg_s:
            return False
        t_lo = rt[a] - 0.5
        t_hi = rt[b - 1] + 0.5
        return int(np.sum((chart.note_times >= t_lo) & (chart.note_times <= t_hi))) >= min_seg_notes

    changed = True
    while changed and len(spans) > 1:
        changed = False
        for k in range(len(spans)):
            if not _span_valid(spans[k][0], spans[k][1]):
                if k == 0:
                    spans[1][0] = spans[0][0]
                    del spans[0]
                elif k == len(spans) - 1:
                    spans[-2][1] = spans[-1][1]
                    del spans[-1]
                else:
                    gap_left = rt[spans[k][0]] - rt[spans[k - 1][1] - 1]
                    gap_right = rt[spans[k + 1][0]] - rt[spans[k][1] - 1]
                    if gap_left <= gap_right:
                        spans[k - 1][1] = spans[k][1]
                    else:
                        spans[k + 1][0] = spans[k][0]
                    del spans[k]
                changed = True
                break

    if len(spans) < min_songs:
        return [(chart, 0.0)]

    chart_t0 = float(chart.note_times[0]) if len(chart.note_times) > 0 else float(rt[0])
    segs: List[Tuple[Chart7K, float]] = []
    for a, b in spans:
        t_lo = rt[a] - 0.5
        t_hi = rt[b - 1] + 0.5
        m = (chart.note_times >= t_lo) & (chart.note_times <= t_hi)
        seg_nt = chart.note_times[m]
        seg_off_ms = float(seg_nt.min()) - chart_t0 if len(seg_nt) > 0 else float(rt[a] - rt[0])
        seg_chart = build_chart_7k_from_notes(
            seg_nt,
            chart.note_cols[m],
            chart.note_is_ln[m],
            chart.note_end_times[m],
            od=chart.od,
            rate=chart.rate,
            title=chart.title,
            artist=chart.artist,
            version=chart.version,
            creator=chart.creator,
            source_path=chart.source_path,
        )
        segs.append((seg_chart, max(0.0, seg_off_ms)))
    return segs if len(segs) >= min_songs else [(chart, 0.0)]


def split_marathon_segments_with_offsets_7k(
    chart: Chart7K,
    min_total_s: float = MARATHON_MIN_DURATION_S,
    min_songs: int = MARATHON_MIN_SONGS,
    min_gap_ms: float = MARATHON_MIN_GAP_MS,
    min_seg_s: float = MARATHON_MIN_SEG_S,
    min_seg_notes: int = MARATHON_MIN_SEG_NOTES,
    fallback_gap_ms: Optional[float] = MARATHON_FALLBACK_GAP_MS,
) -> List[Tuple[Chart7K, float]]:
    """
    Detect true multi-song marathon courses ONLY (>= 4 songs AND >= 6 minutes total at 1.0x).
    Two-pass gap detection: primary pass at `min_gap_ms` (5.0 s), fallback pass at `fallback_gap_ms` (3.0 s)
    only when primary finds < 4 segments. Thresholds are evaluated in native 1.0x time (`* chart.rate`).
    Returns [(segment_chart, start_offset_ms_relative_to_first_note), ...] with rate already applied.
    Normal single songs (0 / 7,754) return [(chart, 0.0)] untouched.
    """
    segs = _split_marathon_single_pass_7k(
        chart, min_total_s=min_total_s, min_songs=min_songs,
        min_gap_ms=min_gap_ms, min_seg_s=min_seg_s, min_seg_notes=min_seg_notes,
    )
    if len(segs) >= min_songs:
        return segs
    if fallback_gap_ms is not None and fallback_gap_ms < min_gap_ms:
        segs_fb = _split_marathon_single_pass_7k(
            chart, min_total_s=min_total_s, min_songs=min_songs,
            min_gap_ms=fallback_gap_ms, min_seg_s=min_seg_s, min_seg_notes=min_seg_notes,
        )
        if len(segs_fb) >= min_songs:
            return segs_fb
    return [(chart, 0.0)]


def split_marathon_segments_7k(
    chart: Chart7K,
    min_total_s: float = MARATHON_MIN_DURATION_S,
    min_songs: int = MARATHON_MIN_SONGS,
    min_gap_ms: float = MARATHON_MIN_GAP_MS,
    min_seg_s: float = MARATHON_MIN_SEG_S,
    min_seg_notes: int = MARATHON_MIN_SEG_NOTES,
    fallback_gap_ms: Optional[float] = MARATHON_FALLBACK_GAP_MS,
) -> List[Chart7K]:
    """Return list of segment Chart7K objects (>= 4 for true marathons, 1 for normal single songs)."""
    return [
        seg_c
        for seg_c, _ in split_marathon_segments_with_offsets_7k(
            chart,
            min_total_s=min_total_s,
            min_songs=min_songs,
            min_gap_ms=min_gap_ms,
            min_seg_s=min_seg_s,
            min_seg_notes=min_seg_notes,
            fallback_gap_ms=fallback_gap_ms,
        )
    ]


def combine_marathon_dan_96pct(
    song_dans: Sequence[float],
    song_notes: Sequence[int],
    alpha: float = 0.65,
    endur_beta: float = 0.06,
) -> float:
    """First-principles 96% passing marathon Dan (note-weighted LogSumExp + gentle endurance term)."""
    sd = np.asarray(song_dans, dtype=np.float64)
    sn = np.maximum(np.asarray(song_notes, dtype=np.float64), 1.0)
    w = sn / sn.sum()
    m = float(np.max(sd))
    return float(m + math.log(float(np.sum(w * np.exp(alpha * (sd - m))))) / alpha + endur_beta * math.log(max(1, len(sd))))


# ── Difficulty / Strain Graph Builder (<= 300 pts, DanOverlay UI compatible) ──

def build_strain_graph_7k(
    breakdown: Optional[Dict[str, Any]],
    max_points: int = 300,
) -> Optional[Dict[str, List[float]]]:
    """Build lightweight time-series motor-strain curve (<= 300 pts) from physics breakdown."""
    if not breakdown:
        return None
    rt = breakdown.get("row_times_s")
    sc = breakdown.get("strain_curve_rows")
    if not rt or not sc or len(rt) < 2:
        return None
    t_arr = np.asarray(rt, dtype=np.float64) * 1000.0
    v_arr = np.sqrt(np.maximum(0.0, np.asarray(sc, dtype=np.float64)))
    n = len(t_arr)
    if n > max_points:
        idx = np.round(np.linspace(0, n - 1, max_points)).astype(int)
        t_arr = t_arr[idx]
        v_arr = v_arr[idx]
    return {
        "values": [round(float(v), 4) for v in v_arr],
        "times": [round(float(t), 2) for t in t_arr],
    }


# ── Structured Result & Engine Class ──────────────────────────────────────────

@dataclass
class ISOR7KResult:
    supported: bool
    dan: Optional[float]
    dp_7k: Optional[float]
    tier_idx: Optional[int]
    tier_7k: Optional[str]
    sublevel_7k: Optional[str]
    skillsets_7k: Dict[str, float]
    skillsets_dp_7k: Dict[str, float]
    primary_type: Optional[str]
    type_probabilities: Dict[str, float]
    confidence: float
    ood_distance: float
    ensemble_std: float
    ln_ratio: float
    out_of_scope_ln: bool
    chart_class: str
    n_notes: int
    duration_s: float
    rate: float
    mirror: bool
    od_eval: float
    is_marathon: bool
    marathon_songs: Optional[List[Dict[str, Any]]]
    breakdown: Dict[str, float]
    strain_graph: Optional[Dict[str, List[float]]]
    latency_ms: float
    engine_version: str
    model_sha256: str
    scale: str = DEFAULT_SCALE_7K
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None
    message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ISOR7KEngine:
    """Self-contained ISOR 7K Regular pure-NumPy inference engine."""

    def __init__(
        self,
        bundle: Dict[str, Any],
        model_sha256: str = "",
        scales_config: Optional[Dict[str, Any]] = None,
    ):
        self.bundle = bundle
        self.version = str(bundle.get("version", "isor_7k_regular_v2"))
        self.ln_max_ratio = float(bundle.get("ln_max_ratio", MAX_REGULAR_LN_RATIO))
        self.physics_params = MotorPhysics7KParams.from_dict(bundle["motor_physics"])
        self.general_dan_model = bundle["general_dan_model"]
        self.confidence_ensemble_heads = list(bundle.get("confidence_ensemble_heads") or [])
        self.skillset_models = dict(bundle["skillset_models"])
        self.primary_type_classifier = bundle["primary_type_classifier"]
        self.confidence_ood_model = bundle["confidence_ood_model"]
        self.model_sha256 = model_sha256
        self.scales_config = scales_config if scales_config is not None else load_scales_config()

    @classmethod
    def load(
        cls,
        model_path: Optional[str] = None,
        scales_path: Optional[str] = None,
    ) -> "ISOR7KEngine":
        if model_path is None:
            model_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "isor_7k_model.json")
        with open(model_path, "rb") as fh:
            raw = fh.read()
        sha = hashlib.sha256(raw).hexdigest()
        bundle = json.loads(raw.decode("utf-8"))
        scales_cfg = load_scales_config(scales_path)
        return cls(bundle, model_sha256=sha, scales_config=scales_cfg)

    def _eval_single_segment(
        self,
        chart: Chart7K,
        od: float = 8.0,
        include_strain_graph: bool = True,
    ) -> Dict[str, Any]:
        ev = evaluate_chart_7k_multichannel(chart, self.physics_params, od=od, return_breakdown=include_strain_graph)
        x = np.array([[ev["channels"][k] for k in CHANNEL_NAMES_7K]], dtype=np.float64)
        _, dg_arr = eval_monotone_model_np(self.general_dan_model, x)
        dg = float(dg_arr[0])
        sk_d = {tp: float(eval_skillset_head_np(self.skillset_models[tp], x)[0]) for tp in TYPE_ORDER_7K}
        pat_d = ev["pattern_profile"]
        pv = np.array([[pat_d[k] for k in PATTERN_FEATURE_NAMES_7K]], dtype=np.float64)
        tp_f = build_enriched_type_features_np(pv, x)
        exc = np.array([[sk_d[tp] - dg for tp in TYPE_ORDER_7K]], dtype=np.float64)
        p_idx, probs = predict_primary_type_np(self.primary_type_classifier, exc, tp_f)
        if self.confidence_ensemble_heads:
            f_std = float(np.std([eval_monotone_model_np(mf, x)[1][0] for mf in self.confidence_ensemble_heads]))
        else:
            f_std = 0.0
        conf_arr, dist_arr = eval_confidence_np(self.confidence_ood_model, x, pv, ensemble_std=np.array([f_std]))
        bd_raw = ev.get("breakdown") if include_strain_graph else None
        strain_graph = build_strain_graph_7k(bd_raw) if include_strain_graph else None
        bd_clean = {}
        if isinstance(bd_raw, dict):
            bd_clean = {
                k: float(v)
                for k, v in bd_raw.items()
                if k not in ("row_times_s", "strain_curve_rows") and isinstance(v, (int, float))
            }
        return {
            "dan": dg,
            "skills": sk_d,
            "primary_type": TYPE_ORDER_7K[int(p_idx[0])],
            "type_probs": {tp: round(float(probs[0, i]), 4) for i, tp in enumerate(TYPE_ORDER_7K)},
            "confidence": float(conf_arr[0]),
            "ood_dist": float(dist_arr[0]),
            "ensemble_std": f_std,
            "breakdown": bd_clean,
            "strain_graph": strain_graph,
            "best_thumb_mode": ev.get("best_thumb_mode", "left"),
        }

    def estimate_chart(
        self,
        chart: Chart7K,
        *,
        od: float = 8.0,
        mirror: bool = False,
        include_strain_graph: bool = True,
        strict_domain: bool = False,
        scale: str = DEFAULT_SCALE_7K,
    ) -> ISOR7KResult:
        """Evaluate an already-parsed Chart7K (pure NumPy, never raises on domain rejection)."""
        t0 = time.perf_counter()
        scale_key = str(scale or DEFAULT_SCALE_7K).strip().lower()
        if scale_key != "course" and scale_key not in self.scales_config.get("scales", {}):
            return self._error_result(
                "invalid_scale",
                f"Unknown 7K scale: {scale!r} (available: {sorted(self.scales_config.get('scales', {}).keys())}).",
                chart.rate, mirror, od, t0, scale=scale_key,
            )
        c_eval = mirror_chart_7k(chart) if mirror else chart

        # 1. Empty / too-short domain checks (hard floor: >= 10 notes & >= 2.0s; strict: >= 20 notes & >= 5.0s)
        if c_eval.n_notes == 0:
            return ISOR7KResult(
                supported=False, dan=None, dp_7k=None, tier_idx=None, tier_7k=None, sublevel_7k=None,
                skillsets_7k={}, skillsets_dp_7k={}, primary_type=None, type_probabilities={},
                confidence=0.0, ood_distance=0.0, ensemble_std=0.0, ln_ratio=0.0, out_of_scope_ln=False,
                chart_class="empty", n_notes=0, duration_s=0.0, rate=float(c_eval.rate), mirror=bool(mirror),
                od_eval=float(od), is_marathon=False, marathon_songs=None, breakdown={}, strain_graph=None,
                latency_ms=round(1000.0 * (time.perf_counter() - t0), 2), engine_version=self.version,
                model_sha256=self.model_sha256, scale=scale_key, warnings=["empty_chart"], error="empty_chart",
                message="7K beatmap contains no notes.",
            )

        min_notes = 20 if strict_domain else 10
        min_dur = 5.0 if strict_domain else 2.0
        if c_eval.n_notes < min_notes or c_eval.duration_s < min_dur:
            return ISOR7KResult(
                supported=False, dan=None, dp_7k=None, tier_idx=None, tier_7k=None, sublevel_7k=None,
                skillsets_7k={}, skillsets_dp_7k={}, primary_type=None, type_probabilities={},
                confidence=0.0, ood_distance=0.0, ensemble_std=0.0, ln_ratio=round(float(c_eval.ln_ratio), 4),
                out_of_scope_ln=bool(c_eval.ln_ratio > self.ln_max_ratio), chart_class=c_eval.chart_class,
                n_notes=int(c_eval.n_notes), duration_s=round(float(c_eval.duration_s), 2), rate=float(c_eval.rate),
                mirror=bool(mirror), od_eval=float(od), is_marathon=False, marathon_songs=None, breakdown={},
                strain_graph=None, latency_ms=round(1000.0 * (time.perf_counter() - t0), 2),
                engine_version=self.version, model_sha256=self.model_sha256, scale=scale_key,
                warnings=["chart_too_short"], error="chart_too_short",
                message=f"7K beatmap is too short ({c_eval.n_notes} notes, {c_eval.duration_s:.1f} s; minimum {min_notes} notes and {min_dur:.0f} s).",
            )

        # 2. Strict > 18% LN out-of-scope refusal (NEVER return a Dan as if it were valid!)
        if c_eval.ln_ratio > self.ln_max_ratio:
            return ISOR7KResult(
                supported=False, dan=None, dp_7k=None, tier_idx=None, tier_7k=None, sublevel_7k=None,
                skillsets_7k={}, skillsets_dp_7k={}, primary_type=None, type_probabilities={},
                confidence=0.0, ood_distance=0.0, ensemble_std=0.0, ln_ratio=round(float(c_eval.ln_ratio), 4),
                out_of_scope_ln=True, chart_class="ln", n_notes=int(c_eval.n_notes),
                duration_s=round(float(c_eval.duration_s), 2), rate=float(c_eval.rate), mirror=bool(mirror),
                od_eval=float(od), is_marathon=False, marathon_songs=None, breakdown={}, strain_graph=None,
                latency_ms=round(1000.0 * (time.perf_counter() - t0), 2), engine_version=self.version,
                model_sha256=self.model_sha256, scale=scale_key, warnings=["ln_ratio_exceeds_18pct"],
                error="ln_out_of_scope",
                message=f"ISOR 7K Regular does not cover charts with > 18% LN (this chart has {c_eval.ln_ratio * 100.0:.1f}% LN).",
            )

        def _sk_dp(val: float) -> float:
            if scale_key == "course":
                return _trunc2(val + 0.5)
            return float(format_dan_7k_display(val, scale=scale_key, scales_config=self.scales_config)["dp_7k"])

        # 3. True marathon rule (>= 4 songs AND >= 6 minutes) vs normal whole-chart evaluation
        segs_with_off = split_marathon_segments_with_offsets_7k(c_eval)
        if len(segs_with_off) >= MARATHON_MIN_SONGS:
            segs = [s_c for s_c, _ in segs_with_off]
            seg_offsets_ms = [off_ms for _, off_ms in segs_with_off]
            seg_evals = [self._eval_single_segment(s_c, od=od, include_strain_graph=include_strain_graph) for s_c in segs]
            seg_dans = [se["dan"] for se in seg_evals]
            seg_notes = [int(s_c.n_notes) for s_c in segs]
            mar_dan = combine_marathon_dan_96pct(seg_dans, seg_notes)
            disp = format_dan_7k_display(mar_dan, scale=scale_key, scales_config=self.scales_config)

            # Marathon skillset difficulties: max across constituent songs
            mar_sk = {tp: float(max(se["skills"][tp] for se in seg_evals)) for tp in TYPE_ORDER_7K}
            mar_sk_dp = {tp: _sk_dp(mar_sk[tp]) for tp in TYPE_ORDER_7K}
            # Primary type of marathon: skill with highest excess over marathon Dan
            p_tp = max(TYPE_ORDER_7K, key=lambda tp: mar_sk[tp] - mar_dan)
            # Average type probabilities across songs
            avg_probs = {
                tp: round(float(np.mean([se["type_probs"][tp] for se in seg_evals])), 4)
                for tp in TYPE_ORDER_7K
            }
            # Concatenate per-song strain graphs using each song's REAL start relative to the first note (rate-scaled)
            strain_graph = None
            if include_strain_graph and len(c_eval.row_times) > 0:
                all_t, all_v = [], []
                for t_off_ms, se in zip(seg_offsets_ms, seg_evals):
                    sg = se.get("strain_graph")
                    if sg and sg.get("times"):
                        all_t.extend([t + t_off_ms for t in sg["times"]])
                        all_v.extend(sg["values"])
                if len(all_t) >= 2:
                    t_arr = np.asarray(all_t, dtype=np.float64)
                    v_arr = np.asarray(all_v, dtype=np.float64)
                    if len(t_arr) > 300:
                        idx = np.round(np.linspace(0, len(t_arr) - 1, 300)).astype(int)
                        t_arr, v_arr = t_arr[idx], v_arr[idx]
                    strain_graph = {
                        "values": [round(float(v), 4) for v in v_arr],
                        "times": [round(float(t), 2) for t in t_arr],
                    }

            marathon_songs = []
            for s_i, (s_c, se) in enumerate(zip(segs, seg_evals), 1):
                sd_disp = format_dan_7k_display(se["dan"], scale=scale_key, scales_config=self.scales_config)
                marathon_songs.append({
                    "song_index": s_i,
                    "dan": round(se["dan"], 4),
                    "dp_7k": sd_disp["dp_7k"],
                    "tier_7k": sd_disp["tier_7k"],
                    "sublevel_7k": sd_disp["sublevel_7k"],
                    "skillsets_7k": {tp: round(se["skills"][tp], 4) for tp in TYPE_ORDER_7K},
                    "primary_type": se["primary_type"],
                    "confidence": round(se["confidence"], 4),
                    "note_count": int(s_c.n_notes),
                    "duration_s": round(float(s_c.duration_s), 2),
                })

            bd_avg: Dict[str, float] = {}
            if seg_evals and seg_evals[0]["breakdown"]:
                for bk in seg_evals[0]["breakdown"]:
                    bd_avg[bk] = round(float(np.mean([se["breakdown"].get(bk, 0.0) for se in seg_evals])), 3)

            return ISOR7KResult(
                supported=True,
                dan=mar_dan,
                dp_7k=disp["dp_7k"],
                tier_idx=disp["tier_idx"],
                tier_7k=disp["tier_7k"],
                sublevel_7k=disp["sublevel_7k"],
                skillsets_7k={tp: round(mar_sk[tp], 4) for tp in TYPE_ORDER_7K},
                skillsets_dp_7k=mar_sk_dp,
                primary_type=p_tp,
                type_probabilities=avg_probs,
                confidence=round(float(np.min([se["confidence"] for se in seg_evals])), 4),
                ood_distance=round(float(np.max([se["ood_dist"] for se in seg_evals])), 4),
                ensemble_std=round(float(np.mean([se["ensemble_std"] for se in seg_evals])), 4),
                ln_ratio=round(float(c_eval.ln_ratio), 4),
                out_of_scope_ln=False,
                chart_class=c_eval.chart_class,
                n_notes=int(c_eval.n_notes),
                duration_s=round(float(c_eval.duration_s), 2),
                rate=float(c_eval.rate),
                mirror=bool(mirror),
                od_eval=float(od),
                is_marathon=True,
                marathon_songs=marathon_songs,
                breakdown=bd_avg,
                strain_graph=strain_graph,
                latency_ms=round(1000.0 * (time.perf_counter() - t0), 2),
                engine_version=self.version,
                model_sha256=self.model_sha256,
                scale=scale_key,
                warnings=[],
                error=None,
                message=None,
            )

        # Normal single-song whole-chart evaluation
        se = self._eval_single_segment(c_eval, od=od, include_strain_graph=include_strain_graph)
        disp = format_dan_7k_display(se["dan"], scale=scale_key, scales_config=self.scales_config)
        return ISOR7KResult(
            supported=True,
            dan=se["dan"],
            dp_7k=disp["dp_7k"],
            tier_idx=disp["tier_idx"],
            tier_7k=disp["tier_7k"],
            sublevel_7k=disp["sublevel_7k"],
            skillsets_7k={tp: round(se["skills"][tp], 4) for tp in TYPE_ORDER_7K},
            skillsets_dp_7k={tp: _sk_dp(se["skills"][tp]) for tp in TYPE_ORDER_7K},
            primary_type=se["primary_type"],
            type_probabilities=se["type_probs"],
            confidence=round(se["confidence"], 4),
            ood_distance=round(se["ood_dist"], 4),
            ensemble_std=round(se["ensemble_std"], 4),
            ln_ratio=round(float(c_eval.ln_ratio), 4),
            out_of_scope_ln=False,
            chart_class=c_eval.chart_class,
            n_notes=int(c_eval.n_notes),
            duration_s=round(float(c_eval.duration_s), 2),
            rate=float(c_eval.rate),
            mirror=bool(mirror),
            od_eval=float(od),
            is_marathon=False,
            marathon_songs=None,
            breakdown=se["breakdown"],
            strain_graph=se["strain_graph"],
            latency_ms=round(1000.0 * (time.perf_counter() - t0), 2),
            engine_version=self.version,
            model_sha256=self.model_sha256,
            scale=scale_key,
            warnings=[],
            error=None,
            message=None,
        )

    def estimate_file(
        self,
        osu_path: str,
        *,
        rate: float = 1.0,
        mirror: bool = False,
        od: float = 8.0,
        include_strain_graph: bool = True,
        strict_domain: bool = False,
        scale: str = DEFAULT_SCALE_7K,
    ) -> Tuple[ISOR7KResult, Dict[str, Any]]:
        """Read, inspect, and evaluate a 7K .osu file cleanly without ever raising uncaught exceptions."""
        t0 = time.perf_counter()
        scale_key = str(scale or DEFAULT_SCALE_7K).strip().lower()
        if not osu_path or not isinstance(osu_path, str) or not os.path.isfile(osu_path):
            return self._error_result("file_not_found", "Beatmap .osu file not found.", rate, mirror, od, t0, scale=scale_key), {}
        try:
            with open(osu_path, "r", encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except Exception as exc:  # noqa: BLE001
            return self._error_result("parse_error", f"Failed to read beatmap file: {exc}", rate, mirror, od, t0, scale=scale_key), {}

        chart, err_code, info = inspect_osu_7k_text(text, rate=rate, source_path=osu_path)
        if err_code is not None or chart is None:
            msg_map = {
                "invalid_rate": f"Invalid playback rate: {rate}",
                "parse_error": f"Broken or invalid .osu file ({info.get('reason', 'missing [HitObjects]')}).",
                "not_7k": f"Beatmap is not osu!mania 7K ({info.get('reason', '')}).",
                "empty_chart": "7K beatmap contains no notes.",
            }
            return self._error_result(err_code or "parse_error", msg_map.get(err_code or "", "Parse error."), rate, mirror, od, t0, scale=scale_key), info

        res = self.estimate_chart(
            chart,
            od=od,
            mirror=mirror,
            include_strain_graph=include_strain_graph,
            strict_domain=strict_domain,
            scale=scale_key,
        )
        return res, info

    def _error_result(
        self,
        code: str,
        message: str,
        rate: float,
        mirror: bool,
        od: float,
        t0: float,
        scale: str = DEFAULT_SCALE_7K,
    ) -> ISOR7KResult:
        try:
            r_clean = float(rate) if np.isfinite(float(rate)) else 1.0
        except Exception:  # noqa: BLE001
            r_clean = 1.0
        return ISOR7KResult(
            supported=False, dan=None, dp_7k=None, tier_idx=None, tier_7k=None, sublevel_7k=None,
            skillsets_7k={}, skillsets_dp_7k={}, primary_type=None, type_probabilities={},
            confidence=0.0, ood_distance=0.0, ensemble_std=0.0, ln_ratio=0.0, out_of_scope_ln=False,
            chart_class="invalid", n_notes=0, duration_s=0.0, rate=r_clean, mirror=bool(mirror),
            od_eval=float(od), is_marathon=False, marathon_songs=None, breakdown={}, strain_graph=None,
            latency_ms=round(1000.0 * (time.perf_counter() - t0), 2), engine_version=self.version,
            model_sha256=self.model_sha256, scale=scale, warnings=[code], error=code, message=message,
        )
