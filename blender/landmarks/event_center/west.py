"""West of the arena: the upper concourse with its slanted entrance bays, the Sport Club front with the medallion, the
lobby under its canopy, the walls and stairs around the entrance court, the terraces and the box office."""
import math

import params as P
import tex
from kit import ArcWF, WF, lin, mul, rnd, sub, text_width, tone
from look import (BLACK, BRONZE, CAMERA, CONCRETE, DARK, GLASS, GRASS, LETTER, MEMBRANE, MEMBRANE_D, NOSE, RAIL, RED, RED_D, SAND, SAND_D,
                  SHADOW, SOIL, STEEL, TERRA, UNIT, WHITE, door_pair, doorway)

FC, FN, BASE, RZ = P.FLOOR_CONCOURSE, P.FLOOR_PLAZA_N, P.BASE, P.Z_RED
REDB = [(RZ, RED), (1e9, SAND)]
R2 = math.sqrt(2.0)
SLAB = tone(TERRA, 0.92)                               # edge of the terrace paving under the railings
FRAME = lin("#c9c8c0")                                 # thick frames of the court windows
N = lambda v: 2 * P.V0 - v
TIPS = [(P.T0[0] + P.STEP * k, P.T0[1] - P.STEP * k) for k in range(6)]


def quad(m, pts, n, col, mat="plaster"):
    m.poly(pts, mat, n, col=col)


def conc_roof(u):
    return P.Z_CONC0 + (P.Z_CONC1 - P.Z_CONC0) * (u + 35.0) / (P.U_GABLE_W + 35.0)


def terra(a, b):
    return tone(TERRA, 0.94 + 0.12 * rnd("t", round(a, 1), round(b, 1)))


# ----------------------------------------------------------------------------------------------- concourse
def concourse(m, reg):
    u = P.U_CONC_W
    ya, yb = -14.90, 16.60
    m.tint = SAND
    m.pwall((u, 16.50), (u, -14.80), 9.94, P.Z_CONC_PARAPET, vj=[-2.385, 4.085], dark=0.24, seed="cwp")
    quad(m, [(u, -14.8, 9.94), (u + .3, -14.8, 9.94), (u + .3, 16.5, 9.94), (u, 16.5, 9.94)], (0, 0, -1), SHADOW)
    quad(m, [(u + .3, -14.8, 9.72), (u + .3, 16.5, 9.72), (u + .3, 16.5, 9.94), (u + .3, -14.8, 9.94)], (-1, 0, 0), tone(SHADOW, .7))
    quad(m, [(u, ya, 9.72), (u, yb, 9.72), (u + .3, yb, 9.72), (u + .3, ya, 9.72)], (0, 0, 1), SAND_D)
    wins = [(10.85, 16.0), (4.385, 10.25), (-2.085, 3.785), (-8.55, -2.685), (-14.3, -9.15)]
    wf = m.pwall((u, yb), (u, ya), FC, 9.72, holes=[(a, b, 6.9, 8.4) for a, b in wins], dark=0.12, dirt=0.12, zg=FC, seed="cw",
                 vj=[10.55, 4.085, -2.385, -8.85])
    for i, (a, b) in enumerate(wins):
        s0, s1 = yb - b, yb - a
        if not m.lod:
            m.reveal(wf, s0, s1, 6.9, 8.4, .25, SAND_D)
        m.grid_window(wf, s0, s1, 6.9, 8.4, 8, 3, WHITE, GLASS, depth=.22, pane="glass_entry_concourse")
        reg.pane(m, wf, s0, s1, 6.9, 8.4, id="concourse_window_%d" % (i + 1), group="glass_entry_concourse",
                 leadsTo="upper concourse", source="P", kind="window")
    # roof: a low slope up to the gable, with the parapet's cap and inside
    k = P.BAND - .3 * R2
    a, b, w = u + .25, P.U_GABLE_W, .25
    ring = [(a, -(k + a)), (b, -(k + b)), (b, N(-(k + b))), (a, N(-(k + a)))]
    m.poly([(p, q, conc_roof(p)) for p, q in ring], "plaster", (0, 0, 1), col=MEMBRANE)
    quad(m, [(u, -14.8, 11.1), (a, -14.8, 11.1), (a, 16.5, 11.1), (u, 16.5, 11.1)], (0, 0, 1), tone(SAND, .97))
    quad(m, [(a, -14.8, 10.7), (a, 16.5, 10.7), (a, 16.5, 11.1), (a, -14.8, 11.1)], (1, 0, 0), tone(SAND, .85))
    # equipment as the lidar shows it: a long duct at the gable, its unit, a few small boxes: (u0, u1, v0, v1, top)
    for a0, a1, b0, b1, top in ((-24.55, -23.42, -2.1, 10.3, 12.42), (-28.0, -24.55, 1.0, 3.0, 12.82), (-29.0, -27.9, 11.2, 13.0, 11.70),
                                (-33.5, -32.6, 7.0, 8.0, 12.0), (-33.4, -32.4, -9.5, -8.5, 12.1), (-33.0, -32.4, -5.0, -4.0, 11.82)):
        z = conc_roof((a0 + a1) / 2)
        m.tint = UNIT
        m.box(a0, a1, b0, b1, z + .14, top, "metal")
        if not m.lod:
            m.tint = tone(UNIT, .5)
            m.box(a0 + .1, a1 - .1, b0 + .1, b1 - .1, z - .05, z + .14, "metal", skip="BT")


def cube(m, u0, v0):
    """A medallion block at the end of the slanted beam; (u0, v0) = its south-west corner."""
    a, z0, z1 = P.CUBE, P.Z_CUBE0, P.Z_CUBE1
    ring = [(u0, v0), (u0 + a, v0), (u0 + a, v0 + a), (u0, v0 + a)]
    m.tint = SAND
    zc, h = (z0 + z1) / 2, .60
    for i, k in enumerate("SENW"):
        p, q = ring[i], ring[(i + 1) % 4]
        mid = u0 + a / 2 if k in "SN" else v0 + a / 2
        hole = [(mid - h, mid + h, zc - h, zc + h)] if k in "SW" else []
        wf = m.pwall(p, q, z0, z1, holes=hole, dark=0.12, seed=("cube", u0, k, m.mirror), smax=3)
        if hole:
            if m.lod:
                quad(m, [wf.P(a / 2 - h, zc - h), wf.P(a / 2 + h, zc - h), wf.P(a / 2 + h, zc + h), wf.P(a / 2 - h, zc + h)], wf.n3(), tone(SAND, .72))
            else:
                m.reveal(wf, a / 2 - h, a / 2 + h, zc - h, zc + h, .012, tone(SAND, .7))
                m.emblem(wf, a / 2, zc, 2 * h, tex.SMALL, -.012)
    m.flat(ring, z1, "plaster", tone(SAND, .97))
    m.flat(ring, z0, "plaster", SHADOW, up=False)


