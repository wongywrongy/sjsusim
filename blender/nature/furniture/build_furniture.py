# Street furniture for the SJSU campus (nature and ground track).
#
#   node tools/blender.mjs blender/nature/furniture/build_furniture.py
#   node tools/blender.mjs blender/nature/furniture/build_furniture.py -- --only street_light,parking_meter
#       (only those models; the others keep their entry in furniture.json, and the .blend is not written)
#
# Builds the models procedurally, each at two levels of detail, and writes
#   public/models/nature/furniture/<name>_lod0.glb, <name>_lod1.glb, furniture.json
#   blender/nature/furniture/furniture.blend        (all models in a row, for inspection)
#
# Output contract (the three.js instancing shader depends on it):
#   * Blender frame: +Z up, meters, origin at the footprint centre on the ground, front = -Y.
#     Exported +Y up, so the front faces +Z in three.js.
#   * One mesh, one primitive, one material called "furniture". No textures.
#   * COLOR_0 (RGBA): rgb = linear albedo x vertex ambient occlusion (0.6..1.0), a = emissive mask
#     (1 on the lamp globe, 0 elsewhere).
#   * TEXCOORD_0 is data: u = metalness, v = roughness. Blender flips V on export, so we store
#     v = 1 - roughness here and the GLB reads back v = roughness.
#   * NORMAL: custom split normals, face-area weighted inside each smooth fan, so flat bars and
#     slats read flat, chamfers read as rounded edges and tubes read round.
#   * lamp_post GLBs carry an empty node "light" at the centre of the globe, street_light GLBs at the
#     middle of the lens. The street light is built 9.6 m high with a 2.4 m arm; the game stretches it
#     to the height and the arm of each of the city's lights (light[1] and light[2] are those two sizes).
#   * The city's street things (street_light, parking_meter, parking_meter_twin)
#     keep their origin where they are fixed to the ground (the pole axis), whatever sticks out.
#   * furniture.json: models.<name> = { files {lod0, lod1}, triangles {lod0, lod1}, vertices {lod0, lod1},
#     bbox {min, max} (exported +Y up frame, both LODs together), bboxByLod, light [x, y, z] (lamps),
#     foot {min [x, z], max [x, z]} (what stands on the ground, where the bbox is wider than that) }.
#   * Every surface a player can see faces outwards and open ends are buried in a neighbouring part:
#     the material is single sided. .tmp/nature/furniture/check_glb.mjs checks that from all round.
#
# Everything is deterministic: seeded randomness, fixed ray pattern, no timestamps.
import json
import math
import os
import random
import struct
import sys
import time
from collections import OrderedDict

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT_DIR = os.path.join(ROOT, "public", "models", "nature", "furniture")
BLEND_PATH = os.path.join(HERE, "furniture.blend")

# Triangle budgets (LOD0, LOD1). The build fails if a model goes over.
BUDGETS = OrderedDict([
    ("bench", (3000, 400)),
    ("picnic_table", (3500, 500)),
    ("lamp_post", (2500, 300)),
    ("bike_rack", (900, 150)),
    ("waste_bin", (2000, 250)),
    ("bollard", (400, 60)),
    ("street_light", (900, 80)),
    ("parking_meter", (400, 60)),
    ("parking_meter_twin", (650, 110)),
    ("bike_dock", (200, 40)),
    ("bike_kiosk", (260, 50)),
])

# LOD1 must fill the same box as LOD0 to within this many metres. The bollard is the exception:
# its 60 triangles do not stretch to the 12 mm base flange, which is 4 cm wider than the pipe.
# The far street light has no base plate and no photocell, the far kiosk no base plate.
LOD_BBOX_TOLERANCE = 0.02
LOD_BBOX_TOLERANCE_BY_MODEL = {"bollard": 0.045, "street_light": 0.10, "bike_kiosk": 0.08}

# Ambient occlusion baked into the vertex colour.
AO_MIN = 0.60        # darkest multiplier (fully occluded)
AO_RAYS = 48         # rays per sample, fixed cosine-weighted pattern
AO_RANGE = 0.50      # m, range for geometry hits
AO_GROUND = 1.50     # m, range for the ground plane (z = 0), so undersides and feet darken
AO_EPS = 0.002       # m, sample offset off the surface
AO_INSET = 0.005     # m, sample offset from the corner into the face

PI = math.pi
TAU = 2.0 * math.pi
rad = math.radians


# --------------------------------------------------------------------------------------------
# Materials (linear albedo, metalness, roughness, emissive mask)
# --------------------------------------------------------------------------------------------
class Mat:
    __slots__ = ("rgb", "metal", "rough", "emit")

    def __init__(self, rgb, metal, rough, emit=0.0):
        self.rgb = (float(rgb[0]), float(rgb[1]), float(rgb[2]))
        self.metal = float(metal)
        self.rough = float(rough)
        self.emit = float(emit)

    def scaled(self, k, rough=None):
        return Mat((self.rgb[0] * k, self.rgb[1] * k, self.rgb[2] * k), self.metal,
                   self.rough if rough is None else rough, self.emit)


# Powder coat and paint are dielectric coatings, so metalness 0 even though the part is steel.
M_FRAME = Mat((0.020, 0.022, 0.025), 0.0, 0.42)      # black powder-coated steel
M_CAST = Mat((0.018, 0.020, 0.022), 0.0, 0.52)       # painted cast iron / aluminium (lamp)
M_WOOD = Mat((0.250, 0.160, 0.090), 0.0, 0.75)       # weathered hardwood
M_GALV = Mat((0.550, 0.560, 0.570), 1.0, 0.45)       # hot-dip galvanized steel
M_GALV_WELD = Mat((0.430, 0.440, 0.450), 1.0, 0.60)  # weld bead on galvanized steel
M_ZINC = Mat((0.620, 0.630, 0.640), 1.0, 0.32)       # zinc-plated / stainless fixings
M_BOLT = Mat((0.400, 0.400, 0.410), 1.0, 0.40)       # dull stainless carriage bolts in timber
M_COAT_BLUE = Mat((0.018, 0.070, 0.220), 0.0, 0.40)  # blue thermoplastic coat (table top, seats)
M_GLOBE = Mat((0.850, 0.850, 0.800), 0.0, 0.35, 1.0)  # frosted acrylic lamp globe, emissive
M_LINER = Mat((0.030, 0.030, 0.032), 0.0, 0.65)      # bin liner
M_VOID = Mat((0.010, 0.010, 0.010), 0.0, 0.90)       # inside of the bin
M_REFLECT = Mat((0.800, 0.800, 0.760), 0.0, 0.30)    # reflective band on the bollard
M_PLUG = Mat((0.012, 0.012, 0.012), 0.0, 0.60)       # umbrella hole plug
M_RIVET = Mat((0.110, 0.110, 0.115), 1.0, 0.45)      # black-oxide rivets on the bin hood
M_POLE = Mat((0.500, 0.510, 0.520), 1.0, 0.58)       # weathered hot-dip galvanized street light mast
M_HEAD = Mat((0.300, 0.310, 0.320), 0.0, 0.50)       # grey painted die-cast lamp housing
M_LENS = Mat((0.850, 0.850, 0.800), 0.0, 0.30, 1.0)  # LED lens of the street light, emissive
M_PHOTO = Mat((0.060, 0.080, 0.140), 0.0, 0.35)      # photocell on the lamp housing
M_METER = Mat((0.150, 0.155, 0.165), 0.0, 0.45)      # grey powder coat of the parking meter
M_GLASS = Mat((0.012, 0.014, 0.016), 0.0, 0.12)      # dark display glass
M_PLATE = Mat((0.070, 0.072, 0.075), 0.0, 0.70)      # dark steel base plate with an anti-slip coat
M_DOCK = Mat((0.330, 0.340, 0.350), 0.0, 0.50)       # light grey powder coat (bike dock, kiosk)
M_PANEL = Mat((0.620, 0.630, 0.620), 0.0, 0.55)      # blank information panel
M_SOLAR = Mat((0.015, 0.022, 0.060), 0.0, 0.18)      # solar panel


# --------------------------------------------------------------------------------------------
# Small 2D helpers
# --------------------------------------------------------------------------------------------
def V(x, y, z):
    return Vector((x, y, z))


def fillet2d(pts, radius, segs90):
    """Round the interior corners of an open 2D polyline with tangent arcs.

    radius: one float, or one per interior corner (0 keeps that corner sharp).
    segs90: arc segments per 90 degrees of turn.
    """
    n = len(pts)
    radii = [radius] * (n - 2) if isinstance(radius, (int, float)) else list(radius)
    out = [(float(pts[0][0]), float(pts[0][1]))]
    for k in range(1, n - 1):
        p0, p1, p2 = Vector(pts[k - 1]), Vector(pts[k]), Vector(pts[k + 1])
        d1, d2 = p1 - p0, p2 - p1
        l1, l2 = d1.length, d2.length
        d1, d2 = d1 / l1, d2 / l2
        cross = d1.x * d2.y - d1.y * d2.x
        theta = math.acos(max(-1.0, min(1.0, d1.dot(d2))))
        r = radii[k - 1]
        if r <= 0.0 or theta < 1e-4:
            out.append((p1.x, p1.y))
            continue
        t = min(r * math.tan(theta / 2.0), 0.49 * l1, 0.49 * l2)
        r = t / math.tan(theta / 2.0)
        a = p1 - d1 * t
        sgn = 1.0 if cross > 0.0 else -1.0
        c = a + Vector((-d1.y, d1.x)) * (sgn * r)
        steps = max(1, int(math.ceil(theta / (PI / 2.0) * segs90 - 1e-6)))
        start = math.atan2(a.y - c.y, a.x - c.x)
        for s in range(steps + 1):
            ang = start + sgn * theta * s / steps
            out.append((c.x + r * math.cos(ang), c.y + r * math.sin(ang)))
    out.append((float(pts[-1][0]), float(pts[-1][1])))
    return out


def isect2d(p, d, q, e):
    """Intersection of the 2D lines p + s d and q + u e."""
    den = d[0] * e[1] - d[1] * e[0]
    s = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * s, p[1] + d[1] * s)


def rounded_rect(hw, hd, r, segs):
    """Closed rounded rectangle, counter-clockwise, half sizes hw x hd, corner radius r."""
    pts = []
    for cx, cy, a0 in ((hw - r, hd - r, 0.0), (-(hw - r), hd - r, PI / 2), (-(hw - r), -(hd - r), PI), (hw - r, -(hd - r), 1.5 * PI)):
        for s in range(segs + 1):
            a = a0 + (PI / 2) * s / segs
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rect_profile(wa, wb, c=0.0):
    """Rectangle wa x wb centred on the origin, counter-clockwise, optional 45 degree chamfer c."""
    a, b = wa / 2.0, wb / 2.0
    if c <= 0.0:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)]


def circle_profile(r, n, phase=0.0):
    return [(r * math.cos(phase + TAU * j / n), r * math.sin(phase + TAU * j / n)) for j in range(n)]


