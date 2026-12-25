"""Yoshihiro Uchida Hall textures, drawn with numpy (no photographs).

atlas (1024 x 1024): the strips run along U and repeat every 4.8 m, pictures and swatches do not repeat.
    TERRA    1.20 m   terracotta panels of the 2014 lobby, two rows
    GREEN    4.80 m   planted roof
    RIBBON   2.00 m   ribbon window (far model)
    WIN, TALL, LOUVER, DOORS, SOLAR   pictures
    SW                flat colour swatches (see kit.Kit.swatches)
plus stucco, brick, tile (flat clay shingles) and roof (light membrane and pavers).
"""
import os

import numpy as np

from lib import texgen as tg

W, H = 1024, 1024
MU = 4.8                       # meters per repeat along U
ROWS = {"TERRA": (0, 256), "GREEN": (256, 512), "RIBBON": (512, 672), "MIX": (672, 1024)}

BRICKS = ["#5f342c", "#552e27", "#673b31", "#4c2822", "#5a312a", "#6b4133"]
TILES = ["#87492f", "#7a3f2a", "#925138", "#723b2a", "#81452f", "#995c40", "#69392c"]
STUCCO = "#e4decf"

#            colour     rough  metal
SWATCHES = {
    "white": ("#ebe7dc", 0.60, 0.0), "red": ("#b3231c", 0.55, 0.0), "reddark": ("#8a1d18", 0.60, 0.0), "alu": ("#c3c6c4", 0.42, 0.55), "glass": ("#2b3a44", 0.06, 0.90),
    "blind": ("#8f8f86", 0.55, 0.0), "frost": ("#a9b6b8", 0.35, 0.0), "door": ("#e6e4de", 0.45, 0.0), "bluegrey": ("#50606a", 0.55, 0.0), "dark": ("#100f0f", 1.0, 0.0),
    "stuccoS": (STUCCO, 0.95, 0.0), "brickS": ("#57302a", 0.90, 0.0), "roofS": ("#b9b7b0", 0.90, 0.0), "soffit": ("#d9d4c8", 0.80, 0.0), "metal": ("#7f8587", 0.40, 0.70),
    "tilered": ("#7a3a2e", 0.75, 0.0), "stone": ("#cfc8b8", 0.88, 0.0), "lamp": ("#efe6cf", 0.35, 0.0), "edge": ("#5c6468", 0.55, 0.30), "sage": ("#6d7a4a", 0.95, 0.0),
    "plant": ("#9da19f", 0.70, 0.10), "sand": ("#c9b38f", 0.85, 0.0), "terraS": ("#8c4d45", 0.70, 0.0), "tan": ("#a8a093", 0.92, 0.0), "black": ("#2a2b2c", 0.50, 0.30)}
SW_X, SW_Y, SW_N, SW_S = 784, 700, 5, 48


def uv(x, y):
    return x / W, 1.0 - y / H


