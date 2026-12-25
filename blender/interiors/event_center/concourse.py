"""The upper level: entrances at the two west corners with the food stands, the foyer behind the west stand, the long open arms. One half."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, along, door_shut, frame_bar, wall
from . import facts as F
from .half import turn
from .bowl import number
from .lower import WAY
from .look import *

UP, CEIL = F.UP, F.CEIL
BASE = (TILE, 0.30, 0.02)
SOFFIT = 9.30                               # over the outer strip of the arms
INNER = F.S_BACK - F.WALL_T                 # face of the bowl's wall on this side
W_INNER = F.W_BACK - F.WALL_T
ENTRY = [(F.OUTER[i], F.OUTER[i + 1]) for i in range(10, 20, 2)]       # walls that hold the five pairs of doors, from the south


def doors(H):
    """Numbers of the five outside doors of this corner, from the south."""
    return [F.DOORS[n] for n in ((16, 15, 14, 13, 12) if H.north else (11, 10, 9, 8, 7))]


def outer_walls(H):
    """Walls round the outside, entrances and exits included."""
    path = F.OUTER
    for i, (a, b) in enumerate(zip(path, path[1:])):
        if i in (0, 6):
            H.zone("conc_@e" if i == 0 else "conc_@w")
        top = SOFFIT if a[1] == b[1] == -33.72 else CEIL
        if a[1] == b[1] == -33.72:
            long_wall(H)
            continue
        gaps = []
        if (a, b) in ENTRY:
            d = doors(H)[ENTRY.index((a, b))]
            lo, hi = sorted((d["a"][1], d["b"][1]))
            if H.north:
                lo, hi = 1.7 - hi, 1.7 - lo
            gaps = [Gap(lo - a[1], hi - a[1], UP, UP + d["height"], jamb=("satin", "#dcdad2"))]
            # the wall is seen from inside, right of a -> b: a is its southern end
            wall(H, a, b, UP, top, CREAM, gaps, t=0.2, base=BASE)
            entry_door(H, d, a, lo, hi)
        elif i == 1:                                        # the way out to the east stairs: exit only, the outside model draws the leaves' other side
            wall(H, a, b, UP, top, CREAM, [Gap(0.29, 1.95, UP, UP + 2.08), Gap(2.13, 3.79, UP, UP + 2.08)], t=0.2, base=BASE)
            for k, (s0, s1) in enumerate(((0.29, 1.95), (2.13, 3.79))):
                door_shut(H, "@.exit.%d" % (k + 1), (a[0], a[1] - s0), (a[0], a[1] - s1), UP, 2.08, "@.arm.e", name="Exit", surf=("satin", "#8d8674"), t=0.2)
            H.prop("exit_sign", a[0] - 0.12, a[1] - 2.04, UP + 2.75, 180)
        elif b == (-25.5, F.AXIS):
            foyer_wall(H, a, b, top)
        else:
            wall(H, a, b, UP, top, CREAM, t=0.2, base=BASE)
    H.stop((58.0, -20.4), (58.0, -28.9), UP - 0.4, CEIL)


def entry_door(H, d, a, lo, hi):
    A, B = (d["a"], d["b"])
    H.B.door(d["id"], "swing", A, B, d["h"], d["height"], d["out"], H.id("@.entry"), outside=True, name="Concourse entrance", leaf="ec_leaf",
             zone=H.id("conc_@w"), level="concourse", source="nav")
    u = d["a"][0]
    m = H.m
    white = ("satin", "#dcdad2")
    mid = (lo + hi) / 2
    for v in (lo, hi - 0.05):
        m.box(u - 0.02, v, UP, u + 0.10, v + 0.05, UP + d["height"], white, skip="B")
    m.box(u - 0.02, lo, UP + d["height"] - 0.05, u + 0.10, hi, UP + d["height"], white, skip="T")
    m.flat(rect(u - 0.05, lo, u + 0.25, hi), UP + 0.006, ("alu", "#8f9294"))
    H.prop("exit_sign", a[0] + 0.12, mid, UP + 2.72, 0)
    m.flat(rect(a[0] + 0.35, mid - 0.95, a[0] + 2.6, mid + 0.95), UP + 0.012, ("carpet", "#4a63a8"))


def foyer_wall(H, a, b, top):
    """West side of the foyer: the restrooms' closed doors, a number of white fields."""
    d = [(1.2, 2.15), (4.3, 5.25)]
    wall(H, a, b, UP, top, CREAM, [Gap(s0, s1, UP, UP + 2.1) for s0, s1 in d], t=0.2, base=BASE)
    for k, (s0, s1) in enumerate(d):
        door_shut(H, "@.wc.%d" % (k + 1), (a[0], a[1] + s0), (a[0], a[1] + s1), UP, 2.1, "@.foyer", name="Restroom", surf=("satin", "#6d7480"), t=0.2)
        H.prop("plate_wc", a[0], a[1] + s0 - 0.35, UP + 1.55, 0)
    H.text((a[0], a[1] + 0.9), (a[0], a[1] + 5.6), UP + 2.45, 0.22, "RESTROOMS", LEAD)
    H.prop("bin_grey", a[0] + 0.3, a[1] + 3.2, UP, 0)


