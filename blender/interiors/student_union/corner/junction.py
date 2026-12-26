"""The inside of the south entrance and the junction behind it: the base file's rooms (../link.py), with mats, paper, seats that look
used and a ceiling with things in it."""
import math

from .. import facts as F
from .. import link as base
from ..common import *
from ..link import CEIL, FACE, G, GROUND, VOID_N, VOID_S, WELL
from ...kit.furniture import BLACK
from ...kit.mesh import rect
from . import layout
from .square import mat


def build(B):
    B.zone("link", sees=["corridor", "north", "square", "market", "upper", "atrium", "foyer", "foyer_w", "ballroom", "meeting3"], first=True)
    base.ground(B)
    base.information(B)
    base.drop(B)
    base.stair(B)
    base.upper(B)
    base.roof(B)
    furniture(B)
    B.on("ground")
    base.rooms(B)


def furniture(B):
    B.on("ground")
    m = B.m
    H = layout.Hall(B, G, "link", 1907, area=(-20.5, -23.0, 7.0, 19.0))
    from matplotlib.path import Path
    import numpy as np
    pts = np.stack([H.uu.ravel(), H.vv.ravel()], 1)
    H.walls = ~Path(GROUND).contains_points(pts).reshape(H.uu.shape) | H.box((WELL[0] + WELL[2]) / 2, (WELL[1] + WELL[3]) / 2, WELL[2] - WELL[0] + 0.6, WELL[3] - WELL[1])
    H.keep |= H.walls
    for u, v in ((-12.9, -8.6), (-12.9, 6.4), (1.2, 8.4)):
        H.stand(u, v, 0.72, 0.72)
    H.clear(-8.6, -22, 1.3, -11)                             # from the doors to everywhere
    H.clear(-9.2, -12, -3.0, 2.6)
    H.clear(-20.5, -5.6, -3, 2.5)                            # to the steps
    H.clear(-20.5, -12.6, -12, -11.6)
    H.clear(-3.0, -4.0, 6, 2.6)
    H.clear(-8.0, 9.2, 1.0, 19)
    # tables under the walkway and by the dark wall, from the same kit as the hall
    T = []
    spots = [("round", -17.5, -8.7, "ply", 3), ("round", -15.0, -10.1, "poly", 3), ("round", -15.2, -7.2, "ply", 3), ("rect", -17.7, 4.2, "ply", 0), ("rect", -15.4, 4.5, "ply", 0), ("round", -17.4, 7.6, "poly", 1),
             ("round", -14.9, 8.2, "ply", 1), ("round", -10.9, 8.6, "poly", 2), ("sq", -10.7, 4.0, "metal", 0), ("sq", -6.1, 6.6, "metal", 2), ("round", -2.9, 5.2, "ply", 1)]
    for i, (k, u, v, c, t) in enumerate(spots):
        q = H.table("link.t%d" % (i + 1), k, u, v, (20 + 37 * i) % 90 if k == "round" else 2 if k == "rect" else 45, c, t, top=(1, 3, 1, 2)[i % 4], mix=0.1)
        if q:
            T.append(q)
            H.things(q, ("study", "bare", "left", "study", "bare", "date", "bare", "study", "left", "bare", "study")[i])
    # the soft corner by the north doors
    B.prop("sofa_low", 0.95, 14.2, G, 180, 0)
    B.prop("sofa_low", 0.95, 16.6, G, 180, 0)
    B.prop("table_low", -0.35, 15.4, G, 0)
    B.prop("lounge_round", -1.7, 15.5, G, 0, 2)
    B.prop("fc_backpack", 0.9, 15.4, G, 200, 2)
    B.prop("fc_cup_coffee", -0.3, 15.55, G + 0.42, 0)
    B.prop("fc_ficus", 1.40, 12.7, G, 20)
    B.prop("fc_ficus", FACE - 0.5, -10.3, G, 200)
    for u, v in ((1.40, 12.7), (FACE - 0.5, -10.3)):
        H.stand(u, v, 0.6, 0.6)
    B.prop("bin_grey", FACE - 0.28, -9.4, G, 180)
    B.prop("bin_grey", -8.6, 11.3, G, 0)
    for v in (-3.6, -5.9, -8.0):
        B.prop("cube_grey", FACE - 0.6, v, G, 3)
    B.prop("fc_laptop_b", FACE - 0.62, -5.9, G + 0.44, 185, 0)
    B.prop("poster_stand", -7.6, -20.4, G, 60)
    entrance(B, H)
    papers(B)
    things_above(B)
    m.picture("m.grime", (-16.4, 10.690), (-9.1, 10.690), G + 0.1, G + 0.5, fit=False)
    lost = H.lost((-4.5, -14.0))
    if lost:
        print("  junction, can't be reached:", lost)
    print("  junction seats", H.seats)
    H.services += [dict(id="link.sanitizer.1", kind="sanitizer", p=[1.45, -18.9, G], yawDeg=250, room="link"), dict(id="link.outlet.1", kind="outlet", p=[-0.2, 9.0, G], yawDeg=0, room="link")]
    B.junction = H
    _ = math, F


