"""override.json: the manifest lines for the lead (model, base height, collision outlines).
dims.json: doors, floors and openings for the nav and interior tracks. Both are written by build.py."""
import json
import math
import os

import params as P
import pavilion

BUILDING = P.MANIFEST_ID


def game(u, v):
    c, s = math.cos(math.radians(P.THETA)), math.sin(math.radians(P.THETA))
    return P.ANCHOR[0] + u * c - v * s, P.ANCHOR[1] - (u * s + v * c)


def bearing(du, dv):
    """Compass bearing (0 north, 90 east) of a grid direction."""
    a = math.radians(P.THETA)
    e, n = du * math.cos(a) - dv * math.sin(a), du * math.sin(a) + dv * math.cos(a)
    return round(math.degrees(math.atan2(e, n)) % 360, 1)


def mirror(ring):
    """The same shape at the east end, running the same way round."""
    return [(2 * P.MIRROR_U - u, v) for u, v in ring][::-1]


def outline():
    """Where a person can't walk, at ground level, counter-clockwise from above (grid u, v). The walls themselves: the
    strip under the fascia and the collectors, the ground under the corner caps and the entrance recess stay open."""
    W, E, A = P.WW, P.EW, P.PAV
    SW, SE, NW, NE = P.SW, P.SE, P.NW, P.NE
    ch = P.CHAMFER
    front, wall = A["pier_v"][0], P.S1["wall_v"]
    r0, r1 = A["recess"]
    return [
        (W["u0"], W["v0"] + ch), (W["u0"] + ch, W["v0"]), (SW["u0"], W["v0"]), (SW["u0"], SW["v0"] + ch), (SW["u0"] + ch, SW["v0"]),
        (A["u0"], SW["v0"]), (A["u0"], front), (r0, front), (r0, A["recess_v"]), (r1, A["recess_v"]), (r1, front), (A["u1"], front), (A["u1"], wall),
        (SE["u0"], wall), (SE["u0"], SE["v0"]), (SE["u1"] - ch, SE["v0"]), (SE["u1"], SE["v0"] + ch), (SE["u1"], E["v0"]),
        (E["u0"] - ch, E["v0"]), (E["u0"], E["v0"] + ch), (E["u0"], E["v1"] - ch), (E["u0"] - ch, E["v1"]), (NE["u1"], E["v1"]),
        (NE["u1"], NE["v1"] - ch), (NE["u1"] - ch, NE["v1"]), (NE["u0"], NE["v1"]), (NE["u0"], P.N_FACE_V),
        (NW["u1"], P.N_FACE_V), (NW["u1"], NW["v1"]), (NW["u0"] + ch, NW["v1"]), (NW["u0"], NW["v1"] - ch), (NW["u0"], W["v1"]),
        (W["u0"] + ch, W["v1"]), (W["u0"], W["v1"] - ch)]


def stair_low():
    """The part of a stair too low to walk under: the turned landing (1.6 m clear) and the lower flight. The upper
    flight and landing leave 2.3 m or more, so the ground below them stays open. Runs into the tower on purpose."""
    return [(-38.42, -18.30), (-38.42, -20.95), (-36.25, -23.06), (-31.40, -23.06), (-31.40, -20.40), (-34.60, -20.40), (-35.60, -18.30)]


def post():
    return [(-38.43, -15.63), (-38.23, -15.63), (-38.23, -15.43), (-38.43, -15.43)]


def polygons():
    rings = [outline(), stair_low(), mirror(stair_low()), post(), mirror(post())]
    return [[[round(c, 3) + 0.0 for c in game(u, v)] for u, v in r] for r in rings]


def override():
    return {BUILDING: {
        "baseY": P.BASE_Y,
        "model": {"path": "models/landmarks/%s.glb" % P.NAME, "lod1Path": "models/landmarks/%s_lod1.glb" % P.NAME},
        "collision": {"type": "polygons", "polygons": polygons()}}}


