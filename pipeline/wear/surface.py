"""The corner's ground from the raw lidar points: a smooth surface on a 0.25 m grid that breaks where the real ground breaks.

    npx tsx labs/nature/tools/wear-classes.ts
    .venv/Scripts/python.exe -m pipeline.wear.surface

Reads the 2020 county lidar (data/lidar/, listed in data/cache/lidar/ingest.json). Writes pipeline/wear/surface.json and
surface.bin (int16 millimetres), which labs/nature/tools/build-wear.ts turns into ground chunks. Prints the error on points
that were held back from the fit (every fifth).

Points are 15 to the square metre with about 1 cm of noise, so a grid of averages would come out lumpy. Instead one thin plate
is fitted to all of them, cut along the lines in site.py; robust, so table legs and leaves do not lift it.
"""
import json
import os

import numpy as np
from scipy import ndimage as nd
from scipy import sparse as sp
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

from . import site

CELL = 0.25
X0, Z0, X1, Z1 = site.BOX[0] - 2, site.BOX[1] - 2, site.BOX[2] + 2, site.BOX[3] + 2
W, D = int(round((X1 - X0) / CELL)) + 1, int(round((Z1 - Z0) / CELL)) + 1
CACHE = "data/cache/wear_points.npy"
HERE = os.path.dirname(__file__)
# Weight of bending against the points: paving comes out as stiff sheets (shapes longer than about 8 m), beds and lawns as smooth
# berms (4 m). Along the border between the two the sheet may fold, so a berm starts at the edge of the bed and not in the slabs.
PAVED, PLANTED, FOLD = 600.0, 60.0, 4.0
RIM = 0.3
BERM = (-0.3, 0.45)         # points of a bed further than this from the paving round it are plants or their roots' holes, not ground


def points():
    """x, z, y (local metres), class"""
    if os.path.exists(CACHE):
        return np.load(CACHE)
    from pipeline.lidar.ingest import Points
    out = []
    for s in Points(json.load(open("data/cache/lidar/ingest.json"))).slices():
        x, z = s["x"] - 0.64, s["z"] - 0.15
        m = (x > X0 - 3) & (x < X1 + 3) & (z > Z0 - 3) & (z < Z1 + 3)
        if m.any():
            out.append(np.c_[x[m], z[m], s["y"][m] - 26.33, s["c"][m]])
    a = np.concatenate(out)
    np.save(CACHE, a)
    return a


def crosses(ax, az, bx, bz, segs):
    """Does a -> b cross any of the segments? Arrays in, bools out."""
    hit = np.zeros(np.shape(ax), bool)
    for (px, pz), (qx, qz) in segs:
        d = lambda ox, oz, ex, ez, tx, tz: (ex - ox) * (tz - oz) - (ez - oz) * (tx - ox)
        hit |= (d(px, pz, qx, qz, ax, az) * d(px, pz, qx, qz, bx, bz) < 0) & (d(ax, az, bx, bz, px, pz) * d(ax, az, bx, bz, qx, qz) < 0)
    return hit


