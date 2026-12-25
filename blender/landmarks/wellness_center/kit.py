"""Building blocks for the Student Wellness Center on top of blender/lib/geo.py.

A `Model` holds one mesh builder. Every face carries an object tag, so it ends up as several named objects (static parts,
glass, doors, interior shell) that share one lightmap layout without overlap.
All coordinates are building grid (u, v, z), see params.py.
"""
import contextlib
import math

import numpy as np

import mats
from lib import geo
from lib.geo import WF, add, cross, dot, length, mul, newell, norm, sub

STATIC = "WC_Static"


class Builder(geo.Mesh):
    """geo.Mesh plus an object tag per face and optional UV projections per material."""

    def __init__(self, name, lod=0):
        super().__init__(name, lod)
        self.fobj = []
        self.obj = STATIC
        self.proj = {}

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if uv is None and mat in self.proj:
            fn = self.proj[mat]
            uv = [fn(self.verts[i]) for i in idx]
        super().face(idx, mat, smooth, uv, isl)
        self.fobj.append(self.obj)

    @contextlib.contextmanager
    def on(self, obj):
        """Faces made inside belong to the named object. LOD 1 is one single object."""
        old, self.obj = self.obj, (STATIC if self.lod else obj)
        try:
            yield
        finally:
            self.obj = old

    @contextlib.contextmanager
    def uvmap(self, mat, fn):
        old = self.proj.get(mat)
        self.proj[mat] = fn
        try:
            yield
        finally:
            if old is None:
                self.proj.pop(mat, None)
            else:
                self.proj[mat] = old

    # ---- output: one Blender object per tag
    def to_objects(self, frame, materials, collection, margin, pivots=None):
        """All tags share one lightmap layout (UV1). Logical material names become real ones here, see mats.py."""
        import bpy

        if not self.faces:
            return []
        self.finish(mats.TEX_SCALE, lightmap_margin=margin)
        pivots = pivots or {}
        real = [mats.resolve(n, self.lod) for n in self.mats]
        c, s = frame.c, frame.s
        co = np.array(self.verts, dtype=np.float64).reshape(-1, 3)
        world = np.empty_like(co)
        world[:, 0] = co[:, 0] * c - co[:, 1] * s
        world[:, 1] = co[:, 0] * s + co[:, 1] * c
        world[:, 2] = co[:, 2]
        groups = {}
        for i, tag in enumerate(self.fobj):
            groups.setdefault(tag, []).append(i)
        out = []
        for tag in sorted(groups, key=lambda t: (t != STATIC, t)):
            remap, verts, faces, fm, fs, u0, u1, tints, slots = {}, [], [], [], [], [], [], [], []

            def put(key, p):
                if key is None or key not in remap:
                    i = len(verts)
                    verts.append((p[0] - off[0], p[1] - off[1], p[2] - off[2]))
                    if key is None:
                        return i
                    remap[key] = i
                return remap[key]
            off = (0.0, 0.0, 0.0)
            piv = pivots.get(tag)
            if piv:
                off = (piv[0] * c - piv[1] * s, piv[0] * s + piv[1] * c, piv[2])
            tinted = False
            for fi in groups[tag]:
                name, cell, tint, band = real[self.fmat[fi]]
                if name not in slots:
                    slots.append(name)
                loops = [(vi, world[vi], (0.0, 0.0) if cell else self._uv0[fi][k], self._uv1[fi][k]) for k, vi in enumerate(self.faces[fi])]
                for piece in ([loops] if band is None else atlas_split(loops, band)):
                    faces.append([put(lp[0], lp[1]) for lp in piece])
                    fm.append(slots.index(name))
                    fs.append(self.fsmooth[fi])
                    u0.extend([cell] * len(piece) if cell else [lp[2] for lp in piece])
                    u1.extend(lp[3] for lp in piece)
                    tints.extend([(*(tint or (1.0, 1.0, 1.0)), 1.0)] * len(piece))
                    tinted = tinted or tint is not None
            me = bpy.data.meshes.new(tag)
            me.from_pydata(verts, [], faces)
            me.update()
            for name in slots:
                me.materials.append(materials[name])
            me.polygons.foreach_set("material_index", np.array(fm, dtype=np.int32))
            me.polygons.foreach_set("use_smooth", np.array(fs, dtype=bool))
            l0 = me.uv_layers.new(name="UVMap")
            l1 = me.uv_layers.new(name="Lightmap")
            if len(me.loops) != len(u0) or len(me.loops) != len(u1):
                raise RuntimeError("%s: UV count does not match the loops" % tag)
            l0.data.foreach_set("uv", np.array(u0, dtype=np.float32).ravel())
            l1.data.foreach_set("uv", np.array(u1, dtype=np.float32).ravel())
            me.uv_layers.active = l0
            l0.active_render = True
            if tinted:
                ca = me.color_attributes.new(name="Tint", type="FLOAT_COLOR", domain="CORNER")
                ca.data.foreach_set("color", np.array(tints, dtype=np.float32).ravel())
                me.color_attributes.active_color = ca
            me.validate(verbose=False)
            me.update()
            ob = bpy.data.objects.new(tag, me)
            ob.location = off
            collection.objects.link(ob)
            out.append(ob)
        return out


