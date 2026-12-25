"""Yoshihiro Uchida Hall: all dimensions and all geometry.

Plan in the building's grid frame (u, v), origin at the manifest anchor: +u looks along compass 59 degrees, +v along 329
("north" below; the street side is "west"). Heights are meters above baseY (0.16). Where a number comes from:
    LIDAR  the county survey of 2020 (raw points): plan about +-0.3 m, heights about +-0.1 m
    MAP    the OSM outline
    PHOTO  scaled from photographs against edges known from the lidar: about +-0.2 m
    GUESS  not visible in any reference; listed in GUESSED
"""
import math

from kit import Hole, Kit, h01, letters, text_width
from lib.geo import WF, add, dot, mul, newell
import tex

NAME = "uchida_hall"
OSM_ID = 649334874
THETA = 31.1135
BOTTOM = -0.65                       # the ground runs from -0.18 to +0.15 along the walls
R = math.radians

GUESSED = ["annex: 59 end, 329 wall of the one-floor strip, colour of the window frames (photos are older than the 2014 rebuild)", "south gable colours (taken from the north gable)",
           "court wall: window spacing beyond the two photographed columns", "street wall north of the first buttress: upper window spacing", "north-west porch: depth and doors", "glass walls of the lobby toward the terrace"]

# ---- LIDAR sections
HALL = {"u0": -34.0, "low": -33.5, "u1": 3.6, "v0": -21.6, "v1": 18.0, "par": 8.95, "ledge": -32.7}
HALL_R = [(-32.7, 8.95), (-32.1, 9.45), (-31.4, 10.05), (-30.7, 10.55), (-29.2, 11.35), (-27.7, 12.05), (-26.0, 12.75), (-24.2, 13.4), (-22.2, 13.98), (-20.2, 14.4), (-18.2, 14.66), (-16.2, 14.75), (-14.2, 14.68),
          (-12.2, 14.46), (-10.2, 14.12), (-8.4, 13.77), (-6.5, 13.3), (-5.5, 13.0), (-3.5, 12.25), (-1.5, 11.38), (-0.5, 10.8), (0.5, 10.2), (1.5, 9.62), (2.5, 8.95), (3.6, 8.3)]
WING_R = [(-10.8, 5.62), (-9.8, 5.9), (-8.7, 6.75), (-7.7, 7.35), (-6.7, 7.9), (-5.7, 8.35), (-4.7, 8.76), (-3.2, 9.25), (-1.7, 9.6), (0.0, 9.78), (1.7, 9.6), (3.2, 9.25), (4.7, 8.76), (5.7, 8.35), (6.7, 7.9), (7.7, 7.35), (8.7, 6.75), (9.8, 5.9), (10.8, 5.62)]
WING = {"c": -15.3, "u0": -26.9, "u1": -3.7, "n": 44.4, "s": -33.5}
LOBBY_R = [(-5.0, 10.15), (-3.5, 10.12), (-1.5, 10.03), (0.5, 9.85), (2.5, 9.58), (4.5, 9.25), (6.0, 8.95), (7.3, 8.65), (8.65, 8.28), (9.6, 7.99), (10.65, 7.6)]
BAY_SW, BAY_NW, BAY_SE = ((-30.955, -23.585), 3.185, 7.05, 9.05), ((-31.45, 20.21), 2.655, 6.85, 8.2), ((0.1, -23.5), 2.5, 6.8, 8.25)       # centre, radius, wall top, apex
BUTT = [-15.8 + 5.2 * k for k in range(6)]          # PHOTO: centres of the street buttresses
PORCH = {"v1": -16.9, "top": 2.88, "u": -31.0, "d0": -20.4, "d1": -18.4, "z": 0.12}
NP = {"u0": -28.75, "u1": -26.9, "v0": 20.3, "v1": 22.8, "z": 0.10}
TERR = [(9.6, 25.6), (10.0, 27.0), (11.0, 28.6), (12.4, 30.1), (14.2, 31.0), (16.6, 31.2), (19.2, 30.9), (22.0, 30.75), (24.2, 30.4), (25.4, 29.5), (26.0, 28.2), (26.15, 26.0), (26.15, 13.0)]
AN = {"u0": 8.65, "u1": 43.8, "v0": -18.6, "v1": 8.25, "roof": 8.9, "par": 9.85}
FS = {"u0": 11.63, "u1": 46.2, "v0": -25.85, "roof": 3.65, "par": 4.9}
ST = {"u1": 14.5, "v1": 13.1, "roof": 8.7, "par": 9.9}
STRIP = {"u1": 38.9, "v1": 12.7, "roof": 3.9}
LINK_V, LINK_EDGE = -24.42, -25.55


class Model(Kit):
    swatches = tex.swatch_uvs()
    strips = tex.strips()
    pictures = tex.pictures()
    far = {"brick": "brickS", "roof": "roofS"}


def N(v, ue, uw): return WF((ue, v), (uw, v))
def S(v, uw, ue): return WF((uw, v), (ue, v))
def W(u, vn, vs): return WF((u, vn), (u, vs))
def E(u, vs, vn): return WF((u, vs), (u, vn))


def interp(tab, x):
    for (a, p), (b, q) in zip(tab[:-1], tab[1:]):
        if x <= b:
            return p + (q - p) * (x - a) / (b - a)
    return tab[-1][1]


def span(tab, a, b):
    """The table cut to a..b."""
    return [(a, interp(tab, a))] + [q for q in tab if a + 1e-6 < q[0] < b - 1e-6] + [(b, interp(tab, b))]


hall_z = lambda u: interp(HALL_R, u)                    # noqa: E731
wing_z = lambda u: interp(WING_R, u - WING["c"])        # noqa: E731
lobby_z = lambda u: interp(LOBBY_R, u)                  # noqa: E731


