"""The pool deck: paving, pool edges, water, perimeter wall and gate, umbrellas, loungers, bleachers, lamp posts and the two service
buildings. (Called site_ because Python has a module `site`.)"""
import json
import math
import os

import look as K
import params as P
import tex
from kit import AB, FE, FN, FS, FW, clip, in_poly, lin, rect, ring_offset, rnd, seg_dist, tone
from lib import footprint
from north import G
from pool import lower_line
from terrain import DATA, Terrain

FR = footprint.Frame(P.ANCHOR, P.THETA)
_T = Terrain()
DECK = P.DECK                       # flat; structure.json asks for the ground under it to go down (structure.py)


def ground(u, v):
    """Height of the unpatched ground of the game."""
    return _T.at(*FR.grid_to_game(u, v))


def area(id_):
    with open(os.path.join(DATA, "areas.json"), encoding="utf-8") as f:
        a = next(x for x in json.load(f) if x["id"] == id_)
    r = [FR.game_to_grid(x, z) for x, z in a["polygon"]["outer"]]
    s = sum(r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1] for i in range(len(r)))
    return r if s > 0 else r[::-1]


def rounded(ring, r, seg=5):
    """Every corner replaced by a small curve that starts r (or less) before it."""
    out = []
    n = len(ring)
    for i in range(n):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        la, lc = math.dist(a, b), math.dist(b, c)
        ra, rc = min(r, la * 0.48), min(r, lc * 0.48)
        p = (b[0] + (a[0] - b[0]) * ra / la, b[1] + (a[1] - b[1]) * ra / la)
        q = (b[0] + (c[0] - b[0]) * rc / lc, b[1] + (c[1] - b[1]) * rc / lc)
        for k in range(seg + 1):
            t = k / seg
            out.append(tuple((1 - t) ** 2 * p[j] + 2 * t * (1 - t) * b[j] + t * t * q[j] for j in (0, 1)))
    clean = [out[0]]
    for p in out[1:]:
        if math.dist(p, clean[-1]) > 0.05:
            clean.append(p)
    return clean if math.dist(clean[0], clean[-1]) > 0.05 else clean[:-1]


def build(m, reg):
    rec, lap = ring_offset(rounded(area(P.POOL_REC), 2.4, 4 if not m.lod else 2), -0.15), ring_offset(rounded(area(P.POOL_LAP), 0.3, 2), -0.15)
    if m.lod:
        lap = ring_offset(area(P.POOL_LAP), -0.15)
    lawns = [area(i) for i in P.LAWNS]
    deck(m, rec, lap, lawns)
    pools(m, rec, lap)
    walls(m)
    service(m)
    bleachers(m)
    furniture(m, rec, lap)


def deck_ring():
    low = [p[0] for p in lower_line()] + [(4.1, P.P_WALL)]
    return [(-15.4, -48.4), (58.5, -48.4), (58.5, -40.7), (96.4, -40.7), (96.4, 19.8), (63.8, 19.8), (63.8, 32.0), (59.55, 32.0), (59.55, -2.5), (61.2, -2.5), (61.2, -19.65),
            (43.1, -19.65), (43.1, P.P_WALL)] + low[::-1] + [(-15.4, -32.2)]


def deck(m, rec, lap, lawns):
    ring = deck_ring()
    bed = [(-14.6, -48.3), (42.6, -48.3), (42.6, -45.6), (-14.6, -45.6)]
    cop = [ring_offset(r, -0.60) for r in (rec, lap)]
    holes = cop + lawns + [bed]
    paver = [(43.6, -20.4), (43.6, -27.0), (55.0, -27.0), (55.0, -20.4)]
    joints = []
    if not m.lod:
        joints = [[(u, -49.0), (u, 33.0)] for u in [x * 3.05 - 12.0 for x in range(36)]] + [[(-16.0, v), (97.0, v)] for v in [x * 3.05 - 47.0 for x in range(27)]]
    tones = {}

    def col(a, b):
        k = (int(math.floor((a + 12.0) / 3.05)), int(math.floor((b + 47.0) / 3.05)))
        if k not in tones:
            tones[k] = 1.0 + 0.07 * (rnd("slab", *k) - 0.5)
        return tone(K.PAVER if in_poly(a, b, paver) else K.DECK, tones[k])

    f = lambda a, b, o: (a, b, DECK + o)
    m.sheet(f, ring, (0, 0, 1), holes=holes, grooves=joints, mat="conc", col=col, jd=0.0, jw=0.024, gk=0.66, lines=[] if m.lod else [paver + paver[:1]])
    # planting strip along the wall, with a low curb
    m.flat(bed, DECK - 0.02, "matte" if not m.lod else "conc", K.SOIL)


