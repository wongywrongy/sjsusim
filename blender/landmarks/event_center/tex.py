"""Event Center textures, all made here with numpy (blender/lib/texgen.py): no photographs, nothing downloaded.

    plaster   neutral cement plaster with rain streaks, 10 m; tinted by vertex colours (sand, terracotta base, grey infill)
    grain     its fine sand-float relief, 1.2 m, repeated 8 1/3 times per plaster tile
    paving    neutral salt-finish concrete, 4 m; tinted by vertex colours (terracotta steps, pink court, grass base)
    tile      clay barrel tile, 3.84 x 3.96 m, for the corrugated roof geometry
    fittings  atlas: the entrance medallion, the small corner medallion, and white cells for everything that only has a
              vertex colour (doors, glass, metal, paint); fittings_orm says how rough and metallic each cell is

    python tex.py     writes the images to textures/ (build.py does it too)
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
from lib import texgen as tg  # noqa: E402  (pure numpy)

OUT = os.path.join(HERE, "textures")
METERS = {"plaster": (10.0, 10.0), "paving": (4.0, 4.0), "tile": (3.84, 3.96)}
GRAIN = 1.2                     # meters
MEAN = 0.86                     # mean linear brightness of the neutral textures: tints are divided by it

# ---- fittings atlas, in pixels of a 1024 px image, y down
ATLAS = 1024
BIG = (0, 0, 832)               # x, y, size of the entrance medallion
SMALL = (848, 0, 176)
CELLS = {                       # name: (x, y, roughness, metallic)
    "paint": (848, 200, 0.50, 0.0), "metal": (904, 200, 0.36, 0.9), "glass": (960, 200, 0.07, 0.9),
    "matte": (848, 256, 0.92, 0.0), "satin": (904, 256, 0.30, 0.25), "lens": (960, 256, 0.20, 0.0)}
CELL = 56


def cell_uv(name):
    x, y = CELLS[name][:2]
    return ((x + CELL / 2) / ATLAS, 1.0 - (y + CELL / 2) / ATLAS)


def region_uv(region, a, b):
    """a, b in 0..1 from the lower left corner of an atlas picture -> UV."""
    x, y, s = region
    return ((x + 0.5 + a * (s - 1)) / ATLAS, 1.0 - (y + s - 0.5 - b * (s - 1)) / ATLAS)


def _level(img, mean=MEAN):
    """Scale an sRGB image so its mean linear brightness is `mean`."""
    l = tg.to_linear(np.clip(img, 0, 1))
    return tg.to_srgb(np.clip(l * (mean / l.mean()), 0, 1))


def plaster(size=1024):
    w = h = size
    blot = tg.fbm(size, 3, 5, 11) - 0.5                              # broad clouds
    trowel = tg.fbm(size, (14, 9), 4, 23) - 0.5
    speck = tg.fbm(size, 128, 3, 31) - 0.5
    # rain marks: soft damp runs a few decimetres wide, and a few thin ones, only in places
    s1 = tg.value_noise((w, h), (34, 3), 41)
    s2 = tg.value_noise((w, h), (90, 4), 43)
    where = tg.smoothstep(0.46, 0.76, tg.fbm(size, (6, 4), 3, 53))
    streak = (tg.smoothstep(0.55, 1.0, s1) * 0.70 + tg.smoothstep(0.66, 1.0, s2) * 0.45) * where
    tone = 1.0 + 0.13 * blot + 0.06 * trowel + 0.09 * speck - 0.13 * streak
    # the dirt is a warm grey-brown, like the paint it lies on
    k = np.clip(0.9 * streak + 0.25 * np.clip(-blot * 2, 0, 1), 0, 1)[:, :, None]
    rgb = tone[:, :, None] * (1.0 - k * np.array([0.000, 0.012, 0.030]))
    return _level(rgb * 0.9)


def grain(size=512):
    """Relief of a sand float finish as a normal map; strong enough to read at arm's length, gone at 15 m."""
    a = tg.fbm(size, 150, 2, 71) - 0.5
    d1, _, _ = tg.worley(size, 110, 73)
    pits = tg.smoothstep(0.62, 0.25, d1)
    soft = tg.fbm(size, 10, 4, 79) - 0.5
    height = 0.0011 * a - 0.0007 * pits + 0.0022 * soft
    return tg.normal_map(tg.blur(height, 0.6), GRAIN, 1.0)


