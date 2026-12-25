"""What the surface looks like at a point: mosaic areas cut from each other, bronze, concrete.

A suit is a base mosaic plus areas laid over it (stripes, numbers, ribbon...). Each area knows its signed distance on the
surface, so grout appears by itself along every border.
"""
import numpy as np

import mosaic as mo
import sdf as S
from bake import hexlin
from mosaic import F32, wave

BIG = F32(1e3)


class Area:
    """Base class. sd(P, N): negative inside. shade(P, N, edge): color, roughness, normal, tile coverage."""
    lo, hi = None, None
    metal = 0.0

    def inside_box(self, P):
        if self.lo is None:
            return np.ones(len(P), bool)
        return ((P >= F32(self.lo)) & (P <= F32(self.hi))).all(1)


class SideStripe(Area):
    """White, red, white down the outer seam of a trouser leg."""

    def __init__(self, side, path, z0, z1, width=0.066, red=0.034, piece=0.108, cuff=None, seed=0):
        z, y = zip(*path)
        self.side, self.z, self.y = side, np.array(z), np.array(y)
        self.w, self.red, self.piece, self.z0, self.z1, self.cuff, self.seed = width / 2, red / 2, piece, z0, z1, cuff, seed

    def sd(self, P, N):
        yc = np.interp(P[:, 2], self.z, self.y).astype(F32)
        d = np.abs(P[:, 1] - yc) - F32(self.w)
        d = np.maximum(d, np.maximum(F32(self.z0) - P[:, 2], P[:, 2] - F32(self.z1)))
        # outer seam only: the inside of the other leg faces the same way
        return np.where((N[:, 0] * self.side > 0.15) & (P[:, 0] * self.side > 0.15), d, BIG)

    def shade(self, P, N, edge):
        yc = np.interp(P[:, 2], self.z, self.y).astype(F32)
        a = P[:, 1] - yc
        i, e, mid = mo.rows(P[:, 2], a, self.piece, seed=self.seed)
        k = (np.clip((np.abs(a) - F32(self.red)) / 0.0032 + 0.5, 0, 1))[:, None]
        red = mo.RED[None] * (0.86 + 0.24 * mo.hash01(i, 3))[:, None]
        if self.cuff is not None:  # below the turn-up only the two white lines go on
            red = np.where((P[:, 2] < self.cuff)[:, None], hexlin("1a2658")[None], red)
        col = mo.WHITE[None] * k + red * (1 - k)
        s = np.stack([np.zeros_like(a), a, P[:, 2] - mid], 1)
        return mo.finish(col, 0.12 + 0.08 * mo.hash01(i, 5), tilt(N, i, 1.2), N, P, np.minimum(e, edge), S_unit(s), 0.0036, 0.006, i)


def S_unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)


def tilt(N, ident, deg):
    """Tip each numbered piece by its own small angle."""
    t = np.stack([mo.hash01(ident, 11), mo.hash01(ident, 12), mo.hash01(ident, 13)], 1) * 2 - 1
    return S_unit(N + t * F32(np.radians(deg)))


def contours(V, T, z):
    """Closed loops where the mesh crosses the height z: list of (points, outward normals)."""
    s = V[:, 2] > z
    k = np.nonzero(s[T].any(1) & ~s[T].all(1))[0]
    nxt, pos, nor = {}, {}, {}
    for f in k:
        t = T[f]
        n = np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])
        ends = []
        for i in range(3):
            a, b = int(t[i]), int(t[(i + 1) % 3])
            if s[a] != s[b]:
                e = (min(a, b), max(a, b))
                w = (z - V[a, 2]) / (V[b, 2] - V[a, 2])
                pos[e] = V[a] + (V[b] - V[a]) * w
                nor[e] = nor.get(e, 0) + n
                ends.append((bool(s[a]), e))
        ends.sort(key=lambda q: q[0])  # going down first, so every loop runs the same way
        nxt[ends[0][1]] = ends[1][1]
    out = []
    while nxt:
        a, b = nxt.popitem()
        loop = [a]
        while b in nxt:
            loop.append(b)
            b = nxt.pop(b)
        p, n = np.array([pos[e] for e in loop]), np.array([nor[e] for e in loop])
        out.append((p, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)))
    return out


class Honeycomb:
    """Plan for six-sided tiles in level courses, every other course shifted by half a tile, starting at the side stripes."""

    def __init__(self, rows, width, stripes, hidden):
        self.rows, self.width, self.stripes, self.hidden = rows, width, stripes, hidden

    def __call__(self, V, T):
        S, SN = [], []
        for r, z in enumerate(self.rows):
            for p, n in contours(V, T, z + 1.3e-5):
                if len(p) < 12 or np.median(self.hidden(p.astype(F32))) < -0.010:
                    continue
                L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))]
                if L[-1] < 0.25:
                    continue
                stops = []
                for a in self.stripes:
                    y = np.interp(z, a.z, a.y)
                    q = np.nonzero((n[:, 0] * a.side > 0.15) & (p[:, 0] * a.side > 0.15))[0]
                    if len(q):
                        i = q[np.abs(p[q, 1] - y).argmin()]
                        if abs(p[i, 1] - y) < 0.02:
                            stops.append((L[i], a.w))
                stops.sort()
                spans = [(u + wu, v - wv) for (u, wu), (v, wv) in zip(stops, stops[1:] + ([(stops[0][0] + L[-1], stops[0][1])] if stops else []))] or [(0.0, L[-1])]
                for u, v in spans:
                    k = max(1, int(round((v - u) / self.width)))
                    at = u + (v - u) * (np.arange(k) + 0.5) / k if r % 2 == 0 else u + (v - u) * np.clip(np.arange(k + 1), 0.22, k - 0.22) / k
                    q = at % L[-1]
                    P2, N2 = np.vstack([p, p[:1]]), np.vstack([n, n[:1]])
                    S.append(np.stack([np.interp(q, L, P2[:, j]) for j in range(3)], 1))
                    SN.append(np.stack([np.interp(q, L, N2[:, j]) for j in range(3)], 1))
        S, SN = np.vstack(S), np.vstack(SN)
        return S, SN / np.maximum(np.linalg.norm(SN, axis=1, keepdims=True), 1e-9)


