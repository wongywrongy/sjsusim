"""Furniture only this library has: king_library_kit.json and .glb, loaded and dropped with the building. Item axes: x is where
it faces, y its left, origin on the floor. Books are plain coloured blocks: no titles, no pictures."""
import math
import random

from ..kit.mesh import Mesh, rect

STEEL, DARK = "steel", ("satin", "#26292c")
SHELF, BACK = ("powder", "#d2cec2"), ("powder", "#8f8b80")
WOOD = ("oak", "#d69a62")
CHERRY = ("oak", "#a8623f")
TOP = ("laminate", "#e4e3de")
BOOKS = ["#6b2f2a", "#2f3f5c", "#3d5a45", "#8a7a55", "#25272b", "#a89b80", "#5b3b55", "#7a4a2a", "#39606b", "#b9b2a2", "#4b4f57", "#84352c"]


def mix(a, b, t):
    """From a to b: far away a shelf blurs into one tone."""
    p, q = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(p, q))


def plain(c):
    return ("carpet", c)                                   # its fine lines, stood upright, pass for spines


def _books(m, x, y0, y1, h, face, rng, simple=False):
    """A shelf of books seen from one side: blocks of a few books each, with a gap at one end now and then."""
    y = y0
    end = y1 - (rng.random() * 0.25 if rng.random() < 0.5 else 0.02)
    while y < end - 0.05:
        w = min(end - y, rng.choice((0.3, 0.5, 0.7)) if simple else rng.choice((0.05, 0.07, 0.09, 0.12, 0.16, 0.2)))
        t = 0.235 if simple else rng.choice((0.19, 0.21, 0.225, 0.24, 0.26))
        a, b = ((x, y), (x, y + w)) if face > 0 else ((x, y + w), (x, y))
        m.upright(a, b, h, h + t, plain(mix(rng.choice(BOOKS), "#5a5048", 0.6 if simple else 0.22)), grain=(0, 0, 1))
        if not simple and h < 1.7:
            q = [(x, y, h + t), (x, y + w, h + t), (x - face * 0.17, y + w, h + t), (x - face * 0.17, y, h + t)]
            m.face(q if face > 0 else q[::-1], plain("#cfc8b6"))
        y += w


def _range(length, height, shelves, bays, depth, seed, simple=False):
    m = Mesh()
    rng = random.Random(seed)
    L, D = length / 2, depth / 2
    m.box(-0.01, -L, 0.08, 0.01, L, height, BACK, skip="B" if not simple else "BT")
    m.box(-D, -L, 0, D, L, 0.08, SHELF, skip="B")
    for i in range(bays + 1):
        y = -L + length * i / bays
        if simple and 0 < i < bays:
            continue
        m.box(-D, y - 0.018, 0.08, D, y + 0.018, height, SHELF, skip="B")
    gap = (height - 0.12) / shelves
    for face in (1, -1):
        for k in range(shelves):
            z = 0.1 + gap * k
            if k and not simple:
                a, b = ((face * D, -L), (face * D, L))[::face]
                m.upright(a, b, z - 0.03, z, SHELF)
                q = [(0, -L, z), (D * face, -L, z), (D * face, L, z), (0, L, z)]
                m.face(q if face > 0 else q[::-1], SHELF)
            for i in range(1 if simple else bays):
                w = length / (1 if simple else bays)
                y = -L + w * i
                _books(m, face * (D - 0.05), y + 0.03, y + w - 0.03, z + 0.002, face, rng, simple)
    return m


def stack():
    a = _range(2.76, 2.12, 6, 3, 0.56, 3)
    a.box(-0.29, -1.38, 2.12, 0.29, 1.38, 2.15, SHELF, skip="")
    b = _range(2.76, 2.12, 6, 3, 0.56, 3, True)
    return dict(mesh={"": a, "_lod1": b}, size=[0.56, 2.78, 2.15], solid=[[-0.28, -1.39, 0.28, 1.39, 0, 2.15]], lod=11)


def stack_end():
    m = Mesh()
    m.box(-0.0, -0.31, 0.0, 0.045, 0.31, 2.22, ("oak", "#dcae7a"), skip="B")
    m.box(0.045, -0.11, 1.5, 0.056, 0.11, 1.72, ("satin", "#eceae2"), skip="W")
    return dict(mesh={"": m}, size=[0.05, 0.62, 2.22], solid=[[-0.01, -0.31, 0.05, 0.31, 0, 2.2]])


