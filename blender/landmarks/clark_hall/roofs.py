"""Clay tile slopes, gutters, ridge caps, the north parapet and the equipment on the roof."""
import math

import params as P
from kit import Face, add, cbox, concrete_ring, cross, dot, hash01, lerp, lin, mul, mullions, norm, reflect, sub, vnoise

Z = P.Z
TILE_TEX = 16                       # rolls and courses in one texture repeat
# one roll: x as a share of the pitch, height above the pan in meters
ROLL = [(0.00, 0.000), (0.27, 0.000), (0.40, 0.046), (0.635, 0.070), (0.87, 0.046)]


def tile_tone(p):
    """Weathered clay: broad, soft drifts. The tile-by-tile differences are in the texture."""
    u, v, z = p
    k = min(1.0, 0.93 + 0.07 * vnoise(u / 3.1, v / 3.1, z / 1.7, 31) + 0.03 * vnoise(u / 0.9, v / 0.9, z / 0.8, 32))
    return (k, k, k)


LIP = 0.017                         # how far a course stands proud of the one below


def tile_slope(part, e0, e1, rise, rows=(3, 4, 3), roll=True, eave_faces=True, pale=None, lip=0.0):
    """Tiles from an eave line e0 -> e1 (left to right seen from outside), rising by the vector `rise`.
    rows: courses in each strip of quads. pale(u, row): True where the paler replacement tiles lie; they are the upper
    half of the texture, so a patch always starts and ends on a tile. lip: real steps between the strips."""
    along = sub(e1, e0)
    L = math.sqrt(dot(along, along))
    ax = norm(along)
    sl = norm(rise)
    SL = math.sqrt(dot(rise, rise))
    nrm = norm(cross(ax, sl))
    count = max(1, int(round(L / P.TILE_W)))
    w = L / count
    su = TILE_TEX * w
    ph = math.floor(hash01(round(e0[0] * 3), round(e0[1] * 3), 3) * TILE_TEX) / TILE_TEX

    def pt(x, t, y):
        return add(add(add(e0, mul(ax, x)), mul(sl, t)), mul(nrm, y))

    total = float(sum(rows))
    steps = [0.0]
    for r in rows:
        steps.append(steps[-1] + r)

    def vv(j, k, x):
        """Texture v of course edge k (0 low, 1 high) of strip j."""
        n = rows[j]
        first = int(hash01(j, round(e0[0]), round(e0[1]), 13) * (9 - n)) if n <= 8 else 0
        half = 8 if pale is not None and pale(e0[0] + ax[0] * x, j) else 0
        return (first + half + (n if k else 0)) / float(TILE_TEX)

    if part.lod or not roll:
        cols = max(1, int(L / 7.0)) if part.lod else max(1, int(L / 2.5))
        for i in range(cols):
            for j in range(len(rows)):
                x0, x1 = L * i / cols, L * (i + 1) / cols
                t0, t1 = SL * steps[j] / total, SL * steps[j + 1] / total
                a, b, c, d = x0 / su + ph, x1 / su + ph, vv(j, 0, (x0 + x1) / 2), vv(j, 1, (x0 + x1) / 2)
                part.poly([pt(x0, t0, 0.04), pt(x1, t0, 0.04), pt(x1, t1, 0.04), pt(x0, t1, 0.04)], "tile" if part.lod else "tile_flat", nrm,
                          uv=[(a, c), (b, c), (b, d), (a, d)], col=tile_tone)
        return
    prof = []
    for i in range(count):
        prof += [(i * w + x * w, y, k) for k, (x, y) in enumerate(ROLL)]
    prof.append((L, 0.0, 0))
    isl = part.island()
    girth = [0.0]
    for a, b in zip(prof, prof[1:]):
        girth.append(girth[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    for i, (a, b) in enumerate(zip(prof, prof[1:])):
        pan = a[2] == 0
        tag = None if pan else ("r", isl, i // len(ROLL))
        g = i // len(ROLL)
        mid = (g + 0.5) * w
        ua, ub = a[0] / w / TILE_TEX + ph, b[0] / w / TILE_TEX + ph
        for j in range(len(rows)):
            t0, t1 = SL * steps[j] / total, SL * steps[j + 1] / total
            c, d = vv(j, 0, mid), vv(j, 1, mid)
            part.poly([pt(a[0], t0, a[1] + lip), pt(b[0], t0, b[1] + lip), pt(b[0], t1, b[1]), pt(a[0], t1, a[1])], "tile", nrm,
                      uv=[(ua, c), (ub, c), (ub, d), (ua, d)], col=tile_tone, smooth=not pan, tag=tag,
                      isl=((isl, i // 200), [(girth[i], t0), (girth[i + 1], t0), (girth[i + 1], t1), (girth[i], t1)]))
            if lip and j:                       # the butt end of the course, over the one below
                part.poly([pt(a[0], t0, a[1]), pt(b[0], t0, b[1]), pt(b[0], t0, b[1] + lip), pt(a[0], t0, a[1] + lip)], "tile", mul(sl, -1),
                          uv=[(ua, c + 0.002), (ub, c + 0.002), (ub, c + 0.004), (ua, c + 0.004)], col=(0.52, 0.50, 0.48))
    if eave_faces:
        d = lin("#8a5a40")
        for i in range(count):
            q = [pt(i * w + x * w, 0.0, y + lip) for x, y in ROLL[1:]] + [pt((i + 1) * w, 0.0, lip)]
            part.poly(q, "matte", mul(sl, -1), col=(d[0] * 0.30, d[1] * 0.30, d[2] * 0.30))


def replaced(u, row):
    """Where the south slope has paler replacement tiles, read off the drone photo [P]. row 0 is at the eave."""
    if row == 0:
        return -21.4 < u < -17.6 or u > -6.4
    return -20.0 < u < -16.0 or -13.4 < u < -10.0 or -8.7 < u < -7.0 or u > -5.4


def slopes(part):
    part.comp = "tile roofs"
    lod = part.lod
    rows = (3, 4, 3)
    S = P.SOUTH_ROOF
    (ev, eh), (rv, rh) = S["eave"], S["ridge"]
    tile_slope(part, (S["a0"], ev, Z(eh)), (S["a1"], ev, Z(eh)), (0.0, rv - ev, rh - eh), rows, roll=False, eave_faces=False, pale=replaced)
    W = P.WEST_ROOF
    (eu, eh), (ru, rh) = W["eave"], W["ridge"]
    tile_slope(part, (eu, W["a1"], Z(eh)), (eu, W["a0"], Z(eh)), (ru - eu, 0.0, rh - eh), rows, roll=False, eave_faces=False)
    E = P.EAST_ROOF
    (eu2, eh2), (ru2, rh2) = E["eave"], E["ridge"]
    tile_slope(part, (eu2, E["a0"], Z(eh2)), (eu2, E["a1"], Z(eh2)), (ru2 - eu2, 0.0, rh2 - eh2), rows, roll=False, eave_faces=False)
    gutters(part)


def gutters(part):
    """Dark box gutters at the eaves, gray ridge caps, and the plain backs of the slopes."""
    part.comp = "gutters and ridges"
    g0, g1 = P.GUTTER
    S, W, E = P.SOUTH_ROOF, P.WEST_ROOF, P.EAST_ROOF
    a, b = S["a0"], S["a1"]
    part.box(a, b, -21.28, -21.06, Z(g0), Z(g1), "paint", col="gutter", skip="WE")
    part.box(a, b, -21.06, -20.70, Z(g0), Z(g0 + 0.03), "paint", col="gutter", skip="WENT")
    part.box(W["eave"][0] - 0.13, W["eave"][0] + 0.09, W["a0"], W["a1"], Z(g0), Z(g1), "paint", col="gutter")
    part.box(W["eave"][0] + 0.09, P.WEST_WALL_U, W["a0"], W["a1"], Z(g0), Z(g0 + 0.03), "paint", col="gutter", skip="SNET")
    part.box(E["eave"][0] - 0.09, E["eave"][0] + 0.13, E["a0"], E["a1"], Z(g0), Z(g1), "paint", col="gutter")
    part.box(P.EAST_WALL_U, E["eave"][0] - 0.09, E["a0"], E["a1"], Z(g0), Z(g0 + 0.03), "paint", col="gutter", skip="SNWT")
    for R, face in ((W, (P.SW["u0"], P.NW["u0"])), (E, (P.SE["u1"], P.NE["u1"]))):      # tile ends that stick out past the towers
        (eu, eh), (ru, rh) = R["eave"], R["ridge"]
        for v, n, fu in ((R["a0"], -1, face[0]), (R["a1"], 1, face[1])):
            h = eh + (rh - eh) * (fu - eu) / (ru - eu) + 0.05
            part.poly([(eu, v, Z(eh)), (fu, v, Z(eh)), (fu, v, Z(h)), (eu, v, Z(eh + 0.05))], "paint", (0, n, 0), col="gutter")
    rh = S["ridge"][1]
    c = P.RIDGE_CAP
    part.box(a, b, S["ridge"][0] - 0.16, S["ridge"][0] + 0.12, Z(rh - c + 0.05), Z(rh + 0.05), "paint", col="ridge", skip="WEB")
    part.box(W["ridge"][0] - 0.16, W["ridge"][0] + 0.12, W["a0"], W["a1"], Z(rh - c), Z(rh), "paint", col="ridge", skip="SNB")
    part.box(E["ridge"][0] - 0.12, E["ridge"][0] + 0.16, E["a0"], E["a1"], Z(rh - c), Z(rh), "paint", col="ridge", skip="SNB")
    lo, hi = Z(P.MAIN_ROOF - 0.05), Z(rh - c + 0.05)
    rv = S["ridge"][0] + 0.02
    hi += c - 0.08                  # up inside the cap, or the sun shines through between the two
    part.poly([(a, rv, lo), (b, rv, lo), (b, rv, hi), (a, rv, hi)], "paint", (0, 1, 0), col="unit")
    hi -= 0.05
    for R, out in ((W, 1), (E, -1)):
        u = R["ridge"][0] + out * 0.02
        part.poly([(u, R["a0"], lo), (u, R["a1"], lo), (u, R["a1"], hi), (u, R["a0"], hi)], "paint", (out, 0, 0), col="unit")
    if not part.lod:                # standing seams on the caps
        for i in range(1, 24):
            u = lerp(a, b, i / 24)
            part.box(u - 0.02, u + 0.02, S["ridge"][0] - 0.175, S["ridge"][0] + 0.13, Z(rh - c + 0.05), Z(rh + 0.065), "paint", col="ridge", skip="NB")


def clerestory(part):
    """Floor 5 above the wing roofs: a band of dark windows under a pale lintel, west and east."""
    part.comp = "clerestory"
    M = P.M
    for u, out, a0, a1 in ((P.WEST_WALL_U, -1, P.WEST_ROOF["a0"], P.WEST_ROOF["a1"]), (P.EAST_WALL_U, 1, P.EAST_ROOF["a0"], P.EAST_ROOF["a1"])):
        r = [(u, a1), (u, a0)] if out < 0 else [(u, a0), (u, a1)]
        concrete_ring(part, r, P.WING_ROOF - 0.1, 17.35)
        cbox(part, u, u - out * 0.3, a0, a1, Z(18.40), Z(18.98), 0.98, skip="TSN" + ("E" if out < 0 else "W"), kb=0.5)
        cbox(part, u, u - out * 0.45, a0, a1, Z(17.33), Z(17.36), 0.95, skip="BSN" + ("E" if out < 0 else "W"))
        g = u - out * 0.42
        n = (out, 0, 0)
        if part.lod:
            part.poly([(g, a0, Z(17.35)), (g, a1, Z(17.35)), (g, a1, Z(18.42)), (g, a0, Z(18.42))], "darkglass", n)
            continue
        G = Face(1, g, out)
        ms = [a0] + mullions(1.37, a0, a1, margin=0.3) + [a1]
        for x0, x1 in zip(ms, ms[1:]):
            reflect(part, G, x0, x1, 17.35, 18.42, 0.0, 61)
        k0 = int(math.ceil((a0 - 1.37) / M))
        for k in range(k0, 40):
            v = 1.37 + k * M                                    # same module as the glass boxes below
            if v > a1 - 0.3:
                break
            if (k % 5) == 0:                                    # concrete posts every fifth module
                cbox(part, u, u - out * 0.42, v - 0.2, v + 0.2, Z(17.35), Z(18.41), 1.0, skip="TB" + ("E" if out < 0 else "W"))
            else:
                part.box(g, g + out * 0.05, v - 0.025, v + 0.025, Z(17.36), Z(18.41), "paint", col="frame", skip="TB" + ("E" if out < 0 else "W"))


def north_parapet(part):
    part.comp = "roofs"
    v0, v1 = 20.95, P.N_FACE_V
    h = P.NORTH_PARAPET[1]
    cbox(part, P.N_U0, P.N_U1, v0, v1, Z(P.MAIN_ROOF - 0.05), Z(h), 0.94, skip="WENB")


def panel_box(part, u0, u1, v0, v1, z0, z1, col="unit", step=0.95, rib=0.018):
    """Sheet-metal enclosure: flat panels between thin standing ribs, with a lipped top."""
    part.box(u0, u1, v0, v1, z0, z1, "paint", col=col, skip="B")
    if part.lod:
        return
    c = tuple(x * 0.82 for x in lin(col))
    nu, nv = max(1, int(round((u1 - u0) / step))), max(1, int(round((v1 - v0) / step)))
    for i in range(nu + 1):
        u = lerp(u0, u1, i / nu)
        for v, o in ((v0, -1), (v1, 1)):
            part.box(u - 0.02, u + 0.02, v, v + o * rib, z0, z1, "paint", col=c, skip="TB" + ("N" if o < 0 else "S"))
    for i in range(nv + 1):
        v = lerp(v0, v1, i / nv)
        for u, o in ((u0, -1), (u1, 1)):
            part.box(u, u + o * rib, v - 0.02, v + 0.02, z0, z1, "paint", col=c, skip="TB" + ("E" if o < 0 else "W"))
    part.box(u0 - 0.05, u1 + 0.05, v0 - 0.05, v1 + 0.05, z1 - 0.10, z1 + 0.02, "paint", col=c)


def equipment(part):
    part.comp = "roof equipment"
    r = Z(P.MAIN_ROOF)
    H = P.PENTHOUSE
    part.box(H["u0"], H["u1"], H["v0"], H["v1"], r, Z(H["top"]), "paint", col="unit", skip="B")
    for U in P.ROOF_UNITS:
        u0, u1, v0, v1, top = U["u0"], U["u1"], U["v0"], U["v1"], Z(U["top"])
        panel_box(part, u0, u1, v0, v1, r - 0.02, top)            # the walls stand on the roof, behind a base flashing
        part.box(u0 - 0.04, u1 + 0.04, v0 - 0.04, v1 + 0.04, r - 0.02, r + 0.20, "paint", col=lin("unit", 0.55), skip="B")
        h0, h1, hv = U["hood"]
        s = -1.0 if hv < v0 else 1.0
        a = v0 if s < 0 else v1
        lo = r + 0.45
        for u, n in ((h0, (-1, 0, 0)), (h1, (1, 0, 0))):         # raked cheeks of the intake hood
            part.poly([(u, a, lo), (u, a, top), (u, hv, top), (u, lerp(a, hv, 0.45), lo)], "paint", n, col="unit")
        part.poly([(h0, a, top), (h1, a, top), (h1, hv, top), (h0, hv, top)], "paint", (0, 0, 1), col="unit")
        part.poly([(h0, hv, top), (h1, hv, top), (h1, lerp(a, hv, 0.45), lo), (h0, lerp(a, hv, 0.45), lo)], "paint", (0, s, -0.4), col=(0.07, 0.07, 0.075))
        cv, ch = U["cowl"]                                       # sloped cowl on the inner side
        b = v1 if s < 0 else v0
        sd = 1.0 if cv > b else -1.0
        part.poly([(u0, b, top), (u1, b, top), (u1, cv, Z(ch)), (u0, cv, Z(ch))], "paint", (0, sd * 0.5, 1), col="unit")
        part.poly([(u0, cv, r + 0.4), (u1, cv, r + 0.4), (u1, cv, Z(ch)), (u0, cv, Z(ch))], "paint", (0, sd, 0), col="unit")
        for u, n in ((u0, (-1, 0, 0)), (u1, (1, 0, 0))):
            part.poly([(u, b, r + 0.4), (u, cv, r + 0.4), (u, cv, Z(ch)), (u, b, top)], "paint", n, col="unit")
    D = P.ROOF_DUCT
    part.box(D["u0"], D["u1"], D["v0"], D["v1"], r + 0.5, Z(D["top"]), "paint", col="unit")
    if not part.lod:
        k = lin("unit", 0.7)
        for i in range(27):
            u = lerp(D["u0"], D["u1"], i / 26)
            part.box(u - 0.025, u + 0.025, D["v0"] - 0.03, D["v1"] + 0.03, r + 0.47, Z(D["top"]) + 0.03, "paint", col=k)
        for i in range(14):
            u = lerp(D["u0"] + 0.6, D["u1"] - 0.6, i / 13)
            for v in (D["v0"] + 0.15, D["v1"] - 0.15):
                part.beam((u, v, r), (u, v, r + 0.5), 0.07, 0.07, "paint", col=k, caps=False)
        m = P.MAST
        z0, z1 = Z(P.TOWER_TOP), Z(m["top"])
        part.cyl((m["u"], m["v"], z0), (m["u"], m["v"], z1), m["r"], "paint", n=5, col="white", r2=m["r"] * 0.5)
        part.cyl((m["u"], m["v"], z0), (m["u"], m["v"], z0 + 0.5), m["r"] * 1.8, "paint", n=6, col="unit", caps=True)


def build(part):
    slopes(part)
    clerestory(part)
    north_parapet(part)
    equipment(part)
