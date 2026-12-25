"""Furniture only the Student Union has: bowling and billiards. Same rules as the shared kit (kit/furniture.py)."""
import math

import numpy as np

from ..kit.furniture import ALU, BLACK, CHROME, DARK, cushion, ring, rounded
from ..kit.mesh import Mesh, rect

BALLS = ["#7d1f2a", "#1f3f7a", "#1c1d1f", "#2f6b45", "#b5532a", "#5a2f6b", "#c9a227", "#27606b"]
PIN = [(0.026, 0.0), (0.036, 0.02), (0.0605, 0.115), (0.050, 0.19), (0.0235, 0.255), (0.0325, 0.335), (0.022, 0.372), (0.0005, 0.381)]


def ball(m, x, y, z, r, c, n=12):
    k = max(4, n // 2)
    m.lathe((x, y, z), [(max(0.0005, math.sin(math.pi * i / k) * r), -math.cos(math.pi * i / k) * r) for i in range(k + 1)], ("backglass", c), n)


def pin_set():
    """Ten pins. x points at the bowler, the origin is under the head pin."""
    m, f = Mesh(), Mesh()
    for row in range(4):
        for i in range(row + 1):
            x, y = -0.264 * row, 0.3048 * (i - row / 2)
            m.lathe((x, y, 0), PIN, ("solidstone", "#f4f2ea"), 9)
            for z in (0.262, 0.285):
                m.cyl((x, y, z), (x, y, z + 0.010), 0.0262, ("satin", "#b3262a"), 9)
            f.lathe((x, y, 0), [PIN[0], PIN[2], PIN[4], PIN[5], PIN[7]], ("solidstone", "#f0ede4"), 5)
    return dict(mesh={"": m, "_lod1": f}, size=[0.92, 1.05, 0.38], lod=9)


def ball_return():
    """The hood where the balls come up, with its rack. Stands on the approach between two lanes; x points away from the pins."""
    m, f = Mesh(), Mesh()
    c, top = ("satin", "#23303a"), ("satin", "#c9ccd0")
    side = [(-0.70, 0.0), (-0.70, 0.40), (-0.55, 0.62), (-0.30, 0.68), (-0.12, 0.60), (-0.05, 0.42), (0.75, 0.42), (0.80, 0.36), (0.80, 0.0)]
    for y, sg in ((-0.24, 1), (0.24, -1)):
        q = [(x, y, z) for x, z in side]
        for mm in (m, f):
            mm.face(q[::-1] if sg > 0 else q, c)
    for (x0, z0), (x1, z1) in zip(side, side[1:]):
        for mm in (m, f):
            mm.face([(x0, 0.24, z0), (x1, 0.24, z1), (x1, -0.24, z1), (x0, -0.24, z0)][::-1], top if z0 > 0.5 or z1 > 0.5 else c)
    m.box(-0.60, -0.245, 0.10, -0.15, 0.245, 0.14, ("satin", "#c9a227"), skip="TBEW")
    for y in (-0.21, 0.21):
        m.tube([(-0.05, y, 0.46), (-0.02, y, 0.56), (0.76, y, 0.56), (0.80, y, 0.46)], 0.012, CHROME, 6)
    for i in range(6):
        ball(m, 0.09 + 0.225 * (i // 2), -0.095 + 0.19 * (i % 2), 0.535, 0.108, BALLS[(i * 3 + 1) % 8])
        f.box(0.0 + 0.225 * (i // 2), -0.18 + 0.19 * (i % 2), 0.43, 0.18 + 0.225 * (i // 2), -0.01 + 0.19 * (i % 2), 0.63, ("backglass", BALLS[(i * 3 + 1) % 8]), skip="B")
    return dict(mesh={"": m, "_lod1": f}, size=[1.5, 0.48, 0.68], solid=[[-0.70, -0.24, 0.80, 0.24, 0, 0.65]], lod=10,
                spots=[dict(kind="stand", p=[0.35, 0.65], yawDeg=-90), dict(kind="stand", p=[0.35, -0.65], yawDeg=90)])


def ball_rack():
    """House balls on three slanted shelves, 2.2 m wide along y; the wall is behind it."""
    m, f = Mesh(), Mesh()
    s = ("powder", "#2b3238")
    for y in (-1.1, 1.06):
        for mm in (m, f):
            mm.box(-0.20, y, 0, 0.20, y + 0.04, 1.02, s, skip="B")
    rng = np.random.default_rng(3)
    for k, z in enumerate((0.20, 0.55, 0.90)):
        for mm in (m, f):
            mm.box(-0.17, -1.06, z - 0.03, 0.17, 1.06, z, s)
            mm.box(0.15, -1.06, z, 0.17, 1.06, z + 0.05, s, skip="B")
        for i in range(9):
            if rng.random() < 0.13:
                continue
            col = BALLS[int(rng.integers(8))]
            y = -0.93 + 0.232 * i
            ball(m, 0.02, y, z + 0.108, 0.108, col, 10)
            f.box(-0.06, y - 0.09, z, 0.10, y + 0.09, z + 0.2, ("backglass", col), skip="BW")
    return dict(mesh={"": m, "_lod1": f}, size=[0.4, 2.2, 1.12], solid=[[-0.2, -1.1, 0.2, 1.1, 0, 1.1]], lod=9, spots=[dict(kind="stand", p=[0.75, 0], yawDeg=180)])


def pool_table():
    """Nine-foot table, long side along x."""
    m, f = Mesh(), Mesh()
    L, W, h, rail = 2.54 / 2, 1.27 / 2, 0.79, 0.15
    wood, cloth = ("mahogany", "#d8b9a8"), ("fabric", "#2c6f86")
    m.flat(rect(-L, -W, L, W), h - 0.04, cloth)
    f.flat(rect(-L, -W, L, W), h - 0.04, cloth)
    X, Y = L + rail, W + rail
    m.slab(rounded(2 * X, 2 * Y, 0.10, 4), h - 0.10, h, wood, holes=[rect(-L - 0.02, -W - 0.02, L + 0.02, W + 0.02)])
    f.box(-X, -Y, h - 0.10, X, Y, h - 0.002, wood, skip="T")
    for a, b in (((-X, -Y), (X, -W)), ((-X, W), (X, Y)), ((-X, -W), (-L, W)), ((L, -W), (X, W))):
        f.flat(rect(*a, *b), h, wood)
    c = 0.10                                                # cushions between the six pockets, their noses over the cloth
    for sg in (-1, 1):
        for x0, x1 in ((-L + c, -0.075), (0.075, L - c)):
            y0, y1 = sg * (W + 0.02), sg * (W - 0.035)
            q = [(x0, y0, h - 0.002), (x1, y0, h - 0.002), (x1 - 0.03, y1, h - 0.008), (x0 + 0.03, y1, h - 0.008)]
            m.face(q if sg < 0 else q[::-1], cloth)
            w = [(x0 + 0.03, y1, h - 0.04), (x1 - 0.03, y1, h - 0.04), (x1 - 0.03, y1, h - 0.008), (x0 + 0.03, y1, h - 0.008)]
            m.face(w[::-1] if sg < 0 else w, cloth)
        x0, x1 = sg * (L + 0.02), sg * (L - 0.035)
        q = [(x0, -W + c, h - 0.002), (x0, W - c, h - 0.002), (x1, W - c - 0.03, h - 0.008), (x1, -W + c + 0.03, h - 0.008)]
        m.face(q if sg > 0 else q[::-1], cloth)
        w = [(x1, -W + c + 0.03, h - 0.04), (x1, W - c - 0.03, h - 0.04), (x1, W - c - 0.03, h - 0.008), (x1, -W + c + 0.03, h - 0.008)]
        m.face(w[::-1] if sg > 0 else w, cloth)
    for x in (-L, 0.0, L):
        for sg in (-1, 1):
            m.cyl((x, sg * W * (1.0 if x else 1.045), h - 0.09), (x, sg * W * (1.0 if x else 1.045), h + 0.0015), 0.062, ("rubber", "#0d0d0e"), 12, caps=True)
    for i in range(1, 8):                                   # sights along the rails
        if i != 4:
            for sg in (-1, 1):
                m.cyl((-L + 2 * L * i / 8, sg * (W + 0.09), h), (-L + 2 * L * i / 8, sg * (W + 0.09), h + 0.001), 0.007, ("solidstone", "#f2efe6"), 6, caps=True)
    for mm in (m, f):
        mm.box(-X + 0.12, -Y + 0.12, h - 0.34, X - 0.12, Y - 0.12, h - 0.10, wood, skip="T")
        for sx in (-1, 1):
            for sy in (-1, 1):
                a, b = sx * (X - 0.42), sy * (Y - 0.32)
                mm.box(a - 0.09, b - 0.09, 0.0, a + 0.09, b + 0.09, h - 0.34, wood, skip="TB")
    kinds = ["#c9a227", "#1f3f7a", "#b3262a", "#5a2f6b", "#c8642a", "#2f6b45", "#6b1f2a", "#141516", "#e0c04a", "#2f5fa0", "#cf4a3a", "#7a4f8f", "#e08a4a", "#4a8a60", "#8a3f48"]
    r = 0.0286
    n = 0
    for row in range(5):                                    # racked for the next game
        for i in range(row + 1):
            m.lathe((0.62 + row * 0.0497, (i - row / 2) * 0.0574, h - 0.04 + r), [(max(0.0005, math.sin(math.pi * k / 5) * r), -math.cos(math.pi * k / 5) * r) for k in range(6)], ("backglass", kinds[n]), 8)
            n += 1
    m.lathe((-0.64, 0.08, h - 0.04 + r), [(max(0.0005, math.sin(math.pi * k / 5) * r), -math.cos(math.pi * k / 5) * r) for k in range(6)], ("backglass", "#f6f3ea"), 8)
    m.cyl((-1.30, -0.62, h + 0.013), (0.12, -0.80 + 0.12, h + 0.013), 0.013, ("oak", "#ffe6c0"), 7, r2=0.006, caps=True)
    return dict(mesh={"": m, "_lod1": f}, size=[2.84, 1.57, 0.8], solid=[[-X, -Y, X, Y, 0, h]], lod=11,
                spots=[dict(kind="stand", p=[-1.9, 0], yawDeg=0), dict(kind="stand", p=[0.5, -1.25], yawDeg=90), dict(kind="stand", p=[-0.5, 1.25], yawDeg=-90)])


def pool_lamp():
    """Three shades on a bar over a pool table, along x. The origin is on the ceiling."""
    m = Mesh()
    z = -2.25
    m.cyl((-0.85, 0, z + 0.30), (0.85, 0, z + 0.30), 0.014, ("steel", "#c9a24a"), 8, caps=True)
    for x in (-0.6, 0.6):
        m.cyl((x, 0, z + 0.30), (x, 0, 0), 0.008, ("steel", "#c9a24a"), 6)
    for x in (-0.75, 0.0, 0.75):
        m.lathe((x, 0, 0), [(0.20, z), (0.17, z + 0.10), (0.06, z + 0.20), (0.03, z + 0.30)], ("satin", "#1f4a3c"), 16)
        m.lathe((x, 0, 0), [(0.03, z + 0.18), (0.16, z + 0.09), (0.19, z)], ("satin", "#f2efe4"), 16)
        m.cyl((x, 0, z + 0.03), (x, 0, z + 0.10), 0.05, "lamp", 8, caps=True)
    return dict(mesh={"": m}, size=[1.9, 0.4, 2.3], lights=[dict(kind="down", p=[x, 0, z - 0.03], lm=1500, k=3000) for x in (-0.75, 0.0, 0.75)])


def cue_rack():
    """Eight cues on the wall behind it, 0.9 m wide along y."""
    m = Mesh()
    w = ("mahogany", "#ffffff")
    m.box(0.0, -0.45, 0.42, 0.03, 0.45, 1.86, ("satin", "#23303a"), skip="W")
    m.box(0.03, -0.45, 0.42, 0.13, 0.45, 0.47, w, skip="W")
    m.box(0.03, -0.45, 1.46, 0.09, 0.45, 1.50, w, skip="W")
    for i in range(8):
        if i in (3, 6):
            continue
        y = -0.385 + 0.11 * i
        m.cyl((0.08, y, 0.47), (0.062, y, 1.90), 0.0145, ("oak", "#e8b880"), 6, r2=0.0065)
        m.cyl((0.08, y, 0.47), (0.075, y, 0.88), 0.0155, (("satin", ["#1c1d1f", "#5a1f24", "#1f3a5a"][i % 3])), 6)
    return dict(mesh={"": m}, size=[0.14, 0.9, 1.5], solid=[[0, -0.45, 0.14, 0.45, 0.4, 1.9]], spots=[dict(kind="stand", p=[0.8, 0], yawDeg=180)])


def lane_bench():
    """Padded bench with a back, 1.7 m along y: where bowlers wait."""
    m, f = Mesh(), Mesh()
    c = ("leather", "#ffffff", True)
    cushion(m, -0.26, -0.85, 0.28, 0.85, 0.28, 0.45, c)
    cushion(m, -0.36, -0.85, -0.22, 0.85, 0.40, 0.86, c)
    m.box(-0.30, -0.78, 0.0, 0.18, 0.78, 0.28, ("laminate", "#2b2e31"), skip="TB")
    m.box(-0.38, -0.85, 0.28, -0.355, 0.85, 0.84, ("laminate", "#2b2e31"))
    f.box(-0.38, -0.85, 0.28, 0.28, 0.85, 0.45, c)
    f.box(-0.38, -0.85, 0.45, -0.22, 0.85, 0.86, c, skip="B")
    f.box(-0.30, -0.78, 0.0, 0.18, 0.78, 0.28, ("laminate", "#2b2e31"), skip="TB")
    return dict(mesh={"": m, "_lod1": f}, size=[0.66, 1.7, 0.86], solid=[[-0.38, -0.85, 0.28, 0.85, 0, 0.8]], lod=12, tints=["#274b6b", "#c9a227", "#2f6b60"],
                spots=[dict(kind="seat", p=[0.6, y], yawDeg=0, seat=0.45) for y in (-0.55, 0.0, 0.55)])


ITEMS = dict(pin_set=pin_set, ball_return=ball_return, ball_rack=ball_rack, pool_table=pool_table, pool_lamp=pool_lamp, cue_rack=cue_rack, lane_bench=lane_bench)
