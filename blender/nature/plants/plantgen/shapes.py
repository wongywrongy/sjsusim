"""The six meshes. Natural size in meters, foot at the origin, z up. The game scales each plant to its own size.

data (see trees/treegen/mesh.py): first number says what a triangle is
    0     mat: the closed inside of a shrub, texture repeats
    0.62  flower that a plant may lack and that takes the plant's flower color
    0.75  a part from sheet 1
    1     twig from sheet 0, moved to the plant's own species
"""
import numpy as np
from treegen import light
from treegen.core import GOLDEN, UP, rng, rotate, unit
from treegen.mesh import Cards, Mesh, add_cards, bend_normals, sheet_triangles

from .sheets import MAT, TWIG, cell

FLOWER, PART = 0.62, 0.75
# One twig picture, as mesh.py wants it. The leaves fill most of it; the same box for all four species.
TWIG_INFO = [{"size": [TWIG, TWIG], "origin": [0.5, 0.012 / TWIG], "box": [0.06, 0.02, 0.94, 0.97], "cover": 0.5, "cell": [0.0015, 0.0015, 0.497, 0.497]}]


def core(m, rings, sides, r, bump=0.12, flat=0.0, tint=0.35):
    """The dark leafy inside: a lumpy closed body. rings: (height, radius x, radius y)."""
    th = np.linspace(0, 2 * np.pi, sides + 1)
    k = len(rings)
    P = np.zeros((k, sides + 1, 3))
    for i, (z, a, b) in enumerate(rings):
        lump = 1 + bump * r.normal(0, 1, sides + 1)
        lump[-1] = lump[0]
        q = np.stack([np.cos(th), np.sin(th)], 1)
        if flat:  # towards a box, for hedges
            q = q / np.maximum(np.max(np.abs(q), 1, keepdims=True), 1e-6) * flat + q * (1 - flat)
        P[i, :, 0], P[i, :, 1], P[i, :, 2] = q[:, 0] * a * lump, q[:, 1] * b * lump, z
    c = np.array([0, 0, np.mean([z for z, _, _ in rings]) * 0.8])
    N = unit((P - c) * [1, 1, 1.0])
    girth = 2 * np.pi * max(a for _, a, _ in rings)
    reps = max(1, round(girth / MAT))
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, 0], axis=0), axis=1))]
    UV = np.stack(np.broadcast_arrays(np.linspace(0, reps, sides + 1)[None], (length / MAT)[:, None]), -1)
    data = np.zeros((k * (sides + 1), 4))
    data[:, 1] = np.repeat([0.25 * z for z, _, _ in rings], sides + 1)
    data[:, 3] = tint
    m.add(P.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), P.reshape(-1, 3), data, sheet_triangles(k, sides + 1))


def shell(r, n, H, R, low=0.12, power=2.3, arch=0.0):
    """Points spread evenly over a rounded bush, and the outward direction there."""
    i = np.arange(n) + 0.5
    z = 1 - i / n * 1.55  # 1 top, below 0 = the skirt
    a = i * GOLDEN + r.normal(0, 0.15, n)
    rho = (1 - np.abs(np.where(z > 0, z, z * 0.8)) ** power) ** (1 / power)
    top = low + (H - low) * 0.42
    p = np.stack([np.cos(a) * rho * R, np.sin(a) * rho * R, np.where(z > 0, top + z * (H - top), top + z * (top - low) * 1.8)], 1)
    out = unit(np.stack([np.cos(a) * rho, np.sin(a) * rho, np.maximum(z, -0.25) * 0.9 + 0.25 + arch], 1))
    return p, out


def bush_cards(r, n, H, R, scale, arch=0.0, depth=0.30, loose=0.45, power=2.3):
    p, out = shell(r, n, H, R, power=power, arch=arch)
    d = unit(out + r.normal(0, loose, (n, 3)) + UP * (0.45 + arch))
    s = scale * r.uniform(0.8, 1.2, n)
    foot = p - d * (TWIG * 0.80 * s)[:, None] * r.uniform(0.75, 1.15, n)[:, None] - out * depth * 0.1 * R
    foot[:, 2] = np.maximum(foot[:, 2], 0.03)
    return Cards(foot=foot, dir=d, face=unit(out + UP * 0.25 + r.normal(0, 0.30, (n, 3))), scale=s, sprite=np.zeros(n, int),
                 flex=np.clip(0.10 + 0.5 * p[:, 2] / H, 0, 1), phase=r.random(n), tint=np.clip(r.normal(0.5, 0.2, n), 0, 1))


