"""The 7th Street side: climbing block with its terrace, the closed metal wall with flaps, the corner window, the south bay and the
terrace over the pool deck."""
import look as K
import params as P
from kit import AB, FE, FN, FS, FW, lin, rect, rnd, tone
from north import G

ST = -48.78                         # stone face on the south side
BAY_S, BAY_G = -50.2, -48.2         # frame and glass of the south bay
BAY_W, BAY_E = -43.85, -19.45
TERR_E = -14.9                      # edge of the south terrace


def build(m, reg):
    climbing(m, reg)
    street(m, reg)
    corner(m, reg)
    south(m, reg)
    terrace(m, reg)


def climbing(m, reg):
    lod = m.lod
    st = K.STONE
    # ---- stone storey: north side with the big square window
    n, win = FN(20.4), rect(-49.30, -46.35, 0.40, 3.05)
    m.wall(n, rect(P.W_STONE, -36.6, G, 5.72), "stone", st, [win], dirt=0.07, inside=K.DOORGLASS if lod else None)
    if not lod:
        m.tunnel(n, win, 0.22, K.SLATE, "satin")
        with m.obj("glass_bands"):
            m.quad(n, -49.30, -46.35, 0.40, 3.05, "clear", (1, 1, 1), o=-0.14)
        for a0, a1, z0, z1 in ((-49.30, -49.08, 0.40, 3.05), (-46.57, -46.35, 0.40, 3.05), (-49.08, -46.57, 0.40, 0.62), (-49.08, -46.57, 2.83, 3.05)):
            m.quad(n, a0, a1, z0, z1, "frost", K.FROST_D, o=-0.125)               # printed border of the pane
        m.bar(n, -47.85, -47.80, 0.40, 3.05, -0.14, -0.08, "satin", K.SLATE, "KTB")
        reg.pane(m, (-49.30, 20.4), (-46.35, 20.4), 0.40, 3.05, wall="climbing block north", source="photo")
    # terrace on top of it
    m.flat([(P.W_STONE + .3, 15.8), (-36.6, 15.8), (-36.6, 20.1), (P.W_STONE + .3, 20.1)], P.FLOOR2, "conc", K.PAVER)
    m.coping([(P.W_STONE, 15.8), (-36.6, 15.8), (-36.6, 20.4), (P.W_STONE, 20.4)], P.FLOOR2 - 0.05, 5.72, 0.30, st, "stone")
    m.glass_rail([(P.W_STONE + 0.2, 15.9), (P.W_STONE + 0.2, 20.2), (-41.6, 20.2)], 5.72, 0.98, K.STEEL, left=True)
    if not lod:
        for u, v in ((-48.6, 18.3), (-46.6, 17.6), (-44.6, 18.4)):
            cafe_table(m, u, v, P.FLOOR2)
    # ---- glass storey
    rows = (5.65, 6.42, 7.30, 8.18, 9.07, 10.50)
    kw = dict(rows=rows, frost=(False, True), density=(0.5, 0.25, 0.25, 0.8), blade=0.09)
    g = FN(15.8)
    m.band(g, -50.6, -45.8, [-48.2], "Ta", **kw)
    m.band(g, -44.8, -36.6, [-43.27, -41.4, -39.0], "Tb", **kw)
    m.band(g, -45.8, -44.8, [], "Tc", rows=(8.18, 9.07, 10.50), frost=(False, True), density=(0.8,), ends=(False, False))
    m.doorway(reg, g, -45.8, -44.8, P.FLOOR2, 8.18, "climbing terrace", "door_terrace_n", "climbing hall, second floor, to the terrace", "photo", leaves=1, depth=0.0)
    if not lod:
        m.bar(g, -43.47, -43.07, P.FLOOR2, 10.50, -0.05, 0.16, "satin", K.FIN, "K")
    w = FW(-50.6)
    m.band(w, 5.2, 15.8, [6.9, 8.7, 10.5, 12.3, 14.1], "Td", **dict(kw, rows=(5.55,) + rows[1:]))
    if lod:
        m.quad(w, 3.66, 5.2, 5.55, 10.50, "paint", K.FROST)
    else:
        m.quad(w, 3.66, 5.2, 5.55, 10.50, "frost", K.FROST)
        for z in rows[1:]:
            m.bar(w, 3.66, 5.2, z - .020, z + .020, 0, .062, "satin", K.TRANSOM, "KLR")
    reg.pane(m, (-50.6, 15.8), (-36.6, 15.8), 5.65, 9.07, wall="climbing block north, upper floor", source="photo")
    reg.pane(m, (-50.6, 15.8), (-50.6, 5.2), 5.55, 9.07, wall="climbing block west, upper floor", source="photo")
    for q, a0, a1 in ((g, -50.66, -36.6), (w, 1.5, 15.8 - 0.35)):                # low upstand behind the glass, thin cap on top
        m.bar(q, a0, a1, 10.25, 10.52, -0.35, -0.03, "satin", K.UNIT, "TB")
        m.bar(q, a0, a1, 10.52, 10.60, -0.35, 0.06, "satin", K.FIN, "")


