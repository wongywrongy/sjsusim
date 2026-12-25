"""Building blocks on top of lib.geo.Mesh (started as a copy of dwight_bentel_hall/kit.py).

  * colour swatches: a material name that is a key of `swatches` becomes the shared "atlas" material with its UVs on one
    flat colour patch, so frames, gutters, doors, glass and blinds cost no extra draw call;
  * atlas strips: strip() maps a horizontal strip of the atlas at its real size;
  * wallgrid(): a wall with any number of openings on several floors, cut as a grid so no vertex lands on an edge;
  * windows, eaves, roof skirts, wall bases that follow a path around corners.
Pure Python (no bpy): `python model.py` counts triangles without Blender.
"""
import math

from lib import geo
from lib.geo import WF, add, mul


def h01(*k):
    """A stable random number 0..1 for a tuple of numbers."""
    x = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(k)) + 78.233) * 43758.5453
    return x - math.floor(x)


def offset_path(pts, d, closed=True):
    """The path (outside on the right) moved outward by d, mitred at the corners."""
    n = len(pts)
    out = []
    for i in range(n):
        a = pts[i - 1] if (closed or i > 0) else None
        b = pts[i]
        c = pts[(i + 1) % n] if (closed or i < n - 1) else None
        n1 = WF(a, b).n if a else None
        n2 = WF(b, c).n if c else None
        if n1 is None or n2 is None:
            m = n1 or n2
            out.append((b[0] + m[0] * d, b[1] + m[1] * d))
            continue
        k = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        if k < 0.05:
            out.append((b[0] + n1[0] * d, b[1] + n1[1] * d))
            continue
        out.append((b[0] + (n1[0] + n2[0]) * d / k, b[1] + (n1[1] + n2[1]) * d / k))
    return out


class Hole:
    """A rectangular or arched hole in a wallgrid: s0..s1, z0..z1 (z1 = crown of the arch)."""

    def __init__(self, s0, s1, z0, z1, arch=False):
        self.s0, self.s1, self.z0, self.z1, self.arch = s0, s1, z0, z1, arch

    @property
    def r(self):
        return (self.s1 - self.s0) / 2.0

    @property
    def c(self):
        return (self.s0 + self.s1) / 2.0

    @property
    def spring(self):
        return self.z1 - self.r if self.arch else self.z1

    def loop(self, seg):
        """Outline, counter-clockwise seen from outside, starting at the lower left corner."""
        if not self.arch:
            return [(self.s0, self.z0), (self.s1, self.z0), (self.s1, self.z1), (self.s0, self.z1)]
        c, r, sp = self.c, self.r, self.spring
        return [(self.s0, self.z0), (self.s1, self.z0)] + \
               [(c + r * math.cos(math.pi * k / seg), sp + r * math.sin(math.pi * k / seg)) for k in range(seg + 1)]


