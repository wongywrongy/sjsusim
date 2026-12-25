"""Campus Village 2: ten storeys of white precast panels with sunk grey window strips, salmon stair cores, two glass corner
bays under thin slabs with yellow soffits, and an open double-height colonnade under the south-east wing."""
import math

import params
import parts
import tex
from kit import C, Wall, Win, mul, rnd

P = params.CV2
F, S = P["floors"], P["sill"]
GROUND = -0.35                 # walls and piers run below the lowest ground at the outline (0.05)
TOP = P["parapet"]
B3, B6, B9 = P["bands"]
SOFFIT, RD = P["recess"]["soffit"], P["recess"]["depth"]
BEAM, CEIL, BACK = P["colonnade"]["beam"], P["colonnade"]["soffit"], P["colonnade"]["back_v"]
SUNK = 0.13                    # depth of the grey strips behind the white panels
WALL, UP, STRIP, DARK, SAL, SAL_L = C["cv2"], C["cv2_u"], C["cv2_s"], C["cv2_d"], C["salmon"], C["salmon_l"]
BROWN = (0.80, 0.72, 0.68)                                                       # its brick is darker and browner than that of A, B and C (photos)
GROUPS = (("low", B3, B6, S[2] - 0.12, B6 - 0.33, (2, 3, 4), WALL), ("mid", B6, B9, S[5] - 0.02, B9 - 0.22, (5, 6, 7), WALL), ("top", B9, TOP, B9 + 0.28, 33.62, (8, 9), UP))

HEAD = ((0.86, 1.0, "shade"),)          # the shade box every sash has at its head
W = Win("v1", 0.74, 2.00, 0.10, 0.05, bars=(("h", .86, 0, 1),), fcol="bronze", panels=HEAD, inner=False)
W2 = Win("v2", 0.78, 1.95, 0.10, 0.05, bars=(("h", .86, 0, 1),), fcol="bronze", panels=HEAD, inner=False)
WC = Win("vc", 1.00, 1.50, 0.12, 0.05, bars=(("h", .30, 0, 1),), fcol="bronze", inner=False)
WG = Win("vg", 2.30, 2.75, 0.16, 0.06, bars=(("v", .5, 0, 1), ("h", .72, 0, 1)), room="S", fcol="bronze")
DOOR = Win("vd", 1.05, 2.30, 0.12, 0.09, bars=(("h", .42, 0, 1),), room="S", fcol="bronze")


def uvs(w, cs):
    """Panel joints: one line per storey half-way between the windows, vertical lines half-way between columns."""
    pitch = abs(cs[1] - cs[0]) if len(cs) > 1 else 3.26
    return w.panel_uv(pitch, (cs[0] + pitch / 2) if cs else 2.6, 3.05, 9.60)


def build(k):
    walls = {}
    ring = P["ring"]
    for i, (u, v, tag) in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        walls[tag] = Wall(k, (u, v), (q[0], q[1]), tag)
    for tag in ("s", "e", "n", "w"):
        facade(k, walls[tag], tag)
    for tag in ("n_e", "n_w"):
        court(k, walls[tag], tag)
    for tag in ("e0", "w_n", "n_s", "n_n", "e1", "w0", "n0", "s0"):
        blank(k, walls[tag], tag)
    cores(k, walls)
    glass(k, walls)
    links(k, walls)
    colonnade(k, walls)
    ground(k, walls)
    roof(k)
    for q in P["slabs"]:
        slab(k, q)
    site(k)


# ---------------------------------------------------------------------------------------------------- white walls
def strips(cs, name, pairs):
    """Sunk grey fields of one storey group: [(from, to, [window centres])]; cs runs left to right."""
    out = []
    if name == "mid":
        i = len(cs)
        for n in pairs + (2,) * len(cs):
            if i <= 0:
                break
            g = cs[max(0, i - n):i]
            i -= n
            if g:
                out.append((g[0] - (0.55 if len(g) > 1 else 0.42), g[-1] + (0.72 if len(g) == 1 else 0.60), g))
        return out[::-1]
    for i, c in enumerate(cs[::-1]):
        if name == "top":
            a, b = (0.43, 0.40) if i % 2 == 0 else (1.08, 0.40)
        else:
            a, b = ((0.95, 0.40), (0.95, 0.42), (0.46, 0.85), (0.42, 0.42))[i % 4]
        out.append((c - a, c + b, [c]))
    return out[::-1]


