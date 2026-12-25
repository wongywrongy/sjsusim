"""Furniture of this building only: morris_dailey_kit. Ids start with md_, because the shared kit's ids are taken.
Item axes: x is where a thing faces, y its left, h up; the origin is on the floor, or at the ceiling for lamps."""
import math

from ..kit.mesh import Mesh, unit
from . import common as C

SEAT_CLOTH = ("fabric", "#1a1a1e")
SHELL = ("plastic", "#1d1d20")
STEEL = ("powder", "#161617")
PLY = ("satin", "#c9a878")
END = C.over("mahogany", "#5f2c1b")
PAD = C.over("mahogany", "#4c2417")
FROST = ("lamp_soft", "#efbd6c")
AMBER = ("lamp_soft", "#d4701c")


def plate(m, at, outline, t, front, back=None, edge=None, sides=None):
    """A flat piece with an outline [(y, q), ...] counter-clockwise seen from its front. at(y, q, d): point at depth d behind the front."""
    m.face([at(y, q, 0.0) for y, q in outline], front)
    if back:
        m.face([at(y, q, t) for y, q in reversed(outline)], back)
    n = len(outline)
    for i in range(n):
        if sides and i not in sides:
            continue
        a, b = outline[i], outline[(i + 1) % n]
        m.face([at(*b, 0.0), at(*a, 0.0), at(*a, t), at(*b, t)], edge or front)


def rounded(w, h, r, n=3, rb=None):
    """Outline of a plate w wide and h high, corners rounded: r on top, rb below."""
    rb = r if rb is None else rb
    out = []
    for cx, cy, rr, a0 in ((-w / 2, 0, rb, 180), (w / 2, 0, rb, 270), (w / 2, h, r, 0), (-w / 2, h, r, 90)):
        x = cx + (rr if cx < 0 else -rr)
        y = cy + (rr if cy == 0 else -rr)
        k = n if rr > 0 else 0
        for i in range(k + 1):
            a = math.radians(a0 + 90 * i / max(k, 1))
            out.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    return out


def seat():
    """A hall seat, folded up: tall black back, armrest on its left, steel foot. As in the photos."""
    def lean(x0, h0, deg):
        a = math.radians(deg)
        up, fw = (-math.sin(a), math.cos(a)), (math.cos(a), math.sin(a))
        # seen from the front (+x) the right-hand side is -y... an outline counter-clockwise in (y, q) faces +x
        return lambda y, q, d: (x0 + up[0] * q - fw[0] * d, y, h0 + up[1] * q - fw[1] * d)
    m = Mesh()
    back = lean(-0.115, 0.36, 15)
    plate(m, back, rounded(0.50, 0.70, 0.075, 3, 0.03), 0.075, SEAT_CLOTH, SHELL, SHELL)
    cush = rounded(0.41, 0.56, 0.06, 2, 0.04)
    plate(m, lambda y, q, d: back(y, q + 0.075, d - 0.028), cush, 0.03, SEAT_CLOTH)
    pan = lean(0.035, 0.33, 9)
    plate(m, pan, rounded(0.47, 0.45, 0.07, 2, 0.05), 0.095, SHELL, SEAT_CLOTH, SEAT_CLOTH)
    m.box(-0.13, 0.258, 0.0, -0.055, 0.292, 0.60, STEEL, skip="TB")
    m.box(-0.17, 0.235, 0.0, 0.0, 0.315, 0.014, STEEL, skip="B")
    m.box(-0.20, 0.250, 0.60, 0.13, 0.300, 0.638, PAD, skip="")
    far = Mesh()
    plate(far, back, [(-0.25, 0.0), (0.25, 0.0), (0.25, 0.645), (0.195, 0.70), (-0.195, 0.70), (-0.25, 0.645)], 0.075, SEAT_CLOTH, SHELL, SHELL)
    far.face([pan(y, q, 0.0) for y, q in ((-0.235, 0), (0.235, 0), (0.235, 0.45), (-0.235, 0.45))], SHELL)
    far.box(-0.20, 0.250, 0.60, 0.13, 0.300, 0.638, PAD, skip="BW")
    far.box(-0.13, 0.258, 0.0, -0.055, 0.292, 0.60, STEEL, skip="TBW")
    return dict(mesh={"": m, "_lod1": far}, size=[0.45, 0.58, 1.04], lod=8, spots=[dict(kind="seat", p=[0.31, 0], yawDeg=0, seat=0.45)])