def carrel():
    """One place at the window: desk, two side screens, a curved lit canopy above the reader's eyes. The reader sits on -x and looks along +x."""
    m = Mesh()
    w = 0.61
    m.slab(rect(-0.36, -w, 0.36, w), 0.71, 0.745, TOP, edge=WOOD)
    for s in (-1, 1):
        y = s * w
        ring = [(-0.40, 0.0), (0.38, 0.0), (0.38, 1.24), (0.05, 1.24), (-0.40, 0.98)]
        for sg in (1, -1):
            yy = y + sg * 0.014
            q = [(x, yy, z) for x, z in ring]
            m.face(q if sg < 0 else q[::-1], WOOD)
        m.face([(-0.40, y + 0.014, 0), (-0.40, y - 0.014, 0), (-0.40, y - 0.014, 0.98), (-0.40, y + 0.014, 0.98)], WOOD)
        m.face([(-0.40, y - 0.014, 0.98), (0.05, y - 0.014, 1.24), (0.05, y + 0.014, 1.24), (-0.40, y + 0.014, 0.98)], WOOD)
    m.box(0.34, -w, 0.45, 0.37, w, 1.24, WOOD)
    arc = [(0.36 - 0.42 * math.sin(t * math.pi / 8), 1.12 + 0.20 * math.cos(t * math.pi / 8) - 0.02) for t in range(5)]
    for (x0, z0), (x1, z1) in zip(arc, arc[1:]):
        m.face([(x0, -w, z0), (x0, w, z0), (x1, w, z1), (x1, -w, z1)], ("satin", "#e8e8e2"))
        m.face([(x1, -w, z1 - 0.01), (x1, w, z1 - 0.01), (x0, w, z0 - 0.01), (x0, -w, z0 - 0.01)], ("satin", "#f3f2ea"))
    m.box(0.20, -w + 0.05, 1.22, 0.26, w - 0.05, 1.235, "lamp_soft")
    _chair(m, -0.62, 0, 0, WOOD)
    b = Mesh()
    b.box(-0.40, -w - 0.014, 0.0, 0.38, -w + 0.014, 1.2, WOOD, skip="B")
    b.box(-0.40, w - 0.014, 0.0, 0.38, w + 0.014, 1.2, WOOD, skip="B")
    b.box(-0.36, -w, 0.71, 0.36, w, 0.745, TOP)
    b.box(0.34, -w, 0.45, 0.37, w, 1.24, WOOD)
    b.box(-0.85, -0.22, 0.42, -0.42, 0.22, 0.46, WOOD)
    b.box(-0.88, -0.2, 0.46, -0.85, 0.2, 0.84, WOOD)
    return dict(mesh={"": m, "_lod1": b}, size=[1.26, 1.25, 1.24], solid=[[-0.40, -0.62, 0.38, 0.62, 0, 1.24], [-0.86, -0.22, -0.42, 0.22, 0, 0.84]],
                spots=[dict(kind="seat", p=[-0.62, 0], yawDeg=0, seat=0.45)], lod=10)


def _chair(m, x, y, yaw, wood):
    """Bent plywood shell on a steel frame with arms. Faces +x."""
    c = Mesh()
    seat = [(0.225, 0.445, 0.17), (0.19, 0.455, 0.215), (0.05, 0.44, 0.215), (-0.14, 0.43, 0.205), (-0.19, 0.47, 0.2), (-0.225, 0.62, 0.215), (-0.252, 0.81, 0.215), (-0.26, 0.86, 0.17)]
    for (x0, z0, w0), (x1, z1, w1) in zip(seat, seat[1:]):
        c.face([(x0, -w0, z0), (x0, w0, z0), (x1, w1, z1), (x1, -w1, z1)], wood, grain=(1, 0, 0.01))
        c.face([(x1, -w1, z1 - 0.012), (x1, w1, z1 - 0.012), (x0, w0, z0 - 0.012), (x0, -w0, z0 - 0.012)], wood, grain=(1, 0, 0.01))
    for s in (-1, 1):
        yy = s * 0.245
        c.tube([(0.24, yy, 0.0), (0.225, yy, 0.55), (0.17, yy, 0.645), (-0.13, yy, 0.665), (-0.235, yy, 0.6), (-0.29, yy, 0.0)], 0.012, STEEL, 5)
    c.cyl((0.2, -0.24, 0.41), (0.2, 0.24, 0.41), 0.009, STEEL, 5)
    c.cyl((-0.2, -0.24, 0.41), (-0.2, 0.24, 0.41), 0.009, STEEL, 5)
    m.stamp(c, (x, y, 0), yaw)


