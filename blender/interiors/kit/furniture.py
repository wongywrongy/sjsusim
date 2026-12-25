"""The furniture kit: what each piece looks like, what it stops, which places and which light it gives.

One function per piece, listed in ITEMS. It returns a dict:
  mesh    {"": Mesh, "_lod1": Mesh}   the second one is drawn from `lod` metres on
  size    [x, y, h]          solid  [[x0, y0, x1, y1, bottom, top], ...]  what a body bumps into
  spots   [dict(kind, p=[x, y], yawDeg, seat=height)]     lights  [dict(kind, p, q, lm, k)]     tints  ["#rrggbb", ...]
Axes: x is where the piece faces, y its left, h up; origin on the floor under its middle, or at the ceiling for lamps.
Faces made with (surface, colour, True) take the colour given with each piece."""
import math
import os

import numpy as np

from .interior import PUBLIC, TMP, pack, save_kit
from .mesh import Mesh, glb, rect, tint_of

GREY_TOP = ("laminate", "#6f706e")
BLACK = ("plastic", "#1c1d1e")
CHROME = "chrome"
ALU = ("alu", "#b9bcbd")
DARK = ("powder", "#26282a")
WHITE = ("satin", "#eceae4")
BEECH = ("oak", "#ffffff")


# ---------------------------------------------------------------------------------------------------------- shapes
def sheet(m, grid, surf, t=0.012, back=None, closed=False):
    """A bent plate through a grid of points [i][j], smooth shaded, t thick. The front looks along d/di x d/dj."""
    g = np.asarray(grid, float)
    ni, nj, _ = g.shape
    di, dj = np.gradient(g, axis=0), np.gradient(g, axis=1)
    n = np.cross(di, dj)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    a = np.concatenate([np.zeros((1, nj)), np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2), 0)])
    b = np.concatenate([np.zeros((ni, 1)), np.cumsum(np.linalg.norm(np.diff(g, axis=1), axis=2), 1)], 1)
    uv = np.stack([b, a], 2).reshape(-1, 2)
    tri = []
    for i in range(ni - 1):
        for j in range(nj - 1):
            p, q, r, s = i * nj + j, (i + 1) * nj + j, (i + 1) * nj + j + 1, i * nj + j + 1
            tri += [(p, q, r), (p, r, s)]
    k = m._bucket(surf)
    k.add(g.reshape(-1, 3), n.reshape(-1, 3), uv, uv, tint_of(surf), tri)
    h = g - n * t
    k = m._bucket(back or surf)
    k.add(h.reshape(-1, 3), -n.reshape(-1, 3), uv, uv, tint_of(back or surf), [(c, b_, a_) for a_, b_, c in tri])
    if closed:
        return
    for line_f, line_b, flip in ((g[0], h[0], False), (g[-1], h[-1], True), (g[:, 0], h[:, 0], True), (g[:, -1], h[:, -1], False)):
        for i in range(len(line_f) - 1):
            q = [tuple(line_f[i]), tuple(line_f[i + 1]), tuple(line_b[i + 1]), tuple(line_b[i])]
            m.face(q[::-1] if flip else q, surf)


def shell(m, line, width, surf, t=0.012, bow=0.0, dish=0.0, nj=7, back=None):
    """A chair shell: a side line [(x, h), ...] from the front of the seat to the top of the back, `width` across.
    bow: how far the sides of the back come forward; dish: how far the middle of the seat sinks."""
    pts = np.asarray(line, float)
    k = len(pts)
    grid = np.zeros((k, nj, 3))
    ws = width if isinstance(width, (list, tuple)) else [width] * k
    for i, (x, h) in enumerate(pts):
        up = min(1.0, max(0.0, (h - pts[0][1]) / max(1e-6, pts[-1][1] - pts[0][1])) * 1.6)
        for j in range(nj):
            s = 2 * j / (nj - 1) - 1
            grid[i, j] = (x + bow * up * s * s, s * ws[i] / 2, h - dish * (1 - up) * (1 - s * s))
    sheet(m, grid, surf, t, back)


def rounded(w, d, r, n=4):
    out = []
    for cx, cy, a in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)):
        for i in range(n + 1):
            q = math.radians(a + 90 * i / n)
            out.append((cx + r * math.cos(q), cy + r * math.sin(q)))
    return out


def ring(r, n=24):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def cushion(m, x0, y0, x1, y1, lo, hi, surf, r=0.03):
    """A soft box: bevelled upper edges."""
    a, b = rect(x0, y0, x1, y1), rect(x0 + r, y0 + r, x1 - r, y1 - r)
    for i in range(4):
        j = (i + 1) % 4
        m.upright(a[i], a[j], lo, hi - r, surf)
        m.face([(*a[i], hi - r), (*a[j], hi - r), (*b[j], hi), (*b[i], hi)], surf)
    m.face([(*p, hi) for p in b], surf)


def legs(m, w, d, h, r=0.011, splay=0.03, surf=CHROME, n=6, x=0.0):
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl((x + sx * (d / 2 + splay), sy * (w / 2 + splay * 0.6), 0.0), (x + sx * d / 2, sy * w / 2, h), r, surf, n)


SIDE = lambda seat: [dict(kind="seat", p=[0.05, 0.46], yawDeg=0, seat=seat)]