def sunk(k, w, z0, z1, a0, a1, col, uv, recs, rows, rcol, depth=SUNK):
    """Wall from z0 to z1 with fields sunk between heights a0 and a1; windows sit in the fields. a0 = z0 leaves a field open below."""
    if k.lod:
        w.zone(z0, z1, "panel", col, uv, [(X, z, [c for r in recs for c in r[2]], f) for X, z, f in rows], fields=[(a, b, z0, z1, rcol) for a, b, _ in recs])
        return
    t, k.tag = k.tag, "wall"
    w.grid(z0, z1, "panel", col, uv, [(a, b, a0, a1) for a, b, _ in recs])
    for a, b, cs in recs:
        w.zone(a0, a1, "panel", rcol, uv, [(X, z, cs, f) for X, z, f in rows], a, b, -depth)
        side = mul(col, 0.95)
        for pts in ([w.P(a, a0, 0), w.P(a, a0, -depth), w.P(a, a1, -depth), w.P(a, a1, 0)], [w.P(b, a0, -depth), w.P(b, a0, 0), w.P(b, a1, 0), w.P(b, a1, -depth)],
                    [w.P(a, a1, -depth), w.P(b, a1, -depth), w.P(b, a1, 0), w.P(a, a1, 0)], [w.P(a, a0, 0), w.P(b, a0, 0), w.P(b, a0, -depth), w.P(a, a0, -depth)] if a0 > z0 + 0.01 else None):
            if pts:
                k.face("panel", pts, k.tuv("panel", pts), side)
        k.tag = "window"
        for X, z, f in rows:
            for c in cs:
                if rnd(k.name, w.key, f, round(c, 1), "open") < 0.075:
                    sash(k, w, X, c, z, -depth)
        k.tag = "wall"
    k.tag = t


def sash(k, w, X, c, z, out):
    """Top-hung sash tilted open."""
    a, b, h, d = c - X.w / 2 + 0.05, c + X.w / 2 - 0.05, X.h * 0.86 - 0.08, 0.30
    fr, gl = C["bronze"], (0.10, 0.20, 0.23)
    z1, z0 = z + h, z + 0.06
    o1, o0 = out - 0.03, out + d
    q = lambda s, t, e=0.0: w.P(s, z1 + (z0 - z1) * t, o1 + (o0 - o1) * t + e)
    k.face("paint", [q(a, 1), q(b, 1), q(b, 0), q(a, 0)], None, fr)
    k.face("glass", [q(a + .05, .95, .02), q(b - .05, .95, .02), q(b - .05, .05, .02), q(a + .05, .05, .02)], None, gl)
    k.face("paint", [q(b, 1, -.03), q(a, 1, -.03), q(a, 0, -.03), q(b, 0, -.03)], None, mul(fr, 1.6))
    for s, r in ((a, False), (b, True)):
        f = [q(s, 1, -.03), q(s, 1), q(s, 0), q(s, 0, -.03)]
        k.face("paint", f[::-1] if r else f, None, fr)
    k.face("paint", [q(a, 1, -.03), q(b, 1, -.03), q(b, 1), q(a, 1)], None, fr)


def upper(k, w, tag, cs, uv):
    for name, z0, z1, a0, a1, fl, col in GROUPS:
        recs = strips(cs, name, P["pairs"].get(tag, (1, 2, 1, 2)))
        sunk(k, w, z0, z1, a0, a1, col, uv, recs, [(W, S[f], f) for f in fl], STRIP if name != "top" else mul(STRIP, 1.06))


def facade(k, w, tag):
    """The long faces: three storey groups over white piers, grey second-floor panels between the piers, recessed ground floor."""
    cs = sorted(w.s(c) for c in P["win"][tag])
    uv = uvs(w, cs)
    upper(k, w, tag, cs, uv)
    pr = sorted(tuple(sorted((w.s(a), w.s(b)))) for a, b in P["piers"][tag])
    gaps = between(pr, w.L)
    if tag == "s":
        beam(k, w, pr, gaps, uv)
        return
    recs = [(a, b, [c for c in cs if a < c < b]) for a, b in gaps]
    sunk(k, w, SOFFIT, B3, SOFFIT, B3 - 0.24, WALL, uv, recs, [(W2, S[1], 1)], DARK, 0.18)
    k.tag = "ground"
    for i, (a, b) in enumerate(pr):                                            # the end walls draw the corner piers' outer sides
        pier(k, w, a, b, SOFFIT, RD, "k" + ("l" if tag in "ew" and i == 0 else "") + ("r" if tag == "w" and i == len(pr) - 1 else ""))
    w.quad_top(0, w.L, SOFFIT, -RD, -0.18 if not k.lod else 0.0, mul(C["deck"], 0.9), up=False)


def between(pr, L):
    x, out = 0.0, []
    for a, b in pr:
        if a - x > 0.3:
            out.append((x, a))
        x = b
    if L - x > 0.3:
        out.append((x, L))
    return out


def pier(k, w, a, b, z1, depth, hidden=""):
    w.boxs(a, b, GROUND, z1, -depth, 0.0, WALL, "panel", skip="tb" + hidden)


def beam(k, w, pr, gaps, uv):
    """Under the colonnade storeys: white fascia, a grey beam set back between the piers."""
    k.tag = "colonnade"
    w.grid(BEAM, B3, "panel", WALL, uv)
    for a, b in gaps:
        w.quad("panel", a, b, CEIL, BEAM, -0.16, None, DARK)
        w.quad_top(a, b, BEAM, -0.16, 0.0, mul(WALL, 0.8), up=False)
    for a, b in pr:
        pier(k, w, a, b, BEAM, P["pier_depth"])