def chair():
    m = Mesh()
    _chair(m, 0, 0, 0, ("oak", "#ffffff", True))
    b = Mesh()
    b.box(-0.19, -0.22, 0.42, 0.22, 0.22, 0.455, ("oak", "#ffffff", True))
    b.box(-0.26, -0.22, 0.455, -0.2, 0.22, 0.86, ("oak", "#ffffff", True), skip="B")
    for s in (-1, 1):
        b.tube([(0.24, s * 0.245, 0.0), (0.2, s * 0.245, 0.65), (-0.21, s * 0.245, 0.65), (-0.29, s * 0.245, 0.0)], 0.014, STEEL, 3)
    return dict(mesh={"": m, "_lod1": b}, size=[0.52, 0.52, 0.86], solid=[[-0.25, -0.24, 0.22, 0.24, 0, 0.86]], spots=[dict(kind="seat", p=[0, 0], yawDeg=0, seat=0.45)],
                tints=["#e6cfb2", "#c79a76", "#6d7684", "#3a5a49", "#cc9c50", "#2f4f8f", "#9cc3da"], lod=9)


def table():
    m = Mesh()
    m.slab(rect(-0.45, -0.9, 0.45, 0.9), 0.715, 0.745, ("laminate", "#d5cfc2"), edge=WOOD)
    for x in (-0.38, 0.38):
        for y in (-0.8, 0.8):
            m.cyl((x, y, 0), (x, y, 0.715), 0.022, STEEL, 6)
    m.box(-0.38, -0.8, 0.66, 0.38, -0.78, 0.71, STEEL)
    m.box(-0.38, 0.78, 0.66, 0.38, 0.8, 0.71, STEEL)
    b = Mesh()
    b.box(-0.45, -0.9, 0.715, 0.45, 0.9, 0.745, ("laminate", "#d5cfc2"))
    b.box(-0.38, -0.81, 0, 0.38, -0.79, 0.71, STEEL, skip="B")
    b.box(-0.38, 0.79, 0, 0.38, 0.81, 0.71, STEEL, skip="B")
    return dict(mesh={"": m, "_lod1": b}, size=[0.9, 1.8, 0.745], solid=[[-0.45, -0.9, 0.45, 0.9, 0, 0.745]], lod=12)


def pc_table():
    m = table()["mesh"][""]
    b = table()["mesh"]["_lod1"]
    for t in (m, b):
        for y, w in ((-0.45, 0), (0.45, 0), (-0.45, 180), (0.45, 180)):
            c = Mesh()
            c.box(0.10, -0.25, 0.86, 0.125, 0.25, 1.17, DARK)
            c.upright((0.097, 0.235), (0.097, -0.235), 0.875, 1.155, ("satin", "#5b7690"))
            c.box(0.11, -0.03, 0.745, 0.13, 0.03, 0.87, DARK, skip="B")
            if t is m:
                c.box(0.04, -0.1, 0.745, 0.18, 0.1, 0.755, DARK, skip="B")
                c.box(-0.22, -0.2, 0.745, -0.08, 0.2, 0.765, DARK, skip="B")
            t.stamp(c, (-0.12 if w == 0 else 0.12, y, 0), w)
    return dict(mesh={"": m, "_lod1": b}, size=[0.9, 1.8, 1.17], solid=[[-0.45, -0.9, 0.45, 0.9, 0, 1.17]], lod=12)