STEPS = (((47.62, -38.0), (45.76, -31.75)), ((47.98, -38.0), (46.18, -31.9)), ((48.33, -37.95), (46.58, -32.0)), ((48.62, -37.6), (46.98, -31.95)))
RAILS = (((47.42, -36.80), (49.23, -35.68)), ((46.27, -33.08), (48.11, -31.94)))


def pools(m, rec, lap):
    """Rims, basins and the water, one flat object `water_pool`."""
    rim = tone(K.DECK, tex.MEAN)
    for name, ring, z, bed in (("rec", rec, P.WATER_REC, P.BED_REC), ("lap", lap, P.WATER_LAP, P.BED_LAP)):
        n = len(ring)
        # from the edge outward: blue tile, grey grating, blue line, concrete (photos 03, 19); the 50 m pool has a pale stone edge
        steps = [(0.0, 0.10, K.TILEBLUE), (0.10, 0.36, K.GRATE), (0.36, 0.44, K.TILEBLUE), (0.44, 0.60, rim)] if name == "rec" else [(0.0, 0.30, K.EDGE), (0.30, 0.60, rim)]
        if m.lod:
            steps = [(0.0, 0.10, K.TILEBLUE), (0.10, 0.60, K.GRATE)] if name == "rec" else [(0.0, 0.60, K.EDGE)]
        for a, b, c in steps:
            ra, rb = ring_offset(ring, -a) if a else ring, ring_offset(ring, -b)
            for i in range(n):
                j = (i + 1) % n
                m.poly([(*ra[i], DECK), (*ra[j], DECK), (*rb[j], DECK), (*rb[i], DECK)], "paint", (0, 0, 1), col=c)
        with m.obj("water_pool"):
            m.flat(ring, z, "water", K.WATER_FAR if m.lod else (1.0, 1.0, 1.0))
        if m.lod:
            continue
        # ---- basin: a band of tile at the water line, pale walls, a bed that darkens with depth, dark lane lines
        bands = ((DECK, z - .16, K.TILEBLUE), (z - .16, bed, K.BASIN)) if name == "rec" else ((DECK, 0.02, K.EDGE), (0.02, z - .02, K.SLATE_D), (z - .02, bed, K.BASIN_D))
        for i in range(n):
            a, b = ring[i - 1], ring[i]
            for z1, z0, c in bands:
                m.poly([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], "paint", (a[1] - b[1], b[0] - a[0], 0), col=c)
        x0, x1 = min(p[0] for p in ring), max(p[0] for p in ring)
        y0, y1 = min(p[1] for p in ring), max(p[1] for p in ring)
        floor = ring
        if name == "rec":
            lanes = [rect(0.6, 17.5, v - .12, v + .12) for v in (-31.2, -33.6, -36.0, -38.4)]
            floor = beach(m, ring, bed)
        else:
            lanes = [rect(x0 + 1.4, x1 - 1.4, v - .13, v + .13) for v in [y0 + 1.6 + 2.28 * i for i in range(21)]]
        lines = [[tuple(p) for p in l + l[:1]] for l in lanes]
        shallow, deep = (K.BASIN, K.BASIN_M) if name == "rec" else (K.BASIN_M, K.BASIN_D)

        def col(a, b, lanes=lanes, ring=ring, shallow=shallow, deep=deep):
            if any(in_poly(a, b, l) for l in lanes):
                return K.LANE
            d = min(seg_dist(a, b, ring[i - 1], ring[i]) for i in range(len(ring)))
            return tuple(x + (y - x) * min(1.0, d / 5.0) for x, y in zip(shallow, deep))

        pts = [(x0 + 2.5 * i, y0 + 2.5 * j) for i in range(1, int((x1 - x0) / 2.5) + 1) for j in range(1, int((y1 - y0) / 2.5) + 1)]
        pts = [p for p in pts if in_poly(*p, floor) and min(seg_dist(*p, floor[i - 1], floor[i]) for i in range(len(floor))) > 0.6 and not any(in_poly(*p, l) for l in lanes)]
        m.sheet(lambda a, b, o, bed=bed: (a, b, bed), floor, (0, 0, 1), mat="paint", col=col, lines=lines, extra=pts)
    if m.lod:
        return
    zr = P.WATER_REC
    for a, b in RAILS:                                                      # bent handrails at the steps
        q = lambda t, h: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, zr + h)
        m.tube([q(0, -.02), q(0, .52), q(.06, .62), q(.62, .92), q(.95, .86), q(1, .76), q(1, 0)], 0.022, "metal", 6, K.STEEL, caps=False)