def chamfer(m, reg):
    """The cut corner of the concourse: a slanted beam over five saw-tooth entrance bays. South; north is the mirror."""
    side = "nw" if m.mirror else "sw"
    k, ki = P.BAND, P.BAND - .3 * R2
    ua, ub = P.U_CONC_W, P.U_GABLE_W
    D = lambda pl, u: (u, -(pl + u))
    n = (-1.0, -1.0, 0.0)
    m.tint = SAND
    L = (ub - ua) * R2
    m.pwall(D(k, ua), D(k, ub), P.Z_BAND0, P.Z_BAND1, sj=[L * i / 3 for i in (1, 2)], dark=0.24, seed=("band", side), smax=2.0)
    quad(m, [(*D(k, ua), 11.7), (*D(k, ub), 11.7), (*D(ki, ub), 11.7), (*D(ki, ua), 11.7)], (0, 0, 1), tone(SAND, .97))
    quad(m, [(*D(ki, ua), 10.7), (*D(ki, ub), 11.4), (*D(ki, ub), 11.7), (*D(ki, ua), 11.7)], (1, 1, 0), tone(SAND, .85))
    quad(m, [(*D(k, ua), 11.0), (*D(ki, ua), 11.0), (*D(ki, ua), 11.7), (*D(k, ua), 11.7)], (-1, 0, 0), SAND)
    # underside: beam, dark slot, pale slab edge
    a, b = TIPS[0][0], TIPS[5][0]
    quad(m, [(*D(k, ua), 9.85), (*D(k, ub), 9.85), (*D(51.1, ub), 9.85), (*D(51.1, ua), 9.85)], (0, 0, -1), SHADOW)
    quad(m, [(*D(51.1, a), 9.72), (*D(51.1, b), 9.72), (*D(51.1, b), 9.85), (*D(51.1, a), 9.85)], n, tone(SHADOW, .7))
    quad(m, [(*D(51.6, a), 9.72), (*D(51.6, b), 9.72), (*D(51.1, b), 9.72), (*D(51.1, a), 9.72)], (0, 0, 1), SAND_D)
    quad(m, [(*D(51.6, a), 9.55), (*D(51.6, b), 9.55), (*D(51.6, b), 9.72), (*D(51.6, a), 9.72)], n, tone(SAND, 1.05))
    zt, head = 9.55, P.Z_DOOR_HEAD
    for i in range(5):
        (u0, v0), (u1, v1) = TIPS[i], TIPS[i + 1]
        m.tint = SAND
        m.pwall((u0, v0), (u1, v0), FC, zt, dark=.10, dirt=.14, zg=FC, seed=("bs", side, i), smax=9)
        wf = m.pwall((u1, v0), (u1, v1), FC, zt, holes=[(v1 + .2, v0 - .2, FC, head)], dark=.0, dirt=.14, zg=FC, seed=("bw", side, i), smax=9)
        doorway(m, reg, "door_concourse_" + side, "concourse_%s_%d" % (side, i + 1), wf, .2, P.STEP - .2, FC, head, .10,
                "upper concourse", "L/P", SAND_D)
        quad(m, [(u0, v0, zt), (u1, v0, zt), (u1, v1, zt)], (0, 0, -1), tone(SAND_D, .92))
        steps = 1 if m.lod else 4
        d, h = 1.80 / steps, .95 / 4
        for j in range(steps):                              # corbelled soffit over the door, cut off along the tip line
            x0, x1, z = u1 - d * (j + 1), u1 - d * j, 8.60 + h * j
            y0, y1 = v0 - (x0 - u0), v0 - (x1 - u0)
            c = tone(SAND_D, .97 - .03 * j)
            quad(m, [(x0, v0, z), (x1, v0, z), (x1, y1, z), (x0, y0, z)], (0, 0, -1), c)
            quad(m, [(x0, v0, z), (x0, y0, z), (x0, y0, min(zt, z + (h if steps > 1 else 1))), (x0, v0, min(zt, z + (h if steps > 1 else 1)))], (-1, 0, 0), SAND_D)
            quad(m, [(x0, y0, z), (x1, y1, z), (x1, y1, zt), (x0, y0, zt)], n, SAND)
    # end piers under the medallion blocks
    m.tint = SAND
    lo = FC
    m.pwall((ua, -14.90), (ua, TIPS[0][1]), lo, 9.85, dark=0, dirt=.14, zg=FC, seed=("pw", side))
    m.pwall((ua, TIPS[0][1]), TIPS[0], lo, 9.85, dark=0, dirt=.14, zg=FC, seed=("ps", side))
    lo = BASE if m.mirror else FC                             # the north one runs down past the terrace
    x, y = TIPS[5][0], -28.95
    m.pwall(TIPS[5], (x, y), lo, 9.85, dark=0, dirt=.14, zg=FC, seed=("pe", side))
    m.pwall((x, y), (-22.45, y), lo, 9.85, dark=0, dirt=.14, zg=FC, seed=("pes", side))
    quad(m, [(-22.45, y, lo), (-22.45, -27.9, lo), (-22.45, -27.9, 9.85), (-22.45, y, 9.85)], (1, 0, 0), SAND)
    cube(m, *P.CUBE_W)
    cube(m, *P.CUBE_E)


# ---------------------------------------------------------------------------------- Sport Club and medallion
def sport_club(m, reg):
    u0, u1, v0, v1 = P.SPORT
    zt = P.Z_SPORT
    vj = [-14.87, -8.86, -2.9, 4.9, 10.9]
    m.tint = SAND
    m.pwall((u0, v1), (u0, P.MEDAL[3]), RZ, zt, vj=vj, hj=[3.97, 6.31, 7.56], dark=.24, seed="scn")
    m.pwall((u0, P.MEDAL[2]), (u0, v0), 6.0, zt, vj=vj, hj=[7.56], dark=.24, seed="scs")
    wf = m.pwall((u0, v0), (u1, v0), FC, zt, hj=[7.56], dark=.24, dirt=.12, zg=FC, seed="scS")
    m.pwall((u1, v0), (u1, v1), FC, zt, vj=vj, hj=[7.56], dark=.24, dirt=.12, zg=FC, seed="scE")
    m.pwall((u1, v1), (u0, v1), FN, zt, hj=[6.31, 7.56], dark=.24, seed="scN")
    if not m.lod:                                              # small round medallion on the south wall
        s, z, r, k = -46.34 - u0, 8.06, .57, 24
        ring = [(math.cos(2 * math.pi * i / k), math.sin(2 * math.pi * i / k)) for i in range(k)]
        m.poly([wf.P(s + r * a, z + r * b, .02) for a, b in ring], "fittings", wf.n3(), col=(1, 1, 1),
               uv=[tex.region_uv(tex.SMALL, .5 + a * r / 1.2, .5 + b * r / 1.2) for a, b in ring])
        for i in range(k):
            a, b = ring[i], ring[(i + 1) % k]
            quad(m, [wf.P(s + r * a[0], z + r * a[1], 0), wf.P(s + r * b[0], z + r * b[1], 0), wf.P(s + r * b[0], z + r * b[1], .02), wf.P(s + r * a[0], z + r * a[1], .02)],
                 (a[0], 0, a[1]), SAND_D)
    inner = m.coping([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], P.Z_SPORT_ROOF, zt, .25, SAND)
    m.flat(inner, P.Z_SPORT_ROOF, "plaster", MEMBRANE_D)
    for x, y, du, dv, h in ((-46.0, -11.0, .9, .7, .9), (-45.0, 9.0, .5, .5, .6)):
        m.tint = UNIT
        m.box(x - du, x + du, y - dv, y + dv, P.Z_SPORT_ROOF, P.Z_SPORT_ROOF + h, "metal", skip="B")


