"""Helpers shared by the campus prop scripts: a geo.Mesh with a colour palette, empties, terrain, export and preview.

Palette. Small parts (bronze, granite, dark joints, roof metal ...) would each cost a draw call as a material of their
own. They share one material instead: an image of big one-colour blocks plus a roughness/metalness image. A face picks
its block by name: any material name listed in PALETTE works in every geo.Mesh builder. The blocks are 32 px and the
face samples the middle, so neither WebP nor mip levels mix the colours of two blocks (check_palette reads it back).
"""
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for p in (os.path.join(REPO, "blender"), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import footprint, geo, gltf, mats, render, scene, texgen  # noqa: E402

import dims  # noqa: E402

TAU = 2.0 * math.pi
TEX = os.path.join(HERE, "textures")
OUT = os.path.join(REPO, "public", "models", "landmarks", "campus_props")
TMP = os.path.join(REPO, ".tmp", "campus_props")
REPORT = []

# name: (sRGB colour, roughness, metalness)
PALETTE = {
    "bronze": ("#4a3b2c", 0.45, 0.6), "granite": ("#4b4846", 0.35, 0.0), "granite_dark": ("#2b2a2b", 0.3, 0.0),
    "bowl_glaze": ("#b3b595", 0.5, 0.0), "bowl_inside": ("#8f9a86", 0.55, 0.0), "nozzle": ("#2c2d2f", 0.5, 0.5),
    "ball": ("#6e4a33", 0.16, 0.0), "slot": ("#231f1b", 0.9, 0.0), "wet_stone": ("#8d7c5e", 0.35, 0.0),
    "joint": ("#6d655b", 0.95, 0.0), "roof": ("#4a4f50", 0.45, 0.35), "roof_rib": ("#3d4142", 0.45, 0.35),
    "capband": ("#4f4a45", 0.7, 0.0), "mullion": ("#3a3a38", 0.5, 0.2), "tile_green": ("#5f8574", 0.4, 0.0),
    "tile_cream": ("#ddd2b6", 0.5, 0.0), "letter": ("#3f362c", 0.5, 0.4), "plaque": ("#33302d", 0.4, 0.3),
    "foot": ("#a39d92", 0.9, 0.0), "lens": ("#f2ead6", 0.35, 0.0), "red_line": ("#b04a4c", 0.7, 0.0),
    "blue_line": ("#4b6f93", 0.7, 0.0), "drain": ("#3a3a3a", 0.6, 0.3), "steel": ("#b9bcbd", 0.35, 0.8),
    "dark_tile": ("#5e7a78", 0.3, 0.0), "soil": ("#4a3d30", 1.0, 0.0),
}
_NAMES = sorted(PALETTE)
_GRID = 8
_CELL = 32


def palette_uv(name):
    i = _NAMES.index(name)
    return ((i % _GRID + 0.5) / _GRID, 1.0 - (i // _GRID + 0.5) / _GRID)


def _palette_images():
    n = _GRID * _CELL
    base = np.full((n, n, 3), 0.5)
    orm = np.dstack([np.ones((n, n)), np.full((n, n), 0.8), np.zeros((n, n))])
    for i, name in enumerate(_NAMES):
        r, c = i // _GRID, i % _GRID
        col, rough, metal = PALETTE[name]
        sl = (slice(r * _CELL, (r + 1) * _CELL), slice(c * _CELL, (c + 1) * _CELL))
        base[sl] = texgen.rgb(col)
        orm[sl] = (1.0, rough, metal)
    return (texgen.write_png(os.path.join(TEX, "palette_base.png"), base),
            texgen.write_png(os.path.join(TEX, "palette_orm.png"), orm))


def library():
    """A fresh mats.Library that already holds the palette material."""
    lib = mats.Library()
    b, o = _palette_images()
    lib.add(mats.pbr("palette", base=b, orm=o))
    return lib


class Mesh(geo.Mesh):
    """geo.Mesh whose builders accept palette colour names as material names."""

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if mat in PALETTE:
            uv = [palette_uv(mat)] * len(idx)
            mat = "palette"
        super().face(idx, mat, smooth, uv, isl)

    def turned(self, c, runs, mat, n=24, phase=0.0, uv_scale=None):
        """A turned shape with crisp edges: `runs` is a list of profiles, each smooth in itself."""
        for prof in runs:
            self.lathe(c, prof, mat, n=n, phase=phase, uv_scale=uv_scale)

    def square_loft(self, c, prof, mat, ang=0.0, cap1=None, cap0=None):
        """Square section shaft: prof = [(half width, z), ...]; flat faces."""
        rings = []
        for h, z in prof:
            rings.append([(c[0] + math.cos(ang + a) * h * math.sqrt(2), c[1] + math.sin(ang + a) * h * math.sqrt(2), z)
                          for a in (-0.75 * math.pi, -0.25 * math.pi, 0.25 * math.pi, 0.75 * math.pi)])
        self.loft(rings, mat, cap1=cap1, cap0=cap0)

    def disc(self, c, r, z, mat, n=24, uv=None):
        self.poly([(c[0] + r * math.cos(TAU * i / n), c[1] + r * math.sin(TAU * i / n), z) for i in range(n)], mat, (0, 0, 1))


# ------------------------------------------------------------------------------------------------------------ terrain
class Ground:
    """The game's terrain: raw heights (where props are placed) and the blurred ones the ground is drawn from."""

    def __init__(self):
        d = os.path.join(REPO, "public", "data")
        with open(os.path.join(d, "terrain.json"), encoding="utf-8") as f:
            self.m = json.load(f)
        self.raw = np.fromfile(os.path.join(d, "terrain.bin"), dtype="<f4").reshape(self.m["depth"], self.m["width"]).astype(float)
        a = self.raw                                      # same three box passes as src/nature/terrain.ts smoothed(3.5)
        r = round((math.sqrt(4 * 3.5 ** 2 + 1) - 1) / 2)
        for _ in range(3):
            for ax in (1, 0):
                p = np.pad(a, [(r + 1, r) if k == ax else (0, 0) for k in (0, 1)], mode="edge")
                c = np.cumsum(p, axis=ax)
                n = a.shape[ax]
                a = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, range(0, n), axis=ax)) / (2 * r + 1)
        self.smooth = a

    def at(self, grid, e, n):
        gx, gz = (e - self.m["minX"]) / self.m["cell"], (-n - self.m["minZ"]) / self.m["cell"]
        ix, iz = int(gx), int(gz)
        fx, fz = gx - ix, gz - iz
        return ((grid[iz, ix] * (1 - fx) + grid[iz, ix + 1] * fx) * (1 - fz)
                + (grid[iz + 1, ix] * (1 - fx) + grid[iz + 1, ix + 1] * fx) * fz)

    def top(self, pos):
        """f(u, v) -> height of the higher of the two grounds at campus-grid (u, v) from pos, relative to raw ground
        at pos (the height of the prop's origin)."""
        z0 = self.at(self.raw, *pos)
        c, s = math.cos(dims.THETA), math.sin(dims.THETA)

        def f(u, v):
            e, n = pos[0] + u * c - v * s, pos[1] + u * s + v * c
            return max(self.at(self.raw, e, n), self.at(self.smooth, e, n)) - z0
        return f

    def plane(self, pos, half_u, half_v, c=(0.0, 0.0), lift=0.03):
        """(z0, zu, zv): the plane z = z0 + zu * u + zv * v that follows the ground over a rectangle and lies at least
        `lift` above it everywhere."""
        f = self.top(pos)
        pts = [(c[0] + half_u * i / 6, c[1] + half_v * j / 6) for i in range(-6, 7) for j in range(-6, 7)]
        A = np.array([(1.0, u, v) for u, v in pts])
        h = np.array([f(u, v) for u, v in pts])
        k = np.linalg.lstsq(A, h, rcond=None)[0]
        k[0] += float(np.max(h - A @ k)) + lift
        return tuple(float(x) for x in k)


# ------------------------------------------------------------------------------------------------------------- output
FRAME = footprint.Frame((0.0, 0.0), dims.THETA)


def empties(points, frame=FRAME):
    """{name: (u, v, z)} -> Blender empties in the world frame."""
    out = []
    for name, (u, v, z) in points.items():
        o = bpy.data.objects.new(name, None)
        o.empty_display_size = 0.2
        x, y = frame.grid_to_blender(u, v)
        o.location = (x, y, z)
        scene.collection("empties").objects.link(o)
        out.append(o)
    return out


def emit(name, build, lib, frame=FRAME, marks=None, max_tris=15000, max_bytes=600_000, lod1_tris=None):
    """build(lod) -> Mesh. Writes <name>.glb and <name>_lod1.glb, reads both back and checks them against the budget.
    marks: empties for the full model. Returns the LOD0 objects."""
    keep = None
    for lod in (0, 1):
        m = build(lod)
        coll = scene.collection("%s_lod%d" % (name, lod))
        main = m.to_object(frame, lib.materials, coll, tex_scale=lib.tex_scale)
        objs = list(m.objects)
        marksobj = empties(marks, frame) if (marks and lod == 0) else []
        path = os.path.join(OUT, name + (".glb" if lod == 0 else "_lod1.glb"))
        os.makedirs(OUT, exist_ok=True)
        gltf.export_glb(path, objs + marksobj, image_quality=82)
        rep = gltf.inspect(path)
        gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
        overlap = gltf.check_uv(rep)
        names = {n["name"] for n in rep["nodeTransforms"]}
        want = {o.name for o in objs + marksobj}
        if not want <= names:
            raise RuntimeError("%s: nodes lost in the export: %s" % (name, sorted(want - names)))
        row = dict(name=os.path.basename(path), tris=rep["triangles"], draws=rep["primitives"], bytes=rep["bytes"],
                   gpu_mb=round(rep["textureMemoryMB"], 1), textures=len(rep["textures"]), size=rep["bbox"]["size"],
                   ymin=rep["bbox"]["min"][1], overlap=round(overlap * 100, 3))
        REPORT.append(row)
        print("[props] %(name)s  %(tris)d tris  %(draws)d draws  %(bytes)d bytes  %(textures)d tex %(gpu_mb)s MB gpu  size %(size)s" % row)
        cap = max_tris if lod == 0 else (lod1_tris or max(300, max_tris // 8))
        if rep["triangles"] > cap or rep["bytes"] > max_bytes:
            raise RuntimeError("%s over budget: %d triangles (max %d), %d bytes (max %d)" % (path, rep["triangles"], cap, rep["bytes"], max_bytes))
        if lod == 0:
            keep = objs
        else:
            for o in objs:
                o.hide_render = True
                o.hide_viewport = True
    return keep


def save(name):
    scene.save_blend(os.path.join(HERE, name + ".blend"))


def shots(prefix, cams, size=(960, 540), samples=24, sun=(48.0, 200.0), ground="#8d877d", ground_z=0.0, exposure=-3.0):
    """Preview stills on the CPU. cams: {name: (eye uvz, target uvz, lens)} in the campus grid."""
    render.sky(sun_elevation=sun[0], sun_azimuth=sun[1])
    if ground:
        render.ground(color=ground, z=ground_z)
    for k, (eye, at, lens) in cams.items():
        e, t = FRAME.grid_to_blender(eye[0], eye[1]), FRAME.grid_to_blender(at[0], at[1])
        cam = render.camera("cam_" + k, (e[0], e[1], eye[2]), (t[0], t[1], at[2]), lens=lens)
        render.still(os.path.join(TMP, "%s_%s.png" % (prefix, k)), cam, mode="cpu", size=size, samples=samples, exposure=exposure)