def beach(m, ring, bed):
    """The four steps at the east end, each with a dark edge. Returns what is left of the bed."""
    treads = [bed + (P.WATER_REC - 0.10 - bed) * k / 4 for k in (1, 2, 3, 4)]
    left = ring
    for k, (a, b) in enumerate(STEPS):
        nxt = STEPS[k + 1] if k < 3 else None
        d = (b[0] - a[0], b[1] - a[1])
        far = lambda p, q: ((p[0] - 9 * (q[0] - p[0]), p[1] - 9 * (q[1] - p[1])), (q[0] + 9 * (q[0] - p[0]), q[1] + 9 * (q[1] - p[1])))
        a1, b1 = far(a, b)
        part = clip(ring, b1, a1)                                          # everything east of this edge
        if nxt:
            c1, d1 = far(*nxt)
            part = clip(part, c1, d1)
        e0, e1 = (a1[0] + .11, a1[1]), (b1[0] + .11, b1[1])
        z = treads[k]
        for q, c in ((clip(part, e0, e1), K.LANE), (clip(part, e1, e0), K.BASIN)):
            if len(q) > 2:
                m.poly([(*p, z) for p in q], "paint", (0, 0, 1), col=c)
        edge = [p for p in part if abs((p[0] - a[0]) * d[1] - (p[1] - a[1]) * d[0]) < 1e-4 * math.hypot(*d) * 10]
        if len(edge) > 1:
            p, q = min(edge, key=lambda t: t[1]), max(edge, key=lambda t: t[1])
            z0 = treads[k - 1] if k else bed
            m.poly([(*p, z0), (*q, z0), (*q, z), (*p, z)], "paint", (-1, 0, 0), col=K.BASIN_M)
        if k == 0:
            left = clip(ring, a1, b1)
    return left


def walls(m):
    """White wall with metal panels on top round the deck; double gate toward the service lane."""
    lod = m.lod

    def run(fr, a0, a1, top=2.25, panel=3.12):
        m.bar(fr, a0, a1, G, top, -0.24, 0.0, "conc", K.WHITEWALL, "B")
        n = max(1, int(round((a1 - a0) / 3.05)))
        w = (a1 - a0) / n
        for i in range(n):
            x = a0 + i * w
            m.bar(fr, x + .10, x + w - .10, top + .12, panel, -0.14, -0.10, "satin", K.METAL if lod else K.UNIT, "TBLR" if lod else "")
            if not lod:
                for q in (x + .4, x + w - .4):
                    m.bar(fr, q - .03, q + .03, top, top + .14, -0.15, -0.09, "satin", K.SLATE, "TB")

    run(FN(-48.4), -14.9, 42.6)
    run(FW(96.4), -40.7, 19.8, 2.45, 3.25)
    # gate and pickets between the wall and the south service building
    f = FN(-48.45)
    for a in (42.75, 50.4, 58.35):
        m.bar(f, a - .08, a + .08, G, 3.30, -.16, 0, "satin", K.SLATE, "B")
    for z in (0.28, 3.05):
        m.bar(f, 42.75, 58.35, z, z + .06, -.10, -.05, "satin", K.SLATE, "LR")
    if lod:
        m.quad(f, 42.75, 58.35, .3, 3.05, "satin", tone(K.SLATE, 1.6), o=-.08)
    else:
        for i in range(1, 122):
            a = 42.75 + 15.6 * i / 122
            m.bar(f, a - .011, a + .011, .34, 3.05, -.085, -.063, "satin", K.SLATE, "TB")
    # tall floodlight masts (lidar) and the lights of the deck (photo)
    for u, v, h in ((8.5, -49.3, 15.7), (38.0, -49.3, 15.7), (97.0, -22.5, 15.6), (97.0, 2.6, 15.6)):
        m.tube([(u, v, G), (u, v, 7.0), (u, v, h)], 0.10, "metal", 8, K.STEEL, caps=False)
        s = 1 if v < -40 else 0
        x, y = (.30, .11) if s else (.11, .30)
        m.block(u - x, u + x, v - y, v + y, h - .10, h + .06, "satin", K.POLE)              # arm that carries the two lights
        for k in (-0.55, 0.55):
            if s:
                m.block(u + k - .32, u + k + .32, v - .05, v + .35, h - .25, h + .22, "satin", K.POLE)
            else:
                m.block(u - .35, u + .05, v + k - .32, v + k + .32, h - .25, h + .22, "satin", K.POLE)
        if lod:
            m.block(u - .08, u + .08, v - .08, v + .08, G, h, "satin", K.STEEL, "B")


