"""San José City Hall seen from two blocks away: the tower (w356876850) and the rotunda (w356876848).

    node tools/blender.mjs blender/landmarks/city_hall/build.py [-- --lod1 | --views a,b | --no-preview]

Writes city_hall.blend, override.json, public/models/landmarks/city_hall{,_lod1}.glb and city_hall_rotunda{,_lod1}.glb.
The council wing (w356876849) stays a generated building.

Tower frame: u = toward 6th Street (59.6 deg), v = toward Santa Clara Street (329.6 deg), z above baseY -1.6.
Measured (lidar + outline): slab roof 76, south concrete end 84, its forward slab 76, lift tower 86, north blade 87,
east wing 14, foot of the plaza side 10, sail curve and top 72-75, light shelves 1 m out. Estimated from photos: floor
bands, sail bottom 21.5 and its opening, balconies, slot widths, everything on the 6th Street wing's walls.
Rotunda frame: x east, y north. Measured: outline radius 16.6, drum roof 18, dome top 34, louver skirts out to 18.5.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import kit  # noqa: E402
from lib import footprint, geo, paths, scene, texgen as T  # noqa: E402
from lib.geo import WF  # noqa: E402

TOWER, ROTUNDA = 356876850, 356876848
TEX = os.path.join(HERE, "textures")
LOW = -0.7                                              # walls start this far under the measured ground
FH, F0 = 4.165, 5.2                                     # floor height, first office floor
FL = [F0 + FH * k for k in range(18)]                   # FL[17] = 76.0, the roof
W, E, N, S = -14.2, 6.95, 43.3, -37.4                   # faces of the slab
SAIL = [(-19.6, 20.6), (-19.1, 17.5), (-18.55, 14.5), (-18.0, 9.0), (-17.8, 3.5), (-17.8, -1.0), (-18.15, -5.0), (-18.9, -9.0),
        (-19.8, -12.0), (-21.0, -15.2), (-22.6, -18.4), (-24.2, -20.8), (-25.6, -22.6)]
SAIL_OPEN = (2, 7)                                      # the opening runs between these two points of the curve
SAIL_Z = (21.5, 28.5)                                   # bottom edge, bottom of the opening


# ------------------------------------------------------------------------------------------------ materials
def louver(size, meters, lines, light, dark, seam=None, duty=0.6):
    """Fine horizontal louvers, `lines` per tile; seam: colour of a frame along the tile's edges."""
    U, V = T.grid(size)
    w, h = T._wh(size)
    y = (V * lines) % 1.0
    m = T.smoothstep(0.0, 0.12, y) * (1.0 - T.smoothstep(duty, duty + 0.12, y))
    img = np.array(T.rgb(dark))[None, None, :] * (1 - m[..., None]) + np.array(T.rgb(light))[None, None, :] * m[..., None]
    img = img * (0.97 + 0.06 * T.value_noise(size, (3, lines), 5))[..., None]
    if seam:
        d = np.minimum(np.minimum(U, 1 - U) * meters[0], np.minimum(V, 1 - V) * meters[1])
        T.paint(img, seam, T.cover(d - 0.06, meters[0] / w))
    return T.TexSet(img, np.zeros((h, w)), 0.45, meters)


def specs():
    white = T.tiles(512, 4, 4, (1.494, 1.0353), 0.006, ("#e3e6e7", "#dfe3e4", "#e6e9e9"), "#aab0b3", 5, tone=0.012, speckle=0.0)
    con = T.concrete(512, (8.33, 8.33), "#c6bb9f", 4, mottle=0.06, joints=(8.33, 4.165), joint_width=0.06)
    stone = T.tiles(512, 4, 8, (0.99, 0.49), 0.01, ("#b09873", "#a48c69", "#bda784", "#9a8566", "#c2b08e"), "#7a6a52", 9, offset=0.5, tone=0.09)
    return {
        "white": dict(tex=white, rough=0.42),
        "concrete": dict(tex=con, rough=0.88),
        "glass": dict(color="#33505c", rough=0.08, metal=0.85),
        "louver": dict(tex=louver(512, (3.1, 4.165), 12, "#b9c0c1", "#57646a", "#ccd2d2"), rough=0.5),
        "stone": dict(tex=stone, rough=0.92, far="concrete"),
        "dark": dict(color="#23282b", rough=0.6, far="glass"),
    }


