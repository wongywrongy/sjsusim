"""Shop furniture of the Student Union: clothes on racks and tables, wall displays, tills, signs, lamps. Same rules as the shared
kit (kit/furniture.py). Shirts, boxes and bottles are plain: no marks, no brands. Fronts look along +x, wall pieces have the wall at x = 0."""
import math

import numpy as np

from ..kit.furniture import BLACK, CHROME
from ..kit.mesh import Mesh, rect
from .letters import word

WOOD = ("oak", "#fbeacb")
DARKWOOD = ("mahogany", "#6b4a3c")
IRON = ("powder", "#4c4a48")
CLOTHS = ["#1f3f94", "#22252a", "#8d9196", "#b9d3e6", "#27304a", "#e9e6de", "#6a6f76", "#d9a62e"]     # royal, black, grey, light blue, navy, white, dark grey, gold
SHIRT = [(-0.07, 0.0), (-0.21, -0.05), (-0.27, -0.27), (-0.235, -0.30), (-0.225, -0.72), (0.225, -0.72), (0.235, -0.30), (0.27, -0.27), (0.21, -0.05), (0.07, 0.0)]


def tinted(k=1.0):
    c = "#%02x%02x%02x" % ((int(255 * k),) * 3)
    return ("fabric", c, True)


def hang(m, y, z, surf, t=0.030, k=1.0):
    """A shirt on a bar that runs along y, seen from its side: thin, its breadth across x."""
    p = [(x * k, z + h * k) for x, h in SHIRT]
    m.face([(x, y - t / 2, h) for x, h in p][::-1], surf)
    m.face([(x, y + t / 2, h) for x, h in p], surf)
    for i, j in ((0, 1), (1, 2), (3, 4), (5, 6), (7, 8), (8, 9)):
        a, b = p[i], p[j]
        m.face([(a[0], y - t / 2, a[1]), (a[0], y + t / 2, a[1]), (b[0], y + t / 2, b[1]), (b[0], y - t / 2, b[1])][::-1], surf)


def front(m, x, y, z, surf, k=1.0, print_=None):
    """A shirt hung with its breast towards +x."""
    m.face([(x, y + a * k, z + h * k) for a, h in SHIRT], surf)
    m.face([(x - 0.04, y + a * k, z + h * k) for a, h in SHIRT][::-1], surf)
    for i, j in ((3, 4), (4, 5), (5, 6), (0, 1), (8, 9)):
        a, b = SHIRT[i], SHIRT[j]
        m.face([(x - 0.04, y + a[0] * k, z + a[1] * k), (x - 0.04, y + b[0] * k, z + b[1] * k), (x, y + b[0] * k, z + b[1] * k), (x, y + a[0] * k, z + a[1] * k)], surf)
    if print_:
        band, c = print_
        for i, w in enumerate(band):
            zz = z - (0.20 + 0.045 * i) * k
            m.face([(x + 0.002, y - w * k, zz - 0.03 * k), (x + 0.002, y + w * k, zz - 0.03 * k), (x + 0.002, y + w * k, zz), (x + 0.002, y - w * k, zz)], ("satin", c))


def pile(m, x, y, z, n, surfs, a=0.28, b=0.34, t=0.042):
    for i in range(n):
        o = 0.006 * ((i * 7) % 3 - 1)
        m.box(x - a / 2 + o, y - b / 2 - o, z + t * i, x + a / 2 + o, y + b / 2 - o, z + t * (i + 1) - 0.004, surfs[i % len(surfs)], skip="B")


def cap(m, x, y, z, surf, r=0.085, n=8, face=1):
    m.lathe((x, y, z), [(r, 0), (r * 0.97, r * 0.55), (r * 0.6, r * 1.05), (0.0005, r * 1.2)], surf, n)
    m.face([(x + r * 0.5, y - r * 0.85, z + 0.004), (x + r * 1.9 * face, y - r * 0.55, z - 0.012), (x + r * 1.9 * face, y + r * 0.55, z - 0.012), (x + r * 0.5, y + r * 0.85, z + 0.004)], surf)


def torso(m, x, y, z, surf, hood=True, arms=True, n=14):
    m.lathe((x, y, z), [(0.165, 0), (0.185, 0.03), (0.175, 0.10), (0.195, 0.36), (0.185, 0.47), (0.09, 0.545), (0.055, 0.56), (0.055, 0.62), (0.0005, 0.625)], surf, n, stretch=(0.66, 1.06))
    if hood:
        m.lathe((x - 0.055, y, z + 0.47), [(0.05, 0), (0.115, 0.04), (0.10, 0.10), (0.05, 0.12)], surf, 10, stretch=(0.7, 1.0))
    if arms:
        for s in (-1, 1):
            m.tube([(x, y + 0.185 * s, z + 0.47), (x + 0.02, y + 0.245 * s, z + 0.27), (x + 0.09, y + 0.215 * s, z + 0.07), (x + 0.15, y + 0.12 * s, z + 0.03)], 0.052, surf, 7, caps=True)


