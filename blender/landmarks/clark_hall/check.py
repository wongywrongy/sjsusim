"""Checks the two shipped GLBs against the lidar surface, the footprint, the budgets and the door list.

    PYTHONUTF8=1 .venv/Scripts/python.exe blender/landmarks/clark_hall/check.py

Needs numpy only. Prints a table and ends with exit code 1 if a limit is broken.
"""
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import params as P  # noqa: E402

TMP = os.path.join(REPO, ".tmp", "clark_hall")
C, S = math.cos(math.radians(P.THETA)), math.sin(math.radians(P.THETA))
bad = []


def limit(ok, text):
    print("  %s  %s" % ("ok  " if ok else "FAIL", text))
    if not ok:
        bad.append(text)


def load(name):
    """Triangles as (n, 3, 3) in the grid frame: u, v, h."""
    src = os.path.join(REPO, "public", "models", "landmarks", name)
    dst = os.path.join(TMP, name.replace(".glb", ".f32"))
    r = subprocess.run(["node", os.path.join(HERE, "dump.mjs"), src, dst], capture_output=True, text=True, encoding="utf-8", cwd=REPO, check=True)
    info = json.loads(r.stdout)
    info["sha"] = hashlib.sha256(open(src, "rb").read()).hexdigest()
    t = np.fromfile(dst, np.float32).reshape(-1, 3, 3).astype(float)
    x, y, z = t[..., 0], t[..., 1], t[..., 2]
    return np.stack([x * C - z * S, -x * S - z * C, y + P.BASE_Y], -1), info


def to_grid(x, z):
    e, n = x - P.ANCHOR[0], -(z - P.ANCHOR[1])
    return e * C + n * S, -e * S + n * C


def top_at(tri, pts):
    """Height of the highest face over each (u, v) point; nan where there is none."""
    out = np.full(len(pts), -np.inf)
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    keep = np.abs(area) > 1e-7
    a, b, c, area = a[keep], b[keep], c[keep], area[keep]
    lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
    for i, (u, v) in enumerate(pts):
        k = np.nonzero((lo[:, 0] <= u) & (hi[:, 0] >= u) & (lo[:, 1] <= v) & (hi[:, 1] >= v))[0]
        if not len(k):
            continue
        A, B, D, w = a[k], b[k], c[k], area[k]
        s = ((u - A[:, 0]) * (D[:, 1] - A[:, 1]) - (v - A[:, 1]) * (D[:, 0] - A[:, 0])) / w
        t = ((B[:, 0] - A[:, 0]) * (v - A[:, 1]) - (B[:, 1] - A[:, 1]) * (u - A[:, 0])) / w
        ins = (s >= -1e-6) & (t >= -1e-6) & (s + t <= 1 + 1e-6)
        if ins.any():
            out[i] = (A[:, 2] + s * (B[:, 2] - A[:, 2]) + t * (D[:, 2] - A[:, 2]))[ins].max()
    out[np.isinf(out)] = np.nan
    return out


def section(tri, h):
    """Cut the model at height h: line segments (n, 2, 2)."""
    segs = []
    d = tri[:, :, 2] - h
    for t, e in zip(tri[(d.min(1) < 0) & (d.max(1) > 0)], d[(d.min(1) < 0) & (d.max(1) > 0)]):
        p = []
        for i in range(3):
            j = (i + 1) % 3
            if (e[i] < 0) != (e[j] < 0):
                k = e[i] / (e[i] - e[j])
                p.append(t[i, :2] + (t[j, :2] - t[i, :2]) * k)
        if len(p) == 2:
            segs.append(p)
    return np.array(segs)


def dist(pts, segs):
    """Distance from every point to the nearest segment."""
    a, d = segs[:, 0], segs[:, 1] - segs[:, 0]
    L = np.maximum((d * d).sum(1), 1e-12)
    out = []
    for p in pts:
        t = np.clip(((p - a) * d).sum(1) / L, 0, 1)
        out.append(np.sqrt(((a + d * t[:, None] - p) ** 2).sum(1)).min())
    return np.array(out)


def inside(u, v, ring):
    c = False
    for (u0, v0), (u1, v1) in zip(ring, ring[1:] + ring[:1]):
        if (v0 > v) != (v1 > v) and u < (u1 - u0) * (v - v0) / (v1 - v0) + u0:
            c = not c
    return c


def along(ring, step=0.25):
    pts = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        n = max(1, int(math.dist(a, b) / step))
        pts += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return np.array(pts)


