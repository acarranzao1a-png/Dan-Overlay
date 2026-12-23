"""
isor_engine.py -- ISOR Rewrite Public Facade for DanOverlay 4.0 (osu!mania 4K Rice/Hybrid).

First-principles stochastic human motor-control + D4-equivariant anatomical Graph-TCN +
event-driven phase-invariant multi-specialist dan estimator.

Key guarantees:
  - Zero MinaCalc (msd.exe), zero Sunny SR, zero SciPy/PyTorch/sklearn at runtime.
  - Pure NumPy with optional zero-dependency compiled Rust native core.
  - Exact 0.000000 D4 8-symmetry invariance (mirror, hand-swap, intra-hand flips).
  - Exact strict rate monotonicity across NM, HT, DT, NC, and arbitrary custom rates.
  - Exact physiological break-removal sensitivity on courses and marathons.

Scale contract:
  - `res.dan` is on the Reform Dan numeric scale (Mid Delta = 14.0, [13.5, 14.5) = Delta).
  - DanOverlay UI & `celestial_ruler.json` use the +0.5 DP ladder scale
    (Mid Delta = 14.50, [14.00, 15.00) = Delta, clamped to [1.00, 20.99]).
"""
from __future__ import annotations

import math
import os
import sys
import threading
from typing import Dict, Optional, Tuple

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SRC_DIR = os.path.dirname(_THIS_DIR)
_PROJECT_ROOT = os.path.dirname(_SRC_DIR)
for _p in (
    _THIS_DIR,
    _SRC_DIR,
    os.path.join(_SRC_DIR, "02_runtime_bridge"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from isor_core.engine import ISORv4Engine, ISORv4Result
from isor_core.native_bridge import has_native_core

try:
    from resource_path import resource_path as _resource_path
except Exception:  # noqa: BLE001
    _resource_path = None

# ── Dan Definitions (shared with DanOverlay UI & Celestial ruler) ─────────────

DAN_ORDER = [
    "1st", "2nd", "3rd", "4th", "5th",
    "6th", "7th", "8th", "9th", "10th",
    "Alpha", "Beta", "Gamma", "Delta", "Epsilon",
    "Zeta", "Eta", "Theta", "Iota", "Kappa",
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

# Reform Dan numeric scale (Mid Delta = 14.0) -> DanOverlay DP ladder (Mid Delta = 14.50).
DP_SCALE_OFFSET = 0.5
RICE_MODEL_DP_OFFSET = DP_SCALE_OFFSET  # backward-compatible alias
_MIN_DP = 1.00
_MAX_DP = 20.99

_MOD_RATE = {
    "HT": 0.75,
    "DT": 1.50,
    "NC": 1.50,
    "NM": 1.00,
}

# ── Thread-Safe Singleton Model Loader ────────────────────────────────────────

_ENGINE_LOCK = threading.Lock()
_ENGINE: Optional[ISORv4Engine] = None
_ENGINE_PATH: Optional[str] = None


def _resolve_model_path(explicit_path: Optional[str] = None) -> str:
    if explicit_path:
        return explicit_path
    env_path = os.environ.get("ISOR_MODEL_PATH", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    candidates = []
    if _resource_path is not None:
        candidates.append(_resource_path("config", "isor_rewrite_model.json"))
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        candidates.append(os.path.join(meipass, "config", "isor_rewrite_model.json"))
    candidates.append(os.path.join(_PROJECT_ROOT, "config", "isor_rewrite_model.json"))
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return candidates[0] if candidates else os.path.join(_PROJECT_ROOT, "config", "isor_rewrite_model.json")


def load_model(path: Optional[str] = None) -> ISORv4Engine:
    """Load (or reload) the ISOR Rewrite model JSON into the singleton engine."""
    global _ENGINE, _ENGINE_PATH
    resolved = _resolve_model_path(path)
    with _ENGINE_LOCK:
        _ENGINE = ISORv4Engine.load(resolved)
        _ENGINE_PATH = resolved
        return _ENGINE


def get_engine() -> ISORv4Engine:
    """Return the singleton ISOR Rewrite engine, loading it lazily if needed."""
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE
    with _ENGINE_LOCK:
        if _ENGINE is None:
            resolved = _resolve_model_path()
            _ENGINE = ISORv4Engine.load(resolved)
            global _ENGINE_PATH
            _ENGINE_PATH = resolved
        return _ENGINE


def warmup() -> bool:
    """Preload the ISOR Rewrite model and native Rust core in background warmup."""
    try:
        get_engine()
        return True
    except Exception:  # noqa: BLE001
        return False


# ── Helpers ───────────────────────────────────────────────────────────────────

def _apply_rate_to_parsed(parsed: Optional[Dict], rate: float) -> Optional[Dict]:
    """Scale parsed chart note/row timestamps for accurate rate-adjusted NPS display."""
    if not parsed:
        return parsed
    r = float(rate)
    if abs(r - 1.0) <= 1e-6:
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


def _dp_to_tier_and_sublevel(dp: float) -> Tuple[str, str, str]:
    """Map DanOverlay DP coordinate [1.00, 20.99] -> (dan_short, dan_label, sublevel)."""
    dp_c = min(_MAX_DP, max(_MIN_DP, float(dp)))
    tier_idx = min(len(DAN_ORDER) - 1, max(0, int(dp_c) - 1))
    dan_short = DAN_ORDER[tier_idx]
    dan_label = DAN_DISPLAY.get(dan_short, dan_short)

    frac = round(dp_c - math.floor(dp_c), 2)
    sublevel = "High"
    for q_lo, q_hi, label in SUBLEVEL_QUINTILES:
        if q_lo <= frac <= q_hi:
            sublevel = label
            break
    return dan_short, dan_label, sublevel


def _classify_physiological_family(
    breakdown: Dict[str, float],
    features: Optional[Dict] = None,
) -> Tuple[str, float]:
    """Derive a clean chart family label from ISOR Rewrite's 4-axis motor breakdown."""
    p_jack = float(breakdown.get("jack_wrist_pct", 0.0) or 0.0)
    p_stream = float(breakdown.get("hkb_stream_pct", 0.0) or 0.0)
    p_tech = float(breakdown.get("reading_clock_pct", 0.0) or 0.0)
    p_stam = float(breakdown.get("stamina_wbal_pct", 0.0) or 0.0)

    scores = {
        "jack": p_jack,
        "speed": p_stream,
        "tech": p_tech * 1.35,
        "stamina": p_stam * 1.55,
    }
    if features:
        jump_ratio = float(features.get("jump_ratio", 0.0) or 0.0)
        hand_ratio = float(features.get("hand_ratio", 0.0) or 0.0)
        if scores["speed"] >= scores["jack"] and (jump_ratio + hand_ratio) >= 0.35 and p_stam >= 12.0:
            scores["stamina"] = max(scores["stamina"], scores["speed"] * 1.05)

    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_fam, top_val = ordered[0]
    second_val = ordered[1][1]
    total = sum(scores.values()) + 1e-6
    if top_val < 1e-3:
        return "hybrid", 0.5
    margin = (top_val - second_val) / max(top_val, 1e-6)
    if margin < 0.12:
        return "hybrid", round(min(0.99, max(0.50, 0.60 + (top_val / total) * 0.35)), 3)
    conf = min(0.99, max(0.55, 0.55 + 0.44 * margin))
    return top_fam, round(conf, 3)


def _effective_rate(mod: str, rate: Optional[float]) -> float:
    if rate is not None:
        try:
            r = float(rate)
            if r > 0.0:
                return r
        except (TypeError, ValueError):
            pass
    return _MOD_RATE.get(str(mod or "NM").upper().strip(), 1.0)


# ── Public Entry Point ────────────────────────────────────────────────────────

def analyze_beatmap_isor(
    osu_path: str,
    mod: str = "NM",
    rate: Optional[float] = None,
    parsed: Optional[Dict] = None,
    domain: Optional[Dict] = None,
    strict_domain: bool = False,
) -> Dict:
    """Analyze a 4K osu!mania Rice/Hybrid beatmap with ISOR Rewrite.

    Parameters
    ----------
    osu_path : str
        Path to the `.osu` file (or temporary converted `.osu` for Etterna simfiles).
    mod : str
        Active mod label: "NM", "DT", "NC", or "HT".
    rate : float or None
        Custom clock rate (e.g. from osu!lazer or Etterna). Overrides `mod` rate when set.
    parsed : dict or None
        Pre-parsed chart dict from `parser.parsear_osu_v2` or `etterna.parse_simfile` (optional).
    domain : dict or None
        Pre-validated domain dict from `validator.validate_domain` (optional).
    strict_domain : bool
        When True, reject charts failing soft validator thresholds (< 20 notes or < 5s drain).

    Returns
    -------
    dict
        Structured payload consumed by `src/pipeline.py`.
    """
    if not osu_path or not os.path.exists(osu_path):
        return {"error": "file_not_found"}

    if parsed is not None and parsed.get("rejected"):
        return {"error": "rejected_domain"}

    if domain is not None and not domain.get("valid", True):
        # Always enforce hard 4K / minimum-notes constraints; honor strict_domain
        # for soft thresholds (< 20 notes or < 5s drain), matching Legacy.
        hard_invalid = (
            not domain.get("is_4k", False)
            or domain.get("is_7k", False)
            or int(domain.get("note_count", 0) or 0) < 10
        )
        if strict_domain or hard_invalid:
            return {"error": "rejected_domain", "reason": domain.get("rejection_reason")}

    rate_eff = _effective_rate(mod, rate)
    engine = get_engine()

    res: ISORv4Result = engine.estimate(
        osu_path,
        rate=rate_eff,
        target_acc=0.96,
        od=8.0,
        compute_98=True,
        include_strain_graph=True,
    )

    raw_dan = float(res.dan)
    dp = round(min(_MAX_DP, max(_MIN_DP, raw_dan + DP_SCALE_OFFSET)), 2)
    dan_short, dan_label, sublevel = _dp_to_tier_and_sublevel(dp)

    # Extract lightweight rate-adjusted overlay features (nps_p90, nps_curve, chord ratios)
    features: Dict = {}
    parsed_eff = _apply_rate_to_parsed(parsed, rate_eff) if parsed is not None else None
    if parsed_eff is not None:
        try:
            from feature_extractor import extract_features
            features = extract_features(parsed_eff) or {}
        except Exception:  # noqa: BLE001
            features = {}

    breakdown = dict(res.breakdown or {})
    family, family_conf = _classify_physiological_family(breakdown, features=features)

    # Map native 4-axis motor breakdown percentages (0..100) into UI strain component bars
    # so skins displaying 4-bar breakdown remain responsive without running Sunny SR.
    motor_bars = {
        "jbar_max": round(float(breakdown.get("jack_wrist_pct", 0.0) or 0.0), 2),
        "pbar_max": round(float(breakdown.get("hkb_stream_pct", 0.0) or 0.0), 2),
        "xbar_max": round(float(breakdown.get("reading_clock_pct", 0.0) or 0.0), 2),
        "abar_mean": round(float(breakdown.get("stamina_wbal_pct", 0.0) or 0.0), 2),
    }

    drain_s = float(parsed_eff.get("drain_time_s", res.duration_s) or res.duration_s) if parsed_eff else float(res.duration_s)
    _meta = (parsed.get("metadata") or {}) if isinstance(parsed, dict) else {}
    title = (parsed.get("title") if isinstance(parsed, dict) else None) or _meta.get("title") or "Unknown"
    version = (parsed.get("version") if isinstance(parsed, dict) else None) or _meta.get("version") or "Unknown"
    bpm_eff = float(parsed_eff.get("bpm", 0.0) or 0.0) if parsed_eff else 0.0

    return {
        "title": title,
        "version": version,
        "bpm": bpm_eff,
        "drain_s": drain_s,
        "note_count": int(res.n_notes),
        "family": family,
        "family_confidence": family_conf,
        "raw_sr": 0.0,
        "dp": dp,
        "dan": round(raw_dan, 4),
        "dan_98": round(float(res.dan_98), 4),
        "dan_label": dan_label,
        "dan_short": dan_short,
        "sublevel": sublevel,
        "chart_class": res.chart_class,
        "rate": float(res.rate),
        "theta_96": round(float(res.theta_96), 4),
        "theta_98": round(float(res.theta_98), 4),
        "discrimination": round(float(res.discrimination), 4),
        "breakdown": breakdown,
        "latency_ms": round(float(res.latency_ms), 2),
        "engine_version": engine.version,
        "native_rust": has_native_core(),
        "sunny_strains": motor_bars,
        "strain_graph": res.strain_graph,
        "msd": {},
        "features": features,
    }


# Backward-compatible alias
analyze_beatmap_prototype = analyze_beatmap_isor
