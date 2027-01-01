"""Draw the medals of the 7K Regular Dan: 0th to 10th, Gamma, Azimuth, Zenith,
Aphelion, Stellium and Aeternium.  Jinjin is adding Aphelion and Aeternium to the course.

The shapes are those of the icon in the middle of the course maps' pictures
(Jinjin's 7K Dan Course), drawn again as geometry: a disc, a ring, a broken ring
round it, fine diagonal lines and the numeral, whose strokes are all 19 wide in a
box of 91 and end in the same cut.  The course has six colours for its fifteen
dans; here each dan has its own, in the same family.  The two new ones have no picture
yet: they are drawn with the signs the course gives them, the sun and infinity, and the
colours of their names in its pages.

    python tools/skins/make_7k_emblems.py [--browser PATH] [--only 14 16]

Output: web/images/7k/k7-0.webp ... k7-16.webp, 480 px, transparent.  The
drawing is an SVG and a headless Chrome or Edge takes the picture of it.
PALETTES_7K of web/overlay.js has the colours COLOURS gives to the text.
"""
import math
import os
import random
import subprocess
import sys
import tempfile

from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "01_overlay_ui", "web", "images", "7k")
SIZE = 480
NAMES = [*(str(i) for i in range(11)), "gamma", "azimuth", "zenith", "aphelion", "stellium", "aeternium"]
# the disc in the middle, its edge, the broken ring
COLOURS = [
    ("#8e939c", "#43474f", "#c3c8d1"), ("#7f9ab8", "#38485c", "#b4cbe4"), ("#5f9fca", "#23475f", "#9dd2f2"), ("#48a9b8", "#17474f", "#8fe0ea"),
    ("#4fb08a", "#1a4a38", "#94e6c4"), ("#5fb25a", "#235022", "#a5e89d"), ("#94b83f", "#405216", "#d3ee85"),
    ("#d3b23a", "#5f4a0e", "#ffe588"), ("#dd8f35", "#663a0c", "#ffc687"),
    ("#dc6440", "#66230f", "#ffab8f"), ("#cf3f4c", "#5c1019", "#ff96a0"),
    ("#6f63dc", "#2a2170", "#b8b0ff"), ("#9a4fd0", "#411a66", "#dba9ff"), ("#c546a8", "#561445", "#ff9fe4"),
    # the light in the middle of the disc, step by step to its edge, and a ring of several colours
    ([(0, "#a3abb4"), (.42, "#666e78"), (.75, "#31363d"), (1, "#121418")], "", ["#ffffff", "#c9cdd1", "#8f969e", "#dbe0e3", "#f2f4f5"]),
    ("#3a3142", "#121016", ""),                      # Stellium: its ring goes through GLITCH
    ([(0, "#a884ff"), (.5, "#6f45ea"), (.8, "#3c1f9c"), (1, "#1a0c4c")], "", ["#c8c0ff", "#ddaaff", "#a478ff", "#8f6fff", "#cc94ff", "#f0dcff"]),
]
GLITCH = ["#7dffb0", "#7fb2ff", "#e58bff", "#ff8d7a"]

