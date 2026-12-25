"""Shared build steps for the three garages, the Industrial Studies Building and the Administration Building: a mesh with a
colour per face corner (tint x shade under the decks), four textured or plain materials, export, structure.json, previews.
Copied and trimmed from sweeney_hall/kit.py.
"""
import json
import math
import os
import re
import subprocess

import bpy
import numpy as np

from lib import footprint, geo, gltf, lidar, mats, paths, render as R, scene, texgen

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(HERE, "pack.mjs")
YZERO = 26.33                                     # NAVD88 height of world Y = 0
TRACK = "garages"


def lin(c):
    return tuple(float(x) for x in texgen.to_linear(texgen.rgb(c)))


# ------------------------------------------------------------------------------------------------ mesh
class CMesh(geo.Mesh):
    """geo.Mesh with a colour per face corner: self.tint (set with .c("#rrggbb")) times self.shade(point, normal)."""

    def __init__(self, name, lod=0):
        super().__init__(name, lod)
        self.tint, self.fcol, self.shade = (1.0, 1.0, 1.0), [], None

    def c(self, color):
        self.tint = lin(color)
        return self

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        super().face(idx, mat, smooth, uv, isl)
        t = self.tint
        if self.shade is None:
            self.fcol.append([t] * len(idx))
            return
        pts = [self.verts[i] for i in idx]
        n = geo.norm(geo.newell(pts))
        self.fcol.append([tuple(x * f for x in t) for f in (self.shade(p, n) for p in pts)])

    def to_object(self, frame, materials, collection=None, tex_scale=None):
        ob = super().to_object(frame, materials, collection, tex_scale)
        me = ob.data
        flat = np.array([x for f in self.fcol for c in f for x in (c[0], c[1], c[2], 1.0)], dtype=np.float32)
        if len(flat) != 4 * len(me.loops):
            raise RuntimeError("%s: %d colours for %d loops" % (ob.name, len(flat) // 4, len(me.loops)))
        ca = me.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="CORNER")
        ca.data.foreach_set("color", flat)
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = 0
        return ob

    def fold(self, table):
        """Far model: merge materials ({from: to}) so it needs fewer draw calls."""
        self.fmat = [self.slot(table.get(self.mats[i], self.mats[i])) for i in self.fmat]
        used = sorted(set(self.fmat))
        self.mats = [self.mats[i] for i in used]
        self.fmat = [used.index(i) for i in self.fmat]
        self._slot = {n: i for i, n in enumerate(self.mats)}


# ------------------------------------------------------------------------------------------------ materials
def tinted(name, files=None, rough=0.85, metal=0.0, strength=0.8, normal=True):
    """Texture (or white) times the vertex colour."""
    m = mats.pbr(name, base=files["base"] if files else None, normal=files.get("normal") if files and normal else None, color="#ffffff",
                 tint="#ffffff" if files else None, roughness=rough, metallic=metal, normal_strength=strength)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Color"
    if files:
        mix = next(n for n in nt.nodes if n.type == "MIX")
        nt.links.new(col.outputs["Color"], next(s for s in mix.inputs if s.identifier == "B_Color"))
    else:
        nt.links.new(col.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def half(files, folder, name):
    im = bpy.data.images.load(files["base"], check_existing=True)
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1, :, :3].reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))
    return dict(files, base=texgen.write_png(os.path.join(folder, name + "_far.png"), a))


def library(prefix, folder, far=False):
    """conc and deck are textured; paint, metal and lamp are plain; glass mirrors the sky. The far set has three."""
    conc = texgen.save_set(texgen.concrete(512, 4.0, "#f1f0ec", 4, mottle=0.05, pits=0.35), folder, "conc", normal_strength=0.8)
    deck = texgen.save_set(texgen.concrete(1024, 9.0, "#eeede8", 9, mottle=0.10, pits=0.25), folder, "deck", normal_strength=0.6)
    lib = mats.Library()
    if far:
        lib.add(tinted(prefix + "_concrete_far", half(conc, folder, "conc"), 0.88, normal=False), conc["meters"])
        lib.add(tinted(prefix + "_concrete_deck_far", half(deck, folder, "deck"), 0.9, normal=False), deck["meters"])
        lib.glass(prefix + "_glass_far", "#26323a", 0.12, 0.7)
        names = {"conc": "concrete_far", "deck": "concrete_deck_far", "glass": "glass_far"}
    else:
        lib.add(tinted(prefix + "_concrete", conc, 0.88), conc["meters"])
        lib.add(tinted(prefix + "_concrete_deck", deck, 0.9, strength=0.6), deck["meters"])
        lib.add(tinted(prefix + "_paint", None, 0.7))
        lib.add(tinted(prefix + "_metal", None, 0.5, 0.25))
        lamp = mats.flat(prefix + "_lamp", "#f4f1e6", 0.4, emission="#fff1d6", emission_strength=6.0)
        lamp["night"] = "windows"                                                  # src/light/models.ts: fades in at dusk
        lib.add(lamp)
        lib.glass(prefix + "_glass", "#26323a", 0.08, 0.7)
        names = dict({k: k for k in ("paint", "metal", "lamp", "glass")}, conc="concrete", deck="concrete_deck")
    return {k: lib.materials[prefix + "_" + v] for k, v in names.items()}, {k: lib.tex_scale[prefix + "_" + v] for k, v in names.items() if prefix + "_" + v in lib.tex_scale}


