"""Builds the campus props.

    node tools/blender.mjs blender/landmarks/campus_props/build.py                        everything
    node tools/blender.mjs blender/landmarks/campus_props/build.py -- arch silva          only these
    node tools/blender.mjs blender/landmarks/campus_props/build.py -- arch --shots        with CPU preview stills

Each part writes public/models/landmarks/campus_props/<name>.glb and <name>_lod1.glb, and one .blend per part here.
"""
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

PARTS = ["arch", "silva", "paseo", "lawn", "gates", "furniture", "placements"]

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
names = [a for a in args if not a.startswith("--")] or PARTS
for name in names:
    mod = importlib.import_module(name)
    mod.run()
    if "--shots" in args and hasattr(mod, "shots"):
        mod.shots()
os.makedirs(kit.TMP, exist_ok=True)
with open(os.path.join(kit.TMP, "report_%s.json" % "_".join(names)), "w", encoding="utf-8") as f:
    json.dump(kit.REPORT, f, indent=1)
