"""
isor_core -- Pure-NumPy + optional native Rust core for ISOR Rewrite (DanOverlay 4.0).

Modules:
  - chart_parser.py     : Fast 4K .osu chart parser + exact D4 8-symmetry canonicalization.
  - native_bridge.py    : Zero-dependency Rust cdylib loader (falls back seamlessly to pure NumPy).
  - motor_physics.py    : First-principles stochastic human motor-control simulator.
  - residual_encoder.py : D4-equivariant per-column anatomical Graph-TCN (pure NumPy).
  - power_duration.py   : Continuous-time psychophysical quantile curves & monotone calibrators.
  - engine.py           : Unified ISOR Rewrite inference engine.
"""
from .engine import ISORv4Engine, ISORv4Result, MonotoneDanSpline, build_strain_graph
from .native_bridge import has_native_core

__all__ = [
    "ISORv4Engine",
    "ISORv4Result",
    "MonotoneDanSpline",
    "build_strain_graph",
    "has_native_core",
]
