"""Litter, dirt, water and weeds on the ground of the whole campus: one mask picture per 48 m tile along the street grid, and the lanes.

    npx tsx labs/nature/tools/wear-tiles.ts
    .venv/Scripts/python.exe labs/nature/tools/campus_lanes.py
    .venv/Scripts/python.exe labs/nature/tools/campus_wear.py [i_j ...]      then node labs/nature/tools/campus-pack.mjs

The corner's rules (pipeline/wear/masks.py) with every number taken from the place itself, so two tiles agree where they overlap
(checked at the end). Row 0 is the smallest b. Writes data/cache/wear/campus/<i>_<j>.png:
  r litter   g dirt   b under 0.45 damp, over 0.5 water (0.5..1 = 0..12.5 mm)   a over 0.5 grass creeping over paving, under 0.45 cracked
and public/data/nature/wear/lanes.bin: how much each half meter is walked on, for the alpha of the ground's context map.
"""
import json
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

import campus_lanes as L
from campus_lanes import INDEX, ROOT, ab, noise, read

REGION = json.load(open(f"{ROOT}/src/nature/wear/region.json", encoding="utf-8"))
A0, B0, A1, B1 = REGION["box"]
T, PX, RIM = REGION["tile"], REGION["px"], REGION["rim"]
STEP, PAD, N = INDEX["step"], INDEX["pad"], INDEX["size"]
OUT = f"{ROOT}/data/cache/wear/campus"
HARD = (2, 3, 4, 5, 6, 7, 8, 9, 10, 14, 15)
SOFT = (0, 1, 12, 13, 16, 17)
CORNER = (165, -155, 255, -70)
JOINT = 1.5
EVER = ("palm", "redwood", "pine", "cedar", "cypress", "spruce", "conifer", "juniper")


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def world(a, b):
    return a * L.C + b * L.S, -a * L.S + b * L.C


def trees():
    t = json.load(open(f"{ROOT}/public/data/trees.json", encoding="utf-8"))
    # needles and fronds don't make drifts of leaves
    out = [(*ab(q["x"], q["z"]), max(1.5, q["crownRadius"]), 0.0 if any(k in q["species"] for k in EVER) else 1.0) for q in t]
    return np.array([q for q in out if A0 - 20 < q[0] < A1 + 20 and B0 - 20 < q[1] < B1 + 20])


def blocks():
    st = json.load(open(f"{ROOT}/public/data/structures.json", encoding="utf-8"))["structures"]
    solid = [([ab(*p[:2]) for p in b["ring"]], b["hi"]) for s in st for b in s.get("blocks", []) if b["lo"] <= 2]
    floor = [[ab(*p[:2]) for p in f["ring"]] for s in st for f in s.get("floors", []) if "y" in f or "slope" in f]
    return solid, floor


def fill_ring(img, ring, a0, b0, step, value=1):
    ImageDraw.Draw(img).polygon([((p - a0) / step - 0.5, (q - b0) / step - 0.5) for p, q in ring], fill=value)


