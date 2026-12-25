"""Shared build and preview steps for city_hall, science_building and central_classroom.

Each build.py keeps its measured numbers and shapes; this file turns a geo.Mesh into GLBs, writes override.json and
renders CPU previews on the measured ground between plain blocks for the neighbours. All textures are made in code.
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
    raw = paths.scratch("three_buildings", name + "_raw.glb")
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
    xs = np.arange(ax - half_size, ax + half_size + 0.1, step)
    zs = np.arange(az - half_size, az + half_size + 0.1, step)
    X, Z = np.meshgrid(xs, zs)
    H = np.nan_to_num(ras.nearest(X, Z) - YZERO - base, nan=0.0) - 0.02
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
    R.ground(2400.0, z=-1.2)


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
    Writes one contact sheet .tmp/three_buildings/<name><tag>.jpg."""
    terrain(ax, az, base, 160.0, 1.0, patches=patches)
    neighbours(ax, az, base, skip)
    out = os.path.join(paths.REPO, ".tmp", "three_buildings", "views")
    files = []
    for label, (ex, ez, eh, tx, tz, th, lens, saz, sel) in views.items():
        R.sky(sun_elevation=sel, sun_azimuth=saz)
        cam = R.camera("cam_" + label, (ex - ax, az - ez, eh), (tx - ax, az - tz, th), lens=lens)
        f = os.path.join(out, "%s_%s%s.png" % (name, label, tag))
        files.append(R.still(f, cam, mode="cpu", size=size, samples=samples, exposure=-3.55, look="AgX - Medium High Contrast", threads=threads))
    return R.sheet(files, paths.scratch("three_buildings", "%s%s.jpg" % (name, tag)), labels=list(views), cols=cols, cell=(size[0] * 2 // 3, size[1] * 2 // 3))
