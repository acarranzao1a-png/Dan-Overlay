"""Put the Greek dan letters (Alpha to Iota, and the red Zeta) in every skin.

The letters were drawn again from the originals of the packs they come from
(DDMythical, [GB]Thaumiel, CloverWisp and the Zeta Map Pack), large and trimmed, in
tools/skins/greek.  Each skin keeps its own size of them:

    python tools/skins/make_greek_emblems.py

Output, in web/images/reform: 240 px (Pulse, Course, Kaleido and the results), large (640 px, Josh
type shit v2) and background (1000 px, skins 1 to 11).  Kappa keeps its own files.
Then make_mode_emblems.py --sheet, which joins them for the calculation.
"""
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "src", "01_overlay_ui", "web", "images", "reform")
# name: in the background one, the height of the letter and the row of its centre (of 1000)
LETTERS = {
    "alpha": (492, 499), "beta": (860, 505), "gamma": (765, 517), "delta": (728, 502),
    "epsilon": (571, 460), "zeta": (842, 536), "zeta-red": (842, 536), "eta": (630, 525),
    "theta": (681, 493), "iota": (560, 520),
}


def body(img, least=150):
    """The box of the letter without its soft shadow."""
    ys, xs = np.nonzero(np.asarray(img)[..., 3] > least)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def place(img, size, height, cy):
    """The letter `height` tall, its body centred in the row cy of a square."""
    x0, y0, x1, y1 = body(img)
    k = height / (y1 - y0)
    small = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    x, y = round(size / 2 - (x0 + x1) / 2 * k), round(cy - (y0 + y1) / 2 * k)
    out.alpha_composite(small, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))
    return out


def fill(img, size, share):
    """As large as fits: the letter takes `share` of the square, and its shadow is not cut."""
    x0, y0, x1, y1 = body(img)
    reach = 2 * max((x0 + x1) / 2, img.width - (x0 + x1) / 2, (y0 + y1) / 2, img.height - (y0 + y1) / 2)
    k = min(size * share / max(x1 - x0, y1 - y0), size / reach)
    return place(img, size, (y1 - y0) * k, size / 2)


def main():
    total = 0
    for name, (height, cy) in LETTERS.items():
        img = Image.open(os.path.join(HERE, "greek", name + ".webp")).convert("RGBA")
        for path, out, how in (
            (os.path.join(OUT, "background", name + ".webp"), place(img, 1000, height, cy), {"quality": 90, "method": 6}),
            (os.path.join(OUT, name + ".png"), fill(img, 240, 0.985), {"optimize": True}),
            (os.path.join(OUT, "large", name + ".webp"), fill(img, 640, 0.92), {"quality": 90, "method": 6}),
        ):
            out.save(path, **how)
            total += os.path.getsize(path)
    print(f"{len(LETTERS)} letters, {total // 1024} KB")


if __name__ == "__main__":
    main()
