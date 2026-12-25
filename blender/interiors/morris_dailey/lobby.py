"""The entrance: a tiled lobby with two mirrored stairs and the foyer above it. Its size, floors, portal and windows follow the
exterior; everything else here is made up, because no public photo shows these rooms."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, wall
from . import common as C, facts as F
from .hall import DOOR_H, DOOR_W, HALL_DOORS

LO, UP = F.LOBBY, F.UPPER
WAIN = LO + 1.30
TERRA = [("satin", "#9b5d41"), ("satin", "#8c5139")]
STEP = ("satin", "#9b5d41")
RISER = ("satin", "#d8cba8")
X_WALL, X_MID, X_IN = F.LANE, F.LANE + 0.15, 2 * F.LANE + 0.15           # distances from the side wall: lane, divider, lane
X_OUT = X_IN + 0.15
RAIL = 0.95


def build(B):
    m = B.zone("lobby", sees=["hall"], first=True)
    B.on("main")
    floors(B)
    front(B)
    back(B)
    sides(B)
    for sg in (1, -1):
        stair(B, sg)
    entrance(B)
    lamps(B)
    ring = rect(F.L_U0, F.L_V0, F.L_U1, F.L_V1)
    B.room("lobby", "lobby", ring, LO - 0.6, UP - 0.2, name="Lobby", level="main")
    B.room("foyer", "lobby", ring, UP - 0.2, F.F_CEIL + 0.3, name="Upper foyer", level="upper")
    return m


def V(sg, x):
    """v at x metres from the north (+1) or the south (-1) wall."""
    return F.L_V1 - x if sg > 0 else F.L_V0 + x


def floors(B):
    m = B.m
    k = 0.448
    nu, nv = round((F.L_U1 - F.L_U0) / k), round((F.L_V1 - F.L_V0) / k)
    du, dv = (F.L_U1 - F.L_U0) / nu, (F.L_V1 - F.L_V0) / nv
    for i in range(nu):
        for j in range(nv):
            u, v = F.L_U0 + i * du, F.L_V0 + j * dv
            x = min(F.L_V1 - v - dv, v - F.L_V0)
            if x < X_IN - dv and F.LANDING_END < u and u + du < F.FOOT:                 # under the stairs
                continue
            m.flat(rect(u, v, u + du, v + dv), LO, TERRA[(i + j) % 2])
    m.flat(rect(F.L_U1, F.AX - 9, F.U0, F.AX + 9), LO, C.WOOD_D)                       # sills of the hall doors
    m.flat(rect(F.L_U1, F.AX - 9, F.U0, F.AX + 9), UP, C.WOOD_D)
    B.walk("lobby", rect(F.L_U0, F.L_V0, F.U0, F.L_V1), LO)
    # the floor above, open over the two stairs
    parts = [("w", rect(F.L_U0, F.L_V0, F.LANDING_END, F.L_V1)), ("e", rect(F.FOOT, F.L_V0, F.L_U1, F.L_V1)), ("m", rect(F.LANDING_END, V(-1, X_IN), F.FOOT, V(1, X_IN)))]
    for id, r in parts:
        m.flat(r, UP, C.CARPET, grain=(1, 0, 0))
        m.flat(r, F.L_CEIL, C.PLASTER, up=False)
        B.walk("foyer." + id, r if id != "e" else rect(F.FOOT, F.L_V0, F.U0, F.L_V1), UP, feel="carpet")
    for u in (-17.9, -16.4, -14.9, -13.4, -11.9, -10.5):                               # dark beams under it
        a, b = (F.L_V0, F.L_V1) if not (F.LANDING_END - 0.2 < u < F.FOOT + 0.2) else (V(-1, X_IN), V(1, X_IN))
        m.box(u - 0.10, a, F.L_CEIL - 0.24, u + 0.10, b, F.L_CEIL, C.WOOD_D, skip="TSN", grain=(0, 1, 0))
    m.flat(rect(F.L_U0, F.L_V0, F.L_U1, F.L_V1), F.F_CEIL, C.CEILING, up=False)
    h = F.F_CEIL
    C.cornice(m, (F.L_U0, F.L_V0, F.L_U1, F.L_V1), [(0, h - 0.30), (0.05, h - 0.30), (0.05, h - 0.20), (0.16, h - 0.12), (0.16, h - 0.06), (0.28, h - 0.06), (0.28, h)], C.PLASTER)


def front(B):
    """The street wall from inside: portal, two pairs of small windows, five round-headed windows above."""
    m = B.m
    a, b = (F.L_U0, F.L_V0), (F.L_U0, F.L_V1)
    w = C.W(m, a, b)
    S = lambda v: v - F.L_V0
    c, r = S(F.AX), F.S["portal"][2] / 2
    spring = F.S["portal"][4] - r
    lo_gaps = [Gap(S(v) - k / 2, S(v) + k / 2, z0, z1, C.PLASTER) for v, k, z0, z1 in F.S["small"] if F.L_V0 + 0.1 < v < F.L_V1 - 0.1]
    for x0, x1 in ((0.0, c - r), (c + r, w.L)):
        sub = [Gap(g.s0 - x0, g.s1 - x0, g.z0, g.z1, g.jamb) for g in lo_gaps if x0 < g.s0 < x1]
        wall(B, w.p(x0), w.p(x1), LO - 0.4, F.L_CEIL, C.WALL, sub, t=0.25)
    C.arched_wall(w, c - r, c + r, LO, F.L_CEIL, c, r, LO, spring, C.WALL)
    for x0, x1, e in ((0.0, c - r - 0.17, "R"), (c + r + 0.17, w.L, "L")):
        C.panelling(w, x0, x1, LO, WAIN, small=0, ends=e)
    for g in lo_gaps:
        w.quad(g.s0, g.s1, g.z0, g.z1, "glass", 0.24)
        for s0, s1, z0, z1 in ((g.s0, g.s1, g.z0, g.z0 + 0.04), (g.s0, g.s1, g.z1 - 0.04, g.z1), (g.s0, g.s0 + 0.04, g.z0, g.z1), (g.s1 - 0.04, g.s1, g.z0, g.z1), ((g.s0 + g.s1) / 2 - 0.015, (g.s0 + g.s1) / 2 + 0.015, g.z0, g.z1)):
            w.quad(s0, s1, z0, z1, C.FRAME, 0.22)
        B.window(w.at((g.s0 + g.s1) / 2, (g.z0 + g.z1) / 2, -0.05), w.dir(0, 0, -1), g.s1 - g.s0, g.z1 - g.z0, 0.6)
    # above
    five = sorted(F.S["five"])
    cs = [S(v) for v, *_ in five]
    ends = [0.0] + [(p + q) / 2 for p, q in zip(cs, cs[1:])] + [w.L]
    for (v, k, z0, z1), s, x0, x1 in zip(five, cs, ends, ends[1:]):
        q = k / 2
        C.arched_wall(w, x0, x1, UP, F.F_CEIL, s, q, z0, z1 - q, C.WALL, n=10)
        C.arched_reveal(w, s, q, z0, z1 - q, 0.20, C.PLASTER, n=10)
        for bar in ((s - q, s - q + 0.045), (s - 0.02, s + 0.02), (s + q - 0.045, s + q)):
            w.quad(*bar, z0, z1 - q, C.FRAME, 0.17)
        for i in range(4):
            z = z0 + (z1 - q - z0) * i / 3
            w.quad(s - q, s + q, z, z + 0.035, C.FRAME, 0.172)
        w.arc(s, z1 - q, q - 0.045, q, 0, math.pi, 10, 0.17, 0.2, C.FRAME, rims="")
        for t in (0.25, 0.5, 0.75):
            C.ray(w, s, z1 - q, math.pi * t, 0.0, q - 0.04, 0.028, 0.171, C.FRAME)
        C.round_pane(w, s, z0, z1 - q, q, "glass_sky", 0.20, 10)
        w.bar(s - q - 0.08, s + q + 0.08, z0 - 0.06, z0, -0.08, 0.0, C.WOOD, grain=w.dir(1, 0, 0))
        B.window(w.at(s, (z0 + z1) / 2, -0.05), w.dir(0, 0, -1), k, z1 - z0 - 0.15, 0.6)
    C.panelling(w, 0, w.L, UP, UP + 1.05, small=0)
    B.stop(a, b, UP - 0.3, F.F_CEIL)


def entrance(B):
    """The door screen seen from inside, in the place where the exterior has it, and the doors."""
    m = B.m
    w = C.W(m, (F.L_U0, F.L_V0), (F.L_U0, F.L_V1))
    c, r = F.AX - F.L_V0, F.S["portal"][2] / 2
    spring = F.S["portal"][4] - r
    dw, dh = F.S["leaves"]
    hw, d = dw / 2, C.DOOR
    t = LO + dh
    fr = r - 0.12
    w.arc(c, spring, fr, r, 0, math.pi, 18, -0.02, 0.10, d, rims="i")
    w.arc(c, spring, r, r + 0.17, 0, math.pi, 18, -0.05, 0.0, C.WOOD, rims="io")
    for sg in (-1, 1):
        for a, b, o, s in ((fr, r, -0.02, d), (r, r + 0.17, -0.05, C.WOOD), (hw, hw + 0.10, -0.02, d)):
            x0, x1 = sorted((c + sg * a, c + sg * b))
            w.bar(x0, x1, LO, t if a == hw else spring, o, 0.10, s, skip="TB")
        x0, x1 = sorted((c + sg * (hw + 0.10), c + sg * fr))
        w.quad(x0, x1, LO, LO + 0.62, d, 0.02)
        C.panel(w, x0 + 0.06, x1 - 0.06, LO + 0.12, LO + 0.54, d, 0.02)
        w.bar(x0, x1, LO + 0.62, LO + 0.68, 0.0, 0.05, d, skip="LRB")
        w.quad(x0, x1, LO + 0.68, t, "glass_door", 0.035)
        B.stop(w.p(x0 - 0.1), w.p(x1 + 0.1), LO - 0.2, t, clear=True)
    x = math.sqrt(fr ** 2 - (t + 0.12 - spring) ** 2)
    w.bar(c - math.sqrt(fr ** 2 - (t - spring) ** 2), c + math.sqrt(fr ** 2 - (t - spring) ** 2), t, t + 0.12, -0.03, 0.10, d, skip="LR")
    a0 = math.asin((t + 0.12 - spring) / fr)
    arc = [(c + fr * math.cos(a0 + (math.pi - 2 * a0) * i / 12), spring + fr * math.sin(a0 + (math.pi - 2 * a0) * i / 12)) for i in range(13)]
    for i in range(6):                                      # the pane of the fan
        p, q, q2, p2 = arc[i], arc[i + 1], arc[11 - i], arc[12 - i]
        w.poly([p2, p, q] + ([q2] if q2 != q else []), "glass_door", 0.035)
    for deg in (30, 60, 90, 120, 150):
        e = (math.cos(math.radians(deg)), math.sin(math.radians(deg)))
        z = t + 0.12 - spring
        k = -z * e[1] + math.sqrt(fr ** 2 - (z * e[0]) ** 2)
        C.ray(w, c, t + 0.12, math.radians(deg), 0.0 if deg == 90 else 0.05, k, 0.05, 0.01, d)
    B.stop(w.p(c - r), w.p(c + r), t, F.L_CEIL, clear=True)
    for i in range(3):                                      # in nine parts: one strong source this close would blind the cells beside it
        for j in range(3):
            B.window(w.at(c + (i - 1) * 0.95, LO + 0.6 + j * 0.9, -0.06), w.dir(0, 0, -1), 0.9, 0.8, 0.35)
    C.exit_sign(w, c, t + 0.12 + 1.02, -0.05)
    B.door("%s:%d" % (B.id, F.door_numbers()["portal_main"]), "swing", (F.DOOR_U, F.AX - hw), (F.DOOR_U, F.AX + hw), LO, dh, (-1.0, 0.0), "lobby", outside=True, name="Main entrance",
           leaf="md_leaf_glass", source="photo")


def back(B):
    """Toward the hall: the three pairs of doors, the two of the balcony above."""
    m = B.m
    a, b = (F.L_U1, F.L_V1), (F.L_U1, F.L_V0)
    w = C.W(m, a, b)
    S = lambda v: F.L_V1 - v
    h = DOOR_W / 2
    lower = [S(v) for _, v in HALL_DOORS]
    upper = [S(v) for k, v in HALL_DOORS if k != "b"]
    gaps = lambda cs, z: [Gap(x - h, x + h, z, z + DOOR_H) for x in cs]
    wall(B, a, b, LO - 0.4, F.L_CEIL, C.WALL, gaps(lower, LO), reveal=False)
    wall(B, a, b, UP, F.F_CEIL, C.WALL, gaps(upper, UP), reveal=False)
    e = h + 0.13
    for cs, z, top in ((lower, LO, WAIN), (upper, UP, UP + 1.05)):
        cs = sorted(cs)
        xs = [0.0] + [x for q in cs for x in (q - e, q + e)] + [w.L]
        for x0, x1 in zip(xs[::2], xs[1::2]):
            C.panelling(w, x0, x1, z, top, small=0)
        for q in cs:
            C.casing(w, q - h, q + h, z, z + DOOR_H, C.WOOD)
    for v in (F.AX - 2.95, F.AX + 2.95):
        B.prop("md_bench", F.L_U1 - 0.34, v, LO, 180)
    B.prop("md_bench", F.L_U1 - 0.34, F.AX, UP, 180)


def sides(B):
    m = B.m
    for north in (True, False):
        a, b = ((F.L_U0, F.L_V1), (F.L_U1, F.L_V1)) if north else ((F.L_U1, F.L_V0), (F.L_U0, F.L_V0))
        wall(B, a, b, LO - 0.4, F.F_CEIL, C.WALL)
        w = C.W(m, a, b)
        q = lambda u: u - F.L_U0 if north else F.L_U1 - u
        for u0, u1, z, top in ((F.L_U0, F.LANDING_END, LO, WAIN), (F.FOOT, F.L_U1, LO, WAIN), (F.L_U0, F.LANDING_END - 0.15, UP, UP + 1.05), (F.FOOT, F.L_U1, UP, UP + 1.05)):
            x0, x1 = sorted((q(u0), q(u1)))
            C.panelling(w, x0, x1, z, top, small=0)


def stair(B, sg):
    """Two flights side by side with a landing at the front wall's end, built solid, with plastered parapets and wooden caps."""
    m = B.m
    n = F.N_RISERS // 2
    r, t = F.RISER, F.TREAD
    foot, turn, end = F.FOOT, F.LANDING_U, F.LANDING_END
    mid = LO + n * r
    v = lambda x: V(sg, x)
    face = lambda pts, to, surf, **k: C.towards(m, pts, to, surf, **k)
    # steps
    for i in range(n):
        for (x0, x1), u, z, d in (((X_MID, X_IN), foot - i * t, LO + i * r, -1), ((0.0, X_WALL), turn + i * t, mid + i * r, 1)):
            face([(u, v(x0), z), (u, v(x1), z), (u, v(x1), z + r - 0.03), (u, v(x0), z + r - 0.03)], (-d, 0, 0), RISER)
            k = u - d * 0.02
            face([(k, v(x0), z + r - 0.03), (k, v(x1), z + r - 0.03), (k, v(x1), z + r), (k, v(x0), z + r)], (-d, 0, 0), STEP)
            if i < n - 1:
                face([(k, v(x0), z + r), (k, v(x1), z + r), (u + d * t, v(x1), z + r), (u + d * t, v(x0), z + r)], (0, 0, 1), STEP)
    face([(end, v(0), mid), (turn + 0.02, v(0), mid), (turn + 0.02, v(X_IN), mid), (end, v(X_IN), mid)], (0, 0, 1), STEP)
    # parapets: (u0, h0) -> (u1, h1) is the line of the steps, the body goes down to `lo`
    def parapet(u0, h0, u1, h1, x0, x1, lo, faces, caps=(0.0, 0.0)):
        for x, to in ((x0, -sg * -1), (x1, sg * -1)):
            if ("a" if x == x0 else "b") in faces:
                face([(u0, v(x), lo), (u1, v(x), lo), (u1, v(x), h1 + RAIL), (u0, v(x), h0 + RAIL)], (0, to, 0), C.WALL)
        k, z = 0.035, 0.05
        a, b = u0 + caps[0] * (1 if u1 < u0 else -1), u1 + caps[1] * (-1 if u1 < u0 else 1)
        sl = (h1 - h0) / (u1 - u0)
        ha, hb = h0 + RAIL + sl * (a - u0), h1 + RAIL + sl * (b - u1)
        P = lambda u, x, h: (u, v(x), h)
        gr = dict(grain=(1, 0, sl))
        face([P(a, x0 - k, ha + z), P(b, x0 - k, hb + z), P(b, x1 + k, hb + z), P(a, x1 + k, ha + z)], (0, 0, 1), C.WOOD, **gr)
        for x, to in ((x0 - k, sg), (x1 + k, -sg)):
            face([P(a, x, ha), P(b, x, hb), P(b, x, hb + z), P(a, x, ha + z)], (0, to, 0), C.WOOD, **gr)
            y = x0 if x < x0 else x1
            face([P(a, x, ha), P(b, x, hb), P(b, y, hb), P(a, y, ha)], (0, 0, -1), C.WOOD, **gr)
        for u, h, to in ((a, ha, 1 if u1 < u0 else -1), (b, hb, -1 if u1 < u0 else 1)):
            face([P(u, x0 - k, h), P(u, x1 + k, h), P(u, x1 + k, h + z), P(u, x0 - k, h + z)], (to, 0, 0), C.WOOD)

    def ending(u, x0, x1, lo, hi, to):
        face([(u, v(x0), lo), (u, v(x1), lo), (u, v(x1), hi), (u, v(x0), hi)], (to, 0, 0), C.WALL)

    # beside the lower flight and the landing, toward the lobby
    parapet(foot, LO + 0.02, turn, mid, X_IN, X_OUT, LO, "ab", caps=(0.04, 0.0))
    ending(foot, X_IN, X_OUT, LO, LO + 0.02 + RAIL, 1)
    parapet(turn, mid, end, mid, X_IN, X_OUT, LO, "ab", caps=(0.0, 0.15))
    # between the flights
    parapet(turn, mid + 0.02, foot, UP, X_WALL, X_MID, LO, "ab", caps=(0.04, 0.0))
    ending(turn, X_WALL, X_MID, LO, mid + 0.02 + RAIL, -1)
    # west side of the landing, and the closed end under the upper flight
    w = end - 0.15
    face([(w, v(0), LO), (w, v(X_OUT), LO), (w, v(X_OUT), mid + RAIL), (w, v(0), mid + RAIL)], (-1, 0, 0), C.WALL)
    face([(end, v(0), mid), (end, v(X_IN), mid), (end, v(X_IN), mid + RAIL), (end, v(0), mid + RAIL)], (1, 0, 0), C.WALL)
    face([(w, v(X_OUT), LO), (end, v(X_OUT), LO), (end, v(X_OUT), mid + RAIL), (w, v(X_OUT), mid + RAIL)], (0, -sg, 0), C.WALL)
    y0, y1 = sorted((v(0), v(X_IN + 0.0)))
    m.box(w - 0.035, y0, mid + RAIL, end + 0.035, y1, mid + RAIL + 0.05, C.WOOD, grain=(0, 1, 0))
    face([(foot, v(0), LO), (foot, v(X_MID), LO), (foot, v(X_MID), F.L_CEIL), (foot, v(0), F.L_CEIL)], (1, 0, 0), C.WALL)
    k = C.W(m, (foot, v(X_MID) if sg > 0 else v(0)), (foot, v(0) if sg > 0 else v(X_MID)))
    k = C.W(m, (foot, min(v(0), v(X_MID))), (foot, max(v(0), v(X_MID))))
    C.panelling(k, 0, k.L, LO, WAIN, small=0)
    # around the opening in the foyer's floor
    edge = F.L_CEIL
    parapet(foot, UP, end, UP, X_IN, X_OUT, edge, "a", caps=(0.185, 0.185))
    face([(foot, v(X_OUT), UP), (end, v(X_OUT), UP), (end, v(X_OUT), UP + RAIL), (foot, v(X_OUT), UP + RAIL)], (0, -sg, 0), C.WALL)
    for u0, u1, x0, x1 in ((end, end - 0.15, 0.0, X_OUT), (foot, foot + 0.15, X_WALL, X_OUT)):
        to = 1 if u1 < u0 else -1
        face([(u0, v(x0), edge), (u0, v(X_IN), edge), (u0, v(X_IN), UP + RAIL), (u0, v(x0), UP + RAIL)], (to, 0, 0), C.WALL)
        face([(u1, v(x0), UP), (u1, v(x1), UP), (u1, v(x1), UP + RAIL), (u1, v(x0), UP + RAIL)], (-to, 0, 0), C.WALL)
        y0, y1 = sorted((v(x0 - 0.036 if x0 else x0), v(X_IN - 0.035)))
        m.box(min(u0, u1) - 0.035, y0, UP + RAIL, max(u0, u1) + 0.035, y1, UP + RAIL + 0.05, C.WOOD, grain=(0, 1, 0))
    face([(foot, v(X_WALL), UP), (foot + 0.15, v(X_WALL), UP), (foot + 0.15, v(X_WALL), UP + RAIL), (foot, v(X_WALL), UP + RAIL)], (0, sg, 0), C.WALL)
    # a rail along the wall of the upper flight
    C.handrail(m, [(turn, v(0.07), mid + 0.9), (foot, v(0.07), UP + 0.9)], (), 0.9, 0.02, C.BRASS_M)
    # walking
    id = "n" if sg > 0 else "s"
    e = t / 2
    lane = lambda u0, u1, x0, x1: rect(min(u0, u1), min(v(x0), v(x1)), max(u0, u1), max(v(x0), v(x1)))
    B.walk("stair.%s.1" % id, lane(foot + e, turn - e, X_MID, X_IN), slope=(foot + e, v(X_MID), LO, turn - e, v(X_MID), mid), riser=r)
    B.walk("stair.%s.2" % id, lane(end, turn - e, 0.0, X_IN), mid)
    B.walk("stair.%s.3" % id, lane(turn - e, foot + e, 0.0, X_WALL), slope=(turn - e, v(0), mid, foot + e, v(0), UP), riser=r)
    c1, c2 = (X_IN + X_OUT) / 2, (X_WALL + X_MID) / 2
    parts = 6
    for i in range(parts):
        q0, q1 = i / parts, (i + 1) / parts
        ua, ub = foot + (turn - foot) * q0, foot + (turn - foot) * q1
        B.stop((ua, v(c1)), (ub, v(c1)), LO - 0.3, LO + (mid - LO) * q1 + RAIL)
        ua, ub = turn + (foot - turn) * q0, turn + (foot - turn) * q1
        B.stop((ua, v(c2)), (ub, v(c2)), LO - 0.3, mid + (UP - mid) * q1 + RAIL)
    B.stops([(turn, v(c1)), (end - 0.07, v(c1)), (end - 0.07, v(0))], LO - 0.3, mid + RAIL)
    B.stop((foot, v(0)), (foot, v(c2)), LO - 0.3, F.L_CEIL - 0.1)
    B.stops([(foot + 0.07, v(c2)), (foot + 0.07, v(c1)), (end - 0.07, v(c1)), (end - 0.07, v(0))], F.L_CEIL, UP + RAIL)


def lamps(B):
    for u in (-17.2, -14.15, -11.2):
        B.prop("md_lantern_s", u, F.AX, F.L_CEIL)
    for u in (-17.2, -11.2):
        for v in (F.AX - 4.9, F.AX + 4.9):
            B.prop("md_lantern_s", u, v, F.L_CEIL)
    for v in (V(1, 1.5), V(-1, 1.5)):
        B.prop("md_lantern", -14.4, v, F.F_CEIL)
    for u in (-17.2, -14.15, -11.2):
        B.prop("md_lantern_s", u, F.AX, F.F_CEIL)
