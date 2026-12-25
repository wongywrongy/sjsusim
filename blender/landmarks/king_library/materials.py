"""The four materials of the model: precast, block, paint (swatches) and glass (swatches, see-through)."""
from lib import mats


def _node(mat, kind):
    return next(n for n in mat.node_tree.nodes if n.bl_idname == kind)


def _texture_of(mat, path):
    img = mats.image(path)
    for n in mat.node_tree.nodes:
        if n.bl_idname == "ShaderNodeTexImage" and n.image == img:
            return n
    raise KeyError(path)


def build(files):
    """{name: material}. The mesh faces already carry finished texture coordinates (kit.Part.tile_uv)."""
    out = {}
    out["precast"] = mats.pbr("precast", base=files["precast"]["base"], normal=files["precast"]["normal"], roughness=0.86)
    out["precast_far"] = mats.pbr("precast_far", base=files["precast_far"]["base"], roughness=0.86)
    out["block"] = mats.pbr("block", base=files["block"]["base"], normal=files["block"]["normal"], roughness=0.94)
    p = mats.pbr("paint", base=files["paint"]["base"], orm=files["paint"]["orm"])
    nt = p.node_tree
    glow = nt.nodes.new("ShaderNodeTexImage")
    glow.location = (-520, -640)
    glow.image = mats.image(files["paint"]["glow"])
    bsdf = _node(p, "ShaderNodeBsdfPrincipled")
    nt.links.new(glow.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    out["paint"] = p
    g = mats.pbr("glass", base=files["glass"]["base"], orm=files["glass"]["orm"])
    tex = _texture_of(g, files["glass"]["base"])
    g.node_tree.links.new(tex.outputs["Alpha"], _node(g, "ShaderNodeBsdfPrincipled").inputs["Alpha"])
    if hasattr(g, "surface_render_method"):
        g.surface_render_method = "BLENDED"
    out["glass"] = g
    return out