def medallion_far(m, wf, s, z, half):
    """The emblem in flat colours, for the far model."""
    brick, green = tone(lin("#7c4637"), 1 / tex.MEAN), tone(lin("#2f5f4c"), 1 / tex.MEAN)
    circ = lambda r: [(r * math.cos(math.pi * i / 10), r * math.sin(math.pi * i / 10)) for i in range(21)]
    dia = lambda d, x=0, y=0: [(x + d, y), (x, y + d), (x - d, y), (x, y - d), (x + d, y)]

    def col(a, b):
        r, d = math.hypot(a, b), abs(a) + abs(b)
        if r > 2.10:
            return brick if r > 2.24 else SAND
        if r > 1.63 and not (max(abs(a), abs(b)) > 1.0 and d < 1.55 and r < 1.66):
            return brick
        if d < .42 or min(abs(abs(a) - 1.28) + abs(b), abs(a) + abs(abs(b) - 1.28)) < .235:
            return green
        return brick if 1.06 < d < 1.50 else SAND

    sq = [(-half, -half), (half, -half), (half, half), (-half, half)]
    m.sheet(lambda a, b, o: wf.P(s + a, z + b, o), sq, wf.n3(), col=col,
            lines=[circ(2.10), circ(1.65), dia(1.50), dia(1.06), dia(.42), dia(.235, 1.28), dia(.235, -1.28), dia(.235, 0, 1.28), dia(.235, 0, -1.28)])


def medallion_block(m, reg):
    u0, u1, v0, v1 = P.MEDAL
    zt = P.Z_MEDAL
    c, z, size = P.MEDALLION
    h = size / 2
    m.tint = SAND
    wf = m.pwall((u0, v1), (u0, v0), BASE, zt, vj=[(.86, RZ, 4.73)], hj=[RZ, 4.01, 4.73], bands=REDB, holes=[(c - h, c + h, z - h, z + h)],
                 dark=.2, dirt=.25, zg=.14, seed="mw", smax=1.6)
    s = v1 - c
    if m.lod:
        medallion_far(m, wf, s, z, h)
    else:
        m.reveal(wf, s - h, s + h, z - h, z + h, .015, tone(SAND, .7))
        m.emblem(wf, s, z, size, tex.BIG, -.015)
        s = v1 - 1.92                                          # lamp, exit light and a plain cash machine under the emblem
        m.cyl(wf.P(s, 3.30, 0), wf.P(s, 3.30, .10), .10, "paint", 10, caps=True)
        m.tint = lin("#8d8f90")
        m.cyl(wf.P(s, 3.33, .10), wf.P(s, 3.27, .26), .09, "paint", 10, caps=True, r1=.13)
        m.bar(wf, s - .30, s + .30, 2.60, 2.80, .0, .14, "paint", BRONZE, "K")
        m.bar(wf, s - .22, s + .22, 2.63, 2.77, .14, .15, "lens", lin("#cfcabd"), "K")
        m.bar(wf, s - .46, s + .46, 1.00, 2.10, .0, .10, "paint", lin("#7c7f82"), "K")
        m.bar(wf, s - .50, s + .50, 2.10, 2.36, .0, .22, "paint", BLACK, "K")
        m.bar(wf, s - .28, s + .28, 1.55, 1.92, .10, .115, "glass", GLASS, "K")
        m.bar(wf, s - .34, s + .34, 1.12, 1.36, .10, .20, "paint", lin("#5f6265"), "K")
    m.tint = SAND
    m.pwall((-49.89, v1), (u0, v1), 3.60, zt, hj=[4.73], dark=.2, seed="mn")
    m.pwall((u1, v1), (-49.89, v1), 8.50, zt, dark=.2, seed="mn2")
    a, b = -55.5, -50.1
    wf = m.pwall((u0, v0), (u1, v0), 3.70, zt, dark=.2, seed="ms", holes=[(a, b, 6.35, 8.76)])
    if m.lod:
        quad(m, [wf.P(a - u0, 6.35), wf.P(b - u0, 6.35), wf.P(b - u0, 8.76), wf.P(a - u0, 8.76)], wf.n3(), SHADOW)
    else:
        m.louvre(wf, a - u0, b - u0, 6.35, 8.76, lin("#6f675b"), DARK, pitch=.16, depth=.16)
    m.tint = SAND
    m.pwall((u1, v0), (u1, v1), 8.50, zt, dark=.2, seed="me")
    inner = m.coping([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], P.Z_MEDAL_ROOF, zt, .25, SAND)
    m.flat(inner, P.Z_MEDAL_ROOF, "plaster", MEMBRANE_D)


# -------------------------------------------------------------------------------------------- lower entrance
def floor_at(u, v):
    """Set by build(): height of the court's paving."""
    return .15


def lobby(m, reg):
    """The canopy between the drum and the medallion, and the recess with three pairs of doors behind it."""
    a, b = P.CANOPY
    ro, zf = P.Z_CANOPY_ROOF, 3.97
    m.tint = SAND
    m.pwall(a, b, RZ, zf, dark=.18, seed="can", smax=1.6)
    ring = [(P.SPORT[0], P.MEDAL[3]), a, b]
    inner = m.coping(ring, ro, zf, [0, .2, 0], SAND)
    m.flat(inner, ro, "plaster", MEMBRANE_D)
    vc, (uA, uB, uC) = P.V_COURT_N, [d[0] for d in P.LOWER_DOORS]
    vA, vB = P.LOWER_STEPS
    v1 = P.MEDAL[3]
    u0 = P.SPORT[0]
    ceil = [(u0, vc), (u0, a[1]), b, (uC, v1), (uC, vB), (uB, vB), (uB, vA), (uA, vA), (uA, vc)]
    m.flat(ceil, RZ, "plaster", tone(SAND_D, .92), up=False)
    m.tint = RED
    k = dict(dark=0.0, dirt=.18, zg=.17)
    m.pwall((u0, vc), (uA, vc), BASE, RZ, seed="l1", **k)
    m.pwall((uA, vA), (uB, vA), BASE, RZ, seed="l3", **k)
    m.pwall((uB, vB), (uC, vB), BASE, RZ, seed="l5", **k)
    m.pwall((uC, v1), (P.MEDAL[0], v1), BASE, RZ, seed="l7", smax=3, **k)
    ends = {uA: (vc, vA), uB: (vA, vB), uC: (vB, v1)}
    w0, w1, zs, zh = P.LOBBY_WINDOW
    for i, (u, d0, d1) in enumerate(P.LOWER_DOORS):
        e0, e1 = ends[u]
        sill = floor_at(u - .2, (d0 + d1) / 2)
        holes = [(d1, d0, sill, P.Z_LOBBY_HEAD)]
        if u == uC:
            holes.append((w1, w0, zs, zh))
        m.tint = RED
        wf = m.pwall((u, e0), (u, e1), BASE, RZ, holes=holes, seed=("lw", i), **k)
        doorway(m, reg, "door_lobby", "lobby_%d" % (i + 1), wf, e0 - d0, e0 - d1, sill, P.Z_LOBBY_HEAD, .08, "Sport Club lobby and court level", "P/T", RED_D)
        if u == uC:
            if not m.lod:
                m.reveal(wf, e0 - w0, e0 - w1, zs, zh, .14, RED_D)
            m.grid_window(wf, e0 - w0, e0 - w1, zs, zh, 2, 1, lin("#a39d92"), GLASS, depth=.10, pane="glass_entry_lobby")
            reg.pane(m, wf, e0 - w0, e0 - w1, zs, zh, id="lobby_window", group="glass_entry_lobby", leadsTo="Sport Club lobby", source="P/T", kind="window")
    if not m.lod:
        wf = WF((uB, vA), (uB, vB))                             # empty notice case beside the middle doors
        m.bar(wf, vA - 11.38, vA - 10.78, 1.02, 2.12, 0, .06, "paint", WHITE, "K")
        m.bar(wf, vA - 11.32, vA - 10.84, 1.08, 2.06, .06, .065, "satin", lin("#5e6a62"), "K")
        for x, y in ((-49.0, 14.8), (-48.9, 12.2), (-48.2, 9.6), (-50.6, 7.2), (-47.6, 6.0), (-52.6, 5.2)):
            c = [(x + .11 * math.cos(math.pi * i / 6), y + .11 * math.sin(math.pi * i / 6)) for i in range(12)]
            m.flat(c, RZ - .012, "lens", lin("#d9d3c0"), up=False)