def shrub(level, H, R, loose, arch, power, seed):
    m, r = Mesh(), rng("plants", seed, level)
    k = 0.70 if arch else 0.80
    rings = [(0.0, 0.74 * R * k, 0.74 * R * k), (0.30 * H, 0.96 * R * k, 0.96 * R * k), (0.62 * H, 0.90 * R * k, 0.90 * R * k), (0.86 * H * (0.9 if arch else 1), 0.50 * R * k, 0.50 * R * k), (0.93 * H * (0.9 if arch else 1), 0.02, 0.02)]
    if level == 0:
        core(m, rings, 9, r)
        cards = bush_cards(r, 124, H, R, 0.74, arch, loose=loose, power=power)
        add_cards(m, cards, TWIG_INFO, fold=0.34)
    else:
        core(m, [rings[0], rings[1], rings[2], rings[4]], 6, r, 0.08)
        cards = bush_cards(r, 30, H, R, 1.28, arch, loose=loose * 0.9, power=power)
        add_cards(m, cards, TWIG_INFO, fold=0)
    return m, cards


def hedge(level):
    """One meter of clipped hedge, 0.8 m thick, 1 m high, along x. Pieces meet without a seam: the ends are open."""
    m, r = Mesh(), rng("plants hedge", level)
    L, W, H = 0.5, 0.40, 1.0
    prof = [(-W * 0.90, 0.02), (-W * 0.93, 0.5), (-W * 0.90, 0.86), (-W * 0.72, 0.945), (W * 0.72, 0.945), (W * 0.90, 0.86), (W * 0.93, 0.5), (W * 0.90, 0.02)]
    if level:
        prof = [prof[0], prof[2], prof[3], prof[4], prof[5], prof[7]]
    prof = np.array(prof)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
    xs = np.linspace(-L, L, 3 if level == 0 else 2)
    P = np.array([[(x, y, z) for x in xs] for y, z in prof])
    n2 = unit(np.gradient(prof, axis=0))[:, ::-1] * [-1, 1]
    n2 = np.where((n2 @ [0, 1.0] < 0)[:, None], -n2, n2)
    n2[0], n2[-1] = [-1, 0.1], [1, 0.1]
    N = np.broadcast_to(np.stack([np.zeros(len(prof)), n2[:, 0], n2[:, 1]], 1)[:, None], P.shape)
    UV = np.array([[((x + L) / MAT, v / MAT) for x in xs] for v in s])
    data = np.zeros((P.shape[0] * P.shape[1], 4))
    data[:, 3] = 0.45
    m.add(P.reshape(-1, 3), unit(N).reshape(-1, 3), UV.reshape(-1, 2), P.reshape(-1, 3), data, sheet_triangles(len(prof), len(xs)))
    count = 96 if level == 0 else 14
    # evenly along the outline, seeded jitter
    u = (np.arange(count) * 0.618034 + r.random()) % 1
    t = (np.arange(count) + r.uniform(0, 1, count)) / count
    total = s[-1]
    y, z = np.interp(t * total, s, prof[:, 0]), np.interp(t * total, s, prof[:, 1])
    ny, nz = np.interp(t * total, s, n2[:, 0]), np.interp(t * total, s, n2[:, 1])
    out = unit(np.stack([np.zeros(count), ny, nz], 1))
    d = unit(out * (0.35 if level == 0 else 0.15) + UP * (0.7 + 0 * u[:, None]) + r.normal(0, 0.55, (count, 3)) * [1, 0.5, 0.5])
    scale = (0.42 if level == 0 else 1.0) * r.uniform(0.85, 1.15, count)
    p = np.stack([-L + u * 2 * L, y, z], 1) + out * 0.015
    # clipped: twigs lie along the face, they do not stick out
    foot = p - d * (TWIG * 0.5 * scale)[:, None] + out * 0.02
    foot[:, 2] = np.maximum(foot[:, 2], 0.02)
    cards = Cards(foot=foot, dir=d, face=unit(out + r.normal(0, 0.28, (count, 3))), scale=scale, sprite=np.zeros(count, int), flex=0.05, phase=r.random(count), tint=np.clip(r.normal(0.55, 0.2, count), 0, 1))
    add_cards(m, cards, TWIG_INFO, fold=0.25 if level == 0 else 0)
    return m, cards


