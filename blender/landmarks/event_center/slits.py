"""Looks for holes: places where you see the back of a face, which the game does not draw, so you look through the wall.

    node tools/blender.mjs --open blender/landmarks/event_center/event_center.blend blender/landmarks/event_center/slits.py [-- --far] [--save]

Renders the model from many places people can stand (and some above) with front faces grey and back faces red, one sample
per pixel on the CPU, and lists where the red is, on the building's grid. --save keeps the pictures in .tmp/event_center/.
"""
import math
import os
import sys
import tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.abspath(os.path.join(HERE, "..", ".."))):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import preview as V  # noqa: E402
from lib import paths  # noqa: E402

SIZE = (1440, 810)
LEAST = 6                   # red pixels, all views together, before a wall is listed


def places():
    """(name, eye, target): round the building at eye height, looking straight at it and along its walls; then the court,
    the terraces and the air."""
    out = []
    ring = [(-90, -46), (-88, -24), (-90, -6), (-90, 10), (-90, 30), (-78, 44), (-60, 44), (-40, 44), (-20, 44), (0, 44), (20, 44), (40, 44), (60, 44),
            (78, 36), (80, 24), (80, 10), (80, -4), (80, -18), (80, -30), (70, -44), (50, -46), (30, -46), (10, -46), (-10, -46), (-30, -46), (-50, -46), (-70, -46)]
    n = len(ring)
    for i, (u, v) in enumerate(ring):
        a, b = ring[i - 1], ring[(i + 1) % n]
        c = (max(-60, min(50, u)), 0)
        out.append(("ring%02d" % i, (u, v, 1.7), (c[0], c[1], 6)))
        for k, q in (("a", a), ("b", b)):                                 # along the wall, a little inward
            t = (q[0] * .85, q[1] * .75)
            out.append(("ring%02d%s" % (i, k), (u, v, 1.7), (*t, 5)))
    for i, e in enumerate([(-76, -8), (-66, 0), (-56, -8), (-52, 8), (-66, -12)]):
        for k, t in enumerate([(-85, 5), (-60, -30), (-40, 0), (-62, 25)]):
            out.append(("court%d%d" % (i, k), (*e, 1.75), (*t, 4)))
    for i, e in enumerate([(-64, -30.6), (-50, -21), (-39.5, -26), (-20, -30.6), (-39.6, -8), (-39.6, 14), (-76, -24)]):
        for k, t in enumerate([(-85, -20), (-45, -45), (0, -25), (-45, 10)]):
            out.append(("terrace%d%d" % (i, k), (*e, 7.95), (*t, 8.5)))
    for i, e in enumerate([(-68, 22), (-60, 30), (-52, 19)]):
        for k, t in enumerate([(-90, 15), (-45, 45), (-40, 20)]):
            out.append(("plaza%d%d" % (i, k), (*e, 5.85), (*t, 7)))
    for i, e in enumerate([(-130, -60, 45), (-130, 60, 45), (120, 60, 45), (120, -60, 45), (0, -110, 35), (0, 110, 35), (-6, 1, 150), (-60, 14, 16), (58, -30, 14)]):
        out.append(("air%d" % i, e, (0, .1, 5) if i < 7 else (-20, 0, 12) if i == 7 else (66, -10, 3)))
    return out


def red_material():
    m = bpy.data.materials.new("slits")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    g, e, o = (t.nodes.new("ShaderNode" + k) for k in ("NewGeometry", "Emission", "OutputMaterial"))
    x = t.nodes.new("ShaderNodeMix")
    x.data_type = "RGBA"
    c = [s for s in x.inputs if s.type == "RGBA"]
    c[0].default_value, c[1].default_value = (0, 1, 0, 1), (1, 0, 0, 1)
    t.links.new(g.outputs["Backfacing"], x.inputs[0])
    t.links.new([s for s in x.outputs if s.type == "RGBA"][0], e.inputs["Color"])
    t.links.new(e.outputs[0], o.inputs["Surface"])
    return m


