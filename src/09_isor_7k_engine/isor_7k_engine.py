"""
isor_7k_engine.py -- ISOR 7K Regular Public Facade (same interface as 4K isor_engine.py).

Pure-NumPy standalone runtime for osu!mania 7K Regular (ln_ratio <= 0.18):
  - Zero MinaCalc, zero Sunny SR, zero SciPy/PyTorch/sklearn at runtime.
  - Zero imports from research/ or 4K isor_v4 / isor_core (safe coexistence in same process).
  - Exact left-right mirror invariance (< 1e-14), strict rate monotonicity (DT/NC/HT/custom),
    break/add-note/lengthen monotonicity, and true multi-song marathon handling (>= 4 songs & >= 6 min).
  - Refuses > 18% LN charts explicitly (`error="ln_out_of_scope"`, `dan=None`, `dp_7k=None`).
  - All file/format/domain errors return structured dicts and never crash the caller.

Two-scale contract:
  - Internal `dan`: integer is center of tier (0th=0.0, ..., Gamma=11.0 [10.5, 11.5), Stellium=14.0).
  - Display `dp_7k`: `dan + 0.5` (0th=[0.00, 0.99], ..., Gamma=[11.00, 11.99], Stellium=[14.00, 14.99]).
"""
from __future__ import annotations

import math
import os
import re
import sys
import threading
from typing import Any, Dict, Optional, Tuple

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from isor_7k_core.engine import (
    DEFAULT_SCALE_7K,
    ISOR7KEngine,
    ISOR7KResult,
    TIER_NAMES_7K,
    TYPE_ORDER_7K,
    format_dan_7k_display,
    load_scales_config,
)
from isor_7k_core.native_bridge import has_native_core

try:
    from resource_path import resource_path as _resource_path
except Exception:  # noqa: BLE001
    _resource_path = None

# ── Mod / Rate Parsing (NM, DT, NC, HT, MR/Mirror, combinations, exact lazer rates) ──

_ENGINE_LOCK = threading.Lock()
_ENGINE: Optional[ISOR7KEngine] = None
_ENGINE_PATH: Optional[str] = None


