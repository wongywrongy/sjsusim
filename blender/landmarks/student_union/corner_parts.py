"""Real geometry only for what changes an outline within reach or is walked on: cut edges, rails and their feet, stair
nosings and door frames. Joints, gaskets, screws and seams come from the shared sheets and the bake.

What stands at the south entrance and on the dining terrace, with the edges, joints and hardware you see from two meters
away. New walls wrap the old ones by a centimeter; what they cannot wrap (square rails, flat parasols) is in CUTS, boxes in
the building grid [u0, v0, z0, u1, v1, z1] whose triangles the game takes out of the light model while this one is shown."""
import math

import numpy as np

import params as P
from corner_kit import Kit, Profile, bend, chamfer, rrect, unit, vec

AT = (225.69, -139.98)
TH = math.radians(P.THETA_DEG)
# the same numbers as in zone_west.py, which only runs inside Blender with all its materials
GROUND = [(-101.6, -0.95), (-92.0, -0.90), (-75.0, -0.65), (-65.0, -0.47), (-30.0, -0.45), (-20.0, 0.20), (-8.0, 0.34)]
TERRACE_DOORS = [(-67.1, -62.2), (-57.6, -52.8), (-48.3, -43.4), (-39.1, -34.2)]


def lin(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in v)


CONC, PAVE, BOARD = lin("#b8b5ad"), tuple(np.multiply(lin("#b8b5ad"), (.93, .92, .90))), lin("#a8a49b")
WHITE, SILVER, DARK, STEEL = lin("#dcdedf"), lin("#b9bdbf"), lin("#454c4e"), lin("#c3c6c7")
BLACK, FABRIC, PALE = lin("#1b1d1e"), lin("#4a78a8"), lin("#eceae2")
GRIP, BLUE = lin("#3a3c3d"), lin("#1f5fa8")


def world_x(u, v):
    return AT[0] + u * math.cos(TH) - v * math.sin(TH)


def terrace(u, v):
    """The dining terrace falls a little toward the paseo."""
    return -0.36 + 0.016 * (v + 27) if v < -13 else -0.45


def ground(u):
    return float(np.interp(u, [g[0] for g in GROUND], [g[1] for g in GROUND]))


def jt(u, v=0):
    return P.JT_Z[0] + (P.JT_Z[1] - P.JT_Z[0]) * min(1.0, max(0.0, (u + 25.0) / 17.0))


def wall(k, path, t, top, low, foot, e=0.012, cut=0.022, ring=False, drip=False, kind="precast", col=CONC, uv=4.8, off=0.0, inner=None):
    """A cast wall over the old one: t thick, `top` and `low` relative to the path's own height."""
    a, b = t / 2 + e + off, -t / 2 - e + off
    z = top + e
    pts = [(a, low), (a, z), (b, z), (b, low if inner is None else inner)]
    prof = chamfer(pts, [0, cut, cut * 0.8, 0], closed=False)
    if drip:                                          # a shadow line under the top, on the side people see
        g = 0.013
        prof = [(a, low), (a, z - .105), (a - g, z - .100), (a - g, z - .080), (a, z - .075)] + prof[1:]
    with k.on(ground=foot):
        k.sweep(path, prof, kind, col, uv, ring=ring, bevel=cut)


def block(k, u0, u1, v0, v1, top, low, foot, **kw):
    if u1 - u0 > v1 - v0:
        wall(k, [(u0 - .012, (v0 + v1) / 2, 0), (u1 + .012, (v0 + v1) / 2, 0)], v1 - v0, top, low, foot, **kw)
    else:
        wall(k, [((u0 + u1) / 2, v1 + .012, 0), ((u0 + u1) / 2, v0 - .012, 0)], u1 - u0, top, low, foot, **kw)