def specs_rotunda():
    white = T.tiles(512, 4, 6, (1.55, 0.77), 0.008, ("#dde1e2", "#d9dddf", "#e1e4e5"), "#a3a9ac", 7, tone=0.012, speckle=0.0)
    return {
        "white": dict(tex=white, rough=0.36, metal=0.15),
        "glass": dict(color="#4f8587", rough=0.07, metal=0.8),
        "louver": dict(tex=louver(512, (4.0, 4.0), 14, "#b9c3c2", "#4c7376", duty=0.5), rough=0.4, metal=0.1),
        "dark": dict(color="#2a3335", rough=0.5, far="glass"),
    }


# ---------------------------------------------------------------------------------------------------- tower
def facade(m, wf, s0, s1, k0=0, shelf=0.95, top=True, mull=3.1, floor0=True, k1=17):
    """Ribbon windows between white bands, one shelf over each ribbon."""
    n = wf.n3()
    z0 = LOW if (k0 == 0 and floor0) else FL[k0] - 0.5
    zt = FL[k1]
    m.poly([wf.P(s0, z0, -0.25), wf.P(s1, z0, -0.25), wf.P(s1, zt, -0.25), wf.P(s0, zt, -0.25)], "glass", n)
    for a, b in ((s0, s0 + 0.35), (s1 - 0.35, s1)):
        m.wbox(wf, a, b, -0.25, 0.0, z0, zt, "white", skip="KBT")
    for k in range(k0, k1):
        m.wbox(wf, s0, s1, -0.25, 0.05, FL[k] - 0.5, FL[k] + 0.95, "white", skip="KLR")
        if shelf:
            z = FL[k] + 3.05
            m.wbox(wf, s0 + 0.2, s1 - 0.2, -0.2, shelf, z, z + 0.14, "white", skip="K" if m.lod == 0 else "KLR")
        if m.lod == 0 and mull:
            c = max(1, int(round((s1 - s0) / mull)))
            for i in range(1, c):
                x = s0 + (s1 - s0) * i / c
                m.poly([wf.P(x - 0.05, FL[k] + 0.95, -0.2), wf.P(x + 0.05, FL[k] + 0.95, -0.2), wf.P(x + 0.05, FL[k] + FH - 0.5, -0.2),
                        wf.P(x - 0.05, FL[k] + FH - 0.5, -0.2)], "white", n)
    if top:
        m.wbox(wf, s0, s1, -0.3, 0.1, zt - 0.5, zt + 1.0, "white", skip="LR")


def sail(m):
    P = SAIL
    acc = [0.0]
    for i in range(len(P) - 1):
        acc.append(acc[-1] + math.hypot(P[i + 1][0] - P[i][0], P[i + 1][1] - P[i][1]))
    zb, zo = SAIL_Z
    a, b = SAIL_OPEN
    topz = lambda i: 72.6 if i <= b else 72.6 + 2.6 * ((acc[i] - acc[b]) / (acc[-1] - acc[b])) ** 1.5  # noqa: E731
    key = m.island()
    key2 = m.island()
    for i in range(len(P) - 1):
        wf = WF(P[i], P[i + 1])
        inside = a <= i < b
        t0, t1 = (zo, zo) if inside else (topz(i), topz(i + 1))
        for o, nrm, k in ((0.15, wf.n3(), key), (-0.15, geo.mul(wf.n3(), -1.0), key2)):
            q = [(0.0, zb), (wf.L, zb), (wf.L, t1), (0.0, t0)]
            m.poly([wf.P(s, z, o) for s, z in q], "louver", nrm, uv=[((acc[i] + s) / 3.1, z / FH) for s, z in q],
                   isl=(k, [(acc[i] + s, z) for s, z in q]))
        m.poly([wf.P(0, t0, 0.15), wf.P(wf.L, t1, 0.15), wf.P(wf.L, t1, -0.15), wf.P(0, t0, -0.15)], "white", (0, 0, 1))
        if inside and m.lod == 0 or i % 2 == 0:
            m.poly([wf.P(0, zb, 0.15), wf.P(wf.L, zb, 0.15), wf.P(wf.L, zb, -0.15), wf.P(0, zb, -0.15)], "white", (0, 0, -1))
    # posts: both ends and both sides of the opening
    for i, z0, w in ((0, zb, 0.4), (a, zo - 0.2, 0.3), (b, zo - 0.2, 0.3), (len(P) - 1, zb - 0.6, 0.55)):
        u, v = P[i]
        m.box(u - w / 2, u + w / 2, v - w / 2, v + w / 2, z0, topz(i) + 0.3, "white")
    # struts back to the slab, every second floor
    for i in (len(P) - 2, 9, 1) if m.lod == 0 else (len(P) - 2, 1):
        u, v = P[i]
        for k in range(5, 17, 2 if i != len(P) - 2 else 1):
            z = FL[k] + 0.2
            m.box(u - 0.1, W + 0.1, v - 0.13, v + 0.13, z - 0.14, z + 0.14, "white", skip="WE")
    # curved shades across the opening
    for k in range(6, 17):
        z = FL[k] + 2.5
        idx = list(range(a, b + 1))
        for j in range(len(idx) - 1):
            wf = WF(P[idx[j]], P[idx[j + 1]])
            m.wbox(wf, -0.02, wf.L + 0.02, -1.25, 0.12, z, z + 0.16, "louver", skip="LR")


