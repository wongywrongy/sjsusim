"""The four materials of the near model and the two of the far one. Base colour = texture x vertex colour ("Color")."""
import bpy

import tex


def _image(path, color):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


def _material(name, base=None, normal=None, normal_repeat=1.0, orm=None, rough=0.85, metal=0.0, strength=1.0):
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
        link(t.outputs["Color"], sep.inputs["Color"])
        link(sep.outputs["Green"], bsdf.inputs["Roughness"])
        link(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    return m


def near(files):
    g = tex.GRAIN
    return {"plaster": _material("ec_plaster", files["plaster"], files["grain"], tex.METERS["plaster"][0] / g, rough=0.90),
            "paving": _material("ec_paving", files["paving"], files["grain"], tex.METERS["paving"][0] / g, rough=0.88, strength=0.7),
            "tile": _material("ec_tile", files["tile"], files["tile_normal"], rough=0.80),
            "fittings": _material("ec_fittings", files["fittings"], orm=files["fittings_orm"])}


def far():
    return {"far": _material("ec_far", rough=0.88), "far_glass": _material("ec_far_glass", rough=0.15, metal=0.6)}
