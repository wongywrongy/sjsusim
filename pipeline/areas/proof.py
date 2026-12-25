"""Proof of the border rules on campus itself: two test areas inside it, built from the lidar tiles up, then held against
each other and against the campus files. Nothing is downloaded and nothing outside .tmp/areas/ is written.

    .venv/Scripts/python -I -X utf8 pipeline/areas/proof.py            build both (2 to 4 minutes), then compare
    ... --keep                                                            only finish what is not done, then compare

The downloads of the test areas are cut from the campus files the way the servers cut them: everything that touches the box.
"""
import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parent), str(HERE.parents[1] / "shared")]
import areas as cfg  # noqa: E402
import border  # noqa: E402
import osm_raw  # noqa: E402
import run  # noqa: E402

WORK = cfg.ROOT / ".tmp" / "areas"
#: west, south, east, north in world meters. The boundary between them is x = -20; the terrain of `east` starts at x = 40
BOXES = {"west": (-260, 400, -20, 200), "east": (-20, 400, 220, 200)}


def seed(area):
    """Stand-in for the downloads."""
    campus = cfg.load()["campus"]
    for name, path in osm_raw.files(area).items():
        data = json.loads((campus.raw / (name + ".json")).read_text(encoding="utf-8"))
        if name == "buildings":                             # campus keeps the outlines of its relations in a second file
            more = {e["id"]: e for e in json.loads((campus.raw / "building_relations.json").read_text(encoding="utf-8"))["elements"]}
            data["elements"] = [{**e, "members": more[e["id"]]["members"]} if e["type"] == "relation" and "members" not in e else e for e in data["elements"]]
        x0, z0, x1, z1 = area.work()
        asked = cfg.Area({"name": "asked", "priority": 0, "boundary": list(cfg.lonlat_box((x0, z0, x1, z1)))})
        data["elements"] = [e for e in data["elements"] if asked.touches(osm_raw.shape(e))]
        osm_raw.write(path, data)
    area.raw.mkdir(parents=True, exist_ok=True)
    for p in run.city_files(campus) + [run.street_trees(campus)]:
        shutil.copyfile(p, area.raw / p.name)
    for end in ("", ".state"):
        shutil.copyfile(str(run.overture_file(campus)) + end, str(run.overture_file(area)) + end)


def files(area):
    return {n: json.loads((area.public / (n + ".json")).read_text(encoding="utf-8")) for n in ("manifest", "paths", "areas", "points", "trees", "terrain")}


def before_landmarks(campus):
    """Campus ground in centimeters as the lidar gives it. The shipped file also has the terraces modeled for its landmarks."""
    import coords
    from array import array
    a, m = array("f"), json.loads((campus.derived / "ground_1m.json").read_text(encoding="utf-8"))
    a.frombytes((campus.derived / "ground_1m.f32").read_bytes())
    return lambda x, z: int(round(round(a[int(z - m["minZ"]) * m["width"] + int(x - m["minX"])] - coords.Y0, 3) * 100))


