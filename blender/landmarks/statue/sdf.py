"""Signed distance modeling in numpy, turned into meshes with the OpenVDB that ships inside Blender.

A shape is a function f(P) -> d: P is an (N, 3) array of points in meters, d is negative inside. Shapes are combined with
smooth unions and cuts, so anatomy and cloth blend the way clay does. `polygonize` samples only a thin band around the surface.

Frame everywhere: +X east, +Y north (the way both men face), +Z up. So a man's left hand is toward -X.
"""
import math

import numpy as np

F32 = np.float32


# ------------------------------------------------------------------------------------------------ small math
def vec(a):
    return np.asarray(a, np.float64)


def unit(a):
    a = vec(a)
    return a / np.linalg.norm(a)


def dot(P, a):
    return P[:, 0] * F32(a[0]) + P[:, 1] * F32(a[1]) + P[:, 2] * F32(a[2])


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def pchip(xs, ys, x):
    """Monotone cubic interpolation: passes through every station without overshooting."""
    xs, ys, x = vec(xs), vec(ys), vec(x)
    if len(xs) == 1:
        return np.full_like(x, ys[0])
    h = np.diff(xs)
    dl = np.diff(ys) / h
    m = np.zeros(len(xs))
    if len(xs) == 2:
        m[:] = dl[0]
    else:
        for i in range(1, len(xs) - 1):
            if dl[i - 1] * dl[i] > 0:
                w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
        for j, a, b in ((0, 0, 1), (-1, -1, -2)):
            s = ((2 * h[a] + h[b]) * dl[a] - h[a] * dl[b]) / (h[a] + h[b])
            if s * dl[a] <= 0:
                s = 0.0
            elif dl[a] * dl[b] <= 0 and abs(s) > 3 * abs(dl[a]):
                s = 3 * dl[a]
            m[j] = s
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    t = np.clip((x - xs[i]) / h[i], 0, 1)
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1])


class Table:
    """Smooth lookup of several columns along one parameter."""

    def __init__(self, xs, Y, n=512):
        xs, Y = vec(xs), vec(Y)
        self.x0, self.x1 = float(xs[0]), float(xs[-1])
        g = np.linspace(self.x0, self.x1, n)
        self.T = np.stack([pchip(xs, Y[:, c], g) for c in range(Y.shape[1])], 1).astype(F32)
        self.k = (n - 1) / (self.x1 - self.x0)
        self.n = n

    def __call__(self, x):
        t = np.clip((x - F32(self.x0)) * F32(self.k), 0, self.n - 1.001)
        i = t.astype(np.int32)
        w = (t - i)[:, None]
        return self.T[i] * (1 - w) + self.T[i + 1] * w


# ------------------------------------------------------------------------------------------------ combining
def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * h * k * (1 / 6.0)


def smax(a, b, k):
    return -smin(-a, -b, k)


def union(k, *ds):
    d = ds[0]
    for e in ds[1:]:
        d = smin(d, e, k)
    return d


def cut(a, b, k=0.0):
    """a without b."""
    return smax(a, -b, k)


# ------------------------------------------------------------------------------------------------ primitives
def sphere(P, c, r):
    return np.linalg.norm(P - _f(c), axis=1) - F32(r)


def _f(a):
    return np.asarray(a, F32)


def basis(ax=None, ay=None, az=None):
    """Right-handed axes from one or two directions (rows are the local x, y, z axes)."""
    if az is not None and ax is not None:
        z = unit(az); x = unit(vec(ax) - z * np.dot(ax, z)); y = np.cross(z, x)
    elif az is not None and ay is not None:
        z = unit(az); y = unit(vec(ay) - z * np.dot(ay, z)); x = np.cross(y, z)
    elif ax is not None and ay is not None:
        x = unit(ax); y = unit(vec(ay) - x * np.dot(ay, x)); z = np.cross(x, y)
    elif az is not None:
        z = unit(az); r = vec((1, 0, 0)) if abs(z[0]) < 0.8 else vec((0, 1, 0)); x = unit(np.cross(r, z)); y = np.cross(z, x)
    else:
        return np.eye(3)
    return np.stack([x, y, z])


def rot(axis, deg):
    """Rotation matrix about an axis."""
    a = unit(axis); t = math.radians(deg); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