def cup(m, x, y, z, h=0.17, c="#27408f"):
    m.cyl((x, y, z), (x, y, z + h * 0.62), 0.032, ("solidstone", "#eef0f0"), 10, r2=0.039)
    m.cyl((x, y, z + h * 0.62), (x, y, z + h), 0.039, ("backglass", c), 10, r2=0.041)
    m.cyl((x, y, z + h), (x, y, z + h + 0.008), 0.043, CHROME, 10, caps=True)


# ---------------------------------------------------------------------------------------------------------- clothes
def rack_bar():
    """A straight rail with one kind of shirt, 1.5 m long."""
    m, f = Mesh(), Mesh()
    for y in (-0.76, 0.76):
        m.box(-0.014, y - 0.014, 0.05, 0.014, y + 0.014, 1.52, IRON, skip="B")
        m.box(-0.27, y - 0.016, 0.03, 0.27, y + 0.016, 0.06, IRON)
        f.box(-0.02, y - 0.02, 0.0, 0.02, y + 0.02, 1.5, IRON, skip="BT")
    m.cyl((0, -0.76, 1.48), (0, 0.76, 1.48), 0.013, CHROME, 7)
    for i in range(27):
        y = -0.69 + 0.053 * i
        hang(m, y, 1.42, tinted([1.0, 0.82, 0.92, 0.87][i % 4]), t=0.044, k=[1.0, 0.95, 1.03][i % 3])
        m.cyl((0, y, 1.41), (0, y, 1.49), 0.003, CHROME, 3)
    for i in range(9):
        hang(f, -0.64 + 0.16 * i, 1.42, tinted([1.0, 0.86][i % 2]), t=0.14)
    return dict(mesh={"": m, "_lod1": f}, size=[0.56, 1.56, 1.52], solid=[[-0.27, -0.78, 0.27, 0.78, 0, 1.5]], lod=13, tints=CLOTHS,
                spots=[dict(kind="stand", p=[0.65, 0], yawDeg=180), dict(kind="stand", p=[-0.65, 0], yawDeg=0)])


def rack_four():
    """Four arms at two heights, the front shirts turned to the viewer."""
    m, f = Mesh(), Mesh()
    m.cyl((0, 0, 0), (0, 0, 1.55), 0.022, IRON, 8, caps=True)
    m.bar((-0.45, 0, 0.03), (0.45, 0, 0.03), 0.05, 0.04, IRON)
    m.bar((0, -0.45, 0.03), (0, 0.45, 0.03), 0.05, 0.04, IRON)
    for q in range(4):
        z = 1.52 - 0.16 * (q % 2)
        part = Mesh()
        part.cyl((0, 0, z), (0.44, 0, z), 0.010, CHROME, 6, caps=True)
        for i in range(9):
            x = 0.10 + 0.041 * i
            front(part, x, 0, z - 0.05, tinted([1.0, 0.84, 0.93][i % 3]), [0.92, 0.97, 0.90][i % 3] if i < 8 else 0.94, ((0.09, 0.12, 0.06), "#e8e2d0") if i == 8 and q % 2 == 0 else None)
        m.stamp(part, yaw=90 * q)
    for q in range(4):
        part = Mesh()
        for x in (0.14, 0.24, 0.34, 0.43):
            front(part, x, 0, 1.47 - 0.16 * (q % 2), tinted(0.94), 0.92)
        f.stamp(part, yaw=90 * q)
    f.box(-0.03, -0.03, 0, 0.03, 0.03, 0.8, IRON, skip="BT")
    return dict(mesh={"": m, "_lod1": f}, size=[0.95, 0.95, 1.55], solid=[[-0.42, -0.42, 0.42, 0.42, 0, 1.5]], lod=13, tints=CLOTHS,
                spots=[dict(kind="stand", p=[0.85, 0], yawDeg=180), dict(kind="stand", p=[-0.85, 0], yawDeg=0)])