def read_desk():
    """One place of the eighth-floor reading room: 2.1 x 1.6 m, a wood panel at each end, one lamp in the middle. [video: sizes likely]"""
    m, b = Mesh(), Mesh()
    top, end = ("laminate", "#dcd6c6"), ("oak", "#ecb264")
    for t in (m, b):
        t.box(-0.8, -1.0, 0.705, 0.8, 1.0, 0.74, ("satin", "#5a5d5e"), top=top)
        for s in (-1, 1):
            y = s * 1.02
            t.box(-0.75, y - 0.028, 0.12, 0.75, y + 0.028, 1.0, end, skip="B")
            t.box(-0.75, y - 0.02, 0.0, 0.75, y + 0.02, 0.12, ("satin", "#7d8183"), skip="TB")
    for x in (-0.62, 0.62):
        m.cyl((x, -0.99, 0.62), (x, 0.99, 0.62), 0.018, DARK, 5)
        for y in (-0.8, 0.8):
            m.cyl((x, y, 0), (x, y, 0.705), 0.02, DARK, 6)
    m.box(-0.07, 0.9, 0.74, 0.07, 0.98, 0.79, DARK, skip="B")                              # sockets
    m.box(-0.065, -0.065, 0.74, 0.065, 0.065, 0.752, STEEL, skip="B")
    m.box(-0.021, -0.021, 0.752, 0.021, 0.021, 1.45, STEEL, skip="TB")
    b.box(-0.025, -0.025, 0.74, 0.025, 0.025, 1.3, STEEL, skip="TB")
    for t, n in ((m, 18), (b, 7)):
        t.lathe((0, 0, 1.27), [(0.275, 0.0), (0.17, 0.35)], ("lamp_soft", "#45413a"), n)
        t.lathe((0, 0, 1.27), [(0.165, 0.345), (0.27, 0.005)], ("lamp_soft", "#b39a6c"), n)
    return dict(mesh={"": m, "_lod1": b}, size=[1.6, 2.1, 1.62], solid=[[-0.8, -1.05, 0.8, 1.05, 0, 1.0]], lights=[dict(kind="globe", p=[0, 0, 1.38], lm=520, k=2700)], lod=13)


def roll_table():
    """A small table on wheels in the glass corner. [video; its top there looks like an artwork, so this one is our own]"""
    m, b = Mesh(), Mesh()
    top = ("solidstone", "#3c4a50")
    for t in (m, b):
        t.box(-0.42, -0.8, 0.71, 0.42, 0.8, 0.74, ("satin", "#2b3033"), top=top)
    for y in (-0.62, 0.62):
        m.cyl((0, y, 0.1), (0, y, 0.71), 0.028, STEEL, 8)
        m.tube([(-0.34, y, 0.075), (-0.1, y, 0.13), (0.1, y, 0.13), (0.34, y, 0.075)], 0.02, STEEL, 6)
        b.box(-0.03, y - 0.03, 0.05, 0.03, y + 0.03, 0.71, STEEL, skip="TB")
        for x in (-0.34, 0.34):
            m.cyl((x, y - 0.018, 0.04), (x, y + 0.018, 0.04), 0.04, DARK, 10, caps=True)
    m.cyl((0, -0.62, 0.5), (0, 0.62, 0.5), 0.018, STEEL, 6)
    return dict(mesh={"": m, "_lod1": b}, size=[0.84, 1.6, 0.74], solid=[[-0.42, -0.8, 0.42, 0.8, 0, 0.74]], lod=12)


def club():
    m = Mesh()
    c = ("leather", "#ffffff", True)
    m.box(-0.36, -0.36, 0.12, 0.36, 0.36, 0.42, c)
    m.box(-0.38, -0.38, 0.12, -0.2, 0.38, 0.78, c)
    for s in (-1, 1):
        m.box(-0.38, s * 0.38, 0.12, 0.34, s * 0.27, 0.6, c)
    for x in (-0.32, 0.3):
        for y in (-0.32, 0.32):
            m.cyl((x, y, 0), (x, y, 0.12), 0.018, STEEL, 6)
    return dict(mesh={"": m}, size=[0.76, 0.76, 0.78], solid=[[-0.38, -0.38, 0.36, 0.38, 0, 0.78]], spots=[dict(kind="seat", p=[0.02, 0], yawDeg=0, seat=0.42)],
                tints=["#5a6a80", "#8c7460", "#6b7568", "#2c2e31"])


def low_table():
    m = Mesh()
    m.cyl((0, 0, 0.38), (0, 0, 0.41), 0.4, WOOD, 20, caps=True)
    m.cyl((0, 0, 0.0), (0, 0, 0.38), 0.03, STEEL, 8)
    m.cyl((0, 0, 0.0), (0, 0, 0.015), 0.24, STEEL, 16, caps=True)
    return dict(mesh={"": m}, size=[0.8, 0.8, 0.41], solid=[[-0.3, -0.3, 0.3, 0.3, 0, 0.41]])