class Kit(geo.Mesh):
    swatches = {}        # name -> (u, v)
    strips = {}          # name -> (v_bottom, v_top, meters per repeat in U, meters high)
    pictures = {}        # name -> (u0, v0, u1, v1)
    ATLAS = "atlas"
    far = {}             # material -> swatch that stands for it in the far model

    def __init__(self, name, lod=0):
        super().__init__(name, lod)
        self.count = {}
        self.tag = "misc"
        if lod == 0:
            self.arc_seg = 20
        else:
            self.arc_seg = 8

    # ---- materials
    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if self.lod:
            mat = self.far.get(mat, mat)
        if mat in self.swatches:
            uv = [self.swatches[mat]] * len(idx)
            mat = self.ATLAS
        self.count[self.tag] = self.count.get(self.tag, 0) + len(idx) - 2
        super().face(idx, mat, smooth, uv, isl)

    # ---- flat pieces on a wall
    def quad(self, wf, s0, s1, z0, z1, out, mat, uv=None):
        self.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3(), uv=uv)

    def picture(self, wf, s0, s1, z0, z1, out, name, flip=False):
        u0, v0, u1, v1 = self.pictures[name]
        if flip:
            u0, u1 = u1, u0
        self.quad(wf, s0, s1, z0, z1, out, self.ATLAS, uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    def strip(self, wf, s0, s1, z1, name, out, phase=0.0, crop=0.0, rim=None):
        """A horizontal run of an atlas strip at true size, its top edge at z1. crop: cut this much off its lower edge.
        rim: material of the thin top and bottom faces back to the wall (None: none)."""
        vb, vt, per, h = self.strips[name]
        vb = vb + (vt - vb) * crop / h
        z0 = z1 - h + crop
        a, b = (s0 + phase) / per, (s1 + phase) / per
        self.quad(wf, s0, s1, z0, z1, out, self.ATLAS, uv=[(a, vb), (b, vb), (b, vt), (a, vt)])
        if rim and self.lod == 0:
            self.poly([wf.P(s0, z1, out), wf.P(s1, z1, out), wf.P(s1, z1, 0), wf.P(s0, z1, 0)], rim, (0, 0, 1))
            self.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z0, 0), wf.P(s0, z0, 0)], rim, (0, 0, -1))
            self.poly([wf.P(s0, z0, out), wf.P(s0, z1, out), wf.P(s0, z1, 0), wf.P(s0, z0, 0)], rim, mul(wf.d3(), -1.0))
            self.poly([wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s1, z1, 0), wf.P(s1, z0, 0)], rim, wf.d3())

    def vstrip(self, wf, s0, z0, z1, name, out, phase=0.0, rim=None):
        """The same strip standing upright: its long axis runs up the wall."""
        vb, vt, per, w = self.strips[name]
        a, b = (z0 + phase) / per, (z1 + phase) / per
        s1 = s0 + w
        self.quad(wf, s0, s1, z0, z1, out, self.ATLAS, uv=[(a, vt), (a, vb), (b, vb), (b, vt)])
        if rim and self.lod == 0:
            self.poly([wf.P(s0, z0, out), wf.P(s0, z1, out), wf.P(s0, z1, 0), wf.P(s0, z0, 0)], rim, mul(wf.d3(), -1.0))
            self.poly([wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s1, z1, 0), wf.P(s1, z0, 0)], rim, wf.d3())

    def frame_lines(self, wf, s0, s1, z0, z1, name="line", out=0.02, rim="brickred", sides="LRTB"):
        """A panel outlined by a course of brick."""
        w = self.strips[name][3]
        if "B" in sides:
            self.strip(wf, s0, s1, z0 + w, name, out, rim=rim)
        if "T" in sides:
            self.strip(wf, s0, s1, z1, name, out, rim=rim)
        za, zb = z0 + (w if "B" in sides else 0), z1 - (w if "T" in sides else 0)
        if "L" in sides:
            self.vstrip(wf, s0, za, zb, name, out, rim=rim)
        if "R" in sides:
            self.vstrip(wf, s1 - w, za, zb, name, out, rim=rim)

    # ---- walls
    def wallgrid(self, wf, z0, z1, mat, holes=(), s0=0.0, s1=None, out=0.0, top=None):
        """A wall plane with holes, cut along every hole edge. top: function s -> height for a sloping or curved top
        (breaks must be given in `top.breaks`). The holes stay open: call reveal() and window() for them."""
        s1 = wf.L if s1 is None else s1
        ss = {round(s0, 5), round(s1, 5)}
        zs = {round(z0, 5), round(z1, 5)}
        for h in holes:
            ss |= {round(h.s0, 5), round(h.s1, 5)}
            zs |= {round(h.z0, 5), round(h.z1, 5)}
        if top is not None:
            ss |= {round(b, 5) for b in top.breaks if s0 < b < s1}
        ss = sorted(x for x in ss if s0 - 1e-6 <= x <= s1 + 1e-6)
        zs = sorted(x for x in zs if z0 - 1e-6 <= x <= z1 + 1e-6)
        n = wf.n3()
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            j = 0
            while j < len(zs) - 1:
                c, d = zs[j], zs[j + 1]
                last = j == len(zs) - 2
                mid = ((a + b) / 2, (c + d) / 2)
                if any(h.s0 < mid[0] < h.s1 and h.z0 < mid[1] < h.z1 for h in holes):
                    j += 1
                    continue
                if last and top is not None:
                    self.poly([wf.P(a, c, out), wf.P(b, c, out), wf.P(b, top(b), out), wf.P(a, top(a), out)], mat, n)
                else:
                    self.poly([wf.P(a, c, out), wf.P(b, c, out), wf.P(b, d, out), wf.P(a, d, out)], mat, n)
                j += 1
        seg = self.arc_seg
        for h in holes:
            if not h.arch:
                continue
            pts = h.loop(seg)[2:]
            for k in range(seg):
                (x0, y0), (x1, y1) = pts[k], pts[k + 1]
                self.poly([wf.P(x1, y1, out), wf.P(x0, y0, out), wf.P(x0, h.z1, out), wf.P(x1, h.z1, out)], mat, n)

    def reveal(self, wf, h, out0, out1, mat, sill=None, skip=""):
        """The sides of a hole from the plane out0 back to out1 (out1 < out0). skip: letters B L R T."""
        if self.lod and out0 - out1 < 0.35:
            return
        pts = h.loop(self.arc_seg)
        n = len(pts)
        c = (h.c, (h.z0 + h.z1) / 2.0)
        for i in range(n):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
            if math.hypot(x1 - x0, y1 - y0) < 1e-6:
                continue
            side = "B" if i == 0 else ("R" if i == 1 else ("L" if i == n - 1 else "T"))
            if side in skip:
                continue
            hint = add(mul(wf.d3(), c[0] - (x0 + x1) / 2), (0, 0, c[1] - (y0 + y1) / 2))
            self.poly([wf.P(x0, y0, out0), wf.P(x1, y1, out0), wf.P(x1, y1, out1), wf.P(x0, y0, out1)],
                      (sill or mat) if side == "B" else mat, hint)

    def bar(self, wf, s0, s1, z0, z1, back, front, mat, skip="K"):
        if self.lod:
            return
        self.wbox(wf, s0, s1, back, front, z0, z1, mat, skip=skip)

    def window(self, wf, h, out, frame="cream", fw=0.065, transom=None, top_cols=4, leaves=2, cols=2, rows=3, bar=0.026,
               glass="glass", blind="blind", blind_p=0.4, pic=None, fan=False, seed=0):
        """Glass and joinery filling the hole `h`, the glass `out` from the wall face.
        transom: height of the transom rail as a fraction of the window (None: none); below it `leaves` casements of
        cols x rows panes. pic: picture of the atlas used at LOD 1."""
        seg = self.arc_seg
        if self.lod:
            if pic and not h.arch:
                self.picture(wf, h.s0, h.s1, h.z0, h.z1, out, pic)
            elif pic:
                u0, v0, u1, v1 = self.pictures[pic]
                pts = h.loop(seg)
                uv = [(u0 + (u1 - u0) * (x - h.s0) / (h.s1 - h.s0), v0 + (v1 - v0) * (y - h.z0) / (h.z1 - h.z0)) for x, y in pts]
                self.poly([wf.P(x, y, out) for x, y in pts], self.ATLAS, wf.n3(), uv=uv)
            else:
                self.poly([wf.P(x, y, out) for x, y in h.loop(seg)], glass, wf.n3())
            return
        self.poly([wf.P(x, y, out) for x, y in h.loop(seg)], glass, wf.n3())
        rnd = h01(h.c, h.z0, wf.p0[0], wf.p0[1], seed)
        top = h.spring
        a, b, c0 = h.s0 + fw, h.s1 - fw, h.z0 + fw
        f0, f1 = out, out + 0.05
        if blind and rnd < blind_p:
            drop = 0.25 + 0.7 * h01(rnd, 3.1)
            zt = top - (0 if h.arch else fw)
            self.quad(wf, a, b, zt - (zt - c0) * drop, zt, out + 0.006, blind)
        self.wbox(wf, h.s0, h.s0 + fw, f0, f1, h.z0, top, frame, skip="KLTB")
        self.wbox(wf, h.s1 - fw, h.s1, f0, f1, h.z0, top, frame, skip="KRTB")
        self.wbox(wf, a, b, f0, f1, h.z0, h.z0 + fw, frame, skip="KLRB")
        if not h.arch:
            self.wbox(wf, a, b, f0, f1, top - fw, top, frame, skip="KLRT")
            zt = top - fw
        else:
            c, r = h.c, h.r
            for k in range(seg):
                t0, t1 = math.pi * k / seg, math.pi * (k + 1) / seg
                q = []
                for rr, t in ((r - fw, t0), (r, t0), (r, t1), (r - fw, t1)):
                    q.append(wf.P(c + rr * math.cos(t), top + rr * math.sin(t), f1))
                self.poly(q, frame, wf.n3())
                i0, i1 = q[0], q[3]
                tm = (t0 + t1) / 2
                self.poly([i0, i1, wf.P(c + (r - fw) * math.cos(t1), top + (r - fw) * math.sin(t1), f0),
                           wf.P(c + (r - fw) * math.cos(t0), top + (r - fw) * math.sin(t0), f0)], frame,
                          add(mul(wf.d3(), -math.cos(tm)), (0, 0, -math.sin(tm))))
            self.wbox(wf, a, b, f0, f1, top - fw / 2, top + fw / 2, frame, skip="KLR")
            zt = top - fw / 2
            if fan:
                for t in (math.pi / 4, math.pi / 2, 3 * math.pi / 4):
                    d, e = (math.cos(t), math.sin(t)), (-math.sin(t) * bar / 2, math.cos(t) * bar / 2)
                    r0, r1 = r * 0.36, r - fw
                    self.poly([wf.P(c + d[0] * r0 - e[0], top + d[1] * r0 - e[1], f1 - 0.015), wf.P(c + d[0] * r1 - e[0], top + d[1] * r1 - e[1], f1 - 0.015),
                               wf.P(c + d[0] * r1 + e[0], top + d[1] * r1 + e[1], f1 - 0.015), wf.P(c + d[0] * r0 + e[0], top + d[1] * r0 + e[1], f1 - 0.015)], frame, wf.n3())
                for k in range(8):
                    t0, t1 = math.pi * k / 8, math.pi * (k + 1) / 8
                    r0, r1 = r * 0.36 - bar / 2, r * 0.36 + bar / 2
                    self.poly([wf.P(c + r0 * math.cos(t0), top + r0 * math.sin(t0), f1 - 0.015), wf.P(c + r1 * math.cos(t0), top + r1 * math.sin(t0), f1 - 0.015),
                               wf.P(c + r1 * math.cos(t1), top + r1 * math.sin(t1), f1 - 0.015), wf.P(c + r0 * math.cos(t1), top + r0 * math.sin(t1), f1 - 0.015)], frame, wf.n3())
        b1 = f1 - 0.015
        if transom:
            z = zt - (zt - c0) * transom
            self.wbox(wf, a, b, f0, f1, z - fw / 2, z + fw / 2, frame, skip="KLR")
            for i in range(1, top_cols):
                x = a + (b - a) * i / top_cols
                self.wbox(wf, x - bar / 2, x + bar / 2, f0, b1, z + fw / 2, zt, frame, skip="KTB")
            zt = z - fw / 2
        lw = (b - a) / leaves
        for i in range(1, leaves):
            x = a + lw * i
            self.wbox(wf, x - fw * 0.55, x + fw * 0.55, f0, f1 - 0.006, c0, zt, frame, skip="KTB")
        for i in range(leaves):
            for j in range(1, cols):
                x = a + lw * (i + j / cols)
                self.wbox(wf, x - bar / 2, x + bar / 2, f0, b1, c0, zt, frame, skip="KTB")
        for j in range(1, rows):
            z = c0 + (zt - c0) * j / rows
            self.wbox(wf, a, b, f0, b1 - 0.004, z - bar / 2, z + bar / 2, frame, skip="KLR")

    # ---- things that run around corners
    def ring_band(self, path, d0, d1, z0, z1, mat, closed=True, slope=0.0, edges=None, bottom=True):
        """A course from d0 to d1 outside the path, z0..z1, its top sloping down outward by `slope`. edges: which."""
        a, b = offset_path(path, d0, closed), offset_path(path, d1, closed)
        n = len(path)
        for i in range(n if closed else n - 1):
            if edges is not None and i not in edges:
                continue
            j = (i + 1) % n
            nn = WF(path[i], path[j]).n3()
            self.poly([(*b[i], z0), (*b[j], z0), (*b[j], z1 - slope), (*b[i], z1 - slope)], mat, nn)
            self.poly([(*a[i], z1), (*b[i], z1 - slope), (*b[j], z1 - slope), (*a[j], z1)], mat, (0, 0, 1))
            if bottom and self.lod == 0:
                self.poly([(*a[i], z0), (*b[i], z0), (*b[j], z0), (*a[j], z0)], mat, (0, 0, -1))

    def cap_end(self, wf, s, d0, d1, z0, z1, mat, sign):
        """Closes the open end of a ring_band at position s on a wall. sign -1: the end facing back along the wall."""
        self.poly([wf.P(s, z0, d0), wf.P(s, z0, d1), wf.P(s, z1, d1), wf.P(s, z1, d0)], mat, mul(wf.d3(), sign))

    # ---- roofs
    def slope(self, p0, p1, z, slope, run, start="hip", end="hip", mat="tile", pitch=0.24, tex=(1.92, 1.98)):
        """One tiled plane over the eave p0 -> p1 (inside on the left). start, end: 'hip', 'valley', 'cut' or a number
        (the plane runs straight on for that many meters, into the neighbouring roof)."""
        w = WF(p0, p1)
        L = w.L
        e0 = run if start == "valley" else (start if isinstance(start, (int, float)) else 0.0)
        e1 = run if end == "valley" else (end if isinstance(end, (int, float)) else 0.0)
        q0 = (p0[0] - w.d[0] * e0, p0[1] - w.d[1] * e0)
        q1 = (p1[0] + w.d[0] * e1, p1[1] + w.d[1] * e1)
        T = L + e0 + e1
        lo = [(0.0, e0 if start == "valley" else 0.0)]
        if start == "valley":
            lo.append((e0, 0.0))
        if end == "valley":
            lo.append((T - e1, 0.0))
        lo.append((T, e1 if end == "valley" else 0.0))
        hi = [(0.0, 0.0 if start == "hip" else run)]
        if start == "hip":
            hi.append((run, run))
        if end == "hip":
            hi.append((T - run, run))
        hi.append((T, 0.0 if end == "hip" else run))
        self.roof(q0, q1, z, slope, run, mat, lo=lo, hi=hi, pitch=pitch, tex=tex)

    def eave(self, p0, p1, wall_d, z, soffit="soffit", gutter="gutter", c0=0, c1=0, drop=0.22, rafters=0.75, g=0.11):
        """Soffit, fascia and gutter below the eave p0 -> p1 (inside on the left). wall_d: distance to the wall behind.
        c0, c1: 1 outer corner, -1 inner corner, 0 straight end, for the mitre of soffit and gutter."""
        w = WF(p0, p1)
        zs = z - drop
        d = -(wall_d + 0.02)
        self.poly([w.P(0, zs, 0), w.P(w.L, zs, 0), w.P(w.L - c1 * abs(d), zs, d), w.P(c0 * abs(d), zs, d)], soffit, (0, 0, -1))
        a, b = -c0 * g, w.L + c1 * g
        # fascia and gutter as one profile: out g, 0.13 high, just under the tiles
        z1, z0 = z - 0.03, z - 0.17
        n = w.n3()
        self.poly([w.P(a, z0, g), w.P(b, z0, g), w.P(b, z1, g), w.P(a, z1, g)], gutter, n)
        self.poly([w.P(a, z1, g), w.P(b, z1, g), w.P(w.L, z1, 0.0), w.P(0, z1, 0.0)], gutter, (0, 0, 1))
        if self.lod:
            self.poly([w.P(0, zs, 0), w.P(w.L, zs, 0), w.P(b, z0, g), w.P(a, z0, g)], gutter, (n[0], n[1], -1))
            return
        self.poly([w.P(0, z0, 0), w.P(w.L, z0, 0), w.P(b, z0, g), w.P(a, z0, g)], gutter, (0, 0, -1))
        self.poly([w.P(0, zs, 0), w.P(w.L, zs, 0), w.P(w.L, z0, 0), w.P(0, z0, 0)], soffit, n)
        for s, sg, c in ((0.0, -1.0, c0), (w.L, 1.0, c1)):
            if c == 0:
                self.poly([w.P(s, zs, 0), w.P(s, z1, 0), w.P(s, z1, g), w.P(s, z0, g)], gutter, mul(w.d3(), sg))
        if rafters:
            k = max(2, int(round(w.L / rafters)))
            for i in range(k + 1):
                s = 0.12 + (w.L - 0.24) * i / k
                r = min(1.0, (s / abs(d)) if c0 > 0 else 1.0, ((w.L - s) / abs(d)) if c1 > 0 else 1.0)
                if r > 0.15:
                    self.wbox(w, s - 0.04, s + 0.04, d * r, -0.03, zs - 0.11, zs, soffit, skip="TK")

    def downpipe(self, wf, s, z_top, z0, out=0.10, r=0.05, mat="gutter", eave_out=1.0, head=True):
        """Downpipe on a wall with a box head and a swan neck up to the gutter."""
        if self.lod:
            self.wbox(wf, s - r, s + r, 0, out, z0, z_top - 0.3, mat, skip="KB")
            return
        zh = z_top - 0.55
        self.cyl(wf.P(s, z0, out), wf.P(s, zh, out), r, mat, n=8)
        if head:
            self.wbox(wf, s - 0.12, s + 0.12, 0.0, 0.24, zh - 0.02, zh + 0.2, mat, skip="K")
        self.cyl(wf.P(s, zh + 0.18, out), wf.P(s, z_top - 0.12, eave_out), r * 0.9, mat, n=8)
        z = z0 + 1.6
        while z < zh - 0.5:
            self.wbox(wf, s - 0.09, s + 0.09, 0.0, out + r + 0.012, z, z + 0.06, mat, skip="K")
            z += 2.4

    def rail(self, pts, r=0.022, mat="rail", posts=(), z0=None, n=6):
        """A handrail along 3D points with posts down from the points whose index is in `posts` to z0 (or its own list)."""
        if self.lod:
            return
        for a, b in zip(pts[:-1], pts[1:]):
            self.cyl(a, b, r, mat, n=n, caps=True)
        for i, k in enumerate(posts):
            p = pts[k]
            zb = z0[i] if isinstance(z0, (list, tuple)) else z0
            self.cyl((p[0], p[1], zb), p, r, mat, n=n)