def long_wall(H):
    """The outer wall of the arm: slatted cream fields between piers, lit from above. This is the bright band behind the last rows."""
    v = -33.72
    u0, u1 = -18.75, 54.9
    piers = [-13.9 + 9.7 * i for i in range(8)]
    for zone, a, b in (("conc_@e", F.CUT, u1), ("conc_@w", u0, F.CUT)):
        H.zone(zone)
        m = H.m
        m.upright((b, v), (a, v), UP, SOFFIT, SLAT)
        H.stop((b, v), (a, v), UP - 0.4, SOFFIT + 0.2)
        m.upright((b, v + 0.05), (a, v + 0.05), UP, UP + 0.30, TILE)
        m.face([(b, v + 0.05, UP + 0.30), (a, v + 0.05, UP + 0.30), (a, v, UP + 0.30), (b, v, UP + 0.30)], TILE)
        n = int((b - a) / 0.32)
        for i in range(n):
            s = a + (b - a) * (i + 0.5) / n
            if any(abs(s - p) < 0.62 for p in piers):
                continue
            m.box(s - 0.075, v, UP + 0.34, s + 0.075, v + 0.035, SOFFIT, SLAT, skip="SBT")
        for p in piers:
            if a < p < b:
                m.box(p - 0.46, v, UP, p + 0.46, v + 0.55, SOFFIT, CREAM_L, skip="SBT")
                m.box(p - 0.48, v, UP, p + 0.48, v + 0.57, UP + 0.30, TILE, skip="SB")
                H.block(rect(p - 0.46, v, p + 0.46, v + 0.55), UP - 0.1, SOFFIT)
        # soffit with a line of light, the blue beam in front of it, the black slope above
        w0, w1 = max(a, F.S_U0 - 0.2), min(b, F.S_U1)
        s0 = F.SLOPE[0][0]
        m.flat(rect(w0, v, w1, s0), SOFFIT, CREAM_L, up=False)
        m.flat(rect(w0, v + 0.10, w1, v + 0.26), SOFFIT - 0.01, "lamp_soft", up=False)
        m.box(w0, s0 - 0.05, 9.0, w1, s0 + 0.35, 9.55, BLUE, skip="EW")
        P = lambda u, x: (u, x, F.slope_h(x))
        turn(m, [P(w0, s0), P(w1, s0), P(w1, F.S_BACK), P(w0, F.S_BACK)], (0, 0, -1), DECK)
        for i in range(int((w1 - w0) / 3.1)):
            u = w0 + 1.55 + 3.1 * i
            H.light("down", (u, v + 0.75, SOFFIT - 0.12), 7500, 3600)
        for u in F.TRUSSES:                                 # blue struts behind the pylons
            if w0 < u < w1 and F.OPEN[0] - 1 < u < F.OPEN[1] + 1:
                m.bar((u, s0 + 0.2, 9.6), (u, F.S_BACK - 1.1, 12.9), 0.30, 0.35, BLUE, caps=False)


