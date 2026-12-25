"""One command: raw downloads -> public/data/backdrop/. Same input, same bytes.

    .venv\\Scripts\\python.exe -I -X utf8 tools/backdrop/build.py             # build, about a minute
    .venv\\Scripts\\python.exe -I -X utf8 tools/backdrop/build.py --verify    # build twice, compare every byte

-I keeps Python from importing anything that sits next to downloaded files. Reads data/raw/backdrop_* (fetch.py) and
public/data/manifest.json (what the detailed area already has). Never goes online.

Writes backdrop.json (counts, layout, report), backdrop.bin (heights, buildings, streets, trees, hills),
ground.webp (colour map), trees.webp (crown pictures) and hills.webp + hills_slope.png (the horizon).
"""
import hashlib
import io
import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import shapely  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import bd_atlas  # noqa: E402
import bd_city  # noqa: E402
import bd_common as bd  # noqa: E402
import bd_ground  # noqa: E402
import bd_hills  # noqa: E402
import bd_trees  # noqa: E402
from bd_common import INNER, coords  # noqa: E402

OUT = bd.ROOT / "public" / "data" / "backdrop"

# Triangles over all directions, before the game leaves out the walls that nobody can see (some 13 %). A view holds
# about half of them. The most visible things come first, so a quality level is simply "the first N". Change these to
# trade looks for speed; `npx vitest run src/backdrop` then says what is in view against tools/assets/budgets.json.
BUILDING_TRIANGLES = {"low": 4_000, "medium": 30_000, "high": 126_000}
TREES = {"low": 1_200, "medium": 5_600, "high": 18_000}
LAMPS = {"low": 700, "medium": 2_500, "high": 6_000}      # street lamps, lit at night, one point each
HILL_VERTICES = {"low": 700, "high": 2_000}
STREETS_NEAR = 420.0   # meters around the detailed area where curbs and lane lines are drawn sharp
MAP_QUALITY = 72


def dm(v):
    """Meters -> int16 decimeters."""
    return max(-32768, min(32767, int(round(v * 10))))


def u8(v):
    return max(0, min(255, int(round(v))))


def pack_box(b):
    x, z, ang, hl, hw, wall, rise, hip = b["box"]
    return struct.pack("<hhHBBBBBBHHBB", dm(x), dm(z), int(round((ang % np.pi) / np.pi * 65535)), u8(hl / 0.15), u8(hw / 0.15),
                       u8(wall * 10), u8(rise * 20), 1 if hip else 0, b["style"], b["wall"], b["roof"], b["seed"], 0)


def pack_outline(o):
    head = struct.pack("<BBBBHHHH", len(o["ring"]), o["style"], o["seed"], 0, u8_16(o["h"]), u8_16(o["lo"]), o["wall"], o["roof"])
    return head + b"".join(struct.pack("<hh", dm(x), dm(z)) for x, z in o["ring"])


def u8_16(v):
    return max(0, min(65535, int(round(v * 10))))


def tiers(items, budget):
    """Sort by rank and cut where the triangle budget of each quality level runs out."""
    items.sort(key=lambda i: (-i["rank"], i["id"], i["part"]))
    cuts, total, names = {}, 0, sorted(budget, key=lambda n: budget[n])
    k = 0
    for i, it in enumerate(items):
        while k < len(names) and total + it["tris"] > budget[names[k]]:
            cuts[names[k]] = i
            k += 1
        total += it["tris"]
    for n in names[k:]:
        cuts[n] = len(items)
    return cuts