# the numerals round (0, 0);  5 is 2 in a mirror and 9 is 6 upside down
PATHS = {
    "0": "M12 -45.5H-26.5a19 19 0 0 0 -19 19V26.5a19 19 0 0 0 19 19H26.5a19 19 0 0 0 19 -19V-28a17.5 17.5 0 0 0 -17.5 -17.5a17 19 0 0 0 "
         "-17 19H26.5V26.5H-26.5V-26.5H-7a19 19 0 0 0 19 -19Z",
    "1": "M10 -45.5V26.5a19 19 0 0 1 -19 19V-26.5a19 19 0 0 1 19 -19Z",
    "2": "M-45.5 -45.5H26.5a19 19 0 0 1 19 19V-10a19 19 0 0 1 -19 19H-26.5V26.5H26.5a19 19 0 0 1 19 19H-26.5a19 19 0 0 1 -19 -19V9a19 "
         "19 0 0 1 19 -19H26.5V-26.5H-26.5a19 19 0 0 1 -19 -19Z",
    "3": "M-45.5 -45.5H26.5a19 19 0 0 1 19 19V26.5a19 19 0 0 1 -19 19H-45.5a19 19 0 0 1 19 -19H26.5V9H-45.5a19 19 0 0 1 19 "
         "-19H26.5V-26.5H-26.5a19 19 0 0 1 -19 -19Z",
    "4": "M-26.5 -45.5V-8.5H26.5V-45.5a19 19 0 0 1 19 19V45.5a19 19 0 0 1 -19 -19V10.5H-26.5a19 19 0 0 1 -19 -19V-26.5a19 19 0 0 1 19 "
         "-19Z",
    "5": "M45.5 -45.5H-26.5a19 19 0 0 0 -19.0 19.0V-10.0a19 19 0 0 0 19.0 19.0H26.5V26.5H-26.5a19 19 0 0 0 -19.0 19.0H26.5a19 19 0 0 0 "
         "19.0 -19.0V9.0a19 19 0 0 0 -19.0 -19.0H-26.5V-26.5H26.5a19 19 0 0 0 19.0 -19.0Z",
    "6": "M-45.5 -45.5a19 19 0 0 1 19 19V26.5H26.5V7H-4a19 19 0 0 1 -19 -19H26.5a19 19 0 0 1 19 19V26.5a19 19 0 0 1 -19 19H-26.5a19 19 "
         "0 0 1 -19 -19Z",
    "7": "M-45.5 -45.5H26.5a19 19 0 0 1 19 19V45.5a19 19 0 0 1 -19 -19V-26.5H-26.5a19 19 0 0 1 -19 -19Z",
    "8": "M-26.5 -45.5H26.5a19 19 0 0 1 19 19V-10Q45.5 -4 43.2 -.5Q45.5 3 45.5 9V26.5a19 19 0 0 1 -19 19H-26.5a19 19 0 0 1 -19 "
         "-19V9Q-45.5 3 -43.2 -.5Q-45.5 -4 -45.5 -10V-26.5a19 19 0 0 1 19 -19ZM-26.5 -26.5V-10H26.5V-26.5ZM-26.5 9V26.5H26.5V9Z",
    "9": "M45.5 45.5a19 19 0 0 1 -19.0 -19.0V-26.5H-26.5V-7.0H4.0a19 19 0 0 1 19.0 19.0H-26.5a19 19 0 0 1 -19.0 -19.0V-26.5a19 19 0 0 1 "
         "19.0 -19.0H26.5a19 19 0 0 1 19.0 19.0Z",
    "gamma": "M-38.8 -22.3C-40.8 -44.1 -32.2 -53.6 -22.7 -53.0C-9.7 -52.9 -7.8 -41.8 -3.4 -25.0C-1.0 -11.3 -0.0 -13.2 2.0 2.0L20.8 "
         "-52.2L36.9 -52.7L4.9 19.0C6.1 29.7 8.7 39.3 6.9 51.2C5.6 56.6 3.4 68.4 -7.8 62.7C-7.4 63.4 -11.8 58.1 -11.0 54.1C-12.2 41.0 "
         "-4.3 27.2 -1.9 18.5C-2.6 4.7 -6.8 -9.4 -10.0 -20.4C-13.0 -32.5 -17.5 -38.4 -23.9 -39.0C-31.9 -39.5 -37.8 -29.4 -35.8 -24.7Z",
    "azimuth": "M-53.6 -43C-49 -45 -46 -45.2 -42 -45.2C-32 -45.2 -28 -41 -26.2 -33C-24 -22 -23.3 -6 -21.3 7C-19.5 19 -14.5 26.5 -5.1 "
         "28.8L-5.1 -45.3L5.1 -45.3L5.1 28.8C14.5 26.5 19.5 19 21.3 7C23.3 -6 24 -22 26.2 -33C28 -41 32 -45.2 42 -45.2C46 -45.2 49 -45 "
         "53.6 -43L53.6 -39.8C45 -39 43 -36 42.2 -29C41.2 -16 41 -9 38.4 5.5C35 22 24 33.5 5.1 36.4L5.1 69.7L-5.1 69.7L-5.1 36.4C-24 "
         "33.5 -35 22 -38.4 5.5C-41 -9 -41.2 -16 -42.2 -29C-43 -36 -45 -39 -53.6 -39.8Z",
    "zenith": "M-12.8 -43.3C-7.5 -42.3 -17.7 -42.4 -16.0 -51.5C-16.9 -55.0 -10.3 -61.7 -4.3 -61.0L-3.3 -59.1C-9.1 -54.9 -9.6 -55.8 -8.8 "
         "-48.2C-9.8 -49.8 -5.6 -43.5 -1.5 -44.0C3.4 -49.2 7.9 -53.6 16.6 -58.0C22.5 -58.3 24.8 -57.0 24.0 -54.0C22.5 -46.5 11.3 -40.3 "
         "2.2 -40.9C-8.2 -29.0 -14.3 -19.1 -15.0 -7.4C-18.8 6.2 -12.9 21.4 1.5 20.0C8.0 20.0 13.0 19.9 14.7 20.1C26.7 25.0 28.5 29.7 "
         "28.0 37.2C29.5 48.5 19.5 59.6 8.8 59.0C3.7 59.8 -3.5 55.2 -1.9 52.3C-3.5 48.3 4.2 44.8 1.2 46.2C9.8 45.1 15.2 49.5 12.1 "
         "47.6C23.8 50.6 23.1 38.2 23.0 36.1C21.6 32.7 19.3 27.8 8.7 30.9C5.2 30.8 -1.6 32.4 -10.2 28.0C-20.8 21.4 -22.0 16.5 -21.0 "
         "-5.1C-17.5 -18.0 -16.2 -29.6 -2.0 -44.0Z",
}


