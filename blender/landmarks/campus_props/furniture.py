"""Campus furniture that the nature kit does not have yet, in exactly its file format so the same instancing draws it.

The mesh kit, material and exporter come from blender/nature/furniture/build_furniture.py (read its header for the
format): one mesh, one material called "furniture", COLOR_0 = linear albedo x occlusion with the lamp mask in alpha,
TEXCOORD_0 = (metalness, roughness), front toward +Z in the game, origin at the middle of the footprint. Only the file
names differ: <name>.glb and <name>_lod1.glb. Lamps carry an empty "light_<name>" where the bulb is.
"""
import json
import math
import os
import random
import sys

import bpy

import kit

sys.path.insert(0, os.path.join(kit.REPO, "blender", "nature", "furniture"))
import build_furniture as bf  # noqa: E402

V, Mat, TAU, PI = bf.V, bf.Mat, bf.TAU, bf.PI


def srgb(c, rough, metal=0.0, emit=0.0):
    return Mat(tuple(float(x) for x in kit.texgen.to_linear(kit.texgen.rgb(c))), metal, rough, emit)


CAST = bf.M_CAST
LENS = Mat((0.85, 0.84, 0.78), 0.0, 0.35, 1.0)
LENS_OFF = Mat((0.78, 0.78, 0.74), 0.0, 0.25)
GOLD, BLUE = srgb("#d9a02c", 0.85), srgb("#27568f", 0.85)
GREY = srgb("#8f9291", 0.5)
SKY = srgb("#4a9ccf", 0.45)
CONCRETE = srgb("#b3aea3", 0.9)
SAND = srgb("#c2ad88", 0.9)
SAND_CAP = srgb("#b7a27e", 0.85)
BRONZE = srgb("#4b3b2b", 0.5, 0.5)
BIN_BLUE = srgb("#2f69a8", 0.6)
LID = srgb("#2a2d30", 0.55)
DARK = Mat((0.012, 0.012, 0.012), 0.0, 0.9)
SOIL = srgb("#4a3d30", 1.0)
LEAF_A, LEAF_B = srgb("#56703a", 0.7), srgb("#6f8747", 0.7)
RED = srgb("#b5302a", 0.4)
STEEL = Mat((0.55, 0.56, 0.57), 1.0, 0.4)


def ngon(r, n, z, phase=0.0, c=(0.0, 0.0)):
    return [V(c[0] + r * math.cos(phase + TAU * j / n), c[1] + r * math.sin(phase + TAU * j / n), z) for j in range(n)]


