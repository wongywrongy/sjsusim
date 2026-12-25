"""Horizontal offset between the lidar and the OpenStreetMap footprints.

The lidar is NAD83(2011); OpenStreetMap is nominally WGS84 but in practice follows whatever
imagery or import each footprint came from. So the offset is measured, not assumed:
the building-class lidar mask is slid over the rasterized OSM footprint mask and the shift with
the largest overlap wins (globally, and per building for the spread).
"""
import numpy as np


def _best_shift(lidar, osm_mask, max_cells):
    """Integer-cell search plus a parabola refinement. Returns (dx_cells, dz_cells, score table).

    The shift is what must be ADDED to lidar coordinates to land on OSM.
    """
    L = lidar.astype(np.float32)
    O = osm_mask.astype(np.float32)
    n = 2 * max_cells + 1
    score = np.zeros((n, n), dtype=np.float64)
    H, W = L.shape
    for a, dz in enumerate(range(-max_cells, max_cells + 1)):
        for b, dx in enumerate(range(-max_cells, max_cells + 1)):
            # lidar cell (iz, ix) moves to (iz + dz, ix + dx)
            ls = L[max(0, -dz):H - max(0, dz), max(0, -dx):W - max(0, dx)]
            os_ = O[max(0, dz):H - max(0, -dz), max(0, dx):W - max(0, -dx)]
            score[a, b] = float((ls * os_).sum())
    a, b = np.unravel_index(np.argmax(score), score.shape)

    def refine(m1, c, p1):
        d = m1 - 2.0 * c + p1
        return 0.0 if d >= 0 else 0.5 * (m1 - p1) / d

    fz = refine(score[a - 1, b], score[a, b], score[a + 1, b]) if 0 < a < n - 1 else 0.0
    fx = refine(score[a, b - 1], score[a, b], score[a, b + 1]) if 0 < b < n - 1 else 0.0
    return (b - max_cells + fx, a - max_cells + fz, score)


def measure(grid, rasters, labels, buildings, max_shift_m=6.0, log=print):
    """-> dict with the global shift (meters) and per-building statistics."""
    cell = grid.cell
    mc = int(round(max_shift_m / cell))
    lidar_mask = rasters["n_bld"] > 0
    osm_mask = labels > 0
    dx, dz, score = _best_shift(lidar_mask, osm_mask, mc)
    n_l = float(lidar_mask.sum())
    n_o = float(osm_mask.sum())
    zero = score[mc, mc]
    best = score.max()
    out = {
        "method": "overlap of the lidar building-class mask (0.5 m cells) with rasterized OSM footprints, "
                  "searched over +-%.1f m, parabola-refined" % max_shift_m,
        "global": {"dx": float(dx * cell), "dz": float(dz * cell),
                   "overlapAtZero": zero / n_o, "overlapAtBest": best / n_o,
                   "lidarBuildingCells": int(n_l), "osmFootprintCells": int(n_o)},
    }
    # per building: same search in a window around each large footprint
    per = []
    H, W = labels.shape
    pad = mc + 4
    for i, b in enumerate(buildings):
        m = labels == (i + 1)
        if m.sum() * cell * cell < 150.0:
            continue
        iz, ix = np.nonzero(m)
        z0, z1 = max(0, iz.min() - pad), min(H, iz.max() + pad + 1)
        x0, x1 = max(0, ix.min() - pad), min(W, ix.max() + pad + 1)
        lw = lidar_mask[z0:z1, x0:x1]
        ow = m[z0:z1, x0:x1]
        if lw.sum() < 0.5 * ow.sum():
            continue
        bdx, bdz, sc = _best_shift(lw, ow, mc)
        if abs(bdx) >= mc or abs(bdz) >= mc:
            continue
        per.append((b["id"], bdx * cell, bdz * cell, float(sc.max() / max(ow.sum(), 1)), "ele" in b["tags"]))
    out["perBuilding"] = per
    if per:
        arr = np.array([(p[1], p[2]) for p in per])
        imp = np.array([p[4] for p in per])
        def stats(a):
            if len(a) == 0:
                return None
            med = np.median(a, axis=0)
            mad = np.median(np.abs(a - med), axis=0)
            return {"n": int(len(a)), "medianDx": float(med[0]), "medianDz": float(med[1]),
                    "madDx": float(mad[0]), "madDz": float(mad[1]),
                    "p10Dx": float(np.percentile(a[:, 0], 10)), "p90Dx": float(np.percentile(a[:, 0], 90)),
                    "p10Dz": float(np.percentile(a[:, 1], 10)), "p90Dz": float(np.percentile(a[:, 1], 90))}
        out["perBuildingAll"] = stats(arr)
        out["perBuildingImport"] = stats(arr[imp])          # footprints from the county import (have ele=*)
        out["perBuildingHandMapped"] = stats(arr[~imp])
    return out