def star(outer=53.5, inner=21.4, y=3):
    at = [(outer if k % 2 == 0 else inner, k * math.pi / 5) for k in range(10)]
    return "M" + "L".join(f"{r * math.sin(a):.2f} {y - r * math.cos(a):.2f}" for r, a in at) + "Z"


def broken_ring(r):
    """Four pieces, with a gap at each side: 18 left and right, 21 above and below."""
    out = ""
    for q in range(4):
        first, last = (9, 10.5) if q % 2 == 0 else (10.5, 9)
        a, b = q * math.pi / 2 + math.asin(first / r), (q + 1) * math.pi / 2 - math.asin(last / r)
        out += f"M{r * math.cos(a):.2f} {r * math.sin(a):.2f}A{r} {r} 0 0 1 {r * math.cos(b):.2f} {r * math.sin(b):.2f}"
    return out


def infinity(a=50, h=22.5, width=14.5, gap=3.2):
    """A band of one width, like the numerals, that passes over itself in the middle."""
    def piece(t0, t1, n):
        at = [t0 + (t1 - t0) * k / n for k in range(n + 1)]
        return "M" + "L".join(f"{a * math.sin(t):.2f} {h * math.sin(2 * t):.2f}" for t in at)
    return (f'<mask id="under" maskUnits="userSpaceOnUse" x="-100" y="-100" width="200" height="200"><rect x="-100" y="-100" width="200" height="200" fill="#fff"/>'
            f'<path d="{piece(-.42, .42, 70)}" stroke="#000" stroke-width="{width + 2 * gap}" fill="none"/></mask>'
            f'<g fill="none" stroke="#fff" stroke-width="{width}" stroke-linejoin="round"><path d="{piece(0, 2 * math.pi, 180)}Z" mask="url(#under)"/><path d="{piece(-.5, .5, 70)}"/></g>')


def orbit():
    """Behind the sun of Aphelion: the long way round it, with the planet at its far end."""
    return ('<filter id="far" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="5"/></filter>'
            '<g transform="rotate(-32)"><ellipse rx="71" ry="27" fill="none" stroke="#fff" stroke-opacity=".34" stroke-width="1.8"/>'
            '<circle cx="71" r="13" fill="#ffc878" opacity=".34" filter="url(#far)"/><circle cx="71" r="5.6" fill="#ffd9a0"/></g>')


def sky(k):
    """Behind the infinity of Aeternium: the stars and the Perseids of the picture of its last map."""
    rnd, out = random.Random(7), f'<linearGradient id="t{k}"><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>'
    for _ in range(46):
        a, r = rnd.random() * math.tau, 80 * math.sqrt(rnd.random())
        out += f'<circle cx="{r * math.cos(a):.1f}" cy="{r * math.sin(a):.1f}" r="{.5 + rnd.random() ** 3 * 1.5:.2f}" fill="#fff" opacity="{.35 + .6 * rnd.random():.2f}"/>'
    for x, y, far in ((-58, -44, 21), (34, -64, 15), (52, 40, 23), (-30, 60, 14)):
        out += f'<path d="M{x} {y}l{far} {far * .42:.1f}" stroke="url(#t{k})" stroke-width="1.7" stroke-linecap="round"/>'
    return out


def numeral(name):
    if name == "aphelion":
        return '<circle r="33" fill="none" stroke="#fff" stroke-width="12.5"/><circle r="10.5"/>'
    if name == "aeternium":
        return infinity()
    if name == "stellium":
        return f'<path d="{star()}" stroke="#08070a" stroke-width="3" paint-order="stroke"/>'
    if name == "10":
        return f'<g transform="translate(-3.5 0)"><path transform="translate(-49 0)" d="{PATHS["1"]}"/><path transform="translate(20 0)" d="{PATHS["0"]}"/></g>'
    return f'<path fill-rule="evenodd" d="{PATHS[name]}"/>'