def seat_end():
    """The side of a row at the aisle: wooden panel with a pale plywood edge on a steel foot. Looks the same from both sides."""
    m = Mesh()
    o = [(x - 0.03, z + 0.27) for x, z in rounded(0.37, 0.40, 0.07, 2, 0.09)]
    t = 0.027
    m.face([(x, -t, z) for x, z in o], END)
    m.face([(x, t, z) for x, z in reversed(o)], END)
    n = len(o)
    for i in range(n):
        a, b = o[i], o[(i + 1) % n]
        m.face([(b[0], -t, b[1]), (a[0], -t, a[1]), (a[0], t, a[1]), (b[0], t, b[1])], PLY)
    m.box(-0.135, -0.021, 0.0, -0.05, 0.021, 0.30, STEEL, skip="TB")
    m.box(-0.18, -0.045, 0.0, 0.01, 0.045, 0.016, STEEL, skip="B")
    m.box(-0.215, -0.034, 0.655, 0.145, 0.034, 0.70, PAD)
    return dict(mesh={"": m}, size=[0.4, 0.08, 0.70])


def _octagon(m, prof, surf, edge=None, n=8, w=0.011, a0=math.pi / 8):
    """Flat facets round the axis between (radius, height) pairs; edge: strips along the ribs."""
    P = lambda r, h, i: (r * math.cos(a0 + 2 * math.pi * i / n), r * math.sin(a0 + 2 * math.pi * i / n), h)
    for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
        for i in range(n):
            t = a0 + 2 * math.pi * (i + 0.5) / n
            pts = [P(r0, h0, i), P(r0, h0, i + 1), P(r1, h1, i + 1), P(r1, h1, i)]
            if r0 < 1e-6: pts = [pts[0], pts[2], pts[3]]
            elif r1 < 1e-6: pts = [pts[0], pts[1], pts[2]]
            to = unit((math.cos(t) * abs(h1 - h0), math.sin(t) * abs(h1 - h0), -(r1 - r0) if h1 >= h0 else (r1 - r0)))
            C.towards(m, pts, to, surf)
            if edge and max(r0, r1) > 0.05:
                m.bar(P(r0 + 0.004, h0, i), P(r1 + 0.004, h1, i), w, w, edge, caps=False)


def _ring(m, r, h, surf, n=8, w=0.014, a0=math.pi / 8):
    P = [(r * math.cos(a0 + 2 * math.pi * i / n), r * math.sin(a0 + 2 * math.pi * i / n), h) for i in range(n)]
    for i in range(n):
        m.bar(P[i], P[(i + 1) % n], w, w, surf, caps=False)


