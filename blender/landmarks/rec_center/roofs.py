"""Roofs, parapets, the upper walls nobody walks past, the light box and the roof equipment."""
import look as K
import params as P
from kit import AB, FE, FN, FS, FW, clip, rect, tone


def high_roof(u, v):
    return P.roof_north(u, v) if v > 0.5 and u > -27.5 else min(P.roof_north(u, v), P.roof_west(u, v))


def build(m, reg):
    lod = m.lod
    low, top = P.ROOF_LOW, P.PARAPET
    W, S1, E1, J = P.W_METAL, -31.9, -27.3, 0.25
    d0, d1 = (W, 1.45), (-36.6, 8.3)
    # ---- the two high bars share one roof and one parapet
    ring = [(W, S1), (E1, S1), (E1, J), (P.E_WALL, J), (P.E_WALL, P.N_METAL), (-36.6, P.N_METAL), d1, d0]
    inner = m.coping(ring, high_roof, top, 0.38, K.STEEL, "satin")
    x0, x1 = -52.0, 61.0
    m.sheet(lambda a, b, o: (a, b, high_roof(a, b)), inner, (0, 0, 1), mat="conc", col=K.ROOF, lines=[[(x0, 6.0), (x1, 6.0)], [(x0, -8.0), (x1, -8.0)]])
    met = K.METAL
    m.wall(FS(S1), rect(W + .9, E1, low - .1, top), "planks", met)
    m.wall(FE(E1), rect(S1, J, low - .1, top), "planks", met)
    m.wall(FS(J), rect(E1, P.E_WALL, low - .1, top), "planks", met)
    m.wall(FW(-36.6), [(8.3, low - .1), (15.8, low - .1), (15.8, 5.6), (20.44, 5.6), (20.44, 10.06), (P.N_METAL, 10.06), (P.N_METAL, top), (8.3, top)], "planks", met)
    # slanted wall behind the climbing block, with its high window
    a = AB(d0, d1, left=True)
    s = lambda u: (u - d0[0]) / a.d[0]
    win = rect(s(-44.3), s(-40.0), 10.9, 12.15)
    m.wall(a, rect(0, a.L, low - .1, top), "planks", met, [win], inside=K.FROST if lod else None)
    if not lod:
        m.tunnel(a, win, 0.16, K.BRONZE, "satin")
        m.quad(a, win[0][0], win[1][0], 10.9, 12.15, "frost", K.FROST, o=-0.14)
        for i in range(5):
            x = win[0][0] + (win[1][0] - win[0][0]) * i / 4
            m.bar(a, x - .025, x + .025, 10.9, 12.15, -0.14, -0.06, "satin", K.MULLION, "KTB")

    # ---- the metal wall runs on to the south as a tall parapet with a sloping top
    b = -49.80
    sl = lambda v: 11.50 + (v - P.S_METAL) * (top - 11.50) / (S1 - P.S_METAL)
    m.poly([(W, S1, top), (W, P.S_METAL, 11.50), (b, P.S_METAL + .9, 11.50 + .13), (b, S1, top)], "satin", (0, 0, 1), col=K.STEEL)
    m.wall(FE(b), [(P.S_METAL + .9, low - .1), (S1, low - .1), (S1, top), (P.S_METAL + .9, sl(P.S_METAL + .9))], "planks", met)
    bw = -43.85
    m.poly([(W, P.S_METAL, 11.50), (bw, P.S_METAL, 11.10), (bw, P.S_METAL + .9, 11.10), (b, P.S_METAL + .9, 11.63)], "satin", (0, 0, 1), col=K.STEEL)
    m.wall(FN(P.S_METAL + .9), [(b, low - .1), (bw, low - .1), (bw, 11.10), (b, 11.63)], "planks", met)
    # top of the south bay
    m.flat([(bw, -50.2), (-19.45, -50.2), (-21.75, -48.0), (bw, -48.0)], 11.10, "satin", K.BRONZE)
    m.quad(FN(-48.0), bw, -21.0, low - .1, 11.10, "satin", K.BRONZE_D)

    # ---- low roof between them
    can = m.canopy_inner
    ring = [(b, P.S_METAL + .9), (bw, P.S_METAL + .9), (bw, -48.0)] + [p for p in can if p[1] > -48.0] + [(43.3, -20.0), (62.77, -20.0), (62.77, -2.5), (P.E_WALL, -2.5), (P.E_WALL, J), (E1, J), (E1, S1), (b, S1)]
    m.sheet(lambda u, v, o: (u, v, low), ring, (0, 0, 1), mat="conc", col=K.ROOF)
    e1, t = 62.77, 0.30
    m.coping_strip = None
    for q in ([(43.1, -20.0), (e1, -20.0), (e1 - t, -20.0 + t), (43.1, -20.0 + t)], [(e1, -20.0), (e1, -2.5), (e1 - t, -2.5 - t), (e1 - t, -20.0 + t)], [(e1, -2.5), (P.E_WALL, -2.5), (P.E_WALL, -2.5 - t), (e1 - t, -2.5 - t)]):
        m.flat(q, 10.8, "satin", K.SLATE)
    m.quad(FN(-20.0 + t), 43.1, e1 - t, low - .1, 10.8, "satin", K.SLATE)
    m.quad(FW(e1 - t), -20.0 + t, -2.5 - t, low - .1, 10.8, "satin", K.SLATE)
    m.quad(FS(-2.5 - t), P.E_WALL, e1 - t, low - .1, 10.8, "satin", K.SLATE)
    # climbing block
    m.flat([(-50.6, 15.8), (-50.6, 1.5), (-36.6, 8.3), (-36.6, 15.8)], P.ROOF_LOW + .02, "conc", K.ROOF)
    lightbox(m)
    equipment(m)


