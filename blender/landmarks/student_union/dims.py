"""Writes dims.json: the numbers the interior model builds against. Everything comes from params.py and the zones."""
import json
import math

import params as P

R = 3


def rd(x):
    if isinstance(x, (list, tuple)):
        return [rd(v) for v in x]
    if isinstance(x, dict):
        return {k: rd(v) for k, v in x.items()}
    return round(float(x), R) if isinstance(x, float) else x


def data(fr, m):
    import zone_west as W
    import zone_link as L
    import zone_centre as C
    import zone_east as E
    import outline

    glass_w, marks = W.glass_path()
    units = {}
    for lf in m.leaves:
        units.setdefault(lf["unit"], []).append(lf)

    def world(p):
        x, z = fr.grid_to_game(p[0], p[1])
        return [x, p[2], z]

    xz = lambda u, v: [world((u, v, 0.0))[i] for i in (0, 2)]

    def patch(p):
        q = {"name": p["name"], "why": p["why"], "ringWorld": [xz(*c) for c in p["ring"]]}
        if "y" in p:
            return dict(q, y=p["y"])
        s = p["slope"]
        return dict(q, slopeWorld=xz(*s[:2]) + [s[2]] + xz(*s[3:5]) + [s[5]])

    doors = {}
    for name, leaves in sorted(units.items()):
        kind = leaves[0]["kind"]
        d, w = leaves[0]["along"], leaves[0]["width"]
        # clear opening: from the first leaf's left edge to the last leaf's right edge
        ends = []
        for lf in leaves:
            p = lf["pivot"]
            a, b = {"left": (0.0, w), "right": (-w, 0.0), None: (-w / 2, w / 2)}[lf["hinge"]]
            ends += [(p[0] + d[0] * a, p[1] + d[1] * a), (p[0] + d[0] * b, p[1] + d[1] * b)]
        key = lambda p: p[0] * d[0] + p[1] * d[1]
        a, b = min(ends, key=key), max(ends, key=key)
        mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, leaves[0]["pivot"][2]]
        meta = DOOR_META.get(name, ("", "E"))
        doors[name] = dict(leadsTo=meta[0], source=meta[1], kind=kind, sill=leaves[0]["pivot"][2],
                           clearWidth=math.hypot(b[0] - a[0], b[1] - a[1]), clearHeight=leaves[0]["height"],
                           centreGrid=mid, centreWorld=world(mid), outwardGrid=leaves[0]["outward"],
                           leaves=[{k: v for k, v in lf.items() if k not in ("unit", "kind", "along", "outward")} for lf in leaves])

    return {
        "about": "Diaz Compean Student Union w25774831, exterior model. Written by build.py; do not edit by hand.",
        "sources": {"L": "lidar, 0.05 to 0.15 m", "P": "photo through a solved camera, 0.1 to 0.3 m", "F": "public floor plan, about 1 m",
                    "O": "OpenStreetMap outline", "E": "estimate"},
        "frame": {
            "grid": "u along the building (grid east), v 90 degrees counter-clockwise (grid north), z = WORLD height in metres",
            "datum": "z = 0 is world Y 0 (26.33 m NAVD88). The GLB is authored at that level, so GLB-local y = world Y when the manifest entry has baseY 0.0. The paving around the building lies between -0.95 (west) and +0.40 (junction terrace).",
            "anchorWorldXZ": [fr.ax, fr.az],
            "rotationDeg": P.THETA_DEG,
            "gridToWorld": "x = ax + u*cos(r) - v*sin(r); z = az - (u*sin(r) + v*cos(r)); y = z_grid",
            "gridToBlender": "X = u*cos(r) - v*sin(r); Y = u*sin(r) + v*cos(r); Z = z_grid",
        },
        "levels": {
            "lower": {"z": P.Z_LOWER, "source": "L", "extent": "centre block and east wing, u 4 to 93"},
            "ground": {"z": P.Z_GROUND, "source": "L/P", "extent": "glass link, centre block; east lobby 0.40"},
            "groundWestDoors": {"z": P.Z_WEST_DOOR, "source": "L", "note": "paving outside the west doors; the floor inside must meet it"},
            "groundTerraceDoors": {"z": P.Z_TERRACE_DOOR, "source": "L", "note": "paving outside the dining terrace doors. The change of level between here and the link (0.8 m) is inside and was not seen: ramp or steps are your choice."},
            "eastLobby": {"z": P.E_LOBBY_Z, "source": "L"},
            "upper": {"z": P.Z_UPPER, "source": "L", "note": "from the outside terraces at 4.65 to 4.75"},
            "roofWest": {"z": P.W_ROOF_Z, "source": "L"}, "roofLink": {"z": P.L_ROOF_Z, "source": "L"},
            "roofCentre": {"z": P.C_ROOF_Z, "source": "L"}, "roofCentreHigh": {"z": P.C_RING_TOP, "source": "L", "note": "rooms under u 1.2 to 26.2, v -11.7 to 17.8"},
            "roofBallroom": {"zSouth": P.B_Z[0], "zNorth": P.B_Z[1], "source": "L", "note": "one plane rising north, v %.1f to %.1f" % P.B_V},
            "roofEast": {"z": P.E_ROOF_Z, "source": "L"},
        },
        "thickness": {"wallNew": P.WALL_T_NEW, "wall1969": P.WALL_T_OLD, "curtainWallFrame": P.GLASS_T, "upperFloorSlab": P.SLAB_T, "source": "E"},
        "columns1969": {"bay": P.C_GRID, "u": [P.col_u(k) for k in range(7)], "v": [P.col_v(k) for k in range(7)], "source": "L",
                        "note": "piers stand on the outer lines; inner columns follow the same 32 ft grid (inside not verified)"},
        "skylights": {
            "atrium": {"u": P.A_TEETH_U, "teethV": P.A_TEETH_V, "outlineGrid": [[P.A_TEETH_U[0], P.A_TEETH_V[0][0]], [P.A_TEETH_U[1], P.A_TEETH_V[0][0]],
                       [P.A_TEETH_U[1], P.A_TEETH_V[-1][1]], [P.A_TEETH_U[0], P.A_TEETH_V[-1][1]]], "zSouthLow": P.A_TEETH_Z[0], "zNorthHigh": P.A_TEETH_Z[1],
                       "curb": P.C_ROOF_Z, "glass": "vertical north face of every tooth", "source": "L"},
            "link": {"u": P.L_TEETH_U, "teethV": P.L_TEETH, "zSouthLow": P.L_LIP_Z, "zNorthHigh": P.L_TEETH_Z, "curb": P.L_ROOF_Z,
                     "glass": "vertical north face of every tooth", "source": "L"},
            "note": "The roofs are open under every tooth. The covers under them belong to SU_InteriorShell, so they go when the interior is loaded.",
        },
        "ballroom": {"u": P.B_U, "v": P.B_V, "clerestorySouthZ": [9.6, 12.45], "clerestoryNorthZ": [9.4, 16.0], "source": "L"},
        "glazing": {
            "westCurve": {"centreGrid": [P.W_CU, P.W_CV], "radius": P.W_R_GLASS, "uRange": [P.W_GLASS_U, W.GLASS_END], "z": ["paving", P.W_FASCIA_BOTTOM],
                          "module": 1.5, "source": "P", "error": 0.4, "note": "building side is the larger radius; points are the mullion lines",
                          "pointsGrid": glass_w},
            "westFace": {"u": P.W_GLASS_U, "v": [P.arc_w(P.W_GLASS_U, P.W_R_GLASS), P.W_CWALL_V], "source": "P", "error": 0.4},
            "linkSouth": {"v": P.L_SOUTH_V, "u": P.L_SOUTH_U, "z": [P.Z_GROUND, P.L_ROOF_Z], "module": P.L_MULL, "transoms": P.L_TRANSOMS, "source": "L/P"},
            "linkNorth": {"v": P.L_NORTH_V, "u": [P.N_EAST_U, 1.16], "z": [P.Z_GROUND, P.L_ROOF_Z], "source": "L"},
            "centre": C.GLAZING,
            "eastCurve": {"centreGrid": [P.E_CU, P.E_CV], "radius": P.E_R_GLASS, "uRange": E.GLASS_U, "z": [P.E_LOBBY_Z, P.E_FRAME_Z[0]], "source": "P", "error": 0.4,
                          "note": "building side is the larger radius"},
            "eastBay": {"u": P.E_BAY[:2], "v": P.E_BAY[2], "z": P.E_BAY[3:], "source": "L"},
            "theater": {"v": P.TH_V, "u": P.TH_U, "z": [P.Z_LOWER, P.ET_FASCIA[0]], "mullionsU": P.TH_MULL, "source": "P", "error": 0.5},
        },
        "outerWallsGroundGrid": {"note": "outer face of the ground floor walls and glass, the same rings as the collision outlines", "rings": outline.rings()},
        "outdoorFloors": {"note": "Floors outside that are structures, not terrain, in the format of src/interiors/types.ts (surfaces, walls). They make the outside stairs and the upper terrace walkable; the blocks are outerWallsGroundGrid.rings, which carry lo and hi.",
                          "surfaces": outline.surfaces(), "walls": outline.rails()},
        "terrainPatches": {"note": "Where the 1 m lidar terrain contradicts the building: set every terrain point inside the ring to y, or to the slope [x0, z0, y0, x1, z1, y1] (linear between the two lines, constant beyond). In world coordinates, in this order; a later one wins.",
                           "patches": [patch(p) for p in outline.terrain_patches()]},
        "doors": doors,
        "objects": {
            "SU_Static": "all opaque exterior parts, frames of the doors and the reflective glass of the 1969 windows",
            "SU_Glass": "see-through curtain walls and side lights of the doors, blended, double sided",
            "SU_InteriorShell": "plain floors, ceilings and walls seen through the glass, and the covers under the skylights: hide it when the interior is loaded",
            "SU_Door_West, _South, _North, _East": "the four main entrances, one object each with both sliding leaves; node origin = middle of the sill",
            "SU_Door_Terrace": "all leaves of the four dining terrace units SU_Door_Terrace_1 to _4",
            "SU_Door_Other": "all leaves of the smaller doors. Every leaf, with its hinge line, is listed under doors",
        },
    }


