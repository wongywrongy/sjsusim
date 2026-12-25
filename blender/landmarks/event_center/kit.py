"""Building kit of the Event Center, on top of blender/lib/geo.Mesh.

What it adds: a colour per face corner (exported as COLOR_0), a mirror switch for the symmetric north and south halves,
panel walls whose joints are real grooves cut into one watertight grid, flat faces of any outline with holes and grooves,
copings, railings, tubes, plain lettering and glazed doors.

Virtual materials paint, metal, glass, matte, satin, lens and the two emblems all become the one material "fittings"
(tex.py): their UV0 points at a cell of its atlas and the vertex colour gives the colour.
"""
import contextlib
import math
import os
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from lib import geo  # noqa: E402
from lib.geo import WF, add, cross, dot, length, mul, newell, norm, sub  # noqa: E402

import params as P  # noqa: E402
import tex  # noqa: E402

FIT = set(tex.CELLS)


def lin(hexa, k=1.0):
    """sRGB '#rrggbb' -> linear (r, g, b), optionally brightened by k."""
    out = []
    for i in (1, 3, 5):
        c = int(hexa[i:i + 2], 16) / 255.0
        out.append(min(1.0, k * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)))
    return tuple(out)


def on(hexa):
    """The vertex colour that makes a neutral texture (mean brightness tex.MEAN) come out as this colour."""
    return lin(hexa, 1.0 / tex.MEAN)


def tone(c, k):
    return tuple(min(1.0, max(0.0, x * k)) for x in c)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def rnd(*k):
    """0..1 from any numbers and strings; the same on every machine and every run."""
    key = "|".join("%.3f" % x if isinstance(x, float) else str(x) for x in k)
    h = zlib.crc32(key.encode("utf-8"))
    h = (h ^ (h >> 16)) * 0x45D9F3B & 0xFFFFFFFF
    h = (h ^ (h >> 16)) * 0x45D9F3B & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFFFF) / 4294967296.0


def cuts(items, eps=0.006):
    """Sorted cut positions from (value, priority); values closer than eps collapse onto the one with more priority."""
    out = []
    for v, p in sorted(items):
        if out and v - out[-1][0] < eps:
            if p > out[-1][1]:
                out[-1] = (v, p)
        else:
            out.append((v, p))
    return [v for v, _ in out]