# ---------------------------------------------------------------------------------------------------------- chairs
def chair_mesh():
    """Black lounge chair with a bent back and chrome legs."""
    m, f = Mesh(), Mesh()
    line = [(0.225, 0.435), (0.20, 0.452), (0.10, 0.448), (-0.03, 0.440), (-0.15, 0.442)]
    shell(m, line, [0.40, 0.43, 0.45, 0.45, 0.41], ("plastic", "#202122"), 0.02, dish=0.012, nj=5)
    back = [(-0.205, 0.575), (-0.222, 0.66), (-0.243, 0.75), (-0.27, 0.835)]
    shell(m, back, [0.40, 0.44, 0.45, 0.41], ("plastic", "#202122"), 0.012, bow=0.06, nj=7)
    for sy in (-1, 1):
        m.tube([(-0.10, sy * 0.165, 0.43), (-0.185, sy * 0.175, 0.44), (-0.215, sy * 0.18, 0.52), (-0.232, sy * 0.18, 0.72)], 0.010, CHROME, 6)
        m.tube([(0.235, sy * 0.225, 0.008), (0.185, sy * 0.195, 0.425), (-0.165, sy * 0.195, 0.425), (-0.255, sy * 0.225, 0.008)], 0.0105, CHROME, 6, caps=True)
    m.cyl((0.12, -0.195, 0.42), (0.12, 0.195, 0.42), 0.009, CHROME, 6)
    f.box(-0.20, -0.21, 0.425, 0.22, 0.21, 0.45, BLACK)
    f.box(-0.265, -0.21, 0.57, -0.235, 0.21, 0.83, BLACK, skip="B")
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        f.bar((0.24 * sx, 0.215 * sy, 0.0), (0.18 * sx, 0.195 * sy, 0.43), 0.02, 0.02, ("chrome", "#8d8f91"), caps=False)
    return dict(mesh={"": m, "_lod1": f}, size=[0.52, 0.5, 0.84], solid=[[-0.24, -0.21, 0.2, 0.21, 0, 0.83]], spots=SIDE(0.45), lod=9)


def chair_shell():
    """One-piece shell on chrome legs: white in the dining hall, beech in the corner by the terrace, others elsewhere."""
    m, f = Mesh(), Mesh()
    c = ("satin", "#ffffff", True)
    line = [(0.235, 0.415), (0.215, 0.445), (0.12, 0.452), (0.0, 0.440), (-0.11, 0.440), (-0.175, 0.475), (-0.21, 0.56), (-0.235, 0.68), (-0.262, 0.80), (-0.275, 0.835)]
    shell(m, line, [0.38, 0.42, 0.45, 0.45, 0.43, 0.41, 0.42, 0.43, 0.40, 0.34], c, 0.011, bow=0.045, dish=0.012, nj=7)
    legs(m, 0.36, 0.30, 0.43, 0.0095, 0.05, x=0.01)
    for sy in (-1, 1):
        m.cyl((-0.14, sy * 0.18, 0.43), (0.16, sy * 0.18, 0.43), 0.008, CHROME, 6)
    f.box(-0.18, -0.21, 0.43, 0.22, 0.21, 0.45, c)
    f.face([(-0.18, -0.2, 0.45), (-0.26, -0.18, 0.83), (-0.26, 0.18, 0.83), (-0.18, 0.2, 0.45)], c)
    f.face([(-0.18, -0.2, 0.45), (-0.18, 0.2, 0.45), (-0.26, 0.18, 0.83), (-0.26, -0.18, 0.83)], c)
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        f.bar((0.20 * sx, 0.21 * sy, 0.0), (0.15 * sx, 0.18 * sy, 0.43), 0.018, 0.018, ("chrome", "#8d8f91"), caps=False)
    return dict(mesh={"": m, "_lod1": f}, size=[0.52, 0.46, 0.84], solid=[[-0.24, -0.21, 0.2, 0.21, 0, 0.83]], spots=SIDE(0.45), lod=9,
                tints=["#e9e7df", "#c79f6d", "#8f9496", "#2f5d73", "#a63d2a", "#24272b"])


def chair_sled():
    """Upholstered stacking chair on a chrome sled base: ballrooms, meeting rooms, classrooms."""
    m, f = Mesh(), Mesh()
    c = ("fabric", "#ffffff", True)
    shell(m, [(0.235, 0.425), (0.21, 0.462), (0.10, 0.468), (-0.04, 0.458), (-0.17, 0.452)], [0.40, 0.45, 0.47, 0.46, 0.44], c, 0.035, dish=0.008, nj=5)
    shell(m, [(-0.185, 0.50), (-0.215, 0.60), (-0.245, 0.74), (-0.272, 0.87)], [0.42, 0.46, 0.46, 0.42], c, 0.022, bow=0.04, nj=7)
    for sy in (-1, 1):
        y = sy * 0.225
        m.tube([(0.20, y, 0.42), (0.245, y, 0.03), (0.225, y, 0.011), (-0.235, y, 0.011), (-0.255, y, 0.03), (-0.175, y * 0.93, 0.44), (-0.235, y * 0.8, 0.70)], 0.0095, CHROME, 6)
        m.cyl((-0.17, y, 0.43), (0.20, y, 0.42), 0.0085, CHROME, 6)
    for x in (0.12, -0.12):
        m.cyl((x, -0.225, 0.425), (x, 0.225, 0.425), 0.008, CHROME, 6)
    f.box(-0.18, -0.22, 0.43, 0.23, 0.22, 0.468, c)
    f.face([(-0.19, -0.21, 0.50), (-0.275, -0.20, 0.87), (-0.275, 0.20, 0.87), (-0.19, 0.21, 0.50)], c)
    f.face([(-0.19, -0.21, 0.50), (-0.19, 0.21, 0.50), (-0.275, 0.20, 0.87), (-0.275, -0.20, 0.87)], c)
    for sy in (-1, 1):
        y = sy * 0.225
        for a, b in (((0.21, y, 0.42), (0.24, y, 0.012)), ((0.24, y, 0.012), (-0.25, y, 0.012)), ((-0.25, y, 0.012), (-0.18, y, 0.44))):
            f.bar(a, b, 0.018, 0.018, ("chrome", "#a5a7a9"), caps=False)
    return dict(mesh={"": m, "_lod1": f}, size=[0.53, 0.48, 0.87], solid=[[-0.25, -0.22, 0.21, 0.22, 0, 0.86]], spots=SIDE(0.46), lod=8,
                tints=["#6f736a", "#2c3036", "#34506b", "#6b2f2a"])


