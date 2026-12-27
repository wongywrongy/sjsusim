"""The skylit atrium: two board-formed concrete piers, a switchback stair on the outer side of each, galleries on three
levels, the white beam grid under the roof lights. Positions come from two photos solved together (facts.py)."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, bands, downlight, flight, frame_bar, glazing, leaf, pipe_run, plate, railing, slot_light, wall
from . import facts as F, lounge as west_side
from .common import *

LO, G, UP = F.LOWER, F.GROUND, F.UPPER
U0, U1, V0, V1 = F.A_U0, F.A_U1, F.A_V0, F.A_V1
CEIL_L, CEIL_G, CEIL_U = G - 0.30, UP - 0.30, 8.95          # undersides of the slabs over the lower, ground and upper level
W_G, E_G, N_G = 25.50, 45.10, 7.60                         # walls round the galleries, ground level [F][P]
W_L, E_L, N_L, S_L = 27.10, 43.80, 5.90, -20.80             # lower level; north wall 0.9 m further out than drawn, so that the stair fits
W_U, E_U, N_U, S_U = 25.60, 44.45, 7.45, -21.70             # upper level
S_G = -21.90


def build(B):
    B.zone("atrium", sees=["corridor", "north", "link", "upper", "bowling", "coffee"], first=False)
    piers(B)
    for t in (lambda u, v: (u, v), F.turn):
        stairs(B, t)
    lift(B)
    ground(B)
    upper(B)
    lower(B)
    skylight(B)
    furniture(B)
    rooms(B)


# ------------------------------------------------------------------------------------------------- piers, slats, screen
def piers(B):
    m = B.m
    u0, u1, v0, v1 = F.PIER_N
    for t in (lambda u, v: (u, v), F.turn):
        def P(u, v): return t(u, v)
        def side(a, b, lo, hi, s=CONCRETE): m.upright(P(*a), P(*b), lo, hi, s, shift=(a[0] * 1.7, 0.0))
        st = F.PIER_STEP
        for a, b, top in (((u0, v0), (st, v0), F.PIER_TALL), ((st, v0), (u1, v0), F.PIER_LOW), ((u1, v0), (u1, v1), F.PIER_LOW),
                          ((u1, v1), (st, v1), F.PIER_LOW), ((st, v1), (u0, v1), F.PIER_TALL), ((u0, v1), (u0, v0), F.PIER_TALL)):
            side(a, b, LO - 0.02, top)
        side((st, v0), (st, v1), F.PIER_LOW, F.PIER_TALL)
        q = lambda a, b, h: m.face([(*P(a, v0), h), (*P(b, v0), h), (*P(b, v1), h), (*P(a, v1), h)], "cast", grain=(1, 0, 0))
        q(u0, st, F.PIER_TALL)
        q(st, u1, F.PIER_LOW)
        for z in F.JOINTS:                                  # pour joints: a thin dark groove all round
            for a, b, n in (((u0, v0), (u1, v0), (0, -1)), ((u1, v0), (u1, v1), (1, 0)), ((u1, v1), (u0, v1), (0, 1)), ((u0, v1), (u0, v0), (-1, 0))):
                o = lambda p: P(p[0] + n[0] * 0.003, p[1] + n[1] * 0.003)
                m.upright(o(a), o(b), z - 0.008, z + 0.008, ("cast", "#4b4840"))
        B.block([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], LO - 0.3, F.PIER_TALL)
    slats(B)
    # screen on the south pier, conduits below it, room number plate
    yf = -10.10
    B.prop("screen_weather", 36.69, yf + 0.06, -2.0, 90)
    for u in (36.62, 36.70, 36.86):
        m.cyl((u, yf + 0.025, -2.97), (u, yf + 0.025, -1.95), 0.012, "steel", 6)
    m.box(38.95, yf, -2.23, 39.22, yf + 0.006, -2.15, ("satin", "#35626b"), skip="S")
    B.light("panel", (36.69, yf + 0.4, -1.55), 500, 6500)


def slats(B):
    """Dark fins with an orange front that swells and thins in waves, on two steel rails each."""
    m = B.m
    y0 = -10.10
    for lo_u, hi_u, top, n in ((36.60, 39.48, 6.05, 18), (33.90, 36.46, 4.83, 17)):
        for z in (top - 0.03, -0.57):
            m.box(lo_u - 0.04, y0 + 0.02, z - 0.05, hi_u + 0.04, y0 + 0.05, z + 0.05, ("steel", "#8b8f92"), skip="S")
        for i in range(n):
            u = lo_u + (hi_u - lo_u) * i / (n - 1)
            d, w = 0.115, 0.022
            z0, z1 = -0.62, top + 0.03
            k = 14
            for j in range(k):
                a, b = z0 + (z1 - z0) * j / k, z0 + (z1 - z0) * (j + 1) / k
                f = lambda z: 0.030 + 0.050 * (0.5 + 0.5 * math.sin(1.35 * z + 0.75 * u + 1.3 * math.sin(0.6 * z - 0.9 * u)))
                ya, yb = y0 + 0.05 + d - f(a), y0 + 0.05 + d - f(b)
                yo = y0 + 0.05 + d
                for s, sg in ((u + w / 2, 1), (u - w / 2, -1)):
                    q1 = [(s, y0 + 0.05, a), (s, ya, a), (s, yb, b), (s, y0 + 0.05, b)]
                    q2 = [(s, ya, a), (s, yo, a), (s, yo, b), (s, yb, b)]
                    m.face(q1 if sg > 0 else q1[::-1], ("satin", "#26221f"))
                    m.face(q2 if sg > 0 else q2[::-1], ("satin", "#c8741c"))
            m.upright((u + w / 2, yo), (u - w / 2, yo), z0, z1, ("satin", "#b8661a"))


# ------------------------------------------------------------------------------------------------------------ stairs
def stairs(B, t):
    """The north stair, or turned half round the south one. Two storeys, each with a quarter turn at a landing."""
    k, s = ("n", 1) if t(0, 0) == (0, 0) else ("s", -1)
    m, w, tr = B.m, F.STAIR_W, F.TREAD
    (lu0, lu1), (lv0, lv1) = F.LAND_U, F.LAND_V
    bm, lip = 0.13, 0.05
    T = lambda r: [t(*p) for p in r]
    g = lambda u, v, h: (*t(u, v), h)
    for floor_h, hl, n1, n2, over in ((LO, F.LAND_LO, 13, 13, G), (G, F.LAND_HI, 12, 14, UP)):
        r1, r2 = (hl - floor_h) / n1, (over - hl) / n2
        run1, run2 = (n1 - 1) * tr, (n2 - 1) * tr
        lv = "lo" if floor_h == LO else "hi"
        flight(B, "stair.%s.%s.a" % (k, lv), t(F.LANE_A, lv1 + run1), (0, -s), w, floor_h, n1, r1, tr, under=LO if floor_h == LO else None)
        flight(B, "stair.%s.%s.b" % (k, lv), t(lu0, F.LANE_B), (-s, 0), w, hl, n2, r2, tr)
        plate(B, "landing.%s.%s" % (k, lv), T(rect(lu0, lv0, lu1, lv1)), hl, 0.27, ("terrazzo_step", "#cfcab6"))
        b0, b1 = F.LANE_B - w / 2, F.LANE_B + w / 2          # the side beams carry on round the landing
        for r in (rect(lu1 - bm, lv0, lu1, lv1), rect(lu0, lv0, lu1 - bm, b0 + bm), rect(lu0, b1 - bm, lu0 + bm, lv1)):
            q = T(r)
            m.box(*q[0], hl, *q[2], hl + lip, "cast", skip="B")
        ue, uw, vp, vo = lu1 - bm / 2, lu0 + bm / 2, b0 + bm / 2, b1 - bm / 2
        out = [g(ue, lv1 + run1 + tr, floor_h), g(ue, lv1, hl + lip), g(ue, vp, hl + lip), g(lu0 + tr, vp, hl + lip), g(lu0 - run2, vp, over + lip)]
        mid = [g(uw, lv1 + run1 + tr, floor_h), g(uw, lv1, hl + lip), g(uw, vo, hl + lip), g(lu0 - run2, vo, over + lip)]
        railing(B, out, step=1.12, inner=(-0.09, 0.84))
        railing(B, mid, step=1.12, inner=(0.09, 0.84))
        # round metal lamps under both flights
        for (u, v), z in (((F.LANE_A, lv1 + run1 * 0.45), hl - 0.45 * run1 / tr * r1 - 0.36), ((lu0 - 0.9, F.LANE_B), hl + 0.9 / tr * r2 - 0.36)):
            q = t(u, v)
            if z - 0.3 < floor_h + 1.6:
                continue
            m.cyl((*q, z - 0.24), (*q, z + 0.04), 0.20, ("steel", "#8d9092"), 18, caps=True)
            m.cyl((*q, z - 0.245), (*q, z - 0.242), 0.17, "lamp_soft", 18, caps=True)
            B.light("down", (*q, z - 0.3), 1400, 3300)


def heads(h):
    """Where the upper flights arrive: end of the flight along u, on the ground and on the upper floor."""
    return F.LAND_U[0] - ((13 if h == G else 14) - 1) * F.TREAD


def lift(B):
    """The lift shaft in the south-west corner of the void: concrete, its north face clad in panels of red wood."""
    m = B.m
    u0, u1, v0, v1 = F.LIFT
    top = 8.95
    for a, b in (((u1, v0), (u1, v1)), ((u0, v1), (u0, v0))):
        m.upright(a, b, LO, top, CONCRETE)
        B.stop(a, b, LO - 0.3, top)
    w0, w1, up = u0 + 0.43, 33.27, 8.3                      # the 2024 video shows big red panels and only a narrow strip of concrete
    m.upright((u1, v1), (w1, v1), LO, 8.4, CONCRETE)
    m.upright((w0, v1), (u0, v1), LO, 8.4, CONCRETE)
    B.stop((u1, v1), (u0, v1), LO - 0.3, top)
    rows, cols = 16, 3
    for j in range(rows):
        for i in range(cols):
            a, b = w1 + (w0 - w1) * i / cols, w1 + (w0 - w1) * (i + 1) / cols
            z0, z1 = LO + (up - LO) * j / rows, LO + (up - LO) * (j + 1) / rows
            k = i * 5 + j * 3
            m.upright((a - 0.006, v1 + 0.03), (b + 0.006, v1 + 0.03), z0 + 0.007, z1 - 0.007, ("mahogany", ("#ffd2a0", "#f0bf8c", "#ffdcb0")[k % 3]), grain=(1, 0, 0), shift=(k * 0.37 % 1.2, k * 0.61 % 1.2))
    m.upright((w1, v1 + 0.02), (w0, v1 + 0.02), LO, up, ("satin", "#1d1310"))
    # doors on every level, facing the corridor
    for lv, h, ceil in (("lower", LO, CEIL_L), ("ground", G, CEIL_G), ("upper", UP, CEIL_U)):
        c = (30.75, 32.20)
        wall(B, (u0, v0), (u1, v0), h, ceil, CONCRETE, gaps=[Gap(c[0] - u0, c[1] - u0, h, h + 2.15)], t=0.18, stop=False)
        B.stop((u0, v0), (u1, v0), h - 0.3, ceil)
        P = lambda s, o=0.0: (c[0] + s, v0 + o)
        w = c[1] - c[0]
        for a, b, o in ((0, w / 2 - 0.003, 0.12), (w / 2 + 0.003, w, 0.12)):
            m.upright(P(a, o), P(b, o), h, h + 2.15, "steel")
        for a, b in ((-0.12, 0.0), (w, w + 0.12)):
            frame_bar(m, P, a, b, h, h + 2.27, -0.02, 0.0, "steel")
        frame_bar(m, P, 0, w, h + 2.15, h + 2.27, -0.02, 0.0, "steel")
        frame_bar(m, P, w + 0.25, w + 0.37, h + 0.95, h + 1.25, -0.012, 0.0, "steel")
        frame_bar(m, P, w + 0.295, w + 0.325, h + 1.10, h + 1.13, -0.016, -0.010, "lamp_soft")
        B.doors.append(dict(id="lift.%s" % lv, kind="shut", a=[c[0], v0], b=[c[1], v0], h=h, height=2.15, level=lv, outside=None, out=[0, 1], room="lift", name="Lift"))


# ----------------------------------------------------------------------------------------------------- the three rings
def rails_and_edges(B, h, kind):
    """The gallery round the void: raw concrete edges, pieces of floor reaching out to the stairs, glass rails."""
    ground, t = kind == "ground", F.turn
    lv0, b1 = F.LAND_V[0], F.LANE_B + F.STAIR_W / 2
    a0, a1 = F.LAND_U
    foot = F.LAND_V[1] + 11 * F.TREAD                       # first step of the flight that starts on the ground floor
    hd = heads(h)
    S = lambda *p: t(*p)
    west = [(U0, F.LIFT[3]), (U0, lv0)]
    if ground:
        cuts = [west, [(U0, b1), (U0, V1), (a0, V1)], [(a1, V1), (U1, V1), (U1, S(0, lv0)[1])], [(U1, S(0, b1)[1]), (U1, V0), (S(a0, 0)[0], V0)], [(S(a1, 0)[0], V0), (F.LIFT[1], V0)]]
    else:
        cuts = [west, [(U0, b1), (U0, V1), (U1, V1), (U1, S(0, lv0)[1])], [(U1, S(0, b1)[1]), (U1, V0), (F.LIFT[1], V0)]]
    for p in cuts:
        gallery_edge(B, p, h, kind)
    # floor out to the heads of the upper flights
    for k, f, edge in (("n", lambda u, v: (u, v), U0), ("s", t, 2 * F.MID[0] - U1)):
        r = [f(*p) for p in rect(edge, lv0, hd, b1)]
        plate(B, "head.%s.%s" % (k, kind[0]), r, h, 0.34, T_LIGHT, walk=False)
        B.walk("head.%s.%s" % (k, kind[0]), [f(*p) for p in rect(edge - 0.1, lv0, hd + 0.1, b1)], h)
    if ground:                                              # the south flight starts short of the gallery
        q = [t(*p) for p in rect(a0, foot, a1, 2 * F.MID[1] - V0)]
        plate(B, "foot.s", q, h, 0.34, T_LIGHT, walk=False)
        B.walk("foot.s", [t(*p) for p in rect(a0, foot - 0.1, a1, 2 * F.MID[1] - V0 + 0.1)], h)
    # rails: on the curb along the void, straight on the floor on the pieces that reach out
    b, o = h + CURB, 0.09
    curb = lambda pts: railing(B, [(*p, b) for p in pts], top=1.07 - CURB, step=1.22, lo=h - 0.3)
    flat = lambda pts: railing(B, [(*p, h) for p in pts], step=1.22, lo=h - 0.3)
    vo, vp, w = b1 - 0.065, lv0 + 0.06, 0.065
    pier = F.PIER_N[0]
    curb([(U0 - o, F.LIFT[3] + 0.04), (U0 - o, vp)])
    flat([(U0 - o, vp), (pier, vp)])
    curb([(U1 + o, S(0, vp)[1]), (U1 + o, V1 + o), (a1 - w, V1 + o)] if ground else [(U1 + o, S(0, vp)[1]), (U1 + o, V1 + o), (U0 - o, V1 + o), (U0 - o, vo)])
    flat([S(pier, vp), (U1 + o, S(0, vp)[1])])
    flat([(hd, vo), (U0 - o, vo)])
    flat([S(hd, vo), (U1 + o, S(0, vo)[1])])
    if ground:
        curb([(U0 - o, vo), (U0 - o, V1 + o), (a0 + w, V1 + o)])
        flat([(a0 + w, V1 + o), (a0 + w, foot + F.TREAD)])
        flat([(a1 - w, V1 + o), (a1 - w, foot + F.TREAD)])
        curb([(U1 + o, S(0, vo)[1]), (U1 + o, V0 - o), (S(a0 + w, 0)[0], V0 - o)])
        curb([(S(a1 - w, 0)[0], V0 - o), (F.LIFT[1], V0 - o)])
        for u in (a0 + w, a1 - w):
            flat([(S(u, 0)[0], V0 - o), S(u, foot + F.TREAD)])
    else:
        curb([(U1 + o, S(0, vo)[1]), (U1 + o, V0 - o), (F.LIFT[1], V0 - o)])
    # the slit between the pier and the rail along it
    for f in (lambda u, v: (u, v), t):
        B.stop(f(hd, F.LANE_B - F.STAIR_W / 2 + 0.065), f(pier, vp), h - 0.3, h + 1.07, clear=True)


def ground(B):
    B.on("ground")
    m = B.m
    rails_and_edges(B, G, "ground")
    # floors
    terrazzo(B, W_G, V0, U0 - 0.2, V1 + 0.2, G)
    terrazzo(B, U1 + 0.2, V0, E_G, V1 + 0.2, G)
    terrazzo(B, W_G, V1 + 0.2, E_G, N_G, G, across="u", pattern=((3.2, T_LIGHT), (1.6, T_GREY), (4.0, T_LIGHT), (1.0, T_DARK)))
    B.walk("gallery.w.g", rect(W_G - 0.05, V0 - 0.05, U0 - 0.05, N_G), G)
    B.walk("gallery.e.g", rect(U1 + 0.05, V0 - 0.05, E_G + 0.05, N_G), G)
    a0, a1, vf = F.LAND_U[0], F.LAND_U[1], F.LAND_V[1] + 11 * F.TREAD - 0.12      # the stair starts inside the north gallery
    B.walk("gallery.n.g", [(U0 - 0.1, V1 + 0.05), (a0, V1 + 0.05), (a0, vf), (a1, vf), (a1, V1 + 0.05), (U1 + 0.1, V1 + 0.05), (U1 + 0.1, N_G), (U0 - 0.1, N_G)], G)
    # ceilings
    ribs(B, W_G, V0, U0 - 0.55, V1 + 0.55, CEIL_G, across="u")
    ribs(B, U1 + 0.55, V0, E_G, V1 + 0.55, CEIL_G, across="u")
    ribs(B, W_G, V1 + 0.55, E_G, N_G, CEIL_G, across="v")
    ducts(B, CEIL_G)
    # west wall: study rooms behind pale frames, back-painted glass, columns on the bay lines
    s = lambda v: v - V0
    bay_wall(B, (W_G, 1.62), (W_G, V0), G, CEIL_G, [
        (0.0, 2.72, "store", dict(step=1.36, head=3.5, room_paint="#aeb795")),
        (2.72, 4.05, "column"),
        (4.05, 7.9, "teal", dict(yellow=(1.3, 1.95))),
        (7.9, 12.55, "door", dict(at=10.6, w=1.02, room="room18", name="Student services")),
        (12.55, 13.85, "column"),
        (13.85, None, "white")], id="wg", left=True)
    B.prop("poster_stand", W_G + 0.55, -2.0, G, 20, 0)
    # north wall: 13, 14, 15
    bay_wall(B, (E_G, N_G), (28.0, N_G), G, CEIL_G, [
        (0, 1.75, "white"), (1.75, 3.9, "door", dict(w=1.02, room="room15", name="Student organizations")), (3.9, 7.4, "white"), (7.4, 8.7, "teal"),
        (8.7, 12.4, "teal", dict(yellow=(1.4, 2.1))), (12.4, 15.6, "door", dict(w=1.9, room="room14", name="Programs office")), (15.6, None, "white")], id="ng", left=True)
    bay_wall(B, (28.0, N_G), (W_G, N_G), G, CEIL_G, [(0, None, "white")], id="ng2", left=True)
    # east wall: the bookstore's side, back-painted glass
    bay_wall(B, (E_G, V0), (E_G, N_G), G, CEIL_G, [
        (0, 4.6, "teal", dict(yellow=(2.2, 3.9))), (4.6, 5.9, "column"), (5.9, 14.5, "teal", dict(yellow=(5.6, 6.4))), (14.5, 15.8, "column"), (15.8, None, "white")], id="eg", left=True)


def upper(B):
    h = B.on("upper")
    rails_and_edges(B, UP, "upper")
    terrazzo(B, W_U, S_U, U0 - 0.2, N_U, UP, pattern=((3.0, T_LIGHT), (1.2, T_GREY)))
    terrazzo(B, U1 + 0.2, S_U, E_U, N_U, UP, pattern=((3.0, T_LIGHT), (1.2, T_GREY)))
    terrazzo(B, U0 - 0.2, V1 + 0.2, U1 + 0.2, N_U, UP, across="u", pattern=((3.0, T_LIGHT), (1.2, T_GREY)))
    terrazzo(B, U0 - 0.2, S_U, U1 + 0.2, V0 - 0.2, UP, across="u", pattern=((3.0, T_LIGHT), (1.2, T_GREY)))
    B.m.flat(rect(U0 - 0.2, V0 - 0.2, F.LIFT[1], V0), UP, T_LIGHT)
    B.walk("gallery.w.u", rect(W_U - 0.05, S_U - 0.05, U0 - 0.05, N_U), UP)
    B.walk("gallery.e.u", rect(U1 + 0.05, S_U - 0.05, E_U + 0.05, N_U), UP)
    B.walk("gallery.n.u", rect(U0 - 0.1, V1 + 0.05, U1 + 0.1, N_U), UP)
    B.walk("gallery.s.u", rect(U0 - 0.1, S_U - 0.05, U1 + 0.1, V0 - 0.05), UP)
    ribs(B, W_U, S_U, U0, N_U, CEIL_U, 0.5, 1.45, "u")
    ribs(B, U1 + 0.6, S_U, E_U, N_U, CEIL_U, 0.5, 1.45, "u")
    ribs(B, U0, S_U, U1 + 0.6, V0 - 0.1, CEIL_U, 0.5, 1.45, "v")
    ribs(B, U0, F.SKY_SLOPE[1] + 0.15, U1 + 0.6, N_U, CEIL_U, 0.5, 1.45, "v")
    ducts(B, CEIL_U, up=True)
    bay_wall(B, (W_U, N_U), (W_U, S_U), UP, CEIL_U, [
        (0.55, 4.6, "open", dict(head=2.9)), (0, 0.55, "column"), (4.6, 7.76, "white"), (7.76, 9.1, "column"), (9.1, 12.95, "teal", dict(yellow=(1.93, 2.55))),
        (12.95, 17.3, "door", dict(w=1.85, room="meeting2", name="Meeting room")), (17.3, 18.6, "column"), (18.6, 23.9, "white"), (23.9, None, "open", dict(head=2.9))], id="wu", left=True)
    bay_wall(B, (E_U, N_U), (W_U, N_U), UP, CEIL_U, [
        (0, 2.0, "white"), (2.0, 8.6, "teal", dict(yellow=(2.8, 3.5))), (8.6, 9.9, "column"), (9.9, 15.4, "white"), (15.4, 17.6, "door", dict(w=1.9, room="offices.u", name="Offices")), (17.6, None, "white")], id="nu", left=True)
    bay_wall(B, (E_U, S_U), (E_U, N_U), UP, CEIL_U, [
        (0, 0.7, "white"), (0.7, 4.7, "door", dict(w=1.9, room="upper.e", name="Conference rooms", vision=(0.14, 0.9, 1.9))), (4.7, 9.6, "white"), (9.6, 10.9, "column"), (10.9, 15.3, "door", dict(w=1.9, at=14.2, room="suite4", name="Student involvement")), (15.3, 19.4, "teal", dict(yellow=(1.2, 1.9))),
        (19.4, 20.7, "column"), (20.7, None, "white")], id="eu", left=True)
    bay_wall(B, (W_U, S_U), (E_U, S_U), UP, CEIL_U, [
        (0, 2.6, "door", dict(room="stair.s", name="Stairs", vision=(0.14, 0.9, 1.9))), (2.6, 9.3, "white"), (9.3, 10.6, "column"), (10.6, None, "white")], id="su", left=True)
    B.prop("room_sign", 43.0, -8.8, 8.45, 0, 0)


def lower(B):
    h = B.on("lower")
    m = B.m
    x0, x1, xe = 29.30, 39.02, 40.75                        # west rail, east edge of the wood, outer edge of the box
    y0, y1, ye = -16.90, 2.60, -14.05
    (a0, a1), (lv0, lv1) = F.LAND_U, F.LAND_V
    t = F.turn
    s0, s1 = t(a1, 0)[0], t(a0, 0)[0]                       # the south stair along u: 34.27 .. 36.04
    pn, ps = F.PIER_N[3], t(0, F.PIER_N[3])[1]              # faces of the piers on the stair side: -2.38, -10.46
    lounge = -10.10
    g = (1, 0, 0)
    WALKOFF = ("carpet", "#8d9bb2")
    wood = [("wood", (x0, lounge, x1, pn)), ("wood.sw", (x0, F.LIFT[3], 33.83, lounge)), ("wood.ne", (a1 + 0.33, pn, x1, 0.10)), ("nook", (x0, 0.20, 32.73, y1)),
            ("wood.se", (s1 + 0.12, y0, x1, ps)), ("in.se", (x1, y0, xe, ye)), ("in.e", (x1, -4.35, xe, -2.64))]
    mat = [("mat.s", (x0, pn, a0 - 0.12, 0.20)), ("mat.n", (32.73, 0.20, a0 - 0.12, y1))]
    for name, r in wood + mat:
        m.flat(rect(*r), h, "plank" if (name, r) in wood else WALKOFF, grain=g)
        B.walk("atrium." + name, rect(r[0] - 0.06, r[1] - 0.06, r[2] + 0.06, r[3] + 0.06), h, feel="wood" if (name, r) in wood else "carpet")
    # beds of river stones: under both stairs and along the east side
    beds = [(a0, pn, a1 + 0.33, 0.10), (a0, 0.10, x1, y1), (33.95, -12.94, s1, ps), (33.95, F.LIFT[3], s1, -12.94), (F.LIFT[1], y0, s1, F.LIFT[3]), (39.12, ye + 0.05, 40.55, -4.50), (39.12, -2.50, 40.55, y1)]
    for u0, v0, u1, v1 in beds:
        m.flat(rect(u0, v0, u1, v1), h + 0.13, "pebbles")
        stones(m, u0, v0, u1, v1, h + 0.13)
    for u0, v0, u1, v1 in beds[-2:]:                        # concrete curb, higher on the corridor side
        m.box(u1, v0, h, u1 + 0.2, v1, h + 0.5, "cast", skip="B")
        m.box(u0 - 0.1, v0, h, u0, v1, h + 0.16, "cast", skip="B")
        for v in (v0, v1):
            if v < y1:
                m.box(u0, v - 0.08, h, u1, v + 0.08, h + 0.5, "cast", skip="B")
    low = [(a1 + 0.33, pn, a1 + 0.41, 0.02), (a1 + 0.33, 0.02, x1, 0.10), (a1, y1, 40.75, y1 + 0.10), (33.87, F.LIFT[3], 33.95, ps), (F.LIFT[1], y0 - 0.1, s0, y0)]
    for r in low:
        m.box(r[0], r[1], h, r[2], r[3], h + 0.16, "cast", skip="B")
    for r in ((a0 - 0.12, pn, a0, y1), (s1, y0, s1 + 0.12, ps)):                 # a wall to sit on beside the stairs
        m.box(r[0], r[1], h, r[2], r[3], h + 0.44, "cast", skip="B")
        B.stop((r[0], r[1]), (r[0], r[3]), h - 0.3, h + 1.0, clear=True)
        B.stop((r[2], r[1]), (r[2], r[3]), h - 0.3, h + 1.0, clear=True)
    # glass rails
    R = lambda pts, z=h, top=1.07: railing(B, [(*p, z) for p in pts], top=top, step=1.2, lo=h - 0.3)
    R([(x1, -9.72), (x1, -4.43), (40.72, -4.43)])
    R([(40.72, -2.57), (x1, -2.57), (x1, 0.06), (a1 + 0.37, 0.06), (a1 + 0.37, pn + 0.03)])
    R([(40.65, ye + 0.05), (40.65, -4.50)], h + 0.5, 0.57)
    R([(40.65, -2.50), (40.65, y1)], h + 0.5, 0.57)
    R([(40.65, y1 + 0.05), (a1 + 0.05, y1 + 0.05)])
    R([(x0, F.LIFT[3] + 0.03), (x0, -9.85)])
    R([(x0, -8.10), (x0, y1), (32.73, y1), (32.73, 0.20), (30.55, 0.20)])
    R([(33.91, ps - 0.03), (33.91, F.LIFT[3] + 0.02)])
    R([(F.LIFT[1] + 0.02, y0 - 0.05), (s0 - 0.05, y0 - 0.05)])
    R([(s1 + 0.06, y0 - 0.02), (xe, y0 - 0.02)])
    R([(40.72, ye), (x1, ye), (x1, ps - 0.02)])
    B.stop((39.62, ps), (x1, -9.72), h - 0.3, h + 1.07)
    banquette(B)
    # ring floors
    pat = ((2.0, T_LIGHT), (1.7, T_DARK), (2.0, T_LIGHT), (2.4, T_GREY))
    terrazzo(B, xe, S_L, E_L, N_L, h, pattern=pat)
    terrazzo(B, W_L, S_L, x0, N_L, h, pattern=pat)
    terrazzo(B, x0, y1, xe, N_L, h, across="u", pattern=pat)
    terrazzo(B, x0, S_L, xe, V0, h, across="u", pattern=pat)
    m.flat(rect(F.LIFT[1], V0, xe, y0), h, T_LIGHT)
    B.walk("ring.e.l", rect(xe - 0.05, S_L - 0.05, E_L + 0.05, N_L), h)
    B.walk("ring.w.l", rect(W_L - 0.05, S_L - 0.05, x0 + 0.02, N_L), h)
    B.walk("ring.n.l", rect(x0 - 0.05, y1, xe + 0.05, N_L), h)
    B.walk("ring.s.l", rect(x0 - 0.05, S_L - 0.05, xe + 0.05, y0 + 0.02), h)
    ribs(B, W_L, S_L, U0 - 0.55, N_L, CEIL_L, 0.55, 1.22, "u")
    ribs(B, U1 + 0.55, S_L, E_L, N_L, CEIL_L, 0.55, 1.22, "u")
    ribs(B, U0 - 0.55, V1 + 0.55, U1 + 0.55, N_L, CEIL_L, 0.55, 1.22, "v")
    ribs(B, U0 - 0.55, S_L, U1 + 0.55, V0 - 0.55, CEIL_L, 0.55, 1.22, "v")
    ducts(B, CEIL_L, lower=True)
    m.box(36.70, S_L, F.FOOT, E_L, -19.92, CEIL_L, WHITE, skip="SET")                  # under the wall of the open court
    bay_wall(B, (W_L, N_L), (W_L, S_L), h, CEIL_L, [
        (0, 3.1, "white"), (3.1, 6.0, "teal"), (6.0, 7.1, "column"), (7.1, 9.1, "teal", dict(yellow=(0.65, 1.1))), (9.1, 13.9, "white"), (13.9, 16.8, "teal", dict(yellow=(1.42, 2.02))), (16.8, 18.1, "column")], id="wl", left=True)
    west_side.build(B, W_L, S_L, h, CEIL_L)                    # benches, paintings and the recess with the doors to the bowling
    bay_wall(B, (E_L, N_L), (W_L, N_L), h, CEIL_L, [
        (0, 2.6, "white"), (2.6, 5.3, "door", dict(room="wc.l1", name="Restroom")), (5.3, 7.9, "teal", dict(yellow=(0.9, 1.5))), (7.9, 9.2, "column"), (9.2, 12.3, "door", dict(room="wc.l2", name="Restroom")), (12.3, None, "white")], id="nl", left=True)
    bay_wall(B, (E_L, S_L), (E_L, N_L), h, CEIL_L, [
        (0, 4.0, "white"), (4.0, 8.4, "teal"), (8.4, 9.6, "teal", dict(yellow=(0.2, 1.0))), (9.6, 10.9, "column"), (10.9, 13.3, "store", dict(step=1.2, head=2.75, depth=0)), (13.3, 16.2, "open", dict(head=2.75, back=False)), (16.2, 17.4, "store", dict(step=1.2, head=2.75, depth=0)), (17.4, 18.8, "white"), (18.8, 20.1, "column"), (20.1, None, "white")], id="el", left=True)
    bay_wall(B, (W_L, S_L), (E_L, S_L), h, CEIL_L, [
        (west_side.REC[1] - W_L, 7.3, "white"), (7.3, 8.6, "column"), (8.6, None, "white")], id="sl", left=True)


def stones(m, u0, v0, u1, v1, h):
    """River stones on top of the bed's picture: enough real ones to give it depth."""
    import numpy as np
    rng = np.random.default_rng(int(u0 * 100 + v0 * 10))
    n = int((u1 - u0) * (v1 - v0) * 26)
    cols = ["#6e665a", "#8a8071", "#59524a", "#9c9282", "#7a6a57", "#4d4a47", "#a89d8a"]
    for i in range(n):
        r = float(rng.uniform(0.045, 0.09))
        c = (float(rng.uniform(u0 + r, u1 - r)), float(rng.uniform(v0 + r, v1 - r)), h - 0.01)
        a, b, t = r, r * float(rng.uniform(0.62, 0.9)), r * float(rng.uniform(0.42, 0.62))
        w = float(rng.uniform(0, math.pi))
        k = 7
        ring = []
        for j in range(k):
            x = 2 * math.pi * j / k
            x_, y_ = a * math.cos(x), b * math.sin(x)
            ring.append((c[0] + x_ * math.cos(w) - y_ * math.sin(w), c[1] + x_ * math.sin(w) + y_ * math.cos(w)))
        p = [(q[0], q[1], c[2]) for q in ring] + [(c[0] + (q[0] - c[0]) * 0.72, c[1] + (q[1] - c[1]) * 0.72, c[2] + t * 0.8) for q in ring] + [(c[0], c[1], c[2] + t)]
        nn = [((q[0] - c[0]) / a * 0.9, (q[1] - c[1]) / a * 0.9, 0.4) for q in p[:k]] + [((q[0] - c[0]) / a * 0.6, (q[1] - c[1]) / a * 0.6, 0.8) for q in p[k:2 * k]] + [(0, 0, 1)]
        tri = []
        for j in range(k):
            q = (j + 1) % k
            tri += [(j, q, k + q), (j, k + q, k + j), (k + j, k + q, 2 * k)]
        from ..kit.mesh import tint_of
        m.b["solid"].add(p, nn, [(q[0], q[1]) for q in p], [(q[0], q[1]) for q in p], tint_of(("cast", cols[int(rng.integers(len(cols)))])), tri)


