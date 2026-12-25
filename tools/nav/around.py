"""Walking lines go around what stands on them: lamps, bike racks, meters, benches, bins and tree trunks.

The map draws a walkway as one line and a lamp as one point, and often one is on the other. Here every line keeps CLEAR
meters from the side of a thing. Where there is no room for that it takes less, down to what a body needs. Things are
read from the game's own files, so a new lamp in points.json moves the line at the next build. Pure standard library.
"""
import heapq
import math

import geo
from osm import load_json, ROOT

CLEAR = (0.6, 0.45, 0.37)     # wanted, and what it falls back to where it is tight; the player is 0.35 m in radius
RAMP = 4.0                    # a detour starts and ends this far before and after the thing; things in a row make one detour
DRIFT = 0.9                   # beyond this distance from the mapped line, every meter costs more
MOVE = 2.5                    # a graph node is moved at most this far
WALL = 0.4                    # a detour bends no closer to a wall than this
SIDES = 12
#: radius in meters of what stands on the ground, by kind in points.json (src/nature/furniture/layout.ts)
SIZE = {"street_lamp": 0.2, "street_light": 0.2, "parking_meter": 0.12, "signal_pole": 0.2, "bench": 0.45, "waste_basket": 0.31,
        "post_box": 0.35, "recycling": 0.35, "table": 0.96, "bike_rack": 0.43}
#: the same for the campus props (public/models/nature/furniture/campus_props.json)
PROP_SIZE = {"path_bollard_light": 0.14, "round_planter": 0.44, "precast_bin": 0.31, "recycling_bin": 0.29}
HOOP = 0.9                    # spacing of the hoops of a rack, as src/nature/furniture/place.ts sets them


