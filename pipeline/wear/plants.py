"""The corner's own version of what grows (shared/corner.ts): shrubs only in real beds, planters planted, bark up to the bed's edge.

    npx tsx labs/nature/tools/wear-heights.ts
    .venv/Scripts/python.exe -m pipeline.wear.plants      after blender/nature/plants/place/place.py

The campus list was made from low things the lidar saw. On this corner many of those were umbrellas, walls and steps. Writes
public/data/nature/wear/plants.json and plants_solid.json, whole files that stand in for the campus ones while the corner is on.
"""
import json
from itertools import accumulate

import numpy as np
from scipy import ndimage as nd
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from . import site
from .masks import D, SOFT, STEP, W, X0, Z0, load, raster

OUT = "public/data/nature/wear/"
SOLID = ("privet", "blossom", "laurel", "paradise", "ball", "box", "fan")
KEEP_IN = 0.12                              # a foot stands at least this far inside its bed


def items(columns):
    x, z = accumulate(columns["x"]), accumulate(columns["z"])
    n = len(columns["x"])
    return [list(r) for r in zip(x, z, columns["h"], columns["w"], columns.get("turn", [0] * n), columns.get("y", [0] * n))]


def columns(rows, had):
    xz = np.array([[r[0], r[1]] for r in rows]).reshape(-1, 2)
    d = np.diff(np.vstack([[0, 0], xz]), axis=0).astype(int)
    out = {"x": d[:, 0].tolist(), "z": d[:, 1].tolist(), "h": [r[2] for r in rows], "w": [r[3] for r in rows]}
    if "turn" in had:
        out["turn"], out["y"] = [r[4] for r in rows], [r[5] for r in rows]
    return out


def planters():
    return [z for z in site.zones() if z.get("surf") == "garden"]


def inner(ring):
    """The planter without its walls, 0.22 m of which stand inside the ring."""
    c = np.mean(ring, axis=0)
    out = []
    for i, p in enumerate(np.array(ring, float)):
        a, b = np.array(ring[i - 1]) - p, np.array(ring[(i + 1) % len(ring)]) - p
        out.append(tuple(p + 0.22 * (a / np.linalg.norm(a) + b / np.linalg.norm(b))))
    assert all(np.hypot(*(np.array(q) - c)) < np.hypot(*(np.array(p) - c)) for p, q in zip(ring, out))
    return out


def fill(ring, seed, trunks):
    """Agapanthus and grasses in runs along the walls, clipped shrubs behind them, low cover in the middle. (kind, x, z, h, w)"""
    r = np.random.default_rng(seed)
    poly = Polygon(ring)
    a, b = np.array(ring[0]), np.array(ring[1])
    e = (b - a) / np.linalg.norm(b - a)
    f = np.array([-e[1], e[0]])
    if not poly.contains(Point(*(a + (e + f) * 0.3))):
        f = -f
    lu, lv = np.linalg.norm(b - a), np.linalg.norm(np.array(ring[3]) - a)
    sp = 0.78
    out = []
    nv = max(1, round((lv - 0.84) / (sp * 0.87)))
    for j in range(nv + 1):
        v = 0.42 + (lv - 0.84) * j / nv
        nu = max(1, round((lu - 0.84) / sp))
        for i in range(nu + 1 - j % 2):
            u = 0.42 + (lu - 0.84) * (i + 0.5 * (j % 2)) / nu
            p = a + e * (u + r.normal(0, 0.05)) + f * (v + r.normal(0, 0.05))
            edge = min(u, v, lu - u, lv - v)
            if any(np.hypot(*(p - t)) < 0.6 for t in trunks):
                continue
            run = int((u + v) / 2.6 + seed) % 3
            if edge < 0.8:
                kind, h, w = ("cover", 0.22, 0.8) if run == 0 else ("agapanthus", 0.46, 0.62)   # no grass here: its blades would come through the wall
            elif edge < 1.5:
                if (i + j) % 2:
                    kind, h, w = "cover", 0.22, 1.15
                else:
                    kind, h, w = ("box", 0.72, 0.92) if run != 1 else ("grass", 0.56, 0.9)
            else:
                kind, h, w = ("cover", 0.24, 1.2) if run else ("carpet", 0.24, 1.2)
                if (i * 3 + j * 5) % 7 == 0:
                    kind, h, w = "box", 0.85, 1.05
            k = r.uniform(0.88, 1.12)
            out.append((kind, float(p[0]), float(p[1]), h * k, w * k))
    return out