# ---- letters drawn with straight strokes: (x0, y0, x1, y1) in units of the letter height; width per letter
_L = {
    "D": (0.62, [(0, 0, 0, 1), (0, 1, .36, 1), (.36, 1, .62, .74), (.62, .74, .62, .26), (.62, .26, .36, 0), (.36, 0, 0, 0)]),
    "W": (0.86, [(0, 1, .2, 0), (.2, 0, .43, .8), (.43, .8, .66, 0), (.66, 0, .86, 1)]),
    "I": (0.0, [(0, 0, 0, 1)]),
    "G": (0.62, [(.62, .8, .42, 1), (.42, 1, .2, 1), (.2, 1, 0, .76), (0, .76, 0, .24), (0, .24, .2, 0), (.2, 0, .44, 0), (.44, 0, .62, .2), (.62, .2, .62, .45), (.62, .45, .36, .45)]),
    "H": (0.6, [(0, 0, 0, 1), (.6, 0, .6, 1), (0, .52, .6, .52)]),
    "T": (0.6, [(0, 1, .6, 1), (.3, 0, .3, 1)]),
    "B": (0.55, [(0, 0, 0, 1), (0, 1, .36, 1), (.36, 1, .5, .88), (.5, .88, .5, .64), (.5, .64, .36, .52), (0, .52, .36, .52), (.36, .52, .55, .4), (.55, .4, .55, .14), (.55, .14, .4, 0), (.4, 0, 0, 0)]),
    "E": (0.5, [(0, 0, 0, 1), (0, 1, .5, 1), (0, .52, .42, .52), (0, 0, .5, 0)]),
    "N": (0.62, [(0, 0, 0, 1), (0, 1, .62, 0), (.62, 0, .62, 1)]),
    "L": (0.48, [(0, 1, 0, 0), (0, 0, .48, 0)]),
    "A": (0.7, [(0, 0, .35, 1), (.35, 1, .7, 0), (.13, .36, .57, .36)]),
    "Y": (0.66, [(0, 1, .33, .5), (.66, 1, .33, .5), (.33, .5, .33, 0)]),
    "o": (0.5, [(.25, 0, .06, .12), (.06, .12, 0, .33), (0, .33, .06, .54), (.06, .54, .25, .66), (.25, .66, .44, .54), (.44, .54, .5, .33), (.5, .33, .44, .12), (.44, .12, .25, 0)]),
    "s": (0.4, [(.4, .56, .22, .66), (.22, .66, .02, .52), (.02, .52, .38, .16), (.38, .16, .2, 0), (.2, 0, 0, .1)]),
    "h": (0.45, [(0, 0, 0, 1), (0, .48, .2, .66), (.2, .66, .4, .58), (.4, .58, .45, .42), (.45, .42, .45, 0)]),
    "i": (0.0, [(0, 0, 0, .66), (0, .86, 0, .97)]),
    "r": (0.3, [(0, 0, 0, .66), (0, .42, .3, .66)]),
    "U": (0.62, [(0, 1, 0, .25), (0, .25, .18, 0), (.18, 0, .44, 0), (.44, 0, .62, .25), (.62, .25, .62, 1)]),
    "c": (0.42, [(.42, .54, .24, .66), (.24, .66, .04, .52), (.04, .52, 0, .33), (0, .33, .04, .14), (.04, .14, .24, 0), (.24, 0, .42, .12)]),
    "d": (0.48, [(.48, 0, .48, 1), (.48, .5, .26, .66), (.26, .66, .05, .54), (.05, .54, 0, .33), (0, .33, .05, .12), (.05, .12, .26, 0), (.26, 0, .48, .16)]),
    "a": (0.46, [(.46, 0, .46, .66), (.46, .5, .26, .66), (.26, .66, .05, .54), (.05, .54, 0, .33), (0, .33, .05, .12), (.05, .12, .26, 0), (.26, 0, .46, .16)]),
    "l": (0.0, [(0, 0, 0, 1)]),
}


