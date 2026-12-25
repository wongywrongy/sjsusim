"""dims.json: what an interior needs to fit behind these walls. override.json: the manifest lines for the lead.

Both follow the interior contract in src/interiors/types.ts: plan positions are [u, v] in the building's own grid
(`frame`), heights are world Y, directions out of a door are compass bearings (0 north, 90 east). Everything comes from
params.py and from the doors and glazed fronts the exterior builders registered while they built the mesh."""
import json
import math
import os

import exterior
import params as P
from kit import WF

BID = "w%d" % P.OSM_ID


def r3(x):
    return round(float(x) + 0.0, 3)


def rr(p):
    return [r3(x) for x in p]


def bearing(frame, n):
    """Compass bearing of a direction given in the (u, v) grid."""
    e = n[0] * frame.c - n[1] * frame.s
    no = n[0] * frame.s + n[1] * frame.c
    return round(math.degrees(math.atan2(e, no)) % 360.0, 1)


def world(frame, p):
    x, z = frame.grid_to_game(p[0], p[1])
    return [r3(x), r3(z)]


def split(a, b, mid):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) if mid is None else mid


# ------------------------------------------------------------------------------------------------ outlines
def ground_ring():
    """Outer wall line at the ground: what is indoors. The arcade, the portico and the canopies stay outside."""
    ab, e, n = P.ab, P.ARCADE, P.NOTCH
    nb, ne = WF(P.NB1, P.NB2), WF(P.N1, P.R0)
    L = nb.L
    return ([ab(P.OPEN_4[1], e), ab(P.OPEN_4[1], 0), P.E2, P.W0, P.BS0, P.BST, P.LB, P.LB2, P.S0, P.S1, P.CAMPUS_CORNER, P.CAMPUS_DOORS[0]]
            + P.STORE_GLASS + [ne.P(P.NE_GLASS_END, 0)[:2], P.R0, P.R1, P.R2, P.R3] + bump_ne() + [P.NB1,
               nb.P(L - P.OPEN_NB[1], 0)[:2], nb.P(L - P.OPEN_NB[1], 0, -e)[:2], nb.P(L - P.OPEN_NB[0], 0, -e)[:2], nb.P(L - P.OPEN_NB[0], 0)[:2],
               P.NB2, P.NW1, P.E1, ab(0, P.OPEN_SF[1]), ab(e, P.OPEN_SF[1]), ab(e, n), ab(n, n), ab(n, e)])


def bump_ne():
    """Where the slab's kinked bump stands in front of the San Fernando block: its tip, then back onto the block's face."""
    nb = WF(P.NB0, P.NB1)
    return [P.BN1, nb.P((P.BN1[0] - P.NB0[0]) / nb.d[0], 0)[:2]]


def corner_pier():
    return [P.ab(0, 0), P.ab(P.OPEN_4[0], 0), P.ab(P.OPEN_4[0], P.OPEN_SF[0]), P.ab(0, P.OPEN_SF[0])]


def campus_pier():
    se, ne = WF(P.N0, P.N1), WF(P.N1, P.R0)
    a, b = se.P(P.PIER_SE, 0)[:2], ne.P(P.PIER_NE, 0)[:2]
    return [a, P.N1, b, (a[0] + b[0] - P.N1[0], a[1] + b[1] - P.N1[1])]


