"""Facade-kit fixture: a handful of raw OSM footprints -> src/facade/fixtures/samples.json.

Shaped like public/data/manifest.json (shared/types.ts `Manifest`), so the lab and the
tests can run before, or without, the real manifest. The only lat/lon conversion is
shared/coords.py, as the rules require.

    python -X utf8 labs/facade/tools/make_fixture.py

Same input, same bytes: sorted keys, fixed rounding, no timestamps.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

RAW = ROOT / "data" / "raw" / "buildings.json"
OUT = ROOT / "src" / "facade" / "fixtures" / "samples.json"

# id -> what the manifest would say about it (style/material follow pipeline/rules.py keys).
# The first five are the lab's default line-up.
SAMPLES = [
    ("w25774770", dict(style="academic", wall="concrete", roof="roof_gravel", shape="flat")),            # Dudley Moorhead Hall
    ("w25774678", dict(style="academic", wall="concrete", roof="roof_gravel", shape="flat")),            # MacQuarrie Hall, 5 levels
    ("w25774762", dict(style="parking_garage", wall="concrete", roof="roof_concrete", shape="flat")),    # South Parking Garage
    ("w411545207", dict(style="house", wall="wood_siding", roof="roof_shingle", shape="gabled")),        # house, 2 levels
    ("w363686754", dict(style="apartment", wall="stucco_tan", roof="roof_gravel", shape="flat")),        # Kennedy Hall apartments
    # extras: the other presets and the awkward cases
    ("w25774768", dict(style="academic", wall="brick_red", roof="roof_gravel", shape="flat")),           # Washington Square Hall as brick
    ("w34852388", dict(style="commercial", wall="stucco_cream", roof="roof_gravel", shape="flat")),      # Thang Long Shopping Center
    ("w936575130", dict(style="highrise", wall="glass", roof="roof_membrane", shape="flat")),            # Miro East Tower, 90.8 m
    ("w595748479", dict(style="house", wall="stucco_cream", roof="roof_tile_red", shape="hipped")),      # house
    ("w359270880", dict(style="apartment", wall="stucco_cream", roof="roof_shingle", shape="hipped")),   # apartments, 6 vertices
    ("w692101166", dict(style="shed", wall="wood_siding", roof="roof_shingle", shape="gabled")),         # 11 m2 garage
    ("w781468579", dict(style="shed", wall="wood_siding", roof="roof_shingle", shape="flat")),           # 5 m2, the smallest footprint
    ("w991592492", dict(style="canopy", wall="metal_panel", roof="roof_metal", shape="flat")),           # building=roof, 0.73 m
    ("w316005941", dict(style="church", wall="stucco_white", roof="roof_shingle", shape="gabled")),      # Grace Baptist Church
    ("w25774697", dict(style="industrial", wall="metal_panel", roof="roof_metal", shape="flat")),        # San Jose Cogeneration
    ("w25774755", dict(style="dormitory", wall="brick_red", roof="roof_gravel", shape="flat")),          # Joe West Hall, 35.7 m
]

STOREY = {"university": 4.3, "apartments": 3.1, "house": 3.0, "residential": 3.1, "retail": 4.0, "church": 4.5}
ND = 2


def r(v):
    return coords.r(v, ND)


def shoelace_ccw_up(ring):
    s = 0.0
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        s += x0 * z1 - x1 * z0
    return -0.5 * s


def centroid(ring):
    a = cx = cz = 0.0
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        w = x0 * z1 - x1 * z0
        a += w
        cx += (x0 + x1) * w
        cz += (z0 + z1) * w
    return cx / (3.0 * a), cz / (3.0 * a)


def num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def main():
    data = json.loads(RAW.read_text(encoding="utf-8"))["elements"]
    by_id = {("w" if e["type"] == "way" else "r") + str(e["id"]): e for e in data}
    out = []
    for bid, m in SAMPLES:
        e = by_id[bid]
        tags = e["tags"]
        ring = []
        for p in e["geometry"]:
            x, z = coords.to_local(p["lat"], p["lon"])
            q = (r(x), r(z))
            if not ring or q != ring[-1]:
                ring.append(q)
        while len(ring) > 1 and ring[0] == ring[-1]:
            ring.pop()
        if shoelace_ccw_up(ring) < 0:
            ring.reverse()
        kind = tags.get("building") or "yes"
        levels = num(tags.get("building:levels"))
        height = num(tags.get("height"))
        if height is not None:
            hsrc = "osm:height"
        elif levels:
            height, hsrc = levels * STOREY.get(kind, 3.5), "osm:levels"
        else:
            height, hsrc = 6.0, "default"
        cx, cz = centroid(ring)
        campus = kind in ("university", "college") or bid in ("w25774762", "w25774697")
        entry = {
            "id": bid,
            "name": tags.get("name") or None,
            "kind": kind,
            "tier": "campus" if campus else "backdrop",
            "campus": campus,
            "anchor": [r(cx), 0.0, r(cz)],
            "footprint": [{"outer": [[x, z] for (x, z) in ring]}],
            "baseY": 0.0,
            "height": coords.r(height, 2),
            "heightSource": hsrc,
            "levels": int(levels) if levels else None,
            "roof": {"shape": m["shape"]},
            "material": {"wall": m["wall"], "roof": m["roof"], "style": m["style"]},
            "collision": {"type": "none"} if kind == "roof" else {"type": "footprint"},
            "sources": ["osm:%s" % bid, "fixture"],
        }
        out.append(entry)
    text = ('{"buildings":[\n'
            + ",\n".join(json.dumps(e, sort_keys=True, ensure_ascii=False, separators=(",", ":")) for e in out)
            + '\n],"version":1,"y0":0.0}\n')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote %s: %d buildings" % (OUT.relative_to(ROOT), len(out)))


if __name__ == "__main__":
    main()
