"""dims.json and override.json: the building as plain data, from the same numbers as the model.

dims.json follows src/interiors/types.ts: plan points are [u, v] in `frame`, heights are world Y, doors and glazed fronts are
rows with both ends, and `outdoors` holds the floors, walls and blocks that make the stairs and terraces walkable.
override.json is the manifest entry in the format of data/overrides/buildings.json.
"""
import json
import math

import court
import params as P
import west
from look import SPLIT_LEAVES

ID = "w%d" % P.OSM_ID
N = lambda v: 2 * P.V0 - v
FC, FN, BASE = P.FLOOR_CONCOURSE, P.FLOOR_PLAZA_N, P.BASE
RAIL_TOP = 7.28                                                    # railings and planters on the terraces
FIRST_ID = 3                                                       # 1 and 2 were map guesses where the building has no door
LEVEL = {FC: "concourse", FN: "plaza"}
ORDER = ("lobby", "sport_club", "concourse_sw", "concourse_nw", "exit_south", "exit_north", "dock", "roof_door")


def r3(x):
    y = round(float(x), 3)
    return 0.0 if y == 0 else y


def pt(p):
    return [r3(p[0]), r3(p[1])]


def ring(ps):
    """Rounded, without repeated points, counter-clockwise."""
    out = []
    for p in ps:
        q = pt(p)
        if not out or math.dist(q, out[-1]) > .004:
            out.append(q)
    if math.dist(out[0], out[-1]) <= .004:
        out.pop()
    a = sum(out[i - 1][0] * out[i][1] - out[i][0] * out[i - 1][1] for i in range(len(out)))
    return out if a > 0 else out[::-1]


