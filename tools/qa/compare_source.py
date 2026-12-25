"""The shipped map against its sources, worst first. Nothing here trusts the pipeline's own report (manifest `qa`).

  .venv/Scripts/python tools/qa/compare_source.py [--pub DIR] [--out DIR]

1. Every OSM building is in the manifest, and nothing else is.
2. Footprints: raw lat/lon converted again with shared/coords.py, against the shipped outlines (meters).
3. Anchors on the footprint centroid, baseY on the ground of the lidar raster.
4. Heights: the shape the manifest describes (walls, roof levels, ridge) against the lidar surface, cell by cell.
5. Position against the lidar: slide each footprint over the measured roofs; where does it fit best?
6. Two buildings in one place: OpenStreetMap maps some buildings twice, as a whole and as a part.
7. Paths, areas and points against the raw file. Terrain against the ground raster. Trees: height, and not in a building or on a road.
Every check is told apart from its neighbour by a stable key, so two runs can be compared.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / "lib"))
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402
import part as P  # noqa: E402

a = P.args()
part = P.Part("source", "Shipped map against OpenStreetMap and the lidar survey", a.out)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


RAW = ROOT / "data" / "raw"
DER = ROOT / "data" / "derived"
manifest = load(a.pub / "data" / "manifest.json")
entries = {b["id"]: b for b in manifest["buildings"]}


def who(b):
    return b["name"] or "%s (%s)" % (b["id"], b["kind"])


def at(x, z):
    return "(%.1f, %.1f)" % (x, z)


def local(geometry):
    return [coords.to_local(p["lat"], p["lon"]) for p in geometry]


def shape(polys):
    return unary_union([Polygon(p["outer"], p.get("holes") or []).buffer(0) for p in polys])


# ---------- 1 and 2. the same buildings in the same places ----------

raw = {}  # id -> list of raw rings (as lines)
raw_tags = {}
for e in load(RAW / "buildings.json")["elements"]:
    if e["type"] == "way" and e.get("geometry"):
        raw["w%d" % e["id"]] = [local(e["geometry"])]
        raw_tags["w%d" % e["id"]] = e.get("tags", {})
for e in load(RAW / "building_relations.json")["elements"]:
    rings = [local(m["geometry"]) for m in e.get("members", []) if m.get("geometry") and m.get("role") in ("outer", "inner", "")]
    if rings:
        raw["r%d" % e["id"]] = rings
        raw_tags["r%d" % e["id"]] = e.get("tags", {})

# What was changed on purpose: buildings left out or added, ways and areas corrected on the city's aerial photos of 2026.
OV = load(ROOT / "data" / "overrides" / "buildings.json")
FIXED = load(ROOT / "data" / "overrides" / "ground.json")
left_out = [i for i in raw if i not in entries and (OV.get(i) or {}).get("skip")]
missing = [i for i in raw if i not in entries and i not in left_out]
unknown = [i for i in entries if i not in raw]
if left_out:
    part.add("pass", "ids:left-out", "%d OpenStreetMap outlines are left out on purpose (data/overrides/buildings.json), because another model covers them: %s" % (len(left_out), ", ".join("%s %s" % (i, raw_tags[i].get("name", "")) for i in left_out)))
if missing:
    part.add("fail", "ids:missing", "%d buildings from OpenStreetMap are not in the manifest: %s" % (len(missing), ", ".join("%s %s" % (i, raw_tags[i].get("name", "")) for i in missing[:6])), rank=90)
if unknown:
    part.add("warn", "ids:unknown", "%d manifest entries have no OpenStreetMap source: %s" % (len(unknown), ", ".join(unknown[:6])), rank=20)

errors = []
for i, rings in raw.items():
    b = entries.get(i)
    if not b:
        continue
    lines = [LineString(r) for r in rings if len(r) > 1]
    src = unary_union(lines)
    ours = unary_union([LineString(list(r) + [r[0]]) for p in b["footprint"] for r in [p["outer"]] + (p.get("holes") or [])])
    d = max(src.hausdorff_distance(ours), ours.hausdorff_distance(src))
    c0 = np.mean([p for r in rings for p in (r[:-1] if r[0] == r[-1] else r)], axis=0)
    c1 = np.mean([q for p in b["footprint"] for r in [p["outer"]] + (p.get("holes") or []) for q in r], axis=0)
    errors.append((d, i, float(c1[0] - c0[0]), float(c1[1] - c0[1])))
errors.sort(reverse=True)
POS = 0.05  # shipped files are rounded to 1 cm
for d, i, dx, dz in errors:
    if d <= POS:
        break
    b = entries[i]
    moved = math.hypot(dx, dz)
    part.add("fail", "footprint:%s" % i, "%s: outline is %.2f m off its OpenStreetMap source%s" % (who(b), d, " (moved %.2f m: %+.2f east, %+.2f south)" % (moved, dx, dz) if moved > POS else ""), rank=100 + d, x=b["anchor"][0], z=b["anchor"][2], error=round(d, 3))
ds = np.array([e[0] for e in errors])
part.numbers.update(buildings=len(entries), footprintsCompared=len(errors), footprintMaxErrorM=round(float(ds.max()), 3), footprintMedianErrorM=round(float(np.median(ds)), 4))
if ds.max() <= POS and not missing:
    part.add("pass", "footprints", "all %d outlines match OpenStreetMap: worst %.3f m" % (len(errors), ds.max()))

for i, b in entries.items():
    c = shape(b["footprint"]).centroid
    d = math.hypot(c.x - b["anchor"][0], c.y - b["anchor"][2])
    if d > 0.1:
        part.add("fail", "anchor:%s" % i, "%s: anchor is %.2f m from the footprint's centroid; a hand-made model would be placed off by that" % (who(b), d), rank=60 + d, x=b["anchor"][0], z=b["anchor"][2])
    if abs(b["anchor"][1] - b["baseY"]) > 0.05:
        part.add("fail", "anchorY:%s" % i, "%s: anchor height %.2f is not baseY %.2f" % (who(b), b["anchor"][1], b["baseY"]), rank=60, x=b["anchor"][0], z=b["anchor"][2])

# ---------- the lidar rasters ----------

meta = load(DER / "dsm_height.json")
CELL, X0, Z0 = meta["cell"], meta["minX"], meta["minZ"]
above = np.load(DER / "dsm_height.npy", mmap_mode="r")
klass = np.load(DER / "dsm_class.npy", mmap_mode="r")
ground = np.load(DER / "ground.npy", mmap_mode="r")
D, W = above.shape
y0 = manifest["y0"]

# Which way up is the raster? Prove it: King Library is a tall block, and mirrored positions are not.
lib = next((b for b in entries.values() if b["name"] and "King" in b["name"] and "Library" in b["name"]), None)
if lib:
    x, z = lib["anchor"][0], lib["anchor"][2]
    ix, iz = int(round((x - X0) / CELL)), int(round((z - Z0) / CELL))
    here = float(np.median(above[iz - 10:iz + 11, ix - 10:ix + 11]))
    izm = D - 1 - iz
    mirrored = float(np.median(above[izm - 10:izm + 11, ix - 10:ix + 11]))
    if not (here > 25 and here > mirrored + 10):
        part.add("fail", "raster", "the height raster does not line up with the map: %.1f m at King Library, %.1f m at its mirror image" % (here, mirrored), rank=99)


def window(poly, pad):
    x0, z0, x1, z1 = poly.bounds
    i0 = max(0, int(math.floor((x0 - pad - X0) / CELL)))
    j0 = max(0, int(math.floor((z0 - pad - Z0) / CELL)))
    i1 = min(W, int(math.ceil((x1 + pad - X0) / CELL)) + 1)
    j1 = min(D, int(math.ceil((z1 + pad - Z0) / CELL)) + 1)
    return i0, j0, i1, j1


SS = 4  # outlines are drawn four times finer than the raster, then averaged


def mask(poly, win):
    """Share of each cell covered by a shapely polygon."""
    i0, j0, i1, j1 = win
    img = Image.new("L", ((i1 - i0) * SS, (j1 - j0) * SS), 0)
    dr = ImageDraw.Draw(img)

    def px(ring):
        return [(((x - X0) / CELL - i0 + 0.5) * SS - 0.5, ((z - Z0) / CELL - j0 + 0.5) * SS - 0.5) for x, z in ring.coords]
    for p in ([poly] if poly.geom_type == "Polygon" else [g for g in poly.geoms if g.geom_type == "Polygon"]):
        if p.is_empty:
            continue
        dr.polygon(px(p.exterior), fill=1)
        for h in p.interiors:
            dr.polygon(px(h), fill=0)
    m = np.asarray(img, dtype=np.float32)
    return m.reshape(j1 - j0, SS, i1 - i0, SS).mean(axis=(1, 3))


# ---------- 3 and 4. ground and heights ----------

def model_surface(b, win, inside):
    """World Y of the roof the manifest describes, per cell. Same rule as entryVolumes in src/app/extrude.ts, plus the roof's pitch."""
    base = b["baseY"]
    roof = b.get("roof") or {}
    top = np.full(inside.shape, base + b["height"], dtype=np.float32)
    ridge = roof.get("ridgeHeight")
    parts = [p for p in b.get("parts") or [] if p["height"] > p["minHeight"] + 0.05]
    if ridge and ridge > b["height"] + 0.3 and roof.get("shape") != "flat":
        dist = ndimage.distance_transform_edt(inside) * CELL
        if roof.get("shape") in ("gabled", "shed") and roof.get("ridgeAzimuthDeg") is not None:
            az = math.radians(roof["ridgeAzimuthDeg"])
            jj, ii = np.nonzero(inside)
            across = (ii * CELL) * math.cos(az) + (jj * CELL) * math.sin(az)
            u = (across - across.min()) / max(1e-6, across.max() - across.min())
            f = np.zeros(inside.shape, dtype=np.float32)
            f[jj, ii] = 1 - np.abs(2 * u - 1) if roof["shape"] == "gabled" else 0.5  # a shed's low side is unknown: use its middle
        else:
            f = dist / max(1e-6, dist.max())
        top = np.maximum(top, base + b["height"] + (ridge - b["height"]) * np.clip(f, 0, 1))
    if parts:
        low = [p for p in parts if p["minHeight"] < 0.5]
        foot = shape(b["footprint"]).area
        cover = sum(shape([p["footprint"]]).area for p in low)
        body = np.full(inside.shape, -np.inf, dtype=np.float32) if cover >= 0.8 * foot else top.copy()
        for p in sorted(parts, key=lambda q: q["height"]):
            m = mask(shape([p["footprint"]]), win) > 0.5
            body[m] = np.maximum(body[m], base + p["height"])
        top = np.where(np.isfinite(body), body, top)
    return top