def fit(P, segs, soft, rounds=4):
    """Thin plate through the points on the whole grid, not bending across the segments. soft: factor on the bending weight per node."""
    n = W * D
    gx, gz = np.meshgrid(X0 + CELL * np.arange(W), Z0 + CELL * np.arange(D))
    idx = np.arange(n).reshape(D, W)
    cutx = crosses(gx[:, :-1], gz[:, :-1], gx[:, 1:], gz[:, 1:], segs)
    cutz = crosses(gx[:-1], gz[:-1], gx[1:], gz[1:], segs)
    rows = []

    def stencil(nodes, coef, ok, w):
        k = ok.ravel()
        m = k.sum()
        r = np.repeat(np.arange(m), len(coef))
        c = np.stack([q.ravel()[k] for q in nodes], 1).ravel()
        v = (np.tile(coef, (m, 1)) * np.sqrt(w.ravel()[k])[:, None]).ravel()
        rows.append(sp.csr_matrix((v, (r, c)), (m, n)))

    s = soft
    stencil([idx[:, :-2], idx[:, 1:-1], idx[:, 2:]], [1, -2, 1], ~cutx[:, :-1] & ~cutx[:, 1:], s[:, 1:-1])
    stencil([idx[:-2], idx[1:-1], idx[2:]], [1, -2, 1], ~cutz[:-1] & ~cutz[1:], s[1:-1])
    stencil([idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]], [1.4, -1.4, -1.4, 1.4], ~cutx[:-1] & ~cutx[1:] & ~cutz[:, :-1] & ~cutz[:, 1:], s[:-1, :-1])
    # a trace of slope resistance keeps places without points from running away
    stencil([idx[:, :-1], idx[:, 1:]], [1, -1], ~cutx, np.full(cutx.shape, 2e-3))
    stencil([idx[:-1], idx[1:]], [1, -1], ~cutz, np.full(cutz.shape, 2e-3))
    R = sp.vstack(rows)
    H0 = (R.T @ R).tocsc() + sp.identity(n) * 1e-9
    # points: bilinear, using only the corners on their own side
    fx, fz = (P[:, 0] - X0) / CELL, (P[:, 1] - Z0) / CELL
    k = (fx >= 0) & (fx < W - 1) & (fz >= 0) & (fz < D - 1)
    P, fx, fz = P[k], fx[k], fz[k]
    i, j = fx.astype(int), fz.astype(int)
    tx, tz = fx - i, fz - j
    w = np.stack([(1 - tx) * (1 - tz), tx * (1 - tz), (1 - tx) * tz, tx * tz], 1)
    c = np.stack([idx[j, i], idx[j, i + 1], idx[j + 1, i], idx[j + 1, i + 1]], 1)
    for q in range(4):
        w[crosses(P[:, 0], P[:, 1], gx.ravel()[c[:, q]], gz.ravel()[c[:, q]], segs), q] = 0
    t = w.sum(1)
    k = t > 0.3
    w, c, y = w[k] / t[k, None], c[k], P[k, 2]
    m = len(y)
    A = sp.csr_matrix((w.ravel(), (np.repeat(np.arange(m), 4), c.ravel())), (m, n))
    rw = np.ones(m)
    for _ in range(rounds):
        h = splu((H0 + A.T @ sp.diags(rw) @ A).tocsc()).solve(A.T @ (rw * y))
        r = np.abs(A @ h - y)
        rw = 1 / np.maximum(1, r / 0.02) ** 1.5
    return h.reshape(D, W), (cutx, cutz)


def inside(x, z, ring):
    c = np.zeros(np.shape(x), bool)
    for (xi, zi), (xj, zj) in zip(ring, ring[-1:] + ring[:-1]):
        with np.errstate(divide="ignore", invalid="ignore"):
            c ^= ((zi > z) != (zj > z)) & (x < (xj - xi) * (z - zi) / (zj - zi) + xi)
    return c


def extend(h, cuts, ring):
    """The field as one zone sees it: its own nodes and those reached without crossing a break, carried on smoothly past the breaks."""
    cutx, cutz = cuts
    gx, gz = np.meshgrid(X0 + CELL * np.arange(W), Z0 + CELL * np.arange(D))
    known = inside(gx, gz, ring) if ring else None
    if known is None:
        return h
    lim = nd.binary_dilation(known, iterations=8)
    for _ in range(8):
        g = known.copy()
        g[:, 1:] |= known[:, :-1] & ~cutx
        g[:, :-1] |= known[:, 1:] & ~cutx
        g[1:] |= known[:-1] & ~cutz
        g[:-1] |= known[1:] & ~cutz
        known = g & lim
    return carry(h, known)


def carry(h, known):
    out = np.where(known, h, 0.0)
    k = known.copy()
    for _ in range(12):
        new = nd.binary_dilation(k) & ~k
        # weighted plane through the known nodes nearby
        acc = np.zeros_like(out); cnt = np.zeros_like(out)
        for dz, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            a = np.roll(np.roll(out, dz, 0), dx, 1); ka = np.roll(np.roll(k, dz, 0), dx, 1)
            b = np.roll(np.roll(out, 3 * dz, 0), 3 * dx, 1); kb = np.roll(np.roll(k, 3 * dz, 0), 3 * dx, 1)
            e = np.where(kb, a + (a - b) / 2 * 0.8, a)
            acc += np.where(ka, e, 0); cnt += ka
        out[new] = acc[new] / cnt[new]
        k |= new
    out[~k] = h[~k]
    return out