def pools():
    """A few puddles, each where slabs have settled: low, near sprinklers or under a crown, at least 24 m apart."""
    h, s, a, b, step = L.grid()
    tr = trees()
    aa, bb = np.meshgrid(a, b)
    hard = np.isin(s, (2, 3, 5, 7))
    dist = lambda m: nd.distance_transform_edt(~m) * step
    wall, road, lawn = dist((s == 9) | (s == 14) | (s == 11)), dist((s == 6) | (s == 8)), dist(s == 1)
    rough = nd.maximum_filter(h, 7) - nd.minimum_filter(h, 7)
    low = nd.gaussian_filter(h, 6) - nd.gaussian_filter(h, 1)
    crown = np.zeros(h.shape)
    for p, q, r, _ in tr:
        i, j, k = int((p - a[0]) / step), int((q - b[0]) / step), int(r / step) + 2
        sl = np.s_[max(0, j - k):j + k, max(0, i - k):i + k]
        crown[sl] = np.maximum(crown[sl], np.hypot(aa[sl] - p, bb[sl] - q) < r)
    solid, floors = blocks()
    img = Image.new("L", (len(a), len(b)))
    for r, _ in solid:
        fill_ring(img, r, a[0] - step / 2, b[0] - step / 2, step)
    for r in floors:
        fill_ring(img, r, a[0] - step / 2, b[0] - step / 2, step)
    block = dist(np.asarray(img) > 0)
    x, z = world(aa, bb)
    out_ = (x < CORNER[0] - 4) | (x > CORNER[2] + 4) | (z < CORNER[1] - 4) | (z > CORNER[3] + 4)
    lanes = np.load(f"{ROOT}/data/cache/wear/lanes.npy")
    score = 30 * np.clip(low, -0.03, 0.03) + 0.5 * crown + 0.6 * (lawn < 2.5) + 0.3 * lanes + 0.9 * noise(a, b, 14.0, 71, 2)
    ok = hard & out_ & (wall > 1.4) & (road > 1.6) & (block > 1.2) & (rough < 0.10) & (nd.minimum_filter(hard.astype(np.uint8), 5) > 0)
    ok &= (aa > A0 + 4) & (aa < A1 - 4) & (bb > B0 + 4) & (bb < B1 - 4)
    score = np.where(ok, score, -9)
    got = []
    for k in np.argsort(-score.ravel(), kind="stable"):
        if score.ravel()[k] < 0.95 or len(got) >= 110:
            break
        p, q = aa.ravel()[k], bb.ravel()[k]
        if s.ravel()[k] in (2, 3):
            p, q = round(p / JOINT) * JOINT, round(q / JOINT) * JOINT
        if all(np.hypot(p - g[0], q - g[1]) > 24 for g in got):
            u = np.random.default_rng(int(k))
            turn = u.random() < 0.5
            la, lb = 0.7 + 0.8 * u.random() ** 1.5, 0.4 + 0.4 * u.random()
            got.append([round(float(v), 3) for v in (p, q, lb if turn else la, la if turn else lb, 6.5 + 3 * u.random())])
    # gutters: against the curb, long and narrow, where the street runs level
    return got


