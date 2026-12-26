"""Draws the pictures the corner adds: python -X utf8 blender/interiors/student_union/corner/art.py [layer ...]
Everything is made here, from seeded noise and lettering in open fonts (credits/interiors.md). They run on this PC, where the fonts are.
The same places are used by the builder through PLACE, so this file also loads without fonts or pictures."""
import math
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")))
    __package__ = "interiors.student_union.corner"
    import interiors.student_union.corner  # noqa: F401
from ...kit import signs  # noqa: E402
from . import surf  # noqa: E402,F401
from .shops import ORDER, SHOPS  # noqa: E402

N = 1024
TEX = "C:/texlive/2025/texmf-dist/fonts/"
FONTS = dict(
    slab="opentype/public/alfaslabone/AlphaSlabOne-Regular.otf", cyklop="opentype/public/cyklop/cyklop-regular.otf", punk="opentype/public/punknova/punknova-bold.otf",
    mont="opentype/public/montserrat/Montserrat-Black.otf", mont2="opentype/public/montserrat/Montserrat-Bold.otf", code="opentype/public/cascadia-code/CascadiaCode-Bold.otf",
    code2="opentype/public/cascadia-code/CascadiaCode-SemiBold.otf", playfair="opentype/public/playfair/PlayfairDisplay-Black.otf", arvo="truetype/public/arvo/Arvo-Bold.ttf",
    lobster="opentype/impallari/lobster2/LobsterTwo-Bold.otf", comic="opentype/rozynski/comicneue/ComicNeue-Bold.otf", comforta="truetype/aajohan/comfortaa/Comfortaa-Bold.ttf",
    comforta2="truetype/aajohan/comfortaa/Comfortaa-Bold.ttf", josefin="truetype/public/josefin/JosefinSans-Bold.ttf", josefin2="truetype/public/josefin/JosefinSans-Bold.ttf",
    archivo="opentype/public/archivo/Archiv0-Bold.otf", archivo2="opentype/public/archivo/Archiv0-Bold.otf", lexend="truetype/public/lexend/LexendDeca-Regular.ttf",
    cuprum="truetype/public/cuprum/Cuprum-Bold.ttf", chivo="opentype/public/chivo/Chivo-Bold.otf", chivox="opentype/public/chivo/Chivo-Black.otf")

# ---------------------------------------------------------------------------------------------- places on the sheets
SIGN_H, PANEL_H = 152, 356
for _i, _s in enumerate(ORDER):
    _n, _y = _i // 2 + 1, 512 * (_i % 2)
    signs.PLACE["sign." + _s] = ("sign%d" % _n, (0, _y, N, SIGN_H))
    for _k in range(3):
        signs.PLACE["menu.%s.%d" % (_s, _k)] = ("board%d" % _n, (_k * 341, _y + SIGN_H + 2, 341, PANEL_H))

