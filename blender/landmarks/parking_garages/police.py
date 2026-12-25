"""University Police Department (OSM w359599136): the narrow metal-clad building between the South Garage and 7th Street.

    node tools/blender.mjs blender/landmarks/parking_garages/police.py [-- --no-preview | --views a,b | --far]

Outside only. The garage's 7th Street entrance runs through under the upper floors (a floor in structure.json, a gap in the
collision outline). Frame: u toward the street, v along it to the north, heights above the manifest's baseY.
Seen in photos: street side north of the middle, north end, roofs. Guessed: street side south of v = -13, letters.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import build as garages  # noqa: E402
import hall  # noqa: E402
import kit  # noqa: E402
from lib import geo, paths  # noqa: E402

NAME, OSM = "garage_police", "w359599136"
PANEL, TAN, CREAM, TILE, FRAME, ROOF, DARK, POST = "#b4babe", "#d5c0b0", "#ded7c4", "#7e8286", "#d3d7da", "#94584d", "#63372f", "#5f666c"
E, W, S, N = 4.6, -5.68, -41.5, 40.25
DOWN, SLAB, FLAT = -1.2, 3.9, 12.28
RIDGE, EAVE, PITCH = (0.5, 14.3), 5.85, 0.365
DRIVE = (-6.76, -0.76)
PARK = (-13.0, 5.5)
top = lambda u, lift=0.0: RIDGE[1] - PITCH * (u - RIDGE[0]) + lift  # noqa: E731


class Lean(geo.WF):
    """A wall plane that leans outward: k meters per meter of height above z0."""

    def __init__(self, p0, p1, z0, k):
        super().__init__(p0, p1)
        self.z0, self.k = z0, k

    def P(self, s, z, out=0.0):
        return super().P(s, z, out + self.k * (z - self.z0))


def panels(H, wf, s0, s1, z0, z1, holes, zs, step=2.85, color=PANEL):
    H.wall(wf, z0, z1, holes, s0=s0, s1=s1, mat="metal_panel", color=color)
    k = max(1, round((s1 - s0) / step))
    H.score(wf, z=[z for z in zs if z0 < z < z1], s=[s0 + (s1 - s0) * i / k for i in range(k + 1)], z0=z0, z1=z1, s0=s0, s1=s1, color=color, holes=holes, mat="metal_panel", dark=0.45, w=0.018)


def base(H, wf, s0, s1, z1=SLAB, blocks=True):
    """Grey tile, a strip of glass blocks, tan render above."""
    m = H.m
    strip = (s0 + 0.12, s1 - 0.12, 1.88, 2.72)
    H.wall(wf, DOWN, z1, [strip] if blocks else (), s0=s0, s1=s1, bands=[(1.8, TILE, "tile")], color=TAN)
    if blocks:
        glassblocks(H, wf, strip)
    if not H.lod:
        m.c("#6f7377").wbox(wf, s0, s1, 0, 0.03, 1.76, 1.81, "metal", skip="KLR")


def glassblocks(H, wf, h):
    a, b, c, d = h
    m = H.m
    o = -0.02 if H.lod else -0.09
    m.c("#c3cec8").poly([wf.P(a, c, o), wf.P(b, c, o), wf.P(b, d, o), wf.P(a, d, o)], "translucent_block", wf.n3())
    if H.lod:
        return
    H.reveal(wf, h, 0.09, TAN)
    m.c("#e3e5e3")
    k = max(1, round((b - a) / 2.4))
    for i in range(k + 1):
        x = a + (b - a) * i / k
        H.bar(wf, max(a, x - 0.035), min(b, x + 0.035), c, d, -0.09, 0.0, "KTB")
    H.bar(wf, a, b, c, c + 0.04, -0.09, 0.0, "KBLR")
    H.bar(wf, a, b, d - 0.04, d, -0.09, 0.0, "KTLR")


def build(lod):
    entry = hall.entry_of(OSM)
    fr = kit.frame_of(entry)
    H = hall.Hall(NAME + ("_lod1" if lod else ""), lod, TAN, foot=(-0.3, 0.9, 0.75))
    m = H.m
    H.covers = [(W - 0.1, E, PARK[0], PARK[1], SLAB, 0.62), (W - 0.1, E - 1.4, PARK[0], PARK[1], SLAB, 0.35), (2.0, E, 37.6, N, SLAB, 0.5), (3.2, 5.0, 6.2, 12.8, 3.6, 0.45), (E - 0.1, EAVE, -31.4, N + 0.3, 12.5, 0.45)]
    wf = geo.WF((E, S), (E, N))
    at = lambda v: v - S                                        # noqa: E731
    LV = (5.1, 7.6), (9.2, 11.7)
    HEAD = 12.52                                                # walls end under the soffit

    # south block: closed cream walls with score lines
    zs = [0.0, 1.95, 3.9, 5.85, 7.8, 9.75, 11.7, 13.65]
    for p, q in (((W, S), (E, S)), ((E, S), (E, -31.5)), ((E, -31.5), (W, -31.5))):
        w = geo.WF(p, q)
        lo = FLAT - 0.1 if q[1] == p[1] and p[1] > S else DOWN
        H.wall(w, lo, 16.05, color=CREAM)
        H.score(w, z=[z for z in zs if z > lo], s=[w.L * i / 3 for i in (1, 2)], z0=max(lo, 0), z1=16.0, color=CREAM, dark=0.6)
    m.c("#4c4f55")
    kit.letters(m, "UNIVERSITY POLICE", geo.WF((W, S), (E, S)), 5.14, 10.55, 0.78, "metal", depth=0.06)

    # upper floors in metal with long dark window strips
    a, b = at(-31.5), at(5.67)
    h = [H.ribbon(wf, a + 1.0, b - 1.4, c, c + 1.6, group=5.8, panes=6, depth=0.09, frame=FRAME, post=0.12, color=PANEL) for c in (5.4, 9.6)]
    panels(H, wf, a, b, SLAB, HEAD, h, (4.75, 5.4, 7.0, 8.4, 9.6, 11.2, 11.85))
    m.c("#8d9296").wbox(wf, a, b, 0, 0.04, SLAB - 0.02, SLAB + 0.1, "metal", skip="K")
    base(H, wf, a, at(PARK[0]))

    # open ground floor with the way into the garage
    m.c("#a9a49a").poly([(W, PARK[0], SLAB), (E, PARK[0], SLAB), (E, PARK[1], SLAB), (W, PARK[1], SLAB)], "concrete", (0, 0, -1))
    H.wall(geo.WF((E, PARK[0]), (W, PARK[0])), DOWN, SLAB, bands=[(1.8, TILE, "tile")])
    H.wall(geo.WF((W, PARK[1]), (E, PARK[1])), DOWN, SLAB, bands=[(1.8, TILE, "tile")])
    back = geo.WF((W + 0.28, PARK[0]), (W + 0.28, PARK[1]))
    gap = (DRIVE[0] - PARK[0], DRIVE[1] - PARK[0], DOWN, 3.45)
    H.wall(back, DOWN, SLAB, [gap], bands=[(1.8, TILE, "tile")])
    m.c(TAN)
    for s, sg in ((gap[0], 1), (gap[1], -1)):
        m.poly([back.P(s, DOWN), back.P(s, DOWN, -0.28), back.P(s, 3.45, -0.28), back.P(s, 3.45)], "stucco", geo.mul(back.d3(), sg))
    m.poly([back.P(gap[0], 3.45), back.P(gap[1], 3.45), back.P(gap[1], 3.45, -0.28), back.P(gap[0], 3.45, -0.28)], "stucco", (0, 0, -1))
    st = kit.Structure(OSM, fr, entry["baseY"])
    m.c("#6f6e6a")
    x = E + 0.35
    for v0, v1, zw in ((PARK[0], DRIVE[0], 0.0), (*DRIVE, 0.12), (DRIVE[1], PARK[1], 0.0)):
        m.poly([(W, v0, zw), (x, v0, 0.0), (x, v1, 0.0), (W, v1, zw)], "concrete", (0, 0, 1))
        m.poly([(x, v0, -0.6), (x, v1, -0.6), (x, v1, 0.0), (x, v0, 0.0)], "concrete", (1, 0, 0))
        if zw:
            for v, sg in ((v0, -1), (v1, 1)):
                m.poly([(W, v, 0.0), (x, v, 0.0), (W, v, zw)], "concrete", (0, sg, 0))
            st.floor("way into the South Garage", (W, x, v0, v1), slope=((W, (v0 + v1) / 2), zw, (x, (v0 + v1) / 2), 0.0))
        else:
            st.floor("under the building %d" % (1 if v0 < -9 else 2), (W, x, v0, v1), 0.0)
    cols = [(E - 0.3, v) for v in (-12.7, -7.15, -0.38, 5.2)]
    for u, v in cols:
        m.c("#b9b3a8").box(u - 0.27, u + 0.27, v - 0.27, v + 0.27, -0.7, SLAB, "concrete", skip="TB")
    pegs = [(E + 0.1, -7.75), (E + 0.1, 0.2), (W + 0.75, -7.15), (W + 0.75, -0.4), (E + 0.1, 2.4), (E + 0.1, -10.0)]
    if not lod:
        for u, v in pegs:
            m.c("#d9a52b").cyl((u, v, -0.4), (u, v, 1.05), 0.08, "metal", n=10, caps=True)
        for v in (-10, -5.6, -1.9, 2.6):
            for u in (-3.4, 1.6):
                m.c("#c9cac6").box(u - 0.08, u + 0.08, v - 0.7, v + 0.7, SLAB - 0.09, SLAB, "metal", skip="TB")
                m.poly([(u - 0.07, v - 0.68, SLAB - 0.092), (u + 0.07, v - 0.68, SLAB - 0.092), (u + 0.07, v + 0.68, SLAB - 0.092), (u - 0.07, v + 0.68, SLAB - 0.092)], "lamp", (0, 0, -1))
        m.c("#e8c33a").box(E - 0.12, E - 0.02, DRIVE[0] + 0.6, DRIVE[1] - 0.6, 2.62, 2.8, "metal")
        for v in (DRIVE[0] + 1.2, DRIVE[1] - 1.2):
            m.c("#55585a").cyl((E - 0.07, v, 2.8), (E - 0.07, v, SLAB), 0.015, "metal", n=5)
        m.c("#3f444a")
        kit.letters(m, "SOUTH GARAGE", wf, at(-3.76), 4.12, 0.5, "metal", depth=0.05)

    # the glazed bay that leans outward over the entrance
    B0, B1, zb, zt, k = 5.67, 13.36, 3.6, 12.36, 2.05 / 8.76
    lean = Lean((E + 0.35, B0), (E + 0.35, B1), zb, k)
    h = [(0.75, lean.L - 0.75, 5.15, 7.75), (0.75, lean.L - 0.75, 8.95, 11.6)]
    for q in h:
        H.window(lean, q, cols=5, rows=(0.85, 1.72), depth=0.09, frame=FRAME, color=PANEL, sill=0, mat="metal_panel")
    panels(H, lean, 0, lean.L, zb, zt, h, (5.15, 7.75, 8.35, 8.95, 11.6))
    m.c(PANEL)
    ub, ut = E + 0.35, E + 0.35 + k * (zt - zb)
    for v, sg in ((B0, -1), (B1, 1)):
        m.c(PANEL).poly([(E, v, zb), (ub, v, zb), (ut, v, zt), (E, v, zt)], "metal_panel", (0, sg, 0))
        m.poly([(RIDGE[0], v, top(RIDGE[0]) - 0.3), (E, v, HEAD), (E, v, zt), (ut, v, zt), (ut, v, top(ut, 0.72)), (RIDGE[0], v, top(RIDGE[0], 0.72))], "metal_panel", (0, sg, 0))
        if not lod:
            for z in (5.15, 7.75, 8.35, 8.95, 11.6):
                m.c("#5f6569").poly([(E, v + sg * 0.006, z - 0.01), (ub + k * (z - zb), v + sg * 0.006, z - 0.01), (ub + k * (z - zb), v + sg * 0.006, z + 0.01), (E, v + sg * 0.006, z + 0.01)], "metal_panel", (0, sg, 0))
    m.c("#8a8f92").poly([(E - 1.35, B0, zb), (ub, B0, zb), (ub, B1, zb), (E - 1.35, B1, zb)], "metal_panel", (0, 0, -1))
    s0, s1 = at(B0), at(B1)
    r = (at(6.3), at(12.7), DOWN, zb)
    H.wall(wf, DOWN, zb, [r], s0=at(PARK[1]), s1=s1, bands=[(1.8, TILE, "tile")])
    iw = wf.shifted(-1.3)
    door = H.door(iw, at(9.58), 3.6, 0.0, 2.45, leaves=4, frame="#dcdedd", depth=0.05, name="lobby")
    lou = (at(9.58) - 1.8, at(9.58) + 1.8, 2.62, 3.4)
    H.louver(iw, lou, pitch=0.1, depth=0.1, color="#9a9ea0", back="#2b2d2e")
    H.wall(iw, DOWN, zb, [door, lou], s0=r[0], s1=r[1])
    m.c(TAN)
    for s, sg in ((r[0], 1), (r[1], -1)):
        m.poly([iw.P(s, DOWN), wf.P(s, DOWN), wf.P(s, zb), iw.P(s, zb)], "stucco", geo.mul(wf.d3(), sg))
    if not lod:
        for s in (at(7.4), at(11.7)):
            m.c("#fff1d6").poly([wf.P(s - 0.2, zb - 0.01, -0.75), wf.P(s + 0.2, zb - 0.01, -0.75), wf.P(s + 0.2, zb - 0.01, -0.35), wf.P(s - 0.2, zb - 0.01, -0.35)], "lamp", (0, 0, -1))
        m.c("#3a4a66")
        kit.letters(m, "UNIVERSITY POLICE", lean, lean.L / 2, 4.2, 0.52, "metal", depth=0.05)

    # tan piece with glass-block strips on all three floors
    a, b = at(13.36), at(27.5)
    base(H, wf, a, b)
    h = [(a + 0.3, b - 0.3, 5.9, 6.75), (a + 0.3, b - 0.3, 10.1, 10.95)]
    for q in h:
        glassblocks(H, wf, q)
    H.wall(wf, SLAB, HEAD, h, s0=a, s1=b, color=TAN)
    H.score(wf, z=(4.2, 8.4), s=(a + 4.7, a + 9.4), z0=SLAB, z1=HEAD, s0=a, s1=b, holes=h, dark=0.6)

    # metal piece with windows on three floors
    a, b = at(27.5), at(35.7)
    h = [(a + 0.8, b - 1.1, *z) for z in ((0.95, 3.2), *LV)]
    for i, q in enumerate(h):
        H.window(wf, q, cols=4, rows=(0.74, 1.49) if i == 0 else (0.62, 1.25, 1.87), depth=0.09, frame=FRAME, color=PANEL, sill=0, mat="metal_panel")
    panels(H, wf, a, b, DOWN, HEAD, h, (0.95, 3.2, 4.3, 5.1, 7.6, 8.4, 9.2, 11.7), step=4.1)

    # north corner: window box over a post, tan end wall
    a, b = at(35.7), at(N)
    h = [(at(36.95), b - 0.04, *z) for z in LV]
    g = [(0.04, 2.3, *z) for z in LV]
    nw = geo.WF((E, N), (W, N))
    for q in h:
        H.window(wf, q, cols=2, rows=(0.62, 1.25, 1.87), depth=0.09, frame=FRAME, color=PANEL, sill=0, mat="metal_panel")
    for q in g:
        H.window(nw, q, cols=1, rows=(0.62, 1.25, 1.87), depth=0.09, frame=FRAME, color=PANEL, sill=0, mat="metal_panel")
    panels(H, wf, a, b, SLAB, HEAD, h, (4.4, 5.1, 7.6, 8.4, 9.2, 11.7), step=9)
    H.score(wf, s=(at(36.9),), z0=SLAB, z1=HEAD, color=PANEL, mat="metal_panel", dark=0.45, w=0.018)
    panels(H, nw, 0, 2.4, SLAB, HEAD, g, (4.4, 5.1, 7.6, 8.4, 9.2, 11.7), step=9)
    m.c(PANEL).poly([(E, N, HEAD), (E, N, top(E) - 0.05), (1.6, N, top(1.6) - 0.05), (1.6, N, HEAD)], "metal_panel", (0, 1, 0))
    m.c("#a5a19a").poly([(2.1, 37.7, SLAB), (E, 37.7, SLAB), (E, N, SLAB), (2.1, N, SLAB)], "stucco", (0, 0, -1))
    base(H, wf, a, at(37.7))
    base(H, geo.WF((E, 37.7), (2.1, 37.7)), 0, 2.5)
    dw = geo.WF((2.1, 37.7), (2.1, N))
    d = H.door(dw, 1.3, 1.05, 0.05, 2.15, leaves=1, solid=True, frame="#8d9092", depth=0.08, name="north service")
    H.wall(dw, DOWN, SLAB, [d])
    H.wall(nw, DOWN, SLAB, s0=2.5, s1=nw.L)
    H.wall(nw, SLAB, HEAD, s0=2.4, s1=nw.L)
    H.wall(nw, HEAD, 16.12, s0=3.0, s1=nw.L)
    H.score(nw, z=(2.0, 3.9, 5.9, 7.9, 9.9, 11.9, 13.9), s=(2.42, 5.8), z0=0.0, z1=16.0, s0=2.42, s1=nw.L, dark=0.6)
    m.c("#cdb8a8").cyl((E - 0.3, N - 0.3, -0.6), (E - 0.3, N - 0.3, SLAB), 0.24, "stucco", n=14)
    H.wall_lamp(dw, 2.3, 2.9)
    # side of the building against the garage, with the drive's opening, and the taller blocks above the roof
    gw = geo.WF((W, N), (W, S))
    H.wall(gw, DOWN, FLAT + 0.3, [(N - DRIVE[1], N - DRIVE[0], DOWN, 3.45)])
    H.wall(gw, FLAT + 0.3, 16.12, s0=0, s1=N - 32.4)
    H.wall(gw, FLAT + 0.3, 16.05, s0=N + 31.5, s1=gw.L, color=CREAM)
    H.wall(geo.WF((1.6, 32.4), (1.6, N)), FLAT, 16.12)
    H.wall(geo.WF((W, 32.4), (1.6, 32.4)), FLAT, 16.12)

    roofs(H)
    for v in (-31.2, 5.45, 13.55, 27.5, 35.7):
        H.pipe(wf, at(v), -0.2, 12.3, POST, r=0.06, out=0.1)
    for v in (-13.4, 27.0, 36.2):
        H.wall_lamp(wf, at(v), 3.4)
    box = lambda u0, u1, a, b: [(u0, a), (u1, a), (u1, b), (u0, b)]  # noqa: E731
    rings = [box(W, E, S, PARK[0]),
             [(W, PARK[1]), (E, PARK[1]), (E, 6.3), (3.3, 6.3), (3.3, 12.7), (E, 12.7), (E, 37.7), (2.1, 37.7), (2.1, N), (W, N)],
             box(W, W + 0.28, PARK[0], DRIVE[0]), box(W, W + 0.28, DRIVE[1], PARK[1])]
    rings += [box(u - 0.27, u + 0.27, v - 0.27, v + 0.27) for u, v in cols] + [box(u - 0.09, u + 0.09, v - 0.09, v + 0.09) for u, v in pegs] + [box(E - 0.52, E - 0.08, N - 0.52, N - 0.08)]
    return H, fr, entry, rings, st


def roofs(H):
    m, lod = H.m, H.lod
    U0 = RIDGE[0]

    def plane(u0, u1, v0, v1, lift, ribs=0.5):
        n = (PITCH, 0, 1)
        q = lambda u, v, d=0.0: (u, v, top(u, lift) + d)            # noqa: E731
        m.c(ROOF).poly([q(u0, v0), q(u1, v0), q(u1, v1), q(u0, v1)], "metal_roof", n)
        m.c("#5a322c").poly([q(u0, v0, -0.26), q(u1, v0, -0.26), q(u1, v1, -0.26), q(u0, v1, -0.26)], "metal_roof", (0, 0, -1))
        m.c(DARK)
        for v, s in ((v0, -1), (v1, 1)):
            m.poly([q(u0, v, -0.26), q(u1, v, -0.26), q(u1, v), q(u0, v)], "metal_roof", (0, s, 0))
        m.box(u1, u1 + 0.14, v0, v1, top(u1, lift) - 0.32, top(u1, lift) + 0.01, "metal_roof", skip="W" if lod else "")
        if lod:
            return
        k = round((v1 - v0) / ribs)
        m.c(ROOF)
        for i in range(k + 1):
            v = v0 + (v1 - v0) * i / k
            for s in (-1, 1):
                m.poly([q(u0, v + s * 0.018), q(u1, v + s * 0.018), q(u1, v, 0.05), q(u0, v, 0.05)], "metal_roof", (0, s, 0.4))

    plane(U0, EAVE, -31.5, 5.0, 0)
    plane(U0, 7.85, 5.0, 14.0, 0.72)
    plane(U0, EAVE, 14.0, 32.4, 0)
    plane(1.6, EAVE, 32.4, N + 0.35, 0)
    m.c("#a9aeb1")
    m.poly([(U0, -31.5, FLAT - 0.05), (U0, 32.4, FLAT - 0.05), (U0, 32.4, top(U0)), (U0, -31.5, top(U0))], "metal_panel", (-1, 0, 0))
    m.poly([(U0 - 0.02, 5.0, top(U0) - 0.02), (U0 - 0.02, 14.0, top(U0) - 0.02), (U0 - 0.02, 14.0, top(U0, 0.72)), (U0 - 0.02, 5.0, top(U0, 0.72))], "metal_panel", (-1, 0, 0))
    if not lod:                                                     # struts from the wall to the eave
        m.c(DARK)
        for v in (-31.0, -24.5, -18, -11.5, -5, 1.2, 15.2, 21.4, 27.5, 35.7, 40.0):
            m.cyl((E, v, 11.25), (EAVE - 0.05, v, top(EAVE) - 0.3), 0.045, "metal", n=6)
    H.roof([(W, -31.5), (U0, -31.5), (U0, 32.4), (W, 32.4)], FLAT, "#c3c4bf")
    m.c("#c9cbc9").box(W, W + 0.25, -31.5, 32.4, FLAT, FLAT + 0.45, "metal", skip="B")
    for r, z in (([(W, S), (E, S), (E, -31.5), (W, -31.5)], 16.05), ([(W, 32.4), (1.6, 32.4), (1.6, N), (W, N)], 16.12)):
        H.roof(hall.offset(r, -0.28), z - 0.25, "#aeb0a9")
        H.coping(r, z - 0.12, z + 0.06, z - 0.25, out=0.05, inn=0.28, color="#c4bfb2")
    for u, v, w, d, h, k in ((-2.4, 25.0, 3.6, 3.4, 1.9, "box"), (-2.6, 18.6, 1.7, 3.0, 1.5, "box"), (-2.2, 7.9, 2.4, 2.2, 1.5, "box"), (-3.0, 30, 0.9, 3.8, 0.7, "duct"), (-2.2, 10.6, 0.8, 3.0, 0.6, "duct"),
                             (-1.6, -28, 1.2, 1.8, 0.9, "box"), (-2.4, 4.0, 0.3, 0.3, 0.7, "vent"), (-1.8, -9.5, 0.3, 0.3, 0.6, "vent"), (-1.6, -31.0, 0.3, 0.3, 0.6, "vent")):
        H.unit(u, v, FLAT, w, d, h, "#b6b8b4", k)
    for u, v in ((-2.2, -34.6), (1.6, -39.2)):
        H.unit(u, v, 15.8, 2.2, 1.6, 0.9)
    if lod:
        return
    m.c("#c3c6c7")
    for u, v, h in ((-1.2, 12.4, 6.2), (-1.2, 15.4, 5.4)):          # radio masts
        m.cyl((u, v, FLAT), (u, v, FLAT + 4.0), 0.045, "metal", n=6)
        m.cyl((u, v, FLAT + 4.0), (u, v, FLAT + h), 0.03, "metal", n=6)
        m.box(u - 0.06, u + 0.06, v - 0.08, v + 0.08, FLAT + 3.93, FLAT + 4.07, "metal")
    m.cyl((-1.2, 11.7, FLAT + 4.0), (-1.2, 16.1, FLAT + 4.0), 0.03, "metal", n=5)
    for v, a, b in ((11.8, 3.2, 6.6), (12.9, 3.6, 5.8), (14.2, 3.4, 5.2), (16.0, 3.0, 5.9)):
        m.cyl((-1.2, v, FLAT + a), (-1.2, v, FLAT + b), 0.022, "metal", n=5)
        m.box(-1.24, -1.16, v - 0.05, v + 0.05, FLAT + 3.95, FLAT + 4.05, "metal")
    m.cyl((-3.4, 36.0, 15.87), (-3.4, 36.0, 19.6), 0.04, "metal", n=6)
    m.cyl((-3.4, 35.1, 18.9), (-3.4, 36.9, 18.9), 0.025, "metal", n=5)


VIEWS = {
    "north_corner": (15, 50, 1.4, 2, 34, 5.2, 24, 60, 40),
    "seventh_south": (19, -34, 1.6, 6, 8, 6.0, 26, 110, 38),
    "entrance": (18, 2, 1.6, 5, 9.5, 5.0, 24, 100, 45),
    "drive": (13, -8, 1.6, -5, -2.6, 1.9, 24, 110, 45),
    "south_end": (12, -62, 1.5, 0, -40, 7.5, 28, 160, 40),
    "air": (55, -45, 38, 0, 0, 5, 34, 110, 45),
}


def main():
    args = paths.script_args()
    r = hall.finish("parking_garages/police.py", HERE, NAME, OSM, "police", build, VIEWS, args, glass="#22303c")
    kit.write_json(HERE, "override.json", garages.merged("override.json", OSM, r["override"]))
    kit.write_json(HERE, "structure.json", garages.merged("structure.json", OSM, r["structure"]))
    kit.write_json(HERE, "dims.json", garages.merged("dims.json", NAME, r["dims"]))


if __name__ == "__main__":
    main()
