"""East of the arena: the corner blocks with their exit stairs behind round walls, the ring behind the gable, the low
annexes, the loading dock and the yard. All of it plain walls: this is the building's back."""
import math

import params as P
from kit import ArcWF, WF, lin, mul, rnd, text_width, tone
from look import (BLACK, BRONZE, CONCRETE, LETTER, MEMBRANE, MEMBRANE_D, NOSE, RED, RED_D, SAND, SAND_D, SHADOW, STEEL, TAN, UNIT, YELLOW, door_pair)
from west import quad

BASE, RZ = P.BASE, P.Z_RED
REDB = [(RZ, RED), (1e9, SAND)]
N = lambda v: 2 * P.V0 - v
UB, UR, VR = P.U_BLOCK_E, P.U_RING, P.V_RING
STEP = tone(CONCRETE, .95)
BROWN = lin("#6d5a4a")


def corner_block(m, reg):
    """East face of a corner block with the recess of the upper exits, and the pier under it."""
    p, FC = P.OVERHANG, P.FLOOR_CONCOURSE
    c0, c1 = P.E_CHEEK[:2]
    ub, head = P.E_RECESS
    inner = P.V_PIER + 1.64                                         # inner face of the drum's straight wall
    outer = [(p[0][0], P.Z_LEDGE_TOP)] + list(p) + [(P.V_PIER, BASE), (VR, BASE), (VR, P.Z_LEDGE_TOP)]
    fr = lambda a, b, o: (UB + o, a, b)
    up = [(c1, FC), (VR - .01, FC), (VR - .01, head), (c1, head)]
    low = [(inner, 0.0), (c0, 0.0), (c0, 2.9), (inner, 2.9)]
    j = -29.03
    grooves = [[(j, 3.32), (j, P.Z_LEDGE_TOP - .02)], [(-32.4, 5.11), (c0 - .02, 5.11)], [(-31.5, 4.51), (j, 4.51)], [(-30.6, 3.91), (j, 3.91)]]

    def col(a, b):
        t = max(0.0, 1.0 - (P.Z_LEDGE_TOP - b) / 1.2)
        return tone(SAND, 1.0 - .24 * t * t * (.6 + .8 * rnd("cb", round(a, 1), m.mirror)))

    guides = [] if m.lod else [[(p[0][0] + .01, P.Z_LEDGE_TOP - d), (VR - .01, P.Z_LEDGE_TOP - d)] for d in (.12, .45)]
    m.sheet(fr, outer, (1, 0, 0), holes=[up, low], grooves=grooves, col=col, seed=("cb", m.mirror), inside=SHADOW if m.lod else None, fine=1.5, lines=guides)
    if m.lod:
        return
    # recess: floor, sides, head, back wall with two pairs of doors
    top = P.E_UPPER["u0"] - (P.E_UPPER["n"] - 1) * P.E_UPPER["t"]
    m.flat([(ub, c1), (top, c1), (top, VR), (ub, VR)], FC, "paving", STEP)
    quad(m, [(ub, c1, FC), (UB, c1, FC), (UB, c1, head), (ub, c1, head)], (0, 1, 0), SAND_D)
    quad(m, [(ub, VR, FC), (UB, VR, FC), (UB, VR, head), (ub, VR, head)], (0, -1, 0), SAND_D)
    quad(m, [(ub, c1, head), (UB, c1, head), (UB, VR, head), (ub, VR, head)], (0, 0, -1), tone(SAND_D, .85))
    mid, side = (c1 + VR) / 2, "north" if m.mirror else "south"
    pairs = [(mid - 1.80, mid - .04), (mid + .04, mid + 1.80)]
    m.tint = SAND_D
    wf = m.pwall((ub, c1), (ub, VR), FC, head, holes=[(a, b, FC, 8.38) for a, b in pairs], dark=0, dirt=.1, zg=FC, seed=("ue", m.mirror))
    for i, (a, b) in enumerate(pairs):
        s0, s1 = a - c1, b - c1
        m.reveal(wf, s0, s1, FC, 8.38, .14, SAND_D, "LRT")
        door_pair(m, reg, "door_service", "exit_%s_upper_%d" % (side, i + 1), wf, s0, s1, FC, 8.38, .05, "upper concourse, east end", "P", frame=BROWN, solid=True)
    m.flat([(ub - .14, c1), (ub, c1), (ub, VR), (ub - .14, VR)], FC, "paving", STEP)
    # where the lower flight goes in under the block
    m.recess(fr, (1, 0, 0), low, .9, tone(SHADOW, .7), tone(SHADOW, .4), seed="lo")
    if not m.mirror:
        h = .48
        m.letters("EVENT CENTER", lambda x, y, o: (UB + .03 + o, -31.53 - text_width("EVENT CENTER", h) / 2 + x, 6.48 + y), (1, 0, 0), h, LETTER, depth=.04)
    wf = WF((UB, P.V_S), (UB, VR))
    for s in (4.72, 5.04, 5.36):                                    # small spotlights over the joint
        m.tint = BRONZE
        m.cyl(wf.P(s, 9.42, 0), wf.P(s, 9.34, .22), .05, "paint", 8, caps=True)