# =================================================================================================== builders
def sheet(m, rows, mat, hint, skip=None, smooth=True, closed=False, vaxis=None):
    """A smooth skin over rows of 3D points, unrolled for its texture. hint: which way is out (vector or function of
    row and column). Texture U runs along a row, V across the rows; vaxis='col' turns that by 90 degrees."""
    nr, nc = len(rows), len(rows[0])
    dist = lambda a, b: math.dist(a, b)                 # noqa: E731
    x, y = [0.0], [0.0]
    for c in range(nc - 1):
        x.append(x[-1] + max(dist(rows[0][c], rows[0][c + 1]), dist(rows[-1][c], rows[-1][c + 1])))
    for r in range(nr - 1):
        y.append(y[-1] + dist(rows[r][nc // 2], rows[r + 1][nc // 2]))
    su, sv = tex.METERS.get(mat, (1.0, 1.0))
    ids = [[m.vert(p) for p in row] for row in rows]
    key = m.island()
    for r in range(nr - 1):
        for c in range(nc - 1):
            if skip and skip(r, c):
                continue
            q = [(r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c)]
            n = newell([rows[a][b] for a, b in q])
            if math.sqrt(dot(n, n)) < 1e-9:
                continue
            if dot(n, hint(r, c) if callable(hint) else hint) < 0:
                q = q[::-1]
            xy = [(x[b], y[a]) for a, b in q]
            uv = [(p / su, t / sv) for p, t in xy] if vaxis is None else [(t / su, p / sv) for p, t in xy]
            m.face([ids[a][b] for a, b in q], mat, smooth, uv, (key, xy))


class Slit:
    def __init__(self, deg, w, z0, z1):
        self.a, self.w, self.z0, self.z1 = R(deg), w, z0, z1


def drum(m, c, r, a0, a1, z0, z1, mat, slits=(), step=9.0, depth=0.24):
    """Upright cylinder wall from angle a0 to a1 (degrees) with narrow windows."""
    a0, a1 = R(a0), R(a1)
    n = max(2, int(round(math.degrees(a1 - a0) / (step if m.lod == 0 else step * 2.4))))
    ang = {round(a0 + (a1 - a0) * k / n, 6) for k in range(n + 1)}
    zs = {z0, z1}
    sl = [] if m.lod else list(slits)
    for s in sl:
        h = s.w / 2 / r
        ang = {a for a in ang if not (s.a - h - 0.02 < a < s.a + h + 0.02)} | {round(s.a - h, 6), round(s.a + h, 6)}
        zs |= {s.z0, s.z1}
    ang, zs = sorted(ang), sorted(zs)
    P = lambda a, z, d=0.0: (c[0] + (r + d) * math.cos(a), c[1] + (r + d) * math.sin(a), z)          # noqa: E731
    rows = [[P(a, z) for a in ang] for z in zs]

    def skip(i, j):
        am, zm = (ang[j] + ang[j + 1]) / 2, (zs[i] + zs[i + 1]) / 2
        return any(abs(am - s.a) < s.w / 2 / r and s.z0 < zm < s.z1 for s in sl)
    sheet(m, rows, mat, lambda i, j: (math.cos((ang[j] + ang[j + 1]) / 2), math.sin((ang[j] + ang[j + 1]) / 2), 0), skip)
    for s in slits:
        h, o = s.w / 2 / r, (math.cos(s.a), math.sin(s.a), 0)
        b, t = s.a - h, s.a + h
        if m.lod:
            m.poly([P(b, s.z0, .03), P(t, s.z0, .03), P(t, s.z1, .03), P(b, s.z1, .03)], "glass", o)
            continue
        d = -depth
        side = (-math.sin(s.a), math.cos(s.a), 0)
        m.poly([P(b, s.z0), P(b, s.z1), P(b, s.z1, d), P(b, s.z0, d)], mat, side)
        m.poly([P(t, s.z0), P(t, s.z1), P(t, s.z1, d), P(t, s.z0, d)], mat, mul(side, -1))
        m.poly([P(b, s.z0), P(t, s.z0), P(t, s.z0, d), P(b, s.z0, d)], "white", (0, 0, 1))
        m.poly([P(b, s.z1), P(t, s.z1), P(t, s.z1, d), P(b, s.z1, d)], mat, (0, 0, -1))
        m.poly([P(b, s.z0, d), P(t, s.z0, d), P(t, s.z1, d), P(b, s.z1, d)], "glass", o)
        k = 0.05 / r
        for x0, x1, y0, y1 in ((b, b + k, s.z0, s.z1), (t - k, t, s.z0, s.z1), (b, t, s.z0, s.z0 + .05), (b, t, s.z1 - .05, s.z1)):
            m.poly([P(x0, y0, d + .03), P(x1, y0, d + .03), P(x1, y1, d + .03), P(x0, y1, d + .03)], "white", o)


EAVE = [(0.0, 0.0), (0.13, 0.0), (0.24, 0.07), (0.29, 0.18), (0.25, 0.30), (0.14, 0.37)]          # PHOTO: round red eave


def bay(m, spec, slits, a0, a1, base=1.38, over=None):
    """One of the round corner bays: brick base, stucco drum, round red eave, shallow clay cone."""
    c, r, zt, apex = spec
    m.tag = "bays"
    drum(m, c, r + 0.05, a0, a1, BOTTOM, base, "brick", [s for s in slits if s.z1 < base])
    if over:                                            # the stucco above the street porch reaches further round
        zp, a2 = over
        drum(m, c, r, a0, a1, base - 0.02, zp, "stucco")
        drum(m, c, r, a2, a1, zp, zt + 0.05, "stucco", slits)
    else:
        drum(m, c, r, a0, a1, base - 0.02, zt + 0.05, "stucco", slits)
    k = 40 if m.lod == 0 else 14
    A = [math.tau * i / k for i in range(k + 1)]
    ring = lambda rr, z: [(c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), z) for a in A]          # noqa: E731
    out = lambda i, j: (math.cos((A[j] + A[j + 1]) / 2), math.sin((A[j] + A[j + 1]) / 2), 0)         # noqa: E731
    if m.lod == 0:
        sheet(m, [ring(r + 0.05, base), ring(r - 0.02, base)], "stone", (0, 0, 1), smooth=False)
    prof = EAVE if m.lod == 0 else [EAVE[0], EAVE[3], EAVE[5]]
    sheet(m, [ring(r + d, zt + z) for d, z in prof], "red", lambda i, j: add(out(i, j), (0, 0, (-1.5 if i == 0 else 0.8 * (i - 2)))))
    z0 = zt + EAVE[-1][1]
    sheet(m, [ring(r + 0.16, z0 - 0.02), ring(r * 0.55, z0 + (apex - z0) * 0.5), ring(0.02, apex)], "tile", (0, 0, 1))


def red_eave(m, wf, s0, s1, zt):
    prof = EAVE if m.lod == 0 else [EAVE[0], EAVE[3], EAVE[5]]
    sheet(m, [[wf.P(s0, zt + z, d), wf.P(s1, zt + z, d)] for d, z in prof], "red", lambda i, j: add(wf.n3(), (0, 0, (-1.5 if i == 0 else 0.8 * (i - 2)))))


def vault(m, prof, v0, v1, mat, dz=0.0):
    """A roof surface that is curved along u and straight along v."""
    if m.lod and len(prof) > 5:
        prof = prof[:1] + prof[1:-1][::2] + prof[-1:]
    sheet(m, [[(u, v, z + dz) for u, z in prof] for v in (v0, v1)], mat, (0, 0, 1), vaxis="col")


def topline(m, wf, s0, s1, zf, step=1.0):
    """Function s -> height with the breaks wallgrid needs."""
    n = max(1, int(math.ceil((s1 - s0) / (step if m.lod == 0 else 2.4 * step))))
    f = lambda s: zf(s)                                 # noqa: E731
    f.breaks = [s0 + (s1 - s0) * k / n for k in range(n + 1)]
    return f


def gable(m, wf, s0, s1, z0, zf, holes=(), thick=0.4, back=None, step=1.0, over=0.04, mat="stucco"):
    """A wall whose top follows zf(s), with a white coping `thick` deep. back: function s -> roof height behind it."""
    t = topline(m, wf, s0, s1, zf, step)
    zmin = min(t(b) for b in t.breaks)
    m.wallgrid(wf, z0, max([z0 + 0.1] + [h.z1 for h in holes] + [zmin - 0.05]), mat, holes, s0, s1, top=t)
    b = t.breaks
    front, rear = [wf.P(s, t(s), over) for s in b], [wf.P(s, t(s), -thick) for s in b]
    sheet(m, [front, rear], "white", (0, 0, 1))
    if m.lod == 0:
        sheet(m, [[wf.P(s, t(s) - 0.14, over) for s in b], front], "white", wf.n3())
        sheet(m, [[wf.P(s, t(s) - 0.14, 0) for s in b], [wf.P(s, t(s) - 0.14, over) for s in b]], "white", (0, 0, -1))
    if back:
        sheet(m, [[wf.P(s, min(back(s), t(s)) - 0.05, -thick) for s in b], rear], mat, mul(wf.n3(), -1))


def coping(m, wf, s0, s1, z, thick=0.35, h=0.12, over=0.05, zr=None, mat="white"):
    """Flat parapet cap along a wall, with the back of the parapet down to the roof zr."""
    m.wbox(wf, s0, s1, -thick, over, z - h, z, mat, skip="" if m.lod == 0 else "BLR")
    if zr is not None:
        m.poly([wf.P(s0, zr, -thick + 0.03), wf.P(s1, zr, -thick + 0.03), wf.P(s1, z - h, -thick + 0.03), wf.P(s0, z - h, -thick + 0.03)], "stucco", mul(wf.n3(), -1))


def base(m, wf, s0, s1, z1, out=0.05, z0=BOTTOM):
    """Brick base with a thin ledge."""
    m.tag = "bases"
    m.quad(wf, s0, s1, z0, z1, out, "brick")
    if m.lod == 0:
        m.wbox(wf, s0, s1, 0.0, out + 0.015, z1, z1 + 0.035, "white", skip="KB")
        for s, sg in ((s0, -1), (s1, 1)):
            m.poly([wf.P(s, z0, 0), wf.P(s, z0, out), wf.P(s, z1, out), wf.P(s, z1, 0)], "brick", mul(wf.d3(), sg))


def fin(m, wf, s, w, d0, d1, z0, z1, mat="red", drop=0.10):
    """An upright rib with softened front edges and a slightly sloping top."""
    m.tag = "ribs"
    b = 0.05 if m.lod == 0 else 0.0
    a, c = s - w / 2, s + w / 2
    path = [(a, d0), (a, d1 - b), (a + b, d1), (c - b, d1), (c, d1 - b), (c, d0)] if b else [(a, d0), (a, d1), (c, d1), (c, d0)]
    zt = lambda o: z1 - drop * max(0, (o - d0)) / max(d1 - d0, 1e-6)          # noqa: E731
    for (p, o), (q, k) in zip(path[:-1], path[1:]):
        nn = add(mul(wf.d3(), o - k), mul(wf.n3(), (q - p)))
        m.poly([wf.P(p, z0, o), wf.P(q, z0, k), wf.P(q, zt(k), k), wf.P(p, zt(o), o)], mat, nn)
    m.poly([wf.P(p, zt(o), o) for p, o in path], mat, (0, 0, 1))
    m.poly([wf.P(a, z0, d0), wf.P(c, z0, d0), wf.P(c, zt(d0), d0), wf.P(a, zt(d0), d0)], mat, mul(wf.n3(), -1))
    m.poly([wf.P(p, z0, o) for p, o in path], mat, (0, 0, -1))


def win(m, wf, s, w, z0, z1, out=0.0, depth=0.17, leaves=1, cols=2, rows=2, transom=None, sill=True, frame="white", pic="win", blind=0.3, mat="stucco"):
    """A window in a stucco wall. Returns its hole (None in the far model)."""
    m.tag = "windows"
    h = Hole(s - w / 2, s + w / 2, z0, z1)
    if m.lod:
        m.picture(wf, h.s0, h.s1, z0, z1, out + 0.015, pic)
        return None
    m.reveal(wf, h, out, out - depth, mat, sill="white")
    m.window(wf, h, out - depth, frame=frame, fw=0.055, transom=transom, top_cols=cols * leaves, leaves=leaves, cols=cols, rows=rows, bar=0.03, blind_p=blind)
    if sill:
        m.wbox(wf, h.s0 - 0.04, h.s1 + 0.04, out - 0.02, out + 0.05, z0 - 0.07, z0, "white", skip="K")
    return h


def keep(*hs):
    return [h for h in hs if h is not None]


def ribbon(m, wf, s0, s1, z0, z1, out, pitch=1.2, trans=0.66, posts=3, frame="alu", reveal="stucco", depth=0.14):
    """A long row of windows. Returns the hole."""
    m.tag = "windows"
    h = Hole(s0, s1, z0, z1)
    if m.lod:
        vb, vt, per, _ = m.strips["ribbon"]
        m.quad(wf, s0, s1, z0, z1, out + 0.015, m.ATLAS, uv=[(0, vb), ((s1 - s0) / per, vb), ((s1 - s0) / per, vt), (0, vt)])
        return None
    g = out - depth
    m.reveal(wf, h, out, g, reveal, sill="white")
    m.quad(wf, s0, s1, z0, z1, g, "glass")
    n = int(round((s1 - s0) / pitch))
    zt = z0 + (z1 - z0) * trans
    for k in range(n + 1):
        s = s0 + (s1 - s0) * k / n
        big = k % posts == 0
        w = 0.09 if big else 0.05
        a, b = max(s0, s - w / 2), min(s1, s + w / 2)
        m.wbox(wf, a, b, g, g + (0.08 if big else 0.05), z0, z1, frame, skip="KTB")
        if k < n:
            q = h01(k, s0, z0)
            if q < 0.62:
                c = s0 + (s1 - s0) * (k + 1) / n
                m.quad(wf, s, c, z1 - (z1 - z0) * (0.3 + 0.7 * h01(q, 2.0) if q < 0.4 else 1.0), z1, g + 0.006, "blind")
    for z in (z0 + 0.03, zt, z1 - 0.03):
        m.wbox(wf, s0, s1, g, g + 0.045, z - 0.03, z + 0.03, frame, skip="KLR")
    return h


def leaf(m, wf, s0, s1, z0, z1, out, hinge, name):
    """One white glazed door leaf as its own object, hinged at its outer edge."""
    m.tag = "doors"
    t = 0.045
    hs = s0 if hinge == "L" else s1
    with m.part(name, wf.P(hs, z0, out - t / 2)):
        door_face(m, wf, s0, s1, z0, z1, out, t, hinge)


def door_face(m, wf, s0, s1, z0, z1, out, t, hinge, back=True):
    m.wbox(wf, s0, s1, out - t, out, z0, z1, "door", skip="" if back else "K")
    for f, sg in ((out + 0.005, 1), (out - t - 0.005, -1))[:2 if back else 1]:
        m.poly([wf.P(s0 + .11, z0 + .28, f), wf.P(s1 - .11, z0 + .28, f), wf.P(s1 - .11, z1 - .12, f), wf.P(s0 + .11, z1 - .12, f)], "glass", mul(wf.n3(), sg))
    x = s1 - 0.055 if hinge == "L" else s0 + 0.055
    m.wbox(wf, x - 0.012, x + 0.012, out + 0.03, out + 0.055, z0 + 0.85, z0 + 1.25, "metal")
    for z in (z0 + 0.88, z0 + 1.2):
        m.wbox(wf, x - 0.01, x + 0.01, out, out + 0.03, z, z + 0.02, "metal", skip="KF")


def doors2(m, wf, c, w, z0, zd, zt, out, name=None, frame="door"):
    """A pair of glazed doors with a light over them in the plane `out` (frame, leaves, transom)."""
    m.tag = "doors"
    if m.lod:
        m.picture(wf, c - w / 2, c + w / 2, z0, zt, out + 0.02, "doors")
        return
    f = 0.07
    a, b = c - w / 2, c + w / 2
    m.quad(wf, a, b, z0, zd, out - 0.09, "dark")
    m.wbox(wf, a, a + f, out - 0.09, out + 0.03, z0, zt, frame, skip="B")
    m.wbox(wf, b - f, b, out - 0.09, out + 0.03, z0, zt, frame, skip="B")
    m.wbox(wf, a + f, b - f, out - 0.09, out + 0.03, zd, zd + f, frame, skip="LR")
    if zt > zd + 0.2:
        m.wbox(wf, a + f, b - f, out - 0.09, out + 0.03, zt - f, zt, frame, skip="LR")
        m.quad(wf, a + f, b - f, zd + f, zt - f, out - 0.05, "glass")
        m.wbox(wf, c - f / 2, c + f / 2, out - 0.05, out + 0.02, zd + f, zt - f, frame, skip="KTB")
    for k, (p, q, hg) in enumerate(((a + f + .005, c - .004, "L"), (c + .004, b - f - .005, "R"))):
        if name:
            leaf(m, wf, p, q, z0 + 0.012, zd - 0.008, out + 0.005, hg, "%s_%s" % (name, "left" if k == 0 else "right"))
        else:
            door_face(m, wf, p, q, z0 + 0.012, zd - 0.008, out + 0.005, 0.045, hg, back=False)


# =================================================================================================== main hall
def corbels(m, wf, s0, s1, n, zt=5.62, z_arch=5.44, z_low=4.18, d=0.5):
    """The row of small round arches that carries the upper street wall between two buttresses."""
    m.tag = "corbels"
    up = wf.shifted(d)
    p = (s1 - s0) / n
    r = p * 0.31
    sp = z_arch - r
    if m.lod:
        m.poly([wf.P(s0, 4.8, d), wf.P(s1, 4.8, d), wf.P(s1, 4.8, 0), wf.P(s0, 4.8, 0)], "stuccoS", (0, 0, -1))
        m.quad(up, s0, s1, 4.8, zt, 0, "stucco")
        return
    seg = 8
    for i in range(n):
        c = s0 + p * (i + 0.5)
        arc = [(c + r * math.cos(math.pi * k / seg), sp + r * math.sin(math.pi * k / seg)) for k in range(seg + 1)]
        pts = [(c + p / 2, sp)] + arc + [(c - p / 2, sp)]
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            if abs(x0 - x1) > 1e-6:
                m.poly([wf.P(x1, y1, d), wf.P(x0, y0, d), wf.P(x0, zt, d), wf.P(x1, zt, d)], "stucco", wf.n3())
        sheet(m, [[wf.P(x, y, 0) for x, y in arc], [wf.P(x, y, d) for x, y in arc]], "stucco",
              lambda a, k: add(mul(wf.d3(), -math.cos(math.pi * (k + .5) / seg)), (0, 0, -math.sin(math.pi * (k + .5) / seg))))
    prof = [(d, sp), (d, 4.74), (d * 0.95, 4.56), (d * 0.80, 4.40), (d * 0.55, 4.27), (d * 0.28, 4.20), (0.0, z_low)]
    for i in range(n + 1):
        a, b = max(s0, s0 + p * i - (p / 2 - r)), min(s1, s0 + p * i + (p / 2 - r))
        sheet(m, [[wf.P(a, z, o), wf.P(b, z, o)] for o, z in prof], "stucco", lambda k, j: add(mul(wf.n3(), 1.0), (0, 0, -0.35 * k)))
        for s, sg in ((a, -1), (b, 1)):
            if s0 + 1e-6 < s < s1 - 1e-6:
                m.poly([wf.P(s, z, o) for o, z in prof] + [wf.P(s, sp, 0)], "stucco", mul(wf.d3(), sg))


def buttress(m, wf, s, d=0.5):
    """Battered white buttress: 2.0 m wide and 0.9 m proud at the ground, 1.5 m wide and nearly flush at the top."""
    m.tag = "buttresses"
    ring = lambda w, o, z: [wf.P(s - w / 2, z, 0), wf.P(s - w / 2, z, o), wf.P(s + w / 2, z, o), wf.P(s + w / 2, z, 0)]          # noqa: E731
    lo, hi = ring(2.06, d + 0.98, BOTTOM), ring(1.5, d + 0.10, 6.35)
    for k, n in enumerate((mul(wf.d3(), -1), wf.n3(), wf.d3())):
        m.poly([lo[k], lo[k + 1], hi[k + 1], hi[k]], "stucco", n)
    m.poly(hi, "white", (0, 0, 1))


def street(m):
    """The wall to the street (239): lower wall, buttresses, corbel table, upper wall, porch."""
    H, P0 = HALL, PORCH
    v1 = H["v1"]
    lo, up = W(H["low"], v1, -21.85), W(H["u0"], v1, -21.5)
    s = lambda v: v1 - v                                # noqa: E731
    bs = [s(v) for v in BUTT][::-1]                     # from the north
    holes = []
    m.tag = "street wall"
    mids = [(a + b) / 2 for a, b in zip(bs[:-1], bs[1:])]
    for c in mids + [s(14.4)]:
        holes += keep(win(m, lo, c, 2.8, 1.45, 2.95, leaves=3, cols=1, rows=2, frame="alu", pic="win"))
    porch = Hole(s(P0["v1"]), lo.L, BOTTOM, P0["top"])
    m.tag = "street wall"
    m.wallgrid(lo, BOTTOM, 5.6, "stucco", holes + [porch])
    m.quad(lo, -0.7, 0, BOTTOM, 7.0, 0.0, "stucco")
    edges = [-0.7] + [q for b in bs for q in (b - 0.95, b + 0.95)]
    for a, b in zip(edges[::2], edges[1::2]):
        base(m, lo, a, b, 1.35)
    m.tag = "buttresses"
    for b in bs:
        buttress(m, lo, b)
    # upper wall
    top = []
    for v in BUTT + [15.4]:
        c = s(v)
        if m.lod:
            m.picture(up, c - .275, c + .275, 6.4, 7.93, 0.015, "louver")
            continue
        h = Hole(c - 0.275, c + 0.275, 6.42, 7.93)
        m.tag = "louvers"
        m.reveal(up, h, 0.0, -0.12, "red")
        m.quad(up, h.s0, h.s1, h.z0, h.z1, -0.12, "reddark")
        for k in range(6):
            z = h.z0 + (h.z1 - h.z0) * k / 6
            m.poly([up.P(h.s0, z + 0.02, -0.02), up.P(h.s1, z + 0.02, -0.02), up.P(h.s1, z + 0.235, -0.10), up.P(h.s0, z + 0.235, -0.10)], "red", add(up.n3(), (0, 0, .4)))
            m.poly([up.P(h.s0, z + 0.02, -0.02), up.P(h.s1, z + 0.02, -0.02), up.P(h.s1, z + 0.02, -0.12), up.P(h.s0, z + 0.02, -0.12)], "reddark", (0, 0, -1))
        top.append(h)
    for v in BUTT + [15.4]:
        for dv in (1.7, 3.5):
            if v - dv > -21:
                top += keep(win(m, up, s(v - dv), 0.62, 6.37, 7.92, cols=1, rows=1, depth=0.15, sill=False, frame="alu", pic="tall", blind=0.1))
    m.tag = "street wall"
    m.wallgrid(up, 5.62, H["par"] - 0.1, "stucco", top)
    m.wbox(up, 0, up.L, -0.06, 0.05, H["par"] - 0.1, H["par"], "white", skip="KB" if m.lod else "K")
    m.poly([(H["u0"], v1, H["par"]), (H["u0"], -21.5, H["par"]), (H["ledge"], -21.5, H["par"]), (H["ledge"], v1, H["par"])], "roof", (0, 0, 1))
    for v, n in ((v1, (0, 1, 0)), (-21.5, (0, -1, 0))):
        m.poly([(H["u0"], v, 4.8), (H["low"], v, 4.8), (H["low"], v, 5.62), (H["u0"], v, 5.62)], "stucco", n)
        m.poly([(H["u0"], v, 5.62), (-32.6, v, 5.62), (-32.6, v, H["par"]), (H["u0"], v, H["par"])], "stucco", n)
    # corbel table between the buttresses
    ed = [0.0] + [q for b in bs for q in (b - 0.8, b + 0.8)] + [s(-21.5)]
    for a, b in zip(ed[::2], ed[1::2]):
        corbels(m, lo, a, b, max(4, int(round((b - a) / 0.76))))
    for b in bs:
        m.quad(up, b - 0.8, b + 0.8, 4.8, 5.62, 0, "stucco")
    street_porch(m, lo, s)


def porch_path():
    """Inner outline of the street porch, from the left (north) corner to the bay: (u, v)."""
    c, r = BAY_SW[0], BAY_SW[1]
    P0 = PORCH
    q = lambda a, rr: (c[0] + rr * math.cos(R(a)), c[1] + rr * math.sin(R(a)))          # noqa: E731
    right = [(P0["u"], P0["d0"] - 0.25), q(108, r - 0.42), q(124, r - 0.55), q(140, r - 0.55), q(154, r - 0.38), q(166, r + 0.03)]
    return [(HALL["low"], P0["v1"]), (P0["u"] - 0.35, P0["d1"] + 0.35), (P0["u"], P0["d1"] + 0.35)], right


def street_porch(m, lo, s):
    m.tag = "street porch"
    P0 = PORCH
    left, right = porch_path()
    c, r = BAY_SW[0], BAY_SW[1]
    outer = [(c[0] + r * math.cos(R(a)), c[1] + r * math.sin(R(a))) for a in (166, 160, 154, 147.5)] + [(HALL["low"], -21.85)]
    ring = left + right + outer[1:]
    m.poly([(u, v, P0["top"]) for u, v in ring], "white", (0, 0, -1))
    fl = [(HALL["low"] - 0.35, P0["v1"] - 0.1)] + left[1:] + right[:-1] + [right[-1], (-34.35, -22.9), (-34.0, -21.4)]
    m.poly([(u, v, P0["z"]) for u, v in fl], "tilered", (0, 0, 1))
    for (a, b) in ((fl[-1], fl[0]), (fl[-2], fl[-1])):
        m.poly([(a[0], a[1], BOTTOM), (b[0], b[1], BOTTOM), (b[0], b[1], P0["z"]), (a[0], a[1], P0["z"])], "tilered", (-1, 0.1, 0))
    if m.lod:
        for a, b in zip(left[:-1], left[1:]):
            m.quad(WF(b, a), 0, math.dist(a, b), BOTTOM, P0["top"], 0, "brick")
    else:
        # angled brick wall with two slit windows, then the short return beside the doors
        a, b = left[0], left[1]
        wf = WF(a, b)
        if wf.n[1] > 0:
            wf = WF(b, a)
        hs = [Hole(wf.L * t - 0.17, wf.L * t + 0.17, 1.3, 2.75) for t in (0.38, 0.66)]
        m.wallgrid(wf, BOTTOM, P0["top"], "brick", hs)
        for h in hs:
            m.reveal(wf, h, 0, -0.2, "brick", sill="white")
            m.quad(wf, h.s0, h.s1, h.z0, h.z1, -0.2, "glass")
            m.wbox(wf, h.s0, h.s0 + .04, -0.2, -0.16, h.z0, h.z1, "white", skip="KTB")
            m.wbox(wf, h.s1 - .04, h.s1, -0.2, -0.16, h.z0, h.z1, "white", skip="KTB")
        m.poly([(*left[1], BOTTOM), (*left[2], BOTTOM), (*left[2], P0["top"]), (*left[1], P0["top"])], "brick", (0, -1, 0))
    rows = [[(u, v, z) for u, v in right] for z in (BOTTOM, P0["top"])]
    sheet(m, rows, "brick", lambda i, j: (right[j][0] - c[0], right[j][1] - c[1], 0))
    # doors in the back wall
    back = W(P0["u"], P0["d1"] + 0.35, P0["d0"] - 0.25)
    w = P0["d1"] - P0["d0"]
    m.quad(back, 0, 0.35, BOTTOM, P0["top"], 0, "brick")
    m.quad(back, 0.35 + w, back.L, BOTTOM, P0["top"], 0, "brick")
    doors2(m, back, 0.35 + w / 2, w, P0["z"], 2.28, P0["top"], 0.0, "door_street")
    if m.lod == 0:
        m.cyl((-32.3, -19.6, 2.88), (-32.3, -19.6, 2.76), 0.17, "lamp", n=14, caps=True)


def hall(m):
    H = HALL
    street(m)
    # roof: clay tile on both flanks, light membrane between, all LIDAR
    m.tag = "roofs"
    v0, v1 = H["v0"] + 0.35, H["v1"] - 0.35
    for a, b, mat, dz in ((H["ledge"], -20.7, "tile", 0), (-20.7, -11.3, "roof", 0.10), (-11.3, 1.2, "tile", 0), (1.2, H["u1"], "roof", 0)):
        p = span(HALL_R, a, b)
        vault(m, p, v0, v1, mat, dz)
        if dz:
            for u, sg in ((a, -1), (b, 1)):
                m.box(u - 0.12, u + 0.12, v0, v1, hall_z(u) - 0.1, hall_z(u) + 0.15, "white", skip="BNS")
    # gables
    m.tag = "gables"
    for wf, uf, z0 in ((N(H["v1"], H["u1"], -32.7), lambda s: H["u1"] - s, 4.6), (S(H["v0"], -32.7, H["u1"]), lambda s: s - 32.7, 4.6)):
        zf = lambda s: hall_z(uf(s)) + 0.30 * min(1.0, max(0.0, (uf(s) + 32.7) / 1.2))              # noqa: E731
        north = wf.n[1] > 0
        c0, p = (-19.95, 1.15) if north else (-20.2, 1.36)
        us = [c0 + p * k for k in range(7)]
        so = (lambda u: H["u1"] - u) if north else (lambda u: u + 32.7)
        a, b = sorted((so(us[0]), so(us[-1])))
        holes = []
        m.tag = "gable windows"
        for u, w in zip(us[:-1], us[1:]):
            c = so((u + w) / 2)
            ww = p - 0.44
            if m.lod:
                m.quad(wf, c - ww / 2, c + ww / 2, 9.9, 12.75, 0.02, "glass")
                continue
            h = Hole(c - ww / 2, c + ww / 2, 9.6, 12.75)
            m.reveal(wf, h, 0, -0.2, "stucco")
            m.quad(wf, h.s0, h.s1, h.z0, h.z1, -0.2, "glass")
            m.wbox(wf, h.s0, h.s1, -0.2, -0.15, 11.66, 11.71, "alu", skip="KLR")
            m.wbox(wf, c + ww * 0.18, c + ww * 0.18 + 0.04, -0.2, -0.15, h.z0, h.z1, "alu", skip="KTB")
            holes.append(h)
        m.tag = "gables"
        back = lambda s: hall_z(uf(s))                  # noqa: E731
        for x0, x1, hh in ((0.0, a - 1.2, []), (a - 1.2, b + 1.2, holes), (b + 1.2, wf.L, [])):
            gable(m, wf, x0, x1, z0, zf, hh, 0.35, back)
        for u in us:
            fin(m, wf, so(u), 0.40, -0.35, 0.55, 9.5, hall_z(u) + 0.82)
    # tall fluted pylon beside the north ribs
    wf = N(H["v1"], 0, -30)
    m.tag = "ribs"
    m.wbox(wf, 22.35, 24.65, 0, 1.0, 7.0, 9.35, "red", skip="KB")
    m.wbox(wf, 22.6, 24.4, -0.35, 0.42, 9.35, 14.8, "red", skip="B")
    for k in range(4):
        c = 22.6 + 0.45 * (k + 0.5)
        if m.lod == 0:
            pts = [(c + 0.215 * math.cos(math.pi * j / 6), 0.42 + 0.36 * math.sin(math.pi * j / 6)) for j in range(7)]
            sheet(m, [[wf.P(s, z, o) for s, o in pts] for z in (9.35, 14.95)], "red", lambda i, j: add(wf.n3(), mul(wf.d3(), math.cos(math.pi * (j + .5) / 6))))
            m.poly([wf.P(s, 14.95, o) for s, o in pts] + [wf.P(c - 0.215, 14.95, -0.35), wf.P(c + 0.215, 14.95, -0.35)], "red", (0, 0, 1))
            m.wbox(wf, c - 0.215, c + 0.215, -0.35, 0.42, 14.8, 14.95, "red", skip="BTF")
        elif k == 0:
            m.wbox(wf, 22.6, 24.4, 0.42, 0.75, 9.35, 14.95, "red", skip="KB")
    # east wall over the link
    m.tag = "gables"
    m.quad(E(H["u1"], H["v0"], -6.2), 0, 15.4, 3.0, hall_z(H["u1"]) + 0.02, 0, "stucco")


# =================================================================================================== the low parts at both gables
def aisles(m):
    """Low walls with a sloping clay roof along both gables, between the round bays and the wings."""
    m.tag = "aisles"
    rows = []
    for u0, u1, north in ((-28.9, -22.3, False), (-8.3, -1.6, False), (-29.5, -22.3, True), (-8.3, -4.9, True)):
        v0, v1 = (HALL["v1"], 20.25) if north else (HALL["v0"], -23.3)
        wf = N(v1, u1, u0) if north else S(v1, u0, u1)
        zl, zh = 6.75, 7.95
        m.quad(wf, 0, wf.L, 3.6 if u0 > -20 else BOTTOM, zl + 0.05, 0, "stucco")
        red_eave(m, wf, 0, wf.L, zl)
        a, b = wf.P(0, zl + 0.36, 0.15), wf.P(wf.L, zl + 0.36, 0.15)
        d = abs(v1 - v0)
        sheet(m, [[a, b], [wf.P(0, zh, -d), wf.P(wf.L, zh, -d)]], "tile", (0, 0, 1))
        if u0 < -20:
            base(m, wf, (0 if not north else wf.L - 0.8), (2.1 if not north else wf.L), 1.38)


def wing_roof(m, v0, v1, uend=None):
    c = WING["c"]
    m.tag = "roofs"
    for a, b, mat, dz in ((-10.8, -4.6, "tile", 0), (-4.6, 4.6, "roof", 0.1), (4.6, 10.8, "tile", 0)):
        vault(m, [(c + u, z) for u, z in span(WING_R, a, b)], v0, v1, mat, dz)
        if dz:
            for u in (a, b):
                m.box(c + u - 0.12, c + u + 0.12, v0, v1, interp(WING_R, u) - 0.1, interp(WING_R, u) + 0.15, "white", skip="BNS")


def gutter(m, wf, s0, s1):
    """Stucco parapet of the long wing walls (top 5.45) with the ledge behind it up to the tile edge."""
    m.wbox(wf, s0, s1, -0.02, 0.07, 4.98, 5.45, "stucco", skip="K" + ("BLR" if m.lod else ""))
    m.poly([wf.P(s0, 5.45, 0.07), wf.P(s1, 5.45, 0.07), wf.P(s1, 5.45, -0.8), wf.P(s0, 5.45, -0.8)], "white", (0, 0, 1))
    m.poly([wf.P(s0, 5.45, -0.8), wf.P(s1, 5.45, -0.8), wf.P(s1, 5.64, -0.8), wf.P(s0, 5.64, -0.8)], "white", wf.n3())


def arc_top(rise, half, z1):
    r = (half * half + rise * rise) / (2 * rise)
    return lambda d: z1 - (r - math.sqrt(max(r * r - d * d, 0)))


def south_wing(m):
    c, v = WING["c"], WING["s"]
    wf = S(v, WING["u0"], WING["u1"])
    mid = wf.L / 2
    m.tag = "south wing"
    holes = []
    for u in (-19.7, -17.8, -15.9, -13.9, -12.0):
        holes += keep(win(m, wf, u - WING["u0"], 1.1, 3.15, 6.2, cols=2, rows=4, depth=0.22, pic="tall", blind=0.45))
    f = arc_top(3.65, 10.6, 10.05)
    m.tag = "south wing"
    gable(m, wf, mid - 10.6, mid + 10.6, BOTTOM, lambda s: f(s - mid), holes, 0.6, lambda s: wing_z(WING["u0"] + s))
    for a, b in ((0, mid - 10.6), (mid + 10.6, wf.L)):
        m.quad(wf, a, b, BOTTOM, 5.8, 0, "stucco")
        m.wbox(wf, a, b, -0.6, 0.04, 5.68, 5.8, "white", skip="")
    for s, sg in ((mid - 10.6, -1), (mid + 10.6, 1)):
        m.poly([wf.P(s, 5.8, 0.04), wf.P(s, 6.4, 0.04), wf.P(s, 6.4, -0.6), wf.P(s, 5.8, -0.6)], "white", mul(wf.d3(), sg))
    base(m, wf, 0, wf.L, 2.85)
    if m.lod == 0:                                      # small honeycomb vents in the brick
        for s in (1.6, 5.4, 9.8, 14.2, 18.6):
            for i in range(3):
                for j in range(3):
                    if (i + j) % 2 == 0:
                        m.quad(wf, s + i * 0.16, s + i * 0.16 + 0.09, 0.42 + j * 0.13, 0.49 + j * 0.13, 0.054, "dark")
    for wf, north_end in ((W(WING["u0"], -23.3, v), False), (E(WING["u1"], v, -23.3), True)):
        hs = []
        for k in (1.9, 3.6, 5.3) if not north_end else (2.2, 5.0, 7.8):
            hs += keep(win(m, wf, wf.L - k if not north_end else k, 0.7 if not north_end else 1.2, 3.3 if north_end else 3.25, 4.35, cols=2, rows=2))
        m.tag = "south wing"
        m.wallgrid(wf, BOTTOM, 5.0, "stucco", hs)
        gutter(m, wf, 0, wf.L)
        base(m, wf, 0, wf.L, 2.85)
    wing_roof(m, v + 0.55, HALL["v0"] + 0.1)


def north_wing(m):
    c, v = WING["c"], WING["n"]
    wf = N(v, WING["u1"], WING["u0"])
    mid = wf.L / 2
    m.tag = "north wing"
    f = arc_top(4.5, 10.75, 10.1)
    gable(m, wf, mid - 10.75, mid + 10.75, BOTTOM, lambda s: f(s - mid), (), 0.95, lambda s: wing_z(WING["u1"] - s))
    for a, b in ((0, mid - 10.75), (mid + 10.75, wf.L)):
        m.quad(wf, a, b, BOTTOM, 5.45, 0, "stucco")
        m.wbox(wf, a, b, -0.95, 0.04, 5.33, 5.45, "white", skip="")
        m.poly([wf.P(a, 5.45, -0.95), wf.P(b, 5.45, -0.95), wf.P(b, 5.7, -0.95), wf.P(a, 5.7, -0.95)], "stucco", mul(wf.n3(), -1))
    base(m, wf, 0, wf.L, 1.2)
    us = [-18.1 + 1.35 * k for k in range(5)]
    for u in us:
        fin(m, wf, WING["u1"] - u, 0.42, -0.95, 0.35, 1.24, f(u - c) + 0.35)
    m.tag = "ribs"
    for a, b in zip(us[:-1], us[1:]):
        s0, s1 = WING["u1"] - b + 0.21, WING["u1"] - a - 0.21
        zt = f((a + b) / 2 - c) - 1.75
        m.wbox(wf, s0, s1, 0, 0.06, 3.3, zt, "reddark", skip="KLR" + ("TB" if m.lod else ""))
        if m.lod == 0:
            z = 3.3
            while z < zt - 0.3:
                z += 0.62
                m.wbox(wf, s0, s1, 0.06, 0.085, z - 0.02, z + 0.02, "red", skip="KLR")
            x = (s0 + s1) / 2
            m.wbox(wf, x - 0.02, x + 0.02, 0.06, 0.085, 3.3, zt, "red", skip="KTB")
    # street side
    wf = W(WING["u0"], v, 20.3)
    s = lambda q: v - q                                 # noqa: E731
    hs = []
    for q, low in ((38.45, False), (34.6, True), (30.65, True)):
        hs += keep(win(m, wf, s(q), 1.3, 3.6, 4.62, leaves=1, cols=3, rows=2))
        if low:
            hs += keep(win(m, wf, s(q), 1.3, 1.45, 2.42, leaves=1, cols=3, rows=2))
    d = Hole(s(43.1), s(40.5), BOTTOM, 2.35)
    m.tag = "north wing"
    if m.lod:
        m.quad(wf, d.s0, d.s1, 0.02, d.z1, 0.07, "bluegrey")
    else:
        m.reveal(wf, d, 0, -0.18, "stucco")
        m.quad(wf, d.s0, d.s1, BOTTOM, d.z1, -0.18, "bluegrey")
        m.wbox(wf, d.c - 0.012, d.c + 0.012, -0.18, -0.165, 0.0, d.z1, "dark", skip="K")
        for q in (d.s0 + 0.12, d.c + 0.12):
            for z0, z1 in ((0.2, 1.0), (1.15, 2.15)):
                m.wbox(wf, q, q + 1.06, -0.18, -0.16, z0, z1, "bluegrey", skip="K")
        m.wbox(wf, d.c - 0.2, d.c + 0.2, 0, 0.28, 3.15, 3.35, "black", skip="K")
        m.wbox(wf, d.c - 0.15, d.c + 0.15, 0.04, 0.24, 3.12, 3.15, "lamp", skip="KT")
        hs.append(d)
    m.wallgrid(wf, BOTTOM, 5.0, "stucco", hs)
    gutter(m, wf, 0, wf.L)
    base(m, wf, 0, d.s0, 1.2)
    base(m, wf, d.s1, s(NP["v1"]), 1.2)
    # court side
    wf = E(WING["u1"], 25.6, v)
    hs = []
    for q in (29.4, 33.4, 37.4, 41.4):
        for z0, z1 in ((3.6, 4.65), (1.45, 2.42)):
            hs += keep(win(m, wf, q - 25.6, 1.25, z0, z1, cols=4, rows=2))
        if m.lod == 0:                                  # shallow framed panel round each pair of windows
            for a, b, z0, z1 in ((q - 1.1, q + 1.1, 4.8, 4.86), (q - 1.1, q - 1.04, 1.3, 4.8), (q + 1.04, q + 1.1, 1.3, 4.8)):
                m.wbox(wf, a - 25.6, b - 25.6, 0, 0.03, z0, z1, "stucco", skip="K")
    m.tag = "north wing"
    m.wallgrid(wf, BOTTOM, 5.0, "stucco", hs)
    gutter(m, wf, 0, wf.L)
    base(m, wf, 0, wf.L, 1.2)
    wing_roof(m, HALL["v1"] - 0.1, v - 0.9)
    m.tag = "plant"
    for u, q, z, r in ((-15.75, 19.6, 10.65, 0.75), (-12.0, 20.9, 10.05, 0.6), (-16.5, 28.0, 10.6, 0.8)):
        m.box(u - r, u + r, q - r * 0.8, q + r * 0.8, wing_z(u) + 0.06, z - 0.18, "white", skip="B")
        m.box(u - r - 0.12, u + r + 0.12, q - r * 0.8 - 0.12, q + r * 0.8 + 0.12, z - 0.18, z, "plant")


def north_porch(m):
    """Small flat-roofed porch between the north-west bay and the north wing. LIDAR box, PHOTO dark recess."""
    P0 = NP
    m.tag = "north porch"
    u0, u1, v0, v1 = P0["u0"], P0["u1"], P0["v0"], P0["v1"]
    f = N(v1, u1, u0)
    h = Hole(0.12, f.L - 0.12, BOTTOM, 2.75)
    m.wallgrid(f, BOTTOM, 5.3, "stucco", [h])
    m.wallgrid(W(u0, v1, v0), BOTTOM, 5.3, "stucco")
    base(m, W(u0, v1, v0), 0, 2.5, 1.38)
    m.box(u0, u1, v0, v1, 2.75, 4.05, "roof", skip="NSWEB")
    m.box(u0 - 0.04, u0 + 0.26, v0, v1 + 0.04, 5.3, 5.42, "white", skip="")
    m.box(u0 + 0.26, u1, v1 - 0.26, v1 + 0.04, 5.3, 5.42, "white", skip="W")
    m.poly([(u0 + 0.22, v0, 4.05), (u0 + 0.22, v1, 4.05), (u0 + 0.22, v1, 5.3), (u0 + 0.22, v0, 5.3)], "stucco", (1, 0, 0))
    m.poly([(u0, v1 - 0.22, 4.05), (u1, v1 - 0.22, 4.05), (u1, v1 - 0.22, 5.3), (u0, v1 - 0.22, 5.3)], "stucco", (0, -1, 0))
    a, b = u0 + 0.12, u1 - 0.12
    m.poly([(a, v0, 2.75), (b, v0, 2.75), (b, v1, 2.75), (a, v1, 2.75)], "white", (0, 0, -1))
    m.box(a, b, v0, v1 + 0.3, BOTTOM, P0["z"], "tilered", skip="B")
    for u, n in ((a, (1, 0, 0)), (b, (-1, 0, 0))):
        m.poly([(u, v0, BOTTOM), (u, v1, BOTTOM), (u, v1, 2.75), (u, v0, 2.75)], "brick", n)
    back = N(v0 + 0.15, b, a)
    m.quad(back, 0, back.L, BOTTOM, 2.75, -0.1, "white")
    doors2(m, back, back.L / 2, back.L, P0["z"], 2.2, 2.72, 0.0)


# =================================================================================================== 2014 lobby, terrace
def curtain(m, wf, s0, s1, zb, zt, xs, zs, out=0.0, t=0.06, glass="glass", frost=None):
    """Aluminium glass wall with a top that may slope: zt(s). xs, zs: positions of the bars."""
    m.tag = "glass walls"
    br = sorted({s0, s1, *[x for x in xs if s0 < x < s1]})
    for a, b in zip(br[:-1], br[1:]):
        m.poly([wf.P(a, zb, out), wf.P(b, zb, out), wf.P(b, zt(b), out), wf.P(a, zt(a), out)], glass, wf.n3())
        if frost:
            m.quad(wf, a, b, frost[0], frost[1], out + 0.012, "frost")
    if m.lod:
        for z in zs[1:]:
            m.quad(wf, s0, s1, z - t / 2, z + t / 2, out + 0.03, "alu")
        for x in xs[::2]:
            m.quad(wf, x - t / 2, x + t / 2, zb, zt(x), out + 0.03, "alu")
        return
    for x in xs:
        a, b = max(s0, x - t / 2), min(s1, x + t / 2)
        m.wbox(wf, a, b, out, out + 0.09, zb, zt((a + b) / 2), "alu", skip="KTB")
    for z in zs:
        lim = [s for s in br if zt(s) > z]
        if len(lim) > 1:
            m.wbox(wf, lim[0], lim[-1], out, out + 0.07, z - t / 2, z + t / 2, "alu", skip="KLR")


def lobby(m):
    lz = lobby_z
    ve, vg, ue = 27.0, 25.6, 10.65                      # roof edge, glass line, east roof edge
    deep = lambda u: 0.32 + 0.33 * min(1, max(0, (10.65 - u) / 9.0))          # noqa: E731
    m.tag = "lobby roof"
    vault(m, span(LOBBY_R, -5.0, ue), 13.2, ve, "roof")
    vault(m, span(LOBBY_R, 1.0, 8.68), -6.35, 13.2, "roof")
    n = N(ve, ue, -5.0)
    us = [q[0] for q in span(LOBBY_R, -5.0, ue)][::-1]
    P = lambda u, v, dz: (u, v, lz(u) + dz)             # noqa: E731
    sheet(m, [[P(u, ve, -deep(u)) for u in us], [P(u, ve, 0.02) for u in us]], "white", (0, 1, 0))
    if m.lod == 0:
        sheet(m, [[P(u, ve + 0.05, -0.07) for u in us], [P(u, ve + 0.05, 0.05) for u in us]], "edge", (0, 1, 0))
        sheet(m, [[P(u, ve + 0.05, 0.05) for u in us], [P(u, ve - 0.15, 0.03) for u in us]], "edge", (0, 0, 1))
    sheet(m, [[P(u, ve, -deep(u)) for u in us], [P(u, vg - 0.1, -deep(u)) for u in us]], "soffit", (0, 0, -1))
    m.poly([P(ue, 13.2, -deep(ue)), P(ue, ve, -deep(ue)), P(ue, ve, 0.02), P(ue, 13.2, 0.02)], "white", (1, 0, 0))
    m.poly([P(ue, 13.2, -deep(ue)), P(ue, vg, -deep(ue)), P(9.4, vg, -deep(9.4)), P(9.4, 13.2, -deep(9.4))], "soffit", (0, 0, -1))
    m.poly([P(-5.0, 18.0, -4.5), P(-5.0, vg, -4.5), P(-5.0, vg, 0.02), P(-5.0, 18.0, 0.02)], "stucco", (-1, 0, 0))
    m.poly([P(-5.0, vg, -deep(-5)), P(-5.0, ve, -deep(-5)), P(-5.0, ve, 0.02), P(-5.0, vg, 0.02)], "white", (-1, 0, 0))
    uu = [q[0] for q in span(LOBBY_R, 1.0, 8.68)]
    sheet(m, [[(u, -6.35, 3.2) for u in uu], [P(u, -6.35, 0.02) for u in uu]], "stucco", (0, -1, 0))
    # north front: terracotta wall (west), glass wall with two pairs of doors
    wf = N(vg, 9.5, WING["u1"])
    so = lambda u: 9.5 - u                              # noqa: E731
    top = lambda s: lz(9.5 - s) - deep(9.5 - s) + 0.02   # noqa: E731
    split = so(-0.75)
    a, b = split, wf.L + 1.3
    m.tag = "terracotta"
    z, k = BOTTOM - 0.05, 0
    zmax = top(b)
    vb, vt, per, h = m.strips["terra"]
    while z < zmax - 0.05:
        z1 = min(z + h, zmax)
        if z1 > zmax - 0.01:                            # last course: follows the roof
            q = [wf.P(a, z, 0.03), wf.P(b, z, 0.03), wf.P(b, top(b), 0.03), wf.P(a, top(a), 0.03)]
        else:
            q = [wf.P(a, z, 0.03), wf.P(b, z, 0.03), wf.P(b, z1, 0.03), wf.P(a, z1, 0.03)]
        f = lambda p: vb + (vt - vb) * min(1.0, (p[2] - z) / h)          # noqa: E731
        m.poly(q, m.ATLAS, wf.n3(), uv=[(0, f(q[0])), ((b - a) / per, f(q[1])), ((b - a) / per, f(q[2])), (0, f(q[3]))])
        z += h
    for zz in (0.72, 3.9):
        m.wbox(wf, a, wf.L, 0.03, 0.05, zz, zz + 0.1, "sand", skip="K" + ("LRTB" if m.lod else ""))
    m.poly([wf.P(a, BOTTOM, -0.05), wf.P(a, BOTTOM, 0.03), wf.P(a, top(a), 0.03), wf.P(a, top(a), -0.05)], "terraS", mul(wf.d3(), -1))
    d1, d2, w = so(6.6), so(4.2), 2.2                   # PHOTO
    xs = [0.35, d1 - w / 2, d1 + w / 2, d2 - w / 2, d2 + w / 2, split - 3.1, split - 1.55, split - 0.03]
    zs = [0.1, 2.75, 3.8, 5.9]
    curtain(m, wf, 0.3, split, 2.75, top, xs, zs[1:], frost=(2.8, 3.75))
    ps = [(0.3, d1 - w / 2), (d1 + w / 2, d2 - w / 2), (d2 + w / 2, split)]
    for p, q in ps:
        curtain(m, wf, p, q, BOTTOM, lambda s: 2.75, [x for x in xs if p - 0.01 <= x <= q + 0.01], [0.1])
    m.wbox(wf, 0.0, 0.3, -0.2, 0.12, BOTTOM, top(0.15), "white", skip="KB")
    for i, d in enumerate((d1, d2)):
        doors2(m, wf, d, w, 0.03, 2.2, 2.75, 0.02, "door_lobby%d" % (i + 1), frame="white")
    m.tag = "lobby roof"
    # toward the terrace
    wf = E(9.5, 13.1, vg)
    zt = lz(9.5) - deep(9.5) + 0.02
    curtain(m, wf, 0, wf.L, 4.15, lambda s: zt, [0.03, 1.2, 4.2, 4.5, 7.5, 7.8, 10.8, 11.1, 12.47], [4.2, 5.0, 5.8, 6.6])


def path_len(p):
    d = [0.0]
    for a, b in zip(p[:-1], p[1:]):
        d.append(d[-1] + math.dist(a, b))
    return d


def terrace(m):
    """Round part between the lobby and the annex with a roof garden on it. LIDAR outline and heights."""
    from kit import offset_path
    m.tag = "terrace"
    P = TERR[::-1]                                      # outside on the right, as WF and offset_path expect
    out = offset_path(P, 0.42, closed=False)
    top = [4.42 if p[0] < 19.0 else (4.95 if p[0] < 24.0 else 5.4) for p in P]
    batter = [0.0 if p[0] < 20 else (0.5 if p[0] < 24 else 1.0) for p in P]
    outw = lambda i, j: add(WF(P[j], P[j + 1]).n3(), (0, 0, 0))                # noqa: E731
    at = lambda i, z: (P[i][0] + (out[i][0] - P[i][0]) * batter[i] * (1 - z / 5.4), P[i][1] + (out[i][1] - P[i][1]) * batter[i] * (1 - z / 5.4), z)          # noqa: E731
    n = len(P)
    sheet(m, [[at(i, 1.3) for i in range(n)], [at(i, top[i]) for i in range(n)]], "stucco", outw)
    d = path_len(P)
    vb, vt, per, h = m.strips["terra"]
    f = offset_path(P, 0.07, closed=False)
    for i in range(n - 1):
        lo = [(*f[i], BOTTOM), (*f[i + 1], BOTTOM)] if batter[i] < 0.4 else [at(i, BOTTOM), at(i + 1, BOTTOM)]
        q0, q1 = at(i, 0.1), at(i + 1, 0.1)
        k = 0.07
        nn = WF(P[i], P[i + 1]).n
        lift = lambda q, z: (q[0] + nn[0] * k, q[1] + nn[1] * k, z)            # noqa: E731
        m.poly([lift(q0, 0.1), lift(q1, 0.1), lift(q1, 1.3), lift(q0, 1.3)], m.ATLAS, WF(P[i], P[i + 1]).n3(), uv=[(d[i] / per, vb), (d[i + 1] / per, vb), (d[i + 1] / per, vt), (d[i] / per, vt)])
        m.poly([lift(q0, BOTTOM), lift(q1, BOTTOM), lift(q1, 0.1), lift(q0, 0.1)], "terraS", WF(P[i], P[i + 1]).n3())
        m.poly([lift(q0, 1.3), lift(q1, 1.3), at(i + 1, 1.3), at(i, 1.3)], "stone", (0, 0, 1))
    inn = offset_path(P, -0.32, closed=False)
    for i in range(n - 1):
        a, b = P[i], P[i + 1]
        nn = WF(a, b).n3()
        m.poly([(*a, top[i]), (*b, top[i + 1]), (*inn[i + 1], top[i + 1]), (*inn[i], top[i])], "white", (0, 0, 1))
        m.poly([(*inn[i], 4.1), (*inn[i + 1], 4.1), (*inn[i + 1], top[i + 1]), (*inn[i], top[i])], "stucco", mul(nn, -1))
    # deck, planted roof, high wall between the roof and the outer slope
    deck = [q for q in inn if q[0] < 19.2]
    m.poly([(9.5, 13.0, 4.2)] + [(19.2, 13.0, 4.2), (19.2, 30.62, 4.2)] + [(u, v, 4.2) for u, v in deck] + [(9.5, 25.6, 4.2)], "roof", (0, 0, 1))
    m.box(19.2, 19.75, 13.0, 30.5, 4.1, 4.62, "white", skip="BS")
    vb, vt, per, h = m.strips["green"]
    g = [(19.75, 13.4), (24.25, 13.4), (24.25, 30.1), (22.0, 30.42), (19.75, 30.55)]
    m.poly([(u, v, 4.82) for u, v in g], m.ATLAS, (0, 0, 1), uv=[(v / per, vb + (vt - vb) * (u - 19.75) / 4.8) for u, v in g])
    m.poly([(19.75, 13.4, 4.6), (19.75, 30.55, 4.6), (19.75, 30.55, 4.82), (19.75, 13.4, 4.82)], "stone", (-1, 0, 0))
    m.box(24.25, 25.05, 13.0, 29.6, 4.7, 5.6, "stucco", skip="B", top="white")
    m.poly([(25.05, 13.0, 5.38), (25.95, 13.0, 5.38), (25.95, 28.2, 5.38), (25.05, 29.6, 5.38)], "white", (0, 0, 1))
    if m.lod == 0:
        m.box(13.0, 16.2, 21.8, 23.8, 4.2, 4.62, "white", skip="B")
        m.poly([(13.12, 21.92, 4.63), (16.08, 21.92, 4.63), (16.08, 23.68, 4.63), (13.12, 23.68, 4.63)], "sage", (0, 0, 1))
        rail = [(*q, 5.25) for q in inn if q[0] < 19.3]
        m.tag = "rails"
        m.rail(rail, posts=range(len(rail)), z0=4.4, mat="metal", r=0.025)
        m.rail([(u, v, 4.85) for u, v, _ in rail], mat="metal", r=0.012)


# =================================================================================================== link and annex
def link(m):
    m.tag = "link"
    hu = HALL["u1"]
    m.box(4.75, 7.9, -18.1, -7.0, 3.8, 7.12, "tan", skip="B", top="roof")
    m.box(hu, 8.65, -22.45, -6.35, 4.0, 4.28, "roof", skip="BNEW")
    m.box(hu + 0.4, 8.65, -20.75, -20.4, 4.2, 6.42, "stucco", skip="B", top="white")
    m.box(2.2, FS["u0"], -22.75, -22.42, 3.7, 4.88, "stucco", skip="B", top="white")
    m.box(8.65, FS["u0"], -22.42, AN["v0"], 3.0, 3.75, "roof", skip="BNSEW")
    # flat roof over the front, white edge
    m.box(1.6, FS["u0"], LINK_EDGE, -22.7, 3.42, 3.78, "white", skip="N", top="roof")
    wf = S(LINK_V, 2.3, 8.45)
    m.tag = "link"
    h = ribbon(m, wf, 0.9, wf.L - 0.5, 0.95, 3.05, 0.0, pitch=0.92, trans=0.62)
    m.wallgrid(wf, BOTTOM, 3.45, "stucco", keep(h))
    base(m, wf, 0, wf.L, 0.75)
    # recess with the doors
    b = -23.6
    m.poly([(8.45, LINK_V, BOTTOM), (8.45, b, BOTTOM), (8.45, b, 3.45), (8.45, LINK_V, 3.45)], "stucco", (1, 0, 0))
    m.poly([(FS["u0"], FS["v0"], BOTTOM), (FS["u0"], b, BOTTOM), (FS["u0"], b, 3.45), (FS["u0"], FS["v0"], 3.45)], "stucco", (-1, 0, 0))
    wf = S(b, 8.45, FS["u0"])
    c = wf.L / 2
    m.quad(wf, 0, c - 1.05, BOTTOM, 3.45, 0, "glass")
    m.quad(wf, c + 1.05, wf.L, BOTTOM, 3.45, 0, "glass")
    m.quad(wf, c - 1.05, c + 1.05, 2.9, 3.45, 0, "stuccoS")
    if m.lod == 0:
        for x in (0.03, c - 1.08, c + 1.08, wf.L - 0.03):
            m.wbox(wf, x - 0.03, x + 0.03, 0, 0.06, BOTTOM, 3.42, "alu", skip="KTB")
        for z in (0.1, 2.2):
            m.wbox(wf, 0, c - 1.05, 0, 0.05, z - 0.03, z + 0.03, "alu", skip="KLR")
            m.wbox(wf, c + 1.05, wf.L, 0, 0.05, z - 0.03, z + 0.03, "alu", skip="KLR")
    doors2(m, wf, c, 2.1, 0.05, 2.2, 2.9, 0.0)
    m.box(8.45, FS["u0"], LINK_EDGE + 0.2, b, BOTTOM, 0.05, "stone", skip="BN")


def annex(m):
    A, F = AN, FS
    m.tag = "annex"
    u0, u1, v0, v1 = A["u0"], A["u1"], A["v0"], A["v1"]
    # 149 side: long upper window under a deep lip, tall plain wall over it
    wf = S(v0, u0, u1)
    so = lambda u: u - u0                               # noqa: E731
    h = ribbon(m, wf, so(12.2), so(38.0), 5.5, 7.2, 0.0, pitch=1.22, posts=2)
    m.tag = "annex"
    m.wallgrid(wf, 3.2, A["par"] - 0.05, "stucco", keep(h))
    m.wbox(wf, so(11.9), so(38.3), 0, 1.15, 7.2, 7.42, "stucco", skip="K", top="white")
    m.wbox(wf, so(38.0), so(38.3), 0, 1.15, 5.35, 7.2, "stucco", skip="KT")
    m.wbox(wf, so(11.9), so(12.2), 0, 1.15, 5.35, 7.2, "stucco", skip="KT")
    coping(m, wf, 0, wf.L, A["par"], zr=A["roof"])
    wf = E(u1, v0, v1)
    hs = keep(win(m, wf, 7.0, 1.5, 5.6, 7.1, cols=2, rows=2), win(m, wf, 20.0, 1.5, 5.6, 7.1, cols=2, rows=2), win(m, wf, 20.0, 1.5, 1.2, 2.7, cols=2, rows=2))
    m.tag = "annex"
    m.wallgrid(wf, BOTTOM, A["par"] - 0.05, "stucco", hs)
    coping(m, wf, 0, wf.L, A["par"], zr=A["roof"])
    wf = N(v1, u1, u0)
    h = ribbon(m, wf, u1 - 38.0, u1 - 17.0, 5.5, 7.0, 0.0, pitch=1.24, posts=2)
    m.tag = "annex"
    m.wallgrid(wf, BOTTOM, A["par"] - 0.05, "stucco", keep(h))
    coping(m, wf, 0, wf.L, A["par"], zr=A["roof"])
    wf = W(u0, v1, v0)
    m.wallgrid(wf, 3.2, A["par"] - 0.05, "stucco")
    coping(m, wf, 0, wf.L, A["par"], zr=A["roof"])
    m.poly([(u0, v0, A["roof"]), (u1, v0, A["roof"]), (u1, v1, A["roof"]), (u0, v1, A["roof"])], "roof", (0, 0, 1))
    # one-floor strip along the lawn
    f0, f1, fv = F["u0"], F["u1"], F["v0"]
    wf = S(fv, f0, f1)
    h = ribbon(m, wf, 1.0, wf.L - 1.2, 0.92, 2.9, 0.0, pitch=1.18, posts=3)
    m.tag = "annex"
    m.wallgrid(wf, BOTTOM, F["par"] - 0.05, "stucco", keep(h))
    coping(m, wf, 0, wf.L, F["par"], zr=F["roof"])
    wf = E(f1, fv, v0)
    m.wallgrid(wf, BOTTOM, F["par"] - 0.05, "stucco")
    coping(m, wf, 0, wf.L, F["par"], zr=F["roof"])
    m.quad(N(v0, f1, u1), 0, f1 - u1, BOTTOM, F["par"], 0, "stucco")
    m.quad(W(f0, v0, fv), 0, v0 - fv, 3.2, F["par"], 0, "stucco")
    m.poly([(f0, fv, F["roof"]), (f1, fv, F["roof"]), (f1, v0, F["roof"]), (f0, v0, F["roof"])], "roof", (0, 0, 1))
    # thin canopy on tie rods
    m.tag = "canopy"
    wf = S(fv, f0, f1)
    c1 = 43.6 - f0
    m.wbox(wf, 0.0, c1, 0, 1.5, 2.96, 3.05, "white", skip="K")
    if m.lod == 0:
        m.wbox(wf, 0.0, c1, 1.44, 1.5, 3.05, 3.12, "alu", skip="B")
        k = int(c1 / 2.0)
        for i in range(k + 1):
            s = 0.4 + (c1 - 0.8) * i / k
            m.cyl(wf.P(s, 3.98, 0.03), wf.P(s, 3.08, 1.32), 0.014, "metal", n=5)
            m.wbox(wf, s - 0.07, s + 0.07, 0, 0.03, 3.9, 4.06, "metal", skip="K")
        for u in (20.0, 31.5):
            s = u - f0
            m.wbox(wf, s - 0.19, s + 0.19, 0, 0.30, 3.98, 4.12, "red", skip="K")
            m.wbox(wf, s - 0.13, s + 0.13, 0, 0.22, 3.76, 3.98, "red", skip="KT")
            m.cyl(wf.P(s, 3.76, 0.10), wf.P(s, 3.05, 0.10), 0.06, "red", n=8)
        t = "Yoshihiro Uchida Hall"
        letters(m, wf, 25.6 - f0 - text_width(t, 0.34) / 2, 4.12, t, 0.34, "metal", out=0.04, thick=0.03)
    # stair block and the strip on the 329 side
    m.tag = "annex"
    s1, w1 = ST["u1"], ST["v1"]
    vb, vt, per, hh = m.strips["terra"]
    for wf, z0 in ((N(w1, s1, u0), 4.0), (E(s1, v1, w1), 3.8), (W(u0, w1, v1), 7.0)):
        z = z0
        while z < ST["par"] - 0.1:
            q = min(hh, ST["par"] - 0.05 - z)
            m.quad(wf, 0, wf.L, z, z + q, 0, m.ATLAS, uv=[(0, vb), (wf.L / per, vb), (wf.L / per, vb + (vt - vb) * q / hh), (0, vb + (vt - vb) * q / hh)])
            z += q
        coping(m, wf, 0, wf.L, ST["par"], zr=ST["roof"], thick=0.3)
    m.poly([(u0, v1, ST["roof"]), (s1, v1, ST["roof"]), (s1, w1, ST["roof"]), (u0, w1, ST["roof"])], "roof", (0, 0, 1))
    t1, tv = STRIP["u1"], STRIP["v1"]
    m.poly([(s1, v1, STRIP["roof"]), (t1, v1, STRIP["roof"]), (t1, tv, STRIP["roof"]), (s1, tv, STRIP["roof"])], "roof", (0, 0, 1))
    wf = N(tv, t1, 25.5)
    hs = []
    for k in range(4):
        hs += keep(win(m, wf, 1.8 + 3.1 * k, 1.9, 1.3, 2.7, leaves=2, cols=1, rows=2, frame="alu"))
    m.tag = "annex"
    m.wallgrid(wf, BOTTOM, 4.15, "stucco", hs)
    coping(m, wf, 0, wf.L, 4.2, zr=STRIP["roof"], thick=0.3)
    wf = E(t1, v1, tv)
    m.quad(wf, 0, wf.L, BOTTOM, 4.15, 0, "stucco")
    coping(m, wf, 0, wf.L, 4.2, zr=STRIP["roof"], thick=0.3)
    m.box(s1, 26.1, 12.55, 13.0, 3.8, 5.3, "stucco", skip="B", top="white")
    m.box(15.6, 24.5, 10.1, 12.0, 3.8, 5.3, "tan", skip="B", top="roof")
    # roof plant and solar panels
    m.tag = "plant"
    m.box(14.4, 16.4, -11.0, -6.0, A["roof"], 10.75, "plant", skip="B")
    m.box(11.2, 14.0, -10.9, -9.9, A["roof"], 10.5, "plant", skip="B")
    p = m.pictures["solar"]
    for i in range(6):
        for j in range(3):
            a, b = 18.6 + i * 3.95, -14.6 + j * 7.2
            if m.lod:
                if i % 6 == 0:
                    m.poly([(a, b, 9.0), (a + 23.4, b, 9.0), (a + 23.4, b + 4.2, 9.0), (a, b + 4.2, 9.0)], "glass", (0, 0, 1))
                continue
            for k in range(2):
                y = b + k * 2.15
                m.poly([(a, y, 9.0), (a + 3.7, y, 9.0), (a + 3.7, y + 2.0, 9.1), (a, y + 2.0, 9.1)], m.ATLAS, (0, 0, 1), uv=[(p[0], p[1]), (p[2], p[1]), (p[2], p[3]), (p[0], p[3])])
                m.poly([(a, y + 2.0, A["roof"]), (a + 3.7, y + 2.0, A["roof"]), (a + 3.7, y + 2.0, 9.1), (a, y + 2.0, 9.1)], "metal", (0, 1, 0))
                m.poly([(a, y, A["roof"]), (a + 3.7, y, A["roof"]), (a + 3.7, y, 9.0), (a, y, 9.0)], "metal", (0, -1, 0))


def build(lod=0):
    m = Model(NAME if lod == 0 else NAME + "_lod1", lod)
    hall(m)
    # the slit windows of the south-west bay climb with the stair inside
    bay(m, BAY_SW, [Slit(192 + 21 * k, 0.40, 3.0 + 0.42 * k, 4.3 + 0.42 * k) for k in range(6)], 166, 380, over=(PORCH["top"], 143))
    bay(m, BAY_NW, [Slit(a, 0.36, 3.2, 4.5) for a in (120, 150, 180, 210)] + [Slit(a, 0.34, 1.62, 2.75) for a in (62, 82)], 25, 240)
    bay(m, BAY_SE, [Slit(a, 0.36, 3.2 + 0.4 * k, 4.4 + 0.4 * k) for k, a in enumerate((205, 235, 265))], 170, 385)
    aisles(m)
    south_wing(m)
    north_wing(m)
    north_porch(m)
    lobby(m)
    terrace(m)
    link(m)
    annex(m)
    return m


# =================================================================================================== data for the game
def arc_pts(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(R(a0 + (a1 - a0) * k / n)), c[1] + r * math.sin(R(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def parts():
    """[(name, outline, top)]: the solid parts in the grid frame, counter-clockwise, with their height."""
    left, right = porch_path()
    H = HALL
    sw = arc_pts(BAY_SW[0], BAY_SW[1] + 0.06, 166, 375, 12)
    nw = arc_pts(BAY_NW[0], BAY_NW[1] + 0.06, 45, 236, 10)
    hall_ring = [(H["low"] - 0.05, 18.0), (H["low"] - 0.05, PORCH["v1"]), left[1], left[2], (PORCH["u"], PORCH["d0"] - 0.25)] + right[1:-1] + sw + [(-27.8, -21.6), (3.65, -21.6), (3.65, 18.0)]
    out = [("hall", hall_ring, 9.0), ("north-west bay", nw + [(-31.0, 18.0), (-28.8, 18.0)], 7.0), ("north aisle", [(-29.5, 17.9), (-26.8, 17.9), (-26.8, 20.35), (-29.5, 20.35)], 7.0),
           ("south aisle", [(-28.2, -23.35), (0.0, -23.35), (0.0, -21.5), (-28.2, -21.5)], 7.0), ("south-east bay", arc_pts(BAY_SE[0], BAY_SE[1] + 0.06, 165, 375, 12), 7.0),
           ("south wing", [(-26.96, -33.56), (-3.64, -33.56), (-3.64, -22.0), (-26.96, -22.0)], 5.5), ("north wing", [(-26.96, 18.0), (-3.64, 18.0), (-3.64, 44.46), (-26.96, 44.46)], 5.5),
           ("north porch west", [(-28.8, 20.2), (-28.6, 20.2), (-28.6, 22.86), (-28.8, 22.86)], 5.3),
           ("lobby", [(-3.7, 17.9), (3.6, 17.9), (3.6, -23.5), (2.0, -23.5), (2.0, -24.48), (8.45, -24.48), (8.45, -23.6), (11.7, -23.6), (11.7, -6.0), (9.62, -6.0), (9.62, 25.66), (-3.7, 25.66)], 7.6),
           ("terrace", [(9.5, 12.9)] + [(26.75, 12.9), (26.7, 28.6), (25.7, 30.1), (24.3, 30.75), (22.0, 30.95)] + [(19.2, 31.0), (16.6, 31.3), (14.2, 31.1), (12.35, 30.2), (10.93, 28.67), (9.92, 27.05), (9.5, 25.6)], 4.2),
           ("annex", [(8.6, -18.6), (11.58, -18.6), (11.58, -25.92), (46.26, -25.92), (46.26, -18.54), (43.86, -18.54), (43.86, 8.31), (38.96, 8.31), (38.96, 12.76), (26.0, 12.76), (26.0, 13.0), (8.6, 13.0)], 9.85)]
    for i, v in enumerate(BUTT):
        out.append(("buttress %d" % (i + 1), [(-34.95, v - 1.02), (-33.4, v - 1.02), (-33.4, v + 1.02), (-34.95, v + 1.02)], 6.35))
    return out


def structure():
    """Outdoor floors, thin walls and solid blocks for structure.json, heights above baseY."""
    lo = -0.8
    fl = [{"id": f["name"].replace(" ", "-"), "ring": f["outline"], "y": f["y"]} for f in floors()]
    rail = floors()[3]["outline"][2:]
    walls = [(*a, *b, 4.2, 5.25) for a, b in zip(rail[:-1], rail[1:])]
    walls += [(9.6, 13.0, 9.6, 25.6, 4.2, 7.6), (9.6, 13.0, 19.2, 13.0, 4.2, 5.3)]
    blocks = [(r, lo, h - 0.02) for n, r, h in parts()] + [([(19.2, 13.0), (26.1, 13.0), (26.1, 28.2), (24.3, 30.6), (19.2, 30.9)], 4.2, 5.0), ([(13.0, 21.8), (16.2, 21.8), (16.2, 23.8), (13.0, 23.8)], 4.2, 4.65)]
    return {"floors": fl, "walls": walls, "blocks": blocks}


def solids():
    return [(n, r, False) for n, r, _ in parts()]


def collision():
    return [r for _, r, _ in parts()]


def doors():
    """name, u, v, way out (grid du, dv), width, floor, top, nodes, source, main, note."""
    P0 = PORCH
    b = -23.6
    return [("street", P0["u"], (P0["d0"] + P0["d1"]) / 2, (-1, 0), 1.86, P0["z"], 2.28, ["door_street_left", "door_street_right"], "photo", True, "in the brick porch beside the round bay"),
            ("lobby-east", 6.6, 25.6, (0, 1), 2.06, 0.03, 2.2, ["door_lobby1_left", "door_lobby1_right"], "photo", True, "2014 glass lobby, north court"),
            ("lobby-west", 4.2, 25.6, (0, 1), 2.06, 0.03, 2.2, ["door_lobby2_left", "door_lobby2_right"], "photo", True, "2014 glass lobby, north court"),
            ("link", (8.45 + FS["u0"]) / 2, b, (0, -1), 1.96, 0.05, 2.2, [], "photo", False, "beside the annex, toward the lawn"),
            ("north-west", (NP["u0"] + NP["u1"]) / 2, NP["v0"] + 0.15, (0, 1), 1.5, NP["z"], 2.2, [], "photo", False, "small porch beside the north-west bay"),
            ("service", WING["u0"], 41.8, (-1, 0), 2.6, 0.0, 2.35, [], "photo", False, "blue-grey double door of the north wing")]


def floors():
    left, right = porch_path()
    fl = [(HALL["low"] - 0.35, PORCH["v1"] - 0.1)] + left[1:] + right + [(-34.35, -22.9), (-34.0, -21.4)]
    a, b = NP["u0"] + 0.12, NP["u1"] - 0.12
    deck = [(9.6, 13.0), (19.2, 13.0), (19.2, 30.55), (16.6, 30.85), (14.3, 30.65), (12.6, 29.85), (11.25, 28.4), (10.3, 26.85), (9.6, 25.6)]
    return [{"name": "street porch", "y": PORCH["z"], "outline": fl[::-1]}, {"name": "north-west porch", "y": NP["z"], "outline": [(a, NP["v0"]), (b, NP["v0"]), (b, NP["v1"] + 0.3), (a, NP["v1"] + 0.3)]},
            {"name": "link porch", "y": 0.05, "outline": [(8.45, LINK_EDGE + 0.2), (FS["u0"], LINK_EDGE + 0.2), (FS["u0"], -23.6), (8.45, -23.6)]},
            {"name": "roof terrace", "y": 4.2, "outline": deck}]


if __name__ == "__main__":
    for lod in (0, 1):
        q = build(lod)
        print("lod", lod, q.tri_count(), "triangles", "skipped", q.skipped, "materials", q.mats)
        for k in sorted(q.count, key=lambda k: -q.count[k]):
            print("   %7d %s" % (q.count[k], k))
