"""Flat pictures of a full-detail tree, shared by all trees of the new kind: sheets of twigs, boughs and fronds, and the
distant pictures from all sides with their shadows. What is drawn is set up by the caller with high.add_object."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import high  # noqa: E402
from treegen.core import linear_to_srgb  # noqa: E402
from treegen.images import bleed, to8, write_png  # noqa: E402
from treegen.view import basis  # noqa: E402

SIZE = 2048


def window_of(pos, axes, pad=0.012):
    x, y = pos @ axes[0], pos @ axes[1]
    return (x.min() - pad, y.min() - pad, x.max() + pad, y.max() + pad)


def straight(im):
    a = np.clip(im[..., 3], 0, 1)
    return im[..., :3] / np.maximum(a, 1e-4)[..., None], a


def picture(mats, axes, window, w, h, ao):
    """Color, coverage, facing, shade, light passing through, as float arrays."""
    high.aim(axes, window)
    got = {}
    for p in ("color", "normal", "shade"):
        high.set_pass(mats, p, axes, ao=ao)
        got[p], a = straight(high.shoot(w, h, window))
        if p == "color":
            cover = a
    high.set_pass(mats, "through", axes)
    through = high.shoot(w, h, window)[..., 0]
    # one leaf lets 0.5 through in this pass, two 0.25: a second leaf behind takes most of the glow away
    empty = 1 - cover
    inside = np.clip((through - empty) / np.maximum(cover, 0.05), 0, 0.5)
    return got["color"], cover, got["normal"] * 2 - 1, got["shade"][..., 0], np.clip(inside * 1.75, 0, 1)


def paste_cell(color, data, cell, rgb, a, n, shade, thin):
    u, v, w, h = [int(round(c * SIZE)) for c in cell]
    at = (slice(v, v + h), slice(u, u + w))
    rgb = bleed(np.where(a[..., None] > 0.02, rgb, 0), a)
    color[at] = np.dstack([linear_to_srgb(np.clip(rgb, 0, 1)), a])
    d = np.dstack([n[..., 0], n[..., 1], shade, thin])
    d = bleed(np.where(a[..., None] > 0.02, d, 0), a)
    d[..., :2] = d[..., :2] * 0.5 + 0.5
    data[at] = d


def save(raw, name, color, data):
    write_png(raw / f"{name}.png", to8(color))
    small = data.reshape(SIZE // 2, 2, SIZE // 2, 2, 4).mean((1, 3))
    write_png(raw / f"{name}_data.png", to8(small))


CELL = (256, 512)
LEVEL, RAISED, RISE = 12, 4, 45.0
SHADE_RISES = ((0.0, 256, 256), (35.0, 128, 256), (70.0, 128, 256))


def soft(a, r):
    """Blurred over about r pixels, three box filters."""
    for _ in range(3):
        for ax in (0, 1):
            p = np.pad(a, [(r + 1, r) if k == ax else (0, 0) for k in (0, 1)], mode="edge").cumsum(ax)
            n = 2 * r + 1
            a = (np.take(p, range(n, p.shape[ax]), ax) - np.take(p, range(0, p.shape[ax] - n), ax)) / n
    return a


def sides(raw, name, mats, P, mid, palm=None):
    """12 sides at eye level and 4 from above, each with color, facing, depth and light: 8 x 2 cells of 256 x 512.
    And the outlines that cast the shadows, in the layout all trees share (4 sides from 3 heights).
    P: every point drawn. mid: height of the middle of the crown.
    palm: dict(cut, neck, half, trunk): the picture is in two parts, the crown above `cut` as wide as `half`, and the trunk
    below, as wide as `trunk`; so the game can make the trunk longer and leave the crown alone."""
    half = float(np.hypot(P[:, 0], P[:, 1]).max()) * 1.01
    top = float(P[:, 2].max()) + 0.05
    W, H = CELL
    pad = 5
    rows = []
    color, data = np.zeros((H * 2, W * 8, 4)), np.zeros((H * 2, W * 8, 4))
    for j in range(LEVEL + RAISED):
        az, el = (j * 360 / LEVEL, 0.0) if j < LEVEL else ((j - LEVEL) * 360 / RAISED, RISE)
        axes = np.array(basis(az, el))
        y = P @ axes[1]
        y0, y1 = (-0.02, top) if el == 0 else (float(-half * np.sin(np.radians(el))), float(max(y.max(), half * np.sin(np.radians(el)))) + 0.05)
        gx, gy = 2 * half / (W - 2 * pad), (y1 - y0) / (H - 2 * pad)
        win = (-half - pad * gx, y0 - pad * gy, half + pad * gx, y1 + pad * gy)
        if j in (0, LEVEL):
            rows.append([round(v, 4) for v in (win[2], win[1], win[3])])
        near = float(np.array([0, 0, mid]) @ axes[2])
        high.aim(axes, win)
        got = {}
        for p in ("color", "snormal", "shade", "vis", "depth"):
            high.set_pass(mats, p, axes, ao=0.45, depth=(near - half, near + half))
            got[p], a = straight(high.shoot(W, H, win))
            if p == "color":
                cover = a
        if el == 0:                                       # nothing below the ground
            yy = win[3] - (np.arange(H) + 0.5) / H * (win[3] - win[1])
            cover = cover * (yy > -0.03)[:, None]
        rgb = got["color"] * (0.32 + 0.68 * got["shade"][..., :1])
        at = (slice(j // 8 * H, (j // 8 + 1) * H), slice(j % 8 * W, (j % 8 + 1) * W))
        rgb = bleed(np.where(cover[..., None] > 0.02, rgb, 0), cover)
        color[at] = np.dstack([linear_to_srgb(np.clip(rgb, 0, 1)), cover])
        nn = got["snormal"] * 2 - 1
        d = np.dstack([nn[..., 0], nn[..., 1], got["depth"][..., 0], got["vis"][..., 0]])
        d = bleed(np.where(cover[..., None] > 0.02, d, 0), cover)
        d[..., 2] = soft(d[..., 2], 13)                    # the shift needs the form of the crown, not of each leaf
        d[..., :2] = np.dstack([soft(d[..., 0], 2), soft(d[..., 1], 2)])
        d[..., :2] = d[..., :2] * 0.5 + 0.5
        data[at] = d
    write_png(raw / f"far_{name}.png", to8(color))
    small = data.reshape(H, 2, W * 4, 2, 4).mean((1, 3))
    write_png(raw / f"far_{name}_data.png", to8(small))
    # shadows
    strips = []
    frames = []
    high.set_pass(mats, "color", np.eye(3))
    rad = np.hypot(P[:, 0], P[:, 1])
    for el, w_, h_ in SHADE_RISES:
        e = np.radians(el)
        y0 = float((P[:, 2] * np.cos(e) - rad * np.sin(e)).min())
        y1 = float((P[:, 2] * np.cos(e) + rad * np.sin(e)).max()) + 0.02
        gx, gy = 2 * half / (w_ - 4), (y1 - y0) / (h_ - 4)
        win = (-half - 2 * gx, y0 - 2 * gy, half + 2 * gx, y1 + 2 * gy)
        frames.append([round(v, 4) for v in (win[2], win[1], win[3])])
        for s in range(4):
            axes = np.array(basis(s * 45.0, el))
            high.aim(axes, win)
            strips.append(np.clip(high.shoot(w_, h_, win)[..., 3], 0, 1))
    write_png(raw / f"shade_{name}.png", to8(np.repeat(np.hstack(strips)[..., None], 3, 2)))
    return dict(half=round(half, 4), rows=rows, mid=round(mid, 4), shade=frames)