def _mix(a, b, t):
    return (None, tuple(a[1][i] + (b[1][i] - a[1][i]) * t for i in range(3)),
            tuple(a[2][i] + (b[2][i] - a[2][i]) * t for i in range(2)), tuple(a[3][i] + (b[3][i] - a[3][i]) * t for i in range(2)))


def _clip(poly, k, keep_above):
    """Part of a convex loop polygon with v >= k (or <= k)."""
    out = []
    for i, b in enumerate(poly):
        a = poly[i - 1]
        da, db = (a[2][1] - k, b[2][1] - k) if keep_above else (k - a[2][1], k - b[2][1])
        if (da > 0) != (db > 0) and abs(da - db) > 1e-12:
            t = da / (da - db)
            if 1e-6 < t < 1 - 1e-6:
                out.append(_mix(a, b, t))
        if db >= -1e-9:
            out.append(b)
    return out


def _convex(poly):
    p = [x[2] for x in poly]
    sign = 0
    for i in range(len(p)):
        a, b, c = p[i - 2], p[i - 1], p[i]
        z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(z) > 1e-9:
            if sign and (z > 0) != (sign > 0):
                return False
            sign = 1 if z > 0 else -1
    return True


def atlas_split(loops, band):
    """Cut a face at whole numbers of its texture's V and move every piece into band (v0, height) of the atlas. U still
    wraps, so one texture can hold several tiling surfaces on top of each other."""
    v0, h = band
    todo = [loops]
    if len(loops) > 4 or not _convex(loops):
        from mathutils import Vector
        from mathutils.geometry import tessellate_polygon
        if not _convex(loops):
            todo = [[loops[i] for i in tri] for tri in tessellate_polygon([[Vector(lp[1]) for lp in loops]])]
            n = newell([lp[1] for lp in loops])
            todo = [t if dot(newell([lp[1] for lp in t]), n) > 0 else t[::-1] for t in todo]
    out = []
    for poly in todo:
        lo, hi = min(lp[2][1] for lp in poly), max(lp[2][1] for lp in poly)
        for k in range(int(math.floor(lo + 1e-6)), max(int(math.floor(lo + 1e-6)) + 1, int(math.ceil(hi - 1e-6)))):
            p = _clip(poly, k, True) if lo < k - 1e-6 else poly
            p = _clip(p, k + 1, False) if hi > k + 1 + 1e-6 else p
            if len(p) < 3 or length(newell([lp[1] for lp in p])) < 1e-9:
                continue
            out.append([(lp[0], lp[1], (lp[2][0], v0 + h * min(max(lp[2][1] - k, 0.0015), 0.9985)), lp[3]) for lp in p])
    return out


# ------------------------------------------------------------------------------------------------- small 2D helpers
def unit(a, b):
    d = (b[0] - a[0], b[1] - a[1])
    n = math.hypot(*d)
    return (d[0] / n, d[1] / n), n


def offset_path(pts, d):
    """Polyline moved to the right of travel by d (miter joints)."""
    n = len(pts)
    out = []
    for i in range(n):
        if i == 0:
            t, _ = unit(pts[0], pts[1])
            out.append((pts[0][0] + t[1] * d, pts[0][1] - t[0] * d))
        elif i == n - 1:
            t, _ = unit(pts[-2], pts[-1])
            out.append((pts[-1][0] + t[1] * d, pts[-1][1] - t[0] * d))
        else:
            a, _ = unit(pts[i - 1], pts[i])
            b, _ = unit(pts[i], pts[i + 1])
            na, nb = (a[1], -a[0]), (b[1], -b[0])
            m = (na[0] + nb[0], na[1] + nb[1])
            k = d * 2.0 / max(0.2, m[0] * m[0] + m[1] * m[1])
            out.append((pts[i][0] + m[0] * k, pts[i][1] + m[1] * k))
    return out


def lerp(a, b, t):
    return a + (b - a) * t


def frange(a, b, step):
    """a, a+step, ... b with the step adjusted to fit a whole number of times."""
    n = max(1, int(round(abs(b - a) / step)))
    return [a + (b - a) * i / n for i in range(n + 1)]


def clip_rect(ring, x0, x1, y0, y1):
    """Part of a 2D polygon inside a rectangle (Sutherland-Hodgman)."""
    out = [tuple(p) for p in ring]
    for ax, k, sg in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        src, out = out, []
        for i, b in enumerate(src):
            a = src[i - 1]
            da, db = (a[ax] - k) * sg, (b[ax] - k) * sg
            if (da > 1e-9) != (db > 1e-9) and abs(da - db) > 1e-12:
                t = da / (da - db)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            if db > 1e-9:
                out.append(b)
        if len(out) < 3:
            return []
    res = [p for i, p in enumerate(out) if math.dist(p, out[i - 1]) > 1e-4]
    area = sum(res[i - 1][0] * p[1] - p[0] * res[i - 1][1] for i, p in enumerate(res)) / 2
    return res if len(res) > 2 and abs(area) > 1e-3 else []


