"""Step 1 of a bake: cut the model into flat charts, scatter sample points over them, gather what stands around.

    python tools/bake/charts.py <work folder> <building id> [--lod1]

Reads  <work>/model/ (dump.mjs) and the game's own data.    Writes  <work>/charts.npz  and  <work>/scene.npz.
Everything is in the model's frame: meters, +X east, +Y up, -Z north, origin at the entry's anchor.
"""
import json
import os
import sys

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
AROUND = 150.0          # meters around the building's box in which neighbors and terrain block the sky
MOST_SAMPLES = 1_300_000


def load_model(folder):
    with open(os.path.join(folder, "model.json"), encoding="utf-8") as f:
        info = json.load(f)
    get = lambda n, w: np.fromfile(os.path.join(folder, n), np.float32).reshape(-1, 3, w)
    return info, get("pos.f32", 3).astype(np.float64), get("nrm.f32", 3).astype(np.float64)


def face_normals(p):
    c = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    a = np.linalg.norm(c, axis=1)
    return c / np.maximum(a, 1e-12)[:, None], a / 2


def cut(p, fn, prim):
    """Chart number per triangle: neighbors over a shared edge that lie in one plane (and in one primitive)."""
    _, v = np.unique(np.rint(p.reshape(-1, 3) * 500).astype(np.int64), axis=0, return_inverse=True)
    v = v.reshape(-1, 3)
    n = len(p)
    a, b = v[:, [0, 1, 2]].ravel(), v[:, [1, 2, 0]].ravel()
    tri = np.repeat(np.arange(n), 3)
    key = np.minimum(a, b).astype(np.int64) * (v.max() + 1) + np.maximum(a, b)
    order = np.argsort(key, kind="stable")
    k, t = key[order], tri[order]
    # Compare each triangle at an edge with the next few there: more than two meet where boxes touch.
    rows, cols = [], []
    for step in (1, 2, 3):
        i = np.nonzero(k[step:] == k[:-step])[0]
        x, y = t[i], t[i + step]
        flat = (fn[x] * fn[y]).sum(1) > 0.99985
        same = np.abs((fn[x] * (p[y].mean(1) - p[x, 0])).sum(1)) < 0.004
        ok = flat & same & (prim[x] == prim[y])
        rows.append(x[ok])
        cols.append(y[ok])
    r, c = np.concatenate(rows), np.concatenate(cols)
    _, chart = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)), directed=False)
    shared = np.zeros(n * 3, bool)
    for step in (1, 2, 3):
        i = np.nonzero(k[step:] == k[:-step])[0]
        same = chart[t[i]] == chart[t[i + step]]
        shared[order[i[same]]] = True
        shared[order[i[same] + step]] = True
    return chart, ~shared.reshape(-1, 3)


def frames(p, fn, area, chart, nc):
    """Two axes per chart that give the smallest box around it. Returns u, v axes, the corner and the size."""
    n0 = np.zeros((nc, 3))
    np.add.at(n0, chart, fn * area[:, None] + fn * 1e-9)
    n0 /= np.linalg.norm(n0, axis=1)[:, None]
    ref = np.where(np.abs(n0[:, [1]]) > 0.95, [[1.0, 0, 0]], [[0, 1.0, 0]])
    a = np.cross(ref, n0)
    a /= np.linalg.norm(a, axis=1)[:, None]
    b = np.cross(n0, a)
    corner, owner = p.reshape(-1, 3), np.repeat(chart, 3)
    order = np.argsort(owner, kind="stable")
    start = np.searchsorted(owner[order], np.arange(nc))
    q = corner[order]
    x, y = (q * a[owner[order]]).sum(1), (q * b[owner[order]]).sum(1)

    def box(angle):
        c, s = np.cos(angle), np.sin(angle)
        o = owner[order]
        X, Y = x * c[o] + y * s[o], -x * s[o] + y * c[o]
        lo = np.stack([np.minimum.reduceat(X, start), np.minimum.reduceat(Y, start)], 1)
        hi = np.stack([np.maximum.reduceat(X, start), np.maximum.reduceat(Y, start)], 1)
        return lo, hi - lo

    best = np.zeros(nc)
    size = box(best)[1]
    cost = (size[:, 0] + 0.02) * (size[:, 1] + 0.02) * 0.995      # walls keep level axes unless another angle is clearly better
    for steps in (np.arange(5, 90, 5), np.arange(-4, 5), np.array([-0.6, -0.4, -0.2, 0.2, 0.4, 0.6]), np.array([-0.1, 0.1])):
        base = best.copy()
        for d in steps:
            t = base + np.radians(d)
            s = box(t)[1]
            c = (s[:, 0] + 0.02) * (s[:, 1] + 0.02)
            better = c < cost - 1e-9
            cost[better] = c[better]
            best[better] = t[better]
    lo, size = box(best)
    c, s = np.cos(best)[:, None], np.sin(best)[:, None]
    return a * c + b * s, -a * s + b * c, lo, size


