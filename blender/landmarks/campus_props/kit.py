"""Helpers shared by the campus prop scripts: a geo.Mesh with a colour palette, empties, terrain, export and preview.

Palette. Small parts (bronze, granite, dark joints, roof metal ...) would each cost a draw call as a material of their
own. They share one material instead: an image of big one-colour blocks plus a roughness/metalness image. A face picks
its block by name: any material name listed in PALETTE works in every geo.Mesh builder. A face samples one point in the
middle of its block, so the smallest mip level is never used and blocks of 8 px are enough: 64 px, 0.02 MB.

Far models. The game keeps the light version of every prop on the GPU, wherever the player is, and each prop loads a
copy of its own. So the light versions carry no texture but the palette: FAR gives each textured material its mean
colour there, and one light version is one draw call and 0.04 MB instead of 3 to 17 MB.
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
    "ball": ("#8a5a30", 0.16, 0.0), "slot": ("#231f1b", 0.9, 0.0), "wet_stone": ("#8d7c5e", 0.35, 0.0),
    "joint": ("#6d655b", 0.95, 0.0), "roof": ("#4a4f50", 0.45, 0.35), "roof_rib": ("#3d4142", 0.45, 0.35),
    "capband": ("#38332f", 0.7, 0.0), "mullion": ("#3a3a38", 0.5, 0.2), "tile_green": ("#5f8574", 0.4, 0.0),
    "tile_cream": ("#ddd2b6", 0.5, 0.0), "letter": ("#3f362c", 0.5, 0.4), "plaque": ("#33302d", 0.4, 0.3),
    "foot": ("#a39d92", 0.9, 0.0), "lens": ("#f2ead6", 0.35, 0.0), "red_line": ("#96494a", 0.7, 0.0),
    "blue_line": ("#4b6f93", 0.7, 0.0), "drain": ("#3a3a3a", 0.6, 0.3), "steel": ("#b9bcbd", 0.35, 0.8),
    "dark_tile": ("#5e7a78", 0.3, 0.0), "soil": ("#4a3d30", 1.0, 0.0),
}
# textured material: (its mean colour, roughness). Library.add_set checks the colours.
FAR = {
    "plaster": ("#e1dac9", 0.9), "green_tile": ("#336952", 0.34),
    "slab_ochre": ("#bca067", 0.8), "slab_turquoise": ("#509c90", 0.8), "slab_cream": ("#cfc5ae", 0.8),
    "cast_stone": ("#cfc2a0", 0.8), "plinth_stone": ("#b28f52", 0.8), "cube_stone": ("#9e9387", 0.8), "flagstone": ("#908780", 0.78),
    "ring_paver": ("#b3ada4", 0.85), "ring_border": ("#978c7d", 0.85), "ring_wet": ("#635c50", 0.85), "bowl_stone": ("#bbbe9d", 0.6),
    "precast": ("#c2b4a3", 0.86), "gate_brick": ("#794238", 0.9),
}
PALETTE.update({"far_" + k: (c, r, 0.0) for k, (c, r) in FAR.items()})
PALETTE.update({"far_water": ("#3f5a57", 0.05, 0.0), "far_glass": ("#54646c", 0.12, 0.6),
                "far_niche_west": ("#a1734f", 0.45, 0.0), "far_niche_east": ("#8f6146", 0.45, 0.0), "far_jamb": ("#6f8798", 0.45, 0.0)})
_NAMES = sorted(PALETTE)
_GRID = 8
_CELL = 8
assert len(_NAMES) <= _GRID ** 2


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


class Library(mats.Library):
    def add_set(self, name, files, tint=None, **kw):
        out = super().add_set(name, files, tint=tint, **kw)
        im = bpy.data.images.load(self.sets[name]["base"], check_existing=True)
        px = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(px)
        mean = texgen.to_linear(px.reshape(-1, 4)[:, :3].astype(float)).mean(axis=0)
        if tint:
            mean = mean * texgen.to_linear(np.array(texgen.rgb(tint)))
        mean = np.where(mean <= 0.0031308, mean * 12.92, 1.055 * np.maximum(mean, 1e-9) ** (1 / 2.4) - 0.055)
        if name in FAR and np.abs(mean - np.array(texgen.rgb(FAR[name][0]))).max() > 0.02:
            raise RuntimeError('kit.FAR["%s"] should be "#%02x%02x%02x"' % (name, *(int(round(float(c) * 255)) for c in mean)))
        return out


def save_set(ts, name, base=1, normal=1):
    """texgen.save_set with images shrunk by a whole number: texture memory is what the props are shortest of.
    normal=0: no normal map."""
    def shrunk(k):
        def pool(a):
            a = np.broadcast_to(np.asarray(a, dtype=float), ts.base.shape[:2] + np.shape(a)[2:]) if np.ndim(a) else a
            return a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, *a.shape[2:]).mean(axis=(1, 3)) if np.ndim(a) else a
        return texgen.TexSet(pool(ts.base), pool(ts.height), pool(ts.rough), ts.meters)
    files = texgen.save_set(shrunk(base), TEX, name, normal=False)
    if normal:
        files["normal"] = texgen.write_png(os.path.join(TEX, name + "_normal.png"), shrunk(normal).normal(1.0))
    return files


def library():
    """A fresh Library that already holds the palette material."""
    lib = Library()
    b, o = _palette_images()
    lib.add(bpy.data.materials.get("palette") or mats.pbr("palette", base=b, orm=o))
    return lib


class Mesh(geo.Mesh):
    """geo.Mesh whose builders accept palette colour names as material names."""

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if self.lod == 1 and mat not in PALETTE:
            mat = "far_" + mat
        if mat in PALETTE:
            uv = [palette_uv(mat)] * len(idx)
            mat = "palette"
        super().face(idx, mat, smooth, uv, isl)

    def geo_face(self, pts, mat, uv):
        """A flat face with ready-made UVs (copying faces from another Mesh)."""
        super().face([self.vert(p) for p in pts], mat, False, uv, None)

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

    def close_seams(self):
        """Where a corner of one face lies in the middle of another face's edge, give that edge the corner too. Without
        it the two round differently on screen and the sky shines through as a line of dots."""
        pts = np.unique(np.round(np.array(self.verts), 6), axis=0)
        added = 0
        for f, idx in enumerate(self.faces):
            ring, uv, isl, changed = [], [], [], False
            fuv, fisl = self.fuv[f], self.fisl[f]
            flat = fisl[1] if isinstance(fisl, tuple) else None
            mix = lambda a, b, t: tuple(x + (y - x) * t for x, y in zip(a, b))      # noqa: E731
            for i, a in enumerate(idx):
                j = (i + 1) % len(idx)
                pa, pb = np.array(self.verts[a]), np.array(self.verts[idx[j]])
                d = pb - pa
                ll = float(d @ d)
                ring.append(a)
                uv.append(fuv[i] if fuv else None)
                isl.append(flat[i] if flat else None)
                if ll < 1e-6:
                    continue
                t = ((pts - pa) @ d) / ll
                edge = 5e-4 / math.sqrt(ll)
                on = (t > edge) & (t < 1 - edge)
                near = pts[on][np.linalg.norm(pts[on] - pa - t[on][:, None] * d, axis=1) < 1e-4]
                for q in sorted(near.tolist(), key=lambda q: float((np.array(q) - pa) @ d)):
                    k = float((np.array(q) - pa) @ d) / ll
                    ring.append(self.vert(q))
                    uv.append(mix(fuv[i], fuv[j], k) if fuv else None)
                    isl.append(mix(flat[i], flat[j], k) if flat else None)
                    changed = True
                    added += 1
            if changed:
                self.faces[f] = tuple(ring)
                self.fuv[f] = uv if fuv else None
                self.fisl[f] = (fisl[0], isl) if flat else fisl
        return added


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
        """f(u, v) -> height of the drawn (blurred) ground at campus-grid (u, v) from pos, relative to the raw ground at
        pos (the height of the prop's origin). Pads follow the drawn ground only: the raw one is up to 15 cm off it, and
        a pad that also cleared the raw one stood on a dark step. The drawn triangles rise up to 4.4 cm over this
        field round the arch, 3.6 cm on the Tower Lawn and 0.4 cm at the paseo fountain (measured in the game), which
        is what the lifts of the pads are for."""
        z0 = self.at(self.raw, *pos)
        c, s = math.cos(dims.THETA), math.sin(dims.THETA)

        def f(u, v):
            e, n = pos[0] + u * c - v * s, pos[1] + u * s + v * c
            return self.at(self.smooth, e, n) - z0
        return f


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
        m.close_seams()
        coll = scene.collection("%s_lod%d" % (name, lod))
        main = m.to_object(frame, lib.materials, coll, tex_scale=lib.tex_scale)
        objs = list(m.objects)
        marksobj = empties(marks, frame) if (marks and lod == 0) else []
        path = os.path.join(OUT, name + (".glb" if lod == 0 else "_lod1.glb"))
        os.makedirs(OUT, exist_ok=True)
        gltf.export_glb(path, objs + marksobj, image_quality=82)
        rep = gltf.inspect(path)
        if lod == 1 and rep["primitives"] != 1:
            raise RuntimeError("%s_lod1: %d draw calls, should be one" % (name, rep["primitives"]))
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