def lean_to(m, reg):
    u, v0, v1 = P.MEDAL[0], P.MEDAL[2], P.V_COURT_S
    zf, zs = P.Z_FASCIA, P.Z_SILL
    va = P.V_LEANTO_RECESS
    m.tint = SAND
    holes = [(b, a, zs, 2.62) for a, b, _ in P.LEANTO_WINDOWS] + [(v1, va, BASE, RZ)]
    wf = m.pwall((u, v0), (u, v1), BASE, zf, vj=[-2.40, -8.90, (-14.72, RZ, zf)], hj=[RZ], bands=REDB, holes=holes, dark=.16, dirt=.25, zg=.08, seed="lt", smax=1.7)
    for i, (a, b, nx) in enumerate(P.LEANTO_WINDOWS):
        s0, s1 = v0 - a, v0 - b
        if not m.lod:
            m.reveal(wf, s0, s1, zs, 2.62, .10, RED_D)
        m.grid_window(wf, s0, s1, zs, 2.62, nx, 3, WHITE, GLASS, depth=.07, bar=.055, edge=.06, pane="glass_entry_sport_club")
        reg.pane(m, wf, s0, s1, zs, 2.62, id="sport_club_window_%d" % (i + 1), group="glass_entry_sport_club", leadsTo="Sport Club", source="P", kind="window")
    # recess with the garden door
    d = P.U_LEANTO_DOOR
    f = floor_at(u + .2, -15.8)
    m.tint = RED
    m.pwall((u, va), (d, va), BASE, RZ, dark=0, dirt=.15, zg=f, seed="lr1")
    m.pwall((d, v1), (u, v1), BASE, RZ, dark=0, dirt=.15, zg=f, seed="lr2")
    a, b = P.LEANTO_DOOR
    wf = m.pwall((d, va), (d, v1), BASE, RZ, holes=[(b, a, f, 2.30)], dark=0, dirt=.15, zg=f, seed="lr3")
    doorway(m, reg, "door_sport_club", "sport_club", wf, va - a, va - b, f, 2.30, .06, "Sport Club", "P", RED_D)
    m.flat([(u, v1), (d, v1), (d, va), (u, va)], RZ, "plaster", SHADOW, up=False)
    # gutter behind the fascia, tiles
    quad(m, [(u, v1, zf), (u + .2, v1, zf), (u + .2, v0, zf), (u, v0, zf)], (0, 0, 1), tone(SAND, .97))
    quad(m, [(u + .2, v1, 3.8), (u + .2, v0, 3.8), (u + .2, v0, zf), (u + .2, v1, zf)], (1, 0, 0), tone(SAND, .8))
    quad(m, [(u + .2, v1, 3.8), (u + .62, v1, 3.8), (u + .62, v0, 3.8), (u + .2, v0, 3.8)], (0, 0, 1), SHADOW)
    m.tint = (1.0, 1.0, 1.0)
    m.roof((-55.75, v0), (-55.75, v1), 3.85, P.LEANTO_SLOPE, 5.86, "tile", pitch=.24, amp=.055, tex=tex.METERS["tile"], sub_n=3)
    if not m.lod:
        wf = WF((u, v0), (u, v1))                              # three small spotlights over the windows
        for s in (6.75, 7.12, 7.49):
            m.tint = BRONZE
            m.cyl(wf.P(s, 3.80, 0), wf.P(s, 3.74, .20), .055, "paint", 8, caps=True)


# ------------------------------------------------------------------------------------- walls beside the stairs
def through(m, wf0, pts, depth, col, centre):
    """Edge faces of an opening through a wall: pts (s, z) along the open part of its outline."""
    for a, b in zip(pts[:-1], pts[1:]):
        q = [wf0(a[0], a[1], 0), wf0(b[0], b[1], 0), wf0(b[0], b[1], -depth), wf0(a[0], a[1], -depth)]
        mid = mul((q[0][0] + q[1][0], q[0][1] + q[1][1], q[0][2] + q[1][2]), .5)
        up = b[0] != a[0] and (a[1] + b[1]) / 2 < centre[1]
        quad(m, q, sub(wf0(centre[0], centre[1], 0), mid), tone(col, 1.0 if up else .82))


def court_south(m, reg):
    """Wall between the court and the south stair, carrying the terrace edge further east."""
    vn, vs = P.V_COURT_S, -17.60
    ut, zt = P.COURT_BLOCKS[0][0], P.Z_WALL_S                   # the solid parapet ends here
    edges = [x for r in P.COURT_BLOCKS for x in r if x < -56.9 and x > ut]
    m.tint = SAND
    m.pwall((P.SPORT[0], vn), (P.MEDAL[0], vn), 3.40, 6.16, vj=[-55.19], dark=0, seed="cs0")
    us = -69.10                                                 # past the last window, which reaches under the solid parapet
    wf = m.pwall((P.MEDAL[0], vn), (us, vn), BASE, 6.16, vj=[(x, 3.93, 6.16) for x in edges] + [(-62.7, BASE, RZ)], hj=[RZ, 3.93], bands=REDB,
                 holes=[(b, a, *P.Z_CWIN) for a, b in P.COURT_WINDOWS], dark=0.10, dirt=.25, zg=.08, seed="cs1", smax=1.8)
    for i, (a, b) in enumerate(P.COURT_WINDOWS):
        s0, s1 = P.MEDAL[0] - a, P.MEDAL[0] - b
        z0, z1 = P.Z_CWIN
        if not m.lod:
            m.reveal(wf, s0, s1, z0, z1, .16, SAND_D)
        m.grid_window(wf, s0, s1, z0, z1, 6, 3, FRAME, GLASS, depth=.13, bar=.075, edge=.075, pane="glass_entry_sport_club")
        reg.pane(m, wf, s0, s1, z0, z1, id="court_window_%d" % (i + 1), group="glass_entry_sport_club", leadsTo="under the south terrace", source="P", kind="window")
    u1 = -71.0
    m.pwall((us, vn), (u1, vn), BASE, zt, hj=[RZ, 3.93], bands=REDB, dark=.2, dirt=.25, zg=0, seed="cs2")
    m.pwall((ut, vn), (us, vn), 6.16, zt, dark=.2, seed="cs6")
    m.pwall((u1, vs), (ut, vs), 4.8, zt, dark=.2, seed="cs3")
    # the open part along the stair
    o1, o2 = P.S_OPENINGS
    up = P.PYLON_U1
    outer = [(up, BASE), (u1, BASE), (u1, zt), (up, zt), (up, o1[3][1]), o1[2], o1[1], (up, o1[0][1])]
    fn, fs = (lambda a, b, o: (a, vn + o, b)), (lambda a, b, o: (a, vs - o, b))
    side = lambda a, b: RED if b < RZ else SAND
    m.sheet(fn, outer, (0, 1, 0), holes=[] if m.lod else [o2], col=side, seed="cs4", lines=[[(-78.17, RZ), (u1 - .01, RZ)]],
            grooves=[[(u1 - .02, 3.93), (-75.85, 3.93)]])
    m.sheet(fs, outer, (0, -1, 0), holes=[] if m.lod else [o2], col=SAND, seed="cs5")
    dw = vn - vs
    through(m, fn, [(up, o1[0][1]), o1[1], o1[2], (up, o1[3][1])], dw, SAND, (-78.0, 4.4))
    if not m.lod:
        m.tunnel(fn, o2, dw, SAND_D)
        quad(m, [fn(*o2[0], 0), fn(*o2[1], 0), fn(*o2[1], -dw), fn(*o2[0], -dw)], (-.5, 0, 1), SAND)
    quad(m, [(up, vs, zt), (ut, vs, zt), (ut, vn, zt), (up, vn, zt)], (0, 0, 1), tone(SAND, .97))
    for lo, hi in ((BASE, o1[0][1]), (o1[3][1], zt)):           # its end, where it stands out beside the pylon
        quad(m, [(up, vs, lo), (up, P.PYLON_S[0], lo), (up, P.PYLON_S[0], hi), (up, vs, hi)], (-1, 0, 0), SAND)
    quad(m, [(ut, vs, 6.16), (ut, vn, 6.16), (ut, vn, zt), (ut, vs, zt)], (1, 0, 0), SAND)
    # terrace edge: slab, railings, blocks between them
    ue = P.SPORT[0]
    slab(m, WF((ue, vn), (ut, vn)), FC)
    for a, b in P.COURT_BLOCKS:
        m.railing((b, vn - .10), (a, vn - .10), FC + .10, 7.28, RAIL, posts=3)
    for a, b in ((P.COURT_BLOCKS[0][1], P.COURT_BLOCKS[1][0]), (P.COURT_BLOCKS[1][1], P.COURT_BLOCKS[2][0]), (P.COURT_BLOCKS[2][1], ue)):
        m.planter(a, b, vs, vn, 6.16, P.Z_BLOCK, SAND, SOIL, t=.14)
    m.planter(ue, P.SPORT[1] - .01, -18.40, P.SPORT[2], FC, 7.30, SAND, SOIL, skip="N")