def banquette(B):
    """Built-in bench on the south pier: white panel with a pale wood cap, dotted backs, dark seats, seen in both photos."""
    m = B.m
    h = LO
    y0, y1 = -10.10, -9.76
    cap = h + 1.15
    white = ("satin", "#e4dfd6")
    m.box(33.62, y0, h, 39.12, y1, cap - 0.04, white, skip="SB")
    m.box(33.60, y0, cap - 0.04, 39.15, y1 + 0.02, cap, ("oak", "#e2bf96"), grain=(1, 0, 0))
    m.box(39.06, y1, h, 39.12, -9.25, h + 0.72, white, skip="B")
    m.box(39.05, y1, h + 0.72, 39.13, -9.24, h + 0.75, ("oak", "#e2bf96"), grain=(0, 1, 0))
    m.box(33.62, y1, h, 39.12, y1 + 0.012, h + 0.10, ("oak", "#6b4a30"), skip="SB")
    for u0, u1 in ((36.22, 38.30), (33.68, 35.66)):
        m.box(u0, y1, h + 0.12, u1, -9.22, h + 0.36, ("satin", "#4b4844"), skip="S")
        m.box(u0, y1 + 0.03, h + 0.36, u1, -9.18, h + 0.46, ("leather", "#4b4743"), skip="SB")
        m.box(u0, y1, h + 0.0, u1, -9.32, h + 0.12, ("rubber", "#1d1c1b"), skip="STB")
        a, b, c, d = (y1 + 0.13, h + 0.46), (y1 + 0.05, cap - 0.06), (y1, cap - 0.06), (y1, h + 0.46)
        k = 3
        for i in range(k):
            x0, x1 = u0 + (u1 - u0) * i / k + 0.004, u0 + (u1 - u0) * (i + 1) / k - 0.004
            m.face([(x1, a[0], a[1]), (x0, a[0], a[1]), (x0, b[0], b[1]), (x1, b[0], b[1])], "dots")
            m.face([(x1, b[0], b[1]), (x0, b[0], b[1]), (x0, c[0], c[1]), (x1, c[0], c[1])], ("fabric", "#3c3630"))
        for x, sg in ((u0, -1), (u1, 1)):
            q = [(x, a[0], a[1]), (x, b[0], b[1]), (x, c[0], c[1]), (x, d[0], d[1])]
            m.face(q if sg > 0 else q[::-1], ("fabric", "#3c3630"))
        n = 3
        for i in range(n):
            B.spot("banquette.%.0f.%d" % (u0, i), "seat", u0 + (u1 - u0) * (i + 0.5) / n, -9.05, 90, "atrium.l", h, seat=0.46)
    B.block(rect(33.60, y0, 39.13, -9.20), h - 0.2, cap)
    B.prop("bin_grey", 38.68, -9.45, h, 90)