def bowl_walls(H):
    """This side of the walls towards the bowl, with doorways at the heads of the aisles."""
    H.zone("conc_@w")
    a, b = (W_INNER, F.AXIS), (W_INNER, F.W_V - F.WALL_T)
    g = [Gap(a[1] - hi, a[1] - lo, UP, UP + 2.2) for lo, hi in F.W_AISLES]
    wall(H, a, b, UP, CEIL, CREAM, g, t=F.WALL_T, base=BASE)
    H.stop((F.W_BACK, F.W_V), (F.W_BACK, F.W_AISLES[1][0]), UP - 0.4, F.DECK)
    H.stop((F.W_BACK, F.W_AISLES[1][1]), (F.W_BACK, F.W_AISLES[0][0]), UP - 0.4, F.DECK)
    H.stop((F.W_BACK, F.W_AISLES[0][1]), (F.W_BACK, F.AXIS), UP - 0.4, F.DECK)
    for lo, hi in F.W_AISLES:                               # above the doorways, for the light
        H.stop((F.W_BACK, lo), (F.W_BACK, hi), UP + 2.2, F.DECK)
    for no, v in ((9, -7.1), *(() if H.north else ((10, F.AXIS),))):
        number(H, (W_INNER, v + 0.4), (W_INNER, v - 0.4), UP + 2.35, no, 0.5)
    for zone, u0, u1, no in (("conc_@w", F.S_U0, F.OPEN[0], 7), ("conc_@e", F.OPEN[1], F.S_U1 + 0.25, 1)):
        H.zone(zone)
        gaps = [(c - F.AISLE / 2, c + F.AISLE / 2) for c in F.S_AISLES if u0 < c < u1]
        top = F.slope_h(INNER)
        wall(H, (u0, INNER), (u1, INNER), UP, top, CREAM, [Gap(p - u0, q - u0, UP, UP + 2.2) for p, q in gaps], t=F.WALL_T, base=BASE)
        x = u0
        for p, q in [*gaps, (u1, u1)]:
            H.stop((x, F.S_BACK), (p, F.S_BACK), UP - 0.4, top)
            if q > p:
                H.stop((p, F.S_BACK), (q, F.S_BACK), UP + 2.2, top)
            x = q
        for p, q in gaps:
            H.text(((p + q) / 2 - 1, INNER), ((p + q) / 2 + 1, INNER), UP + 2.45, 0.24, "%d - %d" % ((20 - no, 19 - no) if H.north and no == 1 else (13, 14) if H.north else (no, no - 1) if no == 7 else (2, 1)), LEAD)
        m = H.m
        for e, to in ((u0, -1), (u1, 1)):                   # ends of the wall
            if e in F.OPEN:
                turn(m, [(e, INNER, UP), (e, F.S_BACK, UP), (e, F.S_BACK, top), (e, INNER, top)], (to, 0, 0), CREAM)