def stool_high():
    m, f = Mesh(), Mesh()
    c = ("satin", "#ffffff", True)
    m.slab(rounded(0.36, 0.38, 0.08), 0.735, 0.76, c)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl((sx * 0.21, sy * 0.21, 0), (sx * 0.14, sy * 0.14, 0.735), 0.011, CHROME, 6)
    m.tube([(0.185, 0.185, 0.27), (-0.185, 0.185, 0.27), (-0.185, -0.185, 0.27), (0.185, -0.185, 0.27)], 0.008, CHROME, 6, closed=True)
    f.box(-0.18, -0.19, 0.735, 0.18, 0.19, 0.76, c)
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        f.bar((0.21 * sx, 0.21 * sy, 0.0), (0.14 * sx, 0.14 * sy, 0.735), 0.02, 0.02, ("chrome", "#8d8f91"), caps=False)
    return dict(mesh={"": m, "_lod1": f}, size=[0.44, 0.44, 0.76], solid=[[-0.19, -0.19, 0.19, 0.19, 0, 0.76]], spots=SIDE(0.76), lod=9, tints=["#e9e7df", "#c79f6d", "#2b2d2e"])


def lounge_round():
    """Tub chair: a padded half ring round a deep seat."""
    m, f = Mesh(), Mesh()
    c, u = ("fabric", "#ffffff", True), ("fabric", "#d8d8d8", True)
    n = 18
    inner, outer = [], []
    for i in range(n + 1):
        a = math.radians(62 + (360 - 124) * i / n)
        h = 0.62 + 0.13 * math.sin(math.pi * i / n) ** 1.5
        inner.append((math.cos(a), math.sin(a), h))
        outer.append((math.cos(a), math.sin(a), h))
    ri, ro = 0.27, 0.39
    prof = [(ri, 0.34, 0), (ri + 0.005, -0.03, 1), (ri + 0.03, 0.0, 1), (ri + 0.09, 0.0, 1), (ro, -0.04, 1), (ro - 0.01, 0.10, 0)]      # radius, height, 1 = counted from the rim
    grid = [[(x * r, y * r, h + z if k else z) for r, z, k in prof] for x, y, h in inner]
    sheet(m, [row[::-1] for row in grid], c, 0.004)
    m.lathe((0, 0, 0), [(0.02, 0.44), (0.24, 0.435), (0.285, 0.41), (0.29, 0.36), (0.29, 0.12)][::-1], u, 20)
    m.flat(ring(0.02, 6), 0.44, u)
    for a in (45, 135, 225, 315):
        x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.cyl((0.27 * x, 0.27 * y, 0), (0.25 * x, 0.25 * y, 0.13), 0.016, ("oak", "#6b4a30"), 6)
    f.prism(ring(0.30, 8), 0.10, 0.43, u, top=u)
    for i in range(6):
        a0, a1 = (math.radians(62 + 236 * k / 6) for k in (i, i + 1))
        p, q = (math.cos(a0), math.sin(a0)), (math.cos(a1), math.sin(a1))
        h = 0.72
        f.upright((p[0] * ro, p[1] * ro), (q[0] * ro, q[1] * ro), 0.10, h, c)
        f.upright((q[0] * ri, q[1] * ri), (p[0] * ri, p[1] * ri), 0.40, h, c)
        f.face([(p[0] * ri, p[1] * ri, h), (p[0] * ro, p[1] * ro, h), (q[0] * ro, q[1] * ro, h), (q[0] * ri, q[1] * ri, h)], c)
    return dict(mesh={"": m, "_lod1": f}, size=[0.78, 0.78, 0.75], solid=[[-0.36, -0.36, 0.25, 0.36, 0, 0.74]], spots=[dict(kind="seat", p=[0.6, 0], yawDeg=0, seat=0.43)], lod=10,
                tints=["#3f5a68", "#8a8f86", "#b5532a", "#5c6b3a", "#4b4743"])


def sofa_low():
    m, f = Mesh(), Mesh()
    c = ("fabric", "#ffffff", True)
    m.box(-0.36, -0.80, 0.12, 0.34, 0.80, 0.26, c, skip="T")
    for y0, y1 in ((-0.79, -0.005), (0.005, 0.79)):
        cushion(m, -0.20, y0, 0.36, y1, 0.26, 0.43, c, 0.035)
        cushion(m, -0.36, y0, -0.18, y1, 0.26, 0.78, c, 0.04)
    for sx in (-0.32, 0.30):
        for sy in (-0.74, 0.74):
            m.cyl((sx, sy, 0), (sx, sy, 0.12), 0.018, CHROME, 8)
    f.box(-0.36, -0.8, 0.08, 0.36, 0.8, 0.43, c, skip="B")
    f.box(-0.36, -0.8, 0.43, -0.18, 0.8, 0.78, c, skip="B")
    return dict(mesh={"": m, "_lod1": f}, size=[0.72, 1.6, 0.78], solid=[[-0.36, -0.8, 0.36, 0.8, 0, 0.78]], lod=12,
                spots=[dict(kind="seat", p=[0.62, y], yawDeg=0, seat=0.43) for y in (-0.4, 0.4)], tints=["#4b5a63", "#7b7f78", "#8a4a2c", "#3b3f42"])


def cube_grey():
    m = Mesh()
    cushion(m, -0.22, -0.22, 0.22, 0.22, 0.03, 0.44, ("leather", "#4a4845"), 0.02)
    m.box(-0.20, -0.20, 0.0, 0.20, 0.20, 0.03, ("rubber", "#1d1c1b"), skip="TB")
    return dict(mesh={"": m}, size=[0.44, 0.44, 0.44], solid=[[-0.22, -0.22, 0.22, 0.22, 0, 0.44]], spots=[dict(kind="seat", p=[0.45, 0], yawDeg=0, seat=0.44)])


