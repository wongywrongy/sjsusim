"""The decal sheet for the whole campus, drawn from numbers (leaves: ambientCG LeafSet015/022/024/028/030, CC0).

    .venv/Scripts/python.exe -I pipeline/wear/decals.py <folder with the unzipped LeafSet folders>     then node pipeline/city_photo/pack.mjs

decal_color.png  colour, coverage in alpha       decal_nrm.png  normal x, normal y, roughness, metal
2048 px, cells of 128 px. The list CELLS is copied into src/nature/wear/atlas.json: name -> x, y, w, h in cells and the real width in metres.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as nd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "data", "cache", "wear")
C, SIZE = 128, 2048
CELLS = {
    "manhole": (0, 0, 4, 4, 0.8), "pullbox": (4, 0, 4, 3, 0.62), "grate": (8, 0, 3, 3, 0.45), "valve": (11, 0, 2, 2, 0.22), "cleanout": (13, 0, 2, 2, 0.16),
    "trench": (4, 3, 4, 1, 0.8), "arrow": (8, 3, 4, 2, 0.7), "cross": (12, 2, 2, 2, 0.35), "tape_l": (14, 2, 2, 2, 0.3), "strip": (12, 4, 4, 1, 0.42),
    "stain_a": (0, 4, 4, 4, 0.9), "stain_b": (4, 4, 4, 4, 1.3), "drip": (8, 5, 8, 1, 1.6), "rust_ring": (8, 6, 2, 2, 0.16), "rust_foot": (10, 6, 2, 2, 0.14), "splash": (12, 6, 2, 2, 0.35), "cup": (14, 6, 2, 2, 0.17),
    "tire": (0, 8, 8, 1, 2.6), "scooter": (0, 9, 8, 1, 1.9),
    "gum_a": (8, 8, 1, 1, 0.05), "gum_b": (9, 8, 1, 1, 0.045), "gum_c": (10, 8, 1, 1, 0.06), "napkin": (11, 8, 1, 1, 0.13), "wrapper": (12, 8, 1, 1, 0.1), "lid": (13, 8, 1, 1, 0.09), "pod_a": (14, 8, 1, 1, 0.045), "pod_b": (15, 8, 1, 1, 0.09),
    "twig_a": (8, 9, 2, 1, 0.24), "twig_b": (10, 9, 2, 1, 0.17), "twig_c": (12, 9, 2, 1, 0.3), "butt": (14, 9, 1, 1, 0.035), "cap": (15, 9, 1, 1, 0.032),
    **{f"leaf_{i}": (i % 16, 10 + i // 16, 1, 1, 0.08) for i in range(16)},
    "pile_a": (0, 12, 4, 4, 0.75), "pile_b": (4, 12, 4, 4, 0.6), "pile_c": (8, 12, 4, 4, 0.9), "paint": (0, 11, 8, 1, 1.1), "scuff": (8, 11, 8, 1, 0.9), "patch": (12, 12, 4, 4, 0.7),
}
rgb = np.zeros((SIZE, SIZE, 3)) + 0.3
alpha, rough, metal, hgt = np.zeros((SIZE, SIZE)), np.full((SIZE, SIZE), 0.85), np.zeros((SIZE, SIZE)), np.zeros((SIZE, SIZE))
nrm = np.zeros((SIZE, SIZE, 2))
rng = np.random.default_rng(7)


def frame(name):
    x, y, w, h, m = CELLS[name]
    return slice(y * C, (y + h) * C), slice(x * C, (x + w) * C), w * C, h * C, m


def fbm(w, h, cell, seed, octaves=4):
    r = np.random.default_rng(seed)
    out, a, s = np.zeros((h, w)), 1.0, 0
    for _ in range(octaves):
        g = r.random((int(h / cell) + 4, int(w / cell) + 4))
        j, i = np.meshgrid(np.arange(h) / cell + 1, np.arange(w) / cell + 1, indexing="ij")
        out += a * nd.map_coordinates(g, [j, i], order=3)
        s += a; a *= 0.55; cell = max(1.2, cell / 2)
    out /= s
    return np.clip((out - 0.5) * 1.8 + 0.5, 0, 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def put(name, color, a, r=0.85, m=0.0, h=None, mm=0.0):
    """h: height 0..1 standing for mm millimetres."""
    sj, si, w, hh, met = frame(name)
    rgb[sj, si] = np.clip(color, 0, 1)
    k = np.ones((hh, w)); k[:3] = k[-3:] = 0; k[:, :3] = k[:, -3:] = 0
    if name in ("trench", "strip"):
        k[:] = 1
    alpha[sj, si] = np.clip(a, 0, 1) * k
    rough[sj, si] = r
    metal[sj, si] = m
    if h is not None:
        s = mm / 1000 * w / met
        gx, gy = np.gradient(h, axis=1) * s, np.gradient(h, axis=0) * s
        l = np.sqrt(gx**2 + gy**2 + 1)
        nrm[sj, si] = np.dstack([-gx / l, gy / l])


def grid(name):
    _, _, w, h, m = frame(name)
    j, i = np.meshgrid(np.arange(h) + 0.5, np.arange(w) + 0.5, indexing="ij")
    return i - w / 2, j - h / 2, w, h, m


def text(w, h, s, size, at=None):
    im = Image.new("L", (w, h), 0)
    f = ImageFont.load_default(size)
    ImageDraw.Draw(im).text(at or (w / 2, h / 2), s, 255, font=f, anchor="mm")
    return np.asarray(im) / 255.0


def iron(w, h, seed, wear):
    """Cast iron: brown rust in the low parts, worn bright on the high ones."""
    n, f = fbm(w, h, 60, seed), fbm(w, h, 5, seed + 1, 2)
    rust = np.array([0.23, 0.145, 0.095]) * (0.7 + 0.6 * n[..., None])
    steel = np.array([0.30, 0.29, 0.275]) * (0.85 + 0.3 * f[..., None])
    k = np.clip(wear * (0.45 + 0.8 * n), 0, 1)[..., None]
    return rust * (1 - k) + steel * k, 0.82 - 0.36 * k[..., 0] + 0.08 * f, 0.25 + 0.65 * k[..., 0]


def covers():
    x, y, w, h, m = grid("manhole")
    r, th = np.hypot(x, y), np.arctan2(y, x)
    R = w * 0.485
    ringed = smooth(R * 0.90, R * 0.89, r)
    stud = np.zeros((h, w))
    p = 22
    row = np.floor(y / p)
    a, b = (x + (row % 2) * p / 2) % p - p / 2, y % p - p / 2
    stud = smooth(8.2, 6.6, np.maximum(np.abs(a), np.abs(b)))
    stud *= smooth(R * 0.80, R * 0.78, r)
    band = smooth(R * 0.30, R * 0.31, r)
    stud *= band
    word = text(w, h, "SEWER", 52)
    top = np.maximum(stud, np.maximum(word * (1 - band), smooth(R * 0.84, R * 0.85, r) * smooth(R * 0.895, R * 0.885, r)))
    top = np.maximum(top, smooth(4, 2.5, np.abs(r - R * 0.31)))
    pick = np.zeros((h, w))
    for s in (-1, 1):
        pick = np.maximum(pick, smooth(9, 7, np.hypot(x - s * R * 0.72, y * 0.7)))
    top *= 1 - pick
    gap = smooth(5, 2.5, np.abs(r - R * 0.92))
    outer = smooth(R * 0.94, R * 0.95, r)
    top = np.maximum(top * ringed, outer * 0.9)
    H = nd.gaussian_filter(top, 1.0) - gap * 1.5 - pick * 1.5
    c, ro, me = iron(w, h, 1, nd.gaussian_filter(top, 0.8))
    low = (1 - np.clip(top, 0, 1)) * fbm(w, h, 26, 4)
    dark = np.clip(gap + pick, 0, 1)[..., None]
    c = c * (1 - 0.45 * low[..., None]) * (1 - 0.85 * dark)
    put("manhole", c, smooth(R + 1.5, R - 0.5, r), ro, me * (1 - dark[..., 0]), H, 4)

    x, y, w, h, m = grid("pullbox")
    q = lambda a, b, rr: np.hypot(np.maximum(np.abs(x) - a + rr, 0), np.maximum(np.abs(y) - b + rr, 0)) - rr
    o, i = q(w / 2 - 5, h / 2 - 5, 26), q(w / 2 - 42, h / 2 - 42, 12)
    n, g = fbm(w, h, 70, 10), fbm(w, h, 4, 11, 2)
    conc = np.array([0.40, 0.385, 0.36]) * (0.75 + 0.35 * n + 0.18 * (g - 0.5))[..., None]
    lid = i < 0
    gap = smooth(4, 2, np.abs(i))
    word = text(w, h, "ELECTRIC", 46)
    slot = np.zeros((h, w))
    for s in (-1, 1):
        slot = np.maximum(slot, smooth(2, -1, np.maximum(np.abs(x - s * (w / 2 - 82)) - 16, np.abs(y) - 6)))
    H = 0.5 + 0.12 * g - word * 0.6 - gap * 1.2 - slot
    dirt = nd.gaussian_filter(gap, 6) * 1.6
    c = conc * np.where(lid, 0.88, 1.0)[..., None] * (1 - 0.55 * word[..., None]) * (1 - 0.8 * np.clip(gap + slot, 0, 1)[..., None]) * (1 - 0.3 * np.clip(dirt, 0, 1)[..., None])
    put("pullbox", c, smooth(1, -1.5, o), 0.9, 0, H, 5)

    x, y, w, h, m = grid("grate")
    b = np.maximum(np.abs(x), np.abs(y))
    rim = smooth(w * 0.41, w * 0.42, b)
    p = 26
    bars = smooth(8.5, 6.5, np.abs((x + p / 2) % p - p / 2))
    cross = smooth(6, 4, np.abs(np.abs(y) - h * 0.14))
    top = np.maximum(rim, np.maximum(bars, cross))
    seam = smooth(3, 1.5, np.abs(b - w * 0.43))
    c, ro, me = iron(w, h, 20, top * 0.9)
    c = c * (0.06 + 0.94 * top[..., None]) * (1 - 0.8 * seam[..., None])
    put("grate", c, smooth(w * 0.485, w * 0.475, b), np.where(top > 0.4, ro, 1), me * top, nd.gaussian_filter(top, 1.2) - seam, 9)

    x, y, w, h, m = grid("trench")
    p = 32                                                       # a whole number of slots, so lengths join
    slot = smooth(7.5, 9.5, np.abs((x + p / 2) % p - p / 2)) * smooth(h * 0.36, h * 0.33, np.abs(y))
    c, ro, me = iron(w, h, 30, (1 - slot) * 0.8)
    n = 0.5 + 0.5 * np.cos(x * 2 * np.pi / w)                    # same at both ends
    c = np.array([0.27, 0.25, 0.235]) * (0.8 + 0.3 * n * fbm(w, h, 30, 31))[..., None]
    c = c * (1 - 0.92 * slot[..., None])
    side = smooth(h * 0.47, h * 0.44, np.abs(y))
    put("trench", c * (0.35 + 0.65 * side[..., None]), np.ones((h, w)), 0.55 + 0.4 * slot, 0.75 * (1 - slot), -nd.gaussian_filter(slot, 1.0) + side, 8)

    for name, word, seed in (("valve", "WATER", 40), ("cleanout", "C.O.", 50)):
        x, y, w, h, m = grid(name)
        r = np.hypot(x, y)
        R = w * 0.47
        t = np.maximum(text(w, h, word, 58 if name == "valve" else 72), smooth(4, 2.5, np.abs(r - R * 0.8)))
        gap = smooth(4, 2, np.abs(r - R * 0.9))
        c, ro, me = iron(w, h, seed, np.clip(t + 0.35, 0, 1))
        put(name, c * (1 - 0.8 * gap[..., None]), smooth(R + 1, R - 1, r), ro, me * (1 - gap), nd.gaussian_filter(t, 1) - gap, 2.2)


def spray(mask, w, h, seed):
    """A line of marking paint: soft dusty rim, worn off the high grains."""
    f, n = fbm(w, h, 3, seed, 2), fbm(w, h, 40, seed + 1)
    soft = nd.gaussian_filter(mask, 5)
    dust = nd.gaussian_filter(mask, 15) * (np.random.default_rng(seed).random((h, w)) > 0.82)
    return np.clip(soft * 1.35 - 0.28 * f - 0.32 * n, 0, 1) * 0.85 + 0.22 * dust


def paint():
    def draw(name, fn):
        _, _, w, h, _ = frame(name)
        im = Image.new("L", (w, h), 0)
        fn(ImageDraw.Draw(im), w, h)
        return np.asarray(im) / 255.0, w, h
    m, w, h = draw("arrow", lambda d, w, h: (d.line([(40, 132), (250, 120), (452, 128)], 255, 15), d.line([(385, 72), (456, 128), (392, 190)], 255, 15), d.text((180, 60), "E 18\"", 255, font=ImageFont.load_default(54), anchor="mm", stroke_width=2)))
    put("arrow", np.zeros((h, w, 3)) + (0.62, 0.11, 0.07), spray(m, w, h, 60), 0.8)
    m, w, h = draw("cross", lambda d, w, h: (d.line([(60, 66), (190, 196)], 255, 16), d.line([(196, 58), (64, 190)], 255, 16)))
    put("cross", np.zeros((h, w, 3)) + (0.05, 0.27, 0.62), spray(m, w, h, 62), 0.8)
    for name in ("tape_l", "strip"):
        m, w, h = draw(name, (lambda d, w, h: (d.polygon([(40, 60), (216, 52), (218, 98), (88, 104), (92, 214), (46, 216)], 255))) if name == "tape_l" else (lambda d, w, h: d.polygon([(8, 44), (300, 36), (330, 52), (504, 40), (506, 88), (310, 94), (12, 92)], 255)))
        f, n = fbm(w, h, 34, 64), fbm(w, h, 7, 65, 2)
        a = m * smooth(0.22, 0.3, f + 0.35 * n - 0.05)
        wr = fbm(w, h, 14, 66)
        col = np.array((0.12, 0.33, 0.55) if name == "tape_l" else (0.62, 0.56, 0.42)) * (0.72 + 0.35 * f)[..., None]
        put(name, col, a, 0.5, 0, nd.gaussian_filter(a, 1) + 0.6 * wr, 0.9)
    x, y, w, h, m = grid("paint")                                   # the rest of a painted curb or a painted line
    n, f = fbm(w, h, 44, 70), fbm(w, h, 5, 71, 3)
    a = smooth(0.52, 0.56, n * 0.55 + f * 0.45) * smooth(h * 0.42, h * 0.36, np.abs(y) + 10 * (f - 0.5)) * smooth(w * 0.49, w * 0.42, np.abs(x) + 60 * (n - 0.5))
    put("paint", np.array((0.50, 0.075, 0.05)) * (0.8 + 0.4 * f)[..., None], a * 0.9, 0.6, 0, a, 0.5)


def dirt():
    for name, seed, col in (("stain_a", 80, (0.10, 0.062, 0.035)), ("stain_b", 84, (0.055, 0.05, 0.045))):
        x, y, w, h, m = grid(name)
        n, f = fbm(w, h, 110, seed), fbm(w, h, 26, seed + 1)
        r = np.hypot(x, y) / (w / 2) + (n - 0.5) * 0.9 + (f - 0.5) * 0.25
        body = smooth(0.62, 0.5, r)
        rim = np.exp(-(((r - 0.57) / 0.035) ** 2))
        a = body * (0.24 + 0.16 * f) + rim * 0.28 * n
        R = np.random.default_rng(seed)
        for _ in range(26 if name == "stain_a" else 9):
            t, d, s = R.uniform(0, 2 * np.pi), R.uniform(0.55, 0.9) * w / 2, R.uniform(1.5, 9)
            a = np.maximum(a, 0.42 * smooth(s + 1.5, s - 1, np.hypot(x - d * np.cos(t), (y - d * np.sin(t)))))
        a *= smooth(1.0, 0.86, np.hypot(x, y) / (w / 2))
        put(name, np.zeros((h, w, 3)) + col, a, 0.7 if name == "stain_a" else 0.6)
    x, y, w, h, m = grid("splash")
    f = fbm(w, h, 30, 90)
    a = 0.5 * smooth(0.5, 0.4, np.hypot(x, y) / (w / 2) + (f - 0.5) * 0.7)
    R = np.random.default_rng(91)
    for _ in range(40):
        t, d, s = R.uniform(0, 2 * np.pi), R.uniform(0.35, 0.9) * w / 2, R.uniform(1, 5)
        a = np.maximum(a, 0.5 * smooth(s + 1, s - 1, np.hypot(x - d * np.cos(t), y - d * np.sin(t))))
    put("splash", np.zeros((h, w, 3)) + (0.09, 0.05, 0.028), a, 0.55)
    x, y, w, h, m = grid("drip")
    a = np.zeros((h, w)); X = -w / 2 + 20
    while X < w / 2 - 20:
        s, o = R.uniform(3, 10), R.normal(0, 9)
        a = np.maximum(a, R.uniform(0.35, 0.7) * smooth(s + 1.5, s - 1.5, np.hypot((x - X) * R.uniform(0.7, 1), y - o)))
        X += R.uniform(18, 60)
    put("drip", np.zeros((h, w, 3)) + (0.07, 0.045, 0.03), a, 0.6)
    for name, seed in (("rust_ring", 95), ("rust_foot", 97)):
        x, y, w, h, m = grid(name)
        n, f = fbm(w, h, 40, seed), fbm(w, h, 9, seed + 1)
        r = np.hypot(x, y) + (n - 0.5) * 26
        k = np.exp(-(((r - w * 0.3) / (w * 0.035)) ** 2)) if name == "rust_ring" else smooth(w * 0.34, w * 0.1, r)
        a = np.clip(k * (0.45 + 0.6 * f) + 0.22 * smooth(w * 0.48, w * 0.2, r) * n, 0, 0.9)
        put(name, np.array((0.33, 0.13, 0.045)) * (0.6 + 0.6 * f)[..., None], a, 0.9)
    x, y, w, h, m = grid("tire")
    n, f = fbm(w, h, 90, 100), fbm(w, h, 4, 101, 2)
    tread = 0.45 + 0.55 * smooth(-0.2, 0.4, np.sin((x + np.abs(y) * 1.1) * 2 * np.pi / 22))
    wide = h * 0.33 * (0.92 + 0.1 * n)
    lane = smooth(wide + 4, wide - 6, np.abs(y + 6 * np.sin(x / 190))) * (0.6 + 0.4 * smooth(h * 0.12, h * 0.3, np.abs(y)))
    put("tire", np.zeros((h, w, 3)) + (0.045, 0.043, 0.042), lane * tread * (0.12 + 0.5 * n) * (0.55 + 0.6 * f) * smooth(w / 2, w * 0.3, np.abs(x)), 0.72)
    x, y, w, h, m = grid("scooter")
    c = 26 * np.sin(x / 210 + 0.5)
    n = fbm(w, h, 70, 103)
    a = smooth(13, 6, np.abs(y - c)) * (0.25 + 0.7 * n) * (0.5 + 0.6 * fbm(w, h, 4, 104, 2)) * smooth(w / 2, w * 0.25, np.abs(x + 60 * (n - 0.5)))
    put("scooter", np.zeros((h, w, 3)) + (0.04, 0.038, 0.037), a * 0.8, 0.7)
    x, y, w, h, m = grid("scuff")
    a = np.zeros((h, w))
    for _ in range(26):
        X, Y, l, t, s = R.uniform(-w * .4, w * .4), R.uniform(-h * .36, h * .36), R.uniform(30, 190), R.normal(0, 0.06), R.uniform(1.5, 7)
        u, v = (x - X) * np.cos(t) + (y - Y) * np.sin(t), -(x - X) * np.sin(t) + (y - Y) * np.cos(t)
        a = np.maximum(a, R.uniform(0.25, 0.7) * smooth(s + 1, s - 1.5, np.abs(v)) * smooth(l, l * 0.5, np.abs(u)))
    put("scuff", np.zeros((h, w, 3)) + (0.04, 0.038, 0.037), a * (0.4 + 0.7 * fbm(w, h, 5, 107, 2)), 0.7)
    x, y, w, h, m = grid("patch")
    n, f = fbm(w, h, 90, 108), fbm(w, h, 4, 109, 2)
    q = np.maximum(np.abs(x), np.abs(y)) / (w / 2) + (n - 0.5) * 0.12 + 0.06 * (fbm(w, h, 20, 110) - 0.5)
    put("patch", np.array((0.40, 0.392, 0.375)) * (0.8 + 0.2 * n + 0.2 * f)[..., None] * (1 - 0.35 * np.exp(-(((q - 0.88) / 0.02) ** 2)))[..., None], smooth(0.92, 0.88, q), 0.88, 0, 0.6 * f + nd.gaussian_filter(smooth(0.92, 0.88, q), 3), 1.6)
    for name, seed, col in (("gum_a", 120, 0.055), ("gum_b", 122, 0.075), ("gum_c", 124, 0.24)):
        x, y, w, h, m = grid(name)
        n, f = fbm(w, h, 36, seed), fbm(w, h, 8, seed + 1)
        r = np.hypot(x * (1 + 0.15 * n), y) / (w / 2) + (n - 0.5) * 0.7
        a = smooth(0.72, 0.62, r)
        put(name, np.zeros((h, w, 3)) + np.array((col, col * 0.96, col * 0.93)) * (0.75 + 0.5 * f)[..., None], a * 0.92, 0.75, 0, nd.gaussian_filter(a, 4) + 0.3 * f, 1.4)


def bits():
    x, y, w, h, m = grid("cup")                                      # a paper cup trodden flat, plain
    t = (y + h / 2) / h
    half = w * (0.36 - 0.11 * t)
    f, n = fbm(w, h, 50, 130), fbm(w, h, 12, 131)
    fold = np.abs(((x * 0.8 + y * 0.5 + 40 * (f - 0.5)) / 46) % 1 - 0.5)
    a = smooth(1.5, -1.5, np.abs(x + 6 * (f - 0.5)) - half) * smooth(h * 0.44, h * 0.43, np.abs(y))
    band = smooth(1, -1, np.abs(y - 6) - h * 0.17)
    c = np.array((0.68, 0.66, 0.62)) * (1 - band[..., None]) + np.array((0.33, 0.2, 0.11)) * band[..., None]
    rim = smooth(5, 2, np.abs(y + h * 0.41))
    put("cup", c * (0.68 + 0.25 * f + 0.25 * fold + 0.12 * rim)[..., None], a, 0.6, 0, nd.gaussian_filter(fold * 1.2 + rim + a, 1.5), 7)
    for name, seed, col in (("napkin", 134, (0.7, 0.69, 0.66)), ("wrapper", 137, (0.45, 0.13, 0.08))):
        x, y, w, h, m = grid(name)
        f, n = fbm(w, h, 30, seed), fbm(w, h, 11, seed + 1)
        q = np.maximum(np.abs(x * 0.96 + y * 0.28), np.abs(y * 0.96 - x * 0.28) * (1.0 if name == "napkin" else 1.7)) + 16 * (f - 0.5)
        ridge = 1 - np.abs(2 * f - 1)
        put(name, np.array(col) * (0.6 + 0.5 * ridge)[..., None], smooth(44, 42, q), 0.85 if name == "napkin" else 0.3, 0 if name == "napkin" else 0.3, nd.gaussian_filter(ridge + 0.4 * n, 1.2), 5)
    for name, col, k in (("lid", (0.62, 0.61, 0.59), 0.45), ("cap", (0.36, 0.37, 0.38), 0.42)):
        x, y, w, h, m = grid(name)
        r = np.hypot(x, y)
        R = w * 0.44 + (1.6 * np.cos(np.arctan2(y, x) * 21) if name == "cap" else 0)
        H = smooth(4, 2, np.abs(r - w * 0.36)) + 0.7 * smooth(3, 1.5, np.abs(r - w * 0.22))
        put(name, np.array(col) * (0.7 + 0.25 * fbm(w, h, 20, 140))[..., None], smooth(R + 1, R - 1, r), k, 0.9 if name == "cap" else 0, nd.gaussian_filter(H, 1.2), 1.6)
    x, y, w, h, m = grid("butt")
    f = fbm(w, h, 10, 142)
    a = smooth(1.5, -1, np.abs(y + 4 * np.sin(x / 30)) - 13) * smooth(52, 50, np.abs(x))
    put("butt", np.where((x < 0)[..., None], np.array((0.45, 0.22, 0.08)), np.array((0.6, 0.58, 0.55))) * (0.7 + 0.4 * f)[..., None], a, 0.9, 0, np.sqrt(np.clip(1 - (y / 14) ** 2, 0, 1)), 6)
    for name, seed in (("twig_a", 150), ("twig_b", 152), ("twig_c", 154)):
        x, y, w, h, m = grid(name)
        R = np.random.default_rng(seed)
        H = np.zeros((h, w))
        c = 14 * np.sin(x / 46 + seed) + 4 * np.sin(x / 13)
        t = np.clip(5.5 - 3 * (x / w + 0.5), 1.5, 6)
        H = np.maximum(H, np.sqrt(np.clip(1 - ((y - c) / t) ** 2, 0, 1)) * (np.abs(x) < w * 0.46))
        for _ in range(3):
            X, s, l = R.uniform(-w * .3, w * .2), R.choice([-1, 1]), R.uniform(30, 60)
            u = x - X
            cc = 14 * np.sin(X / 46 + seed) + 4 * np.sin(X / 13) + s * u * 0.7
            H = np.maximum(H, np.sqrt(np.clip(1 - ((y - cc) / 2.4) ** 2, 0, 1)) * (u > 0) * (u < l))
        put(name, np.array((0.155, 0.105, 0.07)) * (0.6 + 0.8 * fbm(w, h, 8, seed + 1))[..., None], smooth(0.05, 0.35, H), 0.9, 0, H, 5)
    x, y, w, h, m = grid("pod_a")                                     # a prickly seed ball (London plane, sweetgum)
    r = np.hypot(x, y) / (w * 0.4)
    k = 0.5 + 0.5 * np.sin(x * 0.75) * np.sin(y * 0.75)
    H = np.sqrt(np.clip(1 - r**2, 0, 1))
    put("pod_a", np.array((0.21, 0.135, 0.075)) * (0.35 + 0.9 * k * (0.4 + 0.6 * H))[..., None], smooth(1.04, 0.96, r + 0.1 * k), 0.95, 0, H * 2.2 + 0.35 * k, 14)
    x, y, w, h, m = grid("pod_b")                                     # a flat curled pod
    c = 0.006 * x * x - 14
    half = 9 + 3 * np.sin(x / 6.5)
    H = np.sqrt(np.clip(1 - ((y - c) / half) ** 2, 0, 1)) * (np.abs(x) < 54)
    put("pod_b", np.array((0.16, 0.085, 0.045)) * (0.6 + 0.7 * H)[..., None], smooth(0.05, 0.3, H), 0.6, 0, H, 5)


# name of the set, how many of its leaves to take, colours they are pushed toward (dry brown, tan, yellow, green)
SETS = (("LeafSet022", 3), ("LeafSet024", 4), ("LeafSet015", 3), ("LeafSet028", 3), ("LeafSet030", 3))
TONES = ((0.27, 0.155, 0.07), (0.36, 0.25, 0.12), (0.43, 0.31, 0.09), (0.21, 0.115, 0.055), (0.17, 0.18, 0.06), (0.33, 0.165, 0.06))


def leaves(src):
    out = []
    for name, take in SETS:
        rd = lambda k: np.asarray(Image.open(os.path.join(src, name, f"{name}_1K-JPG_{k}.jpg")).convert("RGB")).astype(float) / 255
        col, op, nm, ro = rd("Color") ** 2.2, rd("Opacity")[..., 0], rd("NormalGL"), rd("Roughness")[..., 0]
        lab, n = nd.label(op > 0.5)
        size = np.bincount(lab.ravel())[1:]
        for i in np.argsort(-size)[:take]:
            sj, si = nd.find_objects(lab)[i]
            if size[i] < 1500:
                continue
            m = nd.gaussian_filter((lab[sj, si] == i + 1).astype(float), 0.6)
            ys, xs = np.nonzero(m > 0.5)
            ang = 0.5 * math.degrees(math.atan2(2 * np.cov(xs, ys)[0, 1], np.cov(xs, ys)[0, 0] - np.cov(xs, ys)[1, 1]))
            c = col[sj, si]
            lum = c.mean(-1)
            lum = lum / max(1e-4, lum[m > 0.5].mean())
            q = np.dstack([lum, nm[sj, si][..., 0], nm[sj, si][..., 1], ro[sj, si], m])
            q[m < 0.4] = (1, 0.5, 0.5, 0.8, 0)
            h, w = m.shape
            d = int(math.hypot(h, w)) + 4
            big = np.zeros((d, d, 5)); big[..., 0] = 1; big[..., 1:3] = 0.5; big[..., 3] = 0.8
            big[(d - h) // 2:(d - h) // 2 + h, (d - w) // 2:(d - w) // 2 + w] = q
            q = np.dstack([nd.rotate(big[..., k], ang, reshape=False, order=1, mode="nearest") for k in range(5)])
            a = math.radians(ang)
            nx, ny = q[..., 1] - 0.5, q[..., 2] - 0.5
            q[..., 1], q[..., 2] = nx * math.cos(a) - ny * math.sin(a) + 0.5, nx * math.sin(a) + ny * math.cos(a) + 0.5
            ys, xs = np.nonzero(q[..., 4] > 0.4)
            q = q[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            out.append(q)
    print(len(out), "leaves")
    return out[:16]


def fit(q, box):
    k = box / max(q.shape[:2])
    s = nd.gaussian_filter(q, (0.45 / k, 0.45 / k, 0)) if k < 1 else q
    return np.clip(nd.zoom(s, (k, k, 1), order=1), 0, 1.6)


def tint(q, i, R):
    t = np.array(TONES[i % len(TONES)])
    h, w = q.shape[:2]
    n = fbm(w, h, max(8, w / 5), int(R.integers(1e6)))
    return t * q[..., :1] * (0.72 + 0.5 * n[..., None])


def litterfall(src):
    L = leaves(src)
    R = np.random.default_rng(200)
    for i in range(16):
        q = fit(L[i % len(L)], C - 10)
        sj, si, w, h, m = frame(f"leaf_{i}")
        a, b = (h - q.shape[0]) // 2, (w - q.shape[1]) // 2
        J, I = slice(sj.start + a, sj.start + a + q.shape[0]), slice(si.start + b, si.start + b + q.shape[1])
        c = tint(q, i, R)
        rgb[sj, si] = np.array(TONES[i % len(TONES)]) * 0.8
        rgb[J, I] = np.where(q[..., 4:] > 0.25, c, np.array(TONES[i % len(TONES)]) * 0.8)
        alpha[J, I] = q[..., 4]
        rough[J, I] = np.clip(q[..., 3] * 0.5 + 0.4, 0, 1)
        nrm[J, I] = (q[..., 1:3] * 2 - 1) * 1.0
    for name, count, seed in (("pile_a", 210, 1), ("pile_b", 120, 2), ("pile_c", 90, 3)):
        sj, si, w, h, m = frame(name)
        R = np.random.default_rng(300 + seed)
        c = np.zeros((h, w, 3)) + (0.10, 0.065, 0.035); a = np.zeros((h, w)); no = np.zeros((h, w, 2)); ro = np.full((h, w), 0.9)
        x, y, *_ = grid(name)
        n = fbm(w, h, 70, 310 + seed)
        ground = smooth(0.75, 0.2, np.hypot(x, y) / (w / 2) + (n - 0.5) * 0.8) * (0.5 if name != "pile_c" else 0.15) * (0.4 + 0.6 * fbm(w, h, 4, 320 + seed, 2))
        a = ground.copy()
        for k in range(count):
            q = fit(L[int(R.integers(len(L)))], R.uniform(26, 62))
            t = R.uniform(0, 360)
            q = np.dstack([nd.rotate(q[..., z], t, order=1, cval=(1, 0.5, 0.5, 0.8, 0)[z]) for z in range(5)])
            rad = min(abs(R.normal(0, 0.36 if name != "pile_c" else 0.5)), 0.8) * w / 2
            ph = R.uniform(0, 2 * np.pi)
            jy, ix = int(h / 2 + rad * np.sin(ph) - q.shape[0] / 2), int(w / 2 + rad * np.cos(ph) - q.shape[1] / 2)
            if jy < 4 or ix < 4 or jy + q.shape[0] > h - 4 or ix + q.shape[1] > w - 4:
                continue
            J, I = slice(jy, jy + q.shape[0]), slice(ix, ix + q.shape[1])
            on = q[..., 4]
            sh = nd.gaussian_filter(on, 3)                                  # a leaf darkens what lies under it
            c[J, I] *= (1 - 0.45 * sh)[..., None]
            c[J, I] = c[J, I] * (1 - on[..., None]) + tint(q, int(R.integers(6)), R) * on[..., None]
            r = math.radians(t)
            nx, ny = q[..., 1] * 2 - 1, q[..., 2] * 2 - 1
            tilt = R.normal(0, 0.22, 2)
            nn = np.dstack([nx * math.cos(r) - ny * math.sin(r) + tilt[0], nx * math.sin(r) + ny * math.cos(r) + tilt[1]])
            no[J, I] = no[J, I] * (1 - on[..., None]) + nn * on[..., None]
            ro[J, I] = ro[J, I] * (1 - on) + 0.72 * on
            a[J, I] = np.maximum(a[J, I], np.maximum(on, sh * 0.35))
        rgb[sj, si], alpha[sj, si], nrm[sj, si], rough[sj, si] = c, a, no, ro


def main():
    covers(); paint(); dirt(); bits(); litterfall(sys.argv[1])
    os.makedirs(OUT, exist_ok=True)
    # Colour runs on past the outline, so smaller sizes get no fringe.
    idx = nd.distance_transform_edt(alpha < 0.02, return_distances=False, return_indices=True)
    flood = rgb[idx[0], idx[1]]
    cell = lambda a: a
    enc = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
    srgb = np.where(flood <= 0.0031308, flood * 12.92, 1.055 * np.clip(flood, 1e-6, 1) ** (1 / 2.4) - 0.055)
    color = Image.fromarray(np.dstack([enc(srgb), enc(alpha)]), "RGBA")
    nr = Image.fromarray(np.dstack([enc(np.clip(nrm, -1, 1) * 0.5 + 0.5), enc(rough), enc(metal)]), "RGBA")
    for im, name in ((color, "decal_color"), (nr, "decal_nrm")):
        im.save(f"{OUT}/{name}_2k.png")
        half = Image.merge("RGBA", [b.resize((SIZE // 2, SIZE // 2), Image.BOX) for b in im.split()])
        half.save(f"{OUT}/{name}_1k.png")
    json.dump({"cells": SIZE // C, "items": {k: list(v) for k, v in CELLS.items()}}, open(os.path.join(ROOT, "src", "nature", "wear", "atlas.json"), "w"), indent=0)
    # a look at it on grey paving
    a = alpha[..., None]
    prev = (flood * a + 0.33 * (1 - a)) * (1 + 0.6 * (nrm[..., :1] * -0.5 + nrm[..., 1:] * 0.6))
    Image.fromarray(enc(np.clip(prev, 0, 1) ** (1 / 2.2))).save(os.path.join(ROOT, ".tmp", "nature", "wear", "atlas.png"))


main()