# Papers, labels and posters. (w, h, ground, [(text, font, size, colour)...], options)
P = "#f4f0e4"
NOTES1 = {
    "p.couch": (170, 240, "#f2c84b", [("FREE", "chivox", 46, "#22201c"), ("COUCH", "chivox", 46, "#22201c"), ("minor history", "comic", 20, "#22201c"), ("you carry it", "comic", 20, "#22201c")], "tabs"),
    "p.airpod": (170, 240, P, [("LOST", "chivox", 50, "#b3262c"), ("one earbud", "mont2", 21, "#222222"), ("(left)", "mont2", 21, "#222222"), ("it knows", "comic", 20, "#444444"), ("what it did", "comic", 20, "#444444")], "tabs"),
    "p.nap": (170, 240, "#2b4a7d", [("INTRA-", "slab", 30, "#ffe7b0"), ("MURAL", "slab", 30, "#ffe7b0"), ("NAPPING", "slab", 30, "#ffffff"), ("tryouts daily", "lexend", 17, "#ffffff"), ("wake us", "lexend", 17, "#ffffff")], "moon"),
    "p.mic": (170, 240, "#8a2f5a", [("OPEN MIC", "lobster", 38, "#ffe9d0"), ("NIGHT", "lobster", 38, "#ffe9d0"), ("mic is open", "comforta", 15, "#ffd0de"), ("are you?", "comforta", 15, "#ffd0de")], "bars"),
    "p.room": (170, 240, "#dfeee6", [("ROOMMATE", "mont", 24, "#1f4f45"), ("WANTED", "mont", 24, "#1f4f45"), ("must accept:", "comic", 18, "#333333"), ("one (1) shelf", "comic", 18, "#333333"), ("fridge politics", "comic", 18, "#333333")], "tabs"),
    "p.study": (170, 240, "#e7643f", [("STUDY", "archivo", 40, "#fff6e4"), ("GROUP", "archivo", 40, "#fff6e4"), ("we mostly eat", "lexend", 17, "#fff6e4"), ("bring chips", "lexend", 17, "#fff6e4")], "dots"),
    "s.landfill": (200, 74, "#3a3c3e", [("LANDFILL", "chivox", 29, "#ffffff"), ("sorry", "chivo", 14, "#c8cacc")], ""),
    "s.recycle": (200, 74, "#1f5f9e", [("RECYCLING", "chivox", 29, "#ffffff"), ("empty it first", "chivo", 14, "#d6e6f5")], ""),
    "s.compost": (200, 74, "#3f8a3c", [("COMPOST", "chivox", 29, "#ffffff"), ("food, napkins, hope", "chivo", 14, "#dff0da")], ""),
    "s.trays": (200, 74, "#c96f1c", [("TRAYS HERE", "chivox", 27, "#ffffff"), ("stack them. please.", "chivo", 14, "#fff0dd")], ""),
    "s.order": (200, 74, "#f4f1e8", [("ORDER HERE", "chivox", 27, "#22262a")], "down"),
    "s.pickup": (200, 74, "#22262a", [("PICK UP", "chivox", 30, "#ffd35a")], "down"),
    "s.line": (200, 74, "#b3262c", [("LINE STARTS HERE", "chivox", 19, "#ffffff"), ("no it doesn't. further back.", "chivo", 13, "#ffdede")], ""),
    "s.wait": (200, 74, "#e0b13f", [("40 MIN FROM HERE", "chivox", 19, "#26321f"), ("(it says that everywhere)", "chivo", 13, "#26321f")], ""),
    "n.micro": (170, 128, "#fffdf4", [("NO FISH.", "comic", 31, "#b3262c"), ("we know it's you", "comic", 17, "#22262a"), ("we all know", "comic", 17, "#22262a")], "tape"),
    "n.outlet": (170, 128, "#fff27a", [("this outlet is", "comic", 19, "#22262a"), ("the good one", "comic", 23, "#22262a"), ("share it", "comic", 19, "#22262a")], ""),
    "n.cover": (170, 128, "#fffdf4", [("COVER", "comic", 33, "#1f4f86"), ("your soup", "comic", 22, "#1f4f86"), ("- everyone", "comic", 15, "#22262a")], "tape"),
    "n.shake": (170, 128, "#fffdf4", [("SHAKE MACHINE", "comic", 19, "#22262a"), ("is resting", "comic", 26, "#b3262c"), ("since March", "comic", 17, "#22262a")], "tape"),
    "n.save": (170, 128, "#ffffff", [("NO SAVING", "mont", 21, "#b3262c"), ("TABLES 11-2", "mont", 21, "#b3262c"), ("a hoodie is not", "comic", 14, "#22262a"), ("a person", "comic", 14, "#22262a")], ""),
    "n.tips": (170, 128, "#c79a62", [("TIPS", "comic", 38, "#2b1d10"), ("cats   vs   dogs", "comic", 19, "#2b1d10")], ""),
    "l.wet": (110, 210, "#f0c21c", [("CAUTION", "chivox", 21, "#1a1a1a"), ("", "chivox", 80, "#1a1a1a"), ("WET", "chivox", 25, "#1a1a1a"), ("FLOOR", "chivox", 25, "#1a1a1a")], "slip"),
    "l.sanitizer": (110, 70, "#e9f2f5", [("HAND", "mont", 15, "#1d6f8f"), ("SANITIZER", "mont", 15, "#1d6f8f")], ""),
    "l.grade": (110, 140, "#ffffff", [("HEALTH", "arvo", 14, "#1f4f86"), ("PASS", "arvo", 31, "#2f7a3a"), ("barely looked", "arvo", 10, "#444444")], "frame"),
    "l.fire": (90, 140, "#b81f1f", [("FIRE", "chivox", 25, "#ffffff"), ("EXTIN-", "chivo", 17, "#ffffff"), ("GUISHER", "chivo", 17, "#ffffff")], ""),
    "l.max": (150, 70, "#1f2a33", [("MAX OCCUPANCY 612", "chivo", 13, "#ffffff"), ("chairs do not count", "chivo", 11, "#c8d0d6")], ""),
    "l.staff": (150, 70, "#1f2a33", [("EMPLOYEES ONLY", "chivo", 15, "#ffffff"), ("and one raccoon, once", "chivo", 11, "#c8d0d6")], ""),
    "l.clock": (128, 128, "#d9d7cf", [], "clock"),
    "l.drinks": (150, 210, "#20262b", [], "drinks"),
    "l.tray": (200, 140, "#e9dcc0", [("UNION SQUARE", "slab", 15, "#a8432a"), ("please return this tray", "arvo", 11, "#6b4a2a"), ("it has a family", "arvo", 11, "#6b4a2a")], "checks"),
}
NOTES2 = {
    "d.status": (300, 200, "#101820", [], "status"), "d.pos": (200, 140, "#eef2f4", [], "pos"), "d.promo1": (300, 200, "#a8432a", [("2 TACOS", "slab", 44, "#fdeecb"), ("= 1 LUNCH", "slab", 34, "#fdeecb"), ("(math department approved)", "lexend", 15, "#ffd9b0")], "dots"),
    "d.promo2": (300, 200, "#17306b", [("404 COMBO", "code", 38, "#7de3f4"), ("burger + fries + ?", "code2", 20, "#ffffff"), ("NEW", "code", 26, "#ffd35a")], ""),
    "d.essay": (200, 128, "#ffffff", [], "essay"), "d.sheet": (200, 128, "#ffffff", [], "sheet"), "d.codes": (200, 128, "#1c1f26", [], "code"), "d.video": (200, 128, "#1a2430", [], "video"),
    "d.phone": (64, 128, "#f0f2f5", [], "phone"),
    "b.chem": (120, 160, "#2f6f7a", [("ORGANIC", "mont", 20, "#ffffff"), ("CHEMISTRY", "mont", 17, "#ffffff"), ("vol. 1 of tears", "lexend", 11, "#d9eef0")], "stripe"),
    "b.econ": (120, 160, "#8c3b2e", [("ECONOMICS", "mont", 17, "#fff4df"), ("of a $19", "arvo", 14, "#fff4df"), ("sandwich", "arvo", 14, "#fff4df")], "stripe"),
    "b.calc": (120, 160, "#e0b13f", [("CALCULUS", "mont", 18, "#22262a"), ("late edition", "lexend", 12, "#22262a")], "stripe"),
    "b.note": (120, 160, "#fbfaf4", [], "lined"),
    "w.map": (360, 256, "#f4f0e4", [], "map"),
    "w.square": (420, 74, "#22313f", [("UNION SQUARE", "mont", 44, "#f3d9a2")], ""),
    "w.welcome": (420, 74, "#b3262c", [("FOOD THIS WAY", "mont", 40, "#fff4df")], "arrow"),
    "w.guide": (244, 420, "#22313f", [], "guide"),
    **{"cup." + s: (100, 64, SHOPS[s]["bg"], [(SHOPS[s]["name"] if len(SHOPS[s]["name"]) < 11 else SHOPS[s]["name"].split(" ")[0 if s in ("bento", "wok") else -1], SHOPS[s]["font"], 15, SHOPS[s]["ink"])], "") for s in ORDER},
}
MARKS = ["scuff1", "scuff2", "scuff3", "arc1", "arc2", "gum", "spill", "ring", "staples", "tape", "steps", "drips", "crumbs", "sauce", "grime", "ceilstain"]


