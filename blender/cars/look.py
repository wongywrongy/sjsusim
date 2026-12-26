"""Early look at the bare surfaces: zebra stripes and clay, Cycles on the second machine.

    node tools/blender.mjs --gpu blender/cars/look.py -- [name]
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
import coupe  # noqa: E402
from surface import even  # noqa: E402

L = coupe.L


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
        s.cycles.use_denoising = tag != "zebra"
        s.view_settings.view_transform = "Standard" if tag == "zebra" else "AgX"
        s.view_settings.exposure = 0 if tag == "zebra" else -3.0
        bpy.ops.render.render(write_still=True)
        out.append(f)
    return out


VIEWS = {"front34": (40, 6.6, 1.55, 50, (0, 0, 0.55)), "side": (90, 8.2, 1.05, 60, (0, 0, 0.62)), "rear34": (142, 6.6, 1.6, 50, (0, 0, 0.6)), "front": (2, 7, 1.0, 62, (0, 0, 0.6)), "rear": (178, 7, 1.1, 62, (0, 0, 0.6)), "top": (62, 5.6, 4.6, 45, (0, 0, 0.5))}
if __name__ == "__main__":
    scene.reset()
    gpu.enable_optix()
    p, n = even(coupe.SKIN)[:2]
    print("[look] outline: length %.3f..%.3f, half width %.3f, height %.3f" % (p[..., 0].min(), p[..., 0].max(), p[..., 1].max(), p[..., 2].max()))
    up = p[..., 2].max(1)
    import curves
    for u in (0.3, 0.6, 0.9, 1.2, 1.5, 1.8, 2.2, 2.7, 3.2, 3.6, 3.9, 4.15):
        k = np.abs(p[..., 0] - u) < 0.012
        print("[look] u %.2f top %.3f wanted %.3f width %.3f" % (u, p[..., 2][k].max(), curves.height_at(coupe.B.upper_pts, [u])[0], p[..., 1][k].max()))
    o = put("skin", p, n, clay())
    for i, a in enumerate(coupe.B.axles):
        for s in (-1, 1):
            wheel(s * ((0.858, 0.898)[i] - 0.1175), a - L / 2, coupe.R, 0.235)
    render.sky(38, 215)
    render.ground(color="#4a4a48")
    a = shots(VIEWS, clay(), [o], "clay")
    b = shots(VIEWS, zebra(), [o], "zebra", samples=16)
    render.sheet([x for q in zip(a, b) for x in q], paths.scratch("cars", "surface.jpg"), cols=2) if "cols" in render.sheet.__code__.co_varnames else render.sheet(a + b, paths.scratch("cars", "surface.jpg"))
