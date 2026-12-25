"""One command per area: download everything for it, then build its files. `npm run area -- <name>` runs this.

    python pipeline/areas/run.py                      list the areas of data/areas.json
    python pipeline/areas/run.py <name> --dry-run     what it would download and build, with sizes; writes nothing
    python pipeline/areas/run.py <name>               do it. Stop it any time and run it again: finished steps are skipped,
                                                      half downloads go on where they stopped
    ... --from <step>                                 do this step and all after it again

Steps: photos, osm, city, trees, overture, lidar-tiles (downloads), own (leave out what a higher area owns), lidar, build,
photo-ground, world, tiles.
Campus: data/raw/ and data/derived/ are its finished downloads, so only `npm run data` is left to do, with the same files as
ever. Every other area keeps its downloads in data/cache/areas/<name>/ and its game files, in the same formats, in
public/data/areas/<name>/. public/data/world.json lists the areas; it exists only when there is more than campus.
An area with "hold" in data/areas.json is planned but not built. Runs itself in .venv.
"""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VENV = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "pipeline"), str(ROOT / "shared")]
import areas as cfg  # noqa: E402

import coords  # noqa: E402

CITY_FILES = ("light_poles", "light_fixtures", "meters", "bike_racks", "bike_docks", "signals", "curbs", "sidewalks", "bikeways", "heritage_trees")


def mb(n):
    return "%.1f MB" % (n / 1e6) if n >= 1e5 else "%.0f KB" % (n / 1e3)


def total(paths):
    return sum(p.stat().st_size for p in paths if p.exists())


def python(script, *args):
    subprocess.run([str(VENV), "-I", "-X", "utf8", str(ROOT / "pipeline" / script), *map(str, args)], cwd=str(ROOT), check=True)


def stamp(area):
    p = area.cache / "steps.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def key(area):
    """What the results depend on: a changed boundary or a new neighbor makes them old."""
    return json.dumps([area.lonlat, area.terrain, area.fetch, [(b.name, b.terrain) for b in area.above]])


# ---------------------------------------------------------------- downloads

def photo_tiles(area, year=2026):
    """The tile files fetch_city_aerial.py makes for this box."""
    import fetch_city_aerial as f
    w, s, e, n = area.fetch
    (x0, y0), (x1, y1) = f.to_merc(w, s), f.to_merc(e, n)
    c0, c1, r0, r1 = math.floor(x0 / f.STEP), math.ceil(x1 / f.STEP), math.floor(y0 / f.STEP), math.ceil(y1 / f.STEP)
    d = ROOT / "data" / "cache" / "city_aerial" / area.name
    return [d / ("r%02d_c%02d_%d_%d_%d.jpg" % (row, col, year, gx, gy)) for row, gy in enumerate(range(r1 - 1, r0 - 1, -1)) for col, gx in enumerate(range(c0, c1))]


def photos(area):
    if any(not p.exists() for p in photo_tiles(area)) or not (photo_tiles(area)[0].parent / "index.json").exists():
        python("fetch_city_aerial.py", "--area", area.name, "--bbox", *area.fetch)


def osm_files(area):
    return [area.raw / (n + ".json") for n in ("buildings", "ways", "areas", "points")]


def get_osm(area):
    import osm_raw
    osm_raw.download(area)


def city_files(area):
    return [area.raw / ("city_%s.json" % n) for n in CITY_FILES]


def get_city(area):
    if any(not p.exists() for p in city_files(area)):
        python("city_layers/fetch.py", "--area", area.name, "--bbox", *area.fetch)


def street_trees(area):
    return area.raw / "sanjose_street_trees.geojson"


def get_trees(area):
    import fetch_street_trees as f
    f.OUT, f.ENVELOPE = street_trees(area), area.fetch
    if f.main([]):
        raise SystemExit("the street trees did not download; run the command again")


def overture_file(area):
    return (ROOT / "data" / "cache" if area.campus else area.cache) / "overture_buildings.geojson"


