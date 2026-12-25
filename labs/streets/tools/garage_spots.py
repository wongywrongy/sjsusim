"""The stalls of the three garages for the parked cars: slope of the deck and whether the stall can be seen from outside.

    python labs/streets/tools/garage_spots.py

Reads blender/landmarks/parking_garages/stalls.json, writes src/streets/garage-spots.json:
{garage: [[level, x, y, z, bearing, slope east, slope south, meters to the open edge], ...]}, roof = highest level.
"""
import json
import math
import os

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
read = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))


def to_edge(ring, x, z):
    a = np.array(ring, float)
    b = np.roll(a, -1, 0)
    d = b - a
    t = np.clip(((np.array([x, z]) - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    return float(np.hypot(*(a + d * t[:, None] - [x, z]).T).min())


stalls = read("blender", "landmarks", "parking_garages", "stalls.json")["garages"]
prints = {b["id"]: b["footprint"] for b in read("public", "data", "manifest.json")["buildings"] if b["id"] in stalls}
out = {}
for gid in sorted(stalls):
    rows = []
    s = stalls[gid]
    P = np.array([[q["x"], q["y"], q["z"]] for q in s])
    lev = np.array([q["level"] for q in s])
    for i, q in enumerate(s):
        # the deck around the stall as a plane, from the stalls close by on the same level
        near = (lev == q["level"]) & (np.hypot(P[:, 0] - q["x"], P[:, 2] - q["z"]) < 9) & (np.abs(P[:, 1] - q["y"]) < 1.2)
        sx = sz = 0.0
        if near.sum() >= 5:
            d = P[near] - P[i]
            A = d[:, [0, 2]]
            if np.linalg.matrix_rank(A, tol=1.5) == 2:
                sx, sz = np.linalg.lstsq(np.c_[A, np.ones(len(A))], d[:, 1], rcond=None)[0][:2]
        if math.hypot(sx, sz) > 0.12:
            sx = sz = 0.0
        edge = min(to_edge(p["outer"], q["x"], q["z"]) for p in prints[gid])
        rows.append([q["level"], round(q["x"], 2), round(q["y"], 3), round(q["z"], 2), round(q["heading"], 1), round(float(sx), 3), round(float(sz), 3), round(edge, 1)])
    out[gid] = rows
    e = np.array([r[7] for r in rows])
    print(gid, len(rows), "within 7 m of the edge:", int((e < 7).sum()), "max slope", max(math.hypot(r[5], r[6]) for r in rows), "levels", sorted(set(lev.tolist())))
with open(os.path.join(ROOT, "src", "streets", "garage-spots.json"), "w", encoding="utf-8", newline="\n") as f:
    f.write("{\n" + ",\n".join('"%s":%s' % (k, json.dumps(v, separators=(",", ":"))) for k, v in out.items()) + "\n}\n")
print(os.path.getsize(os.path.join(ROOT, "src", "streets", "garage-spots.json")) // 1000, "KB")
