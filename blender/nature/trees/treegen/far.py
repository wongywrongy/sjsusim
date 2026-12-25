"""Distant pictures of a tree, each as color + coverage and as light visibility.

    level     4 sides, 45 degrees apart, 512 x 512 pixels: what a person on the ground sees
    raised    the same 4 sides from 35 and from 70 degrees up, 128 x 256 pixels: for views from the air and for shadows

Seen from behind, a tree is its own mirror image, so the game turns these 4 sides into 8. Visibility is stored in the
picture's own axes (right, up, towards the viewer), which makes the mirrored pictures light up correctly too.
The game shows the nearest side on a camera-facing quad, lights it with the real sun, and turns the same pictures
towards the sun to cast the tree's shadow. pack.mjs puts all trees on a few shared pages.
"""
import numpy as np

from .core import linear_to_srgb
from .images import bleed, shrink
from .view import basis, splat

SIDES, STEP = 4, 45.0
RISES = (0.0, 35.0, 70.0)
CELLS = ((512, 512), (128, 256), (128, 256))
SS = 2
LIGHT = 2  # visibility pictures are this much smaller
RELIEF = 0.45  # share of the leaves' own facing in the light direction: without it a distant crown is a smooth ball
PAD = 4  # empty pixels around each picture, so neighbours do not leak in


def extents(P):
    """Per rise: half width and lowest, highest point in the picture plane (meters, from the trunk's foot)."""
    rad = np.hypot(P[:, 0], P[:, 1])
    out = []
    for e in np.radians(RISES):
        y = np.concatenate([P[:, 2] * np.cos(e) - rad * np.sin(e), P[:, 2] * np.cos(e) + rad * np.sin(e)])
        out.append([float(rad.max()) * 1.01, float(y.min()), float(y.max()) + 0.02])
    return out


def paint(a, sheet, bark):
    """Returns ([level color, raised color], [level vis, raised vis], windows). Level: 2048 x 512. Raised: 1024 x 256,
    first the four sides at 35 degrees, then at 70. Visibility pictures are half that size."""
    keep = a["pos"][:, 2] > -0.02
    ext = extents(a["pos"][keep])
    strips = [[], [], []]
    vstrips = [[], [], []]
    rows = []
    for k, e in enumerate(RISES):
        w, h = CELLS[k]
        half, y0, y1 = ext[k]
        # window of the full cell so that the tree fills it up to the padding
        gx = half * 2 / (w - 2 * PAD)
        gy = (y1 - y0) / (h - 2 * PAD)
        win = (-half - PAD * gx, y0 - PAD * gy, half + PAD * gx, y1 + PAD * gy)
        rows.append([win[2], win[1], win[3]])
        ss = SS if k == 0 else SS + 1
        for s in range(SIDES):
            axes = basis(s * STEP, e)
            c, m, v, n, leaf = splat(a, sheet, bark, axes, win, w * ss, h * ss, seed=s + 17 * k)
            m = m * above_ground(axes, win, h * ss)
            v = np.dstack([(v[..., :3] + RELIEF * v[..., 3:] * n) @ np.array(axes).T, v[..., 3]])
            cover = shrink(m, ss)
            c = shrink(c * m[..., None], ss) / np.maximum(cover, 1e-6)[..., None]
            small = shrink(m, ss * LIGHT)
            v = shrink(v * m[..., None], ss * LIGHT) / np.maximum(small, 1e-6)[..., None]
            c, v = bleed_any(c, cover), bleed_any(v, small)
            strips[k].append(np.dstack([linear_to_srgb(c), cover]))
            v[..., :3] = v[..., :3] * 0.5 + 0.5
            vstrips[k].append(np.clip(v, 0, 1))
    join = lambda q: [np.hstack(q[0]), np.hstack(q[1] + q[2])]
    return join(strips), join(vstrips), rows


def above_ground(axes, win, h):
    """Cuts the part of the trunk that is below the ground in the level pictures."""
    if abs(axes[2][2]) > 1e-3:
        return 1.0
    y = win[3] - (np.arange(h) + 0.5) / h * (win[3] - win[1])
    return (y > -0.02).astype(float)[:, None]


def bleed_any(c, w):
    """bleed() wants sides that halve evenly; pad to the next power of two."""
    h, wd = w.shape
    H, W = 2 ** int(np.ceil(np.log2(h))), 2 ** int(np.ceil(np.log2(wd)))
    C, A = np.zeros((H, W, c.shape[2])), np.zeros((H, W))
    C[:h, :wd], A[:h, :wd] = c, w
    return bleed(C, A)[:h, :wd]