PITCH, GAP = 0.255, 0.062            # ribs of the light box [P: 20 between the canopy and the top of the east corner]


def ribbed(m, at, n, ring, hole=None, k=1.0):
    """A wall of ribbed siding: light bands and the shadow under each, cut to the outline. at(a, z): point; hole: a rectangle."""
    top, z = max(p[1] for p in ring), min(p[1] for p in ring)
    if m.lod:
        m.poly([at(a, b) for a, b in ring], "satin", n, col=tone(K.RIB, 0.88 * k))
        return
    while z < top:
        for z0, z1, c in ((z, z + GAP, K.RIB_D), (z + GAP, z + PITCH, K.RIB)):
            if hole:
                h0, h1 = hole[0][1], hole[2][1]
                cuts = sorted({z0, z1} | {h for h in (h0, h1) if z0 < h < z1})
            else:
                cuts = [z0, z1]
            for a, b in zip(cuts, cuts[1:]):
                q = clip(clip(ring, (0.0, a), (1.0, a)), (1.0, b), (0.0, b))
                if hole and hole[0][1] < (a + b) / 2 < hole[2][1]:
                    parts = [clip(q, (hole[0][0], 1.0), (hole[0][0], 0.0)) if len(q) > 2 else [], clip(q, (hole[1][0], 0.0), (hole[1][0], 1.0)) if len(q) > 2 else []]
                    parts = sorted(parts, key=len)
                else:
                    parts = [q]
                for r in parts:
                    if len(r) > 2:
                        m.poly([at(x, y) for x, y in r], "satin", n, col=tone(c, k))
        z += PITCH


def lightbox(m):
    lod = m.lod
    low = P.ROOF_LOW - .1
    u0, u1b, u1t, v0, v1 = -3.5, 44.25, 43.2, -18.1, -2.6
    t0, t1 = P.lightbox_top(u0), 15.93
    face = [(u0, low), (u1b, low), (u1t, t1), (u0, t0)]
    vs = rect(35.0, 40.2, 12.30, 13.05)
    ribbed(m, lambda a, z: (a, v0, z), (0, -1, 0), face, vs)
    ribbed(m, lambda a, z: (a, v1, z), (0, 1, 0), face)
    ribbed(m, lambda a, z: (u0, a, z), (-1, 0, 0), rect(v0, v1, low, t0))
    x = lambda z: u1b + (u1t - u1b) * (z - low) / (t1 - low)
    ribbed(m, lambda a, z: (x(z), a, z), (1, 0, 0.2), rect(v0, v1, low, t1), k=1.06)
    for v, dv in ((v0, .16), (v1, -.16)):                                 # flat corner trim
        m.poly([(u1b + .02, v, low), (u1b + .02, v + dv, low), (u1t + .02, v + dv, t1), (u1t + .02, v, t1)], "satin", (1, 0, .2), col=K.STEEL)
    m.poly([(u0, v0, t0), (u1t, v0, t1), (u1t, v1, t1), (u0, v1, t0)], "conc", (0, 0, 1), col=K.ROOF_D)
    for fr, k in ((FS(v0), 1), (FN(v1), 1)):                              # light edge trim
        m.poly([fr.P(u0, t0 - .16, .03), fr.P(u1t, t1 - .16, .03), fr.P(u1t, t1 + .02, .03), fr.P(u0, t0 + .02, .03)], "satin", fr.n3(), col=K.STEEL)
    if lod:
        return
    m.tunnel(FS(v0), vs, 0.16, K.SLATE, "satin")
    louvre(m, FS(v0), *vs[0], vs[1][0], vs[2][1])
    # vent on the leaning east face
    a0, a1, z0, z1 = -12.6, -9.2, 12.6, 13.9
    n = 9
    m.poly([(x(z) + .02, a, z) for a, z in rect(a0, a1, z0, z1)], "matte", (1, 0, .2), col=K.BLACK)
    for i in range(n):
        z = z0 + (z1 - z0) * (i + .3) / n
        m.poly([(x(z) + .10, a0, z), (x(z) + .10, a1, z), (x(z) + .03, a1, z + .10), (x(z) + .03, a0, z + .10)], "satin", (1, 0, 1), col=K.SLATE)


