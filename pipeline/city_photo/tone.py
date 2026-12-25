"""From photo pixels to surface colors.

The photos are shot in plain sun and stored as sRGB. Lit concrete is the one surface that is everywhere, flat and well
known, so each year gets three gains (red, green, blue) that turn its lit concrete into our concrete
(src/nature/ground/surfaces.ts, 0.34 / 0.33 / 0.30 linear). A gain, not a curve: darker surfaces keep their own value.

The gains are measured on campus and hold for the whole flight of a year, so another area uses them as they are.
"""
import numpy as np

CONCRETE = np.array([0.34, 0.33, 0.30])
# Lit concrete walks on campus in linear light, middle of the upper peak of their brightness (measure() below).
LIT = {2026: (0.3548, 0.3389, 0.2902), 2025: (0.5, 0.48, 0.42), 2024: (0.48, 0.47, 0.42), 2022: (0.7, 0.68, 0.62)}


def to_linear(v):
    """sRGB 0..255 (any array) to linear 0..1."""
    v = np.asarray(v, np.float32) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def to_srgb(v):
    """Linear 0..1 to sRGB 0..255, float."""
    v = np.clip(np.asarray(v, np.float32), 0, 1)
    return 255 * np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)


def gain(year):
    return CONCRETE / np.array(LIT.get(year, LIT[2026]))


def peak(lum, lo, bins=48):
    """Brightness of the highest peak of a histogram above `lo` (0..255 values), and the share of values near it."""
    v = lum[lum >= lo]
    if v.size < 20:
        return None, 0.0
    h, e = np.histogram(v, bins, (0, 256))
    h = np.convolve(h, (1, 2, 3, 2, 1), "same")
    p = (e[h.argmax()] + e[h.argmax() + 1]) / 2
    return float(p), float((np.abs(v - p) < 14).mean())