def display():
    a = _range(2.0, 1.22, 3, 2, 0.6, 11)
    a.slab(rect(-0.32, -1.03, 0.32, 1.03), 1.22, 1.25, WOOD)
    b = _range(2.0, 1.22, 3, 2, 0.6, 11, True)
    b.box(-0.32, -1.03, 1.22, 0.32, 1.03, 1.25, WOOD)
    for t in (a, b):
        for y in (-1.02, 1.02):
            t.box(-0.31, y - 0.02, 0, 0.31, y + 0.02, 1.22, WOOD, skip="B")
    return dict(mesh={"": a, "_lod1": b}, size=[0.64, 2.08, 1.25], solid=[[-0.32, -1.04, 0.32, 1.04, 0, 1.25]], lod=16)


def counter():
    """A 1.6 m piece of service counter: wood front, white top, a screen on it. Visitors stand on +x."""
    m = Mesh()
    m.box(-0.34, -0.8, 0.08, 0.30, 0.8, 1.02, WOOD, skip="B")
    m.box(-0.30, -0.8, 0, 0.26, 0.8, 0.08, DARK, skip="BT")
    m.box(-0.38, -0.8, 1.02, 0.38, 0.8, 1.06, ("solidstone", "#f1f1ee"))
    m.box(-0.12, -0.28, 1.2, -0.095, 0.28, 1.54, DARK)
    m.upright((-0.122, 0.26), (-0.122, -0.26), 1.215, 1.525, ("satin", "#5b7690"))
    m.box(-0.12, -0.03, 1.06, -0.1, 0.03, 1.22, DARK, skip="B")
    m.box(-0.18, -0.11, 1.06, -0.03, 0.11, 1.07, DARK, skip="B")
    return dict(mesh={"": m}, size=[0.76, 1.6, 1.54], solid=[[-0.38, -0.8, 0.38, 0.8, 0, 1.06]],
                spots=[dict(kind="order", p=[0.85, 0], yawDeg=180), dict(kind="serve", p=[-0.8, 0], yawDeg=0)])


def ring_desk():
    """The round information desk: dark panels, a white top, open at the back."""
    m = Mesh()
    r0, r1, n = 1.55, 2.15, 24
    lo, hi = math.radians(-152), math.radians(152)
    at = lambda r, i: (r * math.cos(lo + (hi - lo) * i / n), r * math.sin(lo + (hi - lo) * i / n))
    for i in range(n):
        a, b, c, d = at(r1, i), at(r1, i + 1), at(r0, i + 1), at(r0, i)
        m.upright(a, b, 0.1, 1.04, ("mahogany", "#6a4a3c"))
        m.upright(c, d, 0.0, 1.04, ("mahogany", "#8a6a55"))
        A, B_, C, D = at(r1 + 0.09, i), at(r1 + 0.09, i + 1), at(r0 - 0.05, i + 1), at(r0 - 0.05, i)
        m.face([(*A, 1.09), (*B_, 1.09), (*C, 1.09), (*D, 1.09)], ("solidstone", "#f3f3f0"))
        m.upright(A, B_, 1.04, 1.09, ("solidstone", "#f3f3f0"))
        m.upright(C, D, 1.04, 1.09, ("solidstone", "#f3f3f0"))
        m.face([(*A, 1.04), (*D, 1.04), (*C, 1.04), (*B_, 1.04)], ("solidstone", "#e5e5e0"))
    for i, s in ((0, 1), (n, -1)):
        p, q = at(r1, i), at(r0, i)
        m.upright(*((q, p) if s > 0 else (p, q)), 0, 1.04, ("mahogany", "#6a4a3c"))
    for w in (-60, 0, 60):
        c = Mesh()
        c.box(1.72, -0.27, 1.22, 1.745, 0.27, 1.54, DARK)
        c.upright((1.718, 0.25), (1.718, -0.25), 1.235, 1.525, ("satin", "#5b7690"))
        c.box(1.725, -0.03, 1.09, 1.74, 0.03, 1.24, DARK, skip="B")
        m.stamp(c, (0, 0, 0), w)
    solid = []
    for k in range(8):
        w = math.radians(-133 + 38 * k)
        x, y = 1.88 * math.cos(w), 1.88 * math.sin(w)
        solid.append([x - 0.42, y - 0.42, x + 0.42, y + 0.42, 0, 1.09])
    spots = [dict(kind="order", p=[2.75 * math.cos(math.radians(w)), 2.75 * math.sin(math.radians(w))], yawDeg=(w + 180) % 360) for w in (-60, 0, 60)]
    spots += [dict(kind="serve", p=[0.9 * math.cos(math.radians(w)), 0.9 * math.sin(math.radians(w))], yawDeg=w % 360) for w in (-60, 0, 60)]
    return dict(mesh={"": m}, size=[4.3, 4.3, 1.54], solid=solid, spots=spots)