def drum(m):
    """The two flights of the exit stair and the round wall in front of them."""
    (cu, cv, r), t = P.E_DRUM, P.E_DRUM_IN
    ri, z1, zl, zr = r - t, P.Z_E_DRUM, P.Z_E_LAND, 4.0             # zr: just under the roof of the low annex
    vo, vi, vb = cv - r, cv - ri, VR - .40                          # outer and inner face of the straight part; inside of the return wall
    a1, b1 = math.asin((VR - cv) / r), math.asin((vb - cv) / ri)
    h = -math.pi / 2
    k = dict(hj=[RZ], bands=REDB, dark=.18, dirt=.25)
    step = 3.0 if m.lod else .75
    m.tint = SAND
    m.pwall((UB, vo), (cu, vo), BASE, z1, vj=[62.55], zg=.1, seed=("ed0", m.mirror), **k)
    if m.mirror:
        m.pwall(None, None, BASE, z1, wf=ArcWF((cu, cv), r, h, a1), zg=0, smax=step, seed="ed1n", **k)
        m.pwall((cu + r * math.cos(a1), VR), (UR, VR), BASE, z1, zg=0, seed="ed2n", **k)
    else:                                                           # the low annex hides the rest of the round wall
        am = math.asin((P.ANNEX_LOW[2] - cv) / r)
        m.pwall(None, None, BASE, z1, wf=ArcWF((cu, cv), r, h, am), zg=0, smax=step, seed="ed1", **k)
        m.pwall(None, None, zr, z1, wf=ArcWF((cu, cv), r, am, a1), dark=.1, smax=step, seed="ed3")
        m.pwall((cu + r * math.cos(a1), VR), (UR, VR), zr, z1, dark=.1, seed="ed2")
    ue = cu + ri * math.cos(b1)
    pt = lambda q, a: (cu + q * math.cos(a), cv + q * math.sin(a))
    n = 6 if m.lod else 22
    top = tone(SAND, .97)
    quad(m, [(UB, vo, z1), (cu, vo, z1), (cu, vi, z1), (UB, vi, z1)], (0, 0, 1), top)
    for i in range(n):
        f, g = i / n, (i + 1) / n
        quad(m, [(*pt(r, h + (a1 - h) * f), z1), (*pt(r, h + (a1 - h) * g), z1), (*pt(ri, h + (b1 - h) * g), z1), (*pt(ri, h + (b1 - h) * f), z1)], (0, 0, 1), top)
    quad(m, [(*pt(r, a1), z1), (UR, VR, z1), (UR, vb, z1), (ue, vb, z1)], (0, 0, 1), top)
    if not m.lod and not m.mirror:
        w = ArcWF((cu, cv), r, h, a1)                               # a short overflow pipe
        m.tube([w.P(6.9, 3.40, -.02), w.P(6.9, 3.38, .45)], .05, "paint", 8, tone(SAND, .9))
    # inside: walls, landing, flights, the wall between them
    m.tint = tone(SAND, .95)
    m.pwall((cu, vi), (UB, vi), 0.0, z1, dark=.1, seed="ei0")
    m.pwall(None, None, zl - .05, z1, wf=ArcWF((cu, cv), ri, b1, h), dark=.1, smax=step, seed="ei1")
    m.pwall((UR, vb), (ue, vb), zl - .05, z1, dark=.1, seed="ei2")
    quad(m, [(UR, vb, zl), (UR, VR, zl), (UR, VR, z1), (UR, vb, z1)], (-1, 0, 0), SAND)
    c0, c1, y0, y1 = P.E_CHEEK
    U, L = P.E_UPPER, P.E_LOWER
    m.flight(c1, VR, U["u0"], U["z0"], U["n"], U["r"], U["t"], STEP, NOSE, g=-1, seed=("eu", m.mirror))
    ut = m.flight(vi, c0, L["u0"], L["z0"], L["n"], L["r"], L["t"], STEP, NOSE, below=1, seed=("el", m.mirror))
    ring = [(ut, vi), (cu, vi)] + [pt(ri, h + (b1 - h) * i / n) for i in range(1, n + 1)] + [(U["u0"], vb), (U["u0"], c1), (ut, c1)]
    m.flat(ring, zl, "paving", STEP)
    e = 64.35
    low = (L["z0"] - .2, zl - .1)
    quad(m, [(UB, c0, low[0]), (e, c0, low[1]), (e, c0, y1), (UB, c0, y0)], (0, -1, 0), SAND)
    quad(m, [(UB, c1, 5.6), (e, c1, low[1]), (e, c1, y1), (UB, c1, y0)], (0, 1, 0), SAND)
    quad(m, [(UB, c0, y0), (e, c0, y1), (e, c1, y1), (UB, c1, y0)], (0, 0, 1), top)
    quad(m, [(e, c0, zl), (e, c1, zl), (e, c1, y1), (e, c0, y1)], (1, 0, 0), SAND)
    if m.lod:
        return
    tu = U["u0"] - (U["n"] - 1) * U["t"]
    z0, zt = U["z0"] + U["r"] + .92, P.FLOOR_CONCOURSE + .92
    v = c1 + .28
    m.tube([(U["u0"] + .25, v, zl), (U["u0"] + .25, v, z0), (U["u0"], v, z0), (tu, v, zt), (tu - .25, v, zt), (tu - .25, v, P.FLOOR_CONCOURSE)], .022, "metal", 6, STEEL, caps=False)
    for f in (.33, .67):
        x, z = U["u0"] + (tu - U["u0"]) * f, z0 + (zt - z0) * f
        m.tube([(x, v, z - 1.05), (x, v, z)], .018, "metal", 6, STEEL, caps=False)
    for v, w, p, q in ((VR - .10, VR, (U["u0"], z0), (tu, zt)), (vi + .10, vi, (L["u0"] + .5, L["z0"] + 3 * L["r"] + .92), (ut, zl + .92)), (c0 - .10, c0, (L["u0"] + .5, L["z0"] + 3 * L["r"] + .92), (ut, zl + .92))):
        m.tube([(p[0], w, p[1]), (p[0], v, p[1]), (q[0], v, q[1]), (q[0], w, q[1])], .021, "metal", 6, STEEL, caps=False)
        for f in (.3, .7):
            x, z = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
            m.tube([(x, v, z - .02), (x, w, z - .07)], .010, "metal", 4, STEEL, caps=False)