def medal(i, size=SIZE):
    name, (light, dark, ring) = NAMES[i], COLOURS[i]
    glow, k = "", f"m{i}"
    disc, across = f'<stop offset=".62" stop-color="{light}"/><stop offset="1" stop-color="{dark}"/>', GLITCH
    if name in ("aphelion", "aeternium"):
        disc, across, ring = "".join(f'<stop offset="{at}" stop-color="{c}"/>' for at, c in light), ring, f"url(#s{k})"
        spots = [(-52, 34, 32, "#ff6fd8", .55), (54, -32, 32, "#4f8dff", .6), (30, 58, 22, "#ff9be6", .35)] if name == "aeternium" else []
        glow = (f'<g clip-path="url(#c{k})"><g filter="url(#b{k})">' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity="{o}"/>' for x, y, r, c, o in spots) + "</g>"
                + (sky(k) if spots else orbit()) + "</g>")
    elif not ring:                                   # the colour glitch of its pictures
        ring = f"url(#s{k})"
        spots = [(-52, -34, 34, "#2fbf6a"), (-46, 40, 32, "#2b4cff"), (50, -34, 34, "#ff3d2e"), (50, 38, 32, "#c42bd6")]
        glow = f'<g clip-path="url(#c{k})" opacity=".55" filter="url(#b{k})">' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>' for x, y, r, c in spots) + "</g>"
    stops = "".join(f'<stop offset="{n / (len(across) - 1):.2f}" stop-color="{c}"/>' for n, c in enumerate(across))
    arcs = broken_ring(95)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="-105 -105 210 210"><defs>
<radialGradient id="d{k}">{disc}</radialGradient>
<linearGradient id="s{k}" x1="0" y1="0" x2="1" y2="1">{stops}</linearGradient>
<pattern id="h{k}" patternUnits="userSpaceOnUse" width="4.4" height="4.4" patternTransform="rotate(45)"><rect width="1.3" height="4.4"/></pattern>
<clipPath id="c{k}"><circle r="82"/></clipPath><filter id="b{k}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="16"/></filter>
<filter id="g{k}" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="1.2" stdDeviation="1.8" flood-opacity=".55"/></filter></defs>
<path d="{arcs}" fill="none" stroke="#08090c" stroke-width="12"/><circle r="91" fill="#08090c"/>
<circle r="82.5" fill="url(#d{k})"/>{glow}<circle r="82.5" fill="url(#h{k})" opacity=".13"/>
<circle r="86.6" fill="none" stroke="#6d6f76" stroke-width="8.8"/><circle r="82" fill="none" stroke="#000" stroke-opacity=".28" stroke-width="1.4"/>
<path d="{arcs}" fill="none" stroke="{ring}" stroke-width="7.4"/><path d="{arcs}" fill="none" stroke="url(#h{k})" stroke-opacity=".16" stroke-width="7.4"/>
<g fill="#fff" filter="url(#g{k})">{numeral(name)}</g></svg>'''


def browser():
    if "--browser" in sys.argv:
        return sys.argv[sys.argv.index("--browser") + 1]
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "/usr/bin/google-chrome", "/usr/bin/chromium"):
        if os.path.isfile(p):
            return p
    sys.exit("No Chrome or Edge found: pass --browser")


def main():
    only = [int(n) for n in sys.argv[sys.argv.index("--only") + 1:] if n.isdigit()] if "--only" in sys.argv else range(len(NAMES))
    rows = math.ceil(len(NAMES) / 5)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page, shot = os.path.join(tmp, "medals.html"), os.path.join(tmp, "medals.png")
        with open(page, "w", encoding="utf-8") as f:
            f.write("<style>body{margin:0;width:%dpx;font-size:0;line-height:0}</style>" % (SIZE * 5) + "".join(medal(i) for i in range(len(NAMES))))
        subprocess.run([browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--default-background-color=00000000", f"--user-data-dir={tmp}/profile",
                        f"--window-size={SIZE * 5},{SIZE * rows}", f"--screenshot={shot}", "file:///" + page.replace(os.sep, "/")], check=True, timeout=60, capture_output=True)
        sheet, total = Image.open(shot).convert("RGBA"), 0
        for i in only:
            x, y, path = i % 5 * SIZE, i // 5 * SIZE, os.path.join(OUT, f"k7-{i}.webp")
            sheet.crop((x, y, x + SIZE, y + SIZE)).save(path, quality=88, method=6)
            total += os.path.getsize(path)
    print(f"{len(only)} medals, {total // 1024} KB")


if __name__ == "__main__":
    main()
