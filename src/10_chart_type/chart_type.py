"""chart_type.py -- What kind of chart it is: jack, speed, stamina or tech (stream in 7K).

    from chart_type import classify
    classify(parsed)      # parsed: a chart from parser.parsear_osu_v2 or etterna.sm_parser

        {"label": "SPEED/TECH", "types": ["speed", "tech"], "notes": "rice",
         "chances": {"jack": 0.01, "speed": 0.52, "stamina": 0.02, "tech": 0.45}}

Only for the screen: no dan reads it.  It is a linear model over the numbers of
chart_patterns.py (config/chart_type_model.json, made by tools/chart_type/train.py), so it is
the same for every rate and takes a couple of milliseconds.  See README.md.
"""
from __future__ import annotations

import json
import threading

import numpy as np

from chart_patterns import NAMES, pattern_features
from resource_path import resource_path

LN_FROM = 0.18           # with more long notes than this the four types say little: it is their chart
FULL_LN_FROM = 0.45      # ... and from here on they are nearly all of it
SECOND_FROM = 0.45       # a second type this near to the first, and it is a mix of both
LIMIT = 3.0              # no measure weighs more than this many deviations

_lock = threading.Lock()
_models: dict | None = None


def warmup() -> None:
    """Read the model before the first chart."""
    _load()


def _load() -> dict:
    global _models
    with _lock:
        if _models is None:
            with open(resource_path("config", "chart_type_model.json"), encoding="utf-8") as fh:
                data = json.load(fh)
            if tuple(data["measures"]) != NAMES:
                raise ValueError("chart_type_model.json was made for other measures: run tools/chart_type/train.py")
            _models = {
                int(keys): {"types": m["types"], **{k: np.array(m[k]) for k in ("mean", "scale", "weights", "bias")}}
                for keys, m in data["models"].items()
            }
    return _models


def chances(features, model) -> np.ndarray:
    """How likely each type of the model is, from the numbers of a chart."""
    z = np.clip((features - model["mean"]) / model["scale"], -LIMIT, LIMIT)
    score = model["weights"] @ z + model["bias"]
    score = np.exp(score - score.max())
    return score / score.sum()


def classify(parsed: dict) -> dict:
    """The kind of a parsed chart.  Empty when there is nothing to say: other key modes, or a few notes."""
    keys = int(parsed.get("keycount_native") or 0)
    model = _load().get(keys)
    heads = [(e["time_ms"], e["col"], e["event_type"] == "ln_start")
             for e in parsed.get("note_events", ()) if e["event_type"] != "ln_end"]
    if model is None or not heads:
        return {}

    times, columns, long_notes = zip(*heads)
    ln_share = sum(long_notes) / len(long_notes)
    if ln_share > LN_FROM:
        full = ln_share >= FULL_LN_FROM
        return {"label": "LN" if full else "LN HYBRID", "types": [], "notes": "ln" if full else "ln_hybrid", "chances": {}}

    features = pattern_features(times, columns, keys)
    if features is None:
        return {}
    p = chances(features, model)
    first, second = np.argsort(p)[::-1][:2]
    types = [model["types"][first]]
    if p[second] >= SECOND_FROM * p[first]:
        types.append(model["types"][second])
    return {
        "label": "/".join(types).upper(),
        "types": types,
        "notes": "rice",
        "chances": {name: round(float(v), 3) for name, v in zip(model["types"], p)},
    }