def ring_side(m, reg):
    """South and north walls of the ring; its door leads onto the roof of the corner block."""
    zp, ug, zb = P.Z_RING, P.U_GABLE_E, P.Z_LEDGE
    d0, d1, zh = 55.22, 57.18, 11.52
    m.tint = SAND
    k = dict(hj=[9.55], dark=.24, smax=2.2)
    wf = m.pwall((ug, VR), (UB, VR), zb - .1, zp, holes=[(d0, d1, zb + .02, zh)], seed=("rs0", m.mirror), **k)
    m.pwall((UB, VR), (UR, VR), 3.2, zp, seed=("rs1", m.mirror), **k)
    if not m.lod:
        m.reveal(wf, d0 - ug, d1 - ug, zb + .02, zh, .12, SAND_D)
        w = WF((UB, VR), (UR, VR))
        m.bar(w, 1.42, 1.72, 8.84, 9.08, 0, .16, "paint", lin("#cbb98f"), "K")
    door_pair(m, reg, "door_service", "roof_door_%s" % ("north" if m.mirror else "south"), wf, d0 - ug, d1 - ug, zb + .02, zh, .04,
              "roof of the corner block", "P" if not m.mirror else "E", frame=tone(TAN, 1.15), solid=True)


def ring(m):
    """East wall of the ring, over and beside the annexes, and its roof."""
    a, b, zp = VR, N(VR), P.Z_RING
    k = dict(hj=[RZ, 9.55], vj=P.RING_JOINTS, bands=REDB, dark=.24, smax=2.4)
    m.tint = SAND
    s, l = P.ANNEX[2], P.ANNEX[3]
    m.pwall((UR, a), (UR, s), 3.9, zp, seed="re0", **k)
    m.pwall((UR, s), (UR, l), 6.0, zp, seed="re1", **k)
    v0, v1, zh = P.DOCK
    m.pwall((UR, l), (UR, b), BASE, zp, holes=[(v0, v1, BASE, zh)], dirt=.25, zg=.05, seed="re2", **k)
    ug = P.U_GABLE_E
    inner = m.coping([(ug, a), (UR, a), (UR, b), (ug, b)], 11.95, zp, [.25, .25, .25, 0], SAND)
    m.flat(inner, lambda u, v: P.Z_RING0 + (P.Z_RING1 - P.Z_RING0) * (u - ug) / (UR - ug), "plaster", MEMBRANE)
    for u0, u1, q0, q1, z1 in ((60.3, 61.8, -19.7, -18.2, 12.66), (61.3, 62.3, 10.8, 11.8, 13.3), (56.5, 57.7, -6.0, -4.8, 12.75)):
        m.tint = UNIT
        low = P.Z_RING0 + (P.Z_RING1 - P.Z_RING0) * (u1 - ug) / (UR - ug)       # the roof falls to the east: stand on its low side
        m.box(u0, u1, q0, q1, low - .03, z1, "metal", skip="B")


