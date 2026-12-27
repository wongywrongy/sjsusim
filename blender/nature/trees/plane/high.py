"""A full-detail tree in Blender, and flat pictures of it: every leaf is a bent mesh, every twig a tube.

Pictures hold data, never light: color, facing, how deep a spot sits between leaves (shade), how much light gets through
(1 leaf, 2 leaves, ...), distance. Cycles draws them as plain emission, so the live sun of the game can do the lighting.
"""
import atexit
import shutil
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from treegen.core import UP, srgb_to_linear, unit  # noqa: E402
from treegen.images import bleed, read_rgba  # noqa: E402
from treegen.mesh import Mesh, frames  # noqa: E402

SOURCES = HERE.parent / "sources" / "leaves"
TMP = Path(tempfile.mkdtemp(prefix="plane_"))
atexit.register(shutil.rmtree, TMP, ignore_errors=True)


def start(samples=48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    import os
    prefs = bpy.context.preferences.addons["cycles"].preferences
    wanted = os.environ.get("SJSU_GPU_NAME", "RTX 4090")
    gpu = False
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        hit = [d for d in prefs.devices if d.type == kind and wanted in d.name]
        if hit:
            for d in prefs.devices:
                d.use = d in hit
            gpu = True
            break
    s.cycles.device = "GPU" if gpu and "--cpu" not in sys.argv else "CPU"
    print("[plane] render on", s.cycles.device, flush=True)
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = False
    s.cycles.use_denoising = False
    s.cycles.transparent_max_bounces = 48
    s.cycles.max_bounces = 4
    s.cycles.seed = 1
    s.cycles.pixel_filter_type = "BOX" if hasattr(s.cycles, "pixel_filter_type") else s.cycles.pixel_filter_type
    s.render.film_transparent = True
    s.view_settings.view_transform = "Raw"
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.image_settings.color_depth = "16"
    s.render.image_settings.color_mode = "RGBA"
    s.render.use_persistent_data = True
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    return s


def leaf_atlas(files):
    """The leaves side by side in one image: brightness relative to the leaf's own mean (veins, spots), and coverage."""
    size = 512
    count = len(files)
    out = np.zeros((size, size * count, 4), np.float32)
    shape = []
    for i, name in enumerate(files):
        im = read_rgba(SOURCES / f"{name}.png").astype(np.float64)
        rgb, a = srgb_to_linear(im[..., :3]), im[..., 3]
        h, w = a.shape
        rel = rgb / np.average(rgb.reshape(-1, 3), 0, a.ravel() + 1e-6)
        rel = 0.65 * rel + 0.35 * rel.mean(-1, keepdims=True)
        sq = np.zeros((256, 256, 4))
        x = (256 - w) // 2
        sq[:h, x:x + w] = np.dstack([rel, a])
        sq[..., :3] = np.where(sq[..., 3:] > 0.02, sq[..., :3], 0)
        sq[..., :3] = bleed(sq[..., :3], sq[..., 3])
        big = np.repeat(np.repeat(sq, 2, 0), 2, 1)   # smoothed by the texture lookup below
        out[:, i * size:(i + 1) * size] = big
        row = a[-12:].sum(0)                          # where the stalk leaves the picture
        shape.append((w / h, x / 256 + (np.average(np.arange(w), weights=row + 1e-6) / 256)))
    img = bpy.data.images.new("leaves", size * count, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(out[::-1].ravel())
    img.update()
    return img, shape


def leaf_mesh(L, shape, grid=6):
    """Bent leaves as arrays: pos, uv, leaf number per vertex, triangles, normal. L: see grow.leaves_of_*."""
    n = len(L["foot"])
    g = np.linspace(0, 1, grid + 1)
    u, v = np.meshgrid(g, g)
    u, v = u.ravel(), v.ravel()
    q = len(u)
    stalk = np.array([s[1] for s in shape])[L["picture"]]
    aspect = np.array([s[0] for s in shape])[L["picture"]]
    height = L["width"] / np.minimum(aspect, 1.0)
    x = (u[None] - stalk[:, None]) * height[:, None]
    y = (v[None] - 0.01) * height[:, None]
    curl = L["curl"][:, None]
    r = np.abs(x) / height[:, None]
    # folded up along the middle vein, tip and lobes hanging, every leaf a little different
    z = height[:, None] * ((0.30 + 0.35 * curl) * r - (0.55 + 0.7 * curl) * r**2 - (0.16 + 0.34 * curl) * v[None] ** 2 + 0.035 * np.sin(v[None] * 9 + curl * 20) * np.sign(x))
    P = np.stack([x, y, z], 2)
    P = np.einsum("nij,nqj->nqi", L["frame"], P) + L["foot"][:, None]
    uv = np.stack([(u[None] + L["picture"][:, None]) / len(shape), np.broadcast_to(v, (n, q))], 2)
    k = grid + 1
    i, j = np.meshgrid(np.arange(grid), np.arange(grid))
    a = (j * k + i).ravel()
    t = np.concatenate([np.stack([a, a + 1, a + k + 1], 1), np.stack([a, a + k + 1, a + k], 1)])
    T = (np.arange(n)[:, None, None] * q + t[None]).reshape(-1, 3)
    G = P.reshape(n, k, k, 3)
    du, dv = np.gradient(G, axis=2), np.gradient(G, axis=1)
    N = unit(np.cross(du, dv)).reshape(-1, 3)
    return dict(pos=P.reshape(-1, 3), uv=uv.reshape(-1, 2), leaf=np.repeat(np.arange(n), q), tri=T, nrm=N)


def leaf_colors(L, leaf):
    """leaf: green, turned yellow, turned brown, sRGB."""
    green, yellow, brown = [srgb_to_linear(np.array(leaf[k]) / 255) for k in ("green", "yellow", "brown")]
    h = L["hue"][:, None]
    c = green + (yellow - green) * np.clip(h, 0, 1) + (brown - yellow) * np.clip(h - 1, 0, 1)
    return c * L["light"][:, None]


def stem_mesh(lines, sides=6):
    """lines: (points, radius at foot, radius at tip) or (points, radii)."""
    P, N, T, R = [], [], [], []
    c = 0
    for ln in lines:
        pts = np.asarray(ln[0], float)
        rad = np.asarray(ln[1]) if len(ln) == 2 else np.linspace(ln[1], ln[2], len(pts))
        d, s, b = frames(pts)
        th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        around = np.cos(th)[None, :, None] * s[:, None] + np.sin(th)[None, :, None] * b[:, None]
        P.append((pts[:, None] + around * rad[:, None, None]).reshape(-1, 3))
        N.append(around.reshape(-1, 3))
        k = len(pts)
        i, j = np.meshgrid(np.arange(k - 1), np.arange(sides), indexing="ij")
        a, e = (i * sides + j).ravel(), (i * sides + (j + 1) % sides).ravel()
        T.append(np.concatenate([np.stack([a, e, e + sides], 1), np.stack([a, e + sides, a + sides], 1)]) + c)
        R.append(np.repeat(rad, sides))
        c += k * sides
    return dict(pos=np.concatenate(P), nrm=np.concatenate(N), tri=np.concatenate(T), rad=np.concatenate(R))


def add_object(name, m, material, attributes):
    """attributes: name -> (n, 3) or (n, 4) floats per vertex."""
    me = bpy.data.meshes.new(name)
    nv, nt = len(m["pos"]), len(m["tri"])
    me.vertices.add(nv)
    me.vertices.foreach_set("co", m["pos"].astype(np.float32).ravel())
    me.loops.add(nt * 3)
    me.loops.foreach_set("vertex_index", m["tri"].astype(np.int32).ravel())
    me.polygons.add(nt)
    me.polygons.foreach_set("loop_start", np.arange(nt, dtype=np.int32) * 3)
    me.polygons.foreach_set("use_smooth", np.ones(nt, bool))
    if "uv" in m:
        me.uv_layers.new(name="uv").data.foreach_set("uv", m["uv"][m["tri"].ravel()].astype(np.float32).ravel())
    for k, v in attributes.items():
        v = np.asarray(v, np.float32)
        if v.shape[1] == 3:
            v = np.hstack([v, np.ones((len(v), 1), np.float32)])
        me.attributes.new(k, "FLOAT_COLOR", "POINT").data.foreach_set("color", v.ravel())
    me.update()
    me.validate()
    o = bpy.data.objects.new(name, me)
    me.materials.append(material)
    bpy.context.scene.collection.objects.link(o)
    return o


def materials(atlas):
    out = {}
    for name in ("leaf", "wood"):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        out[name] = m
    out["leaf"]["atlas"] = atlas.name
    return out


def set_pass(mats, what, axes, ao=0.25, depth=(0.0, 1.0)):
    """what: color, normal, shade, through, depth, vis, snormal (normals of the attribute "snrm")."""
    scene = bpy.context.scene
    bg = scene.world.node_tree.nodes.get("Background") or scene.world.node_tree.nodes.new("ShaderNodeBackground")
    white = 1.0 if what == "through" else 0.0
    bg.inputs[0].default_value = (white, white, white, 1)
    scene.render.film_transparent = what != "through"
    for name in ("leaf", "wood"):
        t = mats[name].node_tree
        t.nodes.clear()
        new, link = t.nodes.new, t.links.new
        out = new("ShaderNodeOutputMaterial")
        em = new("ShaderNodeEmission")

        def attribute(k):
            a = new("ShaderNodeAttribute")
            a.attribute_name = k
            return a

        def project(vector):
            """A direction in the picture's own axes, 0..1."""
            c = new("ShaderNodeCombineXYZ")
            for i in range(3):
                d = new("ShaderNodeVectorMath")
                d.operation = "DOT_PRODUCT"
                link(vector, d.inputs[0])
                d.inputs[1].default_value = tuple(axes[i])
                h = new("ShaderNodeMath")
                h.operation = "MULTIPLY_ADD"
                link(d.outputs["Value"], h.inputs[0])
                h.inputs[1].default_value = h.inputs[2].default_value = 0.5
                link(h.outputs[0], c.inputs[i])
            return c.outputs[0]

        tex = None
        if name == "leaf":
            tex = new("ShaderNodeTexImage")
            tex.image = bpy.data.images[mats["leaf"]["atlas"]]
            tex.interpolation = "Cubic"
            tex.extension = "CLIP"
        geo = new("ShaderNodeNewGeometry")
        if what == "color":
            a = attribute("albedo")
            if tex:
                mul = new("ShaderNodeVectorMath")
                mul.operation = "MULTIPLY"
                link(tex.outputs["Color"], mul.inputs[0])
                link(a.outputs["Color"], mul.inputs[1])
                mix = new("ShaderNodeMix")     # the underside of a leaf is paler
                mix.data_type = "VECTOR"
                link(geo.outputs["Backfacing"], mix.inputs["Factor"])
                pale = new("ShaderNodeVectorMath")
                pale.operation = "MULTIPLY"
                link(mul.outputs[0], pale.inputs[0])
                pale.inputs[1].default_value = (1.28, 1.22, 1.55) if mats["leaf"].get("pale", 1) else (1, 1, 1)
                vec = [i for i in mix.inputs if i.type == "VECTOR" and i.name in ("A", "B")]
                link(mul.outputs[0], vec[0])
                link(pale.outputs[0], vec[1])
                link([o for o in mix.outputs if o.type == "VECTOR"][0], em.inputs[0])
            else:
                link(a.outputs["Color"], em.inputs[0])
        elif what == "normal":
            link(project(geo.outputs["Normal"]), em.inputs[0])
        elif what == "snormal":
            link(project(attribute("snrm").outputs["Vector"]), em.inputs[0])
        elif what == "vis":
            link(attribute("vis").outputs["Color"], em.inputs[0])
        elif what == "shade":
            n = new("ShaderNodeAmbientOcclusion")
            n.samples = 8
            n.inputs["Distance"].default_value = ao
            link(n.outputs["AO"], em.inputs[0])
        elif what == "depth":
            d = new("ShaderNodeVectorMath")
            d.operation = "DOT_PRODUCT"
            link(geo.outputs["Position"], d.inputs[0])
            d.inputs[1].default_value = tuple(axes[2])
            r = new("ShaderNodeMapRange")
            link(d.outputs["Value"], r.inputs[0])
            r.inputs[1].default_value, r.inputs[2].default_value = depth
            link(r.outputs[0], em.inputs[0])
        solid = em.outputs[0]
        if what == "through":
            tr = new("ShaderNodeBsdfTransparent")
            k = 0.5 if name == "leaf" else 0.0
            tr.inputs[0].default_value = (k, k, k, 1)
            solid = tr.outputs[0]
        if tex:
            clear = new("ShaderNodeBsdfTransparent")
            mix = new("ShaderNodeMixShader")
            cut = new("ShaderNodeMath")
            cut.operation = "GREATER_THAN"
            cut.inputs[1].default_value = 0.5
            link(tex.outputs["Alpha"], cut.inputs[0])
            link(cut.outputs[0], mix.inputs[0])
            link(clear.outputs[0], mix.inputs[1])
            link(solid, mix.inputs[2])
            solid = mix.outputs[0]
        link(solid, out.inputs[0])


def aim(axes, window, far=60.0):
    """An orthographic camera that sees the window (x0, y0, x1, y1), measured along axes right and up from the origin."""
    from mathutils import Matrix
    scene = bpy.context.scene
    if scene.camera is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        cam.data.type = "ORTHO"
        scene.collection.objects.link(cam)
        scene.camera = cam
    cam = scene.camera
    right, up, toward = [np.asarray(a, float) for a in axes]
    x0, y0, x1, y1 = window
    at = right * (x0 + x1) / 2 + up * (y0 + y1) / 2 + toward * far
    cam.matrix_world = Matrix([[right[i], up[i], toward[i], at[i]] for i in range(3)] + [[0, 0, 0, 1]])
    cam.data.ortho_scale = max(x1 - x0, y1 - y0)
    cam.data.clip_end = far * 2.2
    return (x1 - x0, y1 - y0)


def shoot(width, height, window):
    """Renders width x height pixels, whatever shape one pixel has. Returns premultiplied RGBA, top row first."""
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, height, 100
    px, py = (window[2] - window[0]) / width, (window[3] - window[1]) / height
    s.render.pixel_aspect_x, s.render.pixel_aspect_y = (px / py, 1.0) if px >= py else (1.0, py / px)
    # the scale is measured along the longer side of the picture, in units of the finer pixel
    s.camera.data.sensor_fit = "HORIZONTAL"
    s.camera.data.ortho_scale = window[2] - window[0]
    path = TMP / "shot.exr"
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    a = np.empty(width * height * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(height, width, 4)[::-1].copy()


def clear_objects():
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            me = o.data
            bpy.data.objects.remove(o)
            bpy.data.meshes.remove(me)
