"""The skin of a car as a few large, calm surfaces that meet in fillets, the way a car body is designed.

A car is a function: field(u, y, z) is negative inside and positive outside. Sides, hood and roof, nose and tail are each
one smooth function; where two of them meet, a rounded maximum makes the fillet. Its curvature starts from zero, so
reflections run through without a kink. Points and normals are taken from the function itself, never from the triangles,
so nothing can get lumpy, whatever the mesh looks like.
Axes: u back from the front bumper, y to the side, z up; meters. Plain numpy: runs in Blender and outside of it.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from curves import beziers, points  # noqa: E402


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


class Line:
    """A smooth function of one variable, with two continuous derivatives. `nodes`: (x, value) with straight stretches
    between, or path nodes (x, value, r, bow) as in curves.py. `soft`: how far corners are rounded, in x."""

    def __init__(self, nodes, soft=0.12, n=512):
        nodes = [tuple(p) for p in nodes]
        p = points(beziers(nodes), 40) if any(len(q) > 2 for q in nodes) else np.array(nodes, float)
        x0, x1 = p[0, 0], p[-1, 0]
        pad = max(3.2 * soft, (x1 - x0) * 0.02)
        self.x0, self.dx = x0 - pad, (x1 - x0 + 2 * pad) / (n - 1)
        x = self.x0 + self.dx * np.arange(n)
        v = np.interp(x, p[:, 0], p[:, 1])
        s0, s1 = (p[1, 1] - p[0, 1]) / (p[1, 0] - p[0, 0]), (p[-1, 1] - p[-2, 1]) / (p[-1, 0] - p[-2, 0])
        v = np.where(x < x0, p[0, 1] + s0 * (x - x0), np.where(x > x1, p[-1, 1] + s1 * (x - x1), v))
        if soft > 0:
            m = max(1, int(3 * soft / self.dx))
            k = np.exp(-0.5 * (np.arange(-m, m + 1) * self.dx / soft) ** 2)
            left, right = v[0] - (v[1] - v[0]) * np.arange(m, 0, -1), v[-1] + (v[-1] - v[-2]) * np.arange(1, m + 1)
            v = np.convolve(np.concatenate([left, v, right]), k / k.sum(), "valid")
        self.v, self.n = v, n

    def __call__(self, x):
        t = np.clip((np.asarray(x, float) - self.x0) / self.dx, 1, self.n - 3 - 1e-9)
        far = (np.asarray(x, float) - self.x0) / self.dx - t
        i = t.astype(int)
        f = t - i
        a, b, c, d = self.v[i - 1], self.v[i], self.v[i + 1], self.v[i + 2]
        g = 1 - f
        out = (g * g * g * a + (3 * f * f * f - 6 * f * f + 4) * b + (3 * g * g * g - 6 * g * g + 4) * c + f * f * f * d) / 6
        return out + far * (c - b)


P = 2.6


def both(a, b, r):
    """Rounded maximum: inside of both. `r`: about the radius of the fillet."""
    r = np.maximum(r, 1e-4)
    x, y = np.maximum(a + r, 0), np.maximum(b + r, 0)
    m = np.maximum(x, y) + 1e-12
    round_ = m * ((x / m) ** P + (y / m) ** P) ** (1 / P) - r
    return np.where((a > -r) & (b > -r), round_, np.maximum(a, b))


def either(a, b, r):
    return -both(-a, -b, r)


def less(a, b, r):
    """Rounded minimum of two heights: the same wherever they are, and exact away from where they cross."""
    return 0.5 * (a + b) - 0.5 * np.sqrt((a - b) ** 2 + r * r)


def more(a, b, r):
    return -less(-a, -b, r)


def ramp(x, r):
    """0 below 0, x above, with a rounded bend."""
    return 0.5 * (x + np.sqrt(x * x + r * r))


def bump(x, w):
    """1 at 0, falling to 0 at +-w with two continuous derivatives."""
    t = np.clip(np.abs(x) / w, 0, 1)
    return (1 - t * t) ** 3


class Skin:
    """Turns a field into meshes: points on the surface along rays from a spine, and exact normals."""

    def __init__(self, field, length, spine=(0.75, 0.42, 0.95, 0.42)):
        self.field, self.L = field, length
        self.a, self.h, self.b, self.h1 = spine[0], spine[1], length - spine[2], spine[3]     # the spine: from (a, h) to (b, h1)

    def rays(self, s, th):
        """s: along the car, below 0 around the nose to -90, above 1 around the tail to 91 (degrees). th: -90 down .. 90 up."""
        th = np.radians(th)
        u = self.a + np.clip(s, 0, 1) * (self.b - self.a)
        ph = np.radians(np.where(s < 0, s, np.where(s > 1, s - 1, 0)))
        o = np.stack([u, np.zeros_like(u), self.h + np.clip(s, 0, 1) * (self.h1 - self.h)], -1)
        d = np.stack([np.sin(ph), np.cos(ph) * np.cos(th), np.cos(ph) * np.sin(th)], -1)
        return o, d

    def hit(self, o, d, far=1.6, steps=72, field=None):
        f = field or self.field
        t = np.linspace(0, far, steps)
        lo, hi = np.zeros(o.shape[:-1]), np.full(o.shape[:-1], far)
        done = np.zeros(o.shape[:-1], bool)
        prev = 0.0
        for k in t[1:]:
            q = o + d * k
            out = f(q[..., 0], q[..., 1], q[..., 2]) > 0
            new = out & ~done
            lo[new], hi[new] = prev, k
            done |= out
            prev = k
        for _ in range(26):
            m = (lo + hi) / 2
            q = o + d * m[..., None]
            out = f(q[..., 0], q[..., 1], q[..., 2]) > 0
            hi, lo = np.where(out, m, hi), np.where(out, lo, m)
        return o + d * ((lo + hi) / 2)[..., None]

    def normal(self, p, e=4e-4, field=None):
        f = field or self.field
        g = []
        for k in range(3):
            q, r = p.copy(), p.copy()
            q[..., k] += e
            r[..., k] -= e
            g.append(f(q[..., 0], np.abs(q[..., 1]), q[..., 2]) - f(r[..., 0], np.abs(r[..., 1]), r[..., 2]))
        n = np.stack(g, -1)
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)

    def snap(self, p, field=None, reach=0.05):
        """Moves points along their normal onto the surface."""
        f = field or self.field
        p = p.copy()
        e = 4e-4
        for _ in range(8):
            v = f(p[..., 0], np.abs(p[..., 1]), p[..., 2])
            g = np.stack([(f(*(np.abs(q) if j == 1 else q for j, q in enumerate(np.moveaxis(p + e * np.eye(3)[k], -1, 0)))) - v) / e for k in range(3)], -1)
            step = -v[..., None] * g / np.maximum((g * g).sum(-1, keepdims=True), 1e-6)
            size = np.linalg.norm(step, axis=-1, keepdims=True)
            p += step * np.minimum(1, 0.5 * reach / np.maximum(size, 1e-9))
        return p


def spread(p, n, axis, bend):
    """Lengths between neighbours, longer where the normal turns: evens out a grid and gathers it in tight fillets."""
    d = np.linalg.norm(np.diff(p, axis=axis), axis=-1) + bend * np.linalg.norm(np.diff(n, axis=axis), axis=-1)
    return np.maximum(d, 1e-6)


def even(skin, n_side=430, n_end=90, n_up=190, bend=0.10):
    """A dense grid over half the car: rows from nose to tail, columns from below to the top. Returns points, normals
    and the ray angles (s, th) of every point."""
    s = np.concatenate([np.linspace(-90, 0, n_end, endpoint=False), np.linspace(0, 1, n_side), 1 + np.linspace(0, 90, n_end + 1)[1:]])
    t = np.linspace(-90, 90, n_up * 2)
    S, T = np.meshgrid(s, t, indexing="ij")
    p = skin.hit(*skin.rays(S, T))
    n = skin.normal(p)
    # rows: where the surface turns from nose to tail, whatever the height
    d = np.sort(spread(p, n, 0, bend), axis=1)[:, -(n_up // 8):].mean(1)
    c = np.concatenate([[0], np.cumsum(d + 0.3 * d.mean())])
    s = np.interp(np.linspace(0, c[-1], len(s)), c, s)
    S, T = np.meshgrid(s, t, indexing="ij")
    p = skin.hit(*skin.rays(S, T))
    d = spread(p, skin.normal(p), 1, bend)
    d += 0.15 * d.mean(1, keepdims=True)
    for _ in range(6):                                                         # neighbours agree, so rows stay smooth
        d[1:-1] = 0.25 * d[:-2] + 0.5 * d[1:-1] + 0.25 * d[2:]
    c = np.concatenate([np.zeros((len(s), 1)), np.cumsum(d, 1)], 1)
    c /= c[:, -1:]
    T = np.stack([np.interp(np.linspace(0, 1, n_up), c[i], t) for i in range(len(s))])
    S = np.repeat(s[:, None], n_up, 1)
    p = skin.hit(*skin.rays(S, T))
    p[:, 0, 1] = p[:, -1, 1] = 0
    return p, skin.normal(p), S, T
