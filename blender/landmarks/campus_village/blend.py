"""Turns a finished Kit into one Blender object, with materials that survive glTF export unchanged."""
import os

import bpy
import numpy as np

import kit
import tex

#          material     base image  normal     roughness metallic  vertex colour
MATS = {"brick": ("cv_brick", "brick", "brick_n", 0.88, 0.0),
        "panel": ("cv_panel", "panel", "panel_n", 0.80, 0.0),
        "seam": ("cv_roof", "seam", "seam_n", 0.50, 0.0),
        "paint": ("cv_paint", None, None, 0.55, 0.0),
        "rooms": ("cv_rooms_night", "rooms", None, 0.10, 0.0),
        "glass": ("cv_glass", None, None, 0.06, 0.0),
        "far": ("cv_far_night", "far", None, 0.72, 0.0)}
GLOW = {"rooms": 0.5, "far": 0.5}


def image(path, data=False):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


def material(key, texs):
    name, base, nrm, rough, metal = MATS[key]
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_backface_culling = key != "glass"
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    out = vc.outputs["Color"]
    if base:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(texs[base])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        nt.links.new(t.outputs["Color"], mx.inputs[6])
        nt.links.new(vc.outputs["Color"], mx.inputs[7])
        out = mx.outputs[2]
    nt.links.new(out, b.inputs["Base Color"])
    if nrm:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(texs[nrm], True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVMap"
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if key in GLOW:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(texs[key + "_e"])
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = GLOW[key]
        m["night"] = "windows"            # exported as extras, so the app can raise emissiveIntensity after dark
    if key == "glass":
        b.inputs["Alpha"].default_value = 0.30
        m.surface_render_method = "BLENDED"
    return m


def to_object(k, theta, texs, collection=None):
    """One mesh, one material slot per kit material, UVMap + Lightmap, COLOR_0; heights relative to the ground floor."""
    pos, density = k.lightmap()
    order = [m for m in MATS if m in k.faces]
    co, uv0, uv1, col, nrm, size, slot, smooth = [], [], [], [], [], [], [], []
    for si, m in enumerate(order):
        for pts, uv, c, nr, chart, st in k.faces[m]:
            n = len(pts)
            co += pts
            uv0 += uv
            ox, oy = pos[chart]
            uv1 += [((ox + a * density) / kit.LM, (oy + b * density) / kit.LM) for a, b in st]
            col += [c] * n
            size.append(n)
            slot.append(si)
            smooth.append(nr is not None)
            nrm.append(nr)
    P = np.rint((np.array(co) - [0, 0, k.base]) * kit.GRID).astype(np.int64)
    uniq, inv = np.unique(P, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    size, slot = np.array(size), np.array(slot)
    start = np.concatenate([[0], np.cumsum(size)[:-1]])
    # drop corners that snapped together, and faces that vanished with them
    keep_l = np.ones(len(inv), bool)
    keep_f = np.ones(len(size), bool)
    for f, (s, n) in enumerate(zip(start, size)):
        q = inv[s:s + n]
        if len(set(q.tolist())) < n:
            seen = set()
            for i, x in enumerate(q.tolist()):
                if x in seen:
                    keep_l[s + i] = False
                seen.add(x)
            if len(seen) < 3:
                keep_f[f] = False
                keep_l[s:s + n] = False
    fid = np.repeat(np.arange(len(size)), size)
    new_size = np.bincount(fid[keep_l], minlength=len(size))[keep_f]
    vid, uv0, uv1, col = inv[keep_l], np.array(uv0)[keep_l], np.array(uv1)[keep_l], np.array(col)[keep_l]
    me = bpy.data.meshes.new(k.name)
    me.vertices.add(len(uniq))
    me.vertices.foreach_set("co", (uniq / kit.GRID).astype(np.float32).ravel())
    me.loops.add(len(vid))
    me.loops.foreach_set("vertex_index", vid.astype(np.int32))
    me.polygons.add(len(new_size))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(new_size)[:-1]]).astype(np.int32))
    me.polygons.foreach_set("loop_total", new_size.astype(np.int32))
    me.polygons.foreach_set("material_index", slot[keep_f].astype(np.int32))
    sm = np.array(smooth)[keep_f]
    me.polygons.foreach_set("use_smooth", sm)
    for name, a in (("UVMap", uv0), ("Lightmap", uv1)):
        l = me.uv_layers.new(name=name)
        l.data.foreach_set("uv", (np.rint(a * 8192) / 8192).astype(np.float32).ravel())
    c = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    c.data.foreach_set("color", np.c_[np.clip(col, 0, 1), np.ones(len(col))].astype(np.float32).ravel())
    for m in order:
        me.materials.append(material(m, texs))
    me.update(calc_edges=True)
    if sm.any():
        fn = np.zeros(len(me.polygons) * 3, np.float32)
        me.polygons.foreach_get("normal", fn)
        fn = fn.reshape(-1, 3)
        N = np.repeat(fn, new_size, 0)
        fl = np.repeat(np.arange(len(new_size)), new_size)
        src = [n for n, kf in zip(nrm, keep_f) if kf]
        pos_l = 0
        for f, n in enumerate(new_size):
            if src[f] is not None:
                N[pos_l:pos_l + n] = np.array(src[f])[:n]
            pos_l += n
        me.normals_split_custom_set(N.tolist())
        del fl
    bad = me.validate(verbose=False)
    o = bpy.data.objects.new(k.name, me)
    o.rotation_euler = (0, 0, theta)
    (collection or bpy.context.scene.collection).objects.link(o)
    bpy.context.view_layer.update()
    return o, density, bad


def far_textures(k, folder):
    """Paint this building's distant atlas and its night glow; returns {far, far_e}."""
    r, g = tex.rooms_linear()
    a, e = kit.far_atlas(k, r, g)
    return {"far": tex.write_png(os.path.join(folder, k.name + "_far.png"), a), "far_e": tex.write_png(os.path.join(folder, k.name + "_far_glow.png"), e)}
