"""Building kit of the Recreation Center, on top of blender/lib/geo.Mesh. Started from blender/landmarks/event_center/kit.py.

What it adds: a colour per face corner (exported as COLOR_0), world heights (P.BASE is subtracted once, in vert), frames of
vertical planes whose coordinate is the grid coordinate itself, plane faces of any outline with holes and grooves, glass
bands with printed panes, frames and louvres, the hinged metal flaps, railings, plain lettering and glazed doors.

Virtual materials paint, metal, glass, matte, satin, frost, lens all become the one material "fittings" (tex.py): their
UV0 points at a cell of its atlas and the vertex colour gives the colour.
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
from lib.geo import add, cross, dot, length, mul, newell, norm, sub  # noqa: E402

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


# ------------------------------------------------------------------------------------------------- plan geometry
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


def ring_offset(ring, d):
    """A closed ring moved d to its left (inward for a counter-clockwise ring)."""
    n = len(ring)
    q = offset_line([ring[-1]] + list(ring) + [ring[0]], d)
    return q[1:n + 1]


def resample(pts, step):
    """Points on a polyline at equal distances close to `step`, ends kept."""
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    total = sum(seg)
    n = max(1, int(round(total / step)))
    out, i, acc = [tuple(pts[0])], 0, 0.0
    for k in range(1, n):
        t = total * k / n
        while acc + seg[i] < t:
            acc += seg[i]
            i += 1
        f = (t - acc) / seg[i]
        out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f))
    return out + [tuple(pts[-1])]


def resample_n(pts, n):
    """n + 1 points at equal distances on a polyline."""
    total = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
    return resample(pts, total / n)


def smooth_line(pts, step):
    """A Catmull-Rom curve through the points, resampled."""
    q = [(2 * pts[0][0] - pts[1][0], 2 * pts[0][1] - pts[1][1])] + list(pts) + [(2 * pts[-1][0] - pts[-2][0], 2 * pts[-1][1] - pts[-2][1])]
    fine = []
    for i in range(1, len(q) - 2):
        for k in range(8):
            t = k / 8.0
            fine.append(tuple(0.5 * (2 * q[i][c] + (q[i + 1][c] - q[i - 1][c]) * t + (2 * q[i - 1][c] - 5 * q[i][c] + 4 * q[i + 1][c] - q[i + 2][c]) * t * t
                                     + (3 * q[i][c] - q[i - 1][c] - 3 * q[i + 1][c] + q[i + 2][c]) * t ** 3) for c in (0, 1)))
    return resample(fine + [tuple(pts[-1])], step)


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


def clip(ring, a, b):
    """The part of a polygon to the left of the line a -> b."""
    def side(p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    out = []
    for i in range(len(ring)):
        p, q = ring[i - 1], ring[i]
        sp, sq = side(p), side(q)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        if sq >= 0:
            out.append(q)
    return out


class Fr:
    """A vertical plane. A point is P(a, z, out): a along it, z height, out of the building."""

    def __init__(self, p, d, n):
        self.p, self.d, self.n = p, d, n

    def P(self, a, z, o=0.0):
        return (self.p[0] + self.d[0] * a + self.n[0] * o, self.p[1] + self.d[1] * a + self.n[1] * o, z)

    def n3(self):
        return (self.n[0], self.n[1], 0.0)

    def d3(self):
        return (self.d[0], self.d[1], 0.0)

    def shifted(self, o):
        return Fr((self.p[0] + self.n[0] * o, self.p[1] + self.n[1] * o), self.d, self.n)


def FN(v):
    """Faces north at this v; a = u."""
    return Fr((0.0, v), (1.0, 0.0), (0.0, 1.0))


def FS(v):
    return Fr((0.0, v), (1.0, 0.0), (0.0, -1.0))


def FW(u):
    """Faces west at this u; a = v."""
    return Fr((u, 0.0), (0.0, 1.0), (-1.0, 0.0))


def FE(u):
    return Fr((u, 0.0), (0.0, 1.0), (1.0, 0.0))


def AB(p, q, left=False):
    """From p to q, outside on the right (or on the left); a = distance from p. The length is .L."""
    du, dv = q[0] - p[0], q[1] - p[1]
    l = math.hypot(du, dv)
    d = (du / l, dv / l)
    f = Fr((float(p[0]), float(p[1])), d, (-d[1], d[0]) if left else (d[1], -d[0]))
    f.L = l
    return f


def rect(a0, a1, z0, z1):
    return [(a0, z0), (a1, z0), (a1, z1), (a0, z1)]


# ----------------------------------------------------------------------------------- texture coordinates on walls
def uv_stone(a, z):
    return (a / tex.METERS["stone"][0], (z - 0.35) / tex.METERS["stone"][1])


def uv_metal(a, z):
    return (a / tex.METERS["planks"][0], (z - P.PARAPET) / tex.METERS["planks"][1])


def uv_boards(a, z):
    """Vertical boards 0.41 m wide with horizontal joints every 1.85 m, one of them at 6.85."""
    return ((z - 6.85) / 3.70, a / tex.METERS["planks"][1])


def uv_ribs(a, z):
    """Ribbed siding: the same picture at 0.15 m a course, with long sheets."""
    return (a / 14.0, z / 1.55)


class Kit(geo.Mesh):
    JW, JD = 0.030, 0.015

    def __init__(self, name, lod=0):
        super().__init__(name, lod)
        self.fcol = []
        self.addons = set()        # faces that stand on a roof but are newer than the lidar: check.py ignores them
        self.tint = (1.0, 1.0, 1.0)

    # ------------------------------------------------------------------------------------------- basics
    def vert(self, p):
        return super().vert((p[0], p[1], p[2] - P.BASE))

    @contextlib.contextmanager
    def obj(self, name, origin=(0.0, 0.0, P.BASE)):
        """Faces built inside become part of the object `name`, whose origin is `origin` (u, v, world height)."""
        if self.lod:
            yield
            return
        prev = self._part
        hit = [i for i, p in enumerate(self.parts) if p["name"] == name]
        if hit:
            self._part = hit[0]
        else:
            self.parts.append({"name": name, "origin": (float(origin[0]), float(origin[1]), float(origin[2]) - P.BASE)})
            self._part = len(self.parts) - 1
        try:
            yield
        finally:
            self._part = prev

    def face(self, idx, mat, smooth=False, uv=None, isl=None, col=None):
        n = len(idx)
        spec = self.tint if col is None else col
        if callable(spec):
            cols = [spec((self.verts[i][0], self.verts[i][1], self.verts[i][2] + P.BASE)) for i in idx]
        elif isinstance(spec[0], (tuple, list)):
            cols = [tuple(c) for c in spec]
        else:
            cols = [spec] * n
        if self.lod:                                    # far model: no textures, colours only
            if mat == "stone":
                cols = [tuple(x * y for x, y in zip(c, tex.STONE_MEAN)) for c in cols]
            elif mat in tex.METERS:
                cols = [tone(c, tex.MEAN) for c in cols]
            uv, mat = None, "far_glass" if mat in ("glass", "clear", "water") else "far"
        elif mat in FIT:
            uv, mat = [tex.cell_uv(mat)] * n, "fittings"
        super().face(list(idx), mat, smooth, uv, isl)
        self.fcol.append(cols)

    def poly(self, pts, mat, n=None, smooth=False, uv=None, isl=None, col=None):
        """As geo.Mesh.poly, plus `col`: one colour, a function of the vertex position, or a list per corner."""
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in pts]
        per = isinstance(col, list)
        keep = [i for i in range(len(pts)) if length(sub(pts[i], pts[i - 1])) > 1e-6]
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

    def flat(self, ring, z, mat="conc", col=None, up=True, uvf=None):
        """A horizontal polygon; z = height or a function of (u, v)."""
        f = z if callable(z) else (lambda u, v: z)
        self.poly([(p[0], p[1], f(p[0], p[1])) for p in ring], mat, (0, 0, 1 if up else -1), uv=[uvf(*p) for p in ring] if uvf else None, col=col)

    def quad(self, fr, a0, a1, z0, z1, mat, col=None, o=0.0, uvf=None):
        q = rect(a0, a1, z0, z1)
        self.poly([fr.P(a, z, o) for a, z in q], mat, fr.n3(), uv=[uvf(a, z) for a, z in q] if uvf else None, col=col)

    def bar(self, fr, a0, a1, z0, z1, o0, o1, mat="paint", col=None, skip="", uvf=None):
        """Box in the frame of a plane. skip letters: L R (ends a0, a1), F front, K back, T, B."""
        d, n = fr.d3(), fr.n3()
        A = fr.P
        uv = (lambda q: [uvf(a, z) for a, z in q]) if uvf else (lambda q: None)
        if "F" not in skip:
            self.poly([A(a0, z0, o1), A(a1, z0, o1), A(a1, z1, o1), A(a0, z1, o1)], mat, n, uv=uv(rect(a0, a1, z0, z1)), col=col)
        if "K" not in skip:
            self.poly([A(a0, z0, o0), A(a1, z0, o0), A(a1, z1, o0), A(a0, z1, o0)], mat, mul(n, -1.0), uv=uv(rect(a0, a1, z0, z1)), col=col)
        if "L" not in skip:
            self.poly([A(a0, z0, o0), A(a0, z0, o1), A(a0, z1, o1), A(a0, z1, o0)], mat, mul(d, -1.0), uv=uv(rect(o0, o1, z0, z1)), col=col)
        if "R" not in skip:
            self.poly([A(a1, z0, o0), A(a1, z0, o1), A(a1, z1, o1), A(a1, z1, o0)], mat, d, uv=uv(rect(o0, o1, z0, z1)), col=col)
        if "T" not in skip:
            self.poly([A(a0, z1, o0), A(a1, z1, o0), A(a1, z1, o1), A(a0, z1, o1)], mat, (0, 0, 1), col=col)
        if "B" not in skip:
            self.poly([A(a0, z0, o0), A(a1, z0, o0), A(a1, z0, o1), A(a0, z0, o1)], mat, (0, 0, -1), col=col)

    def block(self, u0, u1, v0, v1, z0, z1, mat="conc", col=None, skip=""):
        old = self.tint
        if col is not None:
            self.tint = col
        self.box(u0, u1, v0, v1, z0, z1, mat, skip=skip)
        self.tint = old

    # -------------------------------------------------------------------------- flat faces of any outline
    def sheet(self, fr, outer, n, holes=(), grooves=(), mat="conc", col=None, seed=0, uvf=None, jd=None, jw=None, gk=0.42, inside=None,
              lines=(), extra=()):
        """A plane face with holes and grooves. fr(a, b, out) -> 3D point; outer and holes: rings of (a, b); grooves:
        polylines of (a, b) cut in as V-shaped joints. col: colour or function (a, b) -> colour. inside: colour for the
        holes, which are then kept as coplanar polygons (LOD 1). lines: polylines that only split the mesh, for a change of
        colour. extra: more points inside the outline. uvf(a, b): texture coordinates (default: meters from 0)."""
        from mathutils import Vector
        from mathutils.geometry import delaunay_2d_cdt
        jd = self.JD if jd is None else jd
        w = (self.JW if jw is None else jw) / 2
        if self.lod:
            grooves = ()
        pts, edges, centre = [], [], []

        def chain(q, closed):
            b = len(pts)
            pts.extend((float(x), float(y)) for x, y in q)
            for i in range(len(q) - (0 if closed else 1)):
                edges.append((b + i, b + (i + 1) % len(q)))

        chain(list(outer), True)
        for h in holes:
            chain(list(h), True)
        for g in grooves:
            for d in (-w, 0.0, w):
                chain(offset_line(g, d) if d else g, False)
            centre += [(g[i], g[i + 1]) for i in range(len(g) - 1)]
        for q in lines:
            chain(q, False)
        pts += [tuple(map(float, p)) for p in extra]
        vc, _, tris, _, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], edges, [], 0, 1e-5)
        vc = [(float(v[0]), float(v[1])) for v in vc]
        rim = [(r[i], r[(i + 1) % len(r)]) for r in holes for i in range(len(r))]
        out, vid = {}, {}
        for i, (a, b) in enumerate(vc):
            deep = bool(centre) and jd and min(seg_dist(a, b, *c) for c in centre) < 1e-3
            if deep and rim and min(seg_dist(a, b, *c) for c in rim) < 1e-3:
                deep = False
            out[i] = -jd if deep else 0.0
        T = tex.METERS.get(mat, (1.0, 1.0))
        uvf = uvf or (lambda a, b: (a / T[0], b / T[1]))
        key = self.island()
        f = col if callable(col) else (lambda a, b, c=(col or self.tint): c)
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
            cc = [inside] * 3 if hole else [tone(f(a, b), k) for a, b in near]
            self.face([vid[i] for i in order], mat, False, [uvf(*q) for q in ab], (key, ab), cc)

    def wall(self, fr, outer, mat, col=None, holes=(), uvf=None, inside=None, lines=(), o=0.0, dirt=None, grooves=(), jw=None):
        """A wall in a vertical frame. dirt: height of the ground, for a slightly soiled foot."""
        if uvf is None:
            uvf = {"stone": uv_stone, "planks": uv_metal}.get(mat)
        c = col or self.tint
        lines = list(lines)
        if dirt is not None and not self.lod:
            a0, a1 = min(p[0] for p in outer), max(p[0] for p in outer)
            lines.append([(a0 - 1, dirt + 0.45), (a1 + 1, dirt + 0.45)])

            def f(a, z):
                return tone(c, 1.0 - 0.17 * max(0.0, min(1.0, (dirt + 0.45 - z) / 0.45)))
        else:
            f = c
        self.sheet(lambda a, z, x: fr.P(a, z, x + o), outer, fr.n3(), holes=holes, mat=mat, col=f, uvf=uvf, inside=inside, lines=lines, grooves=grooves, jw=jw)

    def tunnel(self, fr, hole, depth, col, mat="conc", front=0.0, skip=()):
        """The reveals of a hole: hole = ring of (a, z), from `front` to `depth` behind the plane."""
        m = len(hole)
        ca, cz = sum(p[0] for p in hole) / m, sum(p[1] for p in hole) / m
        for i in range(m):
            if i in skip:
                continue
            a, b = hole[i], hole[(i + 1) % m]
            q = [fr.P(a[0], a[1], -front), fr.P(b[0], b[1], -front), fr.P(b[0], b[1], -depth), fr.P(a[0], a[1], -depth)]
            self.poly(q, mat, sub(fr.P(ca, cz), mul(add(q[0], q[1]), 0.5)), col=col)

    def ribbon(self, line, z0, z1, mat, col=None, left=False, uvf=None):
        """A wall along a polyline, outside on the right (or left). z0, z1: heights or functions of the point."""
        f0, f1 = (z if callable(z) else (lambda p, z=z: z) for z in (z0, z1))
        s = 0.0
        for a, b in zip(line, line[1:]):
            fr = AB(a, b, left)
            pts = [(*a, f0(a)), (*b, f0(b)), (*b, f1(b)), (*a, f1(a))]
            uv = [uvf(s, f0(a)), uvf(s + fr.L, f0(b)), uvf(s + fr.L, f1(b)), uvf(s, f1(a))] if uvf else None
            self.poly(pts, mat, fr.n3(), uv=uv, col=col)
            s += fr.L

    def strip(self, la, za, lb, zb, mat, n, col=None):
        """Quads between two polylines with the same number of points; za, zb: heights."""
        for i in range(len(la) - 1):
            self.poly([(*la[i], za), (*la[i + 1], za), (*lb[i + 1], zb), (*lb[i], zb)], mat, n, col=col)

    def coping(self, ring, z_in, z_top, t, col, mat="paint", face=0.10):
        """Top, inside face and a thin edge trim of a parapet along a counter-clockwise ring. t: thickness. z_in, z_top:
        heights or functions of (u, v). Returns the inner ring."""
        inner = ring_offset(ring, t)
        n = len(ring)
        zi = z_in if callable(z_in) else (lambda u, v: z_in)
        zt = z_top if callable(z_top) else (lambda u, v: z_top)
        for i in range(n):
            a, b, ia, ib = ring[i], ring[(i + 1) % n], inner[i], inner[(i + 1) % n]
            self.poly([(*a, zt(*a)), (*b, zt(*b)), (*ib, zt(*b)), (*ia, zt(*a))], mat, (0, 0, 1), col=col)
            m = (b[1] - a[1], -(b[0] - a[0]))
            self.poly([(*ia, zi(*ia)), (*ib, zi(*ib)), (*ib, zt(*b)), (*ia, zt(*a))], mat, (-m[0], -m[1], 0), col=tone(col, 0.9))
        return inner

    # ------------------------------------------------------------------------------------------------- tubes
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

    # ------------------------------------------------------------------------------------------ glass bands
    def band(self, fr, a0, a1, bars, seed, rows=P.ROWS, lo=None, hi=None, frost=(True, True), density=(0.9, 0.22, 0.18, 0.75), glass="glass_bands",
             blade=0.11, frame=None, ends=(True, True), pitch=9, cell0=0, bh=0.034):
        """A piece of a glass band in one plane: printed panes in the bottom and top row, clear glass between them, frame bars
        at `bars` and at every row, and thin white blades outside in runs of whole panes, dense where density is high.
        lo(z), hi(z): ends of the band at that height, for a slanted end."""
        import look as K
        frame = frame or K.MULLION
        lo = lo or (lambda z: a0)
        hi = hi or (lambda z: a1)
        i0, i1 = (1 if frost[0] else 0), (len(rows) - 2 if frost[1] else len(rows) - 1)
        shape = lambda z0, z1: [(lo(z0), z0), (hi(z0), z0), (hi(z1), z1), (lo(z1), z1)]
        a0, a1 = min(lo(z) for z in rows), max(hi(z) for z in rows)
        cells = sorted(set([a0] + [b for b in bars if a0 + 0.1 < b < a1 - 0.1] + [a1]))

        def pane(ring, x0, x1):                                  # a >= x0 and a <= x1
            return clip(clip(ring, (x0, 1.0), (x0, 0.0)), (x1, 0.0), (x1, 1.0))

        def put(ring, mat, o, col):
            if len(ring) > 2:
                self.poly([fr.P(a, z, o) for a, z in ring], mat, fr.n3(), col=col)

        if self.lod:
            from look import FROST, LOUVRE
            for r in range(len(rows) - 1):
                printed = (r == 0 and frost[0]) or (r == len(rows) - 2 and frost[1])
                if printed:
                    put(shape(rows[r], rows[r + 1]), "paint", 0.0, FROST)
                else:
                    d = density[min(r - i0, len(density) - 1)]
                    put(shape(rows[r], rows[r + 1]), "clear", 0.0, mix(tex.FAR_GLASS, LOUVRE, 0.42 * d))
            for z in rows[1:-1:2]:
                self.poly([fr.P(lo(z), z - .05, .04), fr.P(hi(z), z - .05, .04), fr.P(hi(z), z + .05, .04), fr.P(lo(z), z + .05, .04)], "paint", fr.n3(), col=frame)
            return
        for r in ([0] if frost[0] else []) + ([len(rows) - 2] if frost[1] else []):
            ring = shape(rows[r], rows[r + 1])
            for x0, x1 in zip(cells, cells[1:]):
                k = 1.0 + 0.07 * (rnd(seed, "f", r, x0) - 0.5)
                put(pane(ring, x0, x1), "frost", 0.0, tone(K.FROST, k))
        with self.obj(glass):
            put(shape(rows[i0], rows[i1]), "clear", 0.0, (1.0, 1.0, 1.0))
        w, d = 0.017, 0.050
        for x in cells[(0 if ends[0] else 1):(None if ends[1] else -1)]:
            zz = [z for z in rows if lo(z) - 1e-6 <= x <= hi(z) + 1e-6]
            if not zz:
                continue
            z0, z1 = min(zz), max(zz)
            for i in range(len(rows) - 1):                       # run on to the slanted end
                for g in (lo, hi):
                    ga, gb = g(rows[i]), g(rows[i + 1])
                    if (ga - x) * (gb - x) < 0:
                        t = rows[i] + (rows[i + 1] - rows[i]) * (x - ga) / (gb - ga)
                        z0, z1 = min(z0, t), max(z1, t)
            self.bar(fr, x - w, x + w, z0, z1, 0.0, d, "satin", frame, "KTB")
        for z in rows:
            h = 0.020
            self.bar(fr, lo(z), hi(z), z - h, z + h, 0.0, d + 0.012, "satin", K.TRANSOM, "KLR")
        o0, o1 = 0.13, 0.13 + blade
        for r in range(i0, i1):
            dn = density[min(r - i0, len(density) - 1)]
            for i in range(pitch):
                z = rows[r] + (rows[r + 1] - rows[r]) * (i + 0.5) / pitch
                start = None
                for c in range(len(cells)):
                    a = cells[c]
                    wave = 0.70 + 0.55 * rnd(seed, "w", r, (c + cell0) // 4)
                    here = c < len(cells) - 1 and rnd(seed, "b", r, i, (c + cell0) // (3 + int(4 * rnd(seed, "l", r, i)))) < dn * wave
                    if here and start is None:
                        start = a
                    if not here and start is not None:
                        s0, s1 = max(start, lo(z)), min(a, hi(z))
                        if s1 - s0 > 0.3:
                            self.blade(fr, s0, s1, z, o0, o1, K.LOUVRE, bh)
                        start = None

    def blade(self, fr, a0, a1, z, o0, o1, col, h=0.034):
        self.quad(fr, a0, a1, z - h / 2, z + h / 2, "paint", col, o=o1)
        self.poly([fr.P(a0, z + h / 2, o0), fr.P(a1, z + h / 2, o0), fr.P(a1, z + h / 2, o1), fr.P(a0, z + h / 2, o1)], "paint", (0, 0, 1), col=col)
        self.poly([fr.P(a0, z - h / 2, o0), fr.P(a1, z - h / 2, o0), fr.P(a1, z - h / 2, o1), fr.P(a0, z - h / 2, o1)], "paint", (0, 0, -1), col=tone(col, 0.8))
        self.poly([fr.P(a0, z - h / 2, o0), fr.P(a1, z - h / 2, o0), fr.P(a1, z + h / 2, o0), fr.P(a0, z + h / 2, o0)], "paint", mul(fr.n3(), -1.0), col=tone(col, 0.9))

    def flap(self, fr, a0, a1, z, h, kick, col, dark):
        """A piece of cladding hinged at its top edge and swung out at the bottom: light in front, dark underneath."""
        A = fr.P
        t = 0.03
        f = [A(a0, z, t), A(a1, z, t), A(a1, z - h, kick + t), A(a0, z - h, kick + t)]
        n = fr.n3()
        self.poly(f, "satin", add(n, (0, 0, 0.3)), col=col)
        b = [A(a0, z, 0.0), A(a1, z, 0.0), A(a1, z - h, kick), A(a0, z - h, kick)]
        self.poly(b, "matte", add(mul(n, -1), (0, 0, -0.5)), col=dark)
        if self.lod:
            return
        self.poly([f[3], f[2], b[2], b[3]], "matte", (0, 0, -1), col=dark)
        self.poly([A(a0, z, t), f[3], b[3], b[0]], "matte", mul(fr.d3(), -1), col=dark)
        self.poly([A(a1, z, t), f[2], b[2], b[1]], "matte", fr.d3(), col=dark)

    # --------------------------------------------------------------------------------------------- railings
    def glass_rail(self, line, z0, h, col, glass="glass_bands", left=False, post=1.5):
        """A frameless glass guard with a slim top rail."""
        for a, b in zip(line, line[1:]):
            fr = AB(a, b, left)
            if self.lod:
                continue
            with self.obj(glass):
                self.quad(fr, 0, fr.L, z0 + 0.04, z0 + h - 0.03, "clear", (1.0, 1.0, 1.0))
            self.bar(fr, 0, fr.L, z0 + h - 0.045, z0 + h, -0.022, 0.022, "metal", col, "LR")
            self.bar(fr, 0, fr.L, z0, z0 + 0.09, -0.03, 0.03, "metal", col, "LRB")
            n = max(1, int(round(fr.L / post)))
            for i in range(n + 1):
                x = fr.L * i / n
                self.bar(fr, x - 0.012, x + 0.012, z0, z0 + h - 0.04, -0.045, -0.02, "metal", col, "TB")

    # ----------------------------------------------------------------------------------------------- doors
    def leaf(self, fr, a0, a1, z0, z1, o, hinge, frame, glass, kick=0.26, stile=0.09, solid=False, thick=0.045, pull="bar"):
        """One door leaf, its outer face `o` behind the plane. hinge: 0 = at a0, 1 = at a1. Both sides are modelled."""
        n = fr.n3()
        f, b = -o, -o - thick
        if self.lod:
            self.quad(fr, a0, a1, z0, z1, "paint", frame if solid else mix(frame, glass, 0.7), o=0.012)
            return
        if solid:
            self.bar(fr, a0, a1, z0, z1, b, f, "paint", frame)
        else:
            self.bar(fr, a0, a0 + stile, z0, z1, b, f, "satin", frame)
            self.bar(fr, a1 - stile, a1, z0, z1, b, f, "satin", frame)
            self.bar(fr, a0 + stile, a1 - stile, z0, z0 + kick, b, f, "satin", frame, "LR")
            self.bar(fr, a0 + stile, a1 - stile, z1 - stile, z1, b, f, "satin", frame, "LR")
            m = (f + b) / 2
            for side in (1, -1):
                q = [fr.P(a, z, m + 0.004 * side) for a, z in rect(a0 + stile, a1 - stile, z0 + kick, z1 - stile)]
                self.poly(q, "glass", mul(n, side), col=[tone(glass, 0.8), tone(glass, 0.8), tone(glass, 1.2), tone(glass, 1.2)])
        x = a1 - 0.05 if hinge == 0 else a0 + 0.05
        import look as K
        for q, e in ((f, 1), (b, -1)):
            if pull == "bar":
                self.tube([fr.P(x, z0 + 0.75, q + 0.05 * e), fr.P(x, z0 + 1.55, q + 0.05 * e)], 0.013, "metal", 6, K.STEEL)
                for z in (z0 + 0.82, z0 + 1.48):
                    self.bar(fr, x - 0.008, x + 0.008, z - 0.008, z + 0.008, min(q, q + 0.05 * e), max(q, q + 0.05 * e), "metal", K.STEEL, "KF")
            else:
                self.bar(fr, x - 0.05, x + 0.05, z0 + 0.98, z0 + 1.02, min(q, q + 0.05 * e), max(q, q + 0.05 * e), "metal", K.STEEL)

    def doorway(self, reg, fr, a0, a1, z0, z1, name, objects, leads, source, leaves=2, depth=0.10, frame=None, glass=None, jamb=0.05, solid=False,
                transom=None, opens="out", back=0.09, kick=0.26, leaf=None, kind="swing", hinges=None, glass_obj="glass_bands"):
        """Frame and leaves in an opening that is already cut (a0..a1, z0..z1). transom: height of the bar over the leaves, with
        a glass pane above it. objects: one name, or one per leaf. Registers the door."""
        import look as K
        frame, glass = frame or K.DOORFRAME, glass or K.DOORGLASS
        top = (transom if transom else z1) - jamb
        b0, b1 = a0 + jamb, a1 - jamb
        o0, o1 = -depth - back, -depth + 0.03
        if not self.lod:
            for q in ((a0, b0, z0, z1), (b1, a1, z0, z1), (b0, b1, z1 - jamb, z1)) + (((b0, b1, top, top + jamb),) if transom else ()):
                self.bar(fr, *q, o0, o1, "satin", frame)
        if transom:
            if self.lod:
                self.quad(fr, b0, b1, top, z1, "clear", tex.FAR_GLASS, o=0.012)
            else:
                with self.obj(glass_obj):
                    self.quad(fr, b0, b1, top + jamb, z1 - jamb, "clear", (1.0, 1.0, 1.0), o=-depth - 0.03)
        w = (b1 - b0) / leaves
        rec = reg.door(self, fr, b0, b1, z0, top, id=name, leadsTo=leads, source=source, kind=kind)
        for i in range(leaves):
            x0, x1 = b0 + i * w + 0.003, b0 + (i + 1) * w - 0.003
            hinge = hinges[i] if hinges else (0 if i % 2 == 0 else 1)
            ob = objects if isinstance(objects, str) else objects[i]
            hp = fr.P(x0 if hinge == 0 else x1, z0 + 0.01, -depth - 0.0225)
            with self.obj(ob, hp):
                self.leaf(fr, x0, x1, z0 + 0.01, top - 0.004, depth, hinge, leaf or frame, glass, solid=solid, kick=kick, pull="lever" if solid else "bar")
            if rec is not None:
                rec["leaves"].append(dict(hinge=(hp[0], hp[1], z0 + 0.01), width=w - 0.006, height=top - z0 - 0.014, thickness=0.045, opens=opens, object=ob))
        return rec

    # --------------------------------------------------------------------------------------------- letters
    def letters(self, text, fr, n, h, col, depth=0.05, mat="paint", track=0.13):
        """Plain block capitals drawn here (no font file). fr(x, y, out) -> 3D point, x from the left end of the line,
        y from the baseline. Returns the width."""
        x = 0.0
        for ch in text:
            if ch == " ":
                x += 0.36 * h
                continue
            polys, w = GLYPHS[ch]
            for ring in polys:
                pts = [(x + a * h, b * h) for a, b in ring]
                self.poly([fr(a, b, depth) for a, b in pts], mat, n, col=col)
                if not self.lod:
                    m = len(pts)
                    for i in range(m):
                        a, b = pts[i], pts[(i + 1) % m]
                        t = sub(fr(*b, 0.0), fr(*a, 0.0))
                        self.poly([fr(*a, 0.0), fr(*b, 0.0), fr(*b, depth), fr(*a, depth)], mat, cross(t, n), col=col)
            x += (w + track) * h
        return x - track * h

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


def text_width(text, h, track=0.13):
    return sum(0.36 * h if c == " " else (GLYPHS[c][1] + track) * h for c in text) - track * h


def _glyphs():
    """Capitals of a plain grotesque, height 1, as strokes of one width. Rings are counter-clockwise."""
    s = 0.17
    e = s / 2

    def stroke(path):
        q = offset_line(path, -e) + offset_line(path, e)[::-1]
        area = sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q)))
        return q if area > 0 else q[::-1]

    def arc(cx, cy, rx, ry, a0, a1, k=8):
        return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / k)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / k))) for i in range(k + 1)]

    G = {}
    G["I"] = ([stroke([(e, 0), (e, 1)])], s)
    G["E"] = ([[(0, 0), (.58, 0), (.58, s), (s, s), (s, .42), (.52, .42), (.52, .42 + s), (s, .42 + s), (s, 1 - s), (.58, 1 - s), (.58, 1), (0, 1)]], .58)
    G["N"] = ([[(0, 0), (s, 0), (s, .68), (.72 - s, 0), (.72, 0), (.72, 1), (.72 - s, 1), (.72 - s, .32), (s, 1), (0, 1)]], .72)
    G["T"] = ([[(.33 - e, 0), (.33 + e, 0), (.33 + e, 1 - s), (.66, 1 - s), (.66, 1), (0, 1), (0, 1 - s), (.33 - e, 1 - s)]], .66)
    G["A"] = ([[(0, 0), (.18, 0), (.40, .78), (.62, 0), (.80, 0), (.50, 1), (.30, 1)], [(.235, .20), (.565, .20), (.525, .20 + .8 * s), (.275, .20 + .8 * s)]], .80)
    G["P"] = ([stroke([(e, 0), (e, 1)]), stroke([(s, 1 - e), (.36, 1 - e)] + arc(.36, .70, .215, .215, 90, -90)[1:-1] + [(.36, .485), (s, .485)])], .66)
    G["R"] = (G["P"][0] + [[(.30, .40), (.48, 0), (.68, 0), (.46, .43)]], .68)
    G["D"] = ([stroke([(e, 0), (e, 1)]), stroke([(s, 1 - e), (.28, 1 - e)] + arc(.28, .5, .345, .415, 90, -90, 10)[1:-1] + [(.28, e), (s, e)])], .71)
    G["U"] = ([stroke([(e, 1), (e, .33)] + arc(.36, .33, .275, .245, 180, 360, 10)[1:-1] + [(.72 - e, .33), (.72 - e, 1)])], .72)
    G["C"] = ([stroke(arc(.42, .5, .335, .415, 45, 315, 14))], .74)
    o = [stroke(arc(.42, .5, .335, .415, 90, 270, 9)), stroke(arc(.42, .5, .335, .415, -90, 90, 9))]
    G["O"] = (o, .84)
    G["Q"] = (o + [[(.46, .24), (.68, -.06), (.86, -.06), (.62, .28)]], .86)
    G["S"] = ([stroke(arc(.33, .725, .245, .19, 25, 250, 9) + arc(.33, .295, .25, .21, 80, -155, 9)[1:])], .66)
    return G


GLYPHS = _glyphs()