def tower(lod):
    m = geo.Mesh("city_hall", lod)
    # slab: plaza side, south return, 6th Street side, Santa Clara end
    facade(m, WF((W, 33.3), (W, S)), 0.0, 33.3 - S)
    facade(m, WF((W, S), (-9.5, S)), 0.0, W * -1 - 9.5, mull=None)
    facade(m, WF((E, -33.87), (E, N)), 0.0, 33.87 + 24.4, k0=2)
    facade(m, WF((E, -33.87), (E, N)), 33.87 + 24.4, 33.87 + N)
    facade(m, WF((E, N), (-5.03, N)), 0.0, E + 5.03)
    m.poly([(u, v, 76.0) for u, v in ((W, S), (E, S), (E, N), (-5.03, N), (-5.03, 33.3), (W, 33.3))], "concrete", (0, 0, 1))
    for v in (4.0, 13.0, 22.3, 32.0):                                  # upright blades at the top floors
        m.box(E - 0.1, E + 2.6, v - 0.2, v + 0.2, FL[11], 79.3, "white", skip="W")
    # south end: concrete block with a full-height slot, and the slab standing in front of it
    con, sl = "concrete", (-3.35, -0.92)
    m.box(-9.55, sl[0], -42.67, -35.4, LOW, 84.2, con, skip="B")
    m.box(sl[1], 9.28, -42.67, -35.4, LOW, 84.2, con, skip="B")
    m.box(sl[0], sl[1], -42.67, -35.4, 79.5, 84.2, con, skip="EW")
    m.box(sl[0], sl[1], -42.67, -35.4, LOW, 5.5, con, skip="EWB")
    m.poly([(sl[0], -35.4, 5.5), (sl[1], -35.4, 5.5), (sl[1], -35.4, 79.5), (sl[0], -35.4, 79.5)], con, (0, 1, 0))
    m.poly([(sl[0], -41.7, 5.5), (sl[1], -41.7, 5.5), (sl[1], -41.7, 79.5), (sl[0], -41.7, 79.5)], "dark", (0, -1, 0))
    n = 71 if lod == 0 else 36
    for i in range(n):
        z = 6.2 + (79.0 - 6.2) * i / n
        m.poly([(sl[0], -42.4, z), (sl[1], -42.4, z), (sl[1], -42.0, z + 0.32), (sl[0], -42.0, z + 0.32)], "louver", (0, -1, 0.3))
    m.box(sl[1], 8.16, -45.07, -42.6, LOW, 76.3, con, skip="BN")
    m.box(9.2, 15.64, -38.68, -33.87, LOW, 75.2, con, skip="BW")
    # north end: concrete blade, stair box, glazed stair, lift tower
    m.box(-17.3, -5.03, 40.23, 42.11, LOW, 87.0, con, skip="B")
    m.box(W, -5.03, 33.26, 40.3, LOW, 80.4, "white", skip="BEW")
    m.poly([(-5.03, 33.26, 76.0), (-5.03, 40.3, 76.0), (-5.03, 40.3, 80.4), (-5.03, 33.26, 80.4)], "white", (1, 0, 0))
    facade(m, WF((W, 40.3), (W, 33.26)), 0.0, 7.04, shelf=0, mull=None)
    m.box(-17.3, W + 0.1, 25.1, 33.3, LOW, 76.6, "white", skip="BE")
    m.prism([(-29.15, 28.15), (-27.25, 28.15), (-27.25, 25.1), (-17.18, 25.1), (-17.18, 31.5), (-25.2, 31.5), (-25.2, 37.5), (-29.15, 37.5)],
            LOW, 86.2, "white", top="white")
    m.box(-25.3, -17.18, 31.4, 37.5, LOW, 83.6, "white", skip="BW")
    wf = WF((-29.15, 37.5), (-29.15, 28.15))                           # glass slot of the lift tower, toward 4th Street
    a, b = 2.6, 7.9
    m.poly([wf.P(a, 0.5, 0.04), wf.P(b, 0.5, 0.04), wf.P(b, 80.0, 0.04), wf.P(a, 80.0, 0.04)], "glass", wf.n3())
    for k in range(18):
        z = FL[k] - 1.0
        m.wbox(wf, a - 0.2, b + 0.2, 0.0, 0.55, z, z + 0.3, "white", skip="K")
    m.wbox(wf, 5.4, 5.65, 0.0, 1.0, 11.0, 80.5, "white", skip="K")
    m.box(-30.4, -25.0, 33.2, 38.5, 78.0, 84.0, "glass", skip="")
    m.box(-30.5, -24.9, 33.1, 38.6, 77.2, 78.1, "white")
    m.box(-28.2, -24.0, 32.0, 36.4, 86.1, 87.0, "dark", skip="TB")
    m.box(-30.9, -22.6, 30.4, 38.7, 86.9, 87.2, "white")
    # foot of the plaza side: curved stone wall and the link to the lift tower
    ring = [(-13.9, -17.9), (-13.9, 25.2), (-24.83, 25.2), (-25.01, 19.21), (-26.59, 19.2), (-24.31, 14.79), (-22.72, 10.07), (-21.9, 5.17),
            (-21.82, 0.21), (-22.51, -4.71), (-23.94, -9.45), (-26.1, -13.93), (-28.9, -18.01)]
    m.prism(ring, LOW, 10.4, "stone", top=con)
    wf = WF((-22.72, 10.07), (-21.9, 5.17))
    m.wbox(wf, 0.3, wf.L - 0.2, -0.3, 0.06, 0.0, 4.4, "dark", skip="KB")
    # low wing on 6th Street
    m.prism([(E - 0.4, -33.87), (25.28, -33.87), (25.04, 25.73), (17.92, 25.72), (17.92, 24.53), (E - 0.4, 24.53)], LOW, 14.2, con, top=con)
    m.box(8.0, 15.7, -33.5, -26.4, 14.0, 16.3, "white", skip="B")
    m.box(E - 0.2, 10.4, 14.0, 36.0, 13.9, 16.9, "white", skip="W")
    m.box(E - 0.2, 9.2, 24.5, 36.0, LOW, 14.0, "glass", skip="WB")
    wf = WF((25.28, -33.87), (25.04, 25.73))
    for z in (0.9, 5.4, 9.9):
        m.wbox(wf, 1.5, wf.L - 1.5, -0.1, 0.04, z, z + 2.4, "glass", skip="KTBLR")
    # roof: screen and plant boxes
    for q in ((-10.0, -9.7, -24.0, -1.8), (4.4, 4.7, -24.0, -1.8), (-9.7, 4.4, -24.0, -23.7), (-9.7, 4.4, -2.1, -1.8)):
        m.box(*q, 75.9, 81.0, "white", skip="B")
    m.box(-7.0, 1.4, -13.6, -5.0, 75.9, 80.2, con, skip="B")
    m.box(-5.0, 0.8, -21.6, -18.6, 75.9, 80.0, con, skip="B")
    # canopy, blade and balconies at the left edge of the sail's opening
    m.box(-21.2, W + 0.1, 13.3, 13.75, FL[9] - 1.0, 77.2, "white", skip="E")
    m.box(-20.4, W + 0.1, 8.0, 14.6, 75.3, 75.65, "white", skip="E")
    for k in range(10, 16):
        m.box(-19.5, W + 0.1, 9.4, 13.4, FL[k] - 0.6, FL[k] + 1.75, "white", skip="E")
    sail(m)
    return m