def _lantern(rod, k, lm):
    """Frosted octagon in two tiers with brass edges, an amber crown of petals, a rod. k: scale."""
    m = Mesh()
    b, g = C.BRASS, FROST
    m.cyl((0, 0, -0.05), (0, 0, 0), 0.085 * k, b, 12, r2=0.10 * k, caps=True)
    m.cyl((0, 0, -rod + 0.30 * k), (0, 0, -0.05), 0.011, b, 6)
    m.lathe((0, 0, -rod + 0.30 * k), [(0.012, 0.05 * k), (0.035 * k, 0.03 * k), (0.035 * k, -0.03 * k), (0.012, -0.05 * k)][::-1], b, 8)
    z = -rod
    for i in range(8):                                      # petals, bent outwards
        a = 2 * math.pi * i / 8
        e, q = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        rows = []
        for r, h, w in ((0.115, -0.02, 0.040), (0.105, 0.14, 0.046), (0.135, 0.27, 0.040), (0.215, 0.335, 0.010)):
            rows.append([((e[0] * (r + c) + q[0] * w * s) * k, (e[1] * (r + c) + q[1] * w * s) * k, z + h * k) for s, c in ((-1, -0.012), (0, 0.012), (1, -0.012))])
        C.sheet(m, rows, AMBER, (e[0], e[1], -0.2), both=True)
    top, low = z - 0.02 * k, z - 0.22 * k
    _octagon(m, [(0.10 * k, top), (0.50 * k, top - 0.02 * k)], ("lamp_soft", "#d9ab62"))
    _octagon(m, [(0.36 * k, low - 0.09 * k), (0.56 * k, low), (0.56 * k, top - 0.02 * k)], g, b)
    _octagon(m, [(0.50 * k, top - 0.02 * k), (0.56 * k, top - 0.02 * k)], b)
    _ring(m, 0.565 * k, top - 0.02 * k, b)
    _ring(m, 0.565 * k, low, b)
    _ring(m, 0.365 * k, low - 0.09 * k, b)
    _octagon(m, [(0.05 * k, low - 0.24 * k), (0.33 * k, low - 0.19 * k), (0.33 * k, low - 0.09 * k)], ("lamp_soft", "#ffdca0"), b)
    _ring(m, 0.335 * k, low - 0.19 * k, b)
    m.lathe((0, 0, low - 0.24 * k), [(0.0, -0.075 * k), (0.028 * k, -0.05 * k), (0.018 * k, -0.02 * k), (0.055 * k, 0.012 * k)], b, 8)
    return dict(mesh={"": m}, size=[1.15 * k, 1.15 * k, rod + 0.55 * k], lights=[dict(kind="globe", p=[0, 0, round(z - 0.2 * k, 2)], lm=lm, k=2750)])


def _leaf(glazed):
    """A door leaf 1.00 x 2.10, hinged at the origin along +x; the game stretches it to the opening."""
    m = Mesh()
    s, t = (C.DOOR, 0.05) if glazed else (C.WOOD, 0.045)
    f = C.W(m, (0.0, -t / 2), (1.0, -t / 2))
    b = C.W(m, (1.0, t / 2), (0.0, t / 2))
    for w in (f, b):
        if glazed:
            for q in ((0.0, 0.13, 0.0, 2.1), (0.87, 1.0, 0.0, 2.1), (0.13, 0.87, 0.0, 0.84), (0.13, 0.87, 1.93, 2.1)):
                w.quad(*q, s)
            C.panel(w, 0.17, 0.83, 0.24, 0.78, s, 0.0, 0.05, 0.014)
            for h in (1.20, 1.565):
                w.bar(0.13, 0.87, h - 0.012, h + 0.012, 0.0, t / 2, s, skip="LR")
            w.bar(0.488, 0.512, 0.84, 1.93, 0.0, t / 2, s, skip="TB")
            for a, o in ((0.13, 1), (0.87, -1)):
                w.turn([(a, 0.84, 0), (a, 1.93, 0), (a, 1.93, t / 2), (a, 0.84, t / 2)], (o, 0, 0), s)
            w.turn([(0.13, 0.84, 0), (0.87, 0.84, 0), (0.87, 0.84, t / 2), (0.13, 0.84, t / 2)], (0, 1, 0), s)
        else:
            w.quad(0.0, 1.0, 0.0, 2.1, s)
            C.panel(w, 0.13, 0.87, 0.26, 0.86, s, 0.0, 0.055, 0.016)
            C.panel(w, 0.13, 0.87, 1.10, 1.96, s, 0.0, 0.055, 0.016)
        w.quad(0.02, 0.98, 0.015, 0.17, C.BRASS_M, -0.003)
        x = 0.90 if w is f else 0.05
        w.quad(x, x + 0.05, 0.93, 1.21, C.BRASS_M, -0.003)
        w.bar(x + 0.012, x + 0.036, 0.95, 1.19, -0.05, -0.028, C.BRASS)
    m.face([(1.0, -t / 2, 0), (1.0, t / 2, 0), (1.0, t / 2, 2.1), (1.0, -t / 2, 2.1)], s)
    m.face([(0.0, t / 2, 0), (0.0, -t / 2, 0), (0.0, -t / 2, 2.1), (0.0, t / 2, 2.1)], s)
    m.face([(0, -t / 2, 2.1), (1, -t / 2, 2.1), (1, t / 2, 2.1), (0, t / 2, 2.1)], s)
    if glazed:
        m.face([(0.13, 0, 0.84), (0.87, 0, 0.84), (0.87, 0, 1.93), (0.13, 0, 1.93)], "glass_door")
    return dict(mesh={"": m}, size=[1.0, t, 2.1], opens=dict(swing=88))


