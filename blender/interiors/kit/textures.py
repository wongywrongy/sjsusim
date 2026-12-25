"""Draws the pictures of surfaces.py: python -X utf8 blender/interiors/kit/textures.py [layer ...]
Everything is made here from seeded noise, nothing is photographed. Each picture repeats without a seam.

RGB: colour as a share of the surface's tint, where the middle value 0.5 (linear) means "the tint itself"; layers with a
colour of their own have a white tint and hold half their linear colour. Alpha: height of the relief, 0.5 = level.
Rows run along the pattern's length (grain), columns across it."""
import os
import sys

import numpy as np
from PIL import Image
from scipy.fft import irfft2, rfft2
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

if __package__ in (None, ""):
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
    __package__ = "interiors.kit"
    import interiors.kit  # noqa: F401
from . import signs  # noqa: E402
from .interior import PUBLIC, TMP  # noqa: E402

N = 1024
OUT = os.path.join(TMP, "pictures")


# ------------------------------------------------------------------------------------------------------------ noise
def noise(seed, beta=2.0, lo=1.0, hi=512.0, sx=1.0, sy=1.0, n=N):
    """Periodic noise with a 1/f^beta spectrum between lo and hi cycles per picture, mean 0, deviation 1. sx, sy > 1 stretch it."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(n, 1 / n)[:, None] * sy
    fx = np.fft.rfftfreq(n, 1 / n)[None, :] * sx
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    a = np.where((f >= lo) & (f <= hi), f ** (-beta / 2), 0)
    a[0, 0] = 0
    out = irfft2(rfft2(rng.standard_normal((n, n))) * a, s=(n, n))
    return (out / out.std()).astype(np.float32)


def blur(a, s):
    return gaussian_filter(a, s, mode="wrap")


def cells(seed, count, n=N, jitter=None, metric=(1.0, 1.0)):
    """Nearest and second nearest of scattered points: distances in pixels and the index of the nearest."""
    rng = np.random.default_rng(seed)
    p = rng.random((count, 2)) * n if jitter is None else jitter
    m = np.array(metric)
    tree = cKDTree(np.mod(p, n) * m, boxsize=np.array([n, n]) * m)
    y, x = np.mgrid[0:n, 0:n]
    d, i = tree.query(np.stack([x.ravel() + 0.5, y.ravel() + 0.5], 1) * m, k=2, workers=2)
    return d[:, 0].reshape(n, n), d[:, 1].reshape(n, n), i[:, 0].reshape(n, n), p


def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def lin(hexa):
    c = np.array([int(hexa[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def grey(a):
    return np.repeat(a[..., None], 3, 2)


def save(name, rgb, relief, level=True):
    """rgb: linear, 0.5 = the tint. level: move the average to exactly 0.5 so tints mean what they say."""
    rgb = np.asarray(rgb, np.float32)
    if level:
        rgb = rgb * (0.5 / rgb.mean())
    c = np.clip(rgb, 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)
    im = np.dstack([c, np.clip(relief, 0, 1)])
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray(np.round(im * 255).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))


# ----------------------------------------------------------------------------------------------------------- layers
def plain():
    """Paint and plaster: fine grain. The alpha is also the slow light and dark drift on every other surface."""
    g = noise(11, 1.0, 60, 512)
    slow = noise(12, 2.6, 1, 24)
    save("plain", grey(0.5 * (1 + 0.018 * g + 0.015 * slow)), 0.5 + 0.14 * slow + 0.03 * g)


def terrazzo():
    """Marble chips of 2 to 14 mm in a cement of nearly the same colour."""
    rng = np.random.default_rng(21)
    base = 0.5 * (1 + 0.02 * noise(22, 1.6, 2, 200) + 0.02 * noise(24, 0.5, 100, 512))
    out = grey(base) * np.array([1.0, 0.99, 0.965])
    warp = noise(23, 1.5, 30, 200) * 1.3
    for count, share, edge, seed in ((9000, 0.72, 1.3, 31), (26000, 0.5, 0.8, 32), (1500, 0.62, 2.4, 33)):
        d1, d2, i, _ = cells(seed, count)
        on = rng.random(count) < share
        tone = rng.choice(5, count, p=[0.34, 0.27, 0.20, 0.11, 0.08])
        table = np.array([[1.24, 1.22, 1.17], [1.06, 1.04, 0.98], [0.80, 0.79, 0.76], [0.50, 0.50, 0.50], [0.94, 0.78, 0.60]])
        c = 0.5 * table[tone] * (0.92 + 0.16 * rng.random((count, 1)))
        a = (smooth(d2 - d1 + warp, edge, edge + 1.4) * on[i])[..., None] * 0.86
        out = out * (1 - a) + c[i] * a
    save("terrazzo", out, 0.5 + 0.02 * noise(25, 1, 100, 500))


def board():
    """Concrete cast against rough boards standing upright: planks of uneven width, grain, stains running down, tie holes."""
    rng = np.random.default_rng(41)
    edges = [0]
    while edges[-1] < N - 26:
        edges.append(edges[-1] + int(rng.integers(26, 48)))
    edges[-1] = N
    col = np.zeros(N, int)
    for k in range(len(edges) - 1):
        col[edges[k]:edges[k + 1]] = k
    k = len(edges) - 1
    tone, high = rng.normal(0, 1, k), rng.normal(0, 1, k)
    x = np.arange(N)
    pos = np.array([min(x_ - edges[c], edges[c + 1] - 1 - x_) for x_, c in zip(x, col)])
    seam = np.exp(-(pos / 1.1) ** 2)
    wob = noise(43, 2.2, 1, 40)
    seam2 = seam[None, :] * np.clip(0.55 + 0.45 * noise(44, 2.0, 1, 30, sx=1.0, sy=3.0), 0, 1.4)
    grain = noise(45, 1.1, 20, 512, sx=1.0, sy=26.0)
    streak = noise(46, 1.7, 2, 160, sx=1.0, sy=9.0)
    blot = noise(47, 2.4, 1, 30)
    fine = noise(48, 0.6, 100, 512)
    lum = 1 + 0.085 * tone[col][None, :] + 0.10 * streak + 0.075 * grain + 0.10 * blot + 0.03 * fine - 0.30 * seam2
    # darker runs of water below the joints
    lum -= 0.10 * smooth(noise(49, 2.0, 2, 60, sx=1.0, sy=14.0), 1.0, 2.2)
    rel = 0.5 + 0.10 * high[col][None, :] + 0.05 * grain + 0.02 * fine + 0.03 * wob - 0.26 * seam2
    # air bubbles and the dark holes of the form ties
    d1, _, i, _ = cells(50, 700)
    r = rng.uniform(0.6, 2.3, 700)[i] * (rng.random(700) < 0.75)[i]
    hole = smooth(r - d1, -0.5, 0.6)
    lum -= 0.42 * hole
    rel -= 0.25 * hole
    y, xx = np.mgrid[0:N, 0:N] + 0.5
    for cy in (150, 490, 832):
        for cx in (110, 452, 795):
            jx, jy = rng.normal(0, 6, 2)
            d = np.hypot(xx - cx - jx, y - cy - jy)
            h = smooth(6.0 - d, -0.6, 1.0)
            ring = np.exp(-((d - 7.5) / 2.0) ** 2)
            lum = lum * (1 - 0.72 * h) + 0.07 * ring
            rel -= 0.3 * h
    tint = np.dstack([1 + 0.008 * blot, np.ones_like(blot), 1 - 0.015 * blot])
    save("board", grey(0.5 * np.clip(lum, 0.12, 2)) * tint, rel)


def cast():
    """Smooth concrete: clouds, hairlines, pits."""
    rng = np.random.default_rng(61)
    cloud, mid, fine = noise(62, 2.4, 1, 30), noise(63, 1.5, 12, 200), noise(64, 0.5, 100, 512)
    d1, _, i, _ = cells(65, 2600)
    r = rng.gamma(1.4, 0.75, 2600)[i]
    pit = smooth(r - d1, -0.5, 0.7)
    lum = 1 + 0.075 * cloud + 0.055 * mid + 0.035 * fine - 0.36 * pit
    save("cast", grey(0.5 * np.clip(lum, 0.1, 2)) * np.dstack([1 + 0.005 * cloud, np.ones_like(cloud), 1 - 0.01 * cloud]), 0.5 + 0.05 * mid + 0.03 * fine - 0.3 * pit)


def _wood(seed, along=22.0, rings=7.0, knots=0.0):
    """Grain that runs along the rows' direction: slow figure, year rings, pores."""
    fig = noise(seed, 2.4, 1, 24, sx=1.0, sy=5.0)
    x = np.arange(N)[None, :] / N
    ring = np.sin(2 * np.pi * (rings * 3 * x + 1.15 * fig))
    fibre = noise(seed + 1, 0.9, 40, 512, sx=1.0, sy=along)
    pore = smooth(noise(seed + 2, 0.7, 60, 512, sx=1.0, sy=along * 1.4), 1.2, 2.4)
    return fig, ring, fibre, pore