def scatter(p, vn, fn, area, chart, rim, step):
    """Sample points: evenly over every triangle, and along the rim of each chart, where shade changes fastest."""
    rng = np.random.default_rng(7)
    edge = np.linalg.norm(p[:, [1, 2, 0]] - p, axis=2)
    count = np.maximum(1, np.ceil(area / step ** 2)).astype(int)
    count = np.maximum(count, np.minimum(400, np.ceil(edge.max(1) / (2.5 * step)).astype(int)))
    t = np.repeat(np.arange(len(p)), count)
    i = np.arange(len(t)) - np.repeat(np.cumsum(count) - count, count)
    shift = rng.random((len(p), 2))
    r = np.modf(shift[t] + (i[:, None] + 1) * np.array([0.7548776662466927, 0.5698402909980532]))[0]
    flip = r.sum(1) > 1
    r[flip] = 1 - r[flip]
    lone = count[t] == 1
    r[lone] = 1 / 3
    w = np.c_[1 - r.sum(1), r]
    size = area[t] / count[t]

    ti, ei = np.nonzero(rim & (edge > 0.02))
    length = edge[ti, ei]
    m = np.maximum(1, np.ceil(length / step)).astype(int)
    tt, ee = np.repeat(ti, m), np.repeat(ei, m)
    j = np.arange(len(tt)) - np.repeat(np.cumsum(m) - m, m)
    f = (j + 0.5) / np.repeat(m, m)
    height = 2 * area[tt] / np.maximum(edge[tt, ee], 1e-9)
    inset = np.minimum(0.02 / np.maximum(height, 1e-9), 0.33)
    we = np.zeros((len(tt), 3))
    row = np.arange(len(tt))
    we[row, ee] = (1 - f) * (1 - inset)
    we[row, (ee + 1) % 3] = f * (1 - inset)
    we[row, (ee + 2) % 3] = inset
    t, w = np.concatenate([t, tt]), np.concatenate([w, we])
    size = np.concatenate([size, np.repeat(length / m, m) * 0.35 * step])
    pos = (p[t] * w[:, :, None]).sum(1)
    n = (vn[t] * w[:, :, None]).sum(1)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    odd = (n * fn[t]).sum(1) < 0.2           # normals that disagree with the face they belong to
    n[odd] = fn[t[odd]]
    return t, pos, n, size


# ---------- what stands around ----------

def terrain():
    with open(os.path.join(ROOT, "public/data/terrain.json"), encoding="utf-8") as f:
        meta = json.load(f)
    return meta, np.fromfile(os.path.join(ROOT, "public/data/terrain.bin"), np.float32).reshape(meta["depth"], meta["width"])


def ground_at(meta, h, x, z):
    fx = np.clip((x - meta["minX"]) / meta["cell"], 0, meta["width"] - 1.001)
    fz = np.clip((z - meta["minZ"]) / meta["cell"], 0, meta["depth"] - 1.001)
    ix, iz = fx.astype(int), fz.astype(int)
    tx, tz = fx - ix, fz - iz
    return (h[iz, ix] * (1 - tx) + h[iz, ix + 1] * tx) * (1 - tz) + (h[iz + 1, ix] * (1 - tx) + h[iz + 1, ix + 1] * tx) * tz


