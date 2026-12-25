"""The north-west corner: white folded canopy and its leaning leg, glass over the doors, stone block, recessed doors."""
import look as K
import params as P
import tex
from kit import AB, FN, FS, FW, rect, text_width, tone
from north import G, soffit

LINE1, LINE2 = "SPARTAN RECREATION", "AND AQUATIC CENTER"


def glow(m, pts, n):
    """A lamp: it takes the light strip of the picture of the lit rooms, so it shines at night with them."""
    if m.lod:
        return
    with m.obj("lamps"):
        m.poly(pts, "inside", n, uv=[tex.inside_uv("ceiling", 0.25, 0.125)] * len(pts), col=(1.0, 1.0, 1.0))


def sign(m, fr, n, width, y, gap):
    """The two lines of the building's name, as wide as `width`; y: lower end."""
    h = width / text_width(LINE1, 1.0)
    m.letters(LINE1, lambda a, b, o: fr(a, b + y + h + gap, o), n, h, K.LETTER, 0.06)
    m.letters(LINE2, lambda a, b, o: fr(a, b + y, o), n, h, K.LETTER, 0.06)
    return h


def build(m, reg):
    lod = m.lod
    ft = P.N_FOLD
    # ---- the fold: slab over the corner, front edge, leg
    Ti, To = (-41.50, 21.50, soffit(-41.5)), (-41.45, 20.44, 11.30)
    Bi, Bo = (-43.95, 20.94, G), (-44.44, 20.73, G)
    N0, N1 = (-41.8, ft, soffit(-41.8)), (-41.8, ft, 11.55)
    back = -36.60
    legfr = AB((-36.5, 22.66), (-43.95, 20.94))
    s = lambda p: (p[0] + 36.5) / legfr.d[0]
    m.wall(legfr, [(0, G), (s(Bi), G), (s(Ti), Ti[2]), (0, soffit(-36.5))], "planks", K.FOLD)
    white = K.FOLD
    m.poly([Bi, Bo, To, Ti], "conc", (-1, 0, 0.2), col=white)
    m.poly([Bo, (back, 20.44, G), (back, 20.44, 11.10), To], "planks", (0, -1, 0), col=white)
    m.poly([N0, N1, To, Ti], "conc", (-1, 0, 0), col=white)
    m.poly([N1, To, (back, 20.44, 11.10), (back, ft, 11.36)], "conc", (0, 0, 1), col=K.ROOF)
    ring = [(P.W_BOX, ft), (-41.8, ft), (-41.5, 21.5), (-36.5, 22.66)]
    m.poly([(u, v, soffit(u)) for u, v in ring], "planks", (0, 0, -1), uv=[(v / 9.76, u / 8.3) for u, v in ring], col=K.SOFFIT)

    # ---- glass over the doors
    glass = FW(P.W_BOX)
    m.band(glass, 22.4, P.N_GLASS, [32.9, 30.5, 28.1, 25.7, 23.3], "W", density=(0.85, 0.40, 0.12, 0.25), ends=(True, False))
    reg.pane(m, (P.W_BOX, 34.55), (P.W_BOX, 22.6), 5.60, 9.18, wall="over the entrance", source="photo and lidar")
    m.bar(glass, 33.85, P.N_GLASS + 0.03, 4.58, 4.88, -0.05, 0.03, "satin", K.SLATE, "K")
    m.bar(glass, 22.4, P.N_GLASS, 10.0, 10.08, -0.05, 0.10, "satin", K.SLATE, "KLR")
    slot = FW(-36.9)
    if lod:
        m.quad(slot, 22.5, 23.9, G, 4.9, "clear", tex.FAR_GLASS)
    else:
        with m.obj("glass_bands"):
            m.quad(slot, 22.5, 23.9, 0.35, 4.88, "clear", (1, 1, 1))
        m.quad(slot, 22.5, 23.9, G, 0.35, "stone", K.STONE)
        for z in (0.35, 1.2, 2.1, 3.0, 3.95, 4.88):
            m.bar(slot, 22.5, 23.9, z - 0.022, z + 0.022, 0, 0.05, "satin", K.MULLION, "KLR")

    # ---- stone block over the recess
    top = 5.50
    front, st = FW(-37.5), K.STONE
    m.wall(front, [(23.9, G), (26.2, G), (26.2, 3.1), (33.85, 3.1), (33.85, top), (23.9, top)], "stone", st)
    m.wall(FS(23.9), rect(-37.5, -36.5, G, top), "stone", tone(st, 0.96))
    m.wall(FN(P.N_BASE), [(-37.5, 3.1), (-34.6, 3.1), (-34.6, 4.62), (P.W_BOX, 4.62), (P.W_BOX, top), (-37.5, top)], "stone", st)
    m.flat([(-37.5, 23.9), (P.W_BOX, 23.9), (P.W_BOX, 33.85), (-37.5, 33.85)], top, "satin", K.SLATE)
    D0, D1 = (-34.45, 25.47), (-30.10, 29.70)
    recess = [(-37.5, 26.2), (-35.43, 25.38), D0, D1, (-34.6, 32.8), (-34.6, 33.85), (-37.5, 33.85)]
    m.flat(recess, 3.1, "matte", K.SLATE_D, up=False)
    slate = K.SLATE
    m.quad(FW(-34.6), 32.8, 33.85, G, 3.1, "matte", slate)
    a = AB(D1, (-34.6, 32.8), left=True)
    m.quad(a, 0, a.L, G, 3.1, "matte", slate)
    for p, q in (((-37.5, 26.2), (-35.43, 25.38)), ((-35.43, 25.38), D0)):
        a = AB(p, q, left=True)
        m.quad(a, 0, a.L, G, 3.1, "matte", slate)
    for u, v in ((-36.6, 32.4), (-35.0, 31.0), (-33.4, 29.8), (-36.6, 29.4), (-35.2, 28.0), (-36.4, 27.2)):
        glow(m, [(u - .09, v - .09, 3.092), (u + .09, v - .09, 3.092), (u + .09, v + .09, 3.092), (u - .09, v + .09, 3.092)], (0, 0, -1))
    # floor of the recess: meets the paving in front and the threshold
    m.poly([(-37.6, 26.2, 0.07), (-35.43, 25.38, P.FLOOR), (*D0, P.FLOOR), (*D1, P.FLOOR), (-34.6, 32.8, P.FLOOR), (-34.6, 33.95, 0.10), (-37.6, 33.95, 0.07)], "conc", (0, 0, 1), col=K.PAVER)

    # ---- the doors, on a line turned 45 degrees
    fr = AB(D1, D0)
    a0, a1 = (fr.L - 5.76) / 2, (fr.L + 5.76) / 2
    m.doorway(reg, fr, a0, a1, P.FLOOR, 3.08, "main", ["door_main_%d" % (i + 1) for i in range(6)], "lobby", "photo", leaves=6, transom=2.58, depth=0.06,
              frame=K.DOORFRAME, leaf=K.DOORFRAME_D, glass_obj="glass_entry_main")
    for x0, x1 in ((0.0, a0), (a1, fr.L)):
        m.quad(fr, x0, x1, G, 3.1, "satin", K.DOORFRAME, o=-0.05)

    # ---- the name, on the block and on the leg
    sign(m, lambda x, y, o: (-37.5 - o, 33.45 - x, y), (-1, 0, 0), 3.05, 3.80, 0.10)
    n = legfr.n3()
    sign(m, lambda x, y, o: legfr.P(1.52 + x, y, o), n, 4.45, 1.98, 0.14)