def lamp_post(m, u, v, h=5.1):
    """Slim dark post with a V-shaped head."""
    from entrance import glow
    z = DECK
    m.tube([(u, v, z), (u, v, z + 1.0)], 0.085, "satin", 8, K.POLE, caps=False)
    m.tube([(u, v, z + 1.0), (u, v, z + h - .55)], 0.06, "satin", 8, K.POLE, caps=False)
    for s in (-1, 1):
        m.tube([(u, v, z + h - .60), (u + .05 * s, v, z + h - .35), (u + .30 * s, v, z + h)], 0.035, "satin", 6, K.POLE)
    m.block(u - .34, u + .34, v - .10, v + .10, z + h, z + h + .045, "satin", K.POLE)
    glow(m, [(u - .30, v - .08, z + h - .003), (u + .30, v - .08, z + h - .003), (u + .30, v + .08, z + h - .003), (u - .30, v + .08, z + h - .003)], (0, 0, -1))


def umbrella(m, u, v, opened, r=1.5):
    z = DECK
    m.block(u - .28, u + .28, v - .28, v + .28, z, z + .07, "matte", K.POLE, "B")
    m.tube([(u, v, z), (u, v, z + 2.75)], 0.022, "metal", 6, K.STEEL, caps=False)
    c = K.BLUE
    n = 8
    if opened:
        a = [(u + r * math.cos(2 * math.pi * (i + .5) / n), v + r * math.sin(2 * math.pi * (i + .5) / n), z + 2.15) for i in range(n)]
        t = (u, v, z + 2.72)
        for i in range(n):
            q = [a[i], a[(i + 1) % n], t]
            m.poly(q, "matte", (0, 0, 1), col=tone(c, 1.0 + .12 * ((i % 3) - 1)))
            m.poly(q, "matte", (0, 0, -1), col=tone(c, 0.55))
    else:
        rings = [[(u + q * math.cos(2 * math.pi * i / 6), v + q * math.sin(2 * math.pi * i / 6), z + h) for i in range(6)] for q, h in ((.12, 1.05), (.17, 1.35), (.10, 2.2), (.02, 2.72))]
        for a, b in zip(rings, rings[1:]):
            for i in range(6):
                j = (i + 1) % 6
                m.poly([a[i], a[j], b[j], b[i]], "matte", (a[i][0] + a[j][0] - 2 * u, a[i][1] + a[j][1] - 2 * v, 0), col=c)
        m.poly(rings[0], "matte", (0, 0, -1), col=tone(c, .5))


def lounger(m, u, v, deg):
    """White sling chair, head toward `deg` (0 = campus east, 90 = campus north)."""
    z = DECK
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    Q = lambda x, y, h: (u + c * x - s * y, v + s * x + c * y, z + h)
    w = 0.31
    prof = [(-0.98, 0.31), (0.30, 0.34), (0.92, 0.72)]
    for (x0, h0), (x1, h1) in zip(prof, prof[1:]):
        q = [Q(x0, -w, h0), Q(x1, -w, h1), Q(x1, w, h1), Q(x0, w, h0)]
        m.poly(q, "matte", (0, 0, 1), col=K.WHITE)
        m.poly([(a, b, h - .02) for a, b, h in q], "matte", (0, 0, -1), col=tone(K.WHITE, .6))
    for y in (-w, w):
        m.tube([Q(x, y, h) for x, h in prof], 0.018, "metal", 4, K.STEEL, caps=False)
        for x in (-0.8, 0.25):
            m.tube([Q(x, y, .32), Q(x + (.12 if x > 0 else -.08), y, 0)], 0.015, "metal", 4, K.STEEL, caps=False)