def text_width(text, h, gap=0.26, space=0.5):
    return sum((space if c == " " else _L[c][0] + gap) for c in text) * h - gap * h


def letters(m, wf, s, z, text, h, mat, out=0.03, thick=0.03, stroke=0.13, gap=0.26, space=0.5):
    """Plain metal letters standing `out` off the wall, starting at s, baseline z, height h. My own stroke shapes."""
    if m.lod:
        return
    x = s
    w = stroke * h / 2.0
    for ch in text:
        if ch == " ":
            x += space * h
            continue
        adv, strokes = _L[ch]
        for x0, y0, x1, y1 in strokes:
            ax, ay, bx, by = x + x0 * h, z + y0 * h, x + x1 * h, z + y1 * h
            l = math.hypot(bx - ax, by - ay)
            dx, dy = (bx - ax) / l, (by - ay) / l
            ax, ay, bx, by = ax - dx * w, ay - dy * w, bx + dx * w, by + dy * w
            nx, ny = -dy * w, dx * w
            ring = [(ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny), (ax + nx, ay + ny)]
            f = out + thick + 0.0004 * (len(strokes) % 7)
            m.poly([wf.P(p, q, f) for p, q in ring], mat, wf.n3())
            for k in range(4):
                (p0, q0), (p1, q1) = ring[k], ring[(k + 1) % 4]
                hint = add(mul(wf.d3(), (q1 - q0)), (0, 0, -(p1 - p0)))
                m.poly([wf.P(p0, q0, 0.0), wf.P(p1, q1, 0.0), wf.P(p1, q1, f), wf.P(p0, q0, f)], mat, hint)
        x += (adv + gap) * h


