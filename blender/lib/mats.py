"""Principled materials laid out the way the glTF exporter reads them.

    lib = mats.Library()
    lib.add_set("stucco", texgen.save_set(texgen.stucco(), folder, "stucco"))   # textured, knows its size in meters
    lib.add_set("stucco_cream", "stucco", tint="#d9cfb4")                       # same images, another colour
    lib.flat("frame", "#e6e2d6", roughness=0.55)
    lib.glass("glass")
    obj = mesh.to_object(frame, lib.materials, tex_scale=lib.tex_scale)          # geo.Mesh
    uv.world_box(other_obj, lib.tex_scale)                                       # any other mesh object

What ends up in the GLB: baseColorTexture (sRGB) times baseColorFactor (the tint), normalTexture, and optionally one
occlusion/roughness/metallic image. Images stay files on disk next to the build script (never packed into the
.blend); UVs carry the real-world scale, so there is no texture transform. Colours given as '#rrggbb' or 0..1
triples are sRGB and are converted to linear for Blender.

Glass is opaque on purpose: dark, smooth and partly metallic, so it mirrors the sky in the game and costs one
ordinary draw call. Back faces are culled (single-sided in the GLB) unless double_sided=True.
"""
import os

import bpy

from . import texgen


def linear(color, alpha=1.0):
    """sRGB '#rrggbb' or (r, g, b) -> linear RGBA tuple for node sockets."""
    r, g, b = (float(x) for x in texgen.to_linear(texgen.rgb(color)))
    return (r, g, b, alpha)


def image(path, colorspace="sRGB"):
    """Load an image file once (linked, not packed). colorspace: "sRGB" for colour, "Non-Color" for data."""
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def _socket(sockets, identifier):
    for s in sockets:
        if s.identifier == identifier:
            return s
    raise KeyError("%s (have %s)" % (identifier, [s.identifier for s in sockets]))


def _occlusion_group():
    """The node group the glTF exporter looks for to find an occlusion texture."""
    name = "glTF Material Output"
    grp = bpy.data.node_groups.get(name)
    if grp is None:
        grp = bpy.data.node_groups.new(name, "ShaderNodeTree")
        grp.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        grp.nodes.new("NodeGroupInput")
    return grp


def pbr(name, color="#cccccc", roughness=0.8, metallic=0.0, base=None, normal=None, orm=None, normal_strength=1.0,
        tint=None, occlusion=False, emission=None, emission_strength=1.0, double_sided=False):
    """A Principled material.

    color: base colour when there is no `base` image. base / normal / orm: image file paths.
    tint: colour multiplied with the base image (exported as baseColorFactor).
    orm: one image with occlusion in R, roughness in G, metallic in B; it replaces roughness and metallic, and
    feeds occlusion too when occlusion=True.
    """
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = linear(color if base is None else (tint or "#ffffff"))
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if base is not None:
        tex = nodes.new("ShaderNodeTexImage")
        tex.location = (-520, 220)
        tex.image = image(base, "sRGB")
        if tint is not None:
            mix = nodes.new("ShaderNodeMix")
            mix.location = (-200, 220)
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            _socket(mix.inputs, "Factor_Float").default_value = 1.0
            links.new(tex.outputs["Color"], _socket(mix.inputs, "A_Color"))
            _socket(mix.inputs, "B_Color").default_value = linear(tint)
            links.new(_socket(mix.outputs, "Result_Color"), bsdf.inputs["Base Color"])
        else:
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if normal is not None:
        tex = nodes.new("ShaderNodeTexImage")
        tex.location = (-520, -360)
        tex.image = image(normal, "Non-Color")
        nm = nodes.new("ShaderNodeNormalMap")
        nm.location = (-200, -360)
        nm.inputs["Strength"].default_value = normal_strength
        links.new(tex.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if orm is not None:
        tex = nodes.new("ShaderNodeTexImage")
        tex.location = (-520, -70)
        tex.image = image(orm, "Non-Color")
        sep = nodes.new("ShaderNodeSeparateColor")
        sep.location = (-200, -70)
        links.new(tex.outputs["Color"], sep.inputs["Color"])
        links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        if occlusion:
            grp = nodes.new("ShaderNodeGroup")
            grp.node_tree = _occlusion_group()
            grp.location = (100, -420)
            links.new(sep.outputs["Red"], grp.inputs["Occlusion"])
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = linear(emission)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.use_backface_culling = not double_sided
    # what the solid viewport shows
    r, g, b, _ = linear(tint or color) if base is None or tint else (0.8, 0.8, 0.8, 1.0)
    mat.diffuse_color = (r, g, b, 1.0)
    mat.roughness = roughness
    mat.metallic = metallic
    return mat


def from_set(name, files, tint=None, roughness=None, metallic=None, normal_strength=1.0, occlusion=False, double_sided=False):
    """A material from texgen.save_set(): its images, with the set's mean roughness when no ORM image was saved."""
    return pbr(name, base=files["base"], normal=files.get("normal"), orm=files.get("orm"), tint=tint,
               roughness=files.get("roughness", 0.8) if roughness is None else roughness,
               metallic=files.get("metallic", 0.0) if metallic is None else metallic,
               normal_strength=normal_strength, occlusion=occlusion, double_sided=double_sided)


def flat(name, color, roughness=0.8, metallic=0.0, emission=None, emission_strength=1.0, double_sided=False):
    """One colour, no textures."""
    return pbr(name, color=color, roughness=roughness, metallic=metallic, emission=emission,
               emission_strength=emission_strength, double_sided=double_sided)


def glass(name, color="#2a3740", roughness=0.07, metallic=0.9):
    """Window glass that reads as glass without transparency: dark, smooth, mirroring the sky."""
    return pbr(name, color=color, roughness=roughness, metallic=metallic)


class Library:
    """Materials by name, plus the real-world texture size of each for the UVs.

    .materials   {name: bpy material}   for geo.Mesh.to_object(frame, lib.materials, tex_scale=lib.tex_scale)
    .tex_scale   {name: (width_m, height_m)}
    .sets        {name: files dict}     what add_set() was given
    """

    def __init__(self):
        self.materials = {}
        self.tex_scale = {}
        self.sets = {}

    def add(self, mat, meters=None):
        """Register a material made elsewhere. meters: size of its texture, if it has one."""
        self.materials[mat.name] = mat
        if meters is not None:
            self.tex_scale[mat.name] = (float(meters[0]), float(meters[1]))
        return mat

    def add_set(self, name, files, tint=None, **kw):
        """A textured material. files: the dict from texgen.save_set(), or the name of a set added before (to reuse
        its images under another tint). Keyword arguments as for from_set()."""
        if isinstance(files, str):
            files = self.sets[files]
        self.sets[name] = files
        return self.add(from_set(name, files, tint=tint, **kw), files["meters"])

    def flat(self, name, color, roughness=0.8, metallic=0.0, **kw):
        return self.add(flat(name, color, roughness, metallic, **kw))

    def glass(self, name="glass", color="#2a3740", roughness=0.07, metallic=0.9):
        return self.add(glass(name, color, roughness, metallic))

    def __getitem__(self, name):
        return self.materials[name]
