"""Dwight Bentel Hall textures, drawn with numpy (no photographs).

atlas (1024 x 2048): the strips below run along U and repeat every 2.4 m, the pictures and swatches do not repeat.
    A       1.20 m   brick base with the open diamond lattice, olive tile centres (west part, lawn side)
    B       1.20 m   brick base with cream-edged green diamonds (formal east block)
    FRIEZE  0.60 m   the lattice again, for the band under the west eaves
    LINE    0.11 m   one course of bricks on edge: outlines of the wall panels
    PANEL, WIN, BIG  the small brick picture field; windows for the far model
    SW               flat colour swatches (see kit.Kit.swatches)
    PORTAL           right half of the chevron field round the north arch, lying on its side (U = height)
plus stucco, brick, tile (for the corrugated roof), tile_flat (far model), concrete and ivy.
"""
import math
import os

import numpy as np

from lib import texgen as tg

W, H = 1024, 2048
MU = 2.4                       # meters per repeat along U
PX = MU / W
ROWS = {"A": (0, 512), "B": (512, 1024), "FRIEZE": (1024, 1280), "LINE": (1280, 1328), "MIX": (1328, 1584), "PORTAL": (1584, 2048)}
PORTAL_Z0, PORTAL_H, PORTAL_W = 0.62, 4.52, 2.70      # the portal picture: height range and half width in meters
ARCH = {"r": 1.30, "spring": 2.90, "stucco": 1.60, "ring": 1.82}

BRICKS = ["#8a4c3e", "#7f4537", "#935746", "#763f33", "#87523f", "#9a5f4a"]
MORTAR = "#9d907c"
CREAM = "#cdc3a9"
OLIVE = "#77724c"
GREEN = "#3e7859"

#            colour     rough  metal
SWATCHES = {
    "cream": ("#d6cba6", 0.55, 0.0), "soffit": ("#3a2f28", 0.85, 0.0), "gutter": ("#56705c", 0.60, 0.25), "brown": ("#4a2c26", 0.62, 0.0), "door": ("#5a3626", 0.50, 0.0),
    "doorgrey": ("#8d9390", 0.60, 0.0), "glass": ("#26323a", 0.06, 0.92), "blind": ("#a39f92", 0.55, 0.0), "brickred": ("#7f4637", 0.90, 0.0), "olive": ("#77724c", 0.50, 0.0),
    "green": ("#3e7859", 0.40, 0.0), "rail": ("#4d4742", 0.45, 0.6), "bronze": ("#41382c", 0.45, 0.8), "lamp": ("#e8dfc6", 0.35, 0.0), "stone": ("#c2b89f", 0.88, 0.0),
    "deck": ("#87827a", 0.93, 0.0), "dark": ("#0e0c0b", 1.0, 0.0), "sign": ("#7f8587", 0.40, 0.7), "wallgrey": ("#8f8c86", 0.85, 0.0), "pot": ("#a65a3e", 0.85, 0.0),
    "paver": ("#8a4538", 0.80, 0.0), "mortar": ("#cbbfae", 0.92, 0.0), "stuccoS": ("#a89a81", 0.95, 0.0), "bin": ("#1f4f8f", 0.5, 0.0), "white": ("#e9e6dd", 0.6, 0.0)}
SW_X, SW_Y, SW_N, SW_S = 784, 1328, 5, 48


def uv(x, y):
    return x / W, 1.0 - y / H