def case():
    m = Mesh()
    m.box(-0.35, -0.9, 0.0, 0.35, 0.9, 0.82, ("oak", "#e2b98a"), skip="B")
    m.box(-0.35, -0.9, 0.82, 0.35, 0.9, 0.84, ("satin", "#f0efe9"), skip="B")
    for a, b in (((-0.35, -0.9), (0.35, -0.9)), ((0.35, -0.9), (0.35, 0.9)), ((0.35, 0.9), (-0.35, 0.9)), ((-0.35, 0.9), (-0.35, -0.9))):
        m.upright(a, b, 0.84, 1.25, "glass")
    m.flat(rect(-0.35, -0.9, 0.35, 0.9), 1.25, "glass")
    for i, c in enumerate(("#8a7a55", "#6b2f2a", "#2f3f5c")):
        m.box(-0.14, -0.62 + 0.52 * i, 0.84, 0.14, -0.42 + 0.52 * i, 0.875, plain(c), skip="B")
    return dict(mesh={"": m}, size=[0.7, 1.8, 1.25], solid=[[-0.35, -0.9, 0.35, 0.9, 0, 1.25]])


def kiosk():
    """Self-checkout: a steel post with a screen and a shelf. The visitor stands on +x."""
    m = Mesh()
    m.box(-0.25, -0.35, 0, 0.2, 0.35, 0.9, ("satin", "#d5d8d8"), skip="B")
    m.box(-0.28, -0.38, 0.9, 0.3, 0.38, 0.94, ("solidstone", "#f1f1ee"))
    m.box(-0.2, -0.22, 1.05, -0.12, 0.22, 1.5, DARK)
    m.upright((-0.118, -0.2), (-0.118, 0.2), 1.08, 1.47, ("satin", "#5b7690"))
    m.box(-0.19, -0.05, 0.94, -0.13, 0.05, 1.06, DARK, skip="B")
    return dict(mesh={"": m}, size=[0.6, 0.76, 1.5], solid=[[-0.28, -0.38, 0.3, 0.38, 0, 1.5]], spots=[dict(kind="order", p=[0.8, 0], yawDeg=180)])


def planter():
    m = Mesh()
    rng = random.Random(5)
    m.lathe((0, 0, 0), [(0.20, 0.0), (0.27, 0.42), (0.25, 0.42)], ("satin", "#5a5e60"), 14)
    m.cyl((0, 0, 0.38), (0, 0, 0.385), 0.25, plain("#3a2c20"), 12, caps=True)
    for i in range(34):
        w, r, z = rng.uniform(0, 6.28), rng.uniform(0.25, 0.55), rng.uniform(0.25, 0.75)
        d = (math.cos(w), math.sin(w))
        a = (d[0] * 0.05, d[1] * 0.05, 0.4)
        p = (d[0] * r * 0.6, d[1] * r * 0.6, 0.4 + z)
        q = (d[0] * r * 1.15, d[1] * r * 1.15, 0.4 + z * 0.8)
        s = (-d[1] * 0.06, d[0] * 0.06)
        g = plain(rng.choice(("#3f6b35", "#4f7d3d", "#2f5a30")))
        for x, y in (((a, 0.3), (p, 1.0)), ((p, 1.0), (q, 0.1))):
            (e, we), (f, wf) = x, y
            quad = [(e[0] - s[0] * we, e[1] - s[1] * we, e[2]), (e[0] + s[0] * we, e[1] + s[1] * we, e[2]), (f[0] + s[0] * wf, f[1] + s[1] * wf, f[2]), (f[0] - s[0] * wf, f[1] - s[1] * wf, f[2])]
            m.face(quad, g)
            m.face(quad[::-1], g)
    return dict(mesh={"": m}, size=[1.0, 1.0, 1.1], solid=[[-0.26, -0.26, 0.26, 0.26, 0, 0.9]])


