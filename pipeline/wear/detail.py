"""Relief seen up close, made from nothing but numbers: four tiling pictures of 1024 px, one square metre each.

    .venv/Scripts/python.exe -m pipeline.wear.detail      then pipeline/wear/pack.mjs

  0 aggregate  exposed pebbles in cement      1 concrete  sand, pits, trowel marks, hairlines
  2 litter     bark chips and leaf bits       3 grass     short blades lying over an edge
  r, g normal (x right, y up in the picture)  b height  a tone
"""
import os

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

N = 1024
OUT = "data/cache/wear"


def tile_noise(cells, seed):
    g = np.random.default_rng(seed).random((cells, cells))
    t = np.arange(N) * cells / N
    j, i = np.meshgrid(t, t, indexing="ij")
    return nd.map_coordinates(g, [j, i], order=3, mode="grid-wrap")


def fbm(cells, seed, octaves=4, gain=0.5):
    out, a, s = 0, 1.0, 0.0
    for o in range(octaves):
        if cells > N // 2:
            break
        out = out + a * tile_noise(cells, seed + o)
        s += a; a *= gain; cells *= 2
    out = out / s
    return (out - out.min()) / (out.max() - out.min())


def normal(h, mm):
    """h in 0..1 standing for `mm` millimetres; a pixel is about 1 mm."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * mm * N / 1000
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * mm * N / 1000
    l = np.sqrt(gx**2 + gy**2 + 1)
    return -gx / l, gy / l


def pack(h, tone, mm):
    x, y = normal(h, mm)
    q = np.dstack([x * 0.5 + 0.5, y * 0.5 + 0.5, h, tone])
    return Image.fromarray(np.clip(np.round(q * 255), 0, 255).astype(np.uint8), "RGBA")


def cells(count, seed, relax=2):
    """Distances to the two nearest of `count` evenly spread points, and which is nearest. Tiles."""
    rng = np.random.default_rng(seed)
    p = rng.random((count, 2)) * N
    j, i = np.meshgrid(np.arange(N) + 0.5, np.arange(N) + 0.5, indexing="ij")
    q = np.c_[i.ravel(), j.ravel()]
    for r in range(relax + 1):
        t = cKDTree(p, boxsize=N)
        d, k = t.query(q, 2)
        if r < relax:
            off = (q - p[k[:, 0]] + N / 2) % N - N / 2
            c = np.bincount(k[:, 0], minlength=count)[:, None]
            m = np.c_[np.bincount(k[:, 0], off[:, 0], count), np.bincount(k[:, 0], off[:, 1], count)] / np.maximum(c, 1)
            p = (p + m * 0.7) % N
    off = (q - p[k[:, 0]] + N / 2) % N - N / 2
    return d.reshape(N, N, 2), k[:, 0].reshape(N, N), off.reshape(N, N, 2), rng


def aggregate():
    d, k, off, rng = cells(9500, 11)
    n = k.max() + 1
    size, ang, asp, up, tone = rng.uniform(3.2, 6.8, n), rng.uniform(0, np.pi, n), rng.uniform(0.62, 1, n), rng.uniform(0.45, 1, n), rng.random(n)
    c, s = np.cos(ang)[k], np.sin(ang)[k]
    a, b = off[..., 0] * c + off[..., 1] * s, -off[..., 0] * s + off[..., 1] * c
    wob = 1 + 0.35 * (fbm(128, 5, 2) - 0.5)
    r = np.hypot(a, b / asp[k]) / size[k] * wob
    dome = np.clip(1 - r**2.6, 0, 1) ** 0.55 * up[k]
    gap = np.clip((d[..., 1] - d[..., 0]) / 2.0, 0, 1)
    sand = fbm(256, 3, 2)
    h = np.maximum(dome * gap**0.5 * 0.85 + 0.12, 0.17 + 0.12 * sand)
    stone = smooth(0.18, 0.4, dome * gap)
    t = np.where(stone > 0, tone[k], 0) * stone + (1 - stone) * (0.4 + 0.12 * sand)
    t = t * 0.9 + 0.1 * fbm(200, 8, 2)
    return pack(nd.gaussian_filter(h, 0.6, mode="wrap"), t, 3.2)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def concrete():
    h = 0.62 + 0.22 * (fbm(10, 21, 4) - 0.5) + 0.2 * (fbm(180, 22, 2) - 0.5)
    rng = np.random.default_rng(23)
    j, i = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
    crowd = fbm(6, 24, 2)
    pits = np.zeros((N, N))
    for _ in range(2600):
        x, y = rng.random(2) * N
        if rng.random() > crowd[int(y), int(x)] ** 2 * 1.6:
            continue
        r = 0.7 + 3.6 * rng.random() ** 4
        w = int(r * 2 + 3)
        yy, xx = np.arange(int(y) - w, int(y) + w + 1), np.arange(int(x) - w, int(x) + w + 1)
        q = np.hypot(yy[:, None] - y, (xx[None] - x) * rng.uniform(0.7, 1.3)) / r
        ix = np.ix_(yy % N, xx % N)
        pits[ix] = np.maximum(pits[ix], np.clip(1.25 - q, 0, 1) * (0.4 + 0.6 * rng.random()))
    h -= 0.5 * pits
    # broom strokes, the same way across, uneven
    lines = nd.gaussian_filter1d(np.random.default_rng(25).random((N, N)), 90, axis=1, mode="wrap")
    lines = nd.gaussian_filter1d(lines, 0.8, axis=0, mode="wrap")
    lines = (lines - lines.mean()) / lines.std()
    h += 0.045 * lines * smooth(0.3, 0.6, fbm(4, 26, 2))
    # hairlines: the borders of large wobbling cells, broken up
    warp = [(fbm(9, 30 + q, 4) - 0.5) * 120 for q in (0, 5)]
    d, _, _, _ = cells(16, 27, 1)
    e = nd.map_coordinates(d[..., 1] - d[..., 0], [j + warp[0], i + warp[1]], order=1, mode="grid-wrap")
    hair = np.clip(1.3 - e / 1.5, 0, 1) * smooth(0.66, 0.76, fbm(5, 28, 2))
    h -= 0.4 * hair
    tone = 0.5 + 0.5 * (fbm(14, 29, 5) - 0.5) + 0.18 * (fbm(200, 33, 2) - 0.5) - 0.3 * pits - 0.45 * hair
    return pack(np.clip(h, 0, 1), np.clip(tone, 0, 1), 2.2)


def scatter(count, seed, length, width, kind, base):
    """Bits lying on each other: each a small tilted plate with its own tone. Later ones cover earlier ones."""
    rng = np.random.default_rng(seed)
    h, tone = base.copy(), np.full((N, N), 0.22) + 0.1 * fbm(128, seed + 1, 2)
    cover = np.zeros((N, N))
    for q in range(count):
        x, y = rng.random(2) * N
        l, w = rng.uniform(*length), rng.uniform(*width)
        a = rng.uniform(0, 2 * np.pi)
        r = int(l) + 3
        yy, xx = np.arange(int(y) - r, int(y) + r + 1), np.arange(int(x) - r, int(x) + r + 1)
        dx, dy = xx[None] - x, yy[:, None] - y
        u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        if kind == "blade":
            v = v - 0.12 * rng.uniform(-1, 1) * u * u / l
            half = w * np.clip(1 - np.abs(u / l) ** 2.2, 0, 1)
            body = np.clip(half - np.abs(v) + 0.5, 0, 1) * (np.abs(u) < l)
            rise = 0.35 + 0.65 * (u / l * 0.5 + 0.5) - 0.25 * np.abs(v) / max(w, 1)
        elif q % 5 < 3:                                       # a splinter of bark
            body = np.clip(w * (0.8 + 0.2 * np.sin(u * 0.5 + q)) - np.abs(v) + 0.5, 0, 1) * np.clip(l - np.abs(u) + 0.5, 0, 1)
            rise = 0.55 + 0.25 * np.cos(v / w * 1.3) + 0.12 * np.sin(v * 2.1 + q)
        else:                                                   # a piece of leaf with its rib
            half = w * 1.7 * np.sin(np.clip(u / l * 0.5 + 0.5, 0, 1) * np.pi) ** 0.8
            body = np.clip(half - np.abs(v) + 0.5, 0, 1) * (np.abs(u) < l)
            rise = 0.6 + 0.5 * np.abs(v) / (w * 1.7) - 0.25 * (np.abs(v) < 0.8)
        z = rng.uniform(0.25, 0.7) + 0.3 * rise + rng.uniform(-0.12, 0.12) * u / l
        ix = np.ix_(yy % N, xx % N)
        z = np.clip(z, 0, 1)
        t = np.clip(rng.beta(1.6, 1.8) + 0.12 * (rise - 0.6), 0.02, 1)
        on = body * (z > h[ix] - 0.25)
        h[ix] = h[ix] * (1 - on) + z * on
        tone[ix] = tone[ix] * (1 - on) + t * on
        cover[ix] = np.maximum(cover[ix], on)
    return h, tone, cover


def litter():
    base = 0.05 + 0.18 * fbm(200, 41, 2)
    h, t, _ = scatter(3000, 42, (5, 21), (1.4, 5.5), "bark", base)
    return pack(np.clip(h, 0, 1), np.clip(t, 0, 1), 6)


def grass():
    base = 0.03 + 0.15 * fbm(128, 51, 2)
    h, t, _ = scatter(6500, 52, (12, 42), (0.8, 1.9), "blade", base)
    return pack(np.clip(h, 0, 1), np.clip(t, 0, 1), 7)


def main():
    os.makedirs(OUT, exist_ok=True)
    for i, f in enumerate((aggregate, concrete, litter, grass)):
        im = f()
        im.save(f"{OUT}/detail_{i}.png")
        a = np.asarray(im).astype(float) / 255
        print(f.__name__, "height mean %.2f  5%% %.2f  95%% %.2f, tone mean %.2f" % (a[..., 2].mean(), *np.percentile(a[..., 2], [5, 95]), a[..., 3].mean()))


if __name__ == "__main__":
    main()
