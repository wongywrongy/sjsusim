"""Places to park: along the curb where the street has a parking lane, and in the mapped lots."""
from collections import defaultdict

import geo
import tracks

CURB_LENGTH, CURB_WIDTH = 6.7, 2.4        # a parallel space, 22 ft
DAYLIGHT = 6.1                            # California AB 413: no parking within 20 ft before a crosswalk
BUS_BAY = 13.0
STALL_WIDTH, STALL_DEPTH = 2.7, 5.5       # a 90 degree stall
AISLE_HALF = 3.2


def curb(R, walk_lines):
    out = []
    foot = geo.Grid(20.0)
    for i, pts in enumerate(walk_lines):
        for a, b in zip(pts, pts[1:]):
            foot.add(i, geo.bounds([a, b]))

    def on_walk(spot):
        """Would the car stand on a mapped sidewalk or crosswalk? Then a turn lane or a wider curb took the parking lane."""
        box = corners(spot, 0.3)
        return any(geo.crossings(box + [box[0]], walk_lines[i]) for i in foot.near(geo.bounds(box)))

    lines = tracks.beside(R)
    near = geo.Grid(20.0)
    for i, (pts, _, _) in enumerate(lines):
        for a, b in zip(pts, pts[1:]):
            near.add(i, geo.bounds([a, b]))

    def shifted(p, d, edge):
        """Parked cars keep off a bike track or access lane beside the street: inside it where there is room, else beyond.
        p lies on the drawn line, d points to the curb, edge is where the last lane ends. None: no parking here."""
        best = None
        for i in near.near(geo.grow((*p, *p), 11.0)):
            pts, half, park = lines[i]
            got, _, q = geo.nearest(pts, p)
            t = (q[0] - p[0]) * d[0] + (q[1] - p[1]) * d[1]
            if 2.0 < t < 11.0 and got < t + 0.5 and (best is None or t < best[0]):
                best = (t, half, park)
        if best is None:
            return edge + CURB_WIDTH / 2
        t, half, park = best
        if t - half - edge >= CURB_WIDTH - 0.3:
            return edge + (t - half - edge) / 2
        return t + half + 0.2 + CURB_WIDTH / 2 if park else None

    lanes = [(v["points"], v["width"]) for _, v in sorted(R.lanes.items())]
    ways = geo.Grid(20.0)
    for i, (pts, _) in enumerate(lanes):
        for a, b in zip(pts, pts[1:]):
            ways.add(i, geo.bounds([a, b]))

    def on_lane(p):
        return any(geo.nearest(lanes[i][0], p)[0] < CURB_WIDTH / 2 + lanes[i][1] / 2 - 0.45 for i in ways.near(geo.grow((*p, *p), 3.5)))

    def second_road(p, i, out_d):
        """Is this the strip between the two halves of a divided street?"""
        for k in sorted(roads.near(geo.grow((*p, *p), 14.0))):
            c = R.chains[k]
            if k == i or not c.street or c.name != R.chains[i].name:
                continue
            far, s, q = geo.nearest(c.pts, p)
            if not 1.0 < s < geo.length(c.pts) - 1.0:        # off its end, not beside it
                continue
            split = not c.section.lanes(-1, "car") and not R.chains[i].section.lanes(-1, "car")
            if far < c.half() + 2.0 or split and far < 14.0 and (q[0] - p[0]) * out_d[0] + (q[1] - p[1]) * out_d[1] > 0:
                return True
        return False

    roads = geo.Grid(20.0)
    for i, c in enumerate(R.chains):
        for a, b in zip(c.pts, c.pts[1:]):
            roads.add(i, geo.bounds([a, b]))

    bus = [(n, R.m.nodes[n]) for n, t in sorted(R.m.ntags.items()) if t.get("highway") == "bus_stop" or t.get("public_transport") == "platform"]
    for i, c in enumerate(R.chains):
        if R.internal(i) or not c.street:
            continue
        L = geo.length(c.pts)
        s0, s1 = R.cuts[(i, 0)] + DAYLIGHT - 1.0, L - R.cuts[(i, 1)] - DAYLIGHT + 1.0
        for end, side in ((c.a, 0), (c.b, 1)):
            if end in R.ends_as and R.ends_as[end] == "edge":
                if side == 0:
                    s0 = 0.5
                else:
                    s1 = L - 0.5
        n = int((s1 - s0) // CURB_LENGTH)
        if n < 1:
            continue
        pad = (s1 - s0 - n * CURB_LENGTH) / 2
        for strip, off in c.section.placed():
            if strip.use != "park":
                continue
            side, sign = ("l", -1) if off < 0 else ("r", 1)
            edge = abs(off) - strip.width / 2
            for k in range(n):
                s = s0 + pad + (k + 0.5) * CURB_LENGTH
                d = geo.heading(c.pts, s, 4.0)
                out_d = (-d[1] * sign, d[0] * sign)
                p = geo.at(c.pts, s)
                x = shifted(p, out_d, edge)
                if x is None:
                    continue
                p = (p[0] + out_d[0] * x, p[1] + out_d[1] * x)
                if not R.m.inside(p) or R.obs.at(p):
                    continue
                if any(geo.dist(p, q) < BUS_BAY for _, q in bus) or on_lane(p) or second_road(p, i, out_d):
                    continue
                if strip.dir < 0:
                    d = (-d[0], -d[1])
                spot = {"id": "w%d.%s%s%d" % (c.main_way(), c.a, side, k), "p": p, "d": d, "kind": "curb", "way": c.main_way(),
                        "half": (CURB_LENGTH / 2, CURB_WIDTH / 2), "guessed": ["kind"] if c.section.park_guessed else []}
                if not on_walk(spot):
                    out.append(spot)
    return out


def corners(s, shrink=0.0):
    (x, z), (dx, dz) = s["p"], s["d"]
    a, b = s["half"][0] - shrink, s["half"][1] - shrink
    return [(x + dx * i * a - dz * j * b, z + dz * i * a + dx * j * b) for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))]