def court(k, w, tag):
    """Faces on the two courts: same strips above, plain white below with wide ground-floor windows."""
    cs = sorted(w.s(c) for c in P["win"][tag])
    uv = uvs(w, cs)
    upper(k, w, tag, cs, uv)
    w.zone(GROUND, B3, "panel", WALL, uv, [(WG, k.base + 0.35, cs, 0), (W2, S[1], cs, 1)])


def blank(k, w, tag):
    """End walls without windows: grey for the top two storeys, white below, one joint per storey."""
    k.tag = "wall"
    uv = w.panel_uv(w.L if w.L < 3 else w.L * 0.62, 0 if w.L < 3 else w.L * 0.38, 3.05, 9.60)
    lo = {"n0": GROUND, "s0": GROUND, "n_s": B3, "n_n": B3, "e1": SOFFIT, "w_n": SOFFIT}.get(tag, BEAM)
    w.grid(B9, TOP, "panel", UP if tag in ("n0", "s0") else mul(UP, 0.93), uv)
    w.grid(lo, B9, "panel", WALL, uv)
    if tag == "e0":
        pr = [(w.s(-37.12), w.s(-35.10))]
        k.tag = "colonnade"
        w.quad("panel", pr[0][1], w.L, CEIL, BEAM, -0.16, None, DARK)
        w.quad_top(pr[0][1], w.L, BEAM, -0.16, 0.0, mul(WALL, 0.8), up=False)
        if not k.lod:
            for s in (1.55, 2.0):                                             # two small floodlights under the corner
                w.boxs(s, s + 0.16, BEAM + 0.35, BEAM + 0.52, 0.0, 0.26, C["silver"], skip="k")
    elif tag in ("n_s", "n_n"):
        a, b = sorted(w.s(c) for c in P["piers"][tag][0])
        gap = (0.0, a) if a > 1 else (b, w.L)
        sunk(k, w, SOFFIT, B3, SOFFIT, B3 - 0.24, WALL, uv, [(*gap, [])], [], DARK, 0.18)
        k.tag = "ground"
        w.quad("panel", a, b, GROUND, SOFFIT, 0.0, None, WALL)
        if a > 1:                                                              # the pier's inner side; the other sides belong to the long face
            w.k.face("panel", [w.P(a, GROUND, -RD), w.P(a, GROUND, 0), w.P(a, SOFFIT, 0), w.P(a, SOFFIT, -RD)], None if k.lod else [(.05, .05), (.4, .05), (.4, .45), (.05, .45)], mul(WALL, 0.97))
        else:
            w.k.face("panel", [w.P(b, GROUND, 0), w.P(b, GROUND, -RD), w.P(b, SOFFIT, -RD), w.P(b, SOFFIT, 0)], None if k.lod else [(.05, .05), (.4, .05), (.4, .45), (.05, .45)], mul(WALL, 0.97))
        w.quad_top(gap[0], gap[1], SOFFIT, -RD, -0.18 if not k.lod else 0.0, mul(C["deck"], 0.9), up=False)
    k.tag = "other"


# ---------------------------------------------------------------------------------------------------- salmon cores
def cores(k, walls):
    k.tag = "core"
    E, G = P["core_e"], P["core_w"]
    for tags, q in ((("ks", "ke", "kn"), E), (("jn", "jw", "js"), G)):
        for tag in tags:
            w = walls[tag]
            uv = w.panel_uv(max(w.L, 3.0) * 2, -0.4, 3.05, 9.60 + 0.08)
            cs = sorted(w.s(c) for c in P["win"].get(tag, []))
            w.zone(GROUND, 33.45, "panel", SAL, uv, [(WC, S[f] + 0.25, cs, f) for f in range(1, 10)] if cs else ())
            k.tag = "core"
            w.zone(33.45, q["parapet"], "panel", SAL_L, uv)
        # the two sides that only show above the main roof
        inner = (((q["u0"], q["v0"]), (15.95, q["v0"])), ((q["u0"], q["v1"]), (q["u0"], q["v0"]))) if tags[0] == "ks" else (((q["u1"], q["v1"]), (-15.45, q["v1"])), ((q["u1"], q["v0"]), (q["u1"], q["v1"])))
        for a, b in inner:
            w = Wall(k, a, b, "core%.0f%.0f" % a)
            w.grid(33.2, q["parapet"], "panel", SAL_L, w.panel_uv(4.6, 0, 3.05, 9.68))
        k.flat_roof([(q["u0"], q["v0"]), (q["u1"], q["v0"]), (q["u1"], q["v1"]), (q["u0"], q["v1"])], q["roof"], q["parapet"], SAL_L, over=0.03, coping=0.10)
    w = walls["ke"]
    parts.text(w, w.s(-27.55), 8.20, 0.56, "Campus Village 2", C["sign"], stroke=0.15, out=0.06, fit=4.75)


