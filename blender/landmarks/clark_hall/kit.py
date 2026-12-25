"""Mesh building blocks for Clark Hall: a polygon container with vertex colours, and board-marked concrete walls.

Why not lib.geo.Mesh: this model needs vertex colours (large-scale tone on the concrete, one shared material for all
painted parts), welded vertices (file size) and an atlas mapping for the concrete. Lightmap packing comes from lib.uv.

Everything is authored in the grid frame (u, v, z); z = h - BASE_Y. Faces are counter-clockwise seen from outside.
"""
import math

import params as P

# ------------------------------------------------------------------------------------------------ vectors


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


def norm(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def newell(pts):
    nx = ny = nz = 0.0
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx, ny, nz)


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------------------------------ colour and noise
def lin(hex_or_rgb, k=1.0):
    """sRGB hex (or a linear tuple) to a linear tuple, times k."""
    if isinstance(hex_or_rgb, str):
        h = P.COLORS.get(hex_or_rgb, hex_or_rgb).lstrip("#")
        out = []
        for i in (0, 2, 4):
            c = int(h[i:i + 2], 16) / 255.0
            out.append((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * k)
        return tuple(out)
    return tuple(c * k for c in hex_or_rgb)


def hash01(*ints):
    """Deterministic 0..1 from integers (no dependence on Python's hash seed)."""
    x = 0x9E3779B9
    for i in ints:
        x ^= (int(i) & 0xFFFFFFFF)
        x = (x * 0x85EBCA6B) & 0xFFFFFFFF
        x ^= x >> 13
        x = (x * 0xC2B2AE35) & 0xFFFFFFFF
        x ^= x >> 16
    return x / 4294967296.0


def vnoise(x, y, z, seed=0):
    """Value noise, -1..1."""
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    fx, fy, fz = (t * t * (3 - 2 * t) for t in (fx, fy, fz))
    s = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (fx if dx else 1 - fx) * (fy if dy else 1 - fy) * (fz if dz else 1 - fz)
                s += w * hash01(ix + dx, iy + dy, iz + dz, seed)
    return s * 2.0 - 1.0


def tone(p, base=0.93, seed=1):
    """Large-scale tone of the concrete at a point: pour-to-pour differences, blotches, dirt near the ground."""
    u, v, z = p
    h = z + P.BASE_Y
    lift = math.floor((h - 16.2) / P.LIFT + 1e-4)
    k = base
    k *= 1.0 + 0.060 * vnoise(u / 6.3, v / 6.3, h / 4.4, seed) + 0.055 * vnoise(u / 3.1, v / 3.1, h / 2.2, seed + 7)
    k *= 1.0 + 0.040 * (hash01(lift, round(u / 9.0), round(v / 9.0), seed) - 0.5)
    if h < 1.6:
        k *= 1.0 - 0.17 * math.exp(-max(0.0, h + 0.3) / 0.38)
    w = 0.012 * vnoise(u / 7.7, v / 7.7, h / 5.0, seed + 19)
    return (min(1.0, k * (1.0 + w)), min(1.0, k), min(1.0, k * (1.0 - w * 1.4)))


# ------------------------------------------------------------------------------------------- concrete atlas
# One 2048 x 2048 texture, 7.3152 m wide (8 tie columns, 6 panels). From the bottom up:
ATLAS_W = 8 * P.TIE_U
PLAIN = (0.0, 1033.0 / 2048.0, P.LIFT)              # one full lift with both reveals: at its top and 0.6 m below
SMOOTH = (1043.0 / 2048.0, 1189.0 / 2048.0, 0.60)   # beams, columns, sills, soffits: no ties
WEATHER = (1200.0 / 2048.0, 1.0, 3.42)              # the band under a parapet top: same formwork, with drip stains


def v_plain(h, hmid):
    k = math.floor((hmid - 16.2) / P.LIFT)
    t = min(1.0, max(0.0, (h - 16.2) / P.LIFT - k))
    if hmid < P.FLOORS[0]:                          # the photos show no reveal at the ground: use the plain middle of a lift
        t = max(0.0, t - 1.3 / P.LIFT)
    return PLAIN[0] + (0.0006 + t * 0.9988) * (PLAIN[1] - PLAIN[0])


def v_weather(h, top):
    t = min(1.0, max(0.0, (top - h) / WEATHER[2]))
    return WEATHER[1] - 0.0006 - t * (WEATHER[1] - WEATHER[0] - 0.0012)


def v_smooth(b, extent):
    """b in 0..extent meters across the short side; wider pieces are squeezed into the strip."""
    s = SMOOTH[1] - SMOOTH[0]
    return SMOOTH[0] + s * (b / max(extent, SMOOTH[2]))


# --------------------------------------------------------------------------------------------- trim sheet
# Everything that is not concrete, clay tile or see-through glass shares one material: vertex colour x this sheet, with
# roughness and metalness painted per region. Regions in pixels of the 1024 sheet, from the bottom left. A face without
# UVs takes the middle of its region; explicit UVs are 0..1 inside the region (x may run past 1 only in `mirror`).
TRIM_PX = 1024
TRIM = {
    "paint": (0, 0, 64, 64),            # painted steel, sealant, dark metal
    "satin": (64, 0, 128, 64),          # smoother paint: white stairs and rails
    "darkglass": (128, 0, 192, 64),     # windows that show no room
    "matte": (192, 0, 256, 64),         # room surfaces, membrane roofs, voids
    "metal": (256, 0, 1024, 128),       # galvanized sheet: mottled zinc, 6 m x 1 m
    "collector": (0, 128, 1024, 320),   # solar collector panels, four variants side by side
    "mirror0": (0, 320, 1024, 554),     # what the mirror glass shows: paving, lawn and trees
    "mirror1": (0, 554, 1024, 788),     # the same with the pavilion's tile roof
    "mirror2": (0, 788, 1024, 1022)}    # darker: trees


def trim_uv(name, uv, m):
    x0, y0, x1, y1 = TRIM[name]
    if uv is None:
        c = ((x0 + x1) / 2 / TRIM_PX, (y0 + y1) / 2 / TRIM_PX)
        return [c] * m
    w, h = x1 - x0 - 4, y1 - y0 - 4
    return [((x0 + 2 + a * w) / TRIM_PX, (y0 + 2 + min(1.0, max(0.0, b)) * h) / TRIM_PX) for a, b in uv]


# ------------------------------------------------------------------------------------------------ container
class Part:
    def __init__(self, name, lod=0):
        self.name, self.lod = name, lod
        self.verts, self._key = [], {}
        self.faces, self.fmat, self.fsmooth, self.fuv, self.fcol, self.fisl = [], [], [], [], [], []
        self.mats, self._slot = [], {}
        self._isl = 0
        self.comp = "misc"
        self.tris = {}

    # ---- low level
    def slot(self, name):
        if name not in self._slot:
            self._slot[name] = len(self.mats)
            self.mats.append(name)
        return self._slot[name]

    def island(self):
        self._isl += 1
        return self._isl

    def vert(self, p, tag=None):
        k = (round(p[0], 4), round(p[1], 4), round(p[2], 4), tag)
        i = self._key.get(k)
        if i is None:
            i = len(self.verts)
            self.verts.append((k[0], k[1], k[2]))
            self._key[k] = i
        return i

    def poly(self, pts, mat, n=None, uv=None, col=None, smooth=False, isl=None, tag=None):
        """One polygon. n: a direction it should face (flips the winding if needed). col: None (white), a hex or
        colour name, a linear tuple, a function of the point, or one linear tuple per corner.
        isl: (island id, [(x, y) meters]) for an explicit lightmap unwrap. tag keeps vertices from welding."""
        m = len(pts)
        if col is None:
            cols = [(1.0, 1.0, 1.0)] * m
        elif callable(col):
            cols = [col(p) for p in pts]
        elif isinstance(col, str):
            cols = [lin(col)] * m
        elif isinstance(col, (list,)):
            cols = list(col)
        else:
            cols = [tuple(col)] * m
        if mat in TRIM:
            uvs, mat = trim_uv(mat, uv, m), "trim"
        else:
            uvs = list(uv) if uv is not None else [(0.0, 0.0)] * m
        ixy = list(isl[1]) if isl is not None else [None] * m
        keep = []
        for i in range(m):
            a, b = pts[i], pts[i - 1]
            if abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2]) > 3e-4:
                keep.append(i)
        if len(keep) < 3:
            return
        pts = [pts[i] for i in keep]
        cols, uvs, ixy = [cols[i] for i in keep], [uvs[i] for i in keep], [ixy[i] for i in keep]
        nw = newell(pts)
        if dot(nw, nw) < 1e-13:
            return
        if n is not None and dot(nw, n) < 0.0:
            pts, cols, uvs, ixy = pts[::-1], cols[::-1], uvs[::-1], ixy[::-1]
        idx = [self.vert(p, tag) for p in pts]
        if len(set(idx)) != len(idx):
            return
        self.faces.append(tuple(idx))
        self.fmat.append(self.slot(mat))
        self.fsmooth.append(bool(smooth))
        self.fuv.append(uvs)
        self.fcol.append(cols)
        self.fisl.append((isl[0], ixy) if isl is not None else None)
        self.tris[self.comp] = self.tris.get(self.comp, 0) + len(idx) - 2

    def tri_count(self):
        return sum(len(f) - 2 for f in self.faces)

    # ---- plain shapes (paint, glass, metal)
    def box(self, u0, u1, v0, v1, z0, z1, mat, col=None, skip="", uvf=None):
        """Axis-aligned box. skip: letters of faces to leave out (W E S N T B = -u +u -v +v +z -z)."""
        u0, u1 = min(u0, u1), max(u0, u1)
        v0, v1 = min(v0, v1), max(v0, v1)
        z0, z1 = min(z0, z1), max(z0, z1)
        F = {
            "W": ([(u0, v1, z0), (u0, v0, z0), (u0, v0, z1), (u0, v1, z1)], (-1, 0, 0)),
            "E": ([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], (1, 0, 0)),
            "S": ([(u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1)], (0, -1, 0)),
            "N": ([(u1, v1, z0), (u0, v1, z0), (u0, v1, z1), (u1, v1, z1)], (0, 1, 0)),
            "T": ([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], (0, 0, 1)),
            "B": ([(u0, v0, z0), (u0, v1, z0), (u1, v1, z0), (u1, v0, z0)], (0, 0, -1))}
        for k in "WESNTB":
            if k not in skip:
                pts, n = F[k]
                self.poly(pts, mat, n, uv=uvf(pts, n) if uvf else None, col=col)

    def beam(self, p, q, w, d, mat, col=None, up=(0, 0, 1), caps=True, sides="LRTB"):
        """Rectangular bar from p to q: w across, d along `up`. Its sides share one lightmap strip."""
        ax = norm(sub(q, p))
        L = math.sqrt(dot(sub(q, p), sub(q, p)))
        rt = norm(cross(ax, up))
        if dot(rt, rt) < 0.5:
            rt = norm(cross(ax, (1.0, 0.0, 0.0)))
        up2 = cross(rt, ax)
        a, b = mul(rt, w / 2), mul(up2, d / 2)
        c = [sub(mul(a, -1), b), sub(a, b), add(a, b), add(mul(a, -1), b)]      # bl br tr tl looking along ax
        per = [0.0, w, w + d, 2 * w + d, 2 * (w + d)]
        name = "BRTL"
        nrm = [mul(up2, -1), rt, up2, mul(rt, -1)]
        isl = self.island()
        for i in range(4):
            if name[i] not in sides:
                continue
            j = (i + 1) % 4
            pts = [add(p, c[i]), add(p, c[j]), add(q, c[j]), add(q, c[i])]
            self.poly(pts, mat, nrm[i], col=col, isl=(isl, [(0, per[i]), (0, per[i + 1]), (L, per[i + 1]), (L, per[i])]))
        if caps:
            self.poly([add(p, x) for x in c], mat, mul(ax, -1), col=col)
            self.poly([add(q, x) for x in c], mat, ax, col=col)

    def cyl(self, p, q, r, mat, n=6, col=None, caps=False, smooth=True, r2=None):
        ax = norm(sub(q, p))
        L = math.sqrt(dot(sub(q, p), sub(q, p)))
        ref = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0.0, 0.0)
        e1 = norm(cross(ax, ref))
        e2 = cross(ax, e1)
        r2 = r if r2 is None else r2
        ring = []
        for j in range(n):
            t = 2 * math.pi * (j + 0.5) / n
            ring.append(add(mul(e1, math.cos(t)), mul(e2, math.sin(t))))
        isl, w, tag = self.island(), 2 * math.pi * r / n, ("c", self._isl)
        for j in range(n):
            k = (j + 1) % n
            pts = [add(p, mul(ring[j], r)), add(p, mul(ring[k], r)), add(q, mul(ring[k], r2)), add(q, mul(ring[j], r2))]
            self.poly(pts, mat, add(ring[j], ring[k]), col=col, smooth=smooth, tag=tag if smooth else None,
                      isl=(isl, [(0, j * w), (0, (j + 1) * w), (L, (j + 1) * w), (L, j * w)]))
        if caps:
            self.poly([add(p, mul(x, r)) for x in ring], mat, mul(ax, -1), col=col)
            self.poly([add(q, mul(x, r2)) for x in ring], mat, ax, col=col)

    def pipe(self, pts, r, mat, n=4, col=None):
        """Round-ish rail along a polyline."""
        for i in range(len(pts) - 1):
            self.cyl(pts[i], pts[i + 1], r, mat, n=n, col=col, smooth=n > 4)

    def prism_u(self, prof, u0, u1, mat, col=None, caps=True, closed=True, skip=(), uvf=None):
        """Extrude a (v, z) profile along u. The profile is counter-clockwise with v to the right and z up,
        so its outside is on the right of travel."""
        n = len(prof)
        for i in range(n if closed else n - 1):
            if i in skip:
                continue
            a, b = prof[i], prof[(i + 1) % n]
            nr = (0.0, b[1] - a[1], -(b[0] - a[0]))
            pts = [(u0, a[0], a[1]), (u1, a[0], a[1]), (u1, b[0], b[1]), (u0, b[0], b[1])]
            self.poly(pts, mat, nr, col=col, uv=uvf(pts, nr) if uvf else None)
        if caps:
            self.poly([(u0, v, z) for v, z in prof], mat, (-1, 0, 0), col=col,
                      uv=uvf([(u0, v, z) for v, z in prof], (-1, 0, 0)) if uvf else None)
            self.poly([(u1, v, z) for v, z in prof], mat, (1, 0, 0), col=col,
                      uv=uvf([(u1, v, z) for v, z in prof], (1, 0, 0)) if uvf else None)

    # ---- output
    def to_object(self, frame, materials, collection, lightmap=True, origin=None):
        """Blender mesh object rotated into the world frame. origin: grid point (u, v, z) that becomes the object's
        origin (a door hinge); the default is the building's anchor."""
        import bpy
        import numpy as np

        from lib import uv as luv

        c, s = frame.c, frame.s
        co = np.array(self.verts, dtype=np.float64)
        if origin is not None:
            co = co - np.array(origin, dtype=np.float64)
        w = np.empty_like(co)
        w[:, 0] = co[:, 0] * c - co[:, 1] * s
        w[:, 1] = co[:, 0] * s + co[:, 1] * c
        w[:, 2] = co[:, 2]
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(w.tolist(), [], self.faces)
        me.update()
        if len(me.polygons) != len(self.faces):
            raise RuntimeError("%s: Blender dropped faces" % self.name)
        for name in self.mats:
            me.materials.append(materials[name])
        me.polygons.foreach_set("material_index", np.array(self.fmat, dtype=np.int32))
        me.polygons.foreach_set("use_smooth", np.array(self.fsmooth, dtype=bool))
        l0 = me.uv_layers.new(name=luv.UV0)
        l0.data.foreach_set("uv", np.array([x for f in self.fuv for t in f for x in t], dtype=np.float32))
        info = None
        if lightmap:
            isl = luv.Islands(cell=9.0)
            for i, f in enumerate(self.faces):
                pts = [self.verts[j] for j in f]
                if self.fisl[i] is not None:
                    isl.add_xy(i, self.fisl[i][0], self.fisl[i][1])
                else:
                    isl.add(i, pts, norm(newell(pts)))
            uvs, info = isl.layout(margin=0.0015)
            l1 = me.uv_layers.new(name=luv.UV1)
            l1.data.foreach_set("uv", np.array([x for i in range(len(self.faces)) for t in uvs[i] for x in t], dtype=np.float32))
        ca = me.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="CORNER")
        ca.data.foreach_set("color", np.array([x for f in self.fcol for t in f for x in (t[0], t[1], t[2], 1.0)], dtype=np.float32))
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = 0
        me.uv_layers.active = me.uv_layers[luv.UV0]
        me.uv_layers[luv.UV0].active_render = True
        nl = len(me.loops)
        if me.validate(verbose=True) or len(me.loops) != nl:
            print("[kit] WARNING %s: validate changed the mesh (%d -> %d loops)" % (self.name, nl, len(me.loops)))
        me.update()
        obj = bpy.data.objects.new(self.name, me)
        if origin is not None:
            obj.location = (origin[0] * c - origin[1] * s, origin[0] * s + origin[1] * c, origin[2])
        collection.objects.link(obj)
        self.lightmap = info
        return obj