def steps(k, u0, u1, v, top, low, n, tread, col=PAVE):
    """Stairs that fall toward the paseo (-v), with cast nosings and a dark grip strip let into every tread."""
    rise, e = (top - low) / n, 0.012
    run = tread * (n - 1)
    pts, cuts = [(run + e, low - .25)], [0]
    for i in range(n - 1, -1, -1):
        z = top - rise * i + e * .5
        pts.append((tread * i + e, z)); cuts.append(.014)
        if i:
            pts.append((tread * (i - 1) + e, z)); cuts.append(.004)
    pts += [(-.30, top + e * .5), (-.32, top - .02)]
    cuts += [.004, 0]
    with k.on(ground=lambda u, vv: top - rise * max(0, min(n, round((v - vv) / tread + .5)))):
        k.sweep([(u0, v, 0), (u1, v, 0)], chamfer(pts, cuts, closed=False), "precast", col, 4.8, caps=False)
        for i in range(n):
            z = top - rise * i + e * .5
            a = tread * i + e - .030
            prof = [(a, z - .002), (a, z + .0035), (a - .066, z + .0035), (a - .066, z - .002)]
            for x0, x1 in ((u0 + .06, (u0 + u1) / 2 - .004), ((u0 + u1) / 2 + .004, u1 - .06)):
                k.sweep([(x0, v, 0), (x1, v, 0)], chamfer(prof, .0015, closed=False), "rubber", GRIP, caps=False)


def flange(k, p, r=.052):
    x, y, z = p
    k.lathe((x, y, z), chamfer([(r, 0), (r, .010), (.0, .010)], [0, .002, 0], closed=False), "metal", STEEL, n=10)


def handrail(k, u, v, top, run, foot, rise):
    """Round tube over a flight, bent level at both ends and turned down, on three posts with bolted flanges and a mid rail."""
    h, ext, r = .92, .32, .0212
    a, b = (u, v, top + h), (u, v - run, foot + rise + h)
    m = .46
    n = 7
    first, last = v + .10, v - run + .17                 # where the outer posts stand
    # both ends go down and back to their post, at the height of the mid rail
    line = [(u, first, top + h - m), (u, v + ext, top + h - m), (u, v + ext, top + h), a, b, (u, v - run - ext, b[2]), (u, v - run - ext, b[2] - m), (u, last, b[2] - m)]
    k.tube(bend(line, [.06, .06, .16, .16, .06, .06]), r, "metal", STEEL, n=8)
    k.tube([(u, first, top + h - m), (u, v, top + h - m), (u, last, b[2] - m + .17 / run * (a[2] - b[2]))], .0135, "metal", STEEL, n=6)
    tread = run / (n - 1)
    for i in (0, 3, 6):
        y = v - tread * i + (.17 if i else .10)
        zf = top - (top - foot) / n * i + .006
        zr = top + h - (0 if i == 0 else (v - y) / run * (a[2] - b[2]))
        k.tube([(u, y, zf), (u, y, zr - .055)], .0190, "metal", STEEL, n=8, caps=(False, False))
        k.tube([(u, y, zr - .060), (u, y, zr - r + .004)], .0085, "metal", STEEL, n=5, caps=(False, False))
        flange(k, (u, y, zf))


def rail(k, p, q, h=.92):
    """Level or gently sloped rail on posts."""
    p, q = vec(*p), vec(*q)
    d = unit(q - p)
    up = vec(0, 0, h)
    k.tube(bend([p + d * .12 + up * .52, p + up * .52, p + up, q + up, q + up * .52, q - d * .12 + up * .52], .06), .0212, "metal", STEEL, n=8)
    k.tube([p + up * .52 + d * .12, q + up * .52 - d * .12], .0135, "metal", STEEL, n=6)
    n = max(1, round(np.linalg.norm(q - p) / 1.9))
    for i in range(n + 1):
        c = p + d * .12 + (q - p - d * .24) * i / n
        k.tube([c, c + up - (0, 0, .055)], .019, "metal", STEEL, n=8, caps=(False, False))
        k.tube([c + up - (0, 0, .06), c + up - (0, 0, .018)], .0085, "metal", STEEL, n=5, caps=(False, False))
        flange(k, tuple(c))


