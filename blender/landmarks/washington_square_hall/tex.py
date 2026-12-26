"""Washington Square Hall textures, drawn with numpy (no photographs).

atlas (1024 x 1024):
    ring     0.18 m   flower tiles round the entrance arch, repeats every 1.44 m along U
    vault    0.66 m   dark floral tiles inside the arch, repeats every 1.32 m
    gable             5.2 x 2.9 m of teal and gold glazed tile
    win, win3         windows for the far model
    swatches          flat colours (see kit.Kit.swatches)
plus stucco, brick, tile (corrugated roof), tile_flat (far model) and concrete.
"""
import math
import os

import numpy as np

from lib import texgen as tg

W = H = 1024
RING = (0, 128, 1.44, 0.18)           # y0, y1, meters per repeat, meters high
VAULT = (128, 640, 1.32, 0.66)
GABLE = (0, 640, 640, 1000, 5.2, 2.9)  # x0, y0, x1, y1, meters
WIN = (648, 648, 748, 804)
SW_X, SW_Y, SW_N, SW_S = 760, 648, 5, 48

#            colour     rough  metal
SWATCHES = {
    "sage": ("#93a69a", 0.55, 0.0), "soffit": ("#4a433b", 0.85, 0.0), "gutter": ("#33302d", 0.55, 0.3), "copper": ("#6e4637", 0.55, 0.3), "door": ("#2e2723", 0.45, 0.2),
    "glass": ("#33403f", 0.06, 0.90), "blind": ("#c4c5b9", 0.60, 0.0), "brickred": ("#7d3d2e", 0.90, 0.0), "stone": ("#c6b79d", 0.88, 0.0), "stoned": ("#a3937a", 0.90, 0.0),
    "rail": ("#1d1c1b", 0.45, 0.5), "iron": ("#7c8a80", 0.60, 0.3), "bronze": ("#41382c", 0.45, 0.8), "lamp": ("#e8d9ae", 0.35, 0.0), "deck": ("#a8a39a", 0.93, 0.0),
    "dark": ("#121110", 1.0, 0.0), "blue": ("#1a2f4e", 0.45, 0.2), "plaster": ("#b9b0a0", 0.90, 0.0), "paver": ("#84402f", 0.78, 0.0), "paverd": ("#6d3428", 0.80, 0.0),
    "terracotta": ("#8a4a37", 0.85, 0.0), "verdigris": ("#4f7a66", 0.75, 0.1), "tiledark": ("#1f3a3c", 0.30, 0.0), "white": ("#dfd9ce", 0.90, 0.0), "unit": ("#a9a9a4", 0.70, 0.1), "brickfar": ("#7e4a3b", 0.90, 0.0)}


def uv(x, y):
    return x / W, 1.0 - y / H


