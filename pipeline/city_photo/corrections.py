"""Corrections read off the city's aerial photos: data/overrides/ground.json applied to the built lists.

pipeline/build.py calls these while it writes public/data/. Standard library only, no randomness, never raises: what
cannot be applied is left out and named in `messages`. Without the file nothing changes.

    paths, areas, trees, points = corrections.apply(paths, areas, trees, points, terrain_at, messages)
    entries = corrections.add_buildings(entries, terrain_at, messages)      before the hand overrides
    patches = corrections.buildings(messages)                               {id: patch}, like data/overrides/buildings.json

The file (world meters, see its "_about"):

    "paths", "areas", "points"   {id: {...}}: an id that exists is merged field by field, null removes a field,
                                 "skip": true removes the feature. A new id is a new feature and goes to the end.
    "trees"                      [{"at": [x, z], ...}] changes the nearest tree within 1.5 m, or removes it with "skip";
                                 [{"x", "z", "height", "crownRadius", "species"}] is a new tree, added at the end.
    "buildings"                  {id: {...}}: a patch, or a new building when it has "footprint" and "new": true.

`note` and keys that start with _ are for people and never reach the game files.
"""
import json
import math
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "overrides" / "ground.json"
REACH = 1.5   # meters: how far "at" may be from the tree it names
FIELDS = {"paths": {"kind", "name", "surface", "width", "points", "tags"},
          "areas": {"kind", "name", "polygon", "tags"},
          "points": {"kind", "name", "x", "z", "tags"}}
NEEDS = {"paths": ("kind", "width", "points"), "areas": ("kind", "polygon"), "points": ("kind", "x", "z")}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _r(v, n=2):
    v = round(float(v), n)
    return v + 0.0 if v else 0.0