def cafe_table(m, u, v, z):
    m.tube([(u, v, z), (u, v, z + 0.72)], 0.03, "paint", 6, K.WHITE, caps=False)
    ring = [(u + 0.42 * c, v + 0.42 * s) for c, s in ((1, 0), (.71, .71), (0, 1), (-.71, .71), (-1, 0), (-.71, -.71), (0, -1), (.71, -.71))]
    m.flat(ring, z + 0.74, "paint", K.WHITE)
    m.flat(ring, z + 0.72, "paint", tone(K.WHITE, 0.7), up=False)
    for k, (du, dv) in enumerate(((0.75, 0.1), (-0.7, 0.25), (0.1, -0.78))):
        c = ((0.75, 0.62, 0.08), (0.02, 0.22, 0.62), (0.85, 0.85, 0.82))[k]
        m.block(u + du - 0.2, u + du + 0.2, v + dv - 0.2, v + dv + 0.2, z + 0.42, z + 0.46, "paint", c)
        s = 1 if du > 0 else -1
        m.block(u + du + s * 0.17, u + du + s * 0.21, v + dv - 0.2, v + dv + 0.2, z + 0.46, z + 0.82, "paint", c)
        for a in (-0.17, 0.17):
            m.tube([(u + du + a, v + dv + a, z), (u + du + a, v + dv + a, z + 0.42)], 0.012, "metal", 4, K.STEEL, caps=False)
            m.tube([(u + du + a, v + dv - a, z), (u + du + a, v + dv - a, z + 0.42)], 0.012, "metal", 4, K.STEEL, caps=False)


