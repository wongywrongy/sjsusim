"""An ordinary academic building's ground floor from a few numbers: a lobby behind one real door, a hallway across, two
classrooms. Everything stands relative to that door: u along the front, v into the building, (0, 0) the middle of the door.
The rooms are invented (tier 3, "approximate"); the door, the floor height and the footprint are real."""
import math
import zlib

from .interior import Interior
from .mesh import rect
from .parts import Gap, along, door_shut, frame_bar, glazing, leaf, wall

T = 0.15                                                     # inside walls
IN = 0.40                                                    # the front wall: from the outside model's face to the lobby's own wall
HALL = 2.5
CLASS = (9.4, 7.2)
ROOM_H = 2.80
DOOR = (0.98, 2.12)
BASE = (("rubber", "#3a3c3c"), 0.1, 0.008)
WHITE = ("paint", "#e4e0d5")
FRAME = ("satin", "#6d7071")
LOOKS = [                                                    # accent wall, hallway floor, classroom floor, desk tint, lounge tint
    (("paint", "#5f7f8c"), ("terrazzo", "#b9b6ab"), ("carpet", "#6c7378"), 0, 0),
    (("paint", "#a9793f"), ("terrazzo", "#c7bfae"), ("carpet", "#77706a"), 1, 2),
    (("paint", "#6f7f5a"), ("terrazzo", "#a9a89f"), ("carpet", "#5f6a70"), 1, 3),
    (("paint", "#8a5a44"), ("terrazzo", "#bdb7a8"), ("carpet", "#6e6a72"), 2, 1),
]


def side(r, s):
    """Wall of a rectangular room as seen from inside: (a, b, function that turns a coordinate into metres along it)."""
    u0, v0, u1, v1 = r
    return {"S": ((u1, v0), (u0, v0), lambda x: u1 - x), "N": ((u0, v1), (u1, v1), lambda x: x - u0),
            "E": ((u1, v1), (u1, v0), lambda y: v1 - y), "W": ((u0, v0), (u0, v1), lambda y: y - v0)}[s]


def box_room(B, id, use, r, h, top, gaps=None, walls=None, floor=("terrazzo", "#b9b6ab"), feel="stone", skip="", deep=None, name=None, notch=None, seats=None):
    """Floor, ceiling and four walls. gaps: {side: [(x0, x1, height)]}, walls: {side: surface}, skip: sides without a wall,
    deep: {side: thickness}, notch: (u0, u1, depth) left out of the south edge (a door that stands back)."""
    u0, v0, u1, v1 = r
    o = T / 2
    ring = [(u0 - o, v0 - (0 if "S" in skip else o)), (u1 + o, v0 - (0 if "S" in skip else o)), (u1 + o, v1 + o), (u0 - o, v1 + o)]
    if notch:
        a, b, d = notch
        y = ring[0][1]
        ring = [ring[0], (a, y), (a, d), (b, d), (b, y), *ring[1:]]
    B.m.flat(ring, h, floor)
    B.m.flat(ring, top, "acoustic", up=False)
    B.walk(id, [(p[0], p[1]) for p in ring], h, feel=feel)
    B.room(id, use, ring, h - 0.1, top + 0.05, name=name, seats=seats)
    for s in "SNEW":
        if s in skip:
            continue
        a, b, at = side(r, s)
        g = [Gap(*sorted((at(x0), at(x1))), h, h + hi) for x0, x1, hi in (gaps or {}).get(s, [])]
        wall(B, a, b, h, top, (walls or {}).get(s, WHITE), gaps=g, t=(deep or {}).get(s, o), base=BASE)


def panel(B, u, v, h, lu=1.2, lv=0.6, lm=3600, k=3900):
    """A ceiling light the size of one ceiling tile."""
    B.m.box(u - lu / 2 - 0.02, v - lv / 2 - 0.02, h - 0.012, u + lu / 2 + 0.02, v + lv / 2 + 0.02, h, ("satin", "#e9e8e2"), skip="T")
    B.m.flat(rect(u - lu / 2, v - lv / 2, u + lu / 2, v + lv / 2), h - 0.014, "lamp_soft", up=False)
    B.light("panel", (u, v, h - 0.08), lm, k)


def panels(B, r, h, du, dv, **o):
    u0, v0, u1, v1 = r
    nu, nv = max(1, round((u1 - u0) / du)), max(1, round((v1 - v0) / dv))
    for i in range(nu):
        for j in range(nv):
            panel(B, u0 + (u1 - u0) * (i + 0.5) / nu, v0 + (v1 - v0) * (j + 0.5) / nv, h, **o)