rows = []
offsets = []
no_lidar = []
base_err = []
for i, b in entries.items():
    poly = shape(b["footprint"])
    if poly.is_empty:
        continue
    win = window(poly, 5.0)
    i0, j0, i1, j1 = win
    if i1 - i0 < 6 or j1 - j0 < 6:
        continue
    cov = mask(poly, win)
    inside = cov > 0.5
    A = np.asarray(above[j0:j1, i0:i1])
    K = np.asarray(klass[j0:j1, i0:i1])
    G = np.asarray(ground[j0:j1, i0:i1]) - y0
    # Ground along the outline: the walls must reach down to it everywhere.
    ring = ndimage.binary_dilation(inside, iterations=2) & ~ndimage.binary_dilation(inside, iterations=1)
    if ring.any():
        jj, ii = np.nonzero(ring)
        g = G[jj, ii]
        k = int(np.argsort(g)[max(0, int(len(g) * 0.02))])  # the lowest spot, leaving out the odd stray cell
        base_err.append((b["baseY"] - float(g[k]), i, (X0 + (i0 + ii[k]) * CELL, Z0 + (j0 + jj[k]) * CELL), float(np.median(g))))
    core = ndimage.binary_erosion(inside, iterations=2)  # 1 m in: walls and overhanging trees blur the edge
    if core.sum() < 24:
        core = inside
    roofs = core & (K == 6)
    share = roofs.sum() / max(1, core.sum())
    if roofs.sum() < 16 or share < 0.25:
        no_lidar.append((poly.area, i, share))
    else:
        S = A + G  # measured surface, world Y
        M = model_surface(b, win, inside)
        if b["kind"] == "roof":  # an open canopy: where a taller building hangs over it, the survey sees that one
            up = S[roofs]
            level = max(np.arange(float(up.min()), float(up.max()) + 0.5, 0.25), key=lambda v: int((np.abs(up - v) < 0.75).sum()))
            most = roofs & (np.abs(S - level) < 2.0)  # the level most of it is at
            if most.sum() >= 0.4 * roofs.sum():
                roofs = most
        e = (M - S)[roofs]
        top_l = float(np.percentile(S[roofs], 98)) - b["baseY"]
        top_m = float(np.percentile(M[roofs], 98)) - b["baseY"]
        rows.append(dict(id=i, b=b, median=float(np.median(e)), mad=float(np.median(np.abs(e))), off=float((np.abs(e) > 2).mean()), top_l=top_l, top_m=top_m, wall=b["height"], cells=int(roofs.sum()), area=poly.area))
    # Slide the outline over the measured roofs. A cell counts as roof if the survey says building and it is over 2 m high.
    R = ((K == 6) & (A > 2.0)).astype(np.float32)
    if share >= 0.6 and poly.area > 60:
        rim = ndimage.binary_dilation(inside, iterations=3) & ~ndimage.binary_dilation(inside, iterations=1)
        kernel = inside / inside.sum() - rim / max(1, rim.sum())
        big = window(poly, 12.0)
        RB = ((np.asarray(klass[big[1]:big[3], big[0]:big[2]]) == 6) & (np.asarray(above[big[1]:big[3], big[0]:big[2]]) > 2.0)).astype(np.float32)
        oj, oi = j0 - big[1], i0 - big[0]
        n = 12  # up to 6 m each way
        score = np.full((2 * n + 1, 2 * n + 1), -9.0)
        h, w = inside.shape
        for v in range(-n, n + 1):
            for u in range(-n, n + 1):
                jj, ii = oj + v, oi + u
                if jj < 0 or ii < 0 or jj + h > RB.shape[0] or ii + w > RB.shape[1]:
                    continue
                score[v + n, u + n] = float((RB[jj:jj + h, ii:ii + w] * kernel).sum())
        v, u = np.unravel_index(int(np.argmax(score)), score.shape)
        best = score[v, u]

        def sub(q, c):
            if c <= 0 or c >= 2 * n:
                return 0.0
            l, m, r = q[c - 1], q[c], q[c + 1]
            k = l - 2 * m + r
            return 0.0 if k >= 0 else float(np.clip(0.5 * (l - r) / k, -0.5, 0.5))
        dx = (u - n + sub(score[v, :], u)) * CELL
        dz = (v - n + sub(score[:, u], v)) * CELL
        offsets.append((math.hypot(dx, dz), i, dx, dz, float(best), float(score[n, n])))

