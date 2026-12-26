"""The ten stalls. Each is drawn in its own axes and then set down in the hall: x runs along the counter from the customer's left to the
right, y from the front of the counter into the kitchen, z up from the floor. Nothing here copies a real shop's design."""
import math

import numpy as np

from ...kit.furniture import BLACK, CHROME, DARK, ring, rounded, sheet
from ...kit.mesh import Mesh, rect
from .items import F, KRAFT, PAPER, _bowl, _burger, _cup, _fries
from .shops import SHOPS

STEEL, STEEL_D = ("steel", "#c4c6c8"), ("steel", "#8f9294")
TOE = ("rubber", "#1d1c1b")
TOP = 4.0                                                   # floor to ceiling
SIGN0, SIGN1 = 3.27, 3.86                                   # the sign on the front
MENU0, MENU1 = 2.10, 3.10


class Local:
    """A stall's own axes, and the way back into the building."""

    def __init__(self, B, id, at, yaw, h, w, depth):
        self.B, self.id, self.at, self.yaw, self.h, self.w, self.d = B, id, at, yaw, h, w, depth
        self.m = Mesh()
        self.c, self.s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        self.o = SHOPS[id]

    def p(self, x, y):
        return (self.at[0] + x * self.c - y * self.s, self.at[1] + x * self.s + y * self.c)

    def block(self, x0, y0, x1, y1, lo, hi):
        self.B.block([self.p(*q) for q in rect(x0, y0, x1, y1)], self.h + lo, self.h + hi)

    def stop(self, a, b, lo, hi, clear=False):
        self.B.stop(self.p(*a), self.p(*b), self.h + lo, self.h + hi, clear)

    def prop(self, item, x, y, z=0.0, yaw=0.0, tint=None):
        self.B.prop(item, *self.p(x, y), self.h + z, self.yaw + yaw, tint)

    def light(self, kind, p, lm, k, q=None):
        w = lambda a: (*self.p(a[0], a[1]), self.h + a[2])
        self.B.light(kind, w(p), lm, k, w(q) if q else None)

    def done(self):
        self.B.m.stamp(self.m, (*self.at, self.h), self.yaw)


# ------------------------------------------------------------------------------------------------------ the shell
def counter(L, x0, x1, front, top=("solidstone", "#d8d5cc"), h=0.95, d=0.70, y=0.0, panel=0.0, trim=None, rail=False):
    """A run of counter: panelled front, dark toe, stone or steel top with a lip, worn at the foot."""
    m = L.m
    m.box(x0, y, 0.10, x1, y + d - 0.05, h - 0.04, front, skip="TB")
    m.box(x0 + 0.01, y + 0.06, 0, x1 - 0.01, y + d - 0.08, 0.10, TOE, skip="TB")
    m.box(x0 - 0.015, y - 0.035, h - 0.04, x1 + 0.015, y + d, h, top)
    if panel:
        n = max(1, round((x1 - x0) / panel))
        for i in range(1, n):
            x = x0 + (x1 - x0) * i / n
            m.box(x - 0.004, y - 0.003, 0.10, x + 0.004, y, h - 0.04, ("satin", "#26241f"), skip="NTB")
    if trim:
        m.box(x0, y - 0.012, h - 0.12, x1, y, h - 0.05, trim, skip="N")
        m.box(x0, y - 0.010, 0.10, x1, y, 0.15, trim, skip="N")
    if rail:
        for k in range(3):
            m.cyl((x0 + 0.05, y - 0.09 - 0.075 * k, h - 0.075), (x1 - 0.05, y - 0.09 - 0.075 * k, h - 0.075), 0.011, CHROME, 6)
        for x in np.arange(x0 + 0.35, x1 - 0.2, 1.2):
            m.box(float(x) - 0.012, y - 0.27, h - 0.13, float(x) + 0.012, y, h - 0.09, STEEL)
    n = max(1, round((x1 - x0) / 1.6))
    for i in range(n):                                      # kicked for years
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        m.picture("m.grime", (a, y - 0.004 - (0.012 if trim else 0)), (b, y - 0.004 - (0.012 if trim else 0)), 0.10, 0.44, fit=False)
    L.block(x0, y - (0.27 if rail else 0.035), x1, y + d, 0, h)


def shell(L, fascia, back=("subway", "#f3f1ea"), side=("paint", "#e6e2d8"), floor="quarry", sign=None, edge=None, menu_y=0.42, deep=0.30, band=None, menus=3, sign_w=None):
    """Kitchen walls, front with the sign, menu boards below it, ceiling lights."""
    m, w, d, s = L.m, L.w, L.d, L.id
    m.flat(rect(0, 0, w, d), 0.003, floor)
    m.upright((0, d), (w, d), 0, TOP, back)
    m.upright((0, 0), (0, d), 0, TOP, side)
    m.upright((w, d), (w, 0), 0, TOP, side)
    m.box(0, d - 0.012, 0, w, d, 0.12, ("quarry", "#7a4030"), skip="NB")
    for a, b in (((0, d), (w, d)), ((0, 0), (0, d)), ((w, d), (w, 0))):
        L.stop(a, b, -0.2, TOP)
    z0 = SIGN0 - 0.15
    m.upright((0, -deep), (w, -deep), z0, TOP, fascia)
    m.upright((w, 0.10), (0, 0.10), z0, TOP, fascia)
    m.face([(0, -deep, z0), (0, 0.10, z0), (w, 0.10, z0), (w, -deep, z0)], fascia)
    m.upright((0, 0.10), (0, -deep), z0, TOP, fascia)
    m.upright((w, -deep), (w, 0.10), z0, TOP, fascia)
    L.stop((0, -deep), (w, -deep), z0, TOP)
    if band:
        for a, b in ((z0, z0 + 0.05), (TOP - 0.09, TOP - 0.03)):
            m.box(0, -deep - 0.015, a, w, -deep, b, band, skip="N")
    sw = sign_w or min(w - 0.5, 4.2)
    sh = sw * 152 / 1024
    c, mid = w / 2, (SIGN0 + SIGN1) / 2
    if edge:
        m.box(c - sw / 2 - 0.03, -deep - 0.055, mid - sh / 2 - 0.03, c + sw / 2 + 0.03, -deep, mid + sh / 2 + 0.03, edge, skip="N")
    m.picture("sign." + s, (c - sw / 2, -deep - 0.056), (c + sw / 2, -deep - 0.056), mid - sh / 2, mid + sh / 2, fit=False)
    L.light("strip", (c - sw * 0.45, -deep - 0.35, mid), 160 * sw, 3400, (c + sw * 0.45, -deep - 0.35, mid))
    mw = min(1.02, (w - 0.5) / 3)                           # three menu boards on rods, tipped a little to the reader
    mh = mw * 356 / 341
    for i in range(menus):
        x = c + (i - (menus - 1) / 2) * (mw + 0.035)
        y0, y1 = menu_y + 0.05, menu_y - 0.05
        a = [(x - mw / 2, y0, MENU1 - mh), (x + mw / 2, y0, MENU1 - mh), (x + mw / 2, y1, MENU1), (x - mw / 2, y1, MENU1)]
        from ...kit import signs
        m.face(a, signs.surface("menu.%s.%d" % (s, i)), uv=signs.uv("menu.%s.%d" % (s, i)))
        r = [(p[0], p[1] + 0.045, p[2]) for p in a]
        m.face(r[::-1], DARK)
        for k in range(4):
            j = (k + 1) % 4
            m.face([a[j], a[k], r[k], r[j]], DARK)
        for q in (-0.3, 0.3):
            m.cyl((x + q * mw, menu_y, MENU1), (x + q * mw, menu_y, TOP), 0.007, DARK, 5)
    L.light("strip", (c - mw * 1.4, menu_y - 0.3, MENU0 + 0.5), 500, 4200, (c + mw * 1.4, menu_y - 0.3, MENU0 + 0.5))
    n = 2 if w > 4 else 1
    for i in range(n):
        x = w * (i + 0.5) / n
        m.box(x - 0.6, 1.12, TOP - 0.02, x + 0.6, 1.42, TOP, ("satin", "#f2f1ec"), skip="T")
        m.flat(rect(x - 0.57, 1.15, x + 0.57, 1.39), TOP - 0.021, "lamp_soft", up=False)
        L.light("panel", (x, 1.27, TOP - 0.05), 2600, 4100)
    m.flat(rect(0, 0, w, d), TOP - 0.001, ("ceil_tile", "#e4e1d8"), up=False)
    m.picture("m.grime", (0.05, d - 0.016), (w - 0.05, d - 0.016), 0.12, 0.7, fit=False)


