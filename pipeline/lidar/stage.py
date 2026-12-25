"""The lidar stage: LAZ tiles in data/lidar/ -> compact products in data/derived/.

Run it with `python pipeline/run.py --lidar` (it needs the packages of pipeline/requirements.txt).

Steps
  1. ingest      LAZ -> point caches in the world frame (CRS and units read from the headers)
  2. align       measure the horizontal offset between the lidar and the OSM footprints
  3. rasters     0.5 m grids: ground, height above ground, class of the top return  -> published
  4. y0          ground elevation beside Tower Hall (reported; shared/frame.json holds the value)
  5. buildings   wall top, roof shape, ridge, roof levels, rooftop equipment per building
  6. trees       canopy height model -> tree positions, heights, crowns, species guess
  7. statue      confirm the Victory Salute position
  8. reports     data/derived/reports/*.md and lidar_meta.json

Everything written to data/derived/ is deterministic for the same tiles and the same OSM files.
"""
import io
import json
import sys
import time

import numpy as np
import shapely

from . import align, common, ingest, rasters
from .common import DERIVED, build, coords, geom, osm, rules

DATASET = "USGS 3DEP CA_SantaClaraCounty_2020_A20"
#: a measured shift is applied when it is at least this long (m) and the buildings agree on it
SHIFT_MIN = 0.4
TOWER_HALL = "w25774628"


def log(msg=""):
    print(msg, flush=True)


def write_if_changed(path, data):
    """Write the bytes unless the file already holds exactly them. -> True when written.

    Modelers keep the rasters open, often memory-mapped, while this stage runs, and Windows refuses
    to rewrite a mapped file. A raster that did not change needs no rewrite, so it is left alone.
    """
    if path.exists() and path.stat().st_size == len(data) and path.read_bytes() == data:
        return False
    try:
        path.write_bytes(data)
    except OSError as e:
        raise SystemExit("cannot write %s (%s). The raster changed, and another program has the old file open or "
                         "memory-mapped (for example np.load(..., mmap_mode='r') in a model build). "
                         "Wait for it to finish and run again." % (path, e))
    return True


def save_raster(name, array, grid, **extra):
    DERIVED.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    np.save(buf, np.ascontiguousarray(array))
    write_if_changed(DERIVED / (name + ".npy"), buf.getvalue())
    side = grid.sidecar(**extra)
    side["file"] = name + ".npy"
    side["dtype"] = str(array.dtype) + (", little-endian" if array.dtype.itemsize > 1 else "")
    common.write_json(DERIVED / (name + ".json"), side)


def save_ground_1m(ground32, grid, **extra):
    """Every second node of the ground raster as raw float32: data/derived/ground_1m.f32.

    This small file is what the plain build (pipeline/build.py, no numpy) turns into the game terrain.
    It is committed, so `npm run data` gives the same terrain on a clone that has no .npy rasters.
    The values are the float32 values of ground.npy, untouched.
    """
    step = int(round(build.TERRAIN_CELL / grid.cell))
    if step < 1 or abs(step * grid.cell - build.TERRAIN_CELL) > 1e-9:
        raise SystemExit("raster cell %r does not divide the terrain cell %r" % (grid.cell, build.TERRAIN_CELL))
    a = np.ascontiguousarray(ground32[::step, ::step], dtype="<f4")
    write_if_changed(DERIVED / "ground_1m.f32", a.tobytes())
    side = grid.sidecar(**extra)
    side.update({"file": "ground_1m.f32", "cell": grid.cell * step, "width": int(a.shape[1]), "depth": int(a.shape[0]),
                 "dtype": "float32, little-endian, raw: no header, depth * width values",
                 "content": "bare-earth ground: every second node of ground.npy (same values). The plain build "
                            "reads this file; ground.npy itself is not in git"})
    common.write_json(DERIVED / "ground_1m.json", side)


