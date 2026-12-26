"""Cycles measures the light of the corner at the points of scene.npz (light.py): see there for the three steps.
Every point is a tiny triangle no ray can see, with one pixel of a picture to itself, as in blender/bake/trace.py."""
import os
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")))
from bake import trace as T  # noqa: E402

TILE = 1024


def material(name, attribute=None, one_sided=True):
    """Diffuse with the triangles' own colour; or light with their own radiance."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    out = t.nodes.new("ShaderNodeOutputMaterial")
    a = t.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "c"
    geo = t.nodes.new("ShaderNodeNewGeometry")
    if attribute == "light":
        e = t.nodes.new("ShaderNodeEmission")
        t.links.new(a.outputs["Color"], e.inputs["Color"])
        mul = t.nodes.new("ShaderNodeMath")
        mul.operation = "SUBTRACT"
        mul.inputs[0].default_value = 1.0
        t.links.new(geo.outputs["Backfacing"], mul.inputs[1])
        last = mul
        t.links.new(last.outputs[0], e.inputs["Strength"])
        t.links.new(e.outputs[0], out.inputs[0])
        m.cycles.emission_sampling = "FRONT"
    elif attribute == "window":                             # seen along a ray going up: sky, brighter towards the horizon's top; going down: paving
        e = t.nodes.new("ShaderNodeEmission")
        t.links.new(a.outputs["Color"], e.inputs["Color"])
        xyz = t.nodes.new("ShaderNodeSeparateXYZ")
        t.links.new(geo.outputs["Incoming"], xyz.inputs[0])
        n = {}
        def op(kind, a_, b_):
            q = t.nodes.new("ShaderNodeMath")
            q.operation = kind
            for i, x in enumerate((a_, b_)):
                if isinstance(x, (int, float)):
                    q.inputs[i].default_value = x
                else:
                    t.links.new(x, q.inputs[i])
            return q.outputs[0]
        up = op("MULTIPLY", xyz.outputs["Z"], -1.0)
        sky = op("ADD", 0.55, op("MULTIPLY", 0.45, op("MINIMUM", 1.0, op("MULTIPLY", up, 3.0))))
        is_up = op("GREATER_THAN", up, 0.0)
        v = op("ADD", op("MULTIPLY", is_up, sky), op("MULTIPLY", op("SUBTRACT", 1.0, is_up), 0.3))
        v = op("MULTIPLY", v, op("SUBTRACT", 1.0, geo.outputs["Backfacing"]))
        t.links.new(v, e.inputs["Strength"])
        t.links.new(e.outputs[0], out.inputs[0])
        m.cycles.emission_sampling = "FRONT"
        _ = n
    else:
        d = t.nodes.new("ShaderNodeBsdfDiffuse")
        t.links.new(a.outputs["Color"], d.inputs["Color"])
        e = t.nodes.new("ShaderNodeEmission")               # for the pass that looks for backs
        t.links.new(geo.outputs["Backfacing"], e.inputs["Strength"])
        add = t.nodes.new("ShaderNodeAddShader")
        t.links.new(d.outputs[0], add.inputs[0])
        t.links.new(d.outputs[0], out.inputs[0])
        t.links.new(e.outputs[0], add.inputs[1])
        m.cycles.emission_sampling = "NONE"
        m["add"] = add.name
        m["dif"] = d.name
    return m


def backs(m, on):
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    if on:
        e = next(n for n in t.nodes if n.type == "EMISSION")
        t.links.new(e.outputs[0], out.inputs[0])
    else:
        t.links.new(t.nodes[m["dif"]].outputs[0], out.inputs[0])


def solid(name, tri, col, mat):
    n = len(tri)
    o = T.mesh(name, tri.reshape(-1, 3), np.arange(3 * n).reshape(-1, 3), [mat])
    a = o.data.attributes.new("c", "FLOAT_COLOR", "FACE")
    a.data.foreach_set("color", np.concatenate([col, np.ones((n, 1), np.float32)], 1).astype(np.float32).ravel())
    return o


def points(pos, nrm, samples, kind, reach=2.0):
    """kind: light, near. Returns (n, 3) mean light on the points."""
    s = bpy.context.scene
    out = np.zeros((len(pos), 3), np.float32)
    m = bpy.data.materials.new("probe")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    o, im = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeTexImage")
    if kind == "near":
        ao, e = t.nodes.new("ShaderNodeAmbientOcclusion"), t.nodes.new("ShaderNodeEmission")
        ao.samples, ao.inside, ao.only_local = 4, False, False
        ao.inputs["Distance"].default_value = reach
        t.links.new(ao.outputs["AO"], e.inputs["Strength"])
        t.links.new(e.outputs[0], o.inputs[0])
    else:
        d = t.nodes.new("ShaderNodeBsdfDiffuse")
        d.inputs["Color"].default_value = (1, 1, 1, 1)
        t.links.new(d.outputs[0], o.inputs[0])
    t.nodes.active = im
    s.cycles.samples = samples
    s.render.bake.use_pass_direct = s.render.bake.use_pass_indirect = True
    s.render.bake.use_pass_color = False
    for first in range(0, len(pos), TILE * TILE):
        p, n = pos[first:first + TILE * TILE].astype(float), nrm[first:first + TILE * TILE].astype(float)
        n[np.linalg.norm(n, axis=1) < 0.5] = (0, 0, 1)
        k = len(p)
        rows = (k + TILE - 1) // TILE
        r_ = np.where(np.abs(n[:, [2]]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
        a = np.cross(r_, n)
        a /= np.maximum(np.linalg.norm(a, axis=1), 1e-9)[:, None]
        b = np.cross(n, a)
        c = p + n * 0.006
        turn = [(np.cos(x), np.sin(x)) for x in (np.pi / 2, np.pi * 7 / 6, np.pi * 11 / 6)]
        co = np.stack([c + a * (0.004 * x) + b * (0.004 * y) for x, y in turn], 1).reshape(-1, 3)
        px = np.stack([np.arange(k) % TILE + 0.5, np.arange(k) // TILE + 0.5], 1)
        uv = np.stack([(px + [0.48 * x, 0.48 * y]) / [TILE, rows] for x, y in turn], 1).reshape(-1, 2)
        ob = T.mesh("probe", co, np.arange(3 * k).reshape(-1, 3), [m], uv=uv)
        for v in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
            setattr(ob, "visible_" + v, False)
        pic = bpy.data.images.new("bake", TILE, rows, float_buffer=True, alpha=False, is_data=True)
        im.image = pic
        for q in bpy.context.selected_objects:
            q.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="EMIT" if kind == "near" else "DIFFUSE")
        v = np.empty(TILE * rows * 4, np.float32)
        pic.pixels.foreach_get(v)
        out[first:first + k] = v.reshape(-1, 4)[:k, :3]
        bpy.data.images.remove(pic)
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    return out


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    work = os.path.abspath(a[0])
    n = int(a[a.index("--samples") + 1]) if "--samples" in a else 384
    t0 = time.time()
    T.setup("--cpu" not in a, n)
    T.sky(0.0)
    s = bpy.context.scene
    s.cycles.use_light_tree = True
    s.cycles.max_bounces, s.cycles.diffuse_bounces = 7, 6
    s.cycles.sample_clamp_indirect = 8.0
    z = np.load(os.path.join(work, "scene.npz"))
    dif, lamp, pane = material("solid"), material("lamp", "light"), material("pane", "window")
    house = solid("house", z["s_tri"], z["s_col"], dif)
    parts, cols = [], []
    for r in z["k_at"]:                                      # the furniture, piece by piece
        i, j = int(r[0]), int(r[1])
        c, q = np.cos(np.radians(r[5])), np.sin(np.radians(r[5]))
        parts.append((z["k_tri"][i:j] @ np.array([[c, q, 0], [-q, c, 0], [0, 0, 1]]) + r[2:5]).astype(np.float32))
        cols.append(np.where(z["k_own"][i:j, None], z["k_col"][i:j] * r[6:9], z["k_col"][i:j]))
    chairs = solid("chairs", np.concatenate(parts), np.concatenate(cols), dif)
    lights = solid("lights", z["l_tri"], z["l_rad"], lamp)
    panes = solid("panes", z["w_tri"], np.repeat(z["w_t"][:, None], 3, 1), pane)
    kit = solid("kit", z["a_tri"] + np.array([1000, 0, 0], np.float32), np.full((len(z["a_tri"]), 3), 0.5, np.float32), dif)
    f = np.array([(-1.9, -1.9, -0.001), (1.9, -1.9, -0.001), (1.9, 1.9, -0.001), (-1.9, 1.9, -0.001)])[[0, 1, 2, 0, 2, 3]].reshape(2, 3, 3)
    solid("kit floor", np.concatenate([f + b + [1000, 0, 0] for b in z["a_floor"]]), np.full((2 * len(z["a_floor"]), 3), 0.5, np.float32), dif)
    print("[light] scene of %d triangles, %.0f s" % (sum(len(o.data.polygons) for o in (house, chairs, kit)), time.time() - t0), flush=True)
    show = lambda c, l, w: [setattr(o, "hide_render", not v) for o, v in ((chairs, c), (lights, l), (panes, w))]
    pos, nrm, out = z["pos"], z["nrm"], {}
    D = z["dirs"]
    pp, pn = np.repeat(z["probe"], len(D), 0), np.tile(D, (len(z["probe"]), 1))
    if "--smoke" in a:
        pick = np.random.default_rng(1).choice(len(pos), 40000, replace=False)
        pos, nrm = pos[pick], nrm[pick]
        pp, pn = pp[:len(D) * 2000], pn[:len(D) * 2000]
        out["pick"] = pick
    def step(name, p, q, samples, kind="light", scene=(True, False, False)):
        t = time.time()
        show(*scene)
        r = points(p, q, samples, kind)
        print("[light] %s: %d points, %.0f s, mean %s" % (name, len(p), time.time() - t, r.mean(0).round(4)), flush=True)
        return r
    out["lamps"] = np.pi * step("lamps", pos, nrm, n, scene=(True, True, False))
    out["day"] = np.pi * step("day", pos, nrm, n, scene=(True, False, True)).mean(1)
    out["near"] = step("near", pos, nrm, max(8, n // 6), "near").mean(1)
    grey = lambda r: r @ np.array([0.2126, 0.7152, 0.0722])
    out["p_lamps"] = np.pi * grey(step("cells, lamps", pp, pn, n, scene=(False, True, False))).reshape(-1, len(D))
    out["p_day"] = np.pi * step("cells, day", pp, pn, n, scene=(False, False, True)).mean(1).reshape(-1, len(D))
    out["ao"] = step("kit", z["a_pos"] + np.array([1000, 0, 0], np.float32), z["a_nrm"], max(8, n // 4), "near").mean(1)
    backs(dif, True)
    out["back"] = step("backs", pos, nrm, 24, scene=(False, False, False)).mean(1)
    out["p_back"] = step("cells, backs", pp, pn, 24, scene=(False, False, False)).mean(1).reshape(-1, len(D)).mean(1)
    np.savez(os.path.join(work, "light.npz"), **{k: v if v.dtype.kind == "i" else v.astype(np.float32) for k, v in out.items()})
    print("[light] done in %.0f s" % (time.time() - t0))


main()