# ---------------------------------------------------------------------------------------------------- glass
def curtain(k, w, lo, hi, V, frame="silver", spc="teal_l", tint=(0.72, 0.93, 1.0), d=0.10, sp=(0.55, 0.37), low=(), post=0.045, glow=1.0, sill=True):
    """Glazed wall: silver bars, a pale spandrel at every floor line, room cards behind. V = bar positions along the wall."""
    t, k.tag = k.tag, "curtain"
    fc, sc = C[frame], C[spc]
    og = -d * 0.7
    zs = [(max(lo, f - sp[0]), min(hi, f + sp[1])) for f in F if f - sp[0] < hi - 0.3 and f + sp[1] > lo + 0.1]
    lines, y = {lo, hi}, lo
    cards = []
    n = max(1, int(round(w.L / 2.45)))
    for a, b in zs + [(hi, hi)]:
        if a - y > 0.3:
            cards.append((y, a))
        y = b
        lines |= {a, b}
    for j, (a, b) in enumerate(cards):
        for i in range(n):
            u0, v0, u1, v1 = tex.room_uv("S", int(rnd(k.name[:16], w.key, j, i, "card") * 4))
            m = glow * (0.85 + 0.3 * rnd(w.key, j, i, "tone"))
            s0, s1 = w.L * i / n, w.L * (i + 1) / n
            if k.lod:
                w.quad("paint", s0, s1, a, b, 0.0, None, mul(mul((0.075, 0.13, 0.155), 1.0 if spc == "teal_l" else 0.6), m))
            else:
                w.quad("rooms", s0, s1, a, b, og, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], tuple(min(1.0, q * m) for q in tint))
    for a, b in zs:
        w.quad("paint", 0, w.L, a, b, og + 0.025 if not k.lod else 0.0, None, sc)
    if not k.lod:
        for z in sorted(lines):
            w.boxs(0, w.L, max(lo, z - 0.035), min(hi, z + 0.035), -d, 0.012, fc, skip="klr")
        for s in V:
            a, b = max(0.0, s - post), min(w.L, s + post)
            w.boxs(a, b, lo, hi, -d, 0.05, fc, skip="ktb")
        for i, dz in low:                                                      # a lower transom in some of the panes
            for a, b in cards:
                if b - a > 1.6:
                    w.boxs(V[i], V[i + 1], a + dz - 0.025, a + dz + 0.025, -d, 0.012, fc, skip="klr")
    k.tag = t


