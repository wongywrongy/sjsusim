"""Materials of the Student Union.

The zones use many logical names ("white", "metal_dark", "cement"...). They end up in five real materials, so the whole
building costs few draw calls:
    su_panel     metal panels with joints, texture x vertex tint   (panel, white)
    su_concrete  board-formed concrete of 1969 (upper half of the texture), smooth concrete (lower half), times
                 vertex tint  (board, concrete, cement). U wraps, faces are cut where V would leave its half
    su_screen    perforated screens, alpha mask, double sided
    su_palette   everything of one flat colour: UV0 points at one cell of a small colour and roughness/metal palette
    su_glass     the same palette, blended, double sided
LOD 1 puts everything into the palette.
"""
import bpy

# name: colour, roughness, metallic, alpha
FLAT = {
    "metal":       ("#b9bdbf", 0.36, 0.55, 1.0),
    "metal_dark":  ("#454c4e", 0.42, 0.45, 1.0),
    "louver":      ("#838a8d", 0.48, 0.30, 1.0),
    "dark":        ("#1c2021", 0.85, 0.0, 1.0),
    "glass_solid": ("#5f7a7f", 0.06, 0.86, 1.0),
    "glass_green": ("#5b8a78", 0.08, 0.72, 1.0),
    "wood":        ("#a5612f", 0.62, 0.0, 1.0),
    "sign_blue":   ("#0b62b4", 0.45, 0.0, 1.0),
    "sign_white":  ("#f1f2f0", 0.50, 0.0, 1.0),
    "letters":     ("#4a5154", 0.45, 0.35, 1.0),
    "fabric":      ("#1f6fc4", 0.88, 0.0, 1.0),
    "joint":       ("#5f594f", 0.90, 0.0, 1.0),
    "soil":        ("#554a3e", 0.95, 0.0, 1.0),
    "solar":       ("#1f2c40", 0.22, 0.35, 1.0),
    "in_wall":     ("#a39d92", 0.80, 0.0, 1.0),
    "in_floor":    ("#6b645a", 0.55, 0.0, 1.0),
    "in_ceiling":  ("#b9b9b4", 0.85, 0.0, 1.0),
    # average colours of the textured surfaces, used by LOD 1
    "panel":       ("#c3c8ca", 0.42, 0.15, 1.0),
    "white":       ("#dcdedf", 0.45, 0.10, 1.0),
    "screen":      ("#a9aeae", 0.50, 0.15, 1.0),
    "board":       ("#a09b91", 0.90, 0.0, 1.0),
    "concrete":    ("#b8b5ad", 0.84, 0.0, 1.0),
    "cement":      ("#968e80", 0.78, 0.0, 1.0),
    "roof":        ("#cfcfca", 0.82, 0.0, 1.0),      # white membrane, NAIP 2022
    "pave_a":      ("#a9a69d", 0.88, 0.0, 1.0),
    "pave_b":      ("#a19e96", 0.88, 0.0, 1.0),
    "pave_c":      ("#98958c", 0.88, 0.0, 1.0),
    # glass (su_glass at LOD 0; at LOD 1 the opaque glass_solid stands in)
    "glass":       ("#6d8a8d", 0.04, 0.88, 0.62),
    "glass_dark":  ("#56696d", 0.05, 0.86, 0.88),
    "glass_clear": ("#a9c4c1", 0.05, 0.55, 0.20),
    "door_metal":  ("#b9bdbf", 0.36, 0.55, 1.0),
}
CELLS = 8                       # palette of 8 x 8 cells
CELL_OF = {n: i for i, n in enumerate(FLAT)}
GLASS = ("glass", "glass_dark", "glass_clear", "door_metal")

