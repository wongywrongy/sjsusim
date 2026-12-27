"""Where people walk on campus, 0..1 on a 0.6 m grid along the street grid.

    npx tsx labs/nature/tools/wear-tiles.ts
    .venv/Scripts/python.exe labs/nature/tools/campus_lanes.py        writes data/cache/wear/lanes.npy (raw use: lanes_raw.npy)

Trips between every door (public/data/nav/doors.json), every street crossing and the ends of the region, each along its cheapest way:
paving costs its length, lawn and beds more, the foot of a wall more, a mapped walkway (walk.json) less. Three rounds with the ground
priced a little differently, so a crowd spreads as it does in life. Same input, same bytes.
"""
import json
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.."))
TILES = f"{ROOT}/data/cache/wear/tiles"
SOFT = (0, 12, 13, 17)
LAWN = (1, 16)
ROUNDS = 3


def load_json(p):
    return json.load(open(f"{ROOT}/{p}", encoding="utf-8"))


INDEX = load_json("data/cache/wear/tiles/index.json")
C, S = np.cos(INDEX["angle"]), np.sin(INDEX["angle"])


def ab(x, z):
    return x * C - z * S, x * S + z * C


def read(name, w, d):
    raw = zlib.decompress(open(f"{TILES}/{name}.bin", "rb").read(), -15)
    n = w * d
    return np.frombuffer(raw, "<i2", n).reshape(d, w).astype(np.float32) / 1000, np.frombuffer(raw, np.uint8, n, n * 2).reshape(d, w)


def lattice(seed, n=256):
    """A wrapped picture of random numbers, ready for smooth sampling anywhere: the same value at one place from every tile."""
    return nd.spline_filter(np.random.default_rng(seed).random((n, n)), order=3, mode="grid-wrap")


def noise(a, b, size, seed, octaves=3, gain=0.5):
    """Value noise at the street grid coordinates of the rows (b) and columns (a), features `size` metres across, 0..1, mean near 0.5."""
    out, amp, tot = np.zeros((len(b), len(a))), 1.0, 0.0
    for o in range(octaves):
        g = lattice(seed * 101 + o)
        out += amp * nd.map_coordinates(g, np.meshgrid(b / size + 1000, a / size + 1000, indexing="ij"), order=3, mode="grid-wrap", prefilter=False)
        tot += amp
        amp *= gain
        size /= 2.1
    return np.clip(0.5 + (out / tot - 0.5) * 1.5, 0, 1)


def grid():
    w = INDEX["wide"]
    h, s = read("campus", w["w"], w["d"])
    a = w["a0"] + (np.arange(w["w"]) + 0.5) * w["step"]
    b = w["b0"] + (np.arange(w["d"]) + 0.5) * w["step"]
    return h, s, a, b, w["step"]


def problem():
    h, s, a, b, step = grid()
    n, m = s.shape
    px = lambda p: ((ab(*p)[0] - INDEX["wide"]["a0"]) / step, (ab(*p)[1] - INDEX["wide"]["b0"]) / step)
    walk = load_json("public/data/nav/walk.json")["edges"]
    way, cross = Image.new("L", (m, n)), Image.new("L", (m, n))
    dw, dc = ImageDraw.Draw(way), ImageDraw.Draw(cross)
    ends = []
    for e in walk:
        pts = [px(p[:2]) for p in e["points"]]
        dw.line(pts, fill=1, width=3)
        if e["kind"] == "crossing":
            dc.line(pts, fill=1, width=6)
            ends += [e["points"][0][:2], e["points"][-1][:2]]
    way, cross = np.asarray(way) > 0, np.asarray(cross) > 0
    shut = ((s == 9) | (s == 11) | (s == 255)) & ~way
    price = np.ones((n, m))
    price[np.isin(s, LAWN)] = 2.6
    price[np.isin(s, SOFT)] = 9.0
    price[np.isin(s, (6,))] = 4.0
    price[np.isin(s, (7,))] = 1.7
    price[cross] = 1.0
    price *= np.where(way & ~np.isin(s, SOFT + LAWN), 0.88, 1.0)
    price += 1.6 * np.exp(-nd.distance_transform_edt(~shut) * step / 0.7)
    price += 0.5 * np.exp(-nd.distance_transform_edt(np.isin(s, SOFT + LAWN) == 0) * step / 0.5) * ~np.isin(s, SOFT + LAWN)
    # doors, through the outer end of their walk edge; one stop for doors within 12 m of each other in one building
    goals = []
    size = {q["id"]: sum(abs(sum(p[0] * r[1] - r[0] * p[1] for p, r in zip(f["outer"], f["outer"][1:] + f["outer"][:1]))) / 2 for f in q["footprint"]) for q in load_json("public/data/manifest.json")["buildings"]}
    outer = {e["id"][5:]: e["points"] for e in walk if e["id"].startswith("door.")}
    doors = load_json("public/data/nav/doors.json")
    count = {}
    for q in doors:
        count[q["building"]] = count.get(q["building"], 0) + 1
    for q in sorted(doors, key=lambda q: q["id"]):
        x, z = outer.get(q["id"], [[q["x"], q["z"]]])[min(1, len(outer.get(q["id"], [0])) - 1)][:2]
        wt = min(np.sqrt(size.get(q["building"], 400.0)) / 40, 3) / count[q["building"]]
        for g in goals:
            if g[3] == q["building"] and np.hypot(g[0] - x, g[1] - z) < 12:
                g[2] += wt
                break
        else:
            goals.append([x, z, wt, q["building"]])
    for x, z in ends:
        if all(g[3] != "street" or np.hypot(g[0] - x, g[1] - z) > 22 for g in goals):
            goals.append([x, z, 0.9, "street"])
    out = []
    aa, bb = np.meshgrid(a, b)
    for x, z, wt, who in goals:
        p, q = ab(x, z)
        if not (a[3] < p < a[-4] and b[3] < q < b[-4]):
            continue
        d = np.where(shut, 1e9, np.hypot(aa - p, bb - q))
        k = int(d.argmin())
        if d.ravel()[k] < 6:
            out.append((k, wt, who, p, q))
    return h, s, shut, price, out


