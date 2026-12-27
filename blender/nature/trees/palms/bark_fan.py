"""Bark of a fan palm's trimmed trunk: gray brown, fine upright cracks, and faint rings where the leaves once sat.
Drawn from noise that repeats without a seam. One picture is 1.1 m around and 2.2 m along."""
import numpy as np

from bark_plane import LONG, N, WIDE, blur
from treegen.core import linear_to_srgb, rng, smooth, srgb_to_linear


def noise(key, across, along):
    """Noise with grains of this size in meters, mean 0, deviation 1, no seams."""
    r = rng("fan bark", key)
    fx, fy = np.abs(np.fft.rfftfreq(N, WIDE / N))[None], np.fft.fftfreq(N, LONG / N)[:, None]
    f = np.hypot(fx * across, fy * along)
    keep = np.exp(-((f - 0.5) / 0.32) ** 2)
    keep[0, 0] = 0
    z = np.fft.irfft2(np.fft.rfft2(r.normal(size=(N, N))) * keep, s=(N, N))
    return z / z.std()


def paint():
    lin = lambda *c: srgb_to_linear(np.array(c) / 255)
    y = np.arange(N)[:, None] / N
    wob = 0.0035 * noise("wob", 0.30, 0.10) + 0.0012 * noise("wob2", 0.06, 0.03)
    # rings: 24 to a picture, never quite level, most of them faint
    ring = 0.5 + 0.5 * np.cos(2 * np.pi * (y + wob) * 24)
    groove = smooth(0.86, 1.0, ring) * smooth(-0.2, 1.6, noise("faint", 0.30, 0.16))
    # cracks: fine, long, in loose groups
    c1 = smooth(1.7, 2.7, noise("crack", 0.011, 0.55) + 0.55 * noise("group", 0.16, 0.6))
    c2 = smooth(1.7, 2.9, noise("crack2", 0.006, 0.20))
    grain = 0.6 * noise("grain", 0.004, 0.012) + 0.8 * noise("fiber", 0.004, 0.09)
    height = -0.0024 * c1 - 0.0010 * c2 - 0.0010 * groove + 0.00020 * grain + 0.0012 * noise("lump", 0.12, 0.10)
    cavity = np.clip(1 - 0.62 * c1 - 0.34 * c2 - 0.22 * groove, 0.2, 1)
    color = lin(90, 79, 69) * (1 + 0.09 * noise("tone", 0.25, 0.6)[..., None])
    color = color + (lin(112, 105, 95) - color) * smooth(0.0, 1.8, noise("gray", 0.13, 0.30))[..., None] * 0.4
    color = color + (lin(70, 54, 43) - color) * smooth(0.5, 1.9, noise("rust", 0.18, 0.14))[..., None] * 0.35
    color = color * (1 + 0.075 * grain[..., None]) * (0.35 + 0.65 * cavity)[..., None]
    px, py = WIDE / N, LONG / N
    gx = blur((np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * px), 0.0006)
    gy = blur((np.roll(height, 1, 0) - np.roll(height, -1, 0)) / (2 * py), 0.0008)
    k = 1 / np.sqrt(1 + gx**2 + gy**2)
    return np.dstack([linear_to_srgb(np.clip(color, 0.004, 0.85)), cavity]), np.dstack([-gx * k, -gy * k, np.clip(0.80 + 0.04 * grain, 0.5, 0.98), cavity])