def guard_stand(m, u, v, deg):
    z = DECK
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    Q = lambda x, y, h: (u + c * x - s * y, v + s * x + c * y, z + h)
    for x, y in ((-.55, -.5), (.75, -.5), (.75, .5), (-.55, .5)):
        m.tube([Q(x, y, 0), Q(x * .45, y * .55, 1.75)], 0.022, "metal", 5, K.STEEL, caps=False)
    for h in (.45, .9, 1.35):
        k = 1 - .5 * h / 1.75
        m.tube([Q(.75 * k + .02, -.5 * k, h), Q(.75 * k + .02, .5 * k, h)], .018, "metal", 5, K.STEEL)
    seat = [Q(-.3, -.32, 1.75), Q(.4, -.32, 1.75), Q(.4, .32, 1.75), Q(-.3, .32, 1.75)]
    back = [Q(-.3, -.3, 1.75), Q(-.3, .3, 1.75), Q(-.42, .3, 2.3), Q(-.42, -.3, 2.3)]
    for q, n in ((seat, (0, 0, 1)), (back, (c, s, 0))):
        m.poly(q, "paint", n, col=K.WHITE)
        m.poly([(a, b, h - .03) for a, b, h in q], "paint", tuple(-x for x in n), col=tone(K.WHITE, .7))


def bleachers(m):
    """Five rows of aluminium benches against a cream wall, on the west side of the 50 m pool."""
    v0, v1 = -19.5, 15.3
    m.block(62.15, 62.40, v0, v1, G, 3.18, "conc", K.CREAM, "B")
    rows = [(62.75 + 0.70 * i, 2.08 - 0.42 * i) for i in range(5)]
    if m.lod:
        m.poly([(62.4, v0, 2.2), (66.0, v0, 0.2), (66.0, v1, 0.2), (62.4, v1, 2.2)], "satin", (0.5, 0, 1), col=K.STEEL)
        return
    e = FE(0.0)
    n = 6
    w = (v1 - v0 - 0.9 * (n - 1)) / n
    for k in range(n):
        a = v0 + k * (w + 0.9)
        for u, z in rows:
            m.bar(e, a, a + w, z - .04, z, u - .13, u + .15, "metal", K.STEEL, "K")
            if z > 0.5:
                m.bar(e, a, a + w, z - .36, z - .33, u + .20, u + .58, "metal", tone(K.STEEL, .85), "K")
                m.quad(e, a, a + w, z - .33, z - .10, "matte", K.SLATE_D, o=u - .10)
        for a1 in (a + .25, a + w / 2, a + w - .25):
            m.poly([(62.5, a1, .15), (66.0, a1, .15), (66.0, a1, .2), (62.5, a1, 2.05)], "satin", (0, -1, 0), col=K.POLE)
            m.poly([(62.5, a1 + .05, .15), (66.0, a1 + .05, .15), (66.0, a1 + .05, .2), (62.5, a1 + .05, 2.05)], "satin", (0, 1, 0), col=K.POLE)


