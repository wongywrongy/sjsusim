"""Bus stops from the map as plain data, without operators or line numbers: python labs/streets/tools/bus_stops.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

raw = json.loads((ROOT / "data/raw/nav_osm.json").read_text(encoding="utf-8"))
out = []
for e in raw["elements"]:
    if e["type"] == "node" and (e.get("tags") or {}).get("highway") == "bus_stop":
        x, z = coords.to_local(e["lat"], e["lon"])
        out.append({"id": f"n{e['id']}", "x": round(x, 2), "z": round(z, 2)})
out.sort(key=lambda s: s["id"])
(ROOT / "src/streets/bus-stops.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
print(len(out), "stops")