def desk_tablet():
    """Lecture hall chair with a folding writing board on the right."""
    m, f = Mesh(), Mesh()
    c = ("plastic", "#ffffff", True)
    shell(m, [(0.22, 0.435), (0.10, 0.445), (-0.10, 0.44)], 0.44, c, 0.014, dish=0.012, nj=5)
    shell(m, [(-0.20, 0.57), (-0.225, 0.70), (-0.25, 0.83)], [0.40, 0.44, 0.42], c, 0.012, bow=0.05, nj=5)
    legs(m, 0.38, 0.34, 0.43, 0.011, 0.03, DARK)
    for sy in (-1, 1):
        m.tube([(-0.14, sy * 0.17, 0.43), (-0.21, sy * 0.17, 0.50), (-0.232, sy * 0.17, 0.76)], 0.010, DARK, 6)
    m.tube([(-0.05, -0.20, 0.42), (-0.05, -0.29, 0.44), (0.0, -0.29, 0.66)], 0.011, DARK, 6)
    top = [(-0.12, -0.33), (0.10, -0.36), (0.46, -0.30), (0.50, -0.10), (0.42, 0.02), (0.22, 0.0), (0.16, -0.17), (-0.10, -0.22)]
    m.slab(top, 0.665, 0.683, ("laminate", "#c9b48f"))
    f.box(-0.2, -0.21, 0.425, 0.22, 0.21, 0.45, c)
    f.box(-0.25, -0.21, 0.56, -0.22, 0.21, 0.83, c)
    f.slab([(-0.1, -0.35), (0.48, -0.32), (0.48, -0.02), (0.2, -0.02), (0.14, -0.2), (-0.1, -0.2)], 0.665, 0.683, ("laminate", "#c9b48f"))
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        f.bar((0.2 * sx, 0.21 * sy, 0.0), (0.17 * sx, 0.19 * sy, 0.43), 0.02, 0.02, DARK, caps=False)
    return dict(mesh={"": m, "_lod1": f}, size=[0.75, 0.66, 0.84], solid=[[-0.25, -0.33, 0.24, 0.21, 0, 0.83]], spots=SIDE(0.45), lod=9, tints=["#34506b", "#3c3f41", "#6b2f2a"])


# ---------------------------------------------------------------------------------------------------------- tables
def _pedestal(m, h, r=0.24, col=0.032, surf=CHROME, base=DARK, n=20):
    m.lathe((0, 0, 0), [(r, 0.0), (r, 0.012), (r * 0.8, 0.028), (col * 1.6, 0.045), (col, 0.07)], base, n)
    m.cyl((0, 0, 0.05), (0, 0, h), col, surf, 12)
    m.box(-0.16, -0.025, h - 0.012, 0.16, 0.025, h, DARK, skip="T")
    m.box(-0.025, -0.16, h - 0.012, 0.025, 0.16, h, DARK, skip="T")


def _round_table(r, h, top=GREY_TOP, edge=None, foot=0.26, n=28, col=0.034, base=CHROME):
    m, f = Mesh(), Mesh()
    m.slab(ring(r, n), h - 0.028, h, top, edge=edge or top)
    _pedestal(m, h - 0.028, foot, col, CHROME, base)
    f.slab(ring(r, 10), h - 0.028, h, top)
    f.cyl((0, 0, 0), (0, 0, h - 0.03), col, CHROME, 5)
    f.flat(ring(foot, 8), 0.02, base)
    return m, f


def table_sq():
    m, f = Mesh(), Mesh()
    m.slab(rounded(0.70, 0.70, 0.025, 2), 0.712, 0.742, GREY_TOP, edge=("rubber", "#2b2c2c"))
    _pedestal(m, 0.712)
    f.box(-0.35, -0.35, 0.712, 0.35, 0.35, 0.742, GREY_TOP)
    f.cyl((0, 0, 0), (0, 0, 0.712), 0.032, CHROME, 5)
    f.flat(ring(0.24, 8), 0.02, DARK)
    return dict(mesh={"": m, "_lod1": f}, size=[0.7, 0.7, 0.74], solid=[[-0.34, -0.34, 0.34, 0.34, 0, 0.74]], lod=10)


def table_round():
    m, f = _round_table(0.535, 0.742, edge=("alu", "#a9acad"), foot=0.33)
    s = 0.40
    return dict(mesh={"": m, "_lod1": f}, size=[1.07, 1.07, 0.74], solid=[[-s, -s, s, s, 0, 0.74]], lod=10)


def table_cafe():
    m, f = _round_table(0.42, 0.742, ("laminate", "#8b8d8b"), edge=("alu", "#a9acad"), foot=0.27)
    return dict(mesh={"": m, "_lod1": f}, size=[0.84, 0.84, 0.74], solid=[[-0.32, -0.32, 0.32, 0.32, 0, 0.74]], lod=10)


def table_high():
    m, f = _round_table(0.38, 1.06, ("laminate", "#c9b48f"), foot=0.28)
    return dict(mesh={"": m, "_lod1": f}, size=[0.76, 0.76, 1.06], solid=[[-0.29, -0.29, 0.29, 0.29, 0, 1.06]], lod=10,
                spots=[dict(kind="stand", p=[math.cos(a) * 0.72, math.sin(a) * 0.72], yawDeg=math.degrees(a) + 180) for a in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2)])


def table_low():
    m, f = _round_table(0.30, 0.44, ("laminate", "#b9a888"), foot=0.2, n=22, col=0.022)
    return dict(mesh={"": m, "_lod1": f}, size=[0.6, 0.6, 0.44], solid=[[-0.24, -0.24, 0.24, 0.24, 0, 0.44]], lod=10)


def table_study():
    m, f = Mesh(), Mesh()
    top = ("laminate", "#c2a37a")
    m.slab(rounded(0.75, 1.5, 0.03, 2), 0.712, 0.742, top, edge=("rubber", "#3a332b"))
    f.box(-0.375, -0.75, 0.712, 0.375, 0.75, 0.742, top)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl((sx * 0.32, sy * 0.69, 0), (sx * 0.32, sy * 0.69, 0.712), 0.02, ALU, 8)
            f.bar((sx * 0.32, sy * 0.69, 0), (sx * 0.32, sy * 0.69, 0.712), 0.035, 0.035, ALU, caps=False)
        m.bar((sx * 0.32, -0.67, 0.685), (sx * 0.32, 0.67, 0.685), 0.02, 0.045, ALU, caps=False)
    return dict(mesh={"": m, "_lod1": f}, size=[0.75, 1.5, 0.74], solid=[[-0.36, -0.74, 0.36, 0.74, 0, 0.74]], lod=11)


