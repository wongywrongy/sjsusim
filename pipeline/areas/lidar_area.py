"""Lidar for an area other than campus: which USGS tiles it needs, and the rasters, buildings and trees from them.

Same steps and code as pipeline/lidar/stage.py. Three things are taken from campus instead of being measured again, so that both
sides of a border agree: the shift between lidar and map, the shift of the street tree list (data/derived/lidar_meta.json) and
the height of Y = 0 (shared/frame.json). Needs .venv. The tiles of data/lidar/ are used where they lie; new ones go to data/cache/lidar_tiles/,
because the campus stage reads every tile in data/lidar/.
"""
import json
import urllib.error
import urllib.request

import areas as cfg

import coords

DIR = cfg.ROOT / "data" / "cache" / "lidar_tiles"
SHARED = cfg.ROOT / "data" / "lidar"
EPSG = 6420                 # NAD83(2011) / California zone 3, US survey feet: the grid the tiles are cut on
TILE_FT = 2500
USER_AGENT = "campus-geodata-pipeline/0.1"


def base():
    """(URL in front of the tile number, file name in front of it), from data/lidar_tiles.txt."""
    url = (cfg.ROOT / "data" / "lidar_tiles.txt").read_text(encoding="utf-8").split()[0]
    return url[:-len("00000000.laz")]


def tiles(box, margin=30.0):
    """URLs of the tiles under a world box. A tile is named by its south-west corner in hundreds of feet."""
    from pyproj import Transformer
    tf = Transformer.from_crs(6318, EPSG, always_xy=True)       # NAD83(2011) lon/lat, as pipeline/lidar/ingest.py reads it
    want = set()
    x0, z0, x1, z1 = box[0] - margin, box[1] - margin, box[2] + margin, box[3] + margin
    n = 12
    for i in range(n + 1):
        for j in range(n + 1):
            lat, lon = coords.to_latlon(x0 + (x1 - x0) * i / n, z0 + (z1 - z0) * j / n)
            e, no = tf.transform(lon, lat)
            want.add((int(e // TILE_FT) * TILE_FT, int(no // TILE_FT) * TILE_FT))
    return ["%s%04d%04d.laz" % (base(), e // 100 % 10000, no // 100 % 10000) for e, no in sorted(want)]


def on_disk(url):
    name = url.rsplit("/", 1)[1]
    return next((d / name for d in (SHARED, DIR) if (d / name).exists()), None)


def remote_size(url):
    """Bytes on the server, or None when it has no such tile."""
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as r:
            return int(r.headers["Content-Length"])
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def download(area):
    """Fetch what is missing with pipeline/fetch_lidar.py's own ranges and resuming."""
    import fetch_lidar
    todo = [u for u in tiles(area.work()) if on_disk(u) is None]
    if not todo:
        return 0
    DIR.mkdir(parents=True, exist_ok=True)
    listing = area.cache / "lidar_tiles.txt"
    listing.parent.mkdir(parents=True, exist_ok=True)
    listing.write_text("\n".join(todo) + "\n", encoding="utf-8", newline="\n")
    fetch_lidar.TILE_LIST, fetch_lidar.OUT = listing, DIR
    return fetch_lidar.main()


def rasters(area, log=print):
    """data/derived/ of campus, for this area: ground, heights, classes, buildings.json, trees.json. On the work box."""
    import numpy as np
    from lidar import buildings as lb
    from lidar import common, ingest, rasters as ras, stage, trees
    import build
    import osm
    raw_before = osm.RAW
    campus_areas = osm.load_areas()
    campus = build.find_campus(campus_areas)
    paths = [on_disk(u) for u in tiles(area.work())]
    if None in paths:
        raise SystemExit("lidar tiles are missing: run the lidar-tiles step first")
    keep = ingest.CACHE, ingest.tile_paths, ingest.expected_tiles, stage.DERIVED, trees.CITY_FILE, trees.city_offset
    try:
        osm.RAW = area.raw
        ingest.CACHE, stage.DERIVED = area.cache / "points", area.derived
        ingest.tile_paths = lambda: sorted(paths, key=lambda p: p.name)
        ingest.expected_tiles = lambda: sorted(p.name for p in paths)
        trees.CITY_FILE = area.raw / "sanjose_street_trees.geojson"
        meta = json.loads((cfg.ROOT / "data" / "derived" / "lidar_meta.json").read_text(encoding="utf-8"))
        shift = tuple(meta["alignment"]["applied"][k] for k in ("dx", "dz"))
        grid = common.Grid(area.work())
        points = ingest.Points(ingest.run(grid, log=log))
        buildings = osm.load_buildings()[0]
        moved = meta["trees"]["city"]["positionCorrection"]
        trees.city_offset = lambda *_: ((moved["dx"], moved["dz"]), moved["tiePoints"], moved["tiePointMad"])
        # the ground is bridged under every building, also under those of a higher area: own ones first, labels count from there
        osm.RAW = area.cache / "osm"
        mine = {b["id"] for b in buildings}
        standing = buildings + [b for b in osm.load_buildings()[0] if b["id"] not in mine]
        osm.RAW = area.raw
        labels = ras.rasterize_polygons(grid, [b["polygons"] for b in standing])
        R = ras.accumulate(points, grid, shift, log=log)
        ground, _ = ras.ground_surface(R, labels > 0, log=log)
        dsm, _ = ras.surface_height(R, ground)
        side = {"lidar": stage.DATASET, "shiftApplied": {"dx": shift[0], "dz": shift[1]}}
        g32 = ground.astype(np.float32)
        stage.save_raster("ground", g32, grid, **side)
        stage.save_raster("dsm_height", dsm, grid, **side)
        stage.save_raster("dsm_class", ras.top_class(R), grid, **side)
        stage.save_ground_1m(g32, grid, **side)
        parts, _ = build.attach_parts(buildings, osm.load_areas())
        rec = lb.analyse(buildings, grid, R, ground, labels, set(), parts, log=log)
        common.write_json_lines(area.derived / "buildings.json", rec)
        found, _ = trees.detect(points, grid, R, ground, labels, standing, campus, shift, log=log)
        found = [t for t in found if cfg.on_terrain(area, t["x"], t["z"])]
        trees.write(area.derived / "trees.json", found)
        log("  %d of %d buildings measured, %d trees" % (sum(1 for r in rec.values() if r["use"]), len(rec), len(found)))
    finally:
        osm.RAW = raw_before
        ingest.CACHE, ingest.tile_paths, ingest.expected_tiles, stage.DERIVED, trees.CITY_FILE, trees.city_offset = keep