built_after = {i for i, b in entries.items() if (b.get("qa") or {}).get("builtAfterLidar")}
rows.sort(key=lambda r: -max(abs(r["median"]), abs(r["top_m"] - r["top_l"]) * 0.7, r["off"] * 4))
far = [r for r in rows if not r["b"]["campus"] and r["b"]["tier"] == "backdrop"]
close = [r for r in rows if r not in far]
flagged = 0
modelled = [r for r in close if (r["b"].get("model") or {}).get("path")]  # drawn as a GLB: check-models.mjs judges that
close = [r for r in close if r not in modelled]
part.numbers["heightsJudgedAsModels"] = len(modelled)
for r in close:
    b = r["b"]
    dtop = r["top_m"] - r["top_l"]
    worst = max(abs(r["median"]), abs(dtop))
    if worst <= 1.5 and r["off"] <= 0.3:
        continue
    flagged += 1
    note = " (built after the survey, so the lidar is not a fair judge)" if r["id"] in built_after or "Interdisciplinary Science" in (b["name"] or "") else ""
    status = "fail" if worst > 6 and not note else "warn"
    bits = []
    if abs(dtop) > 1.5:
        bits.append("its highest part is %.1f m, the survey says %.1f m (%+.1f)" % (r["top_m"], r["top_l"], dtop))
    if abs(r["median"]) > 1.0:
        bits.append("the typical roof is %.1f m too %s" % (abs(r["median"]), "high" if r["median"] > 0 else "low"))
    if r["off"] > 0.3:
        bits.append("%d%% of the roof is more than 2 m off" % round(r["off"] * 100))
    part.add(status, "height:%s" % r["id"], "%s: %s%s" % (who(b), "; ".join(bits) or "roof off by %.1f m" % worst, note), rank=min(59, 20 + worst * 2 + r["off"] * 10 + (8 if b["tier"] == "landmark" else 0)), x=b["anchor"][0], z=b["anchor"][2], top=round(r["top_m"], 2), lidarTop=round(r["top_l"], 2), median=round(r["median"], 2))