# ------------------------------------------------------------------------------------------ concrete surfaces
def smooth_uv(pts, n):
    """Map a small concrete face to the tie-free strip: its longer side runs along the texture."""
    n = norm(n)
    if abs(n[2]) > 0.7:
        a, b = [p[0] for p in pts], [p[1] for p in pts]
    elif abs(n[0]) > abs(n[1]):
        a, b = [p[1] for p in pts], [p[2] for p in pts]
    else:
        a, b = [p[0] for p in pts], [p[2] for p in pts]
    if max(b) - min(b) > max(a) - min(a):
        a, b = b, a
    b0, ext = min(b), max(b) - min(b)
    ph = hash01(round(b0 * 10), round(min(a) * 10), 5)
    return [((x / ATLAS_W + ph), v_smooth(y - b0, ext)) for x, y in zip(a, b)]


def cpoly(part, pts, n, k=1.0, tag=None):
    """Smooth concrete polygon with the large-scale tone, darkened by k."""
    part.poly(pts, "concrete", n, uv=smooth_uv(pts, n), col=lambda p: tuple(c * k for c in tone(p)), tag=tag)


def cbox(part, u0, u1, v0, v1, z0, z1, k=1.0, skip="", kb=None):
    """Smooth concrete box. kb: tone of its underside."""
    u0, u1, v0, v1, z0, z1 = min(u0, u1), max(u0, u1), min(v0, v1), max(v0, v1), min(z0, z1), max(z0, z1)
    F = {"W": ([(u0, v1, z0), (u0, v0, z0), (u0, v0, z1), (u0, v1, z1)], (-1, 0, 0)),
         "E": ([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], (1, 0, 0)),
         "S": ([(u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1)], (0, -1, 0)),
         "N": ([(u1, v1, z0), (u0, v1, z0), (u0, v1, z1), (u1, v1, z1)], (0, 1, 0)),
         "T": ([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], (0, 0, 1)),
         "B": ([(u0, v0, z0), (u0, v1, z0), (u1, v1, z0), (u1, v0, z0)], (0, 0, -1))}
    for key in "WESNTB":
        if key not in skip:
            cpoly(part, F[key][0], F[key][1], k if key != "B" or kb is None else kb)


