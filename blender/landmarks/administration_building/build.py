"""Administration Building (OSM w25774774): two storeys, pinkish tan render, long window bands with teal frames and panels.

    node tools/blender.mjs blender/landmarks/administration_building/build.py [-- --no-preview | --views a,b | --far]

Frame: u toward bearing 59 (the entrance side), v toward bearing 329, heights above the manifest's baseY.
Seen in photos: entrance side, south side, south-west end, roofs. Guessed: court walls, west end of the north wing.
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

NAME, OSM = "administration_building", "w25774774"
WALL, TRIM, TEAL, FRAME, EDGE, ROOF, STONE = "#dcc8ba", "#dbd0c4", "#335c59", "#44736b", "#8b9196", "#9fa19b", "#a9a69d"
DOWN, SOFFIT, TOP = -1.6, 6.85, 7.13
S0, S1 = 3.25, 3.5                                              # the light slab between the storeys
LOW, UP = (0.94, 3.12), (4.42, 6.5)
FLAT_LOW, FLAT_UP = (0.92, 2.65), (4.55, 6.25)
E, N, S, W = 21.43, 28.6, -28.36, -25.28
ENTRY = (-5.25, -1.25)                                          # v range of the recessed entrance
LAND = 0.1


def deep(H, wf, s0, s1, depth, louvers=False, entry=None):
    """The deep frame: window bands set back behind the roof edge and a thin slab, between end walls."""
    m, lod = H.m, H.lod
    w = wf.shifted(-depth)
    a, b = s0 + 0.12, s1 - 0.12
    la = entry[1] + 0.45 if entry else a
    low = H.ribbon(w, la, b, *LOW, rows=(0.45,), extra=0.42)
    up = H.ribbon(w, a, b, *UP, rows=(0.5,), extra=0.45)
    holes = [low] + ([(entry[0], entry[1], DOWN, S0)] if entry else [])
    H.wall(w, DOWN, S0, holes, s0=s0, s1=s1, bands=[(LOW[0], TEAL, "metal")] if not entry else ())
    if entry:                                                   # teal only below the glass
        m.c(TEAL).poly([w.P(la, DOWN, 0.012), w.P(b, DOWN, 0.012), w.P(b, LOW[0], 0.012), w.P(la, LOW[0], 0.012)], "metal", w.n3())
    H.wall(w, S1, SOFFIT, [up], s0=s0, s1=s1, bands=[(UP[0], TEAL, "metal")])
    if not lod:
        m.c(FRAME).wbox(w, s0, s1, 0, 0.05, UP[0] - 0.09, UP[0], "metal", skip="KLR")
        m.wbox(w, la, b, 0, 0.05, LOW[0] - 0.09, LOW[0], "metal", skip="K")
        k = round((b - a) / 3.7)
        for i in range(k):
            H.vent(w, a + (b - a) * (i + 0.5) / k, 3.78)
    m.c(WALL)
    d = wf.d3()
    m.poly([w.P(s0, DOWN), wf.P(s0, DOWN), wf.P(s0, SOFFIT), w.P(s0, SOFFIT)], "stucco", d)
    m.poly([w.P(s1, DOWN), wf.P(s1, DOWN), wf.P(s1, SOFFIT), w.P(s1, SOFFIT)], "stucco", geo.mul(d, -1))
    m.c(TRIM).poly([w.P(s0, SOFFIT), w.P(s1, SOFFIT), wf.P(s1, SOFFIT), wf.P(s0, SOFFIT)], "stucco", (0, 0, -1))
    m.wbox(wf, s0, s1, -depth, 0.03, S0, S1, "concrete", skip="KLR")
    if louvers:
        k = 6
        for top in (SOFFIT - 0.12, S0 - 0.1):
            for i in range(k):
                z = top - 0.2 * i
                m.c("#cdc6b6")
                q = [wf.P(s0 + 0.03, z, -0.17), wf.P(s1 - 0.03, z, -0.17), wf.P(s1 - 0.03, z - 0.09, 0.0), wf.P(s0 + 0.03, z - 0.09, 0.0)]
                n = wf.n3()
                m.poly(q, "metal", geo.add(geo.mul(n, 0.4), (0, 0, 1)))
                m.poly([(p[0], p[1], p[2] - 0.02) for p in q], "metal", geo.add(geo.mul(n, -0.4), (0, 0, -1)))
                m.poly([q[3], q[2], (q[2][0], q[2][1], q[2][2] - 0.02), (q[3][0], q[3][1], q[3][2] - 0.02)], "metal", n)
            if not lod:
                c = max(2, round((s1 - s0) / 3.7))
                m.c("#7c7a72")
                for i in range(c + 1):
                    x = s0 + 0.05 + (s1 - s0 - 0.1) * i / c
                    m.wbox(wf, x - 0.02, x + 0.02, -0.21, -0.16, top - 0.2 * k + 0.05, top + 0.14, "metal", skip="TB")


def flat(H, wf, s0, s1, bands, extra_holes=(), z1=TOP, down=DOWN):
    """A plain wall with shorter window bands: [(from, to, which)]."""
    holes = list(extra_holes)
    for a, b, which in bands:
        c, d = which
        holes.append(H.ribbon(wf, a, b, c, d, rows=(0.5,), depth=0.14))
        if not H.lod:
            H.m.c(WALL).wbox(wf, a - 0.05, b + 0.05, 0, 0.05, c - 0.08, c - 0.004, "stucco", skip="K")
        if which is FLAT_UP and not H.lod:
            k = max(1, round((b - a) / 3.7))
            for i in range(k):
                H.vent(wf, a + (b - a) * (i + 0.5) / k, 3.92, color="#a58d7c")
    H.wall(wf, down, z1, holes, s0=s0, s1=s1)
    H.score(wf, z=(3.42,), s0=s0, s1=s1, holes=holes, dark=0.78)


def west_end(H, wf, name, sign):
    """Blank end wall: recessed glass doors at the left, a service door, a small louver, a lamp."""
    m = H.m
    r = (0.35, 2.95, DOWN, 2.45)
    inner = wf.shifted(-1.5)
    H.reveal(wf, r, 1.5, WALL, back=0.62)
    d = H.door(inner, 1.65, 1.9, 0.06, 2.2, frame="#8d8f8c", depth=0.05, name=name)
    H.wall(inner, DOWN, 2.5, [d], s0=0.3, s1=3.0)
    if H.lod:
        m.c(WALL)
    svc = H.door(wf, 7.1, 1.0, 0.0, 2.2, leaves=1, solid=True, frame=WALL, depth=0.06)
    lou = (6.95, 7.6, 5.55, 6.35)
    H.louver(wf, lou, pitch=0.13, depth=0.12, color="#b79a84", back="#2b2724")
    H.wall(wf, DOWN, TOP, [r, svc, lou])
    H.wall_lamp(wf, 0.95, 4.0, color="#6b6455")
    if not H.lod:
        m.c("#fff1d6").poly([wf.P(1.4, 2.44, -0.9), wf.P(1.9, 2.44, -0.9), wf.P(1.9, 2.44, -0.5), wf.P(1.4, 2.44, -0.5)], "lamp", (0, 0, -1))
    if sign:
        m.c("#5d5a52")
        kit.letters(m, "ADMINISTRATION", wf, 0.4, 2.68, 0.31, "metal", depth=0.05, align="LEFT")


def build(lod):
    entry = hall.entry_of(OSM)
    fr = kit.frame_of(entry)
    H = hall.Hall(NAME + ("_lod1" if lod else ""), lod, WALL, foot=(-0.4, 0.94, 0.72))
    m = H.m
    D = 1.33                                                    # depth of the frames
    H.covers = [(E - D, E, ENTRY[0], 28.25, SOFFIT, 0.42), (E - D, E, ENTRY[0], 28.25, S0, 0.5), (19.2, E - D, *ENTRY, S0, 0.4),
                (-18.8, 21.0, S, S + D, SOFFIT, 0.45), (-18.8, 21.0, S, S + D, S0, 0.5), (-27.9, 15.4, N - D, N, SOFFIT, 0.42), (-27.9, 15.4, N - D, N, S0, 0.5),
                (-25.0, 6.85, 13.7, 13.7 + D, SOFFIT, 0.45), (-25.0, 6.85, 13.7, 13.7 + D, S0, 0.5), (-21.6, -20.1, -18.7, -9.1, 2.8, 0.25)]

    # entrance side
    wf = geo.WF((E, S), (E, N))
    at = lambda v: v - S                                        # noqa: E731
    flat(H, wf, 0.0, at(ENTRY[0]), [(1.0, at(-7.85), FLAT_LOW), (1.0, at(-7.85), FLAT_UP)], z1=SOFFIT)
    deep(H, wf, at(ENTRY[0]), at(28.25), D, entry=(at(ENTRY[0]), at(ENTRY[1])))
    H.wall(wf, DOWN, SOFFIT, s0=at(28.25), s1=wf.L)
    H.wall(wf, SOFFIT, TOP)
    dw = wf.shifted(-D - 0.8)
    a, b = at(ENTRY[0]), at(ENTRY[1])
    door = H.door(dw, (a + b) / 2, 3.8, LAND, 2.1, leaves=4, frame="#e8dfcf", depth=0.06, name="main")
    H.wall(dw, DOWN, S0, [door], s0=a, s1=b)
    iw = wf.shifted(-D)
    m.c(WALL)
    m.poly([dw.P(a, DOWN), iw.P(a, DOWN), iw.P(a, S0), dw.P(a, S0)], "stucco", wf.d3())
    m.poly([dw.P(b, DOWN), iw.P(b, DOWN), iw.P(b, S0), dw.P(b, S0)], "stucco", geo.mul(wf.d3(), -1))
    m.c(TRIM).poly([dw.P(a, S0 - 0.01), dw.P(b, S0 - 0.01), iw.P(b, S0 - 0.01), iw.P(a, S0 - 0.01)], "stucco", (0, 0, -1))
    if not lod:
        m.c("#4a4038")
        kit.letters(m, "A D M I N I S T R A T I O N", dw, (a + b) / 2, 2.5, 0.29, "metal", depth=0.05)
        for s in (a + 1.0, b - 1.0):
            m.poly([dw.P(s - 0.6, S0 - 0.02, 0.9), dw.P(s + 0.6, S0 - 0.02, 0.9), dw.P(s + 0.6, S0 - 0.02, 1.15), dw.P(s - 0.6, S0 - 0.02, 1.15)], "lamp", (0, 0, -1))
        m.c("#e9e6de").wbox(iw, b + 0.12, b + 0.32, 0, 0.015, 1.35, 1.6, "metal", skip="K")

    # landing, four steps, low walls either side
    st = kit.Structure(OSM, fr, entry["baseY"])
    v0, v1, edge, tread, rise = -5.55, -0.95, 26.6, 0.31, 0.16
    m.c(STONE).box(19.2, edge - 0.35, ENTRY[0], ENTRY[1], -1.2, LAND, "concrete", skip="WB")
    st.floor("landing", (19.3, edge, *ENTRY), LAND)
    m.box(edge - 0.35, edge, v0, v1, -1.2, LAND, "concrete", skip="WB")
    for i in range(1, 4):
        z = LAND - rise * i
        m.box(edge + tread * (i - 1), edge + tread * i, v0, v1, -1.2, z, "concrete", skip="WB")
        st.floor("step %d" % i, (edge + tread * (i - 1), edge + tread * i, v0, v1), z)
    if not lod:
        m.c("#d9d3c2")
        for i in range(4):
            u = edge + tread * i - 0.05
            m.poly([(u - 0.05, v0 + 0.05, LAND - rise * i + 0.005), (u + 0.045, v0 + 0.05, LAND - rise * i + 0.005), (u + 0.045, v1 - 0.05, LAND - rise * i + 0.005), (u - 0.05, v1 - 0.05, LAND - rise * i + 0.005)], "concrete", (0, 0, 1))
        for v in (v0 + 0.12, v1 - 0.12):
            H.rail([(edge - 0.35, v, LAND), (edge + 0.05, v, LAND), (edge + 0.93, v, LAND - 0.5), (edge + 1.25, v, LAND - 0.58)], h=0.9, color="#2c2d2d", mid=False)
    benches = [(25.6, 26.6, -0.95, 3.0), (25.6, 26.6, -9.0, -5.55)]
    for q in benches:
        m.c(STONE).box(*q, -1.2, 0.14, "concrete", skip="B")

    # south side: blank corner, then louvers in front of the bands
    wf = geo.WF((W, S), (E, S))
    H.wall(wf, DOWN, SOFFIT, s0=0, s1=6.5)
    H.score(wf, s=(2.2, 4.35), z0=0.0, z1=SOFFIT, dark=0.8)
    deep(H, wf, 6.5, wf.L - 0.42, D, louvers=True)
    H.wall(wf, DOWN, SOFFIT, s0=wf.L - 0.42, s1=wf.L)
    H.wall(wf, SOFFIT, TOP)
    west_end(H, geo.WF((W, -19.6), (W, S)), "south_west", True)

    # north side: flat piece with one window at the street end, then the deep frame
    wf = geo.WF((E, N), (-28.27, N))
    flat(H, wf, 0.0, 6.0, [(1.4, 4.2, FLAT_LOW)], z1=SOFFIT)
    deep(H, wf, 6.0, wf.L - 0.42, D)
    H.wall(wf, DOWN, SOFFIT, s0=wf.L - 0.42, s1=wf.L)
    H.wall(wf, SOFFIT, TOP)
    H.wall(geo.WF((-28.27, N), (-28.27, 22.52)), DOWN, TOP)
    H.wall(geo.WF((-28.27, 22.52), (-31.63, 22.52)), DOWN, TOP)
    west_end(H, geo.WF((-31.63, 22.52), (-31.63, 13.72)), "north_wing", False)

    # court: north wing with louvers, link with a door, south wing with plain bands
    wf = geo.WF((-31.63, 13.72), (6.87, 13.72))
    H.wall(wf, DOWN, SOFFIT, s0=0, s1=6.5)
    deep(H, wf, 6.5, wf.L, D, louvers=True)
    H.wall(wf, SOFFIT, TOP)
    wf = geo.WF((6.87, 13.72), (6.87, -4.1))
    d = H.door(wf, 13.7, 2.0, 0.06, 2.6, frame=FRAME, name="court", transom=0.4)
    flat(H, wf, 0.0, wf.L, [(1.0, 12.2, FLAT_LOW), (1.0, 16.8, FLAT_UP)], [d])
    m.c(TRIM).wbox(wf, 12.3, 15.1, 0, 1.4, 2.82, 3.0, "concrete", skip="K")
    H.wall_lamp(wf, 15.6, 2.6)
    wf = geo.WF((6.87, -4.1), (-19.22, -4.1))
    flat(H, wf, 0.0, wf.L, [(1.0, 25.0, FLAT_LOW), (1.0, 25.0, FLAT_UP)])
    H.wall(geo.WF((-19.22, -4.1), (-19.22, -9.15)), DOWN, TOP)
    H.wall(geo.WF((-19.22, -9.15), (-20.18, -9.15)), DOWN, TOP)
    wf = geo.WF((-20.18, -9.15), (-20.18, -18.66))
    d = H.door(wf, 4.75, 2.0, 0.06, 2.3, frame=FRAME, name="patio")
    flat(H, wf, 0.0, wf.L, [(0.6, 3.4, FLAT_LOW), (6.1, 8.9, FLAT_LOW), (0.6, 8.9, FLAT_UP)], [d])
    H.wall(geo.WF((-20.18, -18.66), (-19.2, -18.66)), DOWN, TOP)
    H.wall(geo.WF((-19.2, -18.66), (-19.2, -19.6)), DOWN, TOP)
    H.wall(geo.WF((-19.2, -19.6), (W, -19.6)), DOWN, TOP)
    pergola(H)

    ring = [(E, S), (E, N), (-28.27, N), (-28.27, 22.52), (-31.63, 22.52), (-31.63, 13.72), (6.87, 13.72), (6.87, -4.1), (-19.22, -4.1), (-19.22, -9.15), (-20.18, -9.15),
            (-20.18, -18.66), (-19.2, -18.66), (-19.2, -19.6), (W, -19.6), (W, S)]
    H.roof(hall.offset(ring, -0.2), TOP, ROOF)
    H.coping(ring, 6.98, TOP + 0.11, TOP, out=0.05, inn=0.2, color=EDGE)
    m.c("#c9cac5").box(6.9, 21.2, 13.4, 13.7, TOP, TOP + 0.16, "metal", skip="B")
    for u, v, w, d, h, k in ((3.3, -13.5, 1.2, 1.2, 1.0, "box"), (3.3, -11.9, 1.1, 1.1, 0.7, "vent"), (-16.6, -23, 1.0, 0.9, 0.8, "box"), (11.0, 11.9, 1.2, 1.2, 0.5, "vent"), (-4.9, 20.5, 1.5, 1.3, 0.35, "skylight"),
                             (-13, -13.0, 0.3, 0.3, 0.6, "vent"), (-14.2, -13, 0.3, 0.3, 0.6, "vent"), (-13, -20.0, 0.3, 0.3, 0.6, "vent"), (10.5, -13, 0.4, 0.4, 0.5, "vent"), (-18.8, -13, 0.3, 0.3, 0.5, "vent"), (9.4, -10.3, 0.3, 0.3, 0.6, "vent"), (-15.5, 22, 0.35, 0.35, 0.6, "vent")):
        H.unit(u, v, TOP, w, d, h, "#b9bab5", k)
    if not lod:
        for u in (-17.2, 12.6):                                 # floodlights on the south roof edge
            m.c("#c6c7c3").cyl((u, S + 0.3, TOP), (u, S + 0.3, TOP + 0.45), 0.03, "metal", n=6)
            m.box(u - 0.22, u + 0.22, S - 0.05, S + 0.4, TOP + 0.45, TOP + 0.75, "metal")

    notch = [(E, S), (E, ENTRY[0]), (19.3, ENTRY[0]), (19.3, ENTRY[1]), (E, ENTRY[1])]
    west = [(W, -19.6), (W, -19.95), (W + 1.45, -19.95), (W + 1.45, -22.55), (W, -22.55)]
    north = [(-31.63, 22.52), (-31.63, 22.17), (-30.18, 22.17), (-30.18, 19.57), (-31.63, 19.57)]
    outline = notch + ring[1:4] + north + ring[5:14] + west + [(W, S)]
    box = lambda u0, u1, a, b: [(u0, a), (u1, a), (u1, b), (u0, b)]  # noqa: E731
    return H, fr, entry, [outline] + [box(*q) for q in benches] + [box(-21.5, -21.38, v - 0.06, v + 0.06) for v in PERGOLA], st


PERGOLA = (-18.5, -13.9, -9.3)


def pergola(H):
    """White slatted canopy over the patio on the west side."""
    m = H.m
    m.c("#e4e2da")
    for v in PERGOLA:
        m.box(-21.5, -21.38, v - 0.06, v + 0.06, -0.8, 2.6, "metal", skip="TB")
        m.box(-21.7, -20.18, v - 0.05, v + 0.05, 2.6, 2.76, "metal", skip="E")
    m.box(-21.5, -21.4, -18.7, -9.1, 2.62, 2.76, "metal")
    if H.lod:
        m.box(-21.7, -20.18, -18.7, -9.1, 2.76, 2.82, "metal", skip="E")
        return
    for i in range(10):
        u = -21.68 + i * 0.158
        m.box(u, u + 0.09, -18.75, -9.05, 2.76, 2.82, "metal")


VIEWS = {
    "entrance": (38, -3.0, 1.0, 20, -3.0, 2.9, 30, 80, 40),
    "steps": (30, -6.5, 1.0, 19.5, -3.0, 1.9, 26, 60, 40),
    "front_north": (44, 16, 1.0, 20, 2, 3.0, 28, 60, 40),
    "south_west": (-42, -47, 1.5, -10, -26, 3.2, 30, 240, 30),
    "south": (6, -42, 1.4, 14, -28, 3.6, 28, 200, 40),
    "north": (-10, 46, 1.4, 2, 28, 3.6, 28, 300, 40),
    "court": (-30, 3, 1.5, 4, 4, 3.2, 24, 220, 45),
    "air": (-60, -75, 45, -4, 0, 2, 32, 210, 45),
}


def main():
    args = paths.script_args()
    r = hall.finish("administration_building/build.py", HERE, NAME, OSM, "administration", build, VIEWS, args)
    kit.write_json(HERE, "override.json", {OSM: r["override"]})
    kit.write_json(HERE, "structure.json", {"structures": [r["structure"]]})
    kit.write_json(HERE, "dims.json", {NAME: r["dims"]})


if __name__ == "__main__":
    main()