def street(m, reg):
    lod = m.lod
    s, st = FW(P.W_STONE), K.STONE
    ent, side = rect(7.1, 14.7, P.FLOOR, 3.03), rect(-10.6, -9.6, 0.26, 2.40)
    m.wall(s, [(-43.2, G), (20.4, G), (20.4, 5.72), (3.66, 5.72), (3.60, 5.35), (-8.3, 3.25), (ST, 3.49), (ST, 2.85), (-43.2, 2.85)], "stone", st, [ent, side], dirt=0.15,
           inside=K.DOORGLASS if lod else None)
    for a0, a1 in ((ST, -45.85), (-45.0, -43.2)):
        m.wall(s, rect(a0, a1, G, 0.80), "stone", st)
    if not lod:
        m.tunnel(s, ent, 0.24, K.BRONZE, "satin")
        m.tunnel(s, side, 0.24, tone(st, .85), "stone")
        with m.obj("glass_bands"):
            for a0, a1 in ((7.1, 10.1), (11.6, 14.7)):
                m.quad(s, a0, a1, P.FLOOR, 3.03, "clear", (1, 1, 1), o=-0.16)
        for a in (7.13, 8.6, 13.15, 14.67):
            m.bar(s, a - .03, a + .03, P.FLOOR, 3.03, -0.16, -0.10, "satin", K.MULLION, "KTB")
        for a0, a1 in ((7.1, 10.1), (11.6, 14.7)):
            for z in (P.FLOOR + .04, 2.50, 3.0):
                m.bar(s, a0, a1, z - .03, z + .03, -0.16, -0.11, "satin", K.MULLION, "KLR")
        reg.pane(m, (P.W_STONE, 14.7), (P.W_STONE, 7.1), P.FLOOR, 3.03, wall="climbing block west, ground floor", source="photo")
    m.doorway(reg, s, 10.1, 11.6, P.FLOOR, 3.03, "climbing block west", "door_west", "climbing hall", "photo", leaves=2, transom=2.55, depth=0.12)
    m.doorway(reg, s, -10.6, -9.6, 0.26, 2.40, "west exit", "door_shut", "exit", "photo", leaves=1, depth=0.12, solid=True, frame=K.BRONZE_D)

    # ---- metal wall
    w = FW(P.W_METAL)
    foot = [(3.66, 5.25), (-8.3, 3.15), (P.S_METAL, 3.39)]
    m.wall(w, [(3.66, 5.25), (3.66, 10.53), (1.5, 10.53), (1.5, P.PARAPET), (-31.9, P.PARAPET), (P.S_METAL, 11.50), (P.S_METAL, 9.05), (-44.4, 9.05), (-44.4, 5.40),
               (P.S_METAL, 5.40), (P.S_METAL, 3.39), (-8.3, 3.15)], "planks", K.METAL)
    for (a, za), (b, zb) in zip(foot, foot[1:]):
        m.poly([(P.W_METAL, a, za), (P.W_METAL, b, zb), (P.W_STONE, b, zb), (P.W_STONE, a, za)], "satin", (0, 0, -1), col=K.BRONZE)
    m.quad(FN(3.66), P.W_METAL, -50.6, 5.25, 10.53, "satin", K.SLATE)

    # ---- flaps
    singles = [(-37.2, -42.4, 8.62), (-35.0, -40.1, 7.20), (-39.9, -42.4, 6.80), (-42.2, -44.3, 6.35), (-37.4, -40.0, 6.30), (-16.0, -18.4, 6.30), (-22.6, -25.0, 6.30),
               (-29.0, -31.4, 7.65), (-31.6, -33.6, 7.25), (-28.2, -30.0, 6.80)]
    for a, b, z in singles:
        n = 2 if abs(a - b) > 3 else 1
        for i in range(n):
            q0, q1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            m.flap(w, min(q0, q1) + .03, max(q0, q1) - .03, z, 0.50, 0.42, K.FIN, K.FIN_D)
    for r in range(17):
        z = P.PARAPET - P.COURSE * (4 + r)
        a = 0.9 - 1.2 * rnd("fw0", r)
        while a > -27.0:
            wd = (1.22, 1.83, 2.44, 2.44)[int(3.999 * rnd("fww", r, a))]
            c = a - wd / 2
            zc, sp = 11.0 + c * 0.155, 1.9 + c * 0.035
            if a - wd > -28 and z < 12.6 + c * 0.05 and rnd("fw", r, a) < 0.60 * pow(2.718, -((z - 0.2 - zc) / (1.25 * sp)) ** 2):
                m.flap(w, a - wd + .03, a - .03, z, 0.44, 0.30 + 0.16 * rnd("fwk", r, a), tone(K.FIN, 0.9 + 0.2 * rnd("fwc", r, a)), K.FIN_D)
            a -= wd