def swatch_uvs():
    return {n: uv(SW_X + (i % SW_N + 0.5) * SW_S, SW_Y + (i // SW_N + 0.5) * SW_S) for i, n in enumerate(SWATCHES)}


def strips():
    return {n: (1.0 - (y1 - 1.0) / H, 1.0 - (y0 + 1.0) / H, per, h) for n, (y0, y1, per, h) in (("ring", RING), ("vault", VAULT))}


def pictures():
    def r(x0, y0, x1, y1):
        a, b = uv(x0 + 1, y1 - 1), uv(x1 - 1, y0 + 1)
        return (a[0], a[1], b[0], b[1])
    return {"gable": r(*GABLE[:4]), "win": r(*WIN)}


class Canvas:
    """Colour, height (m) and roughness of one region; x, y in meters, y up from the bottom."""

    def __init__(self, w, h, mw, mh, seed, ground):
        self.px = mw / w
        self.x, self.y = np.meshgrid((np.arange(w) + 0.5) * mw / w, (h - np.arange(h) - 0.5) * mh / h)
        self.fine = tg.fbm((w, h), (max(2, w // 5), max(2, h // 5)), 3, seed)
        self.blot = tg.fbm((w, h), (max(2, w // 40), max(2, h // 40)), 3, seed + 3)
        self.rgb = np.ones((h, w, 3)) * np.array(tg.rgb(ground))[None, None, :]
        self.hgt = np.zeros((h, w))
        self.rough = np.full((h, w), 0.9)
        self.m = (mw, mh)

    def put(self, mask, color, height=None, rough=None):
        tg.paint(self.rgb, color, mask)
        if height is not None:
            self.hgt = self.hgt * (1 - mask) + height * mask
        if rough is not None:
            self.rough = self.rough * (1 - mask) + rough * mask

    def shape(self, d, color, height=0.004, rough=0.3):
        self.put(tg.cover(d, self.px * 1.2), color, height, rough)

    def finish(self, k=0.16):
        s = 1.0 + k * (self.fine - 0.5) + 0.22 * (self.blot - 0.5)
        self.rgb = np.clip(self.rgb * s[:, :, None], 0, 1)
        return self


def fold(v, p):
    """Position inside the cell of width p, centred, and the cell number."""
    i = np.floor(v / p)
    return v - (i + 0.5) * p, i.astype(np.int64)


def ring_tiles(seed=61):
    """Square tiles: cream ground, a flower that changes from tile to tile, a blue and red border."""
    c = Canvas(W, RING[1] - RING[0], RING[2], RING[3], seed, "#8d8270")
    x, i = fold(c.x, 0.18)
    y = c.y - 0.09
    c.shape(tg.sd_box(x, y, 0.086, 0.086), "#cdbf9d")
    for k, (petal, core) in enumerate((("#2f5d86", "#b2512f"), ("#a8452f", "#d2a53c"), ("#2f7f78", "#a8452f"), ("#c08a35", "#2f5d86"))):
        on = (i % 4) == k
        a, r = np.arctan2(y, x), np.hypot(x, y)
        d = np.where(on, r - 0.052 * (0.72 + 0.28 * np.cos(6 * a)), 1.0)
        c.shape(d, petal, 0.005)
        c.shape(np.where(on, r - 0.018, 1.0), core, 0.006)
        q = np.where(on, tg.sd_diamond(np.abs(x) - 0.074, np.abs(y) - 0.074, 0.022, 0.022), 1.0)
        c.shape(q, "#2f7f78" if k % 2 else "#b2512f", 0.005)
    return c.finish()


def vault_tiles(seed=62):
    """Dark blue-green ground with leaves and flowers, a strip of the light tiles along both edges."""
    c = Canvas(W, VAULT[1] - VAULT[0], VAULT[2], VAULT[3], seed, "#1c2f33")
    x, i = fold(c.x, 0.165)
    y, j = fold(c.y, 0.165)
    c.shape(tg.sd_box(x, y, 0.080, 0.080), "#24474a", 0.003, 0.25)
    r, a = np.hypot(x, y), np.arctan2(y, x)
    odd = ((i + j) % 2) == 0
    c.shape(np.where(odd, r - 0.058 * (0.62 + 0.38 * np.cos(4 * a)), 1.0), "#4f8a76", 0.005)
    c.shape(np.where(odd, r - 0.022, 1.0), "#c39a45", 0.006)
    c.shape(np.where(~odd, np.abs(r - 0.048) - 0.010, 1.0), "#7fa08a", 0.005)
    c.shape(np.where(~odd, r - 0.020 * (0.8 + 0.2 * np.cos(5 * a)), 1.0), "#a8452f", 0.006)
    for y0 in (0.035, VAULT[3] - 0.035):
        xx, k = fold(c.x, 0.11)
        c.shape(tg.sd_box(xx, c.y - y0, 0.052, 0.032), "#c3b591", 0.004, 0.4)
        c.shape(tg.sd_diamond(xx, c.y - y0, 0.034, 0.024), "#a8452f", 0.005, 0.4)
    return c.finish()


def gable_tiles(seed=63):
    """Teal scallops standing in columns between gold squares, with small orange arches: what the photo shows from below."""
    x0, y0, x1, y1, mw, mh = GABLE
    c = Canvas(x1 - x0, y1 - y0, mw, mh, seed, "#5f6a58")
    t = mw / 24.0                                   # tile size, about 0.217 m
    x, i = fold(c.x, t)
    y, j = fold(c.y, t)
    rnd = np.abs(np.sin(i * 127.1 + j * 311.7) * 43758.5453) % 1.0
    face = tg.sd_box(x, y, t / 2 - 0.007, t / 2 - 0.007)
    gold = [tg.rgb(k) for k in ("#b9a467", "#a8935a", "#c4b27a", "#998a5b")]
    teal = [tg.rgb(k) for k in ("#4d8f86", "#3d7f7a", "#64a093", "#3a7072")]
    pick = lambda pal: np.array(pal)[(rnd * len(pal)).astype(np.int64) % len(pal)]                    # noqa: E731
    col = i % 6                                     # two teal columns, one gold, two teal, one with orange arches
    base = np.where((col == 2)[:, :, None], pick(gold), np.where((col == 5)[:, :, None], pick(gold), pick(teal)))
    c.put(tg.cover(face, c.px), base, 0.004, 0.34)
    flip = np.where((col == 0) | (col == 3), 1.0, -1.0)                       # quarter rounds, mirrored in each pair
    qx, qy = x - flip * t / 2, y + t / 2
    r = np.hypot(qx, qy)
    pair = (col != 2) & (col != 5)
    c.shape(np.where(pair & (face < 0), np.abs(r - t * 0.80) - 0.012, 1.0), "#c9bd8d", 0.005)
    c.shape(np.where(pair & (face < 0), np.abs(r - t * 0.42) - 0.010, 1.0), "#2b5a5c", 0.005)
    ar = (col == 5) & (j % 4 == 1)
    d = np.where(y > 0, np.hypot(x, y) - t * 0.30, np.abs(x) - t * 0.30)
    c.shape(np.where(ar & (face < 0), d, 1.0), "#b4502c", 0.006)
    c.shape(np.where((col == 5) & (j % 4 == 2) & (face < 0), tg.sd_diamond(x, y, t * 0.32, t * 0.32), 1.0), "#2f6b68", 0.006)
    r = np.hypot(c.x - mw / 2, c.y - (mh - 0.62))                             # the roundel under the peak
    c.shape(r - 0.26, "#c4b27a", 0.004)
    c.shape(np.abs(r - 0.20) - 0.028, "#a8452f", 0.006)
    c.shape(r - 0.13, "#3d7f7a", 0.006)
    return c.finish(0.22)


def window_pic():
    x0, y0, x1, y1 = WIN
    c = Canvas(x1 - x0, y1 - y0, 1.7, 2.65, 5, "#33403f")
    c.rough[:] = 0.2
    c.put(np.clip((c.y - 1.2) / c.px, 0, 1) * 0.28, "#c4c5b9")
    b = lambda v, at, t: tg.cover(np.abs(v - at) - t / 2, c.px)               # noqa: E731
    bars = np.maximum.reduce([b(c.x, 0.85, 0.12), b(c.x, 0.45, 0.035), b(c.x, 1.25, 0.035), b(c.y, 0.9, 0.035), b(c.y, 1.75, 0.035),
                              b(c.x, 0, 0.16), b(c.x, 1.7, 0.16), b(c.y, 0, 0.16), b(c.y, 2.65, 0.16)])
    c.put(bars, "#93a69a", None, 0.6)
    return c


def atlas():
    base, nrm = np.zeros((H, W, 3)), np.zeros((H, W, 3))
    nrm[:, :] = (0.5, 0.5, 1.0)
    rough, metal = np.full((H, W), 0.9), np.zeros((H, W))

    def place(c, x, y):
        h, w = c.hgt.shape
        base[y:y + h, x:x + w] = c.rgb
        rough[y:y + h, x:x + w] = c.rough
        nrm[y:y + h, x:x + w] = tg.normal_map(c.hgt, c.m, 1.0)

    place(ring_tiles(), 0, RING[0])
    place(vault_tiles(), 0, VAULT[0])
    place(gable_tiles(), GABLE[0], GABLE[1])
    place(window_pic(), WIN[0], WIN[1])
    for i, (n, (col, r, m)) in enumerate(SWATCHES.items()):
        x0, y0 = SW_X + (i % SW_N) * SW_S, SW_Y + (i // SW_N) * SW_S
        s = np.s_[y0:y0 + SW_S, x0:x0 + SW_S]
        base[s], rough[s], metal[s], nrm[s] = tg.rgb(col), r, m, (0.5, 0.5, 1.0)
    return base, nrm, np.dstack([np.ones_like(rough), rough, metal])


def half(a, k=2):
    h, w = a.shape[:2]
    return a[:h - h % k, :w - w % k].reshape(h // k, k, w // k, k, *a.shape[2:]).mean(axis=(1, 3))


def make(folder):
    os.makedirs(folder, exist_ok=True)
    p = lambda n: os.path.join(folder, n)                                      # noqa: E731
    b, n, o = atlas()
    tg.write_png(p("atlas_base.png"), b)
    tg.write_png(p("atlas_normal.png"), n)
    tg.write_png(p("atlas_orm.png"), half(o))
    tg.write_png(p("atlas_base_s.png"), half(b))
    tg.write_png(p("atlas_orm_s.png"), half(o, 4))
    st = tg.stucco(size=1024, meters=4.6, color="#ddd6ca", seed=71, dash=0.0, grain=0.5, mottle=0.035, relief=0.010, roughness=0.93)
    tg.save_set(st, folder, "stucco")
    tg.write_png(p("stucco_base_s.png"), half(st.base, 4))
    tg.save_set(tg.brick(size=(512, 512), across=8, courses=24, colors=("#84402f", "#783a2b", "#8f4a37", "#6d3326", "#803d2c"), mortar="#94846f", seed=73, relief=0.005, tone=0.08), folder, "brick")
    cols = ("#a34b33", "#974530", "#ae5940", "#8b3f2b", "#b2654a", "#9a4d37")
    tg.save_set(tg.barrel_tile(size=(512, 512), cols=8, rows=6, profile=0, colors=cols, seed=75, weather=0.12), folder, "tile")
    tg.save_set(tg.barrel_tile(size=(512, 512), cols=8, rows=6, profile=1, colors=cols, seed=75, weather=0.12), folder, "tile_flat")
    tg.save_set(tg.concrete(size=(512, 512), meters=3.0, color="#b0aba0", seed=77, mottle=0.07), folder, "concrete")


def materials(folder, small=False):
    """What build.py turns into materials: one dict each (name, images, texture size in meters)."""
    p = lambda n: os.path.join(folder, n)                                      # noqa: E731
    f = {n: {"name": n, "meters": m, "base": p(n + "_base.png"), "normal": p(n + "_normal.png"), "orm": None, "roughness": r}
         for n, m, r in (("stucco", (4.6, 4.6), 0.93), ("brick", (8 * 0.2035, 24 * 0.0665), 0.88), ("tile", (1.92, 1.98), 0.85), ("tile_flat", (1.92, 1.98), 0.85), ("concrete", (3.0, 3.0), 0.88))}
    if small:
        return [{"name": "stucco", "base": p("stucco_base_s.png"), "roughness": 0.93, "meters": (4.6, 4.6)},
                {"name": "atlas", "base": p("atlas_base_s.png"), "orm": p("atlas_orm_s.png")}, dict(f["tile_flat"], name="tile")]
    return [f["stucco"], f["brick"], dict(f["tile_flat"], name="tile"), f["concrete"],
            {"name": "atlas", "base": p("atlas_base.png"), "normal": p("atlas_normal.png"), "orm": p("atlas_orm.png")}]
