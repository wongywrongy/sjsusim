"""How open to the sky every point of the clothes is, with the body and the other pieces around it.

    node tools/blender.mjs --gpu blender/people/next/ao.py
Reads high/part_*.npz, writes high/ao.npz (one number per vertex and piece). No sun in it: it holds at any hour.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

sc = empty()
gpu(sc, 200)
p = load("posed_student")
v, q = p["v"], p["body_quads"]
b = mesh("body", v, q)
# a bit slimmer, so that it never looks through the cloth
v = v - normals(b.data) * 0.005
bpy.data.objects.remove(b)
parts = {k: load("part_" + k) for k in ("hoodie", "hood", "jeans", "shoes", "bag", "hair")}
used = {"hoodie": ("body", "hood", "jeans"), "hood": ("body", "hoodie"), "jeans": ("body", "hoodie", "shoes"), "shoes": (), "bag": ("body", "hoodie", "hood"), "hair": ("body",)}
objects = {"body": mesh("body", v, q)}
# arms and legs swing: a sleeve does not shade the side it hangs against now, nor one leg the other
z = parts["hoodie"]["zone"]
side = parts["jeans"]["zone"] % 2
split = {"hoodie": [("trunk", z < 2, ("hood",)), ("arm_l", (z == 2) | (z == 3), ()), ("arm_r", z > 3, ())],
         "jeans": [("leg_l", side == 0, ("shoes", "hoodie")), ("leg_r", side == 1, ("shoes", "hoodie"))]}
todo = {}
for k, d in parts.items():
    objects[k] = mesh(k, d["v"], d["tri"])
    if k != "hair" and k not in split:
        todo[k] = (k, None, used[k])
    for name, m_, u in split.get(k, ()):
        n_, inv = np.unique(d["tri"][m_], return_inverse=True)
        objects[name] = mesh(name, d["v"][n_], inv.reshape(-1, 3))
        todo[name] = (k, n_, u)
w = sc.world = bpy.data.worlds.new("w")
w.light_settings.distance = 0.14
m = bpy.data.materials.new("ao")
m.use_nodes = True
out = {}
for k, (piece, where, with_) in todo.items():
    for n, o in objects.items():
        o.hide_render = n != k and n not in with_
    o = objects[k]
    me = o.data
    me.materials.clear()
    me.materials.append(m)
    c = me.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = c
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    a = np.empty(len(me.vertices) * 4, np.float32)
    me.color_attributes["ao"].data.foreach_get("color", a)
    a = a.reshape(-1, 4)[:, 0]
    print(k, "open", np.percentile(a, [2, 25, 50, 90]).round(2))
    if where is None:
        out[piece] = a
    else:
        # on the seams between them the darker side counts less than the open one
        got = out.setdefault(piece, np.zeros(len(parts[piece]["v"]), np.float32))
        got[where] = np.maximum(got[where], a)
save("ao", **out)