def overlap(p, q):
    """Do two convex quads overlap?"""
    for poly in (p, q):
        for i in range(4):
            a, b = poly[i], poly[(i + 1) % 4]
            n = (b[1] - a[1], a[0] - b[0])
            u = [v[0] * n[0] + v[1] * n[1] for v in p]
            w = [v[0] * n[0] + v[1] * n[1] for v in q]
            if max(u) <= min(w) + 1e-9 or max(w) <= min(u) + 1e-9:
                return False
    return True


def lots(R, walk_lines):
    """Stalls at a right angle on both sides of every aisle inside a mapped surface lot."""
    m = R.m
    polys = []
    for a in m.areas:
        if a["kind"] != "parking":
            continue
        t = a.get("tags", {})
        if t.get("parking") in ("multi-storey", "underground", "rooftop", "street_side"):
            continue
        polys.append((a["id"], [[tuple(p) for p in a["polygon"]["outer"]]] + [[tuple(p) for p in h] for h in a["polygon"].get("holes", [])]))
    lanes = geo.Grid(15.0)
    roads = [(c.pts, c.half()) for i, c in enumerate(R.chains)]
    for k, (pts, _) in enumerate(roads):
        lanes.add(k, geo.bounds(pts))
    foot = geo.Grid(15.0)
    for k, w in enumerate(walk_lines):
        foot.add(k, geo.bounds(w))
    made = []
    taken = geo.Grid(10.0)
    count = defaultdict(int)
    for i, c in enumerate(R.chains):
        if c.street or c.sub == "driveway" or not any(k["chain"] == i for k in R.lanes.values()):
            continue
        L = geo.length(c.pts)
        for side in (-1, 1):
            line = geo.offset(c.pts, side * (AISLE_HALF + STALL_DEPTH / 2))
            LL = geo.length(line)
            n = int(LL // STALL_WIDTH)
            pad = (LL - n * STALL_WIDTH) / 2
            for k in range(n):
                s = pad + (k + 0.5) * STALL_WIDTH
                p = geo.at(line, s)
                d = geo.heading(line, s, 2.0)
                d = (-d[1] * side, d[0] * side)      # nose in, away from the aisle
                spot = {"p": p, "d": d, "half": (STALL_DEPTH / 2, STALL_WIDTH / 2), "kind": "lot", "guessed": ["x", "z", "bearingDeg"]}
                box = corners(spot)
                lot = next((a for a, poly in polys if all(geo.in_poly(q, poly) for q in corners(spot, 0.6))), None)
                if lot is None or any(R.obs.at(q) for q in box):
                    continue
                b = geo.bounds(box)
                clash = False
                for q in lanes.near(geo.grow(b, 4.0)):
                    pts, half = roads[q]
                    if any(geo.nearest(pts, v)[0] < min(half, 3.0) - 0.3 for v in box) or geo.crossings(box + [box[0]], pts):
                        clash = True
                        break
                if not clash:
                    clash = any(geo.crossings(box + [box[0]], walk_lines[q]) for q in foot.near(b))
                if not clash:
                    small = corners(spot, 0.12)
                    clash = any(overlap(small, corners(made[q], 0.12)) for q in taken.near(b))
                if clash:
                    continue
                taken.add(len(made), b)
                spot["id"] = "%s.w%d.%s%s%d" % (lot, c.main_way(), c.a, "l" if side < 0 else "r", k)
                count[lot] += 1
                made.append(spot)
    return made
