"""Where the corner's ground is littered, dirty, worn, wet, overgrown and chipped: two mask pictures over the box.

    npx tsx labs/nature/tools/wear-heights.ts
    .venv/Scripts/python.exe -m pipeline.wear.masks       then pipeline/wear/pack.mjs

Everything follows from data: the finished ground (heights, surface classes), the building model's walls (structures.json),
trees, plants, doors. Row 0 is the smallest z.

  mask_a (2048 px)  r litter  g dirt  b puddle depth (0..25 mm)  a grass creeping over paving
  mask_b (1024 px)  r metres to a drop edge, + on the upper side (-0.4..0.4)  g terrace (exposed aggregate)  b damp  a cracked and settled
"""
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from . import site
from .surface import inside, sample

STEP = 0.05
X0, Z0 = site.BOX[0] - 2, site.BOX[1] - 2
W, D = 1880, 1780
OUT = "data/cache/wear"
PX = 90.0 / 2048
FILM = 0.009                               # deepest a puddle gets, metres
HARD = (2, 3, 4, 5, 8, 14)
SOFT = (0, 1, 12, 13, 17)


def noise(size, seed, octaves=3, gain=0.5):
    """Value noise over the grid, features `size` metres across, 0..1 with mean near 0.5."""
    rng = np.random.default_rng(seed)
    out, amp, tot = np.zeros((D, W)), 1.0, 0.0
    for _ in range(octaves):
        n = (int(D * STEP / size) + 4, int(W * STEP / size) + 4)
        g = rng.random(n)
        jj, ii = np.arange(D) * STEP / size + 1, np.arange(W) * STEP / size + 1
        rows = nd.map_coordinates(g, np.meshgrid(jj, ii, indexing="ij"), order=3, mode="nearest")
        out += amp * rows
        tot += amp
        amp *= gain
        size /= 2.1
    return np.clip(0.5 + (out / tot - 0.5) * 1.5, 0, 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def near(ring, m=0.0):
    xs, zs = [p[0] for p in ring], [p[1] for p in ring]
    return max(xs) > X0 - m and min(xs) < X0 + W * STEP + m and max(zs) > Z0 - m and min(zs) < Z0 + D * STEP + m


def load():
    h = np.fromfile("data/cache/wear_heights.f32", "<f4").reshape(D, W).astype(float)
    s = np.fromfile("data/cache/wear_surf.u8", np.uint8).reshape(D, W)
    gx, gz = np.meshgrid(X0 + (np.arange(W) + 0.5) * STEP, Z0 + (np.arange(D) + 0.5) * STEP)
    return h, s, gx, gz


def raster(ring, gx, gz):
    """Ring to a bool picture, touching only the cells of its bounding box."""
    out = np.zeros((D, W), bool)
    xs, zs = [p[0] for p in ring], [p[1] for p in ring]
    i0, i1 = max(0, int((min(xs) - X0) / STEP) - 1), min(W, int((max(xs) - X0) / STEP) + 2)
    j0, j1 = max(0, int((min(zs) - Z0) / STEP) - 1), min(D, int((max(zs) - Z0) / STEP) + 2)
    if i1 > i0 and j1 > j0:
        out[j0:j1, i0:i1] = inside(gx[j0:j1, i0:i1], gz[j0:j1, i0:i1], [tuple(p[:2]) for p in ring])
    return out


def solids(h, gx, gz):
    """(standing: anything rising over the ground, house: buildings only)"""
    st = json.load(open("public/data/structures.json", encoding="utf-8"))
    town = json.load(open("public/data/manifest.json", encoding="utf-8"))["buildings"]
    up, house, floor = np.zeros((D, W), bool), np.zeros((D, W), bool), np.zeros((D, W), bool)
    for s in st["structures"]:
        for b in s.get("blocks", []):
            if near(b["ring"]):
                r = raster(b["ring"], gx, gz)
                up |= r & (b["hi"] > h + 0.1)
                if b["hi"] > 5:
                    house |= r
        for f in s.get("floors", []):
            if near(f["ring"]) and ("y" in f or "slope" in f):
                floor |= raster(f["ring"], gx, gz)
    own = {s.get("building") for s in st["structures"]}
    for b in town:
        if b["id"] in own:
            continue
        for p in b["footprint"]:
            if near(p["outer"]):
                r = raster(p["outer"], gx, gz)
                up |= r
                house |= r
    return up, house, floor


def fill(h, wall):
    """Depth of water standing in the hollows (priority flood on a 0.2 m grid, walls keep the water in)."""
    import heapq
    k = 4
    y = h[: D // k * k, : W // k * k].reshape(D // k, k, W // k, k).mean((1, 3))
    no = wall[: D // k * k, : W // k * k].reshape(D // k, k, W // k, k).mean((1, 3)) > 0.5
    n, m = y.shape
    lvl = np.full((n, m), np.inf)
    seen = no.copy()
    q = []
    for j in range(n):
        for i in range(m):
            if not no[j, i] and (j in (0, n - 1) or i in (0, m - 1)):
                heapq.heappush(q, (y[j, i], j, i)); seen[j, i] = True; lvl[j, i] = y[j, i]
    while q:
        e, j, i = heapq.heappop(q)
        for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            a, b = j + dj, i + di
            if 0 <= a < n and 0 <= b < m and not seen[a, b]:
                seen[a, b] = True
                lvl[a, b] = max(e, y[a, b])
                heapq.heappush(q, (lvl[a, b], a, b))
    dep = np.where(np.isfinite(lvl) & ~no, lvl - y, 0)
    lv = np.where(np.isfinite(lvl) & ~no, lvl, np.nan)
    return dep, lv, k


def shortcuts(s, up, plants, gx, gz):
    """Where feet cut a corner of a lawn or bed: chords of 2 to 8 m that save much of the way round on paving."""
    k = 10                                                      # 0.5 m cells
    c = s[k // 2::k, k // 2::k]
    x, z = gx[k // 2::k, k // 2::k], gz[k // 2::k, k // 2::k]
    solid = nd.binary_dilation(up, iterations=4)[k // 2::k, k // 2::k]
    hard = np.isin(c, HARD) & ~solid
    soft = np.isin(c, SOFT) & ~solid
    n, m = c.shape
    idx = np.arange(n * m).reshape(n, m)
    a, b, w = [], [], []
    for dj, di in ((0, 1), (1, 0), (1, 1), (1, -1)):
        p = idx[: n - dj, max(0, -di): m - max(0, di)].ravel()
        q = idx[dj:, max(0, di): m + min(0, di)].ravel()
        ok = hard.ravel()[p] & hard.ravel()[q]
        a.append(p[ok]); b.append(q[ok]); w.append(np.full(ok.sum(), 0.5 * np.hypot(dj, di)))
    g = csr_matrix((np.concatenate(w), (np.concatenate(a), np.concatenate(b))), (n * m, n * m))
    rim = np.argwhere(hard & nd.binary_dilation(soft))
    pick = idx[rim[:, 0], rim[:, 1]]
    far = dijkstra(g, directed=False, indices=pick, limit=60)[:, pick]
    px, pz = x[rim[:, 0], rim[:, 1]], z[rim[:, 0], rim[:, 1]]
    crow = np.hypot(px[:, None] - px[None], pz[:, None] - pz[None])
    good = (crow > 2) & (crow < 8) & np.isfinite(far)
    gain = np.where(good, np.minimum(far, 60) - crow, 0)
    out = []
    order = np.argsort(-(gain / (crow + 3)).ravel())[:60000]
    for o in order:
        i, j = divmod(int(o), len(px))
        if gain[i, j] < 3 or i > j:
            continue
        t = np.linspace(0, 1, 24)
        lx, lz = px[i] + (px[j] - px[i]) * t, pz[i] + (pz[j] - pz[i]) * t
        ci, cj = np.clip(((lx - x[0, 0]) / 0.5 + 0.5).astype(int), 0, m - 1), np.clip(((lz - z[0, 0]) / 0.5 + 0.5).astype(int), 0, n - 1)
        if solid[cj, ci].any() or soft[cj, ci].mean() < 0.5:
            continue
        mx, mz = lx.mean(), lz.mean()
        if any(np.hypot(mx - q[4], mz - q[5]) < 7 for q in out):
            continue
        if len(plants) and np.hypot(plants[:, 0, None] - lx, plants[:, 1, None] - lz).min(1).__lt__(0.35).sum() > 1:
            continue
        out.append((px[i], pz[i], px[j], pz[j], mx, mz, float(gain[i, j])))
        if len(out) == 7:
            break
    return out


def plants_at():
    p = json.load(open("public/data/plants.json", encoding="utf-8"))["plants"]
    out = [np.c_[np.cumsum(v["x"]) / 100, np.cumsum(v["z"]) / 100] for v in p.values()]
    a = np.concatenate(out)
    return a[(a[:, 0] > X0 - 1) & (a[:, 0] < X0 + W * STEP + 1) & (a[:, 1] > Z0 - 1) & (a[:, 1] < Z0 + D * STEP + 1)]


def build():
    h, s, gx, gz = load()
    up, house, floor = solids(h, gx, gz)
    hard, soft, lawn = np.isin(s, HARD) & ~up, np.isin(s, SOFT) & ~up, (s == 1) & ~up
    dist = lambda m: nd.distance_transform_edt(~m) * STEP
    n1, n2, n3, n4 = noise(1.4, 1), noise(0.35, 2, 3), noise(4.5, 3), noise(0.16, 4, 2)
    trees = [t for t in json.load(open("public/data/trees.json", encoding="utf-8")) if X0 - 8 < t["x"] < X0 + W * STEP + 8 and Z0 - 8 < t["z"] < Z0 + D * STEP + 8]
    crown, trunk = np.zeros((D, W)), np.full((D, W), 9.0)
    for t in trees:
        r = np.hypot(gx - t["x"], gz - t["z"])
        crown = np.maximum(crown, 1 - smooth(0.55, 1.25, r / max(1.5, t["crownRadius"])))
        trunk = np.minimum(trunk, r)
    toBed, toLawn, toWall = dist(soft & ~lawn), dist(lawn), dist(up)
    # corners hold what the wind brings: much wall within an arm's length, from more than one side
    pocket = nd.gaussian_filter(up.astype(float), 0.45 / STEP)
    corner = smooth(0.5, 0.72, pocket) * (~up)
    # the foot of a step or a wall in the ground itself: lower side of a sudden change
    hi, lo = nd.maximum_filter(h, 5), nd.minimum_filter(h, 5)
    brk = (hi - lo > 0.06) & ~up
    upper = h > (hi + lo) / 2
    lowside, highside = brk & ~upper, brk & upper
    line = nd.binary_dilation(highside) & lowside
    toDrop = dist(line)
    foot = np.where(~upper | (toDrop > 0.15), 1 - smooth(0.03, 0.3, toDrop), 0) * (h < nd.maximum_filter(h, 13) - 0.05)

    plants = plants_at()
    cuts = shortcuts(s, up | floor, plants, gx, gz)
    path = np.zeros((D, W))
    for ax, az, bx, bz, *_ in cuts:
        l = np.hypot(bx - ax, bz - az)
        t = np.clip(((gx - ax) * (bx - ax) + (gz - az) * (bz - az)) / l**2, -0.08, 1.08)
        off = np.hypot(gx - ax - (bx - ax) * t, gz - az - (bz - az) * t) + (n1 - 0.5) * 0.5
        path = np.maximum(path, 1 - smooth(0.12, 0.62, off + (n2 - 0.5) * 0.25))
    pathOut = path * hard                                        # soil carried onto the paving where the path comes out

    # Bark stays within a hand or two of its bed (0.2 m), and off flights of steps altogether.
    litter = np.zeros((D, W))
    tread = dist(s == 14) < 0.2
    spill = (1 - smooth(0.0, 0.1 + 0.1 * n3, toBed)) * smooth(0.25, 0.65, n1) * hard
    litter = np.maximum(litter, spill * 0.95)
    litter = np.maximum(litter, corner * hard * (0.45 + 0.55 * n1))
    litter = np.maximum(litter, foot * hard * smooth(0.35, 0.75, n1) * 0.8)
    litter = np.maximum(litter, (1 - smooth(0.0, 0.16, toWall)) * smooth(0.45, 0.75, n1) * hard * 0.7)
    litter = np.maximum(litter, crown * hard * smooth(0.5, 0.85, n1 * 0.6 + n2 * 0.4) * 0.5)
    litter = np.maximum(litter, crown * lawn * smooth(0.4, 0.8, n1) * 0.5)
    litter = np.maximum(litter, (1 - smooth(0.25, 0.9, trunk)) * lawn * 0.9)

    litter[tread] = 0

    dirt = path * soft
    dirt = np.maximum(dirt, pathOut * 0.55)
    dirt = np.maximum(dirt, (1 - smooth(0.02, 0.35, toWall)) * hard * (0.25 + 0.55 * n1))
    dirt = np.maximum(dirt, foot * hard * (0.35 + 0.5 * n2))
    dirt = np.maximum(dirt, (1 - smooth(0.0, 0.7, np.minimum(toBed, toLawn))) * hard * (0.15 + 0.6 * n1 * n3 * 1.6))
    dirt = np.maximum(dirt, smooth(0.6, 0.85, n3 * 0.55 + n1 * 0.45) * hard * 0.4)

    # water
    bumps = np.clip(sample(np.load("data/cache/wear_bumps.npy").astype(float), gx, gz), -0.03, 0.03)
    dep, lvl, k = fill(h + np.where(hard & ~floor, bumps, 0), up)
    full = lambda a: nd.zoom(np.nan_to_num(a, nan=0.0), k, order=1)[:D, :W] if a.shape[0] * k == D else np.pad(nd.zoom(np.nan_to_num(a), k, order=1), ((0, D - a.shape[0] * k), (0, W - a.shape[1] * k)), mode="edge")
    # Every deep hollow has a drain at its lowest place and keeps no more than a film round it; pits are no ground at all.
    lab, n = nd.label(dep > 0.0005)
    drains = []
    for i in range(1, n + 1):
        m = lab == i
        top = dep[m].max()
        if top > 0.12:
            dep[m] = 0
            continue
        if top > 0.025:
            j0, i0 = np.argwhere(m & (dep == top))[0]
            a, b = int((j0 + 0.5) * k), int((i0 + 0.5) * k)
            x, z = X0 + (b + 0.5) * STEP, Z0 + (a + 0.5) * STEP
            if hard[a, b] and not floor[a, b] and not house[a, b] and all(np.hypot(x - q[0], z - q[1]) > 5 for q in drains):
                drains.append([round(x, 2), round(z, 2), round(float(top), 3)])
        dep[m] = np.maximum(0, dep[m] - max(0, top - FILM))
    water = full(nd.gaussian_filter(dep, 0.8))
    water = np.where(hard & (toWall > 0.03) & ~floor, water, 0)
    # a slab is not a mirror: 2 mm of unevenness decides the outline of a film of water
    water = np.maximum(0, water - 0.0015 + (n1 - 0.5) * 0.004 + (n2 - 0.5) * 0.0025) * (water > 0.0012)
    # what the sprinklers threw over the edge: damp paving beside lawns and some beds, running downhill
    gzh, gxh = np.gradient(nd.gaussian_filter(h, 6), STEP)
    wetSrc = (1 - smooth(0.05, 0.9 * n3 + 0.25, np.minimum(toLawn, toBed + 0.25))) * hard * smooth(0.42, 0.62, noise(6.0, 9, 2))
    damp = wetSrc.copy()
    sl = np.hypot(gxh, gzh) + 1e-4
    jj, ii = np.meshgrid(np.arange(D, dtype=float), np.arange(W, dtype=float), indexing="ij")
    cur = wetSrc * smooth(0.55, 0.8, n2)
    for step in range(28):                                       # carried down the slope, 5 cm a time
        cur = nd.map_coordinates(cur, [jj + gzh / sl, ii + gxh / sl], order=1, mode="nearest") * 0.965
        damp = np.maximum(damp, cur * hard)
    damp = np.maximum(damp, smooth(0.0, 0.002, nd.grey_dilation(nd.gaussian_filter(water, 2), size=7)))
    damp = np.clip(nd.gaussian_filter(damp, 1), 0, 1) * hard

    creep = (1 - smooth(0.0, 0.1 + 0.16 * n1, toLawn)) * hard

    lim = 0.4
    toUp = np.where(upper, toDrop, -toDrop)
    edge = np.where(toDrop < lim, toUp, lim)
    terrace = np.zeros((D, W), bool)
    u, v = site.uv(gx, gz)
    terrace = (u > site.WEST[0]) & (u < -26.4) & (v > site.EDGE) & hard & ~floor & (h > -0.36)
    crack = np.clip((1 - smooth(0.6, 3.2, trunk)) + 0.55 * smooth(0.55, 0.8, n3), 0, 1) * hard

    enc = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
    A = np.dstack([enc(litter), enc(dirt), enc(water / 0.025), enc(creep)])
    B = np.dstack([enc(edge / lim * 0.5 + 0.5), enc(nd.gaussian_filter(terrace.astype(float), 0.8)), enc(damp), enc(crack)])
    info = {"cuts": [[round(float(t), 2) for t in c] for c in cuts], "puddles_m2": float((water > 0.0005).sum() * STEP**2), "deepest_mm": float(water.max() * 1000),
            "standing_by_place": [], "drains": drains, "damp_m2": float((damp > 0.4).sum() * STEP**2)}
    lab, n = nd.label(water > 0.0005)
    for i in np.argsort(-np.bincount(lab.ravel())[1:])[:14] + 1:
        m = lab == i
        info["standing_by_place"].append([round(float(gx[m].mean()), 1), round(float(gz[m].mean()), 1), round(float(m.sum() * STEP**2), 2), round(float(water[m].max() * 1000), 1)])
    return A, B, info, dict(litter=litter, corner=corner, foot=foot, crown=crown, up=up, hard=hard, soft=soft, lawn=lawn, floor=floor, toWall=toWall, water=water, h=h, gx=gx, gz=gz, toBed=toBed, toLawn=toLawn, brk=brk, terrace=terrace, tread=tread, trunk=trunk, crack=crack, surf=s)


def resample(a, w, d, px):
    x, z = (site.BOX[0] + (np.arange(w) + 0.5) * px - X0) / STEP - 0.5, (site.BOX[1] - 0.04 + (np.arange(d) + 0.5) * px - Z0) / STEP - 0.5
    j, i = np.meshgrid(z, x, indexing="ij")
    out = []
    for c in range(a.shape[2]):
        src = a[:, :, c].astype(float)
        if px > STEP * 1.2:
            src = nd.gaussian_filter(src, px / STEP * 0.35)
        out.append(nd.map_coordinates(src, [j, i], order=1, mode="nearest"))
    return np.clip(np.round(np.dstack(out)), 0, 255).astype(np.uint8)


def main():
    os.makedirs(OUT, exist_ok=True)
    A, B, info, _ = build()
    Image.fromarray(resample(A, 2048, 1936, PX), "RGBA").save(f"{OUT}/mask_a.png")
    Image.fromarray(resample(B, 1024, 968, PX * 2), "RGBA").save(f"{OUT}/mask_b.png")
    json.dump(info, open(f"{OUT}/masks.json", "w"))
    print(json.dumps(info))


if __name__ == "__main__":
    main()
