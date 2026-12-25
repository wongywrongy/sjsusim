"""Materials of the Student Wellness Center: 4 near (panels x tint, palette, glass, lit rooms), 1 far (palette).
The panel texture is the Student Union's (blender/landmarks/student_union/textures), copied next to this file by build.py."""
import os

import bpy
import numpy as np

# name: colour, roughness, metallic, alpha
FLAT = {
    "metal":       ("#b4bcc0", 0.38, 0.45, 1.0),     # clear anodised frames
    "metal_dark":  ("#8f989d", 0.42, 0.45, 1.0),
    "door_metal":  ("#c0c5c8", 0.38, 0.35, 1.0),
    "cap":         ("#4a5054", 0.45, 0.40, 1.0),     # dark roof edge
    "steel":       ("#c9ced0", 0.30, 0.60, 1.0),
    "crimson_f":   ("#7a1f2c", 0.42, 0.05, 1.0),
    "joint":       ("#e4dccb", 0.85, 0.0, 1.0),      # light reveals in the cream wall
    "roof":        ("#cfcfcc", 0.85, 0.0, 1.0),
    "unit":        ("#b9bcbc", 0.55, 0.10, 1.0),
    "screen":      ("#a9aeb0", 0.55, 0.20, 1.0),
    "solar":       ("#1f2c40", 0.22, 0.35, 1.0),
    "sign":        ("#f1f0ec", 0.45, 0.0, 1.0),
    "lamp":        ("#fff6e4", 0.60, 0.0, 1.0),
    "glass_solid": ("#4d666e", 0.06, 0.80, 1.0),
    "dark":        ("#23282b", 0.80, 0.0, 1.0),
    "column":      ("#989ea5", 0.60, 0.0, 1.0),
    "fin":         ("#63666e", 0.55, 0.05, 1.0),
    # rooms behind the glass
    "in_wall":     ("#cfc9bd", 0.85, 0.0, 1.0),
    "in_floor":    ("#857c70", 0.70, 0.0, 1.0),
    "in_ceiling":  ("#dcdcd6", 0.90, 0.0, 1.0),
    "in_accent":   ("#7a1f2c", 0.70, 0.0, 1.0),
    "in_wood":     ("#8a5a35", 0.65, 0.0, 1.0),
    "in_seat":     ("#8d8577", 0.80, 0.0, 1.0),
    "in_light":    ("#ffffff", 0.90, 0.0, 1.0),
    "in_blind":    ("#d9dcd8", 0.90, 0.0, 1.0),
    # average colours of the textured surfaces (far model)
    "grey":        ("#989ea5", 0.60, 0.0, 1.0),
    "slate":       ("#5a626c", 0.65, 0.0, 1.0),
    "crimson":     ("#7a1f2c", 0.45, 0.0, 1.0),
    "cream":       ("#c6b9a5", 0.85, 0.0, 1.0),
    "cream_d":     ("#b3ab9b", 0.85, 0.0, 1.0),
    "pave":        ("#b3afa6", 0.88, 0.0, 1.0),
    # see-through
    "glass":       ("#5a7a84", 0.04, 0.80, 0.60),
    "glass_clear": ("#6a878a", 0.05, 0.60, 0.46),
}
CELLS = 8
CELL_OF = {n: i for i, n in enumerate(FLAT)}
GLASS = ("glass", "glass_dark", "glass_clear", "door_metal")
INSIDE = ("in_wall", "in_floor", "in_ceiling", "in_accent", "in_wood", "in_seat", "in_light", "in_blind")


