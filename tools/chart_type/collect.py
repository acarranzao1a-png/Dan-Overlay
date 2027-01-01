"""collect.py -- Measure every labelled chart and write measures.csv.

    python tools/chart_type/collect.py

Needed again only when chart_patterns.py changes or there are new labels (charts.py).
"""
from __future__ import annotations

import csv
import hashlib
import os
import re
from pathlib import Path

from charts import labelled

from chart_patterns import NAMES, pattern_features
from chart_type import LN_FROM
from parser import parsear_osu_v2

OUT = Path(__file__).with_name("measures.csv")
A_PACK = re.compile(r"pack|practice|infinity|dan |course|v\.a|earthquake|journey", re.I)

SINGLES_IN_SPEED = 0.55      # 7K: with fewer single notes than this, a "delay" chart is a chordstream
OWN_NOTE = re.compile(r" \((?:curso [^()]*|dan estimado|dan del pack)\)(?= \d+$|$)")      # what the 7K set adds to its file names


def song_of(parsed: dict, path: Path) -> str:
    """The song, without its rate or its mapper: the same song never teaches and examines at once."""
    meta = parsed["metadata"]
    title = meta["title"]
    if A_PACK.search(title):                                                  # a pack says the song in the difficulty
        between = re.search(r"~ *(.{5,}?) *~", meta["version"])
        title = between[1] if between else meta["version"]
    if " - " in title:
        title = title.split(" - ", 1)[1]
    title = re.sub(r"(x?\d[\d.]*x?\b|\(.*?\)|\[.*?\]|~.*?~)", " ", title.lower())
    return re.sub(r"[^a-z0-9\u3040-\u9fff]", "", title)[:20] or path.stem


def main() -> None:
    parent: dict[str, str] = {}

    def group(key: str) -> str:
        while parent.setdefault(key, key) != key:
            key = parent[key]
        return key

    rows = []
    for path, kind, source in labelled():
        parsed = parsear_osu_v2(("\\\\?\\" if os.name == "nt" else "") + str(path))      # some names are over Windows' limit
        heads = [(e["time_ms"], e["col"]) for e in parsed["note_events"] if e["event_type"] != "ln_end"]
        if parsed["ln_ratio"] > LN_FROM or not heads:
            continue
        keys, (times, columns) = parsed["keycount_native"], zip(*heads)
        measures = pattern_features(times, columns, keys)
        if measures is None or keys not in (4, 7):
            continue
        # the packs of 7K speed are "delay" ones, and most of them are full of chords: counted
        # as speed, they taught that any fast chordstream is speed
        if keys == 7 and source == "packs" and kind == "speed" and measures[NAMES.index("single")] < SINGLES_IN_SPEED:
            kind = "stream"
        # the same song by its name, or by its notes (another rate of it)
        middle = len(columns) // 2
        for part in (columns[:90], columns[middle:middle + 90]):
            parent[group(song_of(parsed, path))] = group(hashlib.md5(bytes(part)).hexdigest())
        rows.append((path.stem, keys, kind, source, song_of(parsed, path), measures))

    songs: dict[str, int] = {}
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh)
        out.writerow(("name", "keys", "type", "source", "song", *NAMES))
        for name, keys, kind, source, song, measures in rows:
            number = songs.setdefault(group(song), len(songs))
            out.writerow((OWN_NOTE.sub("", name), keys, kind, source, number, *(f"{v:.4g}" for v in measures)))
    print(f"{len(rows)} charts of {len(songs)} songs -> {OUT}")


if __name__ == "__main__":
    main()