def build(log=print):
    t0 = time.time()
    report = {}
    osm = bd_city.Osm()
    near = bd.Tiles("backdrop_imagery_near")
    dem = bd.dem_near()
    freeway = bd_city.freeway_lines(osm)
    grid = bd_ground.height_grid(dem, freeway)
    log("  heights %.0fs" % (time.time() - t0))

    overrides = {k: v for k, v in bd.read_json(Path(__file__).resolve().parent / "towers.json").items() if not k.startswith("_")}
    boxes, outlines = bd_city.build_buildings(osm, near, overrides, report)
    osm_ids = {b[0] for b in osm.buildings} | {p[0] for p in osm.parts}
    report["towersNotFound"] = sorted(k for k in overrides if k not in osm_ids)
    log("  buildings %.0fs" % (time.time() - t0))

    streets, lines = bd_city.build_streets(osm, report)
    decks = bd_city.build_decks(osm, dem.at, grid.at, report)
    log("  streets %.0fs" % (time.time() - t0))

    # Distance to the nearest street edge, for keeping trees off the carriageway.
    ax = np.arange(bd.CITY[0], bd.CITY[2], 2.5)
    az = np.arange(bd.CITY[1], bd.CITY[3], 2.5)
    sd = bd_ground.street_distance(streets + [{"pts": list(ls.coords), "w": w + 4} for ls, w in freeway], ax, az)
    sd_at = lambda x, z: bd.bilinear(sd, (np.asarray(x) - bd.CITY[0]) / 2.5, (np.asarray(z) - bd.CITY[1]) / 2.5)  # noqa: E731
    h, w = near.rgb.shape[:2]
    roofs = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(roofs)
    for b in boxes:
        fill_polygon(draw, near, bd_city.box_polygon(b["box"]))
    for o in outlines:
        fill_polygon(draw, near, shapely.Polygon(o["ring"]))
    roofs = np.asarray(roofs) > 0
    crowns = bd_trees.canopy_mask(near, roofs)
    trees = bd_trees.build_trees(near, crowns, roofs, sd_at, report)
    trees.sort(key=lambda t: (-t["rank"], t["x"], t["z"]))
    trees = trees[:TREES["high"]]
    log("  trees %.0fs" % (time.time() - t0))

    far = bd.dem_far()
    hills = {}
    for name, limit in HILL_VERTICES.items():
        v, t, hist = bd_hills.refine(far, limit)
        hills[name] = (v, t)
        report.setdefault("hills", {})[name] = {"vertices": len(v), "triangles": len(t), "rmsErrorDeg": coords.r(np.degrees(hist[-1][2]), 3)}
    bd_hills.check_peaks(far, *hills["high"], report)
    color, slope = bd_hills.pictures(far, bd.Tiles("backdrop_imagery_far"))
    log("  hills %.0fs" % (time.time() - t0))
    ground = bd_ground.color_map(near, streets, crowns | roofs, sd_at)
    log("  colour map %.0fs" % (time.time() - t0))

    # ---------- pack ----------
    everything = boxes + outlines
    cuts = tiers(everything, BUILDING_TRIANGLES)
    boxes = [i for i in everything if "box" in i]
    outlines = [i for i in everything if "ring" in i]
    count = {q: {"boxes": sum("box" in i for i in everything[:n]), "outlines": sum("ring" in i for i in everything[:n])} for q, n in cuts.items()}
    boxes = boxes[:count["high"]["boxes"]]
    outlines = outlines[:count["high"]["outlines"]]
    decks.sort(key=lambda d: (-d["rank"], d["id"]))

    lamps = bd_city.build_lamps(streets)[:LAMPS["high"]]
    near_streets = [s for s in streets if min(float(bd.dist_to_inner(x, z)) for x, z in s["pts"]) < STREETS_NEAR]
    lines = sorted((ln for ln in lines if ln["d"] < STREETS_NEAR), key=lambda ln: (ln["d"], ln["seg"]))
    sections, blob = {}, bytearray()

    def put(name, data, n, stride=0):
        while len(blob) % 4:
            blob.append(0)
        sections[name] = {"offset": len(blob), "bytes": len(data), "count": n, **({"stride": stride} if stride else {})}
        blob.extend(data)

    put("heights", grid.dm.astype("<i2").tobytes(), bd_ground.GRID_N ** 2, 2)
    put("boxes", b"".join(pack_box(b) for b in boxes), len(boxes), 18)
    put("outlines", b"".join(pack_outline(o) for o in outlines), len(outlines))
    put("decks", b"".join(struct.pack("<BBH", len(d["rows"]), 1 if d["bridge"] else 0, u8_16(d["w"]))
                          + b"".join(struct.pack("<hhh", dm(x), dm(z), dm(y)) for x, z, y, _ in d["rows"]) for d in decks), len(decks))
    put("streets", b"".join(struct.pack("<BBH", len(s["pts"]), 0, u8_16(s["w"])) + b"".join(struct.pack("<hh", dm(x), dm(z)) for x, z in s["pts"])
                            for s in near_streets), len(near_streets))
    put("lines", b"".join(struct.pack("<hhhhH", *(dm(v) for v in ln["seg"]), ln["kind"]) for ln in lines), len(lines), 10)
    put("trees", b"".join(struct.pack("<hhBBBB", dm(t["x"]), dm(t["z"]), u8(t["h"] / 0.15), u8(t["r"] / 0.05),
                                      t["shape"] | u8(t["light"] * 63) << 2, u8(t["warm"] * 255)) for t in trees), len(trees), 8)
    put("lamps", b"".join(struct.pack("<hh", dm(x), dm(z)) for x, z in lamps), len(lamps), 4)
    for name, (v, t) in sorted(hills.items()):
        put("hills_%s_vertices" % name, np.stack([np.round(v[:, 0] / 2), np.round(v[:, 1] * 10), np.round(v[:, 2] / 2)], 1).astype("<i2").tobytes(), len(v), 6)
        put("hills_%s_triangles" % name, t.astype("<u2").tobytes(), len(t), 6)

    exits = bd_city.build_exits(streets)
    meta = {
        "version": 1,
        "about": "Generated by tools/backdrop/build.py. Do not edit. Buildings, streets and some trees (c) OpenStreetMap contributors, ODbL; see credits/backdrop.md.",
        "inner": [coords.r(v, 2) for v in INNER],
        "city": list(bd.CITY),
        "heightGrid": {"x0": bd_ground.GRID_X0, "z0": bd_ground.GRID_Z0, "cell": bd_ground.CELL, "n": bd_ground.GRID_N},
        "map": {"x": [[coords.r(v, 3) for v in a] for a in bd_ground.WARP_X], "z": [[coords.r(v, 3) for v in a] for a in bd_ground.WARP_Z]},
        "hills": {"d0": bd_hills.D0, "d1": bd_hills.D1},
        "streetsNear": STREETS_NEAR,
        "tiers": {q: {**count[q], "trees": min(TREES[q], len(trees)), "lamps": min(LAMPS[q], len(lamps))} for q in ("low", "medium", "high")},
        "sections": sections,
        "exits": exits,
        "report": report,
    }
    files = {
        "backdrop.json": (json.dumps(meta, sort_keys=True, indent=1, ensure_ascii=False) + "\n").encode("utf-8"),
        "backdrop.bin": bytes(blob),
        "ground.webp": image_bytes(ground, "WEBP", quality=MAP_QUALITY, method=6),
        "hills.webp": image_bytes(color, "WEBP", quality=82, method=6),
        "hills_slope.png": image_bytes(np.concatenate([slope[..., 0], slope[..., 1]], 0)[:, ::2], "PNG", optimize=True),
        "trees.webp": image_bytes(bd_atlas.tree_atlas(), "WEBP", quality=88, alpha_quality=90, method=6, exact=True),
    }
    log("  packed %.0fs" % (time.time() - t0))
    return files, meta