def terrain_mesh(meta, h, anchor, lo, hi):
    c = meta["cell"]
    x0, x1 = (max(0, int((lo[0] + anchor[0] - AROUND - meta["minX"]) / c)), min(meta["width"] - 1, int((hi[0] + anchor[0] + AROUND - meta["minX"]) / c)))
    z0, z1 = (max(0, int((lo[2] + anchor[2] - AROUND - meta["minZ"]) / c)), min(meta["depth"] - 1, int((hi[2] + anchor[2] + AROUND - meta["minZ"]) / c)))
    ix, iz = np.meshgrid(np.arange(x0, x1 + 1), np.arange(z0, z1 + 1))
    v = np.stack([meta["minX"] + ix * c - anchor[0], h[iz, ix] - anchor[1], meta["minZ"] + iz * c - anchor[2]], -1).reshape(-1, 3)
    w = x1 - x0 + 1
    i = (np.arange(z1 - z0)[:, None] * w + np.arange(x1 - x0)).ravel()
    return v, np.concatenate([np.stack([i, i + w, i + 1], 1), np.stack([i + 1, i + w, i + w + 1], 1)])


def extrude(polygon, y0, y1):
    """Walls and top of an outline with its courtyards."""
    shape = shapely.make_valid(shapely.Polygon(polygon["outer"], [h for h in polygon.get("holes") or [] if len(h) > 2]))
    vs, fs, n = [], [], 0
    for one in shapely.get_parts(shape):
        if one.geom_type != "Polygon" or one.area < 0.5:
            continue
        tri = np.array([t.exterior.coords[:3] for t in shapely.get_parts(shapely.constrained_delaunay_triangles(one))])
        if abs(sum(shapely.area(shapely.polygons(tri))) - one.area) > 0.01 * one.area:
            raise SystemExit("[charts] an outline next door could not be triangulated")
        vs.append(np.stack([tri[..., 0], np.full(tri.shape[:2], y1), tri[..., 1]], -1).reshape(-1, 3))
        fs.append(np.arange(len(tri) * 3).reshape(-1, 3) + n)
        n += len(tri) * 3
        for ring in [one.exterior, *one.interiors]:
            p = np.array(ring.coords)[:-1]
            k = len(p)
            i, j = np.arange(k), (np.arange(k) + 1) % k
            vs.append(np.concatenate([np.stack([p[:, 0], np.full(k, y), p[:, 1]], 1) for y in (y0, y1)]))
            fs.append(np.concatenate([np.stack([i, j, j + k], 1), np.stack([i, j + k, i + k], 1)]) + n)
            n += 2 * k
    return (np.concatenate(vs), np.concatenate(fs)) if vs else (np.zeros((0, 3)), np.zeros((0, 3), int))


def volumes(b):
    """What the game draws for an entry without a model (entryVolumes in src/app/extrude.ts): its outline, or its parts
    where they cover most of it."""
    area = lambda q: shapely.Polygon(q["outer"], q.get("holes") or []).area
    base, parts = b["baseY"], [q for q in b.get("parts") or [] if q["height"] > q["minHeight"] + 0.05]
    out = []
    if sum(area(q["footprint"]) for q in parts if q["minHeight"] < 0.5) < 0.8 * sum(area(q) for q in b["footprint"]) or not parts:
        top = max(3, min(q["height"] for q in parts)) if parts and b.get("heightSource") == "building:part" else b["height"]
        out += [(q, base - 1.5, base + top) for q in b["footprint"]]
    return out + [(q["footprint"], base + q["minHeight"] if q["minHeight"] > 0.05 else base - 1.5, base + q["height"]) for q in parts]


def neighbors(manifest, me, lo, hi, models):
    """Buildings around: other hand-made models as their far version, everything else as the boxes the game draws."""
    ax = np.array(me["anchor"], float)
    vs, fs, n, names = [], [], 0, []
    for b in manifest["buildings"]:
        if b["id"] == me["id"]:
            continue
        rings = [q["outer"] for q in b["footprint"]]
        xz = np.concatenate([np.array(r, float) for r in rings]) - ax[[0, 2]]
        gap = np.maximum(np.maximum(lo[[0, 2]] - xz.max(0), xz.min(0) - hi[[0, 2]]), 0)
        if np.hypot(*gap) > AROUND:
            continue
        parts = []
        if b["id"] in models:
            _, p, _ = load_model(models[b["id"]])
            parts.append((p.reshape(-1, 3) + np.array(b["anchor"], float), np.arange(len(p) * 3).reshape(-1, 3)))
        else:
            parts += [extrude(*q) for q in volumes(b)]
        for v, f in parts:
            vs.append(v - ax)
            fs.append(f + n)
            n += len(v)
        names.append(b.get("name") or b["id"])
    if not vs:
        return np.zeros((0, 3)), np.zeros((0, 3), int), names
    return np.concatenate(vs), np.concatenate(fs), names