# -------------------------------------------------------------------------------------------------- rotunda
CX, CY = 0.2, 0.0                                        # centre of the dome


def at(r, b, z, c=(CX, CY)):
    t = math.radians(b)
    return (c[0] + r * math.sin(t), c[1] + r * math.cos(t), z)


def shell(m, prof, b0, b1, n, mat, smooth=True, uv=None, c=(CX, CY)):
    """Skin of revolution from bearing b0 clockwise to b1; prof = [(radius, z)] going up."""
    m.loft([[at(r, b1 + (b0 - b1) * j / n, z, c) for j in range(n + 1)] for r, z in prof], mat, smooth=smooth, closed=False, uv_scale=uv)


SHELL = [(16.35, 20.0), (16.2, 22.0), (15.6, 23.9), (14.5, 26.4), (12.5, 29.0), (10.0, 31.0), (7.0, 32.5), (3.5, 33.6), (0.3, 34.0)]   # lidar


def dome(a, h, z0, n, t0=0.0, t1=88.0):
    return [(a * math.cos(math.radians(t0 + (t1 - t0) * i / n)), z0 + h * math.sin(math.radians(t0 + (t1 - t0) * i / n))) for i in range(n + 1)]


def flat_ring(m, r0, r1, z, b0, b1, n, mat, up, c=(CX, CY)):
    for j in range(n):
        p, q = b0 + (b1 - b0) * j / n, b0 + (b1 - b0) * (j + 1) / n
        m.poly([at(r0, p, z, c), at(r1, p, z, c), at(r1, q, z, c), at(r0, q, z, c)], mat, (0, 0, 1 if up else -1))


