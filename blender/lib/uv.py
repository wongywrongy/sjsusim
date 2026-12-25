"""The two UV sets every landmark mesh carries.

UV0 "UVMap"     world-scale box mapping: meters divided by the size of the material's texture, so a texture keeps
                its real size on every face and runs on across neighbouring faces. Values go far outside 0..1.
UV1 "Lightmap"  every face inside 0..1, nothing overlapping, one texel density. Left clean for a later occlusion
                and sky-visibility bake.

Two ways in:
  * geo.Mesh makes both by itself (Mesh.finish / Mesh.to_object) and calls the pure functions below.
  * for any other Blender mesh object:  world_box(obj, tex_scale=...)  and  lightmap(obj).

Everything is deterministic: the same mesh gives the same layout. gltf.inspect(path) reads both sets back from the
exported file (range, meters per texture repeat, lightmap overlap).
"""
import math

import numpy as np

UV0 = "UVMap"
UV1 = "Lightmap"


# ------------------------------------------------------------------------------------------ pure functions
def box_uv(pts, n, su=1.0, sv=1.0):
    """World-scale UVs of one face. pts: its corners (x, y, z) in meters, n: unit normal, (su, sv): texture size in
    meters. Walls: u runs to the right seen from outside, v is height. Floors and roofs: u = x, v = y."""
    if abs(n[2]) > 0.7:
        return [(p[0] / su, p[1] / sv) for p in pts]
    if abs(n[0]) >= abs(n[1]):
        sg = 1.0 if n[0] > 0 else -1.0
        return [(sg * p[1] / su, p[2] / sv) for p in pts]
    sg = -1.0 if n[1] > 0 else 1.0
    return [(sg * p[0] / su, p[2] / sv) for p in pts]


def plane_axes(n):
    """Two unit vectors in the plane with unit normal n: e1 horizontal, e2 pointing up the surface."""
    l = math.hypot(n[0], n[1])
    if l < 0.04:
        e1 = (1.0, 0.0, 0.0)
    else:
        e1 = (-n[1] / l, n[0] / l, 0.0)
    e2 = (n[1] * e1[2] - n[2] * e1[1], n[2] * e1[0] - n[0] * e1[2], n[0] * e1[1] - n[1] * e1[0])
    return e1, e2


class Islands:
    """Collects faces into lightmap islands.

    add(face, pts, n)            automatic: faces in one plane (within one `cell`) share an island, so a wall made
                                 of many polygons has no seams in the lightmap.
    add(face, pts, n, sub=k)     the same, but kept apart from faces with another k.
    add_xy(face, key, xy)        explicit: the caller unwrapped the face itself (roof planes, strips, lofts);
                                 xy in meters, faces with the same key share an island.
    """

    def __init__(self, cell=6.0):
        self.cell = cell
        self.faces = {}      # key -> [face index]
        self.xy = {}         # face index -> [(x, y)]
        self._rep = {}       # rounded normal -> first exact normal seen (so one plane always gets one frame)

    def add(self, face, pts, n, sub=0):
        rk = (round(n[0], 3), round(n[1], 3), round(n[2], 3))
        rep = self._rep.get(rk)
        if rep is None:
            rep = (float(n[0]), float(n[1]), float(n[2]))
            self._rep[rk] = rep
        e1, e2 = plane_axes(rep)
        xy = [(p[0] * e1[0] + p[1] * e1[1] + p[2] * e1[2], p[0] * e2[0] + p[1] * e2[1] + p[2] * e2[2]) for p in pts]
        cx = sum(q[0] for q in xy) / len(xy)
        cy = sum(q[1] for q in xy) / len(xy)
        d = pts[0][0] * rep[0] + pts[0][1] * rep[1] + pts[0][2] * rep[2]
        key = (0, rk, int(round(d / 0.002)), int(math.floor(cx / self.cell)), int(math.floor(cy / self.cell)), sub)
        self.faces.setdefault(key, []).append(face)
        self.xy[face] = xy

    def add_xy(self, face, key, xy):
        self.faces.setdefault((1, key), []).append(face)
        self.xy[face] = [(float(q[0]), float(q[1])) for q in xy]

    def layout(self, margin=0.004, min_size=0.02):
        """Pack all islands into the unit square. Returns ({face: [(u, v)]}, info)."""
        rects = []
        for key in self.faces:
            fl = self.faces[key]
            xs = [q[0] for f in fl for q in self.xy[f]]
            ys = [q[1] for f in fl for q in self.xy[f]]
            x0, y0 = min(xs), min(ys)
            w, h = max(max(xs) - x0, min_size), max(max(ys) - y0, min_size)
            rot = h > w
            rects.append((key, x0, y0, h if rot else w, w if rot else h, rot))
        order = sorted(range(len(rects)), key=lambda i: (-rects[i][4], -rects[i][3], repr(rects[i][0])))
        place, side = pack([(rects[i][3], rects[i][4]) for i in order], margin)
        out = {}
        for slot, i in enumerate(order):
            key, x0, y0, w, h, rot = rects[i]
            px, py = place[slot]
            for f in self.faces[key]:
                uv = []
                for qx, qy in self.xy[f]:
                    lx, ly = qx - x0, qy - y0
                    if rot:
                        lx, ly = ly, lx
                    uv.append(((px + lx) / side, (py + ly) / side))
                out[f] = uv
        area = sum(r[3] * r[4] for r in rects)
        info = {"islands": len(rects), "side_m": round(side, 3), "fill": round(area / (side * side), 3) if side else 0.0,
                "margin_uv": margin, "texel_mm_at_1k": round(side / 1024 * 1000, 1), "texel_mm_at_2k": round(side / 2048 * 1000, 1)}
        return out, info