class Hole:
    """Rectangular opening. a0, a1: absolute u (walls along u) or v (walls along v); h0, h1 world heights;
    depth: how far the jambs go in (0 = no jambs). k: tone of the jambs."""

    def __init__(self, a0, a1, h0, h1, depth=0.2, k=0.72, sill_k=0.8):
        self.a0, self.a1, self.h0, self.h1 = min(a0, a1), max(a0, a1), h0, h1
        self.depth, self.k, self.sill_k = depth, k, sill_k


def cuts(lo, hi, extra, step):
    """Sorted break points in [lo, hi] including `extra`, with no gap longer than step."""
    xs = sorted(set([lo, hi] + [x for x in extra if lo + 1e-4 < x < hi - 1e-4]))
    clean = [xs[0]]
    for x in xs[1:]:
        if x - clean[-1] > 1e-4:
            clean.append(x)
    out = [clean[0]]
    for a, b in zip(clean, clean[1:]):
        n = max(1, int(math.ceil((b - a) / step - 1e-6)))
        for i in range(1, n + 1):
            out.append(a + (b - a) * i / n)
    return out


def concrete_ring(part, ring, h0, h1, closed=False, holes=(), weather=None, step=1.8288, rise=1.4, k=1.0, skip=(), tone_seed=1):
    """Board-marked concrete walls along a (u, v) polyline with the outside on the right of travel.

    Every wall is cut at the real construction joints, where the texture starts a new lift. The reveals themselves are
    in the texture (colour and normal): 45 mm grooves modeled as geometry broke into dashes from the lawn.
    The extra cuts every `step` and `rise` meters carry the large-scale tone, which never repeats.
    weather: height of the parapet top if the band below it (down to the next joint) uses the stained part of the atlas.
    holes: list of Hole on any wall they line up with (matched by the wall's own axis). skip: edge numbers to leave out."""
    n = len(ring)
    ne = n if closed else n - 1
    lod = part.lod
    if lod:
        step, rise = 9.0, 5.0
    lifts = [16.2 + P.LIFT * j for j in range(-5, 3)]
    wz = None
    if weather is not None:
        below = [x for x in lifts if x < weather - 0.4]
        wz = max(max(below), weather - WEATHER[2])

    for i in range(ne):
        if i in skip:
            continue
        a, b = ring[i], ring[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nr = (d[1], -d[0])
        axis = 0 if abs(d[0]) >= abs(d[1]) else 1
        hs = []
        for o in holes:
            # which holes sit on this wall: same axis, inside its length, and in its plane (o.plane if given)
            pl = getattr(o, "plane", None)
            if axis != getattr(o, "axis", axis) or abs(d[axis]) < 0.99:
                continue
            if pl is not None and abs(pl - a[1 - axis]) > 0.05:
                continue
            s0, s1 = (o.a0 - a[axis]) * d[axis], (o.a1 - a[axis]) * d[axis]
            s0, s1 = min(s0, s1), max(s0, s1)
            if s1 < 0.01 or s0 > L - 0.01 or o.h1 <= h0 or o.h0 >= h1:
                continue
            hs.append((max(0.0, s0), min(L, s1), max(h0, o.h0), min(h1, o.h1), o))
        S = cuts(0.0, L, [x for q in hs for x in (q[0], q[1])], step)
        hx = [x for q in hs for x in (q[2], q[3])] + [x for x in lifts if h0 < x < h1]
        if wz is not None:
            hx.append(wz)
        H = cuts(h0, h1, hx, rise)
        ph = math.floor(hash01(round(nr[0] * 50), round(nr[1] * 50), round((a[0] * nr[0] + a[1] * nr[1]) * 4), 11) * 8) / 8.0

        def Pt(s, h):
            return (a[0] + d[0] * s, a[1] + d[1] * s, P.Z(h))

        def U(s, hm):
            """Along the texture. Every lift shifts by whole tie spacings, so stacked lifts never repeat."""
            j = math.floor((hm - 16.2) / P.LIFT + 1e-4)
            return (a[0] * d[0] + a[1] * d[1] + s) / ATLAS_W + ph + (j * 3 % 8) / 8.0

        N3 = (nr[0], nr[1], 0.0)
        f = (lambda p: tuple(c * k for c in tone(p, seed=tone_seed)))
        for ha, hb in zip(H, H[1:]):
            hm = (ha + hb) / 2.0
            if wz is not None and hm > wz:
                va, vb = v_weather(ha, weather), v_weather(hb, weather)
            else:
                va, vb = v_plain(ha, hm), v_plain(hb, hm)
            for sa, sb in zip(S, S[1:]):
                sm = (sa + sb) / 2.0
                if any(q[0] < sm < q[1] and q[2] < hm < q[3] for q in hs):
                    continue
                part.poly([Pt(sa, ha), Pt(sb, ha), Pt(sb, hb), Pt(sa, hb)], "concrete", N3,
                          uv=[(U(sa, hm), va), (U(sb, hm), va), (U(sb, hm), vb), (U(sa, hm), vb)], col=f)
        # jambs, head and sill of the openings
        for s0, s1, q0, q1, o in hs:
            if o.depth <= 0.0:
                continue
            off = (-nr[0] * o.depth, -nr[1] * o.depth, 0.0)
            for p, q, dirn, kk in ((Pt(s0, q0), Pt(s0, q1), (d[0], d[1], 0.0), o.k), (Pt(s1, q0), Pt(s1, q1), (-d[0], -d[1], 0.0), o.k),
                                   (Pt(s0, q1), Pt(s1, q1), (0, 0, -1.0), o.k * 0.85), (Pt(s0, q0), Pt(s1, q0), (0, 0, 1.0), o.sill_k)):
                cpoly(part, [p, q, add(q, off), add(p, off)], dirn, kk)


def ring_cap(part, ring, z, up=True, mat="concrete", col=None, k=1.0):
    """Flat polygon at height z (convex or simple; Blender triangulates it)."""
    pts = [(p[0], p[1], z) for p in ring]
    n = (0, 0, 1 if up else -1)
    if mat == "concrete":
        cpoly(part, pts, n, k)
    else:
        part.poly(pts, mat, n, col=col)


# ------------------------------------------------------------------------------------------------ facade frame
class Face:
    """A facade plane. a = position along it (absolute u or v), h = world height, d = distance outward from the plane.
    axis 0: runs along u (plane at v = at); axis 1: runs along v (plane at u = at). out = -1 or +1."""

    def __init__(self, axis, at, out):
        self.axis, self.at, self.out = axis, at, out
        self.n = (0, out, 0) if axis == 0 else (out, 0, 0)
        self.along = (1, 0, 0) if axis == 0 else (0, 1, 0)
        if axis == 0:
            self.letters = {"b": "N" if out < 0 else "S", "f": "S" if out < 0 else "N", "l": "W", "r": "E", "t": "T", "d": "B"}
        else:
            self.letters = {"b": "E" if out < 0 else "W", "f": "W" if out < 0 else "E", "l": "S", "r": "N", "t": "T", "d": "B"}

    def P(self, a, h, d=0.0):
        w = self.at + self.out * d
        return (a, w, P.Z(h)) if self.axis == 0 else (w, a, P.Z(h))

    def pane(self, part, a0, a1, h0, h1, d, mat, col=None, uv=None, flip=1):
        """Flat rectangle parallel to the facade; flip = -1 faces inward."""
        part.poly([self.P(a0, h0, d), self.P(a1, h0, d), self.P(a1, h1, d), self.P(a0, h1, d)], mat, mul(self.n, flip), col=col,
                  uv=uv)

    def bar(self, part, a0, a1, h0, h1, d0, d1, mat="paint", col="frame", hide="b"):
        """Box; hide: b back, f front, l low-a end, r high-a end, t top, d underside."""
        q0, q1 = self.P(a0, h0, d0), self.P(a1, h1, d1)
        part.box(q0[0], q1[0], q0[1], q1[1], q0[2], q1[2], mat, col=col, skip="".join(self.letters[c] for c in hide))

    def cbar(self, part, a0, a1, h0, h1, d0, d1, k=1.0, hide="b", kb=None):
        """The same in smooth concrete."""
        q0, q1 = self.P(a0, h0, d0), self.P(a1, h1, d1)
        cbox(part, q0[0], q1[0], q0[1], q1[1], q0[2], q1[2], k, skip="".join(self.letters[c] for c in hide), kb=kb)

    def cstrip(self, part, A, p, q, mode="smooth", top=None, k=1.0, kq=None, inset=None):
        """Concrete along one segment p -> q of a (d, h) profile, cut at the positions A. The profile runs upward or
        outward so that its outside is to the right of the facade's own outward direction.
        mode: plain / weather (formwork texture by height; weather needs `top`) or smooth.
        kq: tone at the q end. inset: {index of a cell: depth} pushes single cells back (vertical joints)."""
        (d0, h0), (d1, h1) = p, q
        kq = k if kq is None else kq
        nr = add(mul(self.n, h1 - h0), (0.0, 0.0, d0 - d1))
        L = math.hypot(d1 - d0, h1 - h0)
        sgn = 1.0 if (self.out < 0) == (self.axis == 0) else -1.0
        hm = (h0 + h1) / 2
        if mode == "plain":
            va, vb = v_plain(h0, hm), v_plain(h1, hm)
        elif mode == "weather":
            va, vb = v_weather(h0, top), v_weather(h1, top)
        else:
            va, vb = v_smooth(0.02, max(L, 0.6)), v_smooth(0.02 + L, max(L + 0.02, 0.6))
        for i, (a, b) in enumerate(zip(A, A[1:])):
            e = (inset or {}).get(i, 0.0)
            ka, kb = (k * 0.42, kq * 0.42) if e else (k, kq)
            pts = [self.P(a, h0, d0 - e), self.P(b, h0, d0 - e), self.P(b, h1, d1 - e), self.P(a, h1, d1 - e)]
            ph = (math.floor((hm - 16.2) / P.LIFT + 1e-4) * 3 % 8) / 8.0
            x0, x1 = sgn * a / ATLAS_W + ph, sgn * b / ATLAS_W + ph
            uv = [(x0, va), (x1, va), (x1, vb), (x0, vb)]
            cols = [tuple(c * m for c in tone(pt)) for pt, m in zip(pts, (ka, ka, kb, kb))]
            part.poly(pts, "concrete", nr, uv=uv, col=cols)
            if e:                                   # the two sides of the joint
                for x, s in ((a, 1), (b, -1)):
                    side = [self.P(x, h0, d0 - e), self.P(x, h1, d1 - e), self.P(x, h1, d1), self.P(x, h0, d0)]
                    cpoly(part, side, mul(self.along, s), k * 0.6)


def reflect(part, F, a0, a1, h0, h1, d, seed, tint=0.34, sky=0.55, paving=True):
    """A dark window that shows no room: a dim painted reflection, lighter toward the top where the sky comes in."""
    if part.lod:
        F.pane(part, a0, a1, h0, h1, d, "darkglass")
        return
    r, q = hash01(round(a0 * 20), round(h0 * 10), seed), hash01(round(a0 * 20), round(h0 * 10), seed + 1)
    w = 0.17 * (a1 - a0) / 1.6
    lo, hi = lin("#e9efe6", tint * (0.75 + 0.4 * q)), lin("#dfeaf6", tint * (1.0 + sky))
    y = 0.05 + 0.15 * q
    F.pane(part, a0, a1, h0, h1, d, "mirror2" if r < 0.7 or not paving else "mirror0", col=[lo, lo, hi, hi], uv=[(r, y), (r + w, y), (r + w, y + 0.75), (r, y + 0.75)])


def mullions(c0, a0, a1, step=None, margin=0.12):
    """Module lines c0 + k * M strictly inside a0..a1."""
    step = step or P.M
    k = math.ceil((a0 + margin - c0) / step)
    out = []
    while c0 + k * step < a1 - margin:
        out.append(c0 + k * step)
        k += 1
    return out


class Mirrored(Part):
    """Draws into another part, mirrored about the plane u = cu. For the east end, which repeats the west one."""

    def __init__(self, base, cu):
        self.base, self.cu, self.lod = base, cu, base.lod

    @property
    def comp(self):
        return self.base.comp

    @comp.setter
    def comp(self, v):
        self.base.comp = v

    @property
    def _isl(self):
        return self.base._isl

    def island(self):
        return self.base.island()

    def poly(self, pts, mat, n=None, uv=None, col=None, smooth=False, isl=None, tag=None):
        pts = [(2 * self.cu - p[0], p[1], p[2]) for p in pts]
        if n is not None:
            n = (-n[0], n[1], n[2])
        else:
            pts = pts[::-1]
            uv = uv[::-1] if uv is not None else None
            col = col[::-1] if isinstance(col, list) else col
            isl = (isl[0], isl[1][::-1]) if isl is not None else None
        self.base.poly(pts, mat, n, uv=uv, col=col, smooth=smooth, isl=isl, tag=tag)
