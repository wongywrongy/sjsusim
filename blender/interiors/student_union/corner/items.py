"""Instanced pieces of the corner: chairs, tables, booths, what lies on them, what stands along the walls and hangs from the ceiling.
Same format as kit/furniture.py. Two differences: seats have no `spots` here, because layout.py writes every seat into the building's
file with an id that stays; and `hide` is the distance from which small things are not drawn at all."""
import math

import numpy as np

from ...kit.furniture import ALU, BLACK, CHROME, DARK, cushion, ring, rounded, sheet, shell
from ...kit.mesh import Mesh, rect
from . import art  # noqa: F401  (its places on the sheets)
from .shops import SHOPS

PALE = ("oak", "#dfe8f6")
PAINT = ("satin", "#ffffff", True)
CLOTH = ("fabric", "#ffffff", True)
PAPER, KRAFT = ("paper", "#f4f1ea"), ("kraft", "#c49a68")
FAR_LEG = ("chrome", "#8d8f91")


def item(m, size, f=None, **k):
    d = dict(mesh={"": m}, size=size, **k)
    if f:
        d["mesh"]["_lod1"] = f
    return d


def box4(f, x, y, h0, h1, w, surf, splay=0.0):
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.bar((sx * (x + splay), sy * (y + splay), h0), (sx * x, sy * y, h1), w, w, surf, caps=False)


# ---------------------------------------------------------------------------------------------------------- seating
def chair_ply():
    """Bent beech on chrome legs, as in the hall's photo: seat and back in one sheet with a waist."""
    m, f = Mesh(), Mesh()
    c = ("oak", "#ffffff", True)
    line = [(0.225, 0.424), (0.205, 0.447), (0.11, 0.452), (0.0, 0.442), (-0.10, 0.440), (-0.165, 0.462), (-0.200, 0.53), (-0.222, 0.62), (-0.242, 0.72), (-0.262, 0.81), (-0.272, 0.838)]
    shell(m, line, [0.36, 0.40, 0.42, 0.42, 0.39, 0.33, 0.28, 0.33, 0.39, 0.38, 0.33], c, 0.011, bow=0.03, dish=0.010, nj=5)
    for sy in (-1, 1):
        m.tube([(0.225, sy * 0.225, 0.0), (0.165, sy * 0.165, 0.425), (-0.13, sy * 0.165, 0.425), (-0.235, sy * 0.225, 0.0)], 0.0105, CHROME, 6)
        for x in (0.225, -0.235):
            m.cyl((x, sy * 0.225, 0.0), (x, sy * 0.225, 0.022), 0.015, BLACK, 6)
    for x in (0.13, -0.10):
        m.cyl((x, -0.165, 0.425), (x, 0.165, 0.425), 0.008, CHROME, 5)
    f.box(-0.15, -0.20, 0.435, 0.22, 0.20, 0.452, c)
    back(f, c, 0.17, 0.19, -0.165, -0.268, 0.45, 0.835)
    box4(f, 0.165, 0.165, 0.0, 0.43, 0.018, FAR_LEG, 0.055)
    return item(m, [0.5, 0.46, 0.84], f, solid=[[-0.24, -0.2, 0.2, 0.2, 0, 0.83]], lod=7, tints=["#dfe8f6", "#c6cddc", "#a7a8b1", "#76727a"])


def back(f, c, w0, w1, x0, x1, z0, z1):
    q = [(x0, -w0, z0), (x1, -w1, z1), (x1, w1, z1), (x0, w0, z0)]
    f.face(q, c)
    f.face(q[::-1], c)


def chair_poly():
    """Moulded plastic with a slot in the back, on four round legs of the same colour family."""
    m, f = Mesh(), Mesh()
    line = [(0.225, 0.428), (0.20, 0.450), (0.10, 0.452), (0.0, 0.444), (-0.12, 0.446), (-0.17, 0.470), (-0.195, 0.53)]
    shell(m, line, [0.40, 0.43, 0.45, 0.45, 0.43, 0.42, 0.42], PAINT, 0.014, bow=0.02, dish=0.012, nj=5)
    shell(m, [(-0.205, 0.60), (-0.225, 0.68), (-0.245, 0.76), (-0.262, 0.82)], [0.42, 0.43, 0.42, 0.37], PAINT, 0.014, bow=0.035, nj=5)
    for sy in (-1, 1):
        m.tube([(-0.185, sy * 0.20, 0.50), (-0.198, sy * 0.202, 0.56), (-0.215, sy * 0.202, 0.64)], 0.012, PAINT, 6)
    box = [(0.235, 0.215), (-0.225, 0.215)]
    for x, y in box:
        for sy in (-1, 1):
            m.cyl((x, sy * y, 0), (x * 0.74, sy * 0.17, 0.44), 0.013, ("powder", "#c9cbc8"), 7, r2=0.017)
    f.box(-0.17, -0.21, 0.432, 0.22, 0.21, 0.45, PAINT)
    back(f, PAINT, 0.20, 0.20, -0.17, -0.258, 0.45, 0.82)
    box4(f, 0.17, 0.17, 0.0, 0.43, 0.022, ("powder", "#c9cbc8"), 0.05)
    return item(m, [0.5, 0.46, 0.83], f, solid=[[-0.24, -0.21, 0.2, 0.21, 0, 0.82]], lod=7, tints=["#e8e4d8", "#d9803a", "#2f7f7a", "#3a4650", "#c7a93c", "#8a2f35"])


def chair_metal():
    """Stamped steel cafe chair, chipped paint, three slats."""
    m, f = Mesh(), Mesh()
    m.slab(rounded(0.36, 0.36, 0.05, 3), 0.442, 0.456, PAINT)
    for sy in (-1, 1):
        m.tube([(0.20, sy * 0.20, 0), (0.16, sy * 0.165, 0.44)], 0.013, PAINT, 6)
        m.tube([(-0.22, sy * 0.20, 0), (-0.165, sy * 0.165, 0.44), (-0.19, sy * 0.17, 0.62), (-0.23, sy * 0.155, 0.80), (-0.243, sy * 0.10, 0.845)], 0.013, PAINT, 6)
    m.cyl((-0.243, -0.10, 0.845), (-0.243, 0.10, 0.845), 0.013, PAINT, 6)
    for y in (-0.07, 0.0, 0.07):
        m.bar((-0.17, y, 0.456), (-0.240, y, 0.84), 0.035, 0.004, PAINT, up=(1, 0, 0))
    for x in (0.18, -0.19):
        m.cyl((x, -0.18, 0.22), (x, 0.18, 0.22), 0.007, PAINT, 5)
    f.box(-0.18, -0.18, 0.44, 0.18, 0.18, 0.456, PAINT)
    back(f, PAINT, 0.10, 0.13, -0.18, -0.243, 0.456, 0.85)
    box4(f, 0.165, 0.165, 0.0, 0.44, 0.022, PAINT, 0.035)
    return item(m, [0.48, 0.42, 0.85], f, solid=[[-0.23, -0.19, 0.19, 0.19, 0, 0.84]], lod=7, tints=["#8f979b", "#24564f", "#a63f2a", "#22272b", "#d5ac3c"])


def stool():
    m, f = Mesh(), Mesh()
    m.lathe((0, 0, 0), [(0.150, 0.722), (0.168, 0.732), (0.168, 0.752), (0.150, 0.760)], ("oak", "#ffffff", True), 16)
    m.flat(ring(0.150, 16), 0.760, ("oak", "#ffffff", True))
    m.flat(ring(0.150, 10), 0.722, ("oak", "#ffffff", True), up=False)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        c, s = math.cos(a), math.sin(a)
        m.cyl((0.245 * c, 0.245 * s, 0), (0.12 * c, 0.12 * s, 0.722), 0.012, DARK, 6)
    r = 0.200
    m.tube([(r * math.cos(math.radians(45 + 90 * i)), r * math.sin(math.radians(45 + 90 * i)), 0.27) for i in range(4)], 0.008, DARK, 5, closed=True)
    f.prism(ring(0.168, 7), 0.725, 0.76, ("oak", "#ffffff", True), top=("oak", "#ffffff", True), bottom=("oak", "#c0c0c0", True))
    box4(f, 0.085, 0.085, 0.0, 0.725, 0.02, DARK, 0.09)
    return item(m, [0.42, 0.42, 0.76], f, solid=[[-0.17, -0.17, 0.17, 0.17, 0, 0.76]], lod=7, tints=["#c6cddc", "#76727a", "#dfe8f6"])