def rack_cap():
    """Dark grey gondola, 1.5 m wide, seen from both sides: a blue head board, a wooden shelf with boxes, shirts on a rail below."""
    m, f = Mesh(), Mesh()
    g, gl = ("powder", "#5b5853"), ("powder", "#6a6761")
    for y in (-0.80, 0.70):
        for mm in (m, f):
            mm.box(-0.34, y, 0, 0.34, y + 0.10, 1.62, g, skip="B")
    for mm in (m, f):
        mm.box(-0.03, -0.70, 0.12, 0.03, 0.70, 1.62, gl, skip="BSN")
        mm.box(-0.30, -0.70, 0.0, 0.30, 0.70, 0.12, g, skip="BSN")
        mm.box(-0.05, -0.70, 1.48, 0.05, 0.70, 1.61, ("satin", "#21356f"), skip="SN")
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.03, s * 0.28))
        m.box(x0, -0.66, 1.245, x1, 0.02, 1.265, ("oak", "#c98a5a"))
        for i in range(4):
            y = -0.58 + 0.15 * i
            m.box(*sorted((s * 0.08, s * 0.22))[:1], y - 0.055, 1.265, sorted((s * 0.08, s * 0.22))[1], y + 0.055, 1.265 + (0.18 if i < 3 else 0.12), tinted([1.0, 0.8, 0.9, 1.0][i]), skip="B")
        m.cyl((s * 0.20, -0.70, 1.16), (s * 0.20, 0.70, 1.16), 0.011, CHROME, 6)
        for i in range(17):
            y = -0.65 + 0.048 * i
            part = Mesh()
            hang(part, y, 1.11, tinted([0.9, 1.0, 0.8][i % 3]), k=0.98)
            m.stamp(part, at=(s * 0.20, 0, 0))
        part = Mesh()
        front(part, 0.31, 0.40 * s, 1.16, tinted(1.0), 0.98, ((0.12, 0.16, 0.10), "#e8e2d0"))
        m.stamp(part, yaw=0 if s > 0 else 180)
        part = Mesh()
        for i in range(5):
            hang(part, -0.60 + 0.15 * i, 1.11, tinted([0.86, 1.0][i % 2]), t=0.08)
        f.stamp(part, at=(s * 0.20, 0, 0))
        part = Mesh()
        front(part, 0.31, 0.40 * s, 1.16, tinted(1.0), 0.98)
        f.stamp(part, yaw=0 if s > 0 else 180)
        f.box(*sorted((s * 0.08, s * 0.22))[:1], -0.63, 1.265, sorted((s * 0.08, s * 0.22))[1], -0.08, 1.43, tinted(0.9), skip="B")
    return dict(mesh={"": m, "_lod1": f}, size=[0.68, 1.6, 1.62], solid=[[-0.34, -0.80, 0.34, 0.80, 0, 1.62]], lod=13, tints=CLOTHS,
                spots=[dict(kind="stand", p=[0.85, 0], yawDeg=180), dict(kind="stand", p=[-0.85, 0], yawDeg=0)])


def table_fold():
    """Pale wooden table with folded clothes and a lower one pushed under it."""
    m, f = Mesh(), Mesh()
    for (x0, y0, x1, y1, h) in ((-0.45, -0.80, 0.45, 0.80, 0.78), (0.10, -0.62, 0.78, 0.62, 0.46)):
        for mm in (m, f):
            mm.box(x0, y0, h - 0.05, x1, y1, h, WOOD, grain=(0, 1, 0))
        for x in (x0 + 0.05, x1 - 0.05):
            for y in (y0 + 0.05, y1 - 0.05):
                m.box(x - 0.03, y - 0.03, 0, x + 0.03, y + 0.03, h - 0.05, WOOD, skip="BT")
    for i in range(4):
        for j in range(2):
            pile(m, -0.22 + 0.42 * j, -0.58 + 0.385 * i, 0.78, 3 + (i * 3 + j) % 3, [tinted(1.0), tinted(0.86)])
    for i in range(3):
        pile(m, 0.60, -0.42 + 0.42 * i, 0.46, 3 + i % 2, [tinted(0.9), tinted(1.0)])
    f.box(-0.38, -0.74, 0.78, 0.38, 0.74, 0.94, tinted(0.94), skip="B")
    f.box(0.46, -0.6, 0.46, 0.74, 0.6, 0.60, tinted(0.94), skip="B")
    f.box(-0.40, -0.74, 0, 0.40, 0.74, 0.73, ("oak", "#6d5d42"), skip="BT")
    return dict(mesh={"": m, "_lod1": f}, size=[1.24, 1.6, 1.0], solid=[[-0.45, -0.80, 0.78, 0.80, 0, 0.95]], lod=10, tints=CLOTHS,
                spots=[dict(kind="stand", p=[1.1, 0], yawDeg=180), dict(kind="stand", p=[-0.8, 0], yawDeg=0)])