def get_overture(area):
    out = overture_file(area)
    if out.exists() and Path(str(out) + ".state").exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    tool = VENV.with_name("overturemaps" + VENV.suffix)
    subprocess.run([str(tool), "download", "--bbox=" + ",".join("%.6f" % v for v in area.fetch), "-f", "geojson", "--type=building", "-o", str(out)], check=True)


def get_lidar(area):
    import lidar_area
    if lidar_area.download(area):
        raise SystemExit("some lidar tiles did not download; run the command again")


# ---------------------------------------------------------------- building

def own(area):
    import osm_raw
    for b in area.above:
        if not (b.public / "terrain16.bin").exists():
            raise SystemExit("build %s first: %s fits itself to it" % (b.name, area.name))
    osm_raw.own(area, AREAS)


def lidar(area):
    import border
    import lidar_area
    import osm
    from city_layers import overture
    lidar_area.rasters(area)
    border.edge_heights(area)
    if overture_file(area).exists():
        before, osm.RAW = osm.RAW, area.raw
        try:
            overture.run(overture_file(area), area.derived, area.raw, area.frame(), area.terrain)
        finally:
            osm.RAW = before


def game_files(area, log=print):
    """pipeline/build.py on this area's downloads. What was made by hand for campus is switched off, as its selftest does."""
    import border
    import build as b
    import osm
    from city_layers import merge, place
    none = area.cache / "nothing"
    keep = (osm.RAW, b.OVERRIDES, b.PROPS_SRC, b.SPECS_DIR, b.LANDMARKS_DIR, b.AREA_FIXES, b.TREE_FIXES, b.PHOTO_FIXES, b.find_campus, merge.RAW, merge.SEEN)
    outline = b.find_campus(osm.load_areas())       # from campus: outside it nothing gets the campus flag
    osm.RAW = merge.RAW = area.raw
    merge.SEEN = none / "seen.json"
    b.OVERRIDES, b.PROPS_SRC, b.SPECS_DIR, b.LANDMARKS_DIR = none / "buildings.json", none / "props.json", none / "specs", none / "landmarks"
    b.AREA_FIXES, b.TREE_FIXES, b.PHOTO_FIXES = (none / "a.json", none / "b.json"), none / "trees.json", False
    b.find_campus = lambda _: outline
    try:
        for again in (False, True):                 # the city's things need the first result to find their place
            stats = b.build(area.public, area.derived, quiet=True, reports_dir=area.derived / "reports")
            border.finish(area, log if again else lambda *_: None)
            if not again:
                place.run(area.name, area.raw, area.public)
        for m in stats["messages"]:
            log("  note: " + m[:200])
        log("  %d buildings, %d trees" % (stats["buildings"], stats["trees"]))
    finally:
        (osm.RAW, b.OVERRIDES, b.PROPS_SRC, b.SPECS_DIR, b.LANDMARKS_DIR, b.AREA_FIXES, b.TREE_FIXES, b.PHOTO_FIXES, b.find_campus, merge.RAW, merge.SEEN) = keep


def photo_ground(area):
    from pipeline.city_photo import roofs, tiles
    box = tuple(area.terrain)
    roofs.build(area.name, box, area.derived / "roof_colors.json", area.public / "manifest.json")
    tiles.build(area.name, box, ROOT / "public" / "textures" / "city" / area.name, ROOT / "public" / "data" / "city_photo" / area.name, data=area.public)


def world(area):
    data = cfg.world(AREAS)
    if len(data["areas"]) > 1:
        out = ROOT / "public" / "data" / "world.json"
        out.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        print("  %s: %s" % (out.relative_to(ROOT), ", ".join(a["id"] for a in data["areas"])))


def tiles(area):
    print("  waiting for the Streaming track: tools/assets/build-tiles.ts reads one manifest. It will read the list in world.json\n"
          "  and put all areas into the one public/data/tiles/. Nothing to do here until then.")


STEPS = [("photos", photos), ("osm", get_osm), ("city", get_city), ("trees", get_trees), ("overture", get_overture), ("lidar-tiles", get_lidar),
         ("own", own), ("lidar", lidar), ("build", game_files), ("photo-ground", photo_ground), ("world", world), ("tiles", tiles)]
