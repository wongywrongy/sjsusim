"""Per-building lidar measurements: wall-top height, roof shape, ridge, roof levels.

Works on the 0.5 m rasters. The roof surface of a building is the highest building-class
return (ASPRS class 6) in each cell inside its OSM footprint.

Everything is stored as absolute elevation (NAVD88 meters). build.py turns it into heights
above each building's baseY, so the numbers here do not depend on y0.

Definitions
-----------
wallTop  flat roofs: the dominant roof level (the mode of the roof heights). Parapets, usually
         0.3 to 1 m higher, are not included.
         pitched roofs: the eave, read from the roof cells within 1 m of the outline (their 40th
         percentile, so gable ends do not pull it up).
ridge    the 98.5th percentile of the roof, but at most 1.5 m above the 90th percentile, so towers,
         chimneys and antennas do not set it.
top      the 99th percentile of the roof.

`use` says whether build.py should take the lidar numbers. It is false when the lidar does not
show the building (open ground in 2020: built later; or hidden under trees; or too small), and
for buildings known to have been unfinished on the day of the flight.
"""
import math

import numpy as np
import shapely
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from . import common
from .common import geom, osm, rules

#: day of the flight (from the GPS times in the tiles)
FLIGHT_DATE = "2020-04-15"

#: buildings known to have been finished after the flight
KNOWN_POST_LIDAR = {
    "w1078071070": "Interdisciplinary Science Building: opened 2023, under construction during the flight",
}

MIN_ABOVE_GROUND = 1.5      # m; a building-class return lower than this is not a roof
PRESENT_COVER = 0.5         # share of the footprint that must show a roof to trust the lidar
FLAT_SLOPE = math.tan(math.radians(7.0))    # below this a planar roof cell is flat (drainage falls are 1-2 deg)
PITCH_MAX = math.tan(math.radians(62.0))    # above this it is a step or a wall, not a roof plane
PLANAR = 0.10               # m; mean |height - mean of the 4 neighbours| under this = lies on a plane
EDGE_BAND = 1.0             # m; the eave is read from roof cells this close to the outline

LEVEL_LINK = 0.5            # m; neighbouring cells closer than this in height are one roof surface
LEVEL_MERGE = 1.2           # m; adjacent roof surfaces closer than this are one level
LEVEL_MIN_AREA = 30.0       # m2; smaller surfaces are not a roof level
LEVEL_MIN_SHARE = 0.03      # ... and at least this share of the footprint
EQUIP_MIN_AREA = 4.0        # m2
EQUIP_MIN_RISE = 1.0        # m above the roof level it stands on
EQUIP_MAX = 16              # rooftop boxes kept per building (largest first)
SIMPLIFY = 0.75             # m
#: structures that the lidar vendor often leaves unclassified; only these may take their height from
#: unclassified returns, and only up to UNCLASSIFIED_MAX meters
UNCLASSIFIED_KINDS = ("roof", "shed", "carport", "canopy", "kiosk", "greenhouse", "hut", "garage", "garages", "service")
UNCLASSIFIED_MAX = 12.0


def nan_percentile(a, q):
    a = a[np.isfinite(a)]
    return float(np.percentile(a, q)) if a.size else None


def mode_level(values, bin_m=0.25):
    """Most common height: the peak of a lightly smoothed histogram."""
    v = values[np.isfinite(values)]
    if v.size == 0:
        return None
    lo = math.floor(float(v.min()) / bin_m) * bin_m
    idx = np.floor((v - lo) / bin_m).astype(np.int64)
    hist = np.bincount(idx).astype(np.float64)
    sm = np.convolve(hist, [0.25, 0.5, 0.25], mode="same")
    k = int(np.argmax(sm))
    sel = v[(idx >= k - 1) & (idx <= k + 1)]
    return float(np.median(sel))


def smooth_nan(a, valid):
    """3x3 mean over valid cells only."""
    num = ndimage.uniform_filter(np.where(valid, a, 0.0), size=3, mode="constant")
    den = ndimage.uniform_filter(valid.astype(np.float64), size=3, mode="constant")
    out = np.full(a.shape, np.nan)
    ok = den > 0.3
    out[ok] = num[ok] / den[ok]
    return out


