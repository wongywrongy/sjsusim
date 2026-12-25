"""Furniture of this building only: event_center_kit. Item axes: x is where a thing faces, y its left, h up; lamps hang from their origin."""
import math

from ..kit.furniture import sheet
from ..kit.mesh import Mesh
from .half import disc, turn
from .look import *

SEAT = ("plastic", "#1450c4")
SEAT_D = ("plastic", "#1143a6")
FRAME = ("powder", "#141517")
CLOTH = ("fabric", "#17181c")
WOOD = ("laminate", "#5a3b2a")
PAD = ("leather", "#6f7680")
GLASSY = ("glass", "#dfeaf0")


def seat():
    """An arena seat, tipped up: blue shell back, blue pan standing in front of it, black arm and stand."""
    m = Mesh()
    back = [[(x + 0.035 * y * y, y * 0.235, z) for x, z in ((-0.02, 0.40), (-0.075, 0.58), (-0.125, 0.74), (-0.165, 0.86))] for y in (1.0, 0.45, -0.45, -1.0)]
    for i in range(3):
        for j in range(3):
            q = [back[i][j], back[i + 1][j], back[i + 1][j + 1], back[i][j + 1]]
            turn(m, q, (1, 0, 0.2), SEAT)
            turn(m, [(x - 0.028, y, z) for x, y, z in q], (-1, 0, -0.2), SEAT_D)
    top = [back[i][3] for i in range(4)]
    for a, b in zip(top, top[1:]):
        turn(m, [a, b, (b[0] - 0.028, b[1], b[2]), (a[0] - 0.028, a[1], a[2])], (0, 0, 1), SEAT)
    for i, sg in ((0, 1), (3, -1)):
        for j in range(3):
            a, b = back[i][j], back[i][j + 1]
            turn(m, [a, b, (b[0] - 0.028, b[1], b[2]), (a[0] - 0.028, a[1], a[2])], (0, sg, 0), SEAT)
    # the pan, upright, its underside to the front
    pan = [(0.045, 0.36), (0.10, 0.47), (0.085, 0.64), (0.04, 0.80)]
    w = [0.19, 0.215, 0.215, 0.17]
    for j in range(3):
        (x0, z0), (x1, z1) = pan[j], pan[j + 1]
        turn(m, [(x0, -w[j], z0), (x0, w[j], z0), (x1, w[j + 1], z1), (x1, -w[j + 1], z1)], (1, 0, 0), SEAT)
        turn(m, [(x0 - 0.045, -w[j], z0), (x0 - 0.045, w[j], z0), (x1 - 0.045, w[j + 1], z1), (x1 - 0.045, -w[j + 1], z1)], (-1, 0, 0), SEAT_D)
        for sg in (-1, 1):
            turn(m, [(x0, sg * w[j], z0), (x1, sg * w[j + 1], z1), (x1 - 0.045, sg * w[j + 1], z1), (x0 - 0.045, sg * w[j], z0)], (0, sg, 0), SEAT)
    turn(m, [(0.04, -0.17, 0.80), (0.04, 0.17, 0.80), (-0.005, 0.17, 0.80), (-0.005, -0.17, 0.80)], (0, 0, 1), SEAT)
    # stand and arm on the left
    m.box(-0.10, 0.236, 0.0, -0.03, 0.266, 0.62, FRAME, skip="TB")
    m.box(-0.17, 0.225, 0.62, 0.13, 0.275, 0.655, FRAME)
    m.box(-0.16, 0.21, 0.0, 0.03, 0.29, 0.012, FRAME, skip="B")
    m.box(-0.07, -0.24, 0.36, -0.02, 0.24, 0.40, FRAME)
    far = Mesh()
    turn(far, [(-0.02, -0.235, 0.36), (-0.02, 0.235, 0.36), (-0.165, 0.235, 0.86), (-0.165, -0.235, 0.86)], (1, 0, 0.2), SEAT)
    turn(far, [(-0.05, -0.235, 0.36), (-0.05, 0.235, 0.36), (-0.19, 0.235, 0.86), (-0.19, -0.235, 0.86)], (-1, 0, -0.2), SEAT_D)
    turn(far, [(-0.165, -0.235, 0.86), (-0.165, 0.235, 0.86), (-0.19, 0.235, 0.86), (-0.19, -0.235, 0.86)], (0, 0, 1), SEAT)
    turn(far, [(0.085, -0.2, 0.36), (0.085, 0.2, 0.36), (0.05, 0.2, 0.80), (0.05, -0.2, 0.80)], (1, 0, 0), SEAT)
    turn(far, [(0.05, -0.2, 0.80), (0.05, 0.2, 0.80), (-0.12, 0.2, 0.80), (-0.12, -0.2, 0.80)], (0, 0, 1), FRAME)
    for sg in (-1, 1):
        turn(far, [(0.085, sg * 0.21, 0.36), (0.05, sg * 0.21, 0.80), (-0.19, sg * 0.21, 0.86), (-0.05, sg * 0.21, 0.36)], (0, sg, 0), SEAT_D)
    turn(far, [(-0.06, 0.225, 0.0), (-0.06, 0.275, 0.0), (-0.06, 0.275, 0.65), (-0.06, 0.225, 0.65)], (1, 0, 0), FRAME)
    return dict(mesh={"": m, "_lod1": far}, size=[0.45, 0.51, 0.87], lod=9, spots=[dict(kind="seat", p=[0.24, 0], yawDeg=0, seat=0.44)])