def lectern():
    m = Mesh()
    w = ("mahogany", "#ffffff")
    m.box(-0.24, -0.32, 0.06, 0.22, 0.32, 1.02, w, skip="TB")
    m.box(-0.20, -0.28, 0.0, 0.18, 0.28, 0.06, ("rubber", "#1d1c1b"), skip="TB")
    a = [(-0.28, 1.0), (0.26, 1.14)]
    m.face([(-0.28, -0.35, 1.0), (0.26, -0.35, 1.14), (0.26, 0.35, 1.14), (-0.28, 0.35, 1.0)], ("laminate", "#3a332b"))
    m.face([(-0.28, 0.35, 0.965), (0.26, 0.35, 1.105), (0.26, -0.35, 1.105), (-0.28, -0.35, 0.965)], w)
    for y, sg in ((-0.35, 1), (0.35, -1)):
        q = [(a[0][0], y, 0.965), (a[1][0], y, 1.105), (a[1][0], y, 1.14), (a[0][0], y, 1.0)]
        m.face(q if sg > 0 else q[::-1], w)
    m.upright((0.26, -0.35), (0.26, 0.35), 1.105, 1.14, w)
    m.upright((-0.28, 0.35), (-0.28, -0.35), 0.965, 1.0, w)
    m.tube([(0.18, 0.1, 1.11), (0.16, 0.1, 1.26), (0.02, 0.06, 1.36)], 0.005, BLACK, 5)
    m.cyl((0.02, 0.06, 1.36), (-0.03, 0.045, 1.375), 0.011, BLACK, 8, caps=True)
    return dict(mesh={"": m}, size=[0.54, 0.7, 1.4], solid=[[-0.28, -0.35, 0.26, 0.35, 0, 1.12]], spots=[dict(kind="serve", p=[-0.6, 0], yawDeg=0)])


def shelf_low():
    """Bookshelf, 0.9 m wide, four shelves. The books are a picture on a slightly set-back front."""
    m, f = Mesh(), Mesh()
    w = ("oak", "#ffffff")
    for y in (-0.45, 0.43):
        m.box(-0.16, y, 0, 0.16, y + 0.02, 1.5, w, skip="B")
    m.box(-0.16, -0.43, 1.48, 0.16, 0.43, 1.5, w, skip="SN")
    m.box(-0.16, -0.43, 0.0, 0.16, 0.43, 0.08, w, skip="SNB")
    m.upright((-0.16, 0.43), (-0.16, -0.43), 0.08, 1.48, w)
    m.picture("books", (0.09, -0.43), (0.09, 0.43), 0.08, 1.48, fit=False)
    for h in (0.42, 0.77, 1.12):
        m.box(0.09, -0.43, h - 0.01, 0.155, 0.43, h + 0.01, w, skip="WSN")
    f.box(-0.16, -0.45, 0, 0.12, 0.45, 1.5, w, skip="BE")
    f.picture("books", (0.12, -0.45), (0.12, 0.45), 0.02, 1.48, fit=False)
    return dict(mesh={"": m, "_lod1": f}, size=[0.32, 0.9, 1.5], solid=[[-0.16, -0.45, 0.16, 0.45, 0, 1.5]], spots=[dict(kind="stand", p=[0.7, 0], yawDeg=180)], lod=14)


# ------------------------------------------------------------------------------------------------- counters, shops
def counter_food():
    """1.5 m of serving counter: panelled front, tray rail, sneeze guard, warm lamps under a hood shelf."""
    m, f = Mesh(), Mesh()
    p, top = ("laminate", "#ffffff", True), ("solidstone", "#d9d6cc")
    m.box(-0.35, -0.75, 0.10, 0.30, 0.75, 0.88, p, skip="TB")
    m.box(-0.32, -0.75, 0.0, 0.25, 0.75, 0.10, ("rubber", "#1d1c1b"), skip="TBSN")
    for y in (-0.375, 0.0, 0.375):
        m.box(0.295, y - 0.004, 0.12, 0.302, y + 0.004, 0.86, ("satin", "#3c3a36"), skip="WTB")
    m.box(-0.38, -0.75, 0.88, 0.33, 0.75, 0.92, top)
    for k in range(3):
        m.cyl((0.40 + 0.07 * k, -0.75, 0.86), (0.40 + 0.07 * k, 0.75, 0.86), 0.011, CHROME, 6)
    for y in (-0.6, 0.6):
        m.box(0.30, y - 0.015, 0.80, 0.56, y + 0.015, 0.85, "steel")
        m.cyl((0.20, y, 0.92), (0.20, y, 1.36), 0.014, CHROME, 8)
    m.box(-0.10, -0.55, 0.915, 0.12, 0.55, 0.926, ("steel", "#7d7f80"), skip="B")
    for i in range(3):
        y = -0.40 + 0.40 * i
        m.box(-0.09, y - 0.16, 0.921, 0.11, y + 0.16, 0.935, ("fabric", ["#a8632f", "#7f8f3a", "#c9a24a"][i]), skip="B")
    m.face([(0.24, -0.72, 1.02), (0.24, 0.72, 1.02), (0.16, 0.72, 1.36), (0.16, -0.72, 1.36)], "glass")
    m.box(-0.12, -0.74, 1.36, 0.24, 0.74, 1.385, "steel")
    m.box(-0.02, -0.65, 1.345, 0.04, 0.65, 1.36, "lamp_soft", skip="T")
    f.box(-0.35, -0.75, 0.0, 0.33, 0.75, 0.92, p, skip="BT", top=top)
    f.flat(rect(-0.38, -0.75, 0.33, 0.75), 0.92, top)
    f.box(0.38, -0.75, 0.85, 0.55, 0.75, 0.87, CHROME)
    f.box(-0.12, -0.74, 1.36, 0.24, 0.74, 1.385, "steel")
    return dict(mesh={"": m, "_lod1": f}, size=[0.92, 1.5, 1.39], solid=[[-0.38, -0.75, 0.56, 0.75, 0, 1.38]], lod=11,
                spots=[dict(kind="order", p=[0.95, 0], yawDeg=180), dict(kind="serve", p=[-0.75, 0], yawDeg=0)], lights=[dict(kind="strip", p=[0, -0.6, 1.33], q=[0, 0.6, 1.33], lm=900, k=2900)],
                tints=["#cdbfa4", "#8a4a2c", "#3e5a4c", "#2f3d47"])