def furniture(m, rec, lap):
    if m.lod:
        for u, v in ((-5.0, -31.0), (-5.0, -35.0), (6.0, -46.0), (12.0, -46.0), (18.0, -46.0), (24.0, -46.0), (30.0, -46.0), (38.0, -23.6), (41.5, -28.5)):
            z = DECK + 2.2
            m.poly([(u - 1.3, v - 1.3, z), (u + 1.3, v - 1.3, z), (u + 1.3, v + 1.3, z), (u - 1.3, v + 1.3, z)], "matte", (0, 0, 1), col=K.BLUE)
        return
    for u, v in ((39.0, -29.7), (36.8, -24.4), (44.7, -26.9), (54.4, -23.8), (38.9, -45.2), (25.1, -45.2), (11.0, -45.2), (-2.5, -45.2)):
        lamp_post(m, u, v)
    for u, v in ((-5.0, -31.0), (-5.0, -35.0), (-4.9, -41.0), (4.5, -24.9), (38.0, -23.2), (41.5, -28.2), (29.0, -39.6), (33.0, -38.6)) + tuple((6.0 + 6.2 * i, -44.4) for i in range(6)):
        umbrella(m, u, v, True)
    for u, v in ((38.7, -31.0), (24.0, -38.9), (9.1, -44.4), (21.5, -44.4), (33.9, -44.4), (53.0, -27.6), (55.2, -29.8), (60.6, -34.4)):
        umbrella(m, u, v, False)
    for i in range(17):
        lounger(m, 7.0 + 1.75 * i, -43.75, -90)
    for i in range(9):
        lounger(m, -4.1, -30.0 - 1.35 * i, 180)
    for i in range(8):
        lounger(m, 6.6 + 1.25 * i, -22.3, 78)
    for i in range(7):
        lounger(m, 25.0 + 1.35 * i, -38.7 + 0.12 * i, -95)
    for i in range(6):
        lounger(m, 52.6 + 1.15 * i, -28.4 - 0.95 * i, 40)
    for u, v, d in ((36.0, -36.7, 60), (21.6, -23.2, -90), (68.6, -20.0, 0), (68.6, 0.0, 0), (78.5, -35.1, 90), (83.5, -35.1, 90)):
        guard_stand(m, u, v, d)
    # wooden lounge chairs round a low table beside the folding doors
    for u, v, d in ((44.2, -24.6, 0), (47.0, -24.2, 180), (45.6, -23.2, -90), (45.6, -25.8, 90)):
        c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
        z = DECK
        fr = AB((u - .36 * s - .36 * c, v + .36 * c - .36 * s), (u + .36 * s - .36 * c, v - .36 * c - .36 * s), left=True)
        m.bar(fr, 0.03, .69, z + .24, z + .40, 0.04, .70, "matte", K.UNIT, "")
        m.bar(fr, 0.03, .69, z + .40, z + .78, -.06, .08, "matte", K.UNIT, "B")
        for a in (0.0, .66):
            m.bar(fr, a, a + .06, z + .50, z + .55, -.05, .74, "paint", K.CEDAR, "")
            m.bar(fr, a, a + .06, z, z + .50, .60, .66, "paint", K.CEDAR, "TB")
            m.bar(fr, a, a + .06, z, z + .50, 0.0, .06, "paint", K.CEDAR, "TB")
    m.block(45.2, 46.0, -24.9, -24.1, 0.44, 0.50, "paint", K.CEDAR)
    m.block(45.3, 45.9, -24.8, -24.2, 0.15, 0.44, "paint", tone(K.CEDAR, .7), "TB")
    m.block(40.6, 42.4, -22.6, -21.2, 0.1, 0.95, "conc", K.WHITEWALL, "B")               # planter