def _bay(r, lm, drop):
    """A lamp with a deep round reflector."""
    m = Mesh()
    m.cyl((0, 0, -drop), (0, 0, 0), 0.012, BLACK, 5)
    m.cyl((0, 0, -drop - 0.30), (0, 0, -drop), 0.13, BLACK, 10, r2=0.10, caps=True)
    m.cyl((0, 0, -drop - 0.72), (0, 0, -drop - 0.30), r, ("alu", "#c9ccd0"), 14, r2=0.14)
    m.flat([(r * 0.96 * math.cos(2 * math.pi * i / 14), r * 0.96 * math.sin(2 * math.pi * i / 14)) for i in range(14)], -drop - 0.70, ("lamp", "#f4f6ff"), up=False)
    return dict(mesh={"": m}, size=[2 * r, 2 * r, drop + 0.72], lights=[dict(kind="down", p=[0, 0, -drop - 0.78], lm=lm, k=4600)])


def flood():
    """A white floodlight that looks down at the floor along x."""
    m = Mesh()
    P = lambda x, y, z: (0.10 + x * 0.80 + z * 0.60, y, -0.35 - x * 0.60 + z * 0.80)
    ring = [(-0.27, -0.2), (0.27, -0.2), (0.27, 0.2), (-0.27, 0.2)]
    f, b = [P(0.14, y, z) for y, z in ring], [P(-0.14, y * 0.6, z * 0.6) for y, z in ring]
    turn(m, f, (0.8, 0, -0.6), ("lamp", "#f2f5ff"))
    turn(m, b, (-0.8, 0, 0.6), BLACK)
    for i in range(4):
        j = (i + 1) % 4
        y, z = (ring[i][0] + ring[j][0]) / 2, (ring[i][1] + ring[j][1]) / 2
        n = P(0, y, z)
        o = P(0, 0, 0)
        turn(m, [f[i], f[j], b[j], b[i]], (n[0] - o[0], n[1] - o[1], n[2] - o[2]), BLACK)
    m.bar((0.0, 0, 0.05), (0.08, 0, -0.33), 0.05, 0.03, BLACK, caps=False)
    return dict(mesh={"": m}, size=[0.5, 0.54, 0.6])


def spot():
    """Small stage lamp under a truss."""
    m = Mesh()
    m.cyl((0.0, 0, -0.05), (0.0, 0, -0.18), 0.015, BLACK, 5)
    m.cyl((-0.14, 0, -0.18), (0.14, 0, -0.38), 0.085, BLACK, 8, r2=0.11)
    disc(m, (0.14, 0, -0.38), (0, 1), (1, 0), 0, 0.10, ("lamp_soft", "#cfd6ff"), 8)
    return dict(mesh={"": m}, size=[0.4, 0.22, 0.5])


def speaker():
    """A hanging cluster of three plain boxes."""
    m = Mesh()
    for i in range(3):
        z, x = -0.5 - 0.62 * i, 0.10 * i
        m.box(-0.35 - x, -0.55, z - 0.58, 0.35 - x, 0.55, z, BLACK)
        m.box(0.35 - x, -0.50, z - 0.54, 0.365 - x, 0.50, z - 0.04, ("fabric", "#26272b"), skip="W")
    for y in (-0.4, 0.4):
        m.bar((0, y, -0.5), (0, y, 2.4), 0.02, 0.02, BLACK, caps=False)
    return dict(mesh={"": m}, size=[0.9, 1.1, 2.3])


def banner():
    """A plain hanging cloth, no lettering."""
    m = Mesh()
    for x, sg in ((0.006, 1), (-0.006, -1)):
        turn(m, [(x, -0.75, -2.6), (x, 0.75, -2.6), (x, 0.75, 0), (x, -0.75, 0)], (sg, 0, 0), ("fabric", "#23407f"))
        turn(m, [(x * 1.4, -0.75, -2.3), (x * 1.4, 0.75, -2.3), (x * 1.4, 0.75, -2.15), (x * 1.4, -0.75, -2.15)], (sg, 0, 0), ("fabric", "#c9ccd2"))
    m.bar((0, -0.8, 0), (0, 0.8, 0), 0.03, 0.03, BLACK)
    for y in (-0.7, 0.7):
        m.bar((0, y, 0), (0, y, 2.7), 0.012, 0.012, BLACK, caps=False)
    return dict(mesh={"": m}, size=[0.04, 1.6, 2.6])