def graph(h, shut, price, round_):
    n, m = shut.shape
    _, _, a, b, step = grid()
    p2 = price * (0.72 + 0.56 * noise(a, b, 9.0, 40 + round_, 2)) if round_ else price
    idx = np.arange(n * m).reshape(n, m)
    f, t, w = [], [], []
    for dj, di in ((0, 1), (1, 0), (1, 1), (1, -1), (1, 2), (2, 1), (2, -1), (1, -2), (1, 3), (3, 1), (3, -1), (1, -3)):
        p, q = idx[: n - dj, max(0, -di): m - max(0, di)].ravel(), idx[dj:, max(0, di): m + min(0, di)].ravel()
        ok = ~shut.ravel()[p] & ~shut.ravel()[q] & (np.abs(h.ravel()[p] - h.ravel()[q]) < 0.5)
        f.append(p[ok]); t.append(q[ok]); w.append((np.hypot(dj, di) * step * (p2.ravel()[p] + p2.ravel()[q]) / 2)[ok])
    return csr_matrix((np.concatenate(w), (np.concatenate(f), np.concatenate(t))), (n * m, n * m))


def work(job):
    round_, part, of = job
    h, s, shut, price, goals = problem()
    g = graph(h, shut, price, round_)
    use = np.zeros(shut.size)
    for i in range(part, len(goals), of):
        k, wi, who, p, q = goals[i]
        _, back = dijkstra(g, directed=False, indices=k, return_predecessors=True)
        for kj, wj, whoj, pj, qj in goals[:i]:
            far = np.hypot(p - pj, q - qj)
            if far < 6 or (who == whoj and who != "street"):
                continue
            trips = wi * wj * np.exp(-far / 220)
            at = kj
            way = []
            while at >= 0 and at != k:
                way.append(at)
                at = back[at]
            if at == k:
                use[way] += trips
    return use


def main():
    jobs = [(r, p, 4) for r in range(ROUNDS) for p in range(4)]
    with ProcessPoolExecutor(3) as pool:
        use = sum(pool.map(work, jobs))
    h, s, shut, price, goals = problem()
    use = use.reshape(shut.shape) / ROUNDS
    np.save(f"{ROOT}/data/cache/wear/lanes_raw.npy", use.astype(np.float32))
    print(f"[lanes] {len(goals)} places, most used cell {use.max():.1f}")
    finish()


def finish():
    use = np.load(f"{ROOT}/data/cache/wear/lanes_raw.npy").astype(float)
    # a stream of people is a metre or two wide; a crowd's is wider
    wide = 0.65 * nd.gaussian_filter(use, 1.2) + 0.35 * nd.gaussian_filter(use, 2.6)
    top = np.percentile(wide[wide > 0.02 * wide.max()], 90)
    # strongest along the middle of each stream, however many walk it, so a lane keeps an edge on a busy walk too
    crest = nd.gaussian_filter(nd.maximum_filter(wide, footprint=np.hypot(*np.mgrid[-7:8, -7:8]) <= 7.2), 2.5)
    lane = (wide / np.maximum(crest, 1e-6)).clip(0, 1) ** 1.1 * np.clip(crest / top, 0, 1) ** 0.38
    np.save(f"{ROOT}/data/cache/wear/lanes.npy", np.clip(lane, 0, 1).astype(np.float32))


if __name__ == "__main__":
    finish() if "--finish" in sys.argv else main()