class Model:
    def __init__(self, lod=0):
        self.lod = lod
        self.s = Builder("wellness_center", lod)
        self.g = self.s       # glass goes through the same builder, tagged with its own object names
        self.pivots = {}
        self.leaves = []      # door leaves for dims.json

    # ------------------------------------------------------------------------------------------ surfaces and panels
    def pmap(self, wf, pw, ph, s0=0.0, z0=0.0, mat="panel", cells=4):
        """UV projection that puts panel joints of the 4 x 4 panel texture every pw metres from s0 and ph from z0."""
        d, p0 = wf.d, wf.p0

        def fn(p):
            s = (p[0] - p0[0]) * d[0] + (p[1] - p0[1]) * d[1]
            return ((s - s0) / (pw * cells), (p[2] - z0) / (ph * cells))
        return self.s.uvmap(mat, fn)

    def hmap(self, origin, along, pw, ph, mat="panel", cells=4):
        """The same for a horizontal surface: joints run along `along` and across it."""
        al = (math.cos(along), math.sin(along))

        def fn(p):
            x, y = p[0] - origin[0], p[1] - origin[1]
            return ((x * al[0] + y * al[1]) / (pw * cells), (-x * al[1] + y * al[0]) / (ph * cells))
        return self.s.uvmap(mat, fn)

    def polar(self, centre, r0, pw, ph, sign=1.0, mat="panel", cells=4, phi0=0.0):
        """Joints radial to a circle, every pw metres of arc at radius r0, and concentric every ph metres."""
        def fn(p):
            x, y = p[0] - centre[0], (p[1] - centre[1]) * sign
            return ((math.atan2(x, y) - phi0) * r0 / (pw * cells), (math.hypot(x, y) - r0) / (ph * cells))
        return self.s.uvmap(mat, fn)

    def pwall(self, p0, p1, z0, z1, pw, ph, mat="panel", s0=0.0, zj=None, ops=(), top=None):
        """Flat panelled wall from p0 to p1, outside on the right."""
        wf = WF(p0, p1)
        pw = wf.L / max(1, round(wf.L / pw)) if s0 == 0.0 else pw
        with self.pmap(wf, pw, ph, s0, z0 if zj is None else zj, mat):
            self.s.wall(wf, z0, z1, mat, ops=ops, top=top)
        return wf

    def rbwall(self, p0, p1, z0, z1, row, plen, mat="white", holes=(), seed=0):
        """Running-bond panel wall: rows `row` high, panels `plen` long, every other row shifted by half a panel.
        holes: (s0, s1, z0, z1) left open."""
        wf = WF(p0, p1)
        n = max(1, int(round((z1 - z0) / row)))
        h = (z1 - z0) / n
        if self.lod:
            self._row(wf, 0.0, wf.L, z0, z1, mat, holes, None)
            return wf
        for i in range(n):
            a, b = z0 + h * i, z0 + h * (i + 1)
            shift = (0.5 * (i % 2) + ((i * 7 + seed) % 5) * 0.08) * plen
            k = (i * 3 + seed) % 4

            def fn(p, a=a, shift=shift, k=k):
                s = (p[0] - wf.p0[0]) * wf.d[0] + (p[1] - wf.p0[1]) * wf.d[1]
                return ((s + shift) / (plen * 4), ((p[2] - a) / h + k) / 4)
            with self.s.uvmap(mat, fn):
                self._row(wf, 0.0, wf.L, a, b, mat, holes, None)
        return wf

    def _row(self, wf, s0, s1, a, b, mat, holes, _):
        """One horizontal strip of wall with rectangular holes taken out."""
        nrm = wf.n3()
        zc = sorted({a, b} | {z for h in holes for z in h[2:4] if a < z < b})
        for z0, z1 in zip(zc[:-1], zc[1:]):
            mid = (z0 + z1) / 2
            cuts = sorted((max(s0, h[0]), min(s1, h[1])) for h in holes if h[2] < mid < h[3] and h[1] > s0 and h[0] < s1)
            x = s0
            for c0, c1 in cuts + [(s1, s1)]:
                if c0 - x > 1e-6:
                    self.s.poly([wf.P(x, z0), wf.P(c0, z0), wf.P(c0, z1), wf.P(x, z1)], mat, nrm)
                x = max(x, c1)

    def flat(self, ring, z, mat, up=True):
        """Horizontal polygon without holes."""
        self.s.poly([(p[0], p[1], z) for p in ring], mat, (0, 0, 1 if up else -1))

    def flat_holes(self, outer, holes, z, mat, up=True):
        """Horizontal polygon with holes, triangulated."""
        from mathutils import Vector
        from mathutils.geometry import tessellate_polygon
        loops = [outer] + list(holes)
        pts = [p for lp in loops for p in lp]
        for tri in tessellate_polygon([[Vector((p[0], p[1], 0.0)) for p in lp] for lp in loops]):
            self.s.poly([(pts[i][0], pts[i][1], z) for i in tri], mat, (0, 0, 1 if up else -1))

    def ribbon(self, a, b, za, zb, mat, n):
        """Quads between two polylines of equal length at heights za and zb; n = normal hint per call or None."""
        for i in range(len(a) - 1):
            self.s.poly([(*a[i], za), (*a[i + 1], za), (*b[i + 1], zb), (*b[i], zb)], mat, n)

    def ribbon_v(self, pts, z0, z1, mat, out=0.0, builder=None):
        """Vertical skin along a polyline, outside on the right. z0, z1: numbers or one value per point."""
        b = builder or self.s
        q = offset_path(pts, out) if out else pts
        for i in range(len(q) - 1):
            zb0, zb1 = (z0[i], z0[i + 1]) if isinstance(z0, (list, tuple)) else (z0, z0)
            zt0, zt1 = (z1[i], z1[i + 1]) if isinstance(z1, (list, tuple)) else (z1, z1)
            t, _ = unit(q[i], q[i + 1])
            b.poly([(*q[i], zb0), (*q[i + 1], zb1), (*q[i + 1], zt1), (*q[i], zt0)], mat, (t[1], -t[0], 0.0))

    def wall_path(self, pts, t, z0, z1, mat, top=None, ends=True, side="c"):
        """Free-standing wall of thickness t along a polyline. side: c centred, l the line is its right face, r its left.
        z1: number or list per point."""
        a, b = {"c": (t / 2, -t / 2), "l": (0.0, -t), "r": (t, 0.0)}[side]
        R, L = offset_path(pts, a), offset_path(pts, b)
        zt = list(z1) if isinstance(z1, (list, tuple)) else [z1] * len(pts)
        zb = list(z0) if isinstance(z0, (list, tuple)) else [z0] * len(pts)
        self.ribbon_v(R, zb, zt, mat)
        self.ribbon_v(L[::-1], zb[::-1], zt[::-1], mat)
        for i in range(len(pts) - 1):
            self.s.poly([(*R[i], zt[i]), (*R[i + 1], zt[i + 1]), (*L[i + 1], zt[i + 1]), (*L[i], zt[i])], top or mat, (0, 0, 1))
        if ends:
            for i, j in ((0, 1), (-1, -2)):
                d, _ = unit(pts[j], pts[i])
                self.s.poly([(*R[i], zb[i]), (*L[i], zb[i]), (*L[i], zt[i]), (*R[i], zt[i])], mat, (d[0], d[1], 0.0))

    def obox(self, p0, p1, w, z0, z1, mat, off=0.0, caps=True, top=True, bottom=True, sides=True):
        """Box along p0 -> p1, w wide, its centre line `off` to the right of the line."""
        d, L = unit(p0, p1)
        r = (d[1], -d[0])
        a0, a1 = off + w / 2, off - w / 2

        def P(p, o, z):
            return (p[0] + r[0] * o, p[1] + r[1] * o, z)
        S = self.s
        if sides:
            S.poly([P(p0, a0, z0), P(p1, a0, z0), P(p1, a0, z1), P(p0, a0, z1)], mat, (r[0], r[1], 0))
            S.poly([P(p0, a1, z0), P(p1, a1, z0), P(p1, a1, z1), P(p0, a1, z1)], mat, (-r[0], -r[1], 0))
        if caps:
            S.poly([P(p0, a0, z0), P(p0, a1, z0), P(p0, a1, z1), P(p0, a0, z1)], mat, (-d[0], -d[1], 0))
            S.poly([P(p1, a0, z0), P(p1, a1, z0), P(p1, a1, z1), P(p1, a0, z1)], mat, (d[0], d[1], 0))
        if top:
            S.poly([P(p0, a0, z1), P(p1, a0, z1), P(p1, a1, z1), P(p0, a1, z1)], mat, (0, 0, 1))
        if bottom:
            S.poly([P(p0, a0, z0), P(p1, a0, z0), P(p1, a1, z0), P(p0, a1, z0)], mat, (0, 0, -1))

    def beam(self, a, b, w, h, mat, caps=False):
        """Rectangular bar between two 3D points, w across, h high (rails, blades, braces)."""
        ax = norm(sub(b, a))
        side = norm(cross(ax, (0.0, 0.0, 1.0))) if abs(ax[2]) < 0.98 else (1.0, 0.0, 0.0)
        up = cross(side, ax)
        c = [add(mul(side, sx * w / 2), mul(up, sy * h / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i + 1) % 4
            nrm = add(c[i], c[j])
            self.s.poly([add(a, c[i]), add(a, c[j]), add(b, c[j]), add(b, c[i])], mat, nrm)
        if caps:
            self.s.poly([add(a, x) for x in c], mat, mul(ax, -1.0))
            self.s.poly([add(b, x) for x in c], mat, ax)

    # -------------------------------------------------------------------------------------------------- glass walls
    def curtain(self, pts, z0, z1, step=1.5, transoms=(), glass="glass", mat="metal_dark", obj=None, vw=0.06, vd=0.14,
                tw=0.06, gaps=(), first=True, last=True, base=0.12, head=0.0, proud=0.03, zone=None):
        """Curtain wall along a polyline, outside on the right.

        z0: number or function(u, v) for the sill line. step: mullion spacing (adjusted to fit each segment).
        gaps: (d0, d1, ztop) stretches along the path where glass and mullions start at ztop (door units).
        base / head: height of the bottom / top rail. proud: how far the frame stands in front of the glass."""
        zf = z0 if callable(z0) else (lambda u, v: z0)
        dist = 0.0
        tag = obj or ("WC_Glass" if glass in mats.GLASS else self.s.obj)
        n_seg = len(pts) - 1
        for k in range(n_seg):
            wf = WF(pts[k], pts[k + 1])
            n = max(1, int(round(wf.L / step)))
            cuts = [wf.L * i / n for i in range(n + 1)]
            local = [(a - dist, b - dist, t) for a, b, t in gaps if b > dist + 1e-6 and a < dist + wf.L - 1e-6]
            xs = sorted(set([0.0, wf.L] + ([] if self.lod else cuts) + [min(max(x, 0.0), wf.L) for g in local for x in g[:2]]))
            for a, b in zip(xs[:-1], xs[1:]):
                if b - a < 1e-4:
                    continue
                mid = (a + b) / 2
                over = [g for g in local if g[0] - 1e-6 < mid < g[1] + 1e-6]
                pa, pb = wf.P(a, 0), wf.P(b, 0)
                za = over[0][2] if over else zf(pa[0], pa[1])
                zb = over[0][2] if over else zf(pb[0], pb[1])
                with self.g.on(tag):
                    self.g.poly([wf.P(a, za), wf.P(b, zb), wf.P(b, z1), wf.P(a, z1)], glass, wf.n3())
                if self.lod:
                    continue
                if base > 0 and not over:
                    self._rail(wf, a, b, za - 0.02, zb - 0.02, base + 0.02, mat, proud, vd)
                if head > 0:
                    self._rail(wf, a, b, z1 - head, z1 - head, head, mat, proud, vd)
                for t in transoms:
                    if t > max(za, zb) + 0.05 and t < z1 - 0.05:
                        self._rail(wf, a, b, t - tw / 2, t - tw / 2, tw, mat, proud, vd)
            if not self.lod:
                for i, x in enumerate(cuts):
                    if (k > 0 and i == 0) or (k == 0 and i == 0 and not first) or (k == n_seg - 1 and i == n and not last):
                        continue
                    over = [g for g in local if g[0] + 0.05 < x < g[1] - 0.05]
                    p = wf.P(x, 0)
                    zb = over[0][2] if over else zf(p[0], p[1])
                    self._post(wf, x, zb, z1, vw, mat, proud + 0.012, vd)
            dist += wf.L

    def _rail(self, wf, a, b, za, zb, h, mat, proud, depth):
        S, n = self.s, wf.n3()
        o0, o1 = proud, proud - depth
        S.poly([wf.P(a, za, o0), wf.P(b, zb, o0), wf.P(b, zb + h, o0), wf.P(a, za + h, o0)], mat, n)
        S.poly([wf.P(a, za, o1), wf.P(b, zb, o1), wf.P(b, zb + h, o1), wf.P(a, za + h, o1)], mat, mul(n, -1.0))
        S.poly([wf.P(a, za + h, o0), wf.P(b, zb + h, o0), wf.P(b, zb + h, o1), wf.P(a, za + h, o1)], mat, (0, 0, 1))
        S.poly([wf.P(a, za, o0), wf.P(b, zb, o0), wf.P(b, zb, o1), wf.P(a, za, o1)], mat, (0, 0, -1))

    def _post(self, wf, s, z0, z1, w, mat, proud, depth):
        S, n, d = self.s, wf.n3(), wf.d3()
        o0, o1, a, b = proud, proud - depth, s - w / 2, s + w / 2
        S.poly([wf.P(a, z0, o0), wf.P(b, z0, o0), wf.P(b, z1, o0), wf.P(a, z1, o0)], mat, n)
        S.poly([wf.P(a, z0, o1), wf.P(b, z0, o1), wf.P(b, z1, o1), wf.P(a, z1, o1)], mat, mul(n, -1.0))
        S.poly([wf.P(a, z0, o0), wf.P(a, z0, o1), wf.P(a, z1, o1), wf.P(a, z1, o0)], mat, mul(d, -1.0))
        S.poly([wf.P(b, z0, o0), wf.P(b, z0, o1), wf.P(b, z1, o1), wf.P(b, z1, o0)], mat, d)

    # -------------------------------------------------------------------------------------------------------- doors
    def leaf(self, wf, s0, s1, z0, z1, out, glass="glass", mat="metal", rail=1.02, t=0.045, bar=True, pane=None):
        """One glazed door leaf: stiles 0.09, bottom rail 0.25, a mid rail, glass, a push bar on both sides."""
        st, S = 0.09, self.s
        n = wf.n3()
        rows = [(z0, z0 + 0.25), (z1 - 0.11, z1)] + ([(z0 + rail - 0.045, z0 + rail + 0.045)] if rail else [])
        for o, nn in ((out + t / 2, n), (out - t / 2, mul(n, -1.0))):
            for a, b in ((s0, s0 + st), (s1 - st, s1)):
                S.poly([wf.P(a, z0, o), wf.P(b, z0, o), wf.P(b, z1, o), wf.P(a, z1, o)], mat, nn)
            for a, b in rows:
                S.poly([wf.P(s0 + st, a, o), wf.P(s1 - st, a, o), wf.P(s1 - st, b, o), wf.P(s0 + st, b, o)], mat, nn)
        d = wf.d3()
        for x, dd in ((s0, mul(d, -1.0)), (s1, d)):
            S.poly([wf.P(x, z0, out + t / 2), wf.P(x, z0, out - t / 2), wf.P(x, z1, out - t / 2), wf.P(x, z1, out + t / 2)], mat, dd)
        with self.g.on(pane or S.obj):
            self.g.poly([wf.P(s0 + st, z0 + 0.25, out), wf.P(s1 - st, z0 + 0.25, out), wf.P(s1 - st, z1 - 0.11, out),
                         wf.P(s0 + st, z1 - 0.11, out)], glass, n)
        if bar and not rail:
            for o in (out + 0.07, out - 0.07):
                self.beam(wf.P(s0 + 0.12, z0 + 1.02, o), wf.P(s1 - 0.12, z0 + 1.02, o), 0.03, 0.03, mat)

    def door_unit(self, wf, s0, s1, z0, z1, name, kind="swing", leaves=2, side=0.0, split=False, mat="metal", glass="glass",
                  jamb=0.07, header=0.10, depth=0.14, rail=1.02, obj=None):
        """Door set in a wall line: frame and side lights are static, all leaves of the unit are one named object.

        kind: "slide" (leaves between fixed side lights of width `side`) or "swing". obj: object shared by several units.
        split: one object per leaf. The object's origin is the middle of the sill (the hinge or leaf middle when split);
        every single leaf with its hinge line goes into dims.json."""
        if self.lod:
            with self.g.on("WC_Glass"):
                self.g.poly([wf.P(s0, z0), wf.P(s1, z0), wf.P(s1, z1), wf.P(s0, z1)], glass, wf.n3())
            return
        self._post(wf, s0 + jamb / 2, z0, z1, jamb, mat, 0.05, depth)
        self._post(wf, s1 - jamb / 2, z0, z1, jamb, mat, 0.05, depth)
        self._rail(wf, s0 + jamb, s1 - jamb, z1 - header, z1 - header, header, mat, 0.05, depth)
        self._rail(wf, s0, s1, z0 - 0.02, z0 - 0.02, 0.03, mat, 0.05, depth)
        a, b, top = s0 + jamb, s1 - jamb, z1 - header - 0.01
        if side > 0:
            for x0, x1 in ((a, a + side), (b - side, b)):
                self.leaf(wf, x0, x1, z0 + 0.01, top, 0.0, glass, mat, rail=rail, bar=False, pane="WC_Glass")
            a, b = a + side - 0.05, b - side + 0.05
        w = (b - a) / leaves
        for i in range(leaves):
            tag = (obj or name) if not split else "%s_%s" % (name, "LR"[i] if leaves == 2 else str(i + 1))
            hinge_left = i % 2 == 0
            if kind == "slide":
                ps = a + w * (i + 0.5)
            else:
                ps = a + w * i if hinge_left else a + w * (i + 1)
            if split or tag not in self.pivots:
                self.pivots[tag] = wf.P(ps if split else (s0 + s1) / 2, z0, 0.05 if kind == "slide" and split else 0.0)
            with self.s.on(tag):
                self.leaf(wf, a + w * i + 0.006, a + w * (i + 1) - 0.006, z0 + 0.012, top, 0.05 if kind == "slide" else 0.0,
                          glass, "door_metal", rail=rail, bar=kind == "swing")
            self.leaves.append(dict(object=tag, unit=name, kind=kind, width=round(w, 3), height=round(top - z0, 3),
                                    pivot=[round(x, 3) for x in wf.P(ps, z0)],
                                    along=[round(wf.d[0], 5), round(wf.d[1], 5)], outward=[round(wf.n[0], 5), round(wf.n[1], 5)],
                                    hinge=None if kind == "slide" else ("left" if hinge_left else "right"),
                                    slides=None if kind != "slide" else (-1 if i < leaves / 2 else 1)))

    # -------------------------------------------------------------------------------------------- rails, steps, blades
    def railing(self, pts, z, h=1.07, gap=1.5, infill="glass", mat="metal", r=0.045, posts=True, end_posts=True):
        """Guard rail along a 3D path. z: number or list (height of the walking surface at each point)."""
        if self.lod:
            return
        zs = list(z) if isinstance(z, (list, tuple)) else [z] * len(pts)
        for i in range(len(pts) - 1):
            a, b = (*pts[i], zs[i]), (*pts[i + 1], zs[i + 1])
            self.beam((a[0], a[1], a[2] + h), (b[0], b[1], b[2] + h), r, r, mat, caps=True)
            _, L = unit(pts[i], pts[i + 1])
            n = max(1, int(round(L / gap)))
            if posts:
                for k in range(n + 1):
                    if (k == 0 and i > 0) or (not end_posts and ((k == 0 and i == 0) or (k == n and i == len(pts) - 2))):
                        continue
                    p = [lerp(a[j], b[j], k / n) for j in range(3)]
                    self.beam((p[0], p[1], p[2] - 0.04), (p[0], p[1], p[2] + h - r / 2), 0.045, 0.045, mat)
            if infill == "glass":
                d, _ = unit(pts[i], pts[i + 1])
                with self.g.on("WC_Glass"):
                    self.g.poly([(a[0], a[1], a[2] + 0.09), (b[0], b[1], b[2] + 0.09), (b[0], b[1], b[2] + h - 0.12),
                                 (a[0], a[1], a[2] + h - 0.12)], "glass_clear", (d[1], -d[0], 0.0))
            elif infill:
                for k in range(1, int(infill) + 1):
                    t = h * k / (int(infill) + 1)
                    self.beam((a[0], a[1], a[2] + t), (b[0], b[1], b[2] + t), 0.018, 0.018, mat)

    def steps(self, p0, p1, z_top, z_low, n, tread, mat="concrete", skirt=0.5, ends=True, landing=0.0):
        """Straight steps along the edge p0 -> p1 (top edge), falling away to the right of travel. n risers."""
        wf = WF(p0, p1)
        rise = (z_top - z_low) / n
        S = self.s
        if self.lod:
            D = tread * (n - 1)
            S.poly([wf.P(0, z_top), wf.P(wf.L, z_top), wf.P(wf.L, z_low, D), wf.P(0, z_low, D)], mat, (0, 0, 1))
            return
        for i in range(n):
            o = tread * i
            zt, zb = z_top - rise * i, z_top - rise * (i + 1)
            S.poly([wf.P(0, zb, o), wf.P(wf.L, zb, o), wf.P(wf.L, zt, o), wf.P(0, zt, o)], mat, wf.n3())
            if i < n - 1:
                S.poly([wf.P(0, zb, o), wf.P(wf.L, zb, o), wf.P(wf.L, zb, o + tread), wf.P(0, zb, o + tread)], mat, (0, 0, 1))
        if ends:
            for x, sg in ((0.0, -1.0), (wf.L, 1.0)):
                prof = [(0.0, z_low - skirt), (0.0, z_top)]
                for i in range(n - 1):
                    prof += [(tread * i, z_top - rise * (i + 1)), (tread * (i + 1), z_top - rise * (i + 1))]
                prof += [(tread * (n - 1), z_low - skirt)]
                for i in range(n - 1):
                    o0, o1, zt = tread * i, tread * (i + 1), z_top - rise * (i + 1)
                    S.poly([wf.P(x, z_low - skirt, o0), wf.P(x, z_low - skirt, o1), wf.P(x, zt, o1), wf.P(x, zt, o0)], mat,
                           mul(wf.d3(), sg))

    def steps_path(self, pts, z_top, z_low, n, tread, mat="concrete", skirt=0.5):
        """Steps along a polyline that turns corners; they fall away to the right of travel. Ends are closed."""
        S = self.s
        rise = (z_top - z_low) / n
        rows = [offset_path(pts, tread * i) if i else list(pts) for i in range(n)]
        if self.lod:
            self.ribbon(rows[0], rows[-1], z_top, z_low, mat, (0, 0, 1))
            return
        for i, row in enumerate(rows):
            zt, zb = z_top - rise * i, z_top - rise * (i + 1)
            self.ribbon_v(row, zb if i < n - 1 else zb - skirt, zt, mat)
            if i < n - 1:
                self.ribbon(row, rows[i + 1], zb, zb, mat, (0, 0, 1))
        for k, j in ((0, 1), (-1, -2)):
            d, _ = unit(pts[j], pts[k])
            for i in range(n - 1):
                a, b, zt = rows[i][k], rows[i + 1][k], z_top - rise * (i + 1)
                S.poly([(*a, z_low - skirt), (*b, z_low - skirt), (*b, zt), (*a, zt)], mat, (d[0], d[1], 0))

    def louvers(self, wf, s0, s1, z0, z1, n, mat="louver", depth=0.16, back="dark", backing=0.30, ends=False):
        """Sloped horizontal blades in front of a dark void."""
        S = self.s
        S.poly([wf.P(s0, z0, -backing), wf.P(s1, z0, -backing), wf.P(s1, z1, -backing), wf.P(s0, z1, -backing)], back if not self.lod else mat, wf.n3())
        if self.lod:
            return
        p = (z1 - z0) / n
        for i in range(n):
            zb = z0 + p * (i + 0.12)
            zt = zb + p * 0.62
            S.poly([wf.P(s0, zb, 0.0), wf.P(s1, zb, 0.0), wf.P(s1, zt, -depth), wf.P(s0, zt, -depth)], mat, add(wf.n3(), (0, 0, 1)))
            S.poly([wf.P(s0, zb, 0.0), wf.P(s1, zb, 0.0), wf.P(s1, zb - 0.02, -0.02), wf.P(s0, zb - 0.02, -0.02)], mat, add(wf.n3(), (0, 0, -1)))
            S.poly([wf.P(s0, zb - 0.02, -0.02), wf.P(s1, zb - 0.02, -0.02), wf.P(s1, zt - 0.02, -depth), wf.P(s0, zt - 0.02, -depth)], mat, (0, 0, -1))

    # -------------------------------------------------------------------------------------------- paving, benches, rails
    def paving(self, ring, z, rng, cell=(3.0, 3.0), origin=(0.0, 0.0), joint=0.016, edge=0.7, mats3=("pave_a", "pave_b", "pave_c"), kinks=()):
        """Concrete slabs with real joints, cut to a ring. z: height or function(u, v). edge: how far its rim goes down.
        kinks: u values where a sloping z changes direction, so no slab bends."""
        zf = z if callable(z) else (lambda u, v: z)
        S = self.s
        if edge:
            n = len(ring)
            ccw = sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(n)) > 0
            rr = list(ring) if ccw else list(ring)[::-1]
            for i in range(n):
                a, b = rr[i - 1], rr[i]
                if math.dist(a, b) < 1e-4:
                    continue
                t, _ = unit(a, b)
                za, zb = zf(*a), zf(*b)
                S.poly([(*a, za - edge), (*b, zb - edge), (*b, zb), (*a, za)], "pave_b", (t[1], -t[0], 0.0))
        us, vs = [p[0] for p in ring], [p[1] for p in ring]
        if self.lod:
            cuts = [min(us)] + [k for k in kinks if min(us) < k < max(us)] + [max(us)]
            for a, b in zip(cuts[:-1], cuts[1:]):
                p = clip_rect(ring, a, b, min(vs), max(vs))
                if p:
                    S.poly([(*q, zf(*q)) for q in p], "pave_b", (0, 0, 1))
            return

        def lines(lo, hi, step, o, extra=()):
            k0 = math.floor((lo - o) / step)
            ks = [o + step * k for k in range(k0, int(math.ceil((hi - o) / step)) + 1)]
            return sorted(set(ks) | set(extra))
        xs, ys = lines(min(us), max(us), cell[0], origin[0], kinks), lines(min(vs), max(vs), cell[1], origin[1])
        h = joint / 2
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                mat = mats3[int(rng.choice(3, p=(0.45, 0.38, 0.17)))]
                for x0, x1, y0, y1, mt in ((xs[i] + h, xs[i + 1] - h, ys[j] + h, ys[j + 1] - h, mat),
                                           (xs[i] - h, xs[i] + h, ys[j] + h, ys[j + 1] - h, "joint"),
                                           (xs[i] - h, xs[i + 1] - h, ys[j] - h, ys[j] + h, "joint")):
                    p = clip_rect(ring, x0, x1, y0, y1)
                    if p:
                        S.poly([(*q, zf(*q)) for q in p], mt, (0, 0, 1))

    def bench(self, c, d, length, z, w=0.50, top=0.46, base="concrete"):
        """Wooden slats on two concrete feet. c: middle, d: direction along the bench."""
        if self.lod:
            return
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n)
        a, b = [(c[0] + d[0] * s * length / 2, c[1] + d[1] * s * length / 2) for s in (-1, 1)]
        for k in range(4):
            self.obox(a, b, w / 4 - 0.012, z + top - 0.045, z + top, "wood", off=(k - 1.5) * w / 4)
        for s in (-0.34, 0.34):
            p = (c[0] + d[0] * s * length, c[1] + d[1] * s * length)
            q0, q1 = (p[0] - d[0] * 0.09, p[1] - d[1] * 0.09), (p[0] + d[0] * 0.09, p[1] + d[1] * 0.09)
            self.obox(q0, q1, w - 0.08, z - 0.35, z + top - 0.045, base, top=False, bottom=False)

    def handrail(self, a, b, mat="metal", h=0.92, ext=0.32, r=0.042, posts=2, mid=False):
        """Rail over a flight of steps from nosing a down to nosing b (3D), bent level at both ends."""
        if self.lod:
            return
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        pa, pb = (a[0], a[1], a[2] + h), (b[0], b[1], b[2] + h)
        a0, b1 = (a[0] - d[0] * ext, a[1] - d[1] * ext, a[2] + h), (b[0] + d[0] * ext, b[1] + d[1] * ext, b[2] + h)
        for p, q in ((a0, pa), (pa, pb), (pb, b1)):
            self.beam(p, q, r, r, mat, caps=True)
        if mid:
            self.beam((pa[0], pa[1], pa[2] - h * 0.5), (pb[0], pb[1], pb[2] - h * 0.5), 0.03, 0.03, mat, caps=True)
        for k in range(posts):
            t = k / max(1, posts - 1)
            p = [lerp(pa[i], pb[i], t) for i in range(3)]
            self.beam((p[0], p[1], p[2] - h - 0.15), (p[0], p[1], p[2] - r / 2), r, r, mat)

    # ------------------------------------------------------------------------------------------- perforated screens
    def screen_quad(self, wf, s0, s1, z0, z1, rng, half=0, frac=1.0, out=0.0, mat="screen", cut_left=False):
        """One perforated panel. half 0: cells drawn for 1.5 m panels, 1: for 1.167 m. frac < 1 shows part of a cell."""
        if self.lod:
            self.s.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3())
            return
        c, r = int(rng.integers(0, 4)), int(rng.integers(0, 2)) + 2 * half
        u0, u1 = c / 4.0, (c + 1) / 4.0
        v1, v0 = 1.0 - r / 4.0, 1.0 - (r + 1) / 4.0
        if frac < 1.0:
            if cut_left:
                u0 = u1 - (u1 - u0) * frac
            else:
                u1 = u0 + (u1 - u0) * frac
        if rng.random() < 0.5:
            u0, u1 = u1, u0
        if rng.random() < 0.5:
            v0, v1 = v1, v0
        self.s.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3(),
                    uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