def roof_shape(m, E, valid, cell, footprint_pts):
    """Classify the roof from the surface inside mask m.

    Each interior cell is planar-flat, planar-pitched or clutter (steps, parapets, equipment:
    not on a plane). The shape follows from the shares and from the directions the pitched
    cells face: one direction = shed, two opposite = gabled, four = hipped.
    -> dict(shape, fFlat, fPitched, slope, r1, r2, r4, ridgeAz, halfWidth, rectAz, long, short)
    """
    n = int(m.sum())
    interior = m
    for it in (2, 1):
        er = ndimage.binary_erosion(m, iterations=it)
        if er.sum() >= max(24, 0.25 * n):
            interior = er
            break
    Es = smooth_nan(E, valid)
    gz, gx = np.gradient(Es, cell)
    slope = np.hypot(gx, gz)
    Ef = np.where(valid, E, np.nan)
    pad = np.pad(Ef, 1, mode="constant", constant_values=np.nan)
    nb = 0.25 * (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:])
    lap = np.abs(Ef - nb)
    rough = smooth_nan(np.nan_to_num(lap, nan=0.0), np.isfinite(lap))
    ok = interior & np.isfinite(slope) & np.isfinite(rough)
    n_ok = int(ok.sum())
    long_side, short_side, rect_az = geom.min_area_rect(footprint_pts)
    out = {"shape": "flat", "fFlat": 1.0, "fPitched": 0.0, "slope": 0.0, "rectAz": rect_az,
           "long": long_side, "short": short_side}
    if n_ok < 12:
        return out
    planar = ok & (rough < PLANAR)
    flat = planar & (slope < FLAT_SLOPE)
    pitched = planar & (slope >= FLAT_SLOPE) & (slope <= PITCH_MAX)
    f_flat = flat.sum() / n_ok
    f_pitched = pitched.sum() / n_ok
    share = f_pitched / (f_flat + f_pitched) if (f_flat + f_pitched) > 0 else 0.0
    out["fFlat"], out["fPitched"] = float(f_flat), float(f_pitched)
    if pitched.sum() < 10:
        return out
    # downslope direction as a compass azimuth (clockwise from north; north is -z)
    theta = np.arctan2(-gx[pitched], gz[pitched])
    c1 = np.mean(np.exp(1j * theta))
    c2 = np.mean(np.exp(2j * theta))
    c4 = np.mean(np.exp(4j * theta))
    r1, r2, r4 = np.abs(c1), np.abs(c2), np.abs(c4)
    out.update({"slope": float(np.median(slope[pitched])), "r1": float(r1), "r2": float(r2), "r4": float(r4)})

    def half_width(az_ridge):
        """Half the footprint extent measured across the ridge."""
        a = math.radians(az_ridge)
        px, pz = math.cos(a), math.sin(a)        # unit vector perpendicular to the ridge (ridge = (sin a, -cos a))
        proj = [p[0] * px + p[1] * pz for p in footprint_pts]
        return 0.5 * (max(proj) - min(proj))

    if not (f_pitched >= 0.4 or (share >= 0.6 and f_pitched >= 0.25)):
        out["shape"] = "flat" if share <= 0.35 else "complex"
        return out
    shape = "complex"
    ridge_az = None
    if r1 >= 0.75:
        shape = "shed"
        ridge_az = (math.degrees(np.angle(c1)) + 90.0) % 180.0
    elif r2 >= 0.5:
        shape = "gabled"
        ridge_az = (math.degrees(np.angle(c2)) / 2.0 + 90.0) % 180.0
    elif r4 >= 0.4:
        shape = "hipped"
        base = (math.degrees(np.angle(c4)) / 4.0) % 90.0
        cands = [base, (base + 90.0) % 180.0]
        ridge_az = min(cands, key=lambda a: min(abs(a - rect_az), 180.0 - abs(a - rect_az)))
        if long_side <= 1.2 * short_side and long_side * short_side < 400.0:
            shape = "pyramidal"
    out["shape"] = shape
    if ridge_az is not None:
        out["ridgeAz"] = float(ridge_az % 180.0)
        hw = half_width(ridge_az)
        out["halfWidth"] = float(2.0 * hw if shape == "shed" else hw)
    return out