def glass(k, walls):
    """Corner bays: north-east (seen in the photos, blue fins) and south-west (its twin, a sunshade at every storey)."""
    hi, lo = 33.35, SOFFIT
    curb = 2.15
    b1, b2, b3 = walls["b1"], walls["b2"], walls["b3"]
    v2 = [0.0, 1.00, 2.25, 2.80, 4.24, 4.70, 6.05, b2.L]
    curtain(k, b1, curb, hi, [0.0, b1.L])
    curtain(k, b2, curb, hi, v2, low=((0, .75), (2, .75), (4, .6), (6, .75)))
    curtain(k, b3, lo, hi, [0.0, 0.42, 1.52, 2.62, 3.78, b3.L], low=((1, .75), (3, .75)))
    k.tag = "curtain"
    for w, s0, s1 in ((b1, 0, b1.L), (b2, 0, b2.L)):
        w.quad("panel", s0, s1, GROUND, curb, 0.0, None, C["concrete"])
        if not k.lod:
            w.quad_top(s0, s1, curb, -0.1, 0.0, C["concrete"], "panel")
    blue = C["blue"]
    for z in (F[2] - 0.38, F[5] - 0.38, F[8] - 0.38):
        b2.boxs(-0.45, 4.24, z, z + 0.26, 0.0, 0.42, blue, skip="k")
    b2.boxs(4.24, 4.70, F[2] - 0.38, hi, 0.0, 0.42, blue, skip="kt")
    b4, b5, b6 = walls["b4"], walls["b5"], walls["b6"]
    curtain(k, b4, CEIL + 0.25, hi, [0.0, b4.L])
    curtain(k, b5, CEIL + 0.25, hi, [0.0, 1.10, 2.40, 2.95, 4.45, 5.00, 6.35, b5.L], low=((0, .75), (2, .75), (4, .6), (6, .75)))
    curtain(k, b6, CEIL + 0.25, hi, [0.0, 0.42, 1.52, 2.62, 3.68, b6.L], low=((1, .75), (3, .75)))
    k.tag = "curtain"
    for f in range(3, 9):
        z = F[f] - 0.60
        ring = [(-15.70, -28.70), (-15.70, -36.10), (-12.10, -36.10)]
        out = [(-16.35, -28.70), (-16.35, -36.75), (-12.10, -36.75)]
        if k.lod:
            continue
        for i in (0, 1):
            a, b, c, d = ring[i], ring[i + 1], out[i + 1], out[i]
            k.face("paint", [(*d, z + .06), (*c, z + .06), (*b, z + .06), (*a, z + .06)], None, C["teal"])
            k.face("paint", [(*a, z), (*b, z), (*c, z), (*d, z)], None, mul(C["teal"], 0.8))
            k.face("paint", [(*d, z), (*c, z), (*c, z + .06), (*d, z + .06)], None, C["teal"])
        k.face("paint", [(*out[2], z), (*ring[2], z), (*ring[2], z + .06), (*out[2], z + .06)], None, C["teal"])
    z = CEIL + 0.25
    for tag in ("b4", "b5", "b6"):
        walls[tag].quad("panel", 0, walls[tag].L, CEIL, z, 0.0, None, DARK)
    k.poly([(-14.45, -28.70), (-15.70, -28.70), (-15.70, -36.10), (-11.60, -36.10), (-11.60, -28.70)], CEIL, C["cv2_u"], up=False)
    # stair bays beside the cores
    for tags, z in ((("st1", "st2"), BEAM), (("st3", "st4"), GROUND)):
        for t in tags:
            w = walls[t]
            curtain(k, w, max(z, k.base + 0.3), 32.95, [0.0, w.L] if w.L < 1 else [0.0, w.L * 0.42, w.L], frame="silver", tint=(0.9, 0.95, 0.9), glow=1.15)
            k.tag = "curtain"
            if z == BEAM:
                w.quad("panel", 0, w.L, CEIL, BEAM, 0.0, None, DARK)
            else:
                w.quad("panel", 0, w.L, GROUND, k.base + 0.3, 0.0, None, C["concrete"])
    k.poly([(15.10, -30.84), (15.95, -30.84), (15.95, -29.0), (15.10, -29.0)], CEIL, C["cv2_u"], up=False)
    # white walls that rise behind the slabs
    k.tag = "wall"
    for i, (a, b) in enumerate((((15.10, -30.84), (15.10, -29.00)), ((14.90, 28.70), (12.00, 28.70)), ((12.00, 28.70), (12.00, 35.35)), ((-14.60, 31.40), (-14.60, 29.85)),
                                ((-14.45, -28.70), (-11.60, -28.70)), ((-11.60, -28.70), (-11.60, -36.10)), ((0.35, -11.50), (0.35, -8.30)), ((0.09, 9.66), (0.09, 9.65)))):
        if math.dist(a, b) > 0.1:
            Wall(k, a, b, "rise%d" % i).quad("panel", 0, math.dist(a, b), 32.9, TOP, 0.0, None, UP)
    w = Wall(k, (8.20, -8.30), (8.20, -9.67), "rise8")
    w.quad("panel", 0, w.L, 33.0, TOP, 0.0, None, UP)
    w = Wall(k, (-5.15, 9.65), (-5.15, 10.47), "rise9")
    w.quad("panel", 0, w.L, 33.0, TOP, 0.0, None, UP)
    k.tag = "other"


def links(k, walls):
    """Dark full-height glazing between a core and the next slab of the building."""
    for tag in ("g_s", "g_n"):
        w = walls[tag]
        n = max(3, int(round(w.L / 1.35)))
        V = [w.L * i / n for i in range(n + 1)]
        curtain(k, w, SOFFIT, F[9] - 0.55, V, frame="bronze", spc="bronze", tint=(0.62, 0.60, 0.60), low=[(i, .85) for i in range(n)], post=0.035)
        curtain(k, w, F[9] - 0.548, 33.35, V, tint=(0.85, 0.95, 1.0), low=[(i, .85) for i in range(n)], post=0.035)
        k.tag = "ground"
        w.quad("panel", 0, w.L, SOFFIT - 0.55, SOFFIT, 0.0, None, DARK)
        parts.storefront(w, 0.0, w.L, k.base, SOFFIT - 0.55, n, col="bronze", mat="rooms", key="link", glow=0.9)
        w.quad("panel", 0, w.L, GROUND, k.base, 0.0, None, C["concrete"])
    k.tag = "other"