def patch(level):
    """A 1.2 m wide piece of low cover: a thin leafy mound with sprigs. Also hung on walls as a climber (z = away from the wall)."""
    m, r = Mesh(), rng("plants patch", level)
    R = 0.6
    if level == 0:
        core(m, [(0.0, R * 0.92, R * 0.92), (0.055, R * 0.66, R * 0.66), (0.085, 0.02, 0.02)], 10, r, 0.10)
    else:
        core(m, [(0.0, R * 0.95, R * 0.95), (0.08, 0.05, 0.05)], 7, r, 0.10)
    n = 78 if level == 0 else 13
    i = np.arange(n) + 0.5
    rho, a = np.sqrt(i / n) * R * 0.94, i * GOLDEN
    p = np.stack([np.cos(a) * rho, np.sin(a) * rho, 0.02 + 0.07 * (1 - (rho / R) ** 2)], 1)
    b = r.uniform(0, 2 * np.pi, n)
    out = np.stack([np.cos(b), np.sin(b), np.zeros(n)], 1) * 0.8 + np.stack([np.cos(a), np.sin(a), np.zeros(n)], 1) * (rho / R)[:, None] ** 2
    d = unit(out + UP * r.uniform(0.15, 0.75, n)[:, None])
    s = (0.52 if level == 0 else 1.15) * r.uniform(0.8, 1.2, n)
    cards = Cards(foot=p - d * (TWIG * 0.3 * s)[:, None] * [1, 1, 0.2], dir=d, face=unit(UP + r.normal(0, 0.35, (n, 3))), scale=s, sprite=np.zeros(n, int), flex=0.10, phase=r.random(n), tint=np.clip(r.normal(0.5, 0.2, n), 0, 1))
    add_cards(m, cards, TWIG_INFO, fold=0.30 if level == 0 else 0)
    return m, cards


def strip(m, pts, side, width, name, kind, flex, phase, tint, profile, v=(0.0, 1.0), cup=0.0):
    """A leaf along pts with a width profile; textured with one place of sheet 1."""
    k = len(pts)
    x, y, w, h = cell(name)
    t = np.linspace(0, 1, k)
    half = (np.interp(t, *zip(*profile)) * width / 2)[:, None]
    d = unit(np.gradient(pts, axis=0))
    side = unit(side - d * np.sum(side * d, 1, keepdims=True))
    n = unit(np.cross(side, d))
    n = np.where((n[:, 2:].mean() < 0), -n, n)
    cols = [pts - side * half + n * half * cup, pts + side * half + n * half * cup] if not cup else [pts - side * half + n * half * cup, pts, pts + side * half + n * half * cup]
    c = len(cols)
    P = np.stack(cols, 1)
    us = np.linspace(0, 1, c)
    UV = np.stack(np.broadcast_arrays(x + us[None] * w, (y + (1 - (v[0] + (v[1] - v[0]) * t)) * h)[:, None]), -1)
    N = np.stack([unit(n - side * (u - 0.5) * 2 * -0.35) for u in us], 1)
    data = np.zeros((k * c, 4))
    data[:, 0] = kind
    data[:, 1] = np.repeat(flex * t**1.5, c)
    data[:, 2], data[:, 3] = phase, tint
    m.add(P.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), pts[0], data, sheet_triangles(k, c))


BLADE = [(0, 0.55), (0.25, 0.95), (0.65, 0.85), (0.9, 0.45), (1, 0.04)]


def cross_picture(m, name, height, half, planes, r, kind=PART, lift=0.0, flex=0.5):
    """Standing pictures through the middle, for plants further off."""
    x, y, w, h = cell(name)
    for i in range(planes):
        a = np.pi * i / planes + 0.3
        s = np.array([np.cos(a), np.sin(a), 0])
        n = np.array([-np.sin(a), np.cos(a), 0])
        P = np.array([-s * half, s * half, -s * half + UP * height, s * half + UP * height]) + UP * lift
        N = unit(np.array([-s * 0.5 + UP * 0.3, s * 0.5 + UP * 0.3, -s * 0.4 + UP * 0.8, s * 0.4 + UP * 0.8]) + n * 0.15)
        UV = np.array([(x, y + h), (x + w, y + h), (x, y), (x + w, y)])
        data = np.array([(kind, f, i * 0.31, 0.5) for f in (0, 0, flex, flex)])
        m.add(P, N, UV, [0, 0, 0], data, np.array([(0, 2, 1), (1, 2, 3)]))