def booth():
    """Bench for two, 1.2 m along y, buttoned back in stripes, wooden end panel and top rail."""
    m, f = Mesh(), Mesh()
    v = ("leather", "#ffffff", True)
    m.box(-0.30, -0.60, 0.0, 0.22, 0.60, 0.09, ("rubber", "#1d1c1b"), skip="TBW")
    m.box(-0.32, -0.60, 0.09, 0.26, 0.60, 0.33, ("laminate", "#6d4a30"), skip="TBW")
    cushion(m, -0.20, -0.595, 0.31, 0.595, 0.33, 0.47, v, 0.035)
    n = 8
    for i in range(n):                                      # upholstered channels
        y0, y1 = -0.595 + 1.19 * i / n, -0.595 + 1.19 * (i + 1) / n
        g = [[(-0.185 - 0.075 * t + 0.022 * math.sin(math.pi * u) , y1 + (y0 - y1) * u, 0.45 + 0.60 * t) for u in (0, 0.25, 0.5, 0.75, 1)][::-1] for t in (0, 1)]
        sheet(m, g, v, 0.01, closed=True)
    m.box(-0.36, -0.60, 0.30, -0.27, 0.60, 1.06, ("laminate", "#6d4a30"), skip="B")
    m.box(-0.38, -0.61, 1.06, -0.20, 0.61, 1.10, PALE)
    for y0, y1 in ((-0.62, -0.598), (0.598, 0.62)):
        m.prism([(-0.36, y0), (0.24, y0), (0.24, y1), (-0.36, y1)], 0.0, 0.34, ("laminate", "#6d4a30"), top=("laminate", "#6d4a30"))
        m.prism([(-0.36, y0), (-0.16, y0), (-0.16, y1), (-0.36, y1)], 0.34, 1.06, ("laminate", "#6d4a30"))
    f.box(-0.32, -0.61, 0.0, 0.29, 0.61, 0.47, v, skip="B")
    f.box(-0.38, -0.61, 0.0, -0.20, 0.61, 1.10, v, skip="B", top=PALE)
    return item(m, [0.7, 1.24, 1.1], f, solid=[[-0.38, -0.61, 0.28, 0.61, 0, 1.1]], lod=9, tints=["#8c3b2e", "#2f5d5a", "#3a4a63", "#a9742c"])


# ---------------------------------------------------------------------------------------------------------- tables
def _tee(m, x, h, w=0.62):
    m.bar((x, -w / 2, 0.022), (x, w / 2, 0.022), 0.07, 0.028, DARK)
    m.bar((x, 0, 0.02), (x, 0, h), 0.07, 0.045, DARK, up=(1, 0, 0), caps=False)
    m.box(x - 0.03, -w * 0.42, h - 0.02, x + 0.03, w * 0.42, h, DARK, skip="T")
    for sy in (-1, 1):
        m.cyl((x, sy * (w / 2 - 0.02), 0), (x, sy * (w / 2 - 0.02), 0.012), 0.02, BLACK, 6)


def _rect(w, d, h, top, edge, legs, ts=None):
    m, f = Mesh(), Mesh()
    m.slab(rounded(w, d, 0.03, 2), h - 0.03, h, top, edge=edge, bottom=("laminate", "#a58c6a"))
    for x in legs:
        _tee(m, x, h - 0.03, d * 0.86)
        f.box(x - 0.03, -d * 0.40, 0, x + 0.03, d * 0.40, 0.03, DARK, skip="B")
        f.box(x - 0.03, -0.03, 0.03, x + 0.03, 0.03, h - 0.03, DARK, skip="TB")
    f.box(-w / 2, -d / 2, h - 0.03, w / 2, d / 2, h, top)
    return item(m, [w, d, h], f, solid=[[-w / 2 + 0.04, -d / 2 + 0.04, w / 2 - 0.04, d / 2 - 0.04, 0, h]], lod=9, **(dict(tints=ts) if ts else {}))


TOPS = ["#8f9190", "#b9b6ab", "#d8cdb8", "#a08a6c"]
table_rect = lambda: _rect(1.2, 0.72, 0.742, ("laminate", "#ffffff", True), PALE, (-0.40, 0.40), TOPS)
table_booth = lambda: _rect(1.2, 0.68, 0.745, ("laminate", "#ffffff", True), ("steel", "#c4c6c8"), (0.0,), TOPS)
table_sq = lambda: _rect(0.72, 0.72, 0.742, ("laminate", "#ffffff", True), PALE, (0.0,), TOPS)
table_comm = lambda: _rect(2.4, 0.80, 1.05, ("oak", "#c0c4d0"), ("oak", "#a9aab2"), (-0.95, 0.95))


def table_round():
    m, f = Mesh(), Mesh()
    t = ("laminate", "#ffffff", True)
    m.slab(ring(0.535, 28), 0.714, 0.742, t, edge=PALE, bottom=("laminate", "#a58c6a"))
    m.cyl((0, 0, 0.03), (0, 0, 0.714), 0.036, DARK, 12)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        m.bar((0, 0, 0.055), (0.36 * math.cos(a), 0.36 * math.sin(a), 0.02), 0.06, 0.03, DARK)
    f.slab(ring(0.535, 10), 0.714, 0.742, t)
    f.box(-0.035, -0.035, 0, 0.035, 0.035, 0.714, DARK, skip="TB")
    f.box(-0.25, -0.25, 0.0, 0.25, 0.25, 0.025, DARK, skip="B")
    return item(m, [1.07, 1.07, 0.74], f, solid=[[-0.40, -0.40, 0.40, 0.40, 0, 0.74]], lod=9, tints=TOPS)


# ------------------------------------------------------------------------------------------------- on the tables
def _tray(m, liner=True):
    c = ("plastic", "#ffffff", True)
    m.flat(rect(-0.13, -0.19, 0.13, 0.19), 0.006, c)
    o, i = rect(-0.15, -0.21, 0.15, 0.21), rect(-0.13, -0.19, 0.13, 0.19)
    for k in range(4):
        j = (k + 1) % 4
        m.face([(*o[k], 0.022), (*o[j], 0.022), (*i[j], 0.006), (*i[k], 0.006)], c)
        m.face([(*o[j], 0.022), (*o[k], 0.022), (*i[k], 0.0), (*i[j], 0.0)], c)
    if liner:
        a = [(-0.115, 0.178, 0.0075), (-0.122, -0.170, 0.0075), (0.118, -0.176, 0.0075), (0.124, 0.170, 0.0075)]
        from ...kit import signs
        m.face(a, "note1", uv=signs.uv("l.tray"))