bad_far = [r for r in far if max(abs(r["median"]), abs(r["top_m"] - r["top_l"])) > 3]
if bad_far:
    part.add("warn", "height:backdrop", "%d of %d city buildings around the campus are more than 3 m off in height. Worst: %s" % (len(bad_far), len(far), ", ".join("%s at %s %+.1f m" % (who(r["b"]), at(r["b"]["anchor"][0], r["b"]["anchor"][2]), r["top_m"] - r["top_l"]) for r in sorted(bad_far, key=lambda r: -abs(r["top_m"] - r["top_l"]))[:4])), rank=12)


def stats(v):
    v = np.abs(np.array(v))
    return [round(float(np.median(v)), 2), round(float(np.percentile(v, 90)), 2), round(float(v.max()), 2)] if len(v) else None


part.numbers.update(heightsCompared=len(rows), campusHeights=len(close), campusHeightsFlagged=flagged, noLidarRoof=len(no_lidar), campusTopErrorM_median_p90_max=stats([r["top_m"] - r["top_l"] for r in close]), campusTypicalErrorM_median_p90_max=stats([r["median"] for r in close]), cityTopErrorM_median_p90_max=stats([r["top_m"] - r["top_l"] for r in far]))
hidden = [entries[i] for ar, i, s in sorted(no_lidar, reverse=True) if entries[i]["campus"]]
if hidden:
    part.add("warn", "height:unseen", "%d campus buildings have no measured roof to compare with (trees, or built later): %s" % (len(hidden), ", ".join("%s %.1f m (%s)" % (who(b), b["height"], b["heightSource"]) for b in hidden[:5])), rank=8)