def local(P, c, B):
    """World points into the frame with origin c and rows B as axes."""
    return (P - _f(c)) @ _f(B).T


def ellipsoid(P, c, r, B=None):
    Q = (P - _f(c)) if B is None else local(P, c, B)
    r = _f(r)
    k0 = np.linalg.norm(Q / r, axis=1)
    k1 = np.linalg.norm(Q / (r * r), axis=1)
    return np.where(k0 > 1e-4, k0 * (k0 - 1) / np.maximum(k1, 1e-6), -r.min())


def capsule(P, a, b, ra, rb=None):
    """Round cone from a to b."""
    rb = ra if rb is None else rb
    a_, b_ = _f(a), _f(b)
    ab = b_ - a_
    t = np.clip((P - a_) @ ab / F32(ab @ ab), 0, 1)
    return np.linalg.norm(P - a_ - t[:, None] * ab, axis=1) - (F32(ra) + F32(rb - ra) * t)


def flatcap(P, a, b, ra, rb, wide, ratio):
    """Round cone whose section is squashed: thickness across `wide` is ratio times the width along it."""
    a_, b_ = vec(a), vec(b)
    n = np.cross(unit(b_ - a_), unit(wide)); n = _f(unit(n))
    ab = _f(b_ - a_)
    Q = P - _f(a_)
    t = np.clip(Q @ ab / F32(ab @ ab), 0, 1)
    D = Q - t[:, None] * ab
    h = D @ n
    D = D + h[:, None] * n * F32(1 / ratio - 1)
    l = np.linalg.norm(D, axis=1)
    r = F32(ra) + F32(rb - ra) * t
    # scale back so distances stay close to meters on the flat side
    g = np.sqrt(np.maximum(1 + (F32(1 / ratio) ** 2 - 1) * (h * F32(1 / ratio) / np.maximum(l, 1e-6)) ** 2, 1e-6))
    return (l - r) / g


def polycap(P, pts, rs):
    """Smooth-jointed chain of round cones."""
    d = None
    for i in range(len(pts) - 1):
        e = capsule(P, pts[i], pts[i + 1], rs[i], rs[i + 1])
        d = e if d is None else np.minimum(d, e)
    return d


def box(P, c, half, B=None, r=0.0):
    Q = np.abs((P - _f(c)) if B is None else local(P, c, B)) - _f(half) + F32(r)
    return np.linalg.norm(np.maximum(Q, 0), axis=1) + np.minimum(Q.max(1), 0) - F32(r)


def plane(P, c, n):
    """Negative on the side opposite to n."""
    n = unit(n)
    return dot(P, n) - F32(np.dot(n, vec(c)))


def torus(P, c, axis, R, r, squash=1.0):
    B = basis(az=axis)
    Q = local(P, c, B)
    q = np.hypot(Q[:, 0], Q[:, 1]) - F32(R)
    return np.hypot(q, Q[:, 2] / F32(squash)) * F32(min(1, squash)) - F32(r) * F32(min(1, squash))


def segdist(P, pts):
    """Distance to a polyline, and the arc length (0..1) of the nearest point."""
    pts = _f(pts)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.r_[0, np.cumsum(seg)] / seg.sum()
    best = np.full(len(P), 1e9, F32); at = np.zeros(len(P), F32)
    for i in range(len(pts) - 1):
        ab = pts[i + 1] - pts[i]
        Q = P - pts[i]
        t = np.clip(Q @ ab / (ab @ ab), 0, 1)
        d = np.linalg.norm(Q - t[:, None] * ab, axis=1)
        m = d < best
        best = np.where(m, d, best)
        at = np.where(m, cum[i] + (cum[i + 1] - cum[i]) * t, at)
    return best.astype(F32), at.astype(F32)


def spline(pts, n=24):
    """Catmull-Rom through the points, as a polyline."""
    p = vec(pts)
    if len(p) < 3:
        return p
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, max(2, n // (len(p) - 1)), endpoint=False)[:, None]
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        out.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (-a + 3 * b - 3 * c + d) * t ** 3))
    out.append(p[-1:])
    return np.vstack(out)