def _resolve_model_path(explicit_path: Optional[str] = None) -> str:
    if explicit_path:
        return explicit_path
    env_path = os.environ.get("ISOR_7K_MODEL_PATH", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    candidates = [
        # Standalone package model right next to isor_7k_engine.py (prototype/isor_7k/src/)
        os.path.join(_THIS_DIR, "isor_7k_model.json"),
    ]
    if _resource_path is not None:
        try:
            candidates.append(_resource_path("config", "isor_7k_model.json"))
        except Exception:  # noqa: BLE001
            pass
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        candidates.append(os.path.join(meipass, "config", "isor_7k_model.json"))
    # Repository config fallback (after integration into src/09_isor_7k_engine/)
    parent_root = os.path.dirname(os.path.dirname(_THIS_DIR))
    candidates.append(os.path.join(parent_root, "config", "isor_7k_model.json"))
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return candidates[0]


def _resolve_scales_path(explicit_path: Optional[str] = None) -> Optional[str]:
    if explicit_path:
        return explicit_path
    env_path = os.environ.get("ISOR_7K_SCALES_PATH", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    candidates = [
        os.path.join(_THIS_DIR, "isor_7k_scales.json"),
    ]
    if _resource_path is not None:
        try:
            candidates.append(_resource_path("config", "isor_7k_scales.json"))
        except Exception:  # noqa: BLE001
            pass
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        candidates.append(os.path.join(meipass, "config", "isor_7k_scales.json"))
    parent_root = os.path.dirname(os.path.dirname(_THIS_DIR))
    candidates.append(os.path.join(parent_root, "config", "isor_7k_scales.json"))
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None


def load_model(path: Optional[str] = None, scales_path: Optional[str] = None) -> ISOR7KEngine:
    """Load (or reload) the frozen ISOR 7K Regular model JSON and scales config into the singleton engine."""
    global _ENGINE, _ENGINE_PATH
    resolved = _resolve_model_path(path)
    resolved_scales = _resolve_scales_path(scales_path)
    with _ENGINE_LOCK:
        _ENGINE = ISOR7KEngine.load(resolved, scales_path=resolved_scales)
        _ENGINE_PATH = resolved
        return _ENGINE


def get_engine() -> ISOR7KEngine:
    """Return the singleton ISOR 7K Regular engine, loading it lazily if needed."""
    global _ENGINE, _ENGINE_PATH
    if _ENGINE is not None:
        return _ENGINE
    with _ENGINE_LOCK:
        if _ENGINE is None:
            resolved = _resolve_model_path()
            resolved_scales = _resolve_scales_path()
            _ENGINE = ISOR7KEngine.load(resolved, scales_path=resolved_scales)
            _ENGINE_PATH = resolved
        return _ENGINE


def in_scale(dan: float, scale: str = DEFAULT_SCALE_7K) -> Dict[str, Any]:
    """A dan of this engine (its `dan`, not `dp_7k`) in another scale of config/isor_7k_scales.json."""
    return format_dan_7k_display(dan, scale=scale, scales_config=get_engine().scales_config)


def warmup(path: Optional[str] = None, scales_path: Optional[str] = None) -> bool:
    """Preload the ISOR 7K Regular model JSON in background warmup."""
    try:
        if path is not None or scales_path is not None:
            load_model(path, scales_path=scales_path)
        else:
            get_engine()
        return True
    except Exception:  # noqa: BLE001
        return False


def _parse_mod_and_rate(mod: str, rate: Optional[float], mirror: bool) -> Tuple[Optional[float], bool, str]:
    """Parse active mod string (NM, DT, NC, HT, MR/Mirror, combos like DTMR/HT+MR) and explicit rate."""
    mod_clean = str(mod or "NM").upper().strip()
    tokens = [t for t in re.split(r"[\s,+/|_-]+", mod_clean) if t]

    has_mirror = bool(mirror)
    mod_rate = 1.0
    for tok in tokens:
        if tok in ("MR", "MIRROR"):
            has_mirror = True
        elif tok in ("DT", "NC"):
            mod_rate = 1.5
        elif tok == "HT":
            mod_rate = 0.75
        else:
            # Handle compact combos like "DTMR", "NCMR", "HTMR", "MRDT"
            if "MIRROR" in tok or "MR" in tok:
                has_mirror = True
            if "DT" in tok or "NC" in tok:
                mod_rate = 1.5
            elif "HT" in tok:
                mod_rate = 0.75

    if rate is not None:
        try:
            r_val = float(rate)
        except (TypeError, ValueError):
            return None, has_mirror, mod_clean
        if not math.isfinite(r_val) or r_val <= 0.0:
            return None, has_mirror, mod_clean
        return r_val, has_mirror, mod_clean

    return mod_rate, has_mirror, mod_clean


def _build_error_payload(
    error_code: str,
    message: str,
    *,
    ln_ratio: float = 0.0,
    out_of_scope_ln: bool = False,
    note_count: int = 0,
    duration_s: float = 0.0,
    rate: float = 1.0,
    mirror: bool = False,
    mod: str = "NM",
    title: str = "Unknown",
    artist: str = "Unknown",
    version: str = "Unknown",
    od: float = 0.0,
    bpm: float = 0.0,
    bpm_min: float = 0.0,
    bpm_max: float = 0.0,
    bpm_common: float = 0.0,
    latency_ms: float = 0.0,
    engine_version: str = "isor_7k_regular_v2",
    model_sha256: str = "",
    scale: str = DEFAULT_SCALE_7K,
    warnings: Optional[list] = None,
) -> Dict[str, Any]:
    return {
        "mode": "7k",
        "supported": False,
        "scale": str(scale or DEFAULT_SCALE_7K),
        "tier_7k": None,
        "sublevel_7k": None,
        "dp_7k": None,
        "dan": None,
        "skillsets_7k": {},
        "skillsets_dp_7k": {},
        "primary_type": None,
        "type_probabilities": {},
        "confidence": 0.0,
        "ood_distance": 0.0,
        "ensemble_std": 0.0,
        "strain_graph": None,
        "is_marathon": False,
        "marathon_songs": None,
        "ln_ratio": round(float(ln_ratio), 4),
        "out_of_scope_ln": bool(out_of_scope_ln),
        "note_count": int(note_count),
        "duration_s": round(float(duration_s), 2),
        "rate": float(rate),
        "mirror": bool(mirror),
        "mod": mod,
        "title": title,
        "artist": artist,
        "version": version,
        "od": round(float(od), 1),
        "bpm": round(float(bpm), 1),
        "bpm_min": int(round(float(bpm_min))),
        "bpm_max": int(round(float(bpm_max))),
        "bpm_common": int(round(float(bpm_common))),
        "breakdown": {},
        "latency_ms": round(float(latency_ms), 2),
        "engine": "isor_7k",
        "engine_version": engine_version,
        "model_sha256": model_sha256,
        "native_rust": has_native_core(),
        "warnings": list(warnings or [error_code]),
        "error": error_code,
        "message": message,
    }


# ── Public Entry Point (mirrors src/08_isor_engine/isor_engine.py) ────────────

def analyze_beatmap_isor_7k(
    osu_path: str,
    mod: str = "NM",
    rate: Optional[float] = None,
    parsed: Optional[Dict[str, Any]] = None,
    domain: Optional[Dict[str, Any]] = None,
    strict_domain: bool = False,
    *,
    mirror: bool = False,
    include_strain_graph: bool = True,
    scale: str = DEFAULT_SCALE_7K,
) -> Dict[str, Any]:
    """Analyze a 7K osu!mania Regular (<= 18% LN) beatmap with ISOR 7K Regular.

    Parameters
    ----------
    osu_path : str
        Path to the `.osu` file.
    mod : str
        Active mod label: "NM", "DT", "NC", "HT", "MR"/"Mirror", or combos like "DTMR" / "HT+MR".
    rate : float or None
        Exact clock rate (e.g. from osu!lazer). Overrides `mod` rate when provided.
    parsed : dict or None
        Optional pre-parsed chart dict from DanOverlay's parser (metadata/BPM fallback only).
    domain : dict or None
        Optional pre-validated domain dict from DanOverlay's validator.
    strict_domain : bool
        When True, enforce stricter minimum note count (>= 20) and duration (>= 5s).
    mirror : bool
        Optional explicit Mirror flag (in addition to `mod="MR"` / `"Mirror"`).
    include_strain_graph : bool
        Whether to include the <= 300-point `strain_graph` payload for UI rendering.

    Returns
    -------
    dict
        Structured payload containing DanOverlay 7K fields (`mode`, `tier_7k`, `sublevel_7k`, `dp_7k`),
        4 per-type difficulties (`skillsets_7k`), `primary_type`, `confidence`, `strain_graph`,
        and marathon per-song results when applicable. Never raises uncaught exceptions.
    """
    try:
        rate_eff, use_mirror, mod_clean = _parse_mod_and_rate(mod, rate, mirror)
        if rate_eff is None:
            return _build_error_payload("invalid_rate", f"Invalid playback rate: {rate}", mod=mod_clean)

        if not osu_path or not isinstance(osu_path, str) or not os.path.isfile(osu_path):
            return _build_error_payload("file_not_found", "Beatmap .osu file not found.", rate=rate_eff, mirror=use_mirror, mod=mod_clean)

        if parsed is not None and parsed.get("rejected"):
            return _build_error_payload("rejected_domain", "Chart rejected by upstream validator.", rate=rate_eff, mirror=use_mirror, mod=mod_clean)

        if domain is not None:
            if domain.get("is_4k") and not domain.get("is_7k"):
                return _build_error_payload("not_7k", "Beatmap is 4K, not 7K.", rate=rate_eff, mirror=use_mirror, mod=mod_clean)
            if strict_domain and not domain.get("valid", True):
                return _build_error_payload(
                    "rejected_domain",
                    str(domain.get("rejection_reason") or "Chart outside supported domain."),
                    rate=rate_eff,
                    mirror=use_mirror,
                    mod=mod_clean,
                )

        engine = get_engine()
        scale_key = str(scale or DEFAULT_SCALE_7K).strip().lower()
        res, info = engine.estimate_file(
            osu_path,
            rate=rate_eff,
            mirror=use_mirror,
            od=8.0,
            include_strain_graph=include_strain_graph,
            strict_domain=strict_domain,
            scale=scale_key,
        )

        # Metadata / BPM resolution (prefer .osu header info, fall back to optional `parsed` dict)
        _meta = (parsed.get("metadata") or {}) if isinstance(parsed, dict) else {}
        title = info.get("title") or (parsed.get("title") if isinstance(parsed, dict) else None) or _meta.get("title") or "Unknown"
        artist = info.get("artist") or (parsed.get("artist") if isinstance(parsed, dict) else None) or _meta.get("artist") or "Unknown"
        version = info.get("version") or (parsed.get("version") if isinstance(parsed, dict) else None) or _meta.get("version") or "Unknown"
        od_val = float(info.get("od", 0.0) or (parsed.get("od", 0.0) if isinstance(parsed, dict) else 0.0) or 0.0)

        bpm_com = float(info.get("bpm_common", 0.0) or 0.0)
        bpm_min = float(info.get("bpm_min", 0.0) or 0.0)
        bpm_max = float(info.get("bpm_max", 0.0) or 0.0)
        if bpm_com <= 0.0 and isinstance(parsed, dict):
            raw_b = float(parsed.get("bpm_common", 0.0) or parsed.get("bpm", 0.0) or 0.0)
            bpm_com = raw_b * rate_eff
            bpm_min = float(parsed.get("bpm_min", raw_b) or raw_b) * rate_eff
            bpm_max = float(parsed.get("bpm_max", raw_b) or raw_b) * rate_eff

        if not res.supported or res.error is not None:
            return _build_error_payload(
                res.error or "analysis_failed",
                res.message or "Failed to analyze 7K beatmap.",
                ln_ratio=res.ln_ratio,
                out_of_scope_ln=res.out_of_scope_ln,
                note_count=res.n_notes,
                duration_s=res.duration_s,
                rate=res.rate,
                mirror=res.mirror,
                mod=mod_clean,
                title=title,
                artist=artist,
                version=version,
                od=od_val,
                bpm=bpm_com,
                bpm_min=bpm_min,
                bpm_max=bpm_max,
                bpm_common=bpm_com,
                latency_ms=res.latency_ms,
                engine_version=res.engine_version,
                model_sha256=res.model_sha256,
                scale=res.scale,
                warnings=res.warnings,
            )

        return {
            "mode": "7k",
            "supported": True,
            "scale": res.scale,
            "tier_7k": res.tier_7k,
            "sublevel_7k": res.sublevel_7k,
            "dp_7k": res.dp_7k,
            "dan": res.dan,
            "tier_idx": res.tier_idx,
            "skillsets_7k": res.skillsets_7k,
            "skillsets_dp_7k": res.skillsets_dp_7k,
            "primary_type": res.primary_type,
            "type_probabilities": res.type_probabilities,
            "confidence": res.confidence,
            "ood_distance": res.ood_distance,
            "ensemble_std": res.ensemble_std,
            "strain_graph": res.strain_graph,
            "is_marathon": res.is_marathon,
            "marathon_songs": res.marathon_songs,
            "ln_ratio": res.ln_ratio,
            "out_of_scope_ln": False,
            "chart_class": res.chart_class,
            "note_count": res.n_notes,
            "duration_s": res.duration_s,
            "rate": res.rate,
            "mirror": res.mirror,
            "mod": mod_clean,
            "title": title,
            "artist": artist,
            "version": version,
            "od": round(od_val, 1),
            "bpm": round(bpm_com, 1),
            "bpm_min": int(round(bpm_min)),
            "bpm_max": int(round(bpm_max)),
            "bpm_common": int(round(bpm_com)),
            "breakdown": res.breakdown,
            "latency_ms": res.latency_ms,
            "engine": "isor_7k",
            "engine_version": res.engine_version,
            "model_sha256": res.model_sha256,
            "native_rust": has_native_core(),
            "warnings": res.warnings,
            "error": None,
            "message": None,
        }
    except Exception as exc:  # noqa: BLE001
        return _build_error_payload(
            "unexpected_error",
            f"Unexpected internal error in ISOR 7K: {exc}",
            mod=str(mod or "NM"),
        )


__all__ = [
    "DEFAULT_SCALE_7K",
    "ISOR7KEngine",
    "ISOR7KResult",
    "TIER_NAMES_7K",
    "TYPE_ORDER_7K",
    "analyze_beatmap_isor_7k",
    "format_dan_7k_display",
    "get_engine",
    "load_model",
    "load_scales_config",
    "warmup",
]