EVERY_TIME = ("world", "tiles")


# ---------------------------------------------------------------- the plan

def plan(area, online=True):
    import lidar_area
    x0, z0, x1, z1 = area.terrain
    print("%s: priority %d, %.0f x %.0f m inside the boundary, terrain x %.0f..%.0f z %.0f..%.0f, neighbors: %s"
          % (area.name, area.priority, area.frame()[2] - area.frame()[0], area.frame()[3] - area.frame()[1], x0, x1, z0, z1, ", ".join(area.neighbors) or "none"))
    if area.uncovered:
        print("  NOTE %.0f m2 of the boundary lie on no terrain. Split the area, so that each part is beside one neighbor." % area.uncovered)
    rows, get = [], 0

    def row(what, have, need, note=""):
        nonlocal get
        get += need or 0
        rows.append(("  %-13s %9s on disk  %9s to download  %s" % (what, mb(have) if have else "-", mb(need) if need else "-", note)).rstrip())

    want = photo_tiles(area)
    miss = [p for p in want if not p.exists()]
    base = [p for p in photo_tiles(AREAS["campus"]) if p.exists()]
    row("photos", total(want), len(miss) * (total(base) // max(1, len(base))), "%d tiles, %d missing (size: campus average)" % (len(want), len(miss)))
    if area.campus:
        row("osm", total(osm_files(area)), 0, "never asked again")
        row("city layers", total(city_files(area)), 0)
        row("street trees", total([street_trees(area)]), 0)
        row("overture", total([overture_file(area)]), 0)
    else:
        import osm_raw
        from city_layers import fetch
        ref = {p.stem: p.stat().st_size / max(1, len(json.loads(p.read_text(encoding="utf-8"))["elements"])) for p in osm_files(AREAS["campus"])}
        have = [p for p in osm_raw.files(area).values() if p.exists()]
        n = osm_raw.count(area.ask_box()) if online and len(have) < 4 else {}
        row("osm", total(have), int(sum(n[k] * ref[k] for k in n)), ", ".join("%d %s" % (v, k) for k, v in n.items()) + (", before those of higher areas" if n else ""))
        have = [p for p in city_files(area) if p.exists()]
        n = fetch.count(area.fetch) if online and len(have) < len(CITY_FILES) else {}
        per = total(city_files(AREAS["campus"])) / max(1, sum(json.loads(p.read_text(encoding="utf-8"))["records"].__len__() for p in city_files(AREAS["campus"])))
        row("city layers", total(have), int(sum(n.values()) * per), "%d records" % sum(n.values()) if n else "")
        share = cfg.size(area.work()) / cfg.size(AREAS["campus"].terrain)
        for what, mine, ref_file in (("street trees", street_trees(area), street_trees(AREAS["campus"])), ("overture", overture_file(area), overture_file(AREAS["campus"]))):
            row(what, total([mine]), 0 if mine.exists() else int(total([ref_file]) * share), "" if mine.exists() else "size: campus by area")
    urls = lidar_area.tiles(area.terrain if area.campus else area.work())
    new = [u for u in urls if lidar_area.on_disk(u) is None]
    sizes = [lidar_area.remote_size(u) for u in new] if online else []
    row("lidar tiles", total([lidar_area.on_disk(u) for u in urls if u not in new]), sum(s or 0 for s in sizes),
        "%d tiles, %d missing%s" % (len(urls), len(new), "" if None not in sizes else ", %d NOT ON THE SERVER" % sizes.count(None)))
    print("\n".join(rows))
    print("  download in total: %s" % mb(get))
    nodes = int((x1 - x0 + 1) * (z1 - z0 + 1))
    out = AREAS["campus"].public
    made = [p for p in sorted(area.public.glob("*")) if p.is_file()]
    if area.campus:
        print("  builds: npm run data -> public/data/, %d files, %s, plus tiles and ground" % (len(made), mb(total(made))))
    else:
        w = json.loads((out / "terrain.json").read_text(encoding="utf-8"))
        rel = lambda name, share: total([out / name]) * share  # noqa: E731
        part = nodes / (w["width"] * w["depth"])
        content = cfg.size(area.frame()) / cfg.size(AREAS["campus"].frame())
        print("  builds into %s: %s now" % (area.public, mb(total(made)) if made else "nothing there"))
        print("    terrain        %d nodes on the 1 m grid, %s (packed %s)" % (nodes, mb(4 * nodes), mb(rel("terrain16.bin", part))))
        print("    map files      about %s (manifest, paths, areas, points, trees; campus by area)"
              % mb(sum(rel(n, content) for n in ("manifest.json", "paths.json", "areas.json", "points.json", "trees.json"))))
        shared = [b for b in area.above if b.name in area.neighbors]
        for b in shared:
            q = b.terrain
            edge = ("x = %.0f" % x1 if x1 == q[0] else "x = %.0f" % x0 if x0 == q[2] else "z = %.0f" % z1 if z1 == q[1] else "z = %.0f" % z0)
            print("    shared border  with %s along %s: that row of heights is copied from it, roads are cut there" % (b.name, edge))
    if area.hold:
        print("  ON HOLD: %s" % area.hold)


def main(argv):
    global AREAS
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    AREAS = cfg.load()
    names = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] != "--from")]
    if not names:
        for a in AREAS.values():
            built = (a.public / "terrain16.bin").exists()
            print("  %d  %-16s %s" % (a.priority, a.name, "built" if built else "on hold: " + a.hold if a.hold else "not built"))
        return 0
    if len(names) > 1 or names[0] not in AREAS:
        raise SystemExit("one area of data/areas.json, please: " + ", ".join(AREAS))
    area = AREAS[names[0]]
    if "--dry-run" in argv:
        plan(area)
        return 0
    if area.hold:
        print("%s is on hold: %s\nTake \"hold\" out of data/areas.json to build it. Its plan: npm run area -- %s --dry-run" % (area.name, area.hold, area.name))
        return 3
    first = argv[argv.index("--from") + 1] if "--from" in argv[:-1] else None
    if first and first not in [n for n, _ in STEPS]:
        raise SystemExit("--from takes one of: " + ", ".join(n for n, _ in STEPS))
    return campus(area) if area.campus else other(area, first)