def corner(m, reg):
    """South-west corner: the bronze window box above, louvred glass round the corner below, metal on the south side."""
    lod = m.lod
    br, bd = K.BRONZE_S, K.BRONZE
    z0, z1, y0, y1 = 5.40, 9.05, 5.95, 8.70
    O = [(-51.3, -44.4), (-51.3, -49.7), (-47.4, -49.7)]              # outer edge
    I = [(-50.7, -44.85), (-50.7, -49.1), (-48.2, -49.1)]             # glass
    B = [(P.W_METAL, -44.4), (P.W_METAL, P.S_METAL), (-47.4, P.S_METAL)]     # metal walls
    for i in range(2):
        out = (-1, 0, 0) if i == 0 else (0, -1, 0)
        hint = lambda s: (out[0] * 0.6, out[1] * 0.6, s)
        m.poly([(*O[i], z1), (*O[i + 1], z1), (*I[i + 1], y1), (*I[i], y1)], "satin", hint(-1), col=br)
        m.poly([(*O[i], z0), (*O[i + 1], z0), (*I[i + 1], y0), (*I[i], y0)], "satin", hint(1), col=br)
        m.poly([(*O[i], z1), (*O[i + 1], z1), (*B[i + 1], z1 + .02), (*B[i], z1 + .02)], "satin", (0, 0, 1), col=bd)
        m.poly([(*O[i], z0), (*O[i + 1], z0), (*B[i + 1], z0 - .02), (*B[i], z0 - .02)], "satin", (0, 0, -1), col=bd)
    for i, (n, s) in enumerate((((0, 1, 0), (0, -1, 0)), ((1, 0, 0), (-1, 0, 0)))):
        k = 2 * i
        m.poly([(*O[k], z0), (*O[k], z1), (*I[k], y1), (*I[k], y0)], "satin", s, col=br)
        m.poly([(*O[k], z0), (*O[k], z1), (*B[k], z1), (*B[k], z0)], "satin", n, col=bd)
    shade = lin("#9ccabd")
    for fr, a0, a1, bars, drop in ((FW(-50.7), -49.1, -44.85, (-46.25, -47.8), (0.0, 0.0, 0.0)), (FS(-49.1), -50.7, -48.2, (-49.2,), (0.0, 0.45))):
        if lod:
            m.quad(fr, a0, a1, y0, y1, "paint", tone(shade, 0.75))
            continue
        with m.obj("glass_bands"):
            m.quad(fr, a0, a1, y0, y1, "clear", (1, 1, 1))
        cs = sorted([a0, a1] + list(bars))
        for i, (c0, c1) in enumerate(zip(cs, cs[1:])):
            m.quad(fr, c0, c1, y0 + (y1 - y0) * drop[i], y1, "matte", shade, o=-0.12)
        for a in cs:
            m.bar(fr, a - .03, a + .03, y0, y1, -0.02, 0.05, "satin", K.SLATE, "KTB")
        for z in (y0, y1):
            m.bar(fr, a0, a1, z - .03, z + .03, -0.02, 0.045, "satin", K.SLATE, "KLR")
    reg.pane(m, (-50.7, -44.85), (-50.7, -49.1), y0, y1, wall="corner window west", source="photo")
    reg.pane(m, (-50.7, -49.1), (-48.2, -49.1), y0, y1, wall="corner window south", source="photo")

    # ---- louvred glass on the ground floor
    rows = (0.80, 1.47, 2.13, 2.85)
    kw = dict(rows=rows, frost=(False, False), density=(0.86, 0.92, 0.95), blade=0.05, pitch=7, bh=0.020)
    m.band(FW(P.W_STONE), ST, -45.85, [-47.3], "Ca", **kw)
    m.band(FW(P.W_STONE), -45.0, -43.2, [], "Cb", **kw)
    m.band(FS(ST), P.W_STONE, -45.5, [-48.9, -47.4], "Cc", **kw)
    m.band(FW(P.W_STONE), -45.85, -45.0, [], "Cd", rows=(2.40, 2.85), frost=(False, False), density=(0.9,), ends=(False, False), pitch=4, blade=0.05, bh=0.020)
    if not lod:                                                              # pale blinds behind the glass
        for fr, a0, a1, low in ((FW(P.W_STONE), ST, -45.85, .80), (FW(P.W_STONE), -45.85, -45.0, 2.40), (FW(P.W_STONE), -45.0, -43.2, .80), (FS(ST), P.W_STONE, -45.5, .80)):
            m.quad(fr, a0, a1, low, 2.85, "matte", shade, o=-0.12)
    m.doorway(reg, FW(P.W_STONE), -45.85, -45.0, P.FLOOR, 2.40, "south-west corner", "door_shut", "ground floor offices", "photo", leaves=1, depth=0.02)
    reg.pane(m, (P.W_STONE, -43.2), (P.W_STONE, ST), 0.80, 2.85, wall="corner, ground floor west", source="photo")
    reg.pane(m, (P.W_STONE, ST), (-45.5, ST), 0.80, 2.85, wall="corner, ground floor south", source="photo")

    # ---- metal on the south side
    s = FS(P.S_METAL)
    e = BAY_W
    m.wall(s, [(P.W_METAL, 3.39), (e, 3.50), (e, 11.10), (P.W_METAL, 11.50), (P.W_METAL, z1), (-47.4, z1), (-47.4, z0), (P.W_METAL, z0)], "planks", K.METAL)
    m.poly([(P.W_METAL, P.S_METAL, 3.39), (e, P.S_METAL, 3.50), (e, ST, 3.50), (P.W_METAL, ST, 3.39)], "satin", (0, 0, -1), col=bd)