def regions():
    """Name, u0, u1, v0, v1: each roof, kept a little inside its edges because the lidar grid is 0.5 m."""
    e = 0.8
    yield "tower south-west", P.SW["u0"] + e, P.SW["u1"] - e, P.SW["v0"] + e, P.SW["roof_v1"] - e
    yield "tower south-east", P.SE["u0"] + e, P.SE["u1"] - e, P.SE["v0"] + e, P.SE["roof_v1"] - e
    yield "tower north-west", P.NW["u0"] + e, P.NW["u1"] - e, P.NW["v0"] + e, P.NW["v1"] - e
    yield "tower north-east", P.NE["u0"] + 1.4, P.NE["u1"] - 1.4, P.NE["west_v0"] + 0.8, P.NE["v1"] - 1.2
    yield "west wing roof", P.WW["u0"] + 1.2, P.WW["u1"] - 1.2, P.WW["bay1"] + 1, P.WW["v1"] - 1.2
    yield "west wing roof, middle", P.WW["bay_u"] + 1.2, P.WW["u1"] - 1.2, P.WW["bay0"], P.WW["bay1"]
    yield "east wing roof", P.EW["u1"] + 1.2, P.EW["u0"] - 1.2, P.EW["bay1"] + 1, P.EW["v1"] - 1.2
    yield "east wing roof, middle", P.EW["u1"] + 1.2, P.EW["bay_u"] - 1.2, P.EW["bay0"], P.EW["bay1"]
    yield "niche south-west", P.SW["u0"] + 0.8, P.SW["ret_u"] - 0.2, P.SW["roof_v1"] + 0.3, P.SW["v1"] - 0.8
    yield "niche south-east", P.SE["ret_u"] + 0.2, P.SE["u1"] - 0.8, P.SE["roof_v1"] + 0.3, P.SE["v1"] - 0.8
    yield "main roof", -9.5, 9.5, -14.0, 13.0
    for n, r in (("south", P.SOUTH_ROOF), ("west", P.WEST_ROOF), ("east", P.EAST_ROOF)):
        a, b = sorted((r["eave"][0], r["ridge"][0]))
        if n == "south":
            yield "tile roof south", r["a0"] + 1, r["a1"] - 1, a + 0.5, b - 0.4
        else:
            yield "tile roof " + n, a + 0.5, b - 0.4, r["a0"] + 1, r["a1"] - 1
    A = P.PAV
    yield "entrance roof", A["u0"] + 1, A["u1"] - 1, A["roof_lo"][0] + 0.3, A["roof_hi"][0] - 1.6
    for i, r in enumerate(P.ROOF_UNITS):
        yield "roof unit %d" % (i + 1), r["u0"] + 1, r["u1"] - 1, r["v0"] + 0.8, r["v1"] - 0.8