def table_dark():
    """The first thing behind the doors: dark steps with folded hoodies, a bust in a hoodie and cap, cups, folders and a red poster."""
    m, f = Mesh(), Mesh()
    blue, blue2, gold = ("fabric", "#24459c"), ("fabric", "#1d3a86"), "#e3a72c"
    for mm in (m, f):
        mm.box(-0.62, -0.95, 0.0, 0.80, 0.95, 0.42, DARKWOOD, skip="B")
        mm.box(-0.62, -0.95, 0.42, 0.28, 0.95, 0.86, DARKWOOD, skip="B")
        torso(mm, -0.20, -0.34, 0.90, blue, n=14 if mm is m else 7, arms=mm is m)
    m.box(-0.34, -0.50, 0.86, -0.06, -0.18, 0.90, BLACK, skip="B")
    word(m, (-0.062, -0.50), (-0.062, -0.18), 1.15, 0.10, "BOOK", ("satin", gold), "serif", off=0.0)
    cap(m, -0.20, -0.34, 1.52, ("fabric", "#1b2f6b"), 0.10, 10)
    for i in range(4):
        pile(m, 0.55, -0.68 + 0.45 * i, 0.42, 4 + i % 2, [blue, blue2], 0.34, 0.38, 0.05)
    f.box(0.38, -0.88, 0.42, 0.72, 0.88, 0.62, blue, skip="B")
    for i in range(6):
        cup(m, 0.14 - 0.12 * (i % 2), 0.04 + 0.115 * (i // 2), 0.86, 0.19 - 0.02 * (i % 2))
        cup(m, 0.14 - 0.12 * (i % 2), -0.86 + 0.115 * (i // 2), 0.86, 0.17 + 0.02 * (i % 2))
    for i in range(3):                                      # folders in a stand
        m.box(-0.30 + 0.05 * i, 0.50, 0.86, -0.28 + 0.05 * i, 0.72, 1.16, ("satin", ["#24459c", "#e3a72c", "#24459c"][i]), skip="B")
    m.box(-0.50, 0.12, 0.86, -0.47, 0.70, 1.50, BLACK, skip="B")
    m.upright((-0.468, 0.15), (-0.468, 0.67), 0.92, 1.47, ("satin", "#b3262e"))
    for i, t in enumerate(("ALL YOU NEED", "FOR FINALS", "EXCEPT SLEEP")):
        word(m, (-0.466, 0.19), (-0.466, 0.65), 1.33 - 0.12 * i, 0.042, t, ("satin", "#f6efe6"), "sans", align="l", off=0.0)
    return dict(mesh={"": m, "_lod1": f}, size=[1.42, 1.9, 1.65], solid=[[-0.62, -0.95, 0.80, 0.95, 0, 1.0]], lod=11,
                spots=[dict(kind="stand", p=[1.15, 0.4], yawDeg=180), dict(kind="stand", p=[-0.95, -0.3], yawDeg=0)])


def mannequin():
    """Faceless figure on a glass plate: white jacket, dark trousers, blue cap."""
    m, f = Mesh(), Mesh()
    skin, dark, white = ("satin", "#b9bcc0"), ("fabric", "#1e2024"), ("fabric", "#ece8df")
    m.cyl((0, 0, 0), (0, 0, 0.012), 0.22, ("solidstone", "#d7dcdd"), 16, caps=True)
    for s in (-1, 1):
        m.tube([(0.0, 0.085 * s, 0.93), (0.015, 0.10 * s, 0.50), (-0.02, 0.115 * s, 0.07)], 0.072, dark, 9)
        m.box(-0.06, 0.115 * s - 0.045, 0.012, 0.17, 0.115 * s + 0.045, 0.075, ("satin", "#e6e2d8"), skip="B")
        f.box(-0.07, 0.10 * s - 0.07, 0, 0.07, 0.10 * s + 0.07, 0.93, dark, skip="BT")
    m.lathe((0, 0, 0.86), [(0.15, 0), (0.155, 0.12), (0.12, 0.13)], dark, 12, stretch=(0.72, 1.05))
    for mm, n in ((m, 14), (f, 7)):
        mm.lathe((0, 0, 0.97), [(0.16, 0), (0.165, 0.08), (0.19, 0.34), (0.185, 0.44), (0.09, 0.515), (0.05, 0.53), (0.045, 0.60)], white, n, stretch=(0.64, 1.05))
        mm.lathe((0.01, 0, 1.56), [(0.0005, 0), (0.05, 0.015), (0.078, 0.09), (0.082, 0.15), (0.06, 0.22), (0.0005, 0.245)], skin, 10 if mm is m else 6, stretch=(1.1, 0.95))
    m.face([(0.121, -0.035, 1.02), (0.121, 0.035, 1.02), (0.112, 0.055, 1.40), (0.112, -0.055, 1.40)], ("fabric", "#24459c"))
    cap(m, 0.01, 0, 1.70, ("fabric", "#1b2f6b"), 0.095, 10)
    m.tube([(0, 0.185, 1.42), (-0.01, 0.25, 1.16), (0.08, 0.255, 0.93)], 0.048, white, 7)
    m.tube([(0, -0.185, 1.42), (-0.03, -0.26, 1.17), (0.03, -0.27, 0.94)], 0.048, white, 7)
    return dict(mesh={"": m, "_lod1": f}, size=[0.45, 0.6, 1.82], solid=[[-0.2, -0.25, 0.2, 0.25, 0, 1.8]], lod=11)


# ------------------------------------------------------------------------------------------------------ on the walls
def _bays(m, w, z0=0.0):
    for y in (-w / 2, w / 2 - 0.02):
        m.box(0, y, z0, 0.012, y + 0.02, 2.1, ("alu", "#c9c7c0"), skip="W")


def wall_caps():
    """Six rows of caps on the slats, 1.2 m wide."""
    m, f = Mesh(), Mesh()
    cols = ["#22335f", "#e9e6de", "#22252a", "#8d9196", "#d9a62e"]
    for r in range(6):
        z = 0.78 + 0.215 * r
        for i in range(6):
            c = cols[(i // 2 + r) % 5]
            m.lathe((0.03, -0.5 + 0.2 * i, z), [(0.082, 0), (0.078, 0.05), (0.045, 0.092), (0.0005, 0.10)], ("fabric", c), 7)
            m.face([(0.07, -0.565 + 0.2 * i, z + 0.004), (0.185, -0.54 + 0.2 * i, z - 0.02), (0.185, -0.46 + 0.2 * i, z - 0.02), (0.07, -0.435 + 0.2 * i, z + 0.004)], ("fabric", c))
        for i in range(6):
            c, y = cols[(i // 2 + r) % 5], -0.5 + 0.2 * i
            f.lathe((0.03, y, z), [(0.082, 0), (0.06, 0.08), (0.0005, 0.10)], ("fabric", c), 4)
            f.face([(0.07, y - 0.06, z + 0.004), (0.185, y - 0.04, z - 0.02), (0.185, y + 0.04, z - 0.02), (0.07, y + 0.06, z + 0.004)], ("fabric", c))
    m.box(0, -0.6, 0, 0.36, 0.6, 0.34, WOOD, skip="WB")
    f.box(0, -0.6, 0, 0.36, 0.6, 0.34, WOOD, skip="WB")
    for i in range(3):
        pile(m, 0.2, -0.4 + 0.4 * i, 0.34, 4, [("fabric", cols[i]), ("fabric", cols[i])])
    return dict(mesh={"": m, "_lod1": f}, size=[0.36, 1.2, 2.1], solid=[[0, -0.6, 0.36, 0.6, 0, 1.0]], lod=13, spots=[dict(kind="stand", p=[0.85, 0], yawDeg=180)])


def wall_shirts():
    """Shirts on the slats: three facing the room above, a full rail below."""
    m, f = Mesh(), Mesh()
    for i in range(3):
        front(m, 0.12, -0.39 + 0.39 * i, 2.06, tinted([1.0, 0.8, 1.0][i]), 0.72, ((0.10, 0.13, 0.09), ["#e8e2d0", "#d9a62e", "#e8e2d0"][i]))
        f.face([(0.12, -0.39 + 0.39 * i + a * 0.72, 2.06 + h * 0.72) for a, h in SHIRT], tinted([1.0, 0.8, 1.0][i]))
    for y in (-0.56, 0.56):
        m.cyl((0, y, 1.32), (0.27, y, 1.32), 0.010, CHROME, 5)
    m.cyl((0.27, -0.58, 1.32), (0.27, 0.58, 1.32), 0.012, CHROME, 6)
    part = Mesh()
    for i in range(15):
        hang(part, -0.53 + 0.0757 * i, 1.27, tinted([0.95, 0.82, 1.0][i % 3]))
    m.stamp(part, at=(0.28, 0, 0))
    part = Mesh()
    for i in range(7):
        hang(part, -0.5 + 0.165 * i, 1.27, tinted([0.95, 0.82][i % 2]), t=0.09)
    f.stamp(part, at=(0.28, 0, 0))
    return dict(mesh={"": m, "_lod1": f}, size=[0.54, 1.2, 2.1], solid=[[0, -0.6, 0.50, 0.6, 0, 1.3]], lod=13, tints=CLOTHS, spots=[dict(kind="stand", p=[0.95, 0], yawDeg=180)])


def wall_gifts():
    """Shelves with mugs, bottles, boxes and two pennants."""
    m, f = Mesh(), Mesh()
    cols = ["#24459c", "#eef0f0", "#22252a", "#7fb9ad", "#e3a72c", "#b9bcc0"]
    rng = np.random.default_rng(3)
    for k, z in enumerate((0.42, 0.80, 1.16, 1.50)):
        for mm in (m, f):
            mm.box(0, -0.6, z - 0.022, 0.34 - 0.03 * k, 0.6, z, WOOD, skip="W")
        x = 0.17
        for i in range(8):
            y = -0.52 + 0.148 * i
            c = cols[int(rng.integers(6))]
            if k == 3:
                m.cyl((x, y, z), (x, y, z + 0.10), 0.042, ("solidstone", c), 9, caps=True)
            elif k == 1:
                m.lathe((x, y, z), [(0.040, 0), (0.042, 0.19), (0.026, 0.225), (0.026, 0.26), (0.0005, 0.262)], ("satin", c), 9)
            else:
                m.box(x - 0.09, y - 0.062, z, x + 0.10, y + 0.062, z + float(rng.uniform(0.14, 0.26)), ("satin", c), skip="B")
        for i in range(4):
            f.box(0.10, -0.56 + 0.29 * i, z, 0.26, -0.36 + 0.29 * i, z + (0.10 if k == 3 else 0.2), ("satin", cols[(i * 2 + k) % 6]), skip="BW")
    for y, c in ((-0.36, "#24459c"), (0.30, "#e3a72c")):
        for mm in (m, f):
            mm.face([(0.012, y - 0.13, 2.08), (0.012, y, 1.70), (0.012, y + 0.13, 2.08)], ("fabric", c))
    for mm in (m, f):
        mm.box(0, -0.6, 0, 0.32, 0.6, 0.12, WOOD, skip="WB")
    return dict(mesh={"": m, "_lod1": f}, size=[0.36, 1.2, 2.1], solid=[[0, -0.6, 0.34, 0.6, 0, 1.5]], lod=13, spots=[dict(kind="stand", p=[0.85, 0], yawDeg=180)])


def case_books():
    """Tall dark bookcase, 1.0 m wide. The books are a picture on a set-back front."""
    m, f = Mesh(), Mesh()
    for mm in (m, f):
        mm.box(0, -0.50, 0, 0.32, -0.47, 2.1, DARKWOOD, skip="WB")
        mm.box(0, 0.47, 0, 0.32, 0.50, 2.1, DARKWOOD, skip="WB")
        mm.box(0, -0.47, 2.06, 0.32, 0.47, 2.1, DARKWOOD, skip="WSN")
        mm.box(0, -0.47, 0, 0.32, 0.47, 0.10, DARKWOOD, skip="WSNB")
        for lo, hi in ((0.10, 1.08), (1.08, 2.06)):
            mm.picture("books", (0.24, -0.47), (0.24, 0.47), lo, hi, fit=False)
    for k in range(1, 8):
        if k != 4:
            m.box(0.24, -0.47, 0.10 + 0.245 * k - 0.012, 0.315, 0.47, 0.10 + 0.245 * k + 0.012, DARKWOOD, skip="WSN")
    return dict(mesh={"": m, "_lod1": f}, size=[0.32, 1.0, 2.1], solid=[[0, -0.5, 0.32, 0.5, 0, 2.1]], lod=12, spots=[dict(kind="stand", p=[0.8, 0], yawDeg=180)])


# --------------------------------------------------------------------------------------------------- goods and tills
def gondola_wood():
    """Pale wooden shelf seen from both sides, 1.1 m wide: small boxes in rows."""
    m, f = Mesh(), Mesh()
    sets = [["#6f665c", "#8d8274"], ["#4f7fa8", "#7fa3c0"], ["#c9b27a", "#dccb9c"], ["#a9b98a", "#c4d0a8"], ["#d98a78", "#b9a4d0"]]
    for mm in (m, f):
        mm.box(-0.03, -0.55, 0.14, 0.03, 0.55, 1.42, WOOD, skip="B")
        mm.box(-0.32, -0.57, 0.0, 0.32, 0.57, 0.14, ("satin", "#2a2622"), skip="B")
    for s in (-1, 1):
        for k, z in enumerate((0.15, 0.50, 0.82, 1.12)):
            x0, x1 = sorted((s * 0.03, s * (0.31 - 0.03 * k)))
            m.box(x0, -0.55, z - 0.018, x1, 0.55, z, WOOD, skip="W" if s > 0 else "E")
            a, b = sorted((s * 0.10, s * (0.27 - 0.03 * k)))
            for i in range(8):
                y = -0.50 + 0.133 * i
                h = [0.20, 0.16, 0.13, 0.17][(k + i // 3) % 4]
                m.box(a, y, z, b, y + 0.10, z + h, ("satin", sets[(k + (i // 4) + (s > 0)) % 5][i % 2]), skip="B")
            f.box(a, -0.52, z, b, 0.52, z + 0.17, ("satin", sets[(k + (s > 0)) % 5][0]), skip="B")
    return dict(mesh={"": m, "_lod1": f}, size=[0.64, 1.14, 1.42], solid=[[-0.32, -0.57, 0.32, 0.57, 0, 1.42]], lod=13,
                spots=[dict(kind="stand", p=[0.75, 0], yawDeg=180), dict(kind="stand", p=[-0.75, 0], yawDeg=0)])


def till_dark():
    """1.5 m of black counter: three shelves of sweets towards the queue, a till on top."""
    m, f = Mesh(), Mesh()
    b = ("satin", "#1d1e20")
    cols = ["#c8452a", "#e08a2a", "#d9b43a", "#7a3f8f", "#c93a5a", "#8a5a2c"]
    for mm in (m, f):
        mm.box(-0.40, -0.75, 0, 0.12, 0.75, 0.98, b, skip="B")
        mm.box(-0.42, -0.75, 0.98, 0.18, 0.75, 1.02, ("solidstone", "#26282a"))
        mm.box(0.12, -0.75, 0, 0.42, 0.75, 0.10, b, skip="BW")
    for k, (z, d) in enumerate(((0.22, 0.42), (0.48, 0.36), (0.72, 0.30))):
        m.box(0.12, -0.75, z - 0.02, d, 0.75, z, b, skip="W")
        for i in range(10):
            y = -0.71 + 0.143 * i
            c = cols[(i // 2 + 2 * k) % 6]
            m.face([(d - 0.03, y, z + 0.005), (d - 0.03, y + 0.12, z + 0.005), (0.15, y + 0.12, z + 0.13), (0.15, y, z + 0.13)], ("satin", c))
            m.face([(d - 0.012, y, z - 0.002), (d - 0.012, y + 0.12, z - 0.002), (d - 0.03, y + 0.12, z + 0.035), (d - 0.03, y, z + 0.035)], ("satin", c))
        f.box(0.12, -0.75, z - 0.02, d - 0.05, 0.75, z + 0.07, ("satin", cols[2 * k]), skip="WB")
    for mm in (m, f):
        mm.box(-0.16, -0.16, 1.02, 0.06, 0.16, 1.07, b, skip="B")
        mm.bar((-0.05, 0, 1.07), (-0.02, 0, 1.22), 0.06, 0.05, b)
        mm.bar((-0.10, 0, 1.17), (0.02, 0, 1.47), 0.38, 0.05, b, up=(1, 0, 0))
    m.box(0.03, 0.06, 1.27, 0.036, 0.14, 1.34, ("satin", "#e6cf3a"))
    m.box(0.02, -0.50, 1.02, 0.12, -0.40, 1.14, b, skip="B")
    return dict(mesh={"": m, "_lod1": f}, size=[0.84, 1.5, 1.48], solid=[[-0.42, -0.75, 0.42, 0.75, 0, 1.2]], lod=10,
                spots=[dict(kind="order", p=[0.85, 0], yawDeg=180), dict(kind="serve", p=[-0.8, 0], yawDeg=0)])


def table_tech():
    """Pale top on grey steel legs, with white boxes, a laptop and a charger in its box; a lower one beside it."""
    m, f = Mesh(), Mesh()
    steel = ("powder", "#8f9496")
    for (x0, y0, x1, y1, h) in ((-0.42, -0.95, 0.42, 0.95, 0.80), (0.05, -0.70, 0.80, 0.70, 0.46)):
        for mm in (m, f):
            mm.box(x0, y0, h - 0.045, x1, y1, h, WOOD, grain=(0, 1, 0))
        for x in (x0 + 0.03, x1 - 0.03):
            for y in (y0 + 0.03, y1 - 0.03):
                for mm in (m, f):
                    mm.box(x - 0.025, y - 0.025, 0, x + 0.025, y + 0.025, h - 0.045, steel, skip="BT")
    white, ink = ("solidstone", "#f1f1ee"), ("satin", "#24282c")
    for i, (y, w, h, d) in enumerate(((-0.72, 0.13, 0.30, 0.09), (-0.48, 0.13, 0.30, 0.09), (0.66, 0.20, 0.13, 0.20), (0.36, 0.10, 0.17, 0.07))):
        m.box(0.0, y - w, 0.80, d, y + w, 0.80 + h, white, skip="B")
        m.box(d, y - w * 0.4, 0.80 + h * 0.2, d + 0.002, y + w * 0.4, 0.80 + h * 0.55, ink, skip="W")
        f.box(0.0, y - w, 0.80, d, y + w, 0.80 + h, white, skip="B")
    m.box(-0.12, -0.17, 0.80, 0.12, 0.17, 0.815, ("alu", "#c6c9cb"), skip="B")
    m.bar((-0.12, 0, 0.815), (-0.20, 0, 1.03), 0.34, 0.012, ("alu", "#c6c9cb"), up=(1, 0, 0))
    m.face([(-0.108, -0.155, 0.83), (-0.108, 0.155, 0.83), (-0.180, 0.155, 1.02), (-0.180, -0.155, 1.02)], ("lamp_soft", "#5a7f9c"))
    return dict(mesh={"": m, "_lod1": f}, size=[1.22, 1.9, 1.1], solid=[[-0.42, -0.95, 0.80, 0.95, 0, 0.95]], lod=11,
                spots=[dict(kind="stand", p=[1.15, 0], yawDeg=180), dict(kind="stand", p=[-0.8, 0], yawDeg=0)])


def gate_shop():
    """Anti-theft gate, 0.6 m deep along x."""
    m, f = Mesh(), Mesh()
    w = ("satin", "#d5d2c8")
    for x in (-0.27, 0.27):
        m.cyl((x, 0, 0), (x, 0, 1.40), 0.035, w, 8)
    m.tube([(-0.27, 0, 1.38), (-0.22, 0, 1.52), (0.22, 0, 1.52), (0.27, 0, 1.38)], 0.040, w, 8)
    for z in (0.35, 0.85):
        m.cyl((-0.27, 0, z), (0.27, 0, z), 0.03, w, 8)
    m.box(-0.33, -0.09, 0, 0.33, 0.09, 0.03, w, skip="B")
    for x in (-0.27, 0.27):
        f.box(x - 0.035, -0.035, 0, x + 0.035, 0.035, 1.5, w, skip="B")
    f.box(-0.23, -0.03, 1.46, 0.23, 0.03, 1.54, w)
    return dict(mesh={"": m, "_lod1": f}, size=[0.66, 0.18, 1.56], solid=[[-0.31, -0.06, 0.31, 0.06, 0, 1.55]], lod=12)


def list_stand():
    """Black floor stand with a rounded head: what is on this level."""
    m = Mesh()
    w = 0.33
    head = [(w * math.cos(math.pi * i / 10), 1.62 + 0.14 * math.sin(math.pi * i / 10)) for i in range(11)]
    prof = [(-w, 0.10), (w, 0.10)] + head
    m.face([(0.03, y, z) for y, z in prof], BLACK)
    m.face([(-0.03, y, z) for y, z in prof][::-1], BLACK)
    for a, b in zip(prof, prof[1:] + prof[:1]):
        m.face([(-0.03, *a), (-0.03, *b), (0.03, *b), (0.03, *a)], BLACK)
    m.box(-0.22, -0.30, 0, 0.22, 0.30, 0.03, BLACK, skip="B")
    m.box(-0.03, -0.25, 0.03, 0.03, 0.25, 0.10, BLACK, skip="TB")
    for s in (1, -1):
        part = Mesh()
        part.upright((0.031, -0.29), (0.031, 0.29), 0.20, 1.58, ("satin", "#1f3f94"))
        for i, t in enumerate(("MAIN", "LEVEL")):
            word(part, (0.0315, -0.25), (0.0315, 0.25), 1.38 - 0.15 * i, 0.10, t, ("satin", "#f4f3ec"), "serif", align="l")
        for i, t in enumerate(("GIFTS AND GEAR", "SNACKS", "TECH", "READING", "HELP DESK", "TEXTBOOKS:", "ONE LEVEL DOWN")):
            word(part, (0.0315, -0.25), (0.0315, 0.25), 1.05 - 0.115 * i, 0.040, t, ("satin", "#e3a72c" if i > 4 else "#f4f3ec"), "sans", align="l")
            if i < 5:
                part.upright((0.032, -0.25), (0.032, 0.25), 1.015 - 0.115 * i, 1.018 - 0.115 * i, ("satin", "#9fb2d8"))
        m.stamp(part, yaw=0 if s > 0 else 180)
    return dict(mesh={"": m}, size=[0.44, 0.66, 1.76], solid=[[-0.1, -0.33, 0.1, 0.33, 0, 1.7]], spots=[dict(kind="stand", p=[1.0, 0], yawDeg=180)])


def ring_lamp():
    """White drum lamp, 1.1 m across, on three wires. The origin is on the ceiling."""
    m, f = Mesh(), Mesh()
    for mm, n in ((m, 28), (f, 12)):
        mm.cyl((0, 0, -0.52), (0, 0, -0.34), 0.55, ("satin", "#ece9e2"), n)
        mm.cyl((0, 0, -0.515), (0, 0, -0.34), 0.545, ("satin", "#ece9e2"), n, caps=True)
        mm.cyl((0, 0, -0.518), (0, 0, -0.517), 0.525, "lamp_soft", n, caps=True)
    m.cyl((0, 0, -0.34), (0, 0, 0), 0.006, BLACK, 5)
    m.cyl((0, 0, -0.03), (0, 0, 0), 0.07, BLACK, 10, caps=True)
    return dict(mesh={"": m, "_lod1": f}, size=[1.1, 1.1, 0.52], lights=[dict(kind="globe", p=[0, 0, -0.62], lm=3000, k=3700)], lod=12)


ITEMS = {f.__name__: f for f in (rack_bar, rack_four, rack_cap, table_fold, table_dark, mannequin, wall_caps, wall_shirts, wall_gifts, case_books, gondola_wood, till_dark,
                                 table_tech, gate_shop, list_stand, ring_lamp)}