# ---------------------------------------------------------------------------------------------------- ground floor
def colonnade(k, walls):
    """The open double-height hall under the south-east wing: ceiling, cross beams, brick walls, doors."""
    k.tag = "colonnade"
    grey = C["cv2_u"]
    k.poly([(-11.60, -37.12), (15.10, -37.12), (15.10, -29.00), (13.00, -29.00), (13.00, BACK), (-11.60, BACK)], CEIL, grey, up=False)
    z = 2.02                                                                   # paving on this side stands higher than the floor
    wb = Wall(k, (-12.25, BACK), (13.00, BACK), "brick_s")
    b = wb.brick_uv()
    doors = [wb.s(-1.1), wb.s(0.05)]
    wb.zone(GROUND, CEIL, "brick", BROWN, b, [(DOOR, z, doors, 0)])
    w = Wall(k, (13.00, BACK), (13.00, -29.00), "brick_e")
    w.zone(GROUND, CEIL, "brick", BROWN, w.brick_uv())
    w = Wall(k, (13.00, -29.00), (15.95, -29.00), "core_low")
    w.zone(GROUND, CEIL, "panel", SAL, w.panel_uv(6, 0, 3.05, 9.68))
    for a, c in (((-14.45, -28.70), (-12.25, -28.70)), ((-12.25, -28.70), (-12.25, BACK))):
        w = Wall(k, a, c, "low%.0f" % a[0])
        w.zone(GROUND, CEIL, "panel", WALL, w.panel_uv(4.5, 0, 3.05, 9.60))
    k.tag = "colonnade"
    if k.lod:
        return
    parts.storefront(wb, wb.s(3.2), wb.s(7.0), z, 5.0, 4, out=0.12, depth=0.10, col="silver", mat="rooms", key="col")
    wb.boxs(wb.s(3.14), wb.s(7.06), 5.0, 5.10, 0.0, 0.16, C["silver"], skip="k")
    parts.canopy(wb, wb.s(-2.4), wb.s(1.4), 4.62, d=1.3, h=0.16, col="bronze", top=C["deck"], rods=False)
    for a, c in P["piers"]["s"][1:4]:                                          # beams run from each pier to the back wall
        m = (a + c) / 2
        k.box(m - 0.35, m + 0.35, -35.12, BACK, CEIL - 0.42, CEIL, mul(grey, 0.96), "panel", skip="tn")
    k.box(-11.60, 13.0, -32.9, -32.5, CEIL - 0.24, CEIL, mul(grey, 0.94), "panel", skip="tew")
    for u in (-8.2, -1.6, 4.9, 11.6):
        k.box(u - 0.12, u + 0.12, -34.3, -34.06, CEIL - 0.05, CEIL, (0.80, 0.77, 0.68), skip="t")


def ground(k, walls):
    """Recessed glazed ground floor behind the piers, and its walkway where the building stands above the street."""
    k.tag = "ground"
    base = k.base
    lines = [((12.70, -7.47), (12.70, 28.70), "ge", 23), ((9.80, 35.56), (-14.60, 35.56), "gn", 16), ((-12.25, 8.27), (-12.25, -28.70), "gw", 24),
             ((16.15, 33.15), (9.80, 33.15), "gc", 4), ((8.20, -7.47), (12.70, -7.47), "gs", 5), ((-5.15, 8.27), (-12.25, 8.27), "gnn", 5)]
    for a, b, key, n in lines:
        w = Wall(k, a, b, key)
        doors = {"gs": (2,), "gnn": (2,), "ge": (9,), "gc": ()}.get(key, ())
        parts.storefront(w, 0.0, w.L, base, SOFFIT, n, doors=doors, col="bronze", mat="rooms", key=key, glow=0.85)
        k.tag = "ground"
        if base - GROUND > 0.1:
            w.quad("panel", 0, w.L, GROUND, base, 0.0, None, C["concrete"])
        if doors and not k.lod:                                                # blue head over the doors
            p = w.L / n
            w.boxs(p * doors[0], p * (doors[0] + 2), base + 2.55, base + 2.75, 0.02, 0.10, C["blue"], skip="k")
    for a, b in (((9.80, 33.15), (9.80, 35.56)), ((-14.60, 35.56), (-14.60, 31.40)), ((8.20, -9.67), (8.20, -7.47)), ((-5.15, 10.47), (-5.15, 8.27))):
        w = Wall(k, a, b, "gx%.0f%.0f" % a)
        w.quad("panel", 0, w.L, GROUND, SOFFIT, 0.025, None, mul(WALL, 0.95))      # 25 mm in front of the storefronts' end posts
    # soffit over the open north-east corner, and its round column
    k.poly([(9.80, 33.15), (16.15, 33.15), (16.15, 35.35), (12.00, 35.35), (12.00, 35.56), (9.80, 35.56)], SOFFIT - 0.02, mul(C["deck"], 0.95), up=False)
    k.tube((15.55, 34.85, GROUND), (15.55, 34.85, SOFFIT), 0.17, C["silver"], 10 if not k.lod else 5)