def louvre(m, fr, a0, z0, a1, z1):
    m.quad(fr, a0, a1, z0, z1, "matte", K.BLACK, o=-0.16)
    n = 6
    h = (z1 - z0) / n
    for i in range(n):
        z = z0 + i * h
        m.poly([fr.P(a0, z, -.02), fr.P(a1, z, -.02), fr.P(a1, z + h * .8, -.13), fr.P(a0, z + h * .8, -.13)], "satin", (fr.n[0], fr.n[1], 0.6), col=K.SLATE)


def equipment(m):
    low = P.ROOF_LOW
    # screen between the west bar and the light box, seen from the pool, and the ducts behind it
    ribbed(m, lambda a, z: (a, -17.3, z), (0, -1, 0), rect(-27.3, -3.5, low - .05, 13.80))
    m.quad(FN(-17.1), -27.3, -3.5, low - .05, 13.80, "satin", tone(K.RIB, .85))
    m.flat(rect(-27.3, -3.5, -17.3, -17.1), 13.80, "satin", K.STEEL)
    m.block(-26.0, -3.5, -12.9, -11.6, low, 12.40, "conc", K.UNIT, "EB")
    m.block(-23.7, -22.5, -11.6, 0.2, low, 12.10, "conc", K.UNIT, "SNB")
    m.block(-26.6, -24.4, -15.4, -12.9, low, 12.30, "conc", K.UNIT, "NB")
    # solar arrays: long rows of panels tilted a few degrees to campus south, places from the aerial, sizes rounded
    for u0, u1 in ((-32.5, -14.0), (-11.0, 7.5), (11.0, 29.5), (33.5, 54.0)):
        for v0, v1 in ((4.2, 16.6), (19.0, 31.4)):
            array(m, u0, u1, v0, v1)
    for v0, v1 in ((-10.6, -0.8), (-20.4, -13.2), (-25.6, -22.4), (-30.2, -27.0)):
        array(m, -46.5, -31.0, v0, v1)


def array(m, u0, u1, v0, v1):
    first = len(m.faces)
    n = max(2, int(round((v1 - v0) / (1.55 if not m.lod else 4.0))))
    p = (v1 - v0) / n
    for i in range(n):
        a, b = v0 + i * p, v0 + i * p + p * 0.86
        za, zb = high_roof(u0, a) + 0.16, high_roof(u0, b) + 0.38
        q = [(u0, a, za), (u1, a, za), (u1, b, zb), (u0, b, zb)]
        m.poly(q, "glass", (0, 0, 1), col=K.SOLAR)
        if not m.lod:
            m.poly([(u0, b, zb), (u1, b, zb), (u1, b, zb - .3), (u0, b, zb - .3)], "matte", (0, 1, 0), col=K.SLATE_D)
            k = int(round((u1 - u0) / 3.1))
            for j in range(1, k):
                x = u0 + (u1 - u0) * j / k
                m.poly([(x - .02, a, za + .012), (x + .02, a, za + .012), (x + .02, b, zb + .012), (x - .02, b, zb + .012)], "satin", (0, 0, 1), col=K.GRATE)
    m.addons.update(range(first, len(m.faces)))              # the lidar flight was before the panels: its roof is smooth