def south(m, reg):
    """Stone ground floor along the service lane and the deep bronze-framed bay above it."""
    lod = m.lod
    st = K.STONE
    m.wall(FS(ST), [(P.W_STONE, G), (-15.4, G), (-15.4, 4.5), (BAY_E, 4.5), (BAY_E, 3.70), (BAY_W, 3.70), (BAY_W, 3.55), (P.W_STONE, 3.45), (P.W_STONE, 2.85), (-45.5, 2.85), (-45.5, 0.80),
                    (P.W_STONE, 0.80)], "stone", st, dirt=0.10)
    f = FS(BAY_S)
    b, bs, bd = K.BRONZE, K.BRONZE_S, K.BRONZE_D
    m.quad(f, BAY_W, BAY_E, 3.70, 5.45, "satin", b)
    if not lod:
        for i in range(1, 12):                                             # joints of the fascia
            a = BAY_W + (BAY_E - BAY_W) * i / 12
            m.quad(f, a - .012, a + .012, 3.70, 5.45, "matte", bd, o=0.004)
    m.flat([(BAY_W, ST), (BAY_E, ST), (BAY_E, BAY_S), (BAY_W, BAY_S)], 3.70, "satin", bd, up=False)
    m.quad(FW(BAY_W), BAY_S, P.S_METAL, 3.70, 11.10, "satin", b)
    m.bar(f, BAY_W, BAY_E, 10.92, 11.10, -0.02, 0.0, "satin", b, "KTB")
    jamb = -42.6
    zt, zs = 10.05, 5.85
    m.poly([(BAY_W, BAY_S, 10.92), (BAY_E, BAY_S, 10.92), (-20.3, BAY_G, zt), (jamb, BAY_G, zt)], "satin", (0, -0.4, -1), col=bs)
    m.poly([(BAY_W, BAY_S, 5.45), (BAY_E, BAY_S, 5.45), (-20.3, BAY_G, zs), (jamb, BAY_G, zs)], "satin", (0, -0.4, 1), col=bs)
    m.poly([(BAY_W, BAY_S, 5.45), (BAY_W, BAY_S, 10.92), (jamb, BAY_G, zt), (jamb, BAY_G, zs)], "satin", (1, -1, 0), col=bs)
    m.poly([(BAY_E, BAY_S, 4.5), (BAY_E, BAY_S, 5.45), (-20.3, BAY_G, zs), (-20.3, BAY_G, 4.5)], "satin", (1, 0, 0), col=bd)
    m.band(FS(BAY_G), jamb, -20.3, [jamb + 2.03 * i for i in range(1, 11)], "S", rows=(zs, 6.52, 7.42, 8.32, 9.18, zt), frost=(False, True), density=(0.35, 0.2, 0.2, 0.55))
    reg.pane(m, (jamb, BAY_G), (-20.3, BAY_G), zs, 9.18, wall="south bay", source="photo from the pool side, plan from lidar")