def segments(m, E, cell):
    """Split the roof inside mask m into smooth surfaces. -> (labels [0 = outside], n)."""
    H, W = m.shape
    idx = np.arange(H * W).reshape(H, W)
    rows, cols = [], []
    a = m[:, :-1] & m[:, 1:] & (np.abs(E[:, :-1] - E[:, 1:]) < LEVEL_LINK)
    rows.append(idx[:, :-1][a]); cols.append(idx[:, 1:][a])
    a = m[:-1, :] & m[1:, :] & (np.abs(E[:-1, :] - E[1:, :]) < LEVEL_LINK)
    rows.append(idx[:-1, :][a]); cols.append(idx[1:, :][a])
    r = np.concatenate(rows)
    c = np.concatenate(cols)
    g = coo_matrix((np.ones(r.size, dtype=np.int8), (r, c)), shape=(H * W, H * W))
    _, lab = connected_components(g, directed=False)
    lab = lab.reshape(H, W)
    out = np.zeros((H, W), dtype=np.int32)
    ids, inv = np.unique(lab[m], return_inverse=True)
    out[m] = inv + 1
    return out, int(ids.size)


def mask_polygon(mask, x0, z0, cell):
    """Raster mask -> shapely geometry (union of cell squares, built from row runs)."""
    boxes = []
    half = cell / 2.0
    for iz in range(mask.shape[0]):
        row = mask[iz]
        if not row.any():
            continue
        d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
        starts = np.nonzero(d == 1)[0]
        ends = np.nonzero(d == -1)[0]
        zc = z0 + iz * cell
        for s, e in zip(starts, ends):
            boxes.append(shapely.box(x0 + s * cell - half, zc - half, x0 + (e - 1) * cell + half, zc + half))
    if not boxes:
        return shapely.Polygon()
    return shapely.union_all(boxes)


def clean_parts(g, min_area):
    """Geometry -> list of simple polygons of useful size (slivers removed)."""
    if g.is_empty:
        return []
    g = g.buffer(-0.3).buffer(0.3, join_style="mitre")
    polys = [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
    out = []
    for p in polys:
        p = p.simplify(0.05)
        if p.is_valid and p.area >= min_area:
            out.append(p)
    return out


def poly_record(p):
    """shapely polygon -> contract polygon dict (rounded, oriented, open rings) or None."""
    outer = geom.clean_ring([(common.r(x, 2), common.r(z, 2)) for x, z in p.exterior.coords])
    if len(outer) < 3 or abs(geom.area_ccw_up(outer)) < 0.5:
        return None
    holes = []
    for h in p.interiors:
        ring = geom.clean_ring([(common.r(x, 2), common.r(z, 2)) for x, z in h.coords])
        if len(ring) >= 3 and abs(geom.area_ccw_up(ring)) >= 0.5:
            holes.append(ring)
    q = osm.make_polygon(outer, holes)
    out = {"outer": [[x, z] for x, z in q["outer"]]}
    if q.get("holes"):
        out["holes"] = [[[x, z] for x, z in h] for h in q["holes"]]
    return out


def roof_levels(m, E, valid, cell, x0, z0, footprint, want_equipment):
    """Distinct roof levels of a flat-roofed building as a partition of the footprint, plus
    rooftop boxes. -> (levels, equipment); each item {polygon(shapely), top, base}."""
    n = int(m.sum())
    area = n * cell * cell
    # complete surface inside the footprint: nearest valid value where there is no return
    Ef = E.copy()
    hole = m & ~valid
    if hole.any():
        idx = ndimage.distance_transform_edt(~(m & valid), return_distances=False, return_indices=True)
        Ef[hole] = E[tuple(idx)][hole]
    Em = ndimage.median_filter(np.where(m, Ef, np.nanmedian(Ef[m])), size=3, mode="nearest")
    lab, nseg = segments(m, Em, cell)
    if nseg == 0:
        return [], []
    sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, nseg + 1)).astype(np.int64)
    med = ndimage.median(Em, lab, index=np.arange(1, nseg + 1))
    min_cells = max(LEVEL_MIN_AREA, LEVEL_MIN_SHARE * area) / (cell * cell)
    big = sizes >= min_cells
    if not big.any():
        big[np.argmax(sizes)] = True
    big_ids = np.nonzero(big)[0] + 1
    big_mask = np.isin(lab, big_ids)
    # every cell -> its nearest big surface
    idx = ndimage.distance_transform_edt(~big_mask, return_distances=False, return_indices=True)
    owner = lab[tuple(idx)]
    owner[~m] = 0

    # merge adjacent big surfaces that are nearly the same height (gentle drainage slopes, parapet lines)
    parent = {int(i): int(i) for i in big_ids}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    pairs = set()
    for sl_a, sl_b in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1, :], np.s_[1:, :])):
        a, b = owner[sl_a], owner[sl_b]
        d = (a != b) & (a > 0) & (b > 0)
        if d.any():
            pairs.update(zip(a[d].tolist(), b[d].tolist()))
    for a, b in sorted(pairs):
        if abs(med[a - 1] - med[b - 1]) < LEVEL_MERGE:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    root = np.zeros(nseg + 1, dtype=np.int32)
    for i in big_ids:
        root[i] = find(int(i))
    level_of = root[owner]
    level_ids = [int(v) for v in np.unique(level_of) if v > 0]
    tops = {}
    areas = {}
    for lid in level_ids:
        sel = level_of == lid
        core = sel & np.isin(lab, [i for i in big_ids if root[i] == lid])
        tops[lid] = mode_level(Em[core]) if core.any() else float(np.median(Em[sel]))
        areas[lid] = int(sel.sum())

    # rooftop boxes: small surfaces standing clearly above the level they were absorbed into
    equipment = []
    if want_equipment:
        small_ids = np.nonzero((~big) & (sizes * cell * cell >= EQUIP_MIN_AREA))[0] + 1
        objs = ndimage.find_objects(lab)
        cands = []
        for sid in small_ids:
            sl = objs[sid - 1]
            if sl is None:
                continue
            sm = lab[sl] == sid
            base_level = int(np.bincount(level_of[sl][sm]).argmax())
            if base_level == 0:
                continue
            top = float(np.percentile(Em[sl][sm], 90))
            if top - tops[base_level] < EQUIP_MIN_RISE:
                continue
            cands.append((int(sizes[sid - 1]), int(sid), sl, sm, top, tops[base_level]))
        cands.sort(key=lambda t: (-t[0], t[1]))
        for size, sid, sl, sm, top, base in cands[:EQUIP_MAX]:
            g = mask_polygon(sm, x0 + sl[1].start * cell, z0 + sl[0].start * cell, cell)
            rect = g.minimum_rotated_rectangle
            if rect.geom_type == "Polygon" and rect.area > 0 and g.area / rect.area >= 0.6:
                g = rect
            else:
                g = g.simplify(SIMPLIFY)
            g = g.intersection(footprint)
            for p in clean_parts(g, EQUIP_MIN_AREA * 0.75):
                equipment.append({"polygon": p, "top": top, "base": base})

    if len(level_ids) <= 1:
        return ([{"polygon": footprint, "top": tops[level_ids[0]], "base": None}] if level_ids else []), equipment

    # partition: the largest level takes whatever the others leave (so there are never gaps)
    base_id = max(level_ids, key=lambda l: (areas[l], -l))
    others = sorted((l for l in level_ids if l != base_id), key=lambda l: (-tops[l], l))
    taken = shapely.Polygon()
    levels = []
    for lid in others:
        g = mask_polygon(level_of == lid, x0, z0, cell).buffer(0.01).simplify(SIMPLIFY)
        g = g.intersection(footprint).difference(taken)
        ps = clean_parts(g, max(6.0, 0.25 * LEVEL_MIN_AREA))
        for p in ps:
            levels.append({"polygon": p, "top": tops[lid], "base": None})
        if ps:
            taken = shapely.union_all([taken] + ps)
    rest = footprint.difference(taken)
    for p in clean_parts(rest, 2.0):
        levels.append({"polygon": p, "top": tops[base_id], "base": None})
    return levels, equipment