def sample(h, x, z):
    fx, fz = (x - X0) / CELL, (z - Z0) / CELL
    i, j = np.clip(fx.astype(int), 0, W - 2), np.clip(fz.astype(int), 0, D - 2)
    a, b = fx - i, fz - j
    return (h[j, i] * (1 - a) + h[j, i + 1] * a) * (1 - b) + (h[j + 1, i] * (1 - a) + h[j + 1, i + 1] * a) * b


def classes():
    """Surface class per 5 cm over the box and 2 m around it (labs/nature/tools/wear-classes.ts)."""
    w, d = int(round((X1 - X0) / 0.05)), int(round((Z1 - Z0) / 0.05))
    return np.fromfile("data/cache/wear_classes.bin", np.uint8).reshape(d, w)


def planted():
    k = np.isin(classes(), (0, 1, 12, 13, 17))
    k = np.pad(k, ((0, 5), (0, 5)), mode="edge")[::5, ::5][:D, :W]
    return nd.binary_erosion(k, iterations=1)


def main():
    P = points()
    G = P[P[:, 3] == 2]
    blocks = []
    st = json.load(open("public/data/structures.json", encoding="utf-8"))
    for s in st["structures"]:
        blocks += [b["ring"] for b in s.get("blocks", [])]
    town = json.load(open("public/data/manifest.json", encoding="utf-8"))["buildings"]
    walls = [p["outer"] for b in town for p in b["footprint"]]
    near = lambda r: max(p[0] for p in r) > X0 and min(p[0] for p in r) < X1 and max(p[1] for p in r) > Z0 and min(p[1] for p in r) < Z1
    built = np.zeros(len(G), bool)
    for r in blocks + walls:
        if near(r):
            built |= inside(G[:, 0], G[:, 1], [tuple(p) for p in r])
    G = G[~built]
    G = np.r_[G, [(x, z, y, 9) for x, z, y in site.sill_points()] * 3]
    segs = [(site.xz(*a), site.xz(*b)) for a, b in site.barriers()]
    green = planted()
    soft = np.where(green, PLANTED, PAVED)
    soft[nd.binary_dilation(green) & ~green] = FOLD
    hold = (np.arange(len(G)) % 5 == 0) & (G[:, 3] == 2)
    zones = site.zones()
    # treads have their own heights, and the foot of a step says nothing about the ground beside it
    use = np.ones(len(G), bool)
    for z in zones:
        if "plane" in z:
            use &= ~inside(G[:, 0], G[:, 1], z["ring"])
    u, v = site.uv(G[:, 0], G[:, 1])
    use &= ~((np.abs(v - site.STEP) < 0.3) & (u > site.WEST[1]) & (u < -36.9))
    # what stands in the beds: more than a berm's height over (or under) the sheet of the paving alone
    gi = np.clip(((G[:, 1] - Z0) / CELL + 0.5).astype(int), 0, D - 1), np.clip(((G[:, 0] - X0) / CELL + 0.5).astype(int), 0, W - 1)
    on = green[gi]
    deck, _ = fit(G[use & ~on], segs, np.full((D, W), PAVED), 3)
    over = G[:, 2] - sample(deck, G[:, 0], G[:, 1])
    plants = on & ((over < BERM[0]) | (over > BERM[1]))
    # and the flanks of each such lump
    skirt = cKDTree(G[plants, :2]).query(G[:, :2], distance_upper_bound=1.0)[0] < 1.0
    plants |= on & skirt & (np.abs(over) > 0.12)
    print(f"{plants.sum()} of {on.sum()} points in beds and lawns left out as plants")
    use &= ~plants
    base, cuts = fit(G[use & ~hold], segs, soft)

    fields = [("base", None), ("terrace", None), ("landing", None), ("ramp", None), ("platform", None)]
    rings = {z["field"]: z["ring"] for z in zones if z.get("field") and z["name"] != "landing_strip"}

    def layers(h):
        return [h] + [extend(h, cuts, rings[k]) for k in range(1, len(fields))]

    def measure(L, Q):
        y = np.full(len(Q), np.nan); done = np.zeros(len(Q), bool); name = np.empty(len(Q), object)
        for z in zones:
            k = inside(Q[:, 0], Q[:, 1], z["ring"]) & ~done
            done |= k; name[k] = z["name"].split(".")[0].rstrip("0123")
            if "field" in z:
                y[k] = sample(L[z["field"]], Q[k, 0], Q[k, 1])
            else:
                a, b, c = z["plane"]; y[k] = a + b * Q[k, 0] + c * Q[k, 1]
        y[~done] = sample(L[0], Q[~done, 0], Q[~done, 1]); name[~done] = "open ground"
        return y, name

    # the open ground is told what lies just past its edges by its own side only: nothing of the terrace leaks down
    outer = np.ones((D, W), bool)
    gx, gz = np.meshgrid(X0 + CELL * np.arange(W), Z0 + CELL * np.arange(D))
    # A zone's ring lies 10 to 15 cm inside the break it belongs to. The nodes between the two are on the zone's side of the
    # break: they get the open ground's height too, carried in under the edge, or the edge would be a sawtooth.
    for z in zones:
        if z.get("field") == 0:
            continue
        outer &= ~inside(gx, gz, list(Polygon(z["ring"]).buffer(RIM, join_style="mitre").exterior.coords)[:-1])
    openk = outer

    def with_base(h):
        L = layers(h)
        L[0] = carry(h, grow(openk, cuts, outer))
        return L

    L = with_base(base)
    box = lambda Q: (Q[:, 0] > site.BOX[0] + 6) & (Q[:, 0] < site.BOX[2] - 6) & (Q[:, 1] > site.BOX[1] + 6) & (Q[:, 1] < site.BOX[3] - 6)
    Q = G[hold]; Q = Q[box(Q)]
    y, name = measure(L, Q)
    e = np.abs(y - Q[:, 2])
    tell = lambda t, e: print(f"  {t:14s} n {len(e):6d}  median {np.median(e)*100:5.1f} cm  p90 {np.percentile(e, 90)*100:5.1f}  rms {np.sqrt((e**2).mean())*100:5.1f}  over 5 cm {100*(e > .05).mean():.1f} %")
    print("held-back points against the fit without them (inside the 6 m blend):")
    tell("all", e)
    for nme in sorted(set(name)):
        if (name == nme).sum() > 20:
            tell(nme, e[name == nme])

    base, cuts = fit(G[use], segs, soft)
    # the small bumps left out of the shape: they only say where water stands (masks.py)
    fine, _ = fit(G[use], segs, np.where(green, PLANTED, 12.0))
    np.save("data/cache/wear_bumps.npy", (fine - base).astype("<f4"))
    L = with_base(base)
    data = np.clip(np.round(np.stack(L) * 1000), -32767, 32767).astype("<i2")
    data.tofile(os.path.join(HERE, "surface.bin"))
    for z in zones:
        z["ring"] = [[round(p[0], 3), round(p[1], 3)] for p in z["ring"]]
        if "plane" in z:
            z["plane"] = [round(t, 6) for t in z["plane"]]
    json.dump({"x0": X0, "z0": Z0, "cell": CELL, "width": W, "depth": D, "fields": [f[0] for f in fields], "zones": zones},
              open(os.path.join(HERE, "surface.json"), "w", newline="\n"), indent=1)
    print("wrote", data.shape, data.nbytes, "bytes,", len(zones), "zones")


def grow(known, cuts, outer):
    """Nodes of the open ground, plus a ring of nodes past its open borders (where no break lies between)."""
    cutx, cutz = cuts
    lim = nd.binary_dilation(outer, iterations=3)
    for _ in range(3):
        g = known.copy()
        g[:, 1:] |= known[:, :-1] & ~cutx
        g[:, :-1] |= known[:, 1:] & ~cutx
        g[1:] |= known[:-1] & ~cutz
        g[:-1] |= known[1:] & ~cutz
        known = g & lim
    return known


if __name__ == "__main__":
    main()