def lectern():
    """Plain, no lettering: brown grey laminate, slanted top, a small lamp arm's worth of microphone."""
    m = Mesh()
    s, d = ("laminate", "#4c4340"), ("powder", "#1a1a1b")
    m.box(-0.30, -0.36, 0.0, 0.28, 0.36, 0.08, ("laminate", "#3a3331"), skip="B")
    m.box(-0.27, -0.33, 0.08, 0.25, 0.33, 1.02, s, skip="BT")
    for y, sg in ((-0.35, -1), (0.35, 1)):
        C.towards(m, [(-0.30, y, 1.02), (0.28, y, 1.02), (0.28, y, 1.20), (-0.30, y, 1.06)], (0, sg, 0), s)
    C.towards(m, [(0.28, -0.35, 1.02), (0.28, 0.35, 1.02), (0.28, 0.35, 1.20), (0.28, -0.35, 1.20)], (1, 0, 0), s)
    C.towards(m, [(-0.30, -0.35, 1.02), (-0.30, 0.35, 1.02), (-0.30, 0.35, 1.06), (-0.30, -0.35, 1.06)], (-1, 0, 0), s)
    C.towards(m, [(-0.30, -0.35, 1.06), (0.28, -0.35, 1.20), (0.28, 0.35, 1.20), (-0.30, 0.35, 1.06)], (0, 0, 1), s)
    m.face([(-0.30, -0.35, 1.02), (-0.30, 0.35, 1.02), (0.28, 0.35, 1.02), (0.28, -0.35, 1.02)], s)
    m.tube([(0.20, 0.18, 1.17), (0.20, 0.18, 1.34), (0.10, 0.12, 1.46)], 0.006, d, 5)
    m.cyl((0.10, 0.12, 1.46), (0.05, 0.09, 1.49), 0.013, d, 6, caps=True)
    return dict(mesh={"": m}, size=[0.6, 0.72, 1.2], solid=[[-0.30, -0.36, 0.28, 0.36, 0.0, 1.2]], spots=[dict(kind="stand", p=[-0.72, 0], yawDeg=0)])


def bench():
    """Lobby bench: dark wood, leather seat."""
    m = Mesh()
    for y in (-0.72, 0.72):
        m.box(-0.20, y - 0.03, 0.0, 0.20, y + 0.03, 0.40, C.WOOD_D, skip="BT")
    m.box(-0.22, -0.80, 0.36, 0.22, 0.80, 0.41, C.WOOD_D)
    m.box(-0.205, -0.785, 0.41, 0.205, 0.785, 0.465, ("leather", "#4a2a20"), skip="B")
    return dict(mesh={"": m}, size=[0.44, 1.6, 0.465], solid=[[-0.22, -0.80, 0.22, 0.80, 0.0, 0.465]],
                spots=[dict(kind="seat", p=[0.52, y], yawDeg=0, seat=0.465) for y in (-0.5, 0.0, 0.5)])


ITEMS = {
    "md_seat": seat, "md_seat_end": seat_end, "md_lectern": lectern, "md_bench": bench,
    "md_lantern": lambda: _lantern(2.35, 1.0, 13000), "md_lantern_s": lambda: _lantern(0.75, 0.62, 3600),
    "md_leaf": lambda: _leaf(False), "md_leaf_glass": lambda: _leaf(True),
}