def junction(k, cuts):
    u0, u1, vt, n, tread, foot = P.JT_STEPS
    top, run = jt(0), tread * (n - 1)
    rise = (top - foot) / n
    steps(k, u0, u1, vt, top, foot, n, tread)
    for a, b, zt in P.JT_CHEEKS:
        block(k, a, b, P.JT_CHEEK_V[0], P.JT_CHEEK_V[1], zt, -.75, foot, cut=.024, e=.013)
    with k.on("cast"):
        for u in (u0 + .22, -3.85, -3.35, u1 - .22):
            handrail(k, u, vt, top, run, foot, rise)
            cuts.append([u - .045, vt - run - .5, -.9, u + .045, vt + .5, 1.6])
    x0, x1, vo, zo, vi, zi = P.JT_RAMP
    slope = lambda u, v: -.40 + .40 * (u - x0) / (x1 - x0)
    block(k, x0, x1 - .012, vo - .16, vo + .16, zo, -.75, slope)
    block(k, x0 + 1.6, x1 - .012, vi - .14, vi + .14, zi, -.55, slope)
    with k.on("cast"):
        a, b = x0 + 1.7, x1 - .2
        rail(k, (a, vi - .22, -.38), (b, vi - .22, 0.0))
        cuts.append([a - .06, vi - .27, -.6, b + .06, vi - .17, 1.05])
    for u, v0, v1, zt in P.JT_WALLS:
        with k.on(scuff=1.0):
            block(k, u - .23, u + .23, v0, v1, zt, jt(u) - .06, jt(u))
    planter(k, P.JT_PLANTER, .07, jt(-25), -.55)
    tower(k)


def planter(k, box, soil, foot, low, t=.30):
    a, b, c, d, top = box
    ring = [(a, c, 0), (b, c, 0), (b, d, 0), (a, d, 0)]
    wall(k, ring, t, top, low, foot, e=.016, cut=.026, ring=True, drip=True, off=-t / 2, inner=top - soil - .03)


def tower(k):
    """The board-marked foot of the tower: its ribs stand on every side."""
    (a, b), (c, d), (_, z1) = P.T_BASE_U, P.T_BASE_V, P.T_BASE_Z
    ring = [(a, c, 0), (b, c, 0), (b, d, 0), (a, d, 0)]
    foot = jt(-13)
    # Boards stand upright on the ribs. Each rib has a stretch of its own, which src/corner/exterior/shader.ts casts against other boards.
    boards = lambda rib: lambda s, t: np.stack([t / 4 + rib + .001, s / 4 + .01], -1)
    with k.on(ground=foot, res=.7):
        k.sweep(ring, chamfer([(.008, foot - .1), (.008, z1 + .008), (-.3, z1 + .008)], [0, .02, 0], closed=False), "board", BOARD, 4.0, ring=True)
        for i in range(4):
            p, q = vec(*ring[i]), vec(*ring[(i + 1) % 4])
            L, e = np.linalg.norm(q - p), unit(q - p)
            o = np.cross(e, (0, 0, 1.0))
            for j in range(8):
                m = p + e * L * (j + .5) / 8
                k.sweep([m + (0, 0, foot - .1), m + (0, 0, z1 - .24)], chamfer([(.106, 0), (.106, .066), (-.106, .066), (-.106, 0)], .014, closed=False), "board", BOARD,
                        boards(8 * i + j), up=o, caps=(False, True), bevel=.014)


# ------------------------------------------------------------------------------------------------------ dining terrace
def dining(k, cuts):
    if world_x((P.DT_BED[0] + P.DT_BED[1]) / 2, P.DT_BED[2]) > 170:
        planter(k, P.DT_BED, .05, -.70, -1.0)
    a, b = P.DT_WALL_U
    n = 8
    dist, h = P.DT_FRONT
    arc = lambda u: P.arc_w(u, P.W_R_GLASS)
    west = [(-100.0, -0.95), (-88.0, -0.92), (-78.0, -0.80), (-70.0, -0.52), (-40.0, -0.47)]
    zg = lambda u: float(np.interp(u, [w[0] for w in west], [w[1] for w in west]))
    us = [a + (b - a) * i / n for i in range(n + 1)]
    back = [(u, P.DT_WALL_V + (arc(u) - arc(a)) * .35) for u in us]
    lo = lambda u, v: zg(u)
    wall(k, [(u, v, 0) for u, v in back], .30, P.DT_WALL_TOP, -.60, lo, e=.014, cut=.024, drip=True)
    # the low front wall faces the walkway on its left, so it is walked the other way round
    wall(k, [(u, v + dist, zg(u) + h) for u, v in back[::-1]], .26, 0, -.55, lo, e=.014, cut=.024, drip=True)
    w0, w1 = P.DT_SEATS_V
    for u in P.DT_SEATS:
        with k.on(scuff=1.0):
            block(k, u - .22, u + .22, w0 + (1.2 if u < -75 else 0), w1, P.DT_SEATS_TOP, -.72, terrace(u, -30))
    v, _, _ = P.DT_EDGE
    pairs = list(zip(P.DT_SEATS[1::2], P.DT_SEATS[2::2]))
    for x0, x1 in pairs:
        block(k, x0 + .24, x1 - .24, v - .16, v + .16, P.DT_SEATS_TOP - .01, -1.15, -.85)
        block(k, x0 + .24, x1 - .24, -31.95, -31.80, -.14, -.55, terrace(x0, -31), cut=.012, e=.008)
    for (_, x0), (x1, _) in zip(pairs[:-1], pairs[1:]):
        steps(k, x0 + .235, x1 - .235, v + .35, -.24, -.79 + .02 * (x0 + 60) / 4, 4, .38)
    for u, v in P.UMBRELLAS:
        z = terrace(u, v)
        cuts.append([u - 1.5, v - 1.5, z - .7, u + 1.5, v + 1.5, z + 3.0])


