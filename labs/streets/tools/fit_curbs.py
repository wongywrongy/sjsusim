"""Real curb lines, read from the 1 m lidar terrain -> src/streets/curbs.json   (PYTHONUTF8=1 python labs/streets/tools/fit_curbs.py)

The mean cross-section of a block shows both gutters as clear dips. For every street way: meters from its middle line to
the left and right curb, seen in the direction it was drawn. Ways too short to read take the answer of a like neighbour on
the same street; null = not readable, the lanes and parked cars decide. Where the city surveyed the curb itself
(painted curbs, data/raw/city_placed.json) over a good part of a block, its line wins. Same input, same bytes.
"""
import collections, json, math
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[3]
D = R / "public/data"
STREET = {"primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "primary_link", "secondary_link", "tertiary_link"}
m = json.loads((D / "terrain.json").read_text("utf-8"))
H = np.fromfile(D / "terrain.bin", "<f4").reshape(m["depth"], m["width"])
paths = json.loads((D / "paths.json").read_text("utf-8"))
roads = json.loads((D / "nav/roads.json").read_text("utf-8"))
O = np.arange(-15, 15.01, 0.25)
CURB = 0.45     # from the lowest point of the smeared dip out to the face of the curb


def height(x, z):
    gx, gz = (x - m["minX"]) / m["cell"], (z - m["minZ"]) / m["cell"]
    ix, iz = np.clip(np.floor(gx).astype(int), 0, m["width"] - 2), np.clip(np.floor(gz).astype(int), 0, m["depth"] - 2)
    fx, fz = gx - ix, gz - iz
    return (H[iz, ix] * (1 - fx) + H[iz, ix + 1] * fx) * (1 - fz) + (H[iz + 1, ix] * (1 - fx) + H[iz + 1, ix + 1] * fx) * fz


def offset(line, x, z):
    best, off = 1e9, 0
    for a, b in zip(line, line[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz)
        if L < 1e-6:
            continue
        t = min(1, max(0, ((x - a[0]) * dx + (z - a[1]) * dz) / L / L))
        d = math.hypot(x - a[0] - dx * t, z - a[1] - dz * t)
        if d < best:
            best, off = d, ((z - a[1]) * dx - (x - a[0]) * dz) / L
    return off


lanes = collections.defaultdict(list)
for l in roads["lanes"]:
    lanes[l["way"]].append(l)
fit, need, ways = {}, {}, [p for p in paths if p["kind"] in STREET and p["tags"].get("bridge", "no") == "no" and p["tags"].get("tunnel", "no") == "no"]
for p in ways:
    lo = hi = 1.5
    for l in lanes[p["id"]]:
        o = float(np.median([offset(p["points"], *q) for q in l["points"]]))
        lo, hi = max(lo, l["width"] / 2 - o), max(hi, l["width"] / 2 + o)
    need[p["id"]] = (lo, hi)
    rows = []
    for a, b in zip(p["points"], p["points"][1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uz = ((b[0] - a[0]) / L, (b[1] - a[1]) / L) if L > 0 else (1, 0)
        for s in np.arange(6, L - 6, 1.0):
            x, z = a[0] + ux * s - uz * O, a[1] + uz * s + ux * O
            if x.min() < m["minX"] or z.min() < m["minZ"] or x.max() > m["minX"] + m["width"] - 1 or z.max() > m["minZ"] + m["depth"] - 1:
                continue
            h = height(x, z)
            rows.append(h - np.median(h[np.abs(O) < 2]))
    if len(rows) < 12:
        continue
    prof = np.median(np.array(rows), 0)
    side = []
    for sign, least in ((-1, lo), (1, hi)):
        o = O[O * sign >= 0] * sign
        v = prof[O * sign >= 0]
        k = np.argsort(o)
        o, v = o[k], v[k]
        # the first dip outside the lanes that the ground clearly rises from again
        found = None
        for i in range(1, len(o) - 8):
            if o[i] >= least - 1.3 and v[i] <= v[i - 1] and v[i] < v[i + 1] and v[i + 1:i + 9].max() - v[i] > 0.035 and v[0] - v[i] > 0.02:
                found = round(float(o[i]) + CURB, 2)
                break
        side.append(found)
    fit[p["id"]] = side
# fill gaps from the nearest way of the same street that has an answer, keeping the drawing direction in mind
mid = {p["id"]: p["points"][len(p["points"]) // 2] for p in ways}
head = {p["id"]: math.atan2(p["points"][-1][1] - p["points"][0][1], p["points"][-1][0] - p["points"][0][0]) for p in ways}
out, own = {}, 0
for p in ways:
    i, s = p["id"], list(fit.get(p["id"], [None, None]))
    own += sum(v is not None for v in s)
    near = sorted((q for q in ways if q.get("name") == p.get("name") and q["id"] != i and abs(q["width"] - p["width"]) < 3.5 and math.dist(mid[i], mid[q["id"]]) < 220), key=lambda q: math.dist(mid[i], mid[q["id"]]))
    for k in (0, 1):
        for q in near:
            if s[k] is None and q["id"] in fit:
                same = math.cos(head[i] - head[q["id"]]) > 0
                s[k] = fit[q["id"]][k if same else 1 - k]
    if s[0] or s[1]:
        out[i] = [s[0], s[1]]
# the city's own curb pieces: the middle offset per street side
city = collections.defaultdict(list)
for a in json.loads((R / "data/raw/city_placed.json").read_text("utf-8"))["areas"]:
    if a["kind"] != "kerb":
        continue
    ring = a["polygon"]["outer"]
    for p, q in zip(ring, ring[1:]):
        L = math.dist(p, q)
        for i in range(max(1, round(L)) if L > 1e-6 else 0):
            t = (i + 0.5) / max(1, round(L))
            x, z, best = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, None
            for w in ways:
                for c, d in zip(w["points"], w["points"][1:]):
                    dx, dz = d[0] - c[0], d[1] - c[1]
                    l2 = dx * dx + dz * dz
                    if l2 < 1e-6:
                        continue
                    k = ((x - c[0]) * dx + (z - c[1]) * dz) / l2
                    o = ((z - c[1]) * dx - (x - c[0]) * dz) / math.sqrt(l2)
                    if 0 <= k <= 1 and abs(o) < 16 and (best is None or abs(o) < abs(best[0])):
                        best = (o, w["id"], abs(dx * (q[0] - p[0]) + dz * (q[1] - p[1])) / math.sqrt(l2) / L)
            if best and best[2] > 0.98:     # along the street, not around a corner
                city[best[1], int(best[0] > 0)].append((abs(best[0]), L / max(1, round(L))))
length = {p["id"]: sum(math.dist(a, b) for a, b in zip(p["points"], p["points"][1:])) for p in ways}
taken = 0
for (i, k), v in sorted(city.items()):
    o, l = np.array(sorted(v)).T
    if l.sum() < min(15, 0.25 * length[i]) or l.sum() < 3.5 or np.subtract(*np.percentile(o, [90, 10])) > 1.5:
        continue
    out.setdefault(i, [None, None])[k] = round(float(o[np.searchsorted(np.cumsum(l), l.sum() / 2)]), 2)
    taken += 1
print(taken, "sides from the city's curbs")
print(len(ways), "ways,", own, "sides read,", len(out), "ways with a curb")
for p in sorted(ways, key=lambda p: (str(p.get("name")), p["id"])):
    i = p["id"]
    if i in out and math.dist(*[p["points"][0], p["points"][-1]]) > 45:
        print(f"{str(p.get('name')):26} {i:12} map {p['width']:5} curbs {out[i][0]!s:5} {out[i][1]!s:5}   lanes need {need[i][0]:.1f} {need[i][1]:.1f}")
(R / "src/streets/curbs.json").write_text(json.dumps(out, sort_keys=True, separators=(",", ":")).replace("],", "],\n") + "\n", "utf-8", newline="\n")
# painted curbs, as lines with their color (grey = bare concrete, left out)
painted = [[a["tags"]["colour"], [[round(x, 2), round(z, 2)] for x, z in a["polygon"]["outer"]]] for a in json.loads((R / "data/raw/city_placed.json").read_text("utf-8"))["areas"] if a["kind"] == "kerb" and a["tags"].get("colour", "grey") != "grey"]
(R / "src/streets/curb-paint.json").write_text(json.dumps(sorted(painted), separators=(",", ":")).replace("]],", "]],\n") + "\n", "utf-8", newline="\n")
print(len(painted), "painted curbs")