def tile(i, j, POOLS, TREES, SOLID, FLOORS, lanes):
    h, s = read(f"{i}_{j}", N, N)
    a = A0 + i * T - RIM - PAD * STEP + (np.arange(N) + 0.5) * STEP
    b = B0 + j * T - RIM - PAD * STEP + (np.arange(N) + 0.5) * STEP
    aa, bb = np.meshgrid(a, b)
    lo, hi = (a[0], b[0]), (a[-1], b[-1])
    touch = lambda r: max(p[0] for p in r) > lo[0] and min(p[0] for p in r) < hi[0] and max(p[1] for p in r) > lo[1] and min(p[1] for p in r) < hi[1]
    up = np.zeros((N, N), bool)
    for r, top in SOLID:
        if touch(r):
            im = Image.new("L", (N, N))
            fill_ring(im, r, a[0] - STEP / 2, b[0] - STEP / 2, STEP)
            up |= (np.asarray(im) > 0) & (top > h + 0.1)
    fl = Image.new("L", (N, N))
    for r in FLOORS:
        if touch(r):
            fill_ring(fl, r, a[0] - STEP / 2, b[0] - STEP / 2, STEP)
    floor = np.asarray(fl) > 0
    slab = s == 9
    hard, soft, lawn = np.isin(s, HARD) & ~up, np.isin(s, SOFT) & ~up, np.isin(s, (1, 16)) & ~up
    reach = PAD * STEP
    dist = lambda m: np.minimum(nd.distance_transform_edt(~m) * STEP, reach) if m.any() else np.full((N, N), reach)
    n1, n2, n3 = noise(a, b, 1.4, 1), noise(a, b, 0.35, 2, 3), noise(a, b, 4.5, 3)
    crown, trunk, supply = np.zeros((N, N)), np.full((N, N), 9.0), np.zeros((N, N))
    for p, q, r, leafy in TREES[(TREES[:, 0] > lo[0] - 16) & (TREES[:, 0] < hi[0] + 16) & (TREES[:, 1] > lo[1] - 16) & (TREES[:, 1] < hi[1] + 16)]:
        d = np.hypot(aa - p, bb - q)
        crown = np.maximum(crown, (1 - smooth(0.55, 1.25, d / r)) * (0.35 + 0.65 * leafy))
        supply = np.maximum(supply, (1 - smooth(r * 0.8, r + 7, d)) * leafy)
        trunk = np.minimum(trunk, d)
    supply = 0.35 + 0.65 * supply                                # leaves lie where there are trees to drop them
    toBed, toLawn, toSolid = dist(soft & ~lawn), dist(lawn), dist(up)
    toWall = np.minimum(toSolid, np.where(slab, dist(~slab), dist(slab)))
    wallish = up | slab
    pocket = nd.gaussian_filter(wallish.astype(np.float32), 0.45 / STEP, truncate=3)
    corner = smooth(0.5, 0.72, pocket) * ~wallish
    top_, bot = nd.maximum_filter(h, 5), nd.minimum_filter(h, 5)
    brk = (top_ - bot > 0.06) & ~up
    upper = h > (top_ + bot) / 2
    line = nd.binary_dilation(brk & upper) & brk & ~upper
    toDrop = dist(line)
    foot = np.where(~upper | (toDrop > 0.15), 1 - smooth(0.03, 0.3, toDrop), 0) * (h < nd.maximum_filter(h, 13) - 0.05)
    tread = dist(s == 14) < 0.2
    street = np.isin(s, (6, 7))

    # litter: bark at the beds' edge, leaves in corners, along walls and in the gutter, and under the crowns
    litter = (1 - smooth(0.0, 0.10 + 0.32 * n3 * n1 * 2, toBed)) * (0.35 + 0.55 * smooth(0.3, 0.65, n1)) * hard * 0.9
    drift = smooth(0.45, 0.62, n3 * 0.7 + n1 * 0.3)
    near = np.minimum(toWall, np.where(upper, 9, toDrop))
    litter = np.maximum(litter, corner * hard * (0.45 + 0.55 * n1) * supply)
    litter = np.maximum(litter, foot * hard * smooth(0.35, 0.75, n1) * 0.8 * supply)
    litter = np.maximum(litter, (1 - smooth(0.02, 0.12 + 0.34 * drift * n1, near)) * drift * hard * 0.9 * supply)
    gutter = (1 - smooth(0.05, 0.25 + 0.35 * drift, toDrop)) * street * ~upper
    litter = np.maximum(litter, gutter * smooth(0.35, 0.6, n3 * 0.6 + n1 * 0.4) * supply)
    litter = np.maximum(litter, crown * hard * ~street * smooth(0.5, 0.85, n1 * 0.6 + n2 * 0.4) * 0.5)
    litter = np.maximum(litter, crown * lawn * smooth(0.4, 0.8, n1) * 0.5)
    litter = np.maximum(litter, (1 - smooth(0.25, 0.9, trunk)) * lawn * 0.9)
    ln = nd.map_coordinates(lanes, [(bb - INDEX["wide"]["b0"]) / 0.6 - 0.5, (aa - INDEX["wide"]["a0"]) / 0.6 - 0.5], order=1, mode="nearest")
    litter *= 1 - 0.75 * smooth(0.25, 0.8, ln) * (near > 0.25)      # feet keep a lane clean
    litter[tread] = 0

    dirt = (1 - smooth(0.02, 0.4, toWall)) * hard * (0.3 + 0.55 * n1)
    dirt = np.maximum(dirt, foot * hard * (0.35 + 0.5 * n2))
    dirt = np.maximum(dirt, gutter * (0.45 + 0.5 * n1))
    dirt = np.maximum(dirt, (1 - smooth(0.0, 0.75, np.minimum(toBed, toLawn))) * hard * (0.15 + 0.6 * n1 * n3 * 1.6))
    dirt = np.maximum(dirt, smooth(0.6, 0.85, n3 * 0.55 + n1 * 0.45) * hard * 0.4)

    # damp from the sprinklers, running downhill, and the puddles with their wet rim
    gzh, gxh = np.gradient(nd.gaussian_filter(h, 6, truncate=3), STEP)
    src = (1 - smooth(0.05, 0.9 * n3 + 0.25, np.minimum(toLawn, toBed + 0.25))) * hard * ~street * smooth(0.46, 0.64, noise(a, b, 6.0, 9, 2))
    damp = src.copy()
    if src.any():
        sl = np.hypot(gxh, gzh) + 1e-4
        jj, ii = np.meshgrid(np.arange(N, dtype=np.float32), np.arange(N, dtype=np.float32), indexing="ij")
        jj, ii = jj + 2 * gzh / sl, ii + 2 * gxh / sl
        cur = src * smooth(0.55, 0.8, n2)
        for _ in range(12):
            cur = nd.map_coordinates(cur, [jj, ii], order=1, mode="nearest") * 0.93
            damp = np.maximum(damp, cur * hard)
    damp *= 0.75
    water = np.zeros((N, N))
    for p, q, la, lb, mm in POOLS:
        if not (lo[0] - 5 < p < hi[0] + 5 and lo[1] - 5 < q < hi[1] + 5):
            continue
        e, g = aa - p, bb - q
        r = (np.abs(e) / la) ** 1.8 + (np.abs(g) / lb) ** 1.8
        pool = mm / 1000 * (1 - r + (n1 - 0.5) * 1.1 + (n2 - 0.5) * 0.3)
        run = np.maximum(np.exp(-(g / 0.05) ** 2) * (1 - smooth(0.9, 1.5, np.abs(e) / la)), np.exp(-(e / 0.05) ** 2) * (1 - smooth(0.9, 1.6, np.abs(g) / lb)))
        water = np.maximum(water, np.where(r < 3, pool + 0.0014 * run, 0))
    water *= hard & (toWall > 0.03) & ~floor
    if water.any():
        damp = np.maximum(damp, 1 - smooth(0.05, 0.13 + 0.3 * n1 * n2, dist(water > 0.0004)))
    damp = np.clip(nd.gaussian_filter(damp, 1), 0, 1) * hard
    wet = np.where(water > 0.0002, 0.5 + 0.5 * np.clip(water / 0.0125, 0, 1), 0.45 * damp)

    creep = (1 - smooth(0.0, 0.1 + 0.18 * n1, toLawn)) * hard
    crack = np.clip((1 - smooth(0.6, 3.2, trunk)) + 0.6 * smooth(0.55, 0.8, n3), 0, 1) * hard
    alpha = np.where(creep > 0.03, 0.5 + 0.5 * creep, 0.45 * crack)
    pic = np.dstack([litter, dirt, wet, alpha]) * (~up)[..., None]
    inside = slab & (dist(~slab) > 1.2)                            # under a building nobody looks
    pic[inside] = 0
    # few levels: a smaller file, and nothing the eye can tell
    q8 = np.clip(np.round(pic * 63) * 255 / 63, 0, 255).round().astype(np.uint8)
    x, z = world(aa, bb)
    away = (x < CORNER[0] - 1) | (x > CORNER[2] + 1) | (z < CORNER[1] - 1) | (z > CORNER[3] + 1)
    core = np.zeros((N, N), bool)
    k = PAD + int(round(RIM / STEP))
    core[k:-k, k:-k] = True
    marks = scatter(i, j, a, b, h, dict(free=hard & ~floor & ~tread & ~slab & away & core & (toWall > 0.02) & (water < 0.0005), street=street, near=near, corner=corner, foot=foot, drift=drift, crown=crown,
                                       supply=supply, lane=ln, toWall=toWall, gutter=gutter, edge=np.minimum(toBed, toLawn), n=n1))
    return q8[PAD:-PAD, PAD:-PAD], float((~slab & (s != 255)).mean()), float((water > 0.0005).sum() * STEP**2), marks


