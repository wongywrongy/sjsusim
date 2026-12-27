"""Writes src/cars/types.ts: the finished types as the game knows them, straight from spec.py and designs.py, so names,
makes and sizes can't drift apart. Plain Python.

    python blender/cars/catalog.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from designs import DESIGNS  # noqa: E402
from spec import CARS  # noqa: E402

COUPE = dict(file="coupe", rims={"split": 0, "disc": 0})


def nodes(file):
    """Where the parts of a near model stand: name -> [x left, y up, z ahead]."""
    b = open(os.path.join(HERE, "../../public/models/cars", file + ".glb"), "rb").read()
    j = json.loads(b[20:20 + int.from_bytes(b[12:16], "little")])
    return {n["name"]: [round(v, 3) for v in n.get("translation", (0, 0, 0))] for n in j["nodes"] if "name" in n}


KIT = ("lip_blade", "exhaust_quad", "spoiler_wing", "spoiler_duck", "tape", "stickers", "sticker_one")


def hood(file, length):
    """Where somebody stands to look under the open hood [x, z], and how high its raised edge is. Behind the car if the engine is there."""
    b = open(os.path.join(HERE, "../../public/models/cars", file + ".glb"), "rb").read()
    e = json.loads(b[20:20 + int.from_bytes(b[12:16], "little")])["scenes"][0]["extras"]
    if "hood" not in e:
        return "null"
    rear = e["hood"][2] < 0
    return "{ at: [0, %s], edge: %s, rear: %s }" % (round((length / 2 + 0.3) * (-1 if rear else 1), 2), round(e["edge"], 2), "true" if rear else "false")

if __name__ == "__main__":
    rows = []
    for c in CARS:
        d = COUPE if c["key"] == "rear_drive_coupe" else DESIGNS.get(c["key"])
        if d is None or not all(os.path.exists(os.path.join(HERE, "../../public/models/cars", d["file"] + end)) for end in (".glb", "_far.glb")):      # drawn, not built yet
            continue
        q = c["dims"]
        rows.append("  %s: { file: %s, name: %s, make: %s, length: %s, width: %s, height: %s, seat: %s, steering: %s, rims: %s, kit: %s, hood: %s }," % (
            c["key"], *(json.dumps(v).replace('"', "'") for v in (d["file"], c["name"], c["make"])), q["length"], q["width"], q["height"], *(json.dumps(nodes(d["file"])[k]) for k in ("seat_L", "steering")),
            json.dumps(list(d["rims"])).replace('"', "'"), json.dumps([n for n in KIT if n in nodes(d["file"])]).replace('"', "'"), hood(d["file"], q["length"])))
    text = "// Written by blender/cars/catalog.py from spec.py and designs.py. Don't edit.\n" \
           "/** The finished types. rims: their own wheel designs; kit: swappable parts the model has. seat: the driver's hip point, steering: the middle of the wheel,\n"           " * both x left, y up from the ground, z ahead of the middle. hood: where somebody stands to look in [x, z] and how high its open edge is; null: it does not open. Meters, mirrors not counted. */\n" \
           "export const TYPES = {\n" + "\n".join(rows) + "\n} as const;\nexport type CarType = keyof typeof TYPES;\n"
    open(os.path.join(HERE, "../../src/cars/types.ts"), "w", encoding="utf-8", newline="\n").write(text)
    print(len(rows), "types")