def main():
    h, s, gx, gz = load()
    bed = np.isin(s, SOFT)
    made = np.zeros((D, W), bool)
    for z in planters():
        made |= raster(z["ring"], gx, gz)
    deep = nd.distance_transform_edt(bed) * STEP
    doc = json.load(open("public/data/plants.json", encoding="utf-8"))
    trees = json.load(open("public/data/trees.json", encoding="utf-8"))
    trunks = [np.array((t["x"], t["z"])) for t in trees]
    x0, z0, x1, z1 = site.BOX
    kinds = {k: items(v) for k, v in doc["plants"].items()}
    gone, was = {}, []
    for k, rows in kinds.items():
        keep = []
        for r in rows:
            x, z = r[0] / 100, r[1] / 100
            if k == "climber" or not (x0 < x < x1 and z0 < z < z1):
                keep.append(r)
                continue
            j, i = int((z - Z0) / STEP), int((x - X0) / STEP)
            if deep[j, i] >= KEEP_IN and not made[j, i]:
                keep.append(r)
            else:
                gone[k] = gone.get(k, 0) + 1
                was.append((x, z))
        kinds[k] = keep
    added = {}
    for n, z in enumerate(planters()):
        for kind, x, zz, hh, w in fill(inner(z["ring"]), n + 1, trunks):
            kinds[kind].append([round(x * 100), round(zz * 100), round(hh * 50), round(w * 50), 0, 0])
            added[kind] = added.get(kind, 0) + 1
    doc["plants"] = {k: columns(rows, doc["plants"][k]) for k, rows in kinds.items()}
    doc["about"] = "Written by pipeline/wear/plants.py from public/data/plants.json. Do not edit. " + doc["about"].split("Do not edit. ")[-1]

    # Bark: only at half-meter corners well inside a bed, so its ragged edge ends within 0.2 m of the bed's own.
    m = doc["mulch"]
    c = m["cell"]
    for j, row in enumerate(m["rows"]):
        z = m["minZ"] + j * c
        if not z0 < z < z1:
            continue
        v = []
        i = 0
        while i < len(row):
            q = i + 1
            while q < len(row) and row[q].isdigit():
                q += 1
            v += [ord(row[i]) - 97] * (int(row[i + 1:q]) if q > i + 1 else 1)
            i = q
        for a in range(int((x0 - m["minX"]) / c) + 1, min(len(v), int((x1 - m["minX"]) / c) + 1)):
            b, d = int((m["minX"] + a * c - X0) / STEP), int((z - Z0) / STEP)
            if deep[d, b] < 0.3 or made[d, b]:
                v[a] = 0
        while v and v[-1] == 0:
            v.pop()
        out, i = [], 0
        while i < len(v):
            q = i
            while q < len(v) and v[q] == v[i]:
                q += 1
            out.append(f"{'abcdefghij'[v[i]]}{q - i if q - i > 1 else ''}")
            i = q
        m["rows"][j] = "".join(out)

    # What stops a body, as in place.py: outlines of shrubs, joined where they touch, made anew where the corner changed something.
    old = json.load(open("public/data/plants_solid.json", encoding="utf-8"))
    box = Polygon([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
    touched = [Polygon(o["ring"]).buffer(0) for o in old if Polygon(o["ring"]).buffer(0).intersects(box)]
    keep = [o for o in old if not Polygon(o["ring"]).buffer(0).intersects(box)]
    zone = unary_union([box, *touched]).buffer(0.3)
    parts = []
    for k, rows in kinds.items():
        for x, z, hh, w, turn, y in rows:
            x, z, hh, w, y = x / 100, z / 100, hh / 50, w / 50, y / 50
            if not zone.contains(Point(x, z)):
                continue
            if k == "hedge":
                t = np.radians(turn)
                q = np.array([np.cos(t), -np.sin(t)]) * (w / 2 + 0.02)
                parts.append((LineString([(x - q[0], z - q[1]), (x + q[0], z + q[1])]).buffer(y / 2 - 0.08, cap_style="flat"), hh))
            elif k in SOLID and hh >= (0.75 if k in ("ball", "box") else 0.95):
                parts.append((Point(x, z).buffer(w / 2 * 0.68, quad_segs=2), hh))
    merged = unary_union([p for p, _ in parts]).buffer(0.2, join_style="mitre").buffer(-0.2, join_style="mitre")
    for p in getattr(merged, "geoms", [merged]):
        p = Polygon(p.exterior).simplify(0.12)
        if p.area >= 0.15:
            top = max(q[1] for q in parts if q[0].intersects(p))
            keep.append({"id": "", "ring": [[round(x, 2), round(z, 2)] for x, z in list(p.exterior.coords)[:-1]], "height": round(float(top), 2)})
    keep.sort(key=lambda o: (o["ring"][0], len(o["ring"])))
    for i, o in enumerate(keep):
        o["id"] = f"plant:{i}"
    for name, d in (("plants.json", doc), ("plants_solid.json", keep)):
        open(OUT + name, "w", encoding="utf-8", newline="\n").write(json.dumps(d, separators=(",", ":")) + "\n")
    print("[wear] plants taken off paving, steps and walls:", sum(gone.values()), gone, "; planted:", sum(added.values()), added, "; solid outlines", len(old), "->", len(keep))


if __name__ == "__main__":
    main()