ATLAS = json.load(open(f"{ROOT}/src/nature/wear/atlas.json"))["items"]
KINDS = list(ATLAS)


def near_things(a, b, kinds, reach):
    """1 at such a thing, 0 from `reach` metres on."""
    out = np.zeros((len(b), len(a)))
    for p, q in PLACES[kinds]:
        if a[0] - reach < p < a[-1] + reach and b[0] - reach < q < b[-1] + reach:
            out = np.maximum(out, 1 - smooth(0.15 * reach, reach, np.hypot(*np.meshgrid(a - p, b - q))))
    return out


PLACES = {
    "bin": [ab(f["x"], f["z"]) for f in INDEX["things"] if f["kind"] in ("waste_bin", "recycling_bin", "precast_bin")],
    "seat": [ab(f["x"], f["z"]) for f in INDEX["things"] if f["kind"] in ("bench", "bike_rack")],
    "door": [ab(d["x"], d["z"]) for d in json.load(open(f"{ROOT}/public/data/nav/doors.json", encoding="utf-8"))],
}


def scatter(ti, tj, a, b, h, m):
    """Marks and litter of one tile: rows of kind, x and z in cm from the tile's corner along the street grid, turn, size, tone, alpha."""
    r = np.random.default_rng(20251226 + ti * 100 + tj)
    free, rows, cell = m["free"], [], STEP * STEP
    if not free.any():
        return rows
    walk_ = free & ~m["street"]
    oa, ob = A0 + ti * T, B0 + tj * T

    def fits(x, z, turn, w, d, tol):
        c, s = np.cos(turn), np.sin(turn)
        u, v = np.meshgrid(np.linspace(-w / 2, w / 2, max(3, int(w / 0.12))), np.linspace(-d / 2, d / 2, max(3, int(d / 0.12))))
        i = np.round((x + u * c + v * s - a[0]) / STEP).astype(int).ravel()
        j = np.round((z - u * s + v * c - b[0]) / STEP).astype(int).ravel()
        if i.min() < 0 or j.min() < 0 or i.max() >= N or j.max() >= N or not free[j, i].all():
            return False
        y = h[j, i]
        if w < 0.35:
            return y.max() - y.min() < 2 * tol + 0.02 * w
        q = np.c_[u.ravel(), v.ravel(), np.ones(u.size)]
        return np.abs(y - q @ np.linalg.lstsq(q, y, rcond=None)[0]).max() < tol

    def put(name, x, z, turn, size, tone, alpha, tol):
        _, _, cw, ch, width = ATLAS[name]
        core = 0.5 if name.startswith("pile") else 1
        if fits(x, z, turn, width * size * core, width * size * ch / cw * core, tol):
            rows.append([KINDS.index(name), round((x - oa) * 100), round((z - ob) * 100), round(np.degrees(turn) / 1.5) % 240, round(size * 100), round(tone * 100), round(alpha * 100)])
            return True
        return False

    def strew(kinds, per100, weight, size=(0.8, 1.2), tone=(0.85, 1.1), alpha=(1, 1), square=False, apart=0.0, tol=0.012, on=None):
        """`per100`: how many on 100 m2 of weight 1."""
        w = np.where(free if on is None else on, weight, 0).ravel()
        total = w.sum() * cell
        count = r.poisson(total * per100 / 100)
        if not count:
            return []
        w = np.cumsum(w) / w.sum()
        had = []
        for _ in range(count * 6):
            if len(had) >= count:
                break
            j, i = divmod(int(np.searchsorted(w, r.random())), N)
            if i >= N or j >= N:
                continue
            x, z = a[i] + r.uniform(-0.024, 0.024), b[j] + r.uniform(-0.024, 0.024)
            if apart and any(abs(x - p) < apart and abs(z - q) < apart for p, q in had):
                continue
            t = np.pi / 2 * r.integers(4) if square else r.uniform(0, 2 * np.pi)
            if put(kinds[r.integers(len(kinds))], x, z, t, r.uniform(*size), r.uniform(*tone), r.uniform(*alpha), tol):
                had.append((x, z))
        return had

    bins, seats, doors = near_things(a, b, "bin", 3), near_things(a, b, "seat", 3), near_things(a, b, "door", 8)
    along = 1 - smooth(0.08, 0.55, m["toWall"])
    lee = np.maximum(np.maximum(m["corner"], 0.7 * m["foot"]), 0.45 * along)
    open_ = smooth(0.8, 3, np.minimum(m["toWall"], m["edge"]))
    feet = np.maximum.reduce([smooth(0.3, 0.9, m["lane"]), 0.9 * doors, 0.9 * seats, bins])
    for kind, n, t in (("manhole", 0.03, 0.85), ("pullbox", 0.07, 0.62), ("valve", 0.08, 0.7), ("cleanout", 0.05, 0.6)):
        strew([kind], n, open_, (1, 1), (t - 0.05, t + 0.05), square=True, apart=9, on=walk_)
    strew(["patch"], 0.09, open_, (0.8, 1.7), (0.86, 1.04), (0.6, 0.9), square=True, apart=5, on=walk_)
    strew(["stain_a", "stain_b"], 9, 0.02 + bins + 0.35 * doors + 0.5 * seats, (0.35, 1.1), (0.8, 1.2), (0.3, 0.7), apart=0.5, on=walk_)
    strew(["splash"], 12, 0.01 + bins + 0.5 * seats, (0.5, 1.2), (0.8, 1.2), (0.5, 0.9), apart=0.2, on=walk_)
    strew(["drip"], 3, 0.01 + bins, (0.7, 1.1), alpha=(0.4, 0.8), apart=1, on=walk_)
    strew(["scooter"], 0.45, 0.2 * open_ + feet, (0.6, 1.2), alpha=(0.35, 0.8), apart=1.5, on=walk_)
    strew(["scuff"], 1.5, 0.4 * doors + m["foot"] * ~m["street"], (0.4, 1), alpha=(0.4, 0.8), apart=0.5, on=walk_)
    strew(["gum_a", "gum_b", "gum_c"], 26, 0.05 + feet, (0.6, 1.2), (0.7, 1.4), (0.6, 0.95), apart=0.06, on=walk_)
    strew(["napkin", "wrapper", "lid", "butt", "cap", "butt"], 20, 0.004 + bins + 0.3 * seats + m["corner"] + 0.15 * m["gutter"], apart=0.25)
    under = m["crown"] * (0.4 + lee) + 1.2 * lee * m["supply"] + 0.004
    strew(["twig_a", "twig_b", "twig_c", "pod_a", "pod_b", "pod_a"], 50, under, (0.6, 1.15), (0.75, 1.15), tol=0.02)
    foot = np.maximum(1 - smooth(0.12, 0.5, m["near"]), m["gutter"])
    heaps = strew(["pile_a", "pile_b", "pile_c"], 1500, m["supply"] ** 1.5 * (1.3 * m["corner"] + foot * (0.12 + m["drift"]) * (0.4 + m["crown"])), (0.55, 1.1), (0.8, 1.05), apart=0.4, tol=0.03)
    leaves = [f"leaf_{i}" for i in range(16)]
    for x, z in heaps:
        for _ in range(10):
            q = r.normal(0, 0.42, 2)
            i, j = int((x + q[0] - a[0]) / STEP), int((z + q[1] - b[0]) / STEP)
            if 0 <= i < N and 0 <= j < N and m["near"][j, i] < 0.75 * r.random() + 0.1:
                put(leaves[r.integers(16)], x + q[0], z + q[1], r.uniform(0, 2 * np.pi), r.uniform(0.8, 1.5), r.uniform(0.7, 1.15), 1.0, 0.03)
    strew(leaves, 480, m["supply"] * (m["crown"] * (0.35 + lee) + foot * m["drift"]) * (1 - 0.6 * smooth(0.3, 0.8, m["lane"])) + 0.002, (0.7, 1.5), (0.7, 1.15), tol=0.03)
    return rows