def offset_line(pts, d):
    """A polyline moved d to its left, with mitred corners."""
    out = []
    n = len(pts)
    for i in range(n):
        dirs = []
        if i > 0:
            dirs.append((pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        if i < n - 1:
            dirs.append((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
        ns = []
        for dx, dy in dirs:
            l = math.hypot(dx, dy)
            ns.append((-dy / l, dx / l))
        mx, my = sum(q[0] for q in ns), sum(q[1] for q in ns)
        l = math.hypot(mx, my)
        mx, my = mx / l, my / l
        k = d / max(0.3, mx * ns[0][0] + my * ns[0][1])
        out.append((pts[i][0] + mx * k, pts[i][1] + my * k))
    return out


def inset(ring, dist):
    """Move each edge i (ring[i] -> ring[i+1]) of a counter-clockwise ring inward by dist[i]; returns the new corners."""
    n = len(ring)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
        l = math.hypot(x1 - x0, y1 - y0)
        dx, dy = (x1 - x0) / l, (y1 - y0) / l
        lines.append((x0 - dy * dist[i], y0 + dx * dist[i], dx, dy))
    out = []
    for i in range(n):
        ax, ay, adx, ady = lines[i - 1]
        bx, by, bdx, bdy = lines[i]
        den = adx * bdy - ady * bdx
        if abs(den) < 1e-6:
            out.append((bx, by))
        else:
            t = ((bx - ax) * bdy - (by - ay) * bdx) / den
            out.append((ax + adx * t, ay + ady * t))
    return out


def in_poly(x, y, ring):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def seg_dist(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / l2))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


class ArcWF:
    """A round wall with the interface of geo.WF: s runs along the arc of radius r about c from angle a0 to a1. Going
    counter-clockwise the outside is away from the centre, going clockwise it is toward it."""

    def __init__(self, c, r, a0, a1):
        self.c, self.r, self.a0, self.g = c, r, a0, 1.0 if a1 > a0 else -1.0
        self.L = r * abs(a1 - a0)
        self.d = (0.0, 0.0)

    def P(self, s, z, out=0.0):
        a, r = self.a0 + self.g * s / self.r, self.r + self.g * out
        return (self.c[0] + r * math.cos(a), self.c[1] + r * math.sin(a), z)


CLAY = lin("#9c5c44")              # mean colour of the roof tiles, for the far model


class Kit(geo.Mesh):
    JW, JD = 0.036, 0.020          # width and depth of a panel joint

    def __init__(self, name, lod=0):
        super().__init__(name, lod)
        self.fcol = []
        self.tint = (1.0, 1.0, 1.0)
        self.mirror = False        # True: everything is built on the other side of the symmetry axis

    # ------------------------------------------------------------------------------------------- basics
    def vert(self, p):
        if self.mirror:
            p = (p[0], 2 * P.V0 - p[1], p[2])
        return super().vert(p)

    @contextlib.contextmanager
    def obj(self, name, origin=(0.0, 0.0, 0.0)):
        """Like part(), but faces of a second call with the same name join the first object, and the origin follows the
        mirror switch."""
        if self.lod:
            yield
            return
        prev = self._part
        hit = [i for i, p in enumerate(self.parts) if p["name"] == name]
        if hit:
            self._part = hit[0]
        else:
            v = 2 * P.V0 - origin[1] if self.mirror else origin[1]
            self.parts.append({"name": name, "origin": (float(origin[0]), float(v), float(origin[2]))})
            self._part = len(self.parts) - 1
        try:
            yield
        finally:
            self._part = prev

    def face(self, idx, mat, smooth=False, uv=None, isl=None, col=None):
        n = len(idx)
        spec = self.tint if col is None else col
        if callable(spec):
            cols = [spec(self.verts[i]) for i in idx]
        elif isinstance(spec[0], (tuple, list)):
            cols = [tuple(c) for c in spec]
        else:
            cols = [spec] * n
        if self.lod:                                    # far model: no textures, colours only
            if mat in tex.METERS:
                cols = [CLAY] * n if mat == "tile" else [tone(c, tex.MEAN) for c in cols]
            uv, mat = None, "far_glass" if mat == "glass" else "far"
        elif mat in FIT:
            uv, mat = [tex.cell_uv(mat)] * n, "fittings"
        idx = list(idx)
        if self.mirror:
            idx, cols = idx[::-1], cols[::-1]
            uv = uv[::-1] if uv is not None else None
            if isinstance(isl, tuple):
                isl = (isl[0], isl[1][::-1])
        super().face(idx, mat, smooth, uv, isl)
        self.fcol.append(cols)

    def poly(self, pts, mat, n=None, smooth=False, uv=None, isl=None, col=None):
        """As geo.Mesh.poly, plus `col`: one colour, a function of the vertex position, or a list per corner."""
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in pts]
        per = isinstance(col, list)
        keep = [i for i in range(len(pts)) if length(sub(pts[i], pts[i - 1])) > 1e-7]
        if len(keep) < 3:
            self.skipped += 1
            return
        if len(keep) != len(pts):
            pts = [pts[i] for i in keep]
            uv = [uv[i] for i in keep] if uv is not None else None
            col = [col[i] for i in keep] if per else col
            if isinstance(isl, tuple):
                isl = (isl[0], [isl[1][i] for i in keep])
        nn = newell(pts)
        if length(nn) < 1e-10:
            self.skipped += 1
            return
        if n is not None and dot(nn, n) < 0.0:
            pts = pts[::-1]
            uv = uv[::-1] if uv is not None else None
            col = col[::-1] if per else col
            if isinstance(isl, tuple):
                isl = (isl[0], isl[1][::-1])
        self.face([self.vert(p) for p in pts], mat, smooth, uv, isl, col)

    def flat(self, ring, z, mat="plaster", col=None, up=True, uv_off=(0.0, 0.0), uv_rot=False):
        """A horizontal polygon; z = height or a function of (u, v)."""
        f = z if callable(z) else (lambda u, v: z)
        t = tex.METERS.get(mat)
        uv = None
        if t:
            uv = [((p[1] if uv_rot else p[0]) / t[0] + uv_off[0], (p[0] if uv_rot else p[1]) / t[1] + uv_off[1]) for p in ring]
        self.poly([(p[0], p[1], f(p[0], p[1])) for p in ring], mat, (0, 0, 1 if up else -1), uv=uv, col=col)

    # -------------------------------------------------------------------------------------- panel walls
    def pwall(self, a, b, z0, z1, vj=(), hj=(), bands=None, holes=(), dark=0.17, dirt=0.0, zg=0.0, seed=0, mat="plaster",
              smax=2.4, sj=(), panel=0.05, wf=None):
        """A plastered wall from a to b (grid u, v), outside on the right, z0 to z1.

        vj: joints as grid coordinates along the wall (u for walls that run east-west, v otherwise); sj: the same as
        distances from a. Each is a number or (position, z from, z to); such an end should lie on a horizontal joint.
        hj: joint heights. wf: a wall frame to use instead of a, b (an ArcWF gives a smooth round wall). bands: [(top, colour), ...] from the bottom up (default: self.tint).
        holes: (c0, c1, z0, z1) in grid coordinates, left open. dark: soiling under the top edge; dirt: splash zone
        above the ground zg. Everything shares one grid, so there are no cracks. Returns the wall frame."""
        wf = wf or WF(a, b)
        smooth = isinstance(wf, ArcWF)
        along = 0 if abs(wf.d[0]) > 0.99 else 1 if abs(wf.d[1]) > 0.99 else None

        def S(c):
            return (c - wf.p0[along]) * wf.d[along]

        def span(j, f):
            return (f(j[0]), j[1], j[2]) if isinstance(j, tuple) else (f(j), -1e9, 1e9)

        L = wf.L
        joints = sorted(j for j in [span(c, S) for c in vj] + [span(c, float) for c in sj] if 0.05 < j[0] < L - 0.05)
        hj = sorted(z for z in hj if z0 + 0.03 < z < z1 - 0.03)
        hh = []
        for h in holes:
            s0, s1 = sorted((S(h[0]), S(h[1]))) if along is not None else (h[0], h[1])
            hh.append((s0, s1, h[2], h[3]))
        bands = bands or [(1e9, self.tint)]
        lod = self.lod
        if lod:
            joints, hj, dark, dirt = [], [], 0.0, 0.0
        w = self.JW / 2
        cs = [(0.0, 9), (L, 9)]
        for s, _, _ in joints:
            cs += [(s - w, 5), (s, 6), (s + w, 5)]
        for s0, s1, _, _ in hh:
            cs += [(max(0, s0), 8), (min(L, s1), 8)]
        cz = [(z0, 9), (z1, 9)] + [(z, 4) for j in joints for z in j[1:] if z0 < z < z1]
        for z in hj:
            cz += [(z - w, 5), (z, 6), (z + w, 5)]
        for _, _, q0, q1 in hh:
            cz += [(max(z0, q0), 8), (min(z1, q1), 8)]
        for top, _ in bands:
            if z0 < top < z1:
                cz.append((top, 7 if not any(abs(top - z) < w * 1.5 for z in hj) else 0))
        if dark:
            cz += [(z1 - d, 1) for d in (0.10, 0.45, 1.2) if z1 - d > z0 + 0.1]
        if dirt:
            cz += [(zg + d, 1) for d in (0.0, 0.30, 0.95) if z0 < zg + d < z1]
        base = cuts(cs)
        if not lod:
            for i in range(len(base) - 1):
                n = int((base[i + 1] - base[i]) / smax)
                for k in range(1, n + 1):
                    cs.append((base[i] + (base[i + 1] - base[i]) * k / (n + 1), 1))
        ss, zz = cuts(cs), cuts([c for c in cz if z0 - 1e-6 <= c[0] <= z1 + 1e-6])
        J, H = joints, hj
        T = tex.METERS[mat]
        vid = {}

        def deep(s, z):
            return any(abs(z - h) < 1e-6 for h in H) or any(abs(s - c) < 1e-6 and lo < z < hi for c, lo, hi in J)

        def node(i, j, g):
            k = (i, j, g if smooth else 0)               # round walls: joints keep their own vertices, so shading stays clean
            if k not in vid:
                o = -self.JD if 0 < j < len(zz) - 1 and deep(ss[i], zz[j]) else 0.0
                vid[k] = self.vert(wf.P(ss[i], zz[j], o))
            return vid[k]

        def weather(i, j):
            k = 1.0
            if dark:
                t = z1 - zz[j]
                f = geo.interp([(0.0, 1.0), (0.10, 0.85), (0.45, 0.45), (1.2, 0.0)], t)
                k *= 1.0 - dark * f * (0.45 + 1.1 * rnd(seed, "d", ss[i]))
            if dirt:
                t = zz[j] - zg
                f = geo.interp([(0.0, 1.0), (0.30, 0.5), (0.95, 0.0)], t)
                k *= 1.0 - dirt * f * (0.5 + 1.0 * rnd(seed, "g", ss[i]))
            return k

        key = self.island()
        for j in range(len(zz) - 1):
            zc = (zz[j] + zz[j + 1]) / 2
            ph = sum(1 for z in H if z < zc)
            band = next(c for top, c in bands if zc < top)
            gz = any(abs(zc - z) < w for z in H)
            for i in range(len(ss) - 1):
                sc = (ss[i] + ss[i + 1]) / 2
                if any(s0 < sc < s1 and q0 < zc < q1 for s0, s1, q0, q1 in hh):
                    continue
                pv = sum(1 for s, lo, hi in J if s < sc and lo < zc < hi)
                groove = gz or any(abs(sc - s) < w and lo < zc < hi for s, lo, hi in J)
                ou, oz = rnd(seed, "u", pv, ph), rnd(seed, "z", pv, ph)
                k = (1.0 + panel * (rnd(seed, "p", pv, ph) - 0.5)) * (0.42 if groove else 1.0)
                cor = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                self.face([node(*c, groove) for c in cor], mat, smooth,
                          [(ss[c[0]] / T[0] + ou, zz[c[1]] / T[1] + oz) for c in cor],
                          (key, [(ss[c[0]], zz[c[1]]) for c in cor]),
                          [tone(band, k * weather(*c)) for c in cor])
        return wf

    def reveal(self, wf, s0, s1, z0, z1, depth, col=None, sides="LRTB", mat="plaster", front=0.0):
        """The four sides of a rectangular hole in wall frame wf, from `front` to `depth` behind the face."""
        A = lambda s, z, o: wf.P(s, z, -o)
        f, d, D = front, wf.d3(), depth
        if "L" in sides:
            self.poly([A(s0, z0, f), A(s0, z1, f), A(s0, z1, D), A(s0, z0, D)], mat, d, col=col)
        if "R" in sides:
            self.poly([A(s1, z0, f), A(s1, z1, f), A(s1, z1, D), A(s1, z0, D)], mat, mul(d, -1), col=col)
        if "T" in sides:
            self.poly([A(s0, z1, f), A(s1, z1, f), A(s1, z1, D), A(s0, z1, D)], mat, (0, 0, -1), col=col)
        if "B" in sides:
            self.poly([A(s0, z0, f), A(s1, z0, f), A(s1, z0, D), A(s0, z0, D)], mat, (0, 0, 1), col=col)

    # -------------------------------------------------------------------------- flat faces of any outline
    def sheet(self, fr, outer, n, holes=(), grooves=(), mat="plaster", col=None, seed=0, uv_swap=False, jd=None, jw=None,
              gk=0.42, inside=None, fine=0.0, lines=(), extra=()):
        """A plane face with holes and grooves. fr(a, b, out) -> 3D point; outer and holes: rings of (a, b); grooves:
        polylines of (a, b) cut in as V-shaped joints. col: colour or function (a, b) -> colour. inside: colour for the
        holes, which are then kept as coplanar polygons (LOD 1). fine: extra points on that spacing, for colour. lines: polylines
        that only split the mesh, for a change of colour. extra: more points inside the outline, e.g. of a terrain."""
        from mathutils import Vector
        from mathutils.geometry import delaunay_2d_cdt
        jd = self.JD if jd is None else jd
        w = (self.JW if jw is None else jw) / 2
        if self.lod:
            grooves, fine = (), 0.0
        pts, edges, centre = [], [], []

        def chain(q, closed):
            b = len(pts)
            pts.extend(q)
            for i in range(len(q) - (0 if closed else 1)):
                edges.append((b + i, b + (i + 1) % len(q)))

        chain(list(outer), True)
        for h in holes:
            chain(list(h), True)
        for g in grooves:
            q = [tuple(map(float, p)) for p in g]
            for first in (True, False):                      # a point just inside each end, so the groove has full depth
                a, b = (q[0], q[1]) if first else (q[-1], q[-2])
                l = math.hypot(b[0] - a[0], b[1] - a[1])
                if l > 0.3:
                    q.insert(1 if first else len(q) - 1, (a[0] + (b[0] - a[0]) * 0.06 / l, a[1] + (b[1] - a[1]) * 0.06 / l))
            for d in (-w, 0.0, w):
                chain(offset_line(q, d) if d else q, False)
            centre += [(q[i], q[i + 1]) for i in range(len(q) - 1)]
        for q in lines:
            chain([tuple(map(float, p)) for p in q], False)
        if fine:
            x0, x1 = min(p[0] for p in outer), max(p[0] for p in outer)
            y0, y1 = min(p[1] for p in outer), max(p[1] for p in outer)
            for i in range(1, int((x1 - x0) / fine) + 1):
                for j in range(1, int((y1 - y0) / fine) + 1):
                    x, y = x0 + i * fine, y0 + j * fine
                    if in_poly(x, y, outer) and all(seg_dist(x, y, *c) > 0.15 for c in centre) and not any(in_poly(x, y, h) for h in holes):
                        if min(seg_dist(x, y, outer[k], outer[(k + 1) % len(outer)]) for k in range(len(outer))) > 0.2:
                            pts.append((x, y))
        pts += [tuple(map(float, p)) for p in extra]
        vc, _, tris, _, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], edges, [], 0, 1e-5)
        vc = [(float(v[0]), float(v[1])) for v in vc]
        rim = [(r[i], r[(i + 1) % len(r)]) for r in holes for i in range(len(r))]
        out, vid = {}, {}
        for i, (a, b) in enumerate(vc):
            deep = centre and jd and min(seg_dist(a, b, *c) for c in centre) < 1e-3
            if deep and rim and min(seg_dist(a, b, *c) for c in rim) < 1e-3:
                deep = False
            out[i] = -jd if deep else 0.0
        T = tex.METERS.get(mat, (1.0, 1.0))
        ou, ov = rnd(seed, "su"), rnd(seed, "sv")
        key = self.island()
        f = col if callable(col) else (lambda a, b, c=(col or self.tint): c)

        def shaded(a, b, k):
            c = f(a, b)
            return tone(c, k) if k != 1.0 else c

        for t in tris:
            ca, cb = sum(vc[i][0] for i in t) / 3, sum(vc[i][1] for i in t) / 3
            if not in_poly(ca, cb, outer):
                continue
            hole = any(in_poly(ca, cb, h) for h in holes)
            if hole and inside is None:
                continue
            k = gk if centre and min(seg_dist(ca, cb, *c) for c in centre) < w else 1.0
            P3 = [fr(vc[i][0], vc[i][1], out[i]) for i in t]
            order = list(t) if dot(newell(P3), n) > 0 else list(t)[::-1]
            for i in order:
                if i not in vid:
                    vid[i] = self.vert(fr(vc[i][0], vc[i][1], out[i]))
            ab = [vc[i] for i in order]
            near = [(a + (ca - a) * 2e-3, b + (cb - b) * 2e-3) for a, b in ab]     # just inside: the right side of a colour edge
            uv = [((q[1] if uv_swap else q[0]) / T[0] + ou, (q[0] if uv_swap else q[1]) / T[1] + ov) for q in ab]
            if hole:
                cc = [inside(a, b) if callable(inside) else inside for a, b in near]
            else:
                cc = [shaded(a, b, k) for a, b in near]
            self.face([vid[i] for i in order], mat, False, uv, (key, ab), cc)

    def recess(self, fr, n, hole, depth, side_col, back_col, seed=0, mat="plaster"):
        """Reveals and back of a hole made by sheet(): hole = ring of (a, b), fr and n as for sheet()."""
        m = len(hole)
        ca, cb = sum(p[0] for p in hole) / m, sum(p[1] for p in hole) / m
        for i in range(m):
            a, b = hole[i], hole[(i + 1) % m]
            q = [fr(a[0], a[1], 0), fr(b[0], b[1], 0), fr(b[0], b[1], -depth), fr(a[0], a[1], -depth)]
            mid = mul(add(q[0], q[1]), 0.5)
            self.poly(q, mat, sub(fr(ca, cb, 0), mid), col=side_col)
        T = tex.METERS[mat]
        o = rnd(seed, "ru"), rnd(seed, "rv")
        self.poly([fr(a, b, -depth) for a, b in hole], mat, n, uv=[(a / T[0] + o[0], b / T[1] + o[1]) for a, b in hole], col=back_col)

    def tunnel(self, fr, hole, depth, col, mat="plaster"):
        """Only the reveals of a hole that goes right through a wall of thickness `depth`."""
        m = len(hole)
        ca, cb = sum(p[0] for p in hole) / m, sum(p[1] for p in hole) / m
        for i in range(m):
            a, b = hole[i], hole[(i + 1) % m]
            q = [fr(a[0], a[1], 0), fr(b[0], b[1], 0), fr(b[0], b[1], -depth), fr(a[0], a[1], -depth)]
            self.poly(q, mat, sub(fr(ca, cb, 0), mul(add(q[0], q[1]), 0.5)), col=col)

    # ------------------------------------------------------------------------------------- floors and stairs
    def deck(self, ring, z, col, du=0.0, dv=0.0, u0=0.0, v0=0.0, mat="paving", seed=0, lines=(), jw=0.014, jd=0.008, gk=0.6):
        """A floor with tooled joints every du, dv meters. z: height or function of (u, v). col: colour or function."""
        f = z if callable(z) else (lambda u, v: z)
        x0, x1 = min(p[0] for p in ring), max(p[0] for p in ring)
        y0, y1 = min(p[1] for p in ring), max(p[1] for p in ring)
        g = []
        if du:
            g += [[(u0 + du * k, y0 - 1), (u0 + du * k, y1 + 1)] for k in range(math.ceil((x0 + .1 - u0) / du), math.floor((x1 - .1 - u0) / du) + 1)]
        if dv:
            g += [[(x0 - 1, v0 + dv * k), (x1 + 1, v0 + dv * k)] for k in range(math.ceil((y0 + .1 - v0) / dv), math.floor((y1 - .1 - v0) / dv) + 1)]
        self.sheet(lambda a, b, o: (a, b, f(a, b) + o), ring, (0, 0, 1), grooves=g, mat=mat, col=col, seed=seed, jw=jw, jd=jd, gk=gk, lines=lines)

    def flight(self, v0, v1, u0, z0, n, r, t, col, nose, below=0, mat="paving", seed=0, edge=0.05, lip=0.035, g=1):
        """n risers climbing toward +u (g = -1: toward -u) from (u0, z0), n - 1 treads between them, each with a pale nosing
        strip. `below` extra steps go on under the ground. Returns the position of the top riser."""
        if self.lod:
            u1 = u0 + g * (n - 1) * t
            self.poly([(u0 - g * t * below, v0, z0 - r * below), (u0 - g * t * below, v1, z0 - r * below), (u1, v1, z0 + n * r), (u1, v0, z0 + n * r)], mat, (-g * r, 0, t), col=col)
            return u1
        W = (-1.0 * g, 0.0, 0.0)
        for i in range(-below, n):
            u, za, zb = u0 + g * i * t, z0 + i * r, z0 + (i + 1) * r
            k = 1.0 + 0.10 * (rnd(seed, "step", i) - 0.5)
            lo, hi, top = tone(col, 0.78 * k), tone(col, 0.92 * k), tone(col, k)
            off = (rnd(seed, "ou", i), rnd(seed, "ov", i))
            T = tex.METERS[mat]
            q = lambda pts: [((p[1]) / T[0] + off[0], (p[0] + p[2]) / T[1] + off[1]) for p in pts]
            face = [(u, v1, za), (u, v0, za), (u, v0, zb - lip), (u, v1, zb - lip)]
            self.poly(face, mat, W, uv=q(face), col=[lo, lo, hi, hi])
            strip = [(u, v1, zb - lip), (u, v0, zb - lip), (u, v0, zb), (u, v1, zb)]
            self.poly(strip, mat, W, uv=q(strip), col=tone(nose, k))
            if i < n - 1:
                e, f = u + g * edge, u + g * t
                a = [(u, v0, zb), (e, v0, zb), (e, v1, zb), (u, v1, zb)]
                self.poly(a, mat, (0, 0, 1), uv=q(a), col=tone(nose, k))
                b = [(e, v0, zb), (f, v0, zb), (f, v1, zb), (e, v1, zb)]
                self.poly(b, mat, (0, 0, 1), uv=q(b), col=[top, tone(col, 0.86 * k), tone(col, 0.86 * k), top])
        return u0 + g * (n - 1) * t

    # ------------------------------------------------------------------------------- copings and railings
    def coping(self, ring, z_in, z_top, t, col=None, top=None, mat="plaster", under=None):
        """Top and inside of a parapet along a counter-clockwise outer ring. t: thickness per edge (0 = no parapet
        there). Returns the inner ring, which is also the outline of the roof inside."""
        n = len(ring)
        t = [t] * n if not isinstance(t, (list, tuple)) else list(t)
        inner = inset(ring, t)
        c = col or self.tint
        ctop = top or tone(c, 0.97)
        for i in range(n):
            if not t[i]:
                continue
            a, b, ia, ib = ring[i], ring[(i + 1) % n], inner[i], inner[(i + 1) % n]
            self.poly([(*a, z_top), (*b, z_top), (*ib, z_top), (*ia, z_top)], mat, (0, 0, 1), col=ctop)
            if z_top - z_in > 0.01:
                m = (b[1] - a[1], -(b[0] - a[0]))
                self.poly([(*ia, z_in), (*ib, z_in), (*ib, z_top), (*ia, z_top)], mat, (-m[0], -m[1], 0),
                          col=[tone(c, 0.82), tone(c, 0.82), tone(c, 0.95), tone(c, 0.95)])
        return inner

    def planter(self, u0, u1, v0, v1, z0, z1, col, soil, t=0.18, skip="", drop=0.32, bands=None):
        """A hollow block with a rim and soil inside. skip: outer sides that other walls already cover."""
        if self.lod:
            self.box(u0, u1, v0, v1, z0, z1, "plaster", skip=skip + "B")
            return
        ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        old, self.tint = self.tint, col
        for k, i in (("S", 0), ("E", 1), ("N", 2), ("W", 3)):
            if k not in skip:
                a, b = ring[i], ring[(i + 1) % 4]
                self.pwall(a, b, z0, z1, dark=0.13, dirt=0.10, zg=z0, seed=("pl", round(u0, 2), round(v0, 2), k), smax=1.3, bands=bands)
        inner = self.coping(ring, z1 - drop, z1, t, col)
        self.tint = old
        self.flat(inner, z1 - drop, "paving", col=soil)

    def tube(self, path, r, mat="metal", n=6, col=None, caps=True):
        """A round bar along a 3D polyline with mitred bends."""
        if self.lod:
            return
        old = self.tint
        if col is not None:
            self.tint = col
        m = len(path)
        rings = []
        up = None
        for i in range(m):
            d = []
            if i > 0:
                d.append(norm(sub(path[i], path[i - 1])))
            if i < m - 1:
                d.append(norm(sub(path[i + 1], path[i])))
            ax = norm(d[0] if len(d) == 1 else add(d[0], d[1]))
            k = 1.0 / max(0.4, dot(ax, d[0]))
            if up is None:
                ref = (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)
                e1 = norm(cross(ref, ax))
            else:
                e1 = norm(sub(up, mul(ax, dot(up, ax))))
            up = e1
            e2 = cross(ax, e1)
            bend = norm(sub(d[1], d[0])) if len(d) == 2 and length(sub(d[1], d[0])) > 1e-6 else None
            ring = []
            for j in range(n):
                t = geo.TAU * j / n
                o = add(mul(e1, r * math.cos(t)), mul(e2, r * math.sin(t)))
                if bend is not None:
                    o = add(o, mul(bend, dot(o, bend) * (k - 1.0)))
                ring.append(add(path[i], o))
            rings.append(ring)
        self.loft(rings, mat, smooth=True)
        if caps:
            self.poly(rings[0][::-1], mat, sub(path[0], path[1]))
            self.poly(rings[-1], mat, sub(path[-1], path[-2]))
        self.tint = old

    def bar(self, wf, s0, s1, z0, z1, o0, o1, mat="paint", col=None, skip=""):
        old = self.tint
        if col is not None:
            self.tint = col
        self.wbox(wf, s0, s1, o0, o1, z0, z1, mat, skip=skip)
        self.tint = old

    def railing(self, a, b, z0, z1, col, step=0.115, mat="paint", posts=2):
        """Steel picket railing between two points: rails 50 x 30, pickets 16 square."""
        wf = WF(a, b)
        if self.lod:
            old, self.tint = self.tint, col
            for z in (z0, z1 - 0.10):
                self.poly([wf.P(0, z, 0), wf.P(wf.L, z, 0), wf.P(wf.L, z + 0.10, 0), wf.P(0, z + 0.10, 0)], mat, wf.n3())
            self.tint = old
            return wf
        self.bar(wf, 0, wf.L, z1 - 0.05, z1, -0.025, 0.025, mat, col, "LR")
        self.bar(wf, 0, wf.L, z0, z0 + 0.045, -0.015, 0.015, mat, col, "LR")
        n = max(2, int(round(wf.L / step)))
        for i in range(1, n):
            s = wf.L * i / n
            self.bar(wf, s - 0.008, s + 0.008, z0 + 0.045, z1 - 0.05, -0.008, 0.008, mat, col, "TB")
        for i in range(posts):
            s = 0.03 + (wf.L - 0.06) * i / max(1, posts - 1)
            self.bar(wf, s - 0.025, s + 0.025, z0 - 0.06, z1 - 0.05, -0.02, 0.02, mat, col, "TB")
        return wf

    def louvre(self, wf, s0, s1, z0, z1, col, back, pitch=0.125, depth=0.09, frame=0.05, slope=0.62):
        """A louvred opening already cut in wall frame wf: sloping blades in front of a dark back."""
        old = self.tint
        self.tint = back
        self.poly([wf.P(s0, z0, -depth), wf.P(s1, z0, -depth), wf.P(s1, z1, -depth), wf.P(s0, z1, -depth)], "matte", wf.n3())
        if self.lod:
            self.tint = old
            return
        self.reveal(wf, s0, s1, z0, z1, depth, tone(col, 0.6), mat="paint")
        n = max(2, int(round((z1 - z0) / pitch)))
        h = (z1 - z0) / n
        self.tint = col
        for i in range(n):
            zb = z0 + i * h
            o0, o1 = -0.012, -0.012 - h * slope
            self.poly([wf.P(s0, zb, o0), wf.P(s1, zb, o0), wf.P(s1, zb + h * 0.72, o1), wf.P(s0, zb + h * 0.72, o1)], "paint", add(wf.n3(), (0, 0, 0.5)))
            self.poly([wf.P(s0, zb - 0.012, o0), wf.P(s1, zb - 0.012, o0), wf.P(s1, zb, o0), wf.P(s0, zb, o0)], "paint", wf.n3())
        self.tint = old

    # ------------------------------------------------------------------------------------ glazing and doors
    def grid_window(self, wf, s0, s1, z0, z1, nx, ny, frame, glass, depth=0.10, bar=0.045, edge=0.055, pane=None):
        """A framed window of nx x ny panes whose glass lies `depth` behind the wall face. pane: name of the object that
        gets the glass (the bars stay with the building)."""
        depth = 0.0 if self.lod else depth
        old = self.tint
        g = -depth
        with self.obj(pane) if pane else contextlib.nullcontext():
            self.poly([wf.P(s0, z0, g), wf.P(s1, z0, g), wf.P(s1, z1, g), wf.P(s0, z1, g)], "glass", wf.n3(),
                      col=[tone(glass, 0.75), tone(glass, 0.9), tone(glass, 1.25), tone(glass, 1.1)])
        d = 0.045
        xs = [s0 + (s1 - s0) * i / nx for i in range(nx + 1)]
        zs = [z0 + (z1 - z0) * i / ny for i in range(ny + 1)]
        if self.lod:
            self.tint = frame
            for i, x in enumerate(xs):
                a, b = max(s0, x - 0.04), min(s1, x + 0.04)
                self.poly([wf.P(a, z0, g + .02), wf.P(b, z0, g + .02), wf.P(b, z1, g + .02), wf.P(a, z1, g + .02)], "paint", wf.n3())
            for i, z in enumerate(zs):
                a, b = max(z0, z - 0.04), min(z1, z + 0.04)
                self.poly([wf.P(s0, a, g + .025), wf.P(s1, a, g + .025), wf.P(s1, b, g + .025), wf.P(s0, b, g + .025)], "paint", wf.n3())
            self.tint = old
            return
        for i, x in enumerate(xs):
            h = edge if i in (0, nx) else bar / 2
            self.bar(wf, max(s0, x - h), min(s1, x + h), z0, z1, g, g + d, "paint", frame, "KTB")
        for i, z in enumerate(zs):
            h = edge if i in (0, ny) else bar / 2
            for k in range(nx):
                self.bar(wf, xs[k] + (edge if k == 0 else bar / 2), xs[k + 1] - (edge if k == nx - 1 else bar / 2),
                         max(z0, z - h), min(z1, z + h), g, g + d, "paint", frame, "KLR")

    def leaf(self, wf, s0, s1, z0, z1, o, hinge, frame, glass, panes=(2, 3), kick=0.26, stile=0.105, solid=False, thick=0.045):
        """One door leaf, its outer face `o` behind the wall face. hinge: "L" or "R" seen from outside. Both sides are
        modelled, so the leaf can be opened."""
        n = wf.n3()
        o = -0.01 if self.lod else o
        f, b = -o, -o - thick
        if self.lod:
            old, self.tint = self.tint, frame if solid else mix(frame, glass, 0.62)
            self.poly([wf.P(s0, z0, f), wf.P(s1, z0, f), wf.P(s1, z1, f), wf.P(s0, z1, f)], "paint", n)
            self.tint = old
            return
        bar = lambda *a: self.bar(wf, *a)
        if solid:
            bar(s0, s1, z0, z1, b, f, "paint", frame)
        else:
            bar(s0, s0 + stile, z0, z1, b, f, "paint", frame)
            bar(s1 - stile, s1, z0, z1, b, f, "paint", frame)
            bar(s0 + stile, s1 - stile, z0, z0 + kick, b, f, "paint", frame, "LR")
            bar(s0 + stile, s1 - stile, z1 - stile, z1, b, f, "paint", frame, "LR")
            a0, a1, c0, c1 = s0 + stile, s1 - stile, z0 + kick, z1 - stile
            m = (f + b) / 2
            for side in (1, -1):
                q = [wf.P(a0, c0, m + 0.004 * side), wf.P(a1, c0, m + 0.004 * side), wf.P(a1, c1, m + 0.004 * side), wf.P(a0, c1, m + 0.004 * side)]
                self.poly(q, "glass", mul(n, side), col=glass)
            for i in range(1, panes[0]):
                x = a0 + (a1 - a0) * i / panes[0]
                bar(x - 0.016, x + 0.016, c0, c1, b + 0.008, f - 0.008, "paint", frame, "TB")
            for i in range(1, panes[1]):
                z = c0 + (c1 - c0) * i / panes[1]
                bar(a0, a1, z - 0.016, z + 0.016, b + 0.006, f - 0.006, "paint", frame, "LR")
        x = s1 - 0.055 if hinge == "L" else s0 + 0.055       # pull handle on the free edge
        steel = (0.55, 0.55, 0.54)
        self.tube([wf.P(x, z0 + 0.95, f + 0.05), wf.P(x, z0 + 1.32, f + 0.05)], 0.011, "metal", 6, steel)
        for z in (z0 + 0.99, z0 + 1.28):
            bar(x - 0.008, x + 0.008, z - 0.008, z + 0.008, f, f + 0.05, "metal", steel, "K")

    # --------------------------------------------------------------------------------------------- emblems
    def emblem(self, wf, s, z, size, region, out=0.0):
        """One of the two atlas pictures as a square on a wall frame, centred on (s, z)."""
        h = size / 2
        q = [wf.P(s - h, z - h, out), wf.P(s + h, z - h, out), wf.P(s + h, z + h, out), wf.P(s - h, z + h, out)]
        self.poly(q, "fittings", wf.n3(), uv=[tex.region_uv(region, a, b) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], col=(1.0, 1.0, 1.0))

    # --------------------------------------------------------------------------------------------- letters
    def letters(self, text, fr, n, h, col, depth=0.05, mat="paint", back=False):
        """Plain block capitals drawn here (no font file). fr(x, y, out) -> 3D point, x from the left end of the line,
        y from the baseline. Returns the width."""
        x = 0.0
        old, self.tint = self.tint, col
        for ch in text:
            if ch == " ":
                x += 0.34 * h
                continue
            polys, w = GLYPHS[ch]
            for ring, hidden in polys:
                pts = [(x + a * h, b * h) for a, b in ring]
                self.poly([fr(a, b, depth) for a, b in pts], mat, n)
                if back:
                    self.poly([fr(a, b, 0.0) for a, b in pts], mat, mul(n, -1))
                if not self.lod:
                    m = len(pts)
                    for i in range(m):
                        if i in hidden:
                            continue
                        a, b = pts[i], pts[(i + 1) % m]
                        q = [fr(*a, 0.0), fr(*b, 0.0), fr(*b, depth), fr(*a, depth)]
                        t = sub(fr(*b, 0.0), fr(*a, 0.0))
                        self.poly(q, mat, cross(t, n))
            x += (w + 0.13) * h
        self.tint = old
        return x - 0.13 * h

    # --------------------------------------------------------------------------------------------- output
    def to_object(self, frame, materials, collection=None, tex_scale=None):
        obj = super().to_object(frame, materials, collection, tex_scale)
        by_part = [[] for _ in self.parts]
        for fi, pi in enumerate(self.fpart):
            by_part[pi].append(fi)
        for ob, fids in zip(self.objects, [f for f in by_part if f]):
            me = ob.data
            flat = np.array([x for fi in fids for c in self.fcol[fi] for x in (c[0], c[1], c[2], 1.0)], dtype=np.float32)
            if len(flat) != 4 * len(me.loops):
                raise RuntimeError("%s: %d colours for %d loops" % (ob.name, len(flat) // 4, len(me.loops)))
            ca = me.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="CORNER")
            ca.data.foreach_set("color", flat)
            me.color_attributes.active_color = ca
            me.color_attributes.render_color_index = 0
        return obj


def text_width(text, h):
    return sum(0.34 * h if c == " " else (GLYPHS[c][1] + 0.13) * h for c in text) - 0.13 * h


def _glyphs():
    """Capitals of a plain grotesque from straight strokes and arcs, height 1. Rings are counter-clockwise; the second
    item of each part lists edges shared with a neighbour (no side face there)."""
    s = 0.19                                                                 # stroke
    G = {}
    E = 0.60
    m0, m1 = 0.5 - s * 0.46, 0.5 + s * 0.46
    G["E"] = ([([(0, 0), (E, 0), (E, s * .92), (s, s * .92), (s, m0), (E * .93, m0), (E * .93, m1), (s, m1), (s, 1 - s * .92), (E, 1 - s * .92), (E, 1), (0, 1)], ())], E)
    w = 0.80
    G["V"] = ([([(w / 2 - s * .52, 0), (w / 2 + s * .52, 0), (w, 1), (w - s * 1.08, 1), (w / 2, s * 1.15), (s * 1.08, 1), (0, 1)], ())], w)
    w = 0.74
    G["N"] = ([([(0, 0), (s, 0), (s, .70), (w - s, 0), (w, 0), (w, 1), (w - s, 1), (w - s, .30), (s, 1), (0, 1)], ())], w)
    w = 0.66
    G["T"] = ([([(w / 2 - s / 2, 0), (w / 2 + s / 2, 0), (w / 2 + s / 2, 1 - s * .92), (w, 1 - s * .92), (w, 1), (0, 1), (0, 1 - s * .92), (w / 2 - s / 2, 1 - s * .92)], ())], w)
    w, k = 0.76, 14
    cx, cy, rx, ry = 0.40, 0.5, 0.40, 0.5
    a0, a1 = math.radians(42), math.radians(318)
    outer = [(cx + rx * math.cos(a0 + (a1 - a0) * i / k), cy + ry * math.sin(a0 + (a1 - a0) * i / k)) for i in range(k + 1)]
    ix, iy = rx - s, ry - s * .92
    inner = [(cx + ix * math.cos(a0 + (a1 - a0) * i / k), cy + iy * math.sin(a0 + (a1 - a0) * i / k)) for i in range(k + 1)]
    G["C"] = ([(outer + inner[::-1], ())], w)
    w, k = 0.70, 8
    top, low = 1.0, 0.42
    h, r0 = (top - low) / 2, 0.24
    cyb = (top + low) / 2
    xb = w - r0 - 0.03
    arc_o = [(xb + (r0 + .03) * math.sin(math.pi * i / k), cyb + h * math.cos(math.pi * i / k)) for i in range(k + 1)]     # clockwise, top to bottom
    hi = h - s * .90
    arc_i = [(xb + (r0 + .03 - s) * math.sin(math.pi * i / k), cyb + hi * math.cos(math.pi * i / k)) for i in range(k + 1)]
    bowl = [(s, top)] + [(s, top - s * .90)] + arc_i + [(s, low + s * .90), (s, low)] + arc_o[::-1]
    leg = [(s + .12, low), (w - s * 1.15, 0), (w, 0), (s + .12 + s * 1.15, low)]
    G["R"] = ([([(0, 0), (s, 0), (s, 1), (0, 1)], ()), (bowl, ()), (leg, ())], w)
    # A and S are not needed by "EVENT CENTER"
    return G


GLYPHS = _glyphs()
