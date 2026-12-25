"""The long side along Paseo de San Carlos: stone base, overhanging glass band with a slanted end, metal wall with flaps."""
import math

import look as K
import params as P
import tex
from kit import FE, FN, FW, lin, rect, rnd, tone

G = -0.25                           # walls go this far below the ground


def on_line(l, z):
    (a0, z0), (a1, z1) = l
    return a0 + (a1 - a0) * (z - z0) / (z1 - z0)


def build(m, reg):
    lod = m.lod
    base, metal, glass = FN(P.N_BASE), FN(P.N_METAL), FN(P.N_GLASS)
    x0, x1 = -34.6, P.E_WALL - 0.3
    foot = on_line(P.DIAG_N, 4.60)
    # ---- stone base with its windows and doors
    door1 = rect(-23.05, -22.05, P.FLOOR, 3.0)
    strip = rect(-21.85, -1.10, 0.52, 3.0)
    door2 = rect(-0.80, 4.20, P.FLOOR, 3.0)
    m.wall(base, [(x0, G), (x1, G), (x1, 3.15), (foot - 0.9, 3.15), (foot - 0.9, 4.62), (x0, 4.62)], "stone", K.STONE, [door1, strip, door2], dirt=0.13,
           inside=tone(lin("#31444a"), 1.0) if lod else None)
    if not lod:
        for h in (door1, strip, door2):
            m.tunnel(base, h, 0.24, tone(K.STONE, 0.86), "stone")
        # window strip: bronze frame, panes of 1.48 m
        n = 14
        with m.obj("glass_bands"):
            m.quad(base, -21.85, -1.10, 0.52, 3.0, "clear", (1, 1, 1), o=-0.16)
        for i in range(n + 1):
            a = -21.85 + 20.75 * i / n
            m.bar(base, max(a - 0.03, -21.85), min(a + 0.03, -1.10), 0.52, 3.0, -0.16, -0.10, "satin", K.MULLION, "KTB")
        for z0, z1 in ((0.52, 0.58), (2.44, 2.50), (2.94, 3.0)):
            m.bar(base, -21.85, -1.10, z0, z1, -0.16, -0.11, "satin", K.MULLION, "KLR")
        reg.pane(m, (-21.85, P.N_BASE), (-1.10, P.N_BASE), 0.52, 3.0, wall="north base", source="photo")
        # the low louvred ledge in front of it
        m.bar(base, -21.9, -1.0, 0.44, 0.52, 0.0, 0.52, "satin", K.SLATE, "K")
        for i in range(4):
            m.bar(base, -21.9, -1.0, 0.10 + 0.085 * i, 0.15 + 0.085 * i, 0.40, 0.46, "satin", K.SLATE, "K")
        m.quad(base, -21.9, -1.0, 0.0, 0.44, "matte", K.BLACK, o=0.30)
        for a in range(-21, 0, 3):
            m.bar(base, a - 0.04, a + 0.04, 0.0, 0.44, 0.02, 0.47, "satin", K.SLATE_D, "KTB")
    m.doorway(reg, base, -23.05, -22.05, P.FLOOR, 3.0, "north single", "door_shut", "ground floor, beside the window strip", "photo", leaves=1, transom=2.5, depth=0.14, hinges=[1])
    for i, (a0, a1) in enumerate(((-0.80, 1.70), (1.70, 4.20))):
        m.doorway(reg, base, a0, a1, P.FLOOR, 3.0, "north pair %d" % (i + 1), "door_north_%s" % "bc"[i], "ground floor, middle of the paseo side", "photo", leaves=2, transom=2.5, depth=0.14)

    # ---- overhanging glass band
    hi = lambda z: on_line(P.DIAG_N, z)
    bars = [P.W_BOX + 2.06 * i for i in range(30)]
    m.band(glass, P.W_BOX, 15.0, bars, "N", hi=hi, density=(0.85, 0.34, 0.14, 0.30), ends=(True, False))
    reg.pane(m, (P.W_BOX, P.N_GLASS), (15.0, P.N_GLASS), 5.60, 9.18, wall="north band", slantedEnd=[[15.0, 10.05], [21.0, 4.60]], source="photo and lidar")
    m.bar(glass, P.W_BOX, foot, 4.58, 4.88, -0.40, 0.03, "satin", K.SLATE, "KTB" if not lod else "KTBL")
    m.flat([(P.W_BOX, P.N_BASE), (foot, P.N_BASE), (foot, P.N_GLASS), (P.W_BOX, P.N_GLASS)], 4.58, "conc", K.CREAM, up=False)
    n = 1 if lod else 18
    for i in range(n):                                                       # line of light under the overhang (photo 17)
        u0 = -34.3 + i * (foot + 34.0) / n
        glow(m, [(u0, 34.02, 4.572), (u0 + 2.75, 34.02, 4.572), (u0 + 2.75, 34.09, 4.572), (u0, 34.09, 4.572)], (0, 0, -1))
    m.bar(glass, P.W_BOX - 0.05, 15.0, 10.05, 10.30, -0.40, 0.10, "satin", K.SLATE, "K")
    # slanted end: a bronze edge, and its return to the metal wall
    a, b = (15.0, 10.05), (foot, 4.60)
    dx, dz = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dz)
    w = (-dz / l * 0.16, dx / l * 0.16)
    m.poly([glass.P(a[0], a[1], .04), glass.P(b[0], b[1], .04), glass.P(b[0] + w[0], b[1] + w[1], .04), glass.P(a[0] + w[0], a[1] + w[1], .04)], "satin", glass.n3(), col=K.BRONZE)
    m.poly([glass.P(a[0] + w[0], a[1] + w[1], .04), glass.P(b[0] + w[0], b[1] + w[1], .04), glass.P(b[0] + w[0], b[1] + w[1], -.42), glass.P(a[0] + w[0], a[1] + w[1], -.42)], "satin",
           (w[0], 0, w[1]), col=K.BRONZE_D)

    # ---- metal wall above and beyond the band
    m.wall(metal, [(P.W_BOX - 0.05, 10.1), (14.9, 10.1), (foot - 0.1, 4.58), (foot - 0.9, 4.58), (foot - 0.9, 3.10), (P.E_WALL, 3.10), (P.E_WALL, P.PARAPET), (P.W_BOX - 0.05, P.PARAPET)],
           "planks", K.METAL_N)
    m.flat([(foot - 0.9, P.N_BASE), (P.E_WALL, P.N_BASE), (P.E_WALL, P.N_METAL), (foot - 0.9, P.N_METAL)], 3.10, "satin", K.BRONZE_D, up=False)
    m.quad(FW(foot - 0.9), P.N_BASE, P.N_METAL, 3.10, 4.58, "satin", K.BRONZE_D)

    # ---- white fold on the wall: the side of the entrance canopy, running out to the east
    fold = FN(P.N_FOLD)
    top = lambda u: 11.55 - (u + 41.8) * 0.0372
    e = -19.5
    m.wall(fold, [(-41.8, soffit(-41.8)), (P.W_BOX, soffit(P.W_BOX)), (P.W_BOX, 10.30), (e, 10.30), (e, top(e)), (-41.8, top(-41.8))], "planks", K.FOLD)
    m.poly([(P.W_BOX, P.N_FOLD, top(P.W_BOX)), (e, P.N_FOLD, top(e)), (e, P.N_METAL, top(e)), (P.W_BOX, P.N_METAL, top(P.W_BOX))], "conc", (0, 0, 1), col=K.FOLD)
    m.quad(FE(e), P.N_METAL, P.N_FOLD, 10.30, top(e), "conc", K.FOLD)

    # ---- flaps: a drift that follows the slanted end, and four single ones over the band
    for a, z, w in ((-12.6, 11.46, 2.3), (-1.8, 11.05, 1.5), (6.4, 11.05, 1.4), (12.4, 11.46, 1.6)):
        m.flap(metal, a, a + w, z, 0.42, 0.34, K.FIN, K.FIN_D)
    for r in range(18):
        z = P.PARAPET - P.COURSE * (6 + r)
        if z < 4.0:
            break
        uc, ww = 23.5 + (11.0 - z) * 3.3, 5.5 + (11.0 - z) * 0.9
        a = on_line(P.DIAG_N, max(4.6, min(10.05, z - 0.4))) + 1.0 + 1.2 * rnd("fn0", r)
        while a < 56.5:
            w = (1.22, 1.83, 2.44)[int(2.999 * rnd("fnw", r, a))]
            if rnd("fn", r, a) < 0.74 * math.exp(-((a + w / 2 - uc) / ww) ** 2):
                m.flap(metal, a, a + w - 0.06, z, 0.42, 0.28 + 0.14 * rnd("fnk", r, a), tone(K.FIN, 0.9 + 0.2 * rnd("fnc", r, a)), K.FIN_D)
            a += w


def glow(m, pts, n):
    """A lamp: it takes the light strip of the picture of the lit rooms, so it shines at night with them."""
    if m.lod:
        return
    with m.obj("lamps"):
        m.poly(pts, "inside", n, uv=[tex.inside_uv("ceiling", 0.25, 0.125)] * len(pts), col=(1.0, 1.0, 1.0))


def soffit(u):
    """Underside of the entrance canopy: it drops from the front edge to the head of the glass."""
    return 10.06 + (P.W_BOX - u) * 0.1385