def fill_polygon(draw, tiles, p):
    xy = np.asarray(p.exterior.coords)
    px, py = tiles.pixel(xy[:, 0], xy[:, 1])
    draw.polygon([(float(a), float(b)) for a, b in zip(px, py)], fill=255)


def image_bytes(a, fmt, **kw):
    f = io.BytesIO()
    Image.fromarray(a).save(f, fmt, **kw)
    return f.getvalue()


def main():
    print("building")
    files, meta = build()
    if "--verify" in sys.argv:
        print("building again to compare")
        again, _ = build(log=lambda *_: None)
        for name in files:
            if files[name] != again[name]:
                raise SystemExit("NOT REPEATABLE: %s differs between two runs" % name)
        print("  both runs are byte-identical")
    OUT.mkdir(parents=True, exist_ok=True)
    for old in sorted(OUT.iterdir()):
        if old.is_file() and old.name not in files:
            old.unlink()
    total = 0
    for name, data in files.items():
        (OUT / name).write_bytes(data)
        total += len(data)
        print("  %-16s %8.1f KB  sha256 %s" % (name, len(data) / 1000, hashlib.sha256(data).hexdigest()[:16]))
    print("  total %.2f MB" % (total / 1e6))
    r = meta["report"]
    for k in ("buildings", "overlap", "streets", "freeway", "trees", "hills"):
        print("  %s: %s" % (k, json.dumps(r[k], ensure_ascii=False)))
    print("  tiers:", json.dumps(meta["tiers"]))
    if r["towersNotFound"]:
        print("  towers.json ids without a building:", ", ".join(r["towersNotFound"]))
    for p in r["peaks"]:
        print("  %-16s bearing %5.1f  %4.1f km  %4.0f m  elevation angle %.2f deg, mesh %.2f" % (p["name"], p["bearingDeg"], p["distanceKm"], p["elevationM"], p["angleDeg"], p["meshAngleDeg"]))
    if r["overlap"]["withManifestOver1m2"] or r["overlap"]["insideDetailedArea"]:
        raise SystemExit("OVERLAP with the detailed area, see above")


if __name__ == "__main__":
    main()
