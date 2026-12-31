"""draw.py -- Draw the hardest seconds of a chart as the editor shows it, with its type.

    python tools/chart_type/draw.py chart.osu [more.osu ...] [--out charts.png] [--seconds 3]
"""
from __future__ import annotations

import argparse

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import charts  # noqa: F401  (finds the program's modules)

from chart_type import classify
from parser import parsear_osu_v2

WHITE, PINK, YELLOW = "#f1f1f4", "#ec9ac4", "#f0d020"
COLOURS = {4: (WHITE, PINK, PINK, WHITE), 7: (WHITE, PINK, WHITE, YELLOW, WHITE, PINK, WHITE)}
BACK, LANE, LINE, HOLD, INK, SOFT = "#0c1120", "#05070d", "#1d2436", "#6d7488", "#ffffff", "#9aa3b8"
TALL, NOTE, TOP = 560, 5, 44


def font(size: int, bold: bool = False):
    for name in (("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def draw_chart(path, seconds: float = 3.0, title: str = "") -> Image.Image:
    parsed = parsear_osu_v2(str(path))
    keys = parsed["keycount_native"]
    notes = [(e["time_ms"], e["col"], e.get("ln_end_ms", 0)) for e in parsed["note_events"] if e["event_type"] != "ln_end"]
    times, span = np.array([n[0] for n in notes]), seconds * 1000
    start = times[int((np.searchsorted(times, times + span) - np.arange(len(times))).argmax())]
    lane = 18 if keys <= 5 else 14
    colours = COLOURS.get(keys) or [WHITE if c % 2 == 0 else PINK for c in range(keys)]

    im = Image.new("RGB", (lane * keys + 20, TOP + TALL + 10), BACK)
    g = ImageDraw.Draw(im)
    left, floor = 10, TOP + TALL
    y = lambda ms: floor - (ms - start) / span * TALL
    g.rectangle((left, TOP, left + lane * keys, floor), fill=LANE)
    for c in range(keys + 1):
        g.line((left + c * lane, TOP, left + c * lane, floor), fill=LINE)
    for ms, c, end in notes:
        if ms < start + span and max(ms, end) >= start:
            x = left + c * lane
            if end:
                g.rectangle((x + 4, max(TOP, y(end)), x + lane - 4, min(floor, y(ms))), fill=HOLD)
            if start <= ms and y(ms) - NOTE >= TOP:
                g.rectangle((x + 1, y(ms) - NOTE, x + lane - 1, y(ms)), fill=colours[c])
    g.text((left, 6), classify(parsed).get("label", "-"), fill=INK, font=font(14, bold=True))
    g.text((left, 24), title or parsed["metadata"]["title"][:14], fill=SOFT, font=font(11))
    return im


def side_by_side(pictures) -> Image.Image:
    out = Image.new("RGB", (sum(p.width for p in pictures), pictures[0].height), BACK)
    x = 0
    for p in pictures:
        out.paste(p, (x, 0))
        x += p.width
    return out


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("charts", nargs="+")
    ask.add_argument("--out", default="charts.png")
    ask.add_argument("--seconds", type=float, default=3.0)
    said = ask.parse_args()
    side_by_side([draw_chart(p, said.seconds) for p in said.charts]).save(said.out)
    print(said.out)


if __name__ == "__main__":
    main()