STATE = {}


def one(name):
    if not STATE:
        solid, floors = blocks()
        STATE.update(p=json.load(open(f"{OUT}/pools.json")), t=trees(), s=solid, f=floors, l=np.load(f"{ROOT}/data/cache/wear/lanes.npy"))
    i, j = map(int, name.split("_"))
    pic, seen, water, marks = tile(i, j, STATE["p"], STATE["t"], STATE["s"], STATE["f"], STATE["l"])
    Image.fromarray(pic, "RGBA").save(f"{OUT}/{name}.png", compress_level=1)
    return name, seen, water, marks


def lane_plane():
    """The lanes and the worn belts round planters, steps and benches on the grid of the ground's context map, bytes."""
    cx = json.load(open(f"{ROOT}/public/models/nature/ground/ground.json", encoding="utf-8"))["context"]
    lanes = np.load(f"{ROOT}/data/cache/wear/lanes.npy")
    h, s, a, b, step = L.grid()
    solid, _ = blocks()
    img = Image.new("L", (len(a), len(b)))
    for r, _ in solid:
        fill_ring(img, r, a[0] - step / 2, b[0] - step / 2, step)
    low = (np.asarray(img) > 0) & (s != 9) | (s == 14)
    belt = (1 - smooth(0.5, 1.7, nd.distance_transform_edt(~low) * step)) * (0.3 + 0.35 * noise(a, b, 4.5, 3))
    aa, bb = np.meshgrid(a, b)
    for f in INDEX["things"]:
        if f["kind"] in ("bench", "waste_bin", "recycling_bin", "precast_bin", "bike_rack"):
            p, q = ab(f["x"], f["z"])
            i, j = int((p - a[0]) / step), int((q - b[0]) / step)
            if 5 < i < len(a) - 5 and 5 < j < len(b) - 5:
                sl = np.s_[j - 4:j + 6, i - 4:i + 6]
                belt[sl] = np.maximum(belt[sl], 0.55 * (1 - smooth(0.6, 2.0, np.hypot(aa[sl] - p, bb[sl] - q))))
    lanes = np.maximum(lanes, belt * np.isin(s, HARD))
    x = cx["x0"] + (np.arange(cx["width"]) + 0.5) * cx["step"]
    z = cx["z0"] + (np.arange(cx["height"]) + 0.5) * cx["step"]
    xx, zz = np.meshgrid(x, z)
    p, q = xx * L.C - zz * L.S, xx * L.S + zz * L.C
    v = nd.map_coordinates(lanes, [(q - b[0]) / step, (p - a[0]) / step], order=1, mode="constant")
    v *= np.clip(np.minimum(np.minimum(p - A0, A1 - p), np.minimum(q - B0, B1 - q)) / REGION["blend"], 0, 1)
    raw = np.clip(np.round(np.round(v * 40) * 255 / 40), 0, 255).astype(np.uint8)
    z_ = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    out = z_.compress(raw.tobytes()) + z_.flush()
    open(f"{ROOT}/public/data/nature/wear/lanes.bin", "wb").write(out)
    print(f"[wear] lanes {raw.shape[1]} x {raw.shape[0]}, {len(out) / 1024:.0f} kB")