def hoop():
    """A basket on a rolling stand. The board hangs over x = 0 and faces +x; the stand reaches back to x = -3.6."""
    m = Mesh()
    pad, arm = PAD, ("satin", "#c9ccd0")
    m.box(-3.6, -0.55, 0.02, -1.9, 0.55, 0.42, pad)
    m.box(-2.35, -0.28, 0.42, -1.85, 0.28, 2.0, pad, skip="B")
    for y in (-0.2, 0.2):
        m.bar((-2.1, y, 1.9), (-0.25, y, 3.35), 0.10, 0.14, arm)
        m.bar((-3.2, y, 0.42), (-1.2, y, 2.62), 0.07, 0.07, arm)
        m.bar((-0.95, y, 2.8), (-0.06, y, 2.98), 0.06, 0.06, arm)
    m.face([(0, -0.915, 2.90), (0, 0.915, 2.90), (0, 0.915, 3.97), (0, -0.915, 3.97)], GLASSY)
    for a, b in (((-0.915, 2.90), (0.915, 2.90)), ((0.915, 2.90), (0.915, 3.97)), ((0.915, 3.97), (-0.915, 3.97)), ((-0.915, 3.97), (-0.915, 2.90))):
        m.bar((0, *a), (0, *b), 0.045, 0.05, ("satin", "#e9ebee"), up=(1, 0, 0))
    m.bar((0.004, -0.915, 2.88), (0.004, 0.915, 2.88), 0.07, 0.06, pad, up=(1, 0, 0))
    for y0, z0, y1, z1 in ((-0.305, 3.05, 0.305, 3.05), (0.305, 3.05, 0.305, 3.51), (0.305, 3.51, -0.305, 3.51), (-0.305, 3.51, -0.305, 3.05)):
        m.bar((0.006, y0, z0), (0.006, y1, z1), 0.008, 0.05, ("satin", "#f3f3f0"), up=(1, 0, 0), caps=False)
    rim = [(0.38 + 0.23 * math.cos(2 * math.pi * i / 16), 0.23 * math.sin(2 * math.pi * i / 16), 3.05) for i in range(16)]
    m.tube(rim, 0.011, ("powder", "#c8501e"), 5, closed=True)
    m.box(0.0, -0.09, 2.98, 0.16, 0.09, 3.06, ("powder", "#c8501e"))
    for i in range(12):                                     # net
        w = lambda k: 2 * math.pi * k / 12
        P = lambda k, r, z: (0.38 + r * math.cos(w(k)), r * math.sin(w(k)), z)
        for d in (1, -1):
            m.bar(P(i, 0.225, 3.04), P(i + d, 0.15, 2.82), 0.006, 0.006, ("fabric", "#f0f0ee"), caps=False)
            m.bar(P(i + d, 0.15, 2.82), P(i, 0.12, 2.62), 0.006, 0.006, ("fabric", "#f0f0ee"), caps=False)
    return dict(mesh={"": m}, size=[4.2, 1.9, 4.0], solid=[[-3.6, -0.55, -1.85, 0.55, 0.0, 2.0]])


def gate():
    """A walk-through metal detector: two grey posts and a head, no lettering. You pass along x."""
    m = Mesh()
    g = ("satin", "#aeb4bb")
    for y in (-0.47, 0.47):
        m.box(-0.29, y - 0.075, 0.03, 0.29, y + 0.075, 2.14, g, skip="B")
        m.box(-0.33, y - 0.11, 0.0, 0.33, y + 0.11, 0.05, ("rubber", "#2a2c2e"), skip="B")
        m.box(-0.295, y - 0.012, 1.2, 0.295, y + 0.012, 1.32, ("lamp_soft", "#25d060"), skip="NSTB")
    m.box(-0.20, -0.42, 1.98, 0.20, 0.42, 2.20, g)
    return dict(mesh={"": m}, size=[0.66, 1.16, 2.2], solid=[[-0.30, -0.56, 0.30, -0.40, 0, 2.2], [-0.30, 0.40, 0.30, 0.56, 0, 2.2]])