def counter_plain():
    """1.5 m of plain counter with a till: cashiers, help desks."""
    m, f = Mesh(), Mesh()
    p, top = ("laminate", "#ffffff", True), ("solidstone", "#e9ebec")
    m.box(-0.35, -0.75, 0.10, 0.30, 0.75, 1.0, p, skip="TB")
    m.box(-0.32, -0.75, 0.0, 0.25, 0.75, 0.10, ("alu", "#a7bacd"), skip="TBSN")
    m.box(-0.38, -0.75, 1.0, 0.36, 0.75, 1.04, top)
    m.box(-0.16, -0.17, 1.04, 0.10, 0.17, 1.06, BLACK, skip="B")
    m.bar((-0.02, 0, 1.06), (0.02, 0, 1.20), 0.05, 0.03, BLACK)
    m.bar((0.02, 0, 1.16), (0.10, 0, 1.40), 0.36, 0.02, BLACK, up=(1, 0, 0))
    m.picture("laptop", (0.02, 0.165), (0.02, -0.165), 1.18, 1.38, fit=False, surf="picture")
    f.box(-0.38, -0.75, 0, 0.33, 0.75, 1.04, p, skip="B", top=top)
    return dict(mesh={"": m, "_lod1": f}, size=[0.74, 1.5, 1.42], solid=[[-0.38, -0.75, 0.36, 0.75, 0, 1.2]], lod=11,
                spots=[dict(kind="order", p=[0.75, 0], yawDeg=180), dict(kind="serve", p=[-0.75, 0], yawDeg=0)], tints=["#e6e9ea", "#cdbfa4", "#638eb0", "#8a4a2c"])


def shelf_goods():
    """Shop shelf seen from both sides, 1.2 m wide."""
    m = Mesh()
    s = ("satin", "#e4e2da")
    m.box(-0.30, -0.6, 0, 0.30, 0.6, 0.14, s, skip="B")
    m.box(-0.22, -0.6, 0.14, 0.22, 0.6, 1.36, s, skip="BEW")
    m.box(-0.26, -0.6, 1.36, 0.26, 0.6, 1.40, s)
    m.picture("goods", (0.22, -0.6), (0.22, 0.6), 0.14, 1.36, fit=False)
    m.picture("goods", (-0.22, 0.6), (-0.22, -0.6), 0.14, 1.36, fit=False)
    return dict(mesh={"": m}, size=[0.6, 1.2, 1.4], solid=[[-0.3, -0.6, 0.3, 0.6, 0, 1.4]], spots=[dict(kind="stand", p=[0.75, 0], yawDeg=180), dict(kind="stand", p=[-0.75, 0], yawDeg=0)])


def _board(name):
    def make():
        m = Mesh()
        m.box(-0.04, -0.82, -0.47, 0.0, 0.82, 0.47, BLACK, skip="E")
        m.picture(name, (0.0, -0.80), (0.0, 0.80), -0.45, 0.45, surf="screen", fit=False)
        return dict(mesh={"": m}, size=[0.04, 1.64, 0.94])
    return make


# ------------------------------------------------------------------------------------------- bins, screens, signs
def bin_grey():
    """Waste and recycling cabinet."""
    m, f = Mesh(), Mesh()
    b = ("powder", "#6f6f6c")
    m.box(-0.22, -0.24, 0.04, 0.22, 0.24, 1.0, b, skip="B")
    m.box(-0.20, -0.22, 0.0, 0.20, 0.22, 0.04, ("rubber", "#1d1c1b"), skip="TB")
    m.box(0.218, -0.17, 0.72, 0.224, 0.17, 0.88, ("satin", "#141516"), skip="W")
    m.box(-0.23, -0.25, 1.0, 0.23, 0.25, 1.02, "steel")
    m.cyl((0.222, 0, 0.60), (0.226, 0, 0.60), 0.045, ("satin", "#d9dbd8"), 14, caps=True)
    m.box(0.218, -0.20, 0.07, 0.222, 0.20, 0.52, ("powder", "#62625f"), skip="W")
    f.box(-0.22, -0.24, 0, 0.22, 0.24, 1.02, b, skip="B")
    return dict(mesh={"": m, "_lod1": f}, size=[0.46, 0.5, 1.02], solid=[[-0.23, -0.25, 0.23, 0.25, 0, 1.02]], spots=[dict(kind="stand", p=[0.6, 0], yawDeg=180)], lod=12)


def screen_70():
    m = Mesh()
    w, h = 0.79, 0.455
    m.box(-0.05, -w, -h, 0.0, w, h, BLACK, skip="E")
    for a, b, lo, hi in (((0, -w), (0, w), h - 0.012, h), ((0, -w), (0, w), -h, -h + 0.022), ((0, -w), (0, -w + 0.012), -h, h), ((0, w - 0.012), (0, w), -h, h)):
        m.upright(a, b, lo, hi, BLACK)
    m.picture("tv", (0.0, -w + 0.012), (0.0, w - 0.012), -h + 0.022, h - 0.012, surf="screen", fit=False)
    return dict(mesh={"": m}, size=[0.05, 1.58, 0.91])


