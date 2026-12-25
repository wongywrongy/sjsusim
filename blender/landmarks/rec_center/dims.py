"""Writes dims.json (levels, walls, doors, glazed fronts: what an interior needs) and override.json (what the lead needs)."""
import json
import math
import os

import params as P
from pool import lower_line

SRC = "written by blender/landmarks/rec_center/build.py; do not edit by hand"
NOTE_BOX = (-51.9, -49.1)           # origin of the plan box in docs/modeling/interior-rec-center.md, in this grid


def outline():
    """Ground floor walls, counter-clockwise in the grid frame, with the entrance recess left open."""
    low = [p[0] for p in lower_line()]
    return ([(-34.6, 33.85), (-34.6, 32.8), (-30.1, 29.7), (-34.45, 25.47), (-35.43, 25.38), (-37.5, 26.2), (-37.5, 23.9), (-36.9, 23.9), (-36.9, 22.57), (-43.95, 20.94), (-44.44, 20.73),
             (-44.44, 20.4), (-50.42, 20.4), (-50.42, -48.78), (-15.4, -48.78), (-15.4, -32.2)] + low
            + [(4.1, -20.4), (43.1, -20.4), (43.1, -19.65), (61.2, -19.65), (61.2, -2.5), (59.55, -2.5), (59.55, 33.85)])