def door_ajar(B, id, a, b, h, room, frm, hinge):
    """A classroom door that stands open into the room behind. Seen from the right-hand side of a -> b. hinge: 0 at a, 1 at b."""
    m, height = B.m, DOOR[1]
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    f = 0.05
    for s0, s1, z0, z1 in ((0, f, h, h + height), (L - f, L, h, h + height), (f, L - f, h + height - f, h + height)):
        frame_bar(m, P, s0, s1, z0, z1, -0.015, T + 0.015, FRAME)
    w, s = L - 2 * f, f if hinge == 0 else L - f - 0.045
    o0, o1 = T + 0.02, T + 0.02 + w
    frame_bar(m, P, s, s + 0.045, h + 0.008, h + height - f - 0.004, o0, o1, "oak")
    for q in ((s - 0.004, s), (s + 0.045, s + 0.049)):
        frame_bar(m, P, *q, h + 0.01, h + 0.25, o0 + 0.02, o1 - 0.02, "steel")
        frame_bar(m, P, q[0] - 0.03, q[1] + 0.03, h + 1.0, h + 1.025, o1 - 0.17, o1 - 0.05, "steel")
    B.stop(P(s + 0.022, o0 - 0.02), P(s + 0.022, o1), h, h + height)
    B.door(id, "open", a, b, h, height, (n[0], n[1]), room, frm)


def shut_in(B, id, r, s, x, h, frm, width=0.98):
    """A shut door drawn onto a wall of a room, for a space that is not built. Returns nothing: the wall runs on behind it."""
    a, b, at = side(r, s)
    d, n, L = along(a, b)
    c = at(x)
    e = 0.052                                                # it stands proud of the wall by its frame
    p, q = [(a[0] + d[0] * (c + k * width / 2) - n[0] * e, a[1] + d[1] * (c + k * width / 2) - n[1] * e) for k in (-1, 1)]
    door_shut(B, id, p, q, h, DOOR[1], "closed", frm, frame=FRAME, vision=(0.12, 1.0, 1.8))


def board(B, r, s, c, h, w, lo, hi):
    """A white writing board with a metal frame and a pen tray."""
    a, b, at = side(r, s)
    d, n, L = along(a, b)
    P = lambda x, o=0.0: (a[0] + d[0] * x + n[0] * o, a[1] + d[1] * x + n[1] * o)
    m = c - w / 2
    frame_bar(B.m, P, m, m + w, h + lo, h + hi, -0.02, 0.0, ("satin", "#f3f4f2"))
    for z0, z1 in ((lo - 0.03, lo), (hi, hi + 0.03)):
        frame_bar(B.m, P, m - 0.03, m + w + 0.03, h + z0, h + z1, -0.03, 0.0, ("alu", "#b9bcbd"))
    for x in (m - 0.03, m + w):
        frame_bar(B.m, P, x, x + 0.03, h + lo, h + hi, -0.03, 0.0, ("alu", "#b9bcbd"))
    frame_bar(B.m, P, m + 0.3, m + w - 0.3, h + lo - 0.045, h + lo - 0.03, -0.09, 0.0, ("alu", "#b9bcbd"))


def pinboard(B, r, s, c, h, posters, w=2.4):
    """Cork in an oak frame with a few posters."""
    a, b, at = side(r, s)
    d, n, L = along(a, b)
    P = lambda x, o=0.0: (a[0] + d[0] * x + n[0] * o, a[1] + d[1] * x + n[1] * o)
    m = at(c) - w / 2
    frame_bar(B.m, P, m, m + w, h + 0.95, h + 2.05, -0.02, 0.0, ("fabric", "#b08a58"))
    for z0, z1 in ((0.92, 0.95), (2.05, 2.08)):
        frame_bar(B.m, P, m - 0.03, m + w + 0.03, h + z0, h + z1, -0.03, 0.0, "oak")
    k = len(posters)
    for i, p in enumerate(posters):
        x = m + w * (i + 0.5) / k
        lift = 0.07 * ((i * 7) % 3 - 1)
        B.m.picture(p, P(x - 0.27, -0.024), P(x + 0.27, -0.024), h + 1.10 + lift, h + 1.10 + lift + 0.81)