def _cup(m, x, y, z, r, h, surf, lid=None, band=None, straw=None, fill=None, n=12):
    m.cyl((x, y, z), (x, y, z + h), r * 0.76, surf, n, r2=r)
    if band:                                                # the shop's name goes round
        from ...kit import signs
        name = "cup." + band
        a, b, c, d = signs.uv(name)
        z0, z1 = z + h * 0.30, z + h * 0.74
        for i in range(n):
            w = [2 * math.pi * (i + e) / n for e in (0, 1)]
            p = [(x + math.cos(q) * r * s, y + math.sin(q) * r * s, zz) for q, zz, s in ((w[0], z0, 0.845), (w[1], z0, 0.845), (w[1], z1, 0.95), (w[0], z1, 0.95))]
            t = [((i % (n // 2)) + e) / (n // 2) for e in (0, 1)]
            u = [(a[0] + (b[0] - a[0]) * e, v) for e, v in ((t[0], a[1]), (t[1], a[1]), (t[1], c[1]), (t[0], c[1]))]
            m.face(p, "note2", uv=u)
    if fill:
        m.cyl((x, y, z + 0.004), (x, y, z + h * 0.82), r * 0.72, fill, n, r2=r * 0.92)
        m.flat([(x + r * 0.92 * q, y + r * 0.92 * s) for q, s in ring(1, n)], z + h * 0.82, fill)
    if lid:
        m.cyl((x, y, z + h), (x, y, z + h + 0.008), r * 1.05, lid, n, r2=r * 0.98)
        m.flat([(x + r * 0.98 * q, y + r * 0.98 * s) for q, s in ring(1, n)], z + h + 0.008, lid)
    elif not fill:
        m.flat([(x + r * 0.9 * q, y + r * 0.9 * s) for q, s in ring(1, n)], z + h * 0.86, ("liquid", "#4a2614"))
    if straw:
        m.cyl((x + r * 0.2, y, z + h * 0.4), (x + r * 0.55, y + r * 0.2, z + h + 0.085), 0.0042, straw, 5)


def _wad(m, x, y, z, s, seed, surf=PAPER):
    """A crumpled napkin."""
    rng = np.random.default_rng(seed)
    n, k = 7, 4
    g = np.zeros((k, n + 1, 3))
    for i in range(k):
        t = math.pi * (i + 0.35) / (k - 0.3)
        for j in range(n):
            a = 2 * math.pi * j / n
            r = s * float(rng.uniform(0.65, 1.15))
            g[i, j] = (x + math.sin(t) * math.cos(a) * r, y + math.sin(t) * math.sin(a) * r, z + max(0.0, s * 0.55 - math.cos(t) * r * 0.55))
        g[i, n] = g[i, 0]
    # flat facets, each a little lighter or darker, and a printed stripe: crumpled paper, not a lump of plaster
    kind, tint = surf[0], [int(surf[1][q:q + 2], 16) for q in (1, 3, 5)]
    mid = np.array([x, y, z + s * 0.45])
    for i in range(k - 1):
        for j in range(n):
            a, b, c, d = g[i, j], g[i, j + 1], g[i + 1, j + 1], g[i + 1, j]
            for t in ((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d)):
                nn = np.cross(t[1] - t[0], t[2] - t[0])
                if np.linalg.norm(nn) < 1e-7:
                    continue
                out = nn @ (np.mean(t, 0) - mid) > 0
                f = float(rng.uniform(0.60, 1.0)) * (0.80 if i == 0 else 1.0)
                col = [183, 58, 44] if j == 2 and i == 1 else tint
                m.face([tuple(float(e) for e in p) for p in (t if out else t[::-1])], (kind, "#%02x%02x%02x" % tuple(int(e * f) for e in col)))


def _burger(m, x, y, z):
    m.lathe((x, y, z), [(0.042, 0.0), (0.050, 0.008), (0.050, 0.018)], ("food", "#c98a45"), 12)
    m.lathe((x, y, z), [(0.050, 0.018), (0.056, 0.022), (0.053, 0.026)], ("food", "#5f8f3a"), 12)
    m.lathe((x, y, z), [(0.053, 0.026), (0.053, 0.036)], ("food", "#4a2a1a"), 12)
    m.lathe((x, y, z), [(0.052, 0.036), (0.052, 0.050), (0.040, 0.066), (0.020, 0.074), (0.0005, 0.076)], ("food", "#cf8f45"), 12)


def _fries(m, x, y, z, seed=3):
    rng = np.random.default_rng(seed)
    m.prism([(x - 0.02, y - 0.04), (x + 0.02, y - 0.04), (x + 0.02, y + 0.04), (x - 0.02, y + 0.04)], z, z + 0.055, ("paper", "#b3262c"))
    for i in range(14):
        a, b = float(rng.uniform(-0.015, 0.015)), float(rng.uniform(-0.034, 0.034))
        m.bar((x + a, y + b, z + 0.03), (x + a * 1.9, y + b * 1.25, z + float(rng.uniform(0.075, 0.11))), 0.008, 0.008, ("food", "#e2b04a"))


def _bowl(m, x, y, z, r, h, surf, food, seed=1, n=16):
    m.lathe((x, y, z), [(r * 0.62, 0), (r, h), (r * 1.03, h)], surf, n)
    m.lathe((x, y, z), [(r * 0.98, h), (r * 0.6, 0.008)][::-1][::-1], surf, n)
    m.flat([(x + r * 0.90 * a, y + r * 0.90 * b) for a, b in ring(1, n)], z + h * 0.78, food[0])
    rng = np.random.default_rng(seed)
    for i in range(16):
        q, w = float(rng.uniform(0, 6.28)), float(rng.uniform(0, 0.72)) * r
        s = float(rng.uniform(0.008, 0.017))
        c = (x + w * math.cos(q), y + w * math.sin(q), z + h * 0.78)
        m.lathe(c, [(s, 0), (s * 0.8, s * 0.7), (0.0005, s)], food[1 + i % (len(food) - 1)], 6)


F = lambda c: ("food", c)


def tray_burger():
    m, f = Mesh(), Mesh()
    _tray(m)
    m.flat([(-0.02 + 0.075 * a, -0.09 + 0.075 * b) for a, b in ring(1, 7)], 0.0095, ("paper", "#dfe9ea"))
    _burger(m, -0.02, -0.09, 0.010)
    _fries(m, 0.035, 0.035, 0.008)
    _cup(m, -0.05, 0.13, 0.008, 0.042, 0.135, PAPER, ("plastic", "#eef0ee"), "burger", ("plastic", "#b3262c"))
    _wad(m, 0.07, -0.15, 0.008, 0.035, 4)
    return _far(m, f, 0.30, 0.42, 0.10)


def _far(m, f, w, d, h, tint=True, hide=17, lod=5):
    f.box(-w / 2, -d / 2, 0, w / 2, d / 2, 0.02, ("plastic", "#ffffff", True) if tint else KRAFT, skip="B")
    f.box(-w * 0.2, -d * 0.35, 0.02, w * 0.25, d * 0.02, h * 0.8, F("#b98a55"), skip="B")
    f.box(-w * 0.3, d * 0.2, 0.02, 0.0, d * 0.42, h * 1.3, PAPER, skip="B")
    return item(m, [w, d, h], f, lod=lod, hide=hide, **(dict(tints=["#a8432a", "#3c4043", "#6d4a30", "#2f5d5a"]) if tint else {}))


def tray_bowl():
    m, f = Mesh(), Mesh()
    _tray(m)
    _bowl(m, 0.0, -0.05, 0.008, 0.085, 0.065, KRAFT, [F("#e8dcc0"), F("#8a4a22"), F("#c9862e"), F("#6b8f3a"), F("#f2efe6")])
    for k in (0, 1):
        m.bar((-0.12, 0.075 + 0.012 * k, 0.012), (0.11, 0.082 + 0.016 * k, 0.012), 0.005, 0.005, ("oak", "#ffdcae"))
    _cup(m, 0.03, 0.145, 0.008, 0.038, 0.12, PAPER, ("plastic", "#eef0ee"), "halal", ("plastic", "#f2f2ee"))
    _wad(m, -0.09, 0.14, 0.008, 0.032, 9)
    return _far(m, f, 0.30, 0.42, 0.09)


def tray_done():
    """What is left when somebody forgot the tray return."""
    m, f = Mesh(), Mesh()
    _tray(m)
    _wad(m, 0.05, 0.08, 0.008, 0.045, 11)
    _wad(m, -0.05, 0.12, 0.008, 0.035, 12, ("paper", "#e6c9a0"))
    _wad(m, 0.02, -0.04, 0.008, 0.04, 13)
    a = 0.4
    p, q = (-0.06, -0.13, 0.045), (0.045, -0.13 + 0.09 * a, 0.045)
    mix = lambda t: tuple(p[i] + (q[i] - p[i]) * t for i in range(3))
    rad = lambda t: 0.030 + 0.010 * t
    for t0, t1, c in ((0, 0.28, PAPER), (0.28, 0.40, ("paper", "#e0aa24")), (0.40, 0.80, ("paper", "#b8402c")), (0.80, 0.92, ("paper", "#e0aa24")), (0.92, 1, PAPER)):
        m.cyl(mix(t0), mix(t1), rad(t0), c, 10, r2=rad(t1))
    m.cyl(mix(-0.002), mix(0.0), 0.030, ("paper", "#cfcabd"), 10, r2=0.030, caps=True)
    m.cyl(mix(0.985), mix(0.99), 0.037, ("liquid", "#5a4436"), 10, r2=0.037, caps=True)      # the dark inside
    for x, y, c in ((0.08, -0.02, "#a8231a"), (-0.09, 0.02, "#e8b52e")):
        m.box(x - 0.025, y - 0.012, 0.008, x + 0.025, y + 0.012, 0.012, ("plastic", c), skip="B")
    return _far(m, f, 0.30, 0.42, 0.07)


def shelf_wall():
    """The shop shelf against a wall: nobody stands behind it."""
    from ...kit.furniture import ITEMS as shared
    d = shared["shelf_goods"]()
    d["spots"] = [s for s in d["spots"] if s["p"][0] > 0]
    return d


def tray_empty():
    m = Mesh()
    _tray(m, False)
    return item(m, [0.30, 0.42, 0.022], hide=16, tints=["#a8432a", "#3c4043", "#6d4a30", "#2f5d5a"])


def clam():
    """Take-out box, open, half eaten."""
    m, f = Mesh(), Mesh()
    r = rect(-0.10, -0.10, 0.10, 0.10)
    i = rect(-0.085, -0.085, 0.085, 0.085)
    for k in range(4):
        j = (k + 1) % 4
        m.face([(*i[k], 0), (*i[j], 0), (*r[j], 0.045), (*r[k], 0.045)], KRAFT)
        m.face([(*i[j], 0.004), (*i[k], 0.004), (*r[k], 0.045), (*r[j], 0.045)], KRAFT)
    m.face([(-0.10, -0.10, 0.045), (-0.10, 0.10, 0.045), (-0.165, 0.09, 0.21), (-0.165, -0.09, 0.21)][::-1], KRAFT)
    m.face([(-0.10, -0.10, 0.045), (-0.10, 0.10, 0.045), (-0.165, 0.09, 0.21), (-0.165, -0.09, 0.21)], KRAFT)
    m.flat(i, 0.012, F("#efe6cf"))
    rng = np.random.default_rng(8)
    for k in range(18):
        x, y, s = float(rng.uniform(-0.07, 0.075)), float(rng.uniform(-0.075, 0.03)), float(rng.uniform(0.010, 0.022))
        m.lathe((x, y, 0.012), [(s, 0), (s * 0.85, s * 0.7), (0.0005, s * 1.05)], F(["#a85f28", "#7d3f1c", "#5f8f3a", "#d9a23c"][k % 4]), 6)
    m.bar((0.02, 0.05, 0.03), (0.13, 0.12, 0.055), 0.012, 0.003, ("plastic", "#f2f2ee"))
    f.box(-0.10, -0.10, 0, 0.10, 0.10, 0.045, KRAFT, skip="B", top=F("#a0713c"))
    f.face([(-0.10, -0.10, 0.045), (-0.10, 0.10, 0.045), (-0.165, 0.09, 0.21), (-0.165, -0.09, 0.21)], KRAFT)
    return item(m, [0.3, 0.2, 0.21], f, lod=5, hide=15)


def cup_soda():
    m = Mesh()
    _cup(m, 0, 0, 0, 0.044, 0.15, PAPER, ("plastic", "#eef0ee"), "taco", ("plastic", "#f0a33a"), n=12)
    return item(m, [0.09, 0.09, 0.24], hide=14)


def cup_coffee():
    m = Mesh()
    _cup(m, 0, 0, 0, 0.042, 0.115, PAPER, ("plastic", "#2b2d2e"), "coffee", n=12)
    m.cyl((0, 0, 0.123), (0, 0, 0.133), 0.034, ("plastic", "#2b2d2e"), 12, r2=0.032)
    m.flat(ring(0.032, 12), 0.133, ("plastic", "#2b2d2e"))
    return item(m, [0.09, 0.09, 0.13], hide=14)


def cup_boba():
    m = Mesh()
    _cup(m, 0, 0, 0, 0.045, 0.16, "cup_clear", ("plastic", "#e9e4f2"), None, ("plastic", "#d2374a"), ("liquid", "#c99b72"), n=12)
    rng = np.random.default_rng(6)
    for i in range(16):
        a, r = float(rng.uniform(0, 6.28)), 0.034
        m.lathe((r * math.cos(a), r * math.sin(a), 0.008 + 0.009 * (i % 3)), [(0.004, 0), (0.006, 0.005), (0.0005, 0.010)], ("liquid", "#1d100b"), 5)
    return item(m, [0.09, 0.09, 0.25], hide=14)


def bottle():
    m = Mesh()
    m.lathe((0, 0, 0), [(0.034, 0.0), (0.036, 0.02), (0.036, 0.17), (0.030, 0.20), (0.020, 0.215), (0.020, 0.235)], ("powder", "#ffffff", True), 12)
    m.lathe((0, 0, 0), [(0.024, 0.235), (0.024, 0.262), (0.0005, 0.264)], BLACK, 10)
    return item(m, [0.07, 0.07, 0.26], hide=13, tints=["#2f6f9e", "#d9803a", "#e6e4dc", "#3a4650", "#7f9f6a"])


def napkins():
    m = Mesh()
    for i, (a, x, y) in enumerate(((0, 0, 0), (14, 0.02, 0.01), (-21, -0.015, 0.03))):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        q = [(x + c * u - s * v, y + s * u + c * v) for u, v in rect(-0.065, -0.065, 0.065, 0.065)]
        m.flat(q, 0.002 + 0.002 * i, ("paper", ("#d9d4c6", "#e4dfd2", "#efebe0")[i]))
        for (u0, v0, u1, v1), k in (((-0.0008, -0.065, 0.0008, 0.065), "#b9b3a4"), ((-0.065, -0.0008, 0.065, 0.0008), "#b9b3a4"), ((-0.065, 0.046, 0.065, 0.053), "#b8402c"), ((-0.065, 0.056, 0.065, 0.058), "#b8402c")):
            m.flat([(x + c * u - s * v, y + s * u + c * v) for u, v in rect(u0, v0, u1, v1)], 0.0027 + 0.002 * i, ("paper", k))       # folds and a printed edge
    _wad(m, 0.09, -0.05, 0.0, 0.04, 21)
    _wad(m, -0.08, -0.08, 0.0, 0.03, 22, ("paper", "#e9d3b0"))
    return item(m, [0.24, 0.2, 0.05], hide=12)


def sauces():
    """Dispenser, ketchup, mustard, a green one nobody trusts."""
    m, f = Mesh(), Mesh()
    m.box(-0.045, -0.07, 0, 0.045, 0.07, 0.13, ("steel", "#c9cbcc"), skip="B")
    m.box(0.045, -0.05, 0.03, 0.056, 0.05, 0.10, PAPER, skip="W")
    for i, c in enumerate(("#b5281c", "#e0aa24", "#4f7f2f")):
        x, y = 0.0 + 0.055 * (i - 1), 0.125 + 0.012 * (i % 2)
        m.lathe((x, y, 0), [(0.026, 0), (0.028, 0.02), (0.028, 0.12), (0.014, 0.145), (0.006, 0.185), (0.0005, 0.186)], ("plastic", c), 9)
    f.box(-0.045, -0.07, 0, 0.045, 0.07, 0.13, ("steel", "#c9cbcc"), skip="B")
    f.box(-0.08, 0.10, 0, 0.08, 0.15, 0.15, ("plastic", "#b5281c"), skip="B")
    return item(m, [0.17, 0.24, 0.19], f, lod=5, hide=14)


def _laptop(screen):
    def make():
        m, f = Mesh(), Mesh()
        c = ("alu", "#ffffff", True)
        m.box(-0.11, -0.155, 0.0, 0.11, 0.155, 0.014, c, skip="B")
        m.flat(rect(-0.03, -0.135, 0.085, 0.135)[::1], 0.0145, ("plastic", "#2a2c2e"))
        m.flat(rect(-0.10, -0.05, -0.045, 0.05), 0.0145, ("alu", "#d5d7d8"))
        a = math.radians(108)
        top = (0.11 + 0.21 * -math.cos(a), 0.014 + 0.21 * math.sin(a))
        p = [(0.108, 0.155, 0.014), (0.108, -0.155, 0.014), (top[0], -0.155, top[1]), (top[0], 0.155, top[1])]
        from ...kit import signs
        m.face(p, "screen2", uv=signs.uv(screen))
        o = [(x + 0.006, y, z) for x, y, z in p]
        m.face(o[::-1], c)
        for i in range(4):
            j = (i + 1) % 4
            m.face([p[j], p[i], o[i], o[j]], BLACK)
        for k, (y, z, col) in enumerate(((0.05, 0.10, "#f0c21c"), (-0.07, 0.13, "#b3262c"), (0.09, 0.05, "#3f8a3c"))):       # stickers
            x = 0.115 + (top[0] - 0.108) * (z - 0.014) / (top[1] - 0.014)
            m.face([(x + 0.0008, y + 0.02 * u, z + 0.016 * w) for u, w in ((1, -1), (1, 1), (-1, 1), (-1, -1))][::-1], ("paper", col))
        f.box(-0.11, -0.155, 0, 0.11, 0.155, 0.014, c, skip="B")
        f.face(p, "screen2", uv=signs.uv(screen))
        f.face(o[::-1], c)
        return item(m, [0.3, 0.31, 0.22], f, lod=6, hide=20, tints=["#c9cbcc", "#5b6064", "#d9c3ae"])
    return make


def phone():
    m = Mesh()
    from ...kit import signs
    m.box(-0.036, -0.075, 0, 0.036, 0.075, 0.008, BLACK, skip="BT")
    m.face([(0.036, -0.075, 0.008), (0.036, 0.075, 0.008), (-0.036, 0.075, 0.008), (-0.036, -0.075, 0.008)], BLACK)
    m.face([(-0.033, 0.071, 0.0085), (-0.033, -0.071, 0.0085), (0.033, -0.071, 0.0085), (0.033, 0.071, 0.0085)], "screen2", uv=[signs.uv("d.phone")[i] for i in (3, 0, 1, 2)])
    return item(m, [0.07, 0.15, 0.01], hide=10)


def books():
    m, f = Mesh(), Mesh()
    from ...kit import signs
    z = 0.0
    for i, (c, t, a) in enumerate((("b.chem", 0.045, 8), ("b.econ", 0.03, -12), ("b.calc", 0.035, 4))):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        q = [(ca * u - sa * v, sa * u + ca * v) for u, v in rect(-0.12, -0.09, 0.12, 0.09)]
        cov = ("satin", ("#2f6f7a", "#8c3b2e", "#e0b13f")[i])
        for k in range(4):
            m.upright(q[k], q[(k + 1) % 4], z + 0.003, z + t - 0.003, PAPER if k != 3 else cov)
        m.face([(*p, z + t) for p in (q[1], q[2], q[3], q[0])], "note2", uv=signs.uv(c))
        z += t
    f.box(-0.12, -0.09, 0, 0.12, 0.09, z, ("satin", "#8c5b3e"), skip="B")
    return item(m, [0.26, 0.2, z], f, lod=6, hide=16)


def notebook():
    m = Mesh()
    from ...kit import signs
    m.box(-0.10, -0.15, 0, 0.10, 0.15, 0.008, PAPER, skip="B")
    for y0, y1 in ((-0.148, -0.002), (0.002, 0.148)):
        m.face([(-0.098, y1, 0.009), (-0.098, y0, 0.009), (0.098, y0, 0.009), (0.098, y1, 0.009)], "note2", uv=signs.uv("b.note"))
    m.cyl((-0.04, 0.17, 0.006), (0.09, 0.165, 0.006), 0.004, ("plastic", "#1f4f9e"), 5, caps=True)
    return item(m, [0.2, 0.32, 0.01], hide=12)


def cone():
    """Table number on a stand: somebody still waits."""
    m = Mesh()
    m.cyl((0, 0, 0), (0, 0, 0.012), 0.04, ("steel", "#c9cbcc"), 12, caps=True)
    m.cyl((0, 0, 0.012), (0, 0, 0.19), 0.003, CHROME, 5)
    m.box(-0.003, -0.045, 0.19, 0.003, 0.045, 0.27, ("plastic", "#ffffff", True))
    return item(m, [0.08, 0.09, 0.27], hide=15, tints=["#d99a1c", "#1f8a86", "#e8745a"])


# --------------------------------------------------------------------------------------------- bags, jackets, floor
def backpack():
    m, f = Mesh(), Mesh()
    g = []
    prof = [(0.0, 0.92, 0.80), (0.05, 1.0, 1.0), (0.20, 1.0, 1.0), (0.32, 0.93, 0.85), (0.40, 0.72, 0.55), (0.43, 0.35, 0.2)]
    n = 12
    for z, a, b in prof:
        row = []
        for j in range(n + 1):
            q = 2 * math.pi * j / n
            c, s = math.cos(q), math.sin(q)
            k = lambda t: math.copysign(abs(t) ** 0.55, t)
            row.append((k(c) * 0.10 * b + 0.05 * z, k(s) * 0.15 * a, z))
        g.append(row)
    sheet(m, [r[::-1] for r in g], CLOTH, 0.001, closed=True)
    m.box(0.09, -0.10, 0.04, 0.145, 0.10, 0.20, CLOTH, skip="WB")
    m.box(0.145, -0.085, 0.165, 0.149, 0.085, 0.172, BLACK, skip="W")
    m.tube([(0.02, -0.03, 0.42), (0.02, -0.025, 0.47), (0.02, 0.025, 0.47), (0.02, 0.03, 0.42)], 0.007, BLACK, 5)
    for sy in (-1, 1):
        m.tube([(-0.02, sy * 0.06, 0.41), (-0.13, sy * 0.08, 0.30), (-0.13, sy * 0.085, 0.12), (-0.08, sy * 0.09, 0.04)], 0.014, BLACK, 5)
    f.box(-0.10, -0.15, 0, 0.11, 0.15, 0.36, CLOTH, skip="B")
    f.box(-0.05, -0.10, 0.36, 0.07, 0.10, 0.43, CLOTH, skip="B")
    return item(m, [0.28, 0.3, 0.46], f, lod=7, hide=28, tints=["#24364f", "#6b2f35", "#3f4a3a", "#2b2d30", "#b98f3a", "#5b6e7d"])


def tote():
    m, f = Mesh(), Mesh()
    g = [[(sx * d * (1 - 0.55 * abs(t) ** 4), 0.19 * t, z) for t in (-1, -0.5, 0, 0.5, 1)] for sx, d, z in ((1, 0.06, 0.0), (1, 0.055, 0.18), (1, 0.03, 0.33))]
    sheet(m, [r for r in g][::-1][::-1], CLOTH, 0.001, closed=True)
    sheet(m, [[(-x, -y, z) for x, y, z in r] for r in g], CLOTH, 0.001, closed=True)
    for sx in (-1, 1):
        m.tube([(sx * 0.03, -0.08, 0.32), (sx * 0.05, -0.05, 0.42), (sx * 0.06, 0.05, 0.42), (sx * 0.03, 0.08, 0.32)], 0.006, CLOTH, 4)
    f.box(-0.05, -0.18, 0, 0.05, 0.18, 0.33, CLOTH, skip="B")
    return item(m, [0.14, 0.38, 0.42], f, lod=7, hide=24, tints=["#e2d6ba", "#2f5d5a", "#a8432a"])


def jacket():
    """A coat over the back of a chair: one draped shell that goes round the back with room to spare, a hem lower behind than in front,
    a collar rolled over the top and two sleeves hanging straight."""
    def coat(m, n, rows, ns):
        def loop(z, front):
            t = (0.875 - z) / 0.45                           # 0 at the shoulders, 1 at the hem
            cx, hw = -0.272 + 0.075 * min(1, t * 1.2), 0.215 + 0.030 * t
            hx = 0.050 + 0.022 * min(1, t * 2)
            row = []
            for j in range(n + 1):
                q = 2 * math.pi * j / n if front else math.pi / 2 + math.pi * j / n
                c, s_ = math.cos(q), math.sin(q)
                k = lambda x, e: math.copysign(abs(x) ** e, x)
                f = 0.008 * t * math.sin(5 * q + 3 * t) + 0.005 * t * math.sin(9 * q + 1)
                row.append((cx + k(c, 0.6) * (hx + f), k(s_, 0.75) * (hw + f), z))
            return row
        top = [[(-0.272 + (x + 0.272) * k, y * k2, z) for x, y, _ in loop(0.872, True)] for k, k2, z in ((0.1, 0.72, 0.893), (0.62, 0.9, 0.889), (0.95, 0.99, 0.875))]
        body = top + [loop(z, True) for z in np.linspace(0.85, 0.655, rows)]
        sheet(m, body, CLOTH, 0.004, closed=True)
        skirt = [loop(z, False) for z in np.linspace(0.657, 0.40, max(3, rows - 1))]
        sheet(m, skirt, CLOTH, 0.004, closed=True)
        for sy in (-1, 1):
            m.tube([(-0.262, sy * 0.185, 0.85), (-0.250, sy * 0.243, 0.79), (-0.225, sy * 0.262, 0.62), (-0.215, sy * 0.258, 0.42)], 0.040, CLOTH, ns, caps=True)
        m.tube([(-0.235, -0.085, 0.868), (-0.262, -0.075, 0.908), (-0.285, 0.0, 0.915), (-0.262, 0.075, 0.908), (-0.235, 0.085, 0.868)], 0.014, CLOTH, max(4, ns - 2), caps=True)
    m, f = Mesh(), Mesh()
    coat(m, 20, 5, 8)
    coat(f, 8, 3, 4)
    return item(m, [0.2, 0.55, 0.6], f, lod=9, hide=30, tints=["#3f4a56", "#7a2f3a", "#b8955a", "#2f5148", "#c8c3b4", "#4c4e52", "#4a6a94"])


def wobble():
    """Napkin folded eight times under one foot of a table."""
    m = Mesh()
    m.box(-0.03, -0.022, 0, 0.03, 0.022, 0.012, PAPER, skip="B")
    m.box(-0.026, -0.02, 0.012, 0.028, 0.018, 0.017, ("paper", "#e6dfd0"), skip="B")
    return item(m, [0.06, 0.045, 0.017], hide=6)


def wet_sign():
    m = Mesh()
    y = ("plastic", "#f0c21c")
    for s in (-1, 1):
        p = [(s * 0.15, -0.14 * s, 0.0), (s * 0.15, 0.14 * s, 0.0), (s * 0.012, 0.11 * s, 0.62), (s * 0.012, -0.11 * s, 0.62)]
        from ...kit import signs
        m.face(p, "note1", uv=signs.uv("l.wet"))
        m.face([(x - s * 0.012, yy, z) for x, yy, z in p][::-1], y)
        for i in range(4):
            j = (i + 1) % 4
            a, b = p[i], p[j]
            m.face([b, a, (a[0] - s * 0.012, a[1], a[2]), (b[0] - s * 0.012, b[1], b[2])], y)
    return item(m, [0.3, 0.28, 0.62], solid=[[-0.13, -0.12, 0.13, 0.12, 0, 0.6]])


def cable():
    """Charger from a table to the wall outlet: 1.6 m along x, with its brick."""
    m = Mesh()
    pts = [(1.60 - 1.55 * t, 0.10 * math.sin(7 * t) * (1 - t) + 0.03 * math.sin(19 * t), 0.006) for t in [i / 12 for i in range(13)]]
    m.tube([(1.62, 0.0, 0.33), (1.605, 0.0, 0.05)] + pts, 0.0035, ("plastic", "#e8e8e4"), 5)
    m.box(-0.02, -0.03, 0, 0.09, 0.03, 0.028, ("plastic", "#e8e8e4"), skip="B")
    m.tube([(-0.02, 0, 0.012), (-0.18, 0.06, 0.006), (-0.24, 0.05, 0.10), (-0.26, 0.02, 0.45), (-0.26, 0.0, 0.74)], 0.003, ("plastic", "#e8e8e4"), 5)
    return item(m, [1.9, 0.2, 0.74], hide=12)


# -------------------------------------------------------------------------------------------------- stands, stations
def station():
    """Landfill, recycling, compost and the tray return in one cabinet, 2.0 m along y."""
    m, f = Mesh(), Mesh()
    w = ("laminate", "#7b6a55")
    m.box(-0.28, -1.0, 0.08, 0.28, 1.0, 1.16, w, skip="B", top=("solidstone", "#d5d2c8"))
    m.box(-0.25, -0.97, 0, 0.24, 0.97, 0.08, ("rubber", "#1d1c1b"), skip="TB")
    for i, (n, c) in enumerate((("s.landfill", "#3a3c3e"), ("s.recycle", "#1f5f9e"), ("s.compost", "#3f8a3c"), ("s.trays", "#c96f1c"))):
        y = -0.75 + 0.5 * i
        m.box(0.28, y - 0.235, 0.12, 0.292, y + 0.235, 0.74, ("laminate", "#8d7b64"), skip="W")
        m.box(0.292, y - 0.02, 0.66, 0.306, y + 0.02, 0.69, "steel", skip="W")
        if i < 3:
            m.box(0.281, y - 0.17, 0.80, 0.286, y + 0.17, 0.98, ("satin", "#0e0f10"), skip="W")
            for a, b, z0, z1 in ((-0.185, -0.17, 0.785, 0.995), (0.17, 0.185, 0.785, 0.995), (-0.185, 0.185, 0.98, 0.995), (-0.185, 0.185, 0.785, 0.80)):
                m.box(0.28, y + a, z0, 0.296, y + b, z1, ("satin", c), skip="W")
        else:
            m.box(0.281, y - 0.19, 0.80, 0.286, y + 0.19, 1.10, ("satin", "#17181a"), skip="W")
            for k in range(7):
                m.box(0.05, y - 0.17, 0.82 + 0.03 * k, 0.29 + 0.012 * (k % 3), y + 0.17, 0.832 + 0.03 * k, ("plastic", ["#a8432a", "#3c4043", "#6d4a30"][k % 3]))
        m.box(-0.10, y - 0.23, 1.16, -0.08, y + 0.23, 1.52, ("satin", c))
        m.picture(n, (-0.079, y - 0.21), (-0.079, y + 0.21), 1.32, 1.49)
    _cup(m, 0.10, -0.62, 1.16, 0.044, 0.15, PAPER, None, "burger")
    _wad(m, 0.05, 0.05, 1.16, 0.045, 41)
    for k in range(3):
        m.box(-0.02 + 0.01 * k, 0.48 + 0.012 * k, 1.16 + 0.022 * k, 0.24, 0.92 - 0.01 * k, 1.178 + 0.022 * k, ("plastic", "#a8432a"))
    m.picture("m.drips", (0.2935, -0.48), (0.2935, 0.0), 0.14, 0.72, fit=False)
    m.picture("m.drips", (0.2935, 0.02), (0.2935, 0.48), 0.12, 0.70, fit=False)
    f.box(-0.28, -1.0, 0, 0.29, 1.0, 1.16, w, skip="B", top=("solidstone", "#d5d2c8"))
    for i, n in enumerate(("s.landfill", "s.recycle", "s.compost", "s.trays")):
        y = -0.75 + 0.5 * i
        f.picture(n, (-0.079, y - 0.21), (-0.079, y + 0.21), 1.32, 1.49)
        f.picture(n, (-0.081, y + 0.21), (-0.081, y - 0.21), 1.32, 1.49)
        f.box(0.29, y - 0.17, 0.80, 0.293, y + 0.17, 0.98, ("satin", "#0e0f10"), skip="W")
    return item(m, [0.6, 2.0, 1.52], f, solid=[[-0.28, -1.0, 0.3, 1.0, 0, 1.5]], lod=12)


def post():
    """Queue post; the belts are their own piece."""
    m, f = Mesh(), Mesh()
    m.lathe((0, 0, 0), [(0.17, 0.0), (0.17, 0.012), (0.05, 0.035), (0.032, 0.06)], DARK, 16)
    m.cyl((0, 0, 0.05), (0, 0, 0.94), 0.031, ("powder", "#22262a"), 10)
    m.cyl((0, 0, 0.90), (0, 0, 0.985), 0.037, ("powder", "#17181a"), 10, caps=True)
    f.box(-0.028, -0.028, 0, 0.028, 0.028, 0.98, DARK, skip="B")
    f.box(-0.12, -0.12, 0, 0.12, 0.12, 0.02, DARK, skip="B")
    return item(m, [0.34, 0.34, 0.98], f, solid=[[-0.06, -0.06, 0.06, 0.06, 0, 0.98]], lod=7)


def belt():
    """1.2 m of belt from a post at the origin along x."""
    m = Mesh()
    n = 6
    c = ("fabric", "#ffffff", True)
    for i in range(n):
        x0, x1 = 0.03 + 1.14 * i / n, 0.03 + 1.14 * (i + 1) / n
        z = lambda x: 0.93 - 0.03 * (1 - ((x - 0.6) / 0.6) ** 2)
        q = [(x0, 0, z(x0) - 0.025), (x1, 0, z(x1) - 0.025), (x1, 0, z(x1) + 0.025), (x0, 0, z(x0) + 0.025)]
        m.face(q, c)
        m.face(q[::-1], c)
    return item(m, [1.2, 0.01, 0.96], solid=[[0.0, -0.02, 1.2, 0.02, 0, 0.95]], tints=["#b3262c", "#e0912f", "#3f8a4e"])


def planter_wall():
    """Low partition with a wooden top and snake plants, 1.6 m along y: keeps the crowd out of the seats."""
    m, f = Mesh(), Mesh()
    m.box(-0.17, -0.80, 0.09, 0.17, 0.80, 0.86, ("laminate", "#d9d2c2"), skip="TB")
    m.box(-0.15, -0.78, 0, 0.15, 0.78, 0.09, ("rubber", "#1d1c1b"), skip="TB")
    for a, b in ((-0.19, -0.115), (0.115, 0.19)):
        m.box(a, -0.82, 0.86, b, 0.82, 0.90, PALE)
    for a, b in ((-0.82, -0.745), (0.745, 0.82)):
        m.box(-0.115, a, 0.86, 0.115, b, 0.90, PALE, skip="EW")
    m.flat(rect(-0.115, -0.745, 0.115, 0.745), 0.84, ("pebbles", "#6b5a48"))
    rng = np.random.default_rng(17)
    for i in range(34):
        x, y, a = float(rng.uniform(-0.08, 0.08)), -0.70 + 1.4 * i / 33, float(rng.uniform(0, 3.14))
        H, w, l = float(rng.uniform(0.26, 0.60)), float(rng.uniform(0.018, 0.03)), float(rng.uniform(-0.10, 0.10))
        c, s = math.cos(a), math.sin(a)
        rows = [[(x + s * w * k * g + c * l * t * t, y - c * w * k * g + s * l * t * t, 0.84 + H * t) for g in (-1, 0.0, 1)] for t, k in ((0, 0.8), (0.55, 1.0), (1.0, 0.08))]
        col = ("leather", ["#3f6b3a", "#6b8a4a", "#2f5733", "#557f45"][i % 4])
        sheet(m, rows, col, 0.002, closed=True)
        if i % 3 == 0:
            q = [rows[0][0], rows[0][2], rows[2][1]]
            f.face([(p[0], p[1] * 1.0, p[2]) for p in q], col)
            f.face(q[::-1], col)
    f.box(-0.18, -0.81, 0, 0.18, 0.81, 0.90, ("laminate", "#d9d2c2"), skip="B", top=PALE)
    return item(m, [0.38, 1.64, 1.4], f, solid=[[-0.18, -0.81, 0.18, 0.81, 0, 1.2]], lod=9)


def ficus():
    """A tree of 2.6 m in a round pot, dusty and still trying."""
    m, f = Mesh(), Mesh()
    m.lathe((0, 0, 0), [(0.20, 0), (0.27, 0.05), (0.29, 0.44), (0.27, 0.46)], ("cast", "#b8b2a4"), 18)
    m.flat(ring(0.265, 14), 0.42, ("pebbles", "#6b5a48"))
    rng = np.random.default_rng(29)
    tips = []
    for i in range(3):
        a = 2.1 * i
        b = (0.05 * math.cos(a), 0.05 * math.sin(a), 0.42)
        t = (0.20 * math.cos(a + 0.8), 0.20 * math.sin(a + 0.8), 1.55 + 0.2 * i)
        m.tube([b, (0.03 * math.cos(a + 2), 0.03 * math.sin(a + 2), 1.0), t], 0.016, ("fabric", "#8a7358"), 6)
        f.bar(b, t, 0.03, 0.03, ("fabric", "#8a7358"), caps=False)
        for j in range(5):
            q = float(rng.uniform(0, 6.28))
            e = (t[0] + 0.32 * math.cos(q), t[1] + 0.32 * math.sin(q), t[2] + float(rng.uniform(-0.25, 0.65)))
            m.cyl(t, e, 0.007, ("fabric", "#8a7358"), 4, r2=0.003)
            tips.append(((t[0] + e[0]) / 2, (t[1] + e[1]) / 2, (t[2] + e[2]) / 2))
            tips.append(e)
    k = 0
    for c in tips:
        for _ in range(9):
            q, z, r = float(rng.uniform(0, 6.28)), float(rng.uniform(-0.8, 0.9)), float(rng.uniform(0.08, 0.24))
            p = (c[0] + r * math.cos(q), c[1] + r * math.sin(q), c[2] + z * 0.16)
            d = (math.cos(q), math.sin(q), float(rng.uniform(-0.9, 0.2)))
            L, w = float(rng.uniform(0.07, 0.12)), float(rng.uniform(0.02, 0.032))
            s = (-d[1], d[0])
            a = p
            tip = tuple(p[i] + d[i] * L for i in range(3))
            l, rr = ((p[0] + d[0] * L * 0.45 + s[0] * w * g, p[1] + d[1] * L * 0.45 + s[1] * w * g, p[2] + d[2] * L * 0.45 + 0.008) for g in (1, -1))
            col = ("leather", ["#466f3a", "#5b8546", "#375a30", "#6f8f4f"][k % 4])
            m.face([a, rr, tip, l], col)
            m.face([l, tip, rr, a], col)
            if k % 5 == 0:
                big = lambda v: tuple(p[i] + (v[i] - p[i]) * 2.3 for i in range(3))
                f.face([a, big(rr), big(tip), big(l)], col)
                f.face([big(l), big(tip), big(rr), a], col)
            k += 1
    f.prism(ring(0.27, 8), 0, 0.44, ("cast", "#b8b2a4"), top=("pebbles", "#6b5a48"))
    return item(m, [1.1, 1.1, 2.5], f, solid=[[-0.27, -0.27, 0.27, 0.27, 0, 1.6]], lod=11)


def sanitizer():
    m = Mesh()
    m.cyl((0, 0, 0), (0, 0, 0.015), 0.16, DARK, 16, caps=True)
    m.cyl((0, 0, 0.015), (0, 0, 1.02), 0.018, ALU, 8)
    m.box(-0.05, -0.06, 0.98, 0.05, 0.06, 1.26, ("plastic", "#eceeec"))
    m.box(0.05, -0.045, 1.02, 0.056, 0.045, 1.14, ("plastic", "#5f7f8a"), skip="W")
    m.box(-0.02, -0.10, 0.90, 0.11, 0.10, 0.915, ("plastic", "#d5d7d5"))
    m.picture("l.sanitizer", (0.051, -0.05), (0.051, 0.05), 1.15, 1.25)
    m.box(-0.006, -0.11, 1.28, 0.006, 0.11, 1.44, ("plastic", "#1d6f8f"))
    m.picture("l.sanitizer", (0.0065, -0.10), (0.0065, 0.10), 1.29, 1.43)
    return item(m, [0.32, 0.32, 1.44], solid=[[-0.12, -0.12, 0.12, 0.12, 0, 1.4]])


def _on_wall(name, h, frame=None, t=0.008, surf=None, tint=None):
    def make():
        from ...kit import signs
        m = Mesh()
        w = h * signs.aspect(name)
        if frame:
            m.box(0, -w / 2 - 0.015, -h / 2 - 0.015, t, w / 2 + 0.015, h / 2 + 0.015, frame, skip="W")
        m.picture(name, (t + 0.001 if frame else 0.003, -w / 2), (t + 0.001 if frame else 0.003, w / 2), -h / 2, h / 2, fit=False, surf=surf)
        return item(m, [t, w, h], hide=45)
    return make


def clock():
    m = Mesh()
    from ...kit import signs
    r = 0.17
    m.cyl((0, 0, 0), (0.035, 0, 0), r, ("satin", "#22262a"), 24)
    a, b, c, d = signs.uv("l.clock")
    n = 24
    pts = [(0.036, r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    uv = [(a[0] + (b[0] - a[0]) * (0.5 + 0.49 * math.cos(2 * math.pi * i / n)), a[1] + (c[1] - a[1]) * (0.5 + 0.49 * math.sin(2 * math.pi * i / n))) for i in range(n)]
    m.face(pts, "note1", uv=uv)
    return item(m, [0.04, 0.34, 0.34])


def extinguisher():
    m = Mesh()
    m.box(0.0, -0.13, -0.32, 0.17, 0.13, 0.36, ("satin", "#b81f1f"), skip="WE")
    m.box(0.0, -0.13, -0.32, 0.01, 0.13, 0.36, ("satin", "#e8e6df"), skip="W")
    m.cyl((0.085, 0, -0.28), (0.085, 0, 0.12), 0.07, ("satin", "#c4201c"), 12, caps=True)
    m.cyl((0.085, 0, 0.12), (0.085, 0, 0.24), 0.02, BLACK, 7, caps=True)
    m.quad((0.17, -0.12, -0.31), (0.17, 0.12, -0.31), (0.17, 0.12, 0.35), (0.17, -0.12, 0.35), "glass")
    m.picture("l.fire", (0.004, -0.09), (0.004, 0.09), 0.42, 0.70)
    return item(m, [0.17, 0.26, 0.7])


def outlet():
    m = Mesh()
    m.box(0, -0.037, -0.06, 0.006, 0.037, 0.06, ("plastic", "#eceae2"), skip="W")
    for z in (-0.026, 0.026):
        m.box(0.006, -0.018, z - 0.016, 0.008, 0.018, z + 0.016, ("plastic", "#d8d5cb"), skip="W")
        for y in (-0.007, 0.007):
            m.box(0.008, y - 0.0015, z - 0.004, 0.0085, y + 0.0015, z + 0.008, ("satin", "#141414"), skip="W")
    return item(m, [0.01, 0.075, 0.12], hide=12)


def thermostat():
    m = Mesh()
    m.box(0, -0.06, -0.045, 0.025, 0.06, 0.045, ("plastic", "#eceae2"), skip="W")
    m.box(0.025, -0.035, -0.012, 0.027, 0.035, 0.03, ("satin", "#9fb0a0"), skip="W")
    return item(m, [0.03, 0.12, 0.09], hide=12)


def screen_status():
    """Order screen on two rods from the ceiling, faces x."""
    m = Mesh()
    from ...kit import signs
    m.box(-0.03, -0.46, -1.02, 0.03, 0.46, -0.42, BLACK, skip="E")
    m.face([(0.03, -0.45, -1.01), (0.03, 0.45, -1.01), (0.03, 0.45, -0.43), (0.03, -0.45, -0.43)], "screen2", uv=signs.uv("d.status"))
    for y in (-0.3, 0.3):
        m.cyl((0, y, -0.42), (0, y, 0), 0.012, DARK, 6)
    return item(m, [0.06, 0.92, 1.02])


# ------------------------------------------------------------------------------------------------------- overhead
def pendant_cone():
    """Painted steel shade on a cord, warm: over the booths and the stalls."""
    m, f = Mesh(), Mesh()
    z = -1.05
    m.lathe((0, 0, z), [(0.19, 0.0), (0.185, 0.02), (0.10, 0.13), (0.045, 0.17), (0.03, 0.24), (0.012, 0.25)], PAINT, 20)
    m.lathe((0, 0, z), [(0.04, 0.165), (0.095, 0.125), (0.182, 0.0)], ("satin", "#f6e6c8"), 20)
    m.lathe((0, 0, z + 0.03), [(0.0005, 0.0), (0.035, 0.012), (0.045, 0.045), (0.02, 0.09)], "lamp", 10)
    m.cyl((0, 0, z + 0.24), (0, 0, 0), 0.004, BLACK, 5)
    m.cyl((0, 0, -0.025), (0, 0, 0), 0.05, PAINT, 12, caps=True)
    f.lathe((0, 0, z), [(0.19, 0.0), (0.045, 0.17), (0.012, 0.25)], PAINT, 9)
    f.flat(ring(0.17, 9), z + 0.01, "lamp", up=False)
    f.cyl((0, 0, z + 0.24), (0, 0, 0), 0.006, BLACK, 3)
    return item(m, [0.38, 0.38, 1.05], f, lod=10, tints=["#22262a", "#a8432a", "#1f6f6b", "#d5ac3c"], lights=[dict(kind="down", p=[0, 0, z], lm=1100, k=2700)])


def linear():
    """The hall's cool light: a slim line of 2.4 m along y on wires, up in the open ceiling."""
    m, f = Mesh(), Mesh()
    z, top = -0.26, 0.36                                     # the origin hangs below the deck, inside the room
    m.box(-0.035, -1.2, z, 0.035, 1.2, z + 0.075, ("powder", "#d9dbda"), skip="B")
    m.box(-0.031, -1.19, z - 0.012, 0.031, 1.19, z, "lamp", skip="T")
    for y in (-0.95, 0.95):
        m.cyl((0, y, z + 0.075), (0, y, top), 0.0025, CHROME, 4)
    f.box(-0.035, -1.2, z, 0.035, 1.2, z + 0.075, ("powder", "#d9dbda"), skip="B")
    f.flat(rect(-0.035, -1.2, 0.035, 1.2), z - 0.01, "lamp", up=False)
    return item(m, [0.07, 2.4, 0.7], f, lod=12, lights=[dict(kind="strip", p=[0, -1.1, z - 0.04], q=[0, 1.1, z - 0.04], lm=3600, k=4300)])


def basket():
    """Woven shade over the round tables."""
    m, f = Mesh(), Mesh()
    z, top = -0.80, 0.36
    prof = [(0.10, 0.34), (0.22, 0.26), (0.30, 0.14), (0.30, 0.04), (0.26, -0.02)]
    m.lathe((0, 0, z), prof[::-1], ("kraft", "#c79a62"), 18)
    m.lathe((0, 0, z), [(r - 0.006, h) for r, h in prof], ("kraft", "#e6bd84"), 18)
    for r, h in prof:
        m.tube([((r + 0.002) * a, (r + 0.002) * b, z + h) for a, b in ring(1, 14)], 0.006, ("kraft", "#8f6a3e"), 4, closed=True)
    m.lathe((0, 0, z + 0.06), [(0.0005, 0.0), (0.05, 0.02), (0.06, 0.06), (0.03, 0.12)], "lamp", 10)
    m.cyl((0, 0, z + 0.15), (0, 0, top), 0.004, BLACK, 5)
    f.lathe((0, 0, z), [(0.26, -0.02), (0.30, 0.10), (0.10, 0.34)], ("kraft", "#c79a62"), 9)
    f.flat(ring(0.2, 8), z + 0.0, "lamp_soft", up=False)
    f.cyl((0, 0, z + 0.3), (0, 0, top), 0.006, BLACK, 3)
    return item(m, [0.6, 0.6, 1.0], f, lod=10, lights=[dict(kind="down", p=[0, 0, z], lm=1500, k=2800)])


def sprinkler():
    m = Mesh()
    m.cyl((0, 0, -0.012), (0, 0, 0), 0.03, ("satin", "#e6e4dc"), 10, caps=True)
    m.cyl((0, 0, -0.05), (0, 0, -0.012), 0.007, CHROME, 5)
    m.cyl((0, 0, -0.053), (0, 0, -0.05), 0.016, CHROME, 8, caps=True)
    m.cyl((0, 0, -0.04), (0, 0, -0.02), 0.003, ("satin", "#c4201c"), 4)
    return item(m, [0.06, 0.06, 0.055], hide=11)


def smoke():
    m = Mesh()
    m.lathe((0, 0, 0), [(0.0005, -0.05), (0.035, -0.045), (0.055, -0.02), (0.06, 0.0)], ("plastic", "#eceae2"), 12)
    return item(m, [0.12, 0.12, 0.05], hide=14)


def speaker():
    m = Mesh()
    m.cyl((0, 0, -0.008), (0, 0, 0), 0.115, ("satin", "#e6e4dc"), 20, caps=True)
    m.flat(ring(0.095, 16), -0.0085, ("fabric", "#8f8d86"), up=False)
    return item(m, [0.23, 0.23, 0.01], hide=18)


def diffuser():
    """Air outlet of 60 x 60 cm in the ceiling grid, with the grey fan of dust around it."""
    m = Mesh()
    w = ("satin", "#e4e2da")
    for k in range(4):
        a, b, z0, z1 = 0.29 - 0.066 * k, 0.29 - 0.066 * (k + 1) + 0.012, -0.006 - 0.004 * k, -0.026
        o, i = rect(-a, -a, a, a), rect(-b, -b, b, b)
        for q in range(4):
            j = (q + 1) % 4
            m.face([(*o[j], z0), (*o[q], z0), (*i[q], z1), (*i[j], z1)], w)
    m.flat(rect(-0.29, -0.29, 0.29, 0.29), -0.003, ("satin", "#4a4a46"), up=False)
    return item(m, [0.6, 0.6, 0.03], hide=24)


def _hanging(name, w, drop, both=True):
    def make():
        from ...kit import signs
        m = Mesh()
        h = w / signs.aspect(name)
        m.box(-0.012, -w / 2 - 0.012, -drop - h - 0.012, 0.012, w / 2 + 0.012, -drop + 0.012, DARK)
        m.picture(name, (0.013, -w / 2), (0.013, w / 2), -drop - h, -drop, fit=False)
        if both:
            m.picture(name, (-0.013, w / 2), (-0.013, -w / 2), -drop - h, -drop, fit=False)
        for y in (-w * 0.42, w * 0.42):
            m.cyl((0, y, -drop), (0, y, 0), 0.004, DARK, 4)
        return item(m, [0.03, w, drop + h])
    return make


def _standing(name, w, pole, base=True):
    """A small sign on a short pole: on a counter, or on top of a queue post."""
    def make():
        from ...kit import signs
        m = Mesh()
        h = w / signs.aspect(name)
        if base:
            m.cyl((0, 0, 0), (0, 0, 0.008), 0.055, DARK, 12, caps=True)
        m.cyl((0, 0, 0), (0, 0, pole), 0.007, CHROME, 6)
        m.box(-0.006, -w / 2 - 0.006, pole - 0.006, 0.006, w / 2 + 0.006, pole + h + 0.006, DARK)
        m.picture(name, (0.007, -w / 2), (0.007, w / 2), pole, pole + h, fit=False)
        m.picture(name, (-0.007, w / 2), (-0.007, -w / 2), pole, pole + h, fit=False)
        return item(m, [0.03, w, pole + h], hide=40)
    return make


ITEMS = dict(
    fc_chair_ply=chair_ply, fc_chair_poly=chair_poly, fc_chair_metal=chair_metal, fc_stool=stool, fc_booth=booth, fc_table_rect=table_rect, fc_table_booth=table_booth, fc_table_sq=table_sq,
    fc_table_round=table_round, fc_table_comm=table_comm, fc_tray_burger=tray_burger, fc_tray_bowl=tray_bowl, fc_tray_done=tray_done, fc_tray_empty=tray_empty, fc_clam=clam, fc_cup_soda=cup_soda,
    fc_cup_coffee=cup_coffee, fc_cup_boba=cup_boba, fc_bottle=bottle, fc_napkins=napkins, fc_sauces=sauces, fc_laptop_a=_laptop("d.essay"), fc_laptop_b=_laptop("d.codes"), fc_laptop_c=_laptop("d.video"),
    fc_phone=phone, fc_books=books, fc_notebook=notebook, fc_number=cone, fc_backpack=backpack, fc_tote=tote, fc_jacket=jacket, fc_wobble=wobble, fc_shelf_wall=shelf_wall, fc_wet_sign=wet_sign, fc_cable=cable,
    fc_station=station, fc_post=post, fc_belt=belt, fc_planter_wall=planter_wall, fc_ficus=ficus, fc_sanitizer=sanitizer, fc_clock=clock, fc_extinguisher=extinguisher, fc_outlet=outlet,
    fc_thermostat=thermostat, fc_screen=screen_status, fc_pendant=pendant_cone, fc_linear=linear, fc_basket=basket, fc_sprinkler=sprinkler, fc_smoke=smoke, fc_speaker=speaker, fc_diffuser=diffuser,
    fc_sign_order=_standing("s.order", 0.40, 0.30), fc_sign_pickup=_standing("s.pickup", 0.36, 0.30), fc_sign_food=_hanging("w.welcome", 1.7, 0.35), fc_sign_line=_standing("s.line", 0.56, 0.22, False),
    **{"fc_p_" + k: _on_wall("p." + k, 0.60) for k in ("couch", "airpod", "nap", "mic", "room", "study")},
    fc_n_save=_on_wall("n.save", 0.30, ALU), fc_n_outlet=_on_wall("n.outlet", 0.085), fc_n_micro=_on_wall("n.micro", 0.16), fc_n_cover=_on_wall("n.cover", 0.16), fc_n_shake=_on_wall("n.shake", 0.17),
    fc_l_grade=_on_wall("l.grade", 0.26, ALU), fc_l_max=_on_wall("l.max", 0.14, ALU), fc_l_staff=_on_wall("l.staff", 0.12, ALU), fc_guide=_on_wall("w.guide", 1.45, DARK, 0.03), fc_map=_on_wall("w.map", 1.1, DARK, 0.03),
)
_ = SHOPS