def campus(area):
    lost = [p for p in osm_files(area) + city_files(area) + [street_trees(area), area.derived / "ground_1m.f32", area.derived / "buildings.json", area.derived / "trees.json"]
            if not p.exists()]
    if lost:
        raise SystemExit("campus is not downloaded again, restore these from git: " + ", ".join(p.relative_to(ROOT).as_posix() for p in lost))
    print("campus: raw data and lidar results are there; building")
    code = subprocess.run([shutil.which("npm"), "run", "data"], cwd=str(ROOT)).returncode
    if code == 0:
        world(area)
    return code


def other(area, first=None, steps=None):
    """Every step that is not done yet. -> exit code. A step is marked done only after it has finished."""
    done, now = stamp(area), key(area)
    redo = False
    for name, do in steps or STEPS:
        redo = redo or name == first
        if done.get(name) == now and not redo and name not in EVERY_TIME:
            print("%s: %s is done" % (area.name, name))
            continue
        print("%s: %s" % (area.name, name), flush=True)
        do(area)
        redo = redo or name not in ("photos", "osm", "city", "trees", "overture", "lidar-tiles", "photo-ground")   # what follows is built from it
        done[name] = now
        area.cache.mkdir(parents=True, exist_ok=True)
        (area.cache / "steps.json").write_text(json.dumps(done, sort_keys=True, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


AREAS = {}

if __name__ == "__main__":
    if Path(sys.prefix) != ROOT / ".venv" and VENV.exists():
        sys.stdout.flush()
        sys.exit(subprocess.run([str(VENV), "-I", "-X", "utf8", str(Path(__file__).resolve())] + sys.argv[1:], cwd=str(ROOT)).returncode)
    sys.exit(main(sys.argv[1:]))