def pack(sizes, margin=0.004):
    """Shelf-pack rectangles [(w, h)] (meters, already sorted tallest first) into a square.
    Returns ([(x, y)], side). The gap between rectangles and to the border is margin * side."""
    if not sizes:
        return [], 1.0
    area = sum(w * h for w, h in sizes)
    side = max(math.sqrt(area) * 1.1, max(w for w, _ in sizes) * 1.02)
    for _ in range(200):
        gap = side * margin
        x = y = gap
        shelf = 0.0
        place = []
        ok = True
        for w, h in sizes:
            if w + 2 * gap > side:
                ok = False
                break
            if x + w + gap > side:
                x = gap
                y += shelf + gap
                shelf = 0.0
            if y + h + gap > side:
                ok = False
                break
            place.append((x, y))
            x += w + gap
            shelf = max(shelf, h)
        if ok:
            return place, side
        side *= 1.03
    raise RuntimeError("lightmap packing did not converge")


# ---------------------------------------------------------------------------------- Blender mesh objects
def _layer(me, name):
    lay = me.uv_layers.get(name)
    if lay is None:
        lay = me.uv_layers.new(name=name)
    if lay is None:
        raise RuntimeError("could not create UV layer %r (a mesh holds at most 8)" % name)
    return lay


def ensure_layers(obj):
    """Make sure the mesh has UV0 "UVMap" first and UV1 "Lightmap" second, with UVMap active for rendering."""
    me = obj.data
    a = _layer(me, UV0)
    _layer(me, UV1)
    names = [l.name for l in me.uv_layers]
    if names[:2] != [UV0, UV1]:
        raise RuntimeError("%s: UV layers must start with %s, %s (found %s); the glTF exporter writes them in this "
                           "order as TEXCOORD_0 and TEXCOORD_1" % (obj.name, UV0, UV1, names))
    me.uv_layers.active = me.uv_layers[UV0]
    me.uv_layers[UV0].active_render = True
    return a