def _pack(sheet):
    """Lowest free place first, tallest pieces first (a skyline)."""
    top, at = [0] * (N // 2), {}                            # height used, per 2 px column
    for name, (w, h, *_) in sorted(sheet.items(), key=lambda q: (-q[1][1], -q[1][0], q[0])):
        c = (w + 1) // 2
        y, x = min((max(top[i:i + c]), i) for i in range(N // 2 - c + 1))
        if y + h > N:
            raise ValueError("no room for %s on the sheet" % name)
        top[x:x + c] = [y + h] * c
        at[name] = (2 * x, y, w, h)
    return at


_a1, _a2 = _pack(NOTES1), _pack(NOTES2)
for _k, _v in _a1.items():
    signs.PLACE[_k] = ("note1", _v)
for _k, _v in _a2.items():
    signs.PLACE[_k] = ("screen2" if _k[:2] == "d." else "note2", _v)
for _i, _m in enumerate(MARKS):
    signs.PLACE["m." + _m] = ("wet" if _m == "spill" else "mark", (256 * (_i % 4) + 2, 256 * (_i // 4) + 2, 252, 252))


# ------------------------------------------------------------------------------------------------------- lettering
def font(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(TEX + FONTS[name], max(4, int(round(size))))


def mid(d, x, y, t, f, fill, width=None, anchor="mm"):
    """Text at a point, made smaller until it fits in `width`."""
    name, size = f
    while True:
        ft = font(name, size)
        if width is None or d.textlength(t, font=ft) <= width or size < 6:
            break
        size *= 0.95
    d.text((x, y), t, font=ft, fill=fill, anchor=anchor)
    return d.textlength(t, font=ft)


def shop(s):
    """1024 x 512: the sign on top, three menu panels below."""
    from PIL import Image, ImageDraw
    o, k = SHOPS[s], 3
    im = Image.new("RGB", (N * k, 512 * k), o["paper"])
    d = ImageDraw.Draw(im)
    W, H = N * k, SIGN_H * k
    d.rectangle((0, 0, W, H), fill=o["bg"])
    emblem(d, s, o, k)
    x0, x1 = 190 * k, W - 30 * k
    mid(d, (x0 + x1) / 2, H * 0.44, o["name"], (o["font"], 92 * k), o["ink"], x1 - x0)
    mid(d, (x0 + x1) / 2, H * 0.86, o["tag"], (o["menu"], 21 * k), o["acc"] if s not in ("taco", "burger", "chicken", "subs", "boba", "poke") else o["ink"], x1 - x0)
    for i, (title, rows, foot) in enumerate(o["panels"]):
        x, y = i * 341 * k, (SIGN_H + 2) * k
        w, h = 339 * k, PANEL_H * k
        if s == "burger":                                   # a browser window
            d.rectangle((x, y, x + w, y + 20 * k), fill="#2b4486")
            for c, q in enumerate(("#ff6b5e", "#ffd35a", "#5fd07a")):
                d.ellipse((x + (8 + 15 * c) * k, y + 5 * k, x + (18 + 15 * c) * k, y + 15 * k), fill=q)
        elif s == "bento":                                  # bulbs round a poster
            for j in range(22):
                for yy in (6, PANEL_H - 6):
                    d.ellipse((x + (4 + 15.4 * j) * k, y + (yy - 4) * k, x + (12 + 15.4 * j) * k, y + (yy + 4) * k), fill="#e8b64a")
        elif s == "subs":                                   # a ruler along the edge
            for j in range(52):
                d.line((x + 6.5 * j * k, y, x + 6.5 * j * k, y + (18 if j % 8 == 0 else 11 if j % 4 == 0 else 6) * k), fill="#e0b13f", width=k)
        elif s in ("coffee",):
            d.rectangle((x + 5 * k, y + 5 * k, x + w - 5 * k, y + h - 5 * k), outline="#8d6b46", width=4 * k)
        else:
            d.rectangle((x, y, x + w, y + 8 * k), fill=o["acc"])
        mid(d, x + w / 2, y + 44 * k, title, (o["font"] if s not in ("punk",) else "chivox", 38 * k), {"burger": "#ffffff", "coffee": "#ffffff", "taco": "#f0b44c", "bento": "#f3cf7a", "boba": "#ffb4c4", "poke": "#ff9c82", "subs": "#ffc27a"}.get(s, o["acc"]), w - 30 * k)
        step = min(50, 232 / len(rows))
        for j, (dish, price) in enumerate(rows):
            yy = y + (86 + step * (j + 0.35)) * k
            room = w - (34 if not price else 104) * k
            mid(d, x + 18 * k, yy, dish, (o["menu"], 25 * k), o["text"], room, "lm")
            if price:
                mid(d, x + w - 16 * k, yy, price, (o["menu"], 25 * k), "#ffd98a" if s != "burger" else "#5fe08a", 74 * k, "rm")
            if s in ("boba", "bento", "wok"):
                d.line((x + 18 * k, yy + step * 0.46 * k, x + w - 16 * k, yy + step * 0.46 * k), fill={"boba": "#5b4678", "bento": "#4a3a34"}.get(s, "#28595a"), width=k)
        mid(d, x + w / 2, y + h - 21 * k, foot, (o["menu"], 17 * k), o["text"], w - 24 * k)
        if i:
            d.rectangle((x - 2 * k, y, x, y + h), fill="#0c0d0e")
    return im.resize((N, 512), Image.LANCZOS)


def emblem(d, s, o, k):
    """A small drawing left of the name."""
    c = lambda x, y, r, f, **q: d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=f, **q)
    X, Y, a, i = 100, 76, o["acc"], o["ink"]
    if s == "taco":                                         # a bell that is a taco
        c(X, Y, 62, a)
        d.pieslice(((X - 46) * k, (Y - 46) * k, (X + 46) * k, (Y + 50) * k), 180, 360, fill="#f0b44c")
        d.rectangle(((X - 50) * k, Y * k, (X + 50) * k, (Y + 8) * k), fill="#4f8f3a")
        d.rectangle(((X - 46) * k, (Y + 7) * k, (X + 46) * k, (Y + 15) * k), fill="#c9402b")
        c(X, Y + 26, 11, "#f0b44c")
    elif s == "wok":
        c(X, Y, 62, i)
        d.pieslice(((X - 48) * k, (Y - 44) * k, (X + 48) * k, (Y + 40) * k), 0, 180, fill="#26201c")
        d.polygon([((X + q[0]) * k, (Y + q[1]) * k) for q in ((-6, -14), (20, -34), (12, -42), (44, -46), (38, -16), (30, -25), (4, -6))], fill=a)
    elif s == "halal":                                      # a shed
        d.polygon([((X + q[0]) * k, (Y + q[1]) * k) for q in ((-60, -4), (0, -54), (60, -4), (46, -4), (46, 54), (-46, 54), (-46, -4))], fill=a)
        d.rectangle(((X - 20) * k, (Y + 6) * k, (X + 20) * k, (Y + 54) * k), fill=o["bg"])
        d.line(((X - 20) * k, (Y + 6) * k, (X + 20) * k, (Y + 54) * k), fill=a, width=5 * k)
        d.line(((X + 20) * k, (Y + 6) * k, (X - 20) * k, (Y + 54) * k), fill=a, width=5 * k)
    elif s == "chicken":                                    # an envelope with a drumstick
        d.rectangle(((X - 62) * k, (Y - 40) * k, (X + 62) * k, (Y + 44) * k), fill=a)
        d.line(((X - 62) * k, (Y - 40) * k, X * k, (Y + 10) * k, (X + 62) * k, (Y - 40) * k), fill=i, width=6 * k)
        c(X + 24, Y + 14, 22, "#b5651d")
        d.line(((X + 24) * k, (Y + 14) * k, (X - 14) * k, (Y + 32) * k), fill="#fff", width=11 * k)
        c(X - 16, Y + 34, 8, "#ffffff")
    elif s == "burger":
        d.rounded_rectangle(((X - 56) * k, (Y - 50) * k, (X + 56) * k, (Y - 8) * k), 26 * k, fill="#e9a04a")
        d.rectangle(((X - 60) * k, (Y - 4) * k, (X + 60) * k, (Y + 5) * k), fill="#5fc06a")
        for q in range(5):                                  # the patty did not load
            d.rectangle(((X - 56 + 24 * q) * k, (Y + 10) * k, (X - 42 + 24 * q) * k, (Y + 25) * k), outline=i, width=3 * k)
        d.rounded_rectangle(((X - 56) * k, (Y + 30) * k, (X + 56) * k, (Y + 52) * k), 9 * k, fill="#e9a04a")
    elif s == "bento":
        d.rounded_rectangle(((X - 64) * k, (Y - 46) * k, (X + 64) * k, (Y + 46) * k), 8 * k, fill=a)
        for q in range(-3, 5):
            for yy in (-52, 52):
                c(X - 8 + q * 16, Y + yy, 5, i)
        d.rectangle(((X - 54) * k, (Y - 36) * k, (X + 2) * k, (Y + 36) * k), fill="#fff6e0")
        d.rectangle(((X + 8) * k, (Y - 36) * k, (X + 54) * k, (Y - 3) * k), fill="#7fae5a")
        d.rectangle(((X + 8) * k, (Y + 3) * k, (X + 54) * k, (Y + 36) * k), fill="#ef8f5a")
        c(X - 26, Y, 12, a)
    elif s == "coffee":                                     # a cup with a grade
        c(X, Y, 62, i)
        d.polygon([((X + q[0]) * k, (Y + q[1]) * k) for q in ((-32, -38), (32, -38), (23, 46), (-23, 46))], fill=a)
        d.rectangle(((X - 36) * k, (Y - 46) * k, (X + 36) * k, (Y - 34) * k), fill=o["bg"])
        mid(d, X * k, Y * k, "C+", ("comic", 38 * k), "#b3262c")
    elif s == "boba":
        c(X, Y, 62, i)
        d.polygon([((X + q[0]) * k, (Y + q[1]) * k) for q in ((-32, -28), (32, -28), (24, 48), (-24, 48))], fill="#d9b48c")
        d.line(((X + 6) * k, (Y + 30) * k, (X + 20) * k, (Y - 56) * k), fill=a, width=9 * k)
        for q, r in ((-14, 40), (0, 42), (13, 40), (-8, 30), (7, 31)):
            c(X + q, Y + r, 6.5, "#2b1712")
    elif s == "poke":                                       # a snail whose shell is a bowl
        c(X + 6, Y - 6, 44, a)
        for r in (32, 20, 9):
            d.arc(((X + 6 - r) * k, (Y - 6 - r) * k, (X + 6 + r) * k, (Y - 6 + r) * k), 20, 330, fill=i, width=6 * k)
        d.rounded_rectangle(((X - 66) * k, (Y + 30) * k, (X + 58) * k, (Y + 50) * k), 10 * k, fill=i)
        c(X - 58, Y + 20, 15, i)
        d.line(((X - 60) * k, (Y + 10) * k, (X - 72) * k, (Y - 14) * k), fill=i, width=5 * k)
        c(X - 56, Y + 17, 3, "#22262a")
    elif s == "subs":                                       # a street plate
        d.rounded_rectangle(((X - 76) * k, (Y - 42) * k, (X + 76) * k, (Y + 42) * k), 10 * k, fill=a, outline="#ffffff", width=5 * k)
        mid(d, X * k, Y * k, "NO. 6½", ("archivo", 50 * k), "#ffffff", 128 * k)


def note(w, h, bg, lines, how, name):
    from PIL import Image, ImageDraw
    import numpy as np
    k = 3
    im = Image.new("RGB", (w * k, h * k), bg)
    d = ImageDraw.Draw(im)
    W, H = w * k, h * k
    rng = np.random.default_rng(sum(ord(c) * (i + 3) for i, c in enumerate(name)))
    R = lambda a, b: float(rng.uniform(a, b))
    top, low = 0, H
    if how == "tabs":                                       # tear-off strips, some gone
        low = H - 46 * k
        for i in range(7):
            x = W * i / 7
            d.line((x, low, x, H), fill="#777777", width=k)
            if rng.random() < 0.45:
                d.rectangle((x + k, low + 3 * k, x + W / 7, H), fill="#c9c2b2")
            else:
                for j in range(4):
                    d.line((x + (4 + 4 * j) * k, low + 9 * k, x + (4 + 4 * j) * k, H - 8 * k), fill="#555555", width=k)
    elif how == "moon":
        d.ellipse((W * 0.58, H * 0.68, W * 0.92, H * 0.92), fill="#ffe7b0")
        d.ellipse((W * 0.50, H * 0.65, W * 0.83, H * 0.88), fill=bg)
        low = H * 0.72
    elif how == "bars":
        for i in range(13):
            q = R(0.05, 0.26) * H
            d.rectangle((W * (0.06 + 0.07 * i), H * 0.94 - q, W * (0.105 + 0.07 * i), H * 0.94), fill="#ff9fb8")
        low = H * 0.68
    elif how == "dots":
        for i in range(26):
            x, y, r = R(0, W), R(H * 0.8, H), R(2, 6) * k
            d.ellipse((x - r, y - r, x + r, y + r), fill=["#ffd35a", "#ffffff", "#22262a"][i % 3])
        low = H * 0.8
    elif how == "down":
        d.polygon([(W * 0.42, H * 0.74), (W * 0.58, H * 0.74), (W * 0.5, H * 0.95)], fill=lines[0][3])
        low = H * 0.74
    elif how == "tape":
        for x in (0.18, 0.74):
            d.rectangle((W * x, 0, W * (x + 0.1), 10 * k), fill="#d8cfa8")
        top = 8 * k
    elif how == "frame":
        d.rectangle((4 * k, 4 * k, W - 4 * k, H - 4 * k), outline="#1f4f86", width=3 * k)
    elif how == "checks":
        for i in range(10):
            for j in range(7):
                if (i + j) % 2 and (j in (0, 6) or i in (0, 9)):
                    d.rectangle((W * i / 10, H * j / 7, W * (i + 1) / 10, H * (j + 1) / 7), fill="#a8432a")
    elif how == "stripe":
        d.rectangle((0, 0, 9 * k, H), fill="#22262a")
        d.rectangle((0, H * 0.72, W, H * 0.76), fill="#ffffff")
        low = H * 0.7
    elif how == "arrow":
        W0 = W
        W = W * 0.84
        d.polygon([(W0 * 0.86, H * 0.25), (W0 * 0.97, H * 0.5), (W0 * 0.86, H * 0.75)], fill="#fff4df")
    elif how == "clock":
        c = (W / 2, H / 2)
        d.ellipse((2 * k, 2 * k, W - 2 * k, H - 2 * k), fill="#22262a")
        d.ellipse((9 * k, 9 * k, W - 9 * k, H - 9 * k), fill="#fbfaf4")
        for i in range(12):
            a = math.radians(i * 30)
            mid(d, c[0] + math.sin(a) * W * 0.34, c[1] - math.cos(a) * W * 0.34, str(i or 12), ("lexend", 13 * k), "#22262a")
        for a, L, q in ((math.radians(105), 0.20, 5), (math.radians(180), 0.31, 3)):          # half past three
            d.line((*c, c[0] + math.sin(a) * W * L, c[1] - math.cos(a) * W * L), fill="#22262a", width=q * k)
        d.ellipse((c[0] - 4 * k, c[1] - 4 * k, c[0] + 4 * k, c[1] + 4 * k), fill="#b3262c")
    elif how == "drinks":
        d.rectangle((0, 0, W, H * 0.3), fill="#b3262c")
        mid(d, W / 2, H * 0.15, "FIZZ", ("slab", 34 * k), "#ffffff")
        for i, (t, c) in enumerate((("Brown", "#4a2413"), ("Diet", "#8d8f91"), ("Clear", "#4aa05a"), ("Orange", "#e8862a"), ("Red", "#c4303a"), ("Water", "#4aa3d6"))):
            x = W * (0.06 + 0.31 * (i % 3))
            y = H * (0.36 + 0.31 * (i // 3))
            d.rounded_rectangle((x, y, x + W * 0.26, y + H * 0.26), 5 * k, fill=c)
            mid(d, x + W * 0.13, y + H * 0.13, t, ("chivox", 12 * k), "#ffffff", W * 0.24)
    elif how == "status":
        d.rectangle((0, 0, W, 34 * k), fill="#1f8a86")
        mid(d, W * 0.25, 17 * k, "COOKING", ("chivox", 19 * k), "#ffffff")
        mid(d, W * 0.75, 17 * k, "READY", ("chivox", 19 * k), "#ffffff")
        d.line((W / 2, 0, W / 2, H), fill="#33414c", width=2 * k)
        for i, t in enumerate(("412", "413", "409", "415", "Kevin?", "417", "402", "408", "404", "")):
            mid(d, W * (0.13 + 0.24 * (i % 2) if i < 6 else 0.75), (62 + (44 * (i // 2) if i < 6 else 36 * (i - 6))) * k, t, ("chivox", (22 if i < 6 else 30) * k), "#c8d6de" if i < 6 else "#7df0a0")
    elif how == "pos":
        for i in range(12):
            d.rounded_rectangle((W * (0.03 + 0.155 * (i % 4)), H * (0.05 + 0.31 * (i // 4)), W * (0.17 + 0.155 * (i % 4)), H * (0.32 + 0.31 * (i // 4))), 4 * k, fill=["#e8862a", "#3f8a3c", "#2f6f9e", "#b3262c", "#8a6bb0"][int(rng.integers(5))])
        d.rectangle((W * 0.67, 0, W, H), fill="#ffffff")
        for i in range(7):
            d.line((W * 0.70, H * (0.10 + 0.09 * i), W * R(0.82, 0.95), H * (0.10 + 0.09 * i)), fill="#555555", width=2 * k)
        d.rectangle((W * 0.69, H * 0.8, W * 0.98, H * 0.95), fill="#3f8a3c")
    elif how == "essay":
        d.rectangle((0, 0, W, 14 * k), fill="#dfe5ee")
        mid(d, W / 2, 26 * k, "Essay_FINAL_final(7)", ("arvo", 10 * k), "#222222")
        for i in range(5):
            d.line((26 * k, (40 + 9 * i) * k, (W - 26 * k if i < 4 else W * 0.4), (40 + 9 * i) * k), fill="#8a8f94", width=2 * k)
        mid(d, W / 2, 106 * k, "words: 212 / 2000", ("lexend", 9 * k), "#b3262c")
    elif how == "sheet":
        d.rectangle((0, 0, W, 12 * k), fill="#2f7a4a")
        for i in range(9):
            d.line((0, (12 + 13 * i) * k, W, (12 + 13 * i) * k), fill="#c9cfd4", width=k)
        for i in range(7):
            d.line((W * i / 7, 12 * k, W * i / 7, H), fill="#c9cfd4", width=k)
        for i in range(34):
            x, y = int(rng.integers(7)), int(rng.integers(8))
            d.rectangle((W * x / 7 + 4 * k, (17 + 13 * y) * k, W * x / 7 + R(10, 24) * k, (20 + 13 * y) * k), fill="#4a5560")
    elif how == "code":
        for i in range(13):
            x = (6 + 9 * int(rng.integers(0, 4))) * k
            for j in range(int(rng.integers(1, 5))):
                L = R(8, 34) * k
                d.rectangle((x, (8 + 9 * i) * k, x + L, (12 + 9 * i) * k), fill=["#7de3f4", "#ffd35a", "#c8d6de", "#ef8fb0", "#8fe08a"][int(rng.integers(5))])
                x += L + 4 * k
    elif how == "video":
        d.rectangle((0, H * 0.55, W, H), fill="#3f6b3a")
        d.ellipse((W * 0.62, H * 0.12, W * 0.78, H * 0.37), fill="#ffd35a")
        d.polygon([(W * 0.44, H * 0.35), (W * 0.44, H * 0.65), (W * 0.60, H * 0.5)], fill="#ffffff")
        d.rectangle((0, H * 0.93, W * 0.72, H * 0.97), fill="#b3262c")
    elif how == "phone":
        d.rectangle((0, 0, W, 14 * k), fill="#2f6f9e")
        for i in range(7):
            s = i % 3 != 1
            d.rounded_rectangle((W * (0.06 if s else 0.36), (20 + 15 * i) * k, W * (0.64 if s else 0.94), (31 + 15 * i) * k), 5 * k, fill="#d5dbe1" if s else "#5fb3f0")
    elif how == "lined":
        for i in range(14):
            d.line((0, (16 + 10 * i) * k, W, (16 + 10 * i) * k), fill="#a9c3dc", width=k)
        d.line((20 * k, 0, 20 * k, H), fill="#e08a8a", width=k)
        for i in range(9):
            d.line((25 * k, (13 + 10 * i) * k, R(60, 112) * k, (12 + 10 * i) * k), fill="#2a3f7a", width=int(1.6 * k))
        d.ellipse((60 * k, 112 * k, 92 * k, 140 * k), outline="#2a3f7a", width=2 * k)
    elif how == "map":
        mid(d, W / 2, 20 * k, "YOU ARE HERE (hungry)", ("mont", 19 * k), "#22313f")
        d.rectangle((20 * k, 40 * k, W - 20 * k, H - 18 * k), outline="#22313f", width=3 * k)
        for i, s in enumerate(["taco", "wok", "halal", "chicken", "burger", "bento"]):
            x = (26 + 52 * i) * k
            d.rectangle((x, 46 * k, x + 48 * k, 86 * k), fill=SHOPS[s]["bg"])
            mid(d, x + 24 * k, 66 * k, SHOPS[s]["name"].split(" ")[0 if s not in ("halal", "chicken") else 1], ("chivox", 12 * k), SHOPS[s]["ink"], 44 * k)
        for i in range(60):
            x, y = R(40, W / k - 40) * k, R(110, H / k - 50) * k
            d.ellipse((x, y, x + 9 * k, y + 9 * k), outline="#a9a08c", width=k)
        d.arc((-W, H * 0.80, W * 2, H * 2.2), 180, 360, fill="#4aa3d6", width=5 * k)
        d.ellipse((W * 0.70, H * 0.62, W * 0.74, H * 0.67), fill="#b3262c")
    elif how == "guide":
        mid(d, W / 2, 28 * k, "UNION SQUARE", ("mont", 26 * k), "#f3d9a2")
        for i, s in enumerate(ORDER):
            y = (56 + 35 * i) * k
            d.rectangle((14 * k, y, W - 14 * k, y + 31 * k), fill=SHOPS[s]["bg"])
            mid(d, 24 * k, y + 16 * k, SHOPS[s]["name"], (SHOPS[s]["font"], 20 * k), SHOPS[s]["ink"], 148 * k, "lm")
            mid(d, W - 22 * k, y + 16 * k, ["ding", "sample", "line", "25 min", "???", "drama", "typo", "3.7", "soon", "ruler"][i], ("lexend", 12 * k), "#ffffff", 60 * k, "rm")
    if lines:
        tot = sum(q[2] for q in lines) * 1.18 * k
        room = low - top
        f = min(1.0, room / (tot + 6 * k))
        y = top + (room - tot * f) / 2
        for t, fn, size, col in lines:
            q = size * 1.18 * k * f
            mid(d, W / 2, y + q / 2, t, (fn, size * k * f), col, W * 0.92)
            y += q
    if how == "slip":                                       # a person losing a shoe
        L = lambda *q: d.line([(W * x, H * y) for x, y in q], fill="#1a1a1a", width=8 * k, joint="curve")
        d.ellipse((W * 0.28, H * 0.20, W * 0.42, H * 0.275), fill="#1a1a1a")
        L((0.40, 0.29), (0.52, 0.42), (0.74, 0.36))
        L((0.52, 0.42), (0.80, 0.50))
        L((0.42, 0.31), (0.20, 0.36), (0.16, 0.28))
        L((0.42, 0.31), (0.64, 0.25))
    return im.resize((w, h), Image.LANCZOS)


def linear(im):
    import numpy as np
    a = np.asarray(im, np.float32) / 255
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def menu(i):
    from PIL import Image
    im = Image.new("RGB", (N, N))
    for j, s in enumerate(ORDER[2 * i:2 * i + 2]):
        im.paste(shop(s), (0, 512 * j))
    X.save("menu%d" % (i + 1), linear(im) * 0.5, flat(), level=False)


def notes(which, sheet, at):
    from PIL import Image
    im = Image.new("RGB", (N, N), "#808080")
    for name, (w, h, bg, lines, how) in sheet.items():
        im.paste(note(w, h, bg, lines, how, name), at[name][:2])
    X.save(which, linear(im) * 0.5, flat(), level=False)


def flat():
    import numpy as np
    return np.full((N, N), 0.5, np.float32)


# --------------------------------------------------------------------------------------------------------- textures
def ceiltile():
    """Mineral fibre tiles 60 x 60 cm in a white T-bar, finer than the shared one, two tiles sagging, one replaced."""
    import numpy as np
    y, x = np.mgrid[0:N, 0:N] + 0.5
    d = np.minimum(np.minimum(np.mod(x, 512), 512 - np.mod(x, 512)), np.minimum(np.mod(y, 512), 512 - np.mod(y, 512)))
    bar = X.smooth(10.0 - d, -0.7, 0.7)
    gap = np.exp(-((d - 12.5) / 1.6) ** 2)
    pin = X.smooth(X.noise(721, 0.4, 60, 330), 1.55, 2.2)
    big = X.smooth(X.noise(722, 1.0, 24, 90), 1.75, 2.3)
    f = X.noise(723, 1.0, 20, 500)
    t = np.array([1.0, 0.985, 0.955, 1.01])[(y // 512).astype(int) * 2 + (x // 512).astype(int)]
    lum = (t * (1 + 0.018 * f - 0.24 * pin - 0.3 * big)) * (1 - bar) + 1.05 * bar - 0.34 * gap
    X.save("ceiltile", X.grey(0.5 * lum), 0.45 - 0.2 * pin * (1 - bar) - 0.15 * big + 0.15 * bar - 0.2 * gap)


def quarry():
    """Red-brown kitchen floor tiles of 15 cm with dark joints."""
    import numpy as np
    rng = np.random.default_rng(731)
    y, x = np.mgrid[0:N, 0:N] + 0.5
    c = (y // 128).astype(int) * 8 + (x // 128).astype(int)
    d = np.minimum(np.minimum(np.mod(x, 128), 128 - np.mod(x, 128)), np.minimum(np.mod(y, 128), 128 - np.mod(y, 128)))
    j = X.smooth(4.0 - d, -0.8, 0.8)
    f, g = X.noise(732, 1.5, 4, 300), X.noise(733, 2.2, 1, 12)
    lum = (1 + rng.normal(0, 0.09, 64)[c] + 0.05 * f - 0.08 * np.clip(g, 0, 3)) * (1 - j) + 0.42 * j
    X.save("quarry", X.grey(0.5 * lum), 0.6 - 0.35 * j + 0.03 * f)


def subway():
    """White wall tile 7.5 x 15 cm, half overlapped, with a soft edge and a little age in the joints."""
    import numpy as np
    rng = np.random.default_rng(741)
    y, x = np.mgrid[0:N, 0:N] + 0.5
    r = (y // 64).astype(int)
    xs = np.mod(x + (r % 2) * 64, N)
    c = r * 8 + (xs // 128).astype(int)
    d = np.minimum(np.minimum(np.mod(xs, 128), 128 - np.mod(xs, 128)), np.minimum(np.mod(y, 64), 64 - np.mod(y, 64)))
    j = X.smooth(2.0 - d, -0.7, 0.7)
    edge = X.smooth(7 - d, 0, 5)
    g = X.noise(742, 1.8, 2, 40)
    lum = (1 + rng.normal(0, 0.022, 128)[c] - 0.05 * edge) * (1 - j) + (0.62 + 0.09 * g) * j
    X.save("subway", X.grey(0.5 * lum), 0.62 - 0.12 * edge - 0.3 * j)


def corrugated():
    """Roof sheet, waves of 7.5 cm across, with rust where the screws are."""
    import numpy as np
    y, x = np.mgrid[0:N, 0:N] + 0.5
    w = 0.5 + 0.5 * np.cos(2 * np.pi * x / 64)
    f = X.noise(751, 1.4, 2, 200, sy=0.25)
    lum = 0.72 + 0.42 * w + 0.05 * f
    rgb = X.grey(0.5 * lum)
    d = np.hypot(np.mod(x, 128) - 0, np.mod(y, 512) - 256)
    d = np.minimum(d, np.hypot(np.mod(x, 128) - 128, np.mod(y, 512) - 256))
    run = np.exp(-(np.minimum(np.mod(x, 128), 128 - np.mod(x, 128)) / 7) ** 2) * np.clip((np.mod(y, 512) - 256) / 200, 0, 1) * (np.mod(y, 512) < 456)
    rust = np.clip(np.exp(-(d / 11) ** 2) + 0.55 * run * X.smooth(X.noise(752, 1.2, 3, 90), -0.4, 1.2), 0, 1)
    rgb = rgb * (1 - 0.75 * rust[..., None]) + np.array([0.21, 0.085, 0.035]) * 0.75 * rust[..., None]
    X.save("corrugated", rgb, 0.12 + 0.76 * w)


def marks():
    """Sixteen marks of use. Colour with coverage in alpha."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    rgb, al = np.zeros((N, N, 3), np.float32), np.zeros((N, N), np.float32)
    n = 252
    yy, xx = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    r = np.hypot(xx, yy)
    fade = X.smooth(1 - np.maximum(np.abs(xx), np.abs(yy)), 0.0, 0.14)
    for i, name in enumerate(MARKS):
        rng = np.random.default_rng(760 + i)
        big = Image.new("L", (n * 4, n * 4), 0)
        d = ImageDraw.Draw(big)
        R = lambda a, b: float(rng.uniform(a, b)) * n * 4
        g = X.noise(780 + i, 1.7, 3, 120, n=256)[:n, :n]
        col = np.array([0.02, 0.018, 0.016], np.float32)
        a = None
        if name.startswith("scuff"):
            for _ in range([26, 14, 40][i % 3]):
                x, y, q = R(0.15, 0.85), R(0.2, 0.8), float(rng.normal(0.4 * i, 0.5))
                L = R(0.03, 0.22)
                d.line((x, y, x + math.cos(q) * L, y + math.sin(q) * L), fill=int(rng.integers(50, 190)), width=int(rng.integers(3, 16)))
            a = (np.asarray(big.filter(ImageFilter.GaussianBlur(4)).resize((n, n), Image.LANCZOS)) / 255) * X.smooth(g, -1.0, 0.9) * 0.8
        elif name.startswith("arc"):                        # where four chair feet go in and out all day
            for _ in range(20):
                x, y = R(-0.3, 0.3), R(-0.5, -0.1)
                q = R(0.55, 1.05)
                s = float(rng.uniform(40, 70))
                d.arc((n * 2 + x - q, n * 2 + y - q, n * 2 + x + q, n * 2 + y + q), s, s + float(rng.uniform(18, 60)), fill=int(rng.integers(50, 170)), width=int(rng.integers(3, 9)))
            a = np.asarray(big.filter(ImageFilter.GaussianBlur(3)).resize((n, n), Image.LANCZOS)) / 255 * X.smooth(g, -1.2, 1.0) * 0.75
        elif name == "gum":
            for _ in range(13):
                x, y, q = R(0.08, 0.92), R(0.08, 0.92), R(0.008, 0.022)
                d.ellipse((x - q, y - q * float(rng.uniform(0.7, 1)), x + q, y + q), fill=int(rng.integers(130, 235)))
            a = np.asarray(big.filter(ImageFilter.GaussianBlur(3)).resize((n, n), Image.LANCZOS)) / 255 * 0.8
        elif name == "spill":                               # iced coffee, still wet
            e = r + 0.13 * X.noise(790, 2.4, 1, 14, n=256)[:n, :n] + 0.3 * np.abs(yy) * X.smooth(xx, -0.3, 0.6)
            a = X.smooth(0.72 - e, -0.015, 0.02)
            rim = np.exp(-((0.72 - e) / 0.035) ** 2)
            a = a * (0.50 + 0.22 * rim)
            col = np.array([0.10, 0.052, 0.022], np.float32)
        elif name == "ring":
            for q in range(3):
                cx, cy, w = float(rng.uniform(-0.35, 0.35)), float(rng.uniform(-0.35, 0.35)), 0.42
                z = np.exp(-((np.hypot(xx - cx, yy - cy) - w) / 0.028) ** 2) * X.smooth(np.sin(np.arctan2(yy - cy, xx - cx) + q * 2) + 0.4 * g, -0.7, 0.5) * 0.55
                a = z if a is None else np.maximum(a, z)
            col = np.array([0.09, 0.045, 0.018], np.float32)
        elif name == "staples":
            for _ in range(70):
                x, y, q = R(0.06, 0.94), R(0.06, 0.94), float(rng.normal(0, 0.4))
                L = R(0.012, 0.018)
                if rng.random() < 0.4:
                    d.line((x, y, x + math.cos(q) * L * 2, y + math.sin(q) * L * 2), fill=230, width=7)
                else:
                    for s in (0, 2 * L):
                        d.ellipse((x + s * math.cos(q) - 5, y + s * math.sin(q) - 5, x + s * math.cos(q) + 5, y + s * math.sin(q) + 5), fill=220)
            a = np.asarray(big.resize((n, n), Image.LANCZOS)) / 255 * 0.9
        elif name == "tape":                                # what is left of old posters
            for _ in range(12):
                x, y, q = R(0.08, 0.86), R(0.08, 0.86), int(rng.integers(130, 235))
                d.polygon([(x, y), (x + R(0.03, 0.09), y + R(-0.02, 0.02)), (x + R(0.03, 0.08), y + R(0.02, 0.06)), (x + R(-0.01, 0.02), y + R(0.02, 0.05))], fill=q)
            a = np.asarray(big.resize((n, n), Image.LANCZOS)) / 255 * 0.85
            col = np.array([0.60, 0.55, 0.42], np.float32)
        elif name == "steps":                               # someone walked through it
            for q in range(5):
                x, y = (0.30 if q % 2 else 0.62) * n * 4, (0.06 + 0.19 * q) * n * 4
                d.ellipse((x, y, x + 0.09 * n * 4, y + 0.15 * n * 4), fill=190 - 32 * q)
                d.ellipse((x + 0.01 * n * 4, y + 0.155 * n * 4, x + 0.08 * n * 4, y + 0.21 * n * 4), fill=190 - 32 * q)
            a = np.asarray(big.filter(ImageFilter.GaussianBlur(5)).resize((n, n), Image.LANCZOS)) / 255 * X.smooth(g, -1.3, 0.7) * 0.42
            col = np.array([0.08, 0.05, 0.03], np.float32)
        elif name == "drips":
            for _ in range(15):
                x, y, L = R(0.08, 0.92), R(0.05, 0.4), R(0.1, 0.5)
                d.line((x, y, x, y + L), fill=int(rng.integers(50, 150)), width=int(rng.integers(5, 14)))
                d.ellipse((x - 9, y + L - 12, x + 9, y + L + 10), fill=int(rng.integers(90, 170)))
            a = np.asarray(big.filter(ImageFilter.GaussianBlur(4)).resize((n, n), Image.LANCZOS)) / 255 * 0.6
            col = np.array([0.10, 0.05, 0.02], np.float32)
        elif name == "crumbs":
            for _ in range(150):
                x, y = (float(np.clip(rng.normal(0.5, 0.17), 0.04, 0.95)) * n * 4 for _ in range(2))
                q = float(rng.uniform(3, 14))
                d.ellipse((x - q, y - q * 0.8, x + q, y + q * 0.7), fill=int(rng.integers(170, 250)))
            a = np.asarray(big.resize((n, n), Image.LANCZOS)) / 255
            col = np.array([0.36, 0.19, 0.06], np.float32)
        elif name == "sauce":
            for _ in range(16):
                x, y, q = float(rng.normal(0.5, 0.16)) * n * 4, float(rng.normal(0.5, 0.16)) * n * 4, abs(float(rng.normal(0, 0.035))) * n * 4 + 8
                d.ellipse((x - q, y - q, x + q, y + q), fill=int(rng.integers(190, 250)))
            a = np.asarray(big.filter(ImageFilter.GaussianBlur(2)).resize((n, n), Image.LANCZOS)) / 255
            col = np.array([0.30, 0.03, 0.012], np.float32)
        elif name == "grime":                               # dark at the lower edge, gone at the upper: wall feet, counters
            low = X.smooth(yy, -0.75, 1.0)
            a = low ** 1.5 * (0.55 + 0.22 * g) * 0.62
            col = np.array([0.035, 0.028, 0.02], np.float32)
            a = np.clip(a, 0, 0.8) * X.smooth(1 - np.abs(xx), 0, 0.08)
        else:                                               # an old leak above the ceiling
            e = r + 0.10 * X.noise(795, 2.4, 1, 10, n=256)[:n, :n]
            a = X.smooth(0.8 - e, 0, 0.1) * 0.06 + np.exp(-((e - 0.72) / 0.05) ** 2) * 0.24 + np.exp(-((e - 0.45) / 0.03) ** 2) * 0.10
            col = np.array([0.20, 0.135, 0.075], np.float32)
        a = np.clip(a, 0, 1) * (fade if name != "grime" else 1)
        X0, Y0 = 256 * (i % 4) + 2, 256 * (i // 4) + 2
        rgb[256 * (i // 4):256 * (i // 4) + 256, 256 * (i % 4):256 * (i % 4) + 256] = col * 0.5
        al[Y0:Y0 + n, X0:X0 + n] = a
    X.save("marks", rgb, al, level=False)


DRAW = {"ceiltile": ceiltile, "quarry": quarry, "subway": subway, "corrugated": corrugated, "marks": marks,
        "notes1": lambda: notes("notes1", NOTES1, _a1), "notes2": lambda: notes("notes2", NOTES2, _a2), **{"menu%d" % (i + 1): (lambda i=i: menu(i)) for i in range(5)}}
if __name__ == "__main__":
    from ...kit import textures as X
    for q in sys.argv[1:] or list(DRAW):
        DRAW[q]()
        print("drew", q)
