"""Hipped metal roofs for the Campus Village kit.

A roof is the upper envelope of hipped rectangles that share an eave height: `Hips([Rect, ...])`. Bays with their own
cross hip, L-shaped bars and notched eaves all come out of the same few lines, as convex pieces without overlaps.
"""
import math

import tex
from kit import C, mul

SLOPE = 0.482          # lidar: the same 6:12 on every hipped roof here


class Rect:
    """u0..u1, v0..v1 at the eave line. slope: one value or a dict w/e/s/n; a side with slope None is a vertical cut."""

    def __init__(self, u0, u1, v0, v1, y, slope=SLOPE):
        s = slope if isinstance(slope, dict) else dict.fromkeys("wesn", slope)
        self.box, self.y = (u0, u1, v0, v1), y
        self.poly = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        self.planes = {}
        for side, (a, b, c) in dict(w=(1, 0, -u0), e=(-1, 0, u1), s=(0, 1, -v0), n=(0, -1, v1)).items():
            q = s.get(side)
            if q is not None:
                self.planes[side] = (a * q, b * q, c * q + y)


def _val(pl, p):
    return pl[0] * p[0] + pl[1] * p[1] + pl[2]


def clip(poly, f):
    """Part of a convex polygon where f(p) = a*x + b*y + c >= 0."""
    out = []
    n = len(poly)
    d = [f[0] * p[0] + f[1] * p[1] + f[2] for p in poly]
    for i in range(n):
        j = (i + 1) % n
        if d[i] >= -1e-7:
            out.append(poly[i])
        if (d[i] > 1e-7 and d[j] < -1e-7) or (d[i] < -1e-7 and d[j] > 1e-7):
            t = d[i] / (d[i] - d[j])
            out.append((poly[i][0] + (poly[j][0] - poly[i][0]) * t, poly[i][1] + (poly[j][1] - poly[i][1]) * t))
    return _clean(out)


def _clean(poly):
    out = []
    for p in poly:
        if not out or math.dist(p, out[-1]) > 1e-4:
            out.append(p)
    while len(out) > 1 and math.dist(out[0], out[-1]) < 1e-4:
        out.pop()
    return out if len(out) >= 3 and abs(_area(out)) > 1e-4 else []


def _area(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))


def subtract(poly, hole):
    """Convex pieces of `poly` outside the convex counter-clockwise polygon `hole`."""
    if not hole:
        return [poly]
    out, rest = [], poly
    n = len(hole)
    for i in range(n):
        a, b = hole[i], hole[(i + 1) % n]
        f = (-(b[1] - a[1]), b[0] - a[0], 0.0)
        f = (f[0], f[1], -(f[0] * a[0] + f[1] * a[1]))          # >= 0 inside the hole
        o = clip(rest, (-f[0], -f[1], -f[2]))
        if o:
            out.append(o)
        rest = clip(rest, f)
        if not rest:
            break
    return out


