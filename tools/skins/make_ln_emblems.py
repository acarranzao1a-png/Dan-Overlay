"""Render the emblems of the LN courses: the dan in its own characters.

The sixteen levels of "4K LN Dan Courses v2" carry their name written over the
picture of each map: ichi to juu for the ten first ones, then yoake (dawn),
yuugure (dusk), yoru (night), yami (darkness), yume (dream) and yokaze (night
wind).  Here they are drawn with Yu Gothic Bold, the face closest to theirs, in
their colours and with their relief: the ten first ones have a thick outline and
a soft bevel, and the others are blocks whose sides go to a point behind the
middle of the name.  All of them are as tall, and each one is as wide as its
name: no character is squeezed.

    python tools/skins/make_ln_emblems.py [--font PATH] [NUMBER ...]

Output: web/result/emblems/ln-1.webp ... ln-16.webp, 480 px tall, with a margin.
Then run make_mode_emblems.py --sheet, which puts them in web/calc/ghosts.webp
too.  A skin that shows them needs to know how wide they are (Calc.shape).
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import affine_transform, distance_transform_edt, gaussian_filter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "01_overlay_ui", "web", "result", "emblems")
TALL, CAP, SIZE = 720, 584, 480          # the drawing, the characters in it, and the file
# outlined: top and bottom of the face, shade of the bevel, outline
BLUE, GREEN, LIME = ("#b4e0ff", "#9fd2fa", "#6f9dc8", "#3f6386"), ("#b9ffc2", "#a4f5b0", "#6cc07c", "#245c34"), ("#fbfda0", "#f4f796", "#bcbd70", "#727e2a")
ORANGE, RED = ("#ffc058", "#ffb040", "#c48428", "#8a5c22"), ("#ff3a36", "#ff2626", "#ba1c1c", "#7e1f20")
# blocks: the same, with the sides near the face and far from it;  "": no bevel
LEVELS = [
    ("\u4e00", BLUE), ("\u4e8c", BLUE), ("\u4e09", GREEN), ("\u56db", GREEN), ("\u4e94", LIME),
    ("\u516d", LIME), ("\u4e03", ORANGE), ("\u516b", ORANGE), ("\u4e5d", RED), ("\u5341", RED),
    ("\u591c\u660e\u3051", ("#fff6b4", "#fbeea0", "#c9bc72", "#cabd48", "#8f8328")),        # yoake
    ("\u5915\u66ae\u308c", ("#ffa074", "#ff8f60", "#c96a40", "#f0703a", "#a83e14")),        # yuugure
    ("\u591c", ("#8f9bff", "#6470ec", "", "#3a46b4", "#1c2668")),                           # yoru
    ("\u95c7", ("#c9c9cf", "#a4a4ac", "", "#6c6c74", "#38383f")),                           # yami
    ("\u5922", ("#cd86a6", "#a35c7e", "", "#6e3a52", "#3a1c2c")),                           # yume, lifted to be seen on a dark card
    ("\u591c\u98a8", ("#cf9cfb", "#a062dc", "", "#74469e", "#3f2360")),                     # yokaze
]


def find_font():
    for c in (r"C:\Windows\Fonts\YuGothB.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc"):
        if os.path.isfile(c):
            return c
    sys.exit("No Japanese bold font found: pass --font")


def rgb(h):
    return np.array([int(h[k:k + 2], 16) for k in (1, 3, 5)], np.float32)


def distance(mask):
    """To the edge of the letters, in px: below 0 inside."""
    return distance_transform_edt(mask < 0.5) - distance_transform_edt(mask >= 0.5) + (0.5 - mask) * (np.abs(mask - 0.5) < 0.5)


def letters(word, font_path):
    """The characters side by side, as they are, all as tall."""
    font, x = ImageFont.truetype(font_path, 560), 300
    img = Image.new("L", (4200, 1300))
    d = ImageDraw.Draw(img)
    for ch in word:
        left, _, right, _ = d.textbbox((0, 0), ch, font=font)
        d.text((x - left, 200), ch, font=font, fill=255)
        x += right - left + 26
    g = img.crop(img.getbbox())
    k = CAP / (max(g.size) if len(word) == 1 else g.height)
    g = g.resize((round(g.width * k), round(g.height * k)), Image.LANCZOS)
    wide = (CAP if len(word) == 1 else g.width) + TALL - CAP
    out = Image.new("L", (wide, TALL))
    out.paste(g, ((wide - g.width) // 2, (TALL - g.height) // 2))
    return np.asarray(out, np.float32) / 255


def emblem(word, colours, font_path):
    top, bottom, shade, side, *far = colours
    mask = letters(word, font_path)
    H, W = mask.shape
    # soft corners, and the outlined ones a little heavier, as on the maps
    if far:
        mask = np.clip((gaussian_filter(mask, 2.5) - 0.5) * 3 + 0.5, 0, 1)
    else:
        mask = np.clip((gaussian_filter(mask, 5.5) - 0.5) * 5 + 0.5, 0, 1)
        mask = gaussian_filter(np.clip(6 - distance(mask), 0, 1), 1)
    sd = distance(mask)
    col, alpha = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 1), np.float32)

    def cover(r):
        return np.clip(r + 0.5 - sd, 0, 1)

    def over(c, a):
        nonlocal col, alpha
        a = a[..., None]
        whole = a + alpha * (1 - a)
        col = np.where(whole > 0, (c * a + col * alpha * (1 - a)) / np.maximum(whole, 1e-6), 0)
        alpha = whole

    black = np.zeros(3, np.float32)
    if far:                                  # the letters again and again, smaller and darker as they go back
        n, deep = 46, 0.70 if len(word) == 1 else 0.84
        back = []
        for q in range(n, 0, -1):
            z = 1 - (1 - deep) * q / n
            back.append(((1 - q / n) ** 0.8, affine_transform(mask, [1 / z, 1 / z], offset=[H / 2 * (1 - 1 / z), W / 2 * (1 - 1 / z)], order=1)))
        around = distance_transform_edt(np.maximum.reduce([m for _, m in back] + [mask]) < 0.5)
        over(black, gaussian_filter(np.clip(12 - around, 0, 1), 13) * 0.8)
        over(rgb(far[0]) * 0.28, np.clip(11 - around, 0, 1))
        for near, m in back:
            over(rgb(side) * near + rgb(far[0]) * (1 - near), m)
    else:
        over(black, gaussian_filter(cover(36), 14) * 0.75)
        over(rgb(side) * 0.22, cover(37))
        over(rgb(side), cover(30))

    y = np.clip((np.arange(H, dtype=np.float32) - (H - CAP) / 2) / CAP, 0, 1)[:, None, None]
    face = np.repeat(rgb(top) * (1 - y) + rgb(bottom) * y, W, 1)
    if shade:                                # a round edge, lit from the top left
        w = 20 if far else 30
        height = gaussian_filter(np.sqrt(np.clip(1 - (1 - np.clip(-sd / w, 0, 1)) ** 2, 0, 1)) * w, 4)
        gy, gx = np.gradient(height)
        s = gaussian_filter(np.clip(gx * 0.62 + gy * 0.78, -1, 1), 1.5)[..., None]
        dark, light = np.clip(-s * 1.25, 0, 1), np.clip(s * 0.75, 0, 0.6)
        face = (face * (1 - dark) + rgb(shade) * dark) * (1 - light) + 255 * light
    else:                                    # a light along the upper edges
        gy, _ = np.gradient(gaussian_filter(mask, 3))
        edge = np.clip(1 - np.abs(-sd - 3) / 3, 0, 1) * 0.35 * np.clip(gy * 14, 0, 1)
        face = face + (255 - face) * edge[..., None]
    over(face, cover(0))
    img = Image.fromarray(np.dstack([np.clip(col, 0, 255), alpha * 255]).astype("uint8"), "RGBA")
    return img.resize((round(W * SIZE / H), SIZE), Image.LANCZOS)


def one(job):
    i, (word, colours), font = job
    path = os.path.join(OUT, f"ln-{i + 1}.webp")
    emblem(word, colours, font).save(path, quality=88, method=6)
    return os.path.getsize(path)


def main():
    font = sys.argv[sys.argv.index("--font") + 1] if "--font" in sys.argv else find_font()
    only = [int(a) for a in sys.argv[1:] if a.isdigit()]
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(5) as pool:
        jobs = [(i, level, font) for i, level in enumerate(LEVELS) if not only or i + 1 in only]
        total = sum(pool.map(one, jobs))
    print(f"{len(jobs)} emblems, {total // 1024} KB")


if __name__ == "__main__":
    main()
