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

COUPE = dict(file="coupe", rims={"split": 0, "disc": 0}, lip_blade=1, tips_quad=1, wing=1, tape=1, stickers=1)
KIT = {"lip_blade": "lip_blade", "tips_quad": "exhaust_quad", "wing": "spoiler_wing", "tape": "tape", "stickers": "stickers"}

if __name__ == "__main__":
    rows = []
    for c in CARS:
        d = COUPE if c["key"] == "rear_drive_coupe" else DESIGNS.get(c["key"])
        if d is None or not all(os.path.exists(os.path.join(HERE, "../../public/models/cars", d["file"] + end)) for end in (".glb", "_far.glb")):      # drawn, not built yet
            continue
        q = c["dims"]
        rows.append("  %s: { file: %s, name: %s, make: %s, length: %s, width: %s, height: %s, rims: %s, kit: %s }," % (
            c["key"], *(json.dumps(v).replace('"', "'") for v in (d["file"], c["name"], c["make"])), q["length"], q["width"], q["height"],
            json.dumps(list(d["rims"])).replace('"', "'"), json.dumps([n for k, n in KIT.items() if d.get(k)]).replace('"', "'")))
    text = "// Written by blender/cars/catalog.py from spec.py and designs.py. Don't edit.\n" \
           "/** The finished types. rims: their own wheel designs; kit: swappable parts the model has. Meters, mirrors not counted. */\n" \
           "export const TYPES = {\n" + "\n".join(rows) + "\n} as const;\nexport type CarType = keyof typeof TYPES;\n"
    open(os.path.join(HERE, "../../src/cars/types.ts"), "w", encoding="utf-8", newline="\n").write(text)
    print(len(rows), "types")