def classroom(B, id, r, h, top, door, front, look):
    """Rows of tablet chairs facing a white board. door: (side, x0, x1), front: "W" or "E", the wall with the board."""
    accent, _, carpet, tint, _ = look
    u0, v0, u1, v1 = r
    box_room(B, id, "classroom", r, h, top, gaps={door[0]: [(door[1], door[2], DOOR[1])]}, walls={front: accent}, floor=carpet, feel="carpet", name="Classroom", seats=30)
    w = 1 if front == "E" else -1                            # the way the seats face, along u
    wall_u = u1 if w > 0 else u0
    mid = (v0 + v1) / 2
    board(B, r, front, (v1 - v0) / 2, h, 4.2, 0.92, 2.14)
    yaw = 0 if w > 0 else 180
    B.prop("lectern", wall_u - w * 1.35, mid + 2.0, h, yaw + 180)
    B.prop("table_study", wall_u - w * 1.3, mid - 1.5, h, 0)
    B.prop("chair_shell", wall_u - w * 0.72, mid - 1.5, h, yaw + 180, 5)
    rows = int((u1 - u0 - 3.0 - 1.75) / 1.04) + 1
    for i in range(rows):
        for j in range(6):
            v = mid + (j - 2.5) * 0.80 + (0.5 if j > 2 else -0.5)
            jig = ((i * 13 + j * 29) % 7 - 3)
            B.prop("desk_tablet", wall_u - w * (3.0 + i * 1.04) + jig * 0.008, v + ((i * 5 + j * 3) % 5 - 2) * 0.01, h, yaw + jig * 1.3, tint)
    B.prop("bin_grey", (u0 if w > 0 else u1) + w * 0.35, v1 - 0.5 if door[0] == "S" else v0 + 0.5, h, yaw)
    panels(B, (u0 + 0.4, v0 + 0.3, u1 - 0.4, v1 - 0.3), top, 2.9, 2.3, lm=3800)
    B.prop("exit_sign", (door[1] + door[2]) / 2, v0 + 0.05 if door[0] == "S" else v1 - 0.05, h + DOOR[1] + 0.12, 90 if door[0] == "S" else -90)


def plans(front=None):
    """Arrangements to try, best first: rectangles (u0, v0, u1, v1) of the lobby, the hallway and the two classrooms."""
    out = []
    w, d = CLASS
    v0 = front[1] if front else IN
    for depth in ((front[3],) if front else (6.4, 5.2, 4.2)):  # classrooms behind the hallway
        for shift in (0, -2, 2, -4, 4, -6, 6):
            lob = front or (-4.0, v0, 4.0, depth)
            c = depth + T
            k = c + HALL + T
            if abs(shift) > 5 and not front:
                lob = (min(-4.0, shift + 1), v0, max(4.0, shift - 1), depth)
            out.append(dict(kind="behind", lobby=lob, hall=(shift - 12.0, c, shift + 12.0, c + HALL), west=(shift - T / 2 - w, k, shift - T / 2, k + d), east=(shift + T / 2, k, shift + T / 2 + w, k + d)))
    if not front:                                            # a shallow building: classrooms on both sides of the lobby
        for d in (7.2, 6.6):
            out.append(dict(kind="beside", lobby=(-3.0, v0, 3.0, v0 + d), hall=(-13.0, v0 + d + T, 13.0, v0 + d + T + HALL), west=(-3.0 - T - w, v0, -3.0 - T, v0 + d), east=(3.0 + T, v0, 3.0 + T + w, v0 + d)))
    return out


def inside(ring, p):
    odd = False
    for i in range(len(ring)):
        (a, b), (c, d) = ring[i], ring[i - 1]
        if (b > p[1]) != (d > p[1]) and p[0] < (c - a) * (p[1] - b) / (d - b) + a:
            odd = not odd
    return odd