def seams(names):
    """The rims of neighbours show the same ground: the largest difference, in steps of 255."""
    rim = int(round(2 * RIM / STEP))
    worst = 0
    have = set(names)
    for n in names:
        i, j = map(int, n.split("_"))
        me = np.asarray(Image.open(f"{OUT}/{n}.png")).astype(int)
        for m, mine, theirs in ((f"{i + 1}_{j}", np.s_[:, -rim:], np.s_[:, :rim]), (f"{i}_{j + 1}", np.s_[-rim:, :], np.s_[:rim, :])):
            if m in have:
                d = np.abs(me[mine] - np.asarray(Image.open(f"{OUT}/{m}.png")).astype(int)[theirs])
                if (d > 8).mean() > 0.0005:
                    print(f"[wear] seam {n} {m}: {(d > 8).mean() * 100:.2f} % differ, most {d.max((0, 1))}")
                worst = max(worst, float((d > 8).mean()))
    return worst


def main():
    os.makedirs(OUT, exist_ok=True)
    names = sys.argv[1:] or [f"{i}_{j}" for i, j in INDEX["tiles"]]
    got = pools()
    json.dump(got, open(f"{OUT}/pools.json", "w"))
    print(f"[wear] {len(got)} puddles")
    lane_plane()
    with ProcessPoolExecutor(3) as pool:
        done = list(pool.map(one, names))
    if not sys.argv[1:]:
        have = [d for d in done if d[1] > 0.02]
        json.dump({"tiles": [d[0] for d in have], "marks": [len(d[3]) for d in have], "kinds": KINDS, "pools": got}, open(f"{OUT}/index.json", "w"))
        # column by column, tile after tile: kind, x and z (cm, two bytes, low first), turn (1.5 degrees), size, tone and alpha (percent)
        t = np.maximum(np.array([r for d in have for r in d[3]], dtype=np.int64), 0)
        cols = [t[:, 0], t[:, 1] & 255, t[:, 1] >> 8, t[:, 2] & 255, t[:, 2] >> 8, t[:, 3], t[:, 4], t[:, 5], t[:, 6]]
        z_ = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
        out = z_.compress(np.concatenate(cols).astype(np.uint8).tobytes()) + z_.flush()
        open(f"{ROOT}/public/data/nature/wear/marks.bin", "wb").write(out)
        print(f"[wear] {len(t)} marks, {len(out) / 1024:.0f} kB")
    print(f"[wear] {len(done)} tiles, water {sum(d[2] for d in done):.0f} m2, worst seam {seams(names) * 100:.3f} %")


if __name__ == "__main__":
    main()