def parasol(k):
    """One table with its parasol, at the origin; the game places it."""
    R, apex, rim, N = 1.36, 2.62, 2.12, 8
    k.tube([(0, 0, .74), (0, 0, 2.60)], .0235, "metal", PALE, n=8, caps=(False, False))
    k.lathe((0, 0, 2.585), [(.034, 0), (.030, .022), (.012, .030), (.016, .052), (0, .070)], "metal", PALE, n=7)
    k.lathe((0, 0, 1.86), [(.040, 0), (.040, .075), (.024, .075)], "rubber", BLACK, n=8)
    top = lambda r: apex - (r / R) ** 1.12 * (apex - rim)
    store = {}
    for i in range(N):
        a0, a1 = 2 * math.pi * (i + .5) / N, 2 * math.pi * (i + 1.5) / N
        rr = np.array([.035, .50, .95, R])
        f = np.linspace(0, 1, 5)
        g = np.array([[(1 - q) * vec(math.cos(a0), math.sin(a0)) + q * vec(math.cos(a1), math.sin(a1)) for q in f] for _ in rr])
        # cloth pulled between two ribs: it sinks a little between them and its hem curves in
        P3 = np.zeros((len(rr), len(f), 3))
        for x, r in enumerate(rr):
            for y, q in enumerate(f):
                s = 4 * q * (1 - q)
                P3[x, y, :2] = g[x, y] * r * (1 - .035 * s * (r / R) ** 2)
                P3[x, y, 2] = top(r) - .045 * s * math.sin(math.pi * min(1, .15 + .85 * r / R)) * .8
        dr, df = np.gradient(P3, axis=0), np.gradient(P3, axis=1)
        nn = unit(np.cross(df, dr))
        nn = np.where(nn[..., 2:] < 0, -nn, nn)
        s, t = np.meshgrid(rr, f * R * .77, indexing="ij")
        with k.same(store, i == 0):
            ch = k.chart(R, R * .77, (R,), ())
            k.grid(P3, nn, np.stack([s, t], -1) * 0, np.stack([s, t], -1), ch, FABRIC, "fabric")
            ch = k.chart(R, R * .77)
            lo = (P3 - nn * .004)[::3, ::2], -nn[::3, ::2], np.stack([s, t], -1)[::3, ::2]
            k.grid(lo[0], lo[1], lo[2] * 0, lo[2], ch, tuple(np.multiply(FABRIC, .86)), "fabric")
            # valance: hangs from the hem, its lower edge cut in waves
            f2 = np.linspace(0, 1, 10)
            hem = np.stack([np.interp(f2, f, P3[-1, :, c]) for c in range(3)], -1)
            low = hem - np.stack([f2 * 0, f2 * 0, .115 + .032 * np.abs(np.sin(f2 * math.pi * 3))], -1)
            low[:, :2] *= 1.012
            out = unit(np.append((hem[0] + hem[-1])[:2], 0))
            V = np.stack([hem, low])
            for sg, o in ((1, 0.0), (-1, -.004)):
                s2, t2 = np.meshgrid([0, .147], f2 * R * .765, indexing="ij")
                ch = k.chart(.147, R * .765, (.147,), ())
                k.grid(V + out * o, np.tile(out * sg, (2, 10, 1)), np.stack([s2, t2], -1) * 0, np.stack([s2, t2], -1), ch, FABRIC if sg > 0 else tuple(np.multiply(FABRIC, .86)), "fabric")
            e = vec(math.cos(a0), math.sin(a0), 0)
            z = lambda r: top(r) - .014
            k.sweep([e * .04 + (0, 0, z(.04)), e * (R - .01) + (0, 0, z(R - .01))], [(-.006, .008), (-.006, -.008), (.006, -.008), (.006, .008)], "metal", PALE, caps=False)
            k.tube([e * .035 + (0, 0, 1.90), e * .70 + (0, 0, z(.70) - .006)], .0065, "metal", PALE, n=3, caps=(False, False))
    # table: turned steel top with a rolled rim on a pedestal, four seats on bent arms
    rolled = lambda r, z: [(r - .010, z - .030), (r, z - .020), (r, z - .008), (r - .010, z), (.0, z)]
    k.lathe((0, 0, .742), [(.05, -.012), (.445, -.012)] + rolled(.46, 0), "metal", STEEL, n=18)
    k.lathe((0, 0, 0), chamfer([(.15, -.01), (.15, .012), (.062, .016), (.055, .60), (.12, .725)], [0, .003, .02, 0, 0], closed=False), "metal", DARK, n=10)
    store = {}
    for i in range(4):
        a = .6 + i * math.pi / 2
        e = vec(math.cos(a), math.sin(a), 0)
        with k.same(store, i == 0):
            k.tube(bend([e * .05 + (0, 0, .17), e * .86 + (0, 0, .17), e * .86 + (0, 0, .43)], .09, 2), .021, "metal", DARK, n=6, caps=(False, False))
            k.lathe(e * .86 + (0, 0, .452), [(.03, -.022), (.175, -.012)] + rolled(.19, 0), "metal", STEEL, n=11)


