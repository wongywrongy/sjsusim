"""Triangles with a surface per face. Faces are flat polygons in metres; colour, pattern size and gloss come from surfaces.py."""
import json
import math
import struct

import numpy as np

from .surfaces import BUCKET, INDEX, REPEAT, TINT

POS = 1024.0        # position steps per metre in the GLB (16 bit: a zone may span 64 m)
UVS = 512.0         # pattern coordinates: steps per metre


# ---------------------------------------------------------------------------------------------------- small geometry
def unit(a):
    n = math.sqrt(sum(x * x for x in a)) or 1.0
    return tuple(x / n for x in a)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def normal(pts):
    n = [0.0, 0.0, 0.0]
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return unit(n)


def area2(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def rect(u0, v0, u1, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def ccw(r):
    return list(r) if area2(r) > 0 else list(reversed(r))


def triangulate(ring, holes=()):
    """Returns (points, triangles) with counter-clockwise triangles. Corners on one line (a row of equal holes) can stop the ear
    clipping: then it runs again on corners moved by hundredths of a millimetre, and the triangles are used with the real ones."""
    ring, holes = [tuple(p[:2]) for p in ring], [[tuple(p[:2]) for p in h] for h in holes]
    try:
        return _clip_ears(ring, holes)
    except ValueError:
        pass
    want = abs(area2(ring)) - sum(abs(area2(h)) for h in holes)
    for seed in range(1, 9):
        rng = np.random.default_rng(seed)
        back = {}

        def move(p):
            q = (p[0] + float(rng.uniform(-3e-5, 3e-5)), p[1] + float(rng.uniform(-3e-5, 3e-5)))
            back[q] = p
            return q
        try:
            pts, tri = _clip_ears([move(p) for p in ring], [[move(p) for p in h] for h in holes])
        except ValueError:
            continue
        got = sum(abs(area2([pts[a], pts[b], pts[c]])) for a, b, c in tri)
        if abs(got - want) < 1e-2 * max(1.0, want ** 0.5):
            return [back[p] for p in pts], tri
    raise ValueError("cannot triangulate ring %s" % (ring,))


def _clip_ears(ring, holes):
    pts = ccw(ring)
    idx = list(range(len(pts)))
    todo = [list(reversed(ccw(h))) for h in holes]
    todo.sort(key=lambda h: -max(p[0] for p in h))
    for at, h in enumerate(todo):
        base = len(pts)
        pts += [tuple(p[:2]) for p in h]
        k = max(range(len(h)), key=lambda i: h[i][0])
        hx = pts[base + k]
        best = None
        for j, i in enumerate(idx):                     # nearest ring corner that can be seen from the hole's right-most corner
            p = pts[i]
            d = (p[0] - hx[0]) ** 2 + (p[1] - hx[1]) ** 2
            if best is not None and d >= best[0]:
                continue
            if not _wedge(pts[idx[j - 1]], p, pts[idx[(j + 1) % len(idx)]], hx):     # a corner can stand twice in the ring: once per side
                continue
            loops = [[pts[t] for t in idx]] + [[tuple(q[:2]) for q in g] for g in todo[at:]]
            if not any(_cross(p, hx, lp[t - 1], lp[t]) for lp in loops for t in range(len(lp)) if p not in (lp[t - 1], lp[t]) and hx not in (lp[t - 1], lp[t])):
                best = (d, j)
        if best is None:
            raise ValueError("no way to a hole")
        j = best[1]
        loop = [base + (k + t) % len(h) for t in range(len(h))]
        idx = idx[:j + 1] + loop + [loop[0]] + idx[j:]
    tri = []
    guard = 0
    while len(idx) > 3 and guard < 20000:
        guard += 1
        n = len(idx)
        done = False
        for i in range(n):
            a, b, c = idx[i - 1], idx[i], idx[(i + 1) % n]
            pa, pb, pc = pts[a], pts[b], pts[c]
            cr = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
            if cr <= 1e-9:
                if abs(cr) <= 1e-9:
                    idx.pop(i)
                    done = True
                    break
                continue
            if any(_inside(pts[k], pa, pb, pc) for k in idx if pts[k] not in (pa, pb, pc)):
                continue
            tri.append((a, b, c))
            idx.pop(i)
            done = True
            break
        if not done:
            raise ValueError("cannot triangulate ring %s" % (ring,))
    if len(idx) == 3:
        tri.append(tuple(idx))
    return pts, tri


def _wedge(a, p, b, q):
    """Does q lie on the inner side of the corner a, p, b of a counter-clockwise ring?"""
    s = lambda x, y, z: (y[0] - x[0]) * (z[1] - x[1]) - (y[1] - x[1]) * (z[0] - x[0])
    if s(a, p, b) >= 0:
        return s(a, p, q) >= 0 and s(p, b, q) >= 0
    return s(a, p, q) >= 0 or s(p, b, q) >= 0


def _inside(p, a, b, c):
    e = 1e-9
    s = lambda q, r: (r[0] - q[0]) * (p[1] - q[1]) - (r[1] - q[1]) * (p[0] - q[0])
    return s(a, b) >= -e and s(b, c) >= -e and s(c, a) >= -e


def _cross(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < -1e-12 and o(c, d, a) * o(c, d, b) < -1e-12


def linear(hexa):
    out = []
    for i in (1, 3, 5):
        c = int(hexa[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


_tint = {}


def tint_of(surf):
    """Surface name, or (name, "#rrggbb"), or (name, "#rrggbb", True) for kit parts that take the colour given with each piece
    (PropRow's tint). -> 4 bytes: square root of the linear colour, surface number (+ 128: takes the piece's colour)."""
    if surf in _tint:
        return _tint[surf]
    name, col, paint = (surf, None, False) if isinstance(surf, str) else (*surf, False)[:3]
    rgb = linear(col or TINT[name])
    t = tuple(int(round(math.sqrt(c) * 255)) for c in rgb) + (INDEX[name] + (128 if paint else 0),)
    _tint[surf] = t
    return t


# ---------------------------------------------------------------------------------------------------------- the mesh
class Bucket:
    def __init__(self):
        self.p, self.n, self.uv, self.st, self.t, self.i, self.c = [], [], [], [], [], [], []
        self.count = 0
        self.charts = []        # (first vertex, end vertex, width, height)

    def add(self, p, n, uv, st, tint, tri, chart=True):
        """p (k,3), n (k,3) or (3,), uv (k,2) pattern metres, st (k,2) metres inside the light-map chart."""
        k = len(p)
        p = np.asarray(p, float)
        n = np.asarray(n, float)
        if n.ndim == 1:
            n = np.broadcast_to(n, (k, 3))
        st = np.asarray(st, float)
        st = st - st.min(0)
        self.p.append(p)
        self.n.append(n)
        self.uv.append(np.asarray(uv, float))
        self.st.append(st)
        self.t.append(np.broadcast_to(np.asarray(tint, np.uint8), (k, 4)))
        self.i.append(np.asarray(tri, np.int64).reshape(-1, 3) + self.count)
        self.charts.append((self.count, self.count + k, *st.max(0)))
        self.count += k


class Mesh:
    def __init__(self):
        self.b = {"solid": Bucket(), "glass": Bucket()}
        self._seed = 1

    def _bucket(self, surf):
        return self.b[BUCKET[surf if isinstance(surf, str) else surf[0]]]

    # ---- faces
    def face(self, pts, surf, grain=None, uv=None, shift=None):
        """A flat polygon, counter-clockwise seen from its visible side. `grain`: direction the pattern's length runs along
        (default: up on walls, +v on floors). `uv`: explicit corner coordinates (signs). `shift`: moves the pattern."""
        n = normal(pts)
        if uv is None:
            g = grain or ((0, 0, 1) if abs(n[2]) < 0.9 else (0, 1, 0))
            g = unit(sub(g, tuple(n[i] * dot(g, n) for i in range(3))))
            s = cross(g, n)
            st = [(dot(p, s), dot(p, g)) for p in pts]
        else:
            e = unit(sub(pts[1], pts[0]))
            f = cross(n, e)
            st = [(dot(p, e), dot(p, f)) for p in pts]
        if len(pts) == 3:
            tri = [(0, 1, 2)]
        elif len(pts) == 4 and _convex(st):
            tri = [(0, 1, 2), (0, 2, 3)]
        else:
            q, t = triangulate(st)
            flip = area2(st) < 0
            m = {}
            for i, p in enumerate(st):
                m.setdefault((round(p[0], 9), round(p[1], 9)), i)
            tri = []
            for a, b, c in t:
                f = [m[(round(q[k][0], 9), round(q[k][1], 9))] for k in (a, b, c)]
                tri.append(tuple(reversed(f)) if flip else tuple(f))
        if uv is None:
            du, dv = shift or (0, 0)
            uv = [(a + du, b + dv) for a, b in st]
        else:                                               # given as a share of the picture
            r = REPEAT[surf if isinstance(surf, str) else surf[0]]
            uv = [(a * r, b * r) for a, b in uv]
        self._bucket(surf).add(pts, n, uv, st, tint_of(surf), tri)

    def picture(self, name, a, b, lo, hi, tint=None, fit=True, surf=None):
        """A sign or picture from signs.py on an upright rectangle over a -> b, seen from the right-hand side. fit: keep its
        proportions and centre it in the rectangle."""
        from . import signs
        L = math.dist(a[:2], b[:2])
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        s0, s1 = 0.0, L
        if fit:
            k = signs.aspect(name)
            if L / (hi - lo) > k:
                w = (hi - lo) * k
                s0, s1 = (L - w) / 2, (L + w) / 2
            else:
                h = L / k
                lo, hi = (lo + hi - h) / 2, (lo + hi + h) / 2
        P = lambda s, z: (a[0] + d[0] * s, a[1] + d[1] * s, z)
        s = surf or signs.surface(name)
        self.face([P(s0, lo), P(s1, lo), P(s1, hi), P(s0, hi)], (s, tint) if tint else s, uv=signs.uv(name))

    def flat(self, ring, h, surf, up=True, holes=(), grain=None, shift=None):
        """A level polygon at height h, with holes."""
        q, tri = triangulate(ring, holes)
        if not up:
            tri = [(a, c, b) for a, b, c in tri]
        g = unit((grain or (0, 1, 0))[:2] + (0,))
        s = cross(g, (0, 0, 1))
        du, dv = shift or (0, 0)
        st = [(p[0] * s[0] + p[1] * s[1], p[0] * g[0] + p[1] * g[1]) for p in q]
        self._bucket(surf).add([(p[0], p[1], h) for p in q], (0, 0, 1 if up else -1), [(a + du, b + dv) for a, b in st], st, tint_of(surf), tri)

    def quad(self, a, b, c, d, surf, grain=None, uv=None, shift=None):
        self.face([a, b, c, d], surf, grain, uv, shift)

    def upright(self, a, b, lo, hi, surf, grain=None, shift=None):
        """A vertical rectangle over the line a -> b, seen from its right-hand side."""
        if hi - lo < 1e-6 or math.dist(a[:2], b[:2]) < 1e-6:
            return
        self.face([(a[0], a[1], lo), (b[0], b[1], lo), (b[0], b[1], hi), (a[0], a[1], hi)], surf, grain, None, shift)

    def box(self, u0, v0, h0, u1, v1, h1, surf, skip="", grain=None, shift=None, top=None):
        """Axis-aligned box. skip: faces to leave out: W E (low/high u), S N (low/high v), B T."""
        if u0 > u1: u0, u1 = u1, u0
        if v0 > v1: v0, v1 = v1, v0
        if h0 > h1: h0, h1 = h1, h0
        if min(u1 - u0, v1 - v0, h1 - h0) < 1e-6:
            return
        r = rect(u0, v0, u1, v1)
        for k, (i, j) in zip("SENW", ((0, 1), (1, 2), (2, 3), (3, 0))):
            if k not in skip:
                self.upright(r[i], r[j], h0, h1, surf, grain, shift)
        if "T" not in skip:
            self.face([(*p, h1) for p in r], top or surf, grain, None, shift)
        if "B" not in skip:
            self.face([(*p, h0) for p in reversed(r)], surf, grain, None, shift)

    def bar(self, a, b, w, t, surf, up=(0, 0, 1), caps=True, grain=None):
        """A beam from a to b (3D points at its middle), w wide across, t thick along `up`."""
        d = unit(sub(b, a))
        s = cross(d, up)
        if dot(s, s) < 1e-9:
            s = cross(d, (0, 1, 0))
        s = unit(s)
        n = cross(s, d)
        at = lambda p, x, y: tuple(p[i] + s[i] * x * w / 2 + n[i] * y * t / 2 for i in range(3))
        c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        for i in range(4):
            p, q = c[i], c[(i + 1) % 4]
            self.face([at(a, *p), at(b, *p), at(b, *q), at(a, *q)][::-1], surf, grain or d)
        if caps:
            self.face([at(a, *p) for p in c][::-1], surf, None)
            self.face([at(b, *p) for p in c], surf, None)

    def prism(self, ring, lo, hi, surf, top=None, bottom=None, sides=True, grain=None):
        """Upright walls over a ring, plus a lid and a floor when given a surface."""
        r = ccw(ring)
        if sides:
            for i in range(len(r)):
                self.upright(r[i], r[(i + 1) % len(r)], lo, hi, surf, grain)
        if top:
            self.flat(r, hi, top)
        if bottom:
            self.flat(r, lo, bottom, up=False)

    # ---- round things
    def cyl(self, a, b, r, surf, n=10, r2=None, caps=False, half=False, grain=None):
        """A round bar from a to b, smooth shaded. r2: other radius at b. half: only the side away from `half`."""
        d = unit(sub(b, a))
        ref = (0, 0, 1) if abs(d[2]) < 0.95 else (1, 0, 0)
        s = unit(cross(d, ref))
        t = cross(s, d)
        L = math.dist(a, b)
        r2 = r if r2 is None else r2
        slope = (r - r2) / (L or 1)
        p, nn, uv, tri = [], [], [], []
        for i in range(n + 1):
            w = 2 * math.pi * i / n
            c = tuple(s[k] * math.cos(w) + t[k] * math.sin(w) for k in range(3))
            m = unit(tuple(c[k] + d[k] * slope for k in range(3)))
            for q, rr, y in ((a, r, 0.0), (b, r2, L)):
                p.append(tuple(q[k] + c[k] * rr for k in range(3)))
                nn.append(m)
                uv.append((w * max(r, r2), y))
            if i < n:
                j = 2 * i
                tri += [(j, j + 1, j + 2), (j + 2, j + 1, j + 3)]
        self._bucket(surf).add(p, nn, uv, uv, tint_of(surf), tri)
        if caps:
            for q, rr, sg in ((a, r, -1), (b, r2, 1)):
                if rr > 1e-4:
                    ring = [tuple(q[k] + (s[k] * math.cos(2 * math.pi * i / n) + t[k] * math.sin(2 * math.pi * i / n)) * rr for k in range(3)) for i in range(n)]
                    if dot(normal(ring), d) * sg < 0:
                        ring.reverse()
                    self.face(ring, surf)

    def tube(self, path, r, surf, n=8, closed=False, caps=False):
        """A bent round bar through 3D points, mitred at the bends, smooth shaded."""
        pts = [tuple(p) for p in path]
        k = len(pts)
        dirs = [unit(sub(pts[(i + 1) % k], pts[i])) for i in range(k if closed else k - 1)]
        p, nn, uv, tri = [], [], [], []
        ref = (0, 0, 1) if all(abs(d[2]) < 0.95 for d in dirs) else (0.31, 0.95, 0.05)
        s = unit(cross(dirs[0], ref))
        y = 0.0
        rows = k + 1 if closed else k
        for j in range(rows):
            i = j % k
            din = dirs[(i - 1) % len(dirs)] if (closed or i > 0) else dirs[0]
            dout = dirs[i % len(dirs)] if (closed or i < k - 1) else dirs[-1]
            t = unit(tuple(a + b for a, b in zip(din, dout)))
            c = max(0.35, dot(t, dout))
            s = unit(sub(s, tuple(t[m] * dot(s, t) for m in range(3))))
            f = cross(t, s)
            if j:
                y += math.dist(pts[i], pts[(j - 1) % k])
            # stretch across the bend
            bend = sub(dout, din)
            b = unit(bend) if dot(bend, bend) > 1e-8 else None
            for q in range(n + 1):
                w = 2 * math.pi * q / n
                o = tuple(s[m] * math.cos(w) + f[m] * math.sin(w) for m in range(3))
                e = o
                if b:
                    e = tuple(o[m] + b[m] * dot(o, b) * (1 / c - 1) for m in range(3))
                p.append(tuple(pts[i][m] + e[m] * r for m in range(3)))
                nn.append(o)
                uv.append((w * r, y))
            if j:
                a0, b0 = (j - 1) * (n + 1), j * (n + 1)
                for q in range(n):
                    tri += [(a0 + q, a0 + q + 1, b0 + q), (a0 + q + 1, b0 + q + 1, b0 + q)]
        self._bucket(surf).add(p, nn, uv, uv, tint_of(surf), tri)
        if caps and not closed:
            m = n + 1
            for row, d, sg in ((0, dirs[0], -1), (k - 1, dirs[-1], 1)):
                ring = p[row * m:row * m + n]
                if dot(normal(ring), d) * sg < 0:
                    ring = ring[::-1]
                self.face(ring, surf)

    def lathe(self, c, profile, surf, n=16, smooth=True, stretch=(1, 1)):
        """Turns a profile [(radius, height), ...] (bottom to top, outside visible) around the upright axis at c."""
        p, nn, uv, tri = [], [], [], []
        m = len(profile)
        ns = []
        for i in range(m):
            a = profile[max(0, i - 1)]
            b = profile[min(m - 1, i + 1)]
            ns.append(unit((b[1] - a[1], -(b[0] - a[0]))))
        y = [0.0]
        for i in range(1, m):
            y.append(y[-1] + math.dist(profile[i - 1], profile[i]))
        rm = max(q[0] for q in profile)
        if smooth:
            for i in range(n + 1):
                w = 2 * math.pi * i / n
                cw, sw = math.cos(w), math.sin(w)
                for j, (r, h) in enumerate(profile):
                    p.append((c[0] + r * cw * stretch[0], c[1] + r * sw * stretch[1], c[2] + h))
                    nn.append(unit((ns[j][0] * cw / stretch[0], ns[j][0] * sw / stretch[1], ns[j][1])))
                    uv.append((w * rm, y[j]))
                if i < n:
                    for j in range(m - 1):
                        a, b = i * m + j, (i + 1) * m + j
                        tri += [(a, b, b + 1), (a, b + 1, a + 1)]
            tri = [t for t in tri if len({tuple(round(x, 6) for x in p[k]) for k in t}) == 3]
            self._bucket(surf).add(p, nn, uv, uv, tint_of(surf), tri)
        else:
            for j in range(m - 1):
                self.lathe(c, [profile[j], profile[j + 1]], surf, n, True, stretch)

    def slab(self, ring, lo, hi, surf, holes=(), top=None, bottom=None, edge=None):
        """A flat plate with thickness: tabletop, seat, landing. Ring counter-clockwise."""
        r = ccw(ring)
        self.flat(r, hi, top or surf, True, holes)
        self.flat(r, lo, bottom or surf, False, holes)
        for i in range(len(r)):
            self.upright(r[i], r[(i + 1) % len(r)], lo, hi, edge or surf)
        for h in holes:
            h = list(reversed(ccw(h)))
            for i in range(len(h)):
                self.upright(h[i], h[(i + 1) % len(h)], lo, hi, edge or surf)

    # ---- copies
    def stamp(self, other, at=(0, 0, 0), yaw=0.0, mirror=False):
        """Adds a copy of another mesh, turned by yaw degrees (counter-clockwise) and moved."""
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]])
        for k, b in other.b.items():
            if not b.count:
                continue
            t = self.b[k]
            for p, n, uv, st, tt, tri, ch in zip(b.p, b.n, b.uv, b.st, b.t, b.i, b.charts):
                t.add(p @ R + np.asarray(at, float), n @ R, uv, st, tt[0], tri - ch[0])
        return self

    # ---- numbers
    def tris(self):
        return sum(len(t) for b in self.b.values() for t in b.i)

    def bounds(self):
        a = np.concatenate([np.concatenate(b.p) for b in self.b.values() if b.count])
        return a.min(0), a.max(0)


def _convex(st):
    s = [(st[(i + 1) % 4][0] - st[i][0]) * (st[(i + 2) % 4][1] - st[(i + 1) % 4][1]) - (st[(i + 1) % 4][1] - st[i][1]) * (st[(i + 2) % 4][0] - st[(i + 1) % 4][0]) for i in range(4)]
    return all(x > -1e-9 for x in s) or all(x < 1e-9 for x in s)


# ------------------------------------------------------------------------------------------------- second UV set, GLB
def pack_charts(sizes, pad=0.06):
    """Shelf packing: every chart gets its own rectangle. Returns corner positions and the side of the square, in metres."""
    n = len(sizes)
    w = np.array([s[0] for s in sizes]) + pad
    h = np.array([s[1] for s in sizes]) + pad
    turn = h > w
    w2, h2 = np.where(turn, h, w), np.where(turn, w, h)
    order = np.lexsort((np.arange(n), -w2, -h2))
    side = max(math.sqrt(float((w2 * h2).sum()) * 1.06), float(w2.max()))
    while True:
        at = np.zeros((n, 2))
        x = y = row = 0.0
        ok = True
        for i in order:
            if x + w2[i] > side + 1e-9:
                x = 0.0
                y += row
                row = 0.0
            if row == 0.0:
                row = h2[i]
            at[i] = (x, y)
            x += w2[i]
        if y + row <= side:
            return at, side, turn
        side *= 1.03


def glb(meshes, path, extras=None):
    """Writes named meshes to one GLB. meshes: [(name, Mesh, uv2?)]. Quantized; tools/pack.mjs compresses it further."""
    blob, views, access, nodes, gm = bytearray(), [], [], [], []
    mats = {"solid": 0, "glass": 1}

    def view(a, target, stride=None):
        while len(blob) % 4:
            blob.append(0)
        v = dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, target=target)
        if stride:
            v["byteStride"] = stride
        blob.extend(a.tobytes())
        views.append(v)
        return len(views) - 1

    for name, m, uv2 in meshes:
        prims = []
        lo, hi = m.bounds()
        mid = np.round((lo + hi) / 2 * 8) / 8
        if (hi - lo).max() / 2 * POS > 32700:
            raise ValueError("%s spans %s m: split the zone" % (name, (hi - lo).round(1)))
        for k in ("solid", "glass"):
            b = m.b[k]
            if not b.count:
                continue
            p = np.round((np.concatenate(b.p) - mid) * POS).astype(np.int16)
            nn = np.concatenate(b.n)
            nn = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
            nn = np.round(nn * 127).astype(np.int8)
            uv = np.concatenate(b.uv)
            first = np.zeros(b.count, np.int64)
            for a, e, *_ in b.charts:
                first[a:e] = a
            # patterns repeat every 1, 2, 3, 4 or 6 m: moving by 12 m changes nothing and keeps the numbers small
            uv = uv - np.floor(uv[first] / 12) * 12
            uv = np.clip(np.round(uv * UVS), -32768, 32767).astype(np.int16)
            P = np.zeros((b.count, 4), np.int16)
            P[:, 0], P[:, 1], P[:, 2] = p[:, 0], p[:, 2], -p[:, 1]
            N = np.zeros((b.count, 4), np.int8)
            N[:, 0], N[:, 1], N[:, 2] = nn[:, 0], nn[:, 2], -nn[:, 1]
            idx = np.concatenate(b.i).reshape(-1)
            attr = {}

            def acc(a, comp, typ, stride, norm=False, mm=False):
                d = dict(bufferView=view(a, 34962, stride), componentType=comp, count=len(a), type=typ)
                if norm:
                    d["normalized"] = True
                if mm:
                    d["min"], d["max"] = [int(x) for x in a[:, :3].min(0)], [int(x) for x in a[:, :3].max(0)]
                access.append(d)
                return len(access) - 1
            attr["POSITION"] = acc(P, 5122, "VEC3", 8, mm=True)
            attr["NORMAL"] = acc(N, 5120, "VEC3", 4, True)
            attr["TEXCOORD_0"] = acc(uv, 5122, "VEC2", 4)
            attr["COLOR_0"] = acc(np.concatenate(b.t).astype(np.uint8), 5121, "VEC4", 4, True)
            if uv2 and k == "solid":
                at, side, turn = pack_charts([(c[2], c[3]) for c in b.charts])
                st = np.concatenate(b.st).copy()
                for (a, e, *_), o, t in zip(b.charts, at, turn):
                    q = st[a:e]
                    if t:
                        q = q[:, ::-1]
                    st[a:e] = q + o + 0.03
                attr["TEXCOORD_1"] = acc(np.round(st / side * 65535).clip(0, 65535).astype(np.uint16), 5123, "VEC2", 4, True)
            big = b.count > 65535
            ia = idx.astype(np.uint32 if big else np.uint16)
            access.append(dict(bufferView=view(ia, 34963), componentType=5125 if big else 5123, count=len(ia), type="SCALAR"))
            prims.append(dict(attributes=attr, indices=len(access) - 1, material=mats[k]))
        gm.append(dict(name=name, primitives=prims))
        nodes.append(dict(name=name, mesh=len(gm) - 1, translation=[float(mid[0]), float(mid[2]), float(-mid[1])], scale=[1 / POS] * 3))
    doc = dict(
        asset=dict(version="2.0", generator="sjsu-campus interiors kit"),
        extensionsUsed=["KHR_mesh_quantization"], extensionsRequired=["KHR_mesh_quantization"],
        scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=gm,
        materials=[dict(name="solid", pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=0.8)),
                   dict(name="glass", alphaMode="BLEND", doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 0.2], metallicFactor=0, roughnessFactor=0.05))],
        accessors=access, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    if extras:
        doc["asset"]["extras"] = extras
    js = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()
    js += b" " * (-len(js) % 4)
    while len(blob) % 4:
        blob.append(0)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    return 12 + 8 + len(js) + 8 + len(blob)