def slab(m, wf, z, h=.09, out=.025):
    """The terracotta edge of a terrace floor, seen under the railing."""
    m.bar(wf, 0, wf.L, z - h, z, -.02, out, "plaster", SLAB, "K")


def drum_wall(m):
    """Court side of the north plaza: cheek of the north stair, round corner, and the wall to the canopy."""
    vs, vn = P.N_DRUM[1] - P.N_DRUM[2], P.PYLON_N[1]
    zt, up, ur, ud = P.Z_WALL_N, P.PYLON_U1, P.U_N_RED, P.N_DRUM[0]
    o = P.N_OPENING
    outer = [(up, BASE), (ur, BASE), (ur, zt), (up, zt), o[4], o[3], o[2], o[1], o[0]]
    fs, fn = (lambda a, b, q: (a, vs - q, b)), (lambda a, b, q: (a, vn + q, b))
    m.sheet(fs, outer, (0, -1, 0), col=SAND, seed="nc1", grooves=[[(ur - .05, BASE + .01), (ur - .05, zt - .01)]])
    m.sheet(fn, outer, (0, 1, 0), col=SAND, seed="nc2")
    dw = vn - vs
    through(m, fs, list(o), dw, SAND, (-78.6, 3.2))
    kw = dict(hj=[RZ, o[3][1]], bands=REDB, dark=.16, dirt=.25)
    m.tint = SAND
    m.pwall((ur, vs), (ud, vs), BASE, zt, zg=-.05, seed="nc3", **kw)
    m.pwall((ud, vn), (ur, vn), 2.0, zt, dark=.16, seed="nc4")
    quad(m, [(up, vs, zt), (ud, vs, zt), (ud, vn, zt), (up, vn, zt)], (0, 0, 1), tone(SAND, .97))
    # round corner
    c, r = P.N_DRUM[:2], P.N_DRUM[2]
    ri = c[1] - vn
    w0, w1 = ArcWF(c, r, -math.pi / 2, 0.0), ArcWF(c, ri, 0.0, -math.pi / 2)
    step = 3.0 if m.lod else .92
    m.pwall(None, None, BASE, zt, wf=w0, zg=0, seed="nd", smax=step, **kw)
    m.pwall(None, None, FN, zt, wf=w1, dark=.16, dirt=.1, zg=FN, seed="ndi", smax=step)
    k = 5 if m.lod else 14
    for i in range(k):
        a, b = -math.pi / 2 * (1 - i / k), -math.pi / 2 * (1 - (i + 1) / k)
        pt = lambda rr, t: (c[0] + rr * math.cos(t), c[1] + rr * math.sin(t), zt)
        quad(m, [pt(r, a), pt(r, b), pt(ri, b), pt(ri, a)], (0, 0, 1), tone(SAND, .97))
    # and on to the canopy
    ue, ui, vc, sc = c[0] + r, c[0] + ri, P.V_COURT_N, P.SPORT[0]
    m.pwall((ue, c[1]), (ue, vc), BASE, zt, zg=0, seed="ne1", **kw)
    m.pwall((ue, vc), (sc, vc), BASE, zt, zg=.12, vj=[-55.7], seed="ne2", **kw)
    if not m.lod:
        for wf, s in ((WF((ur, vs), (ud, vs)), 4.35), (WF(w0.P(6.3, 0)[:2], w0.P(6.9, 0)[:2]), .3)):   # small floodlights
            m.bar(wf, s - .16, s + .16, 2.72, 2.90, .10, .30, "paint", tone(BRONZE, 1.6))
            m.bar(wf, s - .05, s + .05, 2.76, 2.86, 0, .10, "paint", BRONZE, "KF")
        m.bar(wf, s - .14, s + .14, 2.715, 2.72, .12, .28, "lens", lin("#cfcabd"), "T")
    m.tint = SAND
    m.pwall((ui, vc + .02), (ui, c[1]), FN, zt, dark=.16, seed="ne3")
    quad(m, [(ui, c[1], zt), (ue, c[1], zt), (ue, vc, zt), (ui, vc, zt)], (0, 0, 1), tone(SAND, .97))
    m.planter(ui, sc, vc, 17.90, FN, zt, SAND, SOIL, t=.22, skip="SE")


def pylon(m, v0, v1, seed):
    u0, u1 = P.U_W, P.PYLON_U1
    ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    m.tint = SAND
    for i in range(4):
        m.pwall(ring[i], ring[(i + 1) % 4], BASE, P.Z_PYLON, hj=[RZ, 6.2], dark=.18, dirt=.2, zg=-.3, seed=(seed, i), smax=3)
    o = .035
    m.tint = BRONZE
    m.box(u0 - o, u1 + o, v0 - o, v1 + o, P.Z_PYLON, P.Z_PYLON_CAP, "paint", skip="B" if m.lod else "")
    if not m.lod:                                               # security camera housing
        c, z = ((u0 + u1) / 2 + .1, (v0 + v1) / 2), P.Z_PYLON_CAP
        m.tint = CAMERA
        m.cyl((c[0], c[1], z), (c[0], c[1], z + .22), .035, "paint", 6)
        m.cyl((c[0] - .42, c[1], z + .30), (c[0] + .46, c[1], z + .36), .125, "satin", 12, caps=True)