def terrace(m, reg):
    """Terrace over the west end of the pool deck, and the stone ground floor under it."""
    lod = m.lod
    b, bd, st = K.BRONZE, K.BRONZE_D, K.STONE
    n, z = -32.0, P.FLOOR2
    inner = [(-20.3, BAY_G), (-19.2, -42.0), (-18.3, -36.0), (-17.6, n)]
    m.flat([(-19.6, BAY_S + .1), (TERR_E, BAY_S + .1), (TERR_E, n)] + inner[::-1], z, "conc", K.PAVER)
    e = FE(TERR_E)
    m.quad(e, BAY_S, n, 4.50, z + .03, "satin", b)
    m.quad(FS(BAY_S), BAY_E, TERR_E, 4.50, z + .03, "satin", b)
    m.quad(FN(n), -17.7, TERR_E, 4.50, z + .03, "satin", b)
    m.flat([(-15.4, BAY_S), (TERR_E, BAY_S), (TERR_E, n), (-17.7, n), (-17.7, -32.2), (-15.4, -32.2)], 4.50, "satin", bd, up=False)
    m.flat([(BAY_E, BAY_S), (-15.4, BAY_S), (-15.4, ST), (BAY_E, ST)], 4.50, "satin", bd, up=False)
    m.glass_rail([(-19.0, BAY_S + .15), (TERR_E - .1, BAY_S + .15), (TERR_E - .1, n - .1), (-17.4, n - .1)], z, 1.05, K.STEEL)
    if not lod:
        for u, v in ((-16.9, -46.5), (-16.6, -43.0), (-16.3, -39.6), (-16.1, -36.4)):
            cafe_table(m, u, v, z)
    # arm to the east over the side gate
    m.block(TERR_E, -4.0, -50.1, -48.0, 5.05, 5.60, "satin", b, "W")
    for u in (-4.4, -9.5):
        m.block(u - .1, u + .1, -49.2, -49.0, G, 5.05, "satin", bd, "TB")
    # ---- stone wall under the terrace, with service doors
    w = FE(-15.4)
    big, dark = rect(-44.1, -37.6, P.FLOOR, 2.60), rect(-48.0, -44.1, P.FLOOR, 2.60)
    m.wall(w, rect(ST, -32.2, G, 4.5), "stone", st, [rect(-48.0, -37.6, P.FLOOR, 2.60)], dirt=0.15, inside=K.BRONZE_D if lod else None)
    m.wall(FN(-32.2), rect(-19.4, -15.4, G, 4.54), "stone", st)
    m.bar(w, -48.3, -37.1, 2.60, 3.15, 0.0, 0.55, "satin", b, "K")
    m.bar(w, -37.6, -37.1, G, 2.60, 0.0, 0.55, "satin", b, "KTB")
    if not lod:
        m.tunnel(w, big, 0.24, bd, "satin", skip=(3,))
        m.tunnel(w, dark, 2.2, K.SLATE_D, "matte", skip=(1,))
        m.quad(w, -48.0, -44.1, P.FLOOR, 2.60, "matte", K.SLATE_D, o=-2.2)
        m.quad(FS(-44.1), -17.6, -15.4, P.FLOOR, 2.60, "matte", K.SLATE_D)
    m.doorway(reg, w, -40.55, -37.6, P.FLOOR, 2.60, "deck store 1", "door_shut", "pool store under the terrace", "photo", leaves=1, depth=0.10, solid=True, frame=K.WHITE, kind="sliding")
    m.doorway(reg, w, -44.1, -40.55, P.FLOOR, 2.60, "deck store 2", "door_shut", "pool store under the terrace", "photo", leaves=2, depth=0.10, solid=True, frame=K.WHITE)