# How far the ground falls below each base. Generated walls follow it down on their own (addEntry in src/app/buildings.ts,
# and check-pictures.mjs measures that in the drawn scene); a hand-made model has to be built that deep.
base_err.sort(key=lambda t: -t[0])
part.numbers["groundBelowBaseAtLandmarksM"] = {who(entries[i]): {"drop": round(d, 2), "at": [round(x, 1), round(z, 1)]} for d, i, (x, z), _ in base_err if entries[i]["tier"] == "landmark" and d > 0.3}
wrong = [(b["baseY"] - med, i) for d, i, _, med in base_err for b in [entries[i]] if abs(b["baseY"] - med) > 0.75]
wrong.sort(key=lambda t: -abs(t[0]))
if wrong:
    part.add("warn", "base:median", "%d buildings have a base more than 0.75 m off the typical ground around them, so their doors would float or be buried: %s" % (len(wrong), ", ".join("%s %+.1f m" % (who(entries[i]), d) for d, i in wrong[:5])), rank=22)
part.numbers.update(groundBelowBaseM_median_p90_max=stats([t[0] for t in base_err]))

# ---------- 5. best fit on the measured roofs ----------

sure = [o for o in offsets if o[4] > 0.55]
if sure:
    mx, mz = float(np.median([o[2] for o in sure])), float(np.median([o[3] for o in sure]))
    part.numbers.update(fitCompared=len(sure), fitShiftAllM=[round(mx, 2), round(mz, 2)], fitOffsetM_median_p90_max=stats([o[0] for o in sure]))
    if math.hypot(mx, mz) > 0.5:
        part.add("fail", "fit:all", "the whole map sits %.2f m off the measured roofs (%+.2f east, %+.2f south)" % (math.hypot(mx, mz), mx, mz), rank=70)
    for d, i, dx, dz, best, zero in sorted(sure, reverse=True):
        b = entries[i]
        if d < 1.5 or best - zero < 0.08:
            continue
        if not b["campus"] and d < 2.5:
            continue
        part.add("fail" if d > 3 and b["campus"] else "warn", "fit:%s" % i, "%s: fits the measured roof best %.1f m away (%+.1f east, %+.1f south; match %.0f%% there, %.0f%% here)" % (who(b), d, dx, dz, best * 100, zero * 100), rank=(30 if b["campus"] else 5) + d, x=b["anchor"][0], z=b["anchor"][2])

# ---------- 6. two buildings in one place ----------

ids = list(entries)
polys = [shape(entries[i]["footprint"]) for i in ids]
tree = STRtree(polys)
twice = []
for n, p in enumerate(polys):
    for m in tree.query(p):
        if m <= n:
            continue
        shared = p.intersection(polys[m]).area
        if shared < 3 or shared < 0.03 * min(p.area, polys[m].area):
            continue
        both = p.intersection(polys[m])
        win = window(both, 1.0)
        one, two = (model_surface(entries[ids[k]], win, mask(polys[k], win) > 0.5) for k in (n, m))
        inside = mask(both, win) > 0.5
        level = float((inside & (np.abs(one - two) < 0.06)).sum()) * CELL * CELL  # roofs at the same height flicker
        twice.append((level, shared, ids[n], ids[m], both.representative_point()))
