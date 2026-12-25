"""The entrance court: paving with its dark chevrons, the lawn, the flower bed and the round planters. The paving follows the
game's terrain a few centimetres above it."""
import math

import params as P
from kit import ArcWF, in_poly, rnd, seg_dist, tone
from look import BRICK, CONCRETE, COURT, GRASS, NOSE, SAND, SOIL

V0 = P.V0


def outline(k):
    """Edge of the paved court against the building, counter-clockwise from the south-west pylon."""
    uA, uB, uC = [d[0] for d in P.LOWER_DOORS]
    vA, vB = P.LOWER_STEPS
    cu, cv, r = P.N_DRUM
    um, vm0, vm1 = P.MEDAL[0], P.MEDAL[2], P.MEDAL[3]
    vs = cv - r                                                        # south face of the north stair's cheek
    arc = [(cu + r * math.cos(-math.pi / 2 * (i / k)), cv + r * math.sin(-math.pi / 2 * (i / k))) for i in range(k + 1)]
    return [(P.U_COURT_W, P.PYLON_S[1]), (P.PYLON_U1, P.PYLON_S[1]), (P.PYLON_U1, P.V_COURT_S), (um, P.V_COURT_S), (P.U_LEANTO_DOOR, P.V_COURT_S),
            (P.U_LEANTO_DOOR, P.V_LEANTO_RECESS), (um, P.V_LEANTO_RECESS), (um, vm1), (uC, vm1), (uC, vB), (uB, vB), (uB, vA), (uA, vA), (uA, P.V_COURT_N),
            (cu + r, P.V_COURT_N)] + arc + [(P.PYLON_U1, vs), (P.PYLON_U1, P.PYLON_N[0]), (P.U_COURT_W, P.PYLON_N[0])]


def bed():
    um = P.MEDAL[0]
    return [(-56.95, -14.40), (um, -14.40), (um, -4.50), (-56.95, -4.50)]


def lawn():
    return list(P.LAWN)[::-1]                                          # counter-clockwise


def nodes(frame, ring, step=1):
    """Points of the terrain's grid inside a ring, so the paving bends where the ground does."""
    gx = [frame.grid_to_game(*p) for p in ring]
    x0, x1 = math.floor(min(p[0] for p in gx)), math.ceil(max(p[0] for p in gx))
    z0, z1 = math.floor(min(p[1] for p in gx)), math.ceil(max(p[1] for p in gx))
    out = []
    for z in range(z0, z1 + 1, step):
        for x in range(x0, x1 + 1, step):
            q = frame.game_to_grid(x, z)
            if in_poly(*q, ring) and min(seg_dist(*q, ring[i - 1], ring[i]) for i in range(len(ring))) > .25:
                out.append(q)
    return out


