"""Modeling and baking kit for the shared detail sheets.

A sheet is flat, S x S meters (or S x V: the picture stays square), seen from straight above by an orthographic camera (x = U, y = V, z = out of the
wall). `Source` collects real geometry; `render()` lets Cycles measure it: rounded-edge normals, ambient shade, worn edges,
height, colour, roughness and metal. Tiling sheets are surrounded by eight copies of themselves, so nothing shows at the seam.
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
from lib import gpu, paths, scene  # noqa: E402


def lin(c):
    if isinstance(c, str):
        c = [int(c[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


# ------------------------------------------------------------------------------------------------- periodic noise (numpy)
def noise(n, rng, px, aniso=1.0):
    """Repeating smooth noise, mean 0, deviation 1. px: feature size in pixels, aniso > 1 stretches it along V."""
    spec = np.fft.rfft2(rng.standard_normal((n, n)))
    fy, fx = np.fft.fftfreq(n)[:, None] * px * aniso, np.fft.rfftfreq(n)[None, :] * px
    out = np.fft.irfft2(spec * np.exp(-2.0 * (fx * fx + fy * fy)), s=(n, n))
    out -= out.mean()
    return out / (out.std() + 1e-12)


def fractal(n, rng, px, octaves=4, gain=0.55, aniso=1.0):
    out, a = np.zeros((n, n)), 1.0
    for _ in range(octaves):
        out += a * noise(n, rng, px, aniso)
        px, a = px * 0.5, a * gain
    return out / out.std()


def blur(a, px, aniso=1.0):
    n = a.shape[0]
    fy, fx = np.fft.fftfreq(n)[:, None] * px * aniso, np.fft.rfftfreq(n)[None, :] * px
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2.0 * math.pi ** 2 * (fx * fx + fy * fy)), s=(n, n))


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def slope(h, px, py=None):
    """Slopes along U and V (V up) of a repeating height field in meters. Row 0 is the TOP of the picture."""
    return (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px), (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / (2 * (py or px))


# ------------------------------------------------------------------------------------------------------- real geometry
class Source:
    def __init__(self, size, tiles=True, bevel=0.0015, ao=0.06, high=None):
        self.V = high or size           # meters along V
        self.S, self.tiles, self.bevel, self.ao = size, tiles, bevel, ao
        self.parts = {}                 # (bevel width, smooth) -> verts, faces, colours, properties
        self.rng = np.random.default_rng(7)

    def add(self, verts, faces, col, rough=0.6, metal=0.0, bevel=None, smooth=False, ident=None):
        b = self.bevel if bevel is None else bevel
        p = self.parts.setdefault((b, smooth), ([], [], [], []))
        o = len(p[0])
        p[0].extend(verts)
        c = (*lin(col), 1.0)
        q = (rough, metal, self.rng.random() if ident is None else ident, 1.0)
        for f in faces:
            p[1].append([o + i for i in f])
            p[2].append(c)
            p[3].append(q)

    def box(self, x0, x1, y0, y1, z0, z1, col, rough=0.6, metal=0.0, bevel=None, turn=0.0, tilt=(0.0, 0.0), rag=0.0):
        """turn: degrees in the plane, tilt: slope of its face along x and y, rag: random shift of its corners."""
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        v = []
        for z in (z0, z1):
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                dx, dy = x - cx, y - cy
                if rag:
                    dx, dy = dx + self.rng.normal(0, rag), dy + self.rng.normal(0, rag)
                v.append((cx + dx * c - dy * s, cy + dx * s + dy * c, z + (dx * tilt[0] + dy * tilt[1] if z == z1 else 0)))
        self.add(v, [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], col, rough, metal, bevel)

    def frame(self, x0, x1, y0, y1, w, z0, z1, col, rough=0.6, metal=0.0, bevel=None):
        """Four mitred bars round a rectangle, w wide, inside it."""
        for a, b, c, d in ((x0, x1, y0, y0 + w), (x0, x1, y1 - w, y1), (x0, x0 + w, y0 + w, y1 - w), (x1 - w, x1, y0 + w, y1 - w)):
            self.box(a, b, c, d, z0, z1, col, rough, metal, bevel)

    def disc(self, x, y, r, z0, z1, col, rough=0.5, metal=0.0, bevel=None, n=24, r1=None):
        r1 = r if r1 is None else r1
        ring = lambda q, z: [(x + q * math.cos(2 * math.pi * i / n), y + q * math.sin(2 * math.pi * i / n), z) for i in range(n)]
        self.add(ring(r, z0) + ring(r1, z1), [tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], col, rough, metal, bevel)

    def screw(self, x, y, z, r=0.004, col="#b8babb"):
        self.disc(x, y, r, z - 0.001, z + r * 0.45, col, 0.35, 0.9, bevel=r * 0.2, n=16, r1=r * 0.8)
        a = self.rng.uniform(0, 180)
        self.box(x - r * 0.62, x + r * 0.62, y - r * 0.13, y + r * 0.13, z, z + r * 0.46, "#26282a", 0.8, 0.0, bevel=0, turn=a)

    def tube(self, p, q, r, col, rough=0.35, metal=0.8, n=24, r1=None):
        """Round bar between two points."""
        p, q = np.array(p, float), np.array(q, float)
        ax = (q - p) / np.linalg.norm(q - p)
        a = np.cross(ax, (0, 0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0, 0))
        a /= np.linalg.norm(a)
        b = np.cross(ax, a)
        r1 = r if r1 is None else r1
        v = [tuple(c + (a * math.cos(2 * math.pi * i / n) + b * math.sin(2 * math.pi * i / n)) * k) for c, k in ((p, r), (q, r1)) for i in range(n)]
        self.add(v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], col, rough, metal, 0, True, 0.5)
        self.add(v, [tuple(range(n))[::-1], tuple(range(n, 2 * n))], col, rough, metal, 0, False, 0.5)

    def profile(self, pts, x0, x1, col, rough=0.5, metal=0.0, y=0.0, smooth=False, bevel=None, along="x"):
        """An open line (y, z) drawn along x (or, along="y", a line (x, z) drawn along y)."""
        put = (lambda t, k, z: (t, y + k, z)) if along == "x" else (lambda t, k, z: (y + k, t, z))
        n = len(pts)
        v = [put(x0, *p) for p in pts] + [put(x1, *p) for p in pts]
        f = [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)]
        if along == "y":
            f = [q[::-1] for q in f]
        self.add(v, f, col, rough, metal, bevel, smooth)

    def plate(self, z, col, rough=0.8, metal=0.0, x0=0.0, x1=None, y0=0.0, y1=None):
        x1, y1 = self.S if x1 is None else x1, self.V if y1 is None else y1
        self.add([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], col, rough, metal, 0, False, 0.5)

    def field(self, h, col, rough):
        """The whole sheet as one fine surface: height in meters, colour (n, n, 3 sRGB) and roughness (n, n). Row 0 = top."""
        self.surface = (h, col, rough)

    def _surface(self, mat):
        h, col, rough = self.surface
        n = h.shape[0]
        i = np.arange(n + 1)
        hh = np.pad(h, ((0, 1), (0, 1)), mode="wrap")[::-1]
        # vertex (row j from the bottom, column i): sample at the pixel's corner is close enough at this density
        xx, yy = np.meshgrid(i * self.S / n, i * self.V / n)
        co = np.stack([xx, yy, hh], -1).reshape(-1, 3).astype(np.float32)
        a = (np.arange(n)[:, None] * (n + 1) + np.arange(n)[None, :]).ravel()
        quads = np.stack([a, a + 1, a + n + 2, a + n + 1], 1).astype(np.int32)
        me = bpy.data.meshes.new("field")
        me.vertices.add(len(co))
        me.vertices.foreach_set("co", co.ravel())
        me.loops.add(quads.size)
        me.loops.foreach_set("vertex_index", quads.ravel())
        me.polygons.add(len(quads))
        me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(quads), 4, np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(quads), bool))
        me.update(calc_edges=True)
        pad = lambda q: np.pad(q, ((0, 1), (0, 1)) + ((0, 0),) * (q.ndim - 2), mode="wrap")[::-1]
        c4 = np.ones((n + 1, n + 1, 4), np.float32)
        c4[..., :3] = lin(pad(col))
        p4 = np.ones((n + 1, n + 1, 4), np.float32)
        p4[..., 0], p4[..., 1], p4[..., 2] = pad(rough), 0, 0.5
        for name, q in (("col", c4), ("prop", p4)):
            me.color_attributes.new(name, "FLOAT_COLOR", "POINT").data.foreach_set("color", q.ravel())
        me.materials.append(mat)
        return me

    def meshes(self, mat):
        out = []
        for (bevel, smooth), (v, f, c, q) in sorted(self.parts.items()):
            me = bpy.data.meshes.new("part")
            me.from_pydata(v, [], f)
            me.update()
            n = [len(x) for x in f]
            for name, val in (("col", c), ("prop", q)):
                me.color_attributes.new(name, "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.repeat(np.array(val, np.float32), n, 0).ravel())
            me.materials.append(mat)
            me.polygons.foreach_set("use_smooth", np.full(len(f), smooth))
            out.append((me, bevel))
        if hasattr(self, "surface"):
            out.append((self._surface(mat), 0))
        return out


# ---------------------------------------------------------------------------------------------------------- measuring
def render(src, n, use_gpu, samples, name):
    """-> dict of (n, n[, 3]) arrays, row 0 on top: normal, ao, edge, height, col, rough, metal, ident."""
    scene.reset()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    if use_gpu:
        gpu.enable_optix(s)
    s.cycles.samples, s.cycles.use_denoising, s.cycles.use_adaptive_sampling = samples, False, False
    s.cycles.max_bounces, s.cycles.pixel_filter_type, s.cycles.filter_width = 0, "BLACKMAN_HARRIS", 1.2
    s.render.resolution_x = s.render.resolution_y = n
    s.render.pixel_aspect_x, s.render.pixel_aspect_y = max(1.0, src.S / src.V), max(1.0, src.V / src.S)
    s.view_settings.view_transform = "Raw"
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = "OPEN_EXR", "RGB", "32"

    mat = bpy.data.materials.new("measure")
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    em, out = N("ShaderNodeEmission"), N("ShaderNodeOutputMaterial")
    L(em.outputs[0], out.inputs[0])

    def math_(op, a, b=None, c=None):
        m = N("ShaderNodeMath")
        m.operation = op
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                m.inputs[i].default_value = x
            else:
                L(x, m.inputs[i])
        return m.outputs[0]

    def vec(op, a, b):
        m = N("ShaderNodeVectorMath")
        m.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, tuple):
                m.inputs[i].default_value = x
            else:
                L(x, m.inputs[i])
        return m
    geo = N("ShaderNodeNewGeometry")
    soft = N("ShaderNodeBevel")
    soft.samples = 8
    soft.inputs["Radius"].default_value = max(src.bevel, 0.0006)
    shown = vec("ADD", vec("MULTIPLY", soft.outputs[0], (0.5, 0.5, 0.5)).outputs[0], (0.5, 0.5, 0.5)).outputs[0]
    wide = N("ShaderNodeBevel")
    wide.samples = 8
    wide.inputs["Radius"].default_value = max(src.bevel * 3, 0.003)
    ao = N("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = src.ao
    # Worn edges: where a short look INTO the material soon comes out again.
    thin = N("ShaderNodeAmbientOcclusion")
    thin.samples, thin.inside = 8, True
    thin.inputs["Distance"].default_value = max(src.bevel * 4, 0.006)
    sep = N("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sep.inputs[0])
    com = N("ShaderNodeCombineXYZ")
    L(ao.outputs["AO"], com.inputs[0])
    L(math_("SUBTRACT", 1.0, thin.outputs["AO"]), com.inputs[1])
    L(math_("ADD", math_("MULTIPLY", sep.outputs[2], 5.0), 0.5), com.inputs[2])
    col, prop = N("ShaderNodeVertexColor"), N("ShaderNodeVertexColor")
    col.layer_name, prop.layer_name = "col", "prop"

    objs = []
    for me, bevel in src.meshes(mat):
        o = bpy.data.objects.new("src", me)
        s.collection.objects.link(o)
        if bevel:
            m = o.modifiers.new("bevel", "BEVEL")
            m.width, m.segments, m.limit_method, m.angle_limit, m.use_clamp_overlap = bevel, 3, "ANGLE", math.radians(40), True
            m.harden_normals = False
        objs.append(o)
    if src.tiles:
        deps = bpy.context.evaluated_depsgraph_get()
        for o in list(objs):
            me = bpy.data.meshes.new_from_object(o.evaluated_get(deps)) if o.modifiers else o.data
            o.modifiers.clear()
            o.data = me
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    if i or j:
                        q = bpy.data.objects.new("copy", me)
                        q.location = (i * src.S, j * src.V, 0)
                        s.collection.objects.link(q)
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.ortho_scale, cam.clip_end = "ORTHO", max(src.S, src.V), 10
    co = bpy.data.objects.new("cam", cam)
    co.location = (src.S / 2, src.V / 2, 5)
    s.collection.objects.link(co)
    s.camera = co
    folder = paths.scratch("detail", "exr")
    os.makedirs(folder, exist_ok=True)
    got = {}
    for key, socket in (("normal", shown), ("mask", com.outputs[0]), ("col", col.outputs["Color"]), ("prop", prop.outputs["Color"])):
        for link in list(em.inputs["Color"].links):
            t.links.remove(link)
        L(socket, em.inputs["Color"])
        s.cycles.samples = samples if key in ("normal", "mask") else max(32, samples // 4)
        s.render.filepath = os.path.join(folder, "%s_%s.exr" % (name, key))
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(s.render.filepath)
        im.colorspace_settings.name = "Non-Color"
        px = np.empty(n * n * im.channels, np.float32)
        im.pixels.foreach_get(px)
        got[key] = px.reshape(n, n, im.channels)[::-1, :, :3].astype(np.float64)
        bpy.data.images.remove(im)
        os.remove(s.render.filepath)
    nn = got["normal"] * 2 - 1
    return dict(normal=nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-6), ao=got["mask"][..., 0], edge=got["mask"][..., 1],
                height=(got["mask"][..., 2] - 0.5) / 5.0, col=got["col"], rough=got["prop"][..., 0], metal=got["prop"][..., 1], ident=got["prop"][..., 2])
