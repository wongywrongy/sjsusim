"""Mesh building blocks for landmark scripts.

Everything is authored in a building's *grid frame*: (u, v, z) in meters, +u along the building's long walls
("grid east"), +v at 90 degrees counter-clockwise ("grid north"), z up, origin at the manifest anchor on the
ground. `Mesh.to_object()` rotates the result into Blender's world frame (+X east, +Y north, +Z up), so the
exported GLB needs no node rotation. For a building that is not rotated, pass footprint.Frame(anchor, 0.0).

A `Mesh` collects plain Python lists and writes one Blender mesh at the end (one mesh per LOD: draw calls =
materials):

  * faces are wound counter-clockwise seen from outside (three.js culls back faces),
  * UV0 is in meters divided by the material's texture size ("world-scale" box mapping in the grid frame, or
    explicit coordinates from builders such as `roof` and `strip_band`),
  * UV1 is a lightmap layout: faces are grouped into planar islands (or islands unwrapped by a builder), laid out
    at one texel density and shelf-packed into 0..1 with a margin. Nothing overlaps. See lib/uv.py.

Conventions:
  * a wall frame `WF(p0, p1)` runs from p0 to p1 with the *outside on the right*; a counter-clockwise outline
    therefore gives outward-facing walls. Positions on it are (s along, z up, out from the wall).
  * a roof plane given by its eave p0 -> p1 rises to the *left*.
  * `lod`: 0 = full detail, 1 = far model: builders drop reveals, frames, rims and tile corrugation by themselves.

Builders (all methods of Mesh; signatures are stable, new keyword arguments may be added at the end):
    poly, box, wbox, prism, loft, lathe, extrude, wprofile, cyl               solids
    wall (+ Op openings), opening, wall_band, strip_band, arch_ring           walls and their ornament
    curtain_wall, stairs                                                      glazing grids, steps
    roof, ridge_tiles                                                         tile roofs
    part, door_leaf, glass_pane                                               separately named objects (doors that
                                                                              an interior can open or hide)
    finish, to_object, tri_count                                              output
openings_report(mesh, frame) lists every opening made by wall() in game coordinates, for a dims.json.
"""
import contextlib
import math

import numpy as np

from . import uv as uvlib

TAU = 2.0 * math.pi


# ----------------------------------------------------------------------------------------------- vectors
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def norm(a):
    n = length(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def newell(pts):
    """Unnormalized polygon normal (counter-clockwise points give a normal toward the viewer); length = 2 * area."""
    nx = ny = nz = 0.0
    n = len(pts)
    for i in range(n):
        a = pts[i]
        b = pts[(i + 1) % n]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx, ny, nz)


def interp(pairs, x):
    """Piecewise-linear lookup in [(x, y), ...] sorted by x; clamps outside."""
    if x <= pairs[0][0]:
        return pairs[0][1]
    for i in range(1, len(pairs)):
        if x <= pairs[i][0]:
            x0, y0 = pairs[i - 1]
            x1, y1 = pairs[i]
            return y0 if x1 - x0 < 1e-12 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pairs[-1][1]


def arc(c, r, a0, a1, n):
    """n+1 points (x, y) on a circle from angle a0 to a1 (radians)."""
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


# ------------------------------------------------------------------------------------------- wall frame
class WF:
    """A vertical plane from p0 to p1 (grid u, v), outside on the right. s runs along it, `out` is outward."""

    def __init__(self, p0, p1):
        self.p0 = (float(p0[0]), float(p0[1]))
        self.p1 = (float(p1[0]), float(p1[1]))
        du, dv = self.p1[0] - self.p0[0], self.p1[1] - self.p0[1]
        self.L = math.hypot(du, dv)
        self.d = (du / self.L, dv / self.L)
        self.n = (self.d[1], -self.d[0])  # outward: to the right of travel

    def P(self, s, z, out=0.0):
        return (self.p0[0] + self.d[0] * s + self.n[0] * out, self.p0[1] + self.d[1] * s + self.n[1] * out, z)

    def n3(self):
        return (self.n[0], self.n[1], 0.0)

    def d3(self):
        return (self.d[0], self.d[1], 0.0)

    def shifted(self, out):
        """The same wall moved outward by `out` meters."""
        o = (self.n[0] * out, self.n[1] * out)
        return WF((self.p0[0] + o[0], self.p0[1] + o[1]), (self.p1[0] + o[0], self.p1[1] + o[1]))

    def s_of(self, p):
        """Coordinate along the wall of the point (u, v)."""
        return (p[0] - self.p0[0]) * self.d[0] + (p[1] - self.p0[1]) * self.d[1]