def main():
    near, a = load(P.NAME + ".glb")
    far, b = load(P.NAME + "_lod1.glb")
    gpu = [sum(w * h * 4 * 4 / 3 for w, h in (t["size"] for t in i["textures"])) / 1e6 for i in (a, b)]
    print("Files")
    for n, i, g, lim in (("near", a, gpu[0], (100000, 4e6, 12, 45)), ("far ", b, gpu[1], (15000, 1e6, 4, 12))):
        limit(i["triangles"] <= lim[0] and i["bytes"] <= lim[1] and i["draws"] <= lim[2] and g <= lim[3],
              "%s %6d triangles, %.2f MB, %d draw calls, %d materials, %d textures using %.1f MB on the card, sha256 %s"
              % (n, i["triangles"], i["bytes"] / 1e6, i["draws"], i["materials"], len(i["textures"]), g, i["sha"][:12]))
        limit(i["uv1"], "%s second UV set on every part" % n)

    want = json.load(open(os.path.join(HERE, "dims.json"), encoding="utf-8"))["doors"]
    names = {n["name"] for n in a["nodes"]}
    miss = [n for d in want for n in d["nodes"] if n not in names]
    limit(not miss, "%d door leaves in the file by name%s" % (sum(len(d["nodes"]) for d in want), ": missing " + ", ".join(miss) if miss else ""))

    man = json.load(open(os.path.join(REPO, "public/data/manifest.json"), encoding="utf-8"))
    print("Heights against the lidar surface (0.5 m grid), model minus lidar")
    meta = json.load(open(os.path.join(REPO, "data/derived/dsm_height.json"), encoding="utf-8"))
    dsm = np.load(os.path.join(REPO, "data/derived/dsm_height.npy"), mmap_mode="r")
    gnd = np.load(os.path.join(REPO, "data/derived/ground.npy"), mmap_mode="r")
    ix = np.arange(round((P.ANCHOR[0] - 60 - meta["minX"]) / 0.5), round((P.ANCHOR[0] + 60 - meta["minX"]) / 0.5))
    iz = np.arange(round((P.ANCHOR[1] - 60 - meta["minZ"]) / 0.5), round((P.ANCHOR[1] + 60 - meta["minZ"]) / 0.5))
    X, Zg = np.meshgrid(meta["minX"] + ix * 0.5, meta["minZ"] + iz * 0.5)
    U, V = to_grid(X, Zg)
    H = np.asarray(dsm[np.ix_(iz, ix)], float) + np.asarray(gnd[np.ix_(iz, ix)], float) - man["y0"]      # sea level to world Y
    allerr = []
    for name, u0, u1, v0, v1 in regions():
        m = (U > u0) & (U < u1) & (V > v0) & (V < v1)
        pts, h = np.stack([U[m], V[m]], 1), H[m]
        n, f = top_at(near, pts), top_at(far, pts)
        e = n - h
        ok = ~np.isnan(e)
        if not ok.all():
            limit(False, "%-24s no surface under %d of %d samples" % (name, (~ok).sum(), len(e)))
        if not ok.any():
            continue
        allerr.append(e[ok])
        limit(abs(np.median(e[ok])) < 0.5, "%-24s lidar %6.2f  model %6.2f  median error %+.2f m, 90%% within %.2f m (%d samples); far model %+.2f"
              % (name, np.median(h), np.nanmedian(n), np.median(e[ok]), np.percentile(np.abs(e[ok]), 90), ok.sum(), np.nanmedian(f - h)))
    e = np.concatenate(allerr)
    ins = np.array([inside(u, v, P.OSM_RING) for u, v in zip(U.ravel(), V.ravel())]).reshape(U.shape)
    for tag, t in (("near", near), ("far ", far)):               # every sample over the whole footprint, edges included
        d = top_at(t, np.stack([U[ins], V[ins]], 1)) - H[ins]
        hole = np.isnan(d) | (d < -8)
        limit(hole.mean() < 0.005 and np.mean(np.abs(d[~hole]) > 1) < 0.08, "%s whole footprint: %d samples, %d with a hole, %.1f%% off by more than 1 m (wall edges), %.1f%% within 0.25 m"
              % (tag, len(d), hole.sum(), 100 * np.mean(np.abs(d[~hole]) > 1), 100 * np.mean(np.abs(d[~hole]) < 0.25)))
        if hole.sum():
            print("        holes near", sorted({(round(float(a) / 2) * 2, round(float(b) / 2) * 2) for a, b in zip(U[ins][hole], V[ins][hole])})[:12])
    print("        all roofs: median error %+.2f m, median size %.2f m, 90%% within %.2f m" % (np.median(e), np.median(np.abs(e)), np.percentile(np.abs(e), 90)))

    print("Outline against the OSM footprint")
    # the square tops of wings and towers are what the map outline follows; the pavilion only exists near the ground
    cut = np.concatenate([section(near, h) for h in (16.9, 20.9, 23.0)])
    ring = along(P.OSM_RING)
    pav = (ring[:, 1] < -21.12) & (ring[:, 0] > -30) & (ring[:, 0] < 0)
    d = dist(ring[~pav], cut)
    limit(np.percentile(d, 90) < 0.5 and d.max() < 0.8, "walls: median %.2f m, 90%% within %.2f m, worst %.2f m" % (np.median(d), np.percentile(d, 90), d.max()))
    fascia = section(near, 2.8)
    print("        entrance: the map stops at v %.2f, the lidar and the model run on to the fascia at v %.2f" % (min(p[1] for p in P.OSM_RING), fascia[..., 1].min()))
    print("        building from %.2f to %.2f m" % (near[..., 2].min(), near[..., 2].max()))
    me = next(x for x in man["buildings"] if x["id"] == P.MANIFEST_ID)
    limit(math.hypot(me["anchor"][0] - P.ANCHOR[0], me["anchor"][2] - P.ANCHOR[1]) < 0.02, "anchor in the manifest is the one the model was built around")
    print("PROBLEMS: %d" % len(bad) if bad else "all checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
