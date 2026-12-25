"""The atrium: the well between the slabs with its floor edges, the glass roof, the stacked escalators, and the lift wall behind
them. Read off three public photos by eye; the well's size and the roof come from the exterior model (lidar)."""
import math

from ..kit.mesh import rect
from ..kit.parts import along, frame_bar, wall
from . import common as C, facts as F
from .common import STEEL, WHITE

SW, NE, W, E, M = F.SW, F.NE, F.VOID_W, F.VOID_E, F.VOID_M
COL_A = 5.5                              # the middle columns: west of them bands on both sides, east of them the escalators


def void(lv):
    """The well's outline in the slab of a floor."""
    return rect(W if lv in "234" else M, SW, E, NE)


def esc_opening(lv):
    """The hole in a floor's slab above the escalators that arrive there. None where none do."""
    for lo, hi in F.ESC:
        if hi == lv:
            rise = F.H[hi] - F.H[lo]
            ub = F.ESC_TOP - C.FLAT
            ua = ub - rise / C.TAN
            u = ua + (rise - F.SLAB - 2.15) / C.TAN         # from here on a head would touch the slab
            return rect(u, NE + 0.55, ub, F.ESC_V[1] + C.LANE + 0.24)
    return None


def build(B):
    m = B.zone("atrium", ["west", "east", "f2", "f3", "f4", "f5", "stairs"], first=True)
    for lv in "234":
        B.on(lv)
        h = F.H[lv]
        C.band_edge(B, (W, NE), (COL_A - 0.38, NE), h)
        C.beam(B, (COL_A - 0.38, NE), (E, NE), h)            # bare in front of the escalators
        B.stop((COL_A - 0.38, NE), (E, NE), h - 0.98, h + 0.03)
        B.stop((COL_A - 0.38, NE), (E, NE), h + 0.03, h + 1.1, clear=True)
        C.glass_edge(B, (E, NE), (E, SW), h, full=3.4)
        C.band_edge(B, (E, SW), (W, SW), h)
        C.band_edge(B, (W, SW), (W, NE), h)
        opening_guards(B, lv)
    B.on("5")
    h = F.H["5"]
    C.band_edge(B, (M, NE), (E, NE), h)
    C.glass_edge(B, (E, NE), (E, SW), h, full=3.4)
    C.band_edge(B, (E, SW), (M, SW), h)
    C.band_edge(B, (M, SW), (M, NE), h)
    C.level(m, rect(W, SW, M, NE), h - F.SLAB, WHITE, up=False)           # floor 5 is the ceiling of the western bay
    for v in (-3.6, 1.0):
        C.lamp_row(B, (W + 0.6, v), (M - 0.8, v), h - F.SLAB, lm=5200)
    # columns through the floors
    for u in (-4.3, COL_A, 15.3):
        for v in (F.ROW_SW, F.ROW_NE):
            top = h - F.SLAB if u < 0 else roof(u) - 0.4
            C.column(B, u, v, F.H["2"] - 0.9, top, block=False)
            C.post(B, C.ring_of(u - 0.38, v - 0.38, u + 0.38, v + 0.38), F.H["2"] - 0.9, top)
    upper(B)
    for i, (lo, hi) in enumerate(F.ESC):
        for k, v in enumerate(F.ESC_V):
            hole = esc_opening(lo)
            C.escalator(B, "esc.%s%s" % (lo, "ab"[k]), v, F.H[lo], F.H[hi], F.ESC_TOP, floor_to=hole[0][0] if hole else 1e9)
    lift_wall(B)


def roof(u):
    (u0, u1), h0, h1 = F.SKY["u"], F.SKY["from"], F.SKY["to"]
    return h0 + (h1 - h0) * (min(max(u, u0), u1) - u0) / (u1 - u0)


