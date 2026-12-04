"""
isor_engine.py -- ISOR: Isotonic Strain Organic Residual.

Alternate dan-estimation engine for DanOverlay (osu!mania 4K rice).
Triangulates three continuous human-aligned difficulty vectors
(dp_sr, dp_choke, dp_msd), refines them with an isotonic-trained ridge
corrector (dual-band, benchmark-calibrated), and rescues the official
dan-ladder top scale with a continuous gate. Rate-aware and monotonic
in rate (isotonic SR clamp + native-anchor DP floor). Selectable as an
alternate engine in the overlay; the legacy engine stays untouched.
"""

import bisect
import concurrent.futures
import json
import math
import os
import sys
import threading
from collections import OrderedDict, defaultdict
import numpy as np

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(os.path.dirname(_THIS_DIR))
sys.path.insert(0, _THIS_DIR)
sys.path.insert(0, os.path.join(_PROJECT_ROOT, "src"))
sys.path.insert(0, os.path.join(_PROJECT_ROOT, "src", "02_runtime_bridge"))
sys.path.insert(0, os.path.join(_PROJECT_ROOT, "src", "07_model"))
sys.path.insert(0, os.path.join(_PROJECT_ROOT, "src", "03_engine_reference", "sr_core"))

from parser import parsear_osu_v2, _build_rows as _parser_build_rows
from validator import validate_domain
from feature_extractor import extract_features
from primary_sr_bridge import analyze_primary_sr
from classifier import classify_family
from rhythm_profile import classify_from_parsed
from minacalc_bridge import calc as calculate_msd
from strain import (
    BIO_CONFIG, build_bio_rows, biomech_numeric,
    extract_hand_sym_features, extract_hand_and_e3_features,
    extract_e4_psychometric_features, extract_e4_slices,
    extract_sr_aligned_slices_and_stats, extract_e4_bundle,
)

_ISOR_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=5, thread_name_prefix="ISOR-Worker")
_DP_BRACKET_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=3, thread_name_prefix="ISOR-Bracket")

# ── Dan Definitions ───────────────────────────────────────────────────────────

DAN_ORDER = [
    "1st", "2nd", "3rd", "4th", "5th",
    "6th", "7th", "8th", "9th", "10th",
    "Alpha", "Beta", "Gamma", "Delta", "Epsilon",
    "Zeta", "Eta", "Theta", "Iota", "Kappa"
]

DAN_DISPLAY = {
    "1st": "1st Dan", "2nd": "2nd Dan", "3rd": "3rd Dan",
    "4th": "4th Dan", "5th": "5th Dan", "6th": "6th Dan",
    "7th": "7th Dan", "8th": "8th Dan", "9th": "9th Dan",
    "10th": "10th Dan",
    "Alpha": "Alpha", "Beta": "Beta", "Gamma": "Gamma",
    "Delta": "Delta", "Epsilon": "Epsilon",
    "Zeta": "Zeta", "Eta": "Eta", "Theta": "Theta",
    "Iota": "Iota", "Kappa": "Kappa",
}

SUBLEVEL_QUINTILES = [
    (0.00, 0.20, "Low"),
    (0.20, 0.40, "Mid-Low"),
    (0.40, 0.60, "Mid"),
    (0.60, 0.80, "Mid-High"),
    (0.80, 1.00, "High"),
]

# ── 1. Decoupled Canonical SR Means (1st to Kappa) ───────────────────────────

SKILLSET_SR_MEANS = {
    "jack": {
        "1st": 2.34, "2nd": 2.35, "3rd": 3.17, "4th": 3.48, "5th": 3.98,
        "6th": 4.75, "7th": 4.97, "8th": 5.84, "9th": 5.85, "10th": 6.30,
        "Alpha": 6.45, "Beta": 6.78, "Gamma": 6.95, "Delta": 7.85, "Epsilon": 8.76,
        "Zeta": 9.35, "Eta": 10.38, "Theta": 10.96, "Iota": 12.27, "Kappa": 13.13
    },
    "speed": {
        "1st": 2.94, "2nd": 3.50, "3rd": 3.78, "4th": 4.16, "5th": 4.86,
        "6th": 5.10, "7th": 5.25, "8th": 5.45, "9th": 5.70, "10th": 6.00,
        "Alpha": 6.55, "Beta": 6.80, "Gamma": 7.45, "Delta": 7.76, "Epsilon": 9.16,
        "Zeta": 9.55, "Eta": 10.05, "Theta": 10.67, "Iota": 11.16, "Kappa": 12.05
    },
    "stamina": {
        "1st": 3.38, "2nd": 3.48, "3rd": 3.79, "4th": 4.69, "5th": 5.23,
        "6th": 5.65, "7th": 5.75, "8th": 6.15, "9th": 6.26, "10th": 6.45,
        "Alpha": 6.58, "Beta": 6.88, "Gamma": 7.35, "Delta": 7.85, "Epsilon": 8.92,
        "Zeta": 9.60, "Eta": 9.96, "Theta": 10.81, "Iota": 11.66, "Kappa": 12.41
    },
    "tech": {
        "1st": 2.84, "2nd": 3.08, "3rd": 3.09, "4th": 3.90, "5th": 4.18,
        "6th": 4.50, "7th": 5.43, "8th": 5.69, "9th": 6.31, "10th": 6.55,
        "Alpha": 6.62, "Beta": 6.85, "Gamma": 7.30, "Delta": 8.17, "Epsilon": 9.22,
        "Zeta": 9.60, "Eta": 10.25, "Theta": 10.64, "Iota": 11.69, "Kappa": 12.10
    },
    "general": {
        "1st": 2.94, "2nd": 3.23, "3rd": 3.51, "4th": 4.16, "5th": 4.71,
        "6th": 5.12, "7th": 5.36, "8th": 5.80, "9th": 6.00, "10th": 6.25,
        "Alpha": 6.50, "Beta": 6.80, "Gamma": 7.35, "Delta": 7.85, "Epsilon": 9.00,
        "Zeta": 9.40, "Eta": 10.13, "Theta": 10.74, "Iota": 11.68, "Kappa": 12.25
    }
}

# ── 2. Canonical Choke Point 10s NPS Benchmarks by Skillset ───────────────────

SKILLSET_CHOKE_MEANS = {
    "speed": {
        "1st": 11.5, "2nd": 13.0, "3rd": 14.5, "4th": 16.0, "5th": 18.0,
        "6th": 18.5, "7th": 19.2, "8th": 19.8, "9th": 20.4, "10th": 21.0,
        "Alpha": 25.2, "Beta": 26.5, "Gamma": 28.0, "Delta": 30.0, "Epsilon": 31.8,
        "Zeta": 35.0, "Eta": 36.5, "Theta": 41.5, "Iota": 45.0, "Kappa": 49.0
    },
    "stamina": {
        "1st": 12.9, "2nd": 15.4, "3rd": 15.5, "4th": 17.8, "5th": 23.0,
        "6th": 20.6, "7th": 22.3, "8th": 23.5, "9th": 24.5, "10th": 24.0,
        "Alpha": 24.4, "Beta": 25.5, "Gamma": 28.5, "Delta": 31.4, "Epsilon": 34.0,
        "Zeta": 38.6, "Eta": 42.7, "Theta": 40.3, "Iota": 45.9, "Kappa": 50.0
    },
    "jack": {
        "1st": 10.5, "2nd": 12.0, "3rd": 10.5, "4th": 13.1, "5th": 14.3,
        "6th": 14.4, "7th": 17.9, "8th": 19.5, "9th": 20.5, "10th": 24.8,
        "Alpha": 24.8, "Beta": 26.5, "Gamma": 27.2, "Delta": 31.0, "Epsilon": 34.0,
        "Zeta": 35.2, "Eta": 39.1, "Theta": 45.0, "Iota": 49.3, "Kappa": 53.7
    },
    "tech": {
        "1st": 10.5, "2nd": 12.0, "3rd": 10.5, "4th": 13.1, "5th": 14.3,
        "6th": 14.4, "7th": 17.9, "8th": 19.5, "9th": 20.5, "10th": 21.8,
        "Alpha": 22.5, "Beta": 23.8, "Gamma": 26.0, "Delta": 26.8, "Epsilon": 29.8,
        "Zeta": 36.0, "Eta": 39.2, "Theta": 39.3, "Iota": 42.4, "Kappa": 46.6
    },
    "general": {
        "1st": 11.5, "2nd": 13.5, "3rd": 14.5, "4th": 16.0, "5th": 18.5,
        "6th": 19.5, "7th": 20.5, "8th": 21.5, "9th": 22.5, "10th": 22.8,
        "Alpha": 24.2, "Beta": 25.0, "Gamma": 27.0, "Delta": 30.0, "Epsilon": 32.5,
        "Zeta": 35.5, "Eta": 38.5, "Theta": 42.0, "Iota": 46.0, "Kappa": 50.5
    }
}

# ── Ruler monotonicity sanitization ────────────────────────────────────────────
# Non-monotonic canonical means break interpolate_ruler(): the midpoint
# boundary scheme produces zero-width or inverted zones.  For example the
# jack/tech choke rulers carry 3rd = 10.5 < 2nd = 12.0, which collapses the
# 2nd zone so a 10.5 NPS map interpolates to ~1.5 DP (1st Dan) instead of 3rd.
# Stamina carries 5th = 23.0 > 6th = 20.6, inflating the 5th zone to
# 20.4-21.8 NPS and dragging maps far below their tier.  We fit the closest
# monotone sequence (pool-adjacent-violators) and enforce strictness with a
# minimal epsilon bump, preserving the empirical values as much as possible.

def _isotonic_monotone(values):
    """Pool-adjacent-violators: closest non-decreasing fit of *values*."""
    blocks = [[v] for v in values]
    changed = True
    while changed:
        changed = False
        i = 0
        while i < len(blocks) - 1:
            mean_i = sum(blocks[i]) / len(blocks[i])
            mean_j = sum(blocks[i + 1]) / len(blocks[i + 1])
            if mean_i > mean_j:
                blocks[i] = blocks[i] + blocks[i + 1]
                del blocks[i + 1]
                changed = True
            else:
                i += 1
    flat = []
    for b in blocks:
        flat.extend([sum(b) / len(b)] * len(b))
    out = []
    for v in flat:
        if out and v <= out[-1]:
            v = out[-1] + 0.005
        out.append(v)
    return out


def _sanitize_ruler(means_dict):
    """Return a strictly monotone copy of a {dan: value} ruler."""
    values = [float(means_dict[d]) for d in DAN_ORDER]
    mono = _isotonic_monotone(values)
    return {d: round(mono[i], 3) for i, d in enumerate(DAN_ORDER)}


SKILLSET_CHOKE_MEANS = {
    sk: _sanitize_ruler(ruler)
    for sk, ruler in SKILLSET_CHOKE_MEANS.items()
}


# Diagnostic thresholds for ruler health.  These NEVER modify a ruler; they
# only make silent calibration defects visible at import time.
_RULER_MIN_STEP = 0.05   # two tiers closer than this are indistinguishable
_RULER_MIN_ZONE = 0.15   # interpolation band narrower than this = a cliff

# Top of the output scale.  The ladder's last tier (Kappa) spans DP 20.00-20.99,
# so a Kappa chart must be able to read anywhere inside that band; capping at
# 20.5 truncated its upper half.
_MAX_DP = 20.99


def _report_ruler_health(name, means_dict):
    """Report (do not modify) ruler defects that degrade the interpolation.

    Three classes, all diagnostic only:

      1. non-monotonic means — create zero-width or inverted zones;
      2. collapsed steps — adjacent tiers separated by less than
         ``_RULER_MIN_STEP``, where the signal cannot separate them at all;
      3. narrow zones — a tier whose interpolation band is thinner than
         ``_RULER_MIN_ZONE``, where a tiny signal change moves a whole tier.

    Classes 2 and 3 do not break monotonicity, so the original check let them
    pass silently even though they produce exactly the "this map reads one
    tier high/low" behaviour users report.
    """
    vals = [means_dict[d] for d in DAN_ORDER]
    bad = [i + 1 for i in range(1, len(vals)) if vals[i] <= vals[i - 1]]
    if bad:
        print(f"[prototype] WARNING: {name} non-monotonic at positions {bad}")

    collapsed = [
        f"{DAN_ORDER[i - 1]}->{DAN_ORDER[i]}={vals[i] - vals[i - 1]:+.3f}"
        for i in range(1, len(vals))
        if vals[i] > vals[i - 1] and (vals[i] - vals[i - 1]) < _RULER_MIN_STEP
    ]
    if collapsed:
        print(f"[prototype] NOTE: {name} collapsed steps (<{_RULER_MIN_STEP}): "
              + ", ".join(collapsed))

    narrow = []
    for i, d in enumerate(DAN_ORDER):
        lo = (vals[i - 1] + vals[i]) / 2.0 if i > 0 else vals[0] - (vals[1] - vals[0]) / 2.0
        hi = (vals[i] + vals[i + 1]) / 2.0 if i < len(vals) - 1 else vals[-1] + (vals[-1] - vals[-2]) / 2.0
        if (hi - lo) < _RULER_MIN_ZONE:
            narrow.append(f"{d}={hi - lo:.3f}")
    if narrow:
        print(f"[prototype] NOTE: {name} narrow zones (<{_RULER_MIN_ZONE}): "
              + ", ".join(narrow))


for _sk_name, _sk_ruler in SKILLSET_SR_MEANS.items():
    _report_ruler_health(f"SKILLSET_SR_MEANS[{_sk_name}]", _sk_ruler)

# The choke rulers are PAVA-sanitized above; report the plateaus the fit
# leaves behind (e.g. jack 10th->Alpha collapses to a 0.00 NPS step, which
# makes those two tiers impossible to separate at any density).
for _sk_name, _sk_ruler in SKILLSET_CHOKE_MEANS.items():
    _report_ruler_health(f"SKILLSET_CHOKE_MEANS[{_sk_name}] (post-PAVA)", _sk_ruler)

# ── 3. Canonical MinaCalc MSD Benchmarks (1st to Kappa) ────────────────────────

MSD_MEANS = {
    "1st": 13.5, "2nd": 15.5, "3rd": 16.8, "4th": 18.5, "5th": 20.5,
    "6th": 22.0, "7th": 23.5, "8th": 24.8, "9th": 25.8, "10th": 26.8,
    "Alpha": 27.5, "Beta": 28.5, "Gamma": 30.5, "Delta": 33.0, "Epsilon": 36.0,
    "Zeta": 37.8, "Eta": 40.5, "Theta": 43.5, "Iota": 46.5, "Kappa": 50.0
}

_report_ruler_health("MSD_MEANS", MSD_MEANS)


