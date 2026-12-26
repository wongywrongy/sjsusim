"""Central Classroom Building with its bell tower (w25774674).

    node tools/blender.mjs blender/landmarks/central_classroom/build.py [-- --lod1 | --views a,b | --no-preview]

Grid frame: u = toward 10th Street (59 deg), v = toward San Fernando (329 deg), z above baseY -0.52.
Measured (lidar + outline): all walls, main roof eave 8.1 / ridge 12.15, hall ridge 7.65, tower eave 14.5 / peak 15.8,
chimney 18.5, west wing ridge 5.65 with a lean-to, south part eave 5.5 / rim 7.8 around a sunken roof at 6.2.
From photos: the gable with three arches, tower openings, north end, lawn side of the wing, palm walk door and groups.
Estimated (never photographed): south end, south part's walls, lean-to and west wing openings, roof plant.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), os.path.abspath(os.path.join(HERE, "..", "city_hall")), os.path.abspath(os.path.join(HERE, "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import kit  # noqa: E402
from lib import footprint, geo, paths, scene, texgen as T  # noqa: E402
from lib.geo import WF, Op  # noqa: E402
import flat_tiles  # noqa: E402

flat_tiles.install(geo.Mesh)

OSM = 25774674
NAME = "central_classroom"
TEX = os.path.join(HERE, "textures")
LOW = -0.9
U0, U1, V0, V1 = -6.84, 12.03, -18.17, 43.8              # two-storey wing
HU, HV = -20.56, 34.68                                  # hall: west gable, south wall
TU0, TU1, TV0, TV1 = -10.28, -4.3, 29.36, 34.65         # tower
NDOOR = 2.6                                             # round-headed door in the north end (centre of the end wall)
EDOOR = 26.84                                           # palm walk door
LAND = 0.05                                             # its landing, above baseY
PORCH = 0.12                                            # floor of the deep arch at the foot of the tower
ROOFTEX = (1.92, 1.98)


# ------------------------------------------------------------------------------------------------ materials
def atlas():
    """1024 px sheet: glazed tile panel, round medallion, oval medallion + tile frieze, shutters + lattice."""
    img = np.ones((1024, 1024, 3)) * np.array(T.rgb("#ece6d6"))
    U, V = T.grid(512)
    px = 1 / 512
    grey, cream, rust, teal, navy = "#8d9aa1", "#d9d3c2", "#a9643f", "#4f7f7f", "#3d4c5c"
    # A: glazed tile panel, 0.95 x 1.17 m
    a = np.ones((512, 512, 3)) * np.array(T.rgb(grey))
    fx, fy = (U * 6) % 1 - 0.5, (V * 7) % 1 - 0.5
    r = np.hypot(fx, fy)
    T.paint(a, cream, T.cover(np.abs(r - 0.33) - 0.05, 6 * px))
    T.paint(a, navy, T.cover(np.abs(fx) + np.abs(fy) - 0.17, 6 * px))
    T.paint(a, rust, T.cover(0.72 - np.abs(fx) - np.abs(fy), 6 * px))
    R = np.hypot((U - 0.5) * 0.95, (V - 0.5) * 1.17)
    ang = np.arctan2((V - 0.5) * 1.17, (U - 0.5) * 0.95)
    T.paint(a, cream, T.cover(R - 0.27, 0.003))
    T.paint(a, navy, T.cover(R - 0.235 - 0.02 * np.cos(ang * 12), 0.003))
    T.paint(a, rust, T.cover(R - 0.13 - 0.05 * np.cos(ang * 8), 0.003))
    T.paint(a, cream, T.cover(R - 0.04, 0.003))
    edge = np.minimum(np.minimum(U, 1 - U) * 0.95, np.minimum(V, 1 - V) * 1.17)
    T.paint(a, teal, T.cover(edge - 0.075, 0.003))
    T.paint(a, cream, T.cover(np.abs(edge - 0.08) - 0.008, 0.003))
    T.paint(a, "#6e726f", np.maximum(T.cover(0.485 - np.abs(fx), 6 * px), T.cover(0.485 - np.abs(fy), 6 * px)) * 0.5)
    img[:512, :512] = a
    # B: round medallion of the gable
    b = np.ones((512, 512, 3)) * np.array(T.rgb("#ece6d6"))
    R, ang = np.hypot(U - 0.5, V - 0.5), np.arctan2(V - 0.5, U - 0.5)
    for rr, c in ((0.49, "#8f4a36"), (0.40, grey), (0.27, cream), (0.24, navy)):
        T.paint(b, c, T.cover(R - rr, px * 1.5))
    T.paint(b, "#6d3426", np.where((R > 0.41) & (R < 0.49), T.cover(np.abs((ang * 24 / math.pi) % 1 - 0.5) - 0.06, 0.05), 0))
    T.paint(b, rust, T.cover(np.hypot(R - 0.335, (((ang * 8 / math.pi) % 1) - 0.5) * 0.13) - 0.03, px * 1.5))
    T.paint(b, "#b98a52", T.cover(R - 0.13 - 0.05 * np.cos(ang * 6), px * 1.5))
    img[:512, 512:] = b
    # C: oval medallion (a plain disc, no relief) above, tile frieze below
    c = np.ones((512, 512, 3)) * np.array(T.rgb("#ece6d6"))
    x, y = (U - 0.5) * 1.0, (V - 0.62) * 1.0
    e = np.sqrt((x / 0.42) ** 2 + (y / 0.33) ** 2)
    ang = np.arctan2(y / 0.33, x / 0.42)
    for k, col in ((1.0, "#8d4a40"), (0.78, "#f0ebde"), (0.66, "#c3a87d")):
        T.paint(c, col, T.cover((e - k) * 0.35, px * 1.5))
    T.paint(c, "#a89a86", np.where((e > 0.8) & (e < 1.0), T.cover(np.abs((ang * 20 / math.pi) % 1 - 0.5) - 0.07, 0.05), 0))
    T.paint(c, "#a98d62", T.cover(np.hypot(x + 0.03, y + 0.05) - 0.11, 0.06) * 0.6)
    f = V < 0.22
    fx, fy = (U * 14) % 1 - 0.5, (V / 0.22 * 3) % 1 - 0.5
    fr = np.ones((512, 512, 3)) * np.array(T.rgb("#a3abab"))
    T.paint(fr, "#5d6f7c", T.cover(np.abs(np.hypot(fx, fy) - 0.3) - 0.09, 0.06))
    T.paint(fr, cream, T.cover(np.abs(fx) + np.abs(fy) - 0.16, 0.06))
    c[f] = fr[f]
    img[512:, :512] = c
    # D: left half shutters behind the arched windows, right half lattice vent
    d = np.ones((512, 512, 3)) * np.array(T.rgb("#b9c1bb"))
    lx = U * 2
    y = (V * 34) % 1
    T.paint(d, "#5f6e6c", T.cover(np.abs(y - 0.5) - 0.16, 0.12))
    for xx in (0.03, 0.5, 0.97):
        T.paint(d, "#e4dfd0", T.cover(np.abs(lx - xx) - 0.028, 0.008))
    for yy in (0.02, 0.2, 0.38, 0.49, 0.68, 0.84):
        T.paint(d, "#e4dfd0", np.where(lx < 1, T.cover(np.abs(V - yy) - (0.016 if yy == 0.49 else 0.007), 0.004), 0))
    lat = np.ones((512, 512, 3)) * np.array(T.rgb("#2c2a27"))
    p, q = (lx - 1) * 3 + V * 5, (lx - 1) * 3 - V * 5
    T.paint(lat, "#ece6d6", np.maximum(T.cover(np.abs(p % 1 - 0.5) - 0.17, 0.05), T.cover(np.abs(q % 1 - 0.5) - 0.17, 0.05)))
    d[lx > 1] = lat[lx > 1]
    img[512:, 512:] = d
    return T.TexSet(img, np.zeros((1024, 1024)), 0.5, (1.0, 1.0))


PIC = {"panel": (0, 0.5, 0.5, 1), "round": (0.5, 0.5, 1, 1), "oval": (0.02, 0.13, 0.48, 0.49), "frieze": (0.0, 0.0, 0.5, 0.11), "shutter": (0.5, 0, 0.75, 0.5),
       "lattice": (0.75, 0, 1, 0.5)}


def specs():
    clay = ("#8f5c45", "#7d4d3a", "#9d6a50", "#744535", "#96614a", "#8a5638")
    st = T.stucco(512, 3.0, "#ebe4d3", 11, dash=0.15, mottle=0.03, relief=0.0016)
    return {
        "stucco": dict(tex=st, rough=0.92, normal=0.8),
        "roof": dict(tex=T.barrel_tile(512, colors=clay, profile=1.0, weather=0.16), rough=0.86, far="roof_flat"),
        "roof_flat": dict(tex=T.barrel_tile(512, colors=clay, profile=1.0, weather=0.16), rough=0.86),
        "glass": dict(color="#2c383c", rough=0.08, metal=0.8),
        "frame": dict(color="#ddd5c4", rough=0.6, far="stucco"),
        "brick": dict(tex=T.brick(512, 8, 24, colors=("#8a4536", "#7b3c30", "#97503e", "#6f362c")), rough=0.9),
        "atlas": dict(tex=atlas(), rough=0.45, far="brick"),
        "wood": dict(color="#6b4c3a", rough=0.8, far="brick"),
        "dark": dict(color="#26262a", rough=0.6, metal=0.3, far="glass"),
    }


# --------------------------------------------------------------------------------------------------- pieces
def pic(m, wf, s0, s1, z0, z1, o, name):
    a, b, c, d = PIC[name]
    m.poly([wf.P(s0, z0, o), wf.P(s1, z0, o), wf.P(s1, z1, o), wf.P(s0, z1, o)], "atlas", wf.n3(), uv=[(a, b), (c, b), (c, d), (a, d)])


def sash(s, z0, z1, w=0.95, bars=(1, 3)):
    return Op(s, w, z0, z1, depth=0.17, bars=bars, frame=0.07)


def sills(m, wf, ops):
    if m.lod:
        return
    for o in ops:
        if o.fill == "window":
            m.wbox(wf, o.a - 0.09, o.b + 0.09, 0.0, 0.08, o.z0 - 0.1, o.z0, "stucco", skip="K")
            z = (o.z0 + o.z1) / 2
            m.wbox(wf, o.a, o.b, -0.17, -0.12, z - 0.035, z + 0.035, "frame", skip="KLR")


def eave(m, ring, wall, z, top, h=0.2):
    """Boxed eave: soffit from the wall out to the roof edge and a board under the tiles. Both rings counter-clockwise."""
    n = len(ring)
    for i in range(n):
        a, b, c, d = ring[i], ring[(i + 1) % n], wall[(i + 1) % n], wall[i]
        m.poly([(*a, z), (*b, z), (*c, z), (*d, z)], "wood", (0, 0, -1))
        wf = WF(a, b)
        m.poly([wf.P(0, z), wf.P(wf.L, z), wf.P(wf.L, top), wf.P(0, top)], "wood", wf.n3())


def hip(m, u0, u1, v0, v1, z, ridge, s_run, n_run, corr=True):
    """Hipped roof with its ridge along v. s_run, n_run: plan depth of the two hips."""
    half = (u1 - u0) / 2.0
    um, L = u0 + half, v1 - v0
    sl = (ridge - z) / half
    kw = dict(corrugate=corr, tex=ROOFTEX, flat_mat="roof_flat")
    m.roof((u0, v1), (u0, v0), z, sl, half, "roof", hi=[(0, 0), (n_run, half), (L - s_run, half), (L, 0)], **kw)
    m.roof((u1, v0), (u1, v1), z, sl, half, "roof", hi=[(0, 0), (s_run, half), (L - n_run, half), (L, 0)], **kw)
    m.roof((u1, v1), (u0, v1), z, (ridge - z) / n_run, n_run, "roof", hi=[(0, 0), (half, n_run), (2 * half, 0)], **kw)
    m.roof((u0, v0), (u1, v0), z, (ridge - z) / s_run, s_run, "roof", hi=[(0, 0), (half, s_run), (2 * half, 0)], **kw)
    t = 0.05
    if L - s_run - n_run > 0.05:
        m.ridge_tiles((um, v0 + s_run, ridge + t), (um, v1 - n_run, ridge + t), "roof" if m.lod == 0 else "roof_flat")
    for c, e in (((u0, v0), v0 + s_run), ((u1, v0), v0 + s_run), ((u0, v1), v1 - n_run), ((u1, v1), v1 - n_run)):
        m.ridge_tiles((c[0], c[1], z + t), (um, e, ridge + t), "roof" if m.lod == 0 else "roof_flat")


def gable(m, u0, u1, v0, v1, z0, z1, vr, ridge):
    """Gabled roof with its ridge along u at v = vr; eaves v0 at z0 and v1 at z1. Closed rake at u0."""
    kw = dict(tex=ROOFTEX, flat_mat="roof_flat")
    m.roof((u0, v0), (u1, v0), z0, (ridge - z0) / (vr - v0), vr - v0, "roof", **kw)
    m.roof((u1, v1), (u0, v1), z1, (ridge - z1) / (v1 - vr), v1 - vr, "roof", **kw)
    r = "roof" if m.lod == 0 else "roof_flat"
    m.ridge_tiles((u0, vr, ridge + 0.05), (u1, vr, ridge + 0.05), r)
    for v, z in ((v0, z0), (v1, z1)):
        m.ridge_tiles((u0 + 0.08, v, z + 0.03), (u0 + 0.08, vr, ridge + 0.05), r, r=0.12)
        a, b, c, d = (u0, v, z - 0.16), (u0, vr, ridge - 0.16), (u0, vr, ridge + 0.05), (u0, v, z + 0.05)
        m.poly([a, b, c, d], "wood", (-1, 0, 0))
        k = u0 + 0.35
        m.poly([a, b, (k, vr, ridge - 0.16), (k, v, z - 0.16)], "wood", (0, 0, -1))


def eave_line(m, p, q, z, depth):
    """Board and soffit under one straight eave p -> q (outside on the right), wall `depth` behind it."""
    wf = WF(p, q)
    m.poly([wf.P(0, z - 0.18), wf.P(wf.L, z - 0.18), wf.P(wf.L, z), wf.P(0, z)], "wood", wf.n3())
    m.poly([wf.P(0, z - 0.18), wf.P(wf.L, z - 0.18), wf.P(wf.L, z - 0.18, -depth), wf.P(0, z - 0.18, -depth)], "wood", (0, 0, -1))


GLYPH = {"C": [((3.8, 5.2), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (3.8, 0.8))], "E": [((3.6, 6), (0, 6), (0, 0), (3.6, 0)), ((0, 3), (3.2, 3))],
         "N": [((0, 0), (0, 6), (4, 0), (4, 6))], "T": [((0, 6), (4, 6)), ((2, 6), (2, 0))], "R": [((0, 0), (0, 6), (3, 6), (3.8, 5), (3.8, 4), (3, 3), (0, 3)), ((2, 3), (4, 0))],
         "A": [((0, 0), (2, 6), (4, 0)), ((0.8, 2), (3.2, 2))], "L": [((0, 6), (0, 0), (3.6, 0))],
         "S": [((3.8, 5.2), (3, 6), (1, 6), (0, 5), (0.4, 3.6), (3.4, 2.5), (4, 1.2), (3, 0), (1, 0), (0, 0.9))],
         "O": [((1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0))], "M": [((0, 0), (0, 6), (2.3, 1.2), (4.6, 6), (4.6, 0))],
         "B": [((0, 0), (0, 6), (3, 6), (3.7, 5.2), (3.7, 3.9), (3, 3.1), (0, 3.1)), ((3, 3.1), (4, 2.3), (4, 0.8), (3, 0), (0, 0))],
         "U": [((0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6))], "I": [((0.4, 0), (0.4, 6))], "D": [((0, 0), (0, 6), (2.6, 6), (4, 4.6), (4, 1.4), (2.6, 0), (0, 0))],
         "G": [((3.8, 5.2), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2.7), (2.4, 2.7))]}


def text(m, wf, s, z, word, h, o=0.05):
    """Dark metal letters, `h` tall, centred at s, foot at z."""
    k = h / 6.0
    wid = [max(q[0] for st in GLYPH[c] for q in st) + 1.5 for c in word]
    x = s - (sum(wid) - 1.5) * k / 2
    for c, w in zip(word, wid):
        for st in GLYPH[c]:
            for (x0, y0), (x1, y1) in zip(st, st[1:]):
                d = math.hypot(x1 - x0, y1 - y0)
                tx, ty = (x1 - x0) / d * 0.42, (y1 - y0) / d * 0.42
                q = [(x0 - tx + ty, y0 - ty - tx), (x1 + tx + ty, y1 + ty - tx), (x1 + tx - ty, y1 + ty + tx), (x0 - tx - ty, y0 - ty + tx)]
                m.poly([wf.P(x + a * k, z + b * k, o) for a, b in q], "dark", wf.n3())
        x += w * k


def arch_window(m, wf, s, hw, z0, spring, brick=0.165):
    """One tall window of the gable: shutters behind an arch, brick surround, tile panel underneath."""
    crown = spring + hw
    if m.lod == 0:
        seg = m.arc_seg
        loop = [(s - hw, z0), (s + hw, z0)] + [(s + hw * math.cos(math.pi * k / seg), spring + hw * math.sin(math.pi * k / seg)) for k in range(seg + 1)]
        a, b, c, d = PIC["shutter"]
        m.poly([wf.P(x, z, -0.12) for x, z in loop], "atlas", wf.n3(), uv=[(a + (c - a) * (x - s + hw) / (2 * hw), b + (d - b) * (z - z0) / (crown - z0)) for x, z in loop])
        pic(m, wf, s - hw, s + hw, 0.5, z0 - 0.08, 0.02, "panel")
        m.wbox(wf, s - hw - 0.02, s + hw + 0.02, 0, 0.09, z0 - 0.09, z0, "frame", skip="K")
    m.arch_ring(wf, s, spring, hw, hw + brick, "brick", out=0.05, legs_to=0.45, uv="radial", tex=(1.63, 1.6))


def belfry(m):
    """Open bell stage: four walls with twin arches, seen through from side to side."""
    zf, zt, t = 11.35, 14.45, 0.38
    faces = [((TU0, TV1), (TU0, TV0)), ((TU0, TV0), (TU1, TV0)), ((TU1, TV0), (TU1, TV1)), ((TU1, TV1), (TU0, TV1))]
    for p, q in faces:
        wf = WF(p, q)
        c = wf.L / 2
        if m.lod:
            m.wall(wf, zf - 0.1, zt, "stucco", [Op(c - 0.48, 0.72, zf + 0.1, 13.85, "arch", fill="dark"), Op(c + 0.48, 0.72, zf + 0.1, 13.85, "arch", fill="dark")])
            continue
        ops = lambda L: [Op(L / 2 - 0.48, 0.72, zf + 0.1, 13.85, "arch", fill="none", depth=t), Op(L / 2 + 0.48, 0.72, zf + 0.1, 13.85, "arch", fill="none", depth=t)]  # noqa: E731
        m.wall(wf, zf - 0.1, zt, "stucco", ops(wf.L))
        inner = WF(wf.P(wf.L - t, 0, -t)[:2], wf.P(t, 0, -t)[:2])
        back = ops(inner.L)
        for o in back:
            o.depth = 0.0
        m.wall(inner, zf - 0.1, zt, "stucco", back)
        cols = []                                       # tiles fill the wall around the two arch heads
        for k in (-1, 1):
            a = [math.pi * i / 10 for i in range(11)]
            cols += [(c + k * 0.48 - 0.36 * math.cos(x), 13.49 + 0.36 * math.sin(x)) for x in a]
        cols = [(c - 0.98, 13.49)] + cols + [(c + 0.98, 13.49)]
        f0, f1, f2, f3 = PIC["frieze"]
        for (s0, y0), (s1, y1) in zip(cols, cols[1:]):
            q = [(s0, y0), (s1, y1), (s1, 14.38), (s0, 14.38)]
            uv = [(f0 + (f2 - f0) * (x - c + 0.98) / 1.96 * 0.75, f1 + (f3 - f1) * (z - 13.49) / 0.89 * 1.0) for x, z in q]
            m.poly([wf.P(x, z, 0.02) for x, z in q], "atlas", wf.n3(), uv=uv)
        m.cyl(wf.P(c, zf + 0.1, -0.12), wf.P(c, 13.4, -0.12), 0.1, "frame", 10)
        m.wbox(wf, c - 0.16, c + 0.16, -0.3, 0.04, 13.38, 13.52, "frame", skip="")
    if m.lod == 0:
        m.poly([(TU0, TV0, zf), (TU1, TV0, zf), (TU1, TV1, zf), (TU0, TV1, zf)], "stucco", (0, 0, 1))
        m.poly([(TU0, TV0, zt - 0.02), (TU1, TV0, zt - 0.02), (TU1, TV1, zt - 0.02), (TU0, TV1, zt - 0.02)], "wood", (0, 0, -1))


def balcony(m, wf, c, z):
    m.wbox(wf, c - 1.18, c + 1.18, -0.05, 0.62, z - 0.1, z, "stucco", skip="K")
    if m.lod:
        m.poly([wf.P(c - 1.15, z, 0.6), wf.P(c + 1.15, z, 0.6), wf.P(c + 1.15, z + 0.12, 0.6), wf.P(c - 1.15, z + 0.12, 0.6)], "dark", wf.n3())
        m.poly([wf.P(c - 1.15, z + 0.9, 0.6), wf.P(c + 1.15, z + 0.9, 0.6), wf.P(c + 1.15, z + 1.0, 0.6), wf.P(c - 1.15, z + 1.0, 0.6)], "dark", wf.n3())
        return
    for za, zb in ((z + 0.06, z + 0.1), (z + 0.96, z + 1.02)):
        m.wbox(wf, c - 1.15, c + 1.15, 0.56, 0.6, za, zb, "dark")
        for s in (c - 1.15, c + 1.11):
            m.wbox(wf, s, s + 0.04, 0.0, 0.58, za, zb, "dark", skip="K")
    for i in range(17):
        s = c - 1.13 + 2.26 * i / 16
        w = 0.022 if i % 16 == 0 else 0.011
        m.wbox(wf, s - w, s + w, 0.57, 0.59, z - 0.02, z + 1.0, "dark", skip="TB")
    for o in (0.14, 0.28, 0.42):
        for s in (c - 1.13, c + 1.13):
            m.wbox(wf, s - 0.011, s + 0.011, o, o + 0.022, z - 0.02, z + 1.0, "dark", skip="TB")
    for s in (c - 1.0, c + 1.0):                        # scroll brackets
        for (o0, z0), (o1, z1) in zip([(0.0, -0.75), (0.12, -0.62), (0.2, -0.45), (0.42, -0.25), (0.55, -0.1)], [(0.12, -0.62), (0.2, -0.45), (0.42, -0.25), (0.55, -0.1)]):
            a, b = wf.P(s, z + z0, o0), wf.P(s, z + z1, o1)
            m.cyl(a, b, 0.022, "dark", 5)


def tower(m):
    west = WF((TU0, TV1), (TU0, TV0))
    c = west.L / 2
    door = Op(c, 2.5, PORCH, 3.75, "arch", fill="none", depth=1.1)
    win = Op(c, 1.5, 5.75, 6.95, depth=0.17, bars=(3, 1), frame=0.07)
    # door and window share the wall's centre line, so the wall is cut in two at z = 5
    m.wall(west, LOW, 5.0, "stucco", [door], name="tower_low")
    m.wall(west, 5.0, 11.25, "stucco", [win], name="tower_mid")
    sills(m, west, [win])
    back = -1.1 if m.lod == 0 else 0.02
    seg = m.arc_seg
    spring = 3.75 - 1.25
    loop = [(c - 1.25, PORCH), (c + 1.25, PORCH)] + [(c + 1.25 * math.cos(math.pi * k / seg), spring + 1.25 * math.sin(math.pi * k / seg)) for k in range(seg + 1)]
    m.poly([west.P(s, z, back) for s, z in loop], "frame", west.n3())
    if m.lod == 0:
        for i in (-1, 1):                               # two glazed leaves and a fan light
            a, b = sorted((c + i * 0.06, c + i * 1.1))
            m.poly([west.P(a, 0.35, back + 0.02), west.P(b, 0.35, back + 0.02), west.P(b, 2.2, back + 0.02), west.P(a, 2.2, back + 0.02)], "glass", west.n3())
            for zz in (0.97, 1.58):
                m.wbox(west, a, b, back + 0.01, back + 0.04, zz - 0.02, zz + 0.02, "frame", skip="KLR")
            m.wbox(west, c + i * 0.14 - 0.02, c + i * 0.14 + 0.02, back + 0.02, back + 0.09, 0.95, 1.25, "dark", skip="K")
        fan = [(c - 1.1, 2.5)] + [(c - 1.1 * math.cos(math.pi * k / 16), 2.5 + 1.1 * math.sin(math.pi * k / 16)) for k in range(17)]
        m.poly([west.P(s, z, back + 0.02) for s, z in fan], "glass", west.n3())
        for s in (-0.55, 0.0, 0.55):
            m.wbox(west, c + s - 0.02, c + s + 0.02, back + 0.01, back + 0.04, 2.5, 2.5 + math.sqrt(1.21 - s * s), "frame", skip="KTB")
        m.wbox(west, c - 1.24, c + 1.24, 0.0, 0.12, LOW + 0.5, PORCH, "stucco", skip="KB")
        pic(m, west, c - 0.32, c + 0.32, 9.45, 10.3, 0.03, "panel")
    south = WF((TU0, TV0), (TU1, TV0))
    small = Op(2.2, 0.75, 5.6, 6.7, depth=0.17, bars=(1, 1), frame=0.07)
    m.wall(south, LOW, 11.25, "stucco", [small], name="tower_south")
    m.wall(WF((TU1, TV0), (TU1, TV1)), 8.0, 11.25, "stucco")
    m.wall(WF((TU1, TV1), (TU0, TV1)), 5.0, 11.25, "stucco")
    belfry(m)
    balcony(m, west, c, 11.42)
    o = 0.36
    ring = [(TU0 - o, TV0 - o), (TU1 + o, TV0 - o), (TU1 + o, TV1 + o), (TU0 - o, TV1 + o)]
    wall = [(TU0, TV0), (TU1, TV0), (TU1, TV1), (TU0, TV1)]
    eave(m, ring, wall, 14.4, 14.6)
    n = (TV1 - TV0) / 2 + o - 0.02
    hip(m, ring[0][0], ring[1][0], ring[0][1], ring[2][1], 14.58, 15.85, n, n)
    # chimney against the north-east corner
    cu, cv, w = -5.45, 35.2, 0.68
    m.box(cu - w, cu + w, cv - w, cv + w, 5.0, 16.6, "stucco", skip="TB")
    prof = [(w, 16.6), (w + 0.12, 16.85), (w + 0.12, 18.05)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for (ax, ay), (bx, by) in (((-1, 1), (-1, -1)), ((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1))):
            m.poly([(cu + ax * r0, cv + ay * r0, z0), (cu + bx * r0, cv + by * r0, z0), (cu + bx * r1, cv + by * r1, z1), (cu + ax * r1, cv + ay * r1, z1)], "stucco",
                   (ax + bx, ay + by, 0))
    r = w + 0.12
    for p, q in (((cu - r, cv + r), (cu - r, cv - r)), ((cu - r, cv - r), (cu + r, cv - r)), ((cu + r, cv - r), (cu + r, cv + r)), ((cu + r, cv + r), (cu - r, cv + r))):
        wf = WF(p, q)
        lp = [(r - 0.16, 17.2), (r + 0.16, 17.2)] + [(r + 0.16 * math.cos(math.pi * k / 6), 17.65 + 0.16 * math.sin(math.pi * k / 6)) for k in range(7)]
        m.poly([wf.P(s, z, 0.015) for s, z in lp], "dark", wf.n3())
    hip(m, cu - r - 0.1, cu + r + 0.1, cv - r - 0.1, cv + r + 0.1, 18.05, 18.5, r + 0.08, r + 0.08, corr=False)


def wing(m):
    up, lo = (5.05, 7.25), (1.25, 3.45)
    pair = lambda s, z: [sash(s - 0.56, *z), sash(s + 0.56, *z)]  # noqa: E731
    # lawn side, from the tower southwards (photo: rhythm slightly irregular)
    west = WF((U0, V1), (U0, V0))
    t = V1 - TV0
    top = [sash(t + 1.5, *up), sash(t + 4.6, 5.6, 7.1, 0.95, (1, 2))]
    for s in (9.3, 13.6, 21.6, 25.8, 30.0, 34.2):
        top += pair(t + s, up)
    top += [sash(t + 17.6, *up), sash(t + 38.4, *up), sash(t + 42.0, *up), sash(t + 45.6, *up)]
    low = [sash(t + s, *lo) for s in (1.5, 3.3, 8.3, 10.1, 17.6, 25.0, 26.8, 30.0, 34.2)] + pair(t + 13.6, lo) + pair(t + 21.6, lo)
    m.wall(west, 4.2, 8.2, "stucco", top, name="lawn_upper")
    m.wall(west, LOW, 4.2, "stucco", low, name="lawn_lower")
    sills(m, west, top + low)
    if m.lod == 0:
        pic(m, west, t + 5.3, t + 5.95, 1.35, 3.1, 0.02, "lattice")
    # palm walk side: narrow windows in groups of 2, 4 and 5
    east = WF((U1, V0), (U1, V1))
    groups = [(29.9, 2), (33.4, 5), (40.7, 2), (19.7, 5), (16.05, 2), (9.95, 4), (2.8, 5), (-0.85, 2), (-6.95, 4), (-14.1, 5), (-16.7, 1)]
    vs = [v + 1.15 * i for v, n in groups for i in range(n)]
    top = [sash(v - V0, 5.05, 7.4, 0.8, (1, 3)) for v in vs + [EDOOR - 0.55, EDOOR + 0.6]]
    low = [sash(v - V0, 0.95, 3.3, 0.8, (1, 3)) for v in vs]
    ed = Op(EDOOR - V0, 2.0, LAND, 2.95, fill="none", depth=0.9)
    m.wall(east, 4.2, 8.2, "stucco", top, name="walk_upper")
    m.wall(east, LOW, 4.2, "stucco", low + [ed], name="walk_lower")
    sills(m, east, top + low)
    doors(m, east, ed, 2)
    # north end: four narrow windows left and right of a round-headed door, medallion and letters over it
    north = WF((U1, V1), (U0, V1))
    c = U1 - NDOOR
    off = [2.3, 3.5, 4.7, 5.9]
    ss = [c + k * o for o in off for k in (-1, 1)]
    top = [sash(s, 5.05, 7.35, 0.66, (1, 3)) for s in ss + [c]]
    low = [sash(s, 1.0, 3.3, 0.66, (1, 3)) for s in ss]
    nd = Op(c, 1.3, -0.1, 2.75, "arch", fill="door", depth=0.45, bars=(1, 0), frame=0.09, door_mat="wood")
    m.wall(north, 4.2, 8.2, "stucco", top, name="north_upper")
    m.wall(north, LOW, 4.2, "stucco", low + [nd], name="north_lower")
    sills(m, north, top + low)
    if m.lod == 0:
        pic(m, north, c - 0.42, c + 0.42, 4.05, 4.7, 0.02, "oval")
        for i, w in enumerate(("CENTRAL", "CLASSROOM", "BUILDING")):
            text(m, north, c, 3.68 - 0.27 * i, w, 0.17)
    m.wall(WF((U0, V0), (U1, V0)), 5.0, 8.2, "stucco")
    o = 0.42
    ring = [(U0 - o, V0 - o), (U1 + o, V0 - o), (U1 + o, V1 + o), (U0 - o, V1 + o)]
    eave(m, ring, [(U0, V0), (U1, V0), (U1, V1), (U0, V1)], 7.92, 8.12)
    hip(m, ring[0][0], ring[1][0], ring[0][1], ring[2][1], 8.1, 12.15, 8.6, 9.25)
    m.box(2.6, 4.2, 14.5, 17.4, 11.3, 12.85, "stucco", skip="TB")        # vent house on the ridge
    hip(m, 2.4, 4.4, 14.3, 17.6, 12.85, 13.3, 0.95, 0.95, corr=False)
    if m.lod == 0:                                      # downpipes
        for wf, ps in ((east, (-8.2, 8.4, 25.2, 32.2)), ):
            for v in ps:
                m.wbox(wf, v - V0 - 0.05, v - V0 + 0.05, 0, 0.1, LOW, 7.95, "frame", skip="KTB")
        for s in (t + 7.1, t + 19.3, t + 32.2, t + 0.15):
            m.wbox(west, s - 0.05, s + 0.05, 0, 0.1, LOW, 7.95, "frame", skip="KTB")


def doors(m, wf, op, leaves):
    """Glazed doors at the back of a deep opening made with fill="none"."""
    o = -op.depth if m.lod == 0 else 0.01
    m.poly([wf.P(op.a, op.z0, o), wf.P(op.b, op.z0, o), wf.P(op.b, op.z1, o), wf.P(op.a, op.z1, o)], "frame", wf.n3())
    zt = min(op.z1 - 0.1, op.z0 + 2.25)
    w = (op.w - 0.1) / leaves
    for i in range(leaves):
        a, b = op.a + 0.05 + w * i + 0.1, op.a + 0.05 + w * (i + 1) - 0.1
        m.poly([wf.P(a, op.z0 + 0.35, o + 0.02), wf.P(b, op.z0 + 0.35, o + 0.02), wf.P(b, zt - 0.1, o + 0.02), wf.P(a, zt - 0.1, o + 0.02)], "glass", wf.n3())
    if op.z1 - zt > 0.35:
        m.poly([wf.P(op.a + 0.12, zt + 0.08, o + 0.02), wf.P(op.b - 0.12, zt + 0.08, o + 0.02), wf.P(op.b - 0.12, op.z1 - 0.1, o + 0.02), wf.P(op.a + 0.12, op.z1 - 0.1, o + 0.02)],
               "glass", wf.n3())


def hall(m):
    west = WF((HU, V1), (HU, HV))
    rake = [(0.0, 5.72), (west.L / 2, 7.55), (west.L, 5.72)]
    hw, z0, spring = 0.475, 1.79, 4.2
    cs = [2.93, west.L / 2, west.L - 2.93]
    ops = [Op(s, 2 * hw, z0, spring + hw, "arch", depth=0.12, fill="none" if m.lod == 0 else "window") for s in cs]
    m.wall(west, LOW, 5.72, "stucco", ops, top=rake, name="gable")
    for s in cs:
        arch_window(m, west, s, hw, z0, spring)
    e = hw + 0.165                                      # brick and tile blocks at the springing
    for a, b in ((cs[0] - e - 0.34, cs[0] - e), (cs[0] + e, cs[1] - e), (cs[1] + e, cs[2] - e), (cs[2] + e, cs[2] + e + 0.34)):
        m.wall_band(west, a, b, 3.92, 4.34, "brick", out=0.04)
        if m.lod == 0:
            pic(m, west, a + 0.06, b - 0.06, 3.99, 4.27, 0.05, "frieze")
    if m.lod == 0:
        pic(m, west, cs[1] - 0.42, cs[1] + 0.42, 5.65, 6.49, 0.02, "round")
    north = WF((U0, V1), (HU, V1))
    ops = [sash(s + d, 1.45, 4.25, 0.66, (1, 4)) for s in (2.6, 6.9, 11.2) for d in (-0.55, 0.55)]
    m.wall(north, LOW, 5.7, "stucco", ops, name="hall_north")
    sills(m, north, ops)
    south = WF((HU, HV), (TU0 + 0.2, HV))
    ops = [sash(s + d, 1.45, 4.25, 0.66, (1, 4)) for s in (2.8, 7.2) for d in (-0.55, 0.55)]
    m.wall(south, LOW, 5.7, "stucco", ops, name="hall_south")
    sills(m, south, ops)
    gable(m, HU - 0.22, U0, HV - 0.38, V1 + 0.38, 5.62, 5.62, (HV + V1) / 2, 7.65)
    eave_line(m, (U0, V1 + 0.38), (HU - 0.22, V1 + 0.38), 5.62, 0.38)
    eave_line(m, (HU - 0.22, HV - 0.38), (TU0, HV - 0.38), 5.62, 0.38)
    if m.lod == 0:
        for wf, s in ((north, 13.45), (north, 0.12)):
            m.wbox(wf, s - 0.05, s + 0.05, 0, 0.1, LOW, 5.5, "frame", skip="KTB")


def west_wing(m):
    u, v0, v1, vp = -19.6, V0, -10.55, -7.29            # gabled part, and the lean-to on its north side
    west = WF((u, v1), (u, v0))
    ops = [sash(west.L / 2 + d, 1.1, 3.1, 0.9) for d in (-1.6, -0.5, 0.5 + 0.1, 1.7)]
    m.wall(west, LOW, 4.0, "stucco", ops, top=[(0, 4.15), (west.L / 2, 5.55), (west.L, 4.0)], name="west_wing_end")
    sills(m, west, ops)
    s = WF((u, v0), (U0, v0))
    ops = [sash(x, 1.1, 3.1, 0.9) for x in (1.8, 3.0, 5.6, 6.8, 9.4, 10.6)]
    m.wall(s, LOW, 4.0, "stucco", ops, name="west_wing_south")
    sills(m, s, ops)
    m.wall(WF((U0, v1), (u, v1)), 2.0, 4.2, "stucco")
    gable(m, u - 0.2, U0, v0 - 0.35, v1 + 0.3, 3.9, 4.1, (v0 + v1) / 2, 5.65)
    eave_line(m, (u - 0.2, v0 - 0.35), (U0, v0 - 0.35), 3.9, 0.35)
    n = WF((U0, vp), (u, vp))
    ops = [sash(x, 0.85, 1.95, 0.9, (1, 1)) for x in (4.6, 5.8, 8.4, 9.6)]
    d = Op(1.9, 1.1, 0.05, 2.12, fill="door", depth=0.15, bars=(1, 0), door_mat="wood")
    m.wall(n, LOW, 2.4, "stucco", ops + [d], name="leanto_north")
    sills(m, n, ops)
    m.wall(WF((u, vp), (u, v1)), LOW, 2.4, "stucco", top=[(0, 2.4), (v1 * -1 + vp, 3.75)])
    m.roof((U0, vp + 0.3), (u - 0.2, vp + 0.3), 2.3, 0.42, 3.56, "roof", tex=ROOFTEX, flat_mat="roof_flat")
    eave_line(m, (U0, vp + 0.3), (u - 0.2, vp + 0.3), 2.3, 0.3)
    m.poly([(u - 0.2, vp + 0.3, 2.12), (u - 0.2, v1, 3.62), (u - 0.2, v1, 3.85), (u - 0.2, vp + 0.3, 2.33)], "wood", (-1, 0, 0))


def south_part(m):
    u0, u1, v0 = -6.72, 12.06, -45.35
    zw, ze, zr, run = 5.45, 5.5, 7.8, 5.75
    o = 0.4
    west = WF((u0, V0), (u0, v0))
    ops = [sash(west.L - 2.1, 1.1, 3.4, 0.95)]
    m.wall(west, LOW, zw + 0.15, "stucco", ops, name="south_west")
    sills(m, west, ops)
    south = WF((u0, v0), (u1, v0))
    c = 2.84 - u0
    sd = Op(c, 2.0, 0.15, 3.0, fill="none", depth=0.7)
    ops = [sash(c + k * x, 1.1, 3.6, 0.8) for x in (2.6, 3.75, 6.2, 7.35) for k in (-1, 1)]
    m.wall(south, LOW, zw + 0.15, "stucco", ops + [sd], name="south_end")
    sills(m, south, ops)
    doors(m, south, sd, 2)
    east = WF((u1, v0), (u1, V0))
    ops = [sash(v - v0, 0.95, 3.5, 0.8) for a, n in ((-43.4, 4), (-37.4, 5), (-30.2, 4), (-24.2, 4)) for v in [a + 1.15 * i for i in range(n)]]
    m.wall(east, LOW, zw + 0.15, "stucco", ops, name="south_walk")
    sills(m, east, ops)
    # hipped rim around the sunken roof
    a0, a1, b0, L = u0 - o, u1 + o, v0 - o, V0 - v0 + o
    sl = (zr - ze) / run
    kw = dict(tex=ROOFTEX, flat_mat="roof_flat")
    m.roof((a0, V0), (a0, b0), ze, sl, run, "roof", hi=[(0, run), (L - run, run), (L, 0)], **kw)
    m.roof((a1, b0), (a1, V0), ze, sl, run, "roof", hi=[(0, 0), (run, run), (L, run)], **kw)
    W = a1 - a0
    m.roof((a0, b0), (a1, b0), ze, sl, run, "roof", hi=[(0, 0), (run, run), (W - run, run), (W, 0)], **kw)
    r = "roof" if m.lod == 0 else "roof_flat"
    i0, i1, j0 = a0 + run, a1 - run, b0 + run
    for p, q in (((a0, b0, ze + 0.05), (i0, j0, zr + 0.05)), ((a1, b0, ze + 0.05), (i1, j0, zr + 0.05)), ((i0, j0, zr + 0.03), (i1, j0, zr + 0.03)),
                 ((i0, j0, zr + 0.03), (i0, V0, zr + 0.03)), ((i1, j0, zr + 0.03), (i1, V0, zr + 0.03))):
        m.ridge_tiles(p, q, r)
    for p, q in (((i0, j0), (i0, V0)), ((i1, V0), (i1, j0)), ((i1, j0), (i0, j0))):
        wf = WF(p, q)
        m.poly([wf.P(0, 6.1), wf.P(wf.L, 6.1), wf.P(wf.L, zr), wf.P(0, zr)], "stucco", wf.n3())
    m.poly([(i0, j0, 6.15), (i1, j0, 6.15), (i1, V0, 6.15), (i0, V0, 6.15)], "stucco", (0, 0, 1))
    for a, b, c1, d, h in ((0.2, 2.6, -36.5, -33.8, 7.4), (3.2, 5.2, -31.0, -28.2, 7.3), (0.6, 2.4, -25.5, -23.0, 7.2)):
        m.box(a, b, c1, d, 6.1, h, "frame", skip="B")
    eave_line(m, (a0, V0), (a0, b0), ze, o)
    eave_line(m, (a0, b0), (a1, b0), ze, o)
    eave_line(m, (a1, b0), (a1, V0), ze, o)
    # low lean-to on the west
    lu, l0, l1 = -10.67, -41.15, -21.33
    wf = WF((lu, l1), (lu, l0))
    ops = [sash(s, 0.95, 1.95, 0.9, (1, 1)) for s in (2.2, 3.4, 7.6, 8.8, 13.4, 14.6)]
    d = Op(11.1, 1.1, 0.25, 2.2, fill="door", depth=0.15, bars=(1, 0), door_mat="wood")
    m.wall(wf, LOW, 2.55, "stucco", ops + [d], name="leanto_west")
    sills(m, wf, ops)
    for p, q in (((u0, l1), (lu, l1)), ((lu, l0), (u0, l0))):
        e = WF(p, q)
        hi, lo = 4.15, 2.5
        m.wall(e, LOW, lo, "stucco", top=[(0, hi if p[0] == u0 else lo), (e.L, lo if p[0] == u0 else hi)])
    m.roof((lu - 0.35, l1 + 0.2), (lu - 0.35, l0 - 0.2), 2.45, 0.42, 4.3, "roof", **kw)
    eave_line(m, (lu - 0.35, l1 + 0.2), (lu - 0.35, l0 - 0.2), 2.45, 0.35)


RAMP = (12.05, 13.75, 21.2, 25.3, 28.4)                 # u0, u1, foot of the ramp, landing from, landing to
GROUND_E = -0.24


def landing(m):
    u0, u1, vr, v0, v1 = RAMP
    m.box(u0, u1, v0, v1, LOW, LAND, "stucco", skip="WB")
    q = [(u0, vr, GROUND_E - 0.02), (u1, vr, GROUND_E - 0.02), (u1, v0, LAND), (u0, v0, LAND)]
    m.poly(q, "stucco", (0, 0, 1))
    m.poly([(u1, vr, LOW), (u1, v0, LOW), q[2], q[1]], "stucco", (1, 0, 0))
    if m.lod:
        return
    top = lambda v: (GROUND_E + (LAND - GROUND_E) * min(1.0, max(0.0, (v - vr) / (v0 - vr))))  # noqa: E731
    vs = [vr, (vr + v0) / 2, v0, v1 - 0.05]
    for v in vs:
        m.cyl((u1 - 0.06, v, top(v) - 0.1), (u1 - 0.06, v, top(v) + 0.95), 0.022, "dark", 6)
    for a, b in zip(vs, vs[1:]):
        for h in (0.5, 0.95):
            m.cyl((u1 - 0.06, a, top(a) + h), (u1 - 0.06, b, top(b) + h), 0.02, "dark", 6)


def build(lod):
    m = geo.Mesh(NAME, lod)
    if lod:
        m.arc_seg = 6
    wing(m)
    hall(m)
    tower(m)
    west_wing(m)
    south_part(m)
    landing(m)
    return m


def world(u, v):
    return footprint.building(OSM)["frame"].grid_to_game(u, v)


def notch(ring, at, n, width, depth):
    """Cut a doorway recess into a collision outline. at, n: middle of the opening and outward direction, grid."""
    (cx, cz), (nx, nz), (ox, oz) = world(*at), world(*n), world(0, 0)
    d = (nx - ox, nz - oz)
    def bend(i):                                        # distance of a point from the line through its neighbours
        (ax, az), (px, pz), (bx, bz) = ring[i - 1], ring[i], ring[(i + 1) % len(ring)]
        return abs((bx - ax) * (pz - az) - (bz - az) * (px - ax)) / math.hypot(bx - ax, bz - az)

    ring = [p for i, p in enumerate(ring) if bend(i) > 0.05]
    out = []
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        out.append(p)
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        ex, ez = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        s, off = (cx - p[0]) * ex + (cz - p[1]) * ez, (cx - p[0]) * ez - (cz - p[1]) * ex
        if abs(off) < 0.2 and width / 2 < s < L - width / 2:
            for k, deep in ((-1, 0), (-1, 1), (1, 1), (1, 0)):
                w = k * width / 2
                out.append([round(p[0] + (s + w) * ex - d[0] * depth * deep, 2), round(p[1] + (s + w) * ez - d[1] * depth * deep, 2)])
    assert len(out) == len(ring) + 4, "no edge at the door"
    return out


def views():
    g = lambda u, v: [round(c, 1) for c in world(u, v)]  # noqa: E731
    return {
        "lawn_north_west": (*g(-46, 62), 2.2, *g(-6, 28), 6.5, 26, 250, 35),
        "lawn_west": (*g(-52, 10), 2.0, *g(-6, 16), 6.0, 24, 240, 35),
        "tower_door": (*g(-27, 27), 1.7, *g(-8, 31.5), 6.2, 22, 240, 40),
        "north_end": (*g(-4, 57), 1.7, *g(2, 43.8), 4.4, 18, 330, 50),
        "palm_walk": (*g(27, 50), 1.9, *g(12, 14), 4.0, 24, 100, 45),
        "threshold": (*g(-15, 30), 1.6, *g(-9, 32.2), 1.0, 28, 240, 40),
        "belfry": (*g(-20, 38), 9.0, *g(-7.5, 33), 13.4, 32, 270, 35),
        "south_and_roof": (*g(-34, -78), 26, *g(-2, -14), 4.0, 26, 200, 45),
    }


def main():
    args = paths.script_args()
    scene.reset()
    b = footprint.building(OSM)
    fr, man = b["frame"], b["manifest"]
    base, sp, budgets, objs = man["baseY"], specs(), {}, {}
    for lod in (0, 1):
        m = build(lod)
        if lod:
            kit.merge_far(m, sp)
        lib, size = kit.library(NAME, sp, TEX, far=lod == 1)
        m.to_object(fr, lib, scene.collection(NAME + ("_lod1" if lod else "")), tex_scale=size)
        objs[lod] = m.objects
        file = NAME + ("_lod1" if lod else "")
        budgets[file] = kit.export(NAME + "/build.py", file, m.objects)
    for o in objs[1]:
        o.hide_render = True
    scene.save_blend(paths.landmark(NAME, NAME + ".blend"))
    ring = [[round(x, 2), round(z, 2)] for x, z in b["ring"]]
    tv = (TV0 + TV1) / 2
    ring = notch(notch(ring, (TU0, tv), (-1, 0), 2.4, 1.0), (U1, EDOOR), (1, 0), 1.9, 0.8)
    kit.write_json(HERE, "override.json", {"w%d" % OSM: kit.override(base, NAME, [ring])})
    u0, u1, vr, v0, v1 = RAMP
    y = lambda h: round(base + h, 2)  # noqa: E731
    (x0, z0), (x1, z1), (p0, q0), (p1, q1), (e0, f0), (e1, f1) = kit.game(fr, [(12.9, vr), (12.9, v0), (u1 - 0.06, vr), (u1 - 0.06, v0), (u1 - 0.06, v0), (u1 - 0.06, v1)])
    kit.write_json(HERE, "structure.json", {"building": "w%d" % OSM, "floors": [
        {"id": "tower porch", "ring": kit.game(fr, [(TU0 - 0.12, tv - 1.25), (TU0 + 1.1, tv - 1.25), (TU0 + 1.1, tv + 1.25), (TU0 - 0.12, tv + 1.25)]), "y": y(PORCH)},
        {"id": "palm walk landing", "ring": kit.game(fr, [(u0 - 0.9, v0), (u1, v0), (u1, v1), (u0 - 0.9, v1)]), "y": y(LAND)},
        {"id": "palm walk ramp", "ring": kit.game(fr, [(u0, vr), (u1, vr), (u1, v0), (u0, v0)]), "slope": [x0, z0, y(GROUND_E), x1, z1, y(LAND)]}],
        "walls": [[p0, q0, p1, q1, y(GROUND_E), y(LAND + 1.0)], [e0, f0, e1, f1, y(LAND), y(LAND + 1.0)]], "blocks": []})
    def door(name, u, v, n, w, z, src):
        a, c = fr.grid_to_blender(*n)
        return {"name": name, "at": kit.game(fr, [(u, v)])[0], "floorY": y(z), "bearingDeg": round(math.degrees(math.atan2(a, c)) % 360, 1), "width": w, "source": src}

    dd = [door("tower, main door", TU0, (TV0 + TV1) / 2, (-1, 0), 2.2, PORCH, "photo"), door("palm walk", U1, EDOOR, (1, 0), 1.8, LAND, "photo"),
          door("north end", NDOOR, V1, (0, 1), 1.1, -0.1, "photo"), door("south end", 2.84, -45.35, (0, -1), 1.8, 0.15, "2024 map, look estimated"),
          door("lean-to by the west wing", U0 - 1.9, -7.29, (0, 1), 1.0, 0.05, "estimated"), door("lean-to of the south part", -10.67, -32.43, (-1, 0), 1.0, 0.25, "estimated")]
    kit.write_json(HERE, "dims.json", {"budgets": budgets, "doors": dd})
    if "--no-preview" in args:
        return
    far = "--lod1" in args
    for lod in (0, 1):
        for o in objs[lod]:
            o.hide_render = lod != (1 if far else 0)
    VIEWS = views()
    pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(VIEWS)
    kit.shoot(NAME, man["anchor"][0], man["anchor"][2], base, {k: v for k, v in VIEWS.items() if any(k.startswith(p) for p in pick)}, {"w%d" % OSM}, tag="_far" if far else "")


if __name__ == "__main__":
    main()