part.numbers.update(buildingPairsInOnePlace=len(twice), sharedM2=round(sum(t[1] for t in twice)))
for level, shared, i, j, spot in sorted(twice, key=lambda t: (-t[0], -t[1])):
    A, B = sorted((entries[i], entries[j]), key=lambda b: -shape(b["footprint"]).area)
    if not (A["campus"] or B["campus"]) and level < 3:
        continue
    text = "%s and %s stand in the same place: %.0f m2 are built twice" % (who(A), who(B), shared)
    if level >= 3:
        text += ", and %.0f m2 of their roofs lie at the same height, which flickers" % level
    modelled_one = next((b for b in (A, B) if (b.get("model") or {}).get("path")), None)
    if modelled_one:
        text += ". %s has a hand-made model, so the other box sticks into it" % who(modelled_one)
    part.add("fail" if (level >= 20 or modelled_one) and (A["campus"] or B["campus"]) else "warn", "twice:%s:%s" % (A["id"], B["id"]), text, rank=min(64, (46 if A["campus"] or B["campus"] else 10) + math.sqrt(max(level, shared * 0.1)) / 8), x=spot.x, z=spot.y)
if not twice:
    part.add("pass", "twice", "no two buildings stand in the same place")

# ---------- 7. paths, areas, points, terrain, trees ----------

SURVEYED = {"street_lamp", "street_light", "parking_meter", "bike_rack", "bicycle_parking", "traffic_signals", "fire_hydrant"}  # pipeline/city_layers/place.py
NUDGED = {"bench", "waste_basket", "post_box", "bike_rack", "information", "recycling"}  # moved off the walking line by pipeline/city_layers/merge.py, up to 1.5 m
for name, kind in (("ways", "paths"), ("areas", "areas"), ("points", "points")):
    f = a.pub / "data" / (kind + ".json")
    if not f.exists():
        part.add("warn", "layer:%s" % kind, "%s.json is not shipped" % kind, rank=30)
        continue
    src = {}
    for e in load(RAW / (name + ".json"))["elements"]:
        if e["type"] == "node":
            src["n%d" % e["id"]] = [coords.to_local(e["lat"], e["lon"])]
        elif e.get("geometry"):
            src["%s%d" % (e["type"][0], e["id"])] = local(e["geometry"])
    worst, n, absent, moved = (0.0, "", None), 0, 0, []
    for q in load(f):
        s = src.get(q["id"].split(":")[0].split("/")[0])
        if s is None:
            absent += 1
            continue
        pts = [(q["x"], q["z"])] if kind == "points" else q["points"] if kind == "paths" else q["polygon"]["outer"]
        line = Point(s[0]) if len(s) == 1 else LineString(s)
        d = max(line.distance(Point(p)) for p in pts)
        n += 1
        if d > 0.1 and (q["id"] in FIXED.get(kind, {}) or (kind == "points" and (q["kind"] in SURVEYED or (q["kind"] in NUDGED and d < 1.5)))):
            moved.append(d)
        elif d > worst[0]:
            worst = (d, q["id"], pts[0])
    part.numbers["%sCompared" % kind] = n
    part.numbers["%sMaxErrorM" % kind] = round(worst[0], 3)
    part.numbers["%sMovedOnPurpose" % kind] = len(moved)
    if moved:
        part.add("pass", "moved:%s" % kind, "%d %s stand elsewhere than in OpenStreetMap on purpose (%s), up to %.1f m" % (len(moved), kind, "the city's own survey of lamps, meters and racks; furniture moved off the walking line" if kind == "points" else "aerial photos of 2026, data/overrides/ground.json", max(moved)))
    if n == 0:
        part.add("fail", "layer:%s" % kind, "none of the %s could be matched to OpenStreetMap by id" % kind, rank=50)
    elif worst[0] > 0.1:
        part.add("fail", "layer:%s" % kind, "%s: %s is %.2f m off its OpenStreetMap source" % (kind, worst[1], worst[0]), rank=50 + worst[0], x=worst[2][0], z=worst[2][1])
    else:
        part.add("pass", "layer:%s" % kind, "%d %s match OpenStreetMap: worst %.3f m%s" % (n, kind, worst[0], ", %d without a source" % absent if absent else ""))

tm = load(a.pub / "data" / "terrain.json")
T = np.fromfile(a.pub / "data" / "terrain.bin", dtype="<f4").reshape(tm["depth"], tm["width"])
zs = tm["minZ"] + np.arange(tm["depth"]) * tm["cell"]
xs = tm["minX"] + np.arange(tm["width"]) * tm["cell"]
ii = np.clip(np.round((xs - X0) / CELL).astype(int), 0, W - 1)
jj = np.clip(np.round((zs - Z0) / CELL).astype(int), 0, D - 1)
if tm["source"] != "lidar":
    part.add("warn", "terrain", "the shipped ground is flat, although lidar ground is available (it varies by %.1f m over the map)" % float(np.ptp(np.asarray(ground[::20, ::20]))), rank=45)