def table():
    """A folding table with a dark wood top, long side along y."""
    m = Mesh()
    m.box(-0.38, -0.92, 0.71, 0.38, 0.92, 0.745, WOOD)
    for y in (-0.72, 0.72):
        for x in (-0.28, 0.28):
            m.cyl((x, y, 0), (x, y, 0.71), 0.014, ("powder", "#5d5f61"), 6)
        m.cyl((-0.28, y, 0.12), (0.28, y, 0.12), 0.011, ("powder", "#5d5f61"), 6)
    return dict(mesh={"": m}, size=[0.76, 1.84, 0.745], solid=[[-0.38, -0.92, 0.38, 0.92, 0, 0.745]], spots=[dict(kind="serve", p=[-0.75, 0], yawDeg=0)])


def scorer():
    """One length of the long table beside the court, covered with a plain dark cloth."""
    m = Mesh()
    m.box(-0.36, -1.2, 0.0, 0.36, 1.2, 0.78, CLOTH, skip="B", top=("laminate", "#2a2c31"))
    m.box(0.36, -1.19, 0.18, 0.372, 1.19, 0.66, ("satin", "#5b6470"), skip="WB")
    return dict(mesh={"": m}, size=[0.74, 2.4, 0.78], solid=[[-0.36, -1.2, 0.36, 1.2, 0, 0.78]])


def chair():
    """Folding chair with a padded seat, black."""
    m = Mesh()
    k = ("powder", "#1c1d20")
    for y in (-0.21, 0.21):
        m.bar((0.20, y, 0.0), (-0.20, y, 0.84), 0.022, 0.022, k, caps=False)
        m.bar((-0.20, y, 0.0), (0.17, y, 0.44), 0.022, 0.022, k, caps=False)
    m.box(-0.18, -0.21, 0.43, 0.22, 0.21, 0.475, ("leather", "#22242a"))
    sheet(m, [[(-0.105, 0.21, 0.62), (-0.155, 0.21, 0.84)], [(-0.135, 0, 0.62), (-0.185, 0, 0.84)], [(-0.105, -0.21, 0.62), (-0.155, -0.21, 0.84)]], ("leather", "#22242a"), 0.02)
    return dict(mesh={"": m}, size=[0.45, 0.46, 0.85], spots=[dict(kind="seat", p=[0.45, 0], yawDeg=0, seat=0.47)])


def drink():
    """Two drinking fountains on the wall behind x = 0."""
    m = Mesh()
    for y, h in ((-0.32, 0.82), (0.32, 0.98)):
        m.box(0.0, y - 0.23, h - 0.32, 0.42, y + 0.23, h, "steel", skip="W")
        m.box(0.05, y - 0.18, h, 0.38, y + 0.18, h + 0.004, ("steel", "#7d8082"), skip="B")
        m.tube([(0.08, y, h), (0.08, y, h + 0.07), (0.15, y, h + 0.09)], 0.01, "chrome", 5)
    m.box(0.0, -0.62, 0.35, 0.012, 0.62, 1.35, ("steel", "#b9bcbe"), skip="W")
    return dict(mesh={"": m}, size=[0.42, 1.24, 1.35], solid=[[0, -0.6, 0.42, 0.6, 0.4, 1.0]], spots=[dict(kind="stand", p=[0.85, 0], yawDeg=180)])


def leaf():
    """An entrance door leaf like the ones outside: white frame, three panes. 1.00 x 2.10, hinged at the origin along +x."""
    m = Mesh()
    w, t = ("satin", "#dcdad2"), 0.045
    r = 0.09
    for x0, x1, z0, z1 in ((0, r, 0, 2.1), (1 - r, 1, 0, 2.1), (r, 1 - r, 0, 0.22), (r, 1 - r, 2.0, 2.1), (r, 1 - r, 0.82, 0.88), (r, 1 - r, 1.42, 1.48)):
        m.box(x0, -t / 2, z0, x1, t / 2, z1, w)
    for z0, z1 in ((0.22, 0.82), (0.88, 1.42), (1.48, 2.0)):
        m.face([(r, 0, z0), (1 - r, 0, z0), (1 - r, 0, z1), (r, 0, z1)], "glass")
    m.box(0.12, -0.075, 0.98, 0.90, -0.045, 1.05, ("alu", "#a9adb0"))
    for x in (0.14, 0.86):
        m.box(x, -0.05, 0.99, x + 0.03, -t / 2, 1.04, ("alu", "#a9adb0"))
    return dict(mesh={"": m}, size=[1.0, t, 2.1], opens=dict(swing=86))


ITEMS = {
    "ec_seat": seat, "ec_bay": lambda: _bay(0.30, 34000, 0.0), "ec_bay_s": lambda: _bay(0.24, 28000, 0.0), "ec_flood": flood, "ec_spot": spot, "ec_speaker": speaker,
    "ec_banner": banner, "ec_hoop": hoop, "ec_gate": gate, "ec_table": table, "ec_scorer": scorer, "ec_chair": chair, "ec_drink": drink, "ec_leaf": leaf,
}
