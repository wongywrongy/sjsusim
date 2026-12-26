"""Materials: concrete, clay tile, one trim sheet for everything painted or metal, and see-through glass.

Each one is a Principled shader that the glTF exporter reads completely: base colour = texture x vertex colour ("Color"),
roughness and metalness from one image, and a tangent-space normal map. The mirror glass is part of the trim sheet: its
reflection is painted, because a browser has no traced reflections (see the notes in tex.py).
"""
import os

import bpy

from kit import lin

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")


def _img(name, color):
    path = os.path.join(TEX, name)
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


def material(name, base=None, rough=0.6, metal=0.0, color=None, orm=None, normal=None, normal_strength=1.0, alpha=1.0, flat=None):
    m = bpy.data.materials.new(name)
    m.use_backface_culling = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs[0], out.inputs[0])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        bs.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "Color"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    nt.links.new(ca.outputs["Color"], mix.inputs[7])
    if color:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _img(color, True)
        nt.links.new(t.outputs["Color"], mix.inputs[6])
    else:
        mix.inputs[6].default_value = (*lin(flat or "#ffffff"), 1.0)
    nt.links.new(mix.outputs[2], bs.inputs["Base Color"])
    if orm:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _img(orm, False)
        sp = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sp.inputs[0])
        nt.links.new(sp.outputs["Green"], bs.inputs["Roughness"])
        nt.links.new(sp.outputs["Blue"], bs.inputs["Metallic"])
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _img(normal, False)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVMap"
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], bs.inputs["Normal"])
    return m


def build(textured=True, small=False):
    """small: the 512 px versions for the far model."""
    s = "_s" if small else ""
    if not textured:
        return {"concrete": material("clark_concrete", flat="concrete", rough=0.9),
                "tile": material("clark_tile", flat="tile", rough=0.85),
                "tile_flat": material("clark_tile_flat", flat="tile", rough=0.85),
                "trim": material("clark_trim", rough=0.5),
                "glass": material("clark_glass", rough=0.06, alpha=0.60)}
    return {"concrete": material("clark_concrete" + s, rough=0.92, color="concrete_color%s.png" % s, normal=None if small else "concrete_normal.png"),
            "tile": material("clark_tile" + s, rough=0.82, color="tile_color%s.png" % s, normal=None if small else "tile_normal.png"),
            "tile_flat": material("clark_tile_flat", rough=0.82, color="tile_flat_color.png", normal="tile_flat_normal.png"),
            "trim": material("clark_trim" + s, color="trim_color%s.png" % s, orm="trim_orm%s.png" % s),
            "glass": material("clark_glass", rough=0.06, alpha=0.60)}