def lamps(L, xs, y=0.28, tint=0, drop=1.05):
    """Warm shades over the counter, hung from the front."""
    span = 1.5 * min(1.02, (L.w - 0.5) / 3) + 0.24          # beside the menu, never in front of it
    done = []
    for x in xs:
        x = L.w / 2 + (max(x - L.w / 2, span) if x > L.w / 2 else min(x - L.w / 2, -span))
        if 0.2 < x < L.w - 0.2 and x not in done:
            done.append(x)
            L.prop("fc_pendant", x, y, 3.12, 0, tint)


# -------------------------------------------------------------------------------------------------- equipment
def hood(L, x0, x1, y0=1.40, z=2.05):
    m = L.m
    m.box(x0, y0 + 0.12, z + 0.08, x1, L.d, z + 0.62, STEEL, skip="NB")
    m.face([(x0, y0, z), (x1, y0, z), (x1, y0 + 0.12, z + 0.10), (x0, y0 + 0.12, z + 0.10)], STEEL)
    m.upright((x0, y0), (x1, y0), z - 0.09, z, STEEL)
    m.upright((x1, y0), (x1, L.d), z - 0.09, z + 0.1, STEEL)
    m.upright((x0, L.d), (x0, y0), z - 0.09, z + 0.1, STEEL)
    n = max(2, round((x1 - x0) / 0.5))
    for i in range(n):                                      # grease filters
        a, b = x0 + (x1 - x0) * i / n + 0.02, x0 + (x1 - x0) * (i + 1) / n - 0.02
        m.face([(a, y0 + 0.10, z - 0.02), (a, L.d - 0.05, z + 0.20), (b, L.d - 0.05, z + 0.20), (b, y0 + 0.10, z - 0.02)], ("corrugated", "#8d8f8c"))
    m.box((x0 + x1) / 2 - 0.2, L.d - 0.45, z + 0.62, (x0 + x1) / 2 + 0.2, L.d - 0.05, TOP, STEEL_D, skip="TB")
    L.light("down", ((x0 + x1) / 2, y0 + 0.35, z - 0.05), 900, 3200)
    m.flat(rect((x0 + x1) / 2 - 0.14, y0 + 0.28, (x0 + x1) / 2 + 0.14, y0 + 0.36), z - 0.012, "lamp_soft", up=False)


def bench(L, x0, x1, h=0.90, d=0.68, shelf=True):
    """Steel work table along the back wall."""
    m, y = L.m, L.d - d
    m.box(x0, y, h - 0.04, x1, L.d, h, STEEL, skip="N")
    m.box(x0, L.d - 0.02, h, x1, L.d, h + 0.12, STEEL, skip="NB")
    for x in (x0 + 0.04, x1 - 0.04):
        for q in (y + 0.04, L.d - 0.05):
            m.box(x - 0.02, q - 0.02, 0, x + 0.02, q + 0.02, h - 0.04, STEEL_D, skip="TB")
    if shelf:
        m.box(x0 + 0.03, y + 0.05, 0.26, x1 - 0.03, L.d, 0.29, STEEL_D)
        for i, x in enumerate(np.arange(x0 + 0.25, x1 - 0.15, 0.42)):
            c = ["#d8cdb8", "#7f8c8f", "#b98f5e", "#e8e4d8"][i % 4]
            m.box(float(x) - 0.16, y + 0.12, 0.29, float(x) + 0.16, L.d - 0.1, 0.29 + [0.24, 0.32, 0.2][i % 3], ("kraft", c), skip="B")
    L.block(x0, y, x1, L.d, 0, h)