def things(W):
    """[(x, z, radius, id)] of everything solid that stands outdoors on the ground."""
    out = []
    grid = W.index()
    for p in load_json("public/data/points.json"):
        t = p["tags"]
        if p["kind"] not in SIZE or t.get("indoor", "no") != "no" or t.get("level", "0") != "0" or t.get("location") in ("underground", "roof", "indoor"):
            continue
        r, spots = SIZE[p["kind"]], [(p["x"], p["z"])]
        if p["kind"] == "bike_rack":
            # a row of hoops along the nearest walkway
            n = int(t["capacity"]) if t.get("capacity", "").isdigit() else 6
            n = max(1, min(10, (n + 1) // 2))
            near = min(((geo.nearest(W.edges[e]["points"], spots[0])[:2], e) for e in grid.near(geo.grow((p["x"], p["z"], p["x"], p["z"]), 15.0))), default=None)
            d = geo.heading(W.edges[near[1]]["points"], near[0][1], 1.0) if near else (1.0, 0.0)
            spots = [(p["x"] + d[0] * HOOP * (i - (n - 1) / 2), p["z"] + d[1] * HOOP * (i - (n - 1) / 2)) for i in range(n)]
        out += [(x, z, r, p["id"]) for x, z in spots]
    props = "public/models/nature/furniture/campus_props.json"
    if (ROOT / props).exists():
        out += [(p["x"], p["z"], PROP_SIZE.get(p["kind"], 0.21), p["id"]) for p in load_json(props)["items"]]
    for t in load_json("public/data/trees.json"):
        # a trunk is about 1/30 as thick as the tree is tall; feather palms are stout
        r = 0.5 if t.get("species") == "palm_date" else min(0.6, max(0.1, 0.0175 * t["height"]))
        out.append((t["x"], t["z"], r, "tree %.1f %.1f" % (t["x"], t["z"])))
    return sorted(out)


class Around:
    def __init__(self, W):
        self.W = W
        self.things = things(W)
        self.grid = geo.Grid(8.0)
        for i, (x, z, _, _) in enumerate(self.things):
            self.grid.add(i, (x, z, x, z))

    def near(self, pts, reach):
        return [self.things[i] for i in sorted(self.grid.near(geo.grow(geo.bounds(pts), reach)))]

    def hits(self, pts, clear):
        """Things closer to the line than they may be."""
        return [t for t in self.near(pts, 1.6) if geo.nearest(pts, t[:2])[0] < t[2] + clear - 0.004]

    def in_street(self, p):
        for i in self.W.roads.near((p[0], p[1], p[0], p[1])):
            c = self.W.R.chains[i]
            if c.street and geo.nearest(c.pts, p)[0] < c.half() - 0.1:
                return True
        return False

    def at_wall(self, p):
        """Is this spot inside a building, or closer to its wall than a body is wide?"""
        near = self.W.obs.grid.near(geo.grow((p[0], p[1], p[0], p[1]), WALL))
        return self.W.obs.at(p) is not None or any(geo.ring_dist(p, r)[0] < WALL for k in near for poly in self.W.obs.items[k]["polys"] for r in poly)

    def open(self, a, b, clear, block, street):
        """May the line run straight from a to b?"""
        if any(geo.seg_dist((x, z), a, b)[0] < r + clear - 0.002 for x, z, r, _ in block):
            return False
        if self.W.obs.inside_length([a, b]) > 0.02:
            return False
        if street and any(self.in_street(geo.lerp(a, b, k / 4)) for k in range(5)):
            return False
        return not any(geo.crossings([a, b], self.W.fence_lines[k]) for k in self.W.fences.near(geo.bounds([a, b])))

    @staticmethod
    def ring(t, clear):
        r = (t[2] + clear) / math.cos(math.pi / SIDES) + 0.005
        return [(t[0] + r * math.cos(2 * math.pi * k / SIDES), t[1] + r * math.sin(2 * math.pi * k / SIDES)) for k in range(SIDES)]

    def way(self, part, clear, block, street):
        """Shortest line from one end of `part` to the other that keeps clear of the things in `block`, or None."""
        spots = [part[0], part[-1]] + [p for p in part[1:-1] if all(geo.dist(p, q[:2]) >= q[2] + clear for q in block)]
        spots += [p for t in block for p in self.ring(t, clear) if all(geo.dist(p, q[:2]) >= q[2] + clear - 0.002 for q in block) and not self.at_wall(p)]
        best, back, heap, done = {0: 0.0}, {}, [(0.0, 0)], set()
        while heap:
            d, i = heapq.heappop(heap)
            if i in done:
                continue
            done.add(i)
            if i == 1:
                out = [spots[1]]
                while i in back:
                    i = back[i]
                    out.append(spots[i])
                return out[::-1]
            for j in range(1, len(spots)):
                if j in done:
                    continue
                far = max(geo.nearest(part, geo.lerp(spots[i], spots[j], k))[0] for k in (0.5, 1.0))
                nd = d + geo.dist(spots[i], spots[j]) * (1 + max(0.0, far - DRIFT))
                if nd < best.get(j, math.inf) - 1e-9 and self.open(spots[i], spots[j], clear, block, street):
                    best[j] = nd
                    back[j] = i
                    heapq.heappush(heap, (nd, j))
        return None

    # ---------- the graph ----------

    def fixed(self, n):
        W = self.W
        return n in W.door_at or n in W.at_edge or any(W.edges[e]["kind"] == "steps" for e in W.at_node[n])

    def below(self, e):
        w = e["way"][1:]
        return w.isdigit() and int(w) in self.W.m.ways and self.W.m.underground(int(w))

    def move_nodes(self):
        W = self.W
        moved = 0
        for n in sorted(W.at_node, key=str):
            edges = [W.edges[e] for e in sorted(W.at_node[n])]
            p = W.xz[n]
            if not edges or not self.hits([p, p], CLEAR[0]) or self.fixed(n) or any(self.below(e) for e in edges):
                continue
            street = not self.in_street(p)
            arms = [e["points"][1] if e["a"] == n else e["points"][-2] for e in edges]
            arms = [q for q in arms if self.W.obs.inside_length([p, q]) <= 0.02]
            for clear in CLEAR:
                near = self.near([p, p], MOVE + 1.6)
                spots = [q for t in near for q in self.ring(t, clear) if geo.dist(p, q) <= MOVE and all(geo.dist(q, u[:2]) >= u[2] + clear - 0.002 for u in near)]
                spots = [(round(geo.dist(p, q), 4), q) for q in spots if not self.at_wall(q) and self.open(p, q, 0.0, [], street) and all(W.obs.inside_length([q, u]) <= 0.02 for u in arms)]
                if spots:
                    q = min(spots)[1]
                    W.xz[n] = q
                    for e in edges:
                        if e["a"] == n:
                            e["points"] = [q] + e["points"][1:]
                        if e["b"] == n:
                            e["points"] = e["points"][:-1] + [q]
                    moved += 1
                    break
        return moved

    def bend(self, e):
        """Detours in one edge. -> did it change"""
        pts, street = e["points"], e["kind"] != "crossing"
        for clear in CLEAR:
            hits = self.hits(pts, clear)
            if not hits:
                return pts is not e["points"] and self.keep(e, pts)
            L = geo.length(pts)
            n = max(2, int(L / 0.1))
            blocked = [any(geo.dist(q, t[:2]) < t[2] + clear for t in hits) for q in (geo.at(pts, L * k / n) for k in range(n + 1))]
            spans = []
            for k, b in enumerate(blocked):
                if b:
                    s0, s1 = max(0.0, L * k / n - RAMP), min(L, L * k / n + RAMP)
                    if spans and s0 <= spans[-1][1]:
                        spans[-1][1] = s1
                    else:
                        spans.append([s0, s1])
            out, at = [], 0.0
            for s0, s1 in spans:
                a, b = geo.at(pts, s0), geo.at(pts, s1)
                part = geo.cut(pts, s0, s1)
                # a door or a stair stays where it is, whatever stands beside it
                block = [t for t in self.near(part, 4.0) if all(geo.dist(q, t[:2]) >= t[2] + clear for q in (a, b))]
                way = self.way(part, clear, block, street and not any(self.in_street(q) for q in part))
                if s0 > at:
                    out += geo.cut(pts, at, s0)
                out += way or part
                at = s1
            if at < L:
                out += geo.cut(pts, at, L)
            new = geo.clean(out, 0.01) if spans else pts
            if len(new) > 1:
                pts = [e["points"][0]] + new[1:-1] + [e["points"][-1]]
        return pts is not e["points"] and self.keep(e, pts)

    def keep(self, e, pts):
        if pts == e["points"]:
            return False
        e["points"] = pts
        return True

    def run(self):
        W = self.W
        nodes, bent = self.move_nodes(), 0
        W.bent_lines = []
        for eid in sorted(W.edges):
            e = W.edges[eid]
            if e["kind"] == "steps" or self.below(e):
                continue
            if self.bend(e):
                bent += 1
                W.bent_lines.append(e["points"])
            for t in self.hits(e["points"], CLEAR[-1] - 0.02):
                W.notes["too tight to walk around"].append((eid, t[3], "%.2f m" % (geo.nearest(e["points"], t[:2])[0] - t[2])))
        return nodes, bent