def clear_of(ring, r, margin):
    """The rectangle lies in the ring, at least `margin` from its edges."""
    u0, v0, u1, v1 = r
    n = 24
    pts = [(u0 + (u1 - u0) * i / n, v) for i in range(n + 1) for v in (v0, v1)] + [(u, v0 + (v1 - v0) * i / n) for i in range(n + 1) for u in (u0, u1)]
    if not all(inside(ring, p) for p in pts):
        return False
    if any(u0 < p[0] < u1 and v0 < p[1] < v1 for p in ring):
        return False

    def dist(p, a, b):
        L = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
        t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L)) if L else 0.0
        return math.dist(p, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return min(dist(p, ring[i - 1], ring[i]) for p in pts for i in range(len(ring))) >= margin


def local(x, z, bearing):
    """World to the door's own axes, for a door at (x, z) that one leaves towards `bearing`."""
    yaw = math.radians(180 - bearing)
    c, s = math.cos(yaw), math.sin(yaw)
    return lambda p: ((p[0] - x) * c - (p[1] - z) * s, -(p[0] - x) * s - (p[1] - z) * c)


def pick(ring, front=None):
    """The first arrangement that stands in the footprint."""
    for p in plans(front):
        if all(clear_of(ring, p[k], 0.25) for k in ("hall", "west", "east")) and (front or clear_of(ring, p["lobby"], 0.25)):
            return p
    return None


def make(s):
    """s: id, name, slug, door (number, x, z, bearing, width, floor, height), ring (world, the outline the game collides with),
    others (doors that stay shut), hide, cuts, top (ceiling), and for a glass front `front` (u0, v0, u1, v1) of the lobby with `notch`."""
    n, x, z, bearing, width, h, height = s["door"]
    to = local(x, z, bearing)
    ring = [to(p) for p in s["ring"]]
    plan = pick(ring, s.get("front"))
    if not plan:
        return None
    look = LOOKS[zlib.crc32(s["id"].encode()) % len(LOOKS)]
    accent, stone, _, _, sofa = look
    top = h + s.get("top", ROOM_H)
    levels = [("ground", "Ground floor", h)] + ([("upper", "Upper floors", h + 4)] if any(o[5] > h + 1.5 for o in s.get("others", [])) else [])
    B = Interior(s["id"], s["name"], x, z, (180 - bearing) % 360, ring, levels, s["slug"], hide=s.get("hide", ()))
    B.approximate = True
    B.on("ground")
    B.zone("main", first=True)
    lob, hall, west, east = plan["lobby"], plan["hall"], plan["west"], plan["east"]
    far = plan["kind"] == "behind"
    w2 = width / 2

    # lobby
    open0, open1 = max(lob[0] + 0.5, hall[0] + 0.5, -2.4 if far else lob[0] + 0.4), min(lob[2] - 0.5, hall[2] - 0.5, 2.4 if far else lob[2] - 0.4)
    way = (open0, open1, 2.45 if top - h > 2.6 else top - h - 0.15)
    glass = s.get("front")
    box_room(B, "lobby", "lobby", lob, h, top, gaps={"N": [way], **({} if glass else {"S": [(-w2, w2, height)]})}, walls={"W": accent}, floor=stone,
             skip="SEW" if glass else "", deep=None if glass else {"S": IN}, notch=s.get("notch"), name="Lobby")
    if glass:
        a, b, d = s["notch"]
        for u0, u1 in ((lob[0], a), (b, lob[2])):
            B.stop((u0, lob[1]), (u1, lob[1]), h, top, clear=True)
            B.window(((u0 + u1) / 2, lob[1], (h + top) / 2), (0, 1, 0), u1 - u0, top - h - 0.2, 0.55)
        for u in (a, b):
            B.stop((u, lob[1]), (u, d), h, top, clear=True)
        for u, k in ((lob[0], 1), (lob[2], -1)):
            B.stop((u, lob[1]), (u, lob[3]), h, top, clear=True)
            B.window((u, (lob[1] + s["cheek"]) / 2, (h + top) / 2), (k, 0, 0), s["cheek"] - lob[1], top - h - 0.2, 0.5)
            p, q = ((u, s["cheek"]), (u, lob[3])) if k > 0 else ((u, lob[3]), (u, s["cheek"]))
            wall(B, p, q, h, top, accent if k > 0 else WHITE, base=BASE)
    else:
        B.m.flat(rect(-w2, -0.03, w2, IN), h, stone)
        B.walk("sill", rect(-w2, -0.05, w2, IN + 0.05), h)
        B.room("door", "lobby", rect(-w2, -0.05, w2, IN - T / 2), h - 0.1, h + height)
        B.window((0, 0.05, h + height / 2), (0, 1, 0), width - 0.2, height - 0.2, 0.6)
    if s.get("surround"):                                    # the opening is larger than the door: a glazed frame around it
        half, hi, colour = s["surround"]
        glazing(B, (-half, 0.0), (half, 0.0), h, h + hi, step=[0.0, half - w2 - 0.03, half + w2 + 0.03, 2 * half], frame=("alu", colour), gaps=[(half - w2 - 0.03, half + w2 + 0.03, h + height)], stop=False)
        if glass:                                            # and the sides of the porch
            for u in s["notch"][:2]:
                glazing(B, (u, lob[1]), (u, s["notch"][2]), h, h + hi, frame=("alu", colour), stop=False)
    furnish(B, lob, h, top, w2, way, sofa, glass)

    # hallway
    doors = [(west, "west", (west[2] - 0.45 - DOOR[0], west[2] - 0.45), "W", 1), (east, "east", (east[0] + 0.45, east[0] + 0.45 + DOOR[0]), "E", 0)]
    s_far, s_near = ("N", "S") if far else ("S", "N")
    gaps = {s_far: [(*q[2], DOOR[1]) for q in doors]}
    gaps.setdefault("S", []).append(way)
    box_room(B, "hall", "corridor", hall, h, top, gaps=gaps, floor=stone, name="Hallway")
    for r, id, (x0, x1), front, hinge in doors:
        classroom(B, id, r, h, top, ("S" if far else "N", x0, x1), front, look)
        v = (hall[3] if far else hall[1])
        a, b = ((x0, v), (x1, v)) if far else ((x1, v), (x0, v))
        door_ajar(B, "in." + id, a, b, h, id, "hall", hinge if far else 1 - hinge)
    panels(B, (hall[0], hall[1], hall[2], hall[3]), top, 3.2, 4.0, lu=1.2, lv=0.3, lm=3000)
    mid = (hall[1] + hall[3]) / 2
    shut_in(B, "end.w", hall, "W", mid, h, "hall", 1.7)
    shut_in(B, "end.e", hall, "E", mid, h, "hall", 1.7)
    walls_free = [(hall[0], way[0]), (way[1], hall[2])] if far else [(hall[0], hall[2])]
    i = 0
    for a, b in walls_free:                                  # closed rooms on the side without classrooms
        k = max(1, int((b - a) / 4.6))
        for j in range(k):
            c = a + (b - a) * (j + 0.5) / k
            if b - a < 2.6:
                continue
            shut_in(B, "shut.%d" % i, hall, s_near, c - 0.9, h, "hall")
            if (b - a) / k > 4.4:
                pinboard(B, hall, s_near, c + 1.0, h, ["poster%d" % (1 + (i + q) % 4) for q in range(3)], 1.9)
            i += 1
    for u, yaw in ((hall[0] + 0.12, 0), (hall[2] - 0.12, 180)):
        B.prop("exit_sign", u, mid, h + DOOR[1] + 0.14, yaw)
    B.prop("bin_grey", hall[2] - 0.5, hall[1] + 0.32 if far else hall[3] - 0.32, h, 90 if far else -90)

    # the outside
    B.door("%s:%d" % (s["id"], n), "swing", (-w2, 0.0), (w2, 0.0), h, height, (0.0, -1.0), "lobby", outside=True, name="Main entrance", leaf="leaf_glass", zone="main", level="ground", source=s.get("source", "photo"))
    for m, ox, oz, ob, ow, oh, ot in s.get("others", []):
        p = to((ox, oz))
        q = math.radians(90 - ob - (180 - bearing))
        o = (math.cos(q), math.sin(q))
        e = (-o[1] * ow / 2, o[0] * ow / 2)
        B.door("%s:%d" % (s["id"], m), "shut", (p[0] - e[0], p[1] - e[1]), (p[0] + e[0], p[1] + e[1]), oh, ot, o, "closed", outside=True, level="upper" if oh > h + 1.5 else "ground", source="photo")
    shell(B, ring, w2, h)
    extras(B, [([to(p) for p in q], h - 3 if lo is None else lo, h + 40 if hi is None else hi) for q, lo, hi in s.get("also", [])], (lob, hall, west, east), h)
    if not glass:                                            # the doorway, through whatever stands there
        B.opens.append([-w2, -0.6, h + 0.01, w2, IN + 0.06, h + height])
    for r in (lob, hall, west, east):                        # no part of the outside model stands in a room
        front = r[1] + (0.12 if glass else 0.02) if r is lob or (not far and r is not hall) else r[1] - 0.08
        B.opens.append([r[0] - 0.08, front, h - 0.3, r[2] + 0.08, r[3] + 0.08, top + 0.2])
    B.cuts += [list(c) for c in s.get("cuts", [])]
    return B


def extras(B, rows, rooms, h):
    """The building's other solid outlines (columns, wings, porches) stay solid, unless one runs through a room or the way in.
    rows: (ring, bottom, top)"""
    for r, lo, hi in rows:
        pts = [(p[0] + (q[0] - p[0]) * i / 12, p[1] + (q[1] - p[1]) * i / 12) for p, q in zip(r, r[1:] + r[:1]) for i in range(12)]
        mid = ((rooms[0][0] + rooms[0][2]) / 2, (rooms[0][1] + rooms[0][3]) / 2)
        if inside(r, mid) or any(u0 - 0.3 < p[0] < u1 + 0.3 and v0 - 0.3 < p[1] < v1 + 0.3 for u0, v0, u1, v1 in rooms for p in pts):
            continue
        if hi > h + 0.1 and any(abs(p[0]) < 1.3 and -2.5 < p[1] < 0.6 for p in pts):
            continue
        B.stops(r, lo, hi, closed=True)


def furnish(B, r, h, top, w2, way, sofa, glass):
    u0, v0, u1, v1 = r
    for k, u in ((-1, u0), (1, u1)):                         # a group of seats on each side of the way in
        a = u - k * 1.0
        if abs(a) < w2 + 1.2:
            continue
        v = v0 + 2.0
        B.prop("table_low", a - k * 0.25, v + 0.15, h, 12 * k)
        B.prop("lounge_round", a - k * 0.15, v + 1.2, h, -92 + 8 * k, sofa)
        B.prop("lounge_round", a - k * 0.35, v - 0.95, h, 88 - 9 * k, sofa)
        B.prop("planter", u - k * 0.6, v0 + 0.55 if not glass else v1 - 0.6, h, 20 * k)
    if glass and u1 - u0 > 18:
        for u in (u0 + 6.2, u1 - 4.6):
            B.prop("table_cafe", u, (v0 + v1) / 2, h, 20)
            for q in range(3):
                t = math.radians(20 + 120 * q)
                B.prop("chair_shell", u + 0.72 * math.cos(t), (v0 + v1) / 2 + 0.72 * math.sin(t), h, 200 + 120 * q, 0)
    pinboard(B, r, "N", (u0 + way[0]) / 2, h, ["poster2", "map", "poster4"], min(2.0, way[0] - u0 - 0.3)) if way[0] - u0 > 1.2 else None
    if u1 - way[1] > 1.9:
        B.prop("screen_70", (u1 + way[1]) / 2, v1 - 0.03, h + 1.25, -90)
    B.prop("poster_stand", max(u0 + 0.5, way[0] - 0.45), v1 - 0.6, h, -70)   # beside the way to the hallway, not in it
    B.prop("bin_grey", min(u1 - 0.4, way[1] + 0.4), v1 - 0.32, h, -90)
    B.prop("exit_sign", 0, (0.1 if glass else v0 + 0.05), h + 2.3 if glass else h + 2.35, 90)
    panels(B, (u0 + 0.3, v0 + 0.3, u1 - 0.3, v1 - 0.2), top, 3.0, 2.6, lm=3200, k=3600)


def shell(B, ring, w2, h):
    """The whole outer wall, open at the door: this file takes the place of the building's solid outline."""
    best = None
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        L = math.dist(p, q)
        if L < 0.02:
            continue
        e = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        a, b = sorted((c * w2 - p[0]) * e[0] + (0 - p[1]) * e[1] for c in (-1, 1))
        off = abs(-p[0] * e[1] + p[1] * e[0])
        if off < 0.8 and abs(e[0]) > 0.95 and a > -0.35 and b < L + 0.35 and (best is None or off < best[0]):
            best = (off, i, a, b)
    if best is None:
        raise ValueError("%s: the door stands in no outer wall" % B.name)
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        L = math.dist(p, q)
        if L < 0.02:
            continue
        e = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        P = lambda s: (p[0] + e[0] * s, p[1] + e[1] * s)
        for a, b in ([(0.0, max(0.0, best[2])), (min(L, best[3]), L)] if i == best[1] else [(0.0, L)]):
            if b - a > 0.01:
                B.stop(P(a), P(b), h - 3, h + 40)
        if i == best[1]:
            B.stop(P(max(0.0, best[2])), P(min(L, best[3])), h + 2.6, h + 40)