def lin(hexa):
    out = []
    for i in (1, 3, 5):
        c = int(hexa[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


_W = lin("#e9ebeb")                                  # colour of the panel texture
_T = {n: tuple(min(1.0, a / b) for a, b in zip(lin(FLAT[n][0]), _W)) for n in ("grey", "slate", "crimson", "cream", "cream_d", "pave")}
TEXTURED = {n: ("wc_panel", t, (6.0, 4.8), None) for n, t in _T.items()}
TEX_SCALE = {k: v[2] for k, v in TEXTURED.items()}


def cell_uv(name):
    i = CELL_OF[name]
    return ((i % CELLS + 0.5) / CELLS, 1.0 - (i // CELLS + 0.5) / CELLS)


def resolve(name, lod):
    """logical name -> (real material, palette uv or None, tint or None, atlas band or None)"""
    if lod:
        return "wc_far", cell_uv("glass_solid" if name in GLASS and name != "door_metal" else name), None, None
    if name in TEXTURED:
        real, tint, _, band = TEXTURED[name]
        return real, None, tint, band
    return ("wc_glass" if name in GLASS else "wc_inside" if name in INSIDE else "wc_palette"), cell_uv(name), None, None


def palette(folder):
    px = 8
    base = np.ones((CELLS * px, CELLS * px, 4), dtype=np.float32)
    orm = np.ones((CELLS * px, CELLS * px, 4), dtype=np.float32)
    for i, (hexa, rough, metal, alpha) in enumerate(FLAT.values()):
        r, c = i // CELLS * px, i % CELLS * px
        base[r:r + px, c:c + px] = [int(hexa[k:k + 2], 16) / 255.0 for k in (1, 3, 5)] + [alpha]
        orm[r:r + px, c:c + px, :3] = (1.0, rough, metal)
    out = {}
    for name, arr, data in (("wc_palette_base", base, False), ("wc_palette_orm", orm, True)):
        im = bpy.data.images.new("tmp_" + name, CELLS * px, CELLS * px, alpha=True)
        im.colorspace_settings.name = "Non-Color" if data else "sRGB"
        im.alpha_mode = "CHANNEL_PACKED"
        im.pixels.foreach_set(arr[::-1].ravel())
        im.filepath_raw = out[name] = os.path.join(folder, name + ".png")
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
    return out


def make(tex, lod=0):
    out = {}
    for real in (("wc_far",) if lod else ("wc_panel", "wc_palette", "wc_glass", "wc_inside")):
        mt = bpy.data.materials.new(real)
        nt = mt.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new
        bs = N("ShaderNodeBsdfPrincipled")
        L(bs.outputs["BSDF"], N("ShaderNodeOutputMaterial").inputs["Surface"])
        mt.use_backface_culling = real != "wc_glass"

        def img(key, data=False):
            t = N("ShaderNodeTexImage")
            t.image = bpy.data.images.load(tex[key], check_existing=True)
            t.image.colorspace_settings.name = "Non-Color" if data else "sRGB"
            t.image.alpha_mode = "CHANNEL_PACKED"
            return t
        if real == "wc_panel":
            vc, mx, nm = N("ShaderNodeVertexColor"), N("ShaderNodeMix"), N("ShaderNodeNormalMap")
            vc.layer_name = "Tint"
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs[0].default_value = 1.0
            L(img("su_panel_base").outputs["Color"], mx.inputs[6])
            L(vc.outputs["Color"], mx.inputs[7])
            L(mx.outputs[2], bs.inputs["Base Color"])
            nm.inputs["Strength"].default_value = 0.35
            L(img("su_panel_normal", True).outputs["Color"], nm.inputs["Color"])
            L(nm.outputs["Normal"], bs.inputs["Normal"])
            bs.inputs["Roughness"].default_value = 0.58
        else:
            c, o, sp = img("wc_palette_base"), img("wc_palette_orm", True), N("ShaderNodeSeparateColor")
            c.interpolation = o.interpolation = "Closest"
            L(c.outputs["Color"], bs.inputs["Base Color"])
            L(o.outputs["Color"], sp.inputs["Color"])
            L(sp.outputs["Green"], bs.inputs["Roughness"])
            L(sp.outputs["Blue"], bs.inputs["Metallic"])
            if real == "wc_glass":
                L(c.outputs["Alpha"], bs.inputs["Alpha"])
                mt.surface_render_method = "BLENDED"
            if real == "wc_inside":
                L(c.outputs["Color"], bs.inputs["Emission Color"])
                bs.inputs["Emission Strength"].default_value = 0.35
                mt["night"] = "windows"              # same mark as the other landmarks: lit rooms
        out[real] = mt
    return out