def stand(H):
    """The food stand between the entrance and the arm: a cut-out in a slanting wall, shutters half down, counters, blank menus."""
    m = H.m
    a, b = F.STAND
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    s0, s1, z0, z1 = 2.2, L - 2.6, UP + 1.02, UP + 2.55
    wall(H, a, b, UP, CEIL, CREAM_L, [Gap(s0, s1, UP, z1)], t=0.2, base=BASE)
    H.stop(P(s0), P(s1), UP - 0.1, z0 + 0.1, clear=True)
    H.stop(P(s0, 2.4), P(s1, 2.4), UP, CEIL)
    H.stop(P(s0, 0.2), P(s0, 2.4), UP, CEIL)
    H.stop(P(s1, 0.2), P(s1, 2.4), UP, CEIL)
    # the counter across the opening
    frame_bar(m, P, s0, s1, UP, z0 - 0.05, 0.02, 0.45, CREAM_L)
    frame_bar(m, P, s0, s1, UP + 0.62, UP + 0.86, 0.005, 0.02, BLUE)
    frame_bar(m, P, s0 - 0.05, s1 + 0.05, z0 - 0.05, z0, -0.14, 0.75, ("laminate", "#33406e"))
    mid = s0 + (s1 - s0) * 0.62
    frame_bar(m, P, mid, s1, z0, z1, 0.10, 0.16, ("alu", "#b7b3a6"))       # shutters down on one side
    for i in range(16):
        z = z0 + (z1 - z0) * i / 16
        frame_bar(m, P, mid, s1, z, z + 0.012, 0.09, 0.10, ("alu", "#8f8b80"))
    H.stop(P(mid, 0.1), P(s1, 0.1), z0, z1)
    # behind it: a small lit kitchen
    c = [P(s0, 0.2), P(s1, 0.2), P(s1, 2.4), P(s0, 2.4)]
    m.flat(c, UP, ("tile", "#8d8a82"))
    m.flat(c, UP + 2.75, ("gypsum", "#efece2"), up=False)
    for p, q in ((c[3], c[2]), (c[2], c[1]), (c[0], c[3])):
        mm = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        cc = P((s0 + s1) / 2, 1.3)
        turn(m, [(*p, UP), (*q, UP), (*q, UP + 2.75), (*p, UP + 2.75)], (cc[0] - mm[0], cc[1] - mm[1], 0), CREAM_L)
    turn(m, [(*P(s0, 0.2), z1), (*P(s1, 0.2), z1), (*P(s1, 0.2), UP + 2.75), (*P(s0, 0.2), UP + 2.75)], (n[0], n[1], 0), CREAM_L)
    yaw = math.degrees(math.atan2(-n[1], -n[0]))
    for i, s in enumerate((s0 + 1.1, s0 + 2.9, s0 + 4.7)):
        H.prop("menu_%d" % (i + 1), *P(s, 2.33), UP + 1.62, yaw)
    frame_bar(m, P, s0 + 0.3, mid, UP, UP + 0.9, 1.75, 2.38, ("steel", "#b9bcbd"))
    H.room("@.stand", "shop", c, UP, UP + 2.75, name="Food stand")
    H.light("down", (*P(s0 + 1.8, 1.2), UP + 2.7), 3200, 3900)
    H.light("down", (*P(s0 + 4.6, 1.2), UP + 2.7), 3200, 3900)
    for i, s in enumerate((s0 + 1.3, s0 + 3.6)):            # places to order and to queue
        q = P(s, -0.62)
        H.spot("@.order.%d" % i, "order", *q, yaw + 180, "@.entry", UP)
        for j in range(1, 5):
            w = P(s, -0.62 - 0.75 * j)
            H.spot("@.order.%d.%d" % (i, j), "queue", *w, yaw + 180, "@.entry", UP, of="@.order.%d" % i, n=j)
    words = ["SECTIONS 13-19", "SECTIONS 8-12"] if H.north else ["SECTIONS 8-19", "SECTIONS 1-7"]
    z = UP + 2.78
    halves = ((P(0.2), P(L * 0.52)), (P(L * 0.52), P(L - 0.2)))
    if H.north:                                             # seen from the doors, left and right are swapped
        halves = halves[::-1]
    for w, (p, q) in zip(words, halves):
        H.text(p, q, z, 0.30, w, LEAD)
    for s, sg in ((0.55, -1), (L - 0.55, 1)):               # arrows at the outer ends
        A = lambda x, y: (*P(s + sg * x, -0.012), z + 0.15 + y)
        turn(m, [A(-0.30, -0.035), A(0.10, -0.035), A(0.10, 0.035), A(-0.30, 0.035)], (-n[0], -n[1], 0), LEAD)
        turn(m, [A(0.08, -0.13), A(0.34, 0), A(0.08, 0.13)], (-n[0], -n[1], 0), LEAD)
    # wall from the stand to the arm and to the foyer
    wall(H, b, (F.S_U0, INNER), UP, CEIL, CREAM, t=0.2, base=BASE)
    wall(H, (W_INNER, F.W_V - F.WALL_T), a, UP, CEIL, CREAM, t=0.2, base=BASE)