def rect(u0, u1, v0, v1):
    return ring([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def flip(ps):
    return ring([(u, N(v)) for u, v in ps])


def arc(cu, cv, r, a0, a1, k):
    return [(cu + r * math.cos(a0 + (a1 - a0) * i / k), cv + r * math.sin(a0 + (a1 - a0) * i / k)) for i in range(k + 1)]


# ------------------------------------------------------------------------------------------------ outlines
def south_front():
    """The ground floor of the long south side from the terrace to the corner block, west to east: piers, bays, exit alcove."""
    h, vr, vp = P.W_PIER / 2, P.V_RECESS, P.V_PIER
    out = []
    piers = [c for c in [P.U_PIER0 - P.BAY * k for k in range(9)] if c - h > P.U_OVERHANG_W + .3]
    for c in sorted(piers):
        if c == piers[0]:                                          # the bay before the last pier has the alcove
            out += [(P.U_ALCOVE, P.V_PANEL), (P.U_ALCOVE, P.V_ALCOVE), (c - h, P.V_ALCOVE), (c - h, vp), (c + h, vp), (c + h, vr)]
        elif c == piers[1]:
            out += [(c - h, vr), (c - h, vp), (c + h, vp), (c + h, P.V_PANEL)]
        else:
            out += [(c - h, vr), (c - h, vp), (c + h, vp), (c + h, vr)]
    return out + [(58.54, vr), (58.54, vp), (P.U_BLOCK_E, vp)]


def north_front():
    """The same on the north side, where the overhang goes on to the cut corner. East to west."""
    f = south_front()
    c = P.U_PIER0 - P.BAY * 7                                      # one more pier west of the southern ones
    h = P.W_PIER / 2
    if c - h > P.U_CORNER_W + .3 and c - h <= P.U_OVERHANG_W + .3:
        f = [(c - h, P.V_RECESS), (c - h, P.V_PIER), (c + h, P.V_PIER), (c + h, P.V_RECESS)] + f
    return [(u, N(v)) for u, v in f[::-1]]


def drum_arc(k=10):
    """Round wall of the south-east exit stair, from its straight part to the low annex."""
    cu, cv, r = P.E_DRUM
    return arc(cu, cv, r, -math.pi / 2, math.asin((P.ANNEX_LOW[2] - cv) / r), k)


def drum_arc_n(k=12):
    cu, cv, r = P.E_DRUM
    return [(u, N(v)) for u, v in arc(cu, cv, r, -math.pi / 2, math.asin((P.V_RING - cv) / r), k)[::-1]]


def dock_ring():
    d0, d1, _ = P.DOCK
    return [(P.U_RING, d0), (61.73, d0), (56.2, 15.2), (56.2, d1), (P.U_RING, d1)]


def east_side(drums):
    """East side, south to north. drums: with the two exit stairs and the annexes, or along the ring only."""
    ur, vr = P.U_RING, P.V_RING
    cv, r = P.E_DRUM[1:]
    if not drums:
        ub, (c0, c1), ue = P.U_BLOCK_E, P.E_CHEEK[:2], P.E_RECESS[0]
        s = [(ub, cv - r + P.E_DRUM_IN), (ub - .9, cv - r + P.E_DRUM_IN), (ub - .9, c0), (ub, c0), (ub, c1), (ue, c1), (ue, vr)]       # where the flights go in
        return s + [(ur, vr)] + dock_ring() + [(ur, N(vr))] + [(u, N(v)) for u, v in s[::-1]]
    _, w1, b0, b1 = P.ANNEX_LOW
    a1, l1 = P.ANNEX[1], P.ANNEX[3]
    return [(P.U_BLOCK_E, cv - r)] + drum_arc() + [(w1, b0), (w1, b1), (a1, b1), (a1, l1), (ur, l1)] + dock_ring() + [(ur, N(vr))] + drum_arc_n() + [(P.U_BLOCK_E, N(cv - r))]


def north_west():
    """From the last bay of the north side to the edge of the north terrace: under the cut corner, then its end pier."""
    w, uc = P.DIAG_WALL, P.U_CORNER_W
    return [(uc, N(P.V_RECESS)), (uc, N(-(w + uc))), (-(w - 28.95), N(-28.95)), (west.TIPS[5][0], N(-28.95)), (west.TIPS[5][0], P.V_TERR_N)]


def court_edge(k):
    """The court's side of the building, from the south-west pylon to the north-west one."""
    e = court.outline(k)
    return e[1:-1]


def ground_ring(k=10):
    """Everything that stands on the ground: building, terraces and stairs. The court, the bays, the dock stay outside."""
    uw = P.U_W
    return ring([(uw, P.V_TERR_S), (P.U_OVERHANG_W, P.V_TERR_S), (P.U_OVERHANG_W, P.V_RECESS)] + south_front() + east_side(True) + north_front() + north_west()
                + [(uw, P.V_TERR_N), (uw, P.PYLON_N[0]), (P.PYLON_U1, P.PYLON_N[0])] + court_edge(k)[::-1] + [(uw, P.PYLON_S[1])])


def blocks(k=10):
    """(id, ring, bottom, top) of everything a body can't walk through. The first two hold the rooms of a later interior."""
    south, north, _ = west.deck_rings(k)
    i0, i1 = south.index((-23.6, P.V_TERR_S)), south.index((P.U_CONC_W, west.TIPS[0][1]))
    j0 = north.index((P.U_CONC_W, N(west.TIPS[0][1])))
    j1 = north.index((west.TIPS[5][0], P.V_TERR_N))
    s_edge, n_edge = south[i0:i1 + 1], north[j0:j1 + 1]
    arena = ([(P.U_OVERHANG_W, P.V_RECESS)] + south_front() + east_side(False) + north_front() + north_west()[:-1]
             + n_edge[::-1] + s_edge[::-1] + [(P.U_OVERHANG_W, P.V_TERR_S)])
    su0, su1, sv0, sv1 = P.SPORT
    c = court_edge(k)
    a = c.index((P.U_LEANTO_DOOR, P.V_COURT_S))
    b = next(i for i, p in enumerate(c) if abs(p[1] - P.V_COURT_N) < 1e-9)
    club = [(su0, sv0), (su1, sv0), (su1, sv1), (su0, sv1), (su0, P.V_COURT_N)] + c[a:b + 1][::-1] + [(su0, P.V_COURT_S)]
    out = [("arena and concourse", ring(arena), BASE, P.Z_CROWN), ("sport club", ring(club), BASE, P.Z_SPORT)]
    add = lambda name, rg, lo, hi: out.append((name, rg, lo, hi))
    h, t = 1.75 / 2, .25
    ut, uw = P.PYLON_U1, P.U_W
    # south terrace
    add("south terrace edge", rect(-74.0, -23.6, P.V_TERR_S, P.V_TERR_S + t), BASE, RAIL_TOP)
    add("box office corner planter", ring([(uw, P.V_TERR_S), (-74.0, P.V_TERR_S), (-74.0, -32.5), (-80.4, -32.5), (-80.4, -26.42), (uw, -26.42)]), BASE, 7.35)
    add("wall south of the south stair", rect(-80.4, -69.26, -26.42 - t, -26.42), BASE, RAIL_TOP)
    add("planter at the stair head", rect(-70.0, -69.26, -27.70, -26.42), FC, 7.33)
    for i, c0 in enumerate(P.S_BLOCKS):
        add("south planter %d" % (i + 1), rect(c0 - h, c0 + h, P.V_TERR_S, -32.5), BASE, P.Z_BLOCK)
    for i, c0 in enumerate(P.ROW2):
        add("inner planter %d" % (i + 1), rect(c0 - h, c0 + h, -29.2, -27.6), FC, P.Z_BLOCK)
    add("wall north of the south stair", rect(ut, P.COURT_BLOCKS[0][0], -17.60, P.V_COURT_S), BASE, P.Z_WALL_S)
    add("terrace edge over the court", rect(P.COURT_BLOCKS[0][0], su0, P.V_COURT_S - t, P.V_COURT_S), BASE, RAIL_TOP)
    cb = P.COURT_BLOCKS
    for i, (p, q) in enumerate(((cb[0][1], cb[1][0]), (cb[1][1], cb[2][0]), (cb[2][1], su0))):
        add("planter over the court %d" % (i + 1), rect(p, q, -17.60, P.V_COURT_S), BASE, P.Z_BLOCK)
    add("planter along the sport club", rect(su0, su1, -18.40, sv0), FC, 7.30)
    # pylons
    add("south pylon", rect(uw, ut, *P.PYLON_S), BASE, P.Z_PYLON)
    add("north pylon", rect(uw, ut, *P.PYLON_N), BASE, P.Z_PYLON)
    # north plaza
    cu, cv, ro = P.N_DRUM
    vs, vn = cv - ro, P.PYLON_N[1]
    ri = cv - vn
    add("wall south of the north stair", ring([(ut, vs)] + arc(cu, cv, ro, -math.pi / 2, 0, k) + [(cu + ro, P.V_COURT_N), (cu + ri, P.V_COURT_N)]
                                              + arc(cu, cv, ri, 0, -math.pi / 2, k) + [(ut, vn)]), BASE, P.Z_WALL_N)
    add("planter beside the sport club", rect(cu + ri, su0, P.V_COURT_N, 17.90), BASE, P.Z_WALL_N)
    add("planter north of the north stair", rect(uw, -71.2, 16.04, 17.90), BASE, P.Z_WALL_N)
    add("north plaza west edge", rect(uw, uw + t, 17.90, 28.0), BASE, 5.15)
    add("north-west corner planter", rect(uw, -74.0, 28.0, P.V_TERR_N), BASE, P.Z_WALL_N)
    add("north plaza north edge", rect(-74.0, -50.3, P.V_TERR_N - t, P.V_TERR_N), BASE, 5.15)
    for i, c0 in enumerate(P.N_BLOCKS_LOW):
        add("north plaza planter %d" % (i + 1), rect(c0 - h, c0 + h, 28.1, P.V_TERR_N), BASE, P.Z_WALL_N)
    add("planter beside the upper stair", rect(-50.3, -42.4, 28.0, P.V_TERR_N), BASE, 7.33)
    add("north terrace edge", rect(-42.4, west.TIPS[5][0], P.V_TERR_N - t, P.V_TERR_N), BASE, RAIL_TOP)
    for i, c0 in enumerate(P.N_BLOCKS_HIGH):
        add("north terrace planter %d" % (i + 1), rect(c0 - h, c0 + h, 28.1, P.V_TERR_N), BASE, P.Z_BLOCK)
    # east side
    _, w1, b0, b1 = P.ANNEX_LOW
    a0, a1, _, l1 = P.ANNEX
    cu, cv, ro = P.E_DRUM
    s1, s2 = math.asin((P.V_RING - cv) / ro), math.asin((b0 - cv) / ro)
    add("annexes", ring([(a0, P.V_RING)] + arc(cu, cv, ro, s1, s2, 4) + [(w1, b0), (w1, b1), (a1, b1), (a1, l1), (a0, l1)]), BASE, P.Z_ANNEX)
    rn = ro - P.E_DRUM_IN
    b2 = math.asin((P.V_RING - .40 - cv) / rn)
    drum = ([(P.U_BLOCK_E, cv - ro)] + arc(cu, cv, ro, -math.pi / 2, s1, k) + [(P.U_RING, P.V_RING), (P.U_RING, P.V_RING - .40)]
            + arc(cu, cv, rn, b2, -math.pi / 2, k) + [(P.U_BLOCK_E, cv - rn)])
    cheek = rect(P.U_BLOCK_E, 64.35, *P.E_CHEEK[:2])
    for side, f in (("south", ring), ("north", flip)):
        add("wall of the %s-east exit stair" % side, f(drum), BASE, P.Z_E_DRUM)
        add("wall between the flights, %s-east exit stair" % side, f(cheek), BASE, P.E_CHEEK[2])
    # on the ground around the building
    for i, (u, v) in enumerate(P.PLANTERS):
        add("court planter %d" % (i + 1), ring(arc(u, v, P.PLANTER_R, 0, 2 * math.pi * 11 / 12, 11)), BASE, 1.25)
    a, b, w, z = P.FENCE
    add("bicycle cage", rect(a, b, w, P.V_RECESS), BASE, z)
    (u0, _), (u1, z1) = P.YARD_WALL
    add("yard wall", rect(P.ANNEX_LOW[1], u1, -24.30, -24.05), BASE, z1)
    for i, (u, v) in enumerate(P.BOLLARDS):
        add("bollard %d" % (i + 1), rect(u - .08, u + .08, v - .08, v + .08), BASE, 1.41)
    (u0, v0), (u1, v1) = P.BOLLARDS[1], P.BOLLARDS[3]
    add("chain between the bollards", ring([(u0, v0 - .03), (u1, v1 - .03), (u1, v1 + .03), (u0, v0 + .03)]), BASE, 1.0)
    return out


# ------------------------------------------------------------------------------------------------ floors
def flight(name, v0, v1, u0, z0, n, r, t, g=1):
    """A stair as a slope through its nosings, from one tread before the first riser to the last one."""
    ua, ub = u0 - g * t, u0 + g * (n - 1) * t
    return dict(id=name, ring=rect(min(ua, ub), max(ua, ub), v0, v1), slope=[r3(ua), r3(v0), r3(z0), r3(ub), r3(v0), r3(z0 + n * r)], riser=r3(r), feel="stone")


def surfaces():
    S, T, U = P.S_STAIR, P.N_STAIR, P.N_STAIR2
    flat = lambda name, rg, h: dict(id=name, ring=rg, h=r3(h), feel="stone")
    end = lambda u, n, t: u + (n - 1) * t
    out = [flat(name, ring(rg), z) for name, rg, z in zip(("south terrace", "north terrace", "north plaza"), west.deck_rings(10), (FC, FC, FN))]
    for q, name in ((S, "south stair"), (T, "north stair")):
        out += [flight(name + ", lower flight", q["v0"], q["v1"], q["u0"], q["z0"], q["n1"], q["r1"], q["t1"]),
                flat(name + ", landing", rect(end(q["u0"], q["n1"], q["t1"]), q["u2"], q["v0"], q["v1"]), q["land"]),
                flight(name + ", upper flight", q["v0"], q["v1"], q["u2"], q["land"], q["n2"], q["r2"], q["t2"])]
    out.append(flight("stair from the plaza to the north terrace", P.SPORT[3], U["v1"], U["u0"], U["z0"], U["n1"], U["r1"], U["t1"]))
    cu, cv, ro = P.E_DRUM
    rn, vb, vi = ro - P.E_DRUM_IN, P.V_RING - .40, cv - ro + P.E_DRUM_IN
    c0, c1 = P.E_CHEEK[:2]
    A, B = P.E_UPPER, P.E_LOWER
    ut, top = end(B["u0"], B["n"], B["t"]), A["u0"] - (A["n"] - 1) * A["t"]
    land = [(ut, vi)] + arc(cu, cv, rn, -math.pi / 2, math.asin((vb - cv) / rn), 10) + [(A["u0"], vb), (A["u0"], c1), (ut, c1)]
    for side, f in (("south", lambda v: v), ("north", N)):
        w = lambda a, b: sorted((f(a), f(b)))
        out += [flat("%s-east exit, floor at the upper doors" % side, rect(P.E_RECESS[0], top, *w(c1, P.V_RING)), FC),
                flight("%s-east exit, upper flight" % side, *w(c1, P.V_RING), A["u0"], A["z0"], A["n"], A["r"], A["t"], g=-1),
                flat("%s-east exit, landing" % side, ring([(u, f(v)) for u, v in land]), P.Z_E_LAND),
                flight("%s-east exit, lower flight" % side, *w(vi, c0), B["u0"], B["z0"], B["n"], B["r"], B["t"])]
    return out


# ------------------------------------------------------------------------------------------------- doors
WHAT = {"L": "lidar", "P": "photo", "T": "published floor plan", "E": "estimate"}


def opening(frame, d):
    a, b = d["a"], d["b"]
    c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    x, z = frame.grid_to_game(*c)
    X, Y = frame.grid_to_blender(*d["out"])
    return dict(a=pt(a), b=pt(b), h=r3(d["sill"]), height=r3(d["head"] - d["sill"]), width=r3(math.dist(a, b)), out=pt(d["out"]),
                x=r3(x), y=r3(d["sill"]), z=r3(z), bearingDeg=round(math.degrees(math.atan2(X, Y)) % 360.0, 1))


def door_rows(frame, reg):
    rank = lambda d: (next(i for i, k in enumerate(ORDER) if d["id"].startswith(k)), d["id"])
    doors, roof = [], []
    for d in sorted(reg.doors, key=rank):
        on_roof = d["id"].startswith("roof_door")
        level = "roof" if on_roof else "concourse" if abs(d["sill"] - FC) < .1 else "ground"
        row = dict(name=d["id"].replace("_", " "), kind="shut" if on_roof or d.get("kind") == "shutter" else "swing", **opening(frame, d))
        row.update(level=level, outside=True, leadsTo=d["leadsTo"], object=d["group"], source=" and ".join(WHAT[k] for k in d["source"].split("/")))
        if row["name"].startswith("exit"):
            row["exitOnly"] = True
        row["leaves"] = [dict(object=q["object"], hinge=pt(q["hinge"]), hingeSide=q["hingeSide"], width=r3(q["width"]), height=r3(q["height"]),
                              thickness=q["thickness"], opens=q["opens"]) for q in d["leaves"]]
        if on_roof:
            roof.append(dict(id=d["id"], **row))
        else:
            doors.append(dict(id="%s:%d" % (ID, FIRST_ID + len(doors)), **row))
    return doors, roof


def glass_rows(frame, reg):
    return [dict(name=d["id"].replace("_", " "), kind=d["kind"], **opening(frame, d), leadsTo=d["leadsTo"], object=d["group"],
                 source=" and ".join(WHAT[k] for k in d["source"].split("/"))) for d in reg.glass]


# --------------------------------------------------------------------------------------------------- all
def text(x, depth=0):
    """JSON with one row per line for lists of rows, so a change shows up as a short diff."""
    one = json.dumps(x, ensure_ascii=False)
    if len(one) <= 150 or depth >= 3:
        return one
    pad = "  " * (depth + 1)
    if isinstance(x, dict):
        return "{\n" + ",\n".join("%s%s: %s" % (pad, json.dumps(k), text(v, depth + 1)) for k, v in x.items()) + "\n" + "  " * depth + "}"
    if isinstance(x, list) and x and isinstance(x[0], (dict, list)):
        return "[\n" + ",\n".join(pad + json.dumps(v, ensure_ascii=False) for v in x) + "\n" + "  " * depth + "]"
    return one


def data(frame, reg):
    doors, roof = door_rows(frame, reg)
    bl = blocks()
    B = P.BOWL
    rows = lambda ps: [pt(p) for p in ps]
    return {
        "about": "Written by blender/landmarks/event_center/build.py; do not edit by hand. Fits src/interiors/types.ts: plan points are [u, v] in `frame`, "
                 "heights are world Y (NAVD88 - 26.33 m), out is the unit vector out of the building in the same grid, bearingDeg the compass bearing you face "
                 "when you walk out (0 north, 90 east).",
        "id": ID, "name": "Event Center",
        "frame": {"x": frame.ax, "z": frame.az, "yawDeg": round(math.degrees(P.THETA), 3),
                  "note": "+u runs along the building toward 9th Street, +v toward the student union side. The mapped outline is turned 0.7 to 0.9 degrees further "
                          "than the walls; this frame follows the walls (lidar)."},
        "heights": "local-y",
        "model": {"near": "models/landmarks/event_center.glb", "far": "models/landmarks/event_center_lod1.glb", "originY": 0,
                  "note": "the GLB keeps world heights: place it at y = 0, not on the ground"},
        "levels": [
            {"id": "ground", "name": "Court level and arena floor", "h": P.FLOOR_COURT, "source": "lidar outside; the arena floor inside is an estimate"},
            {"id": "landing", "name": "Half landings of the east exit stairs", "h": P.Z_E_LAND, "source": "lidar"},
            {"id": "plaza", "name": "North plaza", "h": FN, "source": "lidar"},
            {"id": "concourse", "name": "Upper concourse and terraces", "h": FC, "source": "lidar"}],
        "belowGround": "Nothing was found below ground: the lidar shows the ground at -0.1 to 0.2 on all sides, and the dock shutters and the exits of the arena floor "
                       "stand on it. The arena floor is therefore taken as level with the court.",
        "walls": {"parapet": .25, "aroundTheStairs": r3(P.V_COURT_S + 17.60), "eastExitStairs": P.E_DRUM_IN, "northStairCheek": r3(P.PYLON_N[1] - P.N_DRUM[1] + P.N_DRUM[2]),
                  "piersOfTheLongSides": {"width": P.W_PIER, "depth": r3(P.V_RECESS - P.V_PIER), "spacing": P.BAY},
                  "outer": .35, "source": "lidar, except `outer`, the thickness of the ordinary outside walls, which is an estimate",
                  "note": "the model is a shell seen from outside: door and window openings are real and have reveals 0.15 to 0.25 deep, the inner wall faces are yours to add"},
        "roofs": {"arenaEave": P.Z_LEDGE_TOP, "arenaCrown": P.Z_CROWN, "arenaRidgeParapet": P.Z_KINK, "towers": P.Z_TOWER, "concourse": [P.Z_CONC0, P.Z_CONC1],
                  "sportClub": P.Z_SPORT_ROOF, "medallionBlock": P.Z_MEDAL_ROOF, "canopy": P.Z_CANOPY_ROOF, "ringBehindTheGable": [P.Z_RING1, P.Z_RING0], "annex": P.Z_ANNEX_ROOF,
                  "lowAnnex": P.Z_LOW_ROOF, "source": "lidar"},
        "clearHeights": {"lobbyRecess": P.Z_RED, "baysOfTheLongSides": P.Z_HEAD, "dock": P.DOCK[2], "entranceBaysOfTheConcourse": 8.6, "source": "photo"},
        "doors": doors,
        "roofDoors": roof,
        "glazedFronts": glass_rows(frame, reg),
        "hideExterior": ["door_lobby", "door_sport_club", "door_concourse_", "glass_entry_"],
        "objects": {"event_center": "everything that stays", "door_lobby": "three pairs of doors at the court", "door_sport_club": "garden door of the Sport Club",
                    "door_concourse_sw": "five pairs, south-west corner", "door_concourse_nw": "five pairs, north-west corner",
                    "door_service": "all exits, both dock shutters, two roof doors", "glass_entry_lobby": "window beside the lobby doors",
                    "glass_entry_concourse": "five windows over the terrace", "glass_entry_sport_club": "windows around the court",
                    "note": "one object per entrance to save draw calls. SPLIT_LEAVES in look.py makes every leaf an object with its origin on the hinge."
                            if not SPLIT_LEAVES else "every leaf is its own object, named door_<entrance>_<door>_<leaf>, with its origin on the hinge"},
        "outdoors": {
            "note": "Makes the stairs and terraces walkable, in the shapes of InteriorData. Inside `outline` the terrain does not count, only the surfaces. The blocks "
                    "`arena and concourse` and `sport club` are the closed building: an interior replaces them with its own walls. The court is outside the outline and stays terrain; "
                    "its paving is drawn %.2f m above the ground src/nature drapes there." % P.LIFT,
            "outline": ground_ring(),
            "surfaces": surfaces(),
            "blocks": [dict(id=n, ring=rg, lo=r3(lo), hi=r3(hi)) for n, rg, lo, hi in bl]},
        "inside": {
            "note": "For the interior builder. From the published seating and floor plans, laid over the lidar outline: about 0.5 m. Not visible in the model.",
            "arenaFloor": {"ring": rows(B["floor"]), "h": P.FLOOR_COURT, "size": "193 x 133 ft with the stands folded"},
            "stands": {k: rows(v) for k, v in B["stands"].items()},
            "standsRise": [P.FLOOR_COURT, FC],
            "seats": {"permanent": B["seatsPermanent"], "bleachers": B["seatsBleachers"],
                      "bySection": {"1": 257, "2": 266, "3": 266, "4": 266, "5": 266, "6": 234, "7": 71, "8": 68, "9": 182, "10": 266, "11": 182, "12": 60, "13": 71, "14": 234,
                                    "15": 266, "16": 266, "17": 266, "18": 266, "19": 257}},
            "sections": {"south": "1 to 7", "west": "8 to 12", "north": "13 to 19"},
            "clearHeight": {"lowSteel": B["clearHeightLowSteel"], "highSteel": B["clearHeightHighSteel"]},
            "freightLift": {"ring": rect(61.3, 64.0, -23.3, -20.3)},
            "rooms": {"north of the court": "racquetball courts", "under the south terrace": "aerobics and weight rooms", "south-west corner": "box office"}},
        "planting": {
            "note": "For the nature track. The model has soil and lawn surfaces but no plants.",
            "lawn": rows(court.lawn()), "flowerBed": {"ring": rows(court.bed()), "what": "low yellow-green shrubs"},
            "courtPlanters": {"centres": rows(P.PLANTERS), "radius": P.PLANTER_R, "soil": "0.13 below the rim, %.2f above the paving" % (P.PLANTER_H - .13), "what": "one round shrub each"},
            "hedge": {"ring": rect(60.0, 73.0, -29.3, -27.7), "height": 1.3},
            "hydrant": pt((70.9, -26.2))},
    }


def rail_rows():
    """The handrails that stand on the stairs, in pieces of about a meter, each from the tread to the top of the rail."""
    out = []
    S, T, U = P.S_STAIR, P.N_STAIR, P.N_STAIR2
    runs = []
    for q, vs in ((S, P.RAILS_S), (T, P.RAILS_N)):
        u1 = q["u0"] + (q["n1"] - 1) * q["t1"]
        for v in vs:
            runs += [(v, q["u0"] + 1.2 * q["t1"], q["z0"] + 2 * q["r1"], u1, q["land"]),
                     (v, q["u2"] + .28, q["land"] + q["r2"], q["u2"] + (q["n2"] - 1) * q["t2"], q["top"])]
    runs += [(v, U["u0"] + .3, U["z0"] + U["r1"], U["u0"] + (U["n1"] - 1) * U["t1"], U["top"]) for v in P.RAILS_N2]
    for v, a, za, b, zb in runs:
        a, b, s = a - .25, b + .25, (zb - za) / (b - a)
        k = math.ceil(b - a)
        z = lambda u: min(zb, max(za, za + s * (u - a - .25)))
        for i in range(k):
            p, q = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
            out.append(((p, v), (q, v), z(p), z(q) + .92))
    return out


def structure(frame):
    """Everything outdoors that carries or stops a body, in world meters: `Structure` in shared/types.ts, plus `terrain`."""
    g = lambda u, v: tuple(r3(c) for c in frame.grid_to_game(u, v))
    game = lambda rg: [list(g(*p)) for p in rg]
    floors = []
    for s in surfaces():
        f = {"id": s["id"], "ring": game(s["ring"])}
        if "slope" in s:
            ua, va, za, ub, vb, zb = s["slope"]
            f["slope"], f["riser"] = [*g(ua, va), za, *g(ub, vb), zb], s["riser"]
        else:
            f["y"] = s["h"]
        floors.append(f)
    return {"building": ID, "floors": floors,
            "walls": [[*g(*a), *g(*b), r3(lo), r3(hi)] for a, b, lo, hi in rail_rows()],
            "blocks": [{"id": n, "ring": game(rg), "lo": r3(lo), "hi": r3(hi)} for n, rg, lo, hi in blocks()],
            "terrain": []}                                      # the ground stays below every one of these floors


def facts(frame, d):
    """The short version for the interior: world meters, one line per door and pane."""
    g = lambda p: [r3(c) for c in frame.grid_to_game(*p)]
    row = lambda x: {"x": x["x"], "z": x["z"], "y": x["h"], "bearingDeg": x["bearingDeg"], "width": x["width"], "height": x["height"], "from": g(x["a"]), "to": g(x["b"]),
                     "object": x.get("object") or x["leaves"][0]["object"]}
    return {
        "about": "Short version of dims.json, same build. World meters; from/to are the ends of the opening on the wall's outer face; bearingDeg is the way you face walking out. "
                 "Plan points on the building's own grid, leaves and hinges, bowl and seats: dims.json.",
        "id": ID, "frame": {k: d["frame"][k] for k in ("x", "z", "yawDeg")},
        "levels": d["levels"], "outerWall": d["walls"]["outer"],
        "ground": "The 1 m ground runs from -0.27 to 0.20 under the building, so it can stand above a floor at 0.05: hide it inside. The court doors have sills at 0.13 to 0.20.",
        "doors": [{"id": x["id"], "name": x["name"], "level": x["level"], **row(x)} for x in d["doors"]],
        "glass": [{"name": x["name"], **row(x)} for x in d["glazedFronts"]],
        "outlines": {b["id"]: [g(p) for p in b["ring"]] for b in d["outdoors"]["blocks"][:2]}}


def override(frame, bl):
    game = lambda rg: [[r3(c) for c in frame.grid_to_game(*p)] for p in rg]
    out = {"closed": [game(ground_ring())], "open": []}
    keep = ("court planter", "bicycle cage", "yard wall", "bollard", "chain")
    for name, rg, _, _ in bl:
        if name.startswith(keep):
            out["closed"].append(game(rg))
        out["open"].append(game(rg))
    return out


def write(path, frame, reg):
    d = data(frame, reg)
    poly = override(frame, blocks())
    d["collisionOpen"] = {"note": "Collision outlines with the stairs and terraces left open, in world x, z. Use them instead of the ones in override.json only where the ground "
                                  "height can follow `outdoors.surfaces`; on plain terrain a visitor would walk under the steps.", "polygons": poly["open"]}
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text(d) + "\n")
    for name, what in (("structure.json", structure(frame)), ("facts.json", facts(frame, d))):
        with open(path.replace("dims.json", name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text(what) + "\n")
    entry = {"baseY": 0.0, "height": P.Z_KINK, "roof": {"shape": "complex"},
             "model": {"path": d["model"]["near"], "lod1Path": d["model"]["far"]},
             "collision": {"type": "polygons", "polygons": poly["closed"]}}
    o = {ID: entry, "w%d" % P.ARENA_OSM_ID: {"skip": True}}
    with open(path.replace("dims.json", "override.json"), "w", encoding="utf-8", newline="\n") as f:
        body = json.dumps(entry | {"collision": None}, ensure_ascii=False)
        rows = ",\n".join("        " + json.dumps(p) for p in poly["closed"])
        body = body.replace('"collision": null', '"collision": {"type": "polygons", "polygons": [\n%s\n    ]}' % rows)
        f.write('{\n  "%s": %s,\n  "w%d": {"skip": true}\n}\n' % (ID, body, P.ARENA_OSM_ID))
    assert json.load(open(path.replace("dims.json", "override.json"), encoding="utf-8")) == json.loads(json.dumps(o))
