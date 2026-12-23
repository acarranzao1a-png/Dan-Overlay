"""Render the emblems of Josh type shit v2 (ui-15), which fill a stream.

The other skins show them small (240 px); here one is as tall as three quarters
of a 1080p picture, so the numerals are drawn again at that size and the Greek
letters come from the large originals (web/images).

    python tools/skins/make_josh2_emblems.py

Output, in web/ui-15/emblems: 1.webp ... 20.webp (1st Dan ... Kappa, 640 px,
square, centred, with a margin).  make_mode_emblems.py --sheet joins them for
the calculation.
"""
import os

from PIL import Image

from make_dan_emblems import default_font, render

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "..", "..", "src", "01_overlay_ui", "web")
OUT = os.path.join(WEB, "ui-15", "emblems")
GREEK = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa"]
SIZE, FILL = 640, 0.92


def square(img):
    """Trimmed and centred, filling FILL of the picture.  A glow that the
    border of the original cuts is faded out before it gets there."""
    alpha = img.getchannel("A")
    w, h = alpha.size
    px = alpha.load()
    edge = max([px[x, y] for x in range(w) for y in (0, h - 1)] + [px[x, y] for y in range(h) for x in (0, w - 1)])
    low = min(150, max(40, edge + 4))
    img.putalpha(alpha.point(lambda v: max(0, min(255, round((v - low) * 255 / (255 - low))))))
    img = img.crop(img.getchannel("A").getbbox())
    s = SIZE * FILL / max(img.size)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    out = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    out.paste(img, ((SIZE - img.width) // 2, (SIZE - img.height) // 2))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    font = default_font()
    total = 0
    for i in range(20):
        src = render(i + 1, font, 800) if i < 10 else \
            Image.open(os.path.join(WEB, "images", f"{i + 1}-{GREEK[i - 10]}.png")).convert("RGBA")
        img = square(src)
        path = os.path.join(OUT, f"{i + 1}.webp")
        img.save(path, quality=86, method=6)
        total += os.path.getsize(path)
    print(f"20 emblems {total // 1024} KB")


if __name__ == "__main__":
    main()
