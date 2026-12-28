# map_format.py — Is the selected map one that has a dan?
#
# The engine reads osu!mania and Etterna maps of 4 and 7 keys.  Any other one is
# told apart before anything is computed: a 6K map got the dan of a 4K one, and
# what the engine rejected was shown as "1st Dan, DP 0".
#
# For osu! the file itself is read, not the game's numbers: EZ and HR change the
# CS that tosu gives, and a converted map says "mania" while its file is not.

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

KEYS = (4, 7)
_MODES = {0: "osu!", 1: "osu!taiko", 2: "osu!catch"}
_HEAD = 64 * 1024                   # the header comes before the notes


def _osu_header(path: str) -> dict:
    out = {}
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh.read(_HEAD).splitlines():
            line = line.strip()
            if line in ("[Events]", "[TimingPoints]", "[HitObjects]"):
                break
            name, sep, value = line.partition(":")
            if sep and name.strip() in ("Mode", "CircleSize"):
                out[name.strip()] = value.strip()
    return out


def of_osu(path: str) -> str:
    """"" when the map has a dan (or cannot be told), else what it is: "6K", "osu!taiko"."""
    try:
        head = _osu_header(path)
        mode = int(float(head.get("Mode", 0) or 0)) if head else 3
        if mode in _MODES:
            return _MODES[mode]
        keys = int(round(float(head["CircleSize"]))) if head.get("CircleSize") else 4
    except (OSError, ValueError) as exc:
        logger.debug("map_format: %s not read: %s", path, exc)
        return ""
    return "" if keys in KEYS else "%dK" % keys


def of_steps(chart_type: str) -> str:
    """The same for Etterna's kind of chart ("dance-solo").  One not known is left to the engine."""
    try:
        from etterna.sm_parser import _STEPSTYPE_KEYS
    except ImportError:
        from sm_parser import _STEPSTYPE_KEYS
    keys = _STEPSTYPE_KEYS.get(chart_type)
    return "" if keys is None or keys in KEYS else "%dK" % keys