def refine_points(points, grid, buildings, shift0, fine=0.125, span=0.6, step=0.1, stride=6, log=print):
    """Sub-cell refinement of the global shift, straight from the points.

    The 0.5 m mask search above is good to about a fifth of a cell. Here the OSM footprints are
    rasterized at 0.125 m and every `stride`-th building-class point is tested against them for
    shifts on a 0.1 m lattice around shift0; the count of points inside footprints is maximized
    (parabola through the best lattice value and its neighbours).
    -> (dx, dz) in meters, to ADD to lidar coordinates, and the lattice scores.
    """
    import shapely
    W = int(round((grid.max_x - grid.min_x) / fine)) + 1
    H = int(round((grid.max_z - grid.min_z) / fine)) + 1
    mask = np.zeros((H, W), dtype=bool)
    for b in buildings:
        for p in b["polygons"]:
            g = shapely.Polygon(p["outer"], p.get("holes") or None)
            x0, z0, x1, z1 = g.bounds
            ix0 = max(0, int(np.floor((x0 - grid.min_x) / fine)))
            ix1 = min(W - 1, int(np.ceil((x1 - grid.min_x) / fine)))
            iz0 = max(0, int(np.floor((z0 - grid.min_z) / fine)))
            iz1 = min(H - 1, int(np.ceil((z1 - grid.min_z) / fine)))
            if ix1 < ix0 or iz1 < iz0:
                continue
            X, Z = np.meshgrid(grid.min_x + np.arange(ix0, ix1 + 1) * fine, grid.min_z + np.arange(iz0, iz1 + 1) * fine)
            mask[iz0:iz1 + 1, ix0:ix1 + 1] |= shapely.contains_xy(g, X, Z)
    xs, zs = [], []
    margin = span + abs(shift0[0]) + abs(shift0[1]) + 1.0
    for s in points.slices():
        m = s["c"] == 6
        x = s["x"][m][::stride].astype(np.float64)
        z = s["z"][m][::stride].astype(np.float64)
        ok = (x > grid.min_x + margin) & (x < grid.max_x - margin) & (z > grid.min_z + margin) & (z < grid.max_z - margin)
        xs.append(x[ok])
        zs.append(z[ok])
    x = np.concatenate(xs)
    z = np.concatenate(zs)
    offs = np.round(np.arange(-span, span + 1e-9, step), 6)
    flat = mask.ravel()
    ix = [np.floor((x + shift0[0] + d - grid.min_x) / fine + 0.5).astype(np.int64) for d in offs]
    score = np.zeros((len(offs), len(offs)))
    for a, d in enumerate(offs):
        row = np.floor((z + shift0[1] + d - grid.min_z) / fine + 0.5).astype(np.int64) * W
        for b_ in range(len(offs)):
            score[a, b_] = float(np.count_nonzero(flat[row + ix[b_]]))
    a, b_ = np.unravel_index(np.argmax(score), score.shape)

    def refine(m1, c, p1):
        d = m1 - 2.0 * c + p1
        return 0.0 if d >= 0 else 0.5 * (m1 - p1) / d

    n = len(offs)
    fz = refine(score[a - 1, b_], score[a, b_], score[a + 1, b_]) if 0 < a < n - 1 else 0.0
    fx = refine(score[a, b_ - 1], score[a, b_], score[a, b_ + 1]) if 0 < b_ < n - 1 else 0.0
    dx = shift0[0] + offs[b_] + fx * step
    dz = shift0[1] + offs[a] + fz * step
    at_edge = a in (0, n - 1) or b_ in (0, n - 1)
    return {"dx": float(dx), "dz": float(dz), "points": int(x.size), "insideAtBest": float(score[a, b_] / max(x.size, 1)),
            "insideAtStart": float(score[n // 2, n // 2] / max(x.size, 1)), "atSearchEdge": bool(at_edge),
            "fineCell": fine, "step": step, "span": span}