# ---------------------------------------------------------------------------------------------------------- roof light
def skylight(B):
    m = B.m
    z0, z1 = 8.40, 9.30
    w = 0.34
    # deep beams along u, shallower ones across
    vs = [-16.73 + 2.45 * k for k in range(9)]
    us = [U0 + (U1 - U0) * k / 5 for k in range(1, 5)]
    for v in vs:
        a, b = max(V0, v - w / 2), min(F.SKY_SLOPE[0], v + w / 2)
        m.box(U0, a, z0 + 0.05, U1, b, z1, CREAM, skip="TWE", grain=(1, 0, 0))
    for u in us:
        for p, q in zip(vs, vs[1:]):
            m.box(u - 0.15, p + w / 2, z0 + 0.38, u + 0.15, q - w / 2, z1, CREAM, skip="TSN", grain=(0, 1, 0))
    # frame of the opening
    m.box(U1, S_U, z0, U1 + 0.6, N_U, 8.95, CREAM, skip="T", grain=(0, 1, 0))
    m.upright((U1, V1 + 0.1), (U1, V0), 8.95, z1, CREAM)
    m.box(U0 - 0.5, F.LIFT[3], z0, U0, N_U, 8.95, CREAM, skip="T", grain=(0, 1, 0))
    m.upright((U0, V0), (U0, V1 + 0.1), 8.95, z1, CREAM)
    m.box(U0, V0 - 0.45, z0, U1, V0, 8.95, CREAM, skip="T", grain=(1, 0, 0))
    m.upright((U1, V0), (U0, V0), 8.95, z1, CREAM)
    # white shaft up to the saw-tooth lights
    top = F.SKY_LOW
    n0 = F.SKY_SLOPE[0]
    m.upright((U1, V0), (U0, V0), z1, top, "skywell")
    m.upright((U1, n0), (U1, V0), z1, top, "skywell")
    m.upright((U0, V0), (U0, n0), z1, top, "skywell")
    for a, b in F.SKY_TEETH:                                # sloping white lids; the glass stands at the north end of each
        m.face([(U0, a, F.SKY_LOW), (U0, b, F.SKY_HIGH), (U1, b, F.SKY_HIGH), (U1, a, F.SKY_LOW)], "skywell", grain=(0, 1, 0))
        for u, sg in ((U0, 1), (U1, -1)):
            q = [(u, a, F.SKY_LOW), (u, b, F.SKY_LOW), (u, b, F.SKY_HIGH)]
            m.face(q if sg > 0 else q[::-1], "skywell")
        for k in range(9):
            u = U0 + (U1 - U0) * k / 8
            m.box(u - 0.03, b - 0.06, F.SKY_LOW, u + 0.03, b, F.SKY_HIGH, ("satin", "#e9ebea"), skip="TB")
        m.box(U0, b - 0.08, F.SKY_LOW - 0.12, U1, b + 0.12, F.SKY_LOW + 0.04, ("satin", "#e9ebea"))
        m.upright((U1, b - 0.03), (U0, b - 0.03), F.SKY_LOW, F.SKY_HIGH, "glass_sky")
        # daylight reaches the grid as one bright panel per tooth
        B.window(((U0 + U1) / 2, (a + b) / 2, 9.32), (0, 0, -1), 11.0, 4.4, 0.42)
    # sloping glass over the north gallery
    v0, v1, zt, zb = F.SKY_SLOPE
    for k in range(9):
        u = U0 + (U1 - U0) * k / 8
        m.bar((u, v0, zt), (u, v1, zb), 0.06, 0.10, ("satin", "#e9ebea"))
    m.face([(U0, v1, zb), (U0, v0, zt), (U1, v0, zt), (U1, v1, zb)], "glass_sky")
    for u, sg in ((U0, 1), (U1, -1)):
        q = [(u, v0, z1), (u, v1, z1), (u, v0, zt)]
        m.face(q if sg > 0 else q[::-1], "skywell")
    m.box(U0, v1, z0 + 0.1, U1, v1 + 0.15, z1, CREAM, skip="T")
    B.window(((U0 + U1) / 2, 3.75, 9.5), (0, -0.35, -0.94), 11.4, 1.6, 0.6)
    for u in (33.2, 37.0):                                  # small floods on the beams for the evening
        for v in (vs[2], vs[5]):
            m.cyl((u, v, z0 - 0.02), (u, v, z0 + 0.10), 0.07, ("powder", "#1d1e1f"), 12, caps=True)
            m.cyl((u, v, z0 - 0.025), (u, v, z0 - 0.021), 0.055, "lamp", 12, caps=True)
            B.light("down", (u, v, z0 - 0.1), 4200, 3300)