def site(k):
    """Brick plinths between the northern piers, the raised walk behind them, and the brick planter wall on the east side."""
    k.tag = "plinth"
    z, cap = k.base, 0.10
    paving = C["concrete"]
    # raised floors
    k.poly([(12.70, 9.48), (14.72, 9.48), (14.72, 28.70), (12.70, 28.70)], z, paving)
    k.poly([(-14.60, 35.56), (12.00, 35.56), (12.00, 37.58), (-14.60, 37.58)], z, paving)
    k.poly([(9.80, 33.15), (16.15, 33.15), (16.15, 35.35), (12.00, 35.35), (12.00, 35.56), (9.80, 35.56)], z, paving)
    k.poly([(-14.27, -28.70), (-12.25, -28.70), (-12.25, 10.29), (-14.27, 10.29)], z, paving)
    k.poly([(-12.25, 8.27), (-5.15, 8.27), (-5.15, 10.29), (-12.25, 10.29)], z, paving)
    k.stand("walk_e", [(12.70, 9.48), (14.90, 9.48), (14.90, 28.70), (12.70, 28.70)], y=z)
    k.stand("walk_w", [(-14.45, -28.70), (-12.25, -28.70), (-12.25, 8.27), (-5.15, 8.27), (-5.15, 10.47), (-14.45, 10.47)], y=z)
    k.stand("strip_e", [(14.90, 6.0), (16.55, 6.0), (16.55, 28.1), (14.90, 28.1)], slope=(14.90, 6.0, 1.36, 14.90, 28.4, 1.46))
    # plinth walls between the piers: (wall, from, to)
    for tag, a, b in (("n", 12.0, -14.60), ("e", 9.48, 28.70), ("w", 10.47, -20.0), ("n_n", -5.15, -14.45)):
        q = next(i for i, r in enumerate(P["ring"]) if r[2] == tag)
        r, r2 = P["ring"][q], P["ring"][(q + 1) % len(P["ring"])]
        w = Wall(k, r[:2], r2[:2], tag)
        pr = sorted(tuple(sorted((w.s(x), w.s(y)))) for x, y in P["piers"][tag])
        lo, hi = sorted((w.s(a), w.s(b)))
        for x, y in between(pr, w.L):
            x, y = max(x, lo), min(y, hi)
            if y - x < 0.4:
                continue
            for o, f in ((-0.12, "f"), (-0.42, "k")):
                pts = [w.P(x, GROUND, o), w.P(y, GROUND, o), w.P(y, z + 0.55, o), w.P(x, z + 0.55, o)]
                if f == "k":
                    if k.lod:
                        continue
                    pts = [w.P(y, z, o), w.P(x, z, o), w.P(x, z + 0.55, o), w.P(y, z + 0.55, o)]
                k.face("brick", pts, k.tuv("brick", pts), BROWN)
            w.boxs(x, y, z + 0.55, z + 0.55 + cap, -0.45, -0.09, paving, "panel", skip="klr" if k.lod else "lr")
    # north-east corner curb and planter wall along the east side
    w = Wall(k, (16.15, 35.35), (12.00, 35.35), "curb_n")
    w.quad("panel", 0, w.L, GROUND, z, 0.0, None, paving)
    if k.lod:
        return
    u0, u1, v0, v1, top = 16.55, 16.90, 6.0, 28.4, 1.92
    k.box(u0, u1, v0, v1, GROUND, top, BROWN, "brick", skip="tb")
    k.box(u0 - 0.03, u1 + 0.03, v0 - 0.03, v1 + 0.03, top, top + 0.09, paving, "panel", skip="b")
    k.box(14.90, u0, v1 - 0.30, v1, GROUND, top, BROWN, "brick", skip="tbew")
    k.box(14.90, u0 - 0.03, v1 - 0.33, v1 + 0.03, top, top + 0.09, paving, "panel", skip="bew")
    k.poly([(14.90, v0), (u0, v0), (u0, v1 - 0.3), (14.90, v1 - 0.3)], lambda p: 1.36 + 0.1 * (p[1] - v0) / (v1 - v0), paving)
    parts.railing(k, [(15.10, v0 + 0.4, 1.36), (15.10, v1 - 0.5, 1.45)], h=0.95, pitch=0.40, col=C["silver"], small=True)


# ---------------------------------------------------------------------------------------------------- roof
def slab(k, q):
    """Thin canopy slab: silver fascia, yellow panelled soffit with dark joints and small downlights."""
    k.tag = "slab"
    ring, z0, z1 = q["ring"], q["z0"], q["z1"]
    n = len(ring)
    k.poly(ring, z1, C["deck"])
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        k.face("paint", [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], None, C["silver"])
    k.poly(ring, z0, C["yellow"], up=False)
    if k.lod:
        return
    us, vs = [p[0] for p in ring], [p[1] for p in ring]
    lo, hi = (min(us), min(vs)), (max(us), max(vs))
    inside = lambda u, v: _in(ring, u, v)
    zc = z0 - 0.022
    for ax in (0, 1):                                                          # joint covers, 2 cm below the panels
        m = max(1, int(round((hi[ax] - lo[ax]) / 1.28)))
        for i in range(1, m):
            c = lo[ax] + (hi[ax] - lo[ax]) * i / m
            o = 1 - ax
            xs = sorted({lo[o], hi[o]} | {p[o] for p in ring})
            for a, b in zip(xs, xs[1:]):
                mid = (c, (a + b) / 2) if ax == 0 else ((a + b) / 2, c)
                if inside(*mid):
                    r = [(c - .015, a), (c + .015, a), (c + .015, b), (c - .015, b)] if ax == 0 else [(a, c - .015), (b, c - .015), (b, c + .015), (a, c + .015)]
                    k.poly(r, zc - 0.002 * ax, mul(C["yellow"], 0.35), up=False)
    for i in range(3):
        for j in range(5):
            u, v = lo[0] + (hi[0] - lo[0]) * (i + .5) / 3, lo[1] + (hi[1] - lo[1]) * (j + .5) / 5
            if q["rail"] and inside(u, v) and (i + j) % 3 == 0:
                k.box(u - .11, u + .11, v - .11, v + .11, z0 - .05, z0, C["black"], skip="t")
    if q["rail"]:
        cx = sum(us[:3]) / 3
        pts = [(p[0] + (0.25 if p[0] < cx else -0.25), p[1] + s) for p, s in zip(ring[:4], (0.25, 0.25, -0.25, -0.25) if ring[0][1] < ring[2][1] else (-0.25, -0.25, 0.25, 0.25))]
        for e, (a, b) in enumerate(zip(pts, pts[1:])):
            for h in (0.45, 0.85):
                k.tube((*a, z1 + h), (*b, z1 + h), 0.018, C["silver"], 4)
            m = max(1, int(round(math.dist(a, b) / 1.6)))
            for i in range(1 if e else 0, m + 1):
                p = (a[0] + (b[0] - a[0]) * i / m, a[1] + (b[1] - a[1]) * i / m)
                k.tube((*p, z1), (*p, z1 + 0.87), 0.02, C["silver"], 4)
    k.tag = "other"