def measure_alignment(points, grid, buildings, labels):
    """-> (shift to apply, report dict)."""
    n0 = rasters.building_cells(points, grid)
    coarse = align.measure(grid, {"n_bld": n0}, labels, buildings, log=log)
    g = coarse["global"]
    fine = align.refine_points(points, grid, buildings, (g["dx"], g["dz"]), log=log)
    if fine["atSearchEdge"]:
        fine = align.refine_points(points, grid, buildings, (fine["dx"], fine["dz"]), span=1.2, log=log)
    dx, dz = round(fine["dx"], 2), round(fine["dz"], 2)
    per = coarse.get("perBuildingAll") or {}
    spread = max(per.get("madDx", 9.0), per.get("madDz", 9.0))
    length = float(np.hypot(dx, dz))
    consistent = bool(per) and spread <= 0.5 * max(length, 1e-9)
    apply = length >= SHIFT_MIN and consistent
    rep = {
        "coarse": {k: v for k, v in coarse.items() if k != "perBuilding"},
        "fine": fine,
        "measured": {"dx": dx, "dz": dz, "length": round(length, 2)},
        "applied": {"dx": dx if apply else 0.0, "dz": dz if apply else 0.0},
        "rule": "applied when the shift is at least %.1f m and the per-building spread (MAD) is under half of it" % SHIFT_MIN,
        "meaning": "meters added to lidar x (east) and z (south) so that lidar roofs land on the OSM footprints",
    }
    log("  offset lidar -> OSM: dx %+.2f m, dz %+.2f m (%.2f m); per-building MAD %.2f / %.2f m over %d buildings; %s"
        % (dx, dz, length, per.get("madDx", float("nan")), per.get("madDz", float("nan")), per.get("n", 0),
           "corrected" if apply else "not corrected"))
    return ((dx, dz) if apply else (0.0, 0.0)), rep


def tower_hall_ground(grid, ground, gvalid, buildings):
    """Median lidar ground in a ring 1 to 8 m outside the Tower Hall footprint (NAVD88 m)."""
    b = next(x for x in buildings if x["id"] == TOWER_HALL)
    fp = shapely.union_all([shapely.Polygon(p["outer"], p.get("holes") or None) for p in b["polygons"]])
    ring = fp.buffer(8.0).difference(fp.buffer(1.0))
    x0, z0, x1, z1 = ring.bounds
    ix0 = int(np.floor((x0 - grid.min_x) / grid.cell)); ix1 = int(np.ceil((x1 - grid.min_x) / grid.cell))
    iz0 = int(np.floor((z0 - grid.min_z) / grid.cell)); iz1 = int(np.ceil((z1 - grid.min_z) / grid.cell))
    X, Z = np.meshgrid(grid.xs()[ix0:ix1 + 1], grid.zs()[iz0:iz1 + 1])
    m = shapely.contains_xy(ring, X, Z) & gvalid[iz0:iz1 + 1, ix0:ix1 + 1]
    vals = ground[iz0:iz1 + 1, ix0:ix1 + 1][m]
    return {
        "navd88Meters": round(float(np.median(vals)), 2),
        "cells": int(m.sum()), "p10": round(float(np.percentile(vals, 10)), 3), "p90": round(float(np.percentile(vals, 90)), 3),
        "method": "median of the lidar ground cells (cells with ground returns) in a ring 1 to 8 m outside the "
                  "Tower Hall footprint (%s)" % TOWER_HALL,
    }


