"""Render the emblems of the Celestial tiers and the Signicial stages.

The icons of web/images/celestial/background are white, 135 px and used behind the name in
Modern and Classic.  Skins 13, 14 and 15 show the emblem large and in colour, so
the same seven shapes are drawn here as geometry, in the colours of their tier
(CELESTIAL_PALETTES in web/overlay.js) and with the outlines of the dan numerals
(make_dan_emblems.py).  The Signicial stages I-X take the numeral of their icon
(tools/skins/signicial) without the title under it, in its colours; from XI up the icon is
used as it is (web/images/signicial/background).

    python tools/skins/make_mode_emblems.py [--check | 1/4]

Output, in web/images: celestial/beginner.webp ... singularity.webp and
signicial/sig-1.webp ... sig-18.webp, 640 px, square, centred, with a margin.  --check
prints how much of each shape is the same as in the original icon.  1/4 does a
quarter of them.

    python tools/skins/make_mode_emblems.py --sheet

Then web/images/ghosts.webp, the emblems that pass by while a dan is worked out:
the twenty of images/reform/large, the seven tiers, the stages I-X and the sixteen of
the LN courses (make_ln_emblems.py), 240 px each, in 8 columns and 7 rows
(calc.js, SETS).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from make_dan_emblems import CANVAS, default_font, dress, glyph_mask
from make_josh2_emblems import square

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "..", "..", "src", "01_overlay_ui", "web")
OUT = os.path.join(WEB, "images")
LARGE = [f"d{i}" for i in range(1, 11)] + ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa"]


def file_of(name):
    """Where the emblem of a tier, a stage or an LN course is."""
    folder = {"sig": "signicial", "ln": "ln"}.get(name.split("-")[0], "celestial")
    return os.path.join(OUT, folder, name + ".webp")


# [saturated, light], as in overlay.js
CELESTIAL = {
    "beginner": ((138, 130, 255), (200, 197, 255)), "intermediate": ((76, 175, 80), (178, 223, 180)),
    "expert": ((255, 193, 7), (255, 235, 150)), "mastery": ((255, 112, 67), (255, 200, 175)),
    "ascension": ((229, 57, 53), (255, 160, 158)), "transcendence": ((171, 71, 188), (230, 180, 238)),
    "singularity": ((176, 184, 204), (255, 255, 255)),
}
NUMERALS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]


class Pen:
    """Draws in the units of the original icon, `k` pixels each."""

    def __init__(self, w, h, k, dx=0.0, dy=0.0):
        self.k, self.dx, self.dy = k, dx, dy
        self.img = Image.new("L", (round(w), round(h)), 0)
        self.d = ImageDraw.Draw(self.img)

    def _p(self, pts):
        return [((x + self.dx) * self.k, (y + self.dy) * self.k) for x, y in pts]

    def frame(self, outer, inner):
        self.d.polygon(self._p(outer), fill=255)
        self.d.polygon(self._p(inner), fill=0)

    def line(self, pts, width):
        """A stroke with flat ends, as a ribbon."""
        pts = np.asarray(pts, float)
        t = np.gradient(pts, axis=0)
        n = np.stack([-t[:, 1], t[:, 0]], 1) / np.hypot(t[:, 0], t[:, 1])[:, None] * width / 2
        self.d.polygon(self._p(np.concatenate([pts + n, (pts - n)[::-1]])), fill=255)

    def ring(self, cx, cy, r, width=8.0):
        for d, v in ((r + width / 2, 255), (r - width / 2, 0)):
            self.d.ellipse(self._p([(cx - d, cy - d), (cx + d, cy + d)]), fill=v)

    def arc(self, cx, cy, r, a0, a1, width=8.0):
        a = np.radians(np.linspace(a0, a1, 400))
        self.line(np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1), width)


def curve(*p):
    """Bezier pieces joined: p0, (c1, c2, p3), (c1, c2, p3)..."""
    out, a = [], np.asarray(p[0], float)
    for c1, c2, b in p[1:]:
        c1, c2, b = (np.asarray(v, float) for v in (c1, c2, b))
        t = np.linspace(0, 1, 160)[:, None]
        out.append((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t * t * c2 + t ** 3 * b)
        a = b
    pts = np.concatenate([out[0]] + [o[1:] for o in out[1:]])
    return pts


def diamond(cx, cy, r):
    return [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]


TRI = [(68, 0), (136, 124), (0, 124)], [(68, 16), (122.4, 114.4), (13.6, 114.4)]


def shape(name, pen):
    c, r = 67.5, 63.5
    if name == "beginner":
        pen.frame(*TRI)
    elif name == "intermediate":
        pen.frame(*TRI)
        pen.arc(68, 2.2, 77.3, 136.5, 43.5, 9)
    elif name == "expert":
        pen.frame(diamond(c, c, 67.5), diamond(c, c, 56))
    elif name == "mastery":
        pen.frame(diamond(c, c, 67.5), diamond(c, c, 56))
        pen.frame(diamond(c, c, 26.5), diamond(c, c, 14.8))
    elif name == "ascension":
        pen.ring(c, c, r)                                # the four arcs stay inside the ring
        inner = Pen(*pen.img.size, pen.k, pen.dx, pen.dy)
        for x, y, a in ((0, 0, 0), (135, 0, 90), (135, 135, 180), (0, 135, 270)):
            inner.arc(x, y, 68.5, a, a + 90, 9)
        disc = Pen(*pen.img.size, pen.k, pen.dx, pen.dy)
        disc.d.ellipse(pen._p([(1, 1), (134, 134)]), fill=255)
        pen.img.paste(ImageChops.lighter(pen.img, ImageChops.multiply(inner.img, disc.img)))
    elif name == "singularity":
        pen.arc(79.3, c, r, 144, 335)
        pen.arc(79.3, c, r, -7.5, 126.5)
        t = np.linspace(0, 1, 300)[:, None]
        a, b, e = np.array([1, 110.0]), np.array([84.0, 97.5]), np.array([157.5, 21.0])
        pen.line((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * e, 8.6)
    elif name == "transcendence":
        pen.ring(c, c, r)
        pen.line(curve((4.6, 66), ((5, 86), (19, 99.6), (37.4, 99.6)), ((55, 99.6), (62.5, 87), (71.5, 74.5)),
                       ((81.5, 60.5), (92, 53), (107, 53)), ((122, 53), (130.4, 63), (130.4, 82))), 8)


SIZES = {"beginner": (136, 124), "intermediate": (136, 125), "singularity": (161, 135)}


def celestial(name):
    w, h = SIZES.get(name, (135, 135))
    k = 0.6 * CANVAS / max(w, h)
    pen = Pen(CANVAS, CANVAS, k, (CANVAS / k - w) / 2, (CANVAS / k - h) / 2)
    shape(name, pen)
    mask = np.asarray(pen.img, np.float32) / 255
    # thin lines: thinner outlines than a numeral's
    return dress(mask, 0.42 * CANVAS, *CELESTIAL[name], 800)


def stage(i, font):
    """Stage I-X: the numeral, with the colours of its icon from top to bottom."""
    icon = np.asarray(Image.open(os.path.join(HERE, "signicial", f"Stage{i + 1}icon.png")).convert("RGBA"), np.float32)
    top = icon[: int(icon.shape[0] * (0.52 if i < 9 else 0.60))]
    ink = (top[..., 3] > 235) & (top[..., :3].max(-1) > 78)
    rows = [y for y in range(top.shape[0]) if ink[y].sum() > 5]
    ramp = np.stack([np.percentile(top[y][ink[y]][:, :3], 62, axis=0) for y in rows])
    ramp = np.stack([np.convolve(np.pad(ramp[:, c], 4, "edge"), np.ones(9) / 9, "valid") for c in range(3)], 1)
    mask, cap = glyph_mask(NUMERALS[i], font)
    # letters that touch leave a hairline between them
    img = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    mask = np.asarray(img, np.float32) / 255
    ys = np.nonzero(mask.max(1) > 0.5)[0]
    u = np.clip((np.arange(CANVAS) - ys[0]) / (ys[-1] - ys[0]), 0, 1) * (len(ramp) - 1)
    col = np.stack([np.interp(u, np.arange(len(ramp)), ramp[:, c]) for c in range(3)], 1)
    col = 255 * (col / 255) ** 0.86
    fill = np.repeat(col[:, None, :], CANVAS, 1).astype(np.float32)
    mean = tuple(ramp.mean(0))
    return dress(mask, min(cap, 0.42 * CANVAS), mean, mean, 800, fill)


def check():
    for name in CELESTIAL:
        icon = Image.open(os.path.join(OUT, "celestial", "background", name + ".png")).convert("RGBA").getchannel("A")
        pen = Pen(icon.width * 8, icon.height * 8, 8)
        shape(name, pen)
        a, b = np.asarray(icon) > 127, np.asarray(pen.img.resize(icon.size, Image.BOX)) > 127
        print(f"{name:14} {(a & b).sum() / (a | b).sum():.3f}")


def sheet():
    cell, cols, rows = 240, 8, 7
    files = [os.path.join(OUT, "reform", "large", n + ".webp") for n in LARGE] + \
        [file_of(n) for n in list(CELESTIAL) + [f"sig-{i}" for i in range(1, 11)] + [f"ln-{i}" for i in range(1, 17)]]
    out = Image.new("RGBA", (cell * cols, cell * rows), (0, 0, 0, 0))
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGBA")                  # the names of the LN courses are wider than tall
        k = cell / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        out.paste(im, (i % cols * cell + (cell - im.width) // 2, i // cols * cell + (cell - im.height) // 2))
    path = os.path.join(OUT, "ghosts.webp")
    out.save(path, quality=80, method=6)
    print(f"sheet of {len(files)}, {os.path.getsize(path) // 1024} KB")


def main():
    if "--sheet" in sys.argv:
        sheet()
        return
    if "--check" in sys.argv:
        check()
        return
    font, total = default_font(), 0
    todo = [(n, celestial, (n,)) for n in CELESTIAL] + [(f"sig-{i + 1}", stage, (i, font)) for i in range(10)] + \
        [(f"sig-{i + 11}", lambda n: Image.open(os.path.join(OUT, "signicial", "background", f"sig-{n}.png")).convert("RGBA"), (i + 11,)) for i in range(8)]
    part, of = (int(v) for v in sys.argv[1].split("/")) if len(sys.argv) > 1 else (1, 1)      # "2/4": to run four at once
    todo = todo[part - 1::of]
    for name, make, args in todo:
        path = file_of(name)
        square(make(*args)).save(path, quality=86, method=6)
        total += os.path.getsize(path)
    print(f"{len(todo)} emblems, {total // 1024} KB")


if __name__ == "__main__":
    main()