def _sigmoid(x, k=1.0, x0=0.0):
    z = k * (x - x0)
    z = max(-50.0, min(50.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _softplus(x, beta=20.0):
    """Smooth (C^inf) one-sided rectifier: ~max(0, x), no kink at x=0."""
    z = beta * x
    if z > 50.0:
        return x
    if z < -50.0:
        return math.exp(z) / beta
    return math.log1p(math.exp(z)) / beta


def _mask_transition_entropy(rows):
    """Normalized Shannon entropy of consecutive row-mask bigrams (reading axis).

    High for unpredictable/technical transitions, low for repetitive
    streams/jacks.  Measured orthogonal to SR / choke NPS / MSD overall
    (|r| < 0.15), so it adds an independent dimension to the base.
    """
    masks = []
    for row in rows:
        m = 0
        for c in row.get("cols", ()):
            m |= (1 << int(c))
        masks.append(m)
    if len(masks) < 10:
        return 0.0
    bg = {}
    for a, b in zip(masks[:-1], masks[1:]):
        key = (a, b)
        bg[key] = bg.get(key, 0) + 1
    tot = len(masks) - 1
    H = 0.0
    for v in bg.values():
        p = v / tot
        H -= p * math.log2(p)
    denom = math.log2(min(tot, 225))
    return (H / denom) if denom > 0 else 0.0


# ── Dynamic continuous triangulation weights ──────────────────────────────────
# Static weights (0.50/0.30/0.20) treat every map alike, but each vector has
# blind spots: the Choke ruler is flat at low densities (10.5 NPS spans
# 1st-3rd Dan in jack/tech), and the SR vector dominates when the choke
# signal carries no information.  The weights are therefore smooth functions
# of the signals themselves:
#
#   w_sr   rises when the choke vector is flat (low NPS) AND raw SR carries
#          ranking signal (SR > ~3.0) — the 3rd Dan dead-zone fix.
#   w_msd  rises when SR and Choke disagree by more than ~1.2 DP, letting the
#          independent MinaCalc projection break the tie.
#
# All transitions are sigmoids (no hard gates), and weights are always
# renormalized to sum to 1.0.

_W_BASE_SR = 0.50
_W_BASE_CHOKE = 0.30
_W_BASE_MSD = 0.20
_W_SR_FLAT_GAIN = 0.25
_W_SR_CAP = 0.80
_W_SR_FLAT_K = 1.0
_W_SR_FLAT_X0 = 13.0
_W_SR_SIGNAL_K = 2.0
_W_SR_SIGNAL_X0 = 3.0
_W_MSD_AGREE_GAIN = 0.15
_W_MSD_CAP = 0.35
_W_MSD_AGREE_K = 2.0
_W_MSD_AGREE_X0 = 1.2
_W_CHOKE_FLOOR = 0.05

# ── Continuous BPM frequency factor (pure speed) ──────────────────────────────
# Speed 8th-10th packs differ by only 0.4-1.2 NPS in choke density (19.8-21.0)
# but by 200 -> 220 BPM in rhythmic frequency.  The choke dimension cannot
# separate them, so a smooth BPM term modulates the SR for pure single-note
# streams.  The stream_purity sigmoid is the gate: jacks, stamina jumpstreams
# and tech maps have low purity and receive ~0 boost.

_BPM_GAIN = 0.06
_BPM_PURITY_K = 20.0
_BPM_PURITY_X0 = 0.85
_BPM_K = 0.08
_BPM_X0 = 200.0

# ── Continuous chord-mass anchor (Alpha/Beta boundary) ────────────────────────
# At the same SR, chord mass differentiates tiers: 10th Dan uses jumpstreams,
# Alpha introduces hands, and Speed Alpha (pure stream, ~0% hands) must read
# below Tech Beta (chordstream, >25% hands).  A SIGNED smooth hand_ratio term
# (sigmoid centred at the neutral hand level) nudges low-hand maps down and
# high-hand maps up.

_CHORD_GAIN = 0.35
_CHORD_K = 25.0
_CHORD_X0 = 0.12

# ── Tuned continuous gains (offline calibration, 151-map corpus) ───────────────

_BURST_GAIN = 0.08      # burst SR modulation (reduced: inflates 10th-Alpha jacks)
_JACK2_GAIN = 0.05      # concentrated-jack SR modulation (reduced, same reason)
_DAMP_GAIN = 0.20       # low-tier floor damper strength
_STREAM_STAM_THR = 0.35 # stream family: jump_ratio >= thr -> stamina ruler
_HYBRID_STAM_THR = 0.35 # hybrid family: jump_ratio >= thr -> stamina ruler
_STAM_FAM_THR = 0.25    # stamina family: below this jump_ratio the map is pure-speed
_JD_JACK_THR = 0.15     # structural jack rescue: jack_density >= thr -> jack ruler

# ── Continuous marathon fatigue saturation ────────────────────────────────────
# Uninterrupted handstream marathons (e.g. Angel Dust, 4.5 min) inflate the
# Sunny L5 aggregate: constant density never lets the accumulator decay, so
# the SR reads far above the per-finger demand.  A smooth duration sigmoid
# combined with a consistency factor (1 - density_cv/ref) damps only long,
# constant-density charts; short or varied maps are untouched.

_MARA_CAP = 0.08
_MARA_DUR_K = 0.02
_MARA_DUR_X0 = 200.0
_MARA_CV_REF = 0.4
_FATIGUE_TOTAL_CAP = 0.12


# ── Feature Extraction ────────────────────────────────────────────────────────

def extract_choke_and_local_strains(notes, drain_s, window_ms=10000, stride_ms=250):
    if not notes or drain_s <= 0:
        return {
            "choke_10s_nps": 0.0,
            "mean_nps": 0.0,
            "burst_ratio": 1.0,
            "min_col_delta_ms": 9999.0,
            "jack_burst_density": 0.0
        }

    times = [n[0] for n in notes]
    t_min = times[0]
    t_max = times[-1]
    total_notes = len(notes)
    mean_nps = total_notes / max(drain_s, 1.0)
    n_times = len(times)

    # 10s Rolling Peak Window (linear two-pointer sliding window O(W + N))
    max_notes_window = 0
    t = t_min
    left_idx = 0
    right_idx = 0
    while t <= t_max:
        lo = t
        hi = t + window_ms
        while left_idx < n_times and times[left_idx] < lo:
            left_idx += 1
        while right_idx < n_times and times[right_idx] <= hi:
            right_idx += 1
        c = right_idx - left_idx
        if c > max_notes_window:
            max_notes_window = c
        t += stride_ms

    choke_10s_nps = max_notes_window / (window_ms / 1000.0)
    burst_ratio = choke_10s_nps / max(mean_nps, 1.0)

    # Per-column repetition
    by_col = defaultdict(list)
    for t_val, c_val in notes:
        by_col[c_val].append(t_val)

    col_deltas = []
    jack_burst_count = 0
    for c_val, t_list in by_col.items():
        t_sorted = sorted(t_list)
        for i in range(1, len(t_sorted)):
            dt = t_sorted[i] - t_sorted[i-1]
            col_deltas.append(dt)
            if dt <= 120.0:
                jack_burst_count += 1

    min_col_delta = min(col_deltas) if col_deltas else 9999.0
    jack_burst_density = jack_burst_count / max(total_notes, 1.0)

    return {
        "choke_10s_nps": round(choke_10s_nps, 2),
        "mean_nps": round(mean_nps, 2),
        "burst_ratio": round(burst_ratio, 3),
        "min_col_delta_ms": round(min_col_delta, 1),
        "jack_burst_density": round(jack_burst_density, 3)
    }


# ── Continuous Interpolator Primitive ─────────────────────────────────────────

def _build_ruler_boundaries(mean_dict):
    means = [mean_dict[d] for d in DAN_ORDER]
    n = len(means)
    boundaries = []
    for i in range(n):
        if i > 0:
            lo = (means[i - 1] + means[i]) / 2.0
        else:
            lo = means[0] - (means[1] - means[0]) / 2.0

        if i < n - 1:
            hi = (means[i] + means[i + 1]) / 2.0
        else:
            hi = means[-1] + (means[-1] - means[-2]) / 2.0

        boundaries.append((lo, hi, float(i + 1)))
    return boundaries

_RULER_BOUNDARIES_CACHE = {}


def interpolate_ruler(val, mean_dict):
    """Converts any continuous scalar metric into a 1.0-20.99 DP coordinate."""
    dict_id = id(mean_dict)
    boundaries = _RULER_BOUNDARIES_CACHE.get(dict_id)
    if boundaries is None:
        boundaries = _build_ruler_boundaries(mean_dict)
        _RULER_BOUNDARIES_CACHE[dict_id] = boundaries

    if val < boundaries[0][0]:
        t = max(0.0, (val - (boundaries[0][0] - 1.0)) / 1.0)
        return 1.0 + t * 0.20

    if val >= boundaries[-1][1]:
        return 20.99

    for lo, hi, dp_base in boundaries:
        if lo <= val < hi:
            t = (val - lo) / max(hi - lo, 1e-6)
            return dp_base + t

    return 20.0


# ── Triangulated Multidimensional Engine ──────────────────────────────────────

# Biomechanical strain layer (4th vector). Off by default: the tuned
# triangulation stays untouched until DP_Bio weights are calibrated.
_BIO_ENABLED = False
_BIO_W_BASE = 0.15

# ── Ridge error-corrector (calibrated offline on the VSRG benchmark) ──────────
# dp_final = dp_base + clamp(ridge(bio + msd-role features), Â±cap).
# The deployed model (vsrg_ridge_model.json) is a dual-band ridge: the high
# model is fit on the 11-17+ band (98 features, feature_set sustain_v1) and
# the low model on the 1-10.5 band with official dan-pack augmentation. The
# 80/20 stratified split is used only to REPORT holdout error; the shipped
# coefficients are the full fit on each band. Generalization is measured
# separately on the official dan-pack and practice-pack corpora.
_RIDGE_ENABLED = True
_RIDGE_CAP = 1.0

_RIDGE_MODEL = None
if _RIDGE_ENABLED:
    _data_dir = os.path.join(os.path.dirname(_THIS_DIR), "03_data")
    _candidate_paths = [
        os.path.join(_data_dir, "vsrg_ridge_model.json"),
        os.path.join(_THIS_DIR, "vsrg_ridge_model.json"),
        os.path.join(os.path.dirname(os.path.dirname(_THIS_DIR)), "config", "vsrg_ridge_model.json"),
    ]
    if getattr(sys, "frozen", False):
        _candidate_paths.insert(0, os.path.join(sys._MEIPASS, "config", "vsrg_ridge_model.json"))
    for _rp in _candidate_paths:
        if os.path.exists(_rp):
            try:
                with open(_rp, encoding="utf-8") as _f:
                    _RIDGE_MODEL = json.load(_f)
                break
            except Exception:
                _RIDGE_MODEL = None


# Rice model (config/rice_model.json).
#
# Feeding the engine's own projections to a model that predicts the dan directly,
# instead of recombining them with the linear `lin_base`, is the largest accuracy
# gain this engine has had:
#
#     engine alone                   0.2190   58.59 %
#     model, ungated                 0.1803   67.99 %
#     model, gated dp in [12,15)     0.1754   69.44 %
#
# The gain comes from the model form, not from extra columns: the four
# projections alone reach 65 %, and the feature columns add roughly one point on
# top.  A linear recombination of the same four inputs cannot express what a tree
# can.
#
# The gate exists because outside the band it was validated in the model is worse
# than the engine: measured per band, 9-11 and 11-12 lose about eight points of
# exact rate.  Trees do not extrapolate, so they are not allowed to.
#
# Exported as plain decision trees, so no ML library ships with the app.  Delete
# the file and the engine falls back to the pure physics.
# Canonical rice-model band contract (single source of truth shared with
# offline training and benchmark scripts).  The model predicts `expected`
# directly, while engine `dp` carries a +0.5 offset (`got = dp - 0.5`).
import base64

RICE_MODEL_DP_OFFSET = 0.5
RICE_MODEL_GATE = (12.0, 15.0)


def _hydrate_blin(blin):
    """Hydrate a b_lin block into contiguous float64 NumPy arrays and drop raw JSON lists."""
    bl = dict(blin)
    bl["_mean"] = np.asarray(bl["mean"], dtype=np.float64)
    sc = np.asarray(bl["scale"], dtype=np.float64)
    bl["_scale"] = np.where(sc > 1e-12, sc, 1.0)
    bl["_coef"] = np.asarray(bl["coef"], dtype=np.float64)
    bl["_intercept"] = float(bl["intercept"])
    for raw_k in ("mean", "scale", "coef"):
        bl.pop(raw_k, None)
    return bl


def _compact_trees(trees):
    """Convert JSON nested tree lists into compact immutable tuples (lower RAM + faster walk)."""
    return tuple(tuple(tuple(n) for n in nodes) for nodes in trees)


def _hydrate_kernel_block(kern):
    """Hydrate a single serialized RBF/Matern kernel block into contiguous NumPy arrays."""
    k = dict(kern)
    rows = int(k["n_sv"])
    cols = int(k["n_features"])
    sv = np.frombuffer(base64.b64decode(k["sv_b64"]), dtype=np.float32).reshape(rows, cols)
    k["_sv"] = np.ascontiguousarray(sv, dtype=np.float64)
    k["_sv_norm2"] = np.asarray(k["sv_norm2"], dtype=np.float64)
    k["_dual_coef"] = np.asarray(k["dual_coef"], dtype=np.float64)
    k["_mean"] = np.asarray(k["mean"], dtype=np.float64)
    sc = np.asarray(k["scale"], dtype=np.float64)
    k["_scale"] = np.where(np.abs(sc) > 1e-12, sc, 1.0)
    if k.get("lambdas") is not None:
        k["_lambdas"] = np.asarray(k["lambdas"], dtype=np.float64)
    if isinstance(k.get("b_lin"), dict):
        k["b_lin"] = _hydrate_blin(k["b_lin"])
    if isinstance(k.get("idx"), list):
        k["idx"] = tuple(k["idx"])
    # Free duplicate raw JSON lists/strings now represented by NumPy arrays
    for raw_k in ("sv_b64", "sv_norm2", "dual_coef", "mean", "scale", "lambdas"):
        k.pop(raw_k, None)
    return k


def _hydrate_rice_model(raw_model):
    """Precompute NumPy arrays (including float32 SV matrix & ||SV||^2) once at load."""
    if not isinstance(raw_model, dict):
        return None
    m = dict(raw_model)
    # Hydrate E2/E3 RBF-SVR / KRR smooth kernel member if present (zero sklearn/scipy!)
    kern = m.get("kernel")
    if isinstance(kern, dict) and kern.get("sv_b64") is not None:
        m["kernel"] = _hydrate_kernel_block(kern)
    # Hydrate E4 named kernel members (Matérn-3/2, Matérn-1/2, RBF, RKHS)
    k_mems = m.get("kernel_members")
    if isinstance(k_mems, dict):
        m["kernel_members"] = {
            name: (_hydrate_kernel_block(kb) if isinstance(kb, dict) and kb.get("sv_b64") is not None else kb)
            for name, kb in k_mems.items()
        }
    # Hydrate E4 GBDT bags (compact tree tuples + pre-hydrated per-member b_lin)
    g_mems = m.get("gbdt_members")
    if isinstance(g_mems, dict):
        new_gm = {}
        for name, bag in g_mems.items():
            if isinstance(bag, dict):
                nb = dict(bag)
                if isinstance(nb.get("b_lin"), dict):
                    nb["b_lin"] = _hydrate_blin(nb["b_lin"])
                if isinstance(nb.get("idx"), list):
                    nb["idx"] = tuple(nb["idx"])
                if isinstance(nb.get("mean"), list):
                    nb["mean"] = tuple(nb["mean"])
                if isinstance(nb.get("scale"), list):
                    nb["scale"] = tuple(nb["scale"])
                if isinstance(nb.get("seeds"), list):
                    new_seeds = []
                    for sd in nb["seeds"]:
                        nsd = dict(sd)
                        if isinstance(nsd.get("trees"), list):
                            nsd["trees"] = _compact_trees(nsd["trees"])
                        new_seeds.append(nsd)
                    nb["seeds"] = tuple(new_seeds)
                new_gm[name] = nb
            else:
                new_gm[name] = bag
        m["gbdt_members"] = new_gm
    if isinstance(m.get("trees"), list):
        m["trees"] = _compact_trees(m["trees"])
    if isinstance(m.get("hgb_trees"), list):
        m["hgb_trees"] = _compact_trees(m["hgb_trees"])
    # Hydrate top-level b_lin
    blin = m.get("b_lin")
    if isinstance(blin, dict):
        m["b_lin"] = _hydrate_blin(blin)
    # Hydrate E4 ISOR-Phys96 pure-NumPy sequence psychometric models
    p96 = m.get("phys96")
    if isinstance(p96, dict) and isinstance(p96.get("models"), list):
        p_h = dict(p96)
        hm = []
        for sm in p96["models"]:
            D = int(sm["D"])
            H = int(sm["H"])
            th = np.asarray(sm["theta"], dtype=np.float64)
            i = 0
            W1 = th[i:i + D * H].reshape(D, H); i += D * H
            b1 = th[i:i + H]; i += H
            v2 = th[i:i + H]; i += H
            w_lin = th[i:i + D]; i += D
            b0 = float(th[i]); i += 1
            log_p = float(th[i])
            p_val = 0.35 + (log_p + math.log1p(math.exp(-log_p)) if log_p > 0.0 else math.log1p(math.exp(log_p)))
            mu = np.asarray(sm["mu"], dtype=np.float32)
            sd = np.asarray(sm["sd"], dtype=np.float32)
            sd = np.where(sd > 1e-8, sd, 1.0).astype(np.float32)
            hm.append({
                "_mu": mu, "_sd": sd,
                "_W1": np.ascontiguousarray(W1, dtype=np.float32),
                "_b1": np.ascontiguousarray(b1, dtype=np.float32),
                "_v2": np.ascontiguousarray(v2, dtype=np.float32),
                "_w_lin": np.ascontiguousarray(w_lin, dtype=np.float32),
                "_b0": b0, "_p": float(p_val),
            })
        p_h["_models"] = hm
        p_h.pop("models", None)
        m["phys96"] = p_h
    return m


def load_rice_model(path=None):
    """Load (or reload) a rice model JSON without mutating config/rice_model.json."""
    global _RICE_MODEL
    if path is None:
        _RICE_MODEL = None
        return None
    with open(path, encoding="utf-8") as _fh:
        _RICE_MODEL = _hydrate_rice_model(json.load(_fh))
    return _RICE_MODEL


_RICE_MODEL = None
_env_rice = os.environ.get("ISOR_RICE_MODEL_PATH")
_rice_candidates = ([_env_rice] if _env_rice else []) + (
    [os.path.join(sys._MEIPASS, "config", "rice_model.json")]
    if getattr(sys, "frozen", False) else []
) + [
    os.path.join(os.path.dirname(os.path.dirname(_THIS_DIR)), "config", "rice_model.json")
]
for _cp in _rice_candidates:
    if _cp and os.path.exists(_cp):
        try:
            with open(_cp, encoding="utf-8") as _f:
                _RICE_MODEL = _hydrate_rice_model(json.load(_f))
            break
        except Exception:  # noqa: BLE001 - a broken file just disables it
            _RICE_MODEL = None


def _smoothstep_scalar(x: float, a: float, b: float) -> float:
    if b <= a:
        return 1.0 if x >= b else 0.0
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def c1_rice_window(dan: float, ramp) -> float:
    """C1 cubic smoothstep window: 0 for dan <= a0, 1 on [a1, b0], 0 for dan >= b1."""
    a0, a1, b0, b1 = [float(v) for v in ramp]
    return _smoothstep_scalar(dan, a0, a1) * (1.0 - _smoothstep_scalar(dan, b0, b1))


def in_rice_model_gate(dp, gate=None) -> bool:
    """Single source of truth for whether the rice model applies to engine *dp*.

    Evaluates the validated interval ``[lo, hi)`` on ``dp - RICE_MODEL_DP_OFFSET``
    (the ``expected`` / ``got`` scale), keeping production and benchmark OOF
    identical.
    """
    if dp is None:
        return False
    if gate is None:
        gate = (_RICE_MODEL.get("gate") if _RICE_MODEL else None) or RICE_MODEL_GATE
    lo, hi = gate
    dan = float(dp) - RICE_MODEL_DP_OFFSET
    return float(lo) <= dan < float(hi)


_E3_MSD_SUBKEYS = ("stream", "jumpstream", "handstream",
                   "stamina", "jackspeed", "chordjack", "technical")
_E3_MSD_ALLKEYS = ("overall",) + _E3_MSD_SUBKEYS


def _e3_msd_interactions(msd_res, dp_sr, dp_msd, dp_choke, raw_sr):
    """25 zero-latency msd.exe skillset + sensor-spread descriptors (E3a)."""
    m = msd_res or {}
    ov = float(m.get("overall", 0.0) or 0.0)
    denom = ov + 1e-6
    sr, msd, chk = float(dp_sr), float(dp_msd), float(dp_choke)
    rsr = float(raw_sr)
    med3 = sorted((sr, msd, chk))[1]
    hi3 = max(sr, msd, chk)
    lo3 = min(sr, msd, chk)
    vals = [float(m.get(k, 0.0) or 0.0) for k in _E3_MSD_ALLKEYS]
    vals += [float(m.get(k, 0.0) or 0.0) / denom for k in _E3_MSD_SUBKEYS]
    vals += [
        sr - msd, sr - chk, msd - chk,
        med3, hi3, lo3, hi3 - lo3,
        rsr / denom,
        float(m.get("stream", 0.0) or 0.0) / (float(m.get("jackspeed", 0.0) or 0.0) + 1e-6),
        math.log1p(max(0.0, ov)),
    ]
    return vals


def _e3_phys17_vec(triang, raw_sr, msd_res, e3_temp):
    """17 duration-invariant smooth physical descriptors for E3 b_clean."""
    m = msd_res or {}
    t = e3_temp or {}
    sr = float(triang["dp_sr"])
    msd = float(triang["dp_msd"])
    chk = float(triang["dp_choke"])
    rsr = float(raw_sr)
    ov = float(m.get("overall", 0.0) or 0.0)
    return [
        sr, msd, chk, rsr,
        math.log1p(max(0.0, rsr)),
        ov, math.log1p(max(0.0, ov)),
        float(m.get("stream", 0.0) or 0.0),
        float(m.get("jumpstream", 0.0) or 0.0),
        float(m.get("handstream", 0.0) or 0.0),
        float(m.get("stamina", 0.0) or 0.0),
        float(m.get("jackspeed", 0.0) or 0.0),
        float(m.get("chordjack", 0.0) or 0.0),
        float(m.get("technical", 0.0) or 0.0),
        float(t.get("e3_nps4s_q90", 0.0) or 0.0),
        float(t.get("e3_nm_nps1s_q90", 0.0) or 0.0),
        float(t.get("e3_nm_nps4s_q90", 0.0) or 0.0),
    ]


def _rice_raw_vector(model, projections, features, curve, hand_sym=None, bio_stats=None,
                     msd527=None, msd_interactions=None, e3_temporal=None):
    """Build unstandardized raw feature vector in the loaded model's declared order."""
    vals = [float(v) for v in projections]
    for name in model.get("feature_names", ()):
        try:
            vals.append(float((features or {}).get(name, 0.0) or 0.0))
        except (TypeError, ValueError):
            vals.append(0.0)
    for name in model.get("curve_names", ()):
        try:
            vals.append(float((curve or {}).get(name, 0.0) or 0.0))
        except (TypeError, ValueError):
            vals.append(0.0)
    for name in model.get("hand_sym_names", ()):
        try:
            vals.append(float((hand_sym or {}).get(name, 0.0) or 0.0))
        except (TypeError, ValueError):
            vals.append(0.0)
    for name in model.get("bio_stat_names", ()):
        raw_key = name[6:] if name.startswith("bstat_") else name
        try:
            vals.append(float((bio_stats or {}).get(raw_key, (bio_stats or {}).get(name, 0.0)) or 0.0))
        except (TypeError, ValueError):
            vals.append(0.0)
    for name in model.get("msd527_names", ()):
        raw_key = name[5:] if name.startswith("m527_") else name
        try:
            vals.append(float((msd527 or {}).get(raw_key, (msd527 or {}).get(name, 0.0)) or 0.0))
        except (TypeError, ValueError):
            vals.append(0.0)
    if model.get("use_msd_full") and msd_interactions is not None:
        vals.extend(msd_interactions)
    for name in model.get("e3_temporal_names", ()):
        try:
            vals.append(float((e3_temporal or {}).get(name, 0.0) or 0.0))
        except (TypeError, ValueError):
            vals.append(0.0)
    return vals


def _rice_model_vector(projections, features, curve, hand_sym=None, bio_stats=None, msd527=None):
    """Standardised inputs in the model's own order."""
    model = _RICE_MODEL
    vals = _rice_raw_vector(model, projections, features, curve, hand_sym, bio_stats, msd527)
    scale = model["scale"]
    mean = model["mean"]
    return [(v - mean[i]) / (scale[i] or 1.0) for i, v in enumerate(vals)]


def _rice_trees_predict(model, vec):
    """Walk exported GBDT trees: base + learning_rate * sum(leaf values)."""
    total = 0.0
    for nodes in model["trees"]:
        i = 0
        while not nodes[i][5]:
            node = nodes[i]
            i = node[2] if vec[node[0]] <= node[1] else node[3]
        total += nodes[i][4]
    return model["base"] + total * model["learning_rate"]


def _rice_hgb_predict(model, vec):
    """Walk exported HistGradientBoosting trees (bit-exact 0.0 parity)."""
    total = float(model["hgb_base"])
    for nodes in model["hgb_trees"]:
        i = 0
        while not nodes[i][5]:
            node = nodes[i]
            i = node[2] if vec[node[0]] <= node[1] else node[3]
        total += nodes[i][4]
    return total


def _rice_model_predict(vec):
    """Legacy wrapper kept for backward compatibility."""
    return _rice_trees_predict(_RICE_MODEL, vec)


def _rice_blin_predict(model, phys_vec):
    bl = model.get("b_lin")
    if bl is None:
        return 0.0
    p = np.asarray(phys_vec, dtype=np.float64)
    return bl["_intercept"] + float(np.dot(bl["_coef"], (p - bl["_mean"]) / bl["_scale"]))


def _rice_kernel_block_predict(k, raw_vals, pre_b_hat=0.0):
    """Pure-NumPy RBF / Matérn-3/2 / Matérn-1/2 SVR/RKHS prediction (zero sklearn/scipy)."""
    x = np.asarray(raw_vals, dtype=np.float64)
    kind = k.get("pp", "standard")
    if kind == "signed_log1p":
        xt = np.sign(x) * np.log1p(np.abs(x))
    elif kind == "yeo_johnson":
        lam = k["_lambdas"]
        xt = np.empty_like(x)
        for j in range(x.size):
            v, l = float(x[j]), float(lam[j])
            if v >= 0.0:
                xt[j] = math.log1p(v) if abs(l) < 1e-12 else ((v + 1.0) ** l - 1.0) / l
            else:
                xt[j] = -math.log1p(-v) if abs(l - 2.0) < 1e-12 else -((-v + 1.0) ** (2.0 - l) - 1.0) / (2.0 - l)
    else:
        xt = x
    z = np.nan_to_num((xt - k["_mean"]) / k["_scale"], nan=0.0, posinf=0.0, neginf=0.0)
    z_norm2 = float(np.dot(z, z))
    d2 = np.maximum(0.0, z_norm2 + k["_sv_norm2"] - 2.0 * (k["_sv"] @ z))
    kt = k.get("kernel_type", "rbf")
    gm = float(k["gamma"])
    if kt == "matern32":
        r = np.sqrt(3.0 * gm * d2)
        k_vec = (1.0 + r) * np.exp(-r)
    elif kt == "matern12":
        k_vec = np.exp(-np.sqrt(gm * d2))
    else:
        k_vec = np.exp(-gm * d2)
    r_hat = float(k.get("intercept", 0.0)) + float(np.dot(k["_dual_coef"], k_vec))
    return float(pre_b_hat) + r_hat


def _rice_kernel_predict(model, raw_vals, phys_vec, pre_b_hat=None):
    """Pure-NumPy Semi-Parametric (b_lin/b_clean + RBF/Matérn SVR/KRR) prediction."""
    if pre_b_hat is not None:
        base_v = float(pre_b_hat)
    elif model.get("b_lin") is not None:
        base_v = _rice_blin_predict(model, phys_vec)
    else:
        base_v = 0.0
    return _rice_kernel_block_predict(model["kernel"], raw_vals, pre_b_hat=base_v)


_E4_SREG_COLS = (10, 11, 13, 14, 17, 18, 19, 20)


def _e4_slice_regime_summaries(Z_bio, w_sl):
    """Exact mirror-invariant weighted mean + q90 over 8 pattern-regime slice channels (16 dims)."""
    if Z_bio is None or Z_bio.shape[0] == 0:
        return [0.0] * (len(_E4_SREG_COLS) * 2)
    w = np.asarray(w_sl, dtype=np.float64)
    ws = float(w.sum())
    if ws <= 0.0:
        return [0.0] * (len(_E4_SREG_COLS) * 2)
    wn = w / ws
    z = np.asarray(Z_bio[:, _E4_SREG_COLS], dtype=np.float64)
    means = (wn @ z).tolist()
    q90s = []
    for j in range(z.shape[1]):
        v = z[:, j]
        ord_i = np.argsort(v)
        cdf = np.cumsum(wn[ord_i])
        pos = min(len(v) - 1, int(np.searchsorted(cdf, 0.90)))
        q90s.append(float(v[ord_i[pos]]))
    return means + q90s


def _rice_gbdt_bag_predict(bag, raw_vals_full):
    """Pure-NumPy prediction for a multi-seed GBDT bag."""
    idx = bag["idx"]
    mean = bag["mean"]
    scale = bag["scale"]
    vec = np.asarray(
        [(raw_vals_full[idx[j]] - mean[j]) / (scale[j] or 1.0) for j in range(len(idx))],
        dtype=np.float32,
    ).tolist()
    preds = []
    for sd in bag["seeds"]:
        total = 0.0
        for nodes in sd["trees"]:
            i = 0
            while not nodes[i][5]:
                node = nodes[i]
                i = node[2] if vec[node[0]] <= node[1] else node[3]
            total += nodes[i][4]
        preds.append(float(sd["base"]) + total * float(sd["learning_rate"]))
    return sum(preds) / max(len(preds), 1)


def _rice_phys96_predict(p96, Z_bio, w_sl, Z_sr):
    """Pure-NumPy single-chart forward pass for ISOR-Phys96 v2a (exact 96%-clear Newton root)."""
    if Z_bio is None or Z_sr is None or Z_bio.shape[0] == 0 or Z_sr.shape[0] != Z_bio.shape[0]:
        return None
    zsr = np.clip(np.nan_to_num(Z_sr, nan=0.0, posinf=50.0, neginf=-50.0), -50.0, 200.0).astype(np.float32)
    z = np.hstack([Z_bio.astype(np.float32), zsr])
    w = np.asarray(w_sl, dtype=np.float64)
    mk = int(p96.get("merge_k", 2))
    if mk > 1 and z.shape[0] >= mk * 2:
        n_full = (z.shape[0] // mk) * mk
        zm = z[:n_full].reshape(-1, mk, z.shape[1])
        wm = w[:n_full].reshape(-1, mk)
        w_sum = wm.sum(axis=1)
        z_out = (zm * wm[:, :, None]).sum(axis=1) / np.maximum(w_sum[:, None], 1e-12)
        if n_full < z.shape[0]:
            rem_w = float(w[n_full:].sum())
            rem_z = (z[n_full:] * w[n_full:, None]).sum(axis=0) / max(rem_w, 1e-12)
            z_out = np.vstack([z_out, rem_z[None, :]])
            w_sum = np.concatenate([w_sum, [rem_w]])
        z, w = z_out.astype(np.float32), w_sum
    w = w / max(float(w.sum()), 1e-12)
    tau = float(p96.get("tau", 0.96))
    logit_t = math.log(tau / (1.0 - tau))
    preds = []
    for sm in p96["_models"]:
        Zs = ((z - sm["_mu"]) / sm["_sd"]).astype(np.float32)
        hid = np.tanh(Zs @ sm["_W1"] + sm["_b1"])
        d_sl = (Zs @ sm["_w_lin"] + hid @ sm["_v2"]).astype(np.float64) + sm["_b0"]
        p = sm["_p"]
        lo = float(d_sl.min()) + logit_t / p
        hi = float(d_sl.max()) + logit_t / p
        S = min(hi, max(lo, float(np.dot(w, d_sl)) + logit_t / p))
        for _ in range(8):
            u = np.clip(p * (S - d_sl), -30.0, 30.0)
            sig = 1.0 / (1.0 + np.exp(-u))
            F = float(np.dot(w, sig)) - tau
            if F < 0.0:
                lo = max(lo, S)
            else:
                hi = min(hi, S)
            if abs(F) < 1e-6:
                break
            Fp = p * float(np.dot(w, sig * (1.0 - sig)))
            S_new = S - F / max(Fp, 1e-12)
            S = S_new if (lo < S_new < hi) else 0.5 * (lo + hi)
        preds.append(S)
    return sum(preds) / max(len(preds), 1)


def _predict_e4_rice_model(model, triang, raw_sr, features, curve_stats, parsed_eff,
                           bio_res, dp_tri, msd_res=None, sr_curves=None):
    """Pure-NumPy E4 Smooth C1 Band-Adaptive MoE (GBDT bags + Matérn SVR/RKHS + ISOR-Phys96)."""
    cur_dp = float(triang["dp"])
    dan_base = cur_dp - RICE_MODEL_DP_OFFSET
    outer_ramp = model.get("c1_ramp")
    g_outer = c1_rice_window(dan_base, outer_ramp) if outer_ramp is not None else 1.0
    if g_outer <= 0.0:
        return cur_dp

    rows = parsed_eff.get("rows", [])
    events = parsed_eff.get("note_events")
    hand_sym, e3_temp, e4_psych, Z_bio, w_sl, Z_sr, sr_stats = extract_e4_bundle(
        rows, events, sr_curves=sr_curves, cfg=BIO_CONFIG,
    )

    proj_map = {
        "dp_sr": float(triang["dp_sr"]),
        "dp_msd": float(triang["dp_msd"]),
        "dp_choke": float(triang["dp_choke"]),
        "dp": cur_dp,
        "dp_tri": float(dp_tri),
    }
    proj_keys = model.get("projections") or ("dp_sr", "dp_msd", "dp_choke", "dp")
    projs = [proj_map[pk] for pk in proj_keys]
    bio_stats = (bio_res.get("stats") if isinstance(bio_res, dict) else None) if model.get("bio_stat_names") else None
    msd_inter = (
        _e3_msd_interactions(msd_res, triang["dp_sr"], triang["dp_msd"], triang["dp_choke"], raw_sr)
        if model.get("use_msd_full") else None
    )
    raw_vals = _rice_raw_vector(
        model, projs, features, curve_stats,
        hand_sym=hand_sym, bio_stats=bio_stats, msd527=None,
        msd_interactions=msd_inter, e3_temporal=e3_temp,
    )
    for name in model.get("sr_stat_names", ()):
        raw_vals.append(float((sr_stats or {}).get(name, 0.0) or 0.0))
    for name in model.get("e4_psych_names", ()):
        raw_vals.append(float((e4_psych or {}).get(name, 0.0) or 0.0))
    if model.get("use_sreg16"):
        raw_vals.extend(_e4_slice_regime_summaries(Z_bio, w_sl))

    phys17 = _e3_phys17_vec(triang, raw_sr, msd_res, e3_temp)
    phys17_arr = np.asarray(phys17, dtype=np.float64)

    def _eval_blin(bl):
        if bl is None:
            return _rice_blin_predict(model, phys17_arr)
        if "_coef" in bl:
            return bl["_intercept"] + float(np.dot(bl["_coef"], (phys17_arr - bl["_mean"]) / bl["_scale"]))
        sc = np.asarray(bl["scale"], dtype=np.float64)
        return float(bl["intercept"]) + float(np.dot(
            np.asarray(bl["coef"], dtype=np.float64),
            (phys17_arr - np.asarray(bl["mean"], dtype=np.float64)) / np.where(sc > 1e-12, sc, 1.0),
        ))

    # Evaluate each declared member (each has its own b_lin or shared b_lin + C1 ramp!)
    preds = {}
    for mname, bag in (model.get("gbdt_members") or {}).items():
        bh = _eval_blin(bag.get("b_lin"))
        rv_m = raw_vals + [bh, dan_base - bh]
        raw_p = _rice_gbdt_bag_predict(bag, rv_m)
        mr = bag.get("c1_ramp")
        preds[mname] = (dan_base + c1_rice_window(dan_base, mr) * (raw_p - dan_base)) if mr is not None else raw_p

    for mname, kb in (model.get("kernel_members") or {}).items():
        bh = _eval_blin(kb.get("b_lin"))
        rv_m = raw_vals + [bh, dan_base - bh]
        rk_vals = [rv_m[j] for j in kb["idx"]]
        raw_p = _rice_kernel_block_predict(kb, rk_vals, pre_b_hat=bh)
        mr = kb.get("c1_ramp")
        preds[mname] = (dan_base + c1_rice_window(dan_base, mr) * (raw_p - dan_base)) if mr is not None else raw_p

    p96 = model.get("phys96")
    if isinstance(p96, dict) and p96.get("_models"):
        p96_val = _rice_phys96_predict(p96, Z_bio, w_sl, Z_sr)
        preds["Phys96_v2a"] = float(p96_val) if p96_val is not None else dan_base

    moe = model["moe"]
    p_mid = sum(float(w) * preds[nm] for nm, w in moe["mid_weights"].items() if nm in preds)
    p_per = sum(float(w) * preds[nm] for nm, w in moe["per_weights"].items() if nm in preds)
    g_mid = c1_rice_window(dan_base, moe["gate"])
    y_moe = p_per + g_mid * (p_mid - p_per)
    y_final = dan_base + g_outer * (y_moe - dan_base)
    return round(min(_MAX_DP, max(0.0, y_final + RICE_MODEL_DP_OFFSET)), 2)


def _predict_e2_rice_model(model, triang, raw_sr, features, curve_stats, parsed_eff,
                           bio_res, msd527_res, dp_tri, msd_res=None, sr_curves=None):
    """Apply legacy hard-gated tree model, E2, E3, or E4 MoE+Phys96 ensemble."""
    if model.get("schema") == "e4_v1":
        return _predict_e4_rice_model(
            model, triang, raw_sr, features, curve_stats, parsed_eff,
            bio_res, dp_tri, msd_res=msd_res, sr_curves=sr_curves,
        )
    cur_dp = float(triang["dp"])
    use_tri_backbone = (model.get("backbone") == "tri")
    base_dp = float(dp_tri) if use_tri_backbone else cur_dp
    dan_base = base_dp - RICE_MODEL_DP_OFFSET

    # Determine gating weight g in [0, 1] before running optional strain extractors
    ramp = model.get("c1_ramp")
    if ramp is not None:
        g = c1_rice_window(dan_base, ramp)
        if g <= 0.0:
            return cur_dp
    else:
        if not in_rice_model_gate(base_dp, model.get("gate")):
            return cur_dp
        g = 1.0

    # Assemble declared projections
    proj_map = {
        "dp_sr": float(triang["dp_sr"]),
        "dp_msd": float(triang["dp_msd"]),
        "dp_choke": float(triang["dp_choke"]),
        "dp": cur_dp,
        "dp_tri": float(dp_tri),
    }
    proj_keys = model.get("projections") or ("dp_sr", "dp_msd", "dp_choke", "dp")
    projs = [proj_map[pk] for pk in proj_keys]

    need_hs = bool(model.get("hand_sym_names"))
    need_e3 = bool(model.get("e3_temporal_names"))
    if need_hs and need_e3:
        hand_sym, e3_temp = extract_hand_and_e3_features(parsed_eff.get("rows", []), BIO_CONFIG)
    elif need_hs:
        hand_sym, e3_temp = extract_hand_sym_features(parsed_eff.get("rows", []), BIO_CONFIG), None
    else:
        hand_sym, e3_temp = None, None

    bio_stats = (bio_res.get("stats") if isinstance(bio_res, dict) else None) if model.get("bio_stat_names") else None
    msd_inter = (
        _e3_msd_interactions(msd_res, triang["dp_sr"], triang["dp_msd"], triang["dp_choke"], raw_sr)
        if model.get("use_msd_full") else None
    )
    raw_vals = _rice_raw_vector(
        model, projs, features, curve_stats,
        hand_sym=hand_sym, bio_stats=bio_stats, msd527=msd527_res,
        msd_interactions=msd_inter, e3_temporal=e3_temp,
    )

    # Physical trend b_lin / b_clean17
    bl = model.get("b_lin")
    phys_vec = None
    b_hat = None
    if bl is not None:
        if bl.get("inputs") == "phys17":
            phys_vec = _e3_phys17_vec(triang, raw_sr, msd_res, e3_temp)
        else:
            phys_vec = [float(triang["dp_sr"]), float(triang["dp_msd"]), float(triang["dp_choke"]), float(raw_sr)]
        b_hat = _rice_blin_predict(model, phys_vec)
        if model.get("add_bclean_feat"):
            raw_vals.append(float(b_hat))
            if "dp" in proj_keys:
                raw_vals.append(float(dan_base - b_hat))

    # Optional pruned subsets for trees vs kernel (E3)
    idx_g = model.get("idx_gbdt")
    idx_k = model.get("idx_kernel")
    raw_g = [raw_vals[i] for i in idx_g] if idx_g is not None else raw_vals
    raw_k = [raw_vals[i] for i in idx_k] if idx_k is not None else raw_vals

    scale = model["scale"]
    mean = model["mean"]
    schema = model.get("schema")
    if schema in ("e2_v1", "e3_v1"):
        vec_g = np.asarray(
            [(raw_g[i] - mean[i]) / (scale[i] or 1.0) for i in range(len(raw_g))],
            dtype=np.float32,
        ).tolist()
    else:
        vec_g = [(raw_g[i] - mean[i]) / (scale[i] or 1.0) for i in range(len(raw_g))]

    if schema == "e3_v1":
        ws = model["weights"]  # [w_gbdt, w_hgb, w_kern]
        y_model = 0.0
        if ws[0] > 0.0 and model.get("trees"):
            y_model += float(ws[0]) * _rice_trees_predict(model, vec_g)
        if len(ws) > 1 and ws[1] > 0.0 and model.get("hgb_trees"):
            y_model += float(ws[1]) * _rice_hgb_predict(model, raw_g)
        if len(ws) > 2 and ws[2] > 0.0 and model.get("kernel") is not None:
            y_model += float(ws[2]) * _rice_kernel_predict(model, raw_k, phys_vec, pre_b_hat=b_hat)
    else:
        w_gbdt = float(model.get("w_gbdt", 1.0))
        y_gbdt = _rice_trees_predict(model, vec_g) if (model.get("trees") and w_gbdt > 0.0) else 0.0
        if model.get("kernel") is not None and w_gbdt < 1.0:
            y_kern = _rice_kernel_predict(model, raw_k, phys_vec, pre_b_hat=b_hat)
            y_model = w_gbdt * y_gbdt + (1.0 - w_gbdt) * y_kern
        else:
            y_model = y_gbdt

    y_final = dan_base + g * (y_model - dan_base)
    return round(min(_MAX_DP, max(0.0, y_final + RICE_MODEL_DP_OFFSET)), 2)


_RIDGE_STREAM_NAMES = ["speed", "hand", "jack", "chordjack", "tech", "stamina", "course"]
_RIDGE_STAT_KEYS = ["chord_rate", "three_rate", "overlap_rate", "rotation_rate",
                    "fast_jack_rate", "anchor_rate", "hand_bias", "avg_nps",
                    "active_duration_s"]

    # sustain_v1 block: sustained-density and timing-texture features, appended
    # only when the loaded model declares feature_set="sustain_v1" (backward
    # compatible with 83-feature models).
_RIDGE_SUSTAIN_KEYS = (
    "nps1k_q50", "nps1k_q75", "nps1k_q90",
    "nps4k_q50", "nps4k_q75", "nps4k_q90",
    "nps1k_flatness", "log_nps1k_mean",
    "dt_row_q25", "dt_row_q50", "dt_row_q75",
    "dt_hand_q25", "dt_hand_median",
    "dt_same_q25", "dt_same_median",
)

    # sustain_v2 block: skillset(routing) x centered-signal interactions.
    # Centering constants match the offline trainer.
_RIDGE_SUSTAIN_V2_KEYS = (
    "g_jack_npsq75", "g_jack_dtrow",
    "g_speed_npsq75", "g_speed_dtrow",
    "g_stam_npsq75", "g_stam_dtrow",
    "g_tech_npsq75", "g_tech_dtrow",
)
_RIDGE_SUSTAIN_CENTER_NPS_Q75 = 19.5
_RIDGE_SUSTAIN_CENTER_DT_ROW = 90.0


def _ridge_feature_vector(bio_res, msd_dict, sunny_strains=None, purity=0.0, subrank=None):
    """Build the feature vector exactly as in tune_offline._ridge_feats."""
    feats = bio_res or {}
    summaries = feats.get("summaries", {})
    streams = feats.get("streams", {})
    streams_q97 = feats.get("streams_q97", {})
    stats = feats.get("stats", {})
    keys = _RIDGE_STREAM_NAMES
    
    v = []
    for k in keys:
        if k in summaries and isinstance(summaries[k], dict):
            v.append(float(summaries[k].get("aggregate", 0.0) or 0.0))
        else:
            v.append(float(streams.get(k, 0.0) or 0.0))
            
    jack_agg = summaries.get("jack", {}).get("aggregate", 0.0) if isinstance(summaries.get("jack"), dict) else float(streams.get("jack", 0.0) or 0.0)
    chordjack_agg = summaries.get("chordjack", {}).get("aggregate", 0.0) if isinstance(summaries.get("chordjack"), dict) else float(streams.get("chordjack", 0.0) or 0.0)
    speed_agg = summaries.get("speed", {}).get("aggregate", 0.0) if isinstance(summaries.get("speed"), dict) else float(streams.get("speed", 0.0) or 0.0)
    stamina_agg = summaries.get("stamina", {}).get("aggregate", 0.0) if isinstance(summaries.get("stamina"), dict) else float(streams.get("stamina", 0.0) or 0.0)

    log_raw = math.log1p(max(0.0, feats.get("raw_agg", 0.0) or 0.0))
    v.append(log_raw)
    for k in _RIDGE_STAT_KEYS:
        v.append(float(stats.get(k, 0.0) or 0.0))
    for k in keys:
        if k in summaries and isinstance(summaries[k], dict):
            v.append(float(summaries[k].get("q97", 0.0) or 0.0))
        else:
            v.append(float(streams_q97.get(k, 0.0) or 0.0))
    msd = msd_dict or {}
    roles = {
        "msd_jack": max(float(msd.get("jackspeed", 0.0) or 0.0), float(msd.get("chordjack", 0.0) or 0.0)),
        "msd_speed": max(float(msd.get("stream", 0.0) or 0.0), float(msd.get("jumpstream", 0.0) or 0.0)),
        "msd_stamina": 0.7 * float(msd.get("stamina", 0.0) or 0.0) + 0.3 * float(msd.get("handstream", 0.0) or 0.0),
        "msd_tech": float(msd.get("technical", 0.0) or 0.0),
    }
    total = sum(roles.values()) or 1.0
    v += [roles[k] / total for k in ["msd_jack", "msd_speed", "msd_stamina", "msd_tech"]]
    sun = sunny_strains or {}
    v += [float(sun.get(k, 0.0) or 0.0) for k in ["jbar_max", "pbar_max", "xbar_max", "abar_mean"]]
    v += [float(msd.get("overall", 0.0) or 0.0)] + [
        float(msd.get(k, 0.0) or 0.0) for k in
        ["stream", "jumpstream", "handstream", "stamina", "jackspeed", "chordjack", "technical"]]
    v += [
        float(stats.get("chord_rate", 0.0) or 0.0) * float(stats.get("fast_jack_rate", 0.0) or 0.0),
        float(stats.get("overlap_rate", 0.0) or 0.0) * float(stats.get("rotation_rate", 0.0) or 0.0),
        jack_agg / (chordjack_agg + 1e-6),
        speed_agg * float(purity or 0.0),
        float(stats.get("anchor_imbalance", 0.0) or 0.0),
        float(stats.get("peak_to_sustain_gap", 0.0) or 0.0),
        float(stats.get("break_density", 0.0) or 0.0),
        # 8 new physical interactions
        float(stats.get("fast_jack_rate", 0.0) or 0.0) * (100.0 / (float(stats.get("same_hand_q10", 0.0) or 0.0) + 10.0)),
        float(stats.get("rotation_rate", 0.0) or 0.0) * float(subrank.get("ti", 0.0) or 0.0),
        float(subrank.get("burst_ratio", 1.0) or 1.0) * float(stats.get("peak_to_sustain_gap", 0.0) or 0.0),
        float(stats.get("avg_nps", 0.0) or 0.0) * float(subrank.get("dur", 0.0) or 0.0) / 60.0,
        float(subrank.get("quad", 0.0) or 0.0) * float(subrank.get("hand", 0.0) or 0.0),
        float(stats.get("rotation_rate", 0.0) or 0.0) * (1.0 - float(stats.get("overlap_rate", 0.0) or 0.0)),
        float(subrank.get("choke", 0.0) or 0.0) / (float(stats.get("avg_nps", 0.0) or 0.0) + 1.0),
        abs(float(subrank.get("dp_sr", 0.0) or 0.0) - float(subrank.get("dp_msd", 0.0) or 0.0)),
    ]
    # sub-ranking projections (weak estimators)
    sub = subrank or {}
    dp_sr = float(sub.get("dp_sr", 0.0) or 0.0)
    dp_choke = float(sub.get("dp_choke", 0.0) or 0.0)
    dp_msd = float(sub.get("dp_msd", 0.0) or 0.0)
    mod_sr = float(sub.get("mod_sr", 0.0) or 0.0)
    raw_sr = float(sub.get("raw_sr", 0.0) or 0.0)
    jbar = float(sun.get("jbar_max", 0.0) or 0.0)
    pbar = float(sun.get("pbar_max", 0.0) or 0.0)
    msd_overall = float(msd.get("overall", 0.0) or 0.0)

    # 12 non-linear cross-projections
    v += [
        math.sqrt(max(0.0, log_raw)),
        log_raw ** 2,
        raw_sr / (dp_sr + 1e-6),
        dp_choke / (dp_msd + 1e-6),
        mod_sr - raw_sr,
        (dp_sr + dp_choke + dp_msd) / 3.0,
        max(0.0, dp_msd - dp_sr),
        max(0.0, dp_sr - dp_msd),
        max(0.0, dp_choke - dp_sr),
        abs(jbar - pbar),
        jbar / (pbar + 1e-6),
        msd_overall / (raw_sr * 3.5 + 1e-6),
    ]
    # 6 fatigue / high-BPM features
    bpm_val = float(sub.get("bpm", 180.0) or 180.0)
    bpm_excess = max(0.0, bpm_val - 240.0) / 100.0
    v += [
        bpm_excess,
        bpm_excess * stamina_agg,
        bpm_excess * speed_agg,
        stamina_agg / (dp_choke + 1e-6),
        jack_agg / (dp_choke + 1e-6),
        speed_agg / (dp_sr + 1e-6),
    ]
    # 4 dedicated rate-mod and duration stamina features
    purity_val = float(purity or 0.0)
    dur_val = float(sub.get("dur", 120.0) or 120.0)
    avg_nps = float(stats.get("avg_nps", 0.0) or 0.0)
    v += [
        (dp_choke - dp_sr) * purity_val,
        (dp_msd - dp_sr) * purity_val,
        math.log1p(max(0.0, dur_val)) / math.log1p(180.0),
        bpm_val / (avg_nps * 12.0 + 1e-6),
    ]
    v += [dp_sr, dp_choke, dp_msd, mod_sr, raw_sr]
    q10 = float(stats.get("same_hand_q10", 0.0) or 0.0)
    v += [max(0.0, min(1.0, (q10 - 60.0) / 40.0))]
    fs = (_RIDGE_MODEL or {}).get("feature_set")
    if fs in ("sustain_v1", "sustain_v2"):
        v += [float(stats.get(k, 0.0) or 0.0) for k in _RIDGE_SUSTAIN_KEYS]
    if fs == "sustain_v2":
        sk = str((subrank or {}).get("sk_key", "") or "")
        nps_q75 = float(stats.get("nps1k_q75", 0.0) or 0.0)
        dt_row = float(stats.get("dt_row_q50", 0.0) or 0.0)
        for tag in ("jack", "speed", "stamina", "tech"):
            oh = 1.0 if sk == tag else 0.0
            v += [oh * (nps_q75 - _RIDGE_SUSTAIN_CENTER_NPS_Q75) / 10.0,
                  oh * (dt_row - _RIDGE_SUSTAIN_CENTER_DT_ROW) / 100.0]
    return v


_RIDGE_HIGH_MEAN = None
_RIDGE_HIGH_SCALE = None
_RIDGE_HIGH_BETA = None
_RIDGE_HIGH_INTERCEPT = 0.0
_RIDGE_LOW_MEAN = None
_RIDGE_LOW_SCALE = None
_RIDGE_LOW_BETA = None
_RIDGE_LOW_INTERCEPT = 0.0
_RIDGE_SINGLE_MEAN = None
_RIDGE_SINGLE_SCALE = None
_RIDGE_SINGLE_BETA = None
_RIDGE_SINGLE_INTERCEPT = 0.0
# Optional SMOOTH non-linear LOW head (RBF lift + Ridge).  The low band is where
# a linear corrector loses the most (measured out-of-fold), and a Gaussian lift
# recovers part of it while staying C^inf: no steps, so the engine keeps its
# "zero step discontinuities" guarantee.  Declared by the model as `rbf_low`.
_RIDGE_RBF_LOW = None
# The LOW head may declare one extra column: the mask transition entropy, i.e. the
# normalized Shannon entropy of consecutive row-mask bigrams. The engine already
# carries the note that this "validated orthogonal reading axis" has to be
# integrated as a Ridge feature instead of as a standalone band-gated modulator
# (that version was reverted). Declared by the model as `low_entropy`. It is
# rate-invariant: it reads the sequence of chord masks, not their timing.
_RIDGE_LOW_ENTROPY = False
# P2: dedicated head for the OVERRATED population (base high, human label low).
# The blend gate keys on `base`, so exactly the maps the rulers overshoot are
# handed to the HIGH head -- which was trained on labels 11-17, where the correct
# correction is ~0, while the required correction there is -1.0 to -1.7.  Nobody
# was trained on that population.  This adds a mid head plus a learned logistic
# weight p over the SAME features, mixed smoothly:
#     corr_h <- (1 - alpha*p) * corr_h + alpha*p * corr_mid
# No map type, skillset, pack or name is ever consulted: the only inputs are the
# feature vector and the base level, and both components are fitted (Ridge and
# logistic), so nothing here is a hand-written per-case bump.
# Declared by the model as `p2`.
_RIDGE_P2 = None
# Smooth ANCHOR calibration of the level.  Measured: from tier 16 up the deployed
# engine is systematically low (-0.16 / -0.43 / -0.83 in 16-17 / 17-18 / 18-19),
# because the fused base sits at label+0.07 where the benchmark contract needs
# label+0.50.  This adds a smooth, localised curve of the base level,
#     dp <- clip(dp + sum_j a_j * exp(-((base - c_j)/w)^2), 0, 20.5)
# whose Gaussian support is placed only where the bias was measured (15.5-18.5),
# so it decays to exactly zero below tier 15 and cannot touch the bands that were
# already calibrated.  It is a calibration curve -- a function of the level only,
# with a handful of coefficients -- not a per-map or per-skillset rule.
# Declared by the model as `anchors`.
_RIDGE_ANCHORS = None

if _RIDGE_MODEL:
    if _RIDGE_MODEL.get("dual"):
        _h = _RIDGE_MODEL["high"]
        _l = _RIDGE_MODEL["low"]
        _RIDGE_HIGH_MEAN = np.array(_h["mean"], dtype=float)
        _RIDGE_HIGH_SCALE = np.array(_h["scale"], dtype=float)
        _RIDGE_HIGH_BETA = np.array(_h["beta"], dtype=float)
        _RIDGE_HIGH_INTERCEPT = float(_h.get("intercept", 0.0) or 0.0)
        _RIDGE_LOW_MEAN = np.array(_l["mean"], dtype=float)
        _RIDGE_LOW_SCALE = np.array(_l["scale"], dtype=float)
        _RIDGE_LOW_BETA = np.array(_l["beta"], dtype=float)
        _RIDGE_LOW_INTERCEPT = float(_l.get("intercept", 0.0) or 0.0)
        if _RIDGE_MODEL.get("rbf_low"):
            _r = _RIDGE_MODEL["rbf_low"]
            _RIDGE_RBF_LOW = (
                np.array(_r["mean"], dtype=float),
                np.array(_r["scale"], dtype=float),
                np.array(_r["centers"], dtype=float),
                float(_r["gamma"]),
                np.array(_r["beta"], dtype=float),
                float(_r.get("beta0", 0.0) or 0.0),
            )
        if _RIDGE_MODEL.get("low_entropy"):
            _RIDGE_LOW_ENTROPY = True
        if _RIDGE_MODEL.get("p2"):
            _q = _RIDGE_MODEL["p2"]
            _RIDGE_P2 = (
                [str(_k) for _k in _q.get("texture_keys", [])],
                float(_q.get("alpha", 0.0) or 0.0),
                (np.array(_q["mid"]["mean"], dtype=float),
                 np.array(_q["mid"]["scale"], dtype=float),
                 np.array(_q["mid"]["beta"], dtype=float)),
                (np.array(_q["gate"]["mean"], dtype=float),
                 np.array(_q["gate"]["scale"], dtype=float),
                 np.array(_q["gate"]["beta"], dtype=float)),
            )
        if _RIDGE_MODEL.get("anchors"):
            _an = _RIDGE_MODEL["anchors"]
            _RIDGE_ANCHORS = (
                np.array(_an["centers"], dtype=float),
                float(_an.get("w", 0.5) or 0.5),
                np.array(_an["coef"], dtype=float),
            )
    else:
        _RIDGE_SINGLE_MEAN = np.array(_RIDGE_MODEL.get("mean", []), dtype=float)
        _RIDGE_SINGLE_SCALE = np.array(_RIDGE_MODEL.get("scale", []), dtype=float)
        _RIDGE_SINGLE_BETA = np.array(_RIDGE_MODEL.get("beta", []), dtype=float)
        _RIDGE_SINGLE_INTERCEPT = float(_RIDGE_MODEL.get("intercept", 0.0) or 0.0)


def apply_ridge_correction(dp_base, bio_res, msd_dict, sunny_strains=None, purity=0.0,
                           subrank=None, texture=None, entropy=None):
    """Return (dp_corrected, correction) applying the calibrated ridge.

    A per-band intercept (optional, defaults to 0) lets the model correct a
    constant residual bias, which a pure standardized linear term cannot.

    `texture` is the parsed chart-feature dict; when the model declares a `p2`
    block it feeds the overrated-population head and its gate (see _RIDGE_P2).
    """
    if not _RIDGE_ENABLED or not _RIDGE_MODEL or not bio_res:
        return dp_base, 0.0
    try:
        v = np.array(_ridge_feature_vector(bio_res, msd_dict, sunny_strains, purity, subrank), dtype=float)
        if _RIDGE_MODEL.get("dual") and _RIDGE_HIGH_BETA is not None:
            xh = (v - _RIDGE_HIGH_MEAN) / _RIDGE_HIGH_SCALE
            corr_h = float(np.clip(xh @ _RIDGE_HIGH_BETA + _RIDGE_HIGH_INTERCEPT, -_RIDGE_CAP, _RIDGE_CAP))

            _vl = v
            if _RIDGE_LOW_ENTROPY and entropy is not None and _RIDGE_RBF_LOW is not None:
                # the low head declares one extra column: the transition entropy
                try:
                    _cand = np.concatenate([v, [float(entropy)]])
                    if _cand.shape[0] == _RIDGE_RBF_LOW[0].shape[0]:
                        _vl = _cand
                except Exception:
                    _vl = v
            if _RIDGE_RBF_LOW is not None and _vl.shape[0] == _RIDGE_RBF_LOW[0].shape[0]:
                # smooth non-linear low head: z -> [z, exp(-gamma*||z-c||^2)]
                _mu, _sd, _centers, _gamma, _beta, _b0 = _RIDGE_RBF_LOW
                _z = (_vl - _mu) / _sd
                _d2 = ((_z[None, :] - _centers) ** 2).sum(axis=1)
                _f = np.concatenate([_z, np.exp(-_gamma * _d2)])
                corr_l = float(np.clip(_f @ _beta + _b0, -_RIDGE_CAP, _RIDGE_CAP))
            elif _RIDGE_LOW_BETA is not None and v.shape[0] == _RIDGE_LOW_BETA.shape[0]:
                xl = (v - _RIDGE_LOW_MEAN) / _RIDGE_LOW_SCALE
                corr_l = float(np.clip(xl @ _RIDGE_LOW_BETA + _RIDGE_LOW_INTERCEPT, -_RIDGE_CAP, _RIDGE_CAP))
            else:
                return dp_base, 0.0

            gate = _sigmoid(dp_base, k=4.0, x0=10.0)
            if _RIDGE_P2 is not None and texture is not None:
                # Dedicated head for the overrated population, mixed in smoothly
                # by a learned logistic weight.  Any failure here must degrade to
                # the deployed dual behaviour, never to a different result.
                try:
                    _keys, _alpha, _pm, _pg = _RIDGE_P2
                    _vx = np.concatenate([v, [float(texture.get(_k, 0.0) or 0.0)
                                              for _k in _keys]])
                    if _vx.shape[0] == _pm[0].shape[0] and _alpha > 0.0:
                        _cm = float(np.clip(((_vx - _pm[0]) / _pm[1]) @ _pm[2][:-1]
                                            + _pm[2][-1], -_RIDGE_CAP, _RIDGE_CAP))
                        _vg = np.concatenate([_vx, [dp_base, dp_base * dp_base / 10.0]])
                        if _vg.shape[0] == _pg[0].shape[0]:
                            _lg = float(np.clip(((_vg - _pg[0]) / _pg[1]) @ _pg[2][:-1]
                                                + _pg[2][-1], -30.0, 30.0))
                            _p = 1.0 / (1.0 + math.exp(-_lg))
                            corr_h = (1.0 - _alpha * _p) * corr_h + _alpha * _p * _cm
                except Exception:
                    pass
            correction = gate * corr_h + (1.0 - gate) * corr_l
            return round(dp_base + correction, 2), round(correction, 3)
        elif _RIDGE_SINGLE_BETA is not None:
            if v.shape[0] != len(_RIDGE_SINGLE_BETA):
                return dp_base, 0.0
            x = (v - _RIDGE_SINGLE_MEAN) / _RIDGE_SINGLE_SCALE
            correction = float(np.clip(x @ _RIDGE_SINGLE_BETA + _RIDGE_SINGLE_INTERCEPT, -_RIDGE_CAP, _RIDGE_CAP))
            return round(dp_base + correction, 2), round(correction, 3)
        return dp_base, 0.0
    except Exception:
        return dp_base, 0.0


def compute_triangulated_rank(raw_sr, sunny_strains, choke_info, msd_dict, family, conf, features_ref=None, bio_numeric=None):
    """Triangulates SR, Choke Point 10s NPS, and MinaCalc MSD into human DP."""
    choke_nps = choke_info.get("choke_10s_nps", 0.0)
    burst_ratio = choke_info.get("burst_ratio", 1.0)
    jbar_max = float(sunny_strains.get("jbar_max", 0.0) or 0.0)

    # 1. Modulated SR Calculation (Organic Burst & Jack Strain)
    burst_activation = _sigmoid(burst_ratio, k=5.0, x0=1.35)
    jbar_intensity = _sigmoid(jbar_max, k=0.08, x0=60.0)
    delta_burst = _BURST_GAIN * burst_activation * jbar_intensity

    # Jack strain: family routing is categorical, but the jbar threshold is a
    # smooth gate (no cliff at jbar=55).
    jack_family = 1.0 if family in ("jack", "tech", "hybrid") else 0.0
    jack_gate = jack_family * _sigmoid(jbar_max, k=0.5, x0=55.0)
    jack_factor = _sigmoid(jbar_max, k=0.10, x0=70.0)
    delta_jack = _JACK2_GAIN * jack_factor * min(1.0, choke_info.get("jack_burst_density", 0.0) * 2.0) * jack_gate

    # Continuous fatigue spike: a flat burst profile (low burst_ratio) at high SR
    # loads the hand. Previously an `if burst_ratio < 1.15 and raw_sr > 9.5 and
    # family in (tech, jack)` step; now a smooth product (no cliff, no hard
    # family switch).
    fatigue_spike = 0.40 * _sigmoid(raw_sr, k=2.0, x0=9.7) * _softplus(1.15 - burst_ratio, beta=20.0)
    fatigue_spike = min(0.06, fatigue_spike)

    # Marathon handstream saturation (continuous, any family)
    duration_s = float(features_ref.get("duration_s", 0.0) or 0.0) if features_ref else 0.0
    density_cv = float(features_ref.get("density_cv", 0.0) or 0.0) if features_ref else 0.0
    mara_dur_sig = _sigmoid(duration_s, k=_MARA_DUR_K, x0=_MARA_DUR_X0)
    cv_pen = 1.0 - min(1.0, density_cv / _MARA_CV_REF)
    delta_marathon = _MARA_CAP * mara_dur_sig * cv_pen
    delta_fatigue = min(_FATIGUE_TOTAL_CAP, fatigue_spike + delta_marathon)

    # Continuous BPM frequency factor for pure streams (speed 8th-10th fix)
    stream_purity = float(features_ref.get("stream_purity", 0.0) or 0.0) if features_ref else 0.0
    bpm_val = float(features_ref.get("bpm", 0.0) or 0.0) if features_ref else 0.0
    delta_bpm = (
        _BPM_GAIN
        * _sigmoid(stream_purity, k=_BPM_PURITY_K, x0=_BPM_PURITY_X0)
        * _sigmoid(bpm_val, k=_BPM_K, x0=_BPM_X0)
    )

    taper = max(0.25, 1.0 - max(0.0, raw_sr - 9.0) * 0.12)
    delta_burst *= taper
    delta_jack *= taper
    delta_bpm *= taper

    mod_sr = raw_sr * (1.0 + delta_burst + delta_jack + delta_bpm - delta_fatigue)

    # 2. Skillset routing as a continuous mixture over the canonical rulers.
    # The family label selects the candidate rulers; the historical hard
    # thresholds (jbar > 55, jack_density >= thr, jump_ratio >= thr) become
    # sharp sigmoids, so a chart never jumps ruler/cliff when it crosses one.
    jump_ratio = float(features_ref.get("jump_ratio", 0.0) or 0.0) if features_ref else 0.0
    jack_density = float(features_ref.get("jack_density", 0.0) or 0.0) if features_ref else 0.0
    fam_lower = str(family).lower()

    _jbar_gate = _sigmoid(jbar_max, k=0.5, x0=55.0)
    _jd_gate = _sigmoid(jack_density, k=40.0, x0=_JD_JACK_THR)

    if "jack" in fam_lower:
        sk_w = {"jack": 1.0}
    elif "tech" in fam_lower:
        sk_w = {"jack": _jbar_gate, "tech": 1.0 - _jbar_gate}
    else:
        _rescue = 1.0 - (1.0 - _jbar_gate) * (1.0 - _jd_gate)
        if fam_lower in ("stream", "speed"):
            _t = _sigmoid(jump_ratio, k=12.0, x0=_STREAM_STAM_THR)
            _lo = "speed"
        elif fam_lower in ("chordstream", "stamina"):
            _t = _sigmoid(jump_ratio, k=12.0, x0=_STAM_FAM_THR)
            _lo = "speed"
        else:
            _t = _sigmoid(jump_ratio, k=12.0, x0=_HYBRID_STAM_THR)
            _lo = "general"
        sk_w = {_lo: (1.0 - _t) * (1.0 - _rescue),
                "stamina": _t * (1.0 - _rescue),
                "jack": _rescue}

    _tot = sum(sk_w.values())
    if _tot <= 1e-9:
        sk_w = {"general": 1.0}
        _tot = 1.0
    sk_w = {k: v / _tot for k, v in sk_w.items()}
    sk_key = max(sk_w, key=sk_w.get)

    dp_sr = 0.0
    dp_choke = 0.0
    # Per-skillset projections, kept separately.
    #
    # `dp_sr` below is a weighted AVERAGE of these, so the sum throws away the
    # profile: a chart that is 70 % tech and 30 % jack and a chart that is 50/50
    # can land on the same dp.  The weights and the per-skillset dans are the
    # one piece of physics the engine computes and then discards, which is what
    # makes them worth exposing as model inputs.
    _sk_sr = {}
    _sk_choke = {}
    for _k, _wk in sk_w.items():
        _sk_sr[_k] = interpolate_ruler(mod_sr, SKILLSET_SR_MEANS.get(_k, SKILLSET_SR_MEANS["general"]))
        _sk_choke[_k] = interpolate_ruler(choke_nps, SKILLSET_CHOKE_MEANS.get(_k, SKILLSET_CHOKE_MEANS.get("general", SKILLSET_CHOKE_MEANS)))
        if _wk <= 1e-9:
            continue
        dp_sr += _wk * _sk_sr[_k]
        dp_choke += _wk * _sk_choke[_k]

    # MinaCalc Dominant Projection
    if msd_dict and isinstance(msd_dict, dict) and "overall" in msd_dict:
        dominant_msd = float(msd_dict.get("overall", 0.0) or 0.0)
        dp_msd = interpolate_ruler(dominant_msd, MSD_MEANS)
        has_msd = True
    else:
        dp_msd = dp_sr
        has_msd = False

    # The profile across skillsets, as model inputs.  The weights say WHAT kind
    # of chart this is and the per-skillset dans say how hard it is in each
    # dimension; both are discarded when the weighted average above is taken.
    _profile = {}
    for _k in ("jack", "tech", "speed", "stamina", "general"):
        _profile["skw_" + _k] = round(float(sk_w.get(_k, 0.0)), 4)
        _profile["sksr_" + _k] = round(float(_sk_sr.get(_k, 0.0)), 4)
        _profile["skch_" + _k] = round(float(_sk_choke.get(_k, 0.0)), 4)
    _srv = [v for v in _sk_sr.values() if v is not None]
    _profile["sk_sr_max"] = round(max(_srv), 4) if _srv else 0.0
    _profile["sk_sr_min"] = round(min(_srv), 4) if _srv else 0.0
    _profile["sk_sr_spread"] = round(max(_srv) - min(_srv), 4) if _srv else 0.0

    # 3. Dynamic Triangulation Weights (continuous weight modulation)
    dp_bio = None
    if _BIO_ENABLED and bio_numeric is not None and bio_numeric > 0.0:
        dp_bio = interpolate_ruler(bio_numeric, sr_ruler)
    if has_msd:
        choke_flat = _sigmoid(_W_SR_FLAT_X0 - choke_nps, k=_W_SR_FLAT_K, x0=0.0)
        sr_signal = _sigmoid(raw_sr - _W_SR_SIGNAL_X0, k=_W_SR_SIGNAL_K, x0=0.0)
        w_sr = _W_BASE_SR + _W_SR_FLAT_GAIN * choke_flat * sr_signal
        w_sr = min(_W_SR_CAP, w_sr)

        disagree = _sigmoid(abs(dp_sr - dp_choke) - _W_MSD_AGREE_X0, k=_W_MSD_AGREE_K, x0=0.0)
        w_msd = _W_BASE_MSD + _W_MSD_AGREE_GAIN * disagree
        w_msd = min(_W_MSD_CAP, w_msd)

        w_bio = _BIO_W_BASE if dp_bio is not None else 0.0
        w_choke = max(_W_CHOKE_FLOOR, 1.0 - w_sr - w_msd - w_bio)
        _w_total = w_sr + w_choke + w_msd + w_bio
        w_sr /= _w_total
        w_choke /= _w_total
        w_msd /= _w_total
        w_bio = w_bio / _w_total if w_bio else 0.0
    else:
        w_sr = 0.60
        w_choke = 0.40
        w_msd = 0.0
        w_bio = 0.0

    raw_combined_dp = w_sr * dp_sr + w_choke * dp_choke + w_msd * dp_msd
    if dp_bio is not None and w_bio > 0.0:
        raw_combined_dp += w_bio * dp_bio

    # 4. Continuous Low-Tier Floor Damper (1st-3rd Dan)
    # Compresses variance in low-density maps where simple jumpstreams
    # over-project. The upper-DP bound and the choke bound are now smooth gates
    # instead of a hard `if raw_dp <= 4.5 and choke < 18` step.
    low_gate = _sigmoid(4.5 - raw_combined_dp, k=4.0, x0=0.0)
    low_density_factor = _sigmoid(16.0 - choke_nps, k=0.5, x0=2.0)
    dp_damped = raw_combined_dp - _DAMP_GAIN * low_gate * low_density_factor * max(0.0, raw_combined_dp - 1.5)
    raw_combined_dp = max(1.0, dp_damped)

    # 5. Continuous Alpha / Beta Boundary Anchor
    # The [9.8, 12.8] window is a smooth bump (product of two sigmoids) instead
    # of a hard interval, so maps crossing the boundary do not jump.
    hand_ratio = float(features_ref.get("hand_ratio", 0.0) or 0.0) if features_ref else 0.0
    win = _sigmoid(raw_combined_dp - 9.8, k=8.0, x0=0.0) * _sigmoid(12.8 - raw_combined_dp, k=8.0, x0=0.0)
    alpha_signal = _sigmoid(choke_nps, k=3.0, x0=25.2) * _sigmoid(hand_ratio, k=20.0, x0=0.15)
    beta_signal = _sigmoid(choke_nps, k=3.0, x0=27.2)
    chord_signal = _sigmoid(hand_ratio, k=_CHORD_K, x0=_CHORD_X0) - 0.5
    raw_combined_dp += win * (0.20 * alpha_signal + 0.25 * beta_signal + _CHORD_GAIN * chord_signal)

    final_dp = round(raw_combined_dp, 2)
    tier_idx = min(len(DAN_ORDER) - 1, max(0, int(final_dp) - 1))
    dan_label = DAN_DISPLAY.get(DAN_ORDER[tier_idx], DAN_ORDER[tier_idx])

    # Derive Quintile Sublevel
    frac = round(final_dp - math.floor(final_dp), 2)
    sublevel = "High"
    for q_lo, q_hi, label in SUBLEVEL_QUINTILES:
        if q_lo <= frac <= q_hi:
            sublevel = label
            break

    return {
        "dp": final_dp,
        "dan_label": dan_label,
        "sublevel": sublevel,
        "mod_sr": round(mod_sr, 4),
        "dp_sr": round(dp_sr, 2),
        "sk_profile": _profile,
        "dp_choke": round(dp_choke, 2),
        "dp_msd": round(dp_msd, 2),
        "dp_bio": round(dp_bio, 2) if dp_bio is not None else None,
        "sk_key": sk_key,
        "weights": {"w_sr": round(w_sr, 3), "w_choke": round(w_choke, 3), "w_msd": round(w_msd, 3), "w_bio": round(w_bio, 3)}
    }


# ── Full Prototype Pipeline ───────────────────────────────────────────────────

_NATIVE_RATES = (0.75, 1.0, 1.5)
_MOD_RATE = {"HT": 0.75, "DT": 1.5, "NC": 1.5, "NM": 1.0}

# Deterministic monotone DP curve over native-anchor brackets (mirrors
# primary_sr_bridge._enforce_monotonic_sr, applied AFTER _RICE_MODEL so gate
# boundary transitions at 12.0 and 15.0 can never produce rate inversions).
_DP_ANCHOR_RATES = (0.50, 0.75, 1.00, 1.50, 2.00)
_DP_BRACKET_POINTS = {
    (0.50, 0.75): (),
    (0.75, 1.00): (0.90,),
    (1.00, 1.50): (1.10, 1.25, 1.40),
    (1.50, 2.00): (1.75,),
}
_DP_CACHE_LOCK = threading.Lock()
_DP_ANCHOR_CACHE_MAX = 96
_DP_CURVE_CACHE_MAX = 48
_DP_ANCHOR_CACHE: OrderedDict[tuple, float] = OrderedDict()
_DP_CURVE_CACHE: OrderedDict[tuple, tuple] = OrderedDict()


def _dp_cache_get(cache: OrderedDict, key):
    with _DP_CACHE_LOCK:
        val = cache.get(key)
        if val is not None:
            cache.move_to_end(key)
        return val


def _dp_cache_put(cache: OrderedDict, key, value, max_size: int):
    with _DP_CACHE_LOCK:
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > max_size:
            cache.popitem(last=False)


def _dp_pava(values):
    """Pool-adjacent-violators: closest non-decreasing fit of *values*."""
    blocks = [[float(v)] for v in values]
    i = 0
    while i < len(blocks) - 1:
        if (sum(blocks[i]) / len(blocks[i])) > (sum(blocks[i + 1]) / len(blocks[i + 1])):
            blocks[i] = blocks[i] + blocks[i + 1]
            del blocks[i + 1]
            if i > 0:
                i -= 1
        else:
            i += 1
    out = []
    for b in blocks:
        out.extend([sum(b) / len(b)] * len(b))
    return out


def _dp_cache_base(osu_path: str) -> tuple:
    try:
        mtime = os.stat(osu_path).st_mtime_ns
    except OSError:
        mtime = 0
    return (os.path.abspath(osu_path), mtime, id(_RICE_MODEL), id(_RIDGE_MODEL))


def _raw_post_model_dp(osu_path, rate, parsed, domain):
    res = analyze_beatmap_prototype(
        osu_path, mod="NM", rate=rate, parsed=parsed, domain=domain, _no_anchor=True
    )
    if "error" in res or res.get("dp") is None:
        return None
    return float(res["dp"])


def _dp_anchor_value(osu_path, anchor_rate, parsed, domain, known_raw=None, raw_prefetch=None):
    """Monotone post-model DP at a canonical anchor rate (1.00x stays untouched)."""
    r = round(float(anchor_rate), 2)
    key = _dp_cache_base(osu_path) + (r,)
    hit = _dp_cache_get(_DP_ANCHOR_CACHE, key)
    if hit is not None:
        return hit

    if known_raw is not None:
        val = float(known_raw)
    elif raw_prefetch is not None and r in raw_prefetch:
        val = raw_prefetch[r]
    else:
        val = _raw_post_model_dp(osu_path, r, parsed, domain)
    if val is None:
        return None

    if abs(r - 1.00) < 1e-6:
        out = val
    elif r < 1.00:
        idx = _DP_ANCHOR_RATES.index(r)
        hi_r = _DP_ANCHOR_RATES[idx + 1]
        hi_v = _dp_anchor_value(osu_path, hi_r, parsed, domain, raw_prefetch=raw_prefetch)
        out = min(val, hi_v) if hi_v is not None else val
    else:
        idx = _DP_ANCHOR_RATES.index(r)
        lo_r = _DP_ANCHOR_RATES[idx - 1]
        lo_v = _dp_anchor_value(osu_path, lo_r, parsed, domain, raw_prefetch=raw_prefetch)
        out = max(val, lo_v) if lo_v is not None else val

    _dp_cache_put(_DP_ANCHOR_CACHE, key, out, _DP_ANCHOR_CACHE_MAX)
    return out


def _anchor_chain(target_rate: float) -> list[float]:
    """Anchors needed to compute _dp_anchor_value(target_rate), ordered from 1.00 outward."""
    r = round(float(target_rate), 2)
    idx = _DP_ANCHOR_RATES.index(r)
    idx_one = _DP_ANCHOR_RATES.index(1.00)
    if idx == idx_one:
        return [1.00]
    if idx < idx_one:
        return [_DP_ANCHOR_RATES[i] for i in range(idx_one, idx - 1, -1)]
    return [_DP_ANCHOR_RATES[i] for i in range(idx_one, idx + 1)]


def _enforce_monotonic_dp(osu_path, rate, raw_dp, parsed, domain) -> float | None:
    """Deterministic, order-independent monotone DP after _RICE_MODEL.

    1.00x NM is never passed here (stays bit-identical to benchmark calibration).
    Anchor rates are clamped sequentially away from 1.00x; interior rates are
    resolved via PAVA over a fixed per-bracket grid pinned at the two anchors.
    """
    r = min(max(float(rate), _DP_ANCHOR_RATES[0]), _DP_ANCHOR_RATES[-1])
    for a in _DP_ANCHOR_RATES:
        if abs(r - a) < 1e-6:
            v = _dp_anchor_value(osu_path, a, parsed, domain, known_raw=raw_dp)
            if v is not None:
                return round(v, 2)
            return round(raw_dp, 2) if raw_dp is not None else None

    lo = max([a for a in _DP_ANCHOR_RATES if a <= r + 1e-9], default=_DP_ANCHOR_RATES[0])
    hi = min([a for a in _DP_ANCHOR_RATES if a > lo + 1e-9], default=_DP_ANCHOR_RATES[-1])
    base_key = _dp_cache_base(osu_path)
    ckey = base_key + (lo, hi)
    curve = _dp_cache_get(_DP_CURVE_CACHE, ckey)
    if curve is None:
        rates = [lo] + list(_DP_BRACKET_POINTS.get((lo, hi), ())) + [hi]
        # Prefetch all uncached anchors in the chain + interior bracket points in parallel
        needed_anchors = []
        for a in _anchor_chain(lo) + _anchor_chain(hi):
            if a not in needed_anchors and _dp_cache_get(_DP_ANCHOR_CACHE, base_key + (a,)) is None:
                needed_anchors.append(a)
        interior_pts = list(rates[1:-1])
        prefetch_rates = list(needed_anchors)
        for pt in interior_pts:
            if pt not in prefetch_rates:
                prefetch_rates.append(pt)

        futs = {
            pt: _DP_BRACKET_POOL.submit(_raw_post_model_dp, osu_path, pt, parsed, domain)
            for pt in prefetch_rates
        }
        raw_prefetch = {pt: fut.result() for pt, fut in futs.items()}

        lo_v = _dp_anchor_value(osu_path, lo, parsed, domain, raw_prefetch=raw_prefetch)
        hi_v = _dp_anchor_value(osu_path, hi, parsed, domain, raw_prefetch=raw_prefetch)
        if lo_v is None or hi_v is None:
            return round(raw_dp, 2) if raw_dp is not None else None
        hi_v = max(hi_v, lo_v)
        vals = [lo_v]
        for pt in interior_pts:
            pv = raw_prefetch.get(pt)
            vals.append(pv if pv is not None else 0.5 * (lo_v + hi_v))
        vals.append(hi_v)
        fitted = _dp_pava(vals)
        interior = [min(max(v, lo_v), hi_v) for v in fitted[1:-1]]
        fitted = [lo_v] + (_dp_pava(interior) if interior else []) + [hi_v]
        curve = (tuple(rates), tuple(fitted))
        _dp_cache_put(_DP_CURVE_CACHE, ckey, curve, _DP_CURVE_CACHE_MAX)

    rates, vals = curve
    if r <= rates[0]:
        return round(float(vals[0]), 2)
    if r >= rates[-1]:
        return round(float(vals[-1]), 2)
    for i in range(len(rates) - 1):
        if rates[i] <= r <= rates[i + 1]:
            span = rates[i + 1] - rates[i]
            t = 0.0 if span <= 0 else (r - rates[i]) / span
            return round(float(vals[i] * (1.0 - t) + vals[i + 1] * t), 2)
    return round(float(vals[-1]), 2)


def _curve_stats(values, times=None):
    """Shape of the difficulty curve, not just its level.

    `strain_graph` carries ~300 samples of the chart's difficulty over time.
    Sunny's star rating already aggregates them, but it collapses the shape into
    one number.  A chart that is uniformly hard and a chart with one brutal
    section can share a star rating and feel completely different, so these
    describe how the demand is distributed:

        curve_p95 / curve_p99      the peak a player must survive
        curve_cv                   how uneven the chart is
        curve_peak_ratio           p95 over the mean
        curve_top10_share          share of total strain in the top decile
        curve_tw_p90               p90 of the demand, weighted by the time
                                   spent there (a sustained percentile, not a
                                   sample-count one: a long section matters
                                   more than a short spike)
        curve_late_ratio           mean of the last third over the first third,
                                   which is the fatigue signature

    Returns {} when there is not enough curve to describe.
    """
    vals = [float(v) for v in (values or []) if v is not None]
    if len(vals) < 20:
        return {}
    arr = np.asarray(vals, dtype=float)
    positive = arr[arr > 0]
    if positive.size < 20:
        return {}
    mean = float(positive.mean())
    std = float(positive.std())
    out = {
        "curve_mean": round(mean, 4),
        "curve_p50": round(float(np.percentile(positive, 50)), 4),
        "curve_p90": round(float(np.percentile(positive, 90)), 4),
        "curve_p95": round(float(np.percentile(positive, 95)), 4),
        "curve_p99": round(float(np.percentile(positive, 99)), 4),
        "curve_max": round(float(positive.max()), 4),
        "curve_cv": round(std / mean, 4) if mean > 1e-9 else 0.0,
        "curve_peak_ratio": round(float(np.percentile(positive, 95)) / mean, 4) if mean > 1e-9 else 0.0,
    }
    total = float(positive.sum())
    top = max(1, positive.size // 10)
    out["curve_top10_share"] = round(float(np.sort(positive)[-top:].sum()) / total, 4) if total > 1e-9 else 0.0

    # time-weighted p90: weight each sample by how long that demand is held
    if times and len(times) == len(vals):
        try:
            t = np.asarray([float(x) for x in times], dtype=float)
            dt = np.diff(t, prepend=t[0])
            dt = np.clip(dt, 0.0, None)
            idx = arr > 0
            if idx.any() and dt[idx].sum() > 0:
                order = np.argsort(arr[idx])
                w = dt[idx][order]
                cum = np.cumsum(w) / w.sum()
                v_sorted = arr[idx][order]
                out["curve_tw_p90"] = round(float(v_sorted[min(len(v_sorted) - 1, int(np.searchsorted(cum, 0.90)))]), 4)
        except (TypeError, ValueError):
            pass

    third = max(1, positive.size // 3)
    head = float(positive[:third].mean())
    tail = float(positive[-third:].mean())
    if head > 1e-9:
        out["curve_late_ratio"] = round(tail / head, 4)
    return out


def _rice_view(parsed):
    """Rice press view: drop LN release tails from notes/rows.

    Each long note contributes its head once; the release is NOT a separate
    note.  Without this the parser's ``include_ln_tails`` rows are scored as
    rice presses, creating fake minijacks and inflated NPS (LN overrating).
    """
    events = parsed.get("note_events") or []
    tail_keys = {
        (int(ev.get("time_ms", 0)), int(ev.get("col", 0)))
        for ev in events
        if ev.get("event_type") == "ln_end"
    }
    if not tail_keys:
        return parsed
    notes = [
        n for n in (parsed.get("notes") or [])
        if (int(n[0]), int(n[1])) not in tail_keys
    ]
    try:
        rows = _parser_build_rows(notes, 0)
    except Exception:
        rows = parsed.get("rows") or []
    p = dict(parsed)
    p["notes"] = notes
    p["rows"] = rows
    return p


def _apply_rate(parsed, rate):
    """Timing-scale a parsed dict to a real playback rate.

    Sunny SR and MinaCalc already see the rate, so the structural /
    biomechanical signals must see the SAME timing.  Otherwise the
    triangulation mixes rate-scaled SR/MSD with NM choke, BPM, sustain and
    repetition features (the reported DT underestimation).
    """
    try:
        r = float(rate)
    except (TypeError, ValueError):
        return parsed
    if r <= 0 or abs(r - 1.0) < 1e-9:
        return parsed
    inv = 1.0 / r
    p = dict(parsed)
    p["notes"] = [(t * inv, c) for (t, c) in (parsed.get("notes") or [])]
    p["rows"] = [
        {"t": row["t"] * inv, "cols": row.get("cols", ())}
        for row in (parsed.get("rows") or [])
    ]
    raw_events = parsed.get("note_events")
    if raw_events:
        scaled_events = []
        for ev in raw_events:
            ne = dict(ev)
            for tk in ("time_ms", "ln_start_ms", "ln_end_ms", "duration_ms"):
                if tk in ne and ne[tk] is not None:
                    ne[tk] = ne[tk] * inv
            scaled_events.append(ne)
        p["note_events"] = scaled_events
    p["drain_time_s"] = float(parsed.get("drain_time_s", 0.0) or 0.0) * inv
    for k in ("bpm", "bpm_min", "bpm_max", "bpm_common"):
        v = parsed.get(k)
        if v is not None:
            try:
                p[k] = float(v) * r
            except (TypeError, ValueError):
                pass
    return p


def analyze_beatmap_prototype(osu_path, mod="NM", rate=None, parsed=None, domain=None,
                              _no_anchor=False):
    """Analyze one map with the prototype engine.

    mod: "NM" | "DT" | "HT" | "NC" (NC == DT rate).
    rate: custom lazer clock rate (0.5-2.0) or None for the mod's native rate.
    The SR bridge enforces non-decreasing SR in rate (isotonic clamp, per-map
    registry) and the final DP is floored/ceilinged against the neighboring
    native anchors, so a higher rate never shows a lower difficulty.
    """
    if not os.path.exists(osu_path):
        return {"error": "file_not_found"}

    if parsed is None:
        parsed = parsear_osu_v2(osu_path, enforce_mode_mania=True)
    if parsed.get("rejected"):
        return {"error": "rejected_domain"}

    if domain is None:
        domain = validate_domain(parsed)
    if not domain.get("valid", True):
        return {"error": "rejected_domain", "reason": domain.get("rejection_reason")}

    # Rice-only structural view is implemented in `_rice_view` but DISABLED:
    # removing LN release tails shifts the NM calibration of the published
    # model (which was fit with tails included) and regresses the benchmark.
    # Re-enable together with the Fase-4 recalibration, not before.
    parsed_rice = parsed
    try:
        _rate_eff = float(rate) if rate else _MOD_RATE.get(mod, 1.0)
    except (TypeError, ValueError):
        _rate_eff = 1.0
    parsed_eff = _apply_rate(parsed_rice, _rate_eff)
    drain_s = float(parsed_eff.get("drain_time_s", 0.0) or 0.0)
    notes = parsed_eff.get("notes", [])
    _rate_msd = _rate_eff

    # Determine upfront whether DP will be resolved from the monotone anchor bracket
    _needs_monotone_dp = (not _no_anchor) and (_rate_eff > 0) and (abs(round(float(_rate_eff), 4) - 1.0) > 1e-6)
    if _needs_monotone_dp:
        _r_clamped = min(max(float(_rate_eff), _DP_ANCHOR_RATES[0]), _DP_ANCHOR_RATES[-1])
        _is_dp_anchor = any(abs(_r_clamped - a) < 1e-6 for a in _DP_ANCHOR_RATES)
    else:
        _is_dp_anchor = True

    # Parallel ingestion: Run Sunny SR, MinaCalc MSD, Feature extraction, and Biomech strain concurrently
    _need_sr_curves = bool(_RICE_MODEL and _RICE_MODEL.get("schema") == "e4_v1") and _is_dp_anchor
    fut_sunny = _ISOR_POOL.submit(analyze_primary_sr, osu_path, mod=mod, rate=rate, include_curves=_need_sr_curves)
    fut_msd = _ISOR_POOL.submit(calculate_msd, osu_path, rate=_rate_msd)
    fut_feat = _ISOR_POOL.submit(extract_features, parsed_eff)
    fut_m527 = None
    if _RICE_MODEL and _RICE_MODEL.get("msd527_names"):
        def _run_m527():
            try:
                from display_scores import msd527 as _calc_msd527
                return _calc_msd527(osu_path, rate=_rate_msd) or {}
            except Exception:
                return {}
        fut_m527 = _ISOR_POOL.submit(_run_m527)

    def _run_bio():
        try:
            bio_rows = build_bio_rows(parsed_eff.get("rows", []), BIO_CONFIG["row_tolerance_ms"])
            bio_res = biomech_numeric(bio_rows, BIO_CONFIG)
            return bio_res, float(bio_res.get("bio_numeric", 0.0) or 0.0)
        except Exception:
            return None, 0.0

    fut_bio = _ISOR_POOL.submit(_run_bio)
    choke_info = extract_choke_and_local_strains(notes, drain_s)

    sunny_res = fut_sunny.result()
    msd_res = fut_msd.result() or {}
    features = fut_feat.result()
    bio_res, bio_numeric = fut_bio.result()
    msd527_res = fut_m527.result() if fut_m527 is not None else None

    if not sunny_res.get("success"):
        return {"error": f"sunny_error: {sunny_res.get('error')}"}

    raw_sr = float(sunny_res.get("sr", 0.0))
    sunny_strains = {
        "jbar_max": float(sunny_res.get("jbar_max", 0.0)),
        "pbar_max": float(sunny_res.get("pbar_max", 0.0)),
        "xbar_max": float(sunny_res.get("xbar_max", 0.0)),
        "abar_mean": float(sunny_res.get("abar_mean", 0.0))
    }

    # 4. Pattern Classification (Using robust cosine profile matching)
    sr_gate = raw_sr
    if sr_gate < 7.0:
        classification = classify_from_parsed(parsed_eff)
        if classification.get("confidence", 0.0) < 0.10:
            classification = classify_family(sunny_res, features, domain, fitted=False)
    else:
        classification = classify_family(sunny_res, features, domain, fitted=False)

    family = classification.get("family", "hybrid")
    conf = classification.get("confidence", 0.70)

    # 4b. Reported family.  The routing above deliberately stays on the
    # hand-tuned classifier: `lin_base` was fitted against that assignment and a
    # refit does not reproduce it (out-of-fold MAE 0.2575 vs the deployed
    # 0.2525, measured).  The overlay, however, should show the best
    # classification available, so when a fitted model is installed it only
    # overrides the *reported* family.  With no fitted model both are identical.
    family_display = family
    conf_display = conf
    try:
        _display_cls = classify_family(sunny_res, features, domain, fitted=True)
        if _display_cls.get("family"):
            family_display = _display_cls["family"]
            conf_display = float(_display_cls.get("confidence") or conf)
    except Exception:  # noqa: BLE001 - display must never break the analysis
        pass

    # 5. Multidimensional Triangulation
    triang = compute_triangulated_rank(raw_sr, sunny_strains, choke_info, msd_res, family, conf,
                                       features_ref=features, bio_numeric=bio_numeric)

    # 5b. Calibrated ridge error-corrector (holdout-trained on the VSRG benchmark).
    # Gates: (1) LN-dominant charts keep the uncorrected ranking (out of the
#        corrected scope);
    #        (2) the model was trained on the 11-17+ band, so low-band charts
    #        (dp_base < 10.5) are not corrected (out-of-domain residuals).
    # Optional calibrated linear base (lin_base): the three projections are
    # recombined with per-skillset least-squares coefficients fitted on the
    # 11-17+ band (human criterion), blended C1 with the organic triangulation
    # via a sigmoid on the original base. Global and continuous.
    base = triang["dp"]
    _lin_dbg = None
    if _RIDGE_MODEL and _RIDGE_MODEL.get("lin_base"):
        _lb = _RIDGE_MODEL["lin_base"]
        _coef = _lb.get(triang["sk_key"]) or _lb.get("general")
        _base_lin = (_coef[0] + _coef[1] * triang["dp_sr"] + _coef[2] * triang["dp_choke"]
                     + _coef[3] * triang["dp_msd"])
        _blend = _RIDGE_MODEL.get("lin_blend", {"k": 8.0, "x0": 11.0})
        _w = _sigmoid(triang["dp"], k=float(_blend.get("k", 8.0)), x0=float(_blend.get("x0", 11.0)))
        base = _w * _base_lin + (1.0 - _w) * triang["dp"]
        # Diagnostics only (cost: one small dict per analysis).  Exposes the
        # exact state lin_base recombines, so its coefficients can be refitted
        # against the final dp instead of a guess at which pipeline stage
        # produced it.  Nothing downstream reads this key.
        _lin_dbg = {
            "tri": round(float(triang["dp"]), 6),
            "base_lin": round(float(_base_lin), 6),
            "w": round(float(_w), 6),
            "sk_key": triang["sk_key"],
            "coef": [float(c) for c in _coef],
        }

    # Top-scale gate (continuous, C0): the VSRG benchmark never grades above
    # ~18.6 DP, so the lin_base blend compresses the official dan ladder at
    # the top (Zeta-Kappa packs live at 19.5-20.5 DP). Above the benchmark's
    # reachable range the base returns to the canonical SR ruler projection
    # (dp_sr), lifted only as far as the official Kappa threshold (20.2 DP),
    # so maps already past it are never overshot. Zero effect below 18.8 DP
    # (every VSRG benchmark map stays untouched).
    _GATE_LO, _GATE_HI, _TOP_TARGET = 18.8, 19.2, 20.2
    if base > _GATE_LO:
        _gt = min(1.0, (base - _GATE_LO) / (_GATE_HI - _GATE_LO))
        _gt = 0.5 * (1.0 - math.cos(math.pi * _gt))
        _lift = min(0.6, max(0.0, _TOP_TARGET - triang["dp_sr"]))
        base = _gt * (triang["dp_sr"] + _lift) + (1.0 - _gt) * base

    dp_ridge, ridge_corr = base, 0.0
    _ln_ratio = float(domain.get("ln_ratio", 0.0) or 0.0)
    # Dual models declare a low-band corrector; the high-band gate (>= 10.5)
    # opens only in that case (same LN protection).
    _dual_low = bool(_RIDGE_MODEL and _RIDGE_MODEL.get("dual"))
    if _ln_ratio <= 0.18 and (base >= 10.5 or (_dual_low and base >= 1.2)):
        _purity = float(features.get("stream_purity", 0.0) or 0.0)
        _subrank = {
            "sk_key": triang.get("sk_key", ""),
            "dp_sr": triang["dp_sr"], "dp_choke": triang["dp_choke"],
            "dp_msd": triang["dp_msd"], "mod_sr": triang["mod_sr"], "raw_sr": raw_sr,
            "ti": float(features.get("timing_irregularity", 0.0) or 0.0),
            "burst_ratio": float(choke_info.get("burst_ratio", 1.0) or 1.0),
            "dur": float(drain_s),
            "quad": float(features.get("quad_ratio", 0.0) or 0.0),
            "hand": float(features.get("hand_ratio", 0.0) or 0.0),
            "choke": float(choke_info.get("choke_10s_nps", 0.0) or 0.0),
            "msd_overall": float(msd_res.get("overall", 0.0) or 0.0) if msd_res else 0.0,
            "bpm": float(parsed_eff.get("bpm", 0.0) or 0.0),
        }
        dp_ridge, ridge_corr = apply_ridge_correction(base, bio_res, msd_res,
                                                      sunny_strains=sunny_strains, purity=_purity,
                                                      subrank=_subrank, texture=features,
                                                      entropy=_mask_transition_entropy(
                                                          parsed.get("rows") or []))
    # NOTE (ISOR 3.2, Fase A/B1): `_mask_transition_entropy` is a validated
    # orthogonal reading axis (|r| < 0.15 vs SR/choke/MSD).  A hand-fitted,
    # band-gated modulator improved band 1-11 (0.5197 -> 0.4987) but regressed
    # tech (0.3040 -> 0.3166) and band 11-14, so it was reverted.  It must be
    # integrated as a Ridge feature with joint recalibration (Fase C), not as a
    # standalone correction.
    # Top cap (continuous): the official ladder ends with Kappa, which spans
    # DP 20.00-20.99.  The dual/ridge stack may extrapolate beyond that, so the
    # final DP is bounded just under the top of Kappa.  (It used to be capped at
    # 20.5 — the middle of Kappa — which truncated the whole upper half of the
    # last tier and made a Kappa chart unable to read as Kappa High.)
    # No VSRG benchmark map is affected (max measured ~18.1 DP).
    dp_ridge = min(dp_ridge, _MAX_DP)

    # Anchor calibration of the level (see _RIDGE_ANCHORS). Applied AFTER the cap
    # so the shifted value is the one that gets capped, and BEFORE the native-rate
    # monotonicity clamp so the clamp still sees a monotone sequence.
    if _RIDGE_ANCHORS is not None:
        try:
            _c, _w, _a = _RIDGE_ANCHORS
            _h = 0.0
            for _ci, _ai in zip(_c, _a):
                _h += _ai * math.exp(-((base - _ci) / _w) ** 2)
            dp_ridge = min(max(dp_ridge + _h, 0.0), _MAX_DP)
        except Exception:
            pass

    triang["dp"] = round(dp_ridge, 2)

    # Shape of the demand curve; also the input of the band-limited correction.
    curve_stats = _curve_stats(
        (sunny_res.get("strain_graph") or {}).get("values"),
        (sunny_res.get("strain_graph") or {}).get("times"),
    )

    # Band-limited learned model (legacy hard-gated tree model, E2, E3, or E4 MoE+Phys96)
    # + post-model monotonicity clamp.  For non-anchor custom rates (e.g. 1.15x), the
    # monotone bracket curve replaces triang["dp"] unconditionally, so we skip running
    # the un-anchored E4 pass unless the bracket lookup fails.
    if _needs_monotone_dp and not _is_dp_anchor:
        _mono_dp = _enforce_monotonic_dp(osu_path, _rate_eff, None, parsed, domain)
        if _mono_dp is not None:
            triang["dp"] = _mono_dp
        elif _RICE_MODEL is not None:
            _dp_tri_val = float(_lin_dbg["tri"]) if (_lin_dbg and "tri" in _lin_dbg) else float(triang["dp"])
            _fallback_curves = sunny_res.get("_sr_curves")
            if _fallback_curves is None and _RICE_MODEL.get("schema") == "e4_v1":
                _fallback_curves = analyze_primary_sr(osu_path, mod=mod, rate=rate, include_curves=True).get("_sr_curves")
            triang["dp"] = _predict_e2_rice_model(
                _RICE_MODEL, triang, raw_sr, features, curve_stats,
                parsed_eff, bio_res, msd527_res, _dp_tri_val, msd_res=msd_res,
                sr_curves=_fallback_curves,
            )
    else:
        if _RICE_MODEL is not None:
            _dp_tri_val = float(_lin_dbg["tri"]) if (_lin_dbg and "tri" in _lin_dbg) else float(triang["dp"])
            triang["dp"] = _predict_e2_rice_model(
                _RICE_MODEL, triang, raw_sr, features, curve_stats,
                parsed_eff, bio_res, msd527_res, _dp_tri_val, msd_res=msd_res,
                sr_curves=sunny_res.get("_sr_curves"),
            )
        if _needs_monotone_dp:
            _mono_dp = _enforce_monotonic_dp(
                osu_path, _rate_eff, float(triang["dp"]), parsed, domain
            )
            if _mono_dp is not None:
                triang["dp"] = _mono_dp

    triang["ridge_correction"] = ridge_corr
    
    _tier_idx = min(len(DAN_ORDER) - 1, max(0, int(triang["dp"]) - 1))
    triang["dan_short"] = DAN_ORDER[_tier_idx]
    triang["dan_label"] = DAN_DISPLAY.get(DAN_ORDER[_tier_idx], DAN_ORDER[_tier_idx])
    
    _frac = round(triang["dp"] - math.floor(triang["dp"]), 2)
    _sublevel = "High"
    for q_lo, q_hi, label in SUBLEVEL_QUINTILES:
        if q_lo <= _frac <= q_hi:
            _sublevel = label
            break
    triang["sublevel"] = _sublevel

    return {
        "title": parsed.get("title", "Unknown"),
        "version": parsed.get("version", "Unknown"),
        "bpm": float(parsed_eff.get("bpm", 0.0) or 0.0),
        "drain_s": drain_s,
        "note_count": int(len(notes)),
        "family": family_display,
        "family_confidence": conf_display,
        "raw_sr": raw_sr,
        "modulated_sr": triang["mod_sr"],
        "dp": triang["dp"],
        "dp_sr": triang["dp_sr"],
        "dp_choke": triang["dp_choke"],
        "dp_msd": triang["dp_msd"],
        "dp_bio": triang.get("dp_bio"),
        "bio_numeric": round(bio_numeric, 4) if bio_numeric else None,
        "sk_key": triang.get("sk_key", ""),
        "weights": triang.get("weights", {}),
        "dan_label": triang["dan_label"],
        "dan_short": triang["dan_short"],
        "sublevel": triang["sublevel"],
        "ridge_correction": triang.get("ridge_correction", 0.0),
        "_lin_debug": _lin_dbg,
        "curve_stats": curve_stats,
        "sk_profile": triang.get("sk_profile") or {},
        "choke_info": choke_info,
        "sunny_strains": sunny_strains,
        "strain_graph": sunny_res.get("strain_graph"),
        "msd": msd_res,
        "features": features
    }


# Public API alias
analyze_beatmap_isor = analyze_beatmap_prototype