def rib(m, prof, b, w, d, mat="white"):
    """A rib of width w standing d proud of the profile at bearing b."""
    t = math.radians(b)
    sx, sy = math.cos(t), -math.sin(t)
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for side in (1, -1):
            q = [(r0 - 0.1, z0), (r0 + d, z0), (r1 + d, z1), (r1 - 0.1, z1)]
            if m.lod == 0:
                m.poly([geo.add(at(r, b, z), (side * sx * w / 2, side * sy * w / 2, 0)) for r, z in q], mat, (side * sx, side * sy, 0))
        A, B = at(r0 + d, b, z0), at(r1 + d, b, z1)
        o = (sx * w / 2, sy * w / 2, 0)
        m.poly([geo.sub(A, o), geo.add(A, o), geo.add(B, o), geo.sub(B, o)], mat, (math.sin(t), math.cos(t), 0.6 if z1 > 20 else 0.0))


def rotunda(lod):
    m = geo.Mesh("city_hall_rotunda", lod)
    f = 1 if lod == 0 else 2
    D0, D1 = 105.0, 351.0                                # the panel drum, clockwise from south-east to north
    S0, S1 = 95.0, 308.0                                 # the louver shell over the dome
    c = (0.07, 0.07)
    glass = [(15.3, LOW), (15.3, 18.4)] + dome(15.3, 15.2, 18.4, 8 // f)[1:]
    shell(m, glass[1:], 0.0, 360.0, 40 // f, "glass")
    shell(m, glass[:2], D1 - 360.0, D0, 14 // f, "glass")
    top = SHELL if lod == 0 else SHELL[::2]
    shell(m, top, S0, S1, 30 // f, "louver", uv=(4.0, 4.0))
    flat_ring(m, 15.2, top[0][0], top[0][1], S0, S1, 30 // f, "louver", False)
    inner = [(max(0.2, r - 1.3), z - (0.0 if z < 23 else 0.5)) for r, z in top]
    for b, s in ((S0, -1), (S1, 1)):                     # the cut edges of the shell
        t = math.radians(b)
        for i in range(len(top) - 1):
            m.poly([at(inner[i][0], b, inner[i][1]), at(top[i][0], b, top[i][1]), at(top[i + 1][0], b, top[i + 1][1]), at(inner[i + 1][0], b, inner[i + 1][1])],
                   "white", (s * math.cos(t), -s * math.sin(t), 0))
    # ribs: from the ground on the glass side, thin seams on the louver shell
    main = [(15.5, LOW), (15.5, 18.4)] + dome(15.5, 15.4, 18.4, 8 // f, t1=84.0)[1:]
    for b in np.linspace(D1 - 360.0 + 2.0, S0 - 1.0, 10):
        rib(m, main, float(b), 0.5, 0.75)
    for b in (314.0, 325.0, 337.0):
        rib(m, main[1:], b, 0.5, 0.75)
    for b in np.linspace(S0 + 1.0, S1 - 1.0, 13):
        rib(m, top, float(b), 0.3 if 97 < b < 306 else 0.6, 0.14)
    m.lathe((CX, CY), [(3.0, 33.0), (3.0, 34.0), (2.4, 34.0), (0.0, 34.05)], "white", 16 // f, smooth=False)
    # rings on the glass side
    for z, r, h in ((4.5, 15.5, 0.55), (11.5, 15.4, 0.25), (18.3, 15.5, 0.45)):
        shell(m, [(r - 0.3, z), (r + 0.45, z), (r + 0.45, z + h), (r - 0.3, z + h)], D1 - 360.0, D0, 14 // f, "white", smooth=False)
    if lod == 0:
        for t in (24.0, 48.0):
            r, z = 15.4 * math.cos(math.radians(t)), 18.4 + 15.3 * math.sin(math.radians(t))
            shell(m, [(r - 0.2, z - 0.12), (r + 0.25, z - 0.12), (r + 0.15, z + 0.12), (r - 0.3, z + 0.12)], S1 - 360.0, S0, 18, "white", smooth=False)
    # ground floor of the glass side: panels left and right of a glazed foyer
    shell(m, [(16.0, LOW), (16.0, 4.6)], D1 - 360.0, 25.0, 4 // f, "white", smooth=False)
    shell(m, [(16.0, LOW), (16.0, 4.6)], 72.0, D0, 4 // f, "white", smooth=False)
    # the panel drum: glazed ground floor, louver skirts around the first floor, solid panels above
    k = 32 // f
    shell(m, [(16.2, LOW), (16.2, 4.4)], D0, D1, k, "dark", c=c)
    shell(m, [(16.9, 4.2), (16.9, 9.4)], D0, D1, k, "glass", c=c)
    shell(m, [(16.75, 9.2), (16.75, 18.2)], D0, D1, k, "white", c=c)
    flat_ring(m, 15.0, 18.3, 4.2, D0, D1, k, "white", False, c)
    flat_ring(m, 15.0, 16.75, 18.2, D0, D1, k, "white", True, c)
    for z0, z1, r in ((4.2, 7.1, 18.3), (8.7, 11.0, 18.5)):
        shell(m, [(r, z0), (r, z1)], D0 + 8, D1 - 6, k, "louver", uv=(4.0, 4.0), c=c)
        flat_ring(m, 16.7, r, z1, D0 + 8, D1 - 6, k, "white", True, c)
        flat_ring(m, 16.7, r, z0, D0 + 8, D1 - 6, k, "white", False, c)
        for b, s in ((D0 + 8, -1), (D1 - 6, 1)):
            t = math.radians(b)
            m.poly([at(16.0, b, z0, c), at(r, b, z0, c), at(r, b, z1, c), at(16.0, b, z1, c)], "white", (s * math.cos(t), -s * math.sin(t), 0))
    for b, s in ((D0, -1), (D1, 1)):                     # the drum's straight ends
        t = math.radians(b)
        m.poly([at(14.8, b, LOW, c), at(16.9, b, LOW, c), at(16.9, b, 18.2, c), at(14.8, b, 18.2, c)], "white", (s * math.cos(t), -s * math.sin(t), 0))
    if lod == 0:                                         # posts of the glazed ground floor
        for b in np.linspace(D0 + 4, D1 - 4, 24):
            t = math.radians(float(b))
            A, o = at(16.24, float(b), 0.0, c), (math.cos(t) * 0.09, -math.sin(t) * 0.09, 0)
            m.poly([geo.add(geo.sub(A, o), (0, 0, LOW)), geo.add(geo.add(A, o), (0, 0, LOW)), geo.add(geo.add(A, o), (0, 0, 4.3)), geo.add(geo.sub(A, o), (0, 0, 4.3))],
                   "white", (math.sin(t), math.cos(t), 0))
    # the white visor above the drum on the north-west
    shell(m, [(15.0, 19.6), (17.1, 19.6), (17.1, 20.9), (15.0, 20.9)], S1 + 1, D1, 6 // f, "white", smooth=False)
    return m


VIEWS = {  # eye x, z, height; look x, z, height; lens; sun azimuth, elevation
    "campus_San_Fernando": (-165, -128, 2, -205, -290, 40, 32, 210, 35),
    "photo_DSC03894": (-196, -186, 2, -222, -290, 38, 21, 215, 35),
    "plaza_4th_St": (-318, -262, 2, -215, -295, 36, 22, 225, 40),
    "Santa_Clara_St": (-268, -334, 2, -215, -285, 30, 17, 250, 45),
    "from_6th_St": (-90, -270, 40, -200, -290, 38, 24, 130, 40),
    "far_from_lawn": (-60, -20, 2, -205, -300, 40, 50, 210, 35),
}


def main():
    args = paths.script_args()
    scene.reset()
    bt, br = footprint.building(TOWER), footprint.building(ROTUNDA)
    at_, ar = bt["manifest"]["anchor"], br["manifest"]["anchor"]
    plain = footprint.Frame((ar[0], ar[2]), 0.0)
    budgets, objs = {}, {}
    for lod in (0, 1):
        for name, fn, sp, fr in (("city_hall", tower, specs(), bt["frame"]), ("city_hall_rotunda", rotunda, specs_rotunda(), plain)):
            m = fn(lod)
            if lod:
                kit.merge_far(m, sp)
            lib, size = kit.library(name, sp, os.path.join(TEX, name), far=lod == 1)
            m.to_object(fr, lib, scene.collection(name + ("_lod1" if lod else "")), tex_scale=size)
            objs[name, lod] = m.objects
            file = name + ("_lod1" if lod else "")
            budgets[file] = kit.export("city_hall/build.py", file, m.objects)
    print("[city_hall] all files together: %d triangles" % sum(b["triangles"] for b in budgets.values()))
    shift = (ar[0] - at_[0], at_[2] - ar[2], br["manifest"]["baseY"] - bt["manifest"]["baseY"])
    for (name, lod), oo in objs.items():
        for o in oo:
            if name.endswith("rotunda"):
                o.location = shift
            o.hide_render = lod == 1
    scene.save_blend(paths.landmark("city_hall", "city_hall.blend"))
    outline = lambda b: [[[round(x, 2), round(z, 2)] for x, z in b["ring"]]]  # noqa: E731
    kit.write_json(HERE, "override.json", {
        "w%d" % TOWER: kit.override(bt["manifest"]["baseY"], "city_hall", outline(bt) + [kit.game(bt["frame"], [(E - 0.2, 24.5), (9.2, 24.5), (9.2, 36.0), (E - 0.2, 36.0)])]),
        "w%d" % ROTUNDA: kit.override(br["manifest"]["baseY"], "city_hall_rotunda", outline(br))})
    kit.write_json(HERE, "budgets.json", budgets)
    if "--no-preview" in args:
        return
    far = "--lod1" in args
    for (name, lod), oo in objs.items():
        for o in oo:
            o.hide_render = lod != (1 if far else 0)
    pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(VIEWS)
    kit.shoot("city_hall", at_[0], at_[2], bt["manifest"]["baseY"], {k: v for k, v in VIEWS.items() if any(k.startswith(p) for p in pick)},
              {"w%d" % TOWER, "w%d" % ROTUNDA}, tag="_far" if far else "")


if __name__ == "__main__":
    main()