# -------------------------------------------------------------------------------------------------- canopy and screens
def arc_points(u0, u1, r, step):
    a, b = P.arc_w_phi(u0, r), P.arc_w_phi(u1, r)
    n = max(1, int(round((b - a) * r / step)))
    return [a + (b - a) * i / n for i in range(n + 1)]


def canopy(k):
    """White composite panels hung under and in front of the old flat canopy, with a drip edge. The joints are the panel sheet's."""
    zb, zt = P.W_CANOPY_Z
    ro, ri = P.W_R_CANOPY, P.W_R_SCREEN + .06
    ui = P.W_SCREEN_U + .05
    pin, pend = P.arc_w_phi(ui, ri), P.arc_w_phi(P.W_SCREEN_END_U, ri)
    n = max(1, int(round((pend - pin) * ri / 3.0)))
    ph = [pin + (pend - pin) * i / n for i in range(n + 1)]
    ph = [a for a in ph if world_x(*P.pt_w(a, ro)) >= 167]
    e = .016
    L = (ph[1] - ph[0]) * ro
    half = len(ph) // 2
    for part, first in ((ph[:half + 1], 0), (ph[half:], half)):
        with k.on(ground=-9.0):
            prof = Profile(chamfer([(-.12, zb - e), (e - .012, zb - e), (e - .012, zb - e - .009), (e + .004, zb - e - .009), (e + .004, zt + .012), (-.10, zt + .012)], [0, 0, 0, .003, .006, 0], closed=False), False)
            k.sweep([(*P.pt_w(a, ro), 0) for a in part], prof, "panel", WHITE, lambda s, t: np.stack([(s / L + first) / 4, .03 + .19 * t / prof.length], -1), caps=False)
        r0 = ro - .02
        q = np.array([[(*P.pt_w(a, r), zb - e) for r in (r0, ri - .005)] for a in part])
        s, t = np.meshgrid(np.arange(len(part)) * L, [0, ri - .005 - r0], indexing="ij")
        ch = k.chart(s.max(), t.max())
        k.grid(q, np.tile((0, 0, -1.0), (*q.shape[:2], 1)), np.stack([(s / L + first) * 2 / 4, t / t.max() * .5], -1), np.stack([s, t], -1), ch, WHITE, "panel")
        for a, b in zip(part[:-1], part[1:]):
            c = (*P.pt_w(a + (b - a) * .25, ro + (ri - ro) * .25), zb - e)
            k.lathe(c, [(.095, 0), (.092, .005), (.070, .005), (.066, .001), (0, .001)], "light", PALE, n=14, axis=(0, 0, -1))