class Suit:
    """Base mosaic with areas over it (first in the list wins)."""

    def __init__(self, base, areas=()):
        self.base, self.areas = base, list(areas)

    def split(self, P, N):
        """Which area every point belongs to (-1 = base) and how far it is from that area's border."""
        rid = np.full(len(P), -1, np.int16)
        e = np.full(len(P), BIG, F32)
        for k, a in enumerate(self.areas):
            m = (rid < 0) & a.inside_box(P)
            i = np.nonzero(m)[0]
            if not len(i):
                continue
            d = a.sd(P[i], N[i]).astype(F32)
            e[i] = np.minimum(e[i], np.abs(d))
            rid[i[d < 0]] = k
        return rid, e

    def plant(self, V, T, seed=0, density=60):
        """Lay the base tiles on this surface (high or low resolution, it only samples it)."""
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        cr = np.cross(b - a, c - a)
        ar = np.linalg.norm(cr, axis=1) / 2
        rng = np.random.default_rng(77 + seed)
        n = int(ar.sum() / (0.866 * self.base.spacing ** 2) * density)
        t = rng.choice(len(T), n, p=ar / ar.sum())
        r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
        P = ((1 - r1)[:, None] * a[t] + (r1 * (1 - r2))[:, None] * b[t] + (r1 * r2)[:, None] * c[t]).astype(F32)
        N = (cr[t] / np.maximum(np.linalg.norm(cr[t], axis=1, keepdims=True), 1e-12)).astype(F32)
        rid, e = self.split(P, N)
        m = rid < 0
        self.base.plant(P[m], N[m], ar.sum() * m.mean(), seed, self.base.layout(V, T) if self.base.layout else None)

    def bind(self, V, T, first):
        """Prepare the lookup for a mesh whose triangles start at index `first` in the merged model."""
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        n = np.cross(b - a, c - a)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        self.base.candidates((a + b + c) / 3, n)
        self.first = first

    def shade(self, tri, P, N):
        rid, e = self.split(P, N)
        n = len(P)
        col, rough, nrm, metal = np.empty((n, 3), F32), np.empty(n, F32), np.empty((n, 3), F32), np.zeros(n, F32)
        m = np.nonzero(rid < 0)[0]
        if len(m):
            c, r, q, _ = self.base.shade(P[m], N[m], self.base.cand[tri[m] - self.first], e[m])
            col[m], rough[m], nrm[m] = c, r, q
        for k, a in enumerate(self.areas):
            m = np.nonzero(rid == k)[0]
            if len(m):
                c, r, q, t = a.shade(P[m], N[m], e[m])
                col[m], rough[m], nrm[m], metal[m] = c, r, q, a.metal * t
        return col, rough, metal, nrm

    def facet(self, V, N, amount=0.8, limit=0.010):
        """Press the surface toward the flat faces of its tiles, so silhouettes and reflections break up like the real thing."""
        rid, e = self.split(V.astype(F32), N.astype(F32))
        m = np.nonzero(rid < 0)[0]
        out = V.copy()
        for i in range(0, len(m), 20000):
            k = m[i:i + 20000]
            own = mo.Zone._assign(V[k], N[k], self.base.S, self.base.SN)
            h = ((V[k] - self.base.face[own]) * self.base.N[own]).sum(1)
            out[k] -= self.base.N[own] * np.clip(h * amount, -limit, limit)[:, None]
        return out


class Bronze:
    """Dark patinated bronze with the tool marks of the clay it was cast from."""

    def __init__(self, field, eps=0.0022, tint="4a4038", rough=0.36, marks=1.0, metal=0.85, detail=None):
        self.f, self.eps, self.tint, self.rough, self.marks, self.metal, self.detail = field, eps, hexlin(tint), rough, marks, metal, detail

    def plant(self, V, T, seed=0):
        pass

    def bind(self, V, T, first):
        pass

    def shade(self, tri, P, N):
        n = S.gradient(self.f, P, self.eps)
        n = np.where(((n * N).sum(1) > 0.2)[:, None], n, N)
        m = self.marks
        b = 0.055 * m * np.stack([wave(P, 0.030, 21), wave(P, 0.034, 22), wave(P, 0.027, 23)], 1) + 0.045 * m * np.stack([wave(P, 0.010, 24), wave(P, 0.012, 25), wave(P, 0.011, 26)], 1)
        n = S_unit(n + b)
        patch = 1 + 0.16 * wave(P, 0.16, 27) + 0.10 * wave(P, 0.035, 28)
        col = self.tint[None] * patch[:, None] * (1 + 0.05 * np.stack([wave(P, 0.2, 29), 0 * P[:, 0], -wave(P, 0.2, 29)], 1))
        r = self.rough + 0.06 * wave(P, 0.05, 30) + 0.03 * wave(P, 0.012, 31)
        me = np.full(len(P), self.metal, F32)
        if self.detail is not None:
            col, r, me, n = self.detail(P, N, col, r, me, n)
        return col, np.clip(r, 0.12, 0.9), me, n