def entrance(B, H):
    """Two mats, a dry one and the one that does the work, prints leading in, sanitizer, a wet umbrella's puddle."""
    m = B.m
    mat(B, -4.62, -20.55, 3.4, 2.4, 0, G)
    mat(B, -4.60, -17.65, 2.6, 1.8, 1.4, G)
    for u, v, y in ((-4.2, -15.9, 5), (-5.0, -14.9, -8), (-4.4, -13.6, 12), (-5.6, -12.4, 40), (-3.6, -12.2, -30), (-7.4, -9.0, 60), (-9.9, -4.5, 80), (-13.8, -1.4, 90)):
        H.mark("m.steps", u, v, 1.0, 1.0, y)
    g = H.rng
    for i in range(34):
        u, v = float(g.uniform(-8, 1)), float(g.uniform(-19, 9))
        H.mark("m.scuff%d" % (1 + i % 3), u, v, float(g.uniform(0.7, 1.2)), 1.0, float(g.integers(360)))
    for i in range(16):
        u, v = float(g.uniform(-19, -9)), float(g.uniform(-4.5, 1.6))
        H.mark("m.scuff%d" % (1 + i % 3), u, v, 1.0, 1.0, float(g.integers(360)))
    for i in range(22):
        H.mark("m.gum", float(g.uniform(-8, 1)), float(g.uniform(-19, 9)), 0.1, 0.1, float(g.integers(360)))
    for a in H.marks:
        H.mark(a[0], *a[1:])
    B.prop("fc_sanitizer", 0.95, -19.35, G, 150)
    H.stand(0.95, -19.35, 0.3, 0.3)
    # the counter: a bell, maps nobody folds back, the lost and found
    z = G + 1.07
    m.lathe((2.2, -17.12, z), [(0.045, 0), (0.045, 0.012), (0.038, 0.03), (0.015, 0.045), (0.006, 0.058), (0.0005, 0.06)], ("steel", "#d9b45c"), 12)
    for k in range(7):
        m.box(2.45 + 0.004 * (k % 3), -17.22, z + 0.004 * k, 2.62 + 0.004 * (k % 3), -16.98, z + 0.004 * (k + 1), ("paper", "#f4f1ea" if k % 2 else "#dfe6ee"), skip="B")
    m.box(4.7, -17.2, G + 0.845, 5.25, -16.8, G + 1.12, ("kraft", "#b98f5e"), skip="BT")
    m.box(4.72, -17.18, G + 1.0, 5.23, -16.82, G + 1.04, ("fabric", "#3f4a56"), skip="B")
    for k, c in enumerate(("#7a2f3a", "#c9a14a", "#2f5148")):
        m.lathe((4.85 + 0.14 * k, -17.0 + 0.05 * (k % 2), G + 1.03), [(0.07, 0), (0.06, 0.06), (0.02, 0.09), (0.0005, 0.095)], ("fabric", c), 8)
    m.picture("p.airpod", (4.86, -17.204), (5.06, -17.204), G + 0.86, G + 1.09)


def papers(B):
    """Boards and posters: along the tower wall, the columns, the wall by the stairs."""
    m = B.m
    # the wall of the metal tower faces north-east
    a, b = (-8.42, -21.82), (-12.85, -20.26)
    L = math.dist(a, b)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    yaw = math.degrees(math.atan2(-d[0], d[1])) if False else math.degrees(math.atan2(d[1], d[0])) - 90
    at = lambda s, o=0.006: (a[0] + d[0] * s + math.cos(math.radians(yaw)) * o, a[1] + d[1] * s + math.sin(math.radians(yaw)) * o)
    B.prop("fc_guide", *at(1.1), G + 1.6, yaw)
    B.prop("fc_map", *at(2.35), G + 1.6, yaw)
    for i, (n, s, z) in enumerate((("couch", 3.35, 1.75), ("mic", 3.85, 1.68), ("room", 4.33, 1.8))):
        B.prop("fc_p_" + n, *at(s), G + z, yaw)
    m.picture("m.staples", at(4.6, 0.003), at(3.1, 0.003), G + 1.0, G + 2.3, fit=False)
    # columns
    B.prop("fc_p_nap", -12.9 + 0.355, -8.6, G + 1.65, 0)
    B.prop("fc_p_study", -12.9, 6.4 - 0.355, G + 1.65, 270)
    B.prop("fc_p_airpod", 1.2 - 0.355, 8.4, G + 1.62, 180)
    B.prop("fc_outlet", 1.2 - 0.355, 8.55, G + 0.4, 180)
    B.prop("fc_clock", -12.9 + 0.355, 6.4, G + 2.35, 0)
    # by the student offices and the restrooms' side
    B.prop("fc_p_room", -8.885, 16.4, G + 1.6, 0)
    B.prop("fc_p_couch", -8.885, 15.85, G + 1.66, 0)
    m.picture("m.staples", (-8.89, 15.5), (-8.89, 16.8), G + 1.0, G + 2.2, fit=False)
    B.prop("fc_extinguisher", -8.885, 11.9, G + 1.25, 0)
    B.prop("fc_thermostat", 1.935, 0.6, G + 1.5, 180)
    B.prop("fc_l_max", 1.935, 1.0, G + 1.9, 180)


def things_above(B):
    for u, v in ((-17.6, -10.2), (-14.4, -5.4), (-17.0, 0.0), (-14.6, 5.0), (-10.6, -16.0), (-5.0, -19.6), (1.2, -19.6), (-5.2, 5.2), (4.0, -8.0)):
        B.prop("fc_diffuser", u, v, CEIL, 0)
        B.prop("fc_sprinkler", u + 1.4, v + 0.5, CEIL, 0)
    for u, v in ((-15.8, -9.6), (-16.0, 2.0), (-3.6, -20.6), (-2.5, 5.6), (-10.5, -6.0)):
        B.prop("fc_speaker", u, v, CEIL, 0)
        B.prop("fc_smoke", u - 0.9, v + 0.7, CEIL, 0)
    B.prop("fc_sign_food", -5.6, 7.2, CEIL, 90)              # from the north doors: to the right
    _ = VOID_N, VOID_S, rect, BLACK