def poster_stand():
    m = Mesh()
    m.box(-0.012, -0.32, 0.32, 0.012, 0.32, 1.72, ALU)
    m.picture("poster2", (0.0125, -0.29), (0.0125, 0.29), 0.46, 1.68, fit=False)
    m.picture("poster3", (-0.0125, 0.29), (-0.0125, -0.29), 0.46, 1.68, fit=False)
    m.cyl((0, 0, 0.02), (0, 0, 0.32), 0.016, ALU, 8)
    m.box(-0.2, -0.28, 0.0, 0.2, 0.28, 0.02, DARK, skip="B")
    return dict(mesh={"": m}, size=[0.4, 0.64, 1.72], solid=[[-0.15, -0.32, 0.15, 0.32, 0, 1.72]], spots=[dict(kind="stand", p=[1.0, 0], yawDeg=180)])


def exit_sign():
    """Hangs from its top edge; lettering on both sides."""
    m = Mesh()
    m.box(-0.02, -0.17, -0.27, 0.02, 0.17, -0.09, ("satin", "#e8e6df"), skip="EW")
    m.picture("exit", (0.02, -0.17), (0.02, 0.17), -0.27, -0.09, surf="exit", fit=False)
    m.picture("exit", (-0.02, 0.17), (-0.02, -0.17), -0.27, -0.09, surf="exit", fit=False)
    m.cyl((0, 0, -0.09), (0, 0, 0), 0.006, DARK, 6)
    return dict(mesh={"": m}, size=[0.04, 0.34, 0.27])


def _hanging(name, w, drop):
    def make():
        from . import signs
        m = Mesh()
        h = w / signs.aspect(name)
        m.box(-0.015, -w / 2 - 0.02, -drop - h - 0.02, 0.015, w / 2 + 0.02, -drop + 0.02, DARK)
        m.picture(name, (0.016, -w / 2), (0.016, w / 2), -drop - h, -drop, fit=False)
        m.picture(name, (-0.016, w / 2), (-0.016, -w / 2), -drop - h, -drop, fit=False)
        for y in (-w * 0.4, w * 0.4):
            m.cyl((0, y, -drop), (0, y, 0), 0.004, DARK, 5)
        return dict(mesh={"": m}, size=[0.03, w + 0.04, drop + h])
    return make


def _plate(name, h):
    """A sign on a wall: the wall is behind it at x = 0, the origin at its middle."""
    def make():
        from . import signs
        m = Mesh()
        w = h * signs.aspect(name)
        m.box(0, -w / 2, -h / 2, 0.012, w / 2, h / 2, ALU, skip="WE")
        m.picture(name, (0.012, -w / 2), (0.012, w / 2), -h / 2, h / 2, fit=False)
        return dict(mesh={"": m}, size=[0.012, w, h])
    return make


def planter():
    """Tall leaves in a square pot."""
    m, f = Mesh(), Mesh()
    m.box(-0.19, -0.19, 0, 0.19, 0.19, 0.55, ("satin", "#d8d5cc"), skip="BT")
    m.flat(rect(-0.18, -0.18, 0.18, 0.18), 0.52, ("rubber", "#2b231b"))
    rng = np.random.default_rng(5)
    for i in range(26):
        a, lean, H = float(rng.uniform(0, 6.283)), float(rng.uniform(0.05, 0.34)), float(rng.uniform(0.5, 1.0))
        x, y = float(rng.uniform(-0.11, 0.11)), float(rng.uniform(-0.11, 0.11))
        w = float(rng.uniform(0.025, 0.045))
        s, c = math.sin(a), math.cos(a)
        rows = []
        for t, k in ((0, 0.7), (0.4, 1.0), (0.75, 0.8), (1.0, 0.1)):
            q = lean * t * t
            rows.append([(x + c * q - s * w * k * sg, y + s * q + c * w * k * sg, 0.52 + H * t * (1 - 0.25 * lean * t)) for sg in (-1, 1)])
        sheet(m, rows, ("leather", ["#3f6b3a", "#557f45", "#2f5733"][i % 3]), 0.002, closed=True)
        if i % 3 == 0:
            q = [rows[0][0], rows[0][1], rows[2][1], rows[3][0], rows[2][0]]
            f.face([rows[0][0], rows[0][1], rows[2][1], rows[2][0]], ("leather", "#466f3d"))
            f.face([rows[2][0], rows[2][1], rows[0][1], rows[0][0]], ("leather", "#466f3d"))
    f.box(-0.19, -0.19, 0, 0.19, 0.19, 0.53, ("satin", "#d8d5cc"), skip="B", top=("rubber", "#2b231b"))
    return dict(mesh={"": m, "_lod1": f}, size=[0.7, 0.7, 1.5], solid=[[-0.19, -0.19, 0.19, 0.19, 0, 1.2]], lod=12)


# ---------------------------------------------------------------------------------------------------- hanging lamps
def globe_pendant():
    """Flattened opal globe on a short chrome stem."""
    m, f = Mesh(), Mesh()
    r, z = 0.23, -0.62
    prof = [(math.sin(a) * r, z - math.cos(a) * r * 0.72) for a in [math.pi * i / 12 for i in range(13)]]
    prof[0], prof[-1] = (0.0005, prof[0][1]), (0.0005, prof[-1][1])
    m.lathe((0, 0, 0), prof, "lamp_soft", 20)
    m.lathe((0, 0, 0), [(0.0005, z + 0.24), (0.06, z + 0.235), (0.095, z + 0.15), (0.10, z + 0.12)][::-1], CHROME, 16)
    m.cyl((0, 0, z + 0.22), (0, 0, 0), 0.009, CHROME, 6)
    m.cyl((0, 0, -0.03), (0, 0, 0), 0.06, CHROME, 12, caps=True)
    low = [(math.sin(a) * r, z - math.cos(a) * r * 0.72) for a in [math.pi * i / 6 for i in range(7)]]
    low[0], low[-1] = (0.0005, low[0][1]), (0.0005, low[-1][1])
    f.lathe((0, 0, 0), low, "lamp_soft", 9)
    f.cyl((0, 0, z + 0.14), (0, 0, 0), 0.012, CHROME, 4)
    return dict(mesh={"": m, "_lod1": f}, size=[0.46, 0.46, 0.8], lights=[dict(kind="globe", p=[0, 0, z], lm=2600, k=3000)], lod=14)