def outside(m, fr, a0, a1, top, doors=(), vents=(), lamps=()):
    """A wall of the north pool building that no photograph shows, in the manner of the south one: white plaster in bays between
    joints, a dark foot, steel doors and louvres of a plant room, a metal cap. Estimated; nothing stands out more than 9 cm."""
    white = K.WHITEWALL
    if m.lod:
        m.quad(fr, a0, a1, G, top, "conc", white)
        for d0, d1 in doors:
            m.quad(fr, d0, d1, 0.17, 2.5, "satin", K.SLATE, o=.02)
        for d0, d1 in vents:
            m.quad(fr, d0, d1, 2.75, 3.75, "satin", K.SLATE, o=.02)
        m.quad(fr, a0, a1, G, 0.62, "conc", tone(white, .55), o=.015)
        return
    n = max(2, int(round((a1 - a0) / 3.28)))
    bays = [a0 + (a1 - a0) * i / n for i in range(1, n)]
    foot = [d for d in doors]
    holes = [rect(d0, d1, 0.17, 2.5) for d0, d1 in doors] + [rect(d0, d1, 2.75, 3.75) for d0, d1 in vents]
    m.wall(fr, rect(a0, a1, G, top), "conc", white, holes, dirt=0.62)
    edge = a0
    for d0, d1 in foot + [(a1, a1)]:                                                    # the foot, between the doors
        m.bar(fr, edge, d0, G, 0.62, 0, .035, "conc", tone(white, .55), "KB")
        edge = d1
    clear = lambda a, z0, z1: not any(d0 - .05 < a < d1 + .05 for d0, d1 in (doors if z0 < 2.5 else ())) and not any(d0 - .05 < a < d1 + .05 and z1 > 2.75 for d0, d1 in vents)
    for a in bays:                                                                      # joints: a dark line between two thin beads
        for z0, z1 in ((0.62, 2.5), (2.5, 3.9), (3.9, top - .10)):
            if clear(a, z0, z1):
                m.quad(fr, a - .012, a + .012, z0, z1, "matte", tone(white, .30), o=.004)
    edge = a0
    for d0, d1 in list(vents) + [(a1, a1)]:
        m.quad(fr, edge, d0, 2.615, 2.64, "matte", tone(white, .30), o=.004)
        m.quad(fr, edge, d0, 3.90, 3.925, "matte", tone(white, .30), o=.004)
        if d1 > d0:
            m.quad(fr, d0, d1, 2.615, 2.64, "matte", tone(white, .30), o=.004)
            m.quad(fr, d0, d1, 3.90, 3.925, "matte", tone(white, .30), o=.004)
        edge = d1
    m.bar(fr, a0, a1, top - .10, top + .012, 0, .07, "satin", K.UNIT, "K")
    for d0, d1 in doors:                                                                # steel doors, set back
        m.tunnel(fr, rect(d0, d1, 0.17, 2.5), 0.14, tone(white, .80))
        m.quad(fr, d0, d1, 0.17, 2.5, "satin", K.SLATE, o=-.14)
        k = 2 if d1 - d0 > 1.4 else 1
        for i in range(k):
            x0, x1 = d0 + (d1 - d0) * i / k + .05, d0 + (d1 - d0) * (i + 1) / k - .05
            m.bar(fr, x0, x1, 0.19, 2.44, -.14, -.10, "satin", K.SLATE_D, "K")
            x = x1 - .12 if i == 0 else x0 + .12
            m.bar(fr, x - .015, x + .015, 1.0, 1.25, -.10, -.05, "metal", K.STEEL, "K")
            for j in range(7):
                m.bar(fr, x0 + .15, x1 - .15, 0.42 + .06 * j, 0.445 + .06 * j, -.10, -.085, "satin", K.SLATE, "KLR")
    for d0, d1 in vents:                                                                # louvres of the pump room
        m.tunnel(fr, rect(d0, d1, 2.75, 3.75), 0.12, tone(white, .80))
        m.quad(fr, d0, d1, 2.75, 3.75, "matte", K.SLATE_D, o=-.12)
        for i in range(10):
            m.bar(fr, d0, d1, 2.79 + .096 * i, 2.835 + .096 * i, -.11, -.03, "satin", K.SLATE, "KLR")
        m.quad(fr, (d0 + d1) / 2 - .03, (d0 + d1) / 2 + .03, 2.75, 3.75, "satin", K.SLATE, o=-.025)
    for a in lamps:
        m.bar(fr, a - .14, a + .14, 2.86, 3.02, 0, .09, "satin", K.POLE, "K")