def paving(size=1024):
    U, V = tg.grid(size)
    blot = tg.fbm(size, 4, 5, 101) - 0.5
    fine = tg.fbm(size, 200, 2, 103) - 0.5
    d1, _, ident = tg.worley(size, 190, 107)                         # salt holes and exposed grains
    holes = tg.smoothstep(0.30, 0.12, d1) * (np.random.default_rng(109).random(190 * 190)[ident] > 0.72)
    spots = tg.smoothstep(0.74, 0.86, tg.fbm(size, 26, 3, 113))      # old gum and drips
    walk = tg.smoothstep(0.45, 0.75, tg.fbm(size, (3, 5), 4, 127))
    tone = 1.0 + 0.13 * blot + 0.13 * fine - 0.30 * holes - 0.12 * spots - 0.06 * walk
    rgb = tone[:, :, None] * (1.0 - np.clip(0.6 * spots + 0.3 * walk, 0, 1)[:, :, None] * np.array([0.03, 0.01, -0.01]))
    return _level(rgb * 0.88)


def tile(size=1024):
    return tg.barrel_tile(size, cols=16, rows=12, pitch=0.24, exposure=0.33, profile=0.0, seed=17, tone=0.075, weather=0.16,
                          colors=("#a45c42", "#9b533a", "#ad674b", "#8f4b37", "#b5745a", "#985941", "#a2634b", "#874838"))


# ---- medallion: radii and half diagonals in meters, for the 4.24 m panel
SAND, BRICK, BRICK2, JOINT, GREEN, GREEN2 = "#c8b095", "#78402f", "#8a5140", "#5f372c", "#2f5f4c", "#27503e"


def _bricks(img, mask, a, b, la, lb, seed, joint=0.010, bond=0.5, colors=(BRICK, BRICK2), jcol=JOINT):
    """Paint running-bond bricks over `mask`: a, b = coordinates in meters along and across the courses."""
    row = np.floor(b / lb).astype(np.int64)
    aa = a / la + np.where(row % 2 == 0, 0.0, bond)
    col = np.floor(aa).astype(np.int64)
    fa, fb = (aa - col) * la, (b / lb - row) * lb
    edge = np.minimum(np.minimum(fa, la - fa), np.minimum(fb, lb - fb))
    r = np.random.default_rng(seed).random(4096)
    k = r[(col * 131 + row * 977) % 4096][:, :, None]
    c = np.array(tg.rgb(colors[0])) * (1 - k) + np.array(tg.rgb(colors[1])) * k
    j = tg.smoothstep(joint * 0.35, joint * 0.75, edge)[:, :, None]
    c = np.array(tg.rgb(jcol)) * (1 - j) + c * j
    m = mask[:, :, None]
    img *= 1 - m
    img += c * m