def rect(hx, hy, z, c=(0.0, 0.0), ch=0.0):
    if ch <= 0:
        return [V(c[0] + x, c[1] + y, z) for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    pts = [(-hx + ch, -hy), (hx - ch, -hy), (hx, -hy + ch), (hx, hy - ch), (hx - ch, hy), (-hx + ch, hy), (-hx, hy - ch), (-hx, -hy + ch)]
    return [V(c[0] + x, c[1] + y, z) for x, y in pts]


def block(k, hx, hy, z0, z1, mat, label, c=(0.0, 0.0), ch=0.0, caps=(False, True)):
    k.grid([rect(hx, hy, z0, c, ch), rect(hx, hy, z1, c, ch)], mat, label, cap0=caps[0], cap1=caps[1], crease_u=30.0, crease_v=50.0)


def bar(k, p, q, r, mat, label, n=6):
    """Round bar between two points, closed ends."""
    d = q - p
    xf = bf.Matrix.Translation(p) @ V(0, 0, 1).rotation_difference(d.normalized()).to_matrix().to_4x4()
    k.lathe([(r, 0.0), (r, d.length)], n, mat, label, xf=xf, cap0=True, cap1=True, crease_v=None)


def fluted(k, prof, flutes, mat, label, depth=0.12):
    """Turned shaft with flutes: prof = [(radius, z)]."""
    rings = [[V((r if j % 2 == 0 else r * (1 - depth)) * math.cos(TAU * j / (2 * flutes)), (r if j % 2 == 0 else r * (1 - depth)) * math.sin(TAU * j / (2 * flutes)), z)
              for j in range(2 * flutes)] for r, z in prof]
    k.grid(rings, mat, label, crease_u=None, v_flags={j: j % 2 == 0 for j in range(2 * flutes)})


# ------------------------------------------------------------------------------------------------- lamps
def lamp_foot(k, h, r0, r1):
    """Flared fluted pedestal up to height h, ending in a collar; returns the height where the plain post starts."""
    if k.lod:
        k.lathe([(r0, 0.0), (r0, 0.10, 'h'), (r0 * 0.78, 0.18, 's'), (r1 * 1.5, h, 'h'), (r1, h + 0.05)], 7, CAST, "base")
        return h
    k.lathe([(r0, 0.0), (r0, 0.075, 'h'), (r0 * 0.93, 0.085, 'h'), (r0 * 0.93, 0.115, 's'), (r0 * 0.82, 0.15, 'h'), (r0 * 0.70, 0.15)], 20, CAST, "base")
    fluted(k, [(r0 * 0.80, 0.14), (r0 * 0.70, 0.30), (r1 * 1.95, h * 0.62), (r1 * 1.70, h - 0.03)], 12, CAST, "pedestal")
    k.lathe([(r1 * 1.5, h - 0.05), (r1 * 1.95, h - 0.045, 'h'), (r1 * 2.05, h - 0.015, 's'), (r1 * 1.95, h + 0.012, 'h'), (r1 * 1.35, h + 0.05, 's'), (r1 * 0.9, h + 0.07)],
            16, CAST, "collar")
    return h


def bell(k, c, z, r, h, label="shade"):
    """Bell shade hanging with its rim at height z round the point c; the lens sits just inside the rim."""
    n = 24 if k.lod == 0 else 8
    xf = bf.Matrix.Translation(V(c[0], c[1], 0))
    if k.lod:
        k.lathe([(r, z), (r, z + 0.03, 'h'), (r * 0.52, z + h * 0.42, 's'), (0.05, z + h)], n, CAST, label, xf=xf)
        k.lathe([(0.0, z + 0.004), (r, z)], n, LENS, "lens", xf=xf, check=False)
        return
    k.lathe([(r - 0.02, z + 0.004), (r - 0.012, z - 0.004, 'h'), (r, z, 'h'), (r, z + 0.030, 'h'), (r * 0.86, z + 0.055, 's'), (r * 0.66, z + h * 0.27, 's'),
             (r * 0.54, z + h * 0.45, 's'), (r * 0.44, z + h * 0.66, 's'), (r * 0.30, z + h * 0.80, 'h'), (r * 0.26, z + h * 0.82, 'h'), (0.055, z + h * 0.90, 's'), (0.035, z + h)],
            n, CAST, label, xf=xf)
    k.lathe([(0.0, z - 0.030), (r * 0.45, z - 0.022, 's'), (r * 0.78, z - 0.002, 's'), (r - 0.018, z + 0.006)], n, LENS, "lens", xf=xf, crease_u=None, check=False)


def cloth(k, y0, y1, z0, z1, mat):
    """Banner in the plane x = 0, both sides, with a soft wave."""
    ny, nz = (6, 9) if k.lod == 0 else (1, 1)
    for s in (1, -1):
        rows = []
        for i in range(nz + 1):
            f = i / nz
            z = z0 + (z1 - z0) * f
            row = []
            for j in range(ny + 1):
                g = j / ny
                w = 0.022 * math.sin(PI * f) * math.sin(2.2 * PI * g + 1.7 * f) if k.lod == 0 else 0.0
                row.append(V(w + s * 0.0015, y0 + (y1 - y0) * g, z))
            rows.append(row)
        k.grid(rows, mat, "banner", closed=False, crease_u=None, check=False, inward=s < 0)


def mall_lamp(color):
    def build(k):
        top, arm, reach, r = 6.0, 5.12, 0.66, 0.052
        lamp_foot(k, 1.30, 0.20, r)
        n = 14 if k.lod == 0 else 5
        k.lathe([(r, 1.25), (r * 0.92, top - 0.06, 'h')] + ([(r * 1.35, top - 0.055, 'h'), (r * 1.35, top - 0.02, 's'), (0.03, top + 0.02, 's'), (0.0, top + 0.06)]
                                                             if k.lod == 0 else [(0.0, top + 0.06)]), n, CAST, "post")
        zr = 4.63
        # arm toward the walk (front = -Y), tie rod from the top of the post
        bar(k, V(0, 0.0, arm), V(0, -reach - 0.03, arm), 0.024 if k.lod == 0 else 0.03, CAST, "arm", 8 if k.lod == 0 else 3)
        if k.lod == 0:
            bar(k, V(0, -0.02, top - 0.10), V(0, -reach + 0.02, arm + 0.02), 0.010, CAST, "tie", 5)
            k.lathe([(r * 1.5, arm - 0.07), (r * 1.6, arm - 0.06, 'h'), (r * 1.6, arm + 0.06, 'h'), (r * 1.5, arm + 0.07)], 14, CAST, "clamp")
            bar(k, V(0, -reach, arm + 0.05), V(0, -reach, zr + 0.40), 0.022, CAST, "drop", 8)
        bell(k, (0.0, -reach), zr, 0.33, 0.45)
        # banner on the other side, between two rods
        b0, b1 = 3.75, 5.45
        for z in (b0 - 0.02, b1 + 0.02):
            bar(k, V(0, 0.0, z), V(0, 0.86, z), 0.011 if k.lod == 0 else 0.016, CAST, "rods", 6 if k.lod == 0 else 3)
        cloth(k, 0.085, 0.835, b0, b1, color)
        k.empties["light_" + k.name] = V(0, -reach, zr - 0.02)
    return build


def plaza_lamp(k):
    r = 0.05
    lamp_foot(k, 0.95, 0.18, r)
    n = 14 if k.lod == 0 else 6
    k.lathe([(r, 0.90), (r * 0.9, 4.30)], n, CAST, "post", cap1=True)
    n = 26 if k.lod == 0 else 9
    if k.lod == 0:
        k.lathe([(0.045, 4.22), (0.075, 4.25, 'h'), (0.10, 4.30, 's'), (0.125, 4.34, 'h'), (0.10, 4.35)], n, CAST, "cup")
        k.lathe([(0.105, 4.335), (0.135, 4.38, 's'), (0.165, 4.45, 's'), (0.185, 4.55, 's'), (0.19, 4.62)], n, LENS, "lens", crease_u=None)
        k.lathe([(0.17, 4.60), (0.33, 4.575, 'h'), (0.345, 4.58, 'h'), (0.345, 4.60, 'h'), (0.27, 4.64, 's'), (0.19, 4.68, 's'), (0.155, 4.74, 'h'), (0.165, 4.75, 'h'),
                 (0.15, 4.82, 's'), (0.11, 4.89, 's'), (0.055, 4.94, 'h'), (0.04, 4.95, 'h'), (0.045, 4.98, 's'), (0.03, 5.01, 's'), (0.0, 5.03)], n, CAST, "head")
    else:
        k.lathe([(0.05, 4.22), (0.12, 4.34, 'h'), (0.19, 4.60, 'h'), (0.345, 4.58, 'h'), (0.16, 4.74, 's'), (0.0, 5.03)], n, CAST, "head",
                row_mats=[CAST, LENS, CAST, CAST, CAST])
    k.empties["light_" + k.name] = V(0, 0, 4.48)


def globe_lamp(k):
    r, zc, R = 0.045, 3.27, 0.19
    lamp_foot(k, 0.72, 0.16, r)
    n = 14 if k.lod == 0 else 6
    k.lathe([(r, 0.68), (r * 0.9, 3.02)], n, CAST, "post", cap1=True)
    if k.lod == 0:
        k.lathe([(0.04, 2.98), (0.07, 3.0, 'h'), (0.07, 3.03, 'h'), (0.055, 3.05)], 16, CAST, "neck")
        fl = 14                                                    # ribbed cup under the globe
        rings = []
        for t in (-1.25, -0.95, -0.62, -0.30, -0.08):
            rings.append([V((R + (0.016 if j % 2 == 0 else 0.004)) * math.cos(t) * math.cos(TAU * j / (2 * fl)),
                            (R + (0.016 if j % 2 == 0 else 0.004)) * math.cos(t) * math.sin(TAU * j / (2 * fl)), zc + (R + 0.01) * math.sin(t)) for j in range(2 * fl)])
        k.grid(rings, CAST, "cup", crease_u=None, v_flags={j: j % 2 == 0 for j in range(2 * fl)})
        k.lathe([(R - 0.01, zc - 0.022), (R + 0.024, zc - 0.018, 'h'), (R + 0.024, zc + 0.018, 'h'), (R - 0.01, zc + 0.022)], 28, CAST, "ring")
        k.lathe([(R * math.cos(t), zc + R * math.sin(t)) for t in (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.42)] + [(0.0, zc + R)], 28, LENS, "globe", crease_u=None)
    else:
        k.lathe([(0.05, 3.0), (R * 0.75, zc - 0.13, 's'), (R + 0.02, zc - 0.02, 'h'), (R + 0.02, zc + 0.02, 'h'), (R * 0.72, zc + 0.135, 's'), (0.0, zc + R)], 9, CAST, "globe",
                row_mats=[CAST, CAST, CAST, LENS, LENS])
    k.empties["light_" + k.name] = V(0, 0, zc + 0.04)


def path_bollard(k):
    r = 0.115
    if k.lod:
        k.lathe([(0.135, 0.0), (r, 0.10, 's'), (r, 0.66, 'h'), (r * 0.8, 0.67, 'h'), (r * 0.8, 0.88, 'h'), (r, 0.89, 'h'), (r, 0.97, 's'), (0.0, 1.0)], 9, GREY, "body",
                row_mats=[GREY, GREY, GREY, LENS, GREY, GREY, GREY])
    else:
        n = 26
        k.lathe([(0.14, 0.0), (0.14, 0.02, 'h'), (0.128, 0.05, 's'), (r, 0.10, 's'), (r, 0.66, 'h'), (0.06, 0.665)], n, GREY, "body")
        k.lathe([(0.062, 0.655), (0.062, 0.895)], 16, LENS, "lamp")
        for i in range(4):                                          # louvres, sloped to throw the light down
            z = 0.695 + 0.048 * i
            k.lathe([(0.070, z + 0.022), (r, z, 'h'), (r, z + 0.010, 'h'), (0.070, z + 0.034, 'h')], n, GREY, "louvres", closed_i=True, check=False)
        for i in range(3):
            a = TAU * i / 3 + 0.5
            bar(k, V(0.098 * math.cos(a), 0.098 * math.sin(a), 0.655), V(0.098 * math.cos(a), 0.098 * math.sin(a), 0.90), 0.006, GREY, "posts", 5)
        k.lathe([(0.06, 0.885), (r, 0.885, 'h'), (r, 0.965, 's'), (r * 0.93, 0.985, 's'), (r * 0.6, 0.996, 's'), (0.0, 1.0)], n, GREY, "cap")
    k.empties["light_" + k.name] = V(0, 0, 0.78)


# ------------------------------------------------------------------------------------------------- the rest
def emergency_phone(k):
    r = 0.15
    if k.lod:
        k.lathe([(r + 0.02, 0.0), (r, 0.03, 's'), (r, 2.48, 'h'), (0.10, 2.50, 'h'), (0.10, 2.64, 'h'), (0.0, 2.70)], 9, SKY, "column", row_mats=[SKY, SKY, LID, bf_beacon, LID])
        block(k, 0.10, 0.02, 1.05, 1.55, LID, "panel", c=(0.0, -r - 0.005), caps=(True, True))
    else:
        n = 28
        k.lathe([(0.21, 0.0), (0.21, 0.015, 'h'), (r + 0.01, 0.022, 'h'), (r + 0.01, 0.06, 's'), (r, 0.07, 'h'), (r, 2.46, 's'), (r - 0.012, 2.48, 'h'), (0.09, 2.49)], n, SKY, "column")
        for i in range(6):
            a = TAU * i / 6
            k.bolt(V(0.185 * math.cos(a), 0.185 * math.sin(a), 0.014), V(0, 0, 1), 0.010, 0.012, "hex", STEEL)
        k.lathe([(0.10, 2.48), (0.10, 2.52, 'h'), (0.085, 2.525)], 20, LID, "collar")
        k.lathe([(0.082, 2.515), (0.086, 2.56, 's'), (0.080, 2.62, 's'), (0.055, 2.665, 's'), (0.0, 2.69)], 20, bf_beacon, "beacon", crease_u=None)
        # call panel set on the front: frame, plate, speaker slots, button, a small shelf light above
        block(k, 0.112, 0.035, 1.02, 1.62, LID, "panel", c=(0.0, -r - 0.005), ch=0.012, caps=(True, True))
        block(k, 0.092, 0.003, 1.05, 1.59, STEEL, "plate", c=(0.0, -r - 0.041), caps=(True, True))
        for i in range(6):
            block(k, 0.045, 0.002, 1.44 + 0.018 * i, 1.449 + 0.018 * i, DARK, "speaker", c=(0.0, -r - 0.0455), caps=(True, True))
        xf = bf.Matrix.Translation(V(0, -r - 0.043, 1.24)) @ bf.Matrix.Rotation(PI / 2, 4, 'X')
        k.lathe([(0.042, 0.0), (0.042, 0.010, 'h'), (0.030, 0.012, 'h')], 18, LID, "button", xf=xf, cap1=True)
        k.lathe([(0.027, 0.010), (0.027, 0.022, 's'), (0.015, 0.027, 's'), (0.0, 0.028)], 16, RED, "button", xf=xf)
        block(k, 0.112, 0.055, 1.62, 1.655, SKY, "hood", c=(0.0, -r - 0.025), caps=(True, True))
    k.empties["light_" + k.name] = V(0, 0, 2.60)


bf_beacon = Mat((0.10, 0.28, 0.85), 0.0, 0.2, 1.0)


def round_planter(k):
    r, h, zs = 0.50, 0.80, 0.70
    n = 32 if k.lod == 0 else 10
    if k.lod == 0:
        prof = [(r - 0.075, 0.0), (r - 0.06, 0.02, 's'), (r - 0.012, h - 0.12, 'h'), (r, h - 0.11, 'h'), (r, h - 0.012, 's'), (r - 0.012, h, 'h'), (r - 0.075, h, 's'), (r - 0.085, h - 0.012, 's'),
                (r - 0.085, zs - 0.02)]
    else:
        prof = [(r - 0.07, 0.0), (r, h, 'h'), (r - 0.085, h, 'h'), (r - 0.085, zs - 0.02)]
    k.lathe(prof, n, CONCRETE, "drum")
    k.disc(zs, r - 0.083, n, SOIL, "soil")
    rng = random.Random(5)
    blades = 64 if k.lod == 0 else 12
    for i in range(blades):                                         # grass-like tuft: folded blades, two-sided
        a = i * 2.399963
        f = math.sqrt((i + 0.5) / blades)
        base = V(0.24 * f * math.cos(a), 0.24 * f * math.sin(a), zs - 0.01)
        out = V(math.cos(a), math.sin(a), 0)
        side_v = V(-math.sin(a), math.cos(a), 0)
        ln = (0.50 - 0.16 * f) * (0.85 + 0.3 * rng.random())
        lean = 0.12 + 0.55 * f
        w = 0.022 if k.lod == 0 else 0.055
        mid = base + out * (ln * lean * 0.45) + V(0, 0, ln * 0.62)
        tip = base + out * (ln * lean * 1.25) + V(0, 0, ln * (0.98 - 0.45 * f))
        mat = LEAF_A if rng.random() < 0.55 else LEAF_B
        for s in (1, -1):
            q = [base - side_v * w * 0.7, base + side_v * w * 0.7, mid + side_v * w, mid - side_v * w]
            t = [mid - side_v * w, mid + side_v * w, tip]
            if s < 0:
                q.reverse()
                t.reverse()
            k.poly(q, mat, "blades")
            k.poly(t, mat, "blades")


def bin_body(k, body, cap, lattice):
    h, zc = 0.29, 0.80
    ch = 0.02 if k.lod == 0 else 0.0
    if k.lod:
        block(k, h, h, 0.0, 0.66, body, "body")
        block(k, h - 0.05, h - 0.05, 0.66, zc, DARK, "mouth", caps=(False, False))
        block(k, h + 0.045, h + 0.045, zc, 0.90, cap, "cap", caps=(True, True))
        if lattice:
            block(k, 0.19, 0.01, 0.12, 0.56, BRONZE, "panel", c=(0.0, -h - 0.002), caps=(True, True))
        return
    block(k, h - 0.02, h - 0.02, 0.0, 0.03, body.scaled(0.8), "foot")
    block(k, h, h, 0.03, 0.66, body, "body", ch=ch, caps=(True, True))
    for sx in (-1, 1):
        for sy in (-1, 1):
            block(k, 0.045, 0.045, 0.655, zc + 0.005, body, "posts", c=(sx * (h - 0.05), sy * (h - 0.05)), caps=(False, False))
    block(k, h - 0.07, h - 0.07, 0.655, zc + 0.005, DARK, "mouth", caps=(False, False))
    k.grid([rect(h + 0.030, h + 0.030, zc, ch=0.02), rect(h + 0.05, h + 0.05, zc + 0.015, ch=0.025), rect(h + 0.05, h + 0.05, 0.880, ch=0.025), rect(h + 0.03, h + 0.03, 0.90, ch=0.02)],
           cap, "cap", cap0=True, cap1=True, crease_u=30.0, crease_v=30.0)


def precast_bin(k):
    bin_body(k, SAND, SAND_CAP, True)
    if k.lod:
        return
    y = -0.29
    block(k, 0.20, 0.004, 0.10, 0.60, DARK, "panel back", c=(0.0, y - 0.003), caps=(True, True))
    for x in (-0.20, 0.20):
        block(k, 0.012, 0.012, 0.09, 0.61, BRONZE, "frame", c=(x, y - 0.010), caps=(True, True))
    for z in (0.09, 0.586):
        block(k, 0.19, 0.012, z, z + 0.024, BRONZE, "frame", c=(0.0, y - 0.010), caps=(True, True))
    x0, x1, z0, z1 = -0.19, 0.19, 0.112, 0.588
    step = 0.095
    for s in (1, -1):                                               # diagonal lattice, clipped to the frame
        i = -8
        while i < 12:
            c = x0 + i * step
            pts = []
            for z in (z0, z1):
                x = c + s * (z - z0) if s > 0 else c + (z1 - z)
                pts.append((x, z))
            (xa, za), (xb, zb) = pts

            def clip(xa, za, xb, zb):
                t0, t1 = 0.0, 1.0
                dx = xb - xa
                for lim, sg in ((x0, 1), (x1, -1)):
                    da, db = sg * (xa - lim), sg * (xb - lim)
                    if da < 0 and db < 0:
                        return None
                    if da < 0:
                        t0 = max(t0, da / (da - db))
                    elif db < 0:
                        t1 = min(t1, da / (da - db))
                return None if t1 - t0 < 0.06 else (xa + dx * t0, za + (zb - za) * t0, xa + dx * t1, za + (zb - za) * t1)
            q = clip(xa, za, xb, zb)
            if q:
                yy = y - 0.010 - (0.003 if s > 0 else 0.0)
                bar(k, V(q[0], yy, q[1]), V(q[2], yy, q[3]), 0.007, BRONZE, "lattice", 4)
            i += 1


def recycling_bin(k):
    bin_body(k, BIN_BLUE, LID, False)
    if k.lod:
        block(k, 0.10, 0.006, 0.40, 0.56, DARK, "opening", c=(0.0, -0.292), caps=(True, True))
        return
    for x in (-0.115, 0.115):                                       # two round openings with a rubber ring
        xf = bf.Matrix.Translation(V(x, -0.289, 0.50)) @ bf.Matrix.Rotation(PI / 2, 4, 'X')
        k.lathe([(0.085, 0.0), (0.085, 0.012, 'h'), (0.065, 0.014, 'h'), (0.063, 0.004)], 20, LID, "ring", xf=xf)
        k.lathe([(0.064, 0.003), (0.0, 0.003)], 20, DARK, "hole", xf=xf, check=False)


MODELS = {
    "mall_lamp": (mall_lamp(GOLD), 11), "mall_lamp_blue": (mall_lamp(BLUE), 11), "plaza_lamp": (plaza_lamp, 12), "globe_lamp": (globe_lamp, 13),
    "path_bollard_light": (path_bollard, 14), "emergency_phone": (emergency_phone, 15), "round_planter": (round_planter, 16), "precast_bin": (precast_bin, 17),
    "recycling_bin": (recycling_bin, 18),
}


def run():
    kit.scene.reset()
    mat = bf.make_material()
    coll = kit.scene.collection("furniture")
    index = {}
    x = 0.0
    for name, (builder, seed) in MODELS.items():
        info = {}
        for lod in (0, 1):
            k = bf.Kit(name, lod, seed)
            builder(k)
            marks = dict(k.empties)
            ob, tris = k.finalize(V(0, 0, 0), mat)
            cap = 3000 if lod == 0 else 300
            if tris > cap:
                raise RuntimeError("%s lod%d: %d triangles, budget %d: %s" % (name, lod, tris, cap, dict(k.tally)))
            objs = [ob]
            for en, p in marks.items():
                e = bpy.data.objects.new(en, None)
                e.empty_display_size = 0.15
                e.location = p
                bpy.context.scene.collection.objects.link(e)
                objs.append(e)
            path = os.path.join(kit.OUT, name + ("" if lod == 0 else "_lod1") + ".glb")
            bf.export_glb(path, objs)
            got = bf.read_glb(path)
            size = os.path.getsize(path)
            info["lod%d" % lod] = {"triangles": tris, "bytes": size}
            kit.REPORT.append(dict(name=os.path.basename(path), tris=tris, draws=1, bytes=size, textures=0, gpu_mb=0))
            print("[props] %-28s %5d tris  %6d bytes  %s" % (os.path.basename(path), tris, size, got.get("bbox", "") if isinstance(got, dict) else ""))
            for e in objs[1:]:
                bpy.data.objects.remove(e)
            ob.name = "%s_lod%d" % (name, lod)
            kit.scene.link(ob, coll)
            ob.location = (x, 6.0 * lod, 0)
            if lod == 0 and marks:
                info["light"] = [round(c, 3) for c in (list(marks.values())[0].x, list(marks.values())[0].z, -list(marks.values())[0].y)]
        index[name] = info
        x += 2.4 if "lamp" in name else 1.7
    bf.wire_inspection_material(mat)
    with open(os.path.join(kit.HERE, "furniture.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(index, indent=1, sort_keys=True) + "\n")
    kit.save("furniture")


def shots():
    def cam(eye, at, lens):
        g = kit.FRAME.blender_to_grid
        return ((*g(*eye[:2]), eye[2]), (*g(*at[:2]), at[2]), lens)
    kit.shots("furniture", {"row": cam((6.0, -15.0, 1.7), (8.0, 0, 2.6), 32), "heads": cam((3.0, -5.5, 3.6), (4.0, 0, 4.6), 26),
                            "small": cam((13.0, -4.6, 1.6), (13.2, 0, 0.85), 26), "side": cam((-6.0, -4.0, 1.7), (2.5, 0, 3.0), 28),
                            "small_near": cam((14.6, -2.2, 1.35), (14.9, 0, 0.55), 32), "far": cam((8.0, 22.0, 1.7), (8.0, 6, 2.6), 32)}, ground="#a09a90")
