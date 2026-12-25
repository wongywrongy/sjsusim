"""Reading and writing pictures, inside Blender (bpy) or in plain Python (Pillow, for quick experiments)."""
import struct
import zlib
from pathlib import Path

import numpy as np


def read_rgba(path):
    """(h, w, 4) float32 in 0..1, top row first, values as stored in the file (sRGB for color pictures)."""
    try:
        import bpy
    except ImportError:
        from PIL import Image
        return np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255
    im = bpy.data.images.load(str(path), check_existing=False)
    im.alpha_mode = "CHANNEL_PACKED"
    w, h = im.size
    buf = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(buf)
    bpy.data.images.remove(im)
    return buf.reshape(h, w, 4)[::-1].copy()


def write_png(path, img):
    """Write (h, w, 3 or 4) uint8. Own writer: no timestamps, the same bytes every run."""
    img = np.ascontiguousarray(img)
    h, w, c = img.shape
    rows = np.empty((h, 1 + w * c), np.uint8)
    rows[:, 0] = 2  # "up" filter: good for smooth pictures and fully vectorized
    flat = img.reshape(h, w * c)
    rows[0, 1:] = flat[0]
    rows[1:, 1:] = flat[1:] - flat[:-1]

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if c == 4 else 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(rows.tobytes(), 6)) + chunk(b"IEND", b""))


def to8(a):
    return np.clip(np.round(np.asarray(a) * 255), 0, 255).astype(np.uint8)


def halve(a):
    h, w = a.shape[:2]
    return a.reshape(h // 2, 2, w // 2, 2, *a.shape[2:]).mean((1, 3))


def shrink(a, factor):
    h, w = a.shape[:2]
    return a.reshape(h // factor, factor, w // factor, factor, *a.shape[2:]).mean((1, 3))


def bleed(rgb, alpha):
    """Fill the color under transparent pixels from the opaque ones around them, so filtering never shows a dark fringe."""
    levels = [(rgb * alpha[..., None], alpha.copy())]
    while min(levels[-1][1].shape) > 1 and all(s % 2 == 0 for s in levels[-1][1].shape):
        c, a = levels[-1]
        levels.append((halve(c), halve(a)))
    c, a = levels[-1]
    if a.max() > 0:
        c = c + (a[..., None] < 1e-4) * (c.sum((0, 1)) / max(a.sum(), 1e-6))
        a = np.maximum(a, 1e-4)
    fill = c / np.maximum(a, 1e-6)[..., None]
    for c, a in reversed(levels[:-1]):
        up = fill.repeat(2, 0).repeat(2, 1)
        known = np.clip(a * 4, 0, 1)[..., None]
        fill = up * (1 - known) + c / np.maximum(a, 1e-6)[..., None] * known
    return fill


def blur(a, radius):
    """Three box blurs, close to a Gaussian. Works on (h, w) or (h, w, c)."""
    r = int(max(1, radius))
    out = np.asarray(a, np.float64)
    for _ in range(3):
        for ax in (0, 1):
            pad = [(0, 0)] * out.ndim
            pad[ax] = (r + 1, r)
            c = np.cumsum(np.pad(out, pad, mode="edge"), axis=ax)
            n = out.shape[ax]
            hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax)
            lo = np.take(c, np.arange(0, n), axis=ax)
            out = (hi - lo) / (2 * r + 1)
    return out
