"""Tower Hall textures: the decorative tile atlas and the half-size sets of the far model. numpy only, no photos.

The atlas is one 1024 px image cut into 8 horizontal strips (strip 0 at the top). Strips 0..6 repeat along U and
are used by geo.Mesh.strip_band() / arch_ring(strip=...) and by th_geo.band_quad(); strip 7 holds eight flat
colour swatches (and, in the roughness/metal image, a mirror-like one for glass), so that copings, window frames,
timber, voids and roof decks cost no extra draw call: th_geo.swatches() points their UVs at a swatch.
"""
import numpy as np

from lib import texgen as tg

STRIPS = 8
LATTICE, DIAMONDS, CHECKER, ZIGZAG, TILES, PANEL, SOLDIER, SWATCH = range(8)
SWATCHES = ["trim", "frame", "wood", "door", "dark", "deck", "bronze", "glass_s"]

CREAM = "#d8cdb0"
SAGE = "#8f9c7a"
DRED = "#7a3327"
BRICK = "#87412f"
MORTAR = "#9b958a"
SWATCH_COLORS = {"trim": "#b9b3a0", "frame": "#e6e2d6", "wood": "#6b3a30", "door": "#8a5a2e", "dark": "#0d0c0b",
                 "deck": "#8d8a84", "bronze": "#4d4233", "glass_s": "#2a3740"}
#               (roughness, metallic)
SWATCH_ORM = {"trim": (0.85, 0.0), "frame": (0.55, 0.0), "wood": (0.62, 0.0), "door": (0.42, 0.0), "dark": (1.0, 0.0),
              "deck": (0.92, 0.0), "bronze": (0.45, 0.85), "glass_s": (0.07, 0.9)}


def swatch_uv(name):
    """UV of the middle of a colour swatch."""
    k = SWATCHES.index(name)
    return ((k + 0.5) / len(SWATCHES), 1.0 - (SWATCH + 0.5) / STRIPS)


def _tone(ix, iy, seed, amount):
    """A stable random tone per tile cell: 1 +- amount."""
    h = (np.sin(ix * 127.1 + iy * 311.7 + seed * 74.7) * 43758.5453) % 1.0
    return 1.0 + (h - 0.5) * 2.0 * amount