def upper(B):
    """Above floor 5: beams, the glass of the light court and the sloped glass roof."""
    m = B.m
    h6 = F.H["6"]
    B.on("6")
    for a, b in (((M, NE), (E, NE)), ((E, SW), (M, SW)), ((E, NE), (E, SW)), ((M, SW), (M, NE))):
        C.beam(B, a, b, h6 + 0.4, depth=1.35)
    # pale blue glass at the campus end, up to the foot of the roof
    k = 7
    for i in range(k):
        v0, v1 = NE - (NE - SW) * i / k, NE - (NE - SW) * (i + 1) / k
        m.upright((E - 0.05, v0 - 0.02), (E - 0.05, v1 + 0.02), h6 + 0.45, F.SKY["to"] + 0.1, ("backglass", "#a9d3dc"))
    B.stop((E, NE), (E, SW), h6 - 1, F.SKY["to"] + 0.2, clear=True)
    B.window((E + 1.4, (SW + NE) / 2, 24.8), (-1, 0, 0), 1, 1, 14 * 0.3)
    # sides: floors 6 and 7 look into the court; bars under the roof, the panes are the exterior model's
    for a, b, d in (((M, NE), (E, NE), 1), ((E, SW), (M, SW), -1)):
        n = along(a, b)[1]
        for i in range(9):
            u = a[0] + (b[0] - a[0]) * i / 8
            m.box(u - 0.035, a[1] - 0.05, h6 + 0.4, u + 0.035, a[1] + 0.05, roof(u), ("alu", "#8f979a"), skip="TB")
        for z in (26.0, 27.0, 30.4):
            u1 = M + (F.SKY["from"] - z) / (F.SKY["from"] - F.SKY["to"]) * (E - M)
            if u1 > M + 0.5:
                m.box(M, a[1] - 0.05, z, min(E, u1), a[1] + 0.05, z + 0.08, ("alu", "#8f979a"))
        C.daylight(B, (M, a[1]), (E, a[1]), h6 + 0.5, roof(9.8), (-n[0], -n[1]), 0.18)
    for z in (F.H["7"], F.H["8"]):                          # west end: floors 6 and 7 look out here too, between their slabs
        m.upright((M, SW), (M, NE), z - F.SLAB - 0.05, z + 0.06, WHITE)
    # the roof: glass on a dark grid
    q = [(M, SW, roof(M)), (E, SW, roof(E)), (E, NE, roof(E)), (M, NE, roof(M))]
    m.face(q[::-1], "glass_sky")
    grid = ("alu", "#4a5358")
    n, k = 8, 5
    for i in range(n + 1):
        u = M + (E - M) * i / n
        m.bar((u, SW, roof(u) - 0.07), (u, NE, roof(u) - 0.07), 0.06, 0.12, grid, caps=False)
    for i in range(k + 1):
        v = SW + (NE - SW) * i / k
        m.bar((M, v, roof(M) - 0.13), (E, v, roof(E) - 0.13), 0.07, 0.2, grid, caps=False)
    s = math.hypot(E - M, roof(M) - roof(E))
    nu, nh = (roof(E) - roof(M)) / s, -(E - M) / s
    for i in range(3):
        for j in range(2):
            u, v = M + (E - M) * (i + 0.5) / 3, SW + (NE - SW) * (j + 0.5) / 2
            B.window((u - nu * 1.7, v, roof(u) - nh * 1.7), (nu, 0, nh), 1, 1, s * (NE - SW) / 6 * 0.62)