def main():
    a = paths.script_args()
    far, save = "--far" in a, "--save" in a
    only = [x for x in a if not x.startswith("--")]
    for name, hide in (("event_center", far), ("event_center_lod1", not far)):
        for o in bpy.data.collections[name].objects:
            o.hide_render = o.hide_viewport = hide
    V.ground()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling = 1, False, False
    sc.cycles.max_bounces = 0
    sc.cycles.filter_width = 0.01
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
    sc.view_settings.exposure, sc.view_settings.gamma = 0, 1
    sc.world = bpy.data.worlds.new("black")
    sc.view_layers[0].material_override = red_material()
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *SIZE, 100
    sc.render.image_settings.file_format = "PNG"
    cam = bpy.data.cameras.new("slits")
    cam.lens, cam.clip_start = 20, .05
    ob = bpy.data.objects.new("slits", cam)
    sc.collection.objects.link(ob)
    sc.camera = ob
    dep = bpy.context.evaluated_depsgraph_get()
    hits = []                                                            # weight, view, object, (u, v, y), normal on the grid
    todo = [p for p in places() if not only or p[0] in only]
    for name, eye, target in todo:
        e, t = V.W(*eye), V.W(*target)
        ob.location = e
        ob.rotation_euler = (t - e).to_track_quat("-Z", "Y").to_euler()
        path = os.path.join(paths.REPO, ".tmp", "event_center", "slits_%s.png" % name) if save else os.path.join(tempfile.gettempdir(), "ec_slits_%d.png" % os.getpid())
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path, check_existing=False)
        px = np.empty(len(img.pixels), np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(SIZE[1], SIZE[0], 4)
        bpy.data.images.remove(img)
        rows, cols = np.nonzero((px[..., 0] > .5) & (px[..., 1] < .5))
        if not save:
            os.remove(path)
        if len(rows) > .2 * SIZE[0] * SIZE[1]:
            print("     %s: %d%% red, the eye stands inside a wall; left out" % (name, 100 * len(rows) / SIZE[0] / SIZE[1]))
            continue
        bpy.context.view_layer.update()
        q, half = ob.matrix_world.to_quaternion(), cam.sensor_width / 2 / cam.lens
        for r, c in list(zip(rows, cols))[::max(1, len(rows) // 1500)]:
            d = q @ Vector(((2 * (c + .5) / SIZE[0] - 1) * half, (2 * (r + .5) / SIZE[1] - 1) * half * SIZE[1] / SIZE[0], -1)).normalized()
            hit, loc, nor, _, who, _ = sc.ray_cast(dep, e, d)
            if not hit or nor.dot(d) < 0:
                continue
            hits.append((len(rows) / len(range(0, len(rows), max(1, len(rows) // 1500))), name, who.name, (*grid(loc), loc.z), turn(nor)))
    # one line per wall seen from behind: same object, same direction, same plane
    groups = {}
    for w, name, who, q, n in hits:
        key = (who, tuple(round(c, 1) + 0.0 for c in n), round(sum(x * y for x, y in zip(q, n)) * 4) / 4)
        groups.setdefault(key, []).append((w, name, q))
    rows = sorted(((sum(w for w, _, _ in g), k, g) for k, g in groups.items()), key=lambda r: -r[0])
    listed = [r for r in rows if r[0] >= LEAST]
    for n, (who, nor, _), g in listed[:70]:
        lo, hi = [min(q[i] for _, _, q in g) for i in range(3)], [max(q[i] for _, _, q in g) for i in range(3)]
        views = Counter()
        for w, name, _ in g:
            views[name] += w
        print("     %6d px  %-22s u %6.1f..%-6.1f v %6.1f..%-6.1f y %5.1f..%-5.1f faces (%4.1f %4.1f %4.1f)  from %s" % (
            n, who, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], *nor, ", ".join(x for x, _ in views.most_common(3))))
    print("[event_center slits] %d views, %d walls seen from behind, %d pixels" % (len(todo), len(listed), sum(r[0] for r in listed)))


def turn(n):
    """A direction in Blender's axes -> on the building's grid."""
    o, a, b = (Vector(V.FR.grid_to_blender(*q)) for q in ((0, 0), (1, 0), (0, 1)))
    d = Vector((n.x, n.y))
    return d.dot(a - o), d.dot(b - o), n.z


def grid(p):
    """Blender x, y -> the building's grid."""
    o, a, b = (Vector(V.FR.grid_to_blender(*q)) for q in ((0, 0), (1, 0), (0, 1)))
    d = Vector((p.x, p.y)) - o
    return d.dot(a - o), d.dot(b - o)


if __name__ == "__main__":
    main()