def hand_rail(m, v, u0, u1, z0, z1, posts, wall=None):
    """A tube rail .92 m over the nosings from (u0, z0) to (u1, z1) with end posts; wall: +1 or -1 = fixed to a wall there."""
    if m.lod:
        return
    h, r = .92, .021
    s = (z1 - z0) / (u1 - u0)
    if wall:
        w = v + .09 * wall
        m.tube([(u0 - .32, w, z0 + h), (u0 - .32, v, z0 + h), (u0, v, z0 + h), (u1, v, z1 + h), (u1 + .30, v, z1 + h), (u1 + .30, w, z1 + h)], r, "metal", 6, STEEL, caps=False)
        n = max(2, int(abs(u1 - u0) / 1.6))
        for i in range(n):
            u = u0 + (u1 - u0) * (i + .5) / n
            z = z0 + s * (u - u0) + h
            m.tube([(u, v, z - .02), (u, w, z - .07)], .010, "metal", 4, STEEL, caps=False)
        return
    m.tube([(u0 - .25, v, z0 - .01), (u0 - .25, v, z0 + h), (u0, v, z0 + h), (u1, v, z1 + h), (u1 + .25, v, z1 + h), (u1 + .25, v, z1 - .01)], r, "metal", 6, STEEL, caps=False)
    for i in range(1, posts):
        u = u0 + (u1 - u0) * i / posts
        z = z0 + s * (u - u0)
        m.tube([(u, v, z - .15), (u, v, z + h - .01)], .017, "metal", 6, STEEL, caps=False)
    for u, z in ((u0 - .25, z0), (u1 + .25, z1)):
        m.tint = tone(CONCRETE, .9)
        m.box(u - .07, u + .07, v - .07, v + .07, z, z + .012, "paving", skip="B")


def stairs(m):
    S, T = P.S_STAIR, P.N_STAIR
    for q, seed, rails, walls in ((S, "s", P.RAILS_S, (-17.60, -26.42)), (T, "n", P.RAILS_N, (16.04, 7.15))):
        c = lambda a, b, t=TERRA: t
        u1 = m.flight(q["v0"], q["v1"], q["u0"], q["z0"], q["n1"], q["r1"], q["t1"], TERRA, NOSE, below=3, seed=seed + "1")
        ring = [(u1 + (0 if m.lod else .05), q["v0"]), (q["u2"], q["v0"]), (q["u2"], q["v1"]), (u1 + (0 if m.lod else .05), q["v1"])]
        m.flat(ring, q["land"], "paving", TERRA)
        if not m.lod:
            m.flat([(u1, q["v0"]), (u1 + .05, q["v0"]), (u1 + .05, q["v1"]), (u1, q["v1"])], q["land"], "paving", NOSE)
        u3 = m.flight(q["v0"], q["v1"], q["u2"], q["land"], q["n2"], q["r2"], q["t2"], TERRA, NOSE, seed=seed + "2")
        if not m.lod:
            m.flat([(u3, q["v0"]), (u3 + .05, q["v0"]), (u3 + .05, q["v1"]), (u3, q["v1"])], q["top"] + .003, "paving", NOSE)
        lo = (q["u0"] + 1.2 * q["t1"], q["z0"] + 2 * q["r1"])      # first post on the second step
        for v in rails:
            hand_rail(m, v, lo[0], u1, lo[1], q["land"], 3)
            hand_rail(m, v, q["u2"] + .28, u3, q["land"] + q["r2"], q["top"], 3)
        for v, w in ((q["v0"] + .10, -1), (q["v1"] - .10, 1)):
            hand_rail(m, v, lo[0] + .3, u1, lo[1], q["land"], 0, wall=w)
            hand_rail(m, v, q["u2"] + .28, u3, q["land"] + q["r2"], q["top"], 0, wall=w)
    q = P.N_STAIR2
    u3 = m.flight(P.SPORT[3], q["v1"], q["u0"], q["z0"], q["n1"], q["r1"], q["t1"], TERRA, NOSE, seed="n3")
    if not m.lod:
        m.flat([(u3, P.SPORT[3]), (u3 + .05, P.SPORT[3]), (u3 + .05, q["v1"]), (u3, q["v1"])], q["top"] + .003, "paving", NOSE)
    for v in P.RAILS_N2:
        hand_rail(m, v, q["u0"] + .3, u3, q["z0"] + q["r1"], q["top"], 3)
    hand_rail(m, q["v1"] - .10, q["u0"] + .3, u3, q["z0"] + q["r1"], q["top"], 0, wall=1)
    # beams over the foot of both stairs, a finger's breadth behind the pylons, with plain letters
    b0, b1, z0, z1 = P.BEAM
    for v0, v1, seed in ((P.PYLON_S[0], -26.42, "bs"), (16.04, P.PYLON_N[1], "bn")):
        m.tint = SAND
        u = b0 + .02
        L = v0 - v1
        m.pwall((u, v0), (u, v1), z0, z1, sj=[L / 2] if L > 8.8 else [], dark=.2, seed=seed)
        m.pwall((b1, v1), (b1, v0), z0, z1, dark=.2, seed=seed + "e")
        quad(m, [(u, v1, z1), (b1, v1, z1), (b1, v0, z1), (u, v0, z1)], (0, 0, 1), tone(SAND, .97))
        quad(m, [(u, v1, z0), (b1, v1, z0), (b1, v0, z0), (u, v0, z0)], (0, 0, -1), SAND_D)
        if not m.lod:
            h = .42
            w = text_width("EVENT CENTER", h)
            vs = (v0 + v1) / 2 + w / 2
            m.letters("EVENT CENTER", lambda x, y, o: (u - .015 - o, vs - x, 3.20 + y), (-1, 0, 0), h, LETTER, depth=.035)


