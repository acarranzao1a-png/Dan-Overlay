"""Render the emblems of the LN courses: the dan in its own characters.

The sixteen levels of "4K LN Dan Courses v2" carry their name written over the
picture of each map: ichi to juu for the ten first ones, then yoake (dawn),
yuugure (dusk), yoru (night), yami (darkness), yume (dream) and yokaze (night
wind).  Here they are drawn with Yu Gothic Bold, the face closest to theirs, in
the colours they have on the maps and with the outlines of the dan numerals
(make_dan_emblems.py).  A name of two or three characters would be very small in
a square, so its kanji are drawn taller than wide, and the kana after them small
at the foot, as Japanese titles do.

    python tools/skins/make_ln_emblems.py [--font PATH] [NUMBER ...]

Output: web/result/emblems/ln-1.webp ... ln-16.webp, 640 px, square, centred,
with a margin.  Then run make_mode_emblems.py --sheet, which puts them in
web/calc/ghosts.webp too.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from make_dan_emblems import dress
from make_josh2_emblems import square

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "01_overlay_ui", "web", "result", "emblems")
CANVAS = 1280
# [saturated, light], from the maps;  the darkest ones lifted, to be seen on a dark card.
# LN_EMBLEMS of web/overlay.js has the same
BLUE, GREEN, LIME, ORANGE, RED = ((104, 176, 238), (214, 238, 255)), ((92, 200, 124), (206, 255, 214)), \
    ((214, 212, 84), (255, 255, 196)), ((255, 164, 48), (255, 226, 160)), ((246, 52, 52), (255, 172, 160))
LEVELS = [
    ("\u4e00", BLUE), ("\u4e8c", BLUE), ("\u4e09", GREEN), ("\u56db", GREEN), ("\u4e94", LIME),
    ("\u516d", LIME), ("\u4e03", ORANGE), ("\u516b", ORANGE), ("\u4e5d", RED), ("\u5341", RED),
    ("\u591c\u660e\u3051", ((226, 206, 92), (255, 250, 200))),        # yoake
    ("\u5915\u66ae\u308c", ((255, 118, 62), (255, 206, 170))),        # yuugure
    ("\u591c", ((96, 112, 244), (190, 200, 255))),                    # yoru
    ("\u95c7", ((150, 152, 166), (238, 240, 248))),                   # yami
    ("\u5922", ((188, 84, 138), (255, 190, 220))),                    # yume
    ("\u591c\u98a8", ((166, 100, 232), (228, 200, 255))),             # yokaze
]
# where each character goes, in parts of the square: x, y, width, height
PAIR = [(0.0, 0.10, 0.485, 0.80), (0.515, 0.10, 0.485, 0.80)]
WITH_KANA = [(0.0, 0.10, 0.395, 0.80), (0.415, 0.10, 0.365, 0.80), (0.825, 0.55, 0.175, 0.33)]
SPACE = {1: [(0.0, 0.0, 1.0, 1.0)], 2: PAIR, 3: WITH_KANA}


def find_font():
    for c in (r"C:\Windows\Fonts\YuGothB.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc"):
        if os.path.isfile(c):
            return c
    sys.exit("No Japanese bold font found: pass --font")


def glyph(ch, font):
    im = Image.new("L", (1500, 1500))
    ImageDraw.Draw(im).text((200, 100), ch, font=font, fill=255)
    return im.crop(im.getbbox())


def emblem(word, colours, font_path):
    font, side = ImageFont.truetype(font_path, 1100), round(CANVAS * 0.70)
    off, mask = (CANVAS - side) // 2, Image.new("L", (CANVAS, CANVAS))
    for ch, (x, y, w, h) in zip(word, SPACE[len(word)]):
        g, box = glyph(ch, font), (round(w * side), round(h * side))
        if len(word) == 1:                       # as it is
            k = side / max(g.size)
            g = g.resize((round(g.width * k), round(g.height * k)), Image.LANCZOS)
        else:                                    # to fill its place, never more than twice as tall as it was
            g = g.resize((box[0], min(box[1], round(g.height * box[0] / g.width * 2.0))), Image.LANCZOS)
        mask.paste(g, (off + round(x * side) + (box[0] - g.width) // 2, off + round(y * side) + (box[1] - g.height) // 2), g)
    a = np.asarray(mask, np.float32) / 255.0
    return dress(a, side * (0.80 if len(word) == 1 else 0.62), *colours, 800)


def one(job):
    i, (word, colours), font = job
    path = os.path.join(OUT, f"ln-{i + 1}.webp")
    square(emblem(word, colours, font)).save(path, quality=86, method=6)
    return os.path.getsize(path)


def main():
    font = sys.argv[sys.argv.index("--font") + 1] if "--font" in sys.argv else find_font()
    only = [int(a) for a in sys.argv[1:] if a.isdigit()]
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        jobs = [(i, level, font) for i, level in enumerate(LEVELS) if not only or i + 1 in only]
        total = sum(pool.map(one, jobs))
    print(f"{len(jobs)} emblems, {total // 1024} KB")


if __name__ == "__main__":
    main()
