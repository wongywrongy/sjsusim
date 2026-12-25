"""The pool side: sweeping glass band under a deep canopy, curved glass of the ground floor, white precast wall, dark boxes."""
import math

import look as K
import params as P
import tex
from entrance import glow
from kit import AB, FE, FN, FS, clip, rect, resample, resample_n, rnd, smooth_line, tone, uv_boards
from north import G, on_line

V_UP = P.UPPER[-1][1]                   # -22.22, the straight part
EDGE = 4.54                             # underside of the second floor
U_ST = 2.0                              # where the straight part starts
CUT_W = -32.0                           # north end of the terrace


def upper_line(step=1.44):
    """The curved part of the band, west end to the start of the straight part."""
    return smooth_line(P.UPPER[:-1], step)


def lower_line():
    """Ground floor glass: points at pane joints, and which panes are doors."""
    fine = smooth_line(P.LOWER, 0.05)
    s = [0.0]
    for a, b in zip(fine, fine[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    at = lambda t: fine[min(range(len(s)), key=lambda i: abs(s[i] - t))]
    near = lambda f: s[min(range(len(fine)), key=lambda i: f(fine[i]))]
    d1, d2 = near(lambda p: abs(p[1] + 29.25)), near(lambda p: abs(p[0] + 5.4))
    marks = [(0.0, d1 - 0.95, 0), (d1 - 0.95, d1 + 0.95, 1), (d1 + 0.95, d2 - 0.95, 0), (d2 - 0.95, d2 + 0.95, 2), (d2 + 0.95, s[-1], 0)]
    out = []
    for a, b, k in marks:
        n = 1 if k else max(1, int(round((b - a) / 1.5)))
        for i in range(n):
            out.append((at(a + (b - a) * i / n), at(a + (b - a) * (i + 1) / n), k))
    return out


def build(m, reg):
    upper(m, reg)
    canopy(m)
    lower(m, reg)
    east_wing(m, reg)
    east_face(m, reg)


def upper(m, reg):
    lod = m.lod
    line = upper_line(1.44 if not lod else 2.9)
    dens = (0.80, 0.45, 0.16, 0.10)
    door = min(range(len(line) - 1), key=lambda i: abs((line[i][1] + line[i + 1][1]) / 2 + 33.4))
    rows_t = (P.FLOOR2 + .03,) + P.ROWS[2:]
    for i, (a, b) in enumerate(zip(line, line[1:])):
        fr = AB(a, b)
        on_terrace = (a[1] + b[1]) / 2 < CUT_W
        kw = dict(cell0=i, ends=(True, False), blade=0.10)
        if i == door and not lod:
            c = fr.L / 2
            m.band(fr, 0, fr.L, [], "P", rows=(8.18, 9.18, 10.05), frost=(False, True), density=(0.3,), **kw)
            m.doorway(reg, fr, c - 0.52, c + 0.52, P.FLOOR2, 8.18, "south terrace", "door_terrace_s", "second floor, to the terrace over the pool deck", "photo", leaves=1, depth=0.0,
                      frame=K.WHITE)
            with m.obj("glass_bands"):
                for x0, x1 in ((0, c - .52), (c + .52, fr.L)):
                    m.quad(fr, x0, x1, P.FLOOR2, 8.18, "clear", (1, 1, 1))
            continue
        if on_terrace:
            m.band(fr, 0, fr.L, [], "P", rows=rows_t, frost=(False, True), density=dens[:1] + dens[1:], **kw)
        else:
            m.band(fr, 0, fr.L, [], "P", density=dens, **kw)
    st = FS(V_UP)
    hi = lambda z: on_line(P.DIAG_S, z)
    n = 22 if not lod else 1
    m.band(st, U_ST, P.DIAG_S[0][0], [U_ST + 1.83 * i for i in range(1, n)], "Q", hi=hi, density=(0.95, 0.85, 0.72, 0.62), ends=(True, False), cell0=len(line))
    reg.pane(m, line[0], line[-1], 5.65, 9.18, wall="pool side, curved band", path=[[round(p[0], 2), round(p[1], 2)] for p in line], source="photo and lidar")
    reg.pane(m, (U_ST, V_UP), (P.DIAG_S[0][0], V_UP), 5.60, 9.18, wall="pool side, straight band", slantedEnd=[list(P.DIAG_S[0]), list(P.DIAG_S[1])], source="photo and lidar")
    # slate strip at the foot of the band
    foot = [p for p in line if p[1] > CUT_W]
    foot = [(-17.6, CUT_W)] + foot + [(38.55, V_UP)]
    ext = [(p[0], p[1]) for p in foot]
    m.ribbon([(a[0], a[1]) for a in _out(ext, 0.03)], EDGE, 4.88, "satin", K.SLATE)
    # slanted end and the wall of vertical boards beyond it
    a, b = P.DIAG_S[0], (38.6, EDGE)
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    w = (-(b[1] - a[1]) / l * 0.14, (b[0] - a[0]) / l * 0.14)
    m.poly([st.P(a[0], a[1], .05), st.P(b[0], b[1], .05), st.P(b[0] + w[0], b[1] + w[1], .05), st.P(a[0] + w[0], a[1] + w[1], .05)], "satin", st.n3(), col=K.BRONZE_D)
    m.wall(st, [(a[0], a[1]), (b[0], b[1]), (43.1, EDGE), (43.1, 10.05)], "planks", K.DARK, uvf=uv_boards)
    m.wall(FE(43.1), rect(V_UP, -20.0, EDGE, 10.8), "planks", K.DARK, uvf=uv_boards)


def _out(line, d):
    from kit import offset_line
    return offset_line(line, -d)


def canopy(m):
    n = 60 if not m.lod else 26
    o, i = resample_n(smooth_line(P.CANOPY, 0.4), n), resample_n(smooth_line(P.CANOPY_IN, 0.4), n)
    g = resample_n(upper_line(0.4) + [(43.1, V_UP)], n)
    zt, zi, ze, zg = 11.10, 11.03, 10.92, 10.05
    for k in range(n):
        a, b = k, k + 1
        m.poly([(*o[a], zt), (*o[b], zt), (*i[b], zi), (*i[a], zi)], "satin", (0, 0, 1), col=K.BRONZE)
        fr = AB(o[a], o[b])
        m.poly([(*o[a], ze), (*o[b], ze), (*o[b], zt), (*o[a], zt)], "satin", fr.n3(), col=K.BRONZE)
        c = tone(K.BRONZE_S, 0.97 + 0.06 * rnd("soffit", k // 2))
        m.poly([(*o[a], ze), (*o[b], ze), (*g[b], zg), (*g[a], zg)], "satin", (0, 0, -1), col=c)
        m.poly([(*i[a], P.ROOF_LOW - .05), (*i[b], P.ROOF_LOW - .05), (*i[b], zi), (*i[a], zi)], "satin", (-fr.n[0], -fr.n[1], 0), col=K.BRONZE_D)
    e, f, h = o[-1], i[-1], g[-1]
    m.poly([(*e, zt), (*f, zi), (*f, P.ROOF_LOW - .05), (h[0], h[1], zg), (*e, ze)], "satin", (1, 0, 0), col=K.BRONZE_D)
    m.canopy_inner = i


def lower(m, reg):
    lod = m.lod
    parts = lower_line()
    rows = (0.50, 2.95, EDGE)
    for k, (a, b, door) in enumerate(parts):
        fr = AB(a, b)
        m.quad(fr, 0, fr.L, G, P.FLOOR if door else 0.50, "conc", K.WHITEWALL, o=0.03)
        if door:
            m.doorway(reg, fr, 0.02, fr.L - 0.02, P.FLOOR, EDGE, "pool pair %d" % door, "door_pool_%s" % "ab"[door - 1], "ground floor hall to the pool deck", "photo", leaves=2, transom=2.55,
                      depth=0.0, back=0.12)
            continue
        m.poly([fr.P(0, .5, .03), fr.P(fr.L, .5, .03), fr.P(fr.L, .5, -.2), fr.P(0, .5, -.2)], "conc", (0, 0, 1), col=K.WHITEWALL)
        m.band(fr, 0, fr.L, [], "L", rows=rows, frost=(False, False), density=(0.0, 0.0), ends=(True, False))
    reg.pane(m, parts[0][0], parts[-1][1], 0.50, 4.50, wall="pool side, ground floor", path=[[round(p[0][0], 2), round(p[0][1], 2)] for p in parts] + [[4.1, -20.4]], source="photo")
    # underside of the second floor
    up = [p for p in upper_line(1.44) if p[1] > CUT_W]
    ring = [(-17.6, CUT_W)] + up + [(43.1, V_UP), (43.1, P.P_WALL), (4.1, P.P_WALL)] + [p[0] for p in parts][::-1]
    m.sheet(lambda a, b, o: (a, b, EDGE), ring, (0, 0, -1), mat="conc", col=K.CREAM)
    for u in range(4, 43, 3):
        glow(m, [(u - .55, -21.35, EDGE - .01), (u + .55, -21.35, EDGE - .01), (u + .55, -21.27, EDGE - .01), (u - .55, -21.27, EDGE - .01)], (0, 0, -1))

    # ---- white precast wall with alcoves
    w = FS(P.P_WALL)
    alc = [(9.4, 10.9), (15.9, 18.65), (21.1, 23.0), (40.9, 42.3)]
    slot = rect(23.3, 40.25, 2.55, 3.05)
    joints = [[(u, G + .1), (u, EDGE)] for u in (6.9, 13.4, 24.6, 29.2, 33.8, 38.4)]
    m.wall(w, rect(4.1, 43.1, G, EDGE), "conc", K.CREAM, [rect(a, b, P.FLOOR, 3.3) for a, b in alc] + [slot], dirt=0.15, grooves=joints, jw=0.03,
           inside=tone(K.CREAM, .35) if lod else None)
    if lod:
        return
    for i, (a, b) in enumerate(alc):
        h = rect(a, b, P.FLOOR, 3.3)
        m.tunnel(w, h, 1.5, tone(K.CREAM, .93), skip=(0,))
        m.flat([(a, P.P_WALL), (b, P.P_WALL), (b, P.P_WALL + 1.5), (a, P.P_WALL + 1.5)], P.FLOOR + .01, "conc", K.DECK)
        back = FS(P.P_WALL + 1.5)
        if i in (1, 3):
            d0, d1 = (16.45, 18.35) if i == 1 else (41.05, 42.10)
            m.wall(back, [(a, P.FLOOR), (d0, P.FLOOR), (d0, 2.45), (d1, 2.45), (d1, P.FLOOR), (b, P.FLOOR), (b, 3.3), (a, 3.3)], "conc", tone(K.CREAM, .9))
            m.doorway(reg, back, d0, d1, P.FLOOR + .01, 2.45, "pool wall %d" % (i // 2 + 1), "door_shut", "changing rooms" if i == 1 else "service rooms", "photo", leaves=2 if i == 1 else 1,
                      depth=0.05, solid=True, frame=K.DOORFRAME_D)
        else:
            m.quad(back, a, b, P.FLOOR, 3.3, "conc", tone(K.CREAM, .88))
    m.tunnel(w, slot, 0.14, K.BRONZE, "satin")
    m.quad(w, 23.3, 40.25, 2.55, 3.05, "glass", K.DOORGLASS, o=-0.14)
    for i in range(13):
        u = 23.3 + 16.95 * i / 12
        m.bar(w, u - .03, u + .03, 2.55, 3.05, -0.14, -0.06, "satin", K.BRONZE, "KTB")
    m.block(18.7, 20.5, -20.85, P.P_WALL, 0.1, 0.55, "conc", K.WHITEWALL, "NB")
    m.quad(FE(43.1), P.P_WALL, -19.65, G, 4.75, "conc", K.CREAM)


def east_wing(m, reg):
    """Box of vertical boards over a recessed cream storey, toward the lap pool on V struts."""
    lod = m.lod
    s, e0, e1 = FS(-19.65), 61.2, 62.77
    fold = rect(44.6, 48.7, P.FLOOR, 3.45)
    alc = [(49.4, 51.5, P.FLOOR), (51.9, 53.3, P.FLOOR), (53.7, 54.9, 0.57)]
    m.wall(s, rect(43.1, e0, G, 4.75), "conc", K.CREAM, [fold] + [rect(a, b, z, 3.5) for a, b, z in alc], dirt=0.15, grooves=[[(58.0, G + .1), (58.0, 4.75)]], jw=0.03,
           inside=tone(K.CREAM, .35) if lod else None)
    m.quad(FE(e0), -19.65, -2.5, G, 4.75, "conc", K.CREAM)
    m.quad(FN(-2.5), 59.5, e0, G, 4.75, "conc", K.CREAM)
    col = K.DARK
    m.wall(FS(-20.0), rect(43.1, e1, 4.75, 10.8), "planks", col, uvf=uv_boards)
    m.wall(FE(e1), rect(-20.0, -2.5, 4.75, 10.8), "planks", col, uvf=uv_boards)
    m.wall(FN(-2.5), rect(P.E_WALL, e1, 4.75, 10.8), "planks", col, uvf=uv_boards)
    m.flat([(43.1, -20.0), (e1, -20.0), (e1, -2.5), (43.1, -2.5)], 4.75, "conc", K.CREAM, up=False)
    for z in (4.75, 10.8):
        d = 0.05
        m.bar(FS(-20.0), 43.1, e1 + d, z - .06, z + .06, 0, d, "satin", K.SLATE_D, "K")
        m.bar(FE(e1), -20.0, -2.5, z - .06, z + .06, 0, d, "satin", K.SLATE_D, "K")
    for v in (-18.6, -13.7, -8.8, -3.9):
        for d in (-1.15, 1.15):
            m.tube([(62.35, v, 3.1), (62.35, v + d, 4.78)], 0.09, "paint", 8, K.WHITE, caps=False)
    if lod:
        return
    m.tunnel(s, fold, 0.3, tone(K.CREAM, .9), skip=(0,))
    m.doorway(reg, s, 44.6, 48.7, P.FLOOR, 3.45, "folding doors", "door_shut", "multipurpose room at the pool deck", "photo", leaves=4, depth=0.18, frame=K.DOORFRAME_D, kind="folding", kick=0.12)
    for i, (a, b, z) in enumerate(alc):
        depth = 1.4 if i != 1 else 2.6
        m.tunnel(s, rect(a, b, z, 3.5), depth, tone(K.CREAM, .93), skip=())
        back = FS(-19.65 + depth)
        if i == 1:
            m.wall(back, [(a, z), (a + .2, z), (a + .2, 2.45), (b - .2, 2.45), (b - .2, z), (b, z), (b, 3.5), (a, 3.5)], "conc", tone(K.CREAM, .85))
            m.doorway(reg, back, a + .2, b - .2, P.FLOOR, 2.45, "passage", "door_shut", "passage beside the folding doors", "photo", leaves=1, depth=0.05, solid=True, frame=K.DOORFRAME_D)
            glow(m, [(a + .4, -18.9, 3.49), (b - .4, -18.9, 3.49), (b - .4, -18.8, 3.49), (a + .4, -18.8, 3.49)], (0, 0, -1))
        else:
            m.quad(back, a, b, z, 3.5, "conc", tone(K.CREAM, .85))
    for u in (54.0, 54.45):                                                  # drinking fountains
        m.block(u, u + .36, -19.55, -19.0, 0.85 if u < 54.2 else 0.72, 1.05 if u < 54.2 else 0.92, "metal", K.STEEL)


def east_face(m, reg):
    """Cream base, slate strip and a field of frosted panes cut by the same diagonal as on the other sides, then closed metal.
    One photograph shows the southern 20 m of it over the bleachers (refs/rec-center/aquatics-a1dfd4.jpg); it is scaled by the
    bleacher wall and the pool edge, about 0.5 m. North of v 14 nothing is known: plain metal."""
    fr, v0 = FE(P.E_WALL), -2.3
    d = lambda z: on_line(P.DIAG_E, z)
    foot, sl0, sl1 = P.DIAG_E[1][1], 4.25, 5.44
    m.quad(FE(P.E_WALL - .3), -2.5, P.N_BASE, G, 4.4, "conc", K.CREAM)
    m.wall(fr, [(d(foot), foot), (P.N_METAL, foot), (P.N_METAL, P.PARAPET), (v0, P.PARAPET), (v0, P.DIAG_E[0][1])], "planks", K.METAL_E)
    m.poly([fr.P(v0, sl0), fr.P(d(sl0), sl0), fr.P(d(sl1), sl1), fr.P(v0, sl1)], "satin", fr.n3(), col=K.SLATE)
    rows = [sl1 + 0.945 * i for i in range(6)]
    top = P.DIAG_E[0][1] - .06
    if m.lod:
        m.poly([fr.P(v0, sl1), fr.P(d(sl1), sl1), fr.P(d(top), top), fr.P(v0, top)], "paint", fr.n3(), col=K.FROST)
    else:
        bars = [v0, -1.15] + [-1.15 + 1.65 * i for i in range(1, 5)] + [9.0]
        for z0, z1 in zip(rows, rows[1:] + [top]):
            for k, (a, b) in enumerate(zip(bars, bars[1:])):
                q = clip([(v0, z0), (d(z0), z0), (d(z1), z1), (v0, z1)], (a, 1.0), (a, 0.0))
                q = clip(q, (b, 0.0), (b, 1.0)) if len(q) > 2 else q
                if len(q) > 2:
                    m.poly([fr.P(*p) for p in q], "glass" if k == 0 else "frost", fr.n3(), col=K.DOORGLASS if k == 0 else tone(K.FROST, 1.0 + .06 * (rnd("east", k, z0) - .5)))
        for a in bars[1:-1]:
            zt = P.DIAG_E[0][1] + (a - v0) * (foot - P.DIAG_E[0][1]) / (P.DIAG_E[1][0] - v0)
            if zt > sl1:
                m.bar(fr, a - .02, a + .02, sl1, zt, 0, .05, "satin", K.MULLION, "KTB")
        for z in rows:
            m.bar(fr, v0, d(z), z - .02, z + .02, 0, .06, "satin", K.TRANSOM, "KLR")
        for a, z, w in ((12.0, 6.75, 1.9), (17.5, 8.0, 1.8)):
            m.flap(fr, a, a + w, z, .42, .34, K.FIN, K.FIN_D)
    a, b = P.DIAG_E                                                       # edge of the metal along the diagonal
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    w = (-(b[1] - a[1]) / l * .10, (b[0] - a[0]) / l * .10)
    m.poly([fr.P(a[0], a[1], .05), fr.P(b[0], b[1], .05), fr.P(b[0] + w[0], b[1] + w[1], .05), fr.P(a[0] + w[0], a[1] + w[1], .05)], "satin", fr.n3(), col=K.SLATE)
    m.flat([(P.E_WALL - .3, -2.5), (P.E_WALL, -2.5), (P.E_WALL, P.N_METAL), (P.E_WALL - .3, P.N_METAL)], foot, "satin", K.SLATE_D, up=False)
    m.flat([(P.E_WALL - .3, -2.5), (P.E_WALL, -2.5), (P.E_WALL, d(sl0)), (P.E_WALL - .3, d(sl0))], sl0, "satin", K.SLATE_D, up=False)
    m.quad(FN(P.N_BASE), P.E_WALL - .3, P.E_WALL - .29, G, 3.1, "stone", K.STONE)
    reg.pane(m, (P.E_WALL, v0), (P.E_WALL, d(sl1)), sl1, top, wall="east face, frosted panes", slantedEnd=[list(P.DIAG_E[0]), list(P.DIAG_E[1])], source="one photo, about 0.5 m")
