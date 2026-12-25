"""Materials. Near model: 7, far model: 2. Base colour = texture x vertex colour ("Color")."""
import bpy

import tex


def _image(path, color):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


def _material(name, base=None, normal=None, normal_repeat=1.0, orm=None, rough=0.85, metal=0.0, strength=1.0, alpha=None, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    out, bsdf = new("ShaderNodeOutputMaterial"), new("ShaderNodeBsdfPrincipled")
    link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    col = new("ShaderNodeVertexColor")
    col.layer_name = "Color"
    if base:
        mix = new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        t = new("ShaderNodeTexImage")
        t.image = _image(base, True)
        link(t.outputs["Color"], mix.inputs[6])
        link(col.outputs["Color"], mix.inputs[7])
        link(mix.outputs[2], bsdf.inputs["Base Color"])
        if glow:
            link(t.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = glow
    else:
        link(col.outputs["Color"], bsdf.inputs["Base Color"])
    if normal:
        t, nm = new("ShaderNodeTexImage"), new("ShaderNodeNormalMap")
        t.image = _image(normal, False)
        nm.inputs["Strength"].default_value = strength
        nm.uv_map = "UVMap"
        if normal_repeat != 1.0:                      # exported as KHR_texture_transform
            uv, mp = new("ShaderNodeUVMap"), new("ShaderNodeMapping")
            uv.uv_map = "UVMap"
            mp.inputs["Scale"].default_value = (normal_repeat, normal_repeat, 1.0)
            link(uv.outputs["UV"], mp.inputs["Vector"])
            link(mp.outputs["Vector"], t.inputs["Vector"])
        link(t.outputs["Color"], nm.inputs["Color"])
        link(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if orm:
        t, sep = new("ShaderNodeTexImage"), new("ShaderNodeSeparateColor")
        t.image = _image(orm, False)
        t.interpolation = "Closest"
        link(t.outputs["Color"], sep.inputs["Color"])
        link(sep.outputs["Green"], bsdf.inputs["Roughness"])
        link(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    if alpha is not None:
        bsdf.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def _plain(name, color, rough, metal, alpha=None, cull=False):
    m = bpy.data.materials.new(name)
    m.use_backface_culling = alpha is None or cull
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    if alpha is not None:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def near(files):
    inside = _material("rc_inside", files["inside"], rough=0.9, glow=0.35)
    inside["night"] = "windows"                       # same mark as blender/landmarks/campus_village: lit rooms
    return {"stone": _material("rc_stone", files["stone"], files["stone_normal"], rough=0.78),
            "planks": _material("rc_planks", files["planks"], files["planks_normal"], rough=0.46, metal=0.12),
            "conc": _material("rc_conc", files["conc"], files["grain"], tex.METERS["conc"][0] / tex.GRAIN, rough=0.86, strength=0.8),
            "fittings": _material("rc_fittings", files["fittings"], orm=files["fittings_orm"]),
            "clear": _plain("rc_glass", (0.21, 0.40, 0.45), 0.04, 0.55, 0.46),
            "water": _plain("rc_water", (0.012, 0.21, 0.30), 0.04, 0.0, 0.40, True),
            "inside": inside}


def far():
    return {"far": _material("rc_far", rough=0.75), "far_glass": _material("rc_far_glass", rough=0.12, metal=0.55)}