def floors(H):
    """Floor, ceilings, air."""
    m = H.zone("conc_@w")
    o = F.OUTER
    south = o[6:]                                           # from the south-west corner of the arm round to the axis
    inner = [(W_INNER, F.AXIS), (W_INNER, F.W_V - F.WALL_T), F.STAND[0], F.STAND[1], (F.S_U0, INNER), (F.S_U0, F.S_BACK)]
    west = [(F.CUT, -33.72), *south, *inner, (F.CUT, F.S_BACK)]
    m.flat(west, UP, BROWN)
    for lo, hi in F.W_AISLES:
        m.flat(rect(W_INNER, lo, F.W_BACK, hi), UP, BROWN)
    H.walk("@.up.w", [(F.CUT + 0.05, -33.8), *[(u - 0.12, v - (0.1 if u > -20 else 0)) for u, v in south[:-1]], (-25.6, F.AXIS + 0.05), (F.W_BACK - 0.0, F.AXIS + 0.05), (F.W_BACK - 0.0, F.W_V - 0.2),
                      F.STAND[0], F.STAND[1], (F.S_U0, F.S_BACK), (F.CUT + 0.05, F.S_BACK)], UP)
    # flat ceiling west of the arm, with panels of light
    ceil = [*south, (W_INNER, F.AXIS), (W_INNER, F.W_V - F.WALL_T), F.STAND[0], F.STAND[1], (F.S_U0 - 0.2, INNER), (F.S_U0 - 0.2, -33.72)]
    m.flat(ceil, CEIL, ACOUSTIC, up=False)
    turn(m, [(F.S_U0 - 0.2, -33.72, CEIL - 0.05), (F.S_U0 - 0.2, F.S_BACK, CEIL - 0.05), (F.S_U0 - 0.2, F.S_BACK, F.slope_h(F.S_BACK)), (F.S_U0 - 0.2, F.SLOPE[0][0], F.SLOPE[0][1])], (1, 0, 0), CREAM)
    lamps = [(-29.6, -15.2), (-26.0, -14.4), (-30.3, -17.4), (-27.2, -17.6), (-24.0, -17.4), (-27.4, -20.2), (-24.4, -20.4), (-21.4, -20.4), (-24.6, -23.0), (-21.4, -23.4), (-18.2, -23.4),
             (-21.6, -26.2), (-18.4, -26.4), (-15.2, -26.2), (-18.2, -29.4), (-15.0, -29.4), (-11.8, -29.2), (-15.0, -32.2), (-11.8, -32.2), (-24.1, -11.4), (-24.1, -8.2), (-24.1, -5.0), (-24.1, -1.8)]
    for u, v in lamps:
        w = 0.58 if u > -24.0 or v < -12 else 0.45
        m.box(u - w - 0.03, v - 0.33, CEIL - 0.02, u + w + 0.03, v + 0.33, CEIL, ("satin", "#f0eee6"), skip="T")
        m.flat(rect(u - w, v - 0.29, u + w, v + 0.29), CEIL - 0.024, "lamp_soft", up=False)
        H.light("panel", (u, v, CEIL - 0.08), 4600, 3500)
    # rooms
    H.room("@.entry", "lobby", [(F.S_U0 - 0.2, -33.72), *o[6:23], (W_INNER, -12.4), (W_INNER, F.W_V - F.WALL_T), F.STAND[0], F.STAND[1], (F.S_U0 - 0.2, INNER)], UP, CEIL, name="Concourse entrance")
    H.room("@.foyer", "corridor", [(W_INNER, -12.4), *o[22:], (W_INNER, F.AXIS)], UP, CEIL, name="West foyer")
    arm = lambda u0, u1: [(u0, -33.72), (u1, -33.72), (u1, F.S_BACK), (u0, F.S_BACK)]
    H.room("@.arm.w", "corridor", arm(F.S_U0 - 0.2, F.CUT), UP, 12.4, name="Concourse")
    # the east part
    m = H.zone("conc_@e")
    e = o[:6]
    m.flat([(F.CUT, -33.72), (54.9, -33.72), *e[4:0:-1], (49.25, -20.6), (49.25, F.S_BACK), (F.CUT, F.S_BACK)], UP, BROWN)
    H.walk("@.up.e", [(F.CUT, -33.8), (55.0, -33.8), (55.0, -28.2), (56.3, -28.2), (57.75, -25.9), (57.75, -20.5), (49.2, -20.5), (49.2, F.S_BACK), (F.CUT, F.S_BACK)], UP)
    m.flat([(F.S_U1, -33.72), (54.9, -33.72), *e[4:0:-1], (49.25, -20.6), (49.25, INNER), (F.S_U1, INNER)], CEIL - 0.1, ACOUSTIC, up=False)
    turn(m, [(F.S_U1, -33.72, CEIL - 0.1), (F.S_U1, F.S_BACK, CEIL - 0.1), (F.S_U1, F.S_BACK, F.slope_h(F.S_BACK)), (F.S_U1, F.SLOPE[0][0], F.SLOPE[0][1])], (-1, 0, 0), CREAM)
    wall(H, (49.25, INNER), (49.25, -20.6), UP, CEIL, CREAM, t=0.2, base=BASE)
    for u, v in ((50.6, -31.8), (53.4, -31.8), (50.6, -29.0), (53.0, -26.4), (55.6, -26.0), (51.0, -23.6), (54.0, -23.2)):
        m.box(u - 0.61, v - 0.33, CEIL - 0.12, u + 0.61, v + 0.33, CEIL - 0.1, ("satin", "#f0eee6"), skip="T")
        m.flat(rect(u - 0.58, v - 0.29, u + 0.58, v + 0.29), CEIL - 0.124, "lamp_soft", up=False)
        H.light("panel", (u, v, CEIL - 0.18), 4600, 3500)
    H.room("@.arm.e", "corridor", [(F.CUT, -33.72), (54.9, -33.72), *e[4:0:-1], (49.25, -20.6), (49.25, F.S_BACK), (F.CUT, F.S_BACK)], UP, 12.4, name="Concourse")


