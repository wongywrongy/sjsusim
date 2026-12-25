"""Lettering and pictures: two sheets of 1024 x 1024, every entry with its place on the sheet. Words are plain names for the
kind of place, screens and posters are invented. `uv(name)` gives the corners for Mesh.face. Fonts: STIX and DejaVu, both free."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

N = 1024
SERIF, SERIF_B, SANS, SANS_B = "STIXGeneral.ttf", "STIXGeneralBol.ttf", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"

# name: (width, height in pixels, kind, options)
SIGNS = {
    "info": (1024, 112, "text", dict(t="Information Center", bg="#003e84", fg="#f4f6f8", font=SERIF, size=96, align="l")),
    "square": (760, 84, "text", dict(t="UNION SQUARE", bg="#2f3d47", fg="#e6c04a", font=SANS_B, size=62, gap=8)),
    "bookstore": (760, 100, "text", dict(t="BOOKSTORE", bg="#e9e7e0", fg="#1d3557", font=SANS_B, size=78, gap=14)),
    "bowling": (560, 84, "text", dict(t="BOWLING", bg="#2f3d47", fg="#f0ead8", font=SANS_B, size=62, gap=10)),
    "ballroom": (460, 72, "text", dict(t="BALLROOM", bg="#e6e2d8", fg="#2a2f33", font=SANS_B, size=50, gap=6)),
    "theater": (400, 72, "text", dict(t="THEATER", bg="#2f3d47", fg="#f0ead8", font=SANS_B, size=52, gap=6)),
    "grill": (300, 84, "text", dict(t="GRILL", bg="#a63d2a", fg="#fbf3e6", font=SANS_B, size=62, gap=6)),
    "pizza": (300, 84, "text", dict(t="PIZZA", bg="#2f6b45", fg="#fbf3e6", font=SANS_B, size=62, gap=6)),
    "noodles": (400, 84, "text", dict(t="NOODLES", bg="#c98a1f", fg="#2b1d10", font=SANS_B, size=60, gap=4)),
    "coffee": (340, 84, "text", dict(t="COFFEE", bg="#4a3426", fg="#f3e6d2", font=SANS_B, size=60, gap=6)),
    "market": (340, 84, "text", dict(t="MARKET", bg="#24506b", fg="#f4f6f8", font=SANS_B, size=60, gap=6)),
    "salads": (340, 84, "text", dict(t="SALADS", bg="#6d8f2f", fg="#fbf9ee", font=SANS_B, size=60, gap=6)),
    "tacos": (300, 84, "text", dict(t="TACOS", bg="#b5532a", fg="#fff4df", font=SANS_B, size=60, gap=6)),
    "exit": (192, 96, "text", dict(t="EXIT", bg="#f3f1ec", fg="#d01515", font=SANS_B, size=66, gap=4)),
    "i": (224, 224, "ring", {}),
    "wc": (120, 160, "plate", dict(t="Restroom", figure="wc")),
    "stairs": (120, 160, "plate", dict(t="Stairs", figure="stairs")),
    "lift": (120, 160, "plate", dict(t="Elevator", figure="lift")),
    "room": (200, 90, "plate", dict(t="Meeting Room")),
    "closed": (200, 90, "plate", dict(t="Closed today")),
    "office": (200, 90, "plate", dict(t="Office")),
    "arrows": (420, 200, "directory", {}),
    "push": (96, 40, "text", dict(t="PUSH", bg="#c4c6c8", fg="#26292b", font=SANS_B, size=24)),
    "lanes": (480, 39, "cells", dict(n=12, bg="#16232c", fg="#f0ead8")),      # one number per cell: part("lanes", i, 12)
    "shoes": (330, 29, "text", dict(t="LANES AND SHOES", bg="#2f3d47", fg="#e6c04a", font=SANS_B, size=22, gap=3)),
    "billiards": (230, 29, "text", dict(t="BILLIARDS", bg="#2f3d47", fg="#e6c04a", font=SANS_B, size=22, gap=4)),
    "meeting3": (230, 29, "text", dict(t="Meeting Room 3", bg="#23424a", fg="#f2f0e8", font=SANS, size=19)),
    "atrium": (420, 60, "text", dict(t="Event Services", bg="#5a5650", fg="#f0ead8", font=SERIF, size=46)),
}
PICTURES = {
    "tv": (512, 288, "tv", dict(seed=3)),
    "tv2": (512, 288, "tv", dict(seed=8)),
    "menu1": (340, 190, "menu", dict(bg="#1c1f22", fg="#f0e6cf", accent="#d8a13a", seed=1)),
    "menu2": (340, 190, "menu", dict(bg="#22352a", fg="#f2efe3", accent="#c9d06a", seed=2)),
    "menu3": (340, 190, "menu", dict(bg="#e9e4d8", fg="#3a2f28", accent="#a63d2a", seed=3)),
    "books": (512, 200, "books", dict(seed=5)),
    "goods": (512, 200, "goods", dict(seed=6)),
    "map": (190, 256, "map", {}),
    "poster1": (170, 256, "poster", dict(seed=1, bg="#f1c232", fg="#1f3a5f", t="OPEN MIC", s="Thursday 7 pm")),
    "poster2": (170, 256, "poster", dict(seed=2, bg="#1f5f8b", fg="#f4f1e6", t="CLUB FAIR", s="Meet 200 groups")),
    "poster3": (170, 256, "poster", dict(seed=3, bg="#e8e4da", fg="#b23a2e", t="STUDY HALL", s="Open until 11")),
    "poster4": (170, 256, "poster", dict(seed=4, bg="#3b7a57", fg="#fff7e0", t="GARDEN DAY", s="Bring gloves")),
    "laptop": (144, 90, "screen", dict(seed=9)),
    "score": (352, 89, "score", dict(seed=4, bg="#10202c")),
    "score2": (352, 89, "score", dict(seed=11, bg="#10202c")),
}


def _pack(sheet):
    """Shelves, tallest first. The same list always gives the same places."""
    at, x, y, row = {}, 0, 0, 0
    for name, (w, h, *_) in sorted(sheet.items(), key=lambda q: (-q[1][1], -q[1][0], q[0])):
        if x + w > N:
            x, y, row = 0, y + row, 0
        row = max(row, h)
        if y + h > N:
            raise ValueError("no room for %s on the sheet" % name)
        at[name] = (x, y, w, h)
        x += w
    return at


PLACE = {**{k: ("sign", v) for k, v in _pack(SIGNS).items()}, **{k: ("picture", v) for k, v in _pack(PICTURES).items()}}


def aspect(name):
    x, y, w, h = PLACE[name][1]
    return w / h


def uv(name, pad=1.0):
    """Corner coordinates (0..1) in the order lower left, lower right, upper right, upper left."""
    x, y, w, h = PLACE[name][1]
    x0, x1, y0, y1 = (x + pad) / N, (x + w - pad) / N, (y + pad) / N, (y + h - pad) / N
    return [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]


def part(name, i, n):
    """Cell i of a picture that holds n of them side by side."""
    a, b, c, d = uv(name)
    x = lambda k: a[0] + (b[0] - a[0]) * k / n
    return [(x(i), a[1]), (x(i + 1), a[1]), (x(i + 1), c[1]), (x(i), c[1])]


def surface(name):
    return PLACE[name][0]


# --------------------------------------------------------------------------------------------------------- drawing
def _font(name, size):
    import matplotlib
    return ImageFont.truetype(os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf", name), size)


def _text(d, xy, t, font, fg, gap=0, anchor="m"):
    w = sum(d.textlength(c, font=font) + gap for c in t) - gap if gap else d.textlength(t, font=font)
    x = xy[0] - (w / 2 if anchor == "m" else 0)
    if not gap:
        d.text((x, xy[1]), t, font=font, fill=fg, anchor="lm")
        return
    for c in t:
        d.text((x, xy[1]), c, font=font, fill=fg, anchor="lm")
        x += d.textlength(c, font=font) + gap


def _draw(w, h, kind, o):
    k = 2
    im = Image.new("RGB", (w * k, h * k), o.get("bg", "#ffffff"))
    d = ImageDraw.Draw(im)
    W, H = w * k, h * k
    rng = np.random.default_rng(o.get("seed", 0))
    if kind == "text":
        _text(d, (W / 2 if o.get("align") != "l" else 8 * k, H / 2 - k), o["t"], _font(o["font"], o["size"] * k), o["fg"], o.get("gap", 0) * k, "m" if o.get("align") != "l" else "l")
    elif kind == "cells":
        for i in range(o["n"]):
            _text(d, ((i + 0.5) * W / o["n"], H / 2 - k), str(i + 1), _font(SANS_B, 27 * k), o["fg"])
    elif kind == "score":                                   # the monitor over a pair of lanes
        f, g = _font(SANS_B, 13 * k), _font(SANS, 11 * k)
        for r, t in enumerate((("Ana", "Theo", "Mina"), ("Leo", "Priya", "Sam"))[o["seed"] % 2]):
            y = (6 + 27 * r) * k
            d.rectangle((5 * k, y, W - 5 * k, y + 24 * k), fill=("#1d3a4d", "#234a60")[r % 2])
            _text(d, (11 * k, y + 12 * k), t, f, "#f0ead8", anchor="l")
            total = 0
            for i in range(10):
                x = (66 + 25 * i) * k
                d.line((x, y, x, y + 24 * k), fill="#0c1820", width=k)
                if i < 6 + r % 2:
                    a = int(rng.integers(3, 11)); b = int(rng.integers(0, 11 - a)); total += a + b
                    _text(d, (x + 12 * k, y + 7 * k), "X" if a == 10 else "%d %s" % (a, "/" if a + b == 10 else b), _font(SANS, 8 * k), "#e6c04a")
                    _text(d, (x + 12 * k, y + 17 * k), str(total), _font(SANS, 9 * k), "#f0ead8")
            _text(d, (W - 18 * k, y + 12 * k), str(total), f, "#ffffff")
    elif kind == "ring":                                    # a white i in a ring on the blue wall, with dots of yellow and light blue
        d.rectangle((0, 0, W, H), fill="#003e84")
        for i in range(12):
            for j in range(12):
                r = (0.5 + 2.6 * ((i * 7 + j * 5) % 9) / 9) * k
                c = "#d9b43a" if (i + j) % 3 == 0 else "#4b86bd"
                x, y = (i + 0.5) * W / 12, (j + 0.5) * H / 12
                if np.hypot(x - W / 2, y - H / 2) > W * 0.40:
                    d.ellipse((x - r, y - r, x + r, y + r), fill=c)
        m = 0.10 * W
        d.ellipse((m, m, W - m, H - m), fill="#0a5aa8", outline="#f4f6f8", width=int(0.05 * W))
        _text(d, (W / 2, H * 0.50), "i", _font(SERIF_B, int(0.62 * W)), "#f4f6f8")
    elif kind == "plate":
        d.rectangle((0, 0, W, H), fill="#23424a")
        d.rectangle((0, 0, W, 3 * k), fill="#9fb0b2")
        f = o.get("figure")
        _text(d, (W / 2, H * (0.82 if f else 0.5)), o["t"], _font(SANS, int((17 if f else 21) * k)), "#f2f0e8")
        c = "#f2f0e8"
        if f == "wc":
            for x in (0.33, 0.67):
                d.ellipse((W * x - 8 * k, 22 * k, W * x + 8 * k, 38 * k), fill=c)
                d.polygon([(W * x - (14 if x > 0.5 else 11) * k, 88 * k), (W * x - (5 if x > 0.5 else 11) * k, 42 * k), (W * x + (5 if x > 0.5 else 11) * k, 42 * k), (W * x + (14 if x > 0.5 else 11) * k, 88 * k)], fill=c)
                d.rectangle((W * x - 6 * k, 86 * k, W * x - 1 * k, 112 * k), fill=c)
                d.rectangle((W * x + 1 * k, 86 * k, W * x + 6 * k, 112 * k), fill=c)
        elif f == "stairs":
            p = [(24 * k, 104 * k)]
            for i in range(5):
                p += [(24 * k + i * 15 * k, (104 - 15 * i - 15) * k), (24 * k + (i + 1) * 15 * k, (104 - 15 * i - 15) * k)]
            d.line(p, fill=c, width=6 * k)
        elif f == "lift":
            d.rectangle((34 * k, 28 * k, 86 * k, 106 * k), outline=c, width=4 * k)
            d.line((60 * k, 28 * k, 60 * k, 106 * k), fill=c, width=3 * k)
            d.polygon([(47 * k, 74 * k), (47 * k, 58 * k), (39 * k, 66 * k)], fill=c)
            d.polygon([(73 * k, 74 * k), (73 * k, 58 * k), (81 * k, 66 * k)], fill=c)
    elif kind == "directory":
        d.rectangle((0, 0, W, H), fill="#1c4f86")
        f = _font(SANS_B, 22 * k)
        for i, (t, s) in enumerate((("Bowling and billiards", "v"), ("Information Center", "<"), ("Dining", "<"), ("Bookstore", ">"), ("Ballroom, meeting rooms", "^"))):
            y = (28 + 36 * i) * k
            x = 30 * k
            q = 10 * k
            tri = {"^": [(x, y - q), (x + q, y + q), (x - q, y + q)], "v": [(x, y + q), (x + q, y - q), (x - q, y - q)], "<": [(x - q, y), (x + q, y - q), (x + q, y + q)], ">": [(x + q, y), (x - q, y - q), (x - q, y + q)]}[s]
            d.polygon(tri, fill="#f1c232")
            _text(d, (58 * k, y), t, f, "#f4f6f8", anchor="l")
    elif kind == "tv":                                      # an evening landscape with a caption bar
        y = np.linspace(0, 1, H)[:, None]
        x = np.linspace(0, 1, W)[None, :]
        s = o["seed"]
        a, b = (np.array([250, 176, 96]), np.array([52, 74, 122])) if s % 2 else (np.array([196, 226, 240]), np.array([48, 122, 176]))
        sky = a * (1 - (1 - y))[..., None] + b * (1 - y)[..., None]
        img = np.repeat(sky, W, 1)
        img += 120 * np.exp(-((x - 0.68) ** 2 / 0.006 + (y - 0.45) ** 2 / 0.012))[..., None]
        for j, c in enumerate(((92, 98, 128), (58, 78, 86), (30, 52, 46))):
            r = 0.52 + 0.12 * j + 0.05 * np.sin(x * (5 + 3 * j) + s + j) + 0.025 * np.sin(x * (17 + 5 * j) + 2 * s)
            img = np.where((y > r)[..., None], np.array(c) * (1.1 - 0.3 * y)[..., None], img)
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        d.rectangle((0, H * 0.84, W, H), fill="#10243d")
        _text(d, (0.04 * W, H * 0.92), "This week: open mic, club fair, study hall" if s % 2 else "Bowling league starts Monday", _font(SANS, 17 * k), "#eef2f5", anchor="l")
    elif kind == "menu":
        f, g = _font(SANS_B, 15 * k), _font(SANS, 10 * k)
        words = ["House bowl", "Soup of the day", "Rice and beans", "Garden plate", "Noodle soup", "Half and half", "Daily special", "Side salad", "Hot tea", "Lemonade", "Fruit cup", "Toast"]
        for c in range(2):
            x = (14 + 164 * c) * k
            d.rectangle((x, 12 * k, x + 146 * k, 15 * k), fill=o["accent"])
            _text(d, (x, 30 * k), ("Plates", "Bowls", "Drinks", "Sides")[(o["seed"] + c) % 4], f, o["accent"], anchor="l")
            for i in range(6):
                y = (54 + 22 * i) * k
                _text(d, (x, y), words[int(rng.integers(len(words)))], g, o["fg"], anchor="l")
                _text(d, (x + 122 * k, y), "%.2f" % (float(rng.integers(8, 48)) / 4 + 1), g, o["fg"], anchor="l")
    elif kind in ("books", "goods"):
        d.rectangle((0, 0, W, H), fill="#5a4a3a" if kind == "books" else "#d8d4ca")
        rows = 4 if kind == "books" else 5
        pal = ["#8d2f2b", "#1f4e79", "#e0d6bd", "#2f6b45", "#caa23a", "#3a3a40", "#b7b2a5", "#6a3f6b", "#d4672c", "#f0ede4"]
        for r in range(rows):
            y1 = int((r + 1) * H / rows) - 5 * k
            x = 3 * k
            while x < W - 6 * k:
                bw = int(rng.integers(5, 13) * k) if kind == "books" else int(rng.integers(16, 34) * k)
                hh = int((H / rows - 8 * k) * float(rng.uniform(0.62, 0.96)))
                c = pal[int(rng.integers(len(pal)))]
                d.rectangle((x, y1 - hh, x + bw - k, y1), fill=c)
                if kind == "books":
                    d.rectangle((x, y1 - hh * 0.8, x + bw - k, y1 - hh * 0.72), fill=pal[int(rng.integers(len(pal)))])
                else:
                    d.rectangle((x + 3 * k, y1 - hh * 0.7, x + bw - 4 * k, y1 - hh * 0.35), fill="#f6f3ea")
                x += bw + (0 if rng.random() < 0.93 else 9 * k)
            d.rectangle((0, y1, W, y1 + 4 * k), fill="#3d2f24" if kind == "books" else "#f4f2ec")
    elif kind == "map":
        d.rectangle((0, 0, W, H), fill="#1c4f86")
        _text(d, (W / 2, 18 * k), "Directory", _font(SANS_B, 18 * k), "#f4f6f8")
        for j in range(3):
            y = (40 + 70 * j) * k
            d.rectangle((14 * k, y, W - 14 * k, y + 58 * k), fill="#e8edf0")
            x = 16
            while x < 168:
                bw = int(rng.integers(12, 40))
                d.rectangle((x * k, y + 4 * k, min(172, x + bw) * k, y + (28 + int(rng.integers(0, 24))) * k), fill=["#f1c232", "#7fb2d6", "#c9d9a5", "#e2a48c", "#d5d8da"][int(rng.integers(5))], outline="#51606b")
                x += bw + 3
    elif kind == "poster":
        for i in range(9):
            r = float(rng.uniform(10, 46)) * k
            x, y = float(rng.uniform(0, W)), float(rng.uniform(H * 0.32, H * 0.95))
            c = Image.new("RGB", (1, 1), o["fg"]).getpixel((0, 0))
            b = im.getpixel((min(W - 1, int(x)), min(H - 1, int(y))))
            m = tuple(int(p * 0.75 + q * 0.25) for p, q in zip(b, c))
            d.ellipse((x - r, y - r, x + r, y + r), fill=m)
        size = 26 * k
        while d.textlength(o["t"], font=_font(SANS_B, size)) > W * 0.88:
            size -= 1
        _text(d, (W / 2, H * 0.14), o["t"], _font(SANS_B, size), o["fg"])
        _text(d, (W / 2, H * 0.25), o["s"], _font(SANS, 13 * k), o["fg"])
        d.rectangle((W * 0.1, H * 0.90, W * 0.9, H * 0.905), fill=o["fg"])
    elif kind == "screen":
        d.rectangle((0, 0, W, H), fill="#eef1f4")
        d.rectangle((0, 0, W, 14 * k), fill="#3f5873")
        for i in range(9):
            d.rectangle((60 * k, (26 + 13 * i) * k, (60 + int(rng.integers(70, 180))) * k, (31 + 13 * i) * k), fill="#8f9aa5")
        d.rectangle((8 * k, 24 * k, 48 * k, H - 10 * k), fill="#cdd7e0")
    return im.resize((w, h), Image.LANCZOS)


def draw(sheet, layer, save, lin):
    im = Image.new("RGB", (N, N), "#808080")
    at = _pack(sheet)
    for name, (w, h, kind, o) in sheet.items():
        im.paste(_draw(w, h, kind, o), at[name][:2])
    a = np.asarray(im, np.float32) / 255
    a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    save(layer, a * 0.5, np.full((N, N), 0.5, np.float32), level=False)