FAR = {"paint": "conc", "metal": "conc", "lamp": "conc"}


# ------------------------------------------------------------------------------------------------- output
def export(track_file, name, objs):
    path = os.path.join(paths.MODELS_LANDMARKS, name + ".glb")
    raw = paths.scratch(TRACK, name + "_raw.glb")
    gltf.export_glb(raw, objs, compression=None, image_quality=88, extra={"export_extras": True, "export_vertex_color": "MATERIAL"})
    r = subprocess.run(["node", PACK, raw, path, track_file], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    line = {"triangles": rep["triangles"], "drawCalls": rep["primitives"], "MB": round(rep["bytes"] / 1e6, 2), "textureMemoryMB": round(rep["textureMemoryMB"], 1)}
    print("[export] %s %s bbox within %.3f m" % (name, line, worst))
    return line


def write_json(folder, file, data, indent=1):
    text = json.dumps(data, indent=indent)
    num = r"(-?[\d.]+)"
    for n in (6, 3, 2):
        text = re.sub(r"\[\s+" + r",\s+".join([num] * n) + r"\s+\]", lambda m: "[" + ",".join(m.groups()) + "]", text)
    with open(os.path.join(folder, file), "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def override(base, name, rings, **more):
    model = {"path": "models/landmarks/%s.glb" % name, "lod1Path": "models/landmarks/%s_lod1.glb" % name}
    return dict({"baseY": base, "model": model, "collision": {"type": "polygons", "polygons": rings}}, **more)


def frame_of(entry):
    ring = [tuple(p) for p in entry["footprint"][0]["outer"]]
    return footprint.Frame((entry["anchor"][0], entry["anchor"][2]), footprint.grid_angle(ring))


def letters(m, text, wf, s, z, size, mat, depth=0.04, align="CENTER", back=0.0):
    """Plain raised letters on a wall: s = anchor along the wall, z = baseline, standing `depth` proud of offset `back`."""
    if m.lod:
        return
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body, cu.size, cu.align_x, cu.resolution_u = text, size, align, 2
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = ob.to_mesh()
    vs = [tuple(v.co) for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons]
    edges = {(f[i], f[(i + 1) % len(f)]) for f in fs for i in range(len(f))}
    for f in fs:
        m.poly([wf.P(s + vs[i][0], z + vs[i][1], back + depth) for i in f], mat, wf.n3())
    for a, b in edges:
        if (b, a) not in edges:
            pa, pb = vs[a], vs[b]
            m.poly([wf.P(s + pa[0], z + pa[1], back), wf.P(s + pb[0], z + pb[1], back), wf.P(s + pb[0], z + pb[1], back + depth), wf.P(s + pa[0], z + pa[1], back + depth)], mat)
    ob.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)


class Structure:
    """structure.json in world meters from grid coordinates and heights above baseY."""

    def __init__(self, building, fr, base):
        self.b, self.fr, self.base = building, fr, base
        self.d = {"building": building, "floors": [], "walls": [], "blocks": [], "terrain": []}

    def g(self, u, v):
        return [round(c, 3) + 0.0 for c in self.fr.grid_to_game(u, v)]

    def ring(self, r):
        if len(r) == 4 and not isinstance(r[0], (tuple, list)):
            u0, u1, v0, v1 = r
            r = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        return [self.g(*p) for p in r]

    def y(self, z):
        return round(z + self.base, 3)

    def level(self, z, slope):
        if slope is None:
            return {"y": self.y(z)}
        p, za, q, zb = slope
        return {"slope": self.g(*p) + [self.y(za)] + self.g(*q) + [self.y(zb)]}

    def floor(self, name, ring, z=0.0, slope=None, riser=None):
        f = {"id": name, "ring": self.ring(ring)}
        f.update(self.level(z, slope))
        if riser:
            f["riser"] = round(riser, 3)
        self.d["floors"].append(f)

    def ground(self, name, ring, z=0.0, slope=None):
        t = {"name": name, "ring": self.ring(ring)}
        t.update(self.level(z, slope))
        self.d["terrain"].append(t)

    def wall(self, p, q, lo, hi):
        self.d["walls"].append(self.g(*p) + self.g(*q) + [self.y(lo), self.y(hi)])

    def block(self, ring, lo, hi):
        self.d["blocks"].append({"ring": self.ring(ring), "lo": self.y(lo), "hi": self.y(hi)})


# ------------------------------------------------------------------------------------------------- preview
def terrain(ax, az, base, half_size, step, patches=(), color="#8d8a80"):
    ras = lidar.Raster("ground")
    xs = np.arange(round(ax) - half_size, round(ax) + half_size + 0.1, step)     # the nodes of the game terrain
    zs = np.arange(round(az) - half_size, round(az) + half_size + 0.1, step)
    X, Z = np.meshgrid(xs, zs)
    H = np.nan_to_num(ras.nearest(X, Z) - YZERO - base, nan=0.0)
    for p in patches:                                            # as pipeline/structures.py applies them
        ring = p["ring"]
        xx, zz = [q[0] for q in ring], [q[1] for q in ring]
        for j, i in zip(*np.nonzero((X > min(xx)) & (X < max(xx)) & (Z > min(zz)) & (Z < max(zz)))):
            x, z = float(X[j, i]), float(Z[j, i])
            if footprint.point_in_ring(x, z, ring):
                if "slope" in p:
                    x0, z0, y0, x1, z1, y1 = p["slope"]
                    t = ((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2)
                    H[j, i] = y0 + (y1 - y0) * min(1.0, max(0.0, t)) - base
                else:
                    H[j, i] = p["y"] - base
    w = len(xs)
    P = [(X[j, i] - ax, az - Z[j, i], float(H[j, i])) for j in range(len(zs)) for i in range(w)]
    F = [(j * w + i, (j + 1) * w + i, (j + 1) * w + i + 1, j * w + i + 1) for j in range(len(zs) - 1) for i in range(w - 1)]
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(P, [], F)
    me.materials.append(mats.flat("preview_paving", color, 1.0))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    ob = bpy.data.objects.new("preview_terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    R.ground(2400.0, z=-4.0)


def neighbours(ax, az, base, skip, reach=220.0):
    with open(paths.MANIFEST, encoding="utf-8") as f:
        man = json.load(f)["buildings"]
    V, F = [], []
    for b in man:
        if b["id"] in skip or math.hypot(b["anchor"][0] - ax, b["anchor"][2] - az) > reach or b.get("kind") == "roof":
            continue
        z0, h = b["baseY"] - base, b.get("height") or 5.0
        for p in b["footprint"]:
            ring = [(x - ax, az - z) for x, z in p["outer"]]
            n, k = len(ring), len(V)
            V += [(x, y, z0 - 0.5) for x, y in ring] + [(x, y, z0 + h) for x, y in ring]
            F += [(k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i) for i in range(n)] + [tuple(range(k + n, k + 2 * n))]
    me = bpy.data.meshes.new("preview_blocks")
    me.from_pydata(V, [], F)
    me.materials.append(mats.flat("preview_block", "#b9b3a6", 0.9))
    ob = bpy.data.objects.new("preview_blocks", me)
    bpy.context.scene.collection.objects.link(ob)


def shoot(name, fr, base, views, skip, patches=(), tag="", samples=14, size=(960, 600), cols=2):
    """views: {label: (eye u, v, height, look u, v, height, lens, sun bearing in grid degrees from +v, sun elevation)}."""
    ax, az = fr.ax, fr.az
    terrain(ax, az, base, 130.0, 1.0, patches)
    neighbours(ax, az, base, skip)
    out = paths.scratch(TRACK, "views", "x")[:-1]
    files = []
    for label, (eu, ev, eh, tu, tv, th, lens, saz, sel) in views.items():
        R.sky(sun_elevation=sel, sun_azimuth=saz)
        cam = R.camera("cam_" + label, (*fr.grid_to_blender(eu, ev), eh), (*fr.grid_to_blender(tu, tv), th), lens=lens)
        files.append(R.still(os.path.join(out, "%s_%s%s.png" % (name, label, tag)), cam, mode="cpu", size=size, samples=samples, exposure=-3.55,
                             look="AgX - Medium High Contrast", threads=10))
    return R.sheet(files, paths.scratch(TRACK, "%s%s.jpg" % (name, tag)), labels=list(views), cols=cols, cell=size)
