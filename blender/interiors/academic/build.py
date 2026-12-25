"""Lobby, hallway and two classrooms on the ground floor of ordinary academic buildings (tier 3, approximate):
python blender/interiors/academic/build.py [slug ...]. The layout comes from ../kit/simple.py; this file holds each building's
real door, and what its outside model needs. Numbers from the models' dims.json and public/data/nav/doors.json."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
import interiors.kit  # noqa: E402,F401
from interiors.kit import simple  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return json.load(f)


# surround: half width, height and colour of the glazed frame in an opening that is larger than its door.
# door: number, x, z, bearing one walks out, clear width, floor, height of the opening. Only the number and the floor: the rest
# is the nav list's. ring: which outline holds the door, "footprint" or the number of a collision polygon.
SPECS = [
    dict(id="w411542659", name="Clark Hall", slug="clark_hall", door=(1, 62.74, -76.06, 149.2, 1.86, -0.25, 2.15), hide=["door_main"], top=2.62,
         front=(-14.66, -1.52, 9.98, 5.6), notch=(-1.16, 1.16, 0.0), surround=(1.16, 2.62, "#23262a"), cheek=3.6, floors={3: 3.87, 4: 3.87},
         cuts=[(-14.9, -1.8, -0.30, 10.2, 5.8, -0.20)]),                                # the stage-set floor
    dict(id="w25774770", name="Dudley Moorhead Hall", slug="dudley_moorhead_hall", door=(6, -0.44)),
    dict(id="w25774784", name="Hugh Gillis Hall", slug="hugh_gillis_hall", door=(1, -0.38), surround=(1.1, 2.9, "#3a2428")),
    dict(id="w25774678", name="MacQuarrie Hall", slug="macquarrie_hall", door=(1, 0.53)),
    dict(id="w25774674", name="Central Classroom Building", slug="central_classroom", door=(4, -0.47), ring="footprint"),
    dict(id="w25774647", name="Dwight Bentel Hall", slug="dwight_bentel_hall", door=(1, 0.58), hide=["door_main"]),
    dict(id="w25774728", name="Music Building", slug="music_building", door=(1, -0.18)),
    dict(id="w25774768", name="Washington Square Hall", slug="washington_square_hall", door=(1, 1.21)),
    dict(id="w25774609", name="Art Building", slug="art_building", door=(1, 0.12), ring="footprint"),
    dict(id="w25774833", name="Business Tower", slug="business_tower", door=(6, -1.80)),
    dict(id="r22601", name="Engineering Building", slug="engineering", door=(4, -0.68), ring=2),
    dict(id="r7974256", name="Spartan Complex", slug="spartan_complex", door=(4, 0.11), ring="footprint"),
]


def rings_of(b, which):
    """(the outline that holds the door, the building's other solid outlines)"""
    c = b.get("collision") or {}
    polys = c.get("polygons") or []
    if which == "footprint":
        return b["footprint"][0]["outer"], [p for p in polys if len(p) == 4 and small(p)]
    return polys[which], [p for i, p in enumerate(polys) if i != which]


def small(p):
    """A column or pier: wings are part of the footprint already."""
    return max(math.dist(p[0], q) for q in p) < 2.5


def one(slug):
    """The building's Interior, or None when no arrangement fits its footprint. Used by kit/preview.py too."""
    man = read("public/data/manifest.json")
    man = {b["id"]: b for b in (man if isinstance(man, list) else man["buildings"])}
    nav = read("public/data/nav/doors.json")
    nav = nav if isinstance(nav, list) else nav["doors"]
    s = dict(next(s for s in SPECS if s["slug"] == slug))
    number = lambda d: int(d["id"].split(":")[1])
    if len(s["door"]) == 2:
        d = next(d for d in nav if d["id"] == "%s:%d" % (s["id"], s["door"][0]))
        s["door"] = (s["door"][0], d["x"], d["z"], d["bearingDeg"], min(d["width"], 1.9), s["door"][1], 2.12)
    s["ring"], s["also"] = rings_of(man[s["id"]], s.get("ring", 0))
    blocks = [b for t in read("public/data/structures.json")["structures"] if t["building"] == s["id"] for b in t["blocks"]]
    s["also"] = [(b["ring"], b["lo"], b["hi"]) for b in blocks] or [(p, None, None) for p in s["also"]]    # as the game does: blocks replace the outlines
    s["others"] = [(number(d), d["x"], d["z"], d["bearingDeg"], d["width"], s.get("floors", {}).get(number(d), s["door"][5]), 2.1) for d in nav if d["building"] == s["id"] and number(d) != s["door"][0]]
    return simple.make(s)


def main(only):
    for slug in [s["slug"] for s in SPECS]:
        if not only or slug in only:
            B = one(slug)
            print(slug, "does not fit" if B is None else ({z: m.tris() for z, m in B.zones.items()}, B.save()))


if __name__ == "__main__":
    main(sys.argv[1:])