def main(argv=None):
    argv = list(argv or [])
    t_start = time.time()
    log("== lidar stage ==")
    buildings = common.load_buildings()
    grid = common.world_grid(buildings)
    log("world box x %.0f..%.0f, z %.0f..%.0f; working grid %d x %d cells of %.1f m"
        % (grid.min_x, grid.max_x, grid.min_z, grid.max_z, grid.width, grid.depth, grid.cell))

    log("1. ingest")
    meta = ingest.run(grid, force="--reingest" in argv, log=log)
    if meta.get("missingTiles"):
        log("  WARNING: tiles listed in data/lidar_tiles.txt but not downloaded: %s" % meta["missingTiles"])
    points = ingest.Points(meta)

    log("2. alignment against the OSM footprints")
    labels = rasters.rasterize_polygons(grid, [b["polygons"] for b in buildings])
    shift, align_rep = measure_alignment(points, grid, buildings, labels)

    log("3. rasters")
    R = rasters.accumulate(points, grid, shift, log=log)
    after = align.measure(grid, R, labels, buildings, max_shift_m=2.0, log=log)
    align_rep["residualAfterCorrection"] = {k: v for k, v in after.items() if k != "perBuilding"}
    ag = after["global"]
    log("  residual after correction (0.5 m mask search, good to about 0.1 m): dx %+.2f, dz %+.2f; "
        "%.1f%% of the footprint cells have building returns" % (ag["dx"], ag["dz"], 100 * ag["overlapAtBest"]))
    ground, gvalid = rasters.ground_surface(R, labels > 0, log=log)
    dsm, have = rasters.surface_height(R, ground)
    top_class = rasters.top_class(R)
    vertical = "NAVD88 (Geoid18), meters"
    common_side = {"lidar": DATASET, "shiftApplied": {"dx": shift[0], "dz": shift[1]}}
    ground32 = ground.astype(np.float32)
    save_raster("ground", ground32, grid, units="meters, absolute elevation: " + vertical,
                localY="value - y0, with y0 = shared/frame.json y0.navd88Meters",
                content="bare-earth ground: mean of the ground-class returns per cell, spikes removed, holes and "
                        "building footprints bridged smoothly, Gaussian sigma 0.5 m", **common_side)
    save_ground_1m(ground32, grid, units="meters, absolute elevation: " + vertical,
                   localY="value - y0, with y0 = shared/frame.json y0.navd88Meters", **common_side)
    save_raster("dsm_height", dsm, grid, units="meters above the ground raster",
                content="highest lidar return of any class (noise classes excluded) minus ground.npy; trees and "
                        "roofs included; cells without a return take the median of their neighbours, else 0",
                **common_side)
    save_raster("dsm_class", top_class, grid, units="class code",
                content="what the highest return in the cell is: 0 no return, 1 unclassified (cars, poles, walls, "
                        "street furniture, some canopies), 2 ground, 5 vegetation (ASPRS 3 to 5), 6 building",
                **common_side)
    log("  wrote data/derived/ground.npy, dsm_height.npy, dsm_class.npy (not in git) and ground_1m.f32 (+ .json sidecars)")

    log("4. y0")
    y0 = tower_hall_ground(grid, ground, gvalid, buildings)
    y0["groundAtOrigin"] = round(float(ground[int(round(-grid.min_z / grid.cell)), int(round(-grid.min_x / grid.cell))]), 3)
    log("  ground beside Tower Hall: %.2f m NAVD88 (p10 %.2f, p90 %.2f, %d cells); shared/frame.json has %.2f"
        % (y0["navd88Meters"], y0["p10"], y0["p90"], y0["cells"], coords.Y0))
    if abs(coords.Y0 - y0["navd88Meters"]) > 0.005:
        log("  NOTE: set y0.navd88Meters in shared/frame.json to %.2f" % y0["navd88Meters"])

    from . import buildings as lb
    from . import report, statue, trees
    log("5. buildings")
    areas = osm.load_areas()
    campus = build.find_campus(areas)
    osm_parts, _ = build.attach_parts(buildings, areas)
    campus_ids = {b["id"] for b in buildings if geom.overlap_fraction(b["polygons"], [campus], 64) >= 0.5} | set(rules.LANDMARK_IDS)
    lidar_buildings = lb.analyse(buildings, grid, R, ground, labels, campus_ids, osm_parts, log=log)
    common.write_json_lines(DERIVED / "buildings.json", lidar_buildings)
    n_use = sum(1 for r in lidar_buildings.values() if r["use"])
    log("  %d of %d buildings measured; %d flagged as built after the flight"
        % (n_use, len(lidar_buildings), sum(1 for r in lidar_buildings.values() if r.get("builtAfterLidar"))))

    log("6. trees")
    tree_list, tree_rep = trees.detect(points, grid, R, ground, labels, buildings, campus, shift, log=log)
    trees.write(DERIVED / "trees.json", tree_list)
    # tall narrow bodies the crown search does not see: a list for a check by eye, never added by itself
    narrow = trees.detect.last["narrow"]
    with open(DERIVED / "narrow_trees.json", "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + ",\n".join(json.dumps(t, sort_keys=True, separators=(",", ":")) for t in narrow) + "\n]\n")

    log("7. statue")
    st = statue.locate(grid, R, ground, labels, log=log)
    common.write_json(DERIVED / "statue.json", st)

    log("8. reports")
    density = {
        "cellsWithReturns": round(float(have.mean()), 4),
        "pointsPerSquareMeter": round(float(R["n_all"].sum(dtype=np.float64) / (R["n_all"].size * grid.cell ** 2)), 2),
        "groundCellsWithReturns": round(float(gvalid.mean()), 4),
    }
    lidar_meta = report.meta(meta, grid, align_rep, y0, density, lidar_buildings, tree_rep, st, DATASET, lb.FLIGHT_DATE)
    common.write_json(DERIVED / "lidar_meta.json", lidar_meta)
    report.write_all(lidar_meta, lidar_buildings, buildings)
    log("  wrote data/derived/lidar_meta.json and reports/lidar.md")
    if "--pictures" in argv:
        from . import pictures
        pictures.render_all(grid, dsm, ground, buildings, lidar_buildings, tree_list, trees.detect.last["chm_s"], st, campus, log=log)
    log("lidar stage done in %.0f s" % (time.time() - t_start))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