def analyse(buildings, grid, R, ground, labels, campus_ids, osm_parts, log=print):
    """-> {building id: record}. See the module docstring for the fields."""
    cell = grid.cell
    hb_all = np.where(R["n_bld"] > 0, R["z_bld"], np.nan).astype(np.float64)   # absolute elevation
    z_all = R["z_all"].astype(np.float64)
    out = {}
    xs = grid.xs()
    zs = grid.zs()
    for i, b in enumerate(buildings):
        bid = b["id"]
        tags = b["tags"]
        polys = b["polygons"]
        area = geom.polygons_area(polys)
        rec = {"use": False, "points": 0, "cover": 0.0}
        out[bid] = rec
        footprint = shapely.union_all([shapely.Polygon(p["outer"], p.get("holes") or None) for p in polys])
        if not footprint.is_valid:
            footprint = footprint.buffer(0)
        # the building's own mask (footprints can overlap, so the shared label raster is not used here)
        bx0, bz0, bx1, bz1 = footprint.bounds
        pad = 3
        x0i = max(0, int(math.floor((bx0 - grid.min_x) / cell)) - pad)
        x1i = min(grid.width, int(math.ceil((bx1 - grid.min_x) / cell)) + pad + 1)
        z0i = max(0, int(math.floor((bz0 - grid.min_z) / cell)) - pad)
        z1i = min(grid.depth, int(math.ceil((bz1 - grid.min_z) / cell)) + pad + 1)
        if x1i <= x0i or z1i <= z0i:
            rec["reason"] = "outside the raster"
            continue
        win = (slice(z0i, z1i), slice(x0i, x1i))
        X, Z = np.meshgrid(xs[x0i:x1i], zs[z0i:z1i])
        m = shapely.contains_xy(footprint, X, Z)
        n = int(m.sum())
        if n == 0:
            rec["reason"] = "footprint smaller than a raster cell"
            continue
        E = hb_all[win]
        G = ground[win]
        A = z_all[win]
        # reference ground: median along the outline
        gs = []
        for p in polys:
            for (x, z) in geom.densify_ring(p["outer"], 1.0):
                ix = min(max(int(round((x - grid.min_x) / cell)), 0), grid.width - 1)
                iz = min(max(int(round((z - grid.min_z) / cell)), 0), grid.depth - 1)
                gs.append(ground[iz, ix])
        g_ref = float(np.median(gs))
        g_min = float(np.min(gs))
        valid = m & np.isfinite(E) & (E - G > MIN_ABOVE_GROUND)
        cover = valid.sum() / max(n, 1)
        rec["points"] = int(R["n_bld"][win][m].sum())
        rec["cover"] = round(float(cover), 3)
        rec["groundElev"] = common.r(g_ref, 3)
        rec["cells"] = n
        surf_h = np.where(np.isfinite(A), A - G, 0.0)[m]
        low_share = float((surf_h < 1.0).mean()) if n else 1.0
        rec["openShare"] = round(low_share, 3)
        known_post = bid in KNOWN_POST_LIDAR

        if cover < PRESENT_COVER:
            # not there as a building in April 2020
            if low_share >= 0.5 and area >= 25.0:
                rec["builtAfterLidar"] = True
                rec["reason"] = "open ground in the %s lidar (%.0f%% of the footprint under 1 m)" % (FLIGHT_DATE, 100 * low_share)
            elif known_post:
                rec["builtAfterLidar"] = True
                rec["reason"] = KNOWN_POST_LIDAR[bid]
            else:
                # canopies, sheds and small structures are often left unclassified: use any non-vegetation surface
                oth = np.where(R["n_oth"][win] > 0, R["z_oth"][win].astype(np.float64), np.nan)
                ov = m & np.isfinite(oth) & (oth - G > MIN_ABOVE_GROUND)
                both = valid | ov
                top = float(np.percentile(np.where(valid, E, oth)[both], 90)) if both.any() else None
                kind = tags.get("building") or "yes"
                if (both.sum() >= max(4, 0.5 * n) and kind in UNCLASSIFIED_KINDS
                        and top - g_ref <= UNCLASSIFIED_MAX):
                    surf = np.where(valid, E, oth)
                    rec.update({"use": True, "wallTopElev": common.r(top, 2), "topElev": common.r(float(np.percentile(surf[both], 99)), 2),
                                "roof": {"shape": "flat"}, "basis": "unclassified",
                                "reason": "no building-class returns; height from unclassified returns (canopy-like structure)"})
                else:
                    rec["reason"] = "hidden (trees) or too small: building returns on %.0f%% of the footprint" % (100 * cover)
                    if top is not None and both.sum() >= max(4, 0.5 * n):
                        rec["unclassifiedTopElev"] = common.r(top, 2)
            continue

        Ev = E[valid]
        top99 = float(np.percentile(Ev, 99))
        p90 = float(np.percentile(Ev, 90))
        # ridge of the main roof: ignore towers, chimneys and antennas (a few percent of the area)
        ridge = min(float(np.percentile(Ev, 98.5)), p90 + 1.5)
        rec["topElev"] = common.r(top99, 2)
        rec["p50Elev"] = common.r(float(np.percentile(Ev, 50)), 2)
        rec["p90Elev"] = common.r(p90, 2)
        rec["p95Elev"] = common.r(float(np.percentile(Ev, 95)), 2)
        rec["maxElev"] = common.r(float(Ev.max()), 2)
        rec["meanElev"] = common.r(float(Ev.mean()), 2)
        pts = [q for p in polys for q in p["outer"]]
        rs = roof_shape(m, E, valid, cell, pts)
        shape = rs["shape"]
        roof = {"shape": shape}
        pitched_family = shape in ("gabled", "hipped", "shed", "pyramidal") or (shape == "complex" and rs["fPitched"] >= 0.25)
        if pitched_family:
            # eave: the roof height right at the outline (lower 40% so gable ends do not pull it up)
            band = valid & ~ndimage.binary_erosion(m, iterations=max(1, int(round(EDGE_BAND / cell))))
            if band.sum() >= 8:
                eave = float(np.percentile(E[band], 40))
            else:
                hw = rs.get("halfWidth") or 0.5 * rs["short"]
                eave = ridge - rs["slope"] * hw
            eave = min(max(eave, g_ref + 2.0), ridge - 0.3)
            wall = eave
            roof["ridgeElev"] = common.r(ridge, 2)
            if "ridgeAz" in rs and shape != "pyramidal":
                roof["ridgeAzimuthDeg"] = common.r(rs["ridgeAz"], 1)
        else:
            wall = mode_level(Ev)
        rec.update({"use": True, "wallTopElev": common.r(wall, 2), "roof": roof, "basis": "building-class",
                    "fFlat": round(rs["fFlat"], 2), "fPitched": round(rs["fPitched"], 2)})
        for k in ("r1", "r2", "r4", "slope"):
            if k in rs:
                rec[k] = round(rs[k], 3)
        if known_post:
            rec["builtAfterLidar"] = True
            rec["use"] = False
            rec["reason"] = (KNOWN_POST_LIDAR[bid] + "; the lidar shows a surface %.1f m above the ground on %.0f%% of the "
                             "footprint (the structure as it stood that day), not used" % (wall - g_ref, 100 * cover))
            continue

        # ---- parts ----
        x0 = grid.min_x + x0i * cell
        z0 = grid.min_z + z0i * cell
        is_campus = bid in campus_ids
        parts = []
        if bid in osm_parts:
            covered = []
            for op in osm_parts[bid]:
                pg = shapely.Polygon(op["polygon"]["outer"])
                if not pg.is_valid:
                    pg = pg.buffer(0)
                covered.append(pg)
                pm = shapely.contains_xy(pg, X, Z) & np.isfinite(E) & (E - G > MIN_ABOVE_GROUND)
                item = {"osmId": op["id"], "polygon": op["polygon"], "cells": int(pm.sum())}
                if pm.sum() >= 8:
                    prs = roof_shape(shapely.contains_xy(pg, X, Z), E, valid, cell, op["polygon"]["outer"]) if pm.sum() >= 40 else None
                    if prs and (prs["shape"] in ("gabled", "hipped", "shed", "pyramidal")
                                or (prs["shape"] == "complex" and prs["fPitched"] >= 0.25)):
                        # a pitched part: wall top = the low end of its roof, ridge as for whole buildings
                        pv = E[pm]
                        item["topElev"] = common.r(float(np.percentile(pv, 15)), 2)
                        item["ridgeElev"] = common.r(min(float(np.percentile(pv, 98.5)), float(np.percentile(pv, 90)) + 1.5), 2)
                        item["roof"] = prs["shape"]
                    else:
                        item["topElev"] = common.r(mode_level(E[pm]), 2)
                parts.append(item)
            rest = footprint.difference(shapely.union_all(covered))
            for p in clean_parts(rest, max(6.0, 0.02 * area)):
                pm = shapely.contains_xy(p, X, Z) & np.isfinite(E) & (E - G > MIN_ABOVE_GROUND)
                pr = poly_record(p)
                if pr is None:
                    continue
                item = {"polygon": pr, "cells": int(pm.sum()), "remainder": True}
                item["topElev"] = common.r(mode_level(E[pm]) if pm.sum() >= 8 else wall, 2)
                parts.append(item)
            rec["partsFrom"] = "osm"
        elif not pitched_family and area >= (300.0 if is_campus else 700.0):
            levels, equipment = roof_levels(m, E, valid, cell, x0, z0, footprint, want_equipment=is_campus)
            if len(levels) > 1 or equipment:
                for lv in levels:
                    pr = poly_record(lv["polygon"])
                    if pr is not None:
                        parts.append({"polygon": pr, "topElev": common.r(lv["top"], 2)})
                for eq in equipment:
                    pr = poly_record(eq["polygon"])
                    if pr is not None and eq["top"] - eq["base"] >= EQUIP_MIN_RISE:
                        parts.append({"polygon": pr, "topElev": common.r(eq["top"], 2), "baseElev": common.r(eq["base"], 2),
                                      "equipment": True})
                rec["partsFrom"] = "lidar"
                rec["levels"] = len(levels)
        if parts:
            rec["parts"] = parts
    return out