def tuft(level):
    """Agapanthus and its like: a fountain of straps, 0.55 m, and three flower heads on stalks that a plant may lack."""
    m, r = Mesh(), rng("plants tuft", 0)
    n = 36 if level == 0 else 14
    for i in range(n):
        f = (i + 0.5) / n
        a = i * GOLDEN + r.normal(0, 0.2)
        out = np.array([np.cos(a), np.sin(a), 0])
        L = np.interp(f, [0, 0.4, 1], [0.44, 0.62, 0.50]) * r.uniform(0.85, 1.15)
        lift = np.interp(f, [0, 1], [84, 42]) + r.normal(0, 5)
        k = 5 if level == 0 else 3
        ang = np.radians(lift - np.interp(f, [0, 1], [55, 105]) * np.linspace(0, 1, k) ** 1.4)
        step = np.stack([np.cos(ang), np.sin(ang)], 1) * L / (k - 1)
        q = np.vstack([[0, 0], np.cumsum(step[:-1], 0)])
        pts = out * (0.015 + 0.05 * f + q[:, :1]) + UP * (0.01 + q[:, 1:])
        side = np.broadcast_to(np.array([-np.sin(a), np.cos(a), 0]), pts.shape)
        strip(m, pts, side, 0.042 if level == 0 else 0.070, "blade", PART, 0.55, (i * 0.618) % 1, float(np.clip(r.normal(0.5, 0.22), 0, 1)), BLADE)
    r = rng("plants tuft heads", 0)
    for i in range(4):
        a = i * 1.9 + 0.4
        top = np.array([np.cos(a) * 0.17, np.sin(a) * 0.17, 0.74 + 0.10 * r.random()])
        pts = np.array([top * [0.15, 0.15, 0], top * [0.45, 0.45, 0.55], top])
        if level == 0:
            for turn in (0, np.pi / 2):
                strip(m, pts, np.broadcast_to([np.cos(turn), np.sin(turn), 0], pts.shape), 0.010, "blade", FLOWER, 0.6, 0.2 * i, 0.5, [(0, 1), (1, 0.8)], (0.2, 0.4))
        head(m, top, 0.085, FLOWER, 0.2 * i, 3 if level == 0 else 1)
    return m, None


def head(m, at, half, kind, phase, planes):
    x, y, w, h = cell("umbel")
    for i in range(planes):
        a = np.pi * i / planes + phase
        s, n = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
        c = at + UP * 0.04
        P = np.array([c - s * half - UP * half, c + s * half - UP * half, c - s * half + UP * half, c + s * half + UP * half])
        N = unit((P - c) * 1.0 + n * half * 0.8)
        m.add(P, N, np.array([(x, y + h), (x + w, y + h), (x, y), (x + w, y)]), at * [1, 1, 0], np.array([(kind, 0.6, phase % 1, 0.6)] * 4), np.array([(0, 2, 1), (1, 2, 3)]))