def plank():
    """The lounge floor: narrow red-brown hardwood strips, no two alike, ends staggered. 20 strips on 2 m."""
    rng = np.random.default_rng(71)
    rows, w = 20, N / 20
    y, x = np.mgrid[0:N, 0:N]
    strip = np.minimum((x / w).astype(int), rows - 1)
    off = rng.random(rows) * N
    cut = 0.34 + 0.32 * rng.random(rows)
    yy = np.mod(y + off[strip], N) / N
    piece = strip * 2 + (yy > cut[strip])
    fig, ring, fibre, pore = _wood(72, 24, 4)
    shift = rng.integers(0, N, (rows * 2, 2))
    pick = lambda a: a[np.mod(y + shift[piece][..., 0], N), np.mod(x + shift[piece][..., 1], N)]
    fig, ring, fibre, pore = pick(fig), pick(ring), pick(fibre), pick(pore)
    kinds = np.stack([lin(c) for c in ("#a0603c", "#8a4b2e", "#7a4029", "#b27248", "#92583a", "#6b3524")])
    kind = rng.choice(6, rows * 2, p=[0.27, 0.25, 0.16, 0.12, 0.13, 0.07])
    c = kinds[kind][piece] * (0.93 + 0.14 * rng.random(rows * 2))[piece][..., None]
    lum = 1 + 0.10 * fig + 0.05 * ring + 0.10 * fibre - 0.22 * pore
    dx = np.minimum(x - strip * w, (strip + 1) * w - x)
    e = np.minimum(np.abs(yy - cut[strip]), np.minimum(yy, 1 - yy)) * N
    joint = np.maximum(np.exp(-(np.maximum(dx - 0.2, 0) / 0.8) ** 2), np.exp(-(e / 0.9) ** 2))
    save("plank", 0.5 * c * (np.clip(lum, 0.3, 2) * (1 - 0.62 * joint))[..., None], 0.5 + 0.03 * fibre - 0.05 * pore - 0.30 * joint, level=False)