def solids():
    """Collision outlines in (u, v). The gaps between them can be walked: city arcade, San Fernando arcade, campus portico."""
    ab, h = P.ab, P.CHEEK_W / 2
    at = lambda f, x, y: (f[0][0] + f[2][0] * x + f[1][0] * y, f[0][1] + f[2][1] * x + f[1][1] * y)
    se, k = WF(P.S0, P.S1), P.BLOCK
    out = {"building": ground_ring(), "corner_pier": corner_pier(), "campus_pier": campus_pier(),
           "stone_wall": [se.P(s, 0, o)[:2] for s, o in ((k["s"][0], 0.0), (k["s"][0], k["out"] + 0.1), (k["s"][1], k["out"] + 0.1), (k["s"][1], 0.0))],
           "campus_skylight": exterior.skylight_rail() + [P.SKYLIGHT[2], P.CAMPUS_CORNER],
           "city_skylight": [ab(exterior.CITY_RAIL, exterior.CITY_RAIL), ab(P.NOTCH, exterior.CITY_RAIL), ab(P.NOTCH, P.NOTCH), ab(exterior.CITY_RAIL, P.NOTCH)],
           "glass_side_panel_1": strip(ab(P.NOTCH + 0.02, P.ARCADE), ab(P.NOTCH + 0.02, P.ARCADE - P.LEDGE_OUT + 0.02), 0.04),
           "glass_side_panel_2": strip(ab(P.ARCADE, P.NOTCH + 0.02), ab(P.ARCADE - P.LEDGE_OUT + 0.02, P.NOTCH + 0.02), 0.04),
           "cafe_terrace_wall_1": strip(P.PATIO[0], P.PATIO[1]), "cafe_terrace_wall_2": strip(P.PATIO[1], P.PATIO[2])}
    x0, x1 = P.CHEEK_PROFILE[0][0], P.CHEEK_PROFILE[1][0]
    for i, f in enumerate(exterior.cheek_frames()):
        out["step_wall_%d" % (i + 1)] = [at(f, x, y) for x, y in ((x0, -h), (x1, -h), (x1, h), (x0, h))]
        if i in P.CUBES:
            x, y, size, _ = P.CUBE
            r = size / 2
            out["stone_cube_%d" % (i + 1)] = [at(f, x + dx * r, y + dy * r) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i, (p, q) in enumerate(exterior.ramp_rails()):
        out["ramp_rail_%d" % (i + 1)] = strip(p, q, 0.05)
    for i, (p, q) in enumerate(exterior.stair_rails()):
        out["stair_rail_%d" % (i + 1)] = strip(p, q, 0.05)
    return {n: r if area(r) > 0 else r[::-1] for n, r in out.items()}


def strip(p, q, t=0.12):
    w = WF(p, q)
    return [w.P(0, 0, -t)[:2], w.P(0, 0, t)[:2], w.P(w.L, 0, t)[:2], w.P(w.L, 0, -t)[:2]]


def surfaces():
    """Raised ground outside the walls as SurfaceData: a flat height, or a slope between two plan points along its fall line."""
    import numpy as np
    feel, out = "stone", []
    for name, ring, riser in P.outdoor_floors():
        A = np.array([(u, v, 1.0) for u, v, _ in ring])
        z = np.array([p[2] for p in ring])
        (gu, gv, c), *_ = np.linalg.lstsq(A, z, rcond=None)
        g = math.hypot(gu, gv)
        e = {"id": "%s:out:%s" % (BID, name.replace(", ", "-").replace(" ", "-").lower()), "ring": [rr(p[:2]) for p in ring]}
        if g < 2e-4:
            e["h"] = r3(z.mean())
        else:
            i = int(z.argmin())
            lo, hi = float(z.min()), float(z.max())
            p0, k = ring[i][:2], (hi - lo) / (g * g)
            h0 = gu * p0[0] + gv * p0[1] + c
            e["slope"] = [r3(p0[0]), r3(p0[1]), r3(h0), r3(p0[0] + gu * k), r3(p0[1] + gv * k), r3(h0 + hi - lo)]
        if riser:
            e["riser"] = riser
        e["feel"] = feel
        e["fitError"] = r3(float(abs(A @ np.array([gu, gv, c]) - z).max()))
        out.append(e)
    return out


def area(r):
    return 0.5 * sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


# ------------------------------------------------------------------------------------------------ doors and glass
def door_table(c, frame, ter):
    """One entry per doorway (leaves of a pair or a sliding set go together), numbered from the campus side."""
    groups = {}
    for d in c.doors:
        key = (d["entrance"], d["object"][:-1] if d["object"][-2:-1].isdigit() or d["object"].endswith(("_L", "_R")) else d["object"])
        groups.setdefault(key, []).append(d)
    out = []
    for i, ((ent, _), ds) in enumerate(groups.items(), 1):
        wf, o = ds[0]["wf"], ds[0]["out"]
        s0, s1 = min(d["s0"] for d in ds), max(d["s1"] for d in ds)
        z0, z1 = ds[0]["z0"], ds[0]["z1"]
        a, b, mid = wf.P(s0, 0, o)[:2], wf.P(s1, 0, o)[:2], wf.P((s0 + s1) / 2, 0, o)[:2]
        x, z = world(frame, mid)
        at = wf.P((s0 + s1) / 2, 0, 1.0)[:2]
        outside = P.podium_z(*at) if ent.startswith("city") else P.PATIO_Z if ent.startswith("cafe") else ter.uv(*at)
        out.append({"id": "%s:%d" % (BID, i), "name": ent, "kind": ds[0]["kind"], "a": rr(a), "b": rr(b), "h": r3(z0), "height": r3(z1 - z0),
                    "width": r3(s1 - s0), "out": rr(wf.n), "x": x, "y": r3(z0), "z": z, "bearingDeg": bearing(frame, wf.n), "outside": True, "level": "1",
                    "groundOutside": r3(outside), "source": SOURCES.get(ent, "guess"),
                    "leaves": [{"object": d["object"], "from": rr(wf.P(d["s0"], 0, o)[:2]), "to": rr(wf.P(d["s1"], 0, o)[:2]),
                                ("slidesToward" if d["kind"] == "slide" else "hinge"): rr(wf.P(d["s0"] if d["hinge"] == "left" else d["s1"], 0, o)[:2]),
                                "width": r3(d["s1"] - d["s0"]), "thickness": 0.05} for d in ds]})
    return out


SOURCES = {"campus entrance": "photo (two views)", "campus side door": "photo", "city entrance, San Fernando Street": "photo",
           "city entrance, 4th Street": "guess: the San Fernando side mirrored, 0.3 m from the OSM door node", "cafe door": "guess"}


def front_table(c, frame, kinds):
    out = []
    for f in c.fronts:
        if f["kind"] not in kinds:
            continue
        w = math.dist(f["a"], f["b"])
        mid = split(f["a"], f["b"], None)
        x, z = world(frame, mid)
        e = {"kind": f["kind"], "name": f["name"], "a": rr(f["a"]), "b": rr(f["b"]), "h": r3(f["z0"]), "height": r3(f["z1"] - f["z0"]), "width": r3(w),
             "x": x, "z": z, "bearingDeg": bearing(frame, f["out"]), "object": f["object"] or "king_library_glass"}
        if f["floor"]:
            e["floor"] = str(f["floor"])
        out.append(e)
    return out


def write(folder, c, frame, b, can, ter, base):
    F = P.FLOOR
    rings = {"1": ground_ring()}
    corner = [P.K, P.E2, P.W0, P.BS0, P.BST, P.LB, P.LB2, P.S0, P.S1, (P.BOX_U, P.INNER_S), (P.BOX_U, P.INNER_N), P.N0, P.N1, P.R0, P.R1, P.R2, P.R3] + bump_ne() + [
              P.NB1, P.NB2, P.NW1, P.E1]
    for k in "234":
        rings[k] = corner
    face = WF(P.SAIL_A, P.SAIL_B).shifted(P.SAIL_OUT)
    up = [P.SW_NW_TOP, P.W0, P.BS0, P.BST, P.BS1, P.S0, P.S1, (P.BRIDGE_U1, P.INNER_S), (P.BRIDGE_U1, P.INNER_N), P.N0, P.N1, P.R0, P.R1, P.R2, P.R3,
          P.BN1, P.BN2, P.NW1, P.NW0, face.p0, face.p1]
    for k in "5678":
        rings[k] = up
    u0, z0, u1, z1 = P.ATRIUM_SLOPE
    vo = [(u0, P.INNER_S), (P.BRIDGE_U0, P.INNER_S), (P.BRIDGE_U0, P.INNER_N), (u0, P.INNER_N)]
    a, bb, d = P.SAIL_PLANE
    names = {1: "Ground floor"}
    doc = {
        "about": "Written by blender/landmarks/king_library/build.py. Fits src/interiors/types.ts: plan points are [u, v] in `frame`, heights are world Y (local-y), bearings are compass degrees you face when you walk out. Anything tagged guess was not visible in any reference.",
        "id": BID, "name": "Dr. Martin Luther King, Jr. Library",
        "frame": {"x": r3(b["anchor"][0]), "z": r3(b["anchor"][1]), "yawDeg": round(math.degrees(P.THETA), 3)},
        "heights": "local-y",
        "model": {"baseY": r3(base), "note": "model z = world Y - baseY", "files": ["models/landmarks/king_library.glb", "models/landmarks/king_library_canopy.glb"]},
        "levels": [{"id": str(k), "name": names.get(k, "Floor %d" % k), "h": F[k]} for k in F],
        "lowerLevel": {"h": P.LOWER_LEVEL, "source": "guess", "note": "a basement exists; its height is not known"},
        "storeyHeight": 4.40, "floorThickness": P.SLAB_THICK, "floorThicknessSource": "guess (slab plus ceiling void)",
        "roof": {"tallSlabs": P.ROOF, "tallParapet": P.PARAPET, "streetBlocks": P.LOW_ROOF, "streetParapet": P.LOW_PARAPET,
                 "sail": {"plane": [a, bb, d], "note": "world Y of the sloped roof = a*u + b*v + c", "low": r3(bb * P.SAIL_V0 + d), "high": r3(bb * P.SAIL_V1 + d)}},
        "walls": {"outerFace": "the outline rings below are the outer wall faces", "thickness": 0.45, "thicknessSource": "guess: the clerestory glass sits 0.45 behind the face",
                  "parapetThickness": P.PARAPET_T,
                  "glassBehindFace": {"slot window, lower strip": 0.07, "slot window, clerestory": 0.45, "floor 4 ribbon": 0.03, "punched window": 0.24, "curtain wall": 0.0},
                  "innerFaces": "none: the exterior GLB is a shell seen from outside; bring your own inner wall faces"},
        "windowBands": {"above each floor": {"lowSill": P.DEEP, "sill": P.SHALLOW, "band": [P.BAND0, P.BAND1], "head": P.HEAD}, "floor 4": [P.RIBBON0, P.RIBBON1],
                        "street blocks": {"sill": P.PUNCH_SILL, "bar": [P.PUNCH_BAR0, P.PUNCH_BAR1], "head": P.PUNCH_HEAD}},
        "outline": {"1": [rr(p) for p in rings["1"]]},
        "outlines": {k: [rr(p) for p in v] for k, v in rings.items()},
        "outlineWorld": [world(frame, p) for p in rings["1"]],
        "volumes": [
            {"name": "4th Street slab", "alsoCalled": "west and south-west slab", "ring": [rr(p) for p in P.TALL_SW], "levels": [1, 8], "roof": P.ROOF},
            {"name": "San Fernando slab", "alsoCalled": "north-east and east slab", "ring": [rr(p) for p in P.TALL_NE], "levels": [1, 8], "roof": P.ROOF},
            {"name": "corner block", "ring": [rr(p) for p in P.CORNER_BLOCK], "levels": [1, 4], "roof": P.LOW_ROOF},
            {"name": "San Fernando block", "ring": [rr(p) for p in P.SF_BLOCK], "levels": [1, 4], "roof": P.LOW_ROOF},
            {"name": "4th Street block", "ring": [rr(p) for p in P.SOUTH_BLOCK], "levels": [1, 4], "roof": P.LOW_ROOF},
            {"name": "campus glass box", "ring": [[P.BRIDGE_U1, P.INNER_S], [P.BOX_U, P.INNER_S], [P.BOX_U, P.INNER_N], [P.BRIDGE_U1, P.INNER_N]], "levels": [1, 4], "roof": P.LOW_ROOF},
            {"name": "bridge", "ring": [[P.BRIDGE_U0, P.INNER_S], [P.BRIDGE_U1, P.INNER_S], [P.BRIDGE_U1, P.INNER_N], [P.BRIDGE_U0, P.INNER_N]], "levels": [1, 8], "roof": P.ROOF},
            {"name": "sail room", "alsoCalled": "north slab, reading-room roof", "ring": [rr(face.p0), rr(face.p1), [P.SAIL_U1, P.SAIL_V0], [P.SAIL_U1, P.SAIL_V1]], "levels": [5, 8], "roof": "roof.sail"}],
        "openings": {
            "atrium": {"ring": [[u0, P.INNER_S], [P.ATRIUM_MID[1], P.INNER_S], [P.ATRIUM_MID[1], P.INNER_N], [u0, P.INNER_N]], "lightCourt": [rr(p) for p in vo], "from": F[1], "to": P.ATRIUM_MID[2],
                       "floorsCut": ["2", "3", "4", "5"], "source": "lidar (glass roofs) and the atrium photo; the exact floor edges are a guess",
                       "roof": [{"u": [P.ATRIUM_SLOPE[0], P.ATRIUM_SLOPE[2]], "from": P.ATRIUM_SLOPE[1], "to": P.ATRIUM_SLOPE[3], "what": "sloped skylight"},
                                {"u": [P.ATRIUM_MID[0], P.ATRIUM_MID[1]], "at": P.ATRIUM_MID[2], "what": "flat skylight"},
                                {"u": [P.ATRIUM_LOW[0], P.ATRIUM_LOW[1]], "at": P.ATRIUM_LOW[2], "what": "low roof next to the bridge"}],
                       "note": "between the slabs, about 8 m wide; the slabs' inner walls stand at v = %.2f and %.2f" % (P.INNER_S, P.INNER_N)},
            "sailRoom": {"note": "eighth-floor reading room under the sloped roof; clear glass along its high (north-east) side", "level": "8", "source": "docs/modeling/interior-king-library.md, lidar"},
            "campusLobby": {"ring": [rr(p) for p in ((P.BOX_U, P.INNER_S), P.CAMPUS_CORNER, P.CAMPUS_DOORS[0], P.CAMPUS_DOORS[1])], "source": "photo",
                            "roof": {"plane": list(P.PYRAMID_PLANE), "note": "world Y of the glass pyramid = a*u + b*v + c"},
                            "note": "entrance hall between the doors and the glass box (u = %.2f), open up to the glass pyramid" % P.BOX_U},
            "cityLobby": {"height": r3(P.SOFFIT - F[1]), "note": "two storeys high behind the glass at the street corner", "source": "photo"},
            "stairs": [],
            "escalators": [{"zone": [[P.ATRIUM_FLAT_U, 0.3], [P.ATRIUM_MID[1], 0.3], [P.ATRIUM_MID[1], P.INNER_N], [P.ATRIUM_FLAT_U, P.INNER_N]], "from": "1", "to": "5",
                            "note": "stacked scissor-fashion in pairs along the atrium's north-east side, one flight per storey, at least four flights; where each flight starts is not known",
                            "source": "atrium photo, by way of docs/modeling/interior-king-library.md; the 2.6 m width of the zone is a guess"}],
            "unknown": "stairs and lifts cannot be seen from outside, so none are placed; the two lower boxes in `roofBoxes` are likely lift machine rooms",
            "roofBoxes": [{"ring": [[x[0], x[1]], [x[2], x[1]], [x[2], x[3]], [x[0], x[3]]], "top": x[4], "kind": kind}
                          for kind, rows in (("penthouse", P.PENTHOUSES), ("lift room (likely)", P.LIFT_ROOMS)) for x in rows]},
        "doors": door_table(c, frame, ter),
        "glazedFronts": front_table(c, frame, ("entrance", "storefront", "curtain wall", "skylight")),
        "windows": front_table(c, frame, ("slot window", "ribbon window", "punched window", "small window", "slender window")),
        "surfaces": surfaces(),
        "surfacesNote": "raised ground outside the walls that this model draws and the terrain does not carry: city podium, arcades, ramps, steps, cafe terrace. Same shape as SurfaceData; heights are world Y.",
        "walkable": {"note": "covered ground outside the doors, open to walk", "cityArcade": {"depth": P.ARCADE, "clear": r3(P.SOFFIT - P.PODIUM_GLASS_Z)},
                     "campusPortico": {"clear": r3(P.PORTICO_SOFFIT - P.CAMPUS_FLOOR)}, "campusCanopy": {"clear": r3(P.CANOPY_LOW - P.CAMPUS_FLOOR), "ceiling": P.CANOPY_SOFFIT}},
        "hideExterior": ["interior_hint", "door_", "glass_entry_"],
    }
    with open(os.path.join(folder, "dims.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(pretty(doc) + "\n")
    polys = [[world(frame, p) for p in r] for r in solids().values()]
    over = {BID: {"levels": 8, "height": r3(P.PARAPET - base), "model": {"path": "models/landmarks/king_library.glb", "lod1Path": "models/landmarks/king_library_lod1.glb"},
                  "collision": {"type": "polygons", "polygons": polys}},
            P.CANOPY_ID: {"model": {"path": "models/landmarks/king_library_canopy.glb", "lod1Path": "models/landmarks/king_library_canopy_lod1.glb"}}}
    with open(os.path.join(folder, "override.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(pretty(over) + "\n")
    print("[king] dims.json: %d doors, %d glazed fronts, %d windows; override.json: %d collision outlines"
          % (len(doc["doors"]), len(doc["glazedFronts"]), len(doc["windows"]), len(polys)))


def pretty(x, ind=0):
    """JSON with short lists and flat objects on one line."""
    pad = " " * ind
    flat = json.dumps(x, ensure_ascii=False)
    if len(flat) + ind < 150:
        return flat
    if isinstance(x, dict):
        return "{\n" + ",\n".join("%s  %s: %s" % (pad, json.dumps(k, ensure_ascii=False), pretty(v, ind + 2)) for k, v in x.items()) + "\n" + pad + "}"
    if isinstance(x, list):
        return "[\n" + ",\n".join(pad + "  " + pretty(v, ind + 2) for v in x) + "\n" + pad + "]"
    return flat
