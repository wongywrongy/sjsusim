"""Pictures of tree crowns for the backdrop: four shapes, each seen from the side (with its trunk) and from above.

Made from nothing but numbers: a crown is a bunch of leafy lumps, each lump a cloud of small leaf sprays drawn from back
to front. Channels: R and G = surface direction (right, up) for live sunlight, B = brightness (shade inside the crown,
spray to spray variation; the trunk is marked by B < 0.12), A = coverage.
"""
import numpy as np
from scipy import ndimage

CELL = 256
OVER = 2                                      # drawn at twice the size, then averaged
SHAPES = ("round", "tall", "palm", "spire")   # order = ROUND, TALL, PALM, SPIRE in bd_trees.py


def lumps(shape, rng):
    """[(centre x y z, radius)] in tree space: x, z in -1..1 (crown radius), y in 0..1 (tree height)."""
    n = {"round": 34, "tall": 40, "spire": 130}[shape]
    out = []
    for i in range(n):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        r = rng.uniform(0.35, 0.74)
        y01 = d[1] * r * 0.5 + 0.5
        if shape == "round":
            out.append((d[0] * r, 0.25 + 0.75 * (0.13 + 0.80 * y01), d[2] * r, rng.uniform(0.22, 0.36)))
        elif shape == "tall":
            wide = 0.55 + 0.45 * np.sin(np.clip(y01 * 1.05, 0, 1) * np.pi)
            out.append((d[0] * r * wide, 0.17 + 0.83 * (0.08 + 0.86 * y01), d[2] * r * wide, rng.uniform(0.18, 0.30)))
        else:
            y = (i + rng.random()) / n
            a = rng.random() * 6.2832
            wide = (1.0 - y) ** 0.8 * 0.80
            k = rng.uniform(0.25, 1.0)
            out.append((np.cos(a) * wide * k, 0.08 + 0.88 * y - 0.05 * k * (1 - y), np.sin(a) * wide * k, 0.07 + 0.13 * (1 - y)))
    return np.array(out)


