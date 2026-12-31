"""The LN names of two and three characters, standing, for the tall card of Kaleido (ui-16).

    python tools/skins/make_kaleido_emblems.py

From web/images/ln/ln-11, ln-12 and ln-16.webp (make_ln_emblems.py), one character under the other.
"""
from pathlib import Path

import numpy as np
from PIL import Image

WEB = Path(__file__).resolve().parents[2] / "src/01_overlay_ui/web"
PARTS = {11: 3, 12: 3, 16: 2}
SIDE, GAP = 640, 0.02                                   # the picture is a square; between the characters, of its height


def standing(n: int) -> Image.Image:
    im = Image.open(WEB / f"images/ln/ln-{n}.webp").convert("RGBA")
    k, w = PARTS[n], im.width / PARTS[n]
    chars = [im.crop((round(i * w), 0, round((i + 1) * w), im.height)) for i in range(k)]
    # each one without what is empty over and under it, all with the same width
    rows = []
    for c in chars:
        ys = np.where(np.asarray(c)[:, :, 3].max(axis=1) > 24)[0]
        rows.append(c.crop((0, int(ys[0]), c.width, int(ys[-1]) + 1)))
    room = SIDE * (1 - GAP * (k - 1))
    scale = min(room / sum(r.height for r in rows), SIDE / max(r.width for r in rows))
    out, y = Image.new("RGBA", (SIDE, SIDE)), (SIDE - sum(r.height for r in rows) * scale - GAP * SIDE * (k - 1)) / 2
    for r in rows:
        small = r.resize((round(r.width * scale), round(r.height * scale)), Image.Resampling.LANCZOS)
        out.alpha_composite(small, ((SIDE - small.width) // 2, round(y)))
        y += r.height * scale + GAP * SIDE
    return out


if __name__ == "__main__":
    folder = WEB / "images/ln/standing"
    folder.mkdir(parents=True, exist_ok=True)
    for n in PARTS:
        standing(n).save(folder / f"ln-{n}.webp", quality=92, method=6)
        print(folder / f"ln-{n}.webp")