def annexes(m):
    u0, u1, v0, v1 = P.ANNEX
    zp, zr = P.Z_ANNEX, P.Z_ANNEX_ROOF
    k = dict(hj=[RZ], bands=REDB, dirt=.25, smax=2.2)
    m.tint = SAND
    m.pwall((u1, v0), (u1, v1), BASE, zp, vj=[-9.45, -3.78, 1.88], dark=.22, zg=.13, seed="an0", **k)
    m.pwall((u1, v1), (u0, v1), BASE, zp, dark=.22, zg=.18, seed="an1", **k)
    m.pwall((u0, v0), (u1, v0), 3.9, zp, dark=.22, seed="an2", smax=2.2)
    m.flat(m.coping([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], zr, zp, [.25, .25, .25, 0], SAND), zr, "plaster", MEMBRANE_D)
    # the low one, cut round by the stair's wall
    _, w1, b0, b1 = P.ANNEX_LOW
    (cu, cv, r), zp, zr = P.E_DRUM, P.Z_LOW, P.Z_LOW_ROOF
    ang = lambda v: math.asin((v - cv) / r)
    xs = cu + r * math.cos(ang(b0))
    m.pwall((xs - .1, b0), (w1, b0), BASE, zp, dark=.2, zg=.05, seed="al0", **k)
    m.pwall((w1, b0), (w1, b1), BASE, zp, dark=.2, zg=.08, vj=[-19.2], seed="al1", **k)
    n = 4 if m.lod else 10
    arc = [(cu + r * math.cos(a), cv + r * math.sin(a)) for a in [ang(VR) + (ang(b0) - ang(VR)) * i / n for i in range(n + 1)]]
    m.flat([(UR, b1), (UR, VR)] + arc + [(w1, b0), (w1, b1)], zr, "plaster", MEMBRANE_D)
    top, t = tone(SAND, .97), .25
    quad(m, [(xs - .1, b0, zr - .1), (xs - .1, b0 + t, zr - .1), (xs - .1, b0 + t, zp), (xs - .1, b0, zp)], (-1, 0, 0), SAND)         # the parapet's end over the round wall
    for lo, hi, c in ((BASE, RZ, RED), (RZ, zp, SAND)):                                                                     # it stands out a little past the high annex
        quad(m, [(u1, b1, lo), (w1, b1, lo), (w1, b1, hi), (u1, b1, hi)], (0, 1, 0), c)
    quad(m, [(xs - .1, b0, zp), (w1, b0, zp), (w1 - t, b0 + t, zp), (xs - .1, b0 + t, zp)], (0, 0, 1), top)
    quad(m, [(w1, b0, zp), (w1, b1, zp), (w1 - t, b1, zp), (w1 - t, b0 + t, zp)], (0, 0, 1), top)
    quad(m, [(xs - .1, b0 + t, zr), (w1 - t, b0 + t, zr), (w1 - t, b0 + t, zp), (xs - .1, b0 + t, zp)], (0, 1, 0), tone(SAND, .85))
    quad(m, [(w1 - t, b0 + t, zr), (w1 - t, b1, zr), (w1 - t, b1, zp), (w1 - t, b0 + t, zp)], (-1, 0, 0), tone(SAND, .85))