def _in(ring, x, y):
    c = False
    for (a, b), (d, e) in zip(ring, ring[1:] + ring[:1]):
        if (b > y) != (e > y) and x < (d - a) * (y - b) / (e - b) + a:
            c = not c
    return c


def plant(k, z, i, u, v, a, b, h):
    """Roof equipment in a measured box: thin ones are ducts on legs, long ones rows of units on a common duct, the rest one unit."""
    long, wide = max(a, b), min(a, b)
    e = (1, 0) if a > b else (0, 1)
    at = lambda s: (u + e[0] * s, v + e[1] * s)
    if wide <= 1.0 and long >= 2.5:
        r = (long - wide) / 2
        parts.duct(k, [at(-r), at(r)], wide * 0.8, 0.6, z + h - 0.6, deck=z)
        return
    n = max(1, int(round(long / 3.0)))
    p = long / n
    for j in range(n):
        x, y = at(-long / 2 + p * (j + 0.5))
        d = p - (0.7 if n > 1 else 0.0)
        parts.hvac(k, x, y, z, d if a > b else wide, wide if a > b else d, h - 0.12, i * 7 + j)
        if j:
            x, y = at(-long / 2 + p * j)
            q = (0.36, wide * 0.3) if a > b else (wide * 0.3, 0.36)
            k.box(x - q[0], x + q[0], y - q[1], y + q[1], z + h * 0.35, z + h * 0.7, mul(C["metal"], 0.9), skip="ew" if a > b else "ns")


def roof(k):
    k.tag = "roof"
    z = P["roof"]
    k.flat_roof(P["roof_ring"], z, TOP, WALL, over=0.0 if k.lod else 0.05, coping=0.12)
    q = P["penthouse"]
    k.block(q["u0"], q["u1"], q["v0"], q["v1"], 33.2, q["roof"], q["parapet"], SAL, uvm=(3.4, 3.05), deck_col=C["deck"], coping=0.10)
    k.block(3.30, 6.90, -28.90, -22.75, z, 36.0, 36.20, C["cv2_u"], uvm=(3.4, 3.05), deck_col=C["deck"], coping=0.10)
    for a, b in P["screens"]:
        w = Wall(k, a, b, "screen%.0f%.0f" % a)
        w.boxs(0, w.L, z, P["screen"], -0.04, 0.04, C["silver"], skip="b" if not k.lod else "blrt")
        if not k.lod:
            m = int(w.L / 2.4)
            for i in range(1, m):                                              # panel ribs
                w.boxs(w.L * i / m - 0.03, w.L * i / m + 0.03, z, P["screen"] - 0.06, 0.04, 0.075, mul(C["silver"], 0.8), skip="ktb")
    if k.lod:
        return
    for i, m in enumerate(P["units"]):
        plant(k, z, i, *m)
    for i, m in enumerate(P["units_top"]):
        plant(k, P["penthouse"]["roof"], i + 40, *m)
    for u, v in ((-3.0, -33.6), (2.2, -34.0), (12.6, -34.2), (12.4, 2.0), (12.6, 12.0), (1.6, 34.9), (-6.0, 34.8), (-13.4, -9.0)):
        k.tube((u, v, z), (u, v, z + 0.6), 0.07, C["metal"], 6, cap=True)
    k.tag = "core"
    w = Wall(k, (q["u1"], q["v0"]), (q["u1"], q["v1"]), "ph")
    w.boxs(3.0, 4.0, z, z + 2.15, 0.0, 0.05, mul(C["silver"], 0.6), skip="kb")
    parts.louvre(w, 7.5, 11.0, 35.4, 37.4, 9, col=mul(C["silver"], 0.8))