def slat_profile(w, t, r_top=0.005, c_bot=0.002):
    """Timber slat section, width w along a, thickness t along b. Top edges rounded, bottom chamfered."""
    a, b = w / 2.0, t / 2.0
    k = r_top * (1.0 - math.sqrt(0.5))
    return [
        (-a + c_bot, -b), (a - c_bot, -b), (a, -b + c_bot),
        (a, b - r_top), (a - k, b - k), (a - r_top, b),
        (-a + r_top, b), (-a + k, b - k), (-a, b - r_top),
        (-a, -b + c_bot),
    ]


def hemisphere(n):
    """Fixed cosine-weighted pattern over the +Z hemisphere."""
    out = []
    golden = PI * (3.0 - math.sqrt(5.0))
    for i in range(n):
        u = (i + 0.5) / n
        r = math.sqrt(u)
        out.append((r * math.cos(i * golden), r * math.sin(i * golden), math.sqrt(1.0 - u)))
    return out


HEMI = hemisphere(AO_RAYS)


# --------------------------------------------------------------------------------------------
# Mesh kit
# --------------------------------------------------------------------------------------------
class Kit:
    """Collects the parts of one model in one bmesh.

    Every part is a grid of rings. Winding rule: (step around the ring) x (step to the next ring)
    is the outward normal. That holds for a lathe whose profile runs counter-clockwise in the
    (radius, z) half plane and for a sweep whose section runs counter-clockwise seen from the far end.
    Each part is checked at build time, so an inside-out part stops the build.
    """

    def __init__(self, name, lod, seed):
        self.name = name
        self.lod = lod
        self.rng = random.Random(seed)
        self.bm = bmesh.new()
        bm = self.bm
        # All layers are created before any geometry exists.
        self.L_rgb = bm.faces.layers.float_vector.new("tmp_rgb")
        self.L_metal = bm.faces.layers.float.new("tmp_metal")
        self.L_rough = bm.faces.layers.float.new("tmp_rough")
        self.L_emit = bm.faces.layers.float.new("tmp_emit")
        self.L_ao = bm.loops.layers.float.new("tmp_ao")
        self.L_nrm = bm.loops.layers.float_vector.new("tmp_normal")
        self.L_col = bm.loops.layers.float_color.new("Color")
        self.L_uv = bm.loops.layers.uv.new("UVMap")
        self.tally = OrderedDict()
        self.empties = OrderedDict()
        self.pin = False     # True: the origin stays where the builder put it (the pole axis), only lowered to the ground
        self.foot = None     # (min x, min y, max x, max y) of what stands on the ground, when the bbox is wider

    # ---- faces -------------------------------------------------------------------------
    def _face(self, verts, mat):
        f = self.bm.faces.new(verts)
        f.smooth = True
        f[self.L_rgb] = mat.rgb
        f[self.L_metal] = mat.metal
        f[self.L_rough] = mat.rough
        f[self.L_emit] = mat.emit
        f.normal_update()
        return f

    def _count(self, label, faces):
        self.tally[label] = self.tally.get(label, 0) + sum(len(f.verts) - 2 for f in faces)

    def poly(self, pts, mat, label):
        """One flat polygon, counter-clockwise seen from its front."""
        f = self._face([self.bm.verts.new(p) for p in pts], mat)
        self._count(label, [f])
        return f

    def grid(self, rings, mat, label, closed=True, closed_i=False, cap0=False, cap1=False,
             crease_u=40.0, crease_v=None, u_flags=None, v_flags=None, row_mats=None,
             cap_mat=None, skip=None, inward=False, check=True):
        """Quads between consecutive rings.

        rings[i][j]: positions; a ring of one point is a pole and gives a triangle fan.
        closed / closed_i: wrap around the ring / wrap the last ring back to the first.
        cap0 / cap1: fill the first / last ring with one polygon.
        crease_u: edges around a ring are sharp when the two faces meet at more than this angle
                  (degrees); None = always smooth. crease_v: same for edges running ring to ring.
        u_flags {ring: bool}, v_flags {column: bool}: force sharp (True) or smooth (False).
        row_mats: one material per row of faces. skip: set of (row, column) quads to leave out.
        inward: flip everything (for surfaces seen from inside).
        """
        bm = self.bm
        m = len(rings)
        n = max(len(r) for r in rings)
        vr = []
        for r in rings:
            if len(r) not in (1, n):
                raise ValueError("%s/%s: ring sizes differ" % (self.name, label))
            vr.append([bm.verts.new(p) for p in r])
        faces = []
        nrow = m if closed_i else m - 1
        ncol = n if closed else n - 1
        for i in range(nrow):
            A, B = vr[i], vr[(i + 1) % m]
            fm = row_mats[i] if row_mats else mat
            for j in range(ncol):
                if skip and (i, j) in skip:
                    continue
                j2 = (j + 1) % n
                if len(A) == 1 and len(B) == 1:
                    continue
                if len(A) == 1:
                    vs = [A[0], B[j2], B[j]]
                elif len(B) == 1:
                    vs = [A[j], A[j2], B[0]]
                else:
                    vs = [A[j], A[j2], B[j2], B[j]]
                if inward:
                    vs.reverse()
                faces.append(self._face(vs, fm))
        cm = cap_mat or mat
        if cap0 and len(vr[0]) > 2:
            faces.append(self._face(list(vr[0]) if inward else list(reversed(vr[0])), cm))
        if cap1 and len(vr[-1]) > 2:
            faces.append(self._face(list(reversed(vr[-1])) if inward else list(vr[-1]), cm))

        def flag(edge, explicit, crease):
            if edge is None:
                return
            if explicit is not None:
                edge.smooth = not explicit
            elif crease is None or len(edge.link_faces) != 2:
                edge.smooth = True
            else:
                edge.smooth = edge.calc_face_angle(0.0) <= rad(crease)

        for i in range(m):
            R = vr[i]
            if len(R) < 2:
                continue
            ex = u_flags.get(i) if u_flags else None
            for j in range(ncol):
                flag(bm.edges.get((R[j], R[(j + 1) % n])), ex, crease_u)
        for i in range(nrow):
            A, B = vr[i], vr[(i + 1) % m]
            for j in range(n):
                a = A[0] if len(A) == 1 else A[j]
                b = B[0] if len(B) == 1 else B[j]
                ex = v_flags.get(j) if v_flags else None
                flag(bm.edges.get((a, b)), ex, crease_v)

        self._count(label, faces)
        if check and faces:
            c = Vector((0.0, 0.0, 0.0))
            cnt = 0
            for r in vr:
                for v in r:
                    c += v.co
                    cnt += 1
            c /= cnt
            s = sum((f.calc_center_median() - c).dot(f.normal) * f.calc_area() for f in faces)
            if abs(s) > 1e-12 and (s < 0.0) != inward:
                raise RuntimeError("%s lod%d: part '%s' is inside out (signed volume %.3g)" % (self.name, self.lod, label, s))
        return faces

    # ---- primitives --------------------------------------------------------------------
    def lathe(self, profile, segs, mat, label, xf=None, phase=0.0, **kw):
        """Revolve a (radius, z[, 'h'|'s']) profile about local Z. 'h' forces a hard ring, 's' a soft one."""
        u_flags = dict(kw.pop("u_flags", None) or {})
        rings = []
        for i, pt in enumerate(profile):
            r, z = pt[0], pt[1]
            if len(pt) > 2:
                u_flags[i] = (pt[2] == 'h')
            if r <= 1e-9:
                ring = [V(0.0, 0.0, z)]
            else:
                ring = [V(r * math.cos(phase + TAU * j / segs), r * math.sin(phase + TAU * j / segs), z) for j in range(segs)]
            if xf is not None:
                ring = [xf @ p for p in ring]
            rings.append(ring)
        return self.grid(rings, mat, label, closed=True, u_flags=u_flags, **kw)

    def sweep(self, pts, profile, mat, label, B, closed_path=False, cut0=None, cut1=None, **kw):
        """Sweep a 2D section along a planar path with mitred joints.

        pts: 3D path points in a plane with normal B. profile: (a, b) pairs, counter-clockwise,
        a along B x tangent (in the plane), b along B. cut0 / cut1: plane normal for an angled end cut.
        """
        B = B.normalized()
        n = len(pts)
        rings = []
        for k in range(n):
            p = pts[k]
            if closed_path:
                t_in = (p - pts[k - 1]).normalized()
                t_out = (pts[(k + 1) % n] - p).normalized()
            else:
                t_in = (p - pts[k - 1]).normalized() if k > 0 else None
                t_out = (pts[k + 1] - p).normalized() if k < n - 1 else None
                t_in = t_in if t_in is not None else t_out
                t_out = t_out if t_out is not None else t_in
            n_in, n_out = B.cross(t_in), B.cross(t_out)
            nm = (n_in + n_out).normalized()
            s = 1.0 / max(0.25, nm.dot(n_in))
            cut = None
            if not closed_path:
                if k == 0 and cut0 is not None:
                    cut = cut0
                if k == n - 1 and cut1 is not None:
                    cut = cut1
            ring = []
            for a, b in profile:
                off = nm * (a * s) + B * b
                if cut is not None:
                    off = off + t_in * (-off.dot(cut) / t_in.dot(cut))
                ring.append(p + off)
            rings.append(ring)
        kw.setdefault("crease_u", 35.0)
        return self.grid(rings, mat, label, closed=True, closed_i=closed_path, **kw)

    def prism(self, profile, xf, length, mat, label, caps=(True, True), cap_mat=None, cuts=(), crease_v=50.0):
        """Extrude an (a, b) section along local X, a along local Y and b along local Z."""
        xs = [-length / 2.0] + [(-0.5 + c) * length for c in cuts] + [length / 2.0]
        rings = [[xf @ V(x, a, b) for a, b in profile] for x in xs]
        return self.grid(rings, mat, label, closed=True, cap0=caps[0], cap1=caps[1], cap_mat=cap_mat,
                         crease_u=30.0, crease_v=crease_v)

    def strip(self, xf, v0, v1, z0, z1, ext, mat, label, chamfer=0.0):
        """Flat bar along local X covering local Y in [v0, v1], Z in [z0, z1]. Its ends sit at
        x = -ext(y) and +ext(y), so a row of strips fills a round or rounded outline."""
        if chamfer > 0.0:
            prof = [(v0, z0), (v1, z0), (v1, z1 - chamfer), (v1 - chamfer, z1), (v0 + chamfer, z1), (v0, z1 - chamfer)]
        else:
            prof = [(v0, z0), (v1, z0), (v1, z1), (v0, z1)]
        e0, e1 = ext(v0), ext(v1)

        def ex(a):
            return e0 + (e1 - e0) * (a - v0) / (v1 - v0)

        r0 = [xf @ V(-ex(a), a, b) for a, b in prof]
        r1 = [xf @ V(ex(a), a, b) for a, b in prof]
        return self.grid([r0, r1], mat, label, closed=True, cap0=True, cap1=True, crease_u=30.0, crease_v=50.0)

    def disc(self, z, r, segs, mat, label, up=True, center=(0.0, 0.0), phase=0.0):
        pts = [V(center[0] + r * math.cos(phase + TAU * j / segs), center[1] + r * math.sin(phase + TAU * j / segs), z) for j in range(segs)]
        return self.poly(pts if up else list(reversed(pts)), mat, label)

    def bolt(self, pos, normal, r, h, kind, mat, label="fixings", spin=0.0):
        """Small fixing standing on a surface: 'dome' carriage bolt head, 'hex' nut or bolt head,
        'stud' thread end, 'rivet' low smooth button."""
        q = Vector((0.0, 0.0, 1.0)).rotation_difference(Vector(normal).normalized())
        xf = Matrix.Translation(pos) @ q.to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, 'Z')
        if kind == "dome":
            self.lathe([(r, 0.0), (r * 0.80, h * 0.62, 's'), (0.0, h)], 6, mat, label, xf=xf, crease_u=None)
        elif kind == "hex":
            self.lathe([(r, 0.0), (r, h)], 6, mat, label, xf=xf, cap1=True, crease_v=10.0)
        elif kind == "stud":
            self.lathe([(r, 0.0), (r, h)], 5, mat, label, xf=xf, cap1=True)
        elif kind == "rivet":
            self.lathe([(r, 0.0), (0.0, h)], 6, mat, label, xf=xf, crease_u=None)
        else:
            raise ValueError(kind)

    # ---- finishing ---------------------------------------------------------------------
    def bounds(self):
        xs = [v.co.x for v in self.bm.verts]
        ys = [v.co.y for v in self.bm.verts]
        zs = [v.co.z for v in self.bm.verts]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def triangles(self):
        return sum(len(f.verts) - 2 for f in self.bm.faces)

    def _fans(self):
        """Group the corners at every vertex into smooth fans (corners joined across smooth edges)."""
        fans = []
        for v in self.bm.verts:
            loops = list(v.link_loops)
            if not loops:
                continue
            idx = {l.face.index: i for i, l in enumerate(loops)}
            parent = list(range(len(loops)))

            def find(a):
                while parent[a] != a:
                    parent[a] = parent[parent[a]]
                    a = parent[a]
                return a

            for e in v.link_edges:
                if e.smooth and len(e.link_faces) == 2:
                    ia, ib = idx.get(e.link_faces[0].index), idx.get(e.link_faces[1].index)
                    if ia is not None and ib is not None:
                        ra, rb = find(ia), find(ib)
                        if ra != rb:
                            parent[max(ra, rb)] = min(ra, rb)
            groups = OrderedDict()
            for i, l in enumerate(loops):
                groups.setdefault(find(i), []).append(l)
            fans.extend(groups.values())
        return fans

    def _bake_ao(self):
        """Ambient occlusion per face corner by BVH ray casts. Back-face hits mean the sample sits
        inside a neighbouring part; the ray then carries on past that surface instead of going black."""
        bm = self.bm
        tree = BVHTree.FromBMesh(bm, epsilon=0.0)
        cast = tree.ray_cast
        L_ao = self.L_ao
        nrays = float(len(HEMI))
        for f in bm.faces:
            n = f.normal
            t = n.orthogonal().normalized()
            b = n.cross(t)
            dirs = [t * x + b * y + n * z for (x, y, z) in HEMI]
            for l in f.loops:
                p = l.vert.co
                e1 = l.link_loop_next.vert.co - p
                e2 = l.link_loop_prev.vert.co - p
                l1, l2 = e1.length, e2.length
                s = p + e1 * (min(AO_INSET, 0.3 * l1) / l1) + e2 * (min(AO_INSET, 0.3 * l2) / l2) + n * AO_EPS
                if s.z <= 0.0005:           # under or on the ground
                    l[L_ao] = 0.0
                    continue
                occ = 0.0
                for d in dirs:
                    w = 0.0
                    o = s
                    left = AO_RANGE
                    gone = 0.0
                    for _ in range(8):
                        loc, hn, _idx, dist = cast(o, d, left)
                        if loc is None:
                            break
                        if hn.dot(d) < 0.0:
                            x = (gone + dist) / AO_RANGE
                            w = 1.0 - x * x
                            break
                        gone += dist + 1e-4
                        left -= dist + 1e-4
                        if left <= 0.0:
                            break
                        o = loc + d * 1e-4
                    if d.z < -1e-6:
                        tg = -s.z / d.z
                        if tg < AO_GROUND:
                            wg = 1.0 - tg / AO_GROUND
                            if wg > w:
                                w = wg
                    occ += w
                l[L_ao] = 1.0 - occ / nrays

    def finalize(self, offset, material):
        bm = self.bm
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
        if offset.length > 0.0:
            bmesh.ops.translate(bm, verts=bm.verts[:], vec=offset)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.verts.index_update()
        bm.edges.index_update()
        bm.faces.index_update()
        bm.normal_update()
        for f in bm.faces:
            if f.calc_area() < 1e-10:
                raise RuntimeError("%s lod%d: degenerate face" % (self.name, self.lod))

        self._bake_ao()

        L_ao, L_nrm, L_col, L_uv = self.L_ao, self.L_nrm, self.L_col, self.L_uv
        for fan in self._fans():
            nsum = Vector((0.0, 0.0, 0.0))
            asum = 0.0
            wsum = 0.0
            for l in fan:
                ang = l.calc_angle()
                nsum += l.face.normal * (l.face.calc_area() * ang)
                asum += l[L_ao] * ang
                wsum += ang
            nrm = nsum.normalized() if nsum.length > 1e-20 else fan[0].face.normal.copy()
            vis = asum / wsum if wsum > 0.0 else 1.0
            ao = AO_MIN + (1.0 - AO_MIN) * max(0.0, min(1.0, vis))
            for l in fan:
                l[L_nrm] = nrm
                l[L_ao] = ao
        for f in bm.faces:
            rgb = f[self.L_rgb]
            emit = f[self.L_emit]
            uv = (f[self.L_metal], 1.0 - f[self.L_rough])
            for l in f.loops:
                ao = l[L_ao]
                l[L_col] = (rgb[0] * ao, rgb[1] * ao, rgb[2] * ao, emit)
                l[L_uv].uv = uv

        obj_name = "%s_lod%d" % (self.name, self.lod)
        me = bpy.data.meshes.new(obj_name)
        bm.to_mesh(me)
        tris = self.triangles()
        bm.free()

        nloops = len(me.loops)
        buf = [0.0] * (nloops * 3)
        me.attributes["tmp_normal"].data.foreach_get("vector", buf)
        normals = [(buf[i * 3], buf[i * 3 + 1], buf[i * 3 + 2]) for i in range(nloops)]
        for tmp in ("tmp_normal", "tmp_ao", "tmp_rgb", "tmp_metal", "tmp_rough", "tmp_emit"):
            me.attributes.remove(me.attributes[tmp])
        me.normals_split_custom_set(normals)
        me.update()
        dev = 0.0
        for i, cn in enumerate(me.corner_normals):
            v = cn.vector
            d = abs(v[0] - normals[i][0]) + abs(v[1] - normals[i][1]) + abs(v[2] - normals[i][2])
            if d > dev:
                dev = d
        # Blender stores custom normals in a 16-bit fan space, so a few 1e-3 of drift is expected.
        if dev > 2e-2:
            raise RuntimeError("%s: custom normals were not kept (deviation %.4f)" % (obj_name, dev))
        col = me.color_attributes["Color"]
        me.color_attributes.active_color = col
        me.color_attributes.render_color_index = me.color_attributes.find("Color")
        me.uv_layers["UVMap"].active = True
        me.uv_layers["UVMap"].active_render = True
        me.materials.append(material)
        ob = bpy.data.objects.new(obj_name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob, tris


# --------------------------------------------------------------------------------------------
# 1. Bench: hardwood slats between two strap-steel end frames with armrests
# --------------------------------------------------------------------------------------------
def build_bench(k):
    hi = k.lod == 0
    L = 1.80                      # overall length, outer faces of the end frames
    BAR_W, BAR_T = 0.050, 0.014   # end frame flat bar
    FL_W, FL_T = 0.040, 0.008     # slat flange welded to the inside of each frame
    SLAT_W, SLAT_T, GAP = 0.070, 0.024, 0.012
    X_FRAME = L / 2 - BAR_W / 2
    X_FLANGE = L / 2 - BAR_W - FL_W / 2
    SLAT_LEN = L - 2 * BAR_W - 0.004
    A_SEAT, A_FALL, A_BACK = rad(2.5), rad(28.0), rad(12.0)
    segs90 = 6 if hi else 2

    # side profile, (y, z), front is -y
    F = (-0.200, 0.450)                               # top front edge of the first flat seat slat
    t_s = (math.cos(A_SEAT), -math.sin(A_SEAT))       # down the seat, towards the back
    n_s = (math.sin(A_SEAT), math.cos(A_SEAT))
    t_w = (math.cos(A_FALL), math.sin(A_FALL))        # up the waterfall slat, towards the back
    n_w = (-math.sin(A_FALL), math.cos(A_FALL))
    E = (F[0] - GAP, F[1] - 0.003)                    # top rear edge of the waterfall slat
    BT = (0.304, 0.850)                               # top front edge of the top back slat
    u_b = (math.sin(A_BACK), math.cos(A_BACK))        # up the backrest
    n_b = (-math.cos(A_BACK), math.sin(A_BACK))       # out of the backrest, towards the sitter

    def add(p, d, s):
        return (p[0] + d[0] * s, p[1] + d[1] * s)

    # slat cross-section centres and tilt about X
    slats = []
    c = add(add(E, t_w, -SLAT_W / 2), n_w, -SLAT_T / 2)
    slats.append((c, A_FALL))
    for i in range(5):
        c = add(add(F, t_s, (i + 0.5) * SLAT_W + i * GAP), n_s, -SLAT_T / 2)
        slats.append((c, -A_SEAT))
    for j in range(4):
        c = add(add(BT, u_b, -((j + 0.5) * SLAT_W + j * GAP)), n_b, -SLAT_T / 2)
        slats.append((c, PI / 2 - A_BACK))

    prof = slat_profile(SLAT_W, SLAT_T) if hi else rect_profile(SLAT_W, SLAT_T)
    tops = []
    for (cy, cz), ang in slats:
        tone = 1.0 + k.rng.uniform(-0.13, 0.13)
        warm = k.rng.uniform(-0.05, 0.05)
        rough = 0.75 + k.rng.uniform(-0.05, 0.05)
        wood = Mat((M_WOOD.rgb[0] * tone * (1 + warm), M_WOOD.rgb[1] * tone, M_WOOD.rgb[2] * tone * (1 - warm)), 0.0, rough)
        xf = Matrix.Translation((0.0, cy, cz)) @ Matrix.Rotation(ang, 4, 'X')
        k.prism(prof, xf, SLAT_LEN, wood, "slats", cap_mat=wood.scaled(0.70, 0.85))
        tops.append(xf)

    # slat flange: under the seat slats and up behind the back slats
    off = SLAT_T + FL_T / 2
    seat_p, back_p, fall_p = add(F, n_s, -off), add(BT, n_b, -off), add(E, n_w, -off)
    Q1 = isect2d(seat_p, t_s, fall_p, t_w)
    Q0 = add(Q1, t_w, -0.060)
    Q2 = isect2d(seat_p, t_s, back_p, u_b)
    Q3 = add(back_p, u_b, (0.825 - back_p[1]) / u_b[1])
    if hi:
        flange2d = fillet2d([Q0, Q1, Q2, Q3], [0.03, 0.07], segs90)
    else:
        flange2d = [Q1, Q2, Q3]

    # outer frame: front leg + armrest, rear leg + back post
    Z_ARM = 0.655
    Z_FOOT = 0.004 if hi else 0.0
    y_ff = -0.235
    arm_end = add(back_p, u_b, (Z_ARM - back_p[1]) / u_b[1])
    front2d = [(y_ff, Z_FOOT), (y_ff, 0.30), (y_ff, Z_ARM), (arm_end[0], Z_ARM)]
    y_rf = Q2[0] + 0.115
    post_top = add(back_p, u_b, (0.838 - back_p[1]) / u_b[1])
    rear_mid = (y_rf + (Q2[0] - y_rf) * 0.5, Q2[1] * 0.5)
    rear2d = [(y_rf, Z_FOOT), rear_mid, Q2, post_top]
    if hi:
        front2d = fillet2d(front2d, [0.0, 0.065], segs90)
        rear2d = fillet2d(rear2d, [0.0, 0.12], segs90)
    else:
        front2d = fillet2d([front2d[0], front2d[2], front2d[3]], [0.065], segs90)
        rear2d = [rear2d[0], rear2d[2], rear2d[3]]

    bar = rect_profile(BAR_T, BAR_W, 0.003 if hi else 0.0)
    fl = rect_profile(FL_T, FL_W)
    up = V(0.0, 0.0, 1.0)
    post_face = V(0.0, n_b[0], n_b[1])
    for sx in (-1.0, 1.0):
        B = V(sx, 0.0, 0.0)

        def to3(pts, x):
            return [V(x, p[0], p[1]) for p in pts]

        k.sweep(to3(front2d, sx * X_FRAME), bar, M_FRAME, "frame", B, cap0=True, cap1=True, cut0=up, cut1=post_face, crease_v=50.0)
        k.sweep(to3(rear2d, sx * X_FRAME), bar, M_FRAME, "frame", B, cap0=True, cap1=True, cut0=up, crease_v=50.0)
        k.sweep(to3(flange2d, sx * X_FLANGE), fl, M_FRAME, "flange", B, cap0=True, cap1=True, crease_v=50.0)
        # surface-mount foot plates with anchor bolts
        for fy, by in ((y_ff + 0.022, 0.030), (y_rf - 0.022, -0.030)):
            pc = V(sx * X_FRAME, fy, 0.003)
            if hi:
                k.prism(rect_profile(0.110, 0.006, 0.0015), Matrix.Translation(pc), 0.064, M_FRAME, "feet")
                k.bolt(V(sx * X_FRAME, fy + by, 0.006), up, 0.0095, 0.007, "hex", M_ZINC, spin=0.4 * sx)
            else:
                k.grid([[pc + V(dx, dy, dz) for dx, dy in ((-0.032, -0.055), (0.032, -0.055), (0.032, 0.055), (-0.032, 0.055))] for dz in (-0.003, 0.003)],
                       M_FRAME, "feet", cap1=True, crease_v=50.0)

    # flat tie bar between the rear legs, lying in the plane of the leg bars so its ends stay inside them
    zs = 0.200
    ys = y_rf + (Q2[0] - y_rf) * (zs / Q2[1])
    leg_dir = V(0.0, Q2[0] - y_rf, Q2[1]).normalized()
    k.sweep([V(-(X_FRAME - 0.022), ys, zs), V(X_FRAME - 0.022, ys, zs)], rect_profile(0.010, 0.040, 0.002 if hi else 0.0), M_FRAME, "tie bar", leg_dir, crease_v=50.0)

    if hi:
        # centre strap under the slats and one carriage bolt per slat at every support
        k.sweep([V(0.0, p[0], p[1]) for p in flange2d], fl, M_FRAME, "flange", V(1.0, 0.0, 0.0), cap0=True, cap1=True, crease_v=50.0)
        for xf in tops:
            nrm = xf.to_3x3() @ V(0.0, 0.0, 1.0)
            for x in (-X_FLANGE, 0.0, X_FLANGE):
                k.bolt(xf @ V(x, 0.0, SLAT_T / 2), nrm, 0.0070, 0.0035, "dome", M_BOLT)


# --------------------------------------------------------------------------------------------
# 2. Picnic table: round rib-top pedestal table with four attached seats
# --------------------------------------------------------------------------------------------
def build_picnic_table(k):
    hi = k.lod == 0
    R = 0.585            # top radius (46 in table)
    ZT = 0.750           # top surface
    ZS = 0.450           # seat surface
    R_SEAT = 0.800       # seat centre radius
    T = 0.008            # rib thickness
    up = V(0.0, 0.0, 1.0)
    coat = M_COAT_BLUE

    if not hi:
        shade = coat.scaled(0.80)    # stands in for the gaps between the ribs
        k.lathe([(R, ZT - 0.036), (R, ZT)], 16, shade, "top", cap0=True, cap1=True)
        k.lathe([(0.051, 0.0), (0.051, ZT - 0.036)], 6, M_FRAME, "post")
        k.lathe([(0.165, 0.0), (0.165, 0.012)], 8, M_FRAME, "base", cap1=True)
        for q in range(4):
            a = q * PI / 2
            er, et = V(math.cos(a), math.sin(a), 0.0), V(-math.sin(a), math.cos(a), 0.0)
            path = fillet2d([(0.03, 0.20), (R_SEAT, 0.20), (R_SEAT, ZS - 0.030)], 0.13, 2)
            k.sweep([er * p[0] + up * p[1] for p in path], circle_profile(0.030, 4, PI / 4), M_FRAME, "arms", et)
            xf = Matrix.Translation(er * R_SEAT) @ Matrix.Rotation(a + PI / 2, 4, 'Z')
            ring = rounded_rect(0.205, 0.155, 0.06, 1)
            k.grid([[xf @ V(p[0], p[1], z) for p in ring] for z in (ZS - 0.030, ZS)], shade, "seats", cap0=True, cap1=True, crease_v=50.0)
        return

    # top: parallel ribs inside a rolled rim
    R_IN = R - 0.014
    N, W, G = 21, 0.0445, 0.009
    y0 = -(N * W + (N - 1) * G) / 2
    ident = Matrix.Identity(4)
    for i in range(N):
        v0 = y0 + i * (W + G)
        k.strip(ident, v0, v0 + W, ZT - T, ZT, lambda y: math.sqrt(R_IN * R_IN - y * y) - 0.0015, coat, "top ribs", chamfer=0.0025)
    c = 0.005
    k.lathe([(R_IN, ZT - 0.036), (R, ZT - 0.036), (R, ZT - c), (R - c, ZT), (R_IN, ZT)], 40, coat, "top rim", closed_i=True, crease_u=50.0)
    # umbrella hole plate with its plug
    k.lathe([(0.065, ZT), (0.065, ZT + 0.0025, 'h'), (0.0625, ZT + 0.004, 'h'), (0.024, ZT + 0.004, 'h'), (0.0, ZT + 0.004)], 16, coat, "top plate",
            row_mats=[coat, coat, coat, M_PLUG])

    # spider under the ribs, hub, post, base flange
    zb = ZT - T
    for q in range(4):
        a = PI / 4 + q * PI / 2
        xf = Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((0.275, 0.0, zb - 0.011))
        k.prism(rect_profile(0.036, 0.022), xf, 0.47, M_FRAME, "spider")
    zh = zb - 0.022
    k.lathe([(0.090, zh - 0.008), (0.090, zh)], 16, M_FRAME, "spider", cap0=True, cap1=True)
    k.lathe([(0.051, 0.010), (0.051, 0.33), (0.051, zh - 0.006)], 16, M_FRAME, "post")
    k.lathe([(0.165, 0.0), (0.165, 0.008, 'h'), (0.160, 0.012, 'h'), (0.049, 0.012)], 20, M_FRAME, "base")
    k.lathe([(0.064, 0.012), (0.051, 0.026)], 16, M_FRAME, "base", crease_u=None)
    for q in range(4):
        a = PI / 4 + q * PI / 2
        p = V(0.125 * math.cos(a), 0.125 * math.sin(a), 0.012)
        k.bolt(p, up, 0.011, 0.009, "hex", M_ZINC, spin=0.3 * q)
        k.bolt(p + V(0.0, 0.0, 0.009), up, 0.005, 0.007, "stud", M_ZINC)
    # sleeve welded round the post; the four seat arms come out of it. Its ends sit inside the post.
    k.lathe([(0.049, 0.146), (0.062, 0.154, 'h'), (0.062, 0.246, 'h'), (0.049, 0.254)], 16, M_FRAME, "hub")

    # seats: rounded rib seats on bent tube arms
    HW, HD, RC = 0.205, 0.155, 0.060
    RIM = 0.010
    NS, WS = 5, 0.046
    GS = (2 * (HD - RIM) - 0.008 - NS * WS) / (NS - 1)

    def seat_ext(v):
        hw, hd, rc = HW - RIM, HD - RIM, RC - RIM
        d = abs(v) - (hd - rc)
        if d <= 0.0:
            return hw - 0.0015
        return (hw - rc) + math.sqrt(max(0.0, rc * rc - d * d)) - 0.0015

    for q in range(4):
        a = q * PI / 2
        er, et = V(math.cos(a), math.sin(a), 0.0), V(-math.sin(a), math.cos(a), 0.0)
        path = fillet2d([(0.03, 0.20), (R_SEAT, 0.20), (R_SEAT, ZS - 0.012)], 0.13, 5)
        k.sweep([er * p[0] + up * p[1] for p in path], circle_profile(0.030, 12), M_FRAME, "arms", et)
        # local frame: X tangential, Y towards the table, Z up
        xf = Matrix.Translation(er * R_SEAT) @ Matrix.Rotation(a + PI / 2, 4, 'Z')
        rim = rounded_rect(HW - RIM / 2, HD - RIM / 2, RC - RIM / 2, 4)
        k.sweep([xf @ V(p[0], p[1], ZS) for p in rim], [(-RIM / 2, -0.030), (RIM / 2, -0.030), (RIM / 2, 0.0), (-RIM / 2, 0.0)],
                coat, "seat rims", up, closed_path=True, crease_v=50.0)
        s0 = -(NS * WS + (NS - 1) * GS) / 2
        for i in range(NS):
            v0 = s0 + i * (WS + GS)
            k.strip(xf, v0, v0 + WS, ZS - T, ZS, seat_ext, coat, "seat ribs", chamfer=0.0025)
        bar = xf @ Matrix.Rotation(PI / 2, 4, 'Z') @ Matrix.Translation((0.0, 0.0, ZS - T - 0.004))
        k.prism(rect_profile(0.070, 0.008), bar, 2 * (HD - RIM), M_FRAME, "seat bars")


# --------------------------------------------------------------------------------------------
# 3. Lamp post: black fluted post on a cast base with a frosted acorn globe
# --------------------------------------------------------------------------------------------
def build_lamp_post(k):
    hi = k.lod == 0
    cast = M_CAST
    Z0, Z1 = 0.620, 3.555            # fluted shaft
    R0, R1 = 0.076, 0.052            # shaft radius, bottom and top
    ZT = 3.620                       # top of the pole, where the luminaire sits
    k.empties["light"] = V(0.0, 0.0, ZT + 0.360)

    if not hi:
        k.lathe([(0.173, 0.0), (0.173, 0.064, 'h'), (0.150, 0.110), (0.110, 0.300, 's'), (0.092, 0.600, 'h'), (0.055, 0.630)], 8, cast, "base", phase=PI / 8)
        k.lathe([(0.071, 0.560), (0.049, ZT + 0.030)], 6, cast.scaled(0.90), "shaft")    # both ends buried
        # fitter, globe with its band, roof and finial in one skin; the first ring sits inside the shaft
        globe = [(0.040, ZT - 0.012), (0.118, ZT + 0.140, 'h'), (0.104, ZT + 0.152, 'h'), (0.152, ZT + 0.212, 's'), (0.180, ZT + 0.300, 's'),
                 (0.187, ZT + 0.395, 'h'), (0.187, ZT + 0.432, 'h'), (0.166, ZT + 0.500, 's'), (0.120, ZT + 0.600, 's'), (0.064, ZT + 0.688, 'h'),
                 (0.030, ZT + 0.770, 's'), (0.0, ZT + 0.880)]
        k.lathe(globe, 8, cast, "luminaire",
                row_mats=[cast, cast, M_GLOBE, M_GLOBE, M_GLOBE, cast, M_GLOBE, M_GLOBE, M_GLOBE, cast, cast])
        return

    # base: octagonal plinth, then turned mouldings
    k.lathe([(0.173, 0.0), (0.173, 0.052, 'h'), (0.163, 0.064, 'h')], 8, cast, "base", phase=PI / 8, cap1=True, crease_v=10.0)
    base = [
        (0.152, 0.060), (0.152, 0.074, 'h'),
        (0.160, 0.080, 's'), (0.165, 0.094, 's'), (0.160, 0.108, 's'), (0.150, 0.114, 'h'),      # torus
        (0.138, 0.120, 's'), (0.127, 0.140, 's'), (0.124, 0.165, 'h'),                          # scotia
        (0.118, 0.180, 's'), (0.106, 0.330, 's'), (0.098, 0.450, 'h'),                          # bell
        (0.107, 0.460, 's'), (0.111, 0.474, 's'), (0.107, 0.488, 's'), (0.096, 0.498, 'h'),      # astragal
        (0.086, 0.575, 's'), (0.084, 0.600, 'h'),                                               # neck
        (0.091, 0.606, 'h'), (0.091, 0.626, 'h'), (0.086, 0.634, 's'), (0.060, 0.650),           # collar, weathered top closed inside the shaft foot
    ]
    k.lathe(base, 20, cast, "base")
    # hand-hole cover on the back of the bell, with two screws
    def bell_r(z):
        return 0.118 + (0.106 - 0.118) * (z - 0.180) / 0.150 if z <= 0.330 else 0.106 + (0.098 - 0.106) * (z - 0.330) / 0.120

    a0, a1, n_a = rad(90.0 - 17.0), rad(90.0 + 17.0), 4
    za, zb = 0.215, 0.405

    def door_ring(z, lift):
        r = bell_r(z) + lift
        return [V(r * math.cos(a0 + (a1 - a0) * j / n_a), r * math.sin(a0 + (a1 - a0) * j / n_a), z) for j in range(n_a + 1)]

    # columns counter-clockwise seen from above, rows out, up and back in: an outward-facing raised plate
    rings = [door_ring(za, -0.002), door_ring(za, 0.004), door_ring(zb, 0.004), door_ring(zb, -0.002)]
    k.grid(rings, cast, "door", closed=False, crease_u=40.0, crease_v=None, check=False)
    for side in (0, n_a):
        col = [r[side] for r in rings]
        k.poly(col if side == 0 else list(reversed(col)), cast, "door")
    for z in (za + 0.022, zb - 0.022):
        r = bell_r(z) + 0.0033      # sunk a little into the cover, which is faceted
        k.bolt(V(0.0, r, z), V(0.0, 1.0, 0.08), 0.006, 0.0037, "rivet", M_ZINC)

    # fluted, tapered shaft: 16 flutes, sharp arrises, soft valleys
    FL = 16
    zs = [Z0, 1.150, 2.300, Z1]
    rings = []
    for z in zs:
        rr = R0 + (R1 - R0) * (z - Z0) / (Z1 - Z0)
        rings.append([V((rr if j % 2 == 0 else rr * 0.875) * math.cos(TAU * j / (2 * FL)), (rr if j % 2 == 0 else rr * 0.875) * math.sin(TAU * j / (2 * FL)), z)
                      for j in range(2 * FL)])
    k.grid(rings, cast, "shaft", crease_u=None, v_flags={j: (j % 2 == 0) for j in range(2 * FL)})
    k.lathe([(0.044, 3.535), (0.056, 3.535, 'h'), (0.066, 3.550, 's'), (0.066, 3.570, 's'), (0.058, 3.585, 'h'), (0.058, ZT + 0.004, 'h'), (0.048, ZT + 0.004)],
            16, cast, "capital")

    # luminaire: cast fitter, acorn globe with a band, spun roof and finial
    fitter = [(0.052, ZT - 0.005), (0.060, ZT + 0.020, 's'), (0.075, ZT + 0.055, 's'), (0.100, ZT + 0.100, 's'), (0.116, ZT + 0.125, 'h'),
              (0.121, ZT + 0.138, 'h'), (0.121, ZT + 0.154, 'h'), (0.108, ZT + 0.160)]
    k.lathe(fitter, 20, cast, "fitter")
    globe = [(0.104, ZT + 0.150), (0.135, ZT + 0.185, 's'), (0.162, ZT + 0.235, 's'), (0.180, ZT + 0.300, 's'), (0.186, ZT + 0.360, 's'),
             (0.181, ZT + 0.415, 's'), (0.172, ZT + 0.470, 's'), (0.152, ZT + 0.535, 's'), (0.120, ZT + 0.600, 's'), (0.085, ZT + 0.655, 's'),
             (0.060, ZT + 0.690)]
    k.lathe(globe, 20, M_GLOBE, "globe")
    k.lathe([(0.176, ZT + 0.392), (0.192, ZT + 0.398, 'h'), (0.192, ZT + 0.428, 'h'), (0.170, ZT + 0.434)], 20, cast, "band")
    k.lathe([(0.064, ZT + 0.676), (0.073, ZT + 0.690, 'h'), (0.060, ZT + 0.716, 's'), (0.036, ZT + 0.746, 's'), (0.022, ZT + 0.776)], 20, cast, "roof")
    finial = [(0.021, ZT + 0.768), (0.034, ZT + 0.790, 's'), (0.036, ZT + 0.806, 's'), (0.027, ZT + 0.822, 's'), (0.012, ZT + 0.838, 's'),
              (0.008, ZT + 0.858, 's'), (0.0, ZT + 0.880)]
    k.lathe(finial, 8, cast, "finial")


# --------------------------------------------------------------------------------------------
# 4. Bike rack: galvanized inverted-U hoop on bolted flanges
# --------------------------------------------------------------------------------------------
def build_bike_rack(k):
    hi = k.lod == 0
    HALF = 0.350                 # tube centreline half width -> 0.75 m overall
    TOP = 0.850                  # centreline height -> 0.875 m overall
    RT = 0.025
    up = V(0.0, 0.0, 1.0)
    path = [(-HALF, 0.0), (-HALF, 0.30), (-HALF, TOP), (HALF, TOP), (HALF, 0.30), (HALF, 0.0)]
    if not hi:
        path = [path[0], path[2], path[3], path[5]]
        pts = fillet2d(path, 0.15, 3)
        k.sweep([V(p[0], 0.0, p[1]) for p in pts], circle_profile(RT, 6), M_GALV, "hoop", V(0.0, 1.0, 0.0))
        for sx in (-1.0, 1.0):
            k.lathe([(0.075, 0.0), (0.075, 0.008)], 6, M_GALV, "flanges", xf=Matrix.Translation((sx * HALF, 0.0, 0.0)), cap1=True)
        return
    pts = fillet2d(path, [0.0, 0.15, 0.15, 0.0], 6)
    k.sweep([V(p[0], 0.0, p[1]) for p in pts], circle_profile(RT, 12), M_GALV, "hoop", V(0.0, 1.0, 0.0))
    for sx in (-1.0, 1.0):
        xf = Matrix.Translation((sx * HALF, 0.0, 0.0))
        k.lathe([(0.075, 0.0), (0.075, 0.006, 'h'), (0.073, 0.008, 'h'), (0.023, 0.008)], 16, M_GALV, "flanges", xf=xf)
        k.lathe([(0.036, 0.008), (0.025, 0.019)], 12, M_GALV_WELD, "welds", xf=xf, crease_u=None)
        for b in range(3):
            a = PI / 2 + b * TAU / 3
            p = V(sx * HALF + 0.053 * math.cos(a), 0.053 * math.sin(a), 0.008)
            k.bolt(p, up, 0.0095, 0.0075, "hex", M_ZINC, spin=0.5 * b)
            k.bolt(p + V(0.0, 0.0, 0.0075), up, 0.0045, 0.006, "stud", M_ZINC)


# --------------------------------------------------------------------------------------------
# 5. Waste bin: flat-bar drum around a liner, hooded dome lid with the opening to the front
# --------------------------------------------------------------------------------------------
def build_waste_bin(k):
    hi = k.lod == 0
    frame = M_FRAME
    Z_B0, Z_B1 = 0.085, 0.745        # slats
    R_B0, R_B1 = 0.268, 0.292        # slat centre radius, bottom and top (the drum leans out a little)
    ST, SW = 0.008, 0.036            # slat thickness (radial) and width
    R_H = 0.308                      # hood radius
    Z_SILL, Z_HEAD, Z_FLOOR = 0.790, 0.905, 0.758    # the hood floor clears the top band (0.755)
    dome = [(R_H * 0.955, 0.945, 's'), (R_H * 0.80, 0.975, 's'), (R_H * 0.50, 0.993, 's'), (0.0, 1.000)]

    def rc(z):
        return R_B0 + (R_B1 - R_B0) * (z - Z_B0) / (Z_B1 - Z_B0)

    if not hi:
        seg = 12
        body = frame.scaled(0.88)    # stands in for the bars and the shadowed gaps between them
        k.lathe([(rc(0.075) + 0.008, 0.075), (rc(0.755) + 0.008, 0.755)], seg, body, "body", cap0=True)
        # opening: two columns, centred on -Y (columns 8 and 9 of 12)
        prof = [(R_H, 0.742), (R_H, Z_SILL, 's'), (R_H, Z_HEAD, 's'), (R_H * 0.80, 0.975, 's'), (0.0, 1.000)]
        k.lathe(prof, seg, frame, "lid", skip={(1, 8), (1, 9)}, cap0=True)
        ang = [TAU * j / seg for j in (8, 9, 10)]
        outer = [[V(R_H * math.cos(a), R_H * math.sin(a), z) for a in ang] for z in (Z_SILL, Z_HEAD)]
        inner = [[V(0.62 * R_H * math.cos(a), 0.62 * R_H * math.sin(a), z) for a in ang] for z in (Z_SILL, Z_HEAD)]
        # recess: sill, head, two cheeks and a back wall, all facing into the opening
        k.poly([outer[0][0], outer[0][1], outer[0][2], inner[0][2], inner[0][1], inner[0][0]], M_VOID, "lid")
        k.poly([outer[1][2], outer[1][1], outer[1][0], inner[1][0], inner[1][1], inner[1][2]], M_VOID, "lid")
        k.poly([outer[0][0], inner[0][0], inner[1][0], outer[1][0]], M_VOID, "lid")
        k.poly([outer[0][2], outer[1][2], inner[1][2], inner[0][2]], M_VOID, "lid")
        k.poly([inner[0][0], inner[0][1], inner[1][1], inner[1][0]], M_VOID, "lid")
        k.poly([inner[0][1], inner[0][2], inner[1][2], inner[1][1]], M_VOID, "lid")
        for q in range(4):
            a = PI / 4 + q * PI / 2
            c = V(0.20 * math.cos(a), 0.20 * math.sin(a), 0.0)
            k.grid([[c + V(dx, dy, z) for dx, dy in ((-0.022, -0.022), (0.022, -0.022), (0.022, 0.022), (-0.022, 0.022))] for z in (0.0, 0.080)],
                   frame, "feet", crease_v=50.0)
        return

    # feet
    for q in range(4):
        a = PI / 4 + q * PI / 2
        xf = Matrix.Translation((0.20 * math.cos(a), 0.20 * math.sin(a), 0.0))
        k.lathe([(0.028, 0.0), (0.028, 0.008, 'h'), (0.016, 0.014, 'h'), (0.016, 0.100)], 8, frame, "feet", xf=xf)

    # vertical flat bars
    NSL = 28
    zr = [Z_B0, 0.400, Z_B1]
    for i in range(NSL):
        a = TAU * (i + 0.5) / NSL
        er, et = V(math.cos(a), math.sin(a), 0.0), V(-math.sin(a), math.cos(a), 0.0)
        rings = [[er * (rc(z) + dr) + et * dt + V(0.0, 0.0, z) for dr, dt in ((-ST / 2, -SW / 2), (ST / 2, -SW / 2), (ST / 2, SW / 2), (-ST / 2, SW / 2))] for z in zr]
        k.grid(rings, frame, "slats", crease_u=None, crease_v=50.0)

    # bands, liner
    SEG = 32
    for z0, z1 in ((0.075, 0.115), (0.715, 0.755)):
        zm = (z0 + z1) / 2
        r_out = rc(zm) + ST / 2 + 0.005
        r_in = rc(zm) - ST / 2 - 0.014
        # the bottom band shows its inner face from under the bin, so it is a closed ring;
        # the top band's inner edge is buried in the liner
        k.lathe([(r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1)], SEG, frame, "bands", crease_u=40.0, closed_i=(z0 < 0.4))
    k.lathe([(rc(0.095) - ST / 2 - 0.008, 0.095), (rc(0.735) - ST / 2 - 0.008, 0.735)], 24, M_LINER, "liner", cap0=True)

    # hood: outer shell with the opening, inner wall, ceiling, floor and the reveal around the opening
    opening = set((2, j) for j in range(21, 27))
    outer = [(R_H - 0.012, 0.742), (R_H, 0.742, 'h'), (R_H, Z_SILL, 's'), (R_H, Z_HEAD, 's')] + dome
    k.lathe(outer, SEG, frame, "lid", skip=opening)
    R_I = R_H - 0.006
    k.lathe([(R_I, Z_FLOOR), (R_I, Z_SILL), (R_I, Z_HEAD)], SEG, M_VOID, "lid inside", skip=set((1, j) for j in range(21, 27)), inward=True, crease_u=None)
    k.disc(Z_HEAD, R_I, SEG, M_VOID, "lid inside", up=False)
    k.disc(Z_FLOOR, R_I, SEG, M_VOID, "lid inside", up=True)

    def ring_pt(r, j, z):
        return V(r * math.cos(TAU * j / SEG), r * math.sin(TAU * j / SEG), z)

    for j in range(21, 27):
        k.poly([ring_pt(R_H, j, Z_SILL), ring_pt(R_H, j + 1, Z_SILL), ring_pt(R_I, j + 1, Z_SILL), ring_pt(R_I, j, Z_SILL)], frame, "lid")
        k.poly([ring_pt(R_H, j + 1, Z_HEAD), ring_pt(R_H, j, Z_HEAD), ring_pt(R_I, j, Z_HEAD), ring_pt(R_I, j + 1, Z_HEAD)], frame, "lid")
    k.poly([ring_pt(R_H, 21, Z_SILL), ring_pt(R_I, 21, Z_SILL), ring_pt(R_I, 21, Z_HEAD), ring_pt(R_H, 21, Z_HEAD)], frame, "lid")
    k.poly([ring_pt(R_H, 27, Z_SILL), ring_pt(R_H, 27, Z_HEAD), ring_pt(R_I, 27, Z_HEAD), ring_pt(R_I, 27, Z_SILL)], frame, "lid")
    # four rivets holding the hood to the top band
    for q in range(4):
        a = PI / 4 + q * PI / 2
        er = V(math.cos(a), math.sin(a), 0.0)
        k.bolt(er * (R_H - 0.001) + V(0.0, 0.0, 0.766), er, 0.007, 0.0045, "rivet", M_RIVET)   # sunk 1 mm: the hood is faceted


# --------------------------------------------------------------------------------------------
# 6. Bollard: black steel pipe, dome cap, reveal groove and a reflective band
# --------------------------------------------------------------------------------------------
def build_bollard(k):
    hi = k.lod == 0
    R = 0.084                    # 168 mm pipe
    frame = M_FRAME
    if not hi:
        prof = [(R, 0.0), (R, 0.720, 'h'), (R, 0.795, 'h'), (R, 0.900, 's'), (0.0, 0.950)]
        k.lathe(prof, 8, frame, "bollard", row_mats=[frame, M_REFLECT, frame, frame])
        return
    prof = [
        (0.125, 0.000), (0.125, 0.012, 'h'), (R, 0.012, 'h'),          # base flange
        (R, 0.300, 's'), (R, 0.720, 'h'), (R, 0.795, 'h'),             # shaft, band
        (R, 0.858, 'h'), (0.076, 0.866, 'h'), (R, 0.874, 'h'),         # reveal groove
        (R, 0.900, 's'), (0.074, 0.930, 's'), (0.045, 0.946, 's'), (0.0, 0.950),   # cap
    ]
    mats = [frame, frame, frame, frame, M_REFLECT, frame, frame.scaled(0.6), frame.scaled(0.6), frame, frame, frame, frame]
    k.lathe(prof, 16, frame, "bollard", row_mats=mats)
    up = V(0.0, 0.0, 1.0)
    for q in range(4):
        a = PI / 4 + q * PI / 2
        k.bolt(V(0.106 * math.cos(a), 0.106 * math.sin(a), 0.012), up, 0.009, 0.006, "rivet", M_ZINC)


# --------------------------------------------------------------------------------------------
# 7. Street light of the city: tapered galvanized mast, upswept arm over the roadway, flat LED
#    cobra head. Plain: no banners, no signs, no maker's shapes.
# --------------------------------------------------------------------------------------------
MAST_HEIGHT = 9.6     # middle of the lens above the ground: the median of the city's lamp heads in the lidar
MAST_ARM = 2.4        # middle of the lens in front of the pole axis: the city's usual 8 ft arm


def squircle(hw, hh, n, phase=0.0):
    """Section between a box and an ellipse, counter-clockwise, half sizes hw x hh."""
    out = []
    for j in range(n):
        a = phase + TAU * j / n
        c, s = math.cos(a), math.sin(a)
        out.append((hw * math.copysign(abs(c) ** 0.5, c), hh * math.copysign(abs(s) ** 0.5, s)))
    return out


def loft_front(k, sections, n, mat, label, **kw):
    """Skin over sections that follow each other towards the front (-Y): (distance in front of
    the origin, height of the middle, half width, half height). Both ends are closed."""
    rings = [[V(a, -d, zc + b) for a, b in squircle(hw, hh, n, PI / n)] for d, zc, hw, hh in sections]
    return k.grid(rings, mat, label, closed=True, cap0=True, cap1=True, **kw)


def build_street_light(k):
    hi = k.lod == 0
    k.pin = True
    k.foot = (-0.11, -0.11, 0.11, 0.11)       # the shaft; the base plate is flush with the pavement
    H, ARM = MAST_HEIGHT, MAST_ARM
    k.empties["light"] = V(0.0, -ARM, H)
    pole = M_POLE
    ZP = 9.02                     # top of the pole
    R0, R1 = 0.105, 0.060         # shaft radius at the base plate and at the top
    ZA = 8.76                     # where the arm leaves the pole
    ZH = H + 0.047                # middle of the lamp housing; its lens looks down from H - 0.008
    up = V(0.0, 0.0, 1.0)

    def pole_r(z):
        return R0 + (R1 - R0) * z / ZP

    # the arm in the plane x = 0: (distance in front of the pole axis, height); it ends inside the housing
    arm = [(0.0, ZA), (0.62, H - 0.05), (ARM - 0.38, ZH - 0.003)]

    if not hi:
        k.lathe([(R0, 0.0), (R1, ZP)], 6, pole, "shaft", cap1=True)
        low = [arm[0], (0.42, H - 0.20), (0.95, ZH - 0.035), arm[2]]
        k.sweep([V(0.0, -d, z) for d, z in low], circle_profile(0.034, 4, PI / 4), pole, "arm", V(1.0, 0.0, 0.0))
        loft_front(k, [(ARM - 0.44, ZH, 0.046, 0.040), (ARM - 0.22, ZH + 0.004, 0.170, 0.058), (ARM + 0.24, ZH + 0.004, 0.170, 0.054),
                       (ARM + 0.32, ZH, 0.080, 0.026)], 4, M_HEAD, "head", crease_v=30.0)
        z = H - 0.008
        k.poly([V(-0.105, -(ARM + 0.17), z), V(-0.105, -(ARM - 0.17), z), V(0.105, -(ARM - 0.17), z), V(0.105, -(ARM + 0.17), z)], M_LENS, "lens")
        return

    # base plate on its four anchor bolts
    k.lathe([(0.250, 0.0), (0.250, 0.028, 'h'), (0.238, 0.032, 'h'), (0.090, 0.032)], 4, pole, "base", phase=PI / 4, crease_v=10.0)
    for q in range(4):
        a = q * PI / 2
        p = V(0.190 * math.cos(a + PI / 4), 0.190 * math.sin(a + PI / 4), 0.032)
        k.bolt(p, up, 0.019, 0.016, "hex", M_ZINC, spin=0.4 * q)
        k.bolt(p + V(0.0, 0.0, 0.016), up, 0.010, 0.020, "stud", M_ZINC)
    # weld collar, tapered shaft, domed cap
    shaft = [(0.120, 0.026), (0.120, 0.044, 'h'), (pole_r(0.06), 0.060, 'h'), (pole_r(3.0), 3.0, 's'), (pole_r(6.0), 6.0, 's'),
             (R1, ZP, 'h'), (R1 * 0.62, ZP + 0.022, 's'), (0.0, ZP + 0.030)]
    k.lathe(shaft, 16, pole, "shaft")
    # hand-hole cover on the pavement side, with two screws
    a0, a1, n_a = rad(90.0 - 21.0), rad(90.0 + 21.0), 4
    za, zb = 0.36, 0.60

    def door_ring(z, lift):
        r = pole_r(z) + lift
        return [V(r * math.cos(a0 + (a1 - a0) * j / n_a), r * math.sin(a0 + (a1 - a0) * j / n_a), z) for j in range(n_a + 1)]

    rings = [door_ring(za, -0.004), door_ring(za, 0.005), door_ring(zb, 0.005), door_ring(zb, -0.004)]
    door = pole.scaled(0.86)
    k.grid(rings, door, "door", closed=False, crease_u=40.0, crease_v=None, check=False)
    for side in (0, n_a):
        col = [r[side] for r in rings]
        k.poly(col if side == 0 else list(reversed(col)), door, "door")
    for z in (za + 0.030, zb - 0.030):
        k.bolt(V(0.0, pole_r(z) + 0.004, z), V(0.0, 1.0, 0.02), 0.007, 0.004, "rivet", M_ZINC)
    # clamp of the arm around the pole
    rb = pole_r(ZA) + 0.013
    k.lathe([(pole_r(ZA - 0.10) - 0.003, ZA - 0.100), (rb, ZA - 0.086, 'h'), (rb, ZA + 0.086, 'h'), (pole_r(ZA + 0.10) - 0.003, ZA + 0.100)], 16, pole, "clamp")
    # the arm: out of the pole, up and over the roadway; both ends are buried
    pts = fillet2d(arm, 1.1, 6)
    k.sweep([V(0.0, -d, z) for d, z in pts], circle_profile(0.030, 8), pole, "arm", V(1.0, 0.0, 0.0))
    # flat cobra head: neck on the arm, wide housing, short nose
    loft_front(k, [(ARM - 0.44, ZH, 0.040, 0.036), (ARM - 0.33, ZH, 0.046, 0.040), (ARM - 0.27, ZH + 0.003, 0.100, 0.046),
                   (ARM - 0.20, ZH + 0.005, 0.150, 0.052), (ARM + 0.21, ZH + 0.004, 0.150, 0.050), (ARM + 0.29, ZH, 0.120, 0.038),
                   (ARM + 0.32, ZH - 0.002, 0.060, 0.022)], 8, M_HEAD, "head", crease_v=50.0)
    # the lens under it, a little proud of the housing
    k.prism(rect_profile(0.210, 0.018), Matrix.Translation((0.0, -ARM, H + 0.001)) @ Matrix.Rotation(PI / 2, 4, 'Z'), 0.340, M_LENS, "lens")
    # photocell on top
    k.lathe([(0.034, -0.012), (0.034, 0.034, 'h'), (0.026, 0.045, 's'), (0.0, 0.048)], 10, M_PHOTO, "photocell",
            xf=Matrix.Translation((0.0, -(ARM - 0.06), ZH + 0.050)))


# --------------------------------------------------------------------------------------------
# 8. Parking meter: pipe post, coin vault, housing with a display and a domed top. One head, or
#    two on a yoke. The display (front) looks at the pavement. No maker's shapes, no markings.
# --------------------------------------------------------------------------------------------
def meter_head(k, x, hi):
    body = M_METER
    dome = M_METER.scaled(0.55)
    xf = Matrix.Translation((x, 0.0, 0.0))
    if not hi:
        k.lathe([(0.0, 0.985), (0.056, 0.985, 'h'), (0.066, 1.165, 'h'), (0.066, 1.400, 'h'), (0.0, 1.470)], 6, body, "head", xf=xf, phase=PI / 6,
                row_mats=[body, body, body, dome])
        return
    k.lathe([(0.030, 0.985), (0.058, 0.990, 'h'), (0.058, 1.150, 'h'), (0.040, 1.160)], 12, body.scaled(0.8), "vault", xf=xf)
    rings = []
    for z, hw, hd, r in ((1.150, 0.050, 0.040, 0.012), (1.172, 0.068, 0.055, 0.016), (1.385, 0.068, 0.055, 0.016),
                         (1.428, 0.062, 0.050, 0.020), (1.456, 0.042, 0.034, 0.016)):
        rings.append([V(x + a, b, z) for a, b in rounded_rect(hw, hd, r, 2)])
    rings.append([V(x, 0.0, 1.470)])
    k.grid(rings, body, "head", closed=True, row_mats=[body, body, dome, dome, dome], crease_u=30.0)
    k.prism(rect_profile(0.008, 0.070), Matrix.Translation((x, -0.055, 1.322)), 0.092, M_GLASS, "display")
    k.prism(rect_profile(0.006, 0.046), Matrix.Translation((x, -0.055, 1.232)), 0.080, M_ZINC, "slot")
    k.prism(rect_profile(0.006, 0.030), Matrix.Translation((x, 0.055, 1.350)), 0.050, M_GLASS, "status")


def build_parking_meter(k, twin=False):
    hi = k.lod == 0
    k.pin = True
    k.foot = (-0.05, -0.05, 0.05, 0.05)
    top = 0.975 if twin else 0.990
    if hi:
        k.lathe([(0.062, 0.0), (0.062, 0.008, 'h'), (0.030, 0.008, 'h'), (0.030, top)], 10, M_GALV, "post")
    else:
        k.lathe([(0.030, 0.0), (0.030, top)], 5, M_GALV, "post")
    if not twin:
        meter_head(k, 0.0, hi)
        return
    section = circle_profile(0.028, 8) if hi else rect_profile(0.050, 0.050)
    k.prism(section, Matrix.Translation((0.0, 0.0, 0.975)), 0.290, M_GALV, "yoke")
    for x in (-0.115, 0.115):
        meter_head(k, x, hi)


def build_parking_meter_twin(k):
    build_parking_meter(k, twin=True)


# --------------------------------------------------------------------------------------------
# 9. Bike share dock: one module of a station, a low post on its slice of the base plate. The bike
#    comes in from the front. Modules stand side by side, DOCK_PITCH apart. Plain grey, no brand.
# --------------------------------------------------------------------------------------------
DOCK_PITCH = 0.75


def build_bike_dock(k):
    hi = k.lod == 0
    k.pin = True
    k.foot = (-0.11, -0.06, 0.11, 0.30)       # the post; the plate is walked over
    side = [(-0.06, 0.020), (0.30, 0.020), (0.30, 0.760), (0.24, 0.820), (0.12, 0.820), (-0.06, 0.400)]
    if not hi:
        k.prism([(-0.62, 0.0), (0.42, 0.0), (0.42, 0.030), (-0.62, 0.030)], Matrix.Identity(4), DOCK_PITCH, M_PLATE, "plate")
        k.prism([side[0], side[1], (0.30, 0.820), side[4], side[5]], Matrix.Identity(4), 0.220, M_DOCK, "post")
        return
    k.prism([(-0.62, 0.0), (0.42, 0.0), (0.42, 0.022), (0.40, 0.030), (-0.58, 0.030), (-0.62, 0.012)], Matrix.Identity(4), DOCK_PITCH, M_PLATE, "plate")
    k.prism(side, Matrix.Identity(4), 0.220, M_DOCK, "post")
    # the slot that takes the bike, on the sloping front
    sy, sz = 0.18, 0.42
    sl = math.hypot(sy, sz)
    ty, tz = sy / sl, sz / sl
    ny, nz = -tz, ty                    # out of the slope: to the front and up

    def on_slope(s, out):
        return (-0.06 + ty * s + ny * out, 0.400 + tz * s + nz * out)

    k.prism([on_slope(0.09, -0.012), on_slope(0.36, -0.012), on_slope(0.36, 0.004), on_slope(0.09, 0.004)], Matrix.Identity(4), 0.060, M_VOID, "slot")
    # wheel guides on the plate and the release button on top
    for x in (-0.045, 0.045):
        k.prism(rect_profile(0.018, 0.034), Matrix.Translation((x, -0.30, 0.036)) @ Matrix.Rotation(PI / 2, 4, 'Z'), 0.500, M_DOCK.scaled(0.7), "guides")
    k.lathe([(0.024, -0.006), (0.024, 0.006, 'h'), (0.0, 0.009)], 8, M_ZINC, "button", xf=Matrix.Translation((0.0, 0.18, 0.820)))


# --------------------------------------------------------------------------------------------
# 10. Kiosk of a bike share station: a pillar with a screen, a blank panel and a small solar panel.
# --------------------------------------------------------------------------------------------
def build_bike_kiosk(k):
    hi = k.lod == 0
    k.pin = True
    k.foot = (-0.18, -0.10, 0.18, 0.10)
    HW, HD = 0.170, 0.090
    solar = Matrix.Translation((0.0, 0.0, 2.150)) @ Matrix.Rotation(rad(-18.0), 4, 'X')
    if not hi:
        rings = [[V(a, b, z) for a, b in rect_profile(2 * HW, 2 * HD)] for z in (0.0, 1.860)]
        k.grid(rings, M_DOCK, "pillar", closed=True, cap1=True, crease_v=30.0)
        y = -HD - 0.004
        k.poly([V(-0.12, y, 1.27), V(0.12, y, 1.27), V(0.12, y, 1.53), V(-0.12, y, 1.53)], M_GLASS, "screen")
        k.poly([V(-0.13, y, 0.545), V(0.13, y, 0.545), V(0.13, y, 1.095), V(-0.13, y, 1.095)], M_PANEL, "panel")
        k.lathe([(0.022, 1.80), (0.022, 2.15)], 3, M_FRAME, "mast")
        k.prism(rect_profile(0.340, 0.022), solar, 0.460, M_SOLAR, "solar")
        return
    k.prism(rect_profile(0.440, 0.024), Matrix.Translation((0.0, 0.0, 0.012)), 0.560, M_PLATE, "plate")
    rings = [[V(a, b, z) for a, b in rounded_rect(hw, hd, 0.030, 2)] for z, hw, hd in ((0.020, HW, HD), (1.800, HW, HD), (1.860, HW - 0.020, HD - 0.020))]
    k.grid(rings, M_DOCK, "pillar", closed=True, cap1=True, crease_u=30.0)
    k.prism(rect_profile(0.008, 0.260), Matrix.Translation((0.0, -HD, 1.400)), 0.240, M_GLASS, "screen")
    k.prism(rect_profile(0.006, 0.550), Matrix.Translation((0.0, -HD, 0.820)), 0.260, M_PANEL, "panel")
    k.prism(rect_profile(0.030, 0.080), Matrix.Translation((0.085, -HD - 0.006, 1.190)), 0.070, M_FRAME, "reader")
    k.lathe([(0.022, 1.840), (0.022, 2.150)], 8, M_FRAME, "mast")
    k.prism(rect_profile(0.340, 0.022), solar, 0.460, M_SOLAR, "solar")


MODELS = OrderedDict([
    ("bench", (build_bench, 1101)),
    ("picnic_table", (build_picnic_table, 1102)),
    ("lamp_post", (build_lamp_post, 1103)),
    ("bike_rack", (build_bike_rack, 1104)),
    ("waste_bin", (build_waste_bin, 1105)),
    ("bollard", (build_bollard, 1106)),
    ("street_light", (build_street_light, 1107)),
    ("parking_meter", (build_parking_meter, 1108)),
    ("parking_meter_twin", (build_parking_meter_twin, 1109)),
    # ("bike_dock", (build_bike_dock, 1110)), ("bike_kiosk", (build_bike_kiosk, 1111)):  cut from version 1.0, not built
])


# --------------------------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------------------------
def make_material():
    """The exported material: plain white, no links, so the GLB carries no textures and COLOR_0 is unscaled."""
    mat = bpy.data.materials.new("furniture")
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (-300, 0)
    bsdf.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.5
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat.use_backface_culling = True     # exported single sided: every visible surface faces out
    return mat


def wire_inspection_material(mat):
    """After the export: make the saved .blend show the baked data (colour, metal, rough, emission)."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Color"
    col.location = (-900, 200)
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    uv.location = (-900, -100)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-700, -100)
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    inv.location = (-500, -200)
    nt.links.new(uv.outputs["UV"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Y"], inv.inputs[1])
    nt.links.new(col.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["X"], bsdf.inputs["Metallic"])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    nt.links.new(col.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(col.outputs["Alpha"], bsdf.inputs["Emission Strength"])


def export_glb(path, objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=path,
        check_existing=False,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials='EXPORT',
        export_vertex_color='ACTIVE',            # COLOR_0 as RGBA; 'MATERIAL' would drop the alpha
        export_all_vertex_colors=False,
        export_active_vertex_color_when_no_material=True,
        export_attributes=False,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
        export_draco_mesh_compression_enable=False,
    )


def read_glb(path):
    """Counts and bounds straight from the exported file."""
    with open(path, "rb") as fh:
        data = fh.read()
    magic, _version, _length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise RuntimeError("not a GLB: " + path)
    jlen, _jtype = struct.unpack_from("<I4s", data, 12)
    js = json.loads(data[20:20 + jlen].decode("utf-8"))
    if len(js.get("meshes", [])) != 1 or len(js["meshes"][0]["primitives"]) != 1:
        raise RuntimeError("expected one mesh with one primitive: " + path)
    if js.get("images") or js.get("textures"):
        raise RuntimeError("GLB has textures: " + path)
    if [m["name"] for m in js["materials"]] != ["furniture"]:
        raise RuntimeError("material must be 'furniture': " + path)
    prim = js["meshes"][0]["primitives"][0]
    acc = js["accessors"]
    pos = acc[prim["attributes"]["POSITION"]]
    for need in ("NORMAL", "TEXCOORD_0", "COLOR_0"):
        if need not in prim["attributes"]:
            raise RuntimeError("missing %s: %s" % (need, path))
    if acc[prim["attributes"]["COLOR_0"]]["type"] != "VEC4":
        raise RuntimeError("COLOR_0 is not VEC4: " + path)
    nodes = {n["name"]: n for n in js["nodes"]}
    return {
        "triangles": acc[prim["indices"]]["count"] // 3,
        "vertices": pos["count"],
        "min": pos["min"],
        "max": pos["max"],
        "nodes": nodes,
        "bytes": len(data),
    }


def r4(x):
    v = round(float(x), 4)
    return 0.0 if v == 0.0 else v


def main():
    t_start = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    os.makedirs(OUT_DIR, exist_ok=True)
    material = make_material()

    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
    for name in only or []:
        if name not in MODELS:
            raise SystemExit("[furniture] --only: no model called %s" % name)
    index_path = os.path.join(OUT_DIR, "furniture.json")
    kept = {}
    if only:
        with open(index_path, encoding="utf-8") as fh:
            kept = {k: v for k, v in json.load(fh)["models"].items() if k in MODELS}

    report = OrderedDict()
    placed = []
    over = []
    for name, (builder, seed) in MODELS.items():
        if only and name not in only:
            continue
        entry = OrderedDict(name=name, files={}, triangles={}, vertices={}, bboxByLod={})
        offset = Vector((0.0, 0.0, 0.0))
        for lod in (0, 1):
            t0 = time.time()
            kit = Kit(name, lod, seed)
            builder(kit)
            lo, hi = kit.bounds()
            if lod == 0:
                # origin at the centre of the footprint, on the ground; LOD1 reuses the LOD0 offset
                offset = Vector((-round((lo[0] + hi[0]) / 2, 4), -round((lo[1] + hi[1]) / 2, 4), -round(lo[2], 4)))
                if abs(offset.x) < 0.003:
                    offset.x = 0.0
                if abs(offset.y) < 0.003:
                    offset.y = 0.0      # symmetric models stay on their axis
                if kit.pin:
                    offset = Vector((0.0, 0.0, -round(lo[2], 4)))
                if kit.foot:
                    x0, y0, x1, y1 = kit.foot       # exported frame: z = -y
                    entry["foot"] = {"min": [r4(x0), r4(-y1)], "max": [r4(x1), r4(-y0)]}
            tally = kit.tally
            empties = OrderedDict((n, p + offset) for n, p in kit.empties.items())
            ob, tris = kit.finalize(offset, material)

            objs = [ob]
            temp = []
            for ename, pos in empties.items():
                e = bpy.data.objects.new(ename, None)
                e.empty_display_size = 0.15
                e.location = pos
                scene.collection.objects.link(e)
                objs.append(e)
                temp.append(e)
            fname = "%s_lod%d.glb" % (name, lod)
            path = os.path.join(OUT_DIR, fname)
            export_glb(path, objs)
            for e in temp:              # free the name "light" for the next export
                e.name = "%s_lod%d_%s" % (name, lod, e.name)
                e.parent = ob
            info = read_glb(path)

            budget = BUDGETS[name][lod]
            flag = "" if info["triangles"] <= budget else "   <-- OVER BUDGET"
            if flag:
                over.append("%s lod%d: %d > %d" % (name, lod, info["triangles"], budget))
            print("[furniture] %-13s lod%d  %5d tris (budget %4d)  %5d verts  %6.1f kB  %.1fs%s" % (
                name, lod, info["triangles"], budget, info["vertices"], info["bytes"] / 1024.0, time.time() - t0, flag))
            print("            parts: " + ", ".join("%s %d" % (lbl, n) for lbl, n in tally.items()))
            if info["triangles"] != tris:
                raise RuntimeError("%s: exporter wrote %d triangles, mesh has %d" % (fname, info["triangles"], tris))
            entry["files"]["lod%d" % lod] = fname
            entry["triangles"]["lod%d" % lod] = info["triangles"]
            entry["vertices"]["lod%d" % lod] = info["vertices"]
            entry["bboxByLod"]["lod%d" % lod] = {"min": [r4(v) for v in info["min"]], "max": [r4(v) for v in info["max"]]}
            if "light" in info["nodes"]:
                tr = info["nodes"]["light"].get("translation", [0.0, 0.0, 0.0])
                light = [r4(v) for v in tr]
                if "light" in entry and entry["light"] != light:
                    raise RuntimeError("light position differs between LODs")
                entry["light"] = light
            if len(info["nodes"]) != 1 + len(empties):
                raise RuntimeError("%s: unexpected nodes %s" % (fname, sorted(info["nodes"])))
            placed.append((name, lod, ob, info))
        b0, b1 = entry["bboxByLod"]["lod0"], entry["bboxByLod"]["lod1"]
        worst = max(max(abs(a - b) for a, b in zip(b0[key], b1[key])) for key in ("min", "max"))
        if worst > LOD_BBOX_TOLERANCE_BY_MODEL.get(name, LOD_BBOX_TOLERANCE):
            raise RuntimeError("%s: LOD1 bounding box differs from LOD0 by %.3f m" % (name, worst))
        if abs(b0["min"][1]) > 0.001:
            raise RuntimeError("%s: does not sit on the ground (min y %.4f)" % (name, b0["min"][1]))
        entry["bbox"] = {"min": [min(a, b) for a, b in zip(b0["min"], b1["min"])], "max": [max(a, b) for a, b in zip(b0["max"], b1["max"])]}
        report[name] = entry

    doc = OrderedDict(
        format=1,
        frame={"units": "m", "up": "+Y", "front": "+Z", "origin": "centre of the footprint, on the ground"},
        material="furniture",
        attributes={
            "COLOR_0": "RGBA: rgb = linear albedo x vertex ambient occlusion (0.6..1), a = emissive mask (lamp globe only)",
            "TEXCOORD_0": "data, not texture coordinates: u = metalness, v = roughness",
            "NORMAL": "split normals: flat parts flat, tubes and turned parts smooth",
        },
        models=dict(kept, **report),
    )
    with open(index_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(doc, sort_keys=True, indent=2) + "\n")
    if only:
        print("[furniture] wrote %s and furniture.json in %.1fs; the .blend is written by a full build" % (", ".join(only), time.time() - t_start))
        if over:
            print("[furniture] OVER BUDGET: " + "; ".join(over))
            sys.exit(1)
        return

    # lay the models out in a row and save the inspection file (LOD0 in front, LOD1 behind)
    x = 0.0
    for name in MODELS:
        pair = [p for p in placed if p[0] == name]
        width = max(p[3]["max"][0] - p[3]["min"][0] for p in pair)
        x += width / 2
        for _n, lod, ob, _info in pair:
            ob.location = (x, 4.0 * lod, 0.0)
        x += width / 2 + 1.0
    wire_inspection_material(material)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, check_existing=False, compress=True)

    print("[furniture] wrote %d GLB files and furniture.json to %s in %.1fs" % (2 * len(MODELS), OUT_DIR, time.time() - t_start))
    if over:
        print("[furniture] OVER BUDGET: " + "; ".join(over))
        sys.exit(1)


if __name__ == "__main__":
    main()