def paradise(level):
    """Bird of paradise: stiff stalks from the ground, each with a paddle, and a few orange flowers between them. 1.2 m."""
    m, r = Mesh(), rng("plants paradise", 0)
    n = 24 if level == 0 else 13
    for i in range(n):
        f = (i + 0.5) / n
        a = i * GOLDEN + r.normal(0, 0.2)
        out, side = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
        lean = np.radians(np.interp(f, [0, 1], [4, 40]) + r.normal(0, 4))
        L = np.interp(f, [0, 0.5, 1], [0.78, 0.72, 0.46]) * r.uniform(0.88, 1.1)
        foot = out * (0.03 + 0.12 * f)
        mid = foot + (out * np.sin(lean * 0.6) + UP * np.cos(lean * 0.6)) * L * 0.5
        top = mid + (out * np.sin(lean) + UP * np.cos(lean)) * L * 0.5
        turn = r.uniform(-0.9, 0.9)
        s = unit(rotate(side, UP, turn))
        kind, ph, tint = PART, (i * 0.618) % 1, float(np.clip(r.normal(0.5, 0.2), 0, 1))
        strip(m, np.array([foot, mid, top]), np.broadcast_to(s, (3, 3)), 0.020 if level == 0 else 0.028, "blade", kind, 0.25, ph, 0.7, [(0, 1), (1, 0.7)], (0.15, 0.5))
        if level == 0:
            strip(m, np.array([foot, mid, top]), np.broadcast_to(np.cross(s, UP), (3, 3)), 0.016, "blade", kind, 0.25, ph, 0.7, [(0, 1), (1, 0.7)], (0.15, 0.5))
        k = 4 if level == 0 else 3
        size = r.uniform(0.40, 0.52)
        ang = lean + np.radians(np.interp(np.linspace(0, 1, k), [0, 1], [2, 46]) * r.uniform(0.6, 1.3))
        step = (out[None] * np.sin(ang)[:, None] + UP[None] * np.cos(ang)[:, None]) * size / (k - 1)
        leaf = top + np.vstack([[0, 0, 0], np.cumsum(step[:-1], 0)])
        strip(m, leaf, np.broadcast_to(s, leaf.shape), size * 0.5, "paddle", kind, 0.45, ph, tint, [(0, 1), (1, 1)], cup=0.42 if level == 0 else 0)
    for i in range(4 if level == 0 else 3):
        a = i * 1.7 + 0.9
        out = np.array([np.cos(a), np.sin(a), 0])
        top = out * 0.30 + UP * (0.88 + 0.12 * r.random())
        strip(m, np.array([out * 0.05, top * [0.6, 0.6, 0.5], top]), np.broadcast_to([-out[1], out[0], 0], (3, 3)), 0.014, "blade", PART, 0.3, 0.3 * i, 0.6, [(0, 1), (1, 0.8)], (0.15, 0.4))
        x, y, w, h = cell("crane")
        s = rotate(out, UP, 0.6)
        P = top + np.array([-s * 0.05, s * 0.20, -s * 0.05 + UP * 0.25, s * 0.20 + UP * 0.25]) - UP * 0.10
        N = np.broadcast_to(unit(np.cross(s, UP) + UP * 0.4), (4, 3))
        m.add(P, N, np.array([(x, y + h), (x + w, y + h), (x, y), (x + w, y)]), out * 0.05, np.array([(PART, 0.35, 0.3 * i, 0.7)] * 4), np.array([(0, 2, 1), (1, 2, 3)]))
    return m, None


SHAPES = {
    # name: (builder, height, radius)
    "bush": (lambda lv: shrub(lv, 1.0, 0.60, 0.42, 0.0, 2.4, "bush"), 1.0, 0.60),
    "arch": (lambda lv: shrub(lv, 1.3, 0.62, 0.55, 0.35, 2.0, "arch"), 1.3, 0.62),
    "hedge": (hedge, 1.0, 0.40),
    "patch": (patch, 0.22, 0.60),
    "tuft": (tuft, 0.62, 0.42),
    "paradise": (paradise, 1.2, 0.60),
}


def leaf_points(a):
    leaf = np.arange(len(a["tri"]))
    T = a["pos"][a["tri"][leaf]]
    area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2 * 0.45
    return T.mean(1), area


def build(name):
    """[near arrays, middle arrays]: with light through the plant and soft normals."""
    fn, H, R = SHAPES[name]
    lods = [fn(level)[0].arrays() for level in (0, 1)]
    pts, area = leaf_points(lods[0])
    if name == "hedge":  # the hedge goes on to both sides
        pts, area = np.concatenate([pts + [dx, 0, 0] for dx in (-1, 0, 1)]), np.tile(area, 3)
    vol = light.Leafiness(pts, area, cell=0.07)
    for a in lods:
        v = vol.visibility(a["pos"], dirs=64, extinction=0.34, skip=0.05)
        # the ground below takes half the sky
        v[:, 3] *= np.interp(a["pos"][:, 2], [0, 0.35 * H], [0.62, 1.0])
        a["vis"] = v
        if name in ("bush", "arch", "hedge"):
            solid = a["data"][:, 0] < 0.25
            keep = a["nrm"][solid].copy()
            bend_normals(a, None, 0.45)
            a["nrm"][solid] = keep
        elif name == "patch":
            bend_normals(a, None, 0.35)
    return lods