# textured names: real material, linear tint, metres per texture repeat, V band inside the texture (or None)
BOARD, SMOOTH = (0.5, 0.5), (0.0, 0.5)
TEXTURED = {
    "panel":    ("su_panel", (0.80, 0.82, 0.835), (6.0, 4.5), None),
    "white":    ("su_panel", (1.0, 1.0, 1.0), (6.0, 4.5), None),
    "screen":   ("su_screen", None, (6.0, 4.5), None),
    "board":    ("su_concrete", (1.0, 1.0, 1.0), (4.0, 4.0), BOARD),
    "concrete": ("su_concrete", (1.0, 1.0, 1.0), (4.8, 4.8), SMOOTH),
    "cement":   ("su_concrete", (0.640, 0.590, 0.500), (4.8, 4.8), SMOOTH),
    "pave_a":   ("su_concrete", (0.840, 0.830, 0.810), (4.8, 4.8), SMOOTH),
    "pave_b":   ("su_concrete", (0.760, 0.752, 0.735), (4.8, 4.8), SMOOTH),
    "pave_c":   ("su_concrete", (0.670, 0.662, 0.645), (4.8, 4.8), SMOOTH),
}
TEX_SCALE = {k: v[2] for k, v in TEXTURED.items()}


def lin(hexa):
    out = []
    for i in (1, 3, 5):
        c = int(hexa[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def cell_uv(name):
    i = CELL_OF[name]
    return ((i % CELLS + 0.5) / CELLS, 1.0 - (i // CELLS + 0.5) / CELLS)


def resolve(name, lod):
    """logical name -> (real material, palette uv or None, tint or None, atlas band or None)"""
    if lod:
        return "su_palette", cell_uv("glass_solid" if name in GLASS and name != "door_metal" else name), None, None
    if name in TEXTURED:
        real, tint, _, band = TEXTURED[name]
        return real, None, tint, band
    return ("su_glass" if name in GLASS else "su_palette"), cell_uv(name), None, None


def _image(path, data, packed=False):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    if packed:
        im.alpha_mode = "CHANNEL_PACKED"
    return im


def make(tex, lod=0):
    """-> {real name: material}. tex: {texture name: path} from tex.make_all()."""
    out = {}
    names = ("su_palette",) if lod else ("su_palette", "su_glass", "su_panel", "su_concrete", "su_screen")
    for real in names:
        mt = bpy.data.materials.new(real + ("_lod1" if lod else ""))
        nt = mt.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new
        bs = N("ShaderNodeBsdfPrincipled")
        L(bs.outputs["BSDF"], N("ShaderNodeOutputMaterial").inputs["Surface"])
        mt.use_backface_culling = real not in ("su_glass", "su_screen")

        def img(key, data=False, packed=False):
            t = N("ShaderNodeTexImage")
            t.image = _image(tex[key], data, packed)
            return t

        def normal(key, k):
            nm = N("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = k
            L(img(key, True).outputs["Color"], nm.inputs["Color"])
            L(nm.outputs["Normal"], bs.inputs["Normal"])

        if real in ("su_palette", "su_glass"):
            c, o = img("su_palette_base", packed=True), img("su_palette_orm", True)
            c.interpolation = o.interpolation = "Closest"
            L(c.outputs["Color"], bs.inputs["Base Color"])
            sp = N("ShaderNodeSeparateColor")
            L(o.outputs["Color"], sp.inputs["Color"])
            L(sp.outputs["Green"], bs.inputs["Roughness"])
            L(sp.outputs["Blue"], bs.inputs["Metallic"])
            if real == "su_glass":
                L(c.outputs["Alpha"], bs.inputs["Alpha"])
        elif real == "su_screen":
            c = img("su_screen_base", packed=True)
            L(c.outputs["Color"], bs.inputs["Base Color"])
            gt = N("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.5
            L(c.outputs["Alpha"], gt.inputs[0])
            L(gt.outputs[0], bs.inputs["Alpha"])
            bs.inputs["Roughness"].default_value, bs.inputs["Metallic"].default_value = 0.46, 0.15
        else:
            key, k, rough, metal = {"su_panel": ("su_panel", 0.35, 0.42, 0.15), "su_concrete": ("su_concrete", 0.85, 0.88, 0.0)}[real]
            vc = N("ShaderNodeVertexColor")
            vc.layer_name = "Tint"
            mx = N("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs[0].default_value = 1.0
            L(img(key + "_base").outputs["Color"], mx.inputs[6])
            L(vc.outputs["Color"], mx.inputs[7])
            L(mx.outputs[2], bs.inputs["Base Color"])
            normal(key + "_normal", k)
            bs.inputs["Roughness"].default_value, bs.inputs["Metallic"].default_value = rough, metal
        out[real] = mt
    return out