def doors():
    """[{...}] for every door. x, z is the middle of the doorway; bearing is the way you face walking out."""
    D, S, W = pavilion.doors_main(), P.S1["door"], P.WING_DOOR
    out = bearing(0, -1)
    wu = W["u"]
    rows = [
        ("main", (D["a"] + D["b"]) / 2, D["v"], D["b"] - D["a"], P.BASE_Y, D["top"], ["door_main_west", "door_main_east"], "photo", True, "level with the plaza, no steps"),
        ("service", (S[0] + S[1]) / 2, P.S1["wall_v"], S[1] - S[0], P.BASE_Y, S[2], ["door_service_west", "door_service_east"], "photo", False,
         "seen in the 1984 photo only"),
        ("upper-west", (wu[0] + wu[1]) / 2, P.WW["v0"], wu[1] - wu[0], P.STAIR["landing"][4], W["h"][1], ["door_upper_west"], "photo", False,
         "second floor, at the head of the outside stair"),
        ("upper-east", 2 * P.MIRROR_U - (wu[0] + wu[1]) / 2, P.EW["v0"], wu[1] - wu[0], P.STAIR["landing"][4], W["h"][1], ["door_upper_east"], "guess", False,
         "mirror of the west one; the stair itself is in the lidar")]
    res = []
    for i, (name, u, v, w, h0, h1, nodes, src, main, note) in enumerate(rows, 1):
        x, z = game(u, v)
        res.append({"id": "%s:%d" % (BUILDING, i), "name": name, "x": round(x, 2), "z": round(z, 2), "u": round(u, 3), "v": round(v, 3), "bearingDeg": out,
                    "width": round(w, 2), "floorY": round(h0, 2), "topY": round(h1, 2), "main": main, "nodes": nodes, "source": src, "note": note})
    return res


def dims():
    A = P.PAV
    return {
        "about": "Written by blender/landmarks/clark_hall/build.py. Plan points are [u, v] in `frame`, heights are world Y, bearings are the compass "
                 "degrees you face when you walk out. Anything tagged guess was not visible in any reference.",
        "id": BUILDING, "name": "Robert D. Clark Hall",
        "frame": {"x": P.ANCHOR[0], "z": P.ANCHOR[1], "uAxisBearingDeg": bearing(1, 0), "vAxisBearingDeg": bearing(0, 1)},
        "model": {"baseY": P.BASE_Y, "note": "model y = world Y - baseY"},
        "levels": [{"id": str(i + 1), "h": h, "source": "photo and lidar" if i else "terrain at the entrance"} for i, h in enumerate([P.BASE_Y] + P.FLOORS[1:])],
        "storeyHeight": P.LIFT, "columns": {"u": [round(c, 3) for c in P.COLS], "width": P.COL_W, "source": "photo"},
        "outline": [[round(u, 3), round(v, 3)] for u, v in outline()],
        "entrance": {"recess": {"u": list(A["recess"]), "v": [A["glass_v"], A["recess_v"]]}, "ceilingY": A["fascia"][0], "glassV": A["glass_v"],
                     "note": "the GLB has a shallow stage-set lobby behind the glass, back wall at v -17.2; hide it when a real interior exists"},
        "doors": doors()}


def write(folder):
    def dump(name, data):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(compact(data) + "\n")
    dump("override.json", override())
    dump("dims.json", dims())
    n = polygons()
    print("[build] override.json: baseY %.2f, %d collision outlines (%s points); dims.json: %d doors" % (P.BASE_Y, len(n), "+".join(str(len(r)) for r in n), len(doors())))
    for d in doors():
        print("    door %-10s x %.2f z %.2f floor %.2f faces %.1f deg, %.2f m wide [%s]" % (d["name"], d["x"], d["z"], d["floorY"], d["bearingDeg"], d["width"], d["source"]))


def compact(o, ind=0):
    """JSON with short lists kept on one line."""
    flat = json.dumps(o, ensure_ascii=False)
    if len(flat) + ind < 150 or not isinstance(o, (dict, list)):
        return flat
    pad = " " * (ind + 2)
    if isinstance(o, dict):
        return "{\n" + ",\n".join(pad + json.dumps(k) + ": " + compact(v, ind + 2) for k, v in o.items()) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + compact(v, ind + 2) for v in o) + "\n" + " " * ind + "]"