DOOR_META = {
    "SU_Door_West": ("west lobby, Paseo de Cesar Chavez", "P"),
    "SU_Door_WestNook": ("west stair, recess beside the grey box", "E"),
    "SU_Door_Terrace_1": ("Union Square dining, dining terrace", "F"),
    "SU_Door_Terrace_2": ("Union Square dining, dining terrace", "F"),
    "SU_Door_Terrace_3": ("Union Square dining, dining terrace", "F"),
    "SU_Door_Terrace_4": ("Union Square dining, dining terrace", "F"),
    "SU_Door_South": ("glass link, Information Center, south junction", "P"),
    "SU_Door_North": ("glass link, north junction", "F"),
    "SU_Door_NorthWest": ("offices in the north-west corner", "F"),
    "SU_Door_Welcome": ("Welcome Center", "F"),
    "SU_Door_SouthShop": ("shop beside the south-west corner", "P"),
    "SU_Door_SouthCourt": ("corridor, recessed south court", "F"),
    "SU_Door_East": ("east lobby, 9th Street mall", "P"),
    "SU_Door_EastTerrace_1": ("east lobby, east terrace", "P"),
    "SU_Door_EastTerrace_2": ("east lobby, east terrace", "P"),
    "SU_Door_EastTerrace_3": ("east terrace, west end", "P"),
    "SU_Door_Theater_1": ("Student Union Theater, sunken court", "P"),
    "SU_Door_Theater_2": ("Student Union Theater, sunken court", "P"),
    "SU_Door_UpperEast": ("upper terrace on the 9th Street side", "E"),
}


def write_override(path, fr):
    """The manifest entry to add to data/overrides/buildings.json (lead-owned)."""
    import outline
    polys = [[[round(c, 3) for c in fr.grid_to_game(u, v)] for u, v in r["ring"]] for r in outline.rings()]
    lines = ",\n".join("        [" + ", ".join("[%s, %s]" % (x, z) for x, z in p) + "]" for p in polys)
    text = """{
  "%s": {
    "baseY": 0.0,
    "model": {"path": "models/landmarks/student_union.glb", "lod1Path": "models/landmarks/student_union_lod1.glb"},
    "collision": {
      "type": "polygons",
      "polygons": [
%s
      ]
    }
  }
}
""" % ("w%d" % P.OSM_WAY if isinstance(P.OSM_WAY, int) else P.OSM_WAY, lines)
    json.loads(text)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("[su] wrote override.json, %d outlines" % len(polys))


def write(path, fr, m):
    try:
        d = data(fr, m)
    except ImportError as e:
        print("[su] dims.json skipped, zone missing:", e)
        return None
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rd(d), f, indent=1, sort_keys=False, ensure_ascii=True)
        f.write("\n")
    print("[su] wrote dims.json, %d door units" % len(d["doors"]))
    return d
