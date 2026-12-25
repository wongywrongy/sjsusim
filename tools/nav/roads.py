"""Builds the lane graph: public/data/nav/roads.json. Pure standard library.

1. pieces()   the parts of each road a car can really use: inside the area, outdoors, not behind a bollard or gate
2. chains()   pieces joined where nothing changes, split where roads meet, where the lanes change and where people cross
3. Clusters   the nodes that make up one junction (a crossing and a stop line belong to the junction beside them)
4. lanes      parallel to the drawn line, ending at the stop line
5. turns      every legal way across a junction, lane to lane
6. control    signals, stop signs, who yields; signal phases
7. parking    spots along the curb and in lots
"""
import math
from collections import defaultdict
from itertools import combinations

import geo
from coords import r
from osm import STREETS, clip
import section as sec

WALKWAYS = ("footway", "path", "pedestrian", "steps", "cycleway")
#: from the middle of a crosswalk to the end of the lane: half the crosswalk, then the gap to the stop line
CROSS_HALF, STOP_GAP = 1.5, 1.2
WALK_SPEED = 1.07   # m/s, the 3.5 ft/s signal timing assumes (MUTCD 4I.06)


def key_order(k):
    return (1, 0, k) if isinstance(k, str) else (0, k, "")


class Chain:
    """A stretch of road between two graph nodes, with one cross-section all along."""

    def __init__(self, a, b, pts, section, way, tags):
        self.a, self.b, self.pts, self.section = a, b, pts, section
        self.ways = [(way, geo.length(pts))]
        self.kind, self.name = tags["highway"], tags.get("name")
        self.speed, self.speed_guess = sec.speed(tags)
        self.way_a = self.way_b = way
        self.marks = []       # (distance, node) of tagged nodes on the line
        self.sub = tags.get("service")

    def flip(self):
        self.a, self.b, self.pts = self.b, self.a, self.pts[::-1]
        self.section = self.section.reversed()
        self.ways = self.ways[::-1]
        self.way_a, self.way_b = self.way_b, self.way_a
        L = geo.length(self.pts)
        self.marks = [(L - s, n) for s, n in reversed(self.marks)]

    def join(self, o):
        """Appends o, which starts where self ends."""
        L = geo.length(self.pts)
        self.pts = self.pts + o.pts[1:]
        self.marks += [(L + s, n) for s, n in o.marks]
        self.ways += o.ways
        # what is painted at the end of a lane is what counts
        self.section = sec.Section(self.section.strips, self.section.shift, o.section.forward, self.section.backward,
                                   self.section.guessed, self.section.park_guessed, self.section.shared)
        self.b, self.way_b = o.b, o.way_b

    def same(self):
        return (self.kind, self.name, self.sub, round(self.speed, 3), self.speed_guess, self.section.key())

    def main_way(self):
        total = defaultdict(float)
        for w, L in self.ways:
            total[w] += L
        return min(total, key=lambda w: (-total[w], w))

    @property
    def street(self):
        return self.kind in STREETS

    def out(self, side):
        """The line seen from one end, walking away from it. side 0 = from a, 1 = from b."""
        return self.pts if side == 0 else self.pts[::-1]

    def half(self):
        return self.section.total() / 2


