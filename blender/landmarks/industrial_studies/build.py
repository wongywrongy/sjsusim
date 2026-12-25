"""Industrial Studies Building (OSM w25774737): two storeys in beige render round two yards, one low wing between them.

    node tools/blender.mjs blender/landmarks/industrial_studies/build.py [-- --no-preview | --views a,b | --far]

Frame: u toward bearing 59, v toward bearing 329 (San Fernando Street), heights above the manifest's baseY.
Seen in photos: San Fernando side, north-east corner with the porch, roofs. Guessed: south side, wing ends, yard walls.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), os.path.abspath(os.path.join(HERE, "..", "parking_garages"))):
    if p not in sys.path:
        sys.path.insert(0, p)

import hall  # noqa: E402
import kit  # noqa: E402
from lib import geo, paths  # noqa: E402

NAME, OSM = "industrial_studies", "w25774737"
WALL, TRIM, BASE, YARD, FRAME, ROOF = "#bbafa0", "#c9beae", "#8c6250", "#b5a192", "#c9c6bd", "#88877c"
DOWN, DECK, TOP, LOW = -2.2, 8.28, 8.5, 4.9
UP, DN = (5.2, 7.0), (1.3, 3.1)
BANDS = [(1.3, BASE)]
KW = {"cols": 4, "rows": (0.5, 1.36), "depth": 0.2, "frame": FRAME}


def facade(H, p, q, holes, bands=BANDS, z1=DECK, floor=3.95, joints=(), color=WALL, z0=DOWN):
    wf = geo.WF(p, q)
    H.wall(wf, z0, z1, holes, bands=bands, color=color)
    H.score(wf, z=[z for z in (floor,) if z], s=joints, z0=1.3, z1=z1, holes=holes, color=color)
    return wf


def windows(H, wf, holes, **kw):
    for h in holes:
        H.window(wf, h, **dict(KW, **kw))


def build(lod):
    entry = hall.entry_of(OSM)
    fr = kit.frame_of(entry)
    H = hall.Hall(NAME + ("_lod1" if lod else ""), lod, WALL, foot=(-0.3, 1.3, 0.72))
    m = H.m
    NE, NW = (25.95, 53.02), (-35.66, 53.13)
    NW2, YN = (-35.6, 25.2), (1.03, 25.14)
    YS, SW2 = (1.16, -35.63), (-35.48, -35.56)
    SW, S1, S2, S3 = (-35.44, -55.05), (19.48, -55.13), (19.5, -56.59), (26.19, -56.6)
    E1, E2, E3, E4 = (26.16, -48.05), (29.07, -48.06), (28.9, 37.72), (25.98, 37.72)
    ring = [NE, NW, NW2, YN, YS, SW2, SW, S1, S2, S3, E1, E2, E3, E4]
    H.covers = [(25.9, 30.0, 37.6, 41.6, 2.9, 0.5), (-31.6, -1.9, 6.9, 11.0, 3.3, 0.55), (25.9, 28.0, -53.8, -50.8, 2.75, 0.4)]

    # San Fernando Street: fourteen bays; Ninth Street: nineteen
    wf = geo.WF(NE, NW)
    h = H.row(wf, 2.2, 4.4, 14, 3.6, (DN, UP))
    windows(H, facade(H, NE, NW, h, joints=[4.4 * i for i in range(1, 14)]), h)
    for s in (0.35, 30.8, 61.2):
        H.pipe(wf, s, -0.3, 8.3, TRIM)
    h = H.row(None, 3.3, 4.4, 19, 3.6, (DN, UP))
    wf = facade(H, E2, E3, h, joints=[1.1 + 4.4 * i for i in range(20)])
    windows(H, wf, h)
    for s in (0.35, 27.5, 54.0):
        H.pipe(wf, s, 0.0, 8.3, TRIM)

    # north-east corner: blank end wall, porch with a double door and a tall louver above its roof
    wf = geo.WF(E4, NE)
    lou = (0.35, 3.15, 3.5, 7.9)
    facade(H, E4, NE, [lou], joints=(3.8, 7.6, 11.4))
    H.louver(wf, lou, pitch=0.16, depth=0.16, color="#6f6c64", back="#33322f")
    wf = geo.WF(E3, E4)
    d = H.door(wf, 1.5, 1.9, 0.05, 2.45, name="porch", frame="#8a8880", transom=0.35)
    facade(H, E3, E4, [d])
    m.c(TRIM).box(25.98, 29.95, 37.72, 41.6, 2.9, 3.18, "stucco", skip="WS")
    if not lod:
        m.c("#8f8d86").box(25.98, 30.0, 37.72, 41.65, 3.18, 3.22, "metal", skip="B")
        H.wall_lamp(wf, 0.35, 2.25)
    m.c("#8a8880").box(29.62, 29.76, 41.24, 41.38, -0.6, 2.9, "metal", skip="TB")

    # south-east block with the second double door
    wf = geo.WF(S3, E1)
    h = [(6.0, 8.0, *UP), (6.0, 8.0, *DN), (0.9, 2.9, *UP), (0.9, 2.9, *DN)]
    d = H.door(wf, 4.3, 1.9, 0.05, 2.45, name="tenth_street", frame="#8a8880", transom=0.35)
    facade(H, S3, E1, h + [d])
    windows(H, wf, h, cols=2)
    m.c(TRIM).wbox(wf, 2.9, 5.7, 0.0, 1.5, 2.75, 2.93, "stucco", skip="K")
    H.wall_lamp(wf, 3.05, 2.3)
    facade(H, E1, E2, [])
    facade(H, S1, S2, [])
    h = H.row(None, 3.35, 4.4, 1, 3.6, (DN, UP))
    windows(H, facade(H, S2, S3, h), h)
    h = H.row(None, 3.1, 4.4, 12, 3.6, (DN, UP))
    wf = facade(H, SW, S1, h, joints=[0.9 + 4.4 * i for i in range(13)])
    windows(H, wf, h)
    for s in (0.35, 27.3):
        H.pipe(wf, s, 0.0, 8.3, TRIM)

    # ends of the wings toward the paseo
    h = H.row(None, 3.0, 4.4, 6, 3.6, (DN, UP))
    windows(H, facade(H, NW, NW2, h, joints=[0.8 + 4.4 * i for i in range(7)]), h)
    h = H.row(None, 2.95, 4.4, 4, 3.6, (DN, UP))
    del h[4]
    wf = geo.WF(SW2, SW)
    d = H.door(wf, 11.75, 1.9, -0.05, 2.45, name="south_wing", frame="#8a8880", transom=0.35)
    facade(H, SW2, SW, h + [d], joints=[0.75 + 4.4 * i for i in range(5)])
    windows(H, wf, h)
    m.c(TRIM).wbox(wf, 10.3, 13.2, 0.0, 1.2, 2.65, 2.8, "stucco", skip="K")

    # north yard
    yard = [(1.0, YARD)]
    h = H.row(None, 3.0, 4.4, 8, 3.2, ((1.4, 3.1), UP))
    del h[12]
    wf = geo.WF(NW2, YN)
    roll = (25.0 + 2.9, 25.0 + 5.9, -0.3, 3.2)
    h = [q for q in h if not (q[2] < 2 and q[0] < roll[1] + 0.2 and q[1] > roll[0] - 0.2)]
    facade(H, NW2, YN, h + [roll], bands=yard)
    windows(H, wf, h, cols=3)
    shutter(H, wf, roll)
    h = [q for q in H.row(None, 2.6, 4.4, 4, 3.2, ((1.4, 3.1), UP))]
    d = H.door(geo.WF(YN, (1.07, 6.96)), 12.9 - 2.15, 1.0, -0.05, 2.15, leaves=1, solid=True, frame="#7c7a70")
    h = [q for q in h if not (q[2] < 2 and q[0] < 11.4 and q[1] > 10.1)]
    wf = facade(H, YN, (1.07, 6.96), h + [d], bands=yard)
    windows(H, wf, h, cols=3)
    # above the low wing, then the south yard
    h = [(a, b, 5.9, 7.1) for a, b in ((2.0, 4.6), (7.0, 9.6), (12.0, 14.6), (17.0, 19.6))]
    wf = facade(H, (1.07, 6.96), (1.12, -15.7), h, bands=(), floor=0, z0=3.8)
    windows(H, wf, h, cols=3, rows=(0.4,))
    h = H.row(None, 3.4, 4.4, 4, 3.2, ((1.4, 3.1), UP))
    wf = geo.WF((1.12, -15.7), YS)
    d = H.door(wf, 16.6 + 2.2, 1.0, -0.1, 2.15, leaves=1, solid=True, frame="#7c7a70")
    facade(H, (1.12, -15.7), YS, h + [d], bands=yard)
    windows(H, wf, h, cols=3)
    h = H.row(None, 3.0, 4.4, 8, 3.2, ((1.4, 3.1), UP))
    wf = facade(H, YS, SW2, h, bands=yard, joints=())
    windows(H, wf, h, cols=3)

    # low wing: flat roof at 4.9, its north strip sloping to 4.0, a red-brown lean-to in front
    A, B, C, D = (1.07, 6.96), (-35.57, 6.99), (-35.52, -15.64), (1.12, -15.7)
    wf = facade(H, A, B, [], bands=yard, z1=3.95, floor=0)
    wf = geo.WF(B, C)
    roll = (13.0, 17.0, -0.9, 3.0)
    h = [(1.6, 5.2, 1.6, 2.9), (7.2, 10.8, 1.6, 2.9), (18.4, 21.6, 1.6, 2.9)]
    zt = [(0.0, 3.95), (6.0, LOW), (wf.L, LOW)]
    H.wall(wf, DOWN, 3.95, h + [roll], bands=BANDS)
    m.c(WALL).poly([wf.P(0, 3.95), wf.P(wf.L, 3.95), wf.P(wf.L, LOW), wf.P(6.0, LOW)], "stucco", wf.n3())
    windows(H, wf, h, rows=(0.45,))
    shutter(H, wf, roll)
    del zt
    wf = geo.WF(C, D)
    h = H.row(None, 3.6, 4.4, 8, 3.2, ((2.3, 3.7),))
    d = [H.door(wf, 27.8, 1.8, -0.1, 2.2, solid=True, frame="#7c7a70")]
    h = [q for q in h if not (q[0] < 29.0 and q[1] > 26.6)]
    facade(H, C, D, h + d, bands=yard, z1=LOW, floor=0)
    windows(H, wf, h, cols=3, rows=(0.4,))
    H.roof([(-35.53, -15.64), (1.12, -15.7), (1.09, 0.95), (-35.55, 0.98)], LOW - 0.02, ROOF)
    m.c(ROOF).poly([(-35.55, 0.98, LOW - 0.02), (1.09, 0.95, LOW - 0.02), (1.07, 6.96, 3.95), (-35.57, 6.99, 3.95)], "gravel", (0, 0.2, 1))
    m.c(TRIM)
    for p, q, z in ((C, D, LOW), ((-35.55, 0.98), C, LOW)):
        w = geo.WF(p, q)
        m.wbox(w, 0, w.L, -0.25, 0.05, z - 0.12, z + 0.1, "metal", skip="")
    w = geo.WF(A, B)
    m.wbox(w, 0, w.L, 0.0, 0.12, 3.82, 3.97, "metal", skip="K")
    if not lod:
        m.c("#6e4238")
        for i in range(1, 60):
            u = -31.5 + i * 0.5
            if u < -2.05:
                m.box(u - 0.015, u + 0.015, 7.0, 11.0, 2.72, 2.76, "metal", skip="WESNTB")
    lean(H)

    # roof, coping, plant
    H.roof(hall.offset(ring, -0.28), DECK, ROOF)
    H.coping(ring, 8.2, TOP, DECK, out=0.08, inn=0.28, color="#d3cbbb")
    m.c("#cfc8b8").box(1.3, 28.6, 13.1, 13.4, DECK, DECK + 0.2, "metal", skip="B")
    m.c(WALL).box(6, 13, -48.5, -36, DECK, DECK + 1.0, "stucco", skip="BT")
    H.roof([(6, -48.5), (13, -48.5), (13, -36), (6, -36)], DECK + 1.0, ROOF)
    U = lambda u, v, w=1.4, d=1.1, h=0.9, k="box", z=DECK, c="#a9aaa4": H.unit(u, v, z, w, d, h, c, k)  # noqa: E731
    for a in ((-1, 43, 1.3, 2.4, 1.2), (9.1, 24.6, 3.6, 2.2, 1.3), (8.2, 42, 1.9, 1.1, 0.9), (17.7, 19.8, 2.2, 1.2, 1.0), (11.3, 6.7, 1.2, 2.8, 1.2), (1.4, 9, 1.4, 1.6, 0.9),
              (1.4, 0.2, 1.5, 1.6, 0.8), (22.6, -17, 2.4, 2.6, 1.5), (24, -22.5, 1.4, 2.6, 1.2), (11.4, -6.2, 1.1, 1.8, 1.0), (22, 33.8, 1.8, 1.4, 1.0), (-14, -42.4, 2.4, 0.8, 0.7), (-18.5, -45.5, 1.0, 2.2, 1.0), (-0.5, 51.6, 2.2, 1.4, 0.8)):
        U(*a)
    for a in ((-28, 34.5, 1.2, 10, 0.7), (-31.5, 30, 7, 1.0, 0.7), (-33.5, 47, 3.2, 0.5, 0.45), (-33.5, 48.4, 3.2, 0.5, 0.45), (9.5, -34.6, 9.5, 0.9, 0.8), (-23.8, 43, 0.8, 4.0, 0.5), (22.3, 41.6, 3.4, 0.5, 0.4), (23, 51, 0.6, 3.4, 0.4), (6.3, 51, 0.7, 4.0, 0.6)):
        U(*a, "duct")
    for a in ((-5.5, 45.6), (-8.2, 37.2), (-10.5, 44.6), (-12.5, 31.5), (-18, 31.6), (-10, 28), (1.5, 33), (13.8, 33.2), (16, 31.8), (20, 13.8), (12.5, 14.3), (4.8, 11.6), (5, -6), (1.8, -6), (12.6, -29.6), (20, -42.4), (22.8, -47.6), (3, -41), (-24.4, -37.5),
              (0, -38), (-20, -41.3), (18.4, -53.2), (8.6, -53.4), (-35, -51.2), (26, -41.6)):
        U(a[0], a[1], 0.35, 0.35, 0.8, "vent")
    for u, v in ((-28.9, -2.4), (-24.3, -2.4), (-20.6, -2.4), (-28, -8.3), (-22.4, -8.3), (-17.8, -8.3), (-34, -14.4)):
        U(u, v, 1.3, 1.3, 0, "skylight", LOW)
    U(-7.7, -5.9, 2.2, 1.8, 1.0, "box", LOW)
    m.c("#a9a493").box(-5.6, -0.1, -11.3, 0.6, LOW, LOW + 0.9, "stucco", skip="BT")
    H.roof([(-5.6, -11.3), (-0.1, -11.3), (-0.1, 0.6), (-5.6, 0.6)], LOW + 0.9, ROOF)

    post = lambda u, v: [(u - 0.1, v - 0.1), (u + 0.1, v - 0.1), (u + 0.1, v + 0.1), (u - 0.1, v + 0.1)]  # noqa: E731
    outline = [NE, NW, NW2, YN, A, B, C, D, YS, SW2, SW, S1, S2, S3, E1, E2, E3, E4]
    return H, fr, entry, [outline, post(29.69, 41.31)] + [post(u, 10.85) for u in POSTS], None


POSTS = [-31.35 + 4.2 * i for i in range(8)]


def shutter(H, wf, h):
    """Roll-up door."""
    a, b, c, d = h
    m, n = H.m, wf.n3()
    o = -0.02 if H.lod else -0.22
    m.c("#9a978d").poly([wf.P(a, c, o), wf.P(b, c, o), wf.P(b, d, o), wf.P(a, d, o)], "metal", n)
    if H.lod:
        return
    H.reveal(wf, h, 0.22, WALL)
    m.c("#85827a")
    k = int((d - c) / 0.25)
    for i in range(1, k):
        z = c + 0.25 * i
        m.poly([wf.P(a, z, o), wf.P(b, z, o), wf.P(b, z + 0.05, o + 0.025), wf.P(a, z + 0.05, o + 0.025)], "metal", n)


def lean(H):
    """Red-brown metal lean-to in the north yard, open to the north, on steel posts."""
    m = H.m
    u0, u1, v0, v1, z0, z1 = -31.5, -2.0, 6.98, 11.05, 3.45, 2.75
    n = (0, 0.2, 1)
    m.c("#7e4a3e").poly([(u0, v0, z0), (u1, v0, z0), (u1, v1, z1), (u0, v1, z1)], "metal", n)
    m.poly([(u0, v0, z0 - 0.08), (u1, v0, z0 - 0.08), (u1, v1, z1 - 0.08), (u0, v1, z1 - 0.08)], "metal", (0, 0, -1))
    m.c("#6a3d33").box(u0, u1, v1 - 0.02, v1 + 0.04, z1 - 0.22, z1 + 0.02, "metal", skip="")
    if H.lod:
        return
    k = int((u1 - u0) / 0.6)
    for i in range(k + 1):
        u = u0 + (u1 - u0) * i / k
        for s in (-1, 1):
            m.poly([(u + s * 0.02, v0, z0), (u + s * 0.02, v1, z1), (u, v1, z1 + 0.05), (u, v0, z0 + 0.05)], "metal", (s, 0, 0.3))
    for u in (-28.9, -22.2, -15.6, -8.7):
        m.c("#cfd0ca").box(u - 0.45, u + 0.45, 8.6, 9.5, 2.9, 3.33, "metal", skip="B")
    m.c("#8d8b83")
    for u in POSTS:
        m.box(u - 0.06, u + 0.06, 10.79, 10.91, -0.7, 2.72, "metal", skip="TB")
        m.box(u - 0.04, u + 0.04, 7.0, 10.9, 2.6, 2.72, "metal", skip="SN")


VIEWS = {
    "san_fernando": (4, 78, 1.7, 0, 53, 4.2, 26, 300, 38),
    "north_east": (58, 74, 9.0, 22, 44, 3.0, 28, 60, 40),
    "porch": (39, 50, 1.6, 27, 38.5, 2.6, 26, 60, 40),
    "bay": (3, 62, 1.7, -2, 53, 3.4, 30, 330, 35),
    "ninth": (52, -20, 1.7, 29, 6, 4.0, 26, 100, 40),
    "south_east": (46, -72, 1.7, 22, -52, 4.0, 26, 140, 40),
    "north_yard": (-52, 22, 1.7, -16, 12, 3.0, 24, 250, 45),
    "air": (-70, -95, 60, -2, 0, 2, 34, 230, 45),
}


def main():
    args = paths.script_args()
    r = hall.finish("industrial_studies/build.py", HERE, NAME, OSM, "industrial", build, VIEWS, args)
    kit.write_json(HERE, "override.json", {OSM: r["override"]})
    kit.write_json(HERE, "dims.json", {NAME: r["dims"]})


if __name__ == "__main__":
    main()