def stanchion():
    """A post with 1.8 m of belt along +y."""
    m = Mesh()
    m.cyl((0, 0, 0), (0, 0, 0.02), 0.16, DARK, 14, caps=True)
    m.cyl((0, 0, 0.02), (0, 0, 0.98), 0.03, DARK, 8, caps=True)
    m.box(-0.002, 0.03, 0.88, 0.002, 1.77, 0.93, DARK)
    return dict(mesh={"": m}, size=[0.32, 1.95, 0.98], solid=[[-0.04, -0.04, 0.04, 1.8, 0, 0.98]])


def bin_():
    m = Mesh()
    m.cyl((0, 0, 0.03), (0, 0, 0.86), 0.24, ("alu", "#9ea3a6"), 18)
    m.lathe((0, 0, 0.86), [(0.25, 0.0), (0.25, 0.04), (0.11, 0.09)], STEEL, 18)
    m.cyl((0, 0, 0.945), (0, 0, 0.948), 0.11, DARK, 14, caps=True)
    return dict(mesh={"": m}, size=[0.5, 0.5, 0.95], solid=[[-0.22, -0.22, 0.22, 0.22, 0, 0.95]])


def sign():
    """A blank blue board hanging from the ceiling (its top is at the origin)."""
    m = Mesh()
    m.box(-0.03, -0.95, -0.95, 0.03, 0.95, -0.5, ("satin", "#2c4f8a"))
    for y in (-0.7, 0.7):
        m.cyl((0, y, -0.5), (0, y, 0), 0.008, STEEL, 5)
    return dict(mesh={"": m}, size=[0.06, 1.9, 0.95])


def panel():
    """A free-standing panel with blank lit boards (the directory by the escalators)."""
    m = Mesh()
    m.box(-0.06, -0.6, 0.0, 0.06, 0.6, 2.1, ("satin", "#4c4a47"), skip="B")
    for i in range(3):
        for j in range(2):
            y, z = -0.27 + 0.54 * j, 0.95 + 0.38 * i
            for s in (1, -1):
                a, b = ((s * 0.063, y - 0.24 * s), (s * 0.063, y + 0.24 * s))
                m.upright(a, b, z - 0.16, z + 0.16, ("satin", "#e6ebea"))
    return dict(mesh={"": m}, size=[0.12, 1.2, 2.1], solid=[[-0.06, -0.6, 0.06, 0.6, 0, 2.1]])


def _leaf(handle):
    m = Mesh()
    f = ("alu", "#aab0b2")
    for x0, x1, z0, z1 in ((0, 0.07, 0, 2.1), (0.93, 1.0, 0, 2.1), (0.07, 0.93, 0, 0.12), (0.07, 0.93, 2.02, 2.1)):
        m.box(x0, -0.022, z0 + 0.008, x1, 0.022, z1 - 0.004, f)
    m.upright((0.07, 0), (0.93, 0), 0.12, 2.02, "glass_door")
    if handle:
        for s in (-1, 1):
            m.cyl((0.88, s * 0.06, 0.8), (0.88, s * 0.06, 1.3), 0.013, STEEL, 8, caps=True)
            for z in (0.85, 1.25):
                m.cyl((0.88, 0, z), (0.88, s * 0.06, z), 0.008, STEEL, 6)
    return m


def leaf_slide():
    return dict(mesh={"": _leaf(False)}, size=[1.0, 0.05, 2.1], opens=dict(slide=0.94))


def leaf_swing():
    return dict(mesh={"": _leaf(True)}, size=[1.0, 0.14, 2.1], opens=dict(swing=88))


ITEMS = {"kl_stack": stack, "kl_stack_end": stack_end, "kl_carrel": carrel, "kl_chair": chair, "kl_table": table, "kl_pc_table": pc_table, "kl_read_desk": read_desk, "kl_roll_table": roll_table, "kl_club": club,
         "kl_low_table": low_table, "kl_display": display, "kl_counter": counter, "kl_ring_desk": ring_desk, "kl_case": case, "kl_kiosk": kiosk, "kl_planter": planter,
         "kl_stanchion": stanchion, "kl_bin": bin_, "kl_sign": sign, "kl_panel": panel, "kl_leaf_slide": leaf_slide, "kl_leaf_swing": leaf_swing}