def band_atlas(size=1024, seed=11):
    """Returns a texgen.TexSet (base, height, roughness, metallic) of size x size pixels. One strip is 8 times as
    long as it is high: a band of height h repeats every 8 h along the wall."""
    w = h = int(size)
    sh = h // STRIPS
    px = 1.0 / sh                                  # one pixel, in strip heights
    X = (np.arange(w) + 0.5) / sh                  # 0..8 along the strip
    Y = 1.0 - (np.arange(sh) + 0.5) / sh           # 1 at the top row of a strip, 0 at its bottom
    x, y = np.meshgrid(X, Y)
    cream, sage, dred, brick, mortar = (np.array(tg.rgb(c)) for c in (CREAM, SAGE, DRED, BRICK, MORTAR))
    fine = tg.fbm((w, sh), (w // 6, sh // 6), 3, seed)
    blot = tg.fbm((w, sh), (16, 2), 3, seed + 3)

    def solid(c):
        return np.ones((sh, w, 3)) * c[None, None, :]

    def joints(img, hgt, period_x, period_y, width=0.022, depth=0.0015, ox=0.0, oy=0.0):
        """Grout lines of a square tile grid."""
        lx = np.abs(((x + ox) / period_x + 0.5) % 1.0 - 0.5) * period_x
        ly = np.abs(((y + oy) / period_y + 0.5) % 1.0 - 0.5) * period_y
        d = np.minimum(lx, ly) - width / 2.0
        m = tg.cover(d, px)
        tg.paint(img, mortar * 0.9, m * 0.75)
        return hgt - depth * m

    def edge(img, y0, y1, c):
        m = tg.cover(np.abs(y - (y0 + y1) / 2.0) - (y1 - y0) / 2.0, px)
        tg.paint(img, c, m)
        return m

    strips = []
    # 0 LATTICE: red tile ground, a cream diagonal lattice, a cream diamond with a sage heart in every field,
    #   cream edge courses (the photographs show red bands with light inlays, not light bands with red lines)
    img = solid(brick)
    c = 0.5
    a = np.abs(((x + y) / c + 0.5) % 1.0 - 0.5) * c
    b = np.abs(((x - y) / c + 0.5) % 1.0 - 0.5) * c
    tg.paint(img, cream, tg.cover(np.minimum(a, b) / np.sqrt(2.0) - 0.024, px))
    cx = ((x / c) % 1.0 - 0.5) * c
    cy = ((y / c) % 1.0 - 0.5) * c
    tg.paint(img, sage, tg.cover(tg.sd_diamond(cx, cy, 0.07, 0.07), px))
    cx2 = (((x + c / 2) / c) % 1.0 - 0.5) * c
    cy2 = (((y + c / 2) / c) % 1.0 - 0.5) * c
    tg.paint(img, cream, tg.cover(tg.sd_diamond(cx2, cy2, 0.085, 0.085), px))
    tg.paint(img, sage, tg.cover(tg.sd_diamond(cx2, cy2, 0.04, 0.04), px))
    hgt = np.zeros((sh, w))
    edge(img, 0.0, 0.07, cream)
    edge(img, 0.93, 1.0, cream)
    strips.append((img, hgt, 0.45))
    # 1 DIAMONDS: brick ground with one large cream diamond per square, edged dark
    img = solid(brick)
    ix = np.floor(x).astype(np.int64)
    cx = x - ix - 0.5
    cy = y - 0.5
    course = np.abs((y / 0.111 + 0.5) % 1.0 - 0.5) * 0.111
    tg.paint(img, mortar, tg.cover(course - 0.008, px) * 0.8)
    d = tg.sd_diamond(cx, cy, 0.36, 0.40)
    tg.paint(img, dred * 0.8, tg.cover(d - 0.035, px))
    tg.paint(img, np.array(tg.rgb("#e4dcc6")), tg.cover(d, px))
    tg.paint(img, sage, tg.cover(tg.sd_diamond(cx, cy, 0.10, 0.11), px))
    strips.append((img, np.zeros((sh, w)), 0.5))
    # 2 CHECKER: dark red and cream diamonds, three to the height
    d3 = 1.0 / 3.0
    a = np.floor((x + y) / d3).astype(np.int64)
    b = np.floor((x - y) / d3).astype(np.int64)
    par = ((a + b) % 2).astype(np.float64)
    img = solid(cream) * (1.0 - par)[:, :, None] + solid(dred) * par[:, :, None]
    img *= _tone(a, b, seed, 0.06)[:, :, None]
    la = np.abs(((x + y) / d3 + 0.5) % 1.0 - 0.5) * d3
    lb = np.abs(((x - y) / d3 + 0.5) % 1.0 - 0.5) * d3
    m = tg.cover(np.minimum(la, lb) / np.sqrt(2.0) - 0.010, px)
    tg.paint(img, mortar * 0.85, m * 0.7)
    strips.append((img, -0.0012 * m, 0.42))
    # 3 ZIGZAG: chevrons of dark red, cream, brick red and sage
    t = np.abs((x / 0.5) % 1.0 - 0.5) * 2.0
    k = np.floor((y + t * 0.5) / 0.25).astype(np.int64) % 4
    cols = np.array([dred, cream, brick, sage])
    img = cols[k]
    lz = np.abs(((y + t * 0.5) / 0.25 + 0.5) % 1.0 - 0.5) * 0.25
    m = tg.cover(lz - 0.010, px)
    tg.paint(img, mortar * 0.85, m * 0.6)
    strips.append((img, -0.0012 * m, 0.45))
    # 4 TILES: red field, a cream diamond with a sage heart in every square, small square joints
    img = solid(brick)
    ix = np.floor(x).astype(np.int64)
    cx = x - ix - 0.5
    cy = y - 0.5
    tg.paint(img, cream, tg.cover(tg.sd_diamond(cx, cy, 0.40, 0.40), px))
    tg.paint(img, sage, tg.cover(tg.sd_diamond(cx, cy, 0.22, 0.22), px))
    tg.paint(img, dred, tg.cover(tg.sd_diamond(cx, cy, 0.09, 0.09), px))
    hgt = joints(img, np.zeros((sh, w)), 0.25, 0.25)
    strips.append((img, hgt, 0.42))
    # 5 PANEL: red field, a cream saltire with a sage diamond over its crossing, cream border lines
    img = solid(brick)
    ix = np.floor(x).astype(np.int64)
    cx = x - ix - 0.5
    cy = y - 0.5
    sal = np.minimum(np.abs(cx - cy), np.abs(cx + cy)) / np.sqrt(2.0)
    tg.paint(img, cream, tg.cover(sal - 0.036, px) * tg.cover(tg.sd_box(cx, cy, 0.42, 0.42), px))
    tg.paint(img, sage, tg.cover(tg.sd_diamond(cx, cy, 0.20, 0.20), px))
    tg.paint(img, cream, tg.cover(tg.sd_diamond(cx, cy, 0.08, 0.08), px))
    frame = -tg.sd_box(cx, cy, 0.47, 0.47)
    tg.paint(img, cream, tg.cover(np.abs(frame - 0.02) - 0.02, px))
    hgt = joints(img, np.zeros((sh, w)), 0.25, 0.25, width=0.016)
    strips.append((img, hgt, 0.42))
    # 6 SOLDIER: a course of bricks standing on end, 24 to the strip
    bw = 1.0 / 3.0
    ix = np.floor(x / bw).astype(np.int64)
    lx = np.abs((x / bw) % 1.0 - 0.5) * bw
    m = tg.cover(bw / 2.0 - lx - 0.022, px)          # mortar between bricks
    m = np.maximum(m, tg.cover(np.minimum(y, 1.0 - y) - 0.03, px))
    pal = np.array([tg.rgb(c) for c in ("#8f4a39", "#834235", "#9a5240", "#7a3c31")])
    img = pal[(ix * 7 + 3) % 4] * _tone(ix, ix * 0 + 5, seed, 0.07)[:, :, None]
    img = img * (1.0 + 0.10 * (fine - 0.5))[:, :, None]
    tg.paint(img, mortar, m)
    strips.append((img, 0.003 * (1.0 - m), 0.88))
    # 7 SWATCHES
    img = np.zeros((sh, w, 3))
    rough = np.zeros((sh, w))
    metal = np.zeros((sh, w))
    n = len(SWATCHES)
    k = np.minimum((np.arange(w) * n) // w, n - 1)
    for i, name in enumerate(SWATCHES):
        sel = k == i
        img[:, sel, :] = np.array(tg.rgb(SWATCH_COLORS[name]))
        rough[:, sel] = SWATCH_ORM[name][0]
        metal[:, sel] = SWATCH_ORM[name][1]

    base = np.zeros((h, w, 3))
    height = np.zeros((h, w))
    rgh = np.zeros((h, w))
    met = np.zeros((h, w))
    for i, (im, hg, rg) in enumerate(strips):
        tile = im * (1.0 + 0.05 * (fine - 0.5) + 0.05 * (blot - 0.5))[:, :, None]
        base[i * sh:(i + 1) * sh] = tile
        height[i * sh:(i + 1) * sh] = hg + 0.0004 * fine
        rgh[i * sh:(i + 1) * sh] = rg + 0.08 * (fine - 0.5)
    base[SWATCH * sh:] = img
    rgh[SWATCH * sh:] = rough
    met[SWATCH * sh:] = metal
    return tg.TexSet(base, height, np.clip(rgh, 0.03, 1.0), (8.0, 8.0), metal=met)


def half(ts):
    """The same texture set at half the pixel size (2 x 2 box filter)."""
    def down(a):
        a = np.asarray(a, dtype=np.float64)
        if a.ndim == 0:
            return a
        hh, ww = a.shape[0] // 2, a.shape[1] // 2
        if a.ndim == 2:
            return a[:hh * 2, :ww * 2].reshape(hh, 2, ww, 2).mean(axis=(1, 3))
        return a[:hh * 2, :ww * 2].reshape(hh, 2, ww, 2, a.shape[2]).mean(axis=(1, 3))

    return tg.TexSet(down(ts.base), down(ts.height), down(ts.rough), ts.meters, metal=down(ts.metal),
                     ao=None if ts.ao is None else down(ts.ao))