def linear_pendant():
    """A thin line of light, 1.8 m along y, on two wires."""
    m = Mesh()
    z = -0.65
    m.box(-0.03, -0.9, z, 0.03, 0.9, z + 0.07, ("alu", "#c9cbcc"), skip="B")
    m.box(-0.026, -0.89, z - 0.012, 0.026, 0.89, z, "lamp", skip="T")
    for y in (-0.7, 0.7):
        m.cyl((0, y, z + 0.07), (0, y, 0), 0.0025, CHROME, 4)
    return dict(mesh={"": m}, size=[0.06, 1.8, 0.72], lights=[dict(kind="strip", p=[0, -0.8, z - 0.04], q=[0, 0.8, z - 0.04], lm=3600, k=3500)])


# ---------------------------------------------------------------------------------------------------- moving doors
# Modelled 1 m wide along x from the hinge or jamb, 2.1 m high; the game stretches them into the opening.
def leaf_slide():
    m = Mesh()
    a = ("alu", "#9fa3a4")
    m.box(0.0, -0.022, 0.0, 0.045, 0.022, 2.1, a)
    m.box(0.955, -0.022, 0.0, 1.0, 0.022, 2.1, a)
    m.box(0.045, -0.022, 0.0, 0.955, 0.022, 0.10, a, skip="EW")
    m.box(0.045, -0.022, 2.04, 0.955, 0.022, 2.1, a, skip="EW")
    m.quad((0.045, 0, 0.10), (0.955, 0, 0.10), (0.955, 0, 2.04), (0.045, 0, 2.04), "glass_door")
    for x in (0.40, 0.52):
        m.box(x, -0.003, 1.02, x + 0.08, 0.003, 1.10, ("satin", "#e8eaea"), skip="TB")
    return dict(mesh={"": m}, size=[1.0, 0.044, 2.1], opens=dict(slide=1))


def leaf_glass():
    m = Mesh()
    a = ("alu", "#5d6466")
    m.box(0.0, -0.024, 0.0, 0.07, 0.024, 2.1, a)
    m.box(0.93, -0.024, 0.0, 1.0, 0.024, 2.1, a)
    m.box(0.07, -0.024, 0.0, 0.93, 0.024, 0.20, a, skip="EW")
    m.box(0.07, -0.024, 2.02, 0.93, 0.024, 2.1, a, skip="EW")
    m.quad((0.07, 0, 0.20), (0.93, 0, 0.20), (0.93, 0, 2.02), (0.07, 0, 2.02), "glass_door")
    for sy in (-1, 1):
        m.tube([(0.90, sy * 0.024, 0.85), (0.90, sy * 0.075, 0.88), (0.90, sy * 0.075, 1.22), (0.90, sy * 0.024, 1.25)], 0.011, "steel", 6)
        m.box(0.10, sy * 0.05 - 0.012, 1.0, 0.86, sy * 0.05 + 0.012, 1.05, "steel") if sy > 0 else None
    return dict(mesh={"": m}, size=[1.0, 0.15, 2.1], opens=dict(swing=88))


ITEMS = dict(
    chair_mesh=chair_mesh, chair_shell=chair_shell, chair_sled=chair_sled, stool_high=stool_high, lounge_round=lounge_round, sofa_low=sofa_low, cube_grey=cube_grey, desk_tablet=desk_tablet,
    table_sq=table_sq, table_round=table_round, table_cafe=table_cafe, table_high=table_high, table_low=table_low, table_study=table_study, lectern=lectern, shelf_low=shelf_low,
    counter_food=counter_food, counter_plain=counter_plain, shelf_goods=shelf_goods, menu_1=_board("menu1"), menu_2=_board("menu2"), menu_3=_board("menu3"),
    bin_grey=bin_grey, screen_70=screen_70, poster_stand=poster_stand, exit_sign=exit_sign, room_sign=_hanging("atrium", 1.5, 0.25), planter=planter,
    plate_wc=_plate("wc", 0.24), plate_stairs=_plate("stairs", 0.24), plate_lift=_plate("lift", 0.24), plate_room=_plate("room", 0.10), plate_office=_plate("office", 0.10),
    globe_pendant=globe_pendant, linear_pendant=linear_pendant, leaf_slide=leaf_slide, leaf_glass=leaf_glass,
)


# ----------------------------------------------------------------------------------------------------------- files
def save(models=True):
    """The shared kit: public/data/interiors/kit.json and public/models/interiors/kit.glb."""
    return _save(ITEMS, None, models)


def save_own(slug, items, models=True):
    """Furniture of one building: <slug>_kit.json and <slug>_kit.glb, loaded and dropped with it. items: {id: function},
    written like the ones above. Needs Interior(..., kit=True)."""
    twice = sorted(set(items) & set(ITEMS))
    if twice:
        raise ValueError("%s_kit: the shared kit already has %s" % (slug, ", ".join(twice)))
    return _save(items, slug, models)


def _save(items, slug, models):
    data, meshes, count = {}, [], {}
    for name, make in items.items():
        info = make()
        parts = info.pop("mesh")
        for suffix, m in parts.items():
            meshes.append((name + suffix, m, False))
        count[name] = [m.tris() for m in parts.values()]
        data[name] = info
    save_kit(data, slug)
    if models and meshes:
        file = (slug + "_kit" if slug else "kit") + ".glb"
        os.makedirs(TMP, exist_ok=True)
        glb(meshes, os.path.join(TMP, file))
        pack(TMP, os.path.join(PUBLIC, "models", "interiors"), [file])
    return count