# ------------------------------------------------------------------------------------------------ lofts
class Loft:
    """A tube described by its cross-sections: limbs, sleeves, trouser legs and torsos.

    Sections are planes across `axis` at heights s. Each row is (s, back, front, right, left, n): how far the section reaches
    along the front direction and along the left direction (left = axis x front), and the roundness n (2 ellipse, 3 boxier).
    bumps: (angle_deg, s, half width across, half height along, amount) in meters; angle 0 is front, 90 is left.
    folds: (((angle_deg, s), ...), width, amount) ridges (amount > 0) or creases (amount < 0) drawn on the skin.
    """

    def __init__(self, o, axis, front, rows, bumps=(), folds=(), cap=0.02, caps=(True, True)):
        self.o = vec(o)
        e3 = unit(axis); e1 = unit(vec(front) - e3 * np.dot(front, e3)); e2 = np.cross(e3, e1)
        self.B = np.stack([e1, e2, e3])
        R = vec(rows)
        s = R[:, 0]
        c1, c2 = (R[:, 1] + R[:, 2]) / 2, (R[:, 3] + R[:, 4]) / 2
        a, b = (R[:, 2] - R[:, 1]) / 2, (R[:, 4] - R[:, 3]) / 2
        self.T = Table(s, np.stack([c1, c2, a, b, R[:, 5]], 1))
        self.s0, self.s1 = float(s[0]), float(s[-1])
        self.bumps, self.folds, self.cap, self.caps = list(bumps), list(folds), cap, caps

    def coords(self, P):
        """(s, angle in radians, radius in the direction of the point, u, v)."""
        Q = local(P, self.o, self.B)
        s = Q[:, 2]
        t = self.T(s)
        u, v = Q[:, 0] - t[:, 0], Q[:, 1] - t[:, 1]
        return s, np.arctan2(v, u), np.hypot(u, v), u, v, t

    def __call__(self, P, caps=True):
        s, th, rho, u, v, t = self.coords(P)
        a, b, n = t[:, 2], t[:, 3], t[:, 4]
        x, y = np.abs(u) / a, np.abs(v) / b
        x, y = np.maximum(x, 1e-5), np.maximum(y, 1e-5)
        k = (x ** n + y ** n) ** (1 / n)
        g = k ** (1 - n) * np.sqrt((x ** (n - 1) / a) ** 2 + (y ** (n - 1) / b) ** 2)
        d = (k - 1) / np.maximum(g, 1e-3)
        if self.bumps or self.folds:
            r = np.maximum(rho / np.maximum(k, 1e-3), 0.02)  # skin radius in this direction
            fade = np.exp(-np.maximum(np.abs(d) - 0.03, 0) / 0.05)
            add = np.zeros_like(d)
            for ang, s0, wa, ws, amt in self.bumps:
                da = np.angle(np.exp(1j * (th - math.radians(ang)))).astype(F32) * r
                add += F32(amt) * np.exp(-(da / F32(wa)) ** 2 - ((s - F32(s0)) / F32(ws)) ** 2)
            for pts, w, amt in self.folds:
                add += self._fold(s, th, r, pts, w, amt)
            d = d - add * fade
        for on, e in ((self.caps[0], self.s0 - s), (self.caps[1], s - self.s1)):
            if on and caps:
                d = smax(d, e, self.cap)
        return d

    @staticmethod
    def _fold(s, th, r, pts, w, amt):
        best = np.full(len(s), 1e9, F32); at = np.zeros(len(s), F32)
        n = len(pts) - 1
        for i in range(n):
            (a0, s0), (a1, s1) = pts[i], pts[i + 1]
            a0, a1 = math.radians(a0), math.radians(a1)
            # unroll around the segment
            d0 = np.angle(np.exp(1j * (th - a0))).astype(F32) * r
            ex, ey = np.float32((a1 - a0)) * r, F32(s1 - s0)
            l2 = np.maximum(ex * ex + ey * ey, 1e-8)
            q = np.clip((d0 * ex + (s - F32(s0)) * ey) / l2, 0, 1)
            d = np.hypot(d0 - q * ex, (s - F32(s0)) - q * ey)
            m = d < best
            best = np.where(m, d, best); at = np.where(m, (i + q) / n, at)
        taper = np.sin(np.clip(at, 0.04, 0.96) * math.pi) ** 0.6
        return F32(amt) * taper * np.exp(-(best / F32(w)) ** 2)


