"""Olympic Black Power Statue ("Victory Salute", 2005, by Rigo 23) - our own model, built from an empty scene.

    node tools/blender.mjs blender/landmarks/statue/build.py                 full build: .blend, .glb, _lod1.glb
    node tools/blender.mjs blender/landmarks/statue/build.py -- --size 1024  quicker look at everything
    ... -- --dump .tmp/statue/built.npz                                      also save plain meshes for the overlay tool

Outputs: blender/landmarks/statue/statue.blend (+ textures/), public/models/landmarks/statue.glb and statue_lod1.glb.
Frame: +X east, +Y north, +Z up; both men face north; origin in the middle of the podium on the ground. No reference photo is
read here; every number comes from measure.py and the shape files.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))

import numpy as np  # noqa: E402

import bake  # noqa: E402
import inlay  # noqa: E402
import looks  # noqa: E402
import meshing  # noqa: E402
import podium  # noqa: E402
import sdf  # noqa: E402
from lib import gltf, paths, scene  # noqa: E402

ARGS = paths.script_args()


def opt(name, default=None):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


SIZE = int(opt("--size", 2048))
FAST = float(opt("--coarse", 1.0))
TEX = os.path.join(HERE, "textures")
OUT = os.path.join(paths.MODELS_LANDMARKS, "statue.glb")
OUT1 = os.path.join(paths.MODELS_LANDMARKS, "statue_lod1.glb")
T0 = time.time()


def log(*a):
    print("[statue %6.1fs]" % (time.time() - T0), *a, flush=True)


HALVES = [(0, 1, 0.12), (0, -1, 0.12)]
SIX = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]


def figures():
    """Surfaces of every body part, tiles planted, facets pressed in: name -> (V, T, painter, budgets)."""
    out = []
    for p in looks.parts():
        V, T = sdf.polygonize(p.field, p.lo, p.hi, p.h * FAST)
        p.paint.plant(V, T, p.seed)
        if hasattr(p.paint, "facet"):
            V = p.paint.facet(V, sdf.gradient(p.field, V.astype(np.float32)))
        out.append((p, V, T))
        log("%-11s %7d triangles" % (p.name, len(T)))
    # arms go on inside sleeves, shirts under jackets: drop what no one can see
    keep = meshing.seen([(V, T) for _, V, T in out], podium.shapes().values())
    out = [(p, *meshing.drop_crumbs(V, T[k])) for (p, V, T), k in zip(out, keep)]
    log("hidden faces removed: " + ", ".join("%s %.0f%%" % (p.name, 100 * (1 - k.mean())) for (p, _, _), k in zip(out, keep)))
    return out


def assemble(dense, budget, size, name, lod1=False):
    """Decimate, unwrap, bake. Returns the object and its maps."""
    m = meshing.Model()
    ranges = []
    total = sum(p.budget for p, _, _ in dense)
    first = 0
    for p, V, T in dense:
        v, t = meshing.decimate(V, T, int(p.budget * budget / total), p.weight(V) if p.weight and not lod1 else None)
        ch = meshing.charts(v, t, p.dirs or HALVES, min_area=0.02 if lod1 else 0.006)
        dens = np.full(len(t), p.density) if np.isscalar(p.density) else p.density(v[t].mean(1))
        m.add(p.name, v, t, ch, dens, p.sharp)
        ranges.append((p, v, t, first)); first += len(t)
    o = m.build(name, size, margin_px=4 if lod1 else 6)
    P3, N3, U3 = m.corners()
    at = bake.Atlas(P3, N3, U3, size, 2)
    log("%s: %d triangles, %d patches, atlas %.0f%% full, %d overlapping texels, %.0f texels per meter" % (
        name, first, m.nc, at.coverage() * 100, at.overlap, np.sqrt((at.tri >= 0).sum() / 4 / meshing.face_normals(m.Vn, m.Tn)[1].sum())))
    for p, v, t, f in ranges:
        p.paint.bind(v, t, f)
    owner = np.concatenate([np.full(len(t), i, np.int32) for i, (_, _, t, _) in enumerate(ranges)])

    def shade(tri, P, N):
        n = len(P)
        col, rough, metal, nrm = np.empty((n, 3), np.float32), np.empty(n, np.float32), np.empty(n, np.float32), np.empty((n, 3), np.float32)
        own = owner[tri]
        for i in np.unique(own):
            k = np.nonzero(own == i)[0]
            col[k], rough[k], metal[k], nrm[k] = ranges[i][0].paint.shade(tri[k], P[k], N[k])
        return col, rough, metal, nrm

    maps = at.run(shade)
    log(name, "baked")
    return o, maps


def stand(size, lod1=False):
    m = meshing.Model()
    first = 0
    ranges = []
    for name, (V, T) in podium.shapes().items():
        N, _ = meshing.face_normals(V, T)
        ch = meshing.charts(V, T, SIX, smooth=0, min_area=0.0)
        m.add(name, V, T, ch, podium.density(V[T].mean(1), N) * (0.5 if name == "p_core" else 1.0), 30)
        ranges.append(name); first += len(T)
    o = m.build("statue_stand_lod1" if lod1 else "statue_stand", size, margin_px=4)
    P3, N3, U3 = m.corners()
    at = bake.Atlas(P3, N3, U3, size, 2)
    log("stand: %d triangles, atlas %.0f%% full, %d overlapping texels" % (first, at.coverage() * 100, at.overlap))
    maps = at.run(lambda t, P, N: inlay.shade(P, N))
    return o, maps


def main():
    scene.reset()
    dense = figures()
    body, bm = assemble(dense, looks.BUDGET, SIZE, "statue_figures")
    base, sm = stand(SIZE // 2)
    body.data.materials.append(bake.material("statue_figures", *bake.maps_to_images(bm, "statue_figures", TEX, (SIZE, int(SIZE * 0.71875), int(SIZE * 0.375)))))
    base.data.materials.append(bake.material("statue_stand", *bake.maps_to_images(sm, "statue_stand", TEX, (SIZE // 2, SIZE // 4, SIZE // 8))))
    meshing.lightmap_uv([body, base])
    log("second UV set packed")

    low, lm = assemble(dense, looks.BUDGET_LOD1, SIZE // 4, "statue_figures_lod1", lod1=True)
    base1, sm1 = stand(SIZE // 8, lod1=True)
    # far away the tiles are smaller than a pixel: no normal map, only their average color and gloss
    for o, mm, n in ((low, lm, "statue_figures_lod1"), (base1, sm1, "statue_stand_lod1")):
        rough = np.clip(mm["rough"] + 0.12, 0, 1)
        mm = dict(mm, rough=rough)
        k = mm["color"].shape[0]
        c, nn, r = bake.maps_to_images(mm, n, TEX, (k, None, k // 2))
        o.data.materials.append(bake.material(n, c, None, r))
    if "--dump" in ARGS:
        z = {}
        for o in (body, base, low, base1):
            V, T = meshing.arrays(o.data)
            z[o.name + ".v"], z[o.name + ".t"] = V.astype(np.float32), T
        np.savez(opt("--dump"), **z)

    near, far = scene.collection("statue"), scene.collection("statue_lod1")
    for o, c in ((body, near), (base, near), (low, far), (base1, far)):
        scene.link(o, c)
    for path, objs in ((OUT, [body, base]), (OUT1, [low, base1])):
        gltf.export_glb(path, objs, compression="meshopt", image_format="WEBP", image_quality=int(opt("--quality", 88)))
        rep = gltf.inspect(path)
        worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
        print(gltf.summary(rep)); log("bounding box matches within %.4f m" % worst)
    far.hide_render = True
    size = scene.save_blend(os.path.join(HERE, "statue.blend"))
    log("statue.blend %.1f MB, done" % (size / 1048576))


main()