class Roads:
    def __init__(self, m, obstacles):
        self.m, self.obs = m, obstacles
        self.notes = defaultdict(list)     # what was left out or adjusted, for the report
        self.ends_as = {}                  # node -> 'edge' (goes on outside the area) | 'mouth' (into a garage) | 'gate'
        self.walk_lines = {}               # crossing node -> [(line, half its width)] of the walkways that pass over it
        self.pieces()
        self.make_chains()
        self.cluster()
        self.make_lanes()
        self.make_junctions()
        self.prune()

    # ---------- 1. pieces ----------

    def pieces(self):
        m = self.m
        self.runs = []
        inner = set()       # nodes of the parts of garages under cover
        for w in sorted(m.ways):
            t = m.ways[w][1]
            if t.get("highway") == "service" and (m.underground(w) or t.get("indoor") == "yes"):
                inner.update(m.ways[w][0])
        mouths = inner | {n for n, t in m.ntags.items() if t.get("amenity") == "parking_entrance"}
        for w in sorted(m.ways):
            nodes, tags = m.ways[w]
            if tags.get("highway") not in STREETS and tags.get("highway") != "service":
                continue
            why = m.cars(w)
            if why:
                self.notes["closed"].append((w, why))
                continue
            if tags["highway"] == "service" and (m.underground(w) or tags.get("indoor") == "yes"):
                self.notes["inside a garage"].append((w, ""))
                continue
            verts = [(n, m.nodes[n]) for n in nodes]
            # a barrier splits the way; the two sides no longer touch
            runs, cur = [], []
            for i, (n, p) in enumerate(verts):
                if m.blocks_cars(n):
                    self.notes["barrier"].append((w, n))
                    if cur:
                        cur.append(("%d/%da" % (n, w), p))
                        runs.append(cur)
                        self.ends_as[cur[-1][0]] = "gate"
                    cur = [("%d/%db" % (n, w), p)]
                    self.ends_as[cur[0][0]] = "gate"
                else:
                    cur.append((n, p))
            if len(cur) > 1:
                runs.append(cur)
            for run in runs:
                self.trim(run, w, tags, mouths)

    def trim(self, run, w, tags, mouths):
        """Keeps what lies inside the area and outside buildings."""
        m = self.m
        pts = [p for _, p in run]
        stations, s = [], 0.0
        for i, p in enumerate(pts):
            s += geo.dist(pts[i - 1], p) if i else 0.0
            stations.append(s)
        total = s
        keep = [(0.0, total, None, None)]
        through = m.passage(w) or str(w) in m.overrides.get("passage", {})
        if not through:
            for a, b, bid in self.obs.spans(pts):
                if b - a < 0.6:
                    continue        # a corner clipped by the drawing, not a way in
                nxt = []
                for k in keep:
                    if b <= k[0] or a >= k[1]:
                        nxt.append(k)
                        continue
                    if a - k[0] > 1.0:
                        nxt.append((k[0], a, k[2], "mouth"))
                    if k[1] - b > 1.0:
                        nxt.append((b, k[1], "mouth", k[3]))
                keep = nxt
                self.notes["cut at a building"].append((w, bid))
        n_cut = 0
        for s0, s1, f0, f1 in keep:
            verts = [(geo.at(pts, s0), None, s0)] if f0 else []
            verts += [(p, k, st) for (k, p), st in zip(run, stations) if s0 - 1e-6 <= st <= s1 + 1e-6]
            if f1:
                verts.append((geo.at(pts, s1), None, s1))
            line = [v[0] for v in verts]
            by_point = {}
            for p, k, _ in verts:
                if k is not None:
                    by_point[p] = k
            for part, _, _ in clip(line, m.edge):
                out = []
                for i, p in enumerate(part):
                    k = by_point.get(p)
                    if k is None:
                        k = "%d.%d" % (w, n_cut)
                        n_cut += 1
                        on_edge = min(abs(p[0] - m.edge[0]), abs(p[0] - m.edge[2]), abs(p[1] - m.edge[1]), abs(p[1] - m.edge[3])) < 0.01
                        self.ends_as[k] = "edge" if on_edge else "mouth"
                    elif k in mouths and i in (0, len(part) - 1):
                        self.ends_as.setdefault(k, "mouth")
                    out.append((k, p))
                if geo.length(part) > 1.0:
                    self.runs.append([out, w, tags])

    # ---------- 2. chains ----------

    def find_crossings(self):
        """Marks the places where a walkway passes over a road, adding a vertex where the map has none."""
        m = self.m
        on_run = defaultdict(list)
        for i, (run, w, tags) in enumerate(self.runs):
            for k, _ in run:
                on_run[k].append(i)
        lines = []
        for w in sorted(m.ways):
            nodes, t = m.ways[w]
            if t.get("highway") in WALKWAYS and t.get("area") != "yes" and not m.underground(w) and t.get("bridge") is None \
                    and not (t.get("highway") == "cycleway" and t.get("foot") == "no"):
                lines.append((w, nodes, t))
        touching = defaultdict(list)
        for w, nodes, t in lines:
            for i, n in enumerate(nodes):
                if n in on_run:
                    touching[n].append((w, i, len(nodes)))
        for n in sorted(touching):
            arms = sum(1 if i in (0, c - 1) else 2 for _, i, c in touching[n])
            tagged = m.ntags.get(n, {}).get("highway") == "crossing" or "crossing" in m.ntags.get(n, {})
            foot = [x for x in touching[n] if m.ways[x[0]][1]["highway"] != "cycleway"]
            if (arms >= 2 and foot) or tagged:
                self.walk_lines[n] = [(m.line(w), self.half_walk(w)) for w, _, _ in (foot or touching[n])]
        grid = geo.Grid(20.0)
        for i, (run, w, tags) in enumerate(self.runs):
            grid.add(i, geo.bounds([p for _, p in run]))
        for w, nodes, t in lines:
            if t["highway"] == "cycleway":
                continue
            line = [m.nodes[n] for n in nodes]
            for i in sorted(grid.near(geo.bounds(line))):
                run, rw, rtags = self.runs[i]
                pts = [p for _, p in run]
                for k, s in enumerate(geo.crossings(pts, line)):
                    p = geo.at(pts, s)
                    if any(q in nodes and geo.dist(m.nodes[q], p) < 1.0 for q, _ in run if not isinstance(q, str)):
                        continue
                    if s < 0.5 or s > geo.length(pts) - 0.5:
                        continue
                    key = "%d.x%d.%d" % (rw, w, k)
                    at, d = 0, 0.0
                    for j in range(1, len(pts)):
                        d += geo.dist(pts[j - 1], pts[j])
                        if d >= s:
                            at = j
                            break
                    run.insert(at, (key, p))
                    pts = [q for _, q in run]
                    self.walk_lines[key] = [(line, self.half_walk(w))]

    def make_chains(self):
        self.find_crossings()
        m = self.m
        uses = defaultdict(int)
        for run, _, _ in self.runs:
            for i, (k, _) in enumerate(run):
                uses[k] += 2 if i in (0, len(run) - 1) else 1
        node = lambda k: uses[k] >= 2 or k in self.walk_lines  # noqa: E731
        self.xz = {}
        chains = []
        for run, w, tags in self.runs:
            section = sec.read(tags, m.overrides["section"].get(str(w)))
            start = 0
            for i in range(1, len(run)):
                if not node(run[i][0]) and i < len(run) - 1:
                    continue
                part = run[start:i + 1]
                pts = [p for _, p in part]
                if geo.length(pts) > 0.05:
                    c = Chain(part[0][0], part[-1][0], pts, section, w, tags)
                    s = 0.0
                    for j, (k, p) in enumerate(part):
                        s += geo.dist(pts[j - 1], p) if j else 0.0
                        t = m.ntags.get(k, {}) if not isinstance(k, str) else {}
                        if t.get("highway") in ("traffic_signals", "stop", "give_way"):
                            c.marks.append((s, k))
                    chains.append(c)
                    self.xz[c.a], self.xz[c.b] = pts[0], pts[-1]
                start = i
        # join two chains where nothing but the way id changes
        ends = defaultdict(list)
        for c in chains:
            ends[c.a].append(c)
            ends[c.b].append(c)
        for k in sorted(ends, key=key_order):
            if len(ends[k]) != 2 or k in self.walk_lines or k in self.ends_as:
                continue
            c, o = ends[k]
            if c is o:
                continue
            if c.a == k:
                if o.b == k:
                    c, o = o, c
                elif all(s.dir != 1 or s.use == "park" for s in c.section.strips) or c.section.lanes(-1):
                    c.flip()
            if c.b != k:
                continue
            if o.a != k:
                if not o.section.lanes(-1):
                    continue
                o.flip()
            if c.same() != o.same():
                continue
            c.join(o)
            chains.remove(o)
            ends[o.b] = [c if x is o else x for x in ends[o.b]]
            del ends[k]
        chains.sort(key=lambda c: (c.main_way(), key_order(c.a), key_order(c.b)))
        self.chains = chains
        self.ends = defaultdict(list)
        for i, c in enumerate(chains):
            self.ends[c.a].append((i, 0))
            self.ends[c.b].append((i, 1))

    # ---------- 3. clusters ----------

    def real(self, n):
        return len(self.ends[n]) >= 3

    def geo_cut(self, n, end):
        """How far from node n the road `end` runs before it is clear of the other roads that meet there."""
        c = self.chains[end[0]]
        line = c.out(end[1])
        d = geo.heading(line, 0.0, 6.0)
        he, worst = c.half(), 0.0
        for o in self.ends[n]:
            if o == end:
                continue
            oc = self.chains[o[0]]
            od = geo.heading(oc.out(o[1]), 0.0, 6.0)
            cos = max(-1.0, min(1.0, d[0] * od[0] + d[1] * od[1]))
            ang = math.degrees(math.acos(cos))
            if ang > 150:
                continue
            clear = (oc.half() + he * cos) / max(math.sqrt(1 - cos * cos), 0.35)
            worst = max(worst, clear + (1.5 if c.street and oc.street else 0.6))
        return min(worst, 18.0)

    def cluster(self):
        parent = {n: n for n in self.ends}

        def find(n):
            while parent[n] != n:
                parent[n] = parent[parent[n]]
                n = parent[n]
            return n

        def union(a, b):
            a, b = find(a), find(b)
            if a != b:
                a, b = sorted((a, b), key=key_order)
                parent[b] = a

        order = sorted(self.ends, key=key_order)
        # crossings and lane changes right beside a junction belong to it
        claim = {}
        for n in order:
            if not self.real(n):
                continue
            for end in self.ends[n]:
                g = self.geo_cut(n, end)
                limit = g + (10.0 if self.chains[end[0]].street else 7.0)
                path, run, e = [], 0.0, end
                while True:
                    c = self.chains[e[0]]
                    run += geo.length(c.pts)
                    x = c.b if e[1] == 0 else c.a
                    if run > limit or self.real(x) or x in self.ends_as or x == n:
                        break
                    path.append(x)
                    if x in self.walk_lines or run <= g + 5.0:
                        for y in path:
                            if y not in claim or run < claim[y][0]:
                                claim[y] = (run, n, tuple(path))
                    nxt = [o for o in self.ends[x] if o[0] != e[0]]
                    if len(nxt) != 1:
                        break
                    e = nxt[0]
        for y in sorted(claim, key=key_order):
            union(claim[y][1], y)
        # junctions closer together than their own stop lines are one junction
        while True:
            groups = defaultdict(list)
            for n in order:
                groups[find(n)].append(n)
            self.groups = groups
            self.find = find
            self.measure()
            merged = False
            for i, c in enumerate(self.chains):
                if find(c.a) == find(c.b) or not c.street:
                    continue
                if c.a in self.ends_as or c.b in self.ends_as:
                    continue
                if geo.length(c.pts) < self.cuts[(i, 0)] + self.cuts[(i, 1)] + 4.0:
                    union(c.a, c.b)
                    merged = True
            for i, c in enumerate(self.chains):
                if not c.street and find(c.a) != find(c.b) and geo.length(c.pts) < 3.0 and not (c.a in self.ends_as or c.b in self.ends_as):
                    union(c.a, c.b)
                    merged = True
            if not merged:
                break

    def internal(self, i):
        c = self.chains[i]
        return self.find(c.a) == self.find(c.b) and geo.length(c.pts) < 45.0 and c.a != c.b

    def measure(self):
        """self.cuts[(chain, side)]: where the lanes end, as a distance from that end of the chain."""
        self.cuts = {}
        for g in self.groups:
            nodes = self.groups[g]
            reals = [n for n in nodes if self.real(n)]
            need = defaultdict(float)
            for n in reals:
                seen = {n: 0.0}
                todo = [(n, None, 0.0)]
                while todo:
                    x, g0, d = todo.pop(0)
                    for end in self.ends[x]:
                        first = g0 if g0 is not None else self.geo_cut(n, end)
                        if not self.internal(end[0]):
                            need[(x, end)] = max(need[(x, end)], first - d)
                            continue
                        c = self.chains[end[0]]
                        y = c.b if end[1] == 0 else c.a
                        L = d + geo.length(c.pts)
                        if y not in seen or L < seen[y] - 1e-9:
                            seen[y] = L
                            todo.append((y, first, L))
            for n in nodes:
                for end in self.ends[n]:
                    if self.internal(end[0]):
                        continue
                    cut = need[(n, end)]
                    if n in self.walk_lines:
                        cut = max(cut, CROSS_HALF + STOP_GAP)
                    elif not reals and len(self.ends[n]) == 2:
                        cut = max(cut, self.taper(n))
                    self.cuts[end] = 0.0 if n in self.ends_as else cut

    def taper(self, n):
        """Room to steer across where the lanes do not line up from one cross-section to the next."""
        (i, si), (j, sj) = self.ends[n]
        a, b = self.chains[i], self.chains[j]
        sa = a.section if si == 1 else a.section.reversed()
        sb = b.section if sj == 0 else b.section.reversed()
        worst = 0.0
        for d in (1, -1):
            la, lb = [o for _, o in sa.lanes(d)], [o for _, o in sb.lanes(d)]
            if la and lb:
                for o in la if len(la) < len(lb) else lb:
                    worst = max(worst, min(abs(o - q) for q in (lb if len(la) < len(lb) else la)))
        return min(9.0, max(1.0, 4.5 * worst))

    # ---------- 4. lanes ----------

    def make_lanes(self):
        """self.lanes: id -> lane; self.leg_lanes[(chain, side)] = ids leaving from / arriving at that end, driver's left first."""
        self.lanes = {}
        self.arriving, self.leaving = defaultdict(list), defaultdict(list)
        self.approach_line = {}
        for i, c in enumerate(self.chains):
            if self.internal(i):
                continue
            L = geo.length(c.pts)
            cut = [self.cuts[(i, 0)], self.cuts[(i, 1)]]
            stop = [max([cut[side]] + [d for d in self.stop_marks(i, side) if cut[side] - 1.0 < d < 22.0]) for side in (0, 1)]
            way = c.main_way()
            start_id = {1: c.a, -1: c.b}
            for d in (1, -1):
                s_in, s_out = (cut[0], stop[1]) if d == 1 else (cut[1], stop[0])
                for use in ("car", "bike"):
                    row = c.section.lanes(d, use)
                    ids = []
                    for k, (strip, off) in enumerate(row):
                        line = geo.offset(c.pts, off)
                        if not c.street and self.obs.inside_length(line) > self.obs.inside_length(c.pts) + 0.05:
                            # an aisle drawn close to a wall: squeeze the lane toward the drawn line
                            for f in (0.75, 0.5, 0.25, 0.0):
                                line = geo.offset(c.pts, off * f)
                                if self.obs.inside_length(line) <= self.obs.inside_length(c.pts) + 0.05:
                                    break
                        if d == -1:
                            line = line[::-1]
                        LL = geo.length(line)
                        a, b = self.clear(line, s_in, 2.0, c, d == 1), self.clear(line[::-1], s_out, CROSS_HALF + STOP_GAP - 0.3, c, d == -1)
                        room = LL - a - b
                        floor = min(1.5 if c.street else 1.2, LL * 0.4)
                        if room < floor:
                            f = (LL - floor) / (a + b)
                            a, b = a * f, b * f
                        pts = geo.simplify(geo.clean(geo.cut(line, a, LL - b)), 0.03)
                        lid = "w%d.%s%s%s%d" % (way, start_id[d], "f" if d == 1 else "b", "" if use == "car" else "b", k)
                        guess = list(c.section.guessed) + (["speed"] if c.speed_guess else [])
                        self.lanes[lid] = {
                            "id": lid, "way": "w%d" % way, "kind": c.kind, "name": c.name, "use": use, "points": pts,
                            "width": strip.width, "speed": c.speed if use == "car" else min(c.speed, 6.0), "guessed": guess, "chain": i, "dir": d, "k": k,
                            "marks": (c.section.forward if d == 1 else c.section.backward)[k] if use == "car" else None,
                        }
                        if use == "bike" and "speed" not in guess:
                            self.lanes[lid]["guessed"] = guess + ["speed"]
                        ids.append(lid)
                    for p, q in zip(ids, ids[1:]):
                        self.lanes[p]["right"], self.lanes[q]["left"] = q, p
                    a_side, b_side = (0, 1) if d == 1 else (1, 0)
                    self.leaving[(i, a_side)] += ids
                    self.arriving[(i, b_side)] += ids
                cars = [x for x in self.leaving[(i, 0 if d == 1 else 1)] if self.lanes[x]["use"] == "car"]
                bikes = [x for x in self.leaving[(i, 0 if d == 1 else 1)] if self.lanes[x]["use"] == "bike"]
                self.side_by_side(c, d, cars, bikes)

    def side_by_side(self, c, d, cars, bikes):
        """Neighbours by where they really lie, so a bike lane between two car lanes is the neighbour of both."""
        row = c.section.lanes(d, "car") + c.section.lanes(d, "bike")
        ids = cars + bikes
        order = sorted(range(len(ids)), key=lambda k: row[k][1] * d)
        for k in ids:
            self.lanes[k].pop("left", None)
            self.lanes[k].pop("right", None)
        for p, q in zip(order, order[1:]):
            self.lanes[ids[p]]["right"] = ids[q]
            self.lanes[ids[q]]["left"] = ids[p]

    def stop_marks(self, i, side):
        """Distances from this end to the stop lines and signals mapped on the way in."""
        c = self.chains[i]
        L = geo.length(c.pts)
        out = []
        for s, n in c.marks:
            t = self.m.ntags[n]
            way = t.get("direction") or t.get("traffic_signals:direction")
            d = s if side == 0 else L - s
            if d > 40 or d > L / 2 and d > 25:
                continue
            if way in ("forward", "backward"):
                # `forward` is the direction of the way the node sits on; our chains keep that direction unless flipped
                toward_b = (way == "forward") == self.same_direction(c, n)
                if toward_b != (side == 1):
                    continue
            elif d > L - d:
                continue
            out.append(d)
        return out

    def same_direction(self, c, n):
        for w, _ in c.ways:
            nodes = self.m.ways[w][0]
            if n in nodes:
                k = nodes.index(n)
                a = self.m.nodes[nodes[max(0, k - 1)]]
                b = self.m.nodes[nodes[min(len(nodes) - 1, k + 1)]]
                return geo.nearest(c.pts, a)[1] <= geo.nearest(c.pts, b)[1]
        return True

    def clear(self, line, cut, gap, c, at_a):
        """Pushes the end of a lane back until it stands clear of every crosswalk of its junction."""
        g = self.find(c.a if at_a else c.b)
        reach = cut + 9.0
        # a crosswalk drawn askew can pass just beyond the end of an outer lane
        back = geo.unit(line[1], line[0])
        longer = [(line[0][0] + back[0] * 5.0, line[0][1] + back[1] * 5.0)] + list(line)
        for n in self.groups[g]:
            for w, half in self.walk_lines.get(n, ()):
                if geo.dist(self.xz[n], line[0]) > 45:
                    continue
                for s in geo.crossings(longer, w):
                    s -= 5.0
                    if s <= reach and s + gap + half - CROSS_HALF > cut:
                        cut = s + gap + half - CROSS_HALF
        return cut

    def half_walk(self, w):
        """Half the width a crosswalk takes up: a promenade crosses a street at its full width."""
        p = self.m.paths.get("w%d" % w)
        return p["width"] / 2 if p and self.m.ways[w][1]["highway"] == "pedestrian" else CROSS_HALF

    # ---------- 5. turns ----------

    def legs(self, g):
        out = []
        for n in self.groups[g]:
            for end in self.ends[n]:
                if not self.internal(end[0]):
                    out.append((n, end))
        return out

    def path(self, g, a, b):
        """Shortest legal way through the junction from leg a to leg b as [(way, node, way)...], or None."""
        (na, ea), (nb, eb) = a, b
        ca, cb = self.chains[ea[0]], self.chains[eb[0]]
        wa = ca.way_a if ea[1] == 0 else ca.way_b
        wb = cb.way_a if eb[1] == 0 else cb.way_b
        best = {na: (0.0, [])}
        todo = [na]
        while todo:
            todo.sort(key=lambda n: (best[n][0], key_order(n)))
            n = todo.pop(0)
            if n == nb:
                break
            for i, side in self.ends[n]:
                if not self.internal(i):
                    continue
                c = self.chains[i]
                if not c.section.lanes(1 if side == 0 else -1):
                    continue
                y = c.b if side == 0 else c.a
                d = best[n][0] + geo.length(c.pts)
                if y not in best or d < best[y][0] - 1e-9:
                    ways = [w for w, _ in (c.ways if side == 0 else c.ways[::-1])]
                    best[y] = (d, best[n][1] + [(n, ways)])
                    todo.append(y)
        if nb not in best:
            return None
        seq = [wa]
        joints = []
        for n, ways in best[nb][1]:
            for w in ways:
                joints.append((seq[-1], n, w))
                seq.append(w)
                n = None
        joints.append((seq[-1], nb, wb))
        seq.append(wb)
        return best[nb][0], joints, seq

    def restrictions(self):
        out = []
        for rel in self.m.relations:
            t = rel.get("tags", {})
            kind = t.get("restriction")
            if t.get("type") != "restriction":
                continue
            if not kind or kind.startswith("no_right_turn_on_red"):
                self.notes["restriction not used"].append((rel["id"], kind or str({k: v for k, v in t.items() if k.startswith("restriction")})))
                continue
            role = lambda name: [(x["type"], x["ref"]) for x in rel["members"] if x["role"] == name]  # noqa: E731
            f, v, to = role("from"), role("via"), role("to")
            if f and v and to:
                out.append((kind, [x[1] for x in f], v, [x[1] for x in to], rel["id"]))
        return out

    def banned(self, joints, seq, uturn):
        for kind, f, via, to, rid in self.rules:
            if via[0][0] == "node":
                for w0, n, w1 in joints:
                    if w0 in f and n in [v[1] for v in via]:
                        if kind.startswith("no_") and w1 in to and (w0 != w1 or uturn):
                            self.used_rules.add(rid)
                            return True
                        if kind.startswith("only_") and w1 not in to and w1 != w0:
                            self.used_rules.add(rid)
                            return True
            else:
                flat = [w for i, w in enumerate(seq) if i == 0 or seq[i - 1] != w]
                vias = [v[1] for v in via]
                for i in range(len(flat) - len(vias) - 1):
                    if flat[i] in f and flat[i + 1:i + 1 + len(vias)] == vias and kind.startswith("no_") and flat[i + 1 + len(vias)] in to:
                        self.used_rules.add(rid)
                        return True
        return False

    def ray(self, ids, end):
        """Middle of a group of lanes at their start or end, and the way they point."""
        pts = [self.lanes[i]["points"][-1 if end else 0] for i in ids]
        line = self.lanes[ids[0]]["points"]
        h = geo.heading(line, geo.length(line) if end else 0.0, 3.0)
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)), h

    def make_junctions(self):
        self.rules, self.used_rules = self.restrictions(), set()
        self.turns, self.junctions, self.where = {}, {}, {}
        for g in sorted(self.groups, key=key_order):
            nodes = self.groups[g]
            legs = self.legs(g)
            if any(n in self.ends_as and self.ends_as[n] != "gate" for n in nodes):
                continue        # the road leaves the data here
            reals = [n for n in nodes if self.real(n)]
            name = sorted(reals or nodes, key=lambda n: (-len(self.ends[n]), key_order(n)))[0]
            jid = "n%s" % name
            c = [self.xz[n] for n in (reals or nodes)]
            j = {"id": jid, "x": sum(p[0] for p in c) / len(c), "z": sum(p[1] for p in c) / len(c), "legs": [], "nodes": nodes, "real": bool(reals)}
            for n, end in legs:
                arr = [x for x in self.arriving[end] if self.lanes[x]["use"] == "car"]
                dep = [x for x in self.leaving[end] if self.lanes[x]["use"] == "car"]
                line = self.chains[end[0]].out(end[1])
                d = geo.heading(line, min(self.cuts[end] + 2.0, geo.length(line)), 5.0)
                j["legs"].append({"node": n, "end": end, "in": arr, "out": dep, "chain": self.chains[end[0]], "bearing": geo.bearing(*d),
                                  "bike_in": [x for x in self.arriving[end] if self.lanes[x]["use"] == "bike"],
                                  "bike_out": [x for x in self.leaving[end] if self.lanes[x]["use"] == "bike"]})
                for x in self.arriving[end]:
                    self.lanes[x]["to"] = jid
                for x in self.leaving[end]:
                    self.lanes[x]["from"] = jid
            self.junctions[jid] = j
            for n in nodes:
                self.where[n] = jid
            for leg in j["legs"]:
                if leg["in"]:
                    self.turn_from(g, j, leg)
            self.feed(j)
            self.bike_turns(j)

    def turn_from(self, g, j, leg):
        moves = []
        _, h = self.ray(leg["in"], True)
        b0 = geo.bearing(*h)
        only = [o for o in j["legs"] if o["out"] and o is not leg]
        for o in j["legs"]:
            if not o["out"]:
                continue
            same = o is leg
            route = self.path(g, (leg["node"], leg["end"]), (o["node"], o["end"]))
            if route is None:
                continue
            _, ho = self.ray(o["out"], False)
            ang = geo.angle_diff(b0, geo.bearing(*ho))
            back = same or abs(ang) > 150
            if self.banned(route[1], route[2], back):
                j.setdefault("banned", []).append((leg["end"], o["end"]))
                continue
            if back:
                # California allows a U-turn at an open junction, but it takes a turning lane or a wide street to make one
                wide = leg["chain"].street and (len(leg["in"]) >= 2 or not same)
                if only and not (wide and j["real"]):
                    continue
                moves.append(["uturn", ang, o])
            else:
                moves.append(["straight" if abs(ang) <= 40 else "left" if ang < 0 else "right", ang, o])
        ahead = [x for x in moves if x[0] == "straight"]
        if len(ahead) > 1:
            # a fork: the road that keeps its name and direction is the one that goes straight on
            ahead.sort(key=lambda x: (x[2]["chain"].name != leg["chain"].name, STREETS.get(leg["chain"].kind, 0) != STREETS.get(x[2]["chain"].kind, 0), abs(x[1])))
            for x in ahead[1:]:
                x[0] = "left" if x[1] < ahead[0][1] else "right"
        if not moves:
            self.notes["nowhere to go"].append((leg["in"][0], j["id"]))
            return
        lanes = leg["in"]
        n = len(lanes)
        kinds = {k: [x for x in moves if x[0] == k] for k in ("left", "straight", "right", "uturn")}
        marks = [self.lanes[x]["marks"] for x in lanes]
        allowed = []
        if len([x for x in moves if x[0] != "uturn"]) <= 1:
            marks = [None] * n        # only one way on: the arrows are for a junction further ahead
        for i in range(n):
            m = {k for k in (marks[i] or ()) if kinds[k]}
            if not m:
                left_marked = any(q and "left" in q for q in marks)
                right_marked = any(q and "right" in q for q in marks)
                if kinds["straight"]:
                    m.add("straight")
                    if i == 0 and kinds["left"] and not left_marked:
                        m.add("left")
                    if i == n - 1 and kinds["right"] and not right_marked:
                        m.add("right")
                elif kinds["left"] and kinds["right"]:
                    if i < (n + 1) // 2 or n == 1:
                        m.add("left")
                    if i >= n // 2 or n == 1:
                        m.add("right")
                else:
                    m.update(k for k in ("left", "right") if kinds[k])
            if kinds["uturn"] and i == 0:
                m.add("uturn")
            allowed.append(m or {"uturn"})
        for k in ("left", "right"):
            if kinds[k] and not any(k in a for a in allowed):
                allowed[0 if k == "left" else n - 1].add(k)
        leg["allowed"] = allowed
        for kind, ang, o in moves:
            use = [i for i in range(n) if kind in allowed[i]]
            out = o["out"]
            if kind == "straight":
                pairs = self.line_up([lanes[i] for i in use], out)
            elif kind == "right":
                pairs = [(lanes[i], out[max(0, len(out) - 1 - q)]) for q, i in enumerate(reversed(use))]
            else:
                pairs = [(lanes[i], out[min(len(out) - 1, q)]) for q, i in enumerate(use)]
            for a, b in pairs:
                self.add_turn(j, a, b, kind, leg, o)

    def line_up(self, ins, outs):
        """Straight on: which lane continues as which, sideways movement kept small and no paths crossing."""
        n, k = len(ins), len(outs)
        if not n:
            return []
        lead = 0
        while lead < k and self.lanes[outs[lead]]["marks"] == frozenset(["left"]):
            lead += 1
        tail = 0
        while tail < k - lead and self.lanes[outs[k - 1 - tail]]["marks"] == frozenset(["right"]):
            tail += 1
        if k > n and k - lead - tail == n:
            return [(ins[i], outs[lead + i]) for i in range(n)]

        def side(a, b):
            p, q = self.lanes[a]["points"][-1], self.lanes[b]["points"][0]
            h = geo.heading(self.lanes[b]["points"], 0.0, 3.0)
            return abs((p[0] - q[0]) * h[1] - (p[1] - q[1]) * h[0])

        cost = [[side(a, b) for b in outs] for a in ins]
        if n <= k:
            pick = min(combinations(range(k), n), key=lambda c: (round(sum(cost[i][c[i]] for i in range(n)), 1), [-x for x in c]))
            return [(ins[i], outs[pick[i]]) for i in range(n)]
        # more lanes in than out: every way on gets its own lane, the others merge into the nearest
        pick = min(combinations(range(n), k), key=lambda c: (round(sum(cost[c[i]][i] for i in range(k)), 1), c))
        to = {pick[i]: i for i in range(k)}
        out = []
        for i in range(n):
            if i not in to:
                lo = max([to[q] for q in to if q < i], default=0)
                hi = min([to[q] for q in to if q > i], default=k - 1)
                to_i = min(range(lo, hi + 1), key=lambda q: cost[i][q])
            else:
                to_i = to[i]
            out.append((ins[i], outs[to_i]))
        return out

    def add_turn(self, j, a, b, kind, leg, o):
        tid = "%s>%s" % (a, b)
        if tid in self.turns:
            return
        pa, pb = self.lanes[a]["points"], self.lanes[b]["points"]
        ha = geo.heading(pa, geo.length(pa), 2.0)
        hb = geo.heading(pb, 0.0, 2.0)
        if kind == "uturn" and a != b and geo.dist(pa[-1], pb[0]) < 1.0:
            pts = [pa[-1], pb[0]] if geo.dist(pa[-1], pb[0]) > 0.02 else [pa[-1], (pa[-1][0] + ha[0] * 0.5, pa[-1][1] + ha[1] * 0.5), pb[0]]
        elif kind == "uturn":
            d = geo.dist(pa[-1], pb[0])
            k = max(3.0, d * 0.7)
            c1 = (pa[-1][0] + ha[0] * k, pa[-1][1] + ha[1] * k)
            c2 = (pb[0][0] - hb[0] * k, pb[0][1] - hb[1] * k)
            pts = []
            for i in range(9):
                t = i / 8
                w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
                pts.append(tuple(w[0] * pa[-1][q] + w[1] * c1[q] + w[2] * c2[q] + w[3] * pb[0][q] for q in (0, 1)))
        else:
            pts = geo.curve(pa[-1], ha, pb[0], hb)
        self.turns[tid] = {"id": tid, "junction": j["id"], "from": a, "to": b, "kind": kind, "points": pts, "leg": leg["end"], "exit": o["end"]}

    def feed(self, j):
        """A lane that starts here must be reachable: a pocket opens from the lane beside it."""
        fed = {t["to"] for t in self.turns.values() if t["junction"] == j["id"]}
        for o in j["legs"]:
            for q, b in enumerate(o["out"]):
                if b in fed:
                    continue
                into = [t for t in self.turns.values() if t["junction"] == j["id"] and t["to"] in o["out"]]
                rank = {"straight": 0, "right": 1, "left": 2, "uturn": 3}
                pick = sorted(into, key=lambda t: (rank[t["kind"]], abs(o["out"].index(t["to"]) - q), t["id"]))
                if not pick:
                    continue
                t = pick[0]
                leg = next(x for x in j["legs"] if x["end"] == t["leg"])
                self.add_turn(j, t["from"], b, t["kind"], leg, o)

    def bike_turns(self, j):
        for leg in j["legs"]:
            for a in leg["bike_in"]:
                h = geo.heading(self.lanes[a]["points"], geo.length(self.lanes[a]["points"]), 3.0)
                for o in j["legs"]:
                    if o is leg or not o["bike_out"]:
                        continue
                    b = o["bike_out"][-1]
                    ang = geo.angle_diff(geo.bearing(*h), geo.bearing(*geo.heading(self.lanes[b]["points"], 0.0, 3.0)))
                    if abs(ang) > 150 or -150 < ang < -40:
                        continue        # a left on a bike is made in two steps: straight on, then with the cross street
                    self.add_turn(j, a, b, "straight" if abs(ang) <= 40 else "right", leg, o)

    # ---------- 6. what is not connected ----------

    def prune(self):
        """Drops car lanes that cannot be reached or cannot be left, and says so."""
        while True:
            cars = {k for k, v in self.lanes.items() if v["use"] == "car"}
            nxt, prv = defaultdict(set), defaultdict(set)
            for t in self.turns.values():
                if t["from"] in cars:
                    nxt[t["from"]].add(t["to"])
                    prv[t["to"]].add(t["from"])
            outside_in = [k for k in cars if "from" not in self.lanes[k]]
            outside_out = {k for k in cars if "to" not in self.lanes[k]}

            def reach(start, step):
                seen, todo = set(start), list(start)
                while todo:
                    for y in step[todo.pop()]:
                        if y not in seen:
                            seen.add(y)
                            todo.append(y)
                return seen

            good = reach(outside_in, nxt) & reach(outside_out, prv)
            bad = cars - good
            if not bad:
                break
            for k in sorted(bad):
                self.notes["not connected"].append((k, "%s, %.0f m" % (self.lanes[k]["name"] or self.lanes[k]["kind"], geo.length(self.lanes[k]["points"]))))
                del self.lanes[k]
            for t in [t for t in self.turns if self.turns[t]["from"] in bad or self.turns[t]["to"] in bad]:
                del self.turns[t]
            for v in self.lanes.values():
                for s in ("left", "right"):
                    if v.get(s) in bad:
                        del v[s]
            for j in self.junctions.values():
                for leg in j["legs"]:
                    for s in ("in", "out"):
                        leg[s] = [x for x in leg[s] if x not in bad]
