"""charts.py -- The charts whose type somebody wrote down, for collect.py and draw.py.

The files are not in the repository (archive/, data/ and tests/ are local).  Where they come from:
  4K  Leo_Black's VSRG-DanEstimation-Benchmark (its samples.7z has to be unpacked in archive/bench_types) and the
      practice packs of the Reform community, by folder or by the [Type] in the name
  7K  Jinjin's dan course (Jack, Tech, Speed and Stream practice) and the packs of one type (jack, delay, chordstream)
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in ("src", "src/02_runtime_bridge", "src/10_chart_type"):
    sys.path.insert(0, str(ROOT / folder))

BENCH = ROOT / "archive/bench_types"
PACKS = ROOT / "tests/dan practice pack test"
COURSE_7K = ROOT / "data/original 7K"
SET_7K = ROOT / "data/7K Dataset"
TYPES_4K = ("jack", "speed", "stamina", "tech")


def labelled():
    """(path, type, source) of every chart with a type."""
    for path in sorted(BENCH.rglob("*.osu")):
        kind = path.relative_to(BENCH).parts[0]
        if kind in TYPES_4K:
            yield path, kind, "benchmark"
    for path in sorted(PACKS.rglob("*.osu")):
        kind = path.relative_to(PACKS).parts[1].lower()                       # gamma/jack/2188289/...
        if kind not in TYPES_4K:
            said = set(re.findall(r"[\[(](jack|speed|stamina|tech)[\])]", path.name.lower()))
            kind = said.pop() if len(said) == 1 else ""
        if kind:
            yield path, kind, "packs"
    for path in sorted(COURSE_7K.rglob("*.osu")):
        said = re.search(r"Dan (Jack|Tech|Speed|Stream) Practice", str(path))
        if said and "Delete Upon" not in path.name:
            yield path, said[1].lower(), "course"
    listed = SET_7K / "data_completo.csv"
    if listed.exists():
        with listed.open(encoding="utf-8-sig", newline="") as fh:
            kinds = {r["name"].strip(): r["pattern"] for r in csv.DictReader(fh) if r["origen_tipo"] == "pack por tipo"}
        for path in sorted((SET_7K / "por dan").rglob("*.osu")):
            if path.stem in kinds:
                yield path, kinds[path.stem], "packs"