def swatch_uvs():
    return {n: uv(SW_X + (i % SW_N + 0.5) * SW_S, SW_Y + (i // SW_N + 0.5) * SW_S) for i, n in enumerate(SWATCHES)}


def strips():
    out = {}
    for k, name, h in (("A", "A", 1.2), ("B", "B", 1.2), ("FRIEZE", "frieze", 0.6), ("LINE", "line", 48 * PX)):
        y0, y1 = ROWS[k]
        out[name] = (1.0 - (y1 - 1.0) / H, 1.0 - (y0 + 1.0) / H, MU, h)
    return out


def pictures():
    def r(x0, y0, x1, y1):
        a, b = uv(x0 + 1, y1 - 1), uv(x1 - 1, y0 + 1)
        return (a[0], a[1], b[0], b[1])
    y = ROWS["MIX"][0]
    return {"panel": r(0, y, 510, y + 240), "win": r(514, y, 624, y + 250), "big": r(628, y, 780, y + 250),
            "dia": r(0, ROWS["A"][0] + 90, 171, ROWS["A"][0] + 281)}


def portal_uv(dx, z):
    """UV of a point on the portal field: dx = distance from the arch centre line, z = height."""
    y0, y1 = ROWS["PORTAL"]
    d = min(max(abs(dx) / PORTAL_W, 0.002), 0.998)
    return min(max((z - PORTAL_Z0) / PORTAL_H, 0.001), 0.999), 1.0 - (y0 + d * (y1 - y0)) / H


# ------------------------------------------------------------------------------------------------- drawing
class Canvas:
    """Colour, height (m) and roughness of one region; x, y in meters, y up from the bottom."""

    def __init__(self, w, h, px, seed, ground=MORTAR):
        self.px = px
        self.x, self.y = np.meshgrid((np.arange(w) + 0.5) * px, (h - np.arange(h) - 0.5) * px)
        self.fine = tg.fbm((w, h), (max(2, w // 5), max(2, h // 5)), 3, seed)
        self.blot = tg.fbm((w, h), (max(2, w // 40), max(2, h // 40)), 3, seed + 3)
        self.rgb = np.ones((h, w, 3)) * np.array(tg.rgb(ground))[None, None, :]
        self.hgt = np.zeros((h, w))
        self.rough = np.full((h, w), 0.92)

    def put(self, mask, color, height=None, rough=None):
        tg.paint(self.rgb, color, mask)
        if height is not None:
            self.hgt = self.hgt * (1 - mask) + height * mask
        if rough is not None:
            self.rough = self.rough * (1 - mask) + rough * mask

    def bricks(self, a, b, la, lb, where, joint=0.010, offset=0.5, seed=1, relief=0.006, colors=BRICKS):
        """Bricks la x lb (with their joint) in the coordinates a, b (any arrays in meters), only where the mask is set."""
        ib = np.floor(b / lb).astype(np.int64)
        aa = a + (ib % 2) * offset * la
        ia = np.floor(aa / la).astype(np.int64)
        d = tg.sd_box(aa - (ia + 0.5) * la, b - (ib + 0.5) * lb, (la - joint) / 2, (lb - joint) / 2)
        cols = np.array([tg.rgb(c) for c in colors])
        k = np.abs(np.sin(ia * 127.1 + ib * 311.7 + seed * 74.7) * 43758.5453) % 1.0
        k2 = np.abs(np.sin(ia * 269.5 + ib * 183.3 + seed * 31.3) * 24634.6345) % 1.0
        col = cols[(k * len(colors)).astype(np.int64) % len(colors)] * (0.90 + 0.20 * k2)[:, :, None]
        m = tg.cover(d, self.px * 1.3) * where
        self.put(m, col, relief * (0.8 + 0.2 * k2), 0.86)

    def shape(self, d, color, height=0.006, rough=0.5, grow=0.0):
        self.put(tg.cover(d - grow, self.px * 1.2), color, height, rough)

    def finish(self):
        s = 1.0 + 0.16 * (self.fine - 0.5) + 0.18 * (self.blot - 0.5)
        self.rgb = np.clip(self.rgb * s[:, :, None], 0, 1)
        self.hgt = self.hgt + 0.0012 * self.fine
        return self


def box01(v, a, b, px):
    """1 where a < v < b."""
    return np.clip((v - a) / px + 0.5, 0, 1) * np.clip((b - v) / px + 0.5, 0, 1)


def lattice(c, y0, y1, period, olive):
    """Cream field, a diagonal lattice of short red bricks, a small tile in every diamond and on every crossing."""
    px = c.px
    ym, hh = (y0 + y1) / 2, (y1 - y0) / 2
    zone = box01(c.y, y0, y1, px)
    c.put(zone, CREAM, 0.0, 0.93)
    hx = period / 2
    lx = (c.x / period - np.floor(c.x / period) - 0.5) * period
    dy = c.y - ym
    n = math.hypot(hx, hh)
    for sgn in (1, -1):                    # the two families of lattice lines, made of bricks across the line
        q = (c.x * hh + sgn * dy * hx) / n                    # distance across, meters
        w = period * hh / n                                   # spacing of the lines
        t = (sgn * c.x * hx - dy * hh) / n                    # along the line
        off = (q / w - np.floor(q / w) - 0.5) * w
        c.bricks(t, off + 0.0375 + 50 * 0.075, 0.066, 0.075, tg.cover(np.abs(off) - 0.0375, px) * zone, joint=0.009, offset=0.0, seed=11 + sgn)
    for ox, oy, k in ((0.0, 0.0, 1.0), (hx, 0.0, 1.0), (-hx, 0.0, 1.0), (0, hh, 0.9), (0, -hh, 0.9)):
        d = tg.sd_diamond(lx - ox, dy - oy, 0.054 * k, 0.058 * k)
        c.put(tg.cover(d - 0.010, px) * zone, MORTAR, 0.0)
        c.put(tg.cover(d, px) * zone, olive, 0.010, 0.45)


def region_a(seed=21):
    c = Canvas(W, 512, PX, seed)
    y = c.y
    c.bricks(y - 0.99, c.x, 0.21, MU / 38, box01(y, 0.99, 1.20, PX), offset=0.0, seed=3, joint=0.012)
    lattice(c, 0.54, 0.99, 0.40, OLIVE)
    c.bricks(c.x, y, 0.20, 0.0675, box01(y, 0.4725, 0.54, PX), seed=5)
    c.bricks(y - 0.265, c.x + 0.02, 0.2075, MU / 36, box01(y, 0.265, 0.4725, PX), offset=0.0, seed=7, joint=0.014)
    c.bricks(c.x, y + 0.005, 0.20, 0.0675, box01(y, -1, 0.265, PX), seed=9)
    return c.finish()


def region_b(seed=22):
    c = Canvas(W, 512, PX, seed)
    y = c.y
    c.bricks(y - 0.99, c.x, 0.21, MU / 38, box01(y, 0.99, 1.20, PX), offset=0.0, seed=13, joint=0.012)
    c.bricks(c.x, y + 0.02, 0.20, 0.0675, box01(y, -1, 0.99, PX), seed=15)
    p = MU / 8
    lx = (c.x / p - np.floor(c.x / p) - 0.5) * p
    dy = y - 0.72
    for d, col, h in ((0.150, MORTAR, 0.002), (0.140, CREAM, 0.009), (0.098, MORTAR, 0.003), (0.090, "#a0594a", 0.007), (0.066, MORTAR, 0.003), (0.058, GREEN, 0.012)):
        c.put(tg.cover(tg.sd_diamond(lx, dy, d * 0.98, d * 1.28), PX), col, h, 0.42 if col in (GREEN, CREAM) else 0.9)
    lx2 = (np.abs(lx) - p / 2)
    for d, col, h in ((0.056, MORTAR, 0.002), (0.047, GREEN, 0.012)):
        for oy in (0.17, -0.17):
            c.put(tg.cover(tg.sd_diamond(lx2, dy - oy, d, d * 1.15), PX), col, h, 0.42 if col == GREEN else 0.9)
    return c.finish()


def region_frieze(seed=23):
    c = Canvas(W, 256, PX, seed)
    y = c.y
    lattice(c, 0.075, 0.525, 0.40, OLIVE)
    for a in (0.0, 0.525):
        c.bricks(c.x, y - a, MU / 12, 0.075, box01(y, a, a + 0.075, PX), offset=0.0, seed=17)
    return c.finish()


def region_line(seed=24):
    c = Canvas(W, 48, PX, seed)
    c.bricks(c.y + 0.004, c.x, 0.1205, MU / 36, np.ones_like(c.x), offset=0.0, seed=19, joint=0.012, relief=0.008)
    return c.finish()


def region_panel(seed=25):
    """1.70 x 0.80 m: brick border and field, two grids of cream tile, a green diamond in a ring of bricks."""
    px = 1.70 / 510
    c = Canvas(510, 240, px, seed)
    x, y = c.x - 0.85, c.y - 0.40
    c.bricks(c.x, c.y, 0.20, 0.0667, np.ones_like(x), seed=21)
    inner = tg.sd_box(x, y, 0.72, 0.27)
    for ax, ay, n in ((c.y, c.x, 0), (c.x, c.y, 1)):
        zone = tg.cover(inner, px) * 0 + (1 - tg.cover(inner, px)) * ((np.abs(y) > 0.27) if n == 0 else (np.abs(y) <= 0.27))
        c.put(zone, MORTAR, 0.0)
        c.bricks(ax - (0.67 if n == 0 else 0.0), ay, 0.13, 0.0667, zone, offset=0.0, seed=23 + n)
    for s in (-1, 1):
        gx, gy = x - s * 0.505, y
        zone = tg.cover(tg.sd_box(gx, gy, 0.155, 0.215), px)
        c.put(zone, MORTAR, 0.0)
        c.bricks(gx + 0.155, gy + 0.215, 0.31 / 4, 0.43 / 6, zone, offset=0.0, seed=27, joint=0.014, colors=["#d3c9a6", "#cbbf9b", "#d9d0b2"], relief=0.007)
    r, t = np.hypot(x, y), np.arctan2(y, x)
    ring = tg.cover(r - 0.27, px)
    c.put(ring, MORTAR, 0.0)
    c.bricks(r - 0.15, (t + np.pi) * 0.21, 0.12, 2 * np.pi * 0.21 / 24, ring * (r > 0.15), offset=0.0, seed=29)
    c.shape(tg.sd_diamond(x, y, 0.135, 0.15), MORTAR, 0.0, 0.9)
    c.shape(tg.sd_diamond(x, y, 0.118, 0.132), GREEN, 0.014, 0.4)
    c.put(tg.cover(np.abs(x / 0.118 + y / 0.132) * 0.09 - 0.004, px) * tg.cover(tg.sd_diamond(x, y, 0.118, 0.132), px), MORTAR, 0.004)
    return c.finish()


def region_portal(seed=26):
    """Half of the chevron field: x = distance from the centre line, y = height above PORTAL_Z0."""
    h = 1024
    w = 464
    px = PORTAL_W / w
    c = Canvas(w, h, px, seed)
    x, y = (c.x), (c.y / px) * (PORTAL_H / h)
    z = y + PORTAL_Z0
    p = 0.46
    fx = np.abs(x / p - np.floor(x / p) - 0.5) * p
    side = (np.floor(x / p + 0.5) - np.floor(x / p)).astype(np.int64)
    q = (z - fx) / math.sqrt(2)
    t = (z + fx) / math.sqrt(2) + side * 0.05
    c.put(np.ones_like(x), "#c0ad96", 0.0)
    c.bricks(t, q, 0.205, 0.0675, np.ones_like(x), offset=0.5, seed=31, joint=0.013)
    edge = box01(x, 2.50, 2.62, px)
    c.put(edge, MORTAR, 0.0)
    c.bricks(x - 2.50, z, 0.12, 0.0675, edge, offset=0.0, seed=33)
    c.put(box01(x, 2.62, 3.0, px), "#a89a81", 0.001)
    # the roundel
    rx, ry = x - 2.02, z - 4.28
    r, a = np.hypot(rx, ry), np.arctan2(ry, rx)
    disc = tg.cover(r - 0.42, px)
    c.put(disc, MORTAR, 0.0)
    for r0, r1, n in ((0.29, 0.42, 34), (0.15, 0.28, 24)):
        rm = (r0 + r1) / 2
        c.bricks(r - r0, (a + np.pi) * rm, r1 - r0, 2 * np.pi * rm / n, disc * (r > r0) * (r < r1), offset=0.0, seed=35 + n)
    c.shape(tg.sd_diamond(rx, ry, 0.135, 0.15), MORTAR, 0.0, 0.9)
    c.shape(tg.sd_diamond(rx, ry, 0.12, 0.135), GREEN, 0.014, 0.4)
    # arch: brick ring and stucco archivolt, stilted on straight legs
    dz = np.maximum(z - ARCH["spring"], 0.0)
    r = np.hypot(x, dz)
    arc = np.where(z > ARCH["spring"], np.arctan2(dz, np.maximum(x, 1e-6)) * 1.71 + ARCH["spring"], z)
    ring = box01(r, ARCH["stucco"], ARCH["ring"], px)
    c.put(ring, MORTAR, 0.0)
    c.bricks(r - ARCH["stucco"], arc, ARCH["ring"] - ARCH["stucco"], 0.0675, ring, offset=0.0, seed=37)
    st = tg.cover(r - ARCH["stucco"], px)
    c.put(st, np.array(tg.rgb("#a89a81"))[None, None, :] * (0.9 + 0.2 * c.fine)[:, :, None], 0.004 * c.fine, 0.95)
    c.finish()
    out = Canvas(1024, w, PORTAL_H / 1024, seed)          # lie it on its side: U = height, row 0 = the centre line
    turn = lambda k: np.rot90(k, -1)[:, ::1] if k.ndim == 2 else np.rot90(k, -1)
    out.rgb, out.hgt, out.rough = turn(c.rgb), turn(c.hgt), turn(c.rough)
    # rot90(-1): the old bottom row becomes the first column on the left ... rows then run with the old x
    return out


def window_pic(w, h, meters, big=False):
    """A window for the far model."""
    px = meters / w
    c = Canvas(w, h, px, 5, ground="#26323a")
    mw, mh = w * px, h * px
    x, y = c.x, c.y
    fr = "#d6cba6"
    bars = np.zeros_like(x)
    def b(v, at, t):
        return tg.cover(np.abs(v - at) - t / 2, px)
    c.rough[:] = 0.2
    c.put(box01(y, mh * 0.45, mh, px) * 0.75, "#a9a698")
    if big:
        for k in range(1, 9):
            bars = np.maximum(bars, b(x, mw * k / 9, 0.028))
        for k in range(1, 10):
            bars = np.maximum(bars, b(y, mh * k / 10, 0.028))
        c.put(bars, fr)
        dark = np.maximum.reduce([b(x, mw * 0.2, 0.10), b(x, mw * 0.8, 0.10), b(y, mh * 0.8, 0.10), 1 - box01(x, 0.09, mw - 0.09, px), 1 - box01(y, 0.09, mh - 0.09, px)])
        c.put(dark, "#4a2c26")
    else:
        for k in (0.25, 0.75):
            bars = np.maximum(bars, b(x, mw * k, 0.03))
        bars = np.maximum.reduce([bars, b(x, mw * 0.5, 0.09), b(y, mh * 0.74, 0.08), b(y, mh * 0.25, 0.03), b(y, mh * 0.5, 0.03),
                                  1 - box01(x, 0.07, mw - 0.07, px), 1 - box01(y, 0.07, mh - 0.07, px)])
        c.put(bars, fr)
    return c


def atlas():
    base = np.zeros((H, W, 3))
    nrm = np.zeros((H, W, 3))
    nrm[:, :, :] = (0.5, 0.5, 1.0)
    rough = np.full((H, W), 0.9)
    metal = np.zeros((H, W))

    def place(c, x, y, meters):
        h, w = c.hgt.shape
        base[y:y + h, x:x + w] = c.rgb
        rough[y:y + h, x:x + w] = c.rough
        nrm[y:y + h, x:x + w] = tg.normal_map(c.hgt, meters, 1.0)

    place(region_a(), 0, ROWS["A"][0], (MU, 1.2))
    place(region_b(), 0, ROWS["B"][0], (MU, 1.2))
    place(region_frieze(), 0, ROWS["FRIEZE"][0], (MU, 0.6))
    place(region_line(), 0, ROWS["LINE"][0], (MU, 48 * PX))
    y = ROWS["MIX"][0]
    place(region_panel(), 0, y, (1.7, 0.8))
    place(window_pic(112, 252, 1.05), 513, y, (1.05, 2.36))
    place(window_pic(154, 252, 2.7, big=True), 627, y, (2.7, 4.42))
    place(region_portal(), 0, ROWS["PORTAL"][0], (PORTAL_H, PORTAL_W))
    for i, (n, (col, r, m)) in enumerate(SWATCHES.items()):
        x0, y0 = SW_X + (i % SW_N) * SW_S, SW_Y + (i // SW_N) * SW_S
        base[y0:y0 + SW_S, x0:x0 + SW_S] = tg.rgb(col)
        rough[y0:y0 + SW_S, x0:x0 + SW_S] = r
        metal[y0:y0 + SW_S, x0:x0 + SW_S] = m
        nrm[y0:y0 + SW_S, x0:x0 + SW_S] = (0.5, 0.5, 1.0)
    return base, nrm, np.dstack([np.ones_like(rough), rough, metal])


def half(a, k=2):
    h, w = a.shape[:2]
    return a[:h - h % k, :w - w % k].reshape(h // k, k, w // k, k, *a.shape[2:]).mean(axis=(1, 3))


def ivy(size=1024, meters=4.0, seed=51):
    """Creeper on a wall: brown stems that branch and climb, leaves in clusters. RGBA, repeats both ways."""
    rng = np.random.default_rng(seed)
    k = size / meters
    rgb = np.ones((size, size, 3)) * np.array(tg.rgb("#4c5a2c"))
    alpha = np.zeros((size, size))

    def dab(x, y, r, col, sx=1.0, ang=0.0):
        rr = int(math.ceil(r * max(1, sx) * 1.2)) + 1
        ix, iy = int(math.floor(x)), int(math.floor(y))
        g = np.arange(-rr, rr + 1)
        gx, gy = np.meshgrid(g + ix - x, g + iy - y)
        c, s = math.cos(ang), math.sin(ang)
        u, v = gx * c + gy * s, -gx * s + gy * c
        d = np.hypot(u / sx, v) - r * (0.86 + 0.14 * np.cos(3 * np.arctan2(v, u / sx)))
        m = np.clip(0.5 - d, 0, 1)
        yy, xx = np.meshgrid((g + iy) % size, (g + ix) % size, indexing="ij")
        a = m[:, :, None]
        rgb[yy, xx] = rgb[yy, xx] * (1 - a) + np.array(col) * (0.92 + 0.08 * np.clip(-v / r, -1, 1))[:, :, None] * a
        alpha[yy, xx] = np.maximum(alpha[yy, xx], m)

    tips = []

    def stem(x, y, a, w, n):
        for i in range(n):
            a += rng.normal(0, 0.16) + 0.02 * (math.pi / 2 - a)
            x += math.cos(a) * 3.0
            y -= math.sin(a) * 3.0
            ww = max(1.0, w * (1 - 0.7 * i / n))
            dab(x, y, ww, (np.array(tg.rgb("#5d4938")) * (0.8 + 0.4 * rng.random())))
            if i % 9 == 0:
                tips.append((x, y))
            if w > 1.4 and rng.random() < 0.030:
                stem(x, y, a + rng.choice((-1, 1)) * rng.uniform(0.4, 1.1), w * 0.62, int(n * 0.55))

    for i in range(11):
        stem((i + rng.random()) * size / 11, size * rng.random(), math.pi / 2 + rng.normal(0, 0.4), 3.0, 380)
    gate = tg.fbm((size, size), 3, 3, seed + 1)
    leaf = [np.array(tg.rgb(c)) for c in ("#4c5d2c", "#3f5125", "#596a35", "#34451f", "#6a6733", "#7a4f30")]
    for x, y in tips:
        dens = gate[int(y) % size, int(x) % size]
        for _ in range(int(np.clip((dens - 0.50) * 34, 0, 7) * rng.random() ** 1.6 + 0.3)):
            c = leaf[min(5, int(abs(rng.normal(0, 1.9))))]
            dab(x + rng.normal(0, 17), y + rng.normal(0, 17), rng.uniform(5, 9.5), c * rng.uniform(0.75, 1.2), 0.85, rng.uniform(0, 6.3))
    return np.dstack([np.clip(rgb, 0, 1), alpha])


def make(folder):
    os.makedirs(folder, exist_ok=True)
    p = lambda n: os.path.join(folder, n)
    b, n, o = atlas()
    tg.write_png(p("atlas_base.png"), b)
    tg.write_png(p("atlas_normal.png"), half(n))
    tg.write_png(p("atlas_orm.png"), half(o))
    tg.write_png(p("atlas_base_s.png"), half(b))
    tg.write_png(p("atlas_orm_s.png"), half(o, 4))
    st = tg.stucco(size=1024, meters=4.2, color="#b3a68d", seed=41, dash=1.0, grain=0.8, mottle=0.07, relief=0.010, roughness=0.95)
    tg.save_set(st, folder, "stucco")
    tg.write_png(p("stucco_base_s.png"), half(st.base))
    br = tg.brick(size=(512, 512), across=8, courses=24, colors=BRICKS, mortar="#93866f", seed=43, relief=0.005, tone=0.09)
    tg.save_set(br, folder, "brick")
    cols = ("#ab5940", "#a35139", "#b36247", "#994933", "#b56a51", "#a5563e")
    ti = tg.barrel_tile(size=(512, 512), cols=8, rows=6, profile=0, colors=cols, seed=45, weather=0.14)
    tg.save_set(ti, folder, "tile")
    tf = tg.barrel_tile(size=(512, 512), cols=8, rows=6, profile=1, colors=cols, seed=45, weather=0.14)
    tg.save_set(tf, folder, "tile_flat")
    co = tg.concrete(size=(512, 512), meters=3.0, color="#aaa496", seed=47, mottle=0.07, joints=(1.5, 1.5), joint_width=0.012)
    tg.save_set(co, folder, "concrete")
    tg.write_png(p("ivy.png"), ivy())


def files(folder):
    """The dicts lib.mats wants, for textures already on disk."""
    p = lambda n: os.path.join(folder, n)
    out = {}
    for n, m, r in (("stucco", (4.2, 4.2), 0.95), ("brick", (8 * 0.2035, 24 * 0.0665), 0.88), ("tile", (1.92, 1.98), 0.85), ("tile_flat", (1.92, 1.98), 0.85), ("concrete", (3.0, 3.0), 0.88)):
        out[n] = {"name": n, "meters": m, "base": p(n + "_base.png"), "normal": p(n + "_normal.png"), "orm": None, "roughness": r, "metallic": 0.0}
    return out


def materials(folder, small=False):
    """What build.py turns into materials: one dict each (name, images, texture size in meters)."""
    p = lambda n: os.path.join(folder, n)                          # noqa: E731
    f = files(folder)
    if small:
        return [{"name": "stucco", "base": p("stucco_base_s.png"), "roughness": 0.95, "meters": (4.2, 4.2)},
                {"name": "atlas", "base": p("atlas_base_s.png"), "orm": p("atlas_orm_s.png")},
                dict(f["tile_flat"], name="tile")]
    return [f["stucco"], f["brick"], dict(f["tile_flat"], name="tile"), f["concrete"],
            {"name": "atlas", "base": p("atlas_base.png"), "normal": p("atlas_normal.png"), "orm": p("atlas_orm.png")},
            {"name": "ivy", "base": p("ivy.png"), "roughness": 0.85, "meters": (4.0, 4.0), "cutout": True}]
