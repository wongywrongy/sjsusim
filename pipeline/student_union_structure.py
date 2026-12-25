"""blender/landmarks/student_union/dims.json -> blender/landmarks/student_union/structure.json

    python pipeline/student_union_structure.py

The Student Union model publishes its outdoor floors, railings and wall outlines in the building's
own grid (dims.json, written by its build.py). This turns them into world meters, in the format of
`Structure` in shared/types.ts plus `terrain`, so `npm run data` can merge them like any other
landmark's structure.json. Run it again whenever dims.json changes; `npm run data` only reads the result.

  floors   outdoorFloors.surfaces          grid ring, h or slope [u0, v0, y0, u1, v1, y1], riser
  walls    outdoorFloors.walls             [u0, v0, u1, v1, lo, hi]
  blocks   outerWallsGroundGrid.rings      grid ring, lo, hi
  terrain  terrainPatches.patches          already in world meters

Grid to world is the `frame` of dims.json: x = ax + u*cos(r) - v*sin(r); z = az - (u*sin(r) + v*cos(r));
heights are world Y already. The 19 doors carry both grid and world positions, so they check the formula.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "blender" / "landmarks" / "student_union" / "dims.json"
OUT = ROOT / "blender" / "landmarks" / "student_union" / "structure.json"
BUILDING = "w25774831"
ND = 3
DOOR_TOLERANCE = 0.002


def r(v):
    v = round(float(v), ND)
    return 0.0 if v == 0 else v


def convert(dims):
    ax, az = dims["frame"]["anchorWorldXZ"]
    rot = math.radians(dims["frame"]["rotationDeg"])
    c, s = math.cos(rot), math.sin(rot)

    def world(u, v):
        return ax + u * c - v * s, az - (u * s + v * c)

    def ring(points):
        return [[r(x), r(z)] for x, z in (world(p[0], p[1]) for p in points)]

    worst = 0.0
    for name, d in sorted(dims["doors"].items()):
        x, z = world(d["centreGrid"][0], d["centreGrid"][1])
        worst = max(worst, abs(x - d["centreWorld"][0]), abs(z - d["centreWorld"][2]))
    if worst > DOOR_TOLERANCE:
        raise SystemExit("grid to world is off: a door lands %.3f m from its own world position" % worst)

    floors = []
    for f in dims["outdoorFloors"]["surfaces"]:
        out = {"id": f["id"], "ring": ring(f["ring"])}
        if "slope" in f:
            u0, v0, y0, u1, v1, y1 = f["slope"]
            (x0, z0), (x1, z1) = world(u0, v0), world(u1, v1)
            out["slope"] = [r(x0), r(z0), r(y0), r(x1), r(z1), r(y1)]
        else:
            out["y"] = r(f["h"])
        if "riser" in f:
            out["riser"] = r(f["riser"])
        floors.append(out)

    walls = []
    for u0, v0, u1, v1, lo, hi in dims["outdoorFloors"]["walls"]:
        (x0, z0), (x1, z1) = world(u0, v0), world(u1, v1)
        walls.append([r(x0), r(z0), r(x1), r(z1), r(lo), r(hi)])

    blocks = [{"ring": ring(b["ring"]), "lo": r(b["lo"]), "hi": r(b["hi"])} for b in dims["outerWallsGroundGrid"]["rings"]]

    terrain = []
    for p in dims["terrainPatches"]["patches"]:
        out = {"name": p["name"], "ring": [[r(x), r(z)] for x, z in p["ringWorld"]]}
        if "slopeWorld" in p:
            out["slope"] = [r(v) for v in p["slopeWorld"]]
        else:
            out["y"] = r(p["y"])
        terrain.append(out)
    return {"building": BUILDING, "floors": floors, "walls": walls, "blocks": blocks, "terrain": terrain}, worst


def dumps(structure):
    """One floor, wall, block or patch per line, in the order of dims.json."""
    row = lambda v: json.dumps(v, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(", ", ": "))  # noqa: E731
    parts = ['  "building": %s' % json.dumps(structure["building"])]
    for key in ("floors", "walls", "blocks", "terrain"):
        parts.append('  "%s": [\n%s\n  ]' % (key, ",\n".join("    " + row(v) for v in structure[key])))
    return "{\n" + ",\n".join(parts) + "\n}\n"


def main():
    structure, worst = convert(json.loads(SRC.read_text(encoding="utf-8")))
    text = dumps(structure)
    old = OUT.read_text(encoding="utf-8") if OUT.exists() else None
    if text != old:
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("%s: %d floors, %d walls, %d blocks, %d terrain patches; doors agree within %.4f m; %s"
          % (OUT.relative_to(ROOT).as_posix(), len(structure["floors"]), len(structure["walls"]), len(structure["blocks"]),
             len(structure["terrain"]), worst, "unchanged" if text == old else "written"))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    main()