else:
    diff = np.abs(T - (np.asarray(ground)[np.ix_(jj, ii)] - y0))
    # Where the ground was given by hand (sunken courts, podiums, steps: `terrain` in structures.json) the lidar is no judge.
    structures = a.pub / "data" / "structures.json"
    patches = [Polygon(t["ring"]).buffer(3) for t in (load(structures).get("terrain") or [])] if structures.exists() else []
    by_hand = np.zeros(diff.shape, bool)
    for q in patches:
        x0, z0, x1, z1 = q.bounds
        i0, i1 = np.searchsorted(xs, [x0, x1])
        j0, j1 = np.searchsorted(zs, [z0, z1])
        for v in range(max(0, j0 - 1), min(len(zs), j1 + 1)):
            for u in range(max(0, i0 - 1), min(len(xs), i1 + 1)):
                by_hand[v, u] |= q.contains(Point(xs[u], zs[v]))
    part.numbers["terrainByHandM2"] = int(by_hand.sum() * tm["cell"] ** 2)
    diff = np.where(by_hand, 0, diff)
    j, k = np.unravel_index(int(diff.argmax()), diff.shape)
    p99 = float(np.percentile(diff, 99))
    part.numbers.update(terrainErrorM_median_p99_max=[round(float(np.median(diff)), 3), round(p99, 3), round(float(diff.max()), 3)])
    if p99 > 0.25:
        part.add("fail", "terrain", "the shipped ground is up to %.2f m off the lidar ground at %s (99%% within %.2f m)" % (diff.max(), at(xs[k], zs[j]), p99), rank=50)
    else:
        part.add("pass", "terrain", "outside of %d patches set by hand the shipped ground follows the lidar: median %.3f m, 99%% within %.2f m, worst %.2f m at %s" % (len(patches), np.median(diff), p99, diff.max(), at(xs[k], zs[j])))

tf = a.pub / "data" / "trees.json"
trees = load(tf) if tf.exists() else []
solid = [(i, shape(b["footprint"])) for i, b in entries.items() if b["collision"]["type"] != "none"]
tree_index = STRtree([s for _, s in solid])
roads = [LineString(q["points"]).buffer(max(0.5, q["width"] / 2 - 0.5)) for q in load(a.pub / "data" / "paths.json") if q["kind"] in ("primary", "secondary", "tertiary", "residential", "unclassified") and len(q["points"]) > 1]
road_index = STRtree(roads)
in_building, on_road, tall, off_ground = [], [], [], []
gh = lambda x, z: float(T[int(np.clip(round((z - tm["minZ"]) / tm["cell"]), 0, tm["depth"] - 1)), int(np.clip(round((x - tm["minX"]) / tm["cell"]), 0, tm["width"] - 1))])
for t in trees:
    p = Point(t["x"], t["z"])
    hit = [k for k in tree_index.query(p) if solid[k][1].contains(p)]
    if hit:
        in_building.append((-solid[hit[0]][1].exterior.distance(p) if solid[hit[0]][1].geom_type == "Polygon" else 0, t, solid[hit[0]][0]))
    if any(roads[k].contains(p) for k in road_index.query(p)):
        on_road.append(t)
    if abs(t["y"] - gh(t["x"], t["z"])) > 0.5:
        off_ground.append(t)
    r = 2  # the crown right above the trunk; a wider look would measure the neighbours
    i, j = int(round((t["x"] - X0) / CELL)), int(round((t["z"] - Z0) / CELL))
    if t["source"] == "lidar" and r <= i < W - r and r <= j < D - r:
        k = np.asarray(klass[j - r:j + r + 1, i - r:i + r + 1])
        crown = np.asarray(above[j - r:j + r + 1, i - r:i + r + 1])[(k == 5) | (k == 1)]
        top = float(crown.max()) if crown.size else 0.0
        if abs(top - t["height"]) > 3:
            tall.append((abs(top - t["height"]), t, top))