def oak():
    fig, ring, fibre, pore = _wood(81, 34, 9)
    lum = 1 + 0.07 * fig + 0.055 * ring + 0.07 * fibre - 0.16 * pore
    save("oak", 0.5 * lin("#c39b70") * np.clip(lum, 0.3, 2)[..., None], 0.5 + 0.04 * fibre - 0.12 * pore, level=False)


def mahogany():
    fig, ring, fibre, pore = _wood(91, 26, 6)
    band = noise(94, 1.6, 2, 40, sx=1.0, sy=16.0)
    lum = 1 + 0.12 * fig + 0.06 * ring + 0.10 * fibre + 0.10 * band - 0.20 * pore
    save("mahogany", 0.5 * lin("#7a3f28") * np.clip(lum, 0.3, 2)[..., None] * np.dstack([1 + 0.02 * band, np.ones_like(band), np.ones_like(band)]), 0.5 + 0.04 * fibre - 0.10 * pore, level=False)


def brushed():
    f = noise(101, 0.5, 30, 512, sx=1.0, sy=60.0)
    s = noise(102, 2.0, 1, 20)
    save("brushed", grey(0.5 * (1 + 0.05 * f + 0.02 * s)), 0.5 + 0.10 * f)


def carpet():
    """Loop pile in cross stripes of uneven width, as on the walk-off mats at the lounge."""
    rng = np.random.default_rng(111)
    line = np.zeros(N)
    y = 0
    while y < N:
        w = int(rng.integers(3, 22))
        line[y:y + w] = rng.choice([-0.55, -0.3, 0.0, 0.18, 0.5], p=[0.22, 0.2, 0.24, 0.2, 0.14])
        y += w
    yy, x = np.mgrid[0:N, 0:N]
    loop = np.sin(2 * np.pi * x * 256 / N) * np.sin(2 * np.pi * yy * 256 / N + np.pi * ((x * 256 // N) % 2))
    fuzz = noise(112, 0.4, 100, 512)
    broken = noise(113, 1.2, 8, 200, sx=3.0, sy=1.0)
    lum = 1 + 0.75 * line[:, None] * (0.8 + 0.25 * broken) + 0.16 * fuzz + 0.10 * loop + 0.05 * noise(114, 2.2, 1, 20)
    save("carpet", grey(0.5 * np.clip(lum, 0.15, 2.0)), 0.5 + 0.16 * loop + 0.10 * fuzz)


def acoustic():
    """Mineral fibre tiles of 0.6 m in a white grid."""
    y, x = np.mgrid[0:N, 0:N] + 0.5
    d = np.minimum(np.minimum(np.mod(x, 512), 512 - np.mod(x, 512)), np.minimum(np.mod(y, 512), 512 - np.mod(y, 512)))
    bar = smooth(10.5 - d, -0.6, 0.6)
    gap = np.exp(-((d - 12.0) / 1.2) ** 2)
    worm = smooth(noise(121, 1.2, 40, 220, sx=1.0, sy=2.2), 1.15, 1.9)
    pin = smooth(noise(122, 0.3, 150, 500), 2.0, 2.7)
    f = noise(123, 0.8, 60, 512)
    tile = 1 + 0.02 * f - 0.30 * worm - 0.32 * pin
    lum = tile * (1 - bar) + 1.09 * bar - 0.42 * gap
    save("acoustic", grey(0.5 * lum), 0.5 + (0.03 * f - 0.22 * worm - 0.2 * pin) * (1 - bar) + 0.12 * bar - 0.2 * gap)


def tile():
    """Glazed wall tile 30 x 60 cm lying down, half overlapped."""
    rng = np.random.default_rng(131)
    y, x = np.mgrid[0:N, 0:N] + 0.5
    row = (y / 256).astype(int)
    xs = np.mod(x + (row % 2) * 256, N)
    c = row * 2 + (xs / 512).astype(int)
    d = np.minimum(np.minimum(np.mod(y, 256), 256 - np.mod(y, 256)), np.minimum(np.mod(xs, 512), 512 - np.mod(xs, 512)))
    grout = smooth(2.6 - d, -0.7, 0.7)
    tone = rng.normal(0, 0.045, 8)[c]
    f = noise(132, 1.6, 4, 200)
    lum = (1 + tone + 0.03 * f) * (1 - grout) + 0.62 * grout
    save("tile", grey(0.5 * lum), 0.62 - 0.4 * grout + 0.01 * f)


def fabric():
    y, x = np.mgrid[0:N, 0:N]
    k = 2 * np.pi * 128 / N
    weave = np.where(((x * 128 // N) + (y * 128 // N)) % 2 == 0, np.cos(k * x), np.cos(k * y))
    f = noise(141, 0.6, 60, 512)
    save("fabric", grey(0.5 * (1 + 0.13 * weave + 0.12 * f + 0.05 * noise(142, 2, 1, 20))), 0.5 + 0.20 * weave + 0.06 * f)


def dots():
    """The banquette's back: dark brown cloth with rows of small pale rings of uneven size."""
    rng = np.random.default_rng(151)
    y, x = np.mgrid[0:N, 0:N] + 0.5
    n = 32
    s = N / n
    out = np.tile(lin("#4b3d31") * 0.5, (N, N, 1)) * (1 + 0.10 * noise(152, 0.6, 80, 512))[..., None]
    cy, cx = np.mgrid[0:n, 0:n]
    big = rng.uniform(0.16, 0.42, (n, n))
    pale = rng.random((n, n))
    gy, gx = (y / s).astype(int), np.mod(x + ((y / s).astype(int) % 2) * s / 2, N)
    ix = np.minimum((gx / s).astype(int), n - 1)
    d = np.hypot(gx - (ix + 0.5) * s, y - (gy + 0.5) * s) / s
    r = big[gy, ix]
    ring = smooth(0.075 - np.abs(d - r), -0.02, 0.03)
    core = smooth(r * 0.45 - d, -0.02, 0.03)
    a = np.maximum(ring, core * 0.7)[..., None] * (0.45 + 0.5 * pale[gy, ix])[..., None]
    out = out * (1 - a) + lin("#84725b") * 0.5 * a
    save("dots", out, 0.5 + 0.12 * a[..., 0] + 0.05 * noise(153, 0.5, 100, 512), level=False)


def pebbles():
    """River stones, packed."""
    rng = np.random.default_rng(161)
    count = 620
    p = rng.random((count, 2)) * N
    for _ in range(5):                                      # spread them evenly
        _, _, i, _ = cells(0, count, jitter=p)
        ang_y, ang_x = np.mgrid[0:N, 0:N]
        q = p[i.ravel()]
        dx = np.mod(ang_x.ravel() - q[:, 0] + N / 2, N) - N / 2
        dy = np.mod(ang_y.ravel() - q[:, 1] + N / 2, N) - N / 2
        c = np.bincount(i.ravel(), minlength=count)
        p = p + np.stack([np.bincount(i.ravel(), dx, count) / c, np.bincount(i.ravel(), dy, count) / c], 1)
    d1, d2, i, _ = cells(0, count, jitter=p)
    warp = noise(162, 2.0, 8, 60)
    size = rng.uniform(24, 33, count)[i]
    dome = np.sqrt(np.clip(1 - (np.maximum(d1 + warp * 1.5, 0) / size) ** 2, 0, 1)) * smooth(d2 - d1, 0.0, 9.0)
    cols = np.stack([lin(c) for c in ("#7d7365", "#978a78", "#655c51", "#a89c89", "#83705a", "#57524c", "#b8ad9a", "#8d6f58")])
    c = cols[rng.choice(8, count, p=[0.2, 0.18, 0.15, 0.13, 0.12, 0.10, 0.07, 0.05])][i] * (0.85 + 0.3 * rng.random(count))[i][..., None]
    shade = 0.07 + 1.0 * dome ** 0.8
    lum = 1 + 0.08 * noise(163, 1.6, 10, 300) + 0.05 * noise(164, 0.6, 100, 512)
    save("pebbles", 0.5 * c * (shade * lum)[..., None], 0.05 + 0.9 * dome, level=False)


def signs_layer():
    signs.draw(signs.SIGNS, "signs", save, lin)


def pictures():
    signs.draw(signs.PICTURES, "pictures", save, lin)


LAYERS = dict(plain=plain, terrazzo=terrazzo, board=board, cast=cast, plank=plank, oak=oak, mahogany=mahogany, brushed=brushed, carpet=carpet, acoustic=acoustic,
              tile=tile, fabric=fabric, pebbles=pebbles, signs=signs_layer, pictures=pictures, dots=dots)


def publish(names):
    """Quick lossy files while things change; `ktx.mjs` makes the ones that ship."""
    out = os.path.join(PUBLIC, "models", "interiors", "kit")
    os.makedirs(out, exist_ok=True)
    for n in names:
        im = Image.open(os.path.join(OUT, n + ".png"))
        im.save(os.path.join(out, n + ".webp"), quality=88, alpha_quality=80, method=4, exact=True)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("-")] or list(LAYERS)
    for name in names:
        LAYERS[name]()
        print("drew", name)
    publish(names)