# ------------------------------------------------------------------------------------ box office and terraces
def box_office(m, reg):
    u, vn, vs = P.U_W, -26.42, P.V_TERR_S
    zt, ue = 7.35, -80.40
    m.tint = SAND
    kw = dict(hj=[RZ, 4.95], bands=REDB)
    # beside the stair
    m.pwall((-69.26, vn), (ue, vn), BASE, 6.16, vj=[(-75.9, 4.95, 6.16), (-74.3, BASE, 4.95), (-79.0, BASE, RZ)], dark=0, dirt=.2, zg=-.1, seed="bo1", **kw)
    m.pwall((ue, vn), (u, vn), BASE, zt, dark=.2, dirt=.2, zg=-.2, seed="bo2", **kw)
    slab(m, WF((-70.0, vn), (ue, vn)), FC)
    for a, b in ((-70.0, -75.6), (-75.9, ue)):
        m.railing((a, vn - .12), (b, vn - .12), FC + .10, 7.28, RAIL, posts=3)
    m.tint = SAND
    m.box(-75.9, -75.6, vn - .30, vn, 6.16, 7.33, "plaster", skip="B")
    m.planter(-70.0, -69.26, vn - 1.28, vn, 6.16, 7.33, SAND, SOIL, t=.14)
    # west face with the ticket windows
    w0, w1, z0, z1 = -28.0, -33.0, 1.05, 2.55
    wf = m.pwall((u, vn), (u, vs), BASE, zt, vj=[(-30.4, 4.95, zt)], holes=[(w1, w0, z0, z1)], dark=.24, dirt=.3, zg=-.4, seed="bo3", **kw)
    s0, s1 = vn - w0, vn - w1
    if not m.lod:
        m.reveal(wf, s0, s1, z0, z1, .22, RED_D)
    m.grid_window(wf, s0, s1, z0, z1, 5, 1, BRONZE, GLASS, depth=.18)
    reg.pane(m, wf, s0, s1, z0, z1, id="ticket_window", group="event_center", leadsTo="box office", source="P", kind="ticket window")
    m.bar(wf, s0 - .15, s1 + .15, .82, 1.03, -.05, .34, "plaster", tone(CONCRETE, .62), "K")
    # awning of standing-seam metal
    a, b = -27.0 - .0, -33.5
    sa, sb, zt0, zt1, d = vn - a, vn - b, 3.35, 2.45, 2.0
    tan = lin("#a08d74")
    quad(m, [wf.P(sa, zt0, .02), wf.P(sb, zt0, .02), wf.P(sb, zt1, d), wf.P(sa, zt1, d)], (0, 0, 1), tan, "paint")
    quad(m, [wf.P(sa, zt0 - .06, .02), wf.P(sb, zt0 - .06, .02), wf.P(sb, zt1 - .06, d), wf.P(sa, zt1 - .06, d)], (0, 0, -1), tone(tan, .55), "paint")
    quad(m, [wf.P(sa, zt1 - .10, d), wf.P(sb, zt1 - .10, d), wf.P(sb, zt1, d), wf.P(sa, zt1, d)], wf.n3(), tone(tan, .9), "paint")
    for s, g in ((sa, -1), (sb, 1)):
        for h in (1, -1):
            e = s + (0 if h > 0 else -.004 * g)
            quad(m, [wf.P(e, zt1 - .10, 0), wf.P(e, zt1 - .10, d), wf.P(e, zt1, d), wf.P(e, zt0, 0)], mul(wf.d3(), g * h), tone(tan, .85 if h > 0 else .5), "paint")
    if not m.lod:
        n = 16
        for i in range(n + 1):
            s = sa + (sb - sa) * i / n
            q = [(s - .012, 0), (s + .012, 0)]
            p = lambda x, t, l: wf.P(x, zt0 + (zt1 - zt0) * t + l, .02 + (d - .02) * t)
            quad(m, [p(s - .012, 0, .04), p(s + .012, 0, .04), p(s + .012, 1, .04), p(s - .012, 1, .04)], (0, 0, 1), tan, "paint")
            for x, g in ((s - .012, -1), (s + .012, 1)):
                quad(m, [p(x, 0, 0), p(x, 1, 0), p(x, 1, .04), p(x, 0, .04)], mul(wf.d3(), g), tone(tan, .8), "paint")
            del q
    # sign cabinet round the corner: a dark band with plain letters over a switched-off screen
    z0, zm, z1, o = 3.46, 4.62, 5.65, .36
    wa, ea = -29.5, -77.25
    m.tint = BLACK
    ring = [(u - o, vs - o), (ea, vs - o), (ea, vs), (u, vs), (u, wa), (u - o, wa)]
    for i in (0, 1, 4, 5):
        p, q = ring[i], ring[(i + 1) % 6]
        f = WF(p, q)
        quad(m, [f.P(0, z0), f.P(f.L, z0), f.P(f.L, z1), f.P(0, z1)], f.n3(), BLACK, "satin")
    m.flat(ring, z1, "satin", BLACK)
    m.flat(ring, z0, "satin", BLACK, up=False)
    if not m.lod:
        for f in (WF((u - o, wa), (u - o, vs - o)), WF((u - o, vs - o), (ea, vs - o))):
            m.bar(f, .55, f.L - .10, z0 + .08, zm - .05, 0, .03, "satin", lin("#33353a"), "K")
            h = .46
            w = text_width("EVENT CENTER", h)
            s = .55 + (f.L - .65 - w) / 2
            m.letters("EVENT CENTER", lambda x, y, k, f=f, s=s: f.P(s + x, zm + .27 + y, .004 + k), f.n3(), h, WHITE, depth=.012)
    # L-shaped planter on the corner
    us, vi = -74.0, -32.5
    ring = [(u, vs), (us, vs), (us, vi), (ue, vi), (ue, vn), (u, vn)]
    m.tint = SAND
    m.pwall((us, vs), (us, vi), 6.16, zt, dark=.14, seed="lp1")
    m.pwall((us, vi), (ue, vi), FC, zt, dark=.14, dirt=.1, zg=FC, seed="lp2")
    m.pwall((ue, vi), (ue, vn), FC, zt, dark=.14, dirt=.1, zg=FC, seed="lp3")
    m.flat(m.coping(ring, P.Z_BLOCK_IN, zt, .22, SAND), P.Z_BLOCK_IN, "paving", SOIL)


def lamp(m, wf, s):
    """Bronze cylinder light under a planter block."""
    if m.lod:
        return
    m.tint = BRONZE
    p = wf.P(s, 4.93, .30)
    m.cyl(p, (p[0], p[1], 5.91), .115, "paint", 12, caps=True)
    m.bar(wf, s - .05, s + .05, 5.32, 5.52, 0, .20, "paint", BRONZE, "KF")
    c = [(p[0] + .09 * math.cos(math.pi * i / 4), p[1] + .09 * math.sin(math.pi * i / 4)) for i in range(8)]
    m.flat(c, 4.926, "lens", lin("#d8cfb4"), up=False)


def south_terrace(m):
    v, h = P.V_TERR_S, 1.75 / 2
    uA, uB, uC, uD = -74.0, -23.6, P.U_CORNER_W, P.U_OVERHANG_W
    low = [-74.6 + 6.48 * k for k in range(9)]
    up = [c + s * h for c in P.S_BLOCKS for s in (-1, 1)]
    vj = [(x, BASE, 4.95) for x in low] + [(x, 4.95, 7.35) for x in up + [-76.0]]
    kw = dict(hj=[RZ, 4.95], bands=REDB, vj=vj, dirt=.3, zg=-.1, smax=2.2)
    m.tint = SAND
    m.pwall((P.U_W, v), (uA, v), BASE, 7.35, dark=.24, seed="st1", **kw)
    m.pwall((uA, v), (uB, v), BASE, 6.16, dark=.10, seed="st2", **kw)
    m.pwall((uB, v), (uC, v), BASE, 7.35, dark=.24, seed="st3", **kw)
    m.pwall((uC, v), (uD, v), BASE, P.Z_WALL_BOTTOM, dark=0, seed="st4", **kw)
    slab(m, WF((uA, v), (uB, v)), FC)
    x = uA
    wf = WF((P.U_W, v), (uD, v))
    for c in P.S_BLOCKS:
        m.planter(c - h, c + h, v, -32.5, 6.16, P.Z_BLOCK, SAND, SOIL)
        m.railing((x, v + .12), (c - h, v + .12), FC + .10, 7.20, RAIL, posts=3)
        lamp(m, wf, c - P.U_W + .1)
        x = c + h
    m.railing((x, v + .12), (uB, v + .12), FC + .10, 7.20, RAIL, posts=3)
    lamp(m, wf, -74.25 - P.U_W)
    lamp(m, wf, -22.8 - P.U_W)
    for c in P.ROW2:
        m.planter(c - h, c + h, -29.2, -27.6, FC, P.Z_BLOCK, SAND, SOIL)
    # planter in front of the louvred wall
    m.tint = SAND
    m.pwall((uB, -28.95), (uB, v), 6.16, 7.35, dark=.14, seed="tp")
    ring = [(uB, v), (uC, v), (uC, -(P.DIAG_WALL + uC)), (-22.45, -28.95), (uB, -28.95)]
    m.flat(m.coping(ring, 7.0, 7.35, [.25, 0, 0, 0, .25], SAND), 7.0, "paving", SOIL)
    # end wall under the overhang
    p = P.OVERHANG
    outer = [(v, BASE), (P.V_RECESS, BASE), (P.V_RECESS, P.Z_HEAD), (P.V_PIER, P.Z_HEAD)] + [(a, b) for a, b in p[::-1]] + [(v, 5.11)]
    outer = [q for i, q in enumerate(outer) if i == 0 or q != outer[i - 1]]
    m.sheet(lambda a, b, o: (uD + o, a, b), outer, (1, 0, 0), col=lambda a, b: RED if b < RZ else SAND_D, seed="tew", lines=[[(v + .01, RZ), (P.V_RECESS - .01, RZ)]])


