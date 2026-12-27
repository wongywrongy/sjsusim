"""Early look at the bare surfaces: zebra stripes and clay, Cycles on the second machine.

    node tools/blender.mjs --gpu blender/cars/look.py -- crossover          the surface
    node tools/blender.mjs --gpu blender/cars/look.py -- crossover cuts     where the lines run: every cut area in a flat color
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from lib import gpu, paths, render, scene  # noqa: E402
import fleet  # noqa: E402
from surface import even  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CAR = fleet.load(ARGS[0]) if ARGS and ARGS[0].isidentifier() else None        # show.py only borrows zebra()
L = CAR.L if CAR else 4.31


def put(name, p, n, mat):
    """A grid of half the car, with its mirror half, as a Blender object: x left, front toward -y."""
    r, c = p.shape[:2]
    i = np.arange(r * c).reshape(r, c)
    f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    v = np.stack([p[..., 1], p[..., 0] - L / 2, p[..., 2]], -1).reshape(-1, 3)
    m = np.stack([n[..., 1], n[..., 0], n[..., 2]], -1).reshape(-1, 3)
    k = len(v)
    V, M = np.concatenate([v, v * [-1, 1, 1]]), np.concatenate([m, m * [-1, 1, 1]])
    F = np.concatenate([f, f[:, ::-1] + k])
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(M.tolist())
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def zebra():
    m = bpy.data.materials.new("zebra")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N = t.nodes.new
    co, sep, at, mul, fr, gt, em, out = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeEmission"), N("ShaderNodeOutputMaterial")
    at.operation, mul.operation, fr.operation, gt.operation = "ARCTAN2", "MULTIPLY", "FRACT", "GREATER_THAN"
    mul.inputs[1].default_value, gt.inputs[1].default_value = 22 / (2 * math.pi), 0.5
    k = t.links.new
    k(co.outputs["Reflection"], sep.inputs[0]); k(sep.outputs["Z"], at.inputs[0]); k(sep.outputs["X"], at.inputs[1])
    k(at.outputs[0], mul.inputs[0]); k(mul.outputs[0], fr.inputs[0]); k(fr.outputs[0], gt.inputs[0]); k(gt.outputs[0], em.inputs[0]); k(em.outputs[0], out.inputs[0])
    return m


def clay():
    m = bpy.data.materials.new("clay")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.32, 0.02, 0.025, 1)
    b.inputs["Roughness"].default_value = 0.32
    b.inputs["Coat Weight"].default_value = 1
    b.inputs["Coat Roughness"].default_value = 0.02
    return m


def wheel(x, y, r, w):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=w, vertices=96, location=(x, y, r), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    m = bpy.data.materials.get("rubber") or bpy.data.materials.new("rubber")
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
    o.data.materials.append(m)


def shots(names, mat, objs, tag, size=(1100, 620), samples=48):
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(mat)
    out = []
    for n, (az, dist, h, lens, at) in names.items():
        a = math.radians(az)
        cam = render.camera(tag + n, (math.sin(a) * dist, -math.cos(a) * dist, h), at, lens=lens)
        f = paths.scratch("cars", "%s_%s.png" % (tag, n))
        s = bpy.context.scene
        s.camera = cam
        s.render.resolution_x, s.render.resolution_y = size
        s.render.filepath = f
        s.cycles.samples = samples
        s.cycles.use_denoising = "zebra" not in tag
        s.view_settings.view_transform = "Standard" if "zebra" in tag else "AgX"
        s.view_settings.exposure = 0 if "zebra" in tag else -3.0
        bpy.ops.render.render(write_still=True)
        out.append(f)
    return out


VIEWS = {"front34": (40, 6.6, 1.55, 50, (0, 0, 0.55)), "side": (90, 8.2, 1.05, 60, (0, 0, 0.62)), "rear34": (142, 6.6, 1.6, 50, (0, 0, 0.6)), "front": (2, 7, 1.0, 62, (0, 0, 0.6)), "rear": (178, 7, 1.1, 62, (0, 0, 0.6)), "top": (62, 5.6, 4.6, 45, (0, 0, 0.5))}
COLORS = {"gap": "#050505", "glass": "#274b70", "frit": "#101820", "pillar": "#3a3f45", "seal": "#ff00ff", "head": "#ffffff", "tail": "#ff1010", "hood": "#4f9d4f", "fender": "#c9a227", "door": "#5b8def", "rdoor": "#93b6f5", "quarter": "#d98f3a", "trunk": "#7fd07f",
          "bumper_front": "#b06bd6", "bumper_rear": "#8a4bb0", "roof": "#9fb7a0", "cab": "#c0c0c0", "scrap": "#ff66cc", "well": "#201008", "under": "#303030", "plate": "#ffff66", "reflector": "#ff8080", "clad": "#606060", "sill": "#606060", "lip": "#505050", "diffuser": "#505050", "black": "#111111", "skid": "#a0b0b0"}


def cuts():
    d = CAR.dense(even(CAR.SKIN, 230, 60, 110))
    me = bpy.data.meshes.new("cuts")
    v = np.stack([d.P[:, 1], d.P[:, 0] - L / 2, d.P[:, 2]], -1)
    k = len(v)
    me.from_pydata(np.concatenate([v, v * [-1, 1, 1]]).tolist(), [], np.concatenate([d.F, d.F[:, ::-1] + k]).tolist())
    names = sorted(set(d.label))
    print("[cuts]", names)
    slot = {}
    for i, n in enumerate(names):
        key = n if n in COLORS else n.split("_")[0]
        c = COLORS.get(key, "#00e0c0").lstrip("#")
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        em, out, geo, dot = (t.nodes.new("ShaderNode" + q) for q in ("Emission", "OutputMaterial", "NewGeometry", "VectorMath"))
        em.inputs[0].default_value = (*[(int(c[j:j + 2], 16) / 255) ** 2.2 for j in (0, 2, 4)], 1)
        dot.operation = "DOT_PRODUCT"
        t.links.new(geo.outputs["Normal"], dot.inputs[0]); t.links.new(geo.outputs["Incoming"], dot.inputs[1]); t.links.new(dot.outputs["Value"], em.inputs[1]); t.links.new(em.outputs[0], out.inputs[0])
        me.materials.append(m)
        slot[n] = i
    f = np.array([slot[x] for x in d.label], dtype=np.int32)
    me.polygons.foreach_set("material_index", np.concatenate([f, f]))
    o = bpy.data.objects.new("cuts", me)
    bpy.context.scene.collection.objects.link(o)
    for i, a in enumerate(CAR.A):
        for s in (-1, 1):
            wheel(s * CAR.track()[i], a - L / 2, CAR.radii[i], CAR.tw[i])


def shot_cuts():
    k = max(1.0, L / 4.4)
    c, e = CAR.K.shield3[0][-1], CAR.K.lay([CAR.d["tail_lamp"][0]["pts"][2]])[0]
    near = {"cowl": (c + [-0.55, 0.75, 0.55], c), "door": (c + [0.1, 1.3, 0.35], c + [0.15, 0, 0]), "tail": (e + [0.8, 0.45, 0.45], e)}
    out = []
    for n, (az, dist, h, lens, at) in {"front34": (40, 6.6, 1.5, 50, 0.55), "side": (90, 8.2, 0.9, 56, 0.6), "front": (0, 7, 0.8, 90, 0.6), "rear34": (142, 6.6, 1.6, 50, 0.6), "top": (90, 3.0, 9.0, 56, 0.5), "rear": (180, 7, 1.0, 90, 0.6), **{n: (None, *v, 38, 0) for n, v in near.items()}}.items():
        a = math.radians(az or 0)
        f = paths.scratch("cars", "%s_cuts_%s.png" % (CAR.file, n))
        s = bpy.context.scene
        put_ = lambda q: (q[1], q[0] - L / 2, q[2])
        s.camera = render.camera("cuts" + n, put_(dist), put_(h), lens=lens) if az is None else render.camera("cuts" + n, (math.sin(a) * dist * k, -math.cos(a) * dist * k, h * k), (0, 0, at * CAR.H / 1.4), lens=lens)
        s.render.resolution_x, s.render.resolution_y, s.render.filepath = 1200, 680, f
        s.cycles.samples, s.cycles.use_denoising = 16, False
        s.view_settings.view_transform = "Standard"
        bpy.ops.render.render(write_still=True)
        out.append(f)
    render.sheet(out, paths.scratch("cars", CAR.file + "_cuts.jpg"), cols=3)


if __name__ == "__main__" and "cuts" in ARGS:
    scene.reset()
    gpu.enable_optix()
    cuts()
    shot_cuts()
elif __name__ == "__main__":
    scene.reset()
    gpu.enable_optix()
    p, n = even(CAR.SKIN)[:2]
    print("[look] outline: length %.3f..%.3f, half width %.3f, height %.3f" % (p[..., 0].min(), p[..., 0].max(), p[..., 1].max(), p[..., 2].max()))
    o = put("skin", p, n, clay())
    for i, a in enumerate(CAR.A):
        for s in (-1, 1):
            wheel(s * CAR.track()[i], a - L / 2, CAR.radii[i], CAR.tw[i])
    render.sky(38, 215)
    render.ground(color="#4a4a48")
    k = max(1.0, L / 4.4) * (1 + max(0, CAR.H - 1.45) * 0.25)                                 # long and tall cars from farther back
    V = {n_: (az, dist * k, h * (0.6 + 0.4 * CAR.H / 1.31), lens, (at[0], at[1], at[2] * CAR.H / 1.31)) for n_, (az, dist, h, lens, at) in VIEWS.items()}
    a = shots(V, clay(), [o], CAR.file + "_clay")
    b = shots(V, zebra(), [o], CAR.file + "_zebra", samples=16)
    render.sheet([x for q in zip(a, b) for x in q], paths.scratch("cars", CAR.file + "_surface.jpg"), cols=4)