def medallion(size, half=2.12, corners=True, seed=5):
    """The round emblem over the entrance: brick ring, brick diamond band with green tile tips, green centre."""
    U, V = tg.grid(size)
    x, y = (U - 0.5) * 2 * half, (V - 0.5) * 2 * half
    px = 2 * half / size
    r, th = np.hypot(x, y), np.arctan2(y, x)
    d = np.abs(x) + np.abs(y)
    n = tg.fbm(size, 40, 3, seed) - 0.5
    img = np.ones((size, size, 3)) * np.array(tg.rgb(SAND)) * (1 + 0.08 * n[:, :, None])
    cov = lambda dist: np.clip(0.5 - dist / px, 0, 1)
    if corners:
        cm = cov(2.235 - r) * cov(np.maximum(np.abs(x), np.abs(y)) - 2.10)
        _bricks(img, cm, x, y, 0.20, 0.068, seed + 1)
    ring = cov(r - 2.10) * cov(1.66 - r)
    n_seg = 118
    _bricks(img, ring, (r - 1.66), th * n_seg / (2 * math.pi) * 0.1, 0.22, 0.1, seed + 2, bond=0.5)
    band = cov(d - 1.50) * cov(1.06 - d) * cov(r - 1.66)
    e1, e2 = (x + y) / math.sqrt(2), (x - y) / math.sqrt(2)
    onx = np.abs(x) > np.abs(y) * 0  # keep arrays aligned
    along = np.where(np.sign(x) * np.sign(y) >= 0, e2, e1)
    across = np.where(np.sign(x) * np.sign(y) >= 0, np.abs(e1), np.abs(e2)) - 1.06 / math.sqrt(2)
    _bricks(img, band * onx, across, along, 0.32, 0.075, seed + 3, bond=0.0)
    tile_px = dict(colors=(GREEN, GREEN2), jcol="#7f9382", joint=0.012, bond=0.0)
    for cx, cy in ((0, 1.28), (0, -1.28), (1.28, 0), (-1.28, 0)):
        _bricks(img, cov(np.abs(x - cx) + np.abs(y - cy) - 0.235), e1, e2, 0.083, 0.083, seed + 4, **tile_px)
    _bricks(img, cov(d - 0.42), e1, e2, 0.10, 0.10, seed + 5, **tile_px)
    for sx in (-1, 1):
        for sy in (-1, 1):
            X, Y = x * sx, y * sy
            t = np.maximum(np.maximum(X - 1.16, Y - 1.16), 2.02 - (X + Y))   # small right triangles outside the diamond
            _bricks(img, cov(t), x, y, 0.09, 0.09, seed + 6, **tile_px)
    return np.clip(img * (1 + 0.05 * (tg.fbm(size, 6, 4, seed + 9)[:, :, None] - 0.5)), 0, 1)


def small_medallion(size, half=0.60):
    """The corner blocks' emblem: double dark ring, broken diamond, dark centre."""
    U, V = tg.grid(size)
    x, y = (U - 0.5) * 2 * half, (V - 0.5) * 2 * half
    px = 2 * half / size
    r, d = np.hypot(x, y), np.abs(x) + np.abs(y)
    cov = lambda dist: np.clip(0.5 - dist / px, 0, 1)
    img = np.ones((size, size, 3)) * np.array(tg.rgb(SAND))
    dark = np.array(tg.rgb("#62382e"))
    for lo, hi in ((0.475, 0.555), (0.385, 0.425)):
        tg.paint(img, "#62382e", cov(r - hi) * cov(lo - r))
    gap = cov(0.045 - np.abs(x)) * cov(0.045 - np.abs(y))
    tg.paint(img, "#6b3d31", cov(d - 0.355) * cov(0.235 - d) * gap)
    tg.paint(img, "#2f5846", cov(d - 0.13))
    del dark
    return np.clip(img * (1 + 0.06 * (tg.fbm(size, 16, 3, 7)[:, :, None] - 0.5)), 0, 1)


def fittings():
    img = np.ones((ATLAS, ATLAS, 3)) * 1.0
    x, y, s = BIG
    img[y:y + s, x:x + s] = medallion(s)
    x, y, s = SMALL
    img[y:y + s, x:x + s] = small_medallion(s)
    q = 4
    orm = np.zeros((ATLAS // q, ATLAS // q, 3))
    orm[:, :, 0], orm[:, :, 1] = 1.0, 0.86
    for name, (cx, cy, rough, metal) in CELLS.items():
        orm[cy // q:(cy + CELL) // q, cx // q:(cx + CELL) // q, 1:] = (rough, metal)
    return img, orm


def make_all(folder=OUT):
    """Write every image (only when it changed) and return {name: path}."""
    os.makedirs(folder, exist_ok=True)
    f = lambda n: os.path.join(folder, n + ".png")
    t = tile()
    atlas, orm = fittings()
    out = {"plaster": tg.write_png(f("plaster"), plaster()), "grain": tg.write_png(f("grain"), grain()),
           "paving": tg.write_png(f("paving"), paving()), "tile": tg.write_png(f("tile"), t.base),
           "tile_normal": tg.write_png(f("tile_normal"), t.normal(1.0)),
           "fittings": tg.write_png(f("fittings"), atlas), "fittings_orm": tg.write_png(f("fittings_orm"), orm)}
    return out


if __name__ == "__main__":
    import time
    t0 = time.time()
    for k, p in make_all().items():
        print("%-14s %6d KB  %s" % (k, os.path.getsize(p) // 1024, os.path.basename(p)))
    print("%.1f s" % (time.time() - t0))