def north_plaza(m):
    u, vs, vn, h = P.U_W, 16.04, P.V_TERR_N, 1.75 / 2
    z5, zf = P.Z_WALL_N, FN - .09
    kw = dict(hj=[RZ], bands=REDB, dirt=.25, zg=-.4)
    m.tint = SAND
    # west side
    m.pwall((u, vn), (u, 28.0), BASE, z5, dark=.2, seed="np1", **kw)
    m.pwall((u, 28.0), (u, 17.9), BASE, zf, dark=.1, vj=[22.95], seed="np2", **kw)
    m.pwall((u, 17.9), (u, vs), BASE, z5, dark=.2, seed="np3", **kw)
    slab(m, WF((u, 28.0), (u, 17.9)), FN)
    m.railing((u + .12, 28.0), (u + .12, 17.9), FN + .10, 5.15, RAIL, posts=5)
    # planters beside the stair and on the north-west corner
    m.pwall((u, vs), (-71.2, vs), BASE, z5, dark=.16, seed="np4", **kw)
    m.planter(u, -71.2, vs, 17.9, FN, z5, SAND, SOIL, t=.22, skip="SW")
    m.planter(u, -74.0, 28.0, vn, FN, z5, SAND, SOIL, t=.22, skip="NW")
    # north side, from the arena westward
    e = TIPS[5][0]
    q = P.N_STAIR2
    m.pwall((e, vn), (-42.4, vn), BASE, 6.16, vj=[-28.6, -35.3], dark=.1, seed="nn1", **kw)
    m.pwall((-42.4, vn), (-50.3, vn), BASE, 7.33, dark=.2, seed="nn2", **kw)
    m.pwall((-50.3, vn), (-74.0, vn), BASE, zf, vj=[-55.0, -61.4, -67.8], dark=.1, seed="nn3", **kw)
    m.pwall((-74.0, vn), (u, vn), BASE, z5, dark=.2, seed="nn4", **kw)
    m.planter(-50.3, -42.4, q["v1"], vn, FN, 7.33, SAND, SOIL, t=.22, skip="N")
    slab(m, WF((e, vn), (-42.4, vn)), FC)
    slab(m, WF((-50.3, vn), (-74.0, vn)), FN)
    x = -50.3
    for c in P.N_BLOCKS_LOW[::-1]:
        m.planter(c - h, c + h, 28.1, vn, zf, z5, SAND, SOIL)
        m.railing((x, vn - .12), (c + h, vn - .12), FN + .10, 5.15, RAIL, posts=3)
        x = c - h
    m.railing((x, vn - .12), (-74.0, vn - .12), FN + .10, 5.15, RAIL, posts=3)
    x = e
    for c in P.N_BLOCKS_HIGH[::-1]:
        m.planter(c - h, c + h, 28.1, vn, 6.16, P.Z_BLOCK, SAND, SOIL)
        m.railing((x, vn - .12), (c + h, vn - .12), FC + .10, 7.28, RAIL, posts=3)
        x = c - h
    m.railing((x, vn - .12), (-42.4, vn - .12), FC + .10, 7.28, RAIL, posts=3)


def deck_rings(k=14):
    """Outlines of the raised floors outside: south terrace, north terrace, north plaza. k: segments of the round corner."""
    def saw(f):
        out = []
        for i in range(5):
            out += [(TIPS[i][0], f(TIPS[i][1])), (TIPS[i + 1][0], f(TIPS[i][1]))]
        return out + [(TIPS[5][0], f(TIPS[5][1]))]
    same = lambda v: v
    uw, us, ue = P.U_CONC_W, P.SPORT[1], P.SPORT[0]
    south = [(P.U_W, P.V_TERR_S), (-23.6, P.V_TERR_S), (-23.6, -28.95), (TIPS[5][0], -28.95)] + saw(same)[::-1] + [
        (uw, TIPS[0][1]), (uw, P.V0), (us, P.V0), (us, P.SPORT[2]), (ue, P.SPORT[2]), (ue, P.V_COURT_S), (-69.26, P.V_COURT_S), (-69.26, -26.42), (P.U_W, -26.42)]
    top2 = P.N_STAIR2["u0"] + 12 * P.N_STAIR2["t1"]
    north = [(us, P.V0), (uw, P.V0), (uw, N(TIPS[0][1]))] + saw(N) + [(TIPS[5][0], P.V_TERR_N), (top2, P.V_TERR_N), (top2, P.SPORT[3]), (us, P.SPORT[3])]
    c, ri = P.N_DRUM[:2], P.N_DRUM[1] - P.PYLON_N[1]
    arc = [(c[0] + ri * math.cos(-math.pi / 2 * (1 - i / k)), c[1] + ri * math.sin(-math.pi / 2 * (1 - i / k))) for i in range(k + 1)]
    t = P.N_STAIR
    ut = t["u2"] + (t["n2"] - 1) * t["t2"]
    plaza = [(ut, t["v0"])] + arc + [(c[0] + ri, P.V_COURT_N), (ue, P.V_COURT_N), (ue, P.SPORT[3]), (P.N_STAIR2["u0"], P.SPORT[3]), (P.N_STAIR2["u0"], P.V_TERR_N),
                                     (P.U_W, P.V_TERR_N), (P.U_W, t["v1"]), (ut, t["v1"])]
    return south, north, plaza


def decks(m):
    """Floors outside the building. They stop at the walls, so a later interior can put its own floor at the same height."""
    g = 0 if m.lod else 3.24
    kw = dict(du=g, dv=g, u0=-69.26, v0=-34.09, col=TERRA if m.lod else terra)
    for ring, z, seed in zip(deck_rings(5 if m.lod else 14), (FC, FC, FN), ("d1", "d2", "d3")):
        m.deck(ring, z, seed=seed, **kw)


def build(m, reg, paving):
    global floor_at
    floor_at = paving
    for side in (False, True):
        m.mirror = side
        chamfer(m, reg)
    m.mirror = False
    concourse(m, reg)
    sport_club(m, reg)
    medallion_block(m, reg)
    lobby(m, reg)
    lean_to(m, reg)
    court_south(m, reg)
    drum_wall(m)
    pylon(m, *P.PYLON_S, "pys")
    pylon(m, *P.PYLON_N, "pyn")
    stairs(m)
    box_office(m, reg)
    south_terrace(m)
    north_plaza(m)
    decks(m)
