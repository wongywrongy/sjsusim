"""Furniture only the Student Union has: bowling and billiards. Same rules as the shared kit (kit/furniture.py)."""
import math

import numpy as np

from ..kit.furniture import BLACK, CHROME, _pedestal, _round_table, ring, rounded, shell
from ..kit.mesh import Mesh, rect

BALLS = ["#8a4a66", "#d4552a", "#4a3a62", "#2f8a52", "#7d3a52", "#b0667a", "#5a4a80", "#c8452a"]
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
    c, top = ("satin", "#1b1d20"), ("satin", "#a9acae")
    side = [(-0.70, 0.0), (-0.70, 0.46), (-0.58, 0.64), (-0.30, 0.70), (-0.10, 0.62), (-0.04, 0.42), (0.80, 0.40), (0.88, 0.34), (0.88, 0.0)]
    for y, sg in ((-0.24, 1), (0.24, -1)):
        q = [(x, y, z) for x, z in side]
        for mm in (m, f):
            mm.face(q[::-1] if sg > 0 else q, c)
    for (x0, z0), (x1, z1) in zip(side, side[1:]):
        for mm in (m, f):
            mm.face([(x0, 0.24, z0), (x1, 0.24, z1), (x1, -0.24, z1), (x0, -0.24, z0)][::-1], top if z0 > 0.6 or z1 > 0.6 else c)
    for sg in (-1, 1):                                      # pale cheeks of the hood
        q = [(-0.62, sg * 0.243, 0.30), (-0.16, sg * 0.243, 0.30), (-0.16, sg * 0.243, 0.60), (-0.30, sg * 0.243, 0.66), (-0.55, sg * 0.243, 0.60)]
        m.face(q if sg < 0 else q[::-1], top)
    m.box(-0.045, -0.15, 0.43, -0.035, 0.15, 0.60, ("satin", "#08090a"), skip="WTB")
    for y in (-0.22, 0.22):
        m.tube([(-0.05, y, 0.44), (-0.02, y, 0.53), (0.84, y, 0.53), (0.88, y, 0.44)], 0.016, ("satin", "#55595c"), 6)
    for i in range(7):
        x, y = 0.09 + 0.218 * (i // 2), -0.10 + 0.20 * (i % 2)
        ball(m, x, y, 0.535, 0.108, BALLS[(i * 3 + 1) % 8])
        f.box(x - 0.09, y - 0.085, 0.43, x + 0.09, y + 0.085, 0.63, ("backglass", BALLS[(i * 3 + 1) % 8]), skip="B")
    return dict(mesh={"": m, "_lod1": f}, size=[1.6, 0.48, 0.70], solid=[[-0.70, -0.24, 0.88, 0.24, 0, 0.65]], lod=10,
                spots=[dict(kind="stand", p=[0.35, 0.65], yawDeg=-90), dict(kind="stand", p=[0.35, -0.65], yawDeg=90)])


def ball_rack():
    """House balls at the end of a counter: three shelves of five, 1.3 m wide along y."""
    m, f = Mesh(), Mesh()
    s = ("powder", "#c9cbcb")
    for y in (-0.66, 0.62):
        for mm in (m, f):
            mm.box(-0.20, y, 0, 0.18, y + 0.04, 1.08, s, skip="B")
    for z in (0.16, 0.48, 0.80):
        for mm in (m, f):
            mm.box(-0.18, -0.62, z - 0.025, 0.16, 0.62, z, s)
        m.cyl((0.17, -0.63, z + 0.07), (0.17, 0.63, z + 0.07), 0.012, CHROME, 6)
        for i in range(5):
            y = -0.47 + 0.235 * i
            c = ["#8f3f58", "#7d3a52", "#9a4a62"][(i + int(z * 10)) % 3]
            ball(m, 0.03, y, z + 0.108, 0.108, c, 10)
            f.box(-0.06, y - 0.09, z, 0.12, y + 0.09, z + 0.2, ("backglass", c), skip="BW")
    return dict(mesh={"": m, "_lod1": f}, size=[0.4, 1.32, 1.08], solid=[[-0.2, -0.66, 0.2, 0.66, 0, 1.08]], lod=9, spots=[dict(kind="stand", p=[0.75, 0], yawDeg=180)])


def pool_table():
    """Nine-foot table, long side along x: green cloth, dark wood, steel corners, the slot for the balls at both ends, pale feet."""
    m, f = Mesh(), Mesh()
    L, W, h, rail = 2.54 / 2, 1.27 / 2, 0.79, 0.15
    wood, cloth, steel, foot = ("mahogany", "#8a5648"), ("fabric", "#12a468"), ("alu", "#c6c8c8"), ("satin", "#d9dad6")
    m.flat(rect(-L, -W, L, W), h - 0.04, cloth)
    f.flat(rect(-L, -W, L, W), h - 0.04, cloth)
    X, Y = L + rail, W + rail
    m.slab(rounded(2 * X, 2 * Y, 0.10, 4), h - 0.045, h, wood, holes=[rect(-L - 0.02, -W - 0.02, L + 0.02, W + 0.02)])
    f.box(-X, -Y, h - 0.10, X, Y, h - 0.002, wood, skip="T")
    for a, b in (((-X, -Y), (X, -W)), ((-X, W), (X, Y)), ((-X, -W), (-L, W)), ((L, -W), (X, W))):
        f.flat(rect(*a, *b), h, wood)
    for sx in (-1, 1):                                      # steel corners, a finger over the wood
        for sy in (-1, 1):
            for mm in (m, f):
                a, b = (X - 0.27, Y - 0.145), (X + 0.004, Y + 0.004)
                x0, x1, y0, y1 = sorted((sx * a[0], sx * b[0])) + sorted((sy * a[1], sy * b[1]))
                mm.box(x0, y0, h - 0.075, x1, y1, h + 0.0012, steel, skip="B")
                x0, x1, y0, y1 = sorted((sx * (X - 0.145), sx * b[0])) + sorted((sy * (Y - 0.27), sy * b[1]))
                mm.box(x0, y0, h - 0.074, x1, y1, h + 0.0010, steel, skip="B")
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
            y = sg * W * (1.0 if x else 1.045)
            for mm in (m, f):
                mm.cyl((x, y, h - 0.09), (x, y, h + 0.0022), 0.062, ("rubber", "#0d0d0e"), 12 if mm is m else 6, caps=True)
    for i in range(1, 8):                                   # sights along the rails
        if i != 4:
            for sg in (-1, 1):
                m.cyl((-L + 2 * L * i / 8, sg * (W + 0.09), h), (-L + 2 * L * i / 8, sg * (W + 0.09), h + 0.001), 0.007, ("solidstone", "#f2efe6"), 6, caps=True)
    for mm in (m, f):
        t, b = (X - 0.01, Y - 0.01, h - 0.045), (X - 0.13, Y - 0.10, h - 0.30)      # the apron leans inwards
        P = lambda q, sx, sy: (sx * q[0], sy * q[1], q[2])
        for (ax, ay), (bx, by) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            mm.face([P(b, ax, ay), P(b, bx, by), P(t, bx, by), P(t, ax, ay)], wood, grain=(bx - ax, by - ay, 0))
        mm.face([P(b, -1, 1), P(b, 1, 1), P(b, 1, -1), P(b, -1, -1)], ("satin", "#141516"))
        for sx in (-1, 1):                                  # ball slot
            at = lambda y, k: (sx * (b[0] + (t[0] - b[0]) * k + 0.006), y, b[2] + (t[2] - b[2]) * k)
            for y, k0, k1, s, o in ((0.40, 0.24, 0.76, steel, 0.0), (0.355, 0.34, 0.66, ("satin", "#0c0d0e"), 0.003)):
                q = [at(-y, k0), at(y, k0), at(y, k1), at(-y, k1)]
                q = [(p[0] + sx * o, p[1], p[2]) for p in q]
                mm.face(q if sx > 0 else q[::-1], s)
            x0, x1 = sorted((sx * 0.62, sx * 0.92))         # a pale foot, wider below
            zt = h - 0.30
            r0, r1 = [(x0, -0.34), (x1, -0.34), (x1, 0.34), (x0, 0.34)], [(x0, -0.42), (x1, -0.42), (x1, 0.42), (x0, 0.42)]
            for i in range(4):
                j = (i + 1) % 4
                mm.face([(*r1[i], 0.03), (*r1[j], 0.03), (*r0[j], zt), (*r0[i], zt)], foot)
            if mm is m:
                for y in (-0.36, 0.36):
                    m.cyl((sx * 0.77, y, 0), (sx * 0.77, y, 0.04), 0.045, CHROME, 8)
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
    """A long flat white lamp on two wires over a pool table, along x. The origin is on the ceiling."""
    m = Mesh()
    z = -1.72
    w = ("satin", "#eeeeea")
    m.box(-1.1, -0.13, z, 1.1, 0.13, z + 0.05, w, skip="TB")
    m.face([(-1.1, -0.13, z + 0.05), (1.1, -0.13, z + 0.05), (1.1, 0.13, z + 0.05), (-1.1, 0.13, z + 0.05)], w)
    m.face([(-1.1, 0.13, z), (1.1, 0.13, z), (1.1, -0.13, z), (-1.1, -0.13, z)], "lamp_soft")
    for x in (-0.8, 0.8):
        m.cyl((x, 0, z + 0.05), (x, 0, 0), 0.005, ("satin", "#d9d9d6"), 5)
    return dict(mesh={"": m}, size=[2.2, 0.26, 1.72], lights=[dict(kind="strip", p=[-1.0, 0, z - 0.04], q=[1.0, 0, z - 0.04], lm=3000, k=4000)])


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


def bar_stool():
    """High stool with a red back and a white seat on thin chrome legs."""
    m, f = Mesh(), Mesh()
    red, white = ("satin", "#c01f24"), ("satin", "#eceae6")
    line = [(0.215, 0.725), (0.20, 0.755), (0.10, 0.762), (-0.02, 0.752), (-0.12, 0.755), (-0.17, 0.79), (-0.20, 0.87), (-0.225, 0.98), (-0.245, 1.08), (-0.25, 1.10)]
    shell(m, line, [0.36, 0.40, 0.42, 0.42, 0.41, 0.40, 0.42, 0.42, 0.37, 0.32], red, 0.014, bow=0.04, dish=0.01, nj=7, back=white)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cyl((0.01 + sx * 0.235, sy * 0.225, 0), (0.01 + sx * 0.15, sy * 0.16, 0.745), 0.0095, CHROME, 6)
            f.bar((0.01 + 0.235 * sx, 0.225 * sy, 0), (0.01 + 0.15 * sx, 0.16 * sy, 0.745), 0.018, 0.018, ("chrome", "#8d8f91"), caps=False)
    k = 0.29 / 0.745
    x, y = 0.235 - 0.085 * k, 0.225 - 0.065 * k
    m.tube([(0.01 + x, y, 0.29), (0.01 - x, y, 0.29), (0.01 - x, -y, 0.29), (0.01 + x, -y, 0.29)], 0.008, CHROME, 6, closed=True)
    f.box(-0.17, -0.2, 0.735, 0.21, 0.2, 0.76, red, skip="T", top=white)
    f.flat(rect(-0.17, -0.2, 0.21, 0.2), 0.76, white)
    f.face([(-0.17, -0.2, 0.76), (-0.25, -0.17, 1.10), (-0.25, 0.17, 1.10), (-0.17, 0.2, 0.76)], red)
    f.face([(-0.17, -0.2, 0.76), (-0.17, 0.2, 0.76), (-0.25, 0.17, 1.10), (-0.25, -0.17, 1.10)], white)
    return dict(mesh={"": m, "_lod1": f}, size=[0.5, 0.46, 1.1], solid=[[-0.2, -0.2, 0.2, 0.2, 0, 1.0]], lod=8,
                spots=[dict(kind="seat", p=[0.05, 0.46], yawDeg=0, seat=0.76)])


def lane_seat():
    """Dark shell on a grey swivel foot, fixed to the floor: where bowlers wait."""
    m, f = Mesh(), Mesh()
    c, g = ("satin", "#3b4046"), ("satin", "#84898c")
    line = [(0.235, 0.415), (0.215, 0.445), (0.12, 0.452), (0.0, 0.440), (-0.11, 0.440), (-0.175, 0.475), (-0.21, 0.56), (-0.235, 0.68), (-0.262, 0.80), (-0.275, 0.835)]
    shell(m, line, [0.40, 0.44, 0.47, 0.47, 0.45, 0.43, 0.45, 0.46, 0.44, 0.38], c, 0.014, bow=0.06, dish=0.014, nj=7)
    m.lathe((0, 0, 0), [(0.15, 0.0), (0.15, 0.015), (0.055, 0.05), (0.045, 0.40), (0.12, 0.425)], g, 14)
    f.box(-0.18, -0.22, 0.42, 0.22, 0.22, 0.45, c)
    f.face([(-0.18, -0.21, 0.45), (-0.27, -0.19, 0.83), (-0.27, 0.19, 0.83), (-0.18, 0.21, 0.45)], c)
    f.face([(-0.18, -0.21, 0.45), (-0.18, 0.21, 0.45), (-0.27, 0.19, 0.83), (-0.27, -0.19, 0.83)], c)
    f.cyl((0, 0, 0), (0, 0, 0.42), 0.05, g, 5)
    return dict(mesh={"": m, "_lod1": f}, size=[0.52, 0.48, 0.84], solid=[[-0.24, -0.22, 0.2, 0.22, 0, 0.83]], lod=9, spots=[dict(kind="seat", p=[0.6, 0], yawDeg=0, seat=0.45)])


def lane_table():
    """Round grey table with a ring to put the feet on, and the two terminals of a pair of lanes on it."""
    m, f = Mesh(), Mesh()
    g = ("satin", "#84898c")
    m.slab(ring(0.40, 28), 0.93, 0.965, ("laminate", "#8d9092"), edge=("satin", "#3b4046"))
    m.lathe((0, 0, 0), [(0.27, 0.0), (0.27, 0.015), (0.075, 0.05), (0.06, 0.93)], g, 16)
    for z in (0.30, 0.42):
        m.tube([(0.29 * math.cos(2 * math.pi * i / 16), 0.29 * math.sin(2 * math.pi * i / 16), z) for i in range(16)], 0.013, g, 6, closed=True)
    for y in (-0.29, 0.29):
        m.cyl((0, 0, 0.36), (0, y, 0.36), 0.012, g, 6)
    f.slab(ring(0.40, 10), 0.93, 0.965, ("laminate", "#8d9092"))
    f.cyl((0, 0, 0), (0, 0, 0.93), 0.06, g, 6)
    for sy in (-1, 1):
        for mm in (m, f):
            mm.box(-0.03, sy * 0.17 - 0.13, 0.985, 0.0, sy * 0.17 + 0.13, 1.20, BLACK, skip="B")
            q = ((0.001, sy * 0.17 - 0.115), (0.001, sy * 0.17 + 0.115))
            mm.picture("score" if sy > 0 else "score2", *q, 1.00, 1.185, surf="screen", fit=False)
        m.box(-0.025, sy * 0.17 - 0.03, 0.965, -0.005, sy * 0.17 + 0.03, 0.99, BLACK, skip="TB")
    return dict(mesh={"": m, "_lod1": f}, size=[0.8, 0.8, 1.2], solid=[[-0.3, -0.3, 0.3, 0.3, 0, 0.97]], lod=10,
                spots=[dict(kind="stand", p=[0.72, 0], yawDeg=180), dict(kind="stand", p=[-0.1, 0.72], yawDeg=-90)])


def table_bar():
    """High round grey table on a flat round foot."""
    m, f = _round_table(0.44, 1.06, ("laminate", "#9a9a96"), edge=("satin", "#77797a"), foot=0.33, col=0.045, base=("satin", "#a4a6a6"))
    return dict(mesh={"": m, "_lod1": f}, size=[0.88, 0.88, 1.06], solid=[[-0.32, -0.32, 0.32, 0.32, 0, 1.06]], lod=10)


def table_small():
    """Square table for two: a beige top, chrome foot."""
    m, f = Mesh(), Mesh()
    top = ("laminate", "#b8aa94")
    m.slab(rounded(0.76, 0.76, 0.03, 2), 0.712, 0.742, top, edge=("rubber", "#4a443c"))
    _pedestal(m, 0.712, 0.27, 0.036, CHROME, CHROME)
    f.box(-0.38, -0.38, 0.712, 0.38, 0.38, 0.742, top)
    f.cyl((0, 0, 0), (0, 0, 0.712), 0.036, CHROME, 5)
    f.flat(ring(0.27, 8), 0.02, ("chrome", "#8d8f91"))
    return dict(mesh={"": m, "_lod1": f}, size=[0.76, 0.76, 0.74], solid=[[-0.37, -0.37, 0.37, 0.37, 0, 0.74]], lod=10)


def bin_steel():
    m, f = Mesh(), Mesh()
    m.lathe((0, 0, 0), [(0.19, 0.0), (0.19, 0.74), (0.175, 0.77), (0.11, 0.775)], "steel", 20)
    m.flat(ring(0.112, 14), 0.74, ("satin", "#0c0d0e"))
    f.cyl((0, 0, 0), (0, 0, 0.77), 0.19, ("steel", "#b4b6b8"), 8, caps=True)
    return dict(mesh={"": m, "_lod1": f}, size=[0.38, 0.38, 0.78], solid=[[-0.17, -0.17, 0.17, 0.17, 0, 0.77]], lod=9, spots=[dict(kind="stand", p=[0.55, 0], yawDeg=180)])


def drink_cooler():
    """Black fridge with a glass door and lit shelves. The front looks along x."""
    m = Mesh()
    b = ("satin", "#17191b")
    m.box(-0.34, -0.34, 0, 0.30, 0.34, 1.95, b, skip="BE")
    for y0, y1, z0, z1 in ((-0.34, -0.29, 0, 1.95), (0.29, 0.34, 0, 1.95), (-0.29, 0.29, 0, 0.24), (-0.29, 0.29, 1.62, 1.95)):
        m.upright((0.30, y0), (0.30, y1), z0, z1, b)
    m.upright((0.02, -0.29), (0.02, 0.29), 0.24, 1.62, ("satin", "#dfe6ea"))
    m.flat(rect(0.02, -0.29, 0.30, 0.29), 0.24, ("satin", "#c9d2d6"))
    m.upright((0.301, -0.25), (0.301, 0.25), 1.68, 1.88, ("satin", "#c01f24"))
    cols = ["#c01f24", "#1f5fae", "#2f8a52", "#e0b020", "#e8e6e0", "#6b3a28"]
    for k in range(4):
        z = 0.26 + 0.34 * k
        m.box(0.03, -0.29, z - 0.012, 0.27, 0.29, z, ("alu", "#c9cccd"), skip="EWSN" if k == 0 else "WSN")
        for i in range(6):
            y = -0.235 + 0.094 * i
            c = cols[(i // 2 + k * 2) % 6]
            m.lathe((0.20, y, z), [(0.032, 0), (0.033, 0.13), (0.012, 0.19), (0.013, 0.215), (0.0005, 0.217)], ("backglass", c), 7)
    m.upright((0.302, -0.29), (0.302, 0.29), 0.24, 1.62, "glass")
    m.cyl((0.335, 0.25, 0.75), (0.335, 0.25, 1.15), 0.011, CHROME, 6, caps=True)
    return dict(mesh={"": m}, size=[0.68, 0.68, 1.95], solid=[[-0.34, -0.34, 0.32, 0.34, 0, 1.95]], spots=[dict(kind="stand", p=[0.85, 0], yawDeg=180)])


def pin_big():
    """A pin as tall as a child, on the ledge between the lanes."""
    m, f = Mesh(), Mesh()
    k = 1.0 / 0.381
    for mm, n in ((m, 20), (f, 8)):
        mm.lathe((0, 0, 0), [(r * k, z * k) for r, z in PIN], ("solidstone", "#f4f2ea"), n)
        for z in (0.255, 0.283):
            mm.cyl((0, 0, z * k), (0, 0, z * k + 0.035), 0.0268 * k, ("satin", "#b3262a"), n)
    return dict(mesh={"": m, "_lod1": f}, size=[0.32, 0.32, 1.0], solid=[[-0.15, -0.15, 0.15, 0.15, 0, 1.0]], lod=14)


def ceiling_fan():
    """Black fan on a rod, standing still. The origin is on the ceiling."""
    m = Mesh()
    b = ("satin", "#2a2c2e")
    m.cyl((0, 0, -0.55), (0, 0, 0), 0.014, b, 6)
    m.lathe((0, 0, -0.72), [(0.0005, 0), (0.08, 0.02), (0.10, 0.08), (0.08, 0.15), (0.02, 0.18)], b, 12)
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        m.bar((0.08 * math.cos(a), 0.08 * math.sin(a), -0.62), (0.68 * math.cos(a), 0.68 * math.sin(a), -0.62), 0.13, 0.008, b)
    return dict(mesh={"": m}, size=[1.4, 1.4, 0.72])


ITEMS = dict(pin_set=pin_set, ball_return=ball_return, ball_rack=ball_rack, pool_table=pool_table, pool_lamp=pool_lamp, cue_rack=cue_rack, bar_stool=bar_stool, lane_seat=lane_seat,
             lane_table=lane_table, bin_steel=bin_steel, table_bar=table_bar, table_small=table_small, drink_cooler=drink_cooler, pin_big=pin_big, ceiling_fan=ceiling_fan)

from .shop import ITEMS as _shop  # noqa: E402  the bookstore's
ITEMS.update(_shop)

from .grocer import ITEMS as _grocer  # noqa: E402  the market's
ITEMS.update(_grocer)