def swatch_uvs():
    return {n: uv(SW_X + (i % SW_N + 0.5) * SW_S, SW_Y + (i // SW_N + 0.5) * SW_S) for i, n in enumerate(SWATCHES)}


def strips():
    out = {}
    for k, name, h in (("TERRA", "terra", 1.2), ("GREEN", "green", 4.8), ("RIBBON", "ribbon", 2.0)):
        y0, y1 = ROWS[k]
        out[name] = (1.0 - (y1 - 1.0) / H, 1.0 - (y0 + 1.0) / H, MU, h)
    return out


PICS = {"win": (0, 0, 160, 120), "tall": (164, 0, 84, 200), "louver": (252, 0, 60, 168), "doors": (316, 0, 200, 230), "solar": (0, 206, 240, 140), "glasswall": (520, 0, 256, 300)}


def pictures():
    y = ROWS["MIX"][0]
    out = {}
    for n, (x0, y0, w, h) in PICS.items():
        a, b = uv(x0 + 1, y + y0 + h - 1), uv(x0 + w - 1, y + y0 + 1)
        out[n] = (a[0], a[1], b[0], b[1])
    return out


# ------------------------------------------------------------------------------------------------- drawing
def box01(v, a, b, px):
    """1 where a < v < b."""
    return np.clip((v - a) / px + 0.5, 0, 1) * np.clip((b - v) / px + 0.5, 0, 1)


class Canvas:
    """Colour, height (m), roughness and metal of one region; x, y in meters, y up from the bottom."""

    def __init__(self, w, h, px, py, seed, ground, rough=0.9, metal=0.0):
        self.px, self.py = px, py
        self.x, self.y = np.meshgrid((np.arange(w) + 0.5) * px, (h - np.arange(h) - 0.5) * py)
        self.fine = tg.fbm((w, h), (max(2, w // 5), max(2, h // 5)), 3, seed)
        self.blot = tg.fbm((w, h), (max(2, w // 40), max(2, h // 40)), 3, seed + 3)
        self.rgb = np.ones((h, w, 3)) * np.array(tg.rgb(ground))[None, None, :]
        self.hgt = np.zeros((h, w))
        self.rough = np.full((h, w), rough)
        self.metal = np.full((h, w), metal)

    def put(self, mask, color, height=None, rough=None, metal=None):
        tg.paint(self.rgb, color, mask)
        for name, v in (("hgt", height), ("rough", rough), ("metal", metal)):
            if v is not None:
                setattr(self, name, getattr(self, name) * (1 - mask) + v * mask)

    def rect(self, x0, x1, y0, y1, color, **k):
        self.put(box01(self.x, x0, x1, self.px) * box01(self.y, y0, y1, self.py), color, **k)

    def finish(self, tone=0.10):
        s = 1.0 + tone * (self.fine - 0.5) + tone * (self.blot - 0.5)
        self.rgb = np.clip(self.rgb * s[:, :, None], 0, 1)
        return self


def r_terra():
    c = Canvas(W, 256, MU / W, 1.2 / 256, 3, "#4a2824")
    cols = ("#8f4f47", "#874941", "#96564c", "#8c4c46")
    for j in range(2):
        for i in range(5):
            c.rect(i * 0.96 + 0.006, (i + 1) * 0.96 - 0.006, j * 0.6 + 0.006, (j + 1) * 0.6 - 0.006, cols[(i * 2 + j * 3) % 4], height=0.008, rough=0.68)
    return c.finish(0.09)


def r_green():
    c = Canvas(W, 256, MU / W, 4.8 / 256, 5, "#66733f", 0.98)
    n = tg.fbm((W, 256), (96, 48), 3, 7)
    c.put(np.clip((n - 0.52) * 8, 0, 1), "#7d8a4c")
    c.put(np.clip((0.42 - n) * 8, 0, 1), "#4f5a34")
    c.put(np.clip((tg.fbm((W, 256), (128, 64), 2, 9) - 0.66) * 9, 0, 1), "#96785a")
    return c.finish(0.2)


def glazing(w, h, mw, mh, xs, ys, t=0.05, frame="#c3c6c4", shade=0.35, seed=5):
    """A glazed area for the far model: bars centred at xs, ys (meters)."""
    c = Canvas(w, h, mw / w, mh / h, seed, "#2b3a44", 0.10, 0.85)
    if shade:
        c.rect(0, mw, mh * (1 - shade), mh, "#6f7d80", rough=0.3, metal=0.3)
    for x in xs:
        c.rect(x - t / 2, x + t / 2, 0, mh, frame, rough=0.45, metal=0.4)
    for y in ys:
        c.rect(0, mw, y - t / 2, y + t / 2, frame, rough=0.45, metal=0.4)
    return c


def pics():
    out = {"win": glazing(160, 120, 1.3, 1.0, (0.03, 0.44, 0.86, 1.27), (0.03, 0.5, 0.97), 0.07, "#dcd8cd"),
           "tall": glazing(84, 200, 1.1, 3.05, (0.03, 0.55, 1.07), (0.03, 1.0, 2.0, 3.02), 0.07, "#dcd8cd"),
           "doors": glazing(200, 230, 2.1, 2.7, (0.04, 1.03, 2.06), (0.1, 2.15, 2.66), 0.13, "#dedbd2", 0),
           "glasswall": glazing(256, 300, 4.5, 6.0, (0.03, 1.5, 3.0, 4.47), (0.05, 2.75, 3.8, 5.9), 0.08, "#c3c6c4", 0.25)}
    c = Canvas(60, 168, 0.55 / 60, 1.53 / 168, 8, "#5f1f1b", 0.6)
    for j in range(6):
        c.rect(0.02, 0.53, j * 0.255 + 0.03, (j + 1) * 0.255 - 0.01, "#b3231c", height=0.01, rough=0.55)
    out["louver"] = c
    c = Canvas(240, 140, 3.3 / 240, 2.0 / 140, 9, "#b8babb", 0.4, 0.5)
    for i in range(3):
        c.rect(i * 1.1 + 0.03, (i + 1) * 1.1 - 0.03, 0.03, 1.97, "#141a26", rough=0.12, metal=0.2)
        for k in range(1, 6):
            c.rect(i * 1.1 + 0.03 + k * 0.173 - 0.004, i * 1.1 + 0.03 + k * 0.173 + 0.004, 0.03, 1.97, "#39424f")
    for k in range(1, 12):
        c.rect(0, 3.3, k * 0.166 - 0.004, k * 0.166 + 0.004, "#39424f")
    out["solar"] = c
    return out


def atlas():
    base, rough, metal = np.zeros((H, W, 3)), np.full((H, W), 0.9), np.zeros((H, W))
    nrm = np.ones((H, W, 3)) * np.array((0.5, 0.5, 1.0))

    def place(c, x, y):
        h, w = c.hgt.shape
        base[y:y + h, x:x + w], rough[y:y + h, x:x + w], metal[y:y + h, x:x + w] = c.rgb, c.rough, c.metal
        nrm[y:y + h, x:x + w] = tg.normal_map(c.hgt, (w * c.px, h * c.py), 1.0)

    place(r_terra(), 0, ROWS["TERRA"][0])
    place(r_green(), 0, ROWS["GREEN"][0])
    place(glazing(W, 160, MU, 2.0, [k * 1.2 for k in range(5)], (0.03, 1.32, 1.97), 0.07), 0, ROWS["RIBBON"][0])
    y = ROWS["MIX"][0]
    for n, c in pics().items():
        place(c, PICS[n][0], y + PICS[n][1])
    for i, (n, (col, r, m)) in enumerate(SWATCHES.items()):
        x0, y0 = SW_X + (i % SW_N) * SW_S, SW_Y + (i // SW_N) * SW_S
        base[y0:y0 + SW_S, x0:x0 + SW_S], rough[y0:y0 + SW_S, x0:x0 + SW_S], metal[y0:y0 + SW_S, x0:x0 + SW_S] = tg.rgb(col), r, m
    return base, nrm, np.dstack([np.ones_like(rough), rough, metal])


def half(a, k=2):
    h, w = a.shape[:2]
    return a[:h - h % k, :w - w % k].reshape(h // k, k, w // k, k, *a.shape[2:]).mean(axis=(1, 3))


SHINGLE = (12, 12, 0.165, 0.19)          # columns, courses, width, exposure in meters


def shingles(size=512, seed=61):
    """Flat clay shingles in broken bond: every tile its own tone, a shadow under each butt, some weathering."""
    nx, ny, tw, th = SHINGLE
    U, V = tg.grid((size, size))
    x, y = U * nx * tw, V * ny * th
    iy = np.floor(y / th).astype(np.int64) % ny
    rng = np.random.default_rng(seed)
    xx = x + (iy % 2) * tw / 2 + (rng.random(ny)[iy] - 0.5) * 0.05
    ix = np.floor(xx / tw).astype(np.int64) % nx
    t = y / th - np.floor(y / th)
    fx = np.abs(xx / tw - np.floor(xx / tw) - 0.5) * tw
    cl = np.array([tg.rgb(c) for c in TILES])
    pick = (cl[rng.integers(0, len(cl), nx * ny)] * (1 + rng.normal(0, 0.05, nx * ny))[:, None])[iy * nx + ix]
    fine, blot = tg.fbm((size, size), 90, 3, seed + 1), tg.fbm((size, size), 4, 3, seed + 2)
    gap = tg.smoothstep(tw / 2 - 0.006, tw / 2 - 0.002, fx)
    shade = (1 - 0.45 * tg.smoothstep(0.86, 1.0, t)) * (1 + 0.10 * (1 - tg.smoothstep(0, 0.07, t))) * (1 - 0.40 * gap) * (1 + 0.14 * (fine - 0.5)) * (1 - 0.16 * tg.smoothstep(0.5, 0.8, blot))
    hgt = 0.012 * (1 - t) * (1 - gap) + 0.001 * fine
    return tg.TexSet(np.clip(pick * shade[:, :, None], 0, 1), hgt, 0.86, (nx * tw, ny * th))


def make(folder):
    os.makedirs(folder, exist_ok=True)
    p = lambda n: os.path.join(folder, n)                          # noqa: E731
    b, n, o = atlas()
    tg.write_png(p("atlas_base.png"), b)
    tg.write_png(p("atlas_normal.png"), half(n))
    tg.write_png(p("atlas_orm.png"), half(o))
    tg.write_png(p("atlas_base_s.png"), half(b))
    tg.write_png(p("atlas_orm_s.png"), half(o, 4))
    st = tg.stucco(size=1024, meters=4.2, color=STUCCO, seed=71, dash=1.0, grain=0.6, mottle=0.035, relief=0.009, roughness=0.95)
    tg.save_set(st, folder, "stucco")
    tg.write_png(p("stucco_base_s.png"), half(st.base))
    tg.save_set(tg.brick(size=(1024, 1024), across=8, courses=24, colors=BRICKS, mortar="#675950", seed=73, relief=0.007, tone=0.09), folder, "brick")
    tg.save_set(shingles(), folder, "tile")
    tg.save_set(tg.concrete(size=(512, 512), meters=3.0, color="#c6c4bc", seed=77, mottle=0.06, joints=(0.75, 0.75), joint_width=0.012), folder, "roof")


METERS = {"stucco": (4.2, 4.2), "brick": (8 * 0.2035, 24 * 0.0665), "tile": (SHINGLE[0] * SHINGLE[2], SHINGLE[1] * SHINGLE[3]), "roof": (3.0, 3.0)}


def materials(folder, small=False):
    """What build.py turns into materials: one dict each (name, images, texture size in meters)."""
    p = lambda n: os.path.join(folder, n)                          # noqa: E731
    if small:
        return [{"name": "stucco", "base": p("stucco_base_s.png"), "roughness": 0.95, "meters": METERS["stucco"]},
                {"name": "atlas", "base": p("atlas_base_s.png"), "orm": p("atlas_orm_s.png")},
                {"name": "tile", "base": p("tile_base.png"), "roughness": 0.86, "meters": METERS["tile"]}]
    return [{"name": n, "base": p(n + "_base.png"), "normal": p(n + "_normal.png"), "roughness": r, "meters": METERS[n]} for n, r in (("stucco", 0.95), ("brick", 0.88), ("tile", 0.86), ("roof", 0.9))] + \
           [{"name": "atlas", "base": p("atlas_base.png"), "normal": p("atlas_normal.png"), "orm": p("atlas_orm.png")}]


if __name__ == "__main__":
    import sys
    make(sys.argv[1])