# --------------------------------------------------------------------------------------------------------------- doors
# The glass walls keep the light model's mullions: caps and gaskets of their own were tried and showed no difference.
def door(k, p, q, z0, z1, leaves, swing, col=SILVER, jamb=.07, header=.10):
    """Frame, stops, threshold, hinges; the leaves themselves belong to the inside (public/data/interiors)."""
    p, q = vec(*p, 0), vec(*q, 0)
    L = np.linalg.norm(q - p)
    d = (q - p) / L
    o = np.cross(d, (0, 0, 1.0))
    face = lambda w, h=.056: Profile(chamfer([(w / 2, -.092), (w / 2, h), (-w / 2, h), (-w / 2, -.092)], .004, closed=False), False)
    at = lambda s, z, out=0.0: p + d * s + o * out + (0, 0, z)
    with k.on(ground=z0, scuff=1.0):
        for s in (jamb / 2, L - jamb / 2):
            k.sweep([at(s, z0 - .02), at(s, z1 + .003)], face(jamb + .006), "metal", col, up=o, caps=(False, True), bevel=.003)
        k.sweep([at(jamb + .002, z1 - header / 2), at(L - jamb - .002, z1 - header / 2)], face(header + .006), "metal", col, up=o, caps=False)
        # saddle threshold, screwed down
        prof = [(.085, -.012), (.085, -.001), (.055, .0115), (-.055, .0115), (-.085, -.001), (-.085, -.012)]
        k.sweep([at(.012, z0, -.02), at(L - .012, z0, -.02)], chamfer(prof, [0, .002, .003, .003, .002, 0], closed=False), "metal", STEEL, caps=False)
        if swing:
            for s in (jamb + .004, L - jamb - .004):
                for z in (z0 + .22, (z0 + z1) / 2 + .05, z1 - header - .24):
                    k.tube([at(s, z - .055, .062), at(s, z + .055, .062)], .0085, "metal", STEEL, n=6)
    return at


def button(k, u, v, z, face):
    """Post with the plate that opens the door for wheelchairs, and nothing written on it."""
    f = unit(vec(*face, 0))
    s = np.cross((0, 0, 1.0), f)
    with k.on("cast", ground=z, scuff=1.0):
        k.sweep([(u, v, z - .02), (u, v, z + 1.06)], rrect(.13, .13, .012, z0=-.065), "metal", DARK, closed=True, up=f, caps=(False, True), bevel=.010)
        c = vec(u, v, z + .90) + f * .066
        k.slab([c - s * .056 - (0, 0, .056), c + s * .056 - (0, 0, .056), c + s * .056 + (0, 0, .056), c - s * .056 + (0, 0, .056)], f, .007, .002, "metal", STEEL)
        k.lathe(c + f * .0075, [(.034, 0), (0, 0)], "paint", BLUE, n=14, axis=tuple(f))
        k.lathe((u, v, z), chamfer([(.115, 0), (.115, .010), (.07, .010)], [0, .002, 0], closed=False), "metal", DARK, n=12)


def reader(k, c, f):
    """Card reader on a door frame."""
    f = unit(vec(*f, 0))
    s = np.cross((0, 0, 1.0), f)
    c = vec(*c)
    q = [c - s * .024 - (0, 0, .062), c + s * .024 - (0, 0, .062), c + s * .024 + (0, 0, .062), c - s * .024 + (0, 0, .062)]
    k.slab([x + f * .020 for x in q], f, .020, .004, "rubber", BLACK)


