"""
native_bridge.py -- Optional native core bridge for ISOR 7K Regular.

ISOR 7K Regular runs cleanly in pure NumPy (< 250 ms single-thread latency,
well below the 300 ms target) with zero compiled native dependencies required.
This module provides the same `has_native_core()` contract as 4K ISOR.
"""
from __future__ import annotations


def has_native_core() -> bool:
    """Return True if an optional compiled Rust 7K core is loaded (currently pure NumPy)."""
    return False