def furnish(H):
    H.zone("conc_@w")
    # behind the doors: ways through for the bags, folding tables, bins
    for i, (u, v) in enumerate(((-30.4, -15.6), (-27.7, -18.4), (-25.2, -20.9), (-22.7, -23.3), (-20.3, -25.8))):
        if i % 2 == 0:
            H.prop("ec_gate", u + 0.6, v - 1.3, UP, 0)
        else:
            H.prop("ec_table", u + 0.9, v + 0.1, UP, 45)
    H.prop("bin_grey", -30.5, -14.2, UP, 270)
    H.prop("bin_grey", -21.2, -29.2, UP, 45)
    H.prop("bin_grey", -8.6, -33.2, UP, 90)
    H.prop("bin_grey", 6.9, -33.2, UP, 90)
    for u in (-3.2, 11.6):
        H.prop("ec_drink", u, -33.52, UP, 90)
    H.zone("conc_@e")
    H.prop("bin_grey", 26.3, -33.2, UP, 90)
    H.prop("bin_grey", 45.7, -33.2, UP, 90)
    H.prop("ec_drink", 31.0, -33.52, UP, 90)
    H.prop("bin_grey", 51.6, -21.0, UP, 270)


def outside(H):
    """What the building does to somebody outdoors: its walls down to the ground, the ground under the overhanging arms. The terraces are in structures.json."""
    base = [F.ground(u, v if not H.north else 1.7 - v) for u, v in ((-15.5, -32.5), (-15.5, -30.5), (0, -32), (20, -32), (40, -32), (58.5, -32.5), (58.5, -30.5))]
    w, e = sum(base[:2]) / 2, sum(base[5:]) / 2
    H.walk("@.under", [(-16.3 if not H.north else -19.2, -36.5), (60.5, -36.5), (60.5, -28.9), (-16.3 if not H.north else -19.2, -28.9)], slope=(-15.5, -32, w, 58.5, -32, e))


def shell(B):
    """The building's outer ring from outside_model/dims.json, with gaps at the doors that open."""
    ring = [tuple(p) for p in next(b for b in F.OUT["outdoors"]["blocks"] if b["id"] == "arena and concourse")["ring"]]
    open_ = [F.DOORS[n] for n in range(7, 17)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        low = all(p[0] > -19.2 and p[0] < 59.4 and (p[1] < -28 or p[1] > 28) for p in (a, b))
        d = next((d for d in open_ if a[0] == b[0] == d["a"][0] and min(a[1], b[1]) < (d["a"][1] + d["b"][1]) / 2 < max(a[1], b[1])), None)
        if d is None and a[0] == b[0] == -36.61:                 # the passage from the lobby goes through below
            v0, v1 = sorted((a[1], b[1]))
            for p, q, lo in ((v0, WAY[0], -1.1), (*WAY, 3.0), (WAY[1], v1, -1.1)):
                B.stop((a[0], p), (a[0], q), lo, 18.7)
            continue
        if d is None:
            B.stop(a, b, -1.1, 5.9 if low else 18.7)
            continue
        lo, hi = sorted((d["a"][1], d["b"][1]))
        v0, v1 = sorted((a[1], b[1]))
        u = a[0]
        B.stop((u, v0), (u, lo), -1.1, 11)
        B.stop((u, hi), (u, v1), -1.1, 11)
        B.stop((u, lo), (u, hi), -1.1, UP - 0.1)
        B.stop((u, lo), (u, hi), UP + d["height"], 11)


def build(H):
    H.on("concourse")
    floors(H)
    outer_walls(H)
    bowl_walls(H)
    H.zone("conc_@w")
    stand(H)
    furnish(H)
    outside(H)
    H.flush()

