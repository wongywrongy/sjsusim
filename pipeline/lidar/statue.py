"""Confirm the position of the Olympic Black Power Statue ("Victory Salute") with lidar.

The statue is not in the OSM extract. Published coordinates put it on the lawn between Tower
Hall and Clark Hall. In the lidar it should be a small, isolated, hard object several meters
tall: not vegetation, not a mapped building, a few square meters in plan, standing free.

What the lidar can see of it: two larger-than-life figures on a low podium. Heads and shoulders
give returns; legs (vertical, shadowed) and the raised fists (a few centimeters wide) do not.
So the lidar top is the heads, below the published overall height.
"""
import math

import numpy as np
from scipy import ndimage

from . import common
from .common import build, coords

SEARCH_RADIUS = 60.0       # m around the published coordinates
BODY_MIN = 2.5             # m; cells at least this high are a figure
BASE_MIN = 0.3             # m; cells at least this high belong to the object (podium)
TOP_MIN, TOP_MAX = 3.5, 8.5
BODY_AREA_MIN, BODY_AREA_MAX = 1.0, 15.0
GROUP_DISTANCE = 3.5       # m; figures closer than this are one monument
PUBLISHED_HEIGHT_M = 6.7   # 22 ft, to the raised fists


def groups(grid, R, ground, labels):
    """Free-standing hard objects near the published position. -> (list of dicts nearest first, published xz)."""
    lat, lon = build.VICTORY_SALUTE_LATLON
    px, pz = coords.to_local(lat, lon)
    cell = grid.cell
    k = int(SEARCH_RADIUS / cell)
    ix0 = int(round((px - grid.min_x) / cell))
    iz0 = int(round((pz - grid.min_z) / cell))
    z0, z1 = max(0, iz0 - k), min(grid.depth, iz0 + k + 1)
    x0, x1 = max(0, ix0 - k), min(grid.width, ix0 + k + 1)
    win = (slice(z0, z1), slice(x0, x1))
    g = ground[win]
    hard = np.where(R["n_oth"][win] > 0, R["z_oth"][win].astype(np.float64) - g, 0.0)
    bld = np.where(R["n_bld"][win] > 0, R["z_bld"][win].astype(np.float64) - g, 0.0)
    veg = np.where(R["n_veg"][win] > 0, R["z_veg"][win].astype(np.float64) - g, 0.0)
    near_building = ndimage.binary_dilation((labels[win] > 0) | (bld > 2.0), iterations=4)
    body = (hard >= BODY_MIN) & ~near_building
    lab, n = ndimage.label(body, structure=np.ones((3, 3)))
    figs = []
    for i in range(1, n + 1):
        m = lab == i
        iz, ix = np.nonzero(m)
        w = hard[m]
        figs.append({"x": grid.min_x + (x0 + float(np.average(ix, weights=w))) * cell,
                     "z": grid.min_z + (z0 + float(np.average(iz, weights=w))) * cell,
                     "top": float(w.max()), "cells": int(m.sum()), "label": i})
    # figures close together are one object
    parent = list(range(len(figs)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a in range(len(figs)):
        for b in range(a + 1, len(figs)):
            if math.hypot(figs[a]["x"] - figs[b]["x"], figs[a]["z"] - figs[b]["z"]) <= GROUP_DISTANCE:
                parent[find(b)] = find(a)
    out = []
    for root in sorted({find(a) for a in range(len(figs))}):
        fs = [f for a, f in enumerate(figs) if find(a) == root]
        m = np.isin(lab, [f["label"] for f in fs])
        area = float(m.sum()) * cell * cell
        top = max(f["top"] for f in fs)
        cx = sum(f["x"] * f["cells"] for f in fs) / sum(f["cells"] for f in fs)
        cz = sum(f["z"] * f["cells"] for f in fs) / sum(f["cells"] for f in fs)
        near = ndimage.binary_dilation(m, iterations=int(4.0 / cell))
        ring = ndimage.binary_dilation(m, iterations=int(8.0 / cell)) & ~near
        base = near & (hard >= BASE_MIN) & (hard < BODY_MIN)
        out.append({
            "x": cx, "z": cz, "top": top, "bodyArea": area, "figures": sorted(fs, key=lambda f: -f["top"]),
            "baseArea": float(base.sum()) * cell * cell,
            "baseHeight": float(np.percentile(hard[base], 90)) if base.any() else 0.0,
            "vegOver": float((veg[m] > hard[m] + 0.5).mean()),
            "crowding": float(((hard[ring] > 1.5) | (veg[ring] > 3.0) | (bld[ring] > 2.0)).mean()) if ring.any() else 1.0,
            "distance": math.hypot(cx - px, cz - pz),
            "points": int(R["n_oth"][win][m].sum()),
        })
    out.sort(key=lambda c: c["distance"])
    return out, (float(px), float(pz))


def is_candidate(c):
    return (TOP_MIN <= c["top"] <= TOP_MAX and BODY_AREA_MIN <= c["bodyArea"] <= BODY_AREA_MAX
            and c["vegOver"] < 0.3 and c["crowding"] < 0.25)


def locate(grid, R, ground, labels, log=print):
    cands, (px, pz) = groups(grid, R, ground, labels)
    good = [c for c in cands if is_candidate(c)]
    rec = {"published": {"x": common.r(px, 2), "z": common.r(pz, 2), "lat": build.VICTORY_SALUTE_LATLON[0],
                         "lon": build.VICTORY_SALUTE_LATLON[1], "heightM": PUBLISHED_HEIGHT_M},
           "found": False, "searchRadius": SEARCH_RADIUS, "candidates": len(good),
           "criteria": "unclassified returns %.1f to %.1f m above the ground over %.0f to %.0f m2, not under a tree, "
                       "not near a building, at most a quarter of the ring 4 to 8 m around it occupied"
                       % (TOP_MIN, TOP_MAX, BODY_AREA_MIN, BODY_AREA_MAX)}
    if not good:
        log("  statue: no matching object within %.0f m of the published point" % SEARCH_RADIUS)
        return rec
    best = good[0]
    # a look-alike is another free-standing object with two figures, or one at least 4 m tall
    rivals = [c for c in good[1:] if c["distance"] < best["distance"] + 30.0 and (len(c["figures"]) >= 2 or c["top"] >= 4.0)]
    two = len(best["figures"]) >= 2
    if best["distance"] <= 15.0 and not rivals and two:
        conf = "high"
    elif best["distance"] <= 30.0 and len(rivals) <= 1:
        conf = "medium"
    else:
        conf = "low"
    rec.update({
        "found": True, "x": common.r(best["x"], 2), "z": common.r(best["z"], 2),
        "lidarTop": common.r(best["top"], 2), "bodyArea": common.r(best["bodyArea"], 2),
        "baseArea": common.r(best["baseArea"], 2), "baseHeight": common.r(best["baseHeight"], 2),
        "figures": [{"x": common.r(f["x"], 2), "z": common.r(f["z"], 2), "top": common.r(f["top"], 2)} for f in best["figures"]],
        "distanceFromPublished": common.r(best["distance"], 2), "confidence": conf, "rivals": len(rivals),
        "points": best["points"],
        "nextCandidateDistance": common.r(good[1]["distance"], 1) if len(good) > 1 else None,
    })
    if two:
        a, b = best["figures"][0], best["figures"][1]
        # compass bearing of the line through the two figures, 0 to 180
        az = math.degrees(math.atan2(b["x"] - a["x"], -(b["z"] - a["z"]))) % 180.0
        rec["figureAxisAzimuthDeg"] = common.r(az, 1)
        rec["figureSpacing"] = common.r(math.hypot(b["x"] - a["x"], b["z"] - a["z"]), 2)
    log("  statue: %d figure(s) on a %.1f m2 base, lidar top %.2f m, %.1f m from the published point, %d rival(s): confidence %s"
        % (len(best["figures"]), best["baseArea"], best["top"], best["distance"], len(rivals), conf))
    return rec
