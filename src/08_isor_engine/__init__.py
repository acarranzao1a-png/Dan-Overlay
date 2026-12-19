"""
ISOR Rewrite -- Psychophysical-Generative Dan Estimation Engine for DanOverlay 4.0.

Original first-principles 4K osu!mania Rice/Hybrid estimator combining:
  - Stochastic human motor-control physics (jack refractory ceiling, HKB phase
    dynamics, Zatsiorsky finger enslaving, 3-compartment neuromuscular fatigue,
    ScoreV1 OD hit-window projection).
  - D4-equivariant per-column anatomical Graph-TCN (pure NumPy).
  - Event-driven phase-invariant multi-specialist calibrators (pure NumPy).

Runtime files:
  - isor_engine.py                  (public facade consumed by src/pipeline.py)
  - isor_core/                      (pure-NumPy modules + optional Rust native core)
  - config/isor_rewrite_model.json  (frozen model parameters)
"""
from .isor_engine import (
    DAN_DISPLAY,
    DAN_ORDER,
    DP_SCALE_OFFSET,
    SUBLEVEL_QUINTILES,
    analyze_beatmap_isor,
    get_engine,
    load_model,
    warmup,
)

__all__ = [
    "DAN_DISPLAY",
    "DAN_ORDER",
    "DP_SCALE_OFFSET",
    "SUBLEVEL_QUINTILES",
    "analyze_beatmap_isor",
    "get_engine",
    "load_model",
    "warmup",
]
