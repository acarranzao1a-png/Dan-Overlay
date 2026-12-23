"""Render the 1st..10th dan emblems for the Pulse skin (ui-13).

A replica of DDMythical's Dan ~ REFORM ~ numerals (the bronze "1"..."7" on the
course backgrounds), rebuilt as layers instead of cut out of the artwork:

    soft black shadow
    near-black outline        (outermost stroke)
    dark outline              (the dan's colour, very dark)
    mid band                  (the dan's colour, dark)
    satin fill                (the dan's gradient, bright band across the glyph)

The originals are all bronze; here each dan gets the overlay's own colours
(DAN_PALETTES in web/overlay.js): blues for 1-5, violets for 6-7, golds for
8-10.  The serif numerals are drawn with a classic Times-style face, the face
of the originals.

    python tools/skins/make_dan_emblems.py [--font PATH] [--out DIR] [--size 240]

Output: <out>/d1.png ... d10.png, transparent, square, trimmed and centred like
the Greek emblems next to them.  Needs Pillow, numpy and scipy (all in the
project's environment).
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import distance_transform_edt, gaussian_filter

# DAN_PALETTES of web/overlay.js: [saturated, light]
PALETTES = {
    1: ((118, 199, 255), (231, 244, 255)),
    2: ((113, 180, 255), (196, 236, 255)),
    3: ((115, 166, 255), (180, 224, 255)),
    4: ((120, 155, 255), (168, 205, 255)),
    5: ((139, 152, 255), (211, 224, 255)),
    6: ((166, 146, 255), (238, 221, 255)),
    7: ((196, 143, 255), (255, 226, 239)),
    8: ((235, 160, 114), (255, 224, 163)),
    9: ((255, 175, 99), (255, 235, 170)),
    10: ((255, 199, 108), (255, 248, 200)),
}

CANVAS = 2048          # working resolution (downsampled at the end)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def default_font():
    cands = [
        r"C:\Windows\Fonts\times.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/liberation-serif/LiberationSerif-Regular.ttf",
    ]
    for c in cands:
        if os.path.isfile(c):
            return c
    sys.exit("No Times-style font found: pass --font")


def _draw(text, font_path, size):
    """Numeral(s) drawn on a large scratch canvas; returns (mask, bbox)."""
    font = ImageFont.truetype(font_path, size)
    img = Image.new("L", (CANVAS * 2, CANVAS * 2), 0)
    d = ImageDraw.Draw(img)
    track = -0.035 * size                    # tight pair for "10"
    x = size * 0.3
    for ch in text:
        l, _, r, _ = d.textbbox((0, 0), ch, font=font)
        d.text((x - l, size * 0.3), ch, font=font, fill=255)
        x += (r - l) + track
    return img, img.getbbox()


def glyph_mask(text, font_path):
    """Antialiased mask of the numeral centred on the canvas, its height
    0.56 of the canvas (narrower for "10").  Returns (mask, glyph height)."""
    ref = 400
    _, (l, t, r, b) = _draw(text, font_path, ref)
    scale = min(0.56 * CANVAS / (b - t), 0.66 * CANVAS / (r - l))
    img, (l, t, r, b) = _draw(text, font_path, int(ref * scale))
    glyph = img.crop((l, t, r, b))
    out = Image.new("L", (CANVAS, CANVAS), 0)
    out.paste(glyph, ((CANVAS - glyph.width) // 2, (CANVAS - glyph.height) // 2))
    return np.asarray(out, dtype=np.float32) / 255.0, float(glyph.height)


def render(n, font_path, size):
    mask, cap = glyph_mask(str(n), font_path)
    return dress(mask, cap, *PALETTES[n], size)


def dress(mask, cap, c0, c1, size, fill=None):
    """The layers of the numerals round any shape.  mask: 0..1, square;  cap:
    how large its letters are, for the outlines;  c0, c1: saturated and light;
    fill: a picture of the mask's size instead of the satin of c0 and c1."""
    inside = mask >= 0.5
    # signed distance to the glyph edge, in px (negative inside)
    sd = distance_transform_edt(~inside) - distance_transform_edt(inside)
    sd = sd + (0.5 - mask)            # sub-pixel edge from the antialiased mask

    light = mix(c1, (255, 255, 255), 0.30)
    dark = mix(c0, (0, 0, 0), 0.38)
    band = mix(c0, (0, 0, 0), 0.58)
    deep = mix(c0, (0, 0, 0), 0.80)
    ink = mix(c0, (0, 0, 0), 0.93)

    r1, r2, r3 = 0.030 * cap, 0.058 * cap, 0.088 * cap   # outline radii (as in the originals)

    def cover(r):
        return np.clip(r + 0.5 - sd, 0.0, 1.0)

    H, W = mask.shape
    rgb = np.zeros((H, W, 3), np.float32)
    alpha = np.zeros((H, W), np.float32)

    def over(col, a):
        nonlocal rgb, alpha
        a = a[..., None]
        rgb = rgb * (1 - a) + np.asarray(col, np.float32) * a
        alpha[:] = alpha + a[..., 0] * (1 - alpha)

    # soft shadow around everything
    shadow = gaussian_filter(cover(r3 + 0.02 * cap), sigma=0.045 * cap) * 0.9
    over((0, 0, 0), shadow)
    over(ink, cover(r3))
    over(deep, cover(r2))
    over(band, cover(r1))

    # satin fill: a bright band across the glyph, darker towards both sides
    ys, xs = np.nonzero(inside)
    x0, x1 = xs.min(), xs.max()
    y0, y1 = ys.min(), ys.max()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = ((xx - x0) / max(1, x1 - x0)) * 0.85 + ((yy - y0) / max(1, y1 - y0)) * -0.25 + 0.12
    sheen = np.exp(-((u - 0.62) / 0.30) ** 2)
    # a little light from the top as in the originals
    top = np.clip(1 - (yy - y0) / max(1, y1 - y0), 0, 1) ** 2 * 0.25
    t = np.clip(0.04 + 0.96 * sheen + top, 0, 1)[..., None]
    if fill is None:
        fill = np.asarray(dark, np.float32) * (1 - t) + np.asarray(light, np.float32) * t
    a = cover(0.0)[..., None]
    rgb = rgb * (1 - a) + fill * a
    alpha = alpha + a[..., 0] * (1 - alpha)

    # un-premultiply-free compose: rgb already "over" black-backed layers
    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.clip(alpha * 255, 0, 255)]).astype(np.uint8), "RGBA")
    bbox = img.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox()
    img = img.crop(bbox)
    s = max(img.size)
    sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sq.paste(img, ((s - img.width) // 2, (s - img.height) // 2))
    return sq.resize((size, size), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--font", default=None)
    ap.add_argument("--out", default=os.path.join(here, "..", "..", "src", "01_overlay_ui", "web", "ui-13", "emblems"))
    ap.add_argument("--size", type=int, default=240)
    a = ap.parse_args()
    font = a.font or default_font()
    os.makedirs(a.out, exist_ok=True)
    for n in range(1, 11):
        p = os.path.join(a.out, f"d{n}.png")
        render(n, font, a.size).save(p, optimize=True)
        print(p, os.path.getsize(p))


if __name__ == "__main__":
    main()