def sprays(shape, rng):
    """Leaf sprays: positions, outward directions, sizes, shade."""
    if shape == "palm":
        pts, nor, siz, shade = [], [], [], []
        for f in range(54):                      # fronds: arcs from the crown point outward and down
            a = f * 2.399963 + rng.random() * 0.3
            up = rng.uniform(-0.7, 1.15)
            tone = rng.uniform(0.75, 1.12) * (0.72 if up < -0.2 else 1.0)
            for k in range(58):
                t = (k + 0.5) / 58
                r = 0.98 * t
                y = 0.88 + 0.16 * up * t - 0.21 * t * t
                for side in (-1, 1):             # leaflets hang to both sides of the rib
                    s = side * 0.055 * np.sin(np.pi * min(1.0, t * 1.1 + 0.05))
                    pts.append((np.cos(a) * r - np.sin(a) * s, y - 0.012 - 0.01 * rng.random(), np.sin(a) * r + np.cos(a) * s))
                    nor.append((np.cos(a) * 0.55 * t - np.sin(a) * side * 0.3, 0.8 - 0.5 * t, np.sin(a) * 0.55 * t + np.cos(a) * side * 0.3))
                    siz.append(0.024 * (1.15 - 0.6 * t))
                    shade.append(tone)
        for _ in range(500):                     # the skirt of old leaves under the crown
            a = rng.random() * 6.2832
            y = rng.uniform(0.72, 0.87)
            pts.append((np.cos(a) * 0.15, y, np.sin(a) * 0.15))
            nor.append((np.cos(a), 0, np.sin(a)))
            siz.append(0.02)
            shade.append(0.62)
        return np.array(pts), np.array(nor), np.array(siz), np.array(shade)
    L = lumps(shape, rng)
    # Heights are fractions of the tree, widths of the crown radius: sprays are spread in lump space, then squeezed.
    squeeze = {"round": 0.42, "tall": 0.36, "spire": 0.26}[shape]
    per = {"round": 330, "tall": 290, "spire": 85}[shape]
    pts, nor, siz, shade = [], [], [], []
    mid = L[:, :3].mean(0)
    for x, y, z, r in L:
        d = rng.normal(size=(per, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        rr = r * rng.uniform(0.35, 1.0, per) ** 0.4
        p = np.stack([x + d[:, 0] * rr, y + d[:, 1] * rr * squeeze, z + d[:, 2] * rr], 1)
        # The light falls on the lump, and more softly on the crown as a whole.
        whole = np.array([(x - mid[0]), (y - mid[1]) / squeeze, (z - mid[2])])
        n = d * 0.6 + whole * 0.75
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
        pts.append(p)
        nor.append(n)
        siz.append(rng.uniform(0.013, 0.030, per))
        # Undersides of lumps and the inside of the crown are dark.
        shade.append((0.70 + 0.30 * np.clip(d[:, 1] + 0.35, -1, 1)) * (0.62 + 0.38 * np.clip(rr / r, 0, 1)) * rng.uniform(0.82, 1.18, per) * rng.uniform(0.88, 1.12))
    return np.concatenate(pts), np.concatenate(nor), np.concatenate(siz), np.concatenate(shade)


def draw_cell(shape, view, rng):
    pts, nor, siz, shade = sprays(shape, rng)
    N = CELL * OVER
    img = np.zeros((N, N, 4), dtype=np.float32)
    img[..., 0] = img[..., 1] = 0.5
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    px = (xx + 0.5) / N * 2 - 1
    py = 1 - (yy + 0.5) / N
    margin = 0.93
    # Keep the crown inside its picture whatever the lumps did.
    pts[:, 0] /= max(1.0, np.abs(pts[:, 0]).max())
    pts[:, 2] /= max(1.0, np.abs(pts[:, 2]).max())
    pts[:, 1] = np.minimum(pts[:, 1], 1.0)
    if view == "side":
        half = 0.055 if shape == "palm" else 0.05
        top = 0.86 if shape == "palm" else 0.62
        trunk = (np.abs(px + 0.012 * np.sin(py * 9)) < half * (1.3 - py * 0.9)) & (py < top)
        img[trunk] = (0.5, 0.5, 0.06, 1.0)
        img[trunk, 0] = np.clip(0.5 + px[trunk] * 7, 0, 1)
        if shape in ("round", "tall"):           # main limbs
            for k in range(5):
                a = -0.75 + 0.375 * k + rng.uniform(-0.1, 0.1)
                t = (py - 0.24) / 0.42
                limb = (np.abs(px - a * np.clip(t, 0, 1) * 0.8) < 0.018 * (1.4 - t)) & (t > 0) & (t < 1)
                img[limb] = (0.5, 0.5, 0.06, 1.0)
        cx, cy, depth = pts[:, 0] * margin, pts[:, 1] * margin + 0.02, pts[:, 2]
        nx, ny = nor[:, 0], nor[:, 1]
    else:
        cx, cy, depth = pts[:, 0] * margin, pts[:, 2] * margin * 0.5 + 0.5, pts[:, 1] * 2
        nx, ny = nor[:, 0], nor[:, 2]
    lo = pts[:, 1]
    height01 = (lo - lo.min()) / max(1e-6, float(lo.max() - lo.min()))
    order = np.argsort(depth, kind="stable")
    front = np.empty(len(depth))
    front[order] = np.arange(len(depth)) / len(depth)
    bright = (0.40 + 0.34 * front) * (0.74 + 0.26 * height01) * shade
    size = siz * N * (1.0 if shape != "palm" else 0.9)
    ang = rng.random(len(depth)) * np.pi
    jit = rng.normal(size=(len(depth), 2)) * 0.2
    for k in order:
        x0, y0 = (cx[k] * 0.5 + 0.5) * N, (1 - cy[k]) * N
        rx, ry = max(1.6, size[k]), max(1.3, size[k] * 0.55)
        i0, i1 = int(max(0, x0 - rx - 1)), int(min(N, x0 + rx + 2))
        j0, j1 = int(max(0, y0 - rx - 1)), int(min(N, y0 + rx + 2))
        if i0 >= i1 or j0 >= j1:
            continue
        ca, sa = np.cos(ang[k]), np.sin(ang[k])
        qx, qy = xx[j0:j1, i0:i1] + 0.5 - x0, yy[j0:j1, i0:i1] + 0.5 - y0
        u, v = (qx * ca + qy * sa) / rx, (-qx * sa + qy * ca) / ry
        # A spray of leaves: a lens with a ragged edge.
        m = (u * u + v * v) < 1 - 0.35 * np.sin(u * 7 + jit[k, 0] * 20) ** 2
        img[j0:j1, i0:i1][m] = (np.clip(0.5 + 0.46 * nx[k] + 0.5 * jit[k, 0], 0, 1), np.clip(0.5 + 0.46 * ny[k] + 0.5 * jit[k, 1], 0, 1),
                                np.clip(bright[k], 0.17, 1), 1.0)
    # Average down, colour weighted by coverage.
    a = img[..., 3:4]
    small = (img * a).reshape(CELL, OVER, CELL, OVER, 4).sum((1, 3))
    cover = a.reshape(CELL, OVER, CELL, OVER, 1).sum((1, 3))
    out = np.zeros((CELL, CELL, 4), dtype=np.float32)
    out[..., :3] = np.where(cover > 0, small[..., :3] / np.maximum(cover, 1e-6), 0.5)
    out[..., 3] = cover[..., 0] / (OVER * OVER)
    # Colour bleeds outward so that smaller mip levels do not pick up an outline.
    have = cover[..., 0] > 0
    near = ndimage.distance_transform_edt(~have, return_distances=False, return_indices=True)
    out[..., :3] = out[near[0], near[1], :3]
    return out


def tree_atlas():
    """uint8 RGBA, 4 cells wide (shapes), 2 high (top row: from the side, bottom row: from above)."""
    out = np.zeros((2 * CELL, 4 * CELL, 4), dtype=np.uint8)
    for i, shape in enumerate(SHAPES):
        for j, view in enumerate(("side", "top")):
            rng = np.random.default_rng(1000 + i * 10 + j)
            out[j * CELL:(j + 1) * CELL, i * CELL:(i + 1) * CELL] = np.round(draw_cell(shape, view, rng) * 255).astype(np.uint8)
    return out