def opening_guards(B, lv):
    """Glass round the hole where the escalators come up."""
    r = esc_opening(lv)
    u0, v0, u1, v1 = r[0][0], r[0][1], r[2][0], r[2][1]
    h = F.H[lv]
    m = B.m
    g = 0.06
    C.guard(B, [(u1 + 0.3, v1 + g), (u0 - g, v1 + g), (u0 - g, NE + 0.12)], h)
    if lv == "4":                                          # no escalator stands before the edge of the well here
        C.guard(B, [(u0 - g, NE + 0.07), (COL_A + 0.4, NE + 0.07)], h)
    # slab edge seen in the hole
    for a, b in (((u0, v0), (u0, v1)), ((u0, v1), (u1, v1)), ((u1, v1), (u1, v0)), ((u1, v0), (u0, v0))):
        m.upright(a, b, h - F.SLAB, h, WHITE)
    # nobody stands between the beam and the escalators
    B.stop((u1, NE + 0.1), (u1, F.ESC_V[0] - C.LANE), h - 0.5, h + 1.1, clear=True)
    m.upright((u1 + 0.02, F.ESC_V[0] - C.LANE - 0.2), (u1 + 0.02, NE), h, h + 1.05, "glass")


def lift_wall(B):
    """Back-lit blue-green glass in a steel grid with three steel lift doors, on every floor. [photo]"""
    u0, u1, v = F.LIFT_U0, F.LIFT_U1, F.LIFT_WALL_V
    for lv, name, h in F.LEVELS:
        B.zone("atrium" if lv in "1" else "f" + lv)
        B.on(lv)
        m = B.m
        top = F.H["2"] - F.SLAB if lv == "1" else h + F.CEIL
        doors = [(5.6, 6.8), (8.4, 9.6), (11.2, 12.4)]
        head = h + 2.25
        P = lambda s, o=0.0: (u0 + s, v + o)
        # panels between and above the doors; the doors' positions run from the low end along +u, seen from -v
        cuts = sorted({0.0, u1 - u0, *[x for d in doors for x in d]})
        rows = [h, h + 0.75, h + 1.5, head, head + (top - head) / 2, top]
        for s0, s1 in zip(cuts, cuts[1:]):
            isdoor = any(abs(s0 - d[0]) < 0.01 for d in doors)
            k = 1 if isdoor else max(1, round((s1 - s0) / 1.4))
            for i in range(k):
                x0, x1 = s0 + (s1 - s0) * i / k, s0 + (s1 - s0) * (i + 1) / k
                for z0, z1 in zip(rows, rows[1:]):
                    if isdoor and z1 <= head + 0.01:
                        continue
                    lit = (round(s0 * 3) + i + rows.index(z0) // 3) % 3 != 1
                    m.upright(P(x0 + 0.025), P(x1 - 0.025), z0 + 0.025, z1 - 0.025, C.LITGLASS if lit else C.PALEGLASS)
        m.upright(P(0, 0.03), P(u1 - u0, 0.03), h, top, ("steel", "#8d9396"))
        for i, (s0, s1) in enumerate(doors):
            c = (s0 + s1) / 2
            frame_bar(m, P, s0, s0 + 0.09, h, head, -0.04, 0.03, STEEL)
            frame_bar(m, P, s1 - 0.09, s1, h, head, -0.04, 0.03, STEEL)
            frame_bar(m, P, s0 + 0.09, s1 - 0.09, head - 0.12, head, -0.04, 0.03, STEEL)
            m.upright(P(s0 + 0.09, 0.02), P(c - 0.004, 0.02), h, head - 0.12, ("steel", "#c9cccd"))
            m.upright(P(c + 0.004, 0.02), P(s1 - 0.09, 0.02), h, head - 0.12, ("steel", "#c9cccd"))
            m.upright(P(c - 0.004, 0.018), P(c + 0.004, 0.018), h, head - 0.12, C.DARK)
            frame_bar(m, P, s1 + 0.12, s1 + 0.22, h + 1.0, h + 1.28, -0.02, 0.0, STEEL)
            B.door("lift.%s.%d" % (lv, i + 1), "shut", P(s0), P(s1), h, 2.13, (0, 1), "lift", name="Lift")
        B.stop(P(0), P(u1 - u0), h - 0.2, top)
        # the other sides of the shaft
        for a, b in (((u1, v), (u1, F.LIFT_BACK - 0.45)), ((u0, F.LIFT_BACK - 0.45), (u0, v))):
            wall(B, a, b, h, top, WHITE, t=0.1, base=C.BASE)
        for i in range(3):
            B.light("panel", (u0 + 2.5 + 5 * i, v - 0.7, h + 2.6), 1500, 6500)


def stair_walls(B, lv, lo, hi, top):
    """Cream inside, white outside. The outside belongs to the floor's own zone, or it would be lit like the stair."""
    u0, v0, u1, v1 = F.STAIR
    t = 0.16
    for p, q in (((u1 + 0.07, v0), (u1 + 0.07, v1 + 0.07)), ((u1 + 0.07, v1 + 0.07), (u0 - 0.07, v1 + 0.07)), ((u0 - 0.07, v1 + 0.07), (u0 - 0.07, v0))):
        wall(B, q, p, lo, hi, C.CREAM, reveal=False)
    B.zone("atrium" if lv == "1" else "f" + lv)
    o = 0.07 + t
    ring = [(u1 + 0.07, v0), (u1 + o, v0), (u1 + o, v1 + o), (u0 - o, v1 + o), (u0 - o, v0), (u0 - 0.07, v0)]
    for i, (p, q) in enumerate(zip(ring, ring[1:])):
        wall(B, p, q, lo, top, WHITE, reveal=False, base=C.BASE)
    B.zone("stairs")


def stairs(B):
    """The open stair from the ground to floor 8, in a zone of its own because every floor looks into it."""
    B.zone("stairs", ["west", "atrium", "f2", "f3", "f4", "f5", "f6", "f7", "f8"])
    m = B.m
    u0, v0, u1, v1 = F.STAIR
    lv = [l[0] for l in F.LEVELS]
    for i, (a, b) in enumerate(zip(lv, lv[1:])):
        B.on(a)
        lo, hi = F.H[a], F.H[b]
        r = C.stair(B, lo, hi, "stair.%s" % a, bottom=i == 0)
        stair_walls(B, a, lo, hi, hi - F.SLAB)
        # edge of the floor above, over the first treads
        w = F.STAIR_W
        m.upright((u1, v0 + w), (u0, v0 + w), hi - F.SLAB, hi, WHITE)
        B.room("stair.%s" % a, "stairs", rect(u0, v0 + w, u1, v1), lo - (0.3 if i == 0 else 0), hi, "Stairs")
        for z, (u, v, nu, nv) in ((r["h1"] + 2.5, (u1 - 0.05, v1 - 0.9, -1, 0)), (r["h2"] + 2.5, (u0 + 0.05, v1 - 0.9, 1, 0))):
            m.box(u - 0.04, v - 0.35, z - 0.09, u + 0.04, v + 0.35, z + 0.09, "lamp_soft")
            B.light("globe", (u + nu * 0.9, v, z), 9500, 3300)
        B.light("globe", ((u0 + u1) / 2, (v0 + w + v1) / 2, (lo + hi) / 2 + 1.2), 9000, 3400)
        # guard of the well where the floor meets it
        well0, well1 = u0 + w + 0.06, u1 - w - 0.06
        C.guard(B, [(well1, v0 + w - 0.06), (well0, v0 + w - 0.06)], lo)
    B.on("8")
    h = F.H["8"]
    top = h + F.CEIL
    stair_walls(B, "8", h, top, top)
    C.guard(B, [(u1, v0 + F.STAIR_W - 0.06), (u0 + F.STAIR_W + 0.06, v0 + F.STAIR_W - 0.06)], h)
    C.level(m, rect(u0, v0 + F.STAIR_W, u1, v1), top, WHITE, up=False)
    B.room("stair.8", "stairs", rect(u0, v0 + F.STAIR_W, u1, v1), h, top, "Stairs")
    B.light("panel", ((u0 + u1) / 2, (v0 + v1) / 2 + 1, top - 0.1), 6000, 3500)
