"""Hammer Theatre Center (OSM w26174501), from an empty scene.

    node tools/blender.mjs blender/landmarks/hammer_theatre/build.py

writes hammer_theatre.blend, override.json, structure.json, dims.json, textures/ and two GLBs in public/models/landmarks.
Shape: model.py. Materials and helpers: ../dining_commons/kit.py. Pictures: ../dining_commons/preview.py."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "dining_commons")))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import kit  # noqa: E402
import model as M  # noqa: E402
from lib import footprint, paths, scene, texgen  # noqa: E402

FLATS = {
    "blue": ("#213c64", 0.5, 0.1), "trim": ("#1f365c", 0.5, 0.1), "navy": ("#172030", 0.6, 0.1), "inner": ("#2f3d56", 0.6, 0.0),
    "joint": ("#131b28", 0.9, 0.0), "frame": ("#22262b", 0.45, 0.3), "door_metal": ("#343a41", 0.45, 0.3), "steel": ("#9a9fa1", 0.4, 0.5),
    "white": ("#e4e2da", 0.55, 0.0), "yellow": ("#f0cf1c", 0.5, 0.0), "cream": ("#e6dfca", 0.6, 0.0), "pink": ("#d4589b", 0.5, 0.0),
    "sky": ("#4c9bd4", 0.5, 0.0), "arc": ("#d2553f", 0.5, 0.0), "redline": ("#b52a33", 0.5, 0.0), "teal": ("#12966f", 0.45, 0.0),
    "lime": ("#8ed233", 0.35, 0.0), "olive": ("#77705f", 0.9, 0.0), "awning": ("#17181a", 0.9, 0.0), "led": ("#172a86", 0.35, 0.0),
    "band": ("#3a55b4", 0.5, 0.0), "poster0": ("#c8703c", 0.5, 0.0), "poster1": ("#3f7fb5", 0.5, 0.0), "poster2": ("#2b3140", 0.5, 0.0),
    "poster3": ("#d9a62a", 0.5, 0.0), "roof": ("#b0ac9b", 0.92, 0.0), "unit": ("#a9adab", 0.55, 0.2), "roll": ("#6b665c", 0.6, 0.2),
}


def ribs(folder):
    """Corrugated sheet: 4 ribs across, neutral grey so a tint gives the colour. The valleys are a little darker."""
    os.makedirs(folder, exist_ok=True)
    w, h, size = 256, 64, M.RIB
    x = (np.arange(w) + 0.5) / w * 4.0 % 1.0
    k = np.clip((np.abs(x - 0.5) - 0.17) / 0.16, 0.0, 1.0)
    prof = 1.0 - k * k * (3 - 2 * k)                              # flat crest, sloping sides, flat valley
    height = np.tile(prof * 0.028, (h, 1))
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * size / w)
    n = np.stack([-dx, np.zeros_like(dx), np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    texgen.write_png(os.path.join(folder, "rib_normal.png"), n * 0.5 + 0.5)
    g = np.tile(0.66 + 0.26 * prof, (h, 1))
    texgen.write_png(os.path.join(folder, "rib_base.png"), np.repeat(g[..., None], 3, -1))
    return float(np.mean(texgen.to_linear(g)))


def tint(target, mean):
    c = np.clip(texgen.to_linear(texgen.rgb(target)) / mean, 0.0, 1.0)
    return "#%02x%02x%02x" % tuple(int(round(float(v) * 255)) for v in texgen.to_srgb(c))


def picture_tint(file, target):
    """Tint that brings the average of a texture to a colour."""
    img = bpy.data.images.load(file)
    px = np.array(img.pixels[:], dtype=np.float64).reshape(-1, img.channels)[:, :3]
    bpy.data.images.remove(img)
    return tint(target, texgen.to_linear(px).mean(0))


def main():
    t0 = time.time()
    scene.reset()
    mean = ribs(paths.landmark(M.NAME, "textures"))
    textured = {
        "rib": ((M.NAME, "rib_base.png"), (M.NAME, "rib_normal.png"), M.RIB, tint("#23406b", mean), 0.6, "#23406b"),
        "ribgrey": ((M.NAME, "rib_base.png"), (M.NAME, "rib_normal.png"), M.RIB, tint("#8b9092", mean), 0.5, "#8b9092"),
        "conc": (("dwight_bentel_hall", "concrete_base.png"), ("dwight_bentel_hall", "concrete_normal.png"), 4.8, picture_tint(paths.landmark("dwight_bentel_hall", "textures", "concrete_base.png"), "#a09f99"), 0.88, "#a09f99"),
        "stucco": (("rec_center", "conc.png"), None, 4.0, "#9a9284", 0.92, "#8c8578"),
    }
    b = footprint.building(M.OSM_ID)
    fr, base = footprint.Frame(b["anchor"], M.ANGLE), b["manifest"]["baseY"]
    k = kit.Kit(M.NAME, FLATS, textured, glass="#1d272e")
    lib = k.library()
    budgets = {}
    for lod in (0, 1):
        s = "_lod1" if lod else ""
        m = k.mesh(M.NAME + s, lod)
        M.build(m)
        budgets[M.NAME + s] = k.export(m, fr, lib, M.NAME + s, os.path.join(paths.MODELS_LANDMARKS, M.NAME + s + ".glb"))
        if lod:
            for o in m.objects:
                o.hide_render = o.hide_viewport = True
    g = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]  # noqa: E731
    y = lambda z: round(base + z, 3)  # noqa: E731
    path = "models/landmarks/%s.glb"
    oid = "w%d" % M.OSM_ID
    kit.dump(HERE, "override.json", {oid: {
        "baseY": base, "height": M.BROOF, "model": {"path": path % M.NAME, "lod1Path": path % (M.NAME + "_lod1")},
        "collision": {"type": "polygons", "polygons": [[g(q) for q in r] for r in M.collision()]}}})
    floors, walls, blocks, terrain = M.structure()
    fl = []
    for n, r, z, sl, riser in floors:
        f = {"id": n, "ring": [g(q) for q in r]}
        f.update({"slope": [*g(sl[0]), y(sl[1]), *g(sl[2]), y(sl[3])], "riser": round(riser, 3)} if sl else {"y": y(z)})
        fl.append(f)
    kit.dump(HERE, "structure.json", {
        "building": oid, "floors": fl, "walls": [[*g(a), *g(c), y(lo), y(hi)] for a, c, lo, hi in walls],
        "blocks": [{"ring": [g(q) for q in r], "lo": y(lo), "hi": y(hi)} for r, lo, hi in blocks],
        "terrain": [{"name": n, "ring": [g(q) for q in r], "y": y(z)} for n, r, z in terrain]})
    doors = [{"name": n, "x": g((u, v))[0], "z": g((u, v))[1], "bearingDeg": brg, "width": round(w, 2), "floorY": y(a), "topY": y(z)}
             for n, u, v, brg, w, a, z in M.DOORS]
    kit.dump(HERE, "dims.json", {"id": oid, "baseY": base, "doors": doors, "guessed": M.GUESSED, "budgets": budgets})
    for d in doors:
        print("[ht] door", d)
    scene.save_blend(os.path.join(HERE, M.NAME + ".blend"))
    print("[ht] done in %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