def box(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


OTHERS = [("south pool building (w1078136777)", box(58.5, 96.8, -48.8, -40.7)), ("north pool building (w1078136776)", box(63.8, 96.6, 19.8, 34.2)),
          ("pool wall, south", box(-15.4, 42.75, -48.64, -48.4)), ("pool wall, east", box(96.4, 96.64, -40.7, 19.8)), ("bleacher wall", box(62.15, 62.4, -19.5, 15.3)),
          ("fence between the building and the north pool building", box(59.55, 63.8, 32.95, 33.05)), ("gate of the pool deck", box(42.75, 58.5, -48.55, -48.45))]


def write(folder, frame, reg):
    def world(p):
        x, z = frame.grid_to_game(p[0], p[1])
        return round(x, 3), round(z, 3)

    def r(p, n=3):
        return [round(float(x), n) for x in p]

    def bearing(out):
        x0, z0 = frame.grid_to_game(0, 0)
        x1, z1 = frame.grid_to_game(*out)
        return round(math.degrees(math.atan2(x1 - x0, -(z1 - z0))) % 360, 1)

    doors = []
    for i, d in enumerate(reg.doors):
        a, b = d["a"], d["b"]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        x, z = world(mid)
        out = d["out"]
        doors.append({"id": "%s:%d" % (P.OSM_ID, i + 1), "name": d["id"], "kind": d["kind"], "a": r(a), "b": r(b), "h": round(d["sill"], 3), "height": round(d["head"] - d["sill"], 3),
                      "width": round(math.dist(a, b), 3), "out": r(out, 4), "x": x, "y": round(d["sill"], 3), "z": z, "bearingDeg": bearing(out),
                      "level": "ground" if d["sill"] < 2 else "second", "outside": True, "leadsTo": d["leadsTo"], "source": d["source"],
                      "leaves": [{"object": l["object"], "hinge": r(l["hinge"]), "width": round(l["width"], 3), "height": round(l["height"], 3), "thickness": l["thickness"], "opens": l["opens"]}
                                 for l in d["leaves"]]})
    glazing = [{k: (r(v) if k in ("a", "b") else round(v, 3) if isinstance(v, float) else v) for k, v in g.items()} for g in reg.glass]
    nb = NOTE_BOX
    data = {
        "about": "Shell of the Spartan Recreation and Aquatic Center, " + SRC + ". Fits src/interiors/types.ts: plan points are [u, v] in `frame`, heights are world Y (NAVD88 - 26.33 m), "
                 "out is the unit vector out of the building in the same grid, bearingDeg the compass bearing you face when you walk out (0 north, 90 east).",
        "id": P.OSM_ID, "name": "Spartan Recreation and Aquatic Center",
        "frame": {"x": P.ANCHOR[0], "z": P.ANCHOR[1], "yawDeg": round(math.degrees(P.THETA), 2), "note": "+u runs to campus east (compass 59.3), +v to campus north, the paseo (329.3)"},
        "planBoxOfTheInteriorNote": {"u0": nb[0], "v0": nb[1], "note": "box (U, V) of docs/modeling/interior-rec-center.md = this grid (u, v) minus (u0, v0)"},
        "heights": "world-y",
        "model": {"near": "models/landmarks/rec_center.glb", "far": "models/landmarks/rec_center_lod1.glb", "originY": P.BASE,
                  "note": "GLB height 0 is world height %.2f (baseY of the manifest). Object stub_interior holds stand-in rooms behind the glass: hide it once a real interior exists." % P.BASE},
        "levels": [{"id": "ground", "name": "Ground floor", "h": P.FLOOR, "source": "lidar outside: paving at the doors is 0.05 to 0.2"},
                   {"id": "second", "name": "Second floor and terraces", "h": P.FLOOR2, "source": "lidar on both terraces"}],
        "clearHeights": {"groundFloorSoffitPoolSide": 4.54, "headOfTheUpperGlass": 10.05, "undersideOfTheLowRoof": 10.0, "undersideOfTheHighRoof": 12.4, "undersideOfTheLightBox": 14.6,
                         "source": "glass and soffits from photos; undersides are the lidar roof minus an estimated 0.3 to 0.7 m"},
        "roofs": {"northBar": [12.62, 13.13], "westBar": [12.65, 13.13], "parapet": P.PARAPET, "between": P.ROOF_LOW, "lightBox": [15.0, 15.93], "poolCanopy": 11.1, "entranceCanopy": [11.1, 11.55], "source": "lidar"},
        "walls": {"outer": 0.35, "source": "estimate; the model is a shell seen from outside. Openings are real, with reveals of 0.14 to 0.24; inner faces belong to the interior."},
        "columns": {"grid": None, "note": "Not known. Mullions stand 2.06 m apart on the paseo and 1.83 m on the pool side, so a 6.1 m or 7.3 m bay would fit, but no photograph fixes it."},
        "outline": [r(p) for p in outline()],
        "outlineNote": "ground floor walls outside; the second floor stands 0.7 m further out along the paseo (v 34.55) and up to 1.9 m further out over the pool deck",
        "doors": doors, "glazing": glazing,
        "pools": {"deckY": P.DECK, "object": "water_pool", "recreation": {"waterY": P.WATER_REC, "bedY": P.BED_REC, "source": "water flush with its gutter (photo); depth estimated"},
                  "lap": {"waterY": P.WATER_LAP, "bedY": P.BED_LAP, "source": "water from lidar, 7 ft deep as painted on its edge (photo)"},
                  "note": "structure.json has the deck, the pool beds and the terraces as floors"},
        "entranceRamp": {"from": [-37.6, 0.06], "to": [-35.43, P.FLOOR], "note": "u and height; the recess is level with the floor from there to the doors"},
        "seeThrough": {"object": "glass_bands", "alpha": 0.46, "note": "clear panes, double-sided. The printed panes in the bottom and top row of each band are opaque, single-sided and part of rec_center, "
                       "as are mullions and transoms (outer face only). All outer walls and roofs face out only."},
    }
    with open(os.path.join(folder, "dims.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(_pretty(data))
    polys = [[list(world(p)) for p in outline()]] + [[list(world(p)) for p in q] for _, q in OTHERS]
    ov = {P.OSM_ID: {"baseY": P.BASE, "height": 13.78, "roof": {"shape": "complex"}, "name": "Spartan Recreation and Aquatic Center",
                     "model": {"path": "models/landmarks/rec_center.glb", "lod1Path": "models/landmarks/rec_center_lod1.glb"},
                     "collision": {"type": "polygons", "polygons": polys}},
          "w1078136776": {"skip": True}, "w1078136777": {"skip": True}}
    with open(os.path.join(folder, "override.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(_pretty(ov, 3))
    print("[dims] %d doors, %d glazed fronts, %d collision outlines (%s)" % (len(doors), len(glazing), len(polys), "building, " + ", ".join(n for n, _ in OTHERS)))


def _pretty(d, depth=2):
    """JSON with one line per small thing, so a diff stays readable."""
    def go(x, level):
        s = json.dumps(x, ensure_ascii=False)
        if level >= depth or len(s) < 110 or not isinstance(x, (dict, list)):
            return s
        pad = "  " * (level + 1)
        if isinstance(x, dict):
            return "{\n" + ",\n".join(pad + json.dumps(k) + ": " + go(v, level + 1) for k, v in x.items()) + "\n" + "  " * level + "}"
        return "[\n" + ",\n".join(pad + go(v, level + 1) for v in x) + "\n" + "  " * level + "]"
    return go(d, 0) + "\n"