def lamps(work, bid, p, area):
    """Lamp lenses, found by material and vertex colour as buildings.json describes them, so they survive a rebuild."""
    with open(os.path.join(ROOT, "blender/bake/buildings.json"), encoding="utf-8") as f:
        kinds = json.load(f).get(bid, {}).get("lamps", [])
    with open(os.path.join(work, "model/model.json"), encoding="utf-8") as f:
        prims = json.load(f)["prims"]
    col = np.fromfile(os.path.join(work, "model/col.f32"), np.float32).reshape(-1, 3)
    out = []
    for kind in kinds:
        hit = np.zeros(len(p), bool)
        for q in prims:
            if q["material"] == kind["material"]:
                hit[q["first"]:q["first"] + q["count"]] = True
        hit &= np.abs(col - kind["color"]).max(1) < 0.012
        ids = np.nonzero(hit)[0]
        if not len(ids):
            print(f"[charts] no lamp found for {kind}")
            continue
        c = p[ids].mean(1)
        from scipy.spatial import cKDTree
        pairs = cKDTree(c).query_pairs(1.2, output_type="ndarray")
        n, group = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(ids), len(ids))), directed=False)
        lens = np.bincount(group, area[ids]).mean()
        out.append({"triangles": ids.tolist(), "radiance": kind["intensity"] / lens})
        print(f"[charts] {n} lamps with {lens:.3f} m2 of lens each")
    with open(os.path.join(work, "lamps.json"), "w", encoding="utf-8") as f:
        json.dump(out, f)
    own = np.zeros(len(p), bool)
    for l in out:
        own[l["triangles"]] = True
    return own


def main():
    work, bid = sys.argv[1], sys.argv[2]
    far = "--lod1" in sys.argv
    info, p, vn = load_model(os.path.join(work, "model"))
    fn, area = face_normals(p)
    lens = lamps(work, bid, p, area)
    prim = np.zeros(len(p), int)
    baked = np.zeros(len(p), bool)
    for i, q in enumerate(info["prims"]):
        s = slice(q["first"], q["first"] + q["count"])
        prim[s] = i
        baked[s] = q["alpha"] != "BLEND"             # see-through glass keeps the plain light
    ids = np.nonzero(baked & (area > 1e-9))[0]
    P, VN, FN, A = p[ids], vn[ids], fn[ids], area[ids]
    chart, rim = cut(P, FN, prim[ids])
    nc = chart.max() + 1
    u, v, corner, size = frames(P, FN, A, chart, nc)

    step = 0.8 if far else 0.22
    while True:
        t, pos, nrm, weight = scatter(P, VN, FN, A, chart, rim, step)
        if len(t) <= MOST_SAMPLES:
            break
        step *= 1.12
    with open(os.path.join(ROOT, "public/data/manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    me = next(b for b in manifest["buildings"] if b["id"] == bid)
    anchor = np.array(me["anchor"], float)
    meta, h = terrain()
    under = pos[:, 1] + anchor[1] < ground_at(meta, h, pos[:, 0] + anchor[0], pos[:, 2] + anchor[2]) - 0.01
    lo, hi = p.reshape(-1, 3).min(0), p.reshape(-1, 3).max(0)
    tv, tf = terrain_mesh(meta, h, anchor, lo, hi)
    with open(os.path.join(work, "neighbors.json"), encoding="utf-8") as f:
        models = json.load(f)
    nv, nf, names = neighbors(manifest, me, lo, hi, models)
    np.savez(os.path.join(work, "charts.npz"), triangles=len(p), ids=ids, chart=chart, u=u, v=v, corner=corner, size=size,
             s_tri=t, s_pos=pos.astype(np.float32), s_nrm=nrm.astype(np.float32), s_area=weight.astype(np.float32), s_under=under, s_lens=lens[ids][t])
    np.savez(os.path.join(work, "scene.npz"), tv=tv.astype(np.float32), tf=tf.astype(np.int32), nv=nv.astype(np.float32), nf=nf.astype(np.int32))
    print(f"[charts] {len(p)} triangles, {nc} charts, {len(t)} samples {step:.2f} m apart ({under.mean() * 100:.1f} % under the ground); around: {', '.join(names) or 'nothing'}")


if __name__ == "__main__":
    main()
