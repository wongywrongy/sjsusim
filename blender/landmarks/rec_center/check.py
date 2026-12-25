"""Compares the finished mesh with its sources: roof heights with the lidar surface raster, walls with the mapped outline.
Runs inside build.py. Rays go straight down on a 1 m grid; the raster is the pipeline's own (data/derived/dsm_height.npy)."""
import math

import numpy as np

import params as P
from kit import in_poly
from lib import footprint, lidar

NAVD = 26.33                       # world height 0 in NAVD88
FR = footprint.Frame(P.ANCHOR, P.THETA)
# name: ring in the grid frame, kept 0.8 m away from edges
AREAS = {
    "north bar roof (12.6 to 13.1)": [(-35.5, 1.5), (58.5, 1.5), (58.5, 33.0), (-35.5, 33.0)],
    "west bar roof": [(-49.3, -30.8), (-28.5, -30.8), (-28.5, 0.0), (-49.3, 0.0)],
    "low roof south (10.3)": [(-48.5, -47.0), (-24.0, -47.0), (-24.0, -33.0), (-48.5, -33.0)],
    "low roof east (10.3)": [(45.5, -18.8), (61.0, -18.8), (61.0, -3.8), (45.5, -3.8)],
    "climbing block roof": [(-49.5, 8.5), (-37.8, 9.5), (-37.8, 14.8), (-49.5, 14.8)],
    "entrance canopy": [(-41.0, 21.8), (-37.4, 21.8), (-37.4, 33.6), (-41.0, 33.6)],
    "light box (15.0 to 15.9)": [(-2.0, -17.0), (42.0, -17.0), (42.0, -3.8), (-2.0, -3.8)],
    "pool canopy": [(2.0, -22.9), (42.0, -22.9), (42.0, -21.8), (2.0, -21.8)],
    "north terrace (5.65)": [(-49.4, 16.6), (-42.5, 16.6), (-42.5, 19.4), (-49.4, 19.4)],
    "south terrace (5.65)": [(-17.4, -47.0), (-15.8, -47.0), (-15.8, -33.0), (-16.2, -33.0)],
    "south pool building": [(59.5, -47.8), (95.8, -47.8), (95.8, -41.7), (59.5, -41.7)],
    "north pool building": [(65.0, 23.0), (95.6, 23.0), (95.6, 33.2), (65.0, 33.2)],
}


def _tree(m):
    from mathutils.bvhtree import BVHTree
    skip = {i for i, p in enumerate(m.parts) if p["name"] in ("stub_interior", "lamps", "water_pool", "glass_bands")}
    return BVHTree.FromPolygons([tuple(v) for v in m.verts], [f for i, (f, p) in enumerate(zip(m.faces, m.fpart)) if p not in skip and i not in m.addons])


def report(m):
    from mathutils import Vector
    t = _tree(m)
    rows, bad = [], []
    for name, ring in AREAS.items():
        u0, u1, v0, v1 = min(p[0] for p in ring), max(p[0] for p in ring), min(p[1] for p in ring), max(p[1] for p in ring)
        us, vs, z = lidar.sample_grid(FR, u0, u1, v0, v1, 1.0)
        g = lidar.sample_grid(FR, u0, u1, v0, v1, 1.0, "ground")[2] - NAVD
        d = []
        for j, v in enumerate(vs):
            for i, u in enumerate(us):
                if not in_poly(u, v, ring) or not np.isfinite(z[j][i]):
                    continue
                hit = t.ray_cast(Vector((u, v, 60.0)), Vector((0, 0, -1)))
                if hit[0] is not None:
                    d.append(hit[0].z + P.BASE - (z[j][i] + g[j][i]))
        d = np.array(d)
        rows.append((name, len(d), float(np.median(d)), float(np.percentile(np.abs(d), 90))))
        if abs(rows[-1][2]) > 0.35:
            bad.append(name)
    print("[check] roof heights, model minus lidar (m)")
    for r in rows:
        print("   %-32s %5d points  median %+.2f  90%% within %.2f" % r)
    outline(m, t)
    if bad:
        raise RuntimeError("roof heights off by more than 0.35 m: %s" % bad)
    return rows


def outline(m, tree):
    """Distance from the mapped outline to the nearest outside wall, met by a level ray from outside."""
    from mathutils import Vector
    b = footprint.building(int(P.OSM_ID[1:]))
    ring = [tuple(map(float, p)) for p in b["ring_grid"]]
    if b["frame"].game_to_grid(0, 0) != FR.game_to_grid(0, 0):
        ring = [FR.game_to_grid(x, z) for x, z in b["ring"]]
    area = sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(len(ring)))
    ring = ring if area > 0 else ring[::-1]
    out = []
    for i in range(len(ring)):
        a, c = ring[i], ring[(i + 1) % len(ring)]
        l = math.dist(a, c)
        if l < 3.0:
            continue
        n = ((c[1] - a[1]) / l, -(c[0] - a[0]) / l)
        ds = []
        for k in range(1, int(l // 1.0)):
            p = (a[0] + (c[0] - a[0]) * k / (l // 1.0), a[1] + (c[1] - a[1]) * k / (l // 1.0))
            best = None
            for h in (4.2, 5.3, 7.9, 9.7, 11.0):      # the outline follows whatever stands out most: try five heights
                hit = tree.ray_cast(Vector((p[0] + n[0] * 3.0, p[1] + n[1] * 3.0, h)), Vector((-n[0], -n[1], 0)), 8.0)
                if hit[0] is not None:
                    e = 3.0 - hit[3]
                    best = e if best is None or e > best else best
            if best is not None:
                ds.append(best)
        if ds:
            out.append((i, l, float(np.median(ds)), a, c))
    print("[check] outermost wall minus mapped outline (m, + = model stands further out)")
    for i, l, d, a, c in out:
        print("   edge %2d  %5.1f m  (%6.1f,%6.1f) to (%6.1f,%6.1f)  %+.2f" % (i, l, *a, *c, d))