part.numbers.update(trees=len(trees), treesInBuildings=len(in_building), treesOnRoads=len(on_road), treesOffGround=len(off_ground), treesWrongHeight=len(tall))
if in_building:
    in_building.sort(key=lambda q: q[0])
    part.add("warn" if len(in_building) < 0.02 * len(trees) else "fail", "trees:building", "%d of %d trees stand inside buildings, e.g. %s" % (len(in_building), len(trees), ", ".join("%s in %s" % (at(t["x"], t["z"]), who(entries[i])) for _, t, i in in_building[:4])), rank=35)
if on_road:
    part.add("warn", "trees:road", "%d of %d trees stand on a carriageway, e.g. %s" % (len(on_road), len(trees), ", ".join(at(t["x"], t["z"]) for t in on_road[:4])), rank=25)
if off_ground:
    part.add("fail", "trees:ground", "%d trees start more than 0.5 m above or below the ground, e.g. %s" % (len(off_ground), ", ".join(at(t["x"], t["z"]) for t in off_ground[:4])), rank=48)
if tall:
    tall.sort(key=lambda q: -q[0])
    part.add("warn" if len(tall) < 0.05 * len(trees) else "fail", "trees:height", "%d of %d lidar trees are more than 3 m off the measured crown, worst %s: %.1f m, measured %.1f m" % (len(tall), len(trees), at(tall[0][1]["x"], tall[0][1]["z"]), tall[0][1]["height"], tall[0][2]), rank=20)
if trees and not (in_building or on_road or off_ground or tall):
    part.add("pass", "trees", "%d trees: none in a building, on a road or off the ground" % len(trees))
if len(trees) < 200:
    part.add("warn", "trees:few", "only %d trees are shipped" % len(trees), rank=40)

# ---------- one table ----------

off_by_id = {e[1]: e[0] for e in errors}
fit_by_id = {o[1]: o[0] for o in sure}


def line(name, group):
    ids_ = [i for i in entries if group(entries[i])]
    top = [r["top_m"] - r["top_l"] for r in rows if r["id"] in ids_]
    return dict(group=name, buildings=len(ids_), outline=stats([off_by_id[i] for i in ids_ if i in off_by_id]), fit=stats([fit_by_id[i] for i in ids_ if i in fit_by_id]), height=stats(top), measured=len(top), within1=round(100 * float(np.mean(np.abs(top) <= 1.0))) if top else None)


has_model = lambda b: bool((b.get("model") or {}).get("path"))
part.numbers["table"] = [
    line("Hand-made models, heights as in the manifest", has_model),
    line("Other campus buildings", lambda b: b["campus"] and not has_model(b)),
    line("City around the campus", lambda b: not b["campus"] and not has_model(b)),
]

# ---------- a map of the height errors ----------

box = (-260, -400, 620, 420)
k = 2
img = Image.new("RGB", ((box[2] - box[0]) * k, (box[3] - box[1]) * k), (247, 247, 245))
dr = ImageDraw.Draw(img)
by_id = {r["id"]: r for r in rows}
for i, b in entries.items():
    r = by_id.get(i)
    if r is None:
        color = (200, 200, 205)
    else:
        e = r["top_m"] - r["top_l"]
        e = e if abs(e) > abs(r["median"]) else r["median"]
        t = min(1.0, abs(e) / 6)
        color = (235, int(235 - 190 * t), int(225 - 190 * t)) if e > 0 else (int(235 - 190 * t), int(235 - 120 * t), 235)
    for p in b["footprint"]:
        dr.polygon([((x - box[0]) * k, (z - box[1]) * k) for x, z in p["outer"]], fill=color, outline=(90, 90, 95))
        for h in p.get("holes") or []:
            dr.polygon([((x - box[0]) * k, (z - box[1]) * k) for x, z in h], fill=(247, 247, 245), outline=(90, 90, 95))
    if r is not None and b["campus"]:
        e = r["top_m"] - r["top_l"]
        dr.text(((b["anchor"][0] - box[0]) * k - 12, (b["anchor"][2] - box[1]) * k - 6), "%+.1f" % e, fill=(0, 0, 0))
dr.text((12, 10), "Highest part of the shipped building minus the lidar survey, meters. Red: too tall, blue: too low, grey: not measured.", fill=(0, 0, 0))
pic = a.out / "source_heights.png"
img.save(pic)

n = part.numbers
sys.exit(part.finish(len(errors) + len(rows) + len(trees), pictures=[pic], summary="%d outlines: worst %.3f m off OpenStreetMap. Campus heights (%d): highest part off by %s m (median, 90%%, max). Fit on the measured roofs: %s m." % (len(errors), ds.max(), len(close), n["campusTopErrorM_median_p90_max"], n.get("fitOffsetM_median_p90_max"))))
