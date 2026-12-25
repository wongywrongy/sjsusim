"""Build and preview steps for duncan_hall and sweeney_hall (copied from city_hall/kit.py, plus railings, letters and
structure.json). All textures are made in code.
"""
import json
import math
import os
import subprocess

import bpy
import numpy as np

from lib import footprint, geo, gltf, lidar, mats, paths, render as R, scene, texgen

PACK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pack.mjs")
YZERO = 26.33                                     # NAVD88 height of world Y = 0


# ------------------------------------------------------------------------------------------------ materials
def half(a):
    h, w = a.shape[:2]
    return a.reshape(h // 2, 2, w // 2, 2, -1).mean(axis=(1, 3))


def library(prefix, specs, folder, far=False):
    """specs: {key: dict(tex=TexSet or None, color, tint, rough, metal, emit, night, normal, far=other key)}.
    Returns ({key: material}, {key: size in meters}). The far set drops normal maps and halves the images."""
    out, size = {}, {}
    for k, s in specs.items():
        if far and s.get("far"):
            continue
        name = "%s_%s%s" % (prefix, k, "_far" if far else "")
        base = normal = None
        ts = s.get("tex")
        if ts is not None:
            img = half(ts.base) if far else ts.base
            base = texgen.write_png(os.path.join(folder, k + ("_far" if far else "") + ".png"), img)
            if s.get("normal") and not far:
                normal = texgen.write_png(os.path.join(folder, k + "_normal.png"), ts.normal(s["normal"]))
            size[k] = ts.meters
        m = mats.pbr(name, color=s.get("color", "#cccccc"), base=base, normal=normal, tint=s.get("tint"), roughness=s.get("rough", 0.8),
                     metallic=s.get("metal", 0.0), emission=s.get("emit"), emission_strength=s.get("power", 1.0))
        for key, v in (s.get("extras") or {}).items():
            m[key] = v
        out[k] = m
    if far:
        for k, s in specs.items():
            if s.get("far"):
                out[k] = out[s["far"]]
                if s["far"] in size:
                    size[k] = size[s["far"]]
    return out, size


def merge_far(mesh, specs):
    """The far model folds some materials into others (specs[key]["far"]), so it needs fewer draw calls."""
    for k, s in specs.items():
        if s.get("far") and k in mesh.mats:
            a, b = mesh.mats.index(k), mesh.slot(s["far"])
            mesh.fmat = [b if i == a else i for i in mesh.fmat]
    used = sorted(set(mesh.fmat))
    mesh.mats = [mesh.mats[i] for i in used]
    mesh.fmat = [used.index(i) for i in mesh.fmat]
    mesh._slot = {n: i for i, n in enumerate(mesh.mats)}


# ------------------------------------------------------------------------------------------------- output
def export(track_file, name, objs, extras=False):
    """Float GLB from Blender, packed by pack.mjs. Returns a budget line."""
    path = os.path.join(paths.MODELS_LANDMARKS, name + ".glb")
    raw = paths.scratch("duncan_sweeney", name + "_raw.glb")
    gltf.export_glb(raw, objs, compression=None, image_quality=88, extra={"export_extras": True} if extras else None)
    r = subprocess.run(["node", PACK, raw, path, track_file], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    line = {"triangles": rep["triangles"], "drawCalls": rep["primitives"], "MB": round(rep["bytes"] / 1048576, 2), "textureMemoryMB": round(rep["textureMemoryMB"], 1)}
    print("[export] %s %s bbox within %.3f m" % (name, line, worst))
    return line


def write_json(folder, file, data):
    text = json.dumps(data, indent=1)
    import re

    text = re.sub(r"\[\s+(-?[\d.]+),\s+(-?[\d.]+)\s+\]", r"[\1,\2]", text)
    text = re.sub(r"\[\s+(-?[\d.]+),\s+(-?[\d.]+),\s+(-?[\d.]+)\s+\]", r"[\1,\2,\3]", text)
    with open(os.path.join(folder, file), "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def game(fr, ring):
    return [[round(c, 2) + 0.0 for c in fr.grid_to_game(*q)] for q in ring]


def override(base, name, rings, **more):
    """One entry of override.json. rings: collision outlines in world meters."""
    model = {"path": "models/landmarks/%s.glb" % name, "lod1Path": "models/landmarks/%s_lod1.glb" % name}
    model.update(more.pop("model", {}))
    return dict({"baseY": base, "model": model, "collision": {"type": "polygons", "polygons": rings}}, **more)


# ------------------------------------------------------------------------------------------------- preview
def terrain(ax, az, base, half_size=200.0, step=2.5, color="#8d8a80", patches=()):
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
    for p in patches:                             # terrain patches of a structure.json
        inside = np.zeros(X.shape, dtype=bool)
        ring = p["ring"]
        for (xa, za), (xb, zb) in zip(ring, ring[1:] + ring[:1]):
            if za != zb:
                inside ^= ((za > Z) != (zb > Z)) & (X < (xb - xa) * (Z - za) / (zb - za) + xa)
        if "slope" in p:
            x0, z0, y0, x1, z1, y1 = p["slope"]
            t = np.clip(((X - x0) * (x1 - x0) + (Z - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2), 0, 1)
            y = y0 + (y1 - y0) * t
        else:
            y = p["y"]
        H = np.where(inside, y - base - 0.02, H)
    w = len(xs)
    P = [(X[j, i] - ax, az - Z[j, i], float(H[j, i])) for j in range(len(zs)) for i in range(w)]
    F = [(j * w + i, (j + 1) * w + i, (j + 1) * w + i + 1, j * w + i + 1) for j in range(len(zs) - 1) for i in range(w - 1)]
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(P, [], F)
    me.materials.append(mats.flat("preview_paving", color, 1.0))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    ob = bpy.data.objects.new("preview_terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    R.ground(2400.0, z=-3.2)


def neighbours(ax, az, base, skip, reach=260.0):
    """Plain blocks from the manifest, so the previews show what stands in front and behind."""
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


def shoot(name, ax, az, base, views, skip, tag="", samples=16, size=(960, 640), cols=3, threads=10, patches=()):
    """views: {label: (eye x, z, height above base, look x, z, height, lens, sun azimuth, sun elevation)} in world meters.
    Writes one contact sheet .tmp/duncan_sweeney/<name><tag>.jpg."""
    terrain(ax, az, base, 160.0, 1.0, patches=patches)
    neighbours(ax, az, base, skip)
    out = os.path.join(paths.REPO, ".tmp", "duncan_sweeney", "views")
    files = []
    for label, (ex, ez, eh, tx, tz, th, lens, saz, sel) in views.items():
        R.sky(sun_elevation=sel, sun_azimuth=saz)
        cam = R.camera("cam_" + label, (ex - ax, az - ez, eh), (tx - ax, az - tz, th), lens=lens)
        f = os.path.join(out, "%s_%s%s.png" % (name, label, tag))
        files.append(R.still(f, cam, mode="cpu", size=size, samples=samples, exposure=-3.55, look="AgX - Medium High Contrast", threads=threads))
    return R.sheet(files, paths.scratch("duncan_sweeney", "%s%s.jpg" % (name, tag)), labels=list(views), cols=cols, cell=(size[0] * 2 // 3, size[1] * 2 // 3))


# ------------------------------------------------------------------------------------------------- shared parts
def frame_of(entry):
    """The building's grid frame from its manifest outline; works for relations too."""
    ring = [tuple(p) for p in entry["footprint"][0]["outer"]]
    return footprint.Frame((entry["anchor"][0], entry["anchor"][2]), footprint.grid_angle(ring))


def railing(m, p, q, z, mat, h=1.07, post=1.8, picket=0.15, rails=(1.07, 0.12), t=0.045, z1=None):
    """Railing from p to q (u, v); z = foot at p, z1 = foot at q when it slopes. picket 0: rails and posts only."""
    if m.lod:
        return
    wf = geo.WF(p, q)
    z1 = z if z1 is None else z1

    def bar(s0, s1, a0, a1, w):                                  # a sloped flat bar, 4 long sides
        za, zb = z + (z1 - z) * s0 / wf.L, z + (z1 - z) * s1 / wf.L
        c = [[wf.P(s, zz + a, o) for o, a in ((-w, a0), (w, a0), (w, a1), (-w, a1))] for s, zz in ((s0, za), (s1, zb))]
        for i, n in ((0, (0, 0, -1)), (1, wf.n3()), (2, (0, 0, 1)), (3, geo.mul(wf.n3(), -1))):
            j = (i + 1) % 4
            m.poly([c[0][i], c[0][j], c[1][j], c[1][i]], mat, n)

    for r in rails:
        bar(0.0, wf.L, r - t, r, t / 2)
    n = max(1, round(wf.L / post))
    for i in range(n + 1):
        s = min(max(wf.L * i / n, t / 2), wf.L - t / 2)
        zz = z + (z1 - z) * s / wf.L
        m.wbox(wf, s - t / 2, s + t / 2, -t / 2, t / 2, zz - 0.12, zz + max(rails) - 0.01, mat, skip="TB")
    if picket:
        k = max(1, round(wf.L / picket))
        for i in range(1, k):
            s = wf.L * i / k
            zz = z + (z1 - z) * s / wf.L
            m.wbox(wf, s - 0.008, s + 0.008, -0.008, 0.008, zz + min(rails) - 0.01, zz + max(rails) - t + 0.005, mat, skip="TB")


def letters(m, text, wf, s, z, size, mat, depth=0.03, align="CENTER"):
    """Plain raised letters on a wall: s = anchor along the wall, z = baseline."""
    if m.lod:
        return
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body, cu.size, cu.align_x, cu.resolution_u = text, size, align, 3
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = ob.to_mesh()
    vs = [tuple(v.co) for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons]
    count = {}
    for f in fs:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            count[(a, b)] = 1
    for f in fs:
        m.poly([wf.P(s + vs[i][0], z + vs[i][1], depth) for i in f], mat, wf.n3())
    for (a, b) in count:
        if (b, a) not in count:
            pa, pb = vs[a], vs[b]
            m.poly([wf.P(s + pa[0], z + pa[1], 0), wf.P(s + pb[0], z + pb[1], 0), wf.P(s + pb[0], z + pb[1], depth), wf.P(s + pa[0], z + pa[1], depth)], mat)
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
            f["riser"] = riser
        self.d["floors"].append(f)

    def ground(self, name, ring, z=0.0, slope=None):
        t = {"name": name, "ring": self.ring(ring)}
        t.update(self.level(z, slope))
        self.d["terrain"].append(t)

    def wall(self, p, q, lo, hi):
        self.d["walls"].append(self.g(*p) + self.g(*q) + [self.y(lo), self.y(hi)])

    def block(self, ring, lo, hi):
        self.d["blocks"].append({"ring": self.ring(ring), "lo": self.y(lo), "hi": self.y(hi)})