def dock(m, reg, paving):
    """The covered loading dock in the ring's east wall: two shutters on a slanted back wall."""
    v0, v1, zh = P.DOCK
    ub, vk, uk = 56.2, 15.2, 61.73
    if m.lod:
        quad(m, [(UR - .9, v0, BASE), (UR - .9, v1, BASE), (UR - .9, v1, zh), (UR - .9, v0, zh)], (1, 0, 0), tone(TAN, .55))
        quad(m, [(UR - .9, v0, zh), (UR, v0, zh), (UR, v1, zh), (UR - .9, v1, zh)], (0, 0, -1), SHADOW)
        for v, g in ((v0, 1), (v1, -1)):
            quad(m, [(UR - .9, v, BASE), (UR, v, BASE), (UR, v, zh), (UR - .9, v, zh)], (0, g, 0), SAND_D)
        return
    k = math.ceil(v1 - v0)
    lip = [(UR + .02, v0 + (v1 - v0) * i / k) for i in range(k + 1)]
    ring = [(uk, v0)] + lip + [(ub, v1), (ub, vk)]
    m.flat(ring, zh, "plaster", tone(SAND_D, .8), up=False)
    m.sheet(lambda a, b, o: (a, b, paving(a, b) + o), ring, (0, 0, 1), mat="paving", col=CONCRETE, seed="dk", fine=1.5, jw=.014, jd=.008, gk=.6,
            grooves=[[(ub + .1, 18.4), (UR, 18.4)], [(59.8, 11.0), (59.8, v1 - .05)]])
    for a, b in zip(lip[:-1], lip[1:]):                                      # its edge toward the drive
        m.poly([(*a, paving(*a) - .30), (*b, paving(*b) - .30), (*b, paving(*b)), (*a, paving(*a))], "paving", (1, 0, 0), col=tone(CONCRETE, .8))
    k = dict(bands=REDB, dark=0, dirt=.3, zg=.1)
    m.tint = SAND_D
    m.pwall((UR, v0), (uk, v0), BASE, zh, seed="dk1", **k)
    m.pwall((ub, vk), (ub, v1), BASE, zh, seed="dk2", **k)
    m.pwall((ub, v1), (UR, v1), BASE, zh, seed="dk3", **k)
    sill, top = .12, 4.50
    spans = [(.45, 4.11), (4.62, 8.28)]
    wf = m.pwall((uk, v0), (ub, vk), BASE, zh, holes=[(a, b, sill, top) for a, b in spans], seed="dk4", **k)
    for i, (a, b) in enumerate(spans):
        m.reveal(wf, a, b, sill, top, .20, SAND_D)
        with m.obj("door_service"):
            c, q = tone(TAN, 1.05), 8
            for j in range(q):
                z = sill + .01 + (top - sill - .02) * j / q
                m.bar(wf, a + .02, b - .02, z, z + (top - sill - .02) / q - .012, -.16, -.12, "paint", tone(c, .97 + .06 * rnd("sh", i, j)), "LR")
            quad(m, [wf.P(a - .02, sill - .02, -.145), wf.P(b + .02, sill - .02, -.145), wf.P(b + .02, top + .02, -.145), wf.P(a - .02, top + .02, -.145)], wf.n3(), tone(c, .5), "paint")
        rec = reg.door(m, wf, a, b, sill, top, id="dock_%d" % (i + 1), group="door_service", leadsTo="loading dock, arena floor level", source="T", kind="shutter", leaves=[])
        hp = wf.P(a, sill, -.14)
        rec["leaves"].append(dict(hinge=(hp[0], hp[1], top), width=b - a, height=top - sill, thickness=.04, hingeSide="T", opens="up", object="door_service"))
        m.bar(wf, (a + b) / 2 - .2, (a + b) / 2 + .2, zh - .055, zh - .005, .5, .75, "lens", lin("#d8d5c8"), "T")