def ducts(B, ceil, up=False, lower=False):
    """Conduits, a cable tray and black speakers under the ribs, as in both photos."""
    m = B.m
    z = ceil - (0.5 if up else 0.55 if lower else 0.42) - 0.05
    pale = ("powder", "#d9d4c6")
    e = E_U if up else E_L if lower else E_G
    w = W_U if up else W_L if lower else W_G
    n = N_U if up else N_L if lower else N_G
    s = S_U + 0.5 if (up or lower) else V0 + 0.2
    for k, r in enumerate((0.022, 0.016, 0.016)):
        o = 0.45 + 0.09 * k
        m.tube([(e - o, s, z), (e - o, n - o, z), (w + o, n - o, z), (w + o, s, z)], r, pale, 6)
    from ..kit.parts import cable_tray
    if not lower:
        cable_tray(B, (e - 1.05, s, z + 0.02), (e - 1.05, n - 0.4, z + 0.02), 0.3, pale)
    m.tube([(e - 0.8, s, z - 0.04), (e - 0.8, n - 1.0, z - 0.04)], 0.032, pale, 8)
    for v in (-13.4, -5.6, 1.2):
        for u in (e - 1.9, w + 1.6):
            m.cyl((u, v, z - 0.55), (u, v, z - 0.30), 0.085, ("powder", "#161718"), 12, r2=0.075, caps=True)
            m.cyl((u, v, z - 0.30), (u, v, z + 0.05), 0.006, ("powder", "#161718"), 5)