def vloft(rows, **kw):
    """Upright loft from plain measurements: rows of (z, x_min, x_max, y_min, y_max, n)."""
    return Loft((0, 0, 0), (0, 0, 1), (0, 1, 0), [(z, y0, y1, -x1, -x0, n) for z, x0, x1, y0, y1, n in rows], **kw)


def noise(P, scale, seed=0):
    """Smooth pseudo-random field in about -1..1, from a few tilted waves (no lookup tables, always the same)."""
    rng = np.random.default_rng(1000 + seed)
    out = np.zeros(len(P), F32)
    for i in range(6):
        k = rng.normal(size=3); k *= (2 * math.pi / scale) * rng.uniform(0.7, 1.5) / np.linalg.norm(k)
        out += np.sin(dot(P, k) + F32(rng.uniform(0, 6.28)) + 1.3 * np.sin(dot(P, np.roll(k, 1)) * 0.6 + F32(rng.uniform(0, 6.28))))
    return out / 3.2


# ------------------------------------------------------------------------------------------------ surfaces
def chunks(f, P, n=400_000):
    """Evaluate f over many points without a memory spike."""
    if len(P) <= n:
        return f(P).astype(F32)
    return np.concatenate([f(P[i:i + n]).astype(F32) for i in range(0, len(P), n)])


def gradient(f, P, e=0.002):
    """Unit outward normals of the field at the points."""
    k = _f([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]])
    g = sum(k[i] * chunks(f, P + k[i] * F32(e))[:, None] for i in range(4))
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def polygonize(f, lo, hi, h, block=8, safety=1.7):
    """Surface f = 0 inside the box lo..hi at grid size h: (vertices, triangles), outward facing."""
    import openvdb as vdb
    lo, hi = vec(lo) - 2 * h, vec(hi) + 2 * h
    nb = np.maximum(np.ceil((hi - lo) / (h * block)).astype(int), 1)
    n = nb * block
    ci = np.stack(np.meshgrid(*[np.arange(k) for k in nb], indexing="ij"), -1).reshape(-1, 3)
    centers = (lo + (ci * block + (block - 1) / 2) * h).astype(F32)
    dc = chunks(f, centers)
    reach = h * block * math.sqrt(3) / 2 * safety + h
    act = np.nonzero(np.abs(dc) < reach)[0]
    big = F32(h * 4)
    grid = np.empty(tuple(n), F32)
    # far blocks: only their sign matters
    sg = np.where(dc < 0, -big, big).reshape(nb)
    grid[...] = np.repeat(np.repeat(np.repeat(sg, block, 0), block, 1), block, 2)
    off = np.stack(np.meshgrid(*[np.arange(block)] * 3, indexing="ij"), -1).reshape(-1, 3)
    per = max(1, 400_000 // block ** 3)
    for i in range(0, len(act), per):
        a = act[i:i + per]
        P = (lo + (ci[a][:, None, :] * block + off[None]) * h).reshape(-1, 3).astype(F32)
        d = np.clip(f(P).astype(F32), -big, big).reshape(len(a), block, block, block)
        for j, c in enumerate(ci[a]):
            x, y, z = c * block
            grid[x:x + block, y:y + block, z:z + block] = d[j]
    g = vdb.FloatGrid(float(big))
    g.copyFromArray(grid)
    g.gridClass = vdb.GridClass.LEVEL_SET
    pts, quads = g.convertToQuads(isovalue=0.0)
    if len(pts) == 0:
        raise ValueError("empty surface")
    V = lo + np.asarray(pts, np.float64) * h
    Q = np.asarray(quads, np.int64)
    T = np.vstack([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    # one Newton step puts the vertices on the true surface
    P = V.astype(F32)
    nrm = gradient(f, P, h * 0.5)
    d = chunks(f, P)
    e = h * 0.5
    slope = (chunks(f, P + nrm * F32(e)) - chunks(f, P - nrm * F32(e))) / F32(2 * e)
    V = V - (np.clip(d / np.maximum(slope, 0.3), -h, h)[:, None] * nrm)
    # winding: make the faces look outward
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    if np.einsum("ij,ij->i", np.cross(b - a, c - a), nrm[T[:, 0]]).mean() < 0:
        T = T[:, ::-1]
    return V, T