def world_box(obj, tex_scale=None, default=(1.0, 1.0), layer=UV0, angle=0.0):
    """Write world-scale box UVs into `layer` of a mesh object (object space, apply scale first).

    tex_scale: {material name: (width_m, height_m)} real size of that material's texture; `default` for the rest.
    angle: rotate the projection about Z (radians) so it follows a building's walls: pass Frame.theta for a mesh
    that sits in the world frame.
    """
    me = obj.data
    tex_scale = tex_scale or {}
    nl, npoly = len(me.loops), len(me.polygons)
    if nl == 0:
        return
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    lv = np.empty(nl, dtype=np.int32)
    me.loops.foreach_get("vertex_index", lv)
    pn = np.empty(npoly * 3, dtype=np.float64)
    me.polygons.foreach_get("normal", pn)
    pn = pn.reshape(-1, 3)
    tot = np.empty(npoly, dtype=np.int32)
    me.polygons.foreach_get("loop_total", tot)
    start = np.empty(npoly, dtype=np.int32)
    me.polygons.foreach_get("loop_start", start)
    mi = np.empty(npoly, dtype=np.int32)
    me.polygons.foreach_get("material_index", mi)
    lp = np.empty(nl, dtype=np.int64)          # polygon of each loop
    for p in range(npoly):
        lp[start[p]:start[p] + tot[p]] = p
    c, s = math.cos(angle), math.sin(angle)
    p = co[lv]
    x = p[:, 0] * c + p[:, 1] * s
    y = -p[:, 0] * s + p[:, 1] * c
    z = p[:, 2]
    nx = (pn[:, 0] * c + pn[:, 1] * s)[lp]
    ny = (-pn[:, 0] * s + pn[:, 1] * c)[lp]
    nz = pn[lp, 2]
    names = [m.name if m is not None else "" for m in me.materials] or [""]
    su = np.array([tex_scale.get(n, default)[0] for n in names], dtype=np.float64)[np.clip(mi, 0, len(names) - 1)][lp]
    sv = np.array([tex_scale.get(n, default)[1] for n in names], dtype=np.float64)[np.clip(mi, 0, len(names) - 1)][lp]
    top = np.abs(nz) > 0.7
    ew = ~top & (np.abs(nx) >= np.abs(ny))
    u = np.where(top, x, np.where(ew, np.where(nx > 0, y, -y), np.where(ny > 0, -x, x)))
    v = np.where(top, y, z)
    uv = np.empty(nl * 2, dtype=np.float32)
    uv[0::2] = u / su
    uv[1::2] = v / sv
    _layer(me, layer).data.foreach_set("uv", uv)
    me.update()


def lightmap(obj, layer=UV1, margin=0.004, method="planar", cell=6.0):
    """Write a lightmap layout into `layer` of a mesh object. Returns an info dict.

    method "planar": flat faces in one plane share an island; exact and seam-free for buildings.
    method "smart":  Blender's Smart UV Project, for curved shapes (statues, domes) where every face is its own plane.
    """
    me = obj.data
    lay = _layer(me, layer)
    if method == "smart":
        return _smart(obj, lay, margin)
    if method != "planar":
        raise ValueError("method must be 'planar' or 'smart'")
    isl = Islands(cell)
    verts = [tuple(v.co) for v in me.vertices]
    for poly in me.polygons:
        isl.add(poly.index, [verts[i] for i in poly.vertices], tuple(poly.normal))
    uvs, info = isl.layout(margin)
    flat = np.empty(len(me.loops) * 2, dtype=np.float32)
    for poly in me.polygons:
        k = poly.loop_start * 2
        for (a, b) in uvs[poly.index]:
            flat[k] = a
            flat[k + 1] = b
            k += 2
    lay.data.foreach_set("uv", flat)
    me.update()
    return info


def _smart(obj, lay, margin):
    import bpy

    me = obj.data
    before = me.uv_layers.active.name if me.uv_layers.active is not None else None   # names: references die in edit mode
    me.uv_layers.active = lay
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.mesh.select_all(action="SELECT")
        want = dict(angle_limit=math.radians(66.0), island_margin=margin, area_weight=0.0, correct_aspect=True,
                    scale_to_bounds=False)
        known = {p.identifier for p in bpy.ops.uv.smart_project.get_rna_type().properties}
        bpy.ops.uv.smart_project(**{k: v for k, v in want.items() if k in known})
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
        if before is not None:
            me.uv_layers.active = me.uv_layers[before]
    return {"method": "smart", "margin_uv": margin}


def uv_range(obj, layer):
    """(min_u, min_v, max_u, max_v) of a UV layer."""
    me = obj.data
    a = np.empty(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers[layer].data.foreach_get("uv", a)
    return float(a[0::2].min()), float(a[1::2].min()), float(a[0::2].max()), float(a[1::2].max())