def service(m):
    """w1078136777 at the south end of the 50 m pool (photo, lidar) and w1078136776 at its north end (lidar, roof in the city photo
    of 2026; walls not seen)."""
    lod = m.lod
    white = K.WHITEWALL
    # ---- south building
    u0, u1, v0, v1, roof, top = 58.5, 96.8, -48.8, -40.7, 4.45, 5.0
    f = FN(v1)
    ops = [rect(91.6, 95.4, 0.17, 2.9), rect(87.0, 90.6, 0.17, 2.9), rect(82.4, 86.0, 0.17, 2.9), rect(80.0, 81.1, 0.17, 2.4)]
    m.wall(f, rect(77.6, u1, G, top), "conc", white, ops, dirt=0.15, inside=K.SLATE_D if lod else None)
    # slanted painted stripes on the west half
    edges = [77.6, 75.2, 72.4, 70.6, 67.2, 65.8, 62.4, u0]
    cols = [K.WHITEWALL, K.GOLD, K.PALE, K.SKYB, K.WHITEWALL, K.GOLD, K.SKYB, lin("#2b4f9e")]
    slant = 1.9
    body = rect(u0, 77.6, G, top)
    line = lambda x, z: (x + slant * (z - 2.5) / 2.5, z)
    lo = None
    for i, c in enumerate(cols):
        ring = body
        if i > 0:
            ring = clip(ring, line(edges[i], top), line(edges[i], G)) if False else clip(ring, line(edges[i], G), line(edges[i], top))
        if i < len(cols) - 1:
            ring = clip(ring, line(edges[i + 1], top), line(edges[i + 1], G))
        if len(ring) > 2:
            m.poly([f.P(a, z) for a, z in ring], "conc", f.n3(), col=tuple(min(1.0, x / tex.MEAN) for x in c) if c is not K.WHITEWALL else white)
    m.quad(f, 59.6, 61.4, 1.0, 2.4, "glass", K.DOORGLASS, o=0.02)
    if not lod:
        for a0, a1 in ((91.6, 95.4), (87.0, 90.6), (82.4, 86.0)):
            m.tunnel(f, rect(a0, a1, 0.17, 2.9), 0.25, tone(white, .85))
            m.quad(f, a0, a1, 0.17, 2.9, "satin", K.SLATE, o=-0.25)
            for i in range(1, 14):
                m.quad(f, a0, a1, 0.17 + .2 * i, 0.185 + .2 * i, "matte", K.SLATE_D, o=-0.245)
        m.tunnel(f, rect(80.0, 81.1, 0.17, 2.4), 0.12, tone(white, .85))
        m.quad(f, 80.0, 81.1, 0.17, 2.4, "paint", K.WHITE, o=-0.12)
    for fr, a, b in ((FS(v0), u0, u1), (FW(u0), v0, v1), (FE(u1), v0, v1)):
        m.quad(fr, a, b, G, top, "conc", white)
    inner = m.coping([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], roof, top, 0.25, K.UNIT, "satin")
    m.flat(inner, roof, "conc", K.ROOF)
    # ---- north building
    u0, u1, v0, v1, roof, top = 63.8, 96.6, 19.8, 34.2, 4.35, 4.95
    f = FS(v0)
    ops = [rect(66.0, 67.1, 0.17, 2.4), rect(70.2, 71.3, 0.17, 2.4), rect(90.0, 93.0, 0.17, 2.7)]
    m.wall(f, rect(u0, u1, G, top), "conc", white, ops, dirt=0.15, inside=K.SLATE_D if lod else None)
    if not lod:
        for i, o in enumerate(ops):
            m.tunnel(f, o, 0.12, tone(white, .85))
            m.quad(f, o[0][0], o[1][0], o[0][1], o[2][1], "paint", K.WHITE if i < 2 else K.SLATE, o=-0.12)
    outside(m, FN(v1), u0, u1, top, vents=[(73.7, 76.8), (80.25, 83.35), (90.1, 93.2)], lamps=(71.99, 88.4))      # no doors: a hedge runs along all of it (city photo, 2026)
    outside(m, FW(u0), v0, v1, top)
    outside(m, FE(u1), v0, v1, top)
    inner = m.coping([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], roof, top, 0.25, K.UNIT, "satin")
    m.flat(inner, roof, "conc", K.ROOF)
    m.block(P.E_WALL, 70.0, 32.0, 34.4, 5.30, 5.62, "satin", K.SLATE, "W")               # link roof
    m.block(61.6, 61.8, 34.0, 34.2, G, 5.30, "satin", K.SLATE, "TB")
    # scoreboard behind the parapet
    m.block(77.4, 82.2, 20.4, 20.8, 5.9, 8.0, "satin", K.SLATE_D)
    for u in (78.4, 81.2):
        m.block(u - .1, u + .1, 20.5, 20.7, roof, 5.9, "satin", K.POLE, "TB")
    if not lod:
        m.quad(FS(20.4), 77.6, 82.0, 6.1, 7.8, "matte", K.BLACK, o=.02)
    # gate between the main building and the north building
    f = FN(33.0)
    for z in (0.28, 2.4):
        m.bar(f, P.E_WALL, u0, z, z + .05, -.05, 0, "satin", K.SLATE, "LR")
    if not lod:
        for i in range(1, 32):
            a = P.E_WALL + (u0 - P.E_WALL) * i / 32
            m.bar(f, a - .011, a + .011, .33, 2.4, -.035, -.013, "satin", K.SLATE, "TB")