def rect_poly(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


class Hips:
    def __init__(self, rects, cuts=()):
        """cuts: convex counter-clockwise polygons removed from the roof (eave notches)."""
        self.rects, self.pieces = rects, []          # pieces: (polygon, plane, side)
        for i, R in enumerate(rects):
            for side, pl in R.planes.items():
                poly = R.poly
                for s2, p2 in R.planes.items():
                    if s2 != side and poly:
                        poly = clip(poly, tuple(a - b for a, b in zip(p2, pl)))
                parts = [poly] if poly else []
                for k, Q in enumerate(rects):
                    if k == i or not parts:
                        continue
                    hole = Q.poly
                    e = 1e-5 if k > i else -1e-5
                    for q in Q.planes.values():
                        hole = clip(hole, (q[0] - pl[0], q[1] - pl[1], q[2] - pl[2] - e)) if hole else hole
                    if hole:
                        parts = [x for p in parts for x in subtract(p, hole)]
                for h in cuts:
                    parts = [x for p in parts for x in subtract(p, h)]
                self.pieces += [(p, pl, side) for p in parts]
        self._stitch()

    def height(self, u, v):
        best = None
        for R in self.rects:
            u0, u1, v0, v1 = R.box
            if u0 - 1e-6 <= u <= u1 + 1e-6 and v0 - 1e-6 <= v <= v1 + 1e-6:
                h = min(_val(p, (u, v)) for p in R.planes.values())
                best = h if best is None else max(best, h)
        return best

    def _stitch(self):
        """Put every vertex that lies on another piece's edge into that edge, so no hairline cracks open."""
        V = {(round(p[0], 4), round(p[1], 4)) for q, _, _ in self.pieces for p in q}
        out = []
        for poly, pl, side in self.pieces:
            new = []
            n = len(poly)
            for i in range(n):
                a, b = poly[i], poly[(i + 1) % n]
                L = math.dist(a, b)
                new.append(a)
                d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                on = []
                for p in V:
                    t = (p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]
                    if 1e-3 < t < L - 1e-3 and abs((p[0] - a[0]) * d[1] - (p[1] - a[1]) * d[0]) < 2e-3:
                        on.append((t, p))
                new += [p for _, p in sorted(on)]
            out.append((new, pl, side))
        self.pieces = out

    def ridges(self):
        """Convex edges (ridges and hips) as [(a, b)] in 3D."""
        E = {}
        for poly, pl, side in self.pieces:
            n = len(poly)
            for i in range(n):
                a, b = poly[i], poly[(i + 1) % n]
                ka, kb = (round(a[0], 3), round(a[1], 3)), (round(b[0], 3), round(b[1], 3))
                E.setdefault((min(ka, kb), max(ka, kb)), []).append((pl, poly))
        out = []
        for (a, b), L in E.items():
            if len(L) == 2 and max(abs(x - y) for x, y in zip(L[0][0], L[1][0])) > 1e-4:
                (p, P), (q, Q) = L
                c = (sum(x[0] for x in P) / len(P), sum(x[1] for x in P) / len(P))
                if _val(q, c) > _val(p, c) + 1e-4:           # the other plane is higher over this piece: a ridge or hip
                    out.append(((*a, _val(p, a)), (*b, _val(p, b))))
        return _join(out)

    def build(self, k, col=(1.0, 1.0, 1.0), caps=True):
        t, k.tag = k.tag, "roof"
        for poly, pl, side in self.pieces:
            q = math.hypot(pl[0], pl[1])
            s = math.sqrt(1 + q * q)
            along = {"w": lambda p: -p[1], "e": lambda p: p[1], "s": lambda p: p[0], "n": lambda p: -p[0]}[side]
            pts = [(p[0], p[1], _val(pl, p)) for p in poly]
            uv = [(along(p) / tex.SEAM_M, (_val(pl, p) - self.rects[0].y) / q * s / tex.SEAM_M if q else 0) for p in poly]
            k.face("seam", pts, uv, col)
        if caps and not k.lod:
            for a, b in self.ridges():
                a2, b2 = (a[0], a[1], a[2] + 0.015), (b[0], b[1], b[2] + 0.015)
                k.tube(a2, b2, 0.085, mul(C["red"], 1.12), 5)
        k.tag = t


def _join(E):
    """Merge collinear neighbours so a ridge is one cap."""
    E = list(E)
    changed = True
    while changed:
        changed = False
        for i in range(len(E)):
            for j in range(i + 1, len(E)):
                for a, b in (E[i], E[i][::-1]):
                    for c, d in (E[j], E[j][::-1]):
                        if math.dist(b, c) < 2e-3:
                            x = [(q - p) / math.dist(a, b) for p, q in zip(a, b)]
                            y = [(q - p) / math.dist(c, d) for p, q in zip(c, d)]
                            if sum(m * n for m, n in zip(x, y)) > 0.99999:
                                E[i] = (a, d)
                                E.pop(j)
                                changed = True
                                break
                    if changed:
                        break
                if changed:
                    break
            if changed:
                break
    return E


def eaves(k, ring, y, H=None, drop=0.24, out=0.10, gutter=None, soffit=None):
    """Gutter box round the eave ring, brown soffit below it, and a fill up to the roof where a notch cuts higher."""
    t, k.tag = k.tag, "roof"
    g = gutter or C["gutter"]
    so = soffit or C["soffit"]
    if k.lod:
        k.band(ring, [(0.0, y - drop), (0.0, y)], g, "paint", closed=True)
    else:
        k.band(ring, [(0.0, y - drop), (out, y - drop + 0.05), (out, y + 0.01), (-0.04, y + 0.01)], g, "paint", closed=True)
        if H:
            n = len(ring)
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                ha, hb = H.height(*a), H.height(*b)
                if ha is not None and hb is not None and max(ha, hb) > y + 0.02:
                    p = [(*a, y), (*b, y)] + ([(*b, hb)] if hb > y + 0.002 else []) + ([(*a, ha)] if ha > y + 0.002 else [])
                    k.face("paint", p, None, g)
    k.poly(ring, y - drop, so, up=False)
    k.tag = t


def gablet(k, side, c, d0, H, half=2.35, rise=1.27, slope=SLOPE, rect=None):
    """Louvred triangular dormer: its face stands d0 m up the slope from the eave line of `rect`, centred at c along the eave."""
    u0, u1, v0, v1 = rect.box
    y0 = rect.y
    # local axes: a along the eave (to the right seen from outside), i up the slope (inward)
    F = {"w": lambda a, i: (u0 + i, c - a), "e": lambda a, i: (u1 - i, c + a), "s": lambda a, i: (c + a, v0 + i), "n": lambda a, i: (c - a, v1 - i)}[side]
    t, k.tag = k.tag, "roof"
    zb = y0 + slope * d0
    top = zb + rise
    di = d0 + rise / slope
    A, B, T, M = (*F(-half, d0), zb), (*F(half, d0), zb), (*F(0, d0), top), (*F(0, di), top)
    red = (1.0, 1.0, 1.0)
    L = math.hypot(half, rise)
    s = (di - d0) / tex.SEAM_M
    k.face("seam", [A, T, M], [(0, 0), (0, L / tex.SEAM_M), (s, L / tex.SEAM_M)], red)
    k.face("seam", [B, M, T], [(0, 0), (s, L / tex.SEAM_M), (0, L / tex.SEAM_M)], red)
    if k.lod:
        k.face("paint", [A, B, T], None, mul(C["red"], 0.55))
    else:
        def P(a, z, o=0.0):
            return (*F(a, d0 + o), z)
        g = 0.62                                              # louvre triangle inside the red face
        h2, r2 = half * g, rise * g
        zl = zb + 0.10
        a, b, t2 = (-h2, zl), (h2, zl), (0.0, zl + r2)
        for tri in ([(-half, zb), (half, zb), b, a], [(half, zb), (0, top), t2, b], [(0, top), (-half, zb), a, t2]):
            k.face("paint", [P(x, z) for x, z in tri], None, C["red"])
        k.face("paint", [P(a[0], a[1], 0.12), P(b[0], b[1], 0.12), P(t2[0], t2[1], 0.12)], None, mul(C["red"], 0.10))
        n = 5
        for j in range(n):
            z0 = zl + r2 * j / n
            w = h2 * (1 - j / n)
            k.face("paint", [P(-w, z0, 0.0), P(w, z0, 0.0), P(w * 0.96, z0 + r2 / n * 0.8, 0.10), P(-w * 0.96, z0 + r2 / n * 0.8, 0.10)], None, mul(C["red"], 0.72))
    k.tag = t


def notch_ring(ring, notches):
    """Eave ring with rectangular notches: {(edge start index): [(c0, c1, depth)]} in the edge's own s coordinate."""
    out = []
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        out.append(a)
        L = math.dist(a, b)
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        m = (d[1], -d[0])
        for s0, s1, dep in sorted(notches.get(i, [])):
            for s, o in ((s0, 0), (s0, dep), (s1, dep), (s1, 0)):
                out.append((a[0] + d[0] * s - m[0] * o, a[1] + d[1] * s - m[1] * o))
    return out