def yard(m):
    """Red wall beside the hedge, bollards, and the steel fence round the bicycle racks under the overhang."""
    (u0, z0), (u1, z1) = P.YARD_WALL
    v, t = -24.3, .25
    quad(m, [(u0, v, BASE), (u1, v, BASE), (u1, v, z1), (u0, v, z0)], (0, -1, 0), RED)
    quad(m, [(u0, v + t, BASE), (u1, v + t, BASE), (u1, v + t, z1), (u0, v + t, z0)], (0, 1, 0), RED)
    quad(m, [(u1, v, BASE), (u1, v + t, BASE), (u1, v + t, z1), (u1, v, z1)], (1, 0, 0), RED)
    quad(m, [(u0, v, z0), (u1, v, z1), (u1, v + t, z1), (u0, v + t, z0)], (0, 0, 1), RED_D)
    a, b, w, h = P.FENCE
    if m.lod:
        m.railing((a, w), (b, w), .1, h, BLACK)
        return
    for p, q, k in (((a, w), (b, w), 11), ((b, w), (b, P.V_RECESS - .02), 2), ((a, P.V_RECESS - .02), (a, w), 2)):
        m.railing(p, q, .12, h, BLACK, step=.13, posts=k)
    for u in [a + (b - a) * i / 10 for i in range(11)]:             # posts down to the ground
        m.tint = BLACK
        m.box(u - .03, u + .03, w - .03, w + .03, -.1, h + .04, "paint", skip="B")
    for u, q in P.BOLLARDS:
        m.tint = YELLOW
        m.cyl((u, q, -.15), (u, q, 1.36), .075, "paint", 12)
        m.cyl((u, q, 1.36), (u, q, 1.41), .075, "paint", 12, caps=True, r1=.045)
    p, q = P.BOLLARDS[1], P.BOLLARDS[3]
    m.tube([(p[0] + (q[0] - p[0]) * i / 8, p[1] + (q[1] - p[1]) * i / 8, 1.0 - .45 * (1 - (i / 4 - 1) ** 2)) for i in range(9)], .012, "metal", 5, lin("#8a5a44"))


def build(m, reg, paving):
    for side in (False, True):
        m.mirror = side
        corner_block(m, reg)
        drum(m)
        ring_side(m, reg)
    m.mirror = False
    ring(m)
    annexes(m)
    dock(m, reg, paving)
    yard(m)