def _read(messages):
    if not FILE.exists():
        messages.append("%s is missing: no corrections from the aerial photos" % FILE.name)
        return {}
    try:
        data = json.loads(FILE.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("must be an object")
        return data
    except (OSError, ValueError) as exc:
        messages.append("%s not applied: %s" % (FILE.name, str(exc)[:120]))
        return {}


def _merge(base, patch):
    for k, v in patch.items():
        if v is None:
            base.pop(k, None)
        elif isinstance(v, dict) and isinstance(base.get(k), dict) and k != "polygon":
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def _plain(patch):
    return {k: v for k, v in patch.items() if k != "note" and not k.startswith("_")}


def _line(points):
    if not isinstance(points, list) or any(not (isinstance(q, (list, tuple)) and len(q) == 2 and _num(q[0]) and _num(q[1])) for q in points):
        raise ValueError("points must be [x, z] pairs")
    out = []
    for q in points:
        q = [_r(q[0]), _r(q[1])]
        if not out or out[-1] != q:
            out.append(q)
    return out


def _ring(points, ccw):
    """Clean ring, turned the way the map's own rings turn (seen from above with north up)."""
    out = _line(points)
    while len(out) > 1 and out[0] == out[-1]:
        out.pop()
    twice = sum(a[0] * -b[1] + b[0] * a[1] for a, b in zip(out, out[1:] + out[:1]))
    if len(out) < 3 or abs(twice) < 0.02:
        raise ValueError("a ring has no area")
    return out if (twice > 0) == ccw else out[::-1]


def _polygon(p):
    if not isinstance(p, dict) or "outer" not in p or set(p) - {"outer", "holes"}:
        raise ValueError("polygon must be {outer, holes?}")
    out = {"outer": _ring(p["outer"], True)}
    if p.get("holes"):
        out["holes"] = [_ring(h, False) for h in p["holes"]]
    return out


def _features(kind, feats, patches, messages, terrain_at):
    if not isinstance(patches, dict):
        messages.append("%s: %s must be an object" % (FILE.name, kind))
        return feats
    by_id = {f["id"]: f for f in feats}
    order = [f["id"] for f in feats]
    for fid in sorted(k for k in patches if not k.startswith("_")):
        try:
            if not isinstance(patches[fid], dict):
                raise ValueError("must be an object")
            patch = _plain(patches[fid])
            old = by_id.get(fid)
            if patch.pop("skip", False) is True:
                if old is not None:
                    del by_id[fid]
                    order.remove(fid)
                continue
            if set(patch) - FIELDS[kind]:
                raise ValueError("unknown fields %s" % sorted(set(patch) - FIELDS[kind]))
            if old is None and fid[:1] in "nwr" and fid[1:].isdigit():
                raise ValueError("not in the map data (any more)")
            f = _merge(json.loads(json.dumps(old)) if old is not None else {"id": fid, "tags": {}}, json.loads(json.dumps(patch)))
            for need in NEEDS[kind]:
                if need not in f:
                    raise ValueError("needs %s" % need)
            if not isinstance(f.get("tags"), dict) or any(not isinstance(v, str) for v in f["tags"].values()):
                raise ValueError("tags must map text to text")
            if "points" in patch:
                f["points"] = _line(f["points"])
                if len(f["points"]) < 2:
                    raise ValueError("a path needs two points")
            if "polygon" in patch:
                f["polygon"] = _polygon(f["polygon"])
            if "width" in patch and not (_num(f["width"]) and 0 < f["width"] <= 60):
                raise ValueError("width out of range")
            if kind == "points" and ("x" in patch or "z" in patch):
                f["x"], f["z"] = _r(f["x"]), _r(f["z"])
                f["y"] = _r(terrain_at(f["x"], f["z"]))
            if old is None:
                order.append(fid)
            by_id[fid] = f
        except (ValueError, TypeError, KeyError) as exc:
            messages.append("%s: %s %s left out: %s" % (FILE.name, kind, fid, exc))
    return [by_id[i] for i in order]


def _trees(trees, patches, messages, terrain_at, species):
    if not isinstance(patches, list):
        messages.append("%s: trees must be a list" % FILE.name)
        return trees
    trees = [dict(t) for t in trees]
    gone, new, taken = set(), [], set()
    for n, raw in enumerate(patches):
        try:
            p = _plain(raw)
            if species and p.get("species") is not None and p["species"] not in species:
                raise ValueError("no such species %r" % (p["species"],))
            if "at" in p:
                x, z = p.pop("at")
                near = min(((math.hypot(t["x"] - x, t["z"] - z), i) for i, t in enumerate(trees) if i not in taken), default=(REACH + 1, -1))
                if near[0] > REACH:
                    raise ValueError("no tree within %s m of %s, %s" % (REACH, x, z))
                taken.add(near[1])
                if p.pop("skip", False) is True:
                    gone.add(near[1])
                    continue
                t = trees[near[1]]
                if set(p) - {"species", "height", "crownRadius", "x", "z"}:
                    raise ValueError("unknown fields %s" % sorted(set(p)))
                t.update(p)
                if "x" in p or "z" in p:
                    t["y"] = _r(terrain_at(t["x"], t["z"]))
            else:
                t = {"crownRadius": _r(p["crownRadius"], 1), "height": _r(p["height"], 1), "source": "lidar", "species": p["species"],
                     "x": _r(p["x"]), "y": _r(terrain_at(p["x"], p["z"])), "z": _r(p["z"])}
                if any(math.hypot(o["x"] - t["x"], o["z"] - t["z"]) < 1 for i, o in enumerate(trees) if i not in gone):
                    raise ValueError("a tree stands there already")
                new.append(t)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            messages.append("%s: tree %d left out: %s" % (FILE.name, n, exc))
    return [t for i, t in enumerate(trees) if i not in gone] + new


def apply(paths, areas, trees, points, terrain_at, messages, species=None):
    """The four built lists with the corrections in them. `terrain_at(x, z)` gives the ground height in meters."""
    data = _read(messages)
    paths = _features("paths", paths, data.get("paths", {}), messages, terrain_at)
    areas = _features("areas", areas, data.get("areas", {}), messages, terrain_at)
    points = _features("points", points, data.get("points", {}), messages, terrain_at)
    trees = _trees(trees, data.get("trees", []), messages, terrain_at, species)
    return paths, areas, trees, points


def buildings(messages=None):
    """{id: patch} for buildings that exist, in the format of data/overrides/buildings.json."""
    data = _read([] if messages is None else messages).get("buildings", {})
    return {k: v for k, v in data.items() if isinstance(v, dict) and not k.startswith("_") and not v.get("new")} if isinstance(data, dict) else {}


def add_buildings(entries, terrain_at, messages):
    """The manifest entries plus the buildings the map does not have ("new": true)."""
    data = _read([]).get("buildings", {})
    have = {e["id"] for e in entries}
    out = list(entries)
    for bid in sorted(data if isinstance(data, dict) else {}):
        b = data[bid]
        if bid.startswith("_") or not isinstance(b, dict) or not b.get("new") or bid in have:
            continue
        try:
            foot = [_polygon(p) for p in b["footprint"]]
            ring = foot[0]["outer"]
            twice = [a[0] * c[1] - c[0] * a[1] for a, c in zip(ring, ring[1:] + ring[:1])]
            x = sum((a[0] + c[0]) * t for a, c, t in zip(ring, ring[1:] + ring[:1], twice)) / (3 * sum(twice))
            z = sum((a[1] + c[1]) * t for a, c, t in zip(ring, ring[1:] + ring[:1], twice)) / (3 * sum(twice))
            y = _r(min(terrain_at(*q) for q in ring))
            out.append({"id": bid, "name": b.get("name"), "kind": b.get("kind", "yes"), "tier": "campus", "campus": True,
                        "anchor": [_r(x), y, _r(z)], "baseY": y, "footprint": foot, "height": _r(b["height"]), "heightSource": "lidar",
                        "levels": b.get("levels"), "material": b.get("material", {"roof": "roof_metal", "style": "academic", "wall": "concrete"}),
                        "roof": b.get("roof", {"shape": "flat"}), "collision": {"type": "footprint"}, "facade": b.get("facade", {}),
                        "qa": {"lidarHeight": _r(b["height"])}, "sources": ["city-photo-2026", "lidar:CA_SantaClaraCounty_2020_A20"]})
        except (ValueError, TypeError, KeyError, ZeroDivisionError) as exc:
            messages.append("%s: building %s left out: %r" % (FILE.name, bid, exc))
    return out