def compare(west, east):
    campus = cfg.load()["campus"]
    C, W, E = files(campus), files(west), files(east)
    bad = []

    def check(ok, text):
        print("  %-4s %s" % ("ok" if ok else "BAD", text))
        if not ok:
            bad.append(text)

    # heights
    hw, he, hc = border.shipped(west), border.shipped(east), before_landmarks(campus)
    x = int(east.terrain[0])
    zs = range(int(max(west.terrain[1], east.terrain[1])), int(min(west.terrain[3], east.terrain[3])) + 1)
    check(west.terrain[2] == x and all(hw(x, z) == he(x, z) for z in zs), "heights: %d nodes on the shared row x = %d are the same in both" % (len(zs), x))
    for name, a, h in (("west", west, hw), ("east", east, he)):
        x0, z0, x1, z1 = (int(v) for v in a.terrain)
        d = sorted(abs(h(i, j) - hc(i, j)) for i in range(x0, x1 + 1) for j in range(z0, z1 + 1))
        print("       %s against campus: %.2f %% of %d nodes the same, 99 %% within %d cm, worst %d cm"
              % (name, 100.0 * sum(v == 0 for v in d) / len(d), len(d), d[int(len(d) * 0.99)], d[-1]))
    d = [abs(hw(x, z) - hc(x, z)) for z in zs]
    print("       the shared row against campus: %d of %d nodes the same, worst %d cm" % (sum(v == 0 for v in d), len(d), max(d)))
    step = [abs(he(x + 1, z) - he(x, z)) for z in zs]
    print("       from that row to the next one into east: worst step %d cm; in campus %d cm" % (max(step), max(abs(hc(x + 1, z) - hc(x, z)) for z in zs)))
    # buildings
    ids = [{e["id"]: e for e in q["manifest"]["buildings"]} for q in (C, W, E)]
    want = {i for i, e in ids[0].items() if not i.startswith("w9000") and (west.touches(e["footprint"]) or east.touches(e["footprint"]))}
    check(not set(ids[1]) & set(ids[2]), "buildings: none in both (%d west, %d east)" % (len(ids[1]), len(ids[2])))
    both = {**ids[1], **ids[2]}
    print("       campus has %d there; missing %s, extra %s" % (len(want), sorted(want - set(both)), sorted(set(both) - set(ids[0]))))
    same = [i for i in want & set(both) if ids[0][i]["footprint"] == both[i]["footprint"]]
    dh = sorted((abs(ids[0][i]["height"] - both[i]["height"]), abs(ids[0][i]["baseY"] - both[i]["baseY"]), i) for i in want & set(both))
    check(len(same) == len(want & set(both)), "footprints: %d of %d the same as in campus" % (len(same), len(want & set(both))))
    print("       height: %d the same to the cm, other: %s" % (sum(q[0] < 0.005 for q in dh), [(q[2], round(q[0], 2)) for q in dh if q[0] >= 0.005][-6:]))
    # roads and ground
    for n in ("paths", "areas", "points"):
        a, b = {f["id"] for f in W[n]}, {f["id"] for f in E[n]}
        check(not a & b and len(b) == len(E[n]) and len(a) == len(W[n]), "%s: every id once (%d west, %d east)" % (n, len(a), len(b)))
    whole, gaps, over = {f["id"]: f["points"] for f in W["paths"]}, [], 0
    for f in E["paths"]:
        if "@" not in f["id"]:
            continue
        line = whole[f["id"].split("@")[0]]
        for p in (f["points"][0], f["points"][-1]):
            if p[0] == x and west.terrain[1] < p[1] < west.terrain[3]:
                gaps.append(min(abs(a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1]) - p[1]) for a, b in zip(line, line[1:]) if min(a[0], b[0]) <= x <= max(a[0], b[0]) and a[0] != b[0]))
        over += any(west.terrain[0] < q[0] < x and west.terrain[1] < q[1] < west.terrain[3] for q in f["points"])
    check(gaps and max(gaps) <= 0.0051 and not over, "roads: %d ends on the border, each on the west road; largest gap %.3f m; none runs back over west" % (len(gaps), max(gaps)))
    # what stands on the ground
    inside = lambda a, p: cfg.on_terrain(a, p["x"], p["z"])  # noqa: E731
    for n in ("trees", "points"):
        ref = [p for p in C[n] if (inside(west, p) or inside(east, p)) and (n == "trees" or p["id"].startswith("city-"))]
        got = [p for q in (W, E) for p in q[n] if n == "trees" or p["id"].startswith("city-")]
        near = [min([math.hypot(p["x"] - q["x"], p["z"] - q["z"]) for q in got] or [99]) for p in ref]
        print("       %s: %d here, campus has %d; %d within 10 cm, %d within 1.5 m" % (n, len(got), len(ref), sum(v < 0.1 for v in near), sum(v < 1.5 for v in near)))
        close = [p for p in ref if abs(p["x"] - x) < 5]
        twice = [p for p in W[n] if n == "trees" and any(math.hypot(p["x"] - q["x"], p["z"] - q["z"]) < 1.5 for q in E[n])]
        check(not twice, "%s: none stands twice at the border (%d within 5 m of it)" % (n, len(close)))
    return bad


def main(argv):
    if "--keep" not in argv and WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)
    entries = [{"name": n, "priority": i + 1, "boundary": list(lonlat(b))} for i, (n, b) in enumerate(BOXES.items())]
    entries[1]["boundary"][0] = entries[0]["boundary"][2]
    (WORK / "areas.json").write_text(json.dumps({"areas": entries}), encoding="utf-8")
    run.AREAS = both = cfg.load(WORK / "areas.json", WORK / "cache", WORK / "public")
    for a in both.values():
        print("%s: terrain %s" % (a.name, a.terrain))
    steps = [("seed", seed)] + [s for s in run.STEPS if s[0] in ("own", "lidar", "build")]
    for a in both.values():
        run.other(a, steps=steps)
    print("again, to see that finished steps are skipped")
    for a in both.values():
        run.other(a, steps=steps)
    bad = compare(both["west"], both["east"])
    print("areas proof: %s" % ("ok" if not bad else "%d PROBLEMS" % len(bad)))
    return 1 if bad else 0


def lonlat(b):
    import coords
    (south, west), (north, east) = coords.to_latlon(b[0], b[1]), coords.to_latlon(b[2], b[3])
    return round(west, 7), round(south, 7), round(east, 7), round(north, 7)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