def terrace_glass(k):
    r = P.W_R_GLASS
    glass_end = P.pt_w(P.arc_w_phi(P.W_SCREEN_END_U, P.W_R_ROOF), r)[0] - .02
    pts, marks, u = [(P.W_GLASS_U, P.arc_w(P.W_GLASS_U, r))], [], P.W_GLASS_U
    for a, b in TERRACE_DOORS + [(glass_end, None)]:
        pts += [P.pt_w(x, r) for x in arc_points(u, a, r, 1.5)[1:]]
        if b is not None:
            marks.append(len(pts) - 1)
            pts.append(P.pt_w(P.arc_w_phi(b, r), r))
            u = b
    first = next(i for i, p in enumerate(pts) if world_x(*p) > 168)
    pts, marks = pts[first:], [m - first for m in marks if m >= first]
    head = P.Z_TERRACE_DOOR + 2.55
    for i, m in enumerate(marks):
        at = door(k, pts[m], pts[m + 1], P.Z_TERRACE_DOOR + .02, head, 4, True)
        f = unit(at(0, 0, 1) - at(0, 0))[:2]
        if i in (1, 3):
            c = at(-.75, 0, .75)
            button(k, c[0], c[1], ground(c[0]), f)
        reader(k, at(math.dist(pts[m], pts[m + 1]) - .035, P.Z_TERRACE_DOOR + 1.12, .056), f)


def link_glass(k):
    a, b = P.L_SOUTH_U
    v = P.L_SOUTH_V
    d0, d1, sill, head = P.L_DOOR_S
    at = door(k, (d0, v), (d1, v), sill, head, 2, False)
    # the header box of the sliding doors: folded sheet with a joint in the middle and a sensor under its edge
    x0, x1, m = d0 - .18, d1 + .22, (d0 + d1) / 2
    for s, e in ((x0 - .010, m - .003), (m + .003, x1 + .010)):
        k.sweep([(s, v, 0), (e, v, 0)], chamfer([(.03, head - .010), (.632, head - .010), (.632, head + .410), (.02, head + .410)], [0, .008, .008, 0], closed=False), "paint", WHITE,
                caps=(s < m - 1, e > m + 1), bevel=.006)
    k.sweep([(m - .16, v - .56, head - .038), (m + .16, v - .56, head - .038)], rrect(.055, .034, .006), "rubber", BLACK, closed=True, bevel=.004)
    button(k, d1 + 1.05, v - 1.0, jt(0), (0, -1))
    reader(k, (d1 - .035, v - .056, sill + 1.12), (0, -1))


def shade(k):
    """What throws the shadow of the rails and parasols: the same places, a hundredth of the triangles."""
    with k.on("shade"):
        for u, v in P.UMBRELLAS:
            z = terrace(u, v)
            ring = [(u + 1.33 * math.cos(math.pi * (i + .5) / 4), v + 1.33 * math.sin(math.pi * (i + .5) / 4), z + 2.05) for i in range(8)]
            for i in range(8):
                a, b, c = vec(*ring[i]), vec(*ring[(i + 1) % 8]), vec(u, v, z + 2.6)
                n = np.cross(b - a, c - a)
                k.put([a, b, c, a, b, c], [n, n, n, -n, -n, -n], np.zeros((6, 2)), np.zeros((6, 2)), 0, BLACK, "rubber", [(0, 1, 2), (3, 4, 5)])
            k.tube([(u, v, z), (u, v, z + 2.5)], .03, "rubber", BLACK, n=3, caps=(False, False))
            k.lathe((u, v, z + .73), [(.46, -.03), (.46, 0), (0, 0)], "rubber", BLACK, n=8)
        u0, u1, vt, n, tread, foot = P.JT_STEPS
        top, run = jt(0), tread * (n - 1)
        for u in (u0 + .22, -3.85, -3.35, u1 - .22):
            a, b = (u, vt, top + .92), (u, vt - run, foot + (top - foot) / n + .92)
            k.tube([(u, vt + .32, a[2]), a, b, (u, b[1] - .32, b[2])], .022, "rubber", BLACK, n=3, caps=(False, False))
            for q in (a, b):
                k.tube([q, (q[0], q[1], q[2] - 1.0)], .02, "rubber", BLACK, n=3, caps=(False, False))


def build():
    k, cuts = Kit(), []
    junction(k, cuts)
    dining(k, cuts)
    with k.on(res=.6):
        canopy(k)
        link_glass(k)
    with k.on(res=.8):
        terrace_glass(k)
    with k.on("parasol", ground=0.0):
        parasol(k)
    shade(k)
    k.places = [(u, v, terrace(u, v), 0.35 * math.sin(7.3 * i)) for i, (u, v) in enumerate(P.UMBRELLAS)]
    return k, cuts
