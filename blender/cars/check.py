"""How far the built surfaces are from the approved outlines, in mm: side view, front and rear view. Plain Python.

    python blender/cars/check.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupe  # noqa: E402
from curves import height_at  # noqa: E402
from surface import even  # noqa: E402


def off(p, line):
    """Distance of points to a polyline."""
    a, b = line[:-1], line[1:]
    d = b - a
    t = np.clip(((p[:, None] - a) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-12), 0, 1)
    return np.sqrt((((a + t[..., None] * d) - p[:, None]) ** 2).sum(-1).min(1))


def outlines(P):
    b = coupe.B
    u, y, z = (P[..., k].ravel() for k in range(3))
    out = {}
    us = np.arange(0.02, b.L - 0.02, 0.02)
    top = np.array([z[np.abs(u - k) < 0.013].max() for k in us])
    out["roof and hood line"] = (us, top, off(np.stack([us, top], -1), b.upper_pts))
    zs = np.arange(0.18, 0.98, 0.02)
    for name, pick in (("nose", np.min), ("tail", np.max)):
        half = u < 1 if name == "nose" else u > 3.5
        e = np.array([pick(u[half & (np.abs(z - k) < 0.006)]) if (half & (np.abs(z - k) < 0.006)).any() else np.nan for k in zs])
        k = ~np.isnan(e) & ((e < 0.5) if name == "nose" else (e > 4.1))
        out[name] = (zs[k], e[k], off(np.stack([e[k], zs[k]], -1), b.loop_pts))
    for rear in (0, 1):
        z0, h0 = b.end_outline(rear)
        zs2 = np.arange(0.16, 1.28, 0.02)
        half = (u >= b.axles[0] + b.wb / 2) == bool(rear)
        half |= z > 0.93
        e = np.array([y[half & (np.abs(z - k) < 0.008)].max() for k in zs2])
        face = b.W / 2 - 0.012 - (0 if rear else 0.040)                            # below, the tire is what you see
        low = z0 < 2 * b.tires[rear] / 2 * 1.6
        h0 = np.where(low & (z0 < 0.6), np.maximum(h0, face), h0)
        e = np.where(zs2 < 0.6, np.maximum(e, face), e)
        out["rear view" if rear else "front view"] = (zs2, e, off(np.stack([e, zs2], -1), np.stack([h0, z0], -1)))
    return out


if __name__ == "__main__":
    P = even(coupe.SKIN, 260, 60, 130)[0]
    print("length %.3f..%.3f, width %.3f, height %.3f" % (P[..., 0].min(), P[..., 0].max(), 2 * P[..., 1].max(), P[..., 2].max()))
    for k, (at, v, d) in outlines(P).items():
        i = np.argsort(-d)[:4]
        print("%-20s mean %4.1f mm, worst %s" % (k, 1000 * d.mean(), ", ".join("%.1f mm at %.2f (%.3f)" % (1000 * d[j], at[j], v[j]) for j in i)))