def cooker(L, x0, x1, kind, d=0.72):
    """Grill plate, fryers or wok range under the hood."""
    m, y, h = L.m, L.d - d, 0.90
    m.box(x0, y, 0.12, x1, L.d, h, STEEL, skip="NB")
    for x in (x0 + 0.06, x1 - 0.06):
        m.cyl((x, y + 0.08, 0), (x, y + 0.08, 0.12), 0.025, DARK, 6)
    n = max(2, round((x1 - x0) / 0.32))
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 0.5) / n
        m.cyl((x, y - 0.03, 0.78), (x, y, 0.78), 0.022, BLACK, 8, caps=True)
    if kind == "grill":
        m.box(x0 + 0.04, y + 0.06, h, x1 - 0.04, L.d - 0.10, h + 0.02, ("steel", "#4a4745"), skip="B")
        m.box(x0, L.d - 0.10, h, x1, L.d, h + 0.18, STEEL, skip="B")
        rng = np.random.default_rng(3)
        for i in range(7):
            x, q = x0 + 0.15 + (x1 - x0 - 0.3) * i / 6, y + 0.18 + 0.2 * (i % 2)
            m.lathe((x, q, h + 0.02), [(0.055, 0), (0.055, 0.014), (0.0005, 0.017)], F("#4a2614" if i % 3 else "#7a3a22"), 10)
        del rng
    elif kind == "fryer":
        k = max(1, round((x1 - x0) / 0.42))
        for i in range(k):
            a = x0 + (x1 - x0) * i / k + 0.05
            b = x0 + (x1 - x0) * (i + 1) / k - 0.05
            m.box(a, y + 0.08, h - 0.07, b, L.d - 0.14, h + 0.002, ("satin", "#2a1c10"), skip="B", top=("liquid", "#8a5a1e"))
            c = (a + b) / 2
            m.box(c - 0.10, y + 0.12, h + 0.02, c + 0.10, y + 0.44, h + 0.13, ("corrugated", "#b9bcbd"), skip="T")
            m.bar((c, y + 0.12, h + 0.12), (c, y - 0.10, h + 0.20), 0.025, 0.014, BLACK)
            for j in range(9):
                m.lathe((c - 0.07 + 0.07 * (j % 3), y + 0.18 + 0.09 * (j // 3), h + 0.09), [(0.035, 0), (0.03, 0.03), (0.0005, 0.045)], F("#c98a35"), 6)
        m.box(x0, L.d - 0.12, h, x1, L.d, h + 0.32, STEEL, skip="B")
    else:
        for i in range(max(1, round((x1 - x0) / 0.62))):
            c = x0 + 0.33 + 0.62 * i
            q = y + 0.34
            m.cyl((c, q, h), (c, q, h + 0.05), 0.19, ("cast", "#3a3836"), 14)
            for j in range(10):                             # flame
                a = 2 * math.pi * j / 10
                m.face([(c + 0.13 * math.cos(a), q + 0.13 * math.sin(a), h + 0.01), (c + 0.16 * math.cos(a + 0.3), q + 0.16 * math.sin(a + 0.3), h + 0.01), (c + 0.17 * math.cos(a + 0.15), q + 0.17 * math.sin(a + 0.15), h + 0.085)], ("heat", "#5f9bff" if j % 3 else "#ff9a4a"))
            m.lathe((c, q, h + 0.045), [(0.05, 0.0), (0.16, 0.05), (0.235, 0.13)], ("satin", "#1b1a19"), 18)
            m.lathe((c, q, h + 0.045), [(0.232, 0.13), (0.155, 0.055), (0.0005, 0.012)], ("satin", "#2a2826"), 18)
            m.cyl((c, q - 0.22, h + 0.17), (c, q - 0.50, h + 0.23), 0.014, ("oak", "#8a5a34"), 6, caps=True)
            for j in range(7):
                m.lathe((c + 0.07 * math.cos(j * 1.3), q + 0.07 * math.sin(j * 1.3), h + 0.085), [(0.03, 0), (0.0005, 0.03)], F(["#c9762a", "#5f8f3a", "#a84a22"][j % 3]), 6)
        m.box(x0, L.d - 0.10, h, x1, L.d, h + 0.45, STEEL, skip="B")
    L.block(x0, y - 0.05, x1, L.d, 0, 1.0)


def fridge(L, x0, x1, glass=False):
    m, y = L.m, L.d - 0.74
    m.box(x0, y, 0.10, x1, L.d, 2.02, STEEL, skip="NB")
    m.box(x0 + 0.02, y + 0.04, 0, x1 - 0.02, L.d, 0.10, TOE, skip="TBN")
    m.box(x0, y - 0.004, 1.80, x1, y, 2.02, ("satin", "#2a2d30"), skip="N")
    if glass:                                               # drinks behind a lit door
        m.box(x0 + 0.05, y - 0.006, 0.16, x1 - 0.05, y - 0.002, 1.76, ("satin", "#dfe6e8"), skip="N")
        for i in range(5):
            z = 0.20 + 0.31 * i
            m.box(x0 + 0.06, y - 0.03, z - 0.012, x1 - 0.06, y - 0.006, z, STEEL, skip="N")
            n = int((x1 - x0 - 0.14) / 0.075)
            for j in range(n):
                c = ["#c4303a", "#e8862a", "#3f8a3c", "#2f6f9e", "#e6e2d6", "#5a2f6b"][(i * 2 + j // 3) % 6]
                x = x0 + 0.10 + 0.075 * j
                m.cyl((x, y - 0.036, z), (x, y - 0.036, z + 0.20), 0.028, ("satin", c), 6)
                m.cyl((x, y - 0.036, z + 0.20), (x, y - 0.036, z + 0.24), 0.012, ("satin", "#f2f2ee"), 5)
        m.upright((x0 + 0.05, y - 0.07), (x1 - 0.05, y - 0.07), 0.16, 1.76, "glass")
        L.light("panel", ((x0 + x1) / 2, y - 0.15, 1.7), 350, 5200)
    else:
        m.box((x0 + x1) / 2 - 0.003, y - 0.002, 0.14, (x0 + x1) / 2 + 0.003, y, 1.78, BLACK, skip="N")
        for s in (-1, 1):
            m.box((x0 + x1) / 2 + s * 0.045 - 0.01, y - 0.05, 0.95, (x0 + x1) / 2 + s * 0.045 + 0.01, y - 0.03, 1.40, CHROME)
        for i, (n, dx, z) in enumerate((("n.shake", -0.22, 1.3), ("n.cover", 0.2, 1.5))):
            m.picture(n, ((x0 + x1) / 2 + dx - 0.08, y - 0.004), ((x0 + x1) / 2 + dx + 0.08, y - 0.004), z, z + 0.12)
    L.block(x0, y - 0.05, x1, L.d, 0, 2.02)


def shelf(L, x0, x1, z, what, d=0.26, y=None):
    """Wall shelf with a row of things: cups, jars, bread, tins, bowls."""
    m = L.m
    y1 = L.d if y is None else y
    m.box(x0, y1 - d, z - 0.02, x1, y1, z, STEEL, skip="N")
    rng = np.random.default_rng(int(x0 * 31 + z * 17) + len(what))
    x = x0 + 0.07
    while x < x1 - 0.05:
        c = y1 - d * 0.5
        if what == "cups":
            h = float(rng.uniform(0.18, 0.42))
            m.cyl((x, c, z), (x, c, z + h), 0.040, PAPER, 8, r2=0.047, caps=True)
            x += 0.115
        elif what == "jars":
            col = ["#c98a35", "#5f8f3a", "#8a2f35", "#e6d8b0", "#4a2614", "#d9a23c"][int(rng.integers(6))]
            m.cyl((x, c, z), (x, c, z + 0.17), 0.05, ("satin", col), 9)
            m.cyl((x, c, z + 0.17), (x, c, z + 0.20), 0.045, STEEL, 9, caps=True)
            x += 0.135
        elif what == "bread":
            m.lathe((x, c, z + 0.035), [(0.0005, -0.11), (0.030, -0.095), (0.038, 0.0), (0.030, 0.095), (0.0005, 0.11)], F("#c08a4a"), 7) if False else m.cyl((x, c - 0.12, z + 0.038), (x, c + 0.12, z + 0.038), 0.036, F(["#c08a4a", "#b57a3c", "#cf9d5c"][int(rng.integers(3))]), 7, caps=True)
            x += 0.082
        elif what == "tins":
            m.cyl((x, c, z), (x, c, z + 0.18), 0.075, ("satin", ["#a8432a", "#d5ac3c", "#2f5d3a"][int(rng.integers(3))]), 10, caps=True)
            x += 0.17
        elif what == "bowls":
            for k in range(int(rng.integers(3, 8))):
                m.lathe((x, c, z + 0.022 * k), [(0.05, 0), (0.085, 0.05)], KRAFT, 10)
            x += 0.20
        elif what == "boxes":
            h = float(rng.uniform(0.12, 0.3))
            m.box(x - 0.05, c - 0.10, z, x + 0.12, c + 0.10, z + h, ("kraft", ["#c49a68", "#e6e0d0"][int(rng.integers(2))]), skip="B")
            x += 0.21


def till(L, x, y=0.34, h=0.95, tips=True):
    """Register, card reader, tip jar."""
    m = L.m
    m.box(x - 0.17, y - 0.02, h, x + 0.17, y + 0.20, h + 0.02, BLACK, skip="B")
    m.bar((x, y + 0.10, h + 0.02), (x, y + 0.08, h + 0.14), 0.05, 0.03, BLACK)
    a = [(x + 0.18, y + 0.17, h + 0.12), (x - 0.18, y + 0.17, h + 0.12), (x - 0.18, y + 0.03, h + 0.37), (x + 0.18, y + 0.03, h + 0.37)]
    from ...kit import signs
    m.face(a, "screen2", uv=signs.uv("d.pos"))
    m.face([(p[0], p[1] - 0.02, p[2]) for p in a][::-1], BLACK)
    m.box(x - 0.05, y - 0.13, h, x + 0.05, y - 0.03, h + 0.055, BLACK, skip="B")
    m.face([(x - 0.04, y - 0.131, h + 0.02), (x + 0.04, y - 0.131, h + 0.02), (x + 0.04, y - 0.125, h + 0.054), (x - 0.04, y - 0.125, h + 0.054)], ("screen2", "#ffffff"), uv=[(0.01, 0.01)] * 4)
    if tips:
        m.cyl((x + 0.32, y - 0.05, h), (x + 0.32, y - 0.05, h + 0.17), 0.055, "cup_clear", 12)
        m.cyl((x + 0.32, y - 0.05, h + 0.002), (x + 0.32, y - 0.05, h + 0.05), 0.050, F("#7f9f6a"), 10, caps=True)
        m.picture("n.tips", (x + 0.25, y - 0.108), (x + 0.39, y - 0.108), h + 0.03, h + 0.13)


def guard(L, x0, x1, h=0.95, y=0.10, top=1.38):
    """Sneeze guard: bent glass on chrome posts under a steel shelf."""
    m = L.m
    for x in np.linspace(x0 + 0.05, x1 - 0.05, max(2, round((x1 - x0) / 1.2) + 1)):
        m.cyl((float(x), y + 0.22, h), (float(x), y + 0.22, top), 0.013, CHROME, 7)
    m.face([(x0, y - 0.02, h + 0.12), (x1, y - 0.02, h + 0.12), (x1, y + 0.10, top), (x0, y + 0.10, top)], "glass")
    m.box(x0, y + 0.08, top, x1, y + 0.42, top + 0.02, STEEL)
    m.box(x0 + 0.08, y + 0.22, top - 0.03, x1 - 0.08, y + 0.27, top, "lamp_soft", skip="T")
    L.light("strip", (x0 + 0.1, y + 0.24, top - 0.05), 520 * (x1 - x0), 3000, (x1 - 0.1, y + 0.24, top - 0.05))
    L.stop((x0, y), (x1, y), h, top, True)


def pans(L, x0, x1, foods, h=0.95, y=0.16, d=0.38, deep=True):
    """Steam table: steel pans with heaped food and a spoon in each."""
    m = L.m
    n = len(foods)
    m.box(x0, y - 0.03, h + 0.001, x1, y + d + 0.03, h + 0.012, STEEL_D, skip="B")
    rng = np.random.default_rng(int(x0 * 10) + n)
    for i, f in enumerate(foods):
        a, b = x0 + (x1 - x0) * i / n + 0.018, x0 + (x1 - x0) * (i + 1) / n - 0.018
        g = []
        for r in range(5):
            row = []
            for q in range(6):
                e = min(r, 4 - r, 1) * min(q, 5 - q, 1)
                row.append((a + (b - a) * q / 5, y + d * r / 4, h + 0.014 + e * (0.022 + float(rng.uniform(0, 0.03)))))
            g.append(row)
        sheet(m, [list(r) for r in zip(*g)], F(f[0]), 0.0005, closed=True)
        for k in range(13):                                 # pieces on top
            x, q, s = float(rng.uniform(a + 0.03, b - 0.03)), float(rng.uniform(y + 0.04, y + d - 0.04)), float(rng.uniform(0.010, 0.022))
            m.lathe((x, q, h + 0.028), [(s, 0), (s * 0.9, s * 0.8), (0.0005, s * 1.2)], F(f[1 + k % (len(f) - 1)]), 5)
        for p, q in ((a, a + 0.008), (b - 0.008, b)):
            m.box(p, y, h + 0.012, q, y + d, h + 0.03, STEEL, skip="B")
        m.bar(((a + b) / 2, y + d * 0.6, h + 0.05), ((a + b) / 2 + 0.05, y + d + 0.14, h + 0.12), 0.018, 0.006, STEEL)


def heat(L, xs, y, z=1.55, h=0.95):
    """Heat lamps on long cords over the pass."""
    m = L.m
    for x in xs:
        m.lathe((x, y, z), [(0.085, 0.0), (0.075, 0.05), (0.03, 0.12), (0.012, 0.17)], ("steel", "#b8724a"), 14)
        m.flat([(x + 0.07 * a, y + 0.07 * b) for a, b in ring(1, 12)], z + 0.012, "heat", up=False)
        m.cyl((x, y, z + 0.17), (x, y, 3.1), 0.005, BLACK, 5)
        L.light("down", (x, y, z - 0.01), 700, 2300)


def soda(L, x, y=0.34, h=0.95):
    m = L.m
    m.box(x - 0.30, y - 0.18, h, x + 0.30, y + 0.30, h + 0.72, STEEL, skip="B")
    m.picture("l.drinks", (x - 0.255, y - 0.184), (x + 0.255, y - 0.184), h + 0.30, h + 0.715, fit=False)
    m.box(x - 0.30, y - 0.26, h, x + 0.30, y - 0.18, h + 0.035, STEEL_D, skip="B")
    for i in range(6):
        m.cyl((x - 0.22 + 0.088 * i, y - 0.215, h + 0.22), (x - 0.22 + 0.088 * i, y - 0.215, h + 0.29), 0.012, BLACK, 6, caps=True)


def flyer(L, name, x, z, h, y):
    from ...kit import signs
    w = h * signs.aspect(name)
    L.m.picture(name, (x - w / 2, y), (x + w / 2, y), z, z + h)


def gate(L, x0, x1, front):
    """Way in for the staff: a half door that stands open into the kitchen."""
    m = L.m
    m.box(x1 - 0.03, 0.10, 0.22, x1, 0.10 + (x1 - x0) * 0.92, 0.95, front)


# ------------------------------------------------------------------------------------------------------- the ten
def taco(L):
    m, w = L.m, L.w
    clay, teal = ("tile", "#c05a3c"), ("satin", "#1f8a86")
    shell(L, ("plank", "#d9a679"), back=("subway", "#e9c9a6"), band=teal, edge=("oak", "#9a6a42"))
    counter(L, 0.95, w, clay, ("cast", "#cfc6b6"), trim=teal)
    gate(L, 0, 0.95, ("plank", "#c08a5c"))
    for i in range(int((w - 1.0) / 0.24)):                  # painted zigzag round the counter
        x = 0.98 + 0.24 * i
        for a, c in ((0, "#f0b44c"), (0.12, "#1f8a86")):
            m.face([(x + a, -0.004, 0.52), (x + a + 0.12, -0.004, 0.52), (x + a + 0.06, -0.004, 0.64)], ("satin", c))
    pans(L, 1.15, 3.05, [("#7d3f1c", "#a85f28", "#5f2f14"), ("#c9562a", "#e08a3a", "#8a2f1c"), ("#4a2614", "#7a3f22", "#a86a3a"), ("#e8dcc0", "#5f8f3a", "#c4303a"), ("#5f8f3a", "#8fb04a", "#3f6b2a")])
    guard(L, 1.10, 3.10)
    till(L, 3.75)
    # tortilla press and plate
    m.box(4.35, 0.12, 0.95, 4.75, 0.52, 1.0, ("cast", "#4a4846"), skip="B")
    m.cyl((4.55, 0.32, 1.0), (4.55, 0.32, 1.02), 0.15, STEEL, 18, caps=True)
    m.bar((4.55, 0.50, 1.02), (4.55, 0.36, 1.30), 0.32, 0.03, ("cast", "#5a5856"), up=(0, 1, 0))
    m.cyl((4.55, 0.32, 1.02), (4.55, 0.32, 1.027), 0.12, F("#ecd9ac"), 16, caps=True)
    m.bar((4.35, 0.44, 1.2), (4.28, 0.12, 1.42), 0.03, 0.03, ("oak", "#9a6a42"))
    for k in range(9):
        m.cyl((5.05, 0.30, 0.95 + 0.008 * k), (5.05, 0.30, 0.957 + 0.008 * k), 0.09, F("#e6cf9c"), 14, caps=(k == 8))
    # the bell: rings at every order
    m.lathe((3.75, 0.02, 1.62), [(0.095, 0.0), (0.082, 0.035), (0.062, 0.09), (0.045, 0.13), (0.0005, 0.15)], ("steel", "#d9a23c"), 18)
    m.lathe((3.75, 0.02, 1.62), [(0.0005, -0.03), (0.02, -0.015), (0.0005, 0.0)], ("steel", "#a87a2c"), 8)
    m.cyl((3.75, 0.02, 1.77), (3.75, 0.02, 3.1), 0.004, ("fabric", "#c9b48f"), 5)
    m.cyl((3.75, 0.02, 1.6), (3.75, -0.02, 1.38), 0.004, ("fabric", "#a8432a"), 5)
    cooker(L, 0.9, 2.7, "grill")
    hood(L, 0.8, 2.8)
    bench(L, 2.85, 4.4)
    fridge(L, 4.5, w - 0.02)
    shelf(L, 2.9, 4.4, 1.45, "tins")
    shelf(L, 2.9, 4.4, 1.85, "jars")
    cols = ["#d2374a", "#f0b44c", "#1f8a86", "#e8745a", "#7f9f3a"]
    for i in range(int(w / 0.23)):                          # cut paper flags along the front
        x = 0.12 + 0.23 * i
        z = 3.10 - 0.05 * math.sin(math.pi * ((x / 1.4) % 1))
        for f in (1, -1):
            q = [(x, -0.33, z - 0.19), (x + 0.05, -0.33, z - 0.15), (x + 0.10, -0.33, z - 0.19), (x + 0.15, -0.33, z - 0.15), (x + 0.20, -0.33, z - 0.19), (x + 0.20, -0.33, z), (x, -0.33, z)]
            m.face(q[::f], ("paper", cols[i % 5]))
    lamps(L, [1.6, 2.6], tint=1)
    L.order, L.pickup = 3.75, 5.0


def wok(L):
    m, w = L.m, L.w
    front = ("subway", "#1c7a78")
    shell(L, ("satin", "#0b4648"), back=("subway", "#f2ece0"), band=("satin", "#ee7a2b"), edge=("satin", "#ee7a2b"))
    counter(L, 0, w - 0.9, front, ("solidstone", "#2b2d2e"), trim=("satin", "#ee7a2b"), rail=True)
    gate(L, w - 0.9, w, ("satin", "#0b4648"))
    pans(L, 0.25, 3.9, [("#e6cf9c", "#d9b45c", "#5f8f3a", "#c4502a"), ("#f3efe4", "#fffaf0"), ("#c98f45", "#a8692c", "#5f8f3a"), ("#e0762a", "#f09a3c", "#c4502a"), ("#5a2a18", "#7a3a22", "#3f7a2f"),
                        ("#e6d8b8", "#d0b080", "#5f8f3a"), ("#3f7a2f", "#5f9f3f", "#e6d8b8"), ("#e8dcc0", "#e8965a", "#8a4a22")])
    guard(L, 0.2, 3.95)
    till(L, 4.55)
    m.box(3.98, -0.02, 0.95, 4.22, 0.20, 0.965, ("plastic", "#b3262c"), skip="B")            # free samples. one.
    for i in range(6):
        x, y = 4.03 + 0.07 * (i % 3), 0.04 + 0.08 * (i // 3)
        m.lathe((x, y, 0.965), [(0.02, 0), (0.025, 0.02)], PAPER, 7)
        m.lathe((x, y, 0.972), [(0.02, 0.0), (0.0005, 0.02)], F("#e0762a"), 6)
        m.cyl((x, y, 0.98), (x + 0.01, y, 1.035), 0.0015, ("oak", "#ffdcae"), 3)
    cooker(L, 0.3, 2.85, "wok")
    hood(L, 0.2, 2.95)
    bench(L, 3.0, 4.9)
    for i in range(2):                                      # rice cookers
        m.lathe((3.4 + 0.55 * i, 2.05, 0.90), [(0.17, 0), (0.20, 0.05), (0.20, 0.26), (0.16, 0.32), (0.03, 0.35), (0.0005, 0.37)], ("satin", "#e9e6dc"), 18)
        m.box(3.33 + 0.55 * i, 1.83, 0.97, 3.47 + 0.55 * i, 1.86, 1.05, BLACK)
    shelf(L, 3.0, 4.9, 1.50, "bowls")
    shelf(L, 3.0, 4.9, 1.90, "boxes")
    fridge(L, 5.0, w - 0.02)
    for i, x in enumerate((0.6, 2.9, 5.3)):                 # paper lanterns, plain
        m.lathe((x, -0.62, 2.72), [(0.06, 0), (0.15, 0.05), (0.18, 0.15), (0.15, 0.25), (0.06, 0.30)], ("neon", "#ff9a55"), 14)
        for z in (2.70, 3.02):
            m.cyl((x, -0.62, z), (x, -0.62, z + 0.025), 0.065, BLACK, 10, caps=True)
        m.cyl((x, -0.62, 3.04), (x, -0.62, TOP), 0.004, BLACK, 4)
        L.light("globe", (x, -0.62, 2.87), 650, 2400)
    L.order, L.pickup = 4.55, 0.7


def halal(L):
    m, w = L.m, L.w
    shell(L, ("plank", "#6b8a5c"), back=("subway", "#f3efe2"), band=("satin", "#fff6e0"), edge=("satin", "#fff6e0"), deep=0.12, sign_w=3.9)
    counter(L, 0.95, w, ("corrugated", "#c9cfcb"), ("oak", "#b4b6c0"), trim=("plank", "#7a5a3c"))
    gate(L, 0, 0.95, ("plank", "#6b8a5c"))
    # a shed roof over the front
    z0, z1 = 2.98, 3.20
    m.face([(-0.12, -0.95, z0), (w + 0.12, -0.95, z0), (w + 0.12, -0.12, z1), (-0.12, -0.12, z1)], ("corrugated", "#b0ada4"), grain=(0, 1, 0.26))
    m.face([(-0.12, -0.12, z1 - 0.012), (w + 0.12, -0.12, z1 - 0.012), (w + 0.12, -0.95, z0 - 0.012), (-0.12, -0.95, z0 - 0.012)], ("plank", "#a58a62"), grain=(1, 0, 0))
    m.box(-0.12, -0.97, z0 - 0.10, w + 0.12, -0.94, z0 + 0.01, ("plank", "#7a5a3c"), grain=(1, 0, 0))
    for x in (0.03, w - 0.03):
        m.bar((x, -0.90, z0 - 0.05), (x, -0.12, 2.45), 0.07, 0.07, ("plank", "#7a5a3c"))
    for i in range(9):                                      # bulbs under the edge
        x = 0.15 + (w - 0.3) * i / 8
        m.lathe((x, -0.90, z0 - 0.19), [(0.0005, 0), (0.028, 0.02), (0.03, 0.045), (0.012, 0.085)], ("neon", "#ffc878"), 8)
    L.light("strip", (0.2, -0.85, z0 - 0.17), 1500, 2500, (w - 0.2, -0.85, z0 - 0.17))
    pans(L, 1.15, 2.75, [("#e0a93a", "#f0c45a", "#c98a2c"), ("#a85f28", "#7d3f1c", "#c9803a"), ("#6b3a1c", "#8a4f28", "#4a2614"), ("#8a5a2c", "#a8742f", "#5f8f3a")])
    guard(L, 1.10, 2.80)
    till(L, 3.35)
    for i, c in enumerate(("#f4f1e6", "#f4f1e6", "#e6e0c0", "#5f8f3a", "#c4201c", "#c4201c", "#7a1210")):        # the sauce scale
        x = 3.95 + 0.075 * (i % 4)
        y = 0.12 + 0.09 * (i // 4)
        m.lathe((x, y, 0.95), [(0.03, 0), (0.032, 0.02), (0.032, 0.15), (0.012, 0.185), (0.005, 0.23), (0.0005, 0.231)], ("plastic", c), 9)
    for i in range(3):                                      # wrapped orders on the pass
        m.box(4.35 + 0.02 * i, 0.10 + 0.01 * i, 0.95 + 0.055 * i, 4.60, 0.32, 1.0 + 0.055 * i, KRAFT, skip="B")
    # two upright spits
    bench(L, 0.95, 2.3)
    for i in range(2):
        x = 1.28 + 0.62 * i
        m.box(x - 0.24, 2.16, 0.90, x + 0.24, 2.36, 1.72, STEEL, skip="B")
        m.box(x - 0.19, 2.145, 0.98, x + 0.19, 2.16, 1.64, "heat", skip="N")
        m.lathe((x, 1.98, 0.95), [(0.05, 0), (0.09, 0.08), (0.115, 0.30), (0.15, 0.52), (0.14, 0.60), (0.02, 0.63), (0.006, 0.72)], F("#9a5426" if i else "#b8743a"), 14)
        m.cyl((x, 1.98, 0.90), (x, 1.98, 0.955), 0.17, STEEL_D, 16, caps=True)
        L.light("down", (x, 1.90, 1.5), 500, 2100)
    cooker(L, 2.4, 3.5, "grill")
    hood(L, 0.95, 3.6)
    fridge(L, 3.75, w - 0.02)
    L.order, L.pickup = 3.35, 4.45


def chicken(L):
    m, w = L.m, L.w
    shell(L, ("satin", "#3b1f10"), back=("subway", "#f6f1e4"), edge=("satin", "#fff7e6"))
    counter(L, 0, w - 0.9, ("subway", "#e0a21f"), ("solidstone", "#f1ede2"), panel=0)
    gate(L, w - 0.9, w, ("satin", "#3b1f10"))
    m.box(0, -0.006, 0.60, w - 0.9, 0, 0.66, ("satin", "#3b1f10"), skip="N")
    till(L, 0.75)
    # chicken under the lamps, in trays
    for i in range(3):
        x = 1.75 + 0.62 * i
        m.box(x - 0.26, 0.14, 0.95, x + 0.26, 0.54, 0.975, STEEL, skip="B")
        rng = np.random.default_rng(40 + i)
        for k in range(16):
            a, b, s = float(rng.uniform(-0.20, 0.20)), float(rng.uniform(-0.14, 0.14)), float(rng.uniform(0.035, 0.05))
            m.lathe((x + a, 0.34 + b, 0.975 + 0.02 * (k // 8)), [(s * 0.7, 0), (s, s * 0.4), (s * 0.7, s * 0.95), (0.0005, s * 1.15)], F(["#c98a35", "#a8521c", "#b36a2a"][i]), 7)
    guard(L, 1.40, 3.35, top=1.42)
    heat(L, [1.75, 2.37, 2.99], 0.62, 1.62)
    for i in range(4):                                      # boxes to go, sealed like mail
        a = 3.55 + 0.02 * (i % 2)
        z = 0.95 + 0.095 * i
        m.box(a, 0.10, z, a + 0.30, 0.36, z + 0.09, PAPER, skip="B")
        m.face([(a + 0.09, 0.097, z + 0.03), (a + 0.21, 0.097, z + 0.03), (a + 0.15, 0.097, z + 0.075)][::1], ("satin", "#d99a1c"))
    cooker(L, 0.2, 2.3, "fryer")
    hood(L, 0.1, 2.4)
    bench(L, 2.45, 3.9)
    shelf(L, 2.45, 3.9, 1.50, "boxes")
    shelf(L, 2.45, 3.9, 1.90, "tins")
    fridge(L, 4.0, w - 0.02, glass=True)
    lamps(L, [0.75], tint=3)
    L.order, L.pickup = 0.75, 3.7


def burger(L):
    m, w = L.m, L.w
    dark, cyan = ("satin", "#12224d"), ("neon", "#58dcf2")
    shell(L, dark, back=("subway", "#dfe6ee"), side=("satin", "#17306b"))
    counter(L, 0.95, w, ("laminate", "#17306b"), ("solidstone", "#e9edf2"), panel=1.2)
    gate(L, 0, 0.95, dark)
    for z in (0.12, 0.84):
        m.box(0.95, -0.012, z, w, 0, z + 0.018, cyan, skip="N")
    c, a, b = w / 2, SIGN0 - 0.02, SIGN1 + 0.02             # a loading bar runs round the sign, one piece is missing
    for x0, x1, z in ((c - 2.2, c + 2.2, b), (c - 2.2, c + 0.9, a), (c + 1.5, c + 2.2, a)):
        m.box(x0, -0.36, z, x1, -0.345, z + 0.02, cyan)
    L.light("strip", (1.2, -0.12, 0.45), 260, 8000, (w - 0.2, -0.12, 0.45))
    till(L, 1.75)
    till(L, 2.85, tips=False)
    for i in range(3):                                      # the pass: burgers in paper, fries
        x = 3.55 + 0.30 * i
        m.flat([(x + 0.08 * p, 0.30 + 0.08 * q) for p, q in ring(1, 7)], 0.952, PAPER)
        _burger(m, x, 0.30, 0.953)
        _fries(m, x + 0.02, 0.46, 0.95, 50 + i)
    heat(L, [3.6, 4.15], 0.42, 1.60)
    soda(L, w - 0.5)
    cooker(L, 1.0, 2.6, "grill")
    cooker(L, 2.62, 3.5, "fryer")
    hood(L, 0.9, 3.6)
    bench(L, 3.6, 4.7)
    m.box(3.75, 1.85, 0.90, 4.25, 2.3, 1.45, STEEL, skip="B")                                # the shake machine, resting
    flyer(L, "n.shake", 4.0, 1.12, 0.15, 1.846)
    shelf(L, 3.6, 4.7, 1.90, "cups")
    fridge(L, 4.8, w - 0.02)
    for k in range(2):                                      # two order screens on the counter front
        x = 4.95 - 0.0 * k
    L.order, L.pickup = 1.75, 3.9


def bento(L):
    m, w = L.m, L.w
    red, gold = ("fabric", "#8f1f24"), ("steel", "#d5a94a")
    shell(L, ("satin", "#20181a"), back=("oak", "#c99a6c"), side=("satin", "#5a1a1e"), edge=gold)
    counter(L, 0, w - 0.9, ("oak", "#6b4630"), ("solidstone", "#1f1d1e"), trim=gold)
    gate(L, w - 0.9, w, ("oak", "#6b4630"))
    c = w / 2
    for i in range(27):                                     # bulbs round the sign
        x = c - 2.2 + 4.4 * i / 26
        for z in (SIGN0 - 0.06, SIGN1 + 0.05):
            m.lathe((x, -0.335, z), [(0.0005, -0.018), (0.018, 0.0), (0.0005, 0.018)], ("neon", "#ffd890" if (i + int(z * 7)) % 9 else "#5a4630"), 6)
    for s in (0, 1):                                        # stage curtain drawn to both sides
        x0, x1 = (0.02, 0.62) if s == 0 else (w - 0.62, w - 0.02)
        n = 16
        g = [[(x0 + (x1 - x0) * (j / n) * (0.72 + 0.28 * t if s == 0 else 1) + (0 if s == 0 else 0), 0.16 + 0.035 * math.sin(j * 1.9), 1.0 + 2.1 * t) for j in range(n + 1)] for t in (0, 0.35, 1)]
        sheet(m, g, red, 0.002, closed=True)
        sheet(m, [r[::-1] for r in g], red, 0.002, closed=True)
    till(L, 0.95, tips=False)
    m.box(0.70, -0.02, 1.42, 1.20, 0.02, 1.62, ("satin", "#20181a"))                          # ticket window
    # glass case with the boxes on show
    m.box(1.55, 0.05, 0.95, 3.55, 0.60, 0.98, STEEL, skip="B")
    for r, z in enumerate((0.98, 1.22)):
        m.box(1.58, 0.14 + 0.1 * r, z - 0.01, 3.52, 0.58, z, STEEL_D)
        for i in range(6):
            x, y = 1.76 + 0.315 * i, 0.32 + 0.05 * r
            m.box(x - 0.13, y - 0.09, z, x + 0.13, y + 0.09, z + 0.045, ("satin", "#1c1718" if (i + r) % 2 else "#8f1f24"), skip="B", top=F("#f3efe4"))
            m.box(x + 0.01, y - 0.08, z + 0.045, x + 0.12, y + 0.0, z + 0.062, F(["#a8521c", "#e8865a", "#c98a35"][(i + r) % 3]), skip="B")
            m.box(x + 0.01, y + 0.01, z + 0.045, x + 0.12, y + 0.08, z + 0.058, F("#5f8f3a"), skip="B")
            m.lathe((x - 0.06, y, z + 0.045), [(0.016, 0), (0.0005, 0.01)], F("#b3262c"), 7)
    for q in ([(1.55, 0.05, 0.98), (3.55, 0.05, 0.98), (3.55, 0.12, 1.50), (1.55, 0.12, 1.50)], [(1.55, 0.60, 0.98), (1.55, 0.05, 0.98), (1.55, 0.12, 1.50), (1.55, 0.60, 1.50)], [(3.55, 0.05, 0.98), (3.55, 0.60, 0.98), (3.55, 0.60, 1.50), (3.55, 0.12, 1.50)]):
        m.face(q, "glass")
    m.box(1.53, 0.10, 1.50, 3.57, 0.62, 1.525, gold)
    m.box(1.6, 0.16, 1.485, 3.5, 0.20, 1.50, "lamp_soft", skip="T")
    L.light("strip", (1.65, 0.20, 1.46), 1100, 3000, (3.45, 0.20, 1.46))
    L.stop((1.55, 0.05), (3.55, 0.05), 0.95, 1.5, True)
    bench(L, 0.1, 2.4)
    for i in range(3):
        m.lathe((0.45 + 0.55 * i, 2.02, 0.90), [(0.17, 0), (0.20, 0.05), (0.20, 0.26), (0.16, 0.32), (0.03, 0.35), (0.0005, 0.37)], ("satin", "#2a2526" if i % 2 else "#e9e6dc"), 18)
    shelf(L, 0.1, 2.4, 1.60, "bowls")
    cooker(L, 2.5, 3.5, "fryer")
    hood(L, 2.4, 3.6)
    fridge(L, 3.7, w - 0.05, glass=True)
    lamps(L, [3.95], tint=1)
    L.order, L.pickup = 0.95, 3.95


def coffee(L):
    m, w = L.m, L.w
    navy, wood = ("satin", "#25335a"), ("plank", "#c08a5c")
    shell(L, navy, back=("satin", "#2f3a3a"), floor="quarry", edge=("steel", "#c9905a"), band=("steel", "#c9905a"), sign_w=4.0)
    counter(L, 0.9, w, wood, ("solidstone", "#e9e4d8"), h=1.02)
    gate(L, 0, 0.9, wood)
    for i in range(int((w - 0.9) / 0.13)):                  # slats
        x = 0.92 + 0.13 * i
        m.box(x, -0.025, 0.12, x + 0.05, 0, 0.96, ("oak", "#b98a60" if i % 3 else "#a87a52"), skip="NTB")
    till(L, 1.55, h=1.02)
    # pastry case
    m.box(2.35, 0.02, 1.02, 3.85, 0.62, 1.05, STEEL, skip="B")
    rng = np.random.default_rng(77)
    for r, z in enumerate((1.05, 1.25)):
        m.box(2.38, 0.12 + 0.08 * r, z - 0.008, 3.82, 0.60, z, STEEL_D)
        for i in range(9):
            x, y = 2.48 + 0.155 * i, 0.30 + 0.08 * r
            c = ["#c08a4a", "#7a4a26", "#d9a55c", "#4a2a18"][int(rng.integers(4))]
            if (i // 3 + r) % 3 == 0:
                m.lathe((x, y, z), [(0.032, 0), (0.045, 0.035), (0.050, 0.05), (0.03, 0.075), (0.0005, 0.082)], F(c), 9)
            elif (i // 3 + r) % 3 == 1:
                for k in range(5):
                    a = -1.0 + 0.5 * k
                    m.lathe((x + 0.045 * math.sin(a), y - 0.045 * math.cos(a), z), [(0.028 - 0.005 * abs(k - 2), 0), (0.025 - 0.005 * abs(k - 2), 0.025), (0.0005, 0.036)], F("#cf9546"), 7)
            else:
                m.cyl((x, y, z), (x, y, z + 0.014), 0.055, F(c), 11, caps=True)
    for q in ([(2.35, 0.02, 1.05), (3.85, 0.02, 1.05), (3.85, 0.10, 1.48), (2.35, 0.10, 1.48)], [(2.35, 0.62, 1.05), (2.35, 0.02, 1.05), (2.35, 0.10, 1.48), (2.35, 0.62, 1.48)], [(3.85, 0.02, 1.05), (3.85, 0.62, 1.05), (3.85, 0.62, 1.48), (3.85, 0.10, 1.48)]):
        m.face(q, "glass")
    m.box(2.33, 0.08, 1.48, 3.87, 0.64, 1.50, ("steel", "#c9905a"))
    L.light("strip", (2.45, 0.18, 1.45), 800, 2900, (3.75, 0.18, 1.45))
    m.box(2.4, 0.15, 1.468, 3.8, 0.18, 1.48, "lamp_soft", skip="T")
    L.stop((2.35, 0.02), (3.85, 0.02), 1.0, 1.5, True)
    espresso(m, w - 0.95, 0.36, 1.02)
    for i in range(5):                                      # cups in rows, each with the wrong name
        _cup(m, w - 1.72 + 0.10 * (i % 2), 0.10 + 0.10 * (i // 2), 1.02, 0.042, 0.115, PAPER, ("plastic", "#2b2d2e"), "coffee", n=10)
    bench(L, 0.95, w - 1.0)
    for i in range(2):                                      # grinders
        x = 1.35 + 0.42 * i
        m.box(x - 0.09, 1.95, 0.90, x + 0.09, 2.25, 1.22, BLACK, skip="B")
        m.cyl((x, 2.10, 1.22), (x, 2.10, 1.44), 0.055, "cup_clear", 12, r2=0.10)
        m.cyl((x, 2.10, 1.225), (x, 2.10, 1.36), 0.05, F("#3a2012"), 10, r2=0.085, caps=True)
    m.box(2.3, 1.9, 0.90, 2.75, 2.3, 1.38, STEEL, skip="B")
    m.box(2.35, 1.895, 1.0, 2.7, 1.9, 1.3, ("satin", "#15171a"), skip="N")
    shelf(L, 0.95, w - 1.0, 1.52, "cups")
    shelf(L, 0.95, w - 1.0, 1.94, "tins")
    fridge(L, w - 0.92, w - 0.02, glass=True)
    lamps(L, [1.55, 3.1, w - 0.95], tint=0)
    L.order, L.pickup = 1.55, w - 0.55


def espresso(m, x, y, h):
    s, c = ("steel", "#d5d7d8"), ("steel", "#c9905a")
    m.box(x - 0.38, y - 0.20, h + 0.05, x + 0.38, y + 0.24, h + 0.13, s)
    m.box(x - 0.38, y - 0.02, h + 0.13, x + 0.38, y + 0.24, h + 0.38, s, skip="B")
    m.box(x - 0.40, y - 0.20, h + 0.38, x + 0.40, y + 0.25, h + 0.46, c)
    for dx in (-0.34, 0.34):
        m.cyl((x + dx, y - 0.1, h), (x + dx, y - 0.1, h + 0.05), 0.025, BLACK, 8)
    for i in range(2):
        q = x - 0.17 + 0.34 * i
        m.cyl((q, y - 0.10, h + 0.29), (q, y - 0.10, h + 0.38), 0.045, CHROME, 12)
        m.cyl((q, y - 0.10, h + 0.26), (q, y - 0.10, h + 0.29), 0.038, CHROME, 12, caps=True)
        m.cyl((q, y - 0.12, h + 0.275), (q, y - 0.30, h + 0.255), 0.013, BLACK, 7, caps=True)
        m.cyl((q, y - 0.10, h + 0.13), (q, y - 0.10, h + 0.20), 0.03, PAPER, 9, r2=0.036)
    for dx in (-0.41, 0.41):
        m.tube([(x + dx * 0.95, y - 0.16, h + 0.38), (x + dx, y - 0.22, h + 0.30), (x + dx, y - 0.23, h + 0.14)], 0.006, CHROME, 5)
    for i in range(7):
        m.cyl((x - 0.33 + 0.105 * i, y + 0.08, h + 0.46), (x - 0.33 + 0.105 * i, y + 0.08, h + 0.52), 0.032, ("satin", "#f3efe4"), 9, r2=0.042)


def boba(L):
    m, w = L.m, L.w
    lilac, cream = ("satin", "#a78bc4"), ("satin", "#fffaf0")
    shell(L, lilac, back=("subway", "#f3e9f6"), side=("satin", "#e6daf0"), edge=cream, sign_w=min(3.6, w - 0.6))
    counter(L, 0, w - 0.85, ("dots", "#cbb6e0"), ("solidstone", "#fffaf2"))
    gate(L, w - 0.85, w, lilac)
    till(L, 0.75)
    m.box(1.35, 0.14, 0.95, 1.70, 0.52, 1.44, ("satin", "#f2f1ee"), skip="B")                 # cup sealer
    m.box(1.38, 0.05, 1.02, 1.67, 0.14, 1.06, STEEL)
    m.cyl((1.38, 0.26, 1.50), (1.67, 0.26, 1.50), 0.055, ("plastic", "#d2374a"), 12, caps=True)
    m.box(1.44, 0.135, 1.24, 1.61, 0.14, 1.34, ("satin", "#1f2a33"), skip="N")
    _cup(m, 1.525, 0.09, 1.06, 0.045, 0.15, "cup_clear", None, None, None, ("liquid", "#d9b48c"), 10)
    for i in range(3):                                      # tea urns on the counter
        x = 2.10 + 0.27 * i
        m.cyl((x, 0.36, 0.95), (x, 0.36, 1.38), 0.105, STEEL, 14, caps=True)
        m.cyl((x, 0.25, 1.05), (x, 0.20, 1.05), 0.014, BLACK, 6, caps=True)
        m.box(x - 0.05, 0.252, 1.16, x + 0.05, 0.256, 1.24, cream, skip="N")
    for i in range(6):                                      # toppings under a lid
        x = 0.35 + 0.0 * i
    pans(L, 2.85, 3.75, [("#22120c", "#1a0d08", "#2f1a10"), ("#e9e2c0", "#f6f0d4"), ("#2a1a14", "#3a241a"), ("#e8b45a", "#f0c878")], d=0.30)
    guard(L, 2.80, 3.80, top=1.30)
    bench(L, 0.1, 2.4)
    for i in range(2):                                      # shaker
        m.box(0.35 + 0.45 * i, 1.95, 0.90, 0.65 + 0.45 * i, 2.25, 1.30, ("satin", "#f2f1ee"), skip="B")
        m.box(0.40 + 0.45 * i, 1.94, 1.05, 0.60 + 0.45 * i, 1.95, 1.22, ("satin", "#8a6bb0"), skip="N")
    shelf(L, 0.1, 2.4, 1.52, "jars")
    shelf(L, 0.1, 2.4, 1.92, "cups")
    fridge(L, 2.55, 3.45)
    for i, (r, c) in enumerate(((0.06, "#4a3563"), (0.045, "#4a3563"), (0.075, "#6b4f8a"), (0.05, "#4a3563"), (0.065, "#6b4f8a"))):      # pearls climb the front
        m.lathe((0.35 + 0.16 * i, -0.33, SIGN0 - 0.10 + 0.09 * (i % 2)), [(0.0005, -r), (r * 0.7, -r * 0.7), (r, 0), (r * 0.7, r * 0.7), (0.0005, r)], ("backglass", c), 12)
    lamps(L, [0.75, 2.3], tint=2)
    L.order, L.pickup = 0.75, 3.3


def poke(L):
    m, w = L.m, L.w
    coral, mint = ("satin", "#e8745a"), ("satin", "#bfe3d3")
    shell(L, coral, back=("subway", "#d9efe6"), side=mint, edge=("satin", "#fff8ef"), sign_w=w - 0.4, menus=3)
    counter(L, 0, w - 1.0, ("terrazzo", "#bfe0d2"), ("solidstone", "#fbf8f0"), trim=coral)
    gate(L, w - 1.0, w, coral)
    pans(L, 0.12, 2.0, [("#c4303a", "#d8505a", "#a82430"), ("#f0885a", "#f6a27c", "#e06f42"), ("#f3efe4", "#e8b8a8"), ("#5f8f3a", "#8fb04a"), ("#f0b83a", "#f6cf62"), ("#2f4a34", "#486b4a")], d=0.36)
    guard(L, 0.08, 2.05)
    till(L, 2.45, tips=False)
    bench(L, 0.05, 1.9)
    _bowl(m, 0.4, 1.95, 0.90, 0.12, 0.09, KRAFT, [F("#f3efe4"), F("#c4303a"), F("#5f8f3a"), F("#f0b83a")], 4)
    m.lathe((1.1, 1.98, 0.90), [(0.17, 0), (0.20, 0.05), (0.20, 0.26), (0.16, 0.32), (0.0005, 0.36)], ("satin", "#e9e6dc"), 16)
    shelf(L, 0.05, 1.9, 1.55, "bowls")
    fridge(L, 2.0, 2.85)
    # the snail on the roof edge has been there since it opened
    x, z = w - 0.75, TOP - 0.88 + 0.0
    m.lathe((w - 0.42, -0.42, SIGN0 - 0.22), [(0.0005, -0.0), (0.06, 0.02), (0.075, 0.06), (0.05, 0.11), (0.0005, 0.13)], ("satin", "#1f6f6b"), 12)
    m.cyl((w - 0.58, -0.42, SIGN0 - 0.21), (w - 0.32, -0.42, SIGN0 - 0.21), 0.022, ("satin", "#fff0dc"), 7, caps=True)
    del x, z
    lamps(L, [2.45], tint=2)
    L.order, L.pickup = 2.45, 0.4


def subs(L):
    m, w = L.m, L.w
    brick, blue = ("quarry", "#a85540"), ("satin", "#24507f")
    shell(L, ("satin", "#7a3226"), back=("subway", "#f3ead6"), edge=("satin", "#fff4df"), band=blue)
    counter(L, 0.9, w, brick, STEEL, rail=True)
    gate(L, 0, 0.9, blue)
    m.box(0.9, -0.040, 0.915, w, -0.036, 0.948, ("satin", "#f3cf6a"), skip="N")               # a ruler along the counter
    for i in range(int((w - 0.95) / 0.0254 / 3)):
        x = 0.92 + 0.0762 * i
        m.box(x, -0.0415, 0.925 if i % 4 else 0.916, x + 0.003, -0.040, 0.947, BLACK, skip="NTB")
    pans(L, 1.05, 3.5, [("#6fa04a", "#8fc060"), ("#c4303a", "#d8505a"), ("#e6dcea", "#b58ac0"), ("#7f9f3a", "#a0b84a"), ("#c4502a", "#3f8a3c"), ("#d9b08c", "#c99470"), ("#a8504a", "#8a3a36"), ("#f0d890", "#f6e6b0")], d=0.40)
    guard(L, 1.0, 3.6)
    for i in range(2):                                      # a sub on the line
        x = 3.72
        m.cyl((x - 0.02 + 0.12 * i, 0.10, 0.985), (x - 0.02 + 0.12 * i, 0.43, 0.985), 0.038, F("#c08a4a"), 8, caps=True)
        m.box(x - 0.055 + 0.12 * i, 0.11, 0.985, x + 0.015 + 0.12 * i, 0.42, 1.0, F("#6fa04a"))
    till(L, 4.65)
    bench(L, 0.95, 3.2)
    m.box(1.1, 1.8, 0.90, 1.95, 2.35, 1.42, STEEL, skip="B")                                  # bread oven with a lit window
    m.box(1.16, 1.795, 0.98, 1.75, 1.80, 1.34, ("heat", "#ffb060"), skip="N")
    for i in range(6):
        m.cyl((1.24 + 0.09 * i, 1.79, 1.06), (1.24 + 0.09 * i, 1.79, 1.26), 0.028, F("#b57a3c"), 6)
    shelf(L, 2.05, 3.2, 1.25, "bread")
    shelf(L, 0.95, 3.2, 1.62, "bread")
    shelf(L, 0.95, 3.2, 1.98, "jars")
    fridge(L, 3.3, 4.3, glass=True)
    bench(L, 4.4, w - 0.02)
    # the street sign the shop took its name from (it did not)
    x = w - 0.25
    m.cyl((x, -0.12, 0), (x, -0.12, 2.75), 0.025, ("steel", "#9a9d9e"), 8)
    m.box(x - 0.42, -0.13, 2.50, x + 0.12, -0.11, 2.68, blue)
    L.block(x - 0.05, -0.17, x + 0.05, -0.07, 0, 2.7)
    lamps(L, [4.65], tint=1)
    L.order, L.pickup = 4.65, 5.2


# id: (corner of the stall at its left front, yaw, width, depth, how to draw it, room)
FRONT = 20.25
PLACES = dict(
    taco=((-65.30, FRONT), 0, 5.60, 2.40, taco), wok=((-59.30, FRONT), 0, 6.00, 2.40, wok), halal=((-52.90, FRONT), 0, 4.80, 2.40, halal), chicken=((-47.70, FRONT), 0, 5.00, 2.40, chicken),
    burger=((-42.30, FRONT), 0, 5.80, 2.40, burger), bento=((-36.10, FRONT), 0, 5.20, 2.40, bento), coffee=((-71.35, 17.60), 90, 5.90, 2.40, coffee), boba=((-69.40, 4.60), 90, 4.60, 2.40, boba),
    poke=((-30.30, 8.10), 0, 3.80, 2.40, poke), subs=((-32.90, 16.90), -90, 5.60, 2.40, subs))
_ = rounded


def build(B, h):
    """Draws all ten; returns {id: Local} with the order and pick-up points."""
    out = {}
    for id, (at, yaw, w, d, draw) in PLACES.items():
        L = Local(B, id, at, yaw, h, w, d)
        draw(L)
        L.done()
        n = 3 if w > 4 else 2
        L.staff = [(L.order, 1.02)] + [(w * (i + 0.6) / n, 1.18) for i in range(n - 1)]
        out[id] = L
    return out