class Op:
    """An opening in a wall. s = center along the wall, w = width, z0 = sill, z1 = top of the head.

    kind:  rect | arch (semicircle) | seg (segmental, `rise`) | pointed (two straight slopes, `rise`)
    fill:  window (frame + glass + bars) | dark (unlit void) | door (timber leaves with glazed panels) | none
    bars:  (vertical, horizontal) glazing bars of a window; for a door: (leaves, -)
    depth: how far the glass or door sits behind the wall face; reveal: material of the reveal (default: the wall's)
    """

    def __init__(self, s, w, z0, z1, kind="rect", rise=0.0, depth=0.16, fill="window", frame=0.06,
                 bars=(1, 2), glass="glass", frame_mat="frame", reveal=None, door_mat="door", fill_mat="dark",
                 transom=None, tag=None):
        self.s, self.w, self.z0, self.z1 = float(s), float(w), float(z0), float(z1)
        self.kind, self.rise, self.depth, self.fill, self.frame = kind, float(rise), float(depth), fill, float(frame)
        self.bars, self.glass, self.frame_mat, self.reveal = bars, glass, frame_mat, reveal
        self.door_mat, self.fill_mat, self.transom, self.tag = door_mat, fill_mat, transom, tag

    @property
    def a(self):
        return self.s - self.w / 2.0

    @property
    def b(self):
        return self.s + self.w / 2.0

    def spring(self):
        if self.kind == "arch":
            return self.z1 - self.w / 2.0
        if self.kind in ("seg", "pointed"):
            return self.z1 - self.rise
        return self.z1

    def head(self, seg, inset=0.0):
        """Head polyline [(s, z)] from the left jamb to the right jamb, optionally inset by a frame width."""
        a, b, c = self.a + inset, self.b - inset, self.s
        if self.kind == "arch":
            r = self.w / 2.0 - inset
            sp = self.z1 - self.w / 2.0
            return [(c - r * math.cos(math.pi * k / seg), sp + r * math.sin(math.pi * k / seg)) for k in range(seg + 1)]
        if self.kind == "seg":
            h = self.rise
            half = self.w / 2.0
            R = (half * half + h * h) / (2.0 * h)
            cz = self.z1 - R
            ang = math.asin(min(1.0, half / R))
            Ri = R - inset
            n = max(2, seg // 2)
            pts = []
            for k in range(n + 1):
                t = -ang + 2.0 * ang * k / n
                pts.append((c + Ri * math.sin(t), cz + Ri * math.cos(t)))
            pts[0] = (a, max(pts[0][1], self.z0 + 0.01))
            pts[-1] = (b, max(pts[-1][1], self.z0 + 0.01))
            return pts
        if self.kind == "pointed":
            return [(a, self.z1 - self.rise - inset * 0.4), (c, self.z1 - inset * 1.05), (b, self.z1 - self.rise - inset * 0.4)]
        return [(a, self.z1 - inset), (b, self.z1 - inset)]

    def loop(self, seg, inset=0.0):
        """Closed outline, counter-clockwise seen from outside: sill left -> sill right -> head right to left."""
        return [(self.a + inset, self.z0 + inset), (self.b - inset, self.z0 + inset)] + self.head(seg, inset)[::-1]

    def curved(self):
        return self.kind in ("arch", "seg")


# ------------------------------------------------------------------------------------------------- mesh
class Mesh:
    def __init__(self, name, lod=0):
        self.name = name
        self.lod = lod
        self.verts = []
        self.faces = []
        self.fmat = []
        self.fsmooth = []
        self.fuv = []    # explicit UV0 per corner, or None for box mapping
        self.fisl = []   # None / int: automatic planar island (int keeps groups apart); (key, [(x, y)]): unwrapped
        self.mats = []   # material names in slot order
        self._slot = {}
        self._island = 0
        self.arc_seg = 16 if lod == 0 else 4
        self.skipped = 0
        self.fpart = []                                             # which object each face belongs to
        self.parts = [{"name": name, "origin": (0.0, 0.0, 0.0)}]    # 0 = the main object
        self._part = 0
        self.openings = []                                          # filled by wall(); see openings_report()
        self.objects = []                                           # Blender objects, after to_object()

    # ---- low level
    def slot(self, name):
        if name not in self._slot:
            self._slot[name] = len(self.mats)
            self.mats.append(name)
        return self._slot[name]

    def island(self):
        """A fresh island key for faces a builder unwraps itself."""
        self._island += 1
        return self._island

    def vert(self, p):
        self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.verts) - 1

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        """A face over existing vertex indices (use this to share vertices between smooth faces)."""
        self.faces.append(tuple(idx))
        self.fmat.append(self.slot(mat))
        self.fsmooth.append(bool(smooth))
        self.fuv.append(uv)
        self.fisl.append(isl)
        self.fpart.append(self._part)

    @contextlib.contextmanager
    def part(self, name, origin=(0.0, 0.0, 0.0)):
        """Faces built inside `with mesh.part(name, origin):` become a separate object called `name`, with its
        origin at `origin` (u, v, z): a door leaf turns about its hinge when the game rotates that node about the
        vertical axis. The part shares the building's lightmap layout. At LOD 1 the faces stay in the main mesh."""
        if self.lod > 0:
            yield None
            return
        prev = self._part
        self.parts.append({"name": name, "origin": (float(origin[0]), float(origin[1]), float(origin[2]))})
        self._part = len(self.parts) - 1
        try:
            yield self.parts[-1]
        finally:
            self._part = prev

    def poly(self, pts, mat, n=None, smooth=False, uv=None, isl=None):
        """A polygon with its own vertices. With a normal hint `n` the winding is flipped to face it.
        uv: explicit UV0 per corner. isl: None, an int, or (key, [(x, y) meters per corner]) for the lightmap."""
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in pts]
        m = len(pts)
        keep = [i for i in range(m) if length(sub(pts[i], pts[i - 1])) > 1e-7]
        if len(keep) < 3:
            self.skipped += 1
            return
        if len(keep) != m:
            pts = [pts[i] for i in keep]
            if uv is not None:
                uv = [uv[i] for i in keep]
            if isinstance(isl, tuple):
                isl = (isl[0], [isl[1][i] for i in keep])
        nn = newell(pts)
        if length(nn) < 1e-10:
            self.skipped += 1
            return
        if n is not None and dot(nn, n) < 0.0:
            pts = pts[::-1]
            if uv is not None:
                uv = uv[::-1]
            if isinstance(isl, tuple):
                isl = (isl[0], isl[1][::-1])
        self.face([self.vert(p) for p in pts], mat, smooth, uv, isl)

    def tri_count(self):
        return sum(len(f) - 2 for f in self.faces)

    # ---- boxes, prisms, lofts
    def box(self, u0, u1, v0, v1, z0, z1, mat, skip="", top=None, bottom=None):
        """Axis-aligned box. skip: letters of faces to leave out (W E S N T B = -u +u -v +v +z -z)."""
        if u1 < u0:
            u0, u1 = u1, u0
        if v1 < v0:
            v0, v1 = v1, v0
        if z1 < z0:
            z0, z1 = z1, z0
        if "W" not in skip:
            self.poly([(u0, v1, z0), (u0, v0, z0), (u0, v0, z1), (u0, v1, z1)], mat, (-1, 0, 0))
        if "E" not in skip:
            self.poly([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], mat, (1, 0, 0))
        if "S" not in skip:
            self.poly([(u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1)], mat, (0, -1, 0))
        if "N" not in skip:
            self.poly([(u1, v1, z0), (u0, v1, z0), (u0, v1, z1), (u1, v1, z1)], mat, (0, 1, 0))
        if "T" not in skip:
            self.poly([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], top or mat, (0, 0, 1))
        if "B" not in skip:
            self.poly([(u0, v0, z0), (u0, v1, z0), (u1, v1, z0), (u1, v0, z0)], bottom or mat, (0, 0, -1))

    def wbox(self, wf, s0, s1, o0, o1, z0, z1, mat, skip="", top=None):
        """Box in a wall's frame: s along the wall, o outward from it, z up.
        skip letters: L R (ends at s0, s1), F (front, at o1), K (back, at o0), T, B."""
        d, n = wf.d3(), wf.n3()

        def A(s, o, z):
            return wf.P(s, z, o)

        if "F" not in skip:
            self.poly([A(s0, o1, z0), A(s1, o1, z0), A(s1, o1, z1), A(s0, o1, z1)], mat, n)
        if "K" not in skip:
            self.poly([A(s0, o0, z0), A(s1, o0, z0), A(s1, o0, z1), A(s0, o0, z1)], mat, mul(n, -1.0))
        if "L" not in skip:
            self.poly([A(s0, o0, z0), A(s0, o1, z0), A(s0, o1, z1), A(s0, o0, z1)], mat, mul(d, -1.0))
        if "R" not in skip:
            self.poly([A(s1, o0, z0), A(s1, o1, z0), A(s1, o1, z1), A(s1, o0, z1)], mat, d)
        if "T" not in skip:
            self.poly([A(s0, o0, z1), A(s1, o0, z1), A(s1, o1, z1), A(s0, o1, z1)], top or mat, (0, 0, 1))
        if "B" not in skip:
            self.poly([A(s0, o0, z0), A(s1, o0, z0), A(s1, o1, z0), A(s0, o1, z0)], mat, (0, 0, -1))

    def prism(self, ring, z0, z1, mat, top=None, bottom=None, sides=True, skip=()):
        """Vertical extrusion of a counter-clockwise (u, v) ring. top/bottom: material name, or None for no cap.
        skip: indices of side edges (edge i runs from ring[i] to ring[i+1]) to leave out."""
        n = len(ring)
        if sides:
            for i in range(n):
                if i in skip:
                    continue
                a, b = ring[i], ring[(i + 1) % n]
                if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
                    continue
                nrm = (b[1] - a[1], -(b[0] - a[0]), 0.0)
                self.poly([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], mat, nrm)
        if top:
            self.poly([(p[0], p[1], z1) for p in ring], top, (0, 0, 1))
        if bottom:
            self.poly([(p[0], p[1], z0) for p in ring], bottom, (0, 0, -1))

    def loft(self, rings, mat, smooth=False, cap0=None, cap1=None, closed=True, uv_scale=None):
        """Skin between consecutive rings of equal length (3D points). Counter-clockwise rings seen from above,
        stacked upward, face outward. smooth=True shares vertices so normals blend around and along the loft.
        The skin is unwrapped as one lightmap island. uv_scale=(su, sv): also use the unwrap for UV0 (meters / size),
        otherwise UV0 is box mapped."""
        m = len(rings[0])
        cols = m if closed else m - 1
        key = self.island()
        # unwrap: x = distance around the ring (centered), y = distance along the loft
        xs = []
        for r in rings:
            acc = [0.0]
            for j in range(cols):
                acc.append(acc[-1] + length(sub(r[(j + 1) % m], r[j])))
            xs.append([a - acc[-1] / 2.0 for a in acc] if acc[-1] > 1e-6 else None)
        for k in range(len(xs)):      # a ring collapsed to a point (cone tip) borrows its neighbour's layout
            if xs[k] is None:
                near = [j for j in range(len(xs)) if xs[j] is not None]
                xs[k] = xs[min(near, key=lambda j: abs(j - k))] if near else [0.0] * (cols + 1)
        ys = [0.0]
        for k in range(1, len(rings)):
            ys.append(ys[-1] + max(1e-4, sum(length(sub(rings[k][j], rings[k - 1][j])) for j in range(m)) / m))
        idx = [[self.vert(p) for p in r] for r in rings] if smooth else None
        for k in range(len(rings) - 1):
            for j in range(cols):
                j2 = (j + 1) % m
                corners = [(k, j, j), (k, j2, j + 1), (k + 1, j2, j + 1), (k + 1, j, j)]
                pts, xy, vid = [], [], []
                for (kk, jj, jx) in corners:
                    p = rings[kk][jj]
                    if pts and length(sub(p, pts[-1])) < 1e-7:
                        continue
                    pts.append(p)
                    xy.append((xs[kk][jx], ys[kk]))
                    vid.append(idx[kk][jj] if smooth else None)
                if len(pts) > 2 and length(sub(pts[0], pts[-1])) < 1e-7:
                    pts.pop(), xy.pop(), vid.pop()
                if len(pts) < 3 or length(newell(pts)) < 1e-10:
                    continue
                uv = [(x / uv_scale[0], y / uv_scale[1]) for x, y in xy] if uv_scale else None
                if smooth:
                    self.face(vid, mat, True, uv, (key, xy))
                else:
                    self.poly(pts, mat, uv=uv, isl=(key, xy))
        if cap0:
            self.poly(rings[0][::-1], cap0)
        if cap1:
            self.poly(rings[-1], cap1)

    def lathe(self, c, profile, mat, n=12, smooth=True, cap0=None, cap1=None, phase=0.0, uv_scale=None):
        """Surface of revolution about the vertical axis through c = (u, v). profile = [(r, z), ...] going up the
        outside (and inward over the top). n = segments around."""
        rings = []
        for r, z in profile:
            rings.append([(c[0] + r * math.cos(phase + TAU * j / n), c[1] + r * math.sin(phase + TAU * j / n), z)
                          for j in range(n)])
        self.loft(rings, mat, smooth=smooth, cap0=cap0, cap1=cap1, uv_scale=uv_scale)

    def extrude(self, profile, origin, out, along, width, mat, caps=True, cap_mat=None, offset=0.0, smooth=False):
        """Extrude a 2D profile [(d, z)] (counter-clockwise with d to the right, z up) along a horizontal
        direction. The profile lies in the vertical plane through `origin` = (u, v) that contains the horizontal
        unit vector `out` = (u, v); it is swept along `along` = (u, v) over `width`, centered (plus `offset`).
        Use it for cornices, copings, sills, buttresses with a batter. The sweep is one lightmap island."""
        o = (float(origin[0]), float(origin[1]))
        h = width / 2.0

        def P(d, z, t):
            return (o[0] + out[0] * d + along[0] * t, o[1] + out[1] * d + along[1] * t, z)

        key = self.island()
        run = 0.0
        n = len(profile)
        ids = None
        if smooth:
            ids = [(self.vert(P(d, z, offset - h)), self.vert(P(d, z, offset + h))) for d, z in profile]
        for i in range(n):
            a, b = profile[i], profile[(i + 1) % n]
            e = math.hypot(b[0] - a[0], b[1] - a[1])
            if e < 1e-7:
                continue
            dn = (b[1] - a[1], -(b[0] - a[0]))  # outward in (d, z)
            hint = (out[0] * dn[0], out[1] * dn[0], dn[1])
            xy = [(offset - h, run), (offset + h, run), (offset + h, run + e), (offset - h, run + e)]
            if smooth:
                j = (i + 1) % n
                q = [ids[i][0], ids[i][1], ids[j][1], ids[j][0]]
                if dot(newell([self.verts[k] for k in q]), hint) < 0:
                    q, xy = q[::-1], xy[::-1]
                self.face(q, mat, True, None, (key, xy))
            else:
                self.poly([P(a[0], a[1], offset - h), P(a[0], a[1], offset + h), P(b[0], b[1], offset + h),
                           P(b[0], b[1], offset - h)], mat, hint, isl=(key, xy))
            run += e
        if caps:
            cm = cap_mat or mat
            self.poly([P(d, z, offset - h) for d, z in profile], cm, (-along[0], -along[1], 0.0))
            self.poly([P(d, z, offset + h) for d, z in profile], cm, (along[0], along[1], 0.0))

    def wprofile(self, wf, profile, s0, s1, mat, caps=True, cap_mat=None, smooth=False):
        """Extrude a profile [(out, z)] (counter-clockwise, out to the right) along a wall from s0 to s1."""
        mid = wf.P((s0 + s1) / 2.0, 0.0)
        self.extrude(profile, (mid[0], mid[1]), wf.n, wf.d, abs(s1 - s0), mat, caps=caps, cap_mat=cap_mat, smooth=smooth)

    def cyl(self, p, q, r, mat, n=8, caps=False, smooth=True, r1=None):
        """Cylinder (or cone frustum with end radius r1) between two 3D points. One lightmap island."""
        r1 = r if r1 is None else r1
        ax = norm(sub(q, p))
        ref = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0.0, 0.0)
        e1 = norm(cross(ax, ref))
        e2 = cross(ax, e1)
        rings = []
        for base, rr in ((p, r), (q, r1)):
            rings.append([add(base, add(mul(e1, rr * math.cos(TAU * j / n)), mul(e2, rr * math.sin(TAU * j / n))))
                          for j in range(n)])
        # make the rings counter-clockwise seen from the far end, so the loft faces outward
        test = [rings[0][0], rings[0][1], rings[1][1], rings[1][0]]
        mid = mul(add(add(test[0], test[1]), add(test[2], test[3])), 0.25)
        axis_pt = add(p, mul(ax, dot(sub(mid, p), ax)))
        if dot(newell(test), sub(mid, axis_pt)) < 0:
            rings = [[ring[0]] + ring[:0:-1] for ring in rings]
        self.loft(rings, mat, smooth=smooth)
        if caps:
            self.poly(rings[0], mat, mul(ax, -1.0))
            self.poly(rings[1], mat, ax)

    # ---- walls
    def wall(self, wf, z0, z1, mat, ops=(), s0=0.0, s1=None, top=None, name=None):
        """Wall panel on `wf` from s0 to s1 and z0 to z1 with openings (class Op) cut out and filled.

        `top`: optional [(s, z)] polyline replacing the level top edge (rakes, gables). Openings must not
        overlap along s and must stay below the top line. Every opening is recorded in self.openings under
        Op.tag, or "<name>_<n>" counted along the wall."""
        if s1 is None:
            s1 = wf.L
        for i, op in enumerate(sorted(ops, key=lambda o: o.s)):
            c = wf.P(op.s, op.z0)
            self.openings.append({"id": op.tag or "%s_%d" % (name or "wall%d" % len(self.openings), i + 1),
                                  "wall": name, "shape": op.kind, "fill": op.fill, "u": c[0], "v": c[1],
                                  "nu": wf.n[0], "nv": wf.n[1], "width": op.w, "sill": op.z0, "head": op.z1,
                                  "spring": op.spring(), "depth": op.depth})
        seg = self.arc_seg
        nrm = wf.n3()
        topline = top if top is not None else [(s0, z1), (s1, z1)]
        breaks = [p[0] for p in topline]

        def ztop(s):
            return interp(topline, s)

        def panel(a, b):
            if b - a < 1e-6:
                return
            cuts = [a] + [x for x in breaks if a + 1e-6 < x < b - 1e-6] + [b]
            for i in range(len(cuts) - 1):
                x0, x1 = cuts[i], cuts[i + 1]
                self.poly([wf.P(x0, z0), wf.P(x1, z0), wf.P(x1, ztop(x1)), wf.P(x0, ztop(x0))], mat, nrm)

        cursor = s0
        for op in sorted(ops, key=lambda o: o.s):
            a, b = op.a, op.b
            if a < cursor - 1e-6 or b > s1 + 1e-6:
                raise ValueError("opening at s=%.2f (%.2f..%.2f) overlaps its neighbour or leaves the wall %.2f..%.2f"
                                 % (op.s, a, b, s0, s1))
            panel(cursor, a)
            if op.z0 > z0 + 1e-6:
                self.poly([wf.P(a, z0), wf.P(b, z0), wf.P(b, op.z0), wf.P(a, op.z0)], mat, nrm)
            head = op.head(seg)
            # split the head where the top line bends, so the wall above follows a gable
            full = [head[0]]
            for i in range(1, len(head)):
                (x0, y0), (x1, y1) = head[i - 1], head[i]
                for x in breaks:
                    if x0 + 1e-6 < x < x1 - 1e-6:
                        full.append((x, y0 + (y1 - y0) * (x - x0) / (x1 - x0)))
                full.append(head[i])
            for i in range(len(full) - 1):
                (x0, y0), (x1, y1) = full[i], full[i + 1]
                t0, t1 = ztop(x0), ztop(x1)
                if t0 - y0 < 1e-6 and t1 - y1 < 1e-6:
                    continue
                self.poly([wf.P(x0, y0), wf.P(x1, y1), wf.P(x1, t1), wf.P(x0, t0)], mat, nrm)
            self.opening(wf, op, mat)
            cursor = b
        panel(cursor, s1)

    def opening(self, wf, op, wall_mat):
        """Reveal and infill of one opening (wall() calls this; call it yourself for a hole you cut by hand)."""
        seg = self.arc_seg
        loop = op.loop(seg)
        n = len(loop)
        if op.fill == "none":
            D = op.depth if self.lod == 0 else 0.0
            back = D
        else:
            D = op.depth if self.lod == 0 else 0.0          # frame plane
            back = D + 0.025 if self.lod == 0 else 0.0      # glass / door plane
        rmat = op.reveal or wall_mat
        cs = sum(p[0] for p in loop) / n
        cz = sum(p[1] for p in loop) / n
        if back > 0.0:
            key = self.island()
            run = 0.0
            prev = None  # (edge index, far-end vertex ids) of the previous curved edge
            for i in range(n):
                (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % n]
                e = math.hypot(x1 - x0, y1 - y0)
                if e < 1e-6:
                    continue
                curved = op.curved() and 2 <= i < n - 1
                xy = [(run, 0.0), (run + e, 0.0), (run + e, back), (run, back)]
                hint = sub(wf.P(cs, cz, -back / 2), wf.P((x0 + x1) / 2, (y0 + y1) / 2, -back / 2))
                if curved:
                    if prev is not None and prev[0] == i - 1:
                        v0, v3 = prev[1]
                    else:
                        v0, v3 = self.vert(wf.P(x0, y0)), self.vert(wf.P(x0, y0, -back))
                    v1, v2 = self.vert(wf.P(x1, y1)), self.vert(wf.P(x1, y1, -back))
                    q = [v0, v1, v2, v3]
                    if dot(newell([self.verts[k] for k in q]), hint) < 0:
                        q, xy = q[::-1], xy[::-1]
                    self.face(q, rmat, True, None, (key, xy))
                    prev = (i, (v1, v2))
                else:
                    self.poly([wf.P(x0, y0), wf.P(x1, y1), wf.P(x1, y1, -back), wf.P(x0, y0, -back)], rmat, hint,
                              isl=(key, xy))
                run += e
        if op.fill == "none":
            return
        nrm = wf.n3()
        if op.fill == "dark":
            self.poly([wf.P(x, y, -back) for x, y in loop], op.fill_mat, nrm)
            return
        if self.lod > 0:
            self.poly([wf.P(x, y, -back) for x, y in loop], op.glass if op.fill == "window" else op.door_mat, nrm)
            return
        f = op.frame
        inner = op.loop(seg, f)
        fm = op.frame_mat if op.fill == "window" else op.door_mat
        for i in range(n):
            j = (i + 1) % n
            self.poly([wf.P(*loop[i], -D), wf.P(*loop[j], -D), wf.P(*inner[j], -D), wf.P(*inner[i], -D)], fm, nrm)
        a, b = op.a + f, op.b - f
        zb = op.z0 + f
        zs = op.spring() - (f * 0.4 if op.kind == "pointed" else 0.0) if op.kind != "rect" else op.z1 - f
        bw = 0.035
        bd = D + 0.008

        def bar(x0, x1, y0, y1, m):
            self.poly([wf.P(x0, y0, -bd), wf.P(x1, y0, -bd), wf.P(x1, y1, -bd), wf.P(x0, y1, -bd)], m, nrm)

        if op.fill == "window":
            self.poly([wf.P(x, y, -back) for x, y in loop], op.glass, nrm)
            nx, ny = op.bars
            for i in range(1, nx + 1):
                x = a + (b - a) * i / (nx + 1)
                bar(x - bw / 2, x + bw / 2, zb, interp(op.head(seg, f), x), op.frame_mat)
            for i in range(1, ny + 1):
                y = zb + (zs - zb) * i / (ny + 1 if op.kind == "rect" else ny)
                if y < op.z1 - f - 1e-3:
                    bar(a, b, y - bw / 2, y + bw / 2, op.frame_mat)
        else:  # door: timber leaves with a glazed upper panel each, and a glazed head above the transom
            leaves = max(1, op.bars[0])
            ztr = op.transom if op.transom is not None else zs
            self.poly([wf.P(x, y, -back) for x, y in loop], op.door_mat, nrm)
            lw = (b - a) / leaves
            gp = back - 0.012
            for i in range(leaves):
                x0 = a + lw * i + 0.11
                x1 = a + lw * (i + 1) - 0.11
                g0 = zb + (ztr - zb) * 0.42
                g1 = ztr - 0.14
                if x1 - x0 > 0.05 and g1 - g0 > 0.05:
                    self.poly([wf.P(x0, g0, -gp), wf.P(x1, g0, -gp), wf.P(x1, g1, -gp), wf.P(x0, g1, -gp)], op.glass, nrm)
            if ztr < op.z1 - f - 0.05:
                top = [(x, y) for x, y in op.head(seg, f + 0.07) if y > ztr + 0.07]
                if len(top) >= 2:
                    pg = [(top[0][0], ztr + 0.07), (top[-1][0], ztr + 0.07)] + top[::-1]
                    self.poly([wf.P(x, y, -gp) for x, y in pg], op.glass, nrm)

    def wall_band(self, wf, s0, s1, z0, z1, mat, out=0.04, base=0.0, uv=None, ends=True, top=True, bottom=True):
        """A course standing `out` proud of the wall (front, top, bottom and end faces). `base` = offset of the
        wall surface it sits on."""
        f = base + out
        nrm = wf.n3()
        self.poly([wf.P(s0, z0, f), wf.P(s1, z0, f), wf.P(s1, z1, f), wf.P(s0, z1, f)], mat, nrm, uv=uv)
        if out <= 0:
            return
        if top:
            self.poly([wf.P(s0, z1, f), wf.P(s1, z1, f), wf.P(s1, z1, base), wf.P(s0, z1, base)], mat, (0, 0, 1))
        if bottom:
            self.poly([wf.P(s0, z0, base), wf.P(s1, z0, base), wf.P(s1, z0, f), wf.P(s0, z0, f)], mat, (0, 0, -1))
        if ends:
            d = wf.d3()
            self.poly([wf.P(s0, z0, base), wf.P(s0, z0, f), wf.P(s0, z1, f), wf.P(s0, z1, base)], mat, mul(d, -1.0))
            self.poly([wf.P(s1, z0, f), wf.P(s1, z0, base), wf.P(s1, z1, base), wf.P(s1, z1, f)], mat, d)

    def strip_band(self, wf, s0, s1, z0, z1, mat, strip, out=0.03, base=0.0, strips=4, stretch=1.0, phase=0.0,
                   edge_mat=None):
        """A decorative course textured from one horizontal strip of a band atlas (strip 0 = top of the image, the
        image holds `strips` strips). U follows the wall at the strip's own aspect so the pattern keeps its
        proportions: one repeat is strips * height * stretch meters long. edge_mat: material of the thin top,
        bottom and end faces (default: the band material, sampled at the strip's lower left corner)."""
        h = z1 - z0
        per = strips * h * stretch
        pad = 0.012 / strips
        vb = 1.0 - (strip + 1) / strips + pad
        vt = 1.0 - strip / strips - pad
        uv = [((s0 - phase) / per, vb), ((s1 - phase) / per, vb), ((s1 - phase) / per, vt), ((s0 - phase) / per, vt)]
        f = base + out
        self.poly([wf.P(s0, z0, f), wf.P(s1, z0, f), wf.P(s1, z1, f), wf.P(s0, z1, f)], mat, wf.n3(), uv=uv)
        if out > 0 and self.lod == 0:
            em = edge_mat or mat
            euv = None if edge_mat else [(0.0, vb), (0.01, vb), (0.01, vb + 0.01), (0.0, vb + 0.01)]
            self.poly([wf.P(s0, z1, f), wf.P(s1, z1, f), wf.P(s1, z1, base), wf.P(s0, z1, base)], em, (0, 0, 1), uv=euv)
            self.poly([wf.P(s0, z0, base), wf.P(s1, z0, base), wf.P(s1, z0, f), wf.P(s0, z0, f)], em, (0, 0, -1), uv=euv)
            d = wf.d3()
            self.poly([wf.P(s0, z0, base), wf.P(s0, z0, f), wf.P(s0, z1, f), wf.P(s0, z1, base)], em, mul(d, -1.0), uv=euv)
            self.poly([wf.P(s1, z0, f), wf.P(s1, z0, base), wf.P(s1, z1, base), wf.P(s1, z1, f)], em, d, uv=euv)

    def arch_ring(self, wf, c, spring, r_in, r_out, mat, out=0.03, base=0.0, legs_to=None, uv="radial",
                  tex=(1.0, 1.0), strip=None, strips=4, rim=True, a0=0.0, a1=math.pi):
        """A ring (archivolt) on a wall around an arched opening centered at s = c with its springing at `spring`.

        uv = "radial": the texture's u axis points at the center (brick voussoirs); tex = texture size in meters.
        uv = "box": plain world-scale mapping.
        strip = k: use strip k of a band atlas, running around the arc.
        legs_to: continue both feet straight down to this height (stilted arch).
        a0, a1: start and end angle in radians (0 = right springing, pi = left springing)."""
        seg = self.arc_seg if a1 - a0 > 1.0 else max(2, self.arc_seg // 2)
        f = base + out
        nrm = wf.n3()
        rm = (r_in + r_out) / 2.0
        h = r_out - r_in
        pad = 0.012 / strips

        def uvq(l0, l1):
            if strip is not None:
                per = strips * h
                vb = 1.0 - (strip + 1) / strips + pad
                vt = 1.0 - strip / strips - pad
                return [(l0 / per, vb), (l1 / per, vb), (l1 / per, vt), (l0 / per, vt)]
            if uv == "radial":
                return [(0.0, l0 / tex[1]), (0.0, l1 / tex[1]), (h / tex[0], l1 / tex[1]), (h / tex[0], l0 / tex[1])]
            return None

        run = 0.0
        legs = legs_to is not None and legs_to < spring - 1e-6
        if legs:
            lh = spring - legs_to
            self.poly([wf.P(c + r_in, legs_to, f), wf.P(c + r_in, spring, f), wf.P(c + r_out, spring, f),
                       wf.P(c + r_out, legs_to, f)], mat, nrm, uv=uvq(0.0, lh))
            run = lh
        for i in range(seg):
            t0 = a0 + (a1 - a0) * i / seg
            t1 = a0 + (a1 - a0) * (i + 1) / seg
            l0, l1 = run + rm * (t0 - a0), run + rm * (t1 - a0)
            pts = [wf.P(c + r_in * math.cos(t0), spring + r_in * math.sin(t0), f),
                   wf.P(c + r_in * math.cos(t1), spring + r_in * math.sin(t1), f),
                   wf.P(c + r_out * math.cos(t1), spring + r_out * math.sin(t1), f),
                   wf.P(c + r_out * math.cos(t0), spring + r_out * math.sin(t0), f)]
            self.poly(pts, mat, nrm, uv=uvq(l0, l1))
            if rim and out > 0 and self.lod == 0:
                o0 = wf.P(c + r_out * math.cos(t0), spring + r_out * math.sin(t0), f)
                o1 = wf.P(c + r_out * math.cos(t1), spring + r_out * math.sin(t1), f)
                b0 = wf.P(c + r_out * math.cos(t0), spring + r_out * math.sin(t0), base)
                b1 = wf.P(c + r_out * math.cos(t1), spring + r_out * math.sin(t1), base)
                tm = (t0 + t1) / 2
                hint = add(mul(wf.d3(), math.cos(tm)), (0.0, 0.0, math.sin(tm)))
                q = uvq(l0, l1)
                self.poly([o0, o1, b1, b0], mat, hint, uv=None if q is None else [q[0]] * 4)
        if legs:
            run += rm * (a1 - a0)
            lh = spring - legs_to
            self.poly([wf.P(c - r_out, legs_to, f), wf.P(c - r_out, spring, f), wf.P(c - r_in, spring, f),
                       wf.P(c - r_in, legs_to, f)], mat, nrm, uv=uvq(run, run + lh))
            if rim and out > 0 and self.lod == 0:
                d = wf.d3()
                for sgn in (1.0, -1.0):
                    x = c + sgn * r_out
                    self.poly([wf.P(x, legs_to, base), wf.P(x, legs_to, f), wf.P(x, spring, f), wf.P(x, spring, base)],
                              mat, mul(d, sgn))

    def curtain_wall(self, wf, s0, s1, z0, z1, nx, ny, glass="glass", frame="frame", mullion=0.06, depth=0.10,
                     recess=0.0, cap=True):
        """A glazed grid: one glass plane `recess` behind the wall line and nx x ny panes divided by mullions that
        stand `depth` proud of the glass. LOD 1 keeps the glass and flat mullion strips."""
        nrm = wf.n3()
        g = -recess
        self.poly([wf.P(s0, z0, g), wf.P(s1, z0, g), wf.P(s1, z1, g), wf.P(s0, z1, g)], glass, nrm)
        m = mullion / 2.0
        xs = [s0 + (s1 - s0) * i / nx for i in range(nx + 1)]
        zs = [z0 + (z1 - z0) * j / ny for j in range(ny + 1)]
        if self.lod > 0:
            for x in xs:
                a, b = max(s0, x - m), min(s1, x + m)
                self.poly([wf.P(a, z0, g + 0.01), wf.P(b, z0, g + 0.01), wf.P(b, z1, g + 0.01), wf.P(a, z1, g + 0.01)], frame, nrm)
            for z in zs:
                a, b = max(z0, z - m), min(z1, z + m)
                self.poly([wf.P(s0, a, g + 0.012), wf.P(s1, a, g + 0.012), wf.P(s1, b, g + 0.012), wf.P(s0, b, g + 0.012)], frame, nrm)
            return
        for x in xs:
            self.wbox(wf, max(s0, x - m), min(s1, x + m), g, g + depth, z0, z1, frame, skip="KB" + ("" if cap else "T"))
        for z in zs:
            self.wbox(wf, s0, s1, g, g + depth * 0.98, max(z0, z - m), min(z1, z + m), frame, skip="KLR")

    def stairs(self, wf, s0, s1, z0, z1, n, run, mat, tread=None, sides=True, down_to=None):
        """A straight flight in front of a wall line: the landing edge lies on `wf` at height z1 and n risers lead
        down and outward to z0, each tread `run` deep. tread: material of the treads (default mat).
        down_to: bottom of the side faces (default z0)."""
        rise = (z1 - z0) / n
        d, nrm = wf.d3(), wf.n3()
        zb = z0 if down_to is None else down_to
        for k in range(1, n + 1):
            zt = z1 - k * rise           # top of this step (the last one is the ground itself)
            o0, o1 = (k - 1) * run, k * run
            # riser from the step above down to this tread
            self.poly([wf.P(s0, zt, o0), wf.P(s1, zt, o0), wf.P(s1, zt + rise, o0), wf.P(s0, zt + rise, o0)], mat, nrm)
            if k < n:
                self.poly([wf.P(s0, zt, o0), wf.P(s1, zt, o0), wf.P(s1, zt, o1), wf.P(s0, zt, o1)], tread or mat, (0, 0, 1))
                if sides and zt > zb + 1e-6:
                    self.poly([wf.P(s0, zb, o0), wf.P(s0, zb, o1), wf.P(s0, zt, o1), wf.P(s0, zt, o0)], mat, mul(d, -1.0))
                    self.poly([wf.P(s1, zb, o0), wf.P(s1, zb, o1), wf.P(s1, zt, o1), wf.P(s1, zt, o0)], mat, d)

    # ---- separately named objects
    def door_leaf(self, wf, s0, s1, z0, z1, name, out=-0.2, thick=0.05, hinge="L", mat="door", glass="glass",
                  glazed=(0.45, 0.9), stile=0.11):
        """One door leaf as its own object `name` (prefix it door_), hinged at s0 (hinge="L") or s1 ("R").
        out: where its front face stands relative to the wall face (negative = set back in the reveal).
        glazed: (from, to) as fractions of the leaf height that are glass, or None for a solid leaf.
        Cut the doorway itself with Op(fill="none", depth=wall thickness): a real hole stays behind the leaf."""
        hs = s0 if hinge == "L" else s1
        with self.part(name, wf.P(hs, z0, out - thick / 2.0)):
            self.wbox(wf, s0, s1, out - thick, out, z0, z1, mat, skip="B")
            if glazed:
                g0, g1 = z0 + (z1 - z0) * glazed[0], z0 + (z1 - z0) * glazed[1]
                a, b = s0 + stile, s1 - stile
                if b - a > 0.05:
                    n = wf.n3()
                    f, k = out + 0.006, out - thick - 0.006
                    self.poly([wf.P(a, g0, f), wf.P(b, g0, f), wf.P(b, g1, f), wf.P(a, g1, f)], glass, n)
                    self.poly([wf.P(a, g0, k), wf.P(b, g0, k), wf.P(b, g1, k), wf.P(a, g1, k)], glass, mul(n, -1.0))

    def glass_pane(self, wf, outline, name, out=-0.2, glass="glass", two_sided=True):
        """Fixed glazing as its own object `name` (prefix it glass_entry_ at entrances): outline = [(s, z), ...]
        on the wall, `out` its position relative to the wall face."""
        cs = sum(q[0] for q in outline) / len(outline)
        z0 = min(q[1] for q in outline)
        with self.part(name, wf.P(cs, z0, out)):
            n = wf.n3()
            self.poly([wf.P(x, z, out) for x, z in outline], glass, n)
            if two_sided:
                self.poly([wf.P(x, z, out - 0.012) for x, z in outline], glass, mul(n, -1.0))

    # ---- roofs
    def roof(self, p0, p1, z, slope, run, mat, lo=None, hi=None, pitch=0.24, amp=0.055, thick=0.07, eave=True,
             corrugate=True, tex=(1.92, 1.98), flat_mat=None, sub_n=4):
        """A roof plane. The eave runs from p0 to p1 (u, v) at height z (top of the tile bed); the plane rises to
        the left at `slope` (rise over run) for `run` meters of plan depth.

        lo / hi: [(a, b), ...] breakpoints limiting the plan depth b along the eave coordinate a (hips, valleys,
        cut-backs); default 0 and `run`.
        LOD 0 with corrugate=True makes continuous half-round tile rows (pitch, amp) that run eave to ridge; the
        texture supplies the course lines: use tex = (columns * pitch, texture height in meters). Otherwise the
        plane is flat and uses `flat_mat` (or `mat`), whose texture should carry the tile profile.
        Returns the island key used for UV1."""
        du, dv = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(du, dv)
        al = (du / L, dv / L)
        up = (-al[1], al[0])  # 90 degrees counter-clockwise: upslope
        k = math.sqrt(1.0 + slope * slope)
        nrm = (-slope * up[0] / k, -slope * up[1] / k, 1.0 / k)
        lo = lo or [(0.0, 0.0), (L, 0.0)]
        hi = hi or [(0.0, run), (L, run)]
        key = self.island()
        ekey = self.island()

        def P(a, b, w=0.0):
            return (p0[0] + al[0] * a + up[0] * b + nrm[0] * w, p0[1] + al[1] * a + up[1] * b + nrm[1] * w,
                    z + slope * b + nrm[2] * w)

        wavy = corrugate and self.lod == 0
        m = mat if wavy or not flat_mat else flat_mat
        cuts = sorted(set([0.0, L] + [round(p[0], 6) for p in lo + hi if 0.0 < p[0] < L]))
        if wavy:
            ncol = int(math.ceil(L / pitch - 1e-9))
            samples = []  # (a, is_valley)
            for c in range(ncol + 1):
                for j in range(sub_n):
                    a = (c + j / sub_n) * pitch
                    if a < L - 1e-6:
                        samples.append((a, j == 0))
            samples.append((L, abs(L / pitch - round(L / pitch)) < 1e-6))
            have = [s[0] for s in samples]
            for cpt in cuts:
                if min(abs(cpt - h) for h in have) > 1e-4:
                    samples.append((cpt, False))
            samples.sort(key=lambda s: s[0])
        else:
            samples = [(c, True) for c in cuts]

        def wave(a):
            return amp * abs(math.sin(math.pi * a / pitch)) if wavy else 0.0

        def uv0(a, b):
            return (a / tex[0], b * k / tex[1])

        prev = None
        for a, valley in samples:
            b0, b1 = interp(lo, a), interp(hi, a)
            b1 = max(b0, b1)
            w = wave(a)
            cur = {"a": a, "b0": b0, "b1": b1, "w": w}
            # a valley sample gets two sets of vertices so the crease between tile rows stays sharp
            cur["L"] = (self.vert(P(a, b0, w)), self.vert(P(a, b1, w)))
            cur["R"] = (self.vert(P(a, b0, w)), self.vert(P(a, b1, w))) if (valley or not wavy) else cur["L"]
            if prev is not None:
                A, B = prev["R"], cur["L"]
                e0 = prev["b1"] - prev["b0"] > 1e-5
                e1 = cur["b1"] - cur["b0"] > 1e-5
                if e0 or e1:
                    pa, pb = prev["a"], cur["a"]
                    idx = [A[0], B[0]] + ([B[1]] if e1 else []) + ([A[1]] if e0 else [])
                    ab = [(pa, prev["b0"]), (pb, cur["b0"])] + ([(pb, cur["b1"])] if e1 else []) + \
                         ([(pa, prev["b1"])] if e0 else [])
                    self.face(idx, m, wavy, [uv0(x, y) for x, y in ab], (key, [(x, y * k) for x, y in ab]))
                    if eave and wavy:
                        # the cut ends of the tile row at the eave
                        q = [P(pa, prev["b0"], prev["w"]), P(pa, prev["b0"], -thick), P(pb, cur["b0"], -thick),
                             P(pb, cur["b0"], cur["w"])]
                        self.poly(q, m, (-up[0], -up[1], -0.2),
                                  uv=[uv0(pa, 0.0), uv0(pa, 0.02), uv0(pb, 0.02), uv0(pb, 0.0)],
                                  isl=(ekey, [(pa, thick + prev["w"]), (pa, 0.0), (pb, 0.0), (pb, thick + cur["w"])]))
            prev = cur
        return key

    def ridge_tiles(self, p, q, mat, r=0.11, seg=0.42, n=6, tex=(1.92, 1.98), taper=0.82):
        """Half-round ridge or hip tiles along the 3D line p -> q (p = the lower end on a hip): overlapping tapered
        barrels with their open side down. LOD 1: one plain half barrel with 3 faces."""
        ax = sub(q, p)
        L = length(ax)
        if L < 1e-6:
            return
        ax = mul(ax, 1.0 / L)
        side = norm(cross(ax, (0.0, 0.0, 1.0)))
        if length(side) < 1e-6:
            side = (1.0, 0.0, 0.0)
        upv = cross(side, ax)
        key = self.island()
        if self.lod > 0:
            count, n = 1, 3
        else:
            count = max(1, int(round(L / seg)))
        step = L / count

        def ring(s, rr):
            c = add(p, mul(ax, s))
            return [add(c, add(mul(side, rr * math.cos(math.pi * j / n)), mul(upv, rr * math.sin(math.pi * j / n))))
                    for j in range(n + 1)]

        for i in range(count):
            s0, s1 = i * step, (i + 1) * step + (0.04 if (i < count - 1 and self.lod == 0) else 0.0)
            r0, r1 = (r, r * taper) if self.lod == 0 else (r, r)
            a, b = ring(s0, r0), ring(s1, r1)
            ia, ib = [self.vert(x) for x in a], [self.vert(x) for x in b]
            for j in range(n):
                quad = [ia[j], ia[j + 1], ib[j + 1], ib[j]]
                x0, x1 = r * math.pi * j / n, r * math.pi * (j + 1) / n
                y0 = i * (step + 0.08)
                xy = [(x0, y0), (x1, y0), (x1, y0 + s1 - s0), (x0, y0 + s1 - s0)]
                pts = [self.verts[t] for t in quad]
                mid = mul(add(add(pts[0], pts[1]), add(pts[2], pts[3])), 0.25)
                if dot(newell(pts), sub(mid, add(p, mul(ax, dot(sub(mid, p), ax))))) < 0:
                    quad, xy = quad[::-1], xy[::-1]
                self.face(quad, mat, True, [(x / tex[0], (y - y0 + s0) / tex[1]) for x, y in xy], (key, xy))
            if self.lod == 0:
                self.poly(a, mat, mul(ax, -1.0))  # the butt end

    # ---- output
    def finish(self, tex_scale=None, lightmap_margin=0.004, cell=6.0):
        """Fill in UV0 (box mapping where not explicit) and UV1 (packed lightmap layout). Returns lightmap info.
        tex_scale: {material name: (width_m, height_m)} real size of each material's texture."""
        tex_scale = tex_scale or {}
        V = self.verts
        isl = uvlib.Islands(cell)
        uv0 = []
        for fi, f in enumerate(self.faces):
            pts = [V[i] for i in f]
            n = norm(newell(pts))
            if self.fuv[fi] is not None:
                uv0.append(list(self.fuv[fi]))
            else:
                su, sv = tex_scale.get(self.mats[self.fmat[fi]], (1.0, 1.0))
                uv0.append(uvlib.box_uv(pts, n, su, sv))
            ex = self.fisl[fi]
            if isinstance(ex, tuple):
                isl.add_xy(fi, ex[0], ex[1])
            else:
                isl.add(fi, pts, n, sub=ex or 0)
        uv1, info = isl.layout(lightmap_margin)
        self._uv0 = uv0
        self._uv1 = [uv1[fi] for fi in range(len(self.faces))]
        self.lightmap = info
        return info

    def to_object(self, frame, materials, collection=None, tex_scale=None):
        """Create the Blender mesh object(s), rotated from the grid frame into the world frame, and return the
        main one. self.objects then lists the main object followed by one object per part(): pass that list to
        gltf.export_glb(). frame: footprint.Frame (or anything with .c and .s = cos and sin of the grid angle).
        materials: {name: bpy material} for every material name used. tex_scale: see finish()."""
        import bpy

        if not hasattr(self, "_uv0"):
            self.finish(tex_scale)
        missing = [m for m in self.mats if m not in materials]
        if missing:
            raise KeyError("%s: no material for %s" % (self.name, missing))
        c, s = frame.c, frame.s
        coll = collection or bpy.context.scene.collection
        by_part = [[] for _ in self.parts]
        for fi, pi in enumerate(self.fpart):
            by_part[pi].append(fi)
        self.objects = []
        for pi, part in enumerate(self.parts):
            fids = by_part[pi]
            if not fids:
                continue
            used = sorted({v for fi in fids for v in self.faces[fi]})
            remap = {v: i for i, v in enumerate(used)}
            o = part["origin"]
            co = np.array([self.verts[v] for v in used], dtype=np.float64).reshape(-1, 3) - np.array(o)
            world = np.empty_like(co)
            world[:, 0] = co[:, 0] * c - co[:, 1] * s
            world[:, 1] = co[:, 0] * s + co[:, 1] * c
            world[:, 2] = co[:, 2]
            slots, slot_of, fm = [], {}, []
            for fi in fids:
                mname = self.mats[self.fmat[fi]]
                if mname not in slot_of:
                    slot_of[mname] = len(slots)
                    slots.append(mname)
                fm.append(slot_of[mname])
            me = bpy.data.meshes.new(part["name"])
            me.from_pydata(world.tolist(), [], [tuple(remap[v] for v in self.faces[fi]) for fi in fids])
            for mname in slots:
                me.materials.append(materials[mname])
            me.polygons.foreach_set("material_index", np.array(fm, dtype=np.int32))
            me.polygons.foreach_set("use_smooth", np.array([self.fsmooth[fi] for fi in fids], dtype=bool))
            l0 = me.uv_layers.new(name=uvlib.UV0)
            l1 = me.uv_layers.new(name=uvlib.UV1)
            flat0 = np.array([c2 for fi in fids for q in self._uv0[fi] for c2 in q], dtype=np.float32)
            flat1 = np.array([c2 for fi in fids for q in self._uv1[fi] for c2 in q], dtype=np.float32)
            if len(flat0) != 2 * len(me.loops) or len(flat1) != 2 * len(me.loops):
                raise RuntimeError("%s: UV count does not match the mesh loops" % part["name"])
            l0.data.foreach_set("uv", flat0)
            l1.data.foreach_set("uv", flat1)
            me.uv_layers.active = l0
            l0.active_render = True
            nf = len(me.polygons)
            me.validate(verbose=False)
            me.update()
            if len(me.polygons) != nf:
                print("[geo] %s: validate() removed %d invalid faces" % (part["name"], nf - len(me.polygons)))
            obj = bpy.data.objects.new(part["name"], me)
            obj.location = (o[0] * c - o[1] * s, o[0] * s + o[1] * c, o[2])
            coll.objects.link(obj)
            self.objects.append(obj)
        return self.objects[0]


def openings_report(mesh, frame):
    """Every opening made by Mesh.wall(), in game coordinates, for a dims.json an interior can be built from.

    Each entry: id, wall, type (door | window | void), shape, width, height, sill_y, head_y, depth (reveal),
    local [x, y, z] = center of the sill on the outer wall face in the GLB's own frame (origin at the anchor,
    +x east, +y up, +z south), world [x, y, z] = the same in game coordinates, and bearing_out = compass degrees
    you face when you walk out through it (0 north, 90 east)."""
    out = []
    for o in mesh.openings:
        X, Y = frame.grid_to_blender(o["u"], o["v"])
        nx = o["nu"] * frame.c - o["nv"] * frame.s
        ny = o["nu"] * frame.s + o["nv"] * frame.c
        gx, gz = frame.blender_to_game(X, Y)
        kind = "door" if (o["fill"] in ("door", "none") and o["sill"] < 1.5 and o["head"] - o["sill"] > 1.9) else \
               ("void" if o["fill"] in ("dark", "none") else "window")
        out.append({"id": o["id"], "wall": o["wall"], "type": kind, "shape": o["shape"],
                    "width": round(o["width"], 3), "height": round(o["head"] - o["sill"], 3),
                    "sill_y": round(o["sill"], 3), "head_y": round(o["head"], 3), "depth": round(o["depth"], 3),
                    "local": [round(X, 3), round(o["sill"], 3), round(-Y, 3)],
                    "world": [round(gx, 3), round(o["sill"], 3), round(gz, 3)],
                    "bearing_out": round(math.degrees(math.atan2(nx, ny)) % 360.0, 1)})
    return out