def bent(line, edge, step=1.0):
    """A line cut into short pieces inside the court, so that it follows the ground too."""
    out = [line[0]]
    for a, b in zip(line[:-1], line[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        for i in range(1, n + 1):
            p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            if i == n or in_poly(*p, edge) and min(seg_dist(*p, edge[j - 1], edge[j]) for j in range(len(edge))) > .1:
                out.append(p)
    return out


def band_at(u, v):
    """True on the dark bands."""
    if any(a < u < b for a, b in P.BORDER):
        return True
    if u < P.BORDER[1][1]:
        return False
    a, step, w = P.CHEVRON
    d = ((u + abs(v - V0) - a) / step + .5) % 1.0 - .5
    return abs(d) * step / math.sqrt(2) < w / 2


def surface(m, frame, paving):
    lift = .06 if m.lod else 0.0                                       # seen from far away, so it needs more distance to the ground
    h = lambda a, b, o=0.0: (a, b, paving(a, b) + lift + o)
    edge = outline(4 if m.lod else 12)
    inside = lambda u, v: in_poly(u, v, edge)
    grass, soil = lawn(), bed()
    strip = [(-78.90, -15.60), (P.PYLON_U1, -15.60), (P.PYLON_U1, P.V_COURT_S), (P.U_LEANTO_DOOR, P.V_COURT_S), (P.U_LEANTO_DOOR, P.V_LEANTO_RECESS),
             (-56.95, P.V_LEANTO_RECESS), (-56.95, -15.60)]
    lines = []
    if not m.lod:
        a, step, w = P.CHEVRON
        q = w / math.sqrt(2)
        for k in range(0, 8):
            for s in (-q, q):
                u = a + step * k + s
                lines.append([(u - 30.0, V0 - 30.0), (u, V0), (u - 30.0, V0 + 30.0)])
        for b in P.BORDER:
            lines += [[(u, -18.0), (u, 8.0)] for u in b]

    def col(a, b):
        if in_poly(a, b, grass):
            return tone(GRASS, .9 + .2 * rnd("gr", round(a, 1), round(b, 1)))
        if in_poly(a, b, soil):
            return tone(SOIL, .85 + .3 * rnd("so", round(a, 1), round(b, 1)))
        if in_poly(a, b, strip):
            return tone(CONCRETE, .96 + .08 * rnd("st", round(a, 1), round(b, 1)))
        if m.lod:
            return COURT
        k = .95 + .10 * rnd("co", round(a, 1), round(b, 1))
        return tone(BRICK if band_at(a, b) else COURT, k)

    lines += [grass + grass[:1], soil + soil[:1], [p for p in strip] + strip[:1]]
    lines = [bent(q, edge, 2.0 if m.lod else 1.0) for q in lines]
    rim = []                                                           # the edge follows the ground as well
    for i in range(len(edge)):
        a, b = edge[i], edge[(i + 1) % len(edge)]
        k = max(1, math.ceil(math.dist(a, b) / (2.5 if m.lod else 1.0)))
        rim += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
    m.sheet(h, rim, (0, 0, 1), mat="paving", col=col, seed="court", lines=lines, extra=nodes(frame, edge, 3 if m.lod else 2))
    n = 1 if m.lod else 24                                             # its edge along the paseo
    u, v0, v1 = P.U_COURT_W, P.PYLON_S[1], P.PYLON_N[0]
    for i in range(n):
        a, b = v0 + (v1 - v0) * i / n, v0 + (v1 - v0) * (i + 1) / n
        m.poly([(u, b, h(u, b)[2] - .30), (u, a, h(u, a)[2] - .30), h(u, a), h(u, b)], "paving", (-1, 0, 0), col=tone(COURT, .8))
    del inside


def planter(m, u, v, z, seed):
    """A round precast planter: the rim is set back a little above a shadow line."""
    r, h = P.PLANTER_R, P.PLANTER_H
    col = tone(SAND, .98)
    m.tint = col
    k = 10 if m.lod else 28
    ring = lambda q: [(u + q * math.cos(2 * math.pi * i / k), v + q * math.sin(2 * math.pi * i / k)) for i in range(k)]
    if m.lod:
        m.pwall(None, None, z - .1, z + h, wf=ArcWF((u, v), r, 0.0, 2 * math.pi), smax=.65, seed=seed)
        m.flat(ring(r), z + h, "paving", SOIL)
        return
    step = 2 * math.pi * r / k * 1.02
    m.pwall(None, None, z - .15, z + h - .16, wf=ArcWF((u, v), r, 0.0, 2 * math.pi), dark=0, dirt=.22, zg=z, smax=step, seed=(seed, 0))
    m.pwall(None, None, z + h - .16, z + h, wf=ArcWF((u, v), r - .03, 0.0, 2 * math.pi), dark=.12, smax=step, seed=(seed, 1))
    m.pwall(None, None, z + h - .14, z + h, wf=ArcWF((u, v), r - .16, 2 * math.pi, 0.0), dark=.1, smax=step, seed=(seed, 2))
    a, b, c = ring(r), ring(r - .03), ring(r - .16)
    for i in range(k):
        j = (i + 1) % k
        m.poly([(*a[i], z + h - .16), (*a[j], z + h - .16), (*b[j], z + h - .16), (*b[i], z + h - .16)], "plaster", (0, 0, 1), col=tone(col, .7))
        m.poly([(*b[i], z + h), (*b[j], z + h), (*c[j], z + h), (*c[i], z + h)], "plaster", (0, 0, 1), col=col)
    m.flat(c, z + h - .13, "paving", SOIL)


def build(m, frame, paving):
    m.mirror = False
    surface(m, frame, paving)
    for i, (u, v) in enumerate(P.PLANTERS):
        planter(m, u, v, paving(u, v), ("pl", i))
    if not m.lod:                                                      # low concrete step in front of the garden door
        z = paving(-56.6, -15.6)
        m.tint = tone(NOSE, .95)
        m.box(-57.25, -56.27, -16.45, -14.80, z - .2, z + .02, "paving", skip="B")