# ---------------------------------------------------------------------------------------------------------- furniture
def furniture(B):
    B.on("lower")
    h = LO
    def set4(u, v, item="table_sq", yaws=(0, 180), r=0.62, tint=None, turn=0):
        B.prop(item, u, v, h, turn)
        for y in yaws:
            a = math.radians(y + turn)
            B.prop("chair_mesh", u + math.cos(a) * r, v + math.sin(a) * r, h, y + turn + 180, tint)
    # along the banquette
    for u in (37.62, 36.72, 35.28, 34.42):
        B.prop("table_sq", u, -8.86, h, 0)
        B.prop("chair_mesh", u + 0.02, -8.12, h, 270 + (4 if u < 36 else -5))
    # free standing, as measured
    set4(38.62, -5.45, yaws=(200, 95, 268), r=0.66)
    set4(35.62, -4.85, yaws=(0, 178), r=0.7)
    B.prop("cube_grey", 36.55, -4.15, h, 8)
    B.prop("cube_grey", 34.72, -4.05, h, -4)
    B.prop("table_round", 37.86, -1.98, h, 0)
    for y, r in ((42, 0.92), (128, 0.95), (222, 0.9), (318, 0.94)):
        a = math.radians(y)
        B.prop("chair_mesh", 37.86 + math.cos(a) * r, -1.98 + math.sin(a) * r, h, y + 180 + (6 if y < 200 else -7))
    B.prop("table_round", 32.12, -10.85, h, 0)
    for y in (20, 145, 262):
        a = math.radians(y)
        B.prop("chair_mesh", 32.12 + math.cos(a) * 0.93, -10.85 + math.sin(a) * 0.93, h, y + 180)
    set4(32.55, -6.35, yaws=(0, 180), r=0.68, turn=90)
    set4(32.35, -3.95, yaws=(5, 182), r=0.7)
    # north strip beside the stair
    for v in (0.98, 2.0):
        set4(31.35, v, yaws=(0, 180), r=0.68)
    # south-east corner, under the other stair
    set4(37.5, -15.6, yaws=(0, 180), r=0.68)
    set4(37.5, -13.7, yaws=(0, 180), r=0.68)
    # west and east ring
    B.prop("table_sq", 43.0, -18.9, h, 0)
    B.prop("chair_mesh", 42.32, -18.9, h, 0)
    B.prop("chair_mesh", 43.0, -18.22, h, 270)
    B.prop("bin_grey", 43.35, -12.95, h, 180)
    B.on("ground")
    B.prop("lounge_round", 26.35, 5.9, G, -40, 1)
    B.prop("lounge_round", 26.4, 4.35, G, 25, 1)
    B.prop("table_low", 27.35, 5.2, G, 0)
    B.prop("bin_grey", 44.6, 6.9, G, 180)
    B.prop("lounge_round", 43.9, 5.2, G, 180, 0)
    B.prop("lounge_round", 43.9, 3.6, G, 170, 0)
    B.prop("exit_sign", 43.4, -13.4, CEIL_G - 0.42, 90)
    B.on("upper")
    B.prop("lounge_round", 26.4, -8.0, UP, 0, 1)
    B.prop("lounge_round", 26.4, -6.4, UP, 10, 1)
    B.prop("table_low", 27.3, -7.2, UP, 0)
    B.prop("poster_stand", 27.9, 5.9, UP, 200, 1)


def rooms(B):
    B.on("lower")
    void = rect(U0, V0, U1, F.SKY_SLOPE[1])
    B.room("atrium", "atrium", void, G, 9.3, "Atrium", level="ground")
    B.room("atrium.l", "lounge", rect(29.3, -16.9, 40.75, 2.6), LO, G, "Atrium lounge", level="lower", seats=40)
    B.room("ring.l", "corridor", rect(W_L, S_L, E_L, N_L), LO, CEIL_L, "Lower level", level="lower")
    B.room("gallery.g", "corridor", rect(W_G, V0, E_G, N_G), G, CEIL_G, "Atrium gallery", level="ground")
    B.room("gallery.u", "corridor", rect(W_U, S_U, E_U, N_U), UP, CEIL_U, "Atrium gallery, upper level", level="upper")