# ---- carved and iron work: straight pieces between two points of a wall
def stroke(m, wf, a, b, w, o0, o1, mat, back=False):
    """A flat bar from a = (s, z) to b, w wide, from o0 to o1 in front of the wall."""
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    d = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
    n = (-d[1] * w / 2, d[0] * w / 2)
    ring = [(a[0] - n[0], a[1] - n[1]), (b[0] - n[0], b[1] - n[1]), (b[0] + n[0], b[1] + n[1]), (a[0] + n[0], a[1] + n[1])]
    m.poly([wf.P(p, q, o1) for p, q in ring], mat, wf.n3())
    if back:
        m.poly([wf.P(p, q, o0) for p, q in ring], mat, mul(wf.n3(), -1.0))
    for k in range(4):
        (p0, q0), (p1, q1) = ring[k], ring[(k + 1) % 4]
        m.poly([wf.P(p0, q0, o0), wf.P(p1, q1, o0), wf.P(p1, q1, o1), wf.P(p0, q0, o1)], mat, add(mul(wf.d3(), q1 - q0), (0, 0, -(p1 - p0))))


# Capitals with small serifs: strokes (x0, y0, x1, y1, thick 1 / thin 0) and serifs (x, y), in units of the letter height
_C = {
    "A": (0.74, [(.05, 0, .37, 1, 0), (.37, 1, .69, 0, 1), (.17, .34, .58, .34, 0)], [(.05, 0), (.69, 0)]),
    "E": (0.56, [(.1, 0, .1, 1, 1), (.1, .98, .52, .98, 0), (.1, .52, .42, .52, 0), (.1, .02, .54, .02, 0), (.52, .98, .52, .82, 0), (.54, .02, .54, .2, 0)], [(.06, 0), (.06, 1)]),
    "I": (0.24, [(.12, 0, .12, 1, 1)], [(.12, 0), (.12, 1)]),
    "J": (0.36, [(.22, .06, .22, 1, 1), (.22, .06, .1, -.16, 0), (.1, -.16, 0, -.16, 0)], [(.22, 1)]),
    "N": (0.8, [(.1, 0, .1, 1, 0), (.1, 1, .7, 0, 1), (.7, 0, .7, 1, 0)], [(.1, 0), (.08, 1), (.7, 1)]),
    "O": (0.84, [(.42, 1, .14, .84, 0), (.14, .84, .05, .5, 1), (.05, .5, .14, .16, 1), (.14, .16, .42, 0, 0), (.42, 0, .70, .16, 0), (.70, .16, .79, .5, 1), (.79, .5, .70, .84, 1), (.70, .84, .42, 1, 0)], []),
    "R": (0.7, [(.1, 0, .1, 1, 1), (.1, .98, .4, .98, 0), (.4, .98, .56, .86, 1), (.56, .86, .56, .64, 1), (.56, .64, .4, .5, 1), (.4, .5, .1, .5, 0), (.3, .5, .64, 0, 1)], [(.1, 0), (.06, 1), (.66, 0)]),
    "S": (0.54, [(.48, .8, .46, .94, 0), (.46, .94, .28, 1, 0), (.28, 1, .08, .86, 1), (.08, .86, .1, .64, 1), (.1, .64, .42, .4, 1), (.42, .4, .46, .16, 1), (.46, .16, .26, 0, 1), (.26, 0, .06, .06, 0), (.06, .06, .03, .22, 0)], []),
    "T": (0.68, [(.34, 0, .34, 1, 1), (.04, .98, .64, .98, 0), (.04, .98, .04, .8, 0), (.64, .98, .64, .8, 0)], [(.34, 0)]),
    "U": (0.78, [(.11, 1, .11, .28, 1), (.11, .28, .24, .02, 1), (.24, .02, .5, .02, 0), (.5, .02, .67, .28, 0), (.67, .28, .67, 1, 0)], [(.11, 1), (.67, 1)]),
    "V": (0.74, [(.05, 1, .38, 0, 1), (.38, 0, .69, 1, 0)], [(.05, 1), (.69, 1)]),
    "Y": (0.7, [(.05, 1, .35, .48, 1), (.65, 1, .35, .48, 0), (.35, .48, .35, 0, 1)], [(.05, 1), (.65, 1), (.35, 0)]),
}


def capitals(m, wf, s, z, text, h, mat, out=0.05, gap=0.10, space=0.42):
    """Plain serif capitals (my own shapes) standing off the wall. '^' puts an accent over the next letter. Returns the end."""
    accent = False
    for ch in text:
        if ch == "^":
            accent = True
            continue
        if ch == " ":
            s += space * h
            continue
        adv, strokes, serifs = _C[ch]
        P = lambda x, y: (s + x * h, z + y * h)                               # noqa: E731
        if not m.lod:
            for i, (x0, y0, x1, y1, thick) in enumerate(strokes):
                stroke(m, wf, P(x0, y0), P(x1, y1), h * (0.17 if thick else 0.085), 0.0, out + 0.0006 * (i % 5), mat)
            for x, y in serifs:
                y = 0.03 if y == 0 else 0.97
                stroke(m, wf, P(x - .13, y), P(x + .13, y), h * 0.06, 0.0, out + 0.004, mat)
            if accent:
                stroke(m, wf, P(adv / 2 - .04, 1.10), P(adv / 2 + .14, 1.28), h * 0.09, 0.0, out, mat)
        accent = False
        s += (adv + gap) * h
    return s
