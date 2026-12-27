"""How far the built surfaces are from the approved outlines, in mm: side view, front and rear view. Plain Python.

    python blender/cars/check.py crossover
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fleet  # noqa: E402
from curves import height_at  # noqa: E402
from surface import even  # noqa: E402


def off(p, line):
    """Distance of points to a polyline."""
    a, b = line[:-1], line[1:]
    d = b - a
    t = np.clip(((p[:, None] - a) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-12), 0, 1)
    return np.sqrt((((a + t[..., None] * d) - p[:, None]) ** 2).sum(-1).min(1))


def outlines(car, P):
    b, L, H = car.B, car.B.body_len, car.B.c.get("roof_z", car.H)
    belt = float(height_at(b.belt_pts, [b.belt_pts[:, 0].mean()])[0])
    u, y, z = (P[..., k].ravel() for k in range(3))
    out = {}
    us = np.arange(0.02, L - 0.02, 0.02)
    top = np.array([z[np.abs(u - k) < 0.02].max() for k in us])
    out["roof and hood line"] = (us, top, off(np.stack([us, top], -1), b.upper_pts))
    zs = np.arange(b.upper_pts[0, 1] + 0.02, belt, 0.02)
    for name, pick in (("nose", np.min), ("tail", np.max)):
        half = u < 1 if name == "nose" else u > L - 0.8
        e = np.array([pick(u[half & (np.abs(z - k) < 0.006)]) if (half & (np.abs(z - k) < 0.006)).any() else np.nan for k in zs])
        k = ~np.isnan(e) & ((e < 0.5) if name == "nose" else (e > L - 0.25))
        out[name] = (zs[k], e[k], off(np.stack([e[k], zs[k]], -1), b.loop_pts))
    for rear in (0, 1):
        z0, h0 = b.end_outline(rear)
        zs2 = np.arange(z0[0] + 0.04, H - 0.03, 0.02)
        half = (u >= b.axles[0] + b.wb / 2) == bool(rear)
        half |= z > belt + 0.02
        e = np.array([y[half & (np.abs(z - k) < 0.008)].max() for k in zs2])
        r = b.tires[rear] / 2
        face = b.W / 2 - 0.012 - (0 if rear else 0.040)                            # below, the tire is what you see
        h0 = np.where(z0 < 1.8 * r, np.maximum(h0, face), h0)
        e = np.where(zs2 < 1.8 * r, np.maximum(e, face), e)
        out["rear view" if rear else "front view"] = (zs2, e, off(np.stack([e, zs2], -1), np.stack([h0, z0], -1)))
    return out


if __name__ == "__main__":
    for name in sys.argv[1:] or ["coupe"]:
        car = fleet.load(name)
        P = even(car.SKIN, int(60 * car.L), 60, 130)[0]
        print("%s: length %.3f..%.3f, width %.3f of %.3f, height %.3f of %.3f, track %.3f %.3f" % (name, P[..., 0].min(), P[..., 0].max(), 2 * P[..., 1].max(), car.W, P[..., 2].max(), car.H, *car.track()))
        for k, (at, v, d) in outlines(car, P).items():
            i = np.argsort(-d)[:4]
            print("  %-20s mean %4.1f mm, worst %s" % (k, 1000 * d.mean(), ", ".join("%.1f mm at %.2f (%.3f)" % (1000 * d[j], at[j], v[j]) for j in i)))
