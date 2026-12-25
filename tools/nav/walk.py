"""Builds the walk graph: public/data/nav/walk.json. Pure standard library.

Every mapped sidewalk, path, crosswalk, stair and paseo outdoors, cut where it meets a building (that place is a door),
joined across plazas, and made into one connected graph. Edge ids are "w<way>.<node it starts at>", so adding a door
or a path never renames the others.
"""
import heapq
import math
from collections import defaultdict

import geo
from osm import clip

WALK = ("footway", "path", "pedestrian", "steps")
#: the same widths pipeline/rules.py gives paths.json, for ways outside its box
WIDTH = {"sidewalk": 2.4, "crossing": 3.0, "traffic_island": 2.0, "access_aisle": 1.5}
WIDTH_KIND = {"footway": 2.5, "path": 1.5, "pedestrian": 7.0, "steps": 2.5, "service": 2.0, "cycleway": 2.0}
SNAP = 3.0            # two line ends this close were meant to touch
LINK = 30.0           # longest link made up to join a loose part


def key_str(k):
    return "n%d" % k if isinstance(k, int) else k


class Walk:
    def __init__(self, m, obstacles, R):
        self.m, self.obs, self.R = m, obstacles, R
        self.notes = defaultdict(list)
        self.xz, self.edges = {}, {}
        self.at_node = defaultdict(set)
        self.entries = []        # where a walkway meets a building: the first source of doors
        self.at_edge = set()     # nodes where a walkway leaves the area
        self.door_at = {}        # node -> door id
        self.roads = geo.Grid(25.0)
        for i, c in enumerate(R.chains):
            self.roads.add(i, geo.bounds(c.pts))
        self.fences = geo.Grid(25.0)
        self.fence_lines = []
        for w in sorted(m.ways):
            t = m.ways[w][1]
            if t.get("barrier") in ("fence", "wall", "hedge", "retaining_wall", "guard_rail", "handrail") and not t.get("highway"):
                self.fences.add(len(self.fence_lines), geo.bounds(m.line(w)))
                self.fence_lines.append(m.line(w))
        self.pieces()
        self.plazas()

    # ---------- edges ----------

    def add(self, way, a, b, pts, kind, width, guessed=(), junction=None, phase=None, name=None):
        eid = name or "%s.%s" % (way, key_str(a) if isinstance(a, str) else a)
        k = 2
        while eid in self.edges:
            eid = "%s.%s_%d" % (way, a, k)
            k += 1
        self.edges[eid] = {"id": eid, "way": way, "a": a, "b": b, "points": pts, "kind": kind, "width": width, "guessed": list(guessed), "junction": junction, "phase": phase}
        self.xz.setdefault(a, pts[0])
        self.xz.setdefault(b, pts[-1])
        self.at_node[a].add(eid)
        self.at_node[b].add(eid)
        return eid

    def remove(self, eid):
        e = self.edges.pop(eid)
        for n in (e["a"], e["b"]):
            self.at_node[n].discard(eid)
        return e

    def split(self, eid, s, key):
        """Puts a node on an edge, s meters along. Near an end the end itself is used."""
        e = self.edges[eid]
        L = geo.length(e["points"])
        if s < 0.35:
            return e["a"]
        if s > L - 0.35:
            return e["b"]
        self.remove(eid)
        self.xz[key] = geo.at(e["points"], s)
        first = self.add(e["way"], e["a"], key, geo.cut(e["points"], 0, s), e["kind"], e["width"], e["guessed"], e["junction"], e["phase"], name=eid)
        second = self.add(e["way"], key, e["b"], geo.cut(e["points"], s, L), e["kind"], e["width"], e["guessed"], e["junction"], e["phase"])
        for q in (first, second):
            self.edges[q]["mid"] = e.get("mid")
        return key

    def walkable(self, w):
        nodes, t = self.m.ways[w]
        k = t.get("highway")
        if k not in WALK or t.get("area") == "yes" or t.get("foot") in ("no",) or t.get("indoor") in ("yes", "room", "corridor"):
            return False
        if t.get("access") == "no" and t.get("foot") is None:
            return False
        levels = {x.strip() for x in t.get("level", "0").split(";")}
        if "0" not in levels or t.get("bridge") not in (None, "no") and t.get("layer", "0") != "0":
            return False
        return not (t.get("layer", "0").lstrip("-").isdigit() and int(t.get("layer", "0")) > 0)

    def style(self, w):
        t = self.m.ways[w][1]
        k = t["highway"]
        foot = t.get("footway")
        p = self.m.paths.get("w%d" % w)
        width = p["width"] if p else WIDTH.get(foot, WIDTH_KIND[k]) if k == "footway" else WIDTH_KIND[k]
        guessed = [] if t.get("width") else ["width"]
        incline = t.get("incline", "").rstrip("%")
        steep = incline.lstrip("-").replace(".", "", 1).isdigit() and abs(float(incline)) >= 4.5
        if k == "steps":
            kind = "steps"
        elif foot == "crossing" or t.get("path") == "crossing" or t.get("pedestrian") == "crossing":
            kind = "crossing"
        elif t.get("ramp") == "yes" or t.get("ramp:wheelchair") == "yes" or foot == "ramp" or steep:
            kind = "ramp"
        elif foot == "sidewalk":
            kind = "sidewalk"
        else:
            kind = "path"
        return kind, width, guessed

    def pieces(self):
        m, R = self.m, self.R
        ways = [w for w in sorted(m.ways) if self.walkable(w)]
        uses = defaultdict(int)
        for w in ways:
            nodes = m.ways[w][0]
            for i, n in enumerate(nodes):
                uses[n] += 2 if i in (0, len(nodes) - 1) else 1
        self.uses = uses
        plaza_nodes = {n for w in m.ways if m.ways[w][1].get("highway") == "pedestrian" and m.ways[w][1].get("area") == "yes" for n in m.ways[w][0]}
        for w in ways:
            nodes = m.ways[w][0]
            kind, width, guessed = self.style(w)
            pts = [m.nodes[n] for n in nodes]
            stations = [0.0]
            for i in range(1, len(pts)):
                stations.append(stations[-1] + geo.dist(pts[i - 1], pts[i]))
            L = stations[-1]
            if L < 0.05:
                continue
            inside = [] if m.passage(w) or m.underground(w) else [x for x in self.obs.spans(pts) if x[1] - x[0] > 0.3]
            # a way can meet one building several times: number the visits
            name = {}
            for a, b, bid in inside:
                again = sum(1 for x in name.values() if x[0] == bid)
                name[(a, b)] = (bid, "w%d:%s" % (w, bid) + (".%d" % (again + 1) if again else ""))
            keep, s = [], 0.0
            for a, b, bid in inside:
                if a > s:
                    keep.append((s, a))
                s = max(s, b)
                for q, end in ((a, a > 0.05), (b, b < L - 0.05)):
                    if end:
                        self.entries.append({"building": bid, "p": geo.at(pts, q), "way": w, "node": name[(a, b)][1] + ("a" if q == a else "b"), "through": b - a, "kind": kind})
            if s < L:
                keep.append((s, L))
            for s0, s1 in keep:
                if s1 - s0 < 0.3:
                    continue
                stops = [(st, n) for st, n in zip(stations, nodes) if s0 - 1e-6 <= st <= s1 + 1e-6 and (uses[n] > 1 or n in plaza_nodes or st in (0.0, L))]
                if not stops or stops[0][0] > s0 + 1e-6:
                    stops.insert(0, (s0, next(v[1] for x, v in name.items() if abs(x[1] - s0) < 1e-6) + "b"))
                if stops[-1][0] < s1 - 1e-6:
                    stops.append((s1, next(v[1] for x, v in name.items() if abs(x[0] - s1) < 1e-6) + "a"))
                for (a, na), (b, nb) in zip(stops, stops[1:]):
                    if b - a > 0.02:
                        self.piece(w, geo.cut(pts, a, b), na, nb, kind, width, guessed)

    def piece(self, w, pts, a, b, kind, width, guessed):
        """One stretch between graph nodes: clipped to the area, and split where it crosses a road."""
        m = self.m
        for k, (part, own_a, own_b) in enumerate(clip(pts, m.edge)):
            na = a if own_a else "w%d.e%d" % (w, k)
            nb = b if own_b else "w%d.f%d" % (w, k)
            for n, own in ((na, own_a), (nb, own_b)):
                if not own:
                    self.at_edge.add(n)
            for x, p in ((na, part[0]), (nb, part[-1])):
                self.xz[x] = p
            self.over_roads("w%d" % w, part, na, nb, kind, width, guessed, w)

    def over_roads(self, way, pts, na, nb, kind, width, guessed, w):
        R = self.R
        if self.m.underground(w):
            self.add(way, na, nb, pts, "path" if kind == "crossing" else kind, width, guessed)
            return
        hits = []        # (distance along, half width of the road there, node)
        L = geo.length(pts)
        for i in self.roads.near(geo.bounds(pts)):
            c = R.chains[i]
            for s in geo.crossings(pts, c.pts):
                p = geo.at(pts, s)
                node = next((n for n in (c.a, c.b) if geo.dist(R.xz[n], p) < 1.0 and n in R.walk_lines), None)
                # width is measured square to the road; a slanted walkway needs longer to get across
                d, e = geo.heading(c.pts, geo.nearest(c.pts, p)[1], 2.0), geo.heading(pts, s, 2.0)
                sin = max(0.4, abs(d[0] * e[1] - d[1] * e[0]))
                hits.append((s, c.half() / sin, node, i))
        hits = [h for h in hits if (h[0] > 0.1 or kind == "crossing") and (h[0] < L - 0.1 or kind == "crossing")]
        hits.sort(key=lambda h: (h[0], -h[1], str(h[2])))
        if kind == "crossing":
            jid, phase, mid = self.obeys([h for h in hits])
            self.edges[self.add(way, na, nb, pts, kind, width, guessed, jid, phase)]["mid"] = mid
            return
        spans = []
        for s, h, n, i in hits:
            if spans and s - h <= spans[-1][1]:
                spans[-1] = (spans[-1][0], max(spans[-1][1], s + h), spans[-1][2] + [(s, h, n, i)])
            else:
                spans.append((s - h, s + h, [(s, h, n, i)]))
        s, start = 0.0, na
        for a, b, group in spans:
            a, b = max(0.0, a - 0.2), min(L, b + 0.2)
            tag = next((str(g[2]) for g in group if g[2] is not None), "%s.%d" % (way, group[0][3]))
            ka, kb = "%s-" % tag, "%s+" % tag
            while ka in self.xz or kb in self.xz:
                ka, kb = ka + "'", kb + "'"
            if a - s > 0.5:
                self.xz[ka] = geo.at(pts, a)
                self.add(way, start, ka, geo.cut(pts, s, a), kind, width, guessed)
            else:
                a, ka = s, start
            if L - b <= 0.5:
                b, kb = L, nb
            else:
                self.xz[kb] = geo.at(pts, b)
            jid, phase, mid = self.obeys(group)
            self.edges[self.add(way, ka, kb, geo.cut(pts, a, b), "crossing", width, guessed + ["kind"], jid, phase)]["mid"] = mid
            s, start = b, kb
        if start != nb:
            self.add(way, start, nb, geo.cut(pts, s, L), kind, width, guessed)

    def obeys(self, hits):
        """(junction, phase, crossing node) a crosswalk belongs to, from the road nodes it passes."""
        best = None
        for s, h, n, i in hits:
            c = self.R.chains[i]
            j = self.R.where.get(n) if n is not None else None
            if j is None and self.R.internal(i):
                j = self.R.where.get(c.a)
            if j is None:
                continue
            rank = (not c.street, n is None, s)
            if best is None or rank < best[0]:
                best = (rank, j, n)
        if best is None:
            return None, None, None
        j = self.R.junctions[best[1]]
        phase = j.get("walk_phase", {}).get(best[2]) if j["control"] == "signal" else None
        return best[1], phase, best[2]

    # ---------- plazas ----------

    def plazas(self):
        """Joins the walkways that end at an open plaza by straight lines across it, as few as keep detours short."""
        self.plaza_polys = []
        for a in self.m.areas:
            if a["kind"] == "pedestrian":
                self.plaza_polys.append((a["id"], [[tuple(p) for p in a["polygon"]["outer"]]] + [[tuple(p) for p in h] for h in a["polygon"].get("holes", [])]))
        for aid, poly in sorted(self.plaza_polys):
            own = set(self.m.ways[int(aid[1:])][0]) if aid[0] == "w" and int(aid[1:]) in self.m.ways else set()
            box = geo.grow(geo.bounds(poly[0]), 1.0)
            inside = []
            for n in sorted(self.xz, key=str):
                if not self.at_node.get(n):
                    continue
                p = self.xz[n]
                if box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3] and (n in own or geo.in_poly(p, poly) or geo.ring_dist(p, poly[0])[0] < 0.6):
                    inside.append(n)
            pairs = []
            for i, a in enumerate(inside):
                for b in inside[i + 1:]:
                    d = geo.dist(self.xz[a], self.xz[b])
                    if 0.5 < d < 70:
                        pairs.append((d, a, b))
            pairs.sort(key=lambda x: (x[0], str(x[1]), str(x[2])))
            for d, a, b in pairs:
                if self.reach(a, b, d * 1.35) is not None:
                    continue
                if self.sees(self.xz[a], self.xz[b], poly):
                    self.add(aid, a, b, [self.xz[a], self.xz[b]], "open", 4.0, ["points", "width"], name="%s.%s-%s" % (aid, a, b))

    def sees(self, p, q, poly):
        L = geo.dist(p, q)
        n = max(2, int(L / 1.5))
        for i in range(1, n):
            v = geo.lerp(p, q, i / n)
            if not geo.in_poly(v, poly) and min(geo.ring_dist(v, r)[0] for r in poly) > 0.4:
                return False
        return self.obs.inside_length([p, q]) < 0.05

    # ---------- distances ----------

    def reach(self, a, b, limit):
        """Walking distance from a to b if it is under the limit, else None."""
        best, heap = {a: 0.0}, [(0.0, str(a), a)]
        while heap:
            d, _, n = heapq.heappop(heap)
            if n == b:
                return d
            if d > best[n]:
                continue
            for eid in sorted(self.at_node[n]):
                e = self.edges[eid]
                o = e["b"] if e["a"] == n else e["a"]
                nd = d + geo.length(e["points"])
                if nd <= limit and nd < best.get(o, math.inf):
                    best[o] = nd
                    heapq.heappush(heap, (nd, str(o), o))
        return None

    def parts(self):
        """Connected parts, the biggest first."""
        seen, out = set(), []
        for n in sorted(self.at_node, key=str):
            if n in seen or not self.at_node[n]:
                continue
            todo, got = [n], {n}
            while todo:
                for eid in self.at_node[todo.pop()]:
                    e = self.edges[eid]
                    for o in (e["a"], e["b"]):
                        if o not in got:
                            got.add(o)
                            todo.append(o)
            seen |= got
            out.append(got)
        out.sort(key=lambda s: (-len(s), min(str(x) for x in s)))
        return out

    # ---------- links ----------

    def index(self):
        g = geo.Grid(15.0)
        for eid in self.edges:
            g.add(eid, geo.bounds(self.edges[eid]["points"]))
        return g

    def free(self, pts, skip=(), fences=True):
        """May a made-up link run here? Not through buildings, over roads or through fences."""
        if self.obs.inside_length(pts, skip) > 0.05:
            return False
        b = geo.bounds(pts)
        for i in self.roads.near(b):
            if geo.crossings(pts, self.R.chains[i].pts):
                return False
        return not fences or not any(geo.crossings(pts, self.fence_lines[k]) for k in self.fences.near(b))

    def closest(self, p, grid, radius, ok, start=None, fences=True):
        """Nearest place on the graph that can be walked to in a straight line: (distance, edge, s, point)."""
        found = []
        for eid in grid.near((p[0] - radius, p[1] - radius, p[0] + radius, p[1] + radius)):
            if eid not in self.edges or not ok(eid):
                continue
            e = self.edges[eid]
            if e["kind"] in ("crossing", "steps"):
                continue
            d, s, q = geo.nearest(e["points"], p)
            if d <= radius:
                found.append((round(d, 4), eid, s, q))
        found.sort()
        for d, eid, s, q in found[:40]:
            if d < 0.02 or self.free((start or []) + [p, q], fences=fences):
                return d, eid, s, q
        return None

    def join(self, reals=()):
        """Ties loose parts to the main one, and loose ends to the line they stop just short of."""
        # 1. ends that stop short
        grid = self.index()
        for n in sorted(self.at_node, key=str):
            if len(self.at_node[n]) != 1 or n in self.at_edge or n in self.door_at:
                continue
            mine = next(iter(self.at_node[n]))
            near = {q for x in (self.edges[mine]["a"], self.edges[mine]["b"]) for q in self.at_node[x]}
            hit = self.closest(self.xz[n], grid, SNAP, lambda e: e not in near)
            if hit:
                self.link(n, hit, "w0")
                grid = self.index()
        # 2. parts that hang on a driveway or parking aisle: people walk along it
        self.along_roads()
        # 3. whatever is still loose gets the shortest straight link that is clear
        tried = set()
        while True:
            parts = self.parts()
            todo = [p for p in parts[1:] if min(str(x) for x in p) not in tried]
            if not todo:
                break
            part = todo[0]
            tried.add(min(str(x) for x in part))
            grid = self.index()
            mine = {e for n in part for e in self.at_node[n]}
            best = None
            for n in sorted(part, key=str):
                hit = self.closest(self.xz[n], grid, LINK, lambda e: e not in mine)
                if hit and (best is None or hit[0] < best[1][0]):
                    best = (n, hit)
            if best:
                self.link(best[0], best[1], "w0")
                tried = set()

    def link(self, n, hit, way):
        d, eid, s, q = hit
        k = self.split(eid, s, "%s~" % key_str(n))
        if k != n and d > 0.02:
            self.add(way, n, k, [self.xz[n], self.xz[k]], "path", 2.0, ["points", "width"], name="link.%s" % key_str(n))
        elif k != n:
            self.add(way, n, k, [self.xz[n], self.xz[k]], "path", 2.0, ["width"], name="link.%s" % key_str(n))

    def along_roads(self):
        """Service roads are walkable where walkways end on them."""
        R = self.R
        graph = defaultdict(list)
        for i, c in enumerate(R.chains):
            if c.street:
                continue
            graph[c.a].append((c.b, i, 0))
            graph[c.b].append((c.a, i, 1))
        done = set()
        for n in sorted(self.at_node, key=str):
            if n not in graph or not self.at_node[n]:
                continue
            if len(self.at_node[n]) > 1 and n not in self.loose():
                continue
            # shortest way along service roads to another place where a walkway touches them
            best, heap, back = {n: 0.0}, [(0.0, str(n), n)], {}
            goal = None
            while heap:
                d, _, x = heapq.heappop(heap)
                if d > best[x]:
                    continue
                if x != n and self.at_node.get(x) and self.reach(n, x, 400.0) is None:
                    goal = x
                    break
                for y, i, side in graph[x]:
                    nd = d + geo.length(R.chains[i].pts)
                    if nd < 200 and nd < best.get(y, math.inf):
                        best[y] = nd
                        back[y] = (x, i, side)
                        heapq.heappush(heap, (nd, str(y), y))
            while goal is not None and goal != n:
                x, i, side = back[goal]
                if i not in done:
                    done.add(i)
                    c = R.chains[i]
                    self.add("w%d" % c.main_way(), x, goal, list(c.out(side)), "path", 2.0, ["kind", "width"])
                goal = x

    def loose(self):
        if not hasattr(self, "_loose"):
            parts = self.parts()
            self._loose = {n for p in parts[1:] for n in p}
        return self._loose

    # ---------- doors ----------

    def connect_doors(self, doors):
        """Every door becomes a node, tied to the walkway people would take."""
        for d in doors:
            node = d.get("node")
            if node in self.xz and self.at_node.get(node):
                self.door_at[node] = d["id"]
                d["p_node"] = node
        for d in doors:
            if "p_node" in d:
                continue
            node = "door:" + d["id"]
            self.xz[node] = d["p"]
            grid = self.index()
            n = geo.from_bearing(d["bearing"])
            lead = self.way_out(d["p"], n, 75.0 if d.get("rise") else 18.0)
            made = None
            main = self.parts()[0]
            ok = lambda e: self.edges[e]["a"] in main and self.edges[e]["way"] != "door"  # noqa: E731
            for fences in (True, False):
                for step in (0.6, 1.5, 3.0, 5.0, 8.0):
                    o = lead[-1]
                    p = (o[0] + n[0] * step, o[1] + n[1] * step)
                    if self.obs.inside_length([(o[0] + n[0] * 0.1, o[1] + n[1] * 0.1), p]) > 0.05:
                        break
                    hit = self.closest(p, grid, 45.0, ok, fences=fences)
                    if hit and (made is None or hit[0] + step < made[0] - 3.0):
                        made = (hit[0] + step, p, hit)
                if made:
                    break
            if made is None:
                path = self.around(lead[-1], n, grid, ok)
                if path is None:
                    self.notes["door without a way to it"].append((d["id"], d["source"], "%.1f %.1f" % d["p"]))
                    self.xz.pop(node)
                    continue
                pts, eid, s = path
                pts = lead[:-1] + pts
            else:
                _, p, (dd, eid, s, q) = made
                pts = lead[:1] + [p, q]
            k = self.split(eid, s, "%s~" % node)
            pts = geo.clean(pts[:-1] + [self.xz[k]], 0.05)
            if len(pts) < 2:
                pts = [d["p"], self.xz[k]]
            width = max(1.5, min(3.0, d["width"]))
            if d.get("rise"):
                # an outside stair, two meters along for each meter up, that ends where the outline does
                foot = geo.length(lead) if len(lead) > 1 else 0.0
                L = geo.length(pts)
                run = min(2 * d["rise"], L - 0.5)
                foot = min(max(foot, run), L)
                stops = [(0.0, foot - run, "path"), (foot - run, foot, "steps"), (foot, L, "path")]
                stops = [x for x in stops if x[1] - x[0] > 0.3]
                at = node
                for i, (a, b, kind) in enumerate(stops):
                    to = k if i == len(stops) - 1 else "%s.%d" % (node, i + 1)
                    self.xz.setdefault(to, geo.at(pts, b))
                    self.add("door", at, to, geo.cut(pts, a, b if to != k else L), kind, width, ["kind", "points", "width"], name="door.%s%s" % (d["id"], ".%d" % i if i else ""))
                    at = to
            else:
                self.add("door", node, k, pts, "path", width, ["points", "width"], name="door.%s" % d["id"])
            self.door_at[node] = d["id"]
            d["p_node"] = node

    def way_out(self, p, n, far):
        """[door] or [door, place where you leave the outline]: model doors stand back under overhangs and in porches."""
        t = 0.1
        while t < far:
            q = (p[0] + n[0] * t, p[1] + n[1] * t)
            if self.obs.at(q) is None and self.obs.at((q[0] + n[0] * 0.5, q[1] + n[1] * 0.5)) is None:
                return [p] if t < 0.3 else [p, q]
            t += 0.25
        return [p]

    def around(self, p, n, grid, ok, cell=0.75, half=60):
        """Way round corners: shortest path on a fine raster that keeps out of buildings and off the roads."""
        start = (p[0] + n[0] * 0.8, p[1] + n[1] * 0.8)
        to = lambda c: (start[0] + c[0] * cell, start[1] + c[1] * cell)  # noqa: E731
        blocked = {}

        def bad(c):
            if c not in blocked:
                q = to(c)
                hit = self.obs.at(q) is not None
                if not hit:
                    for i in self.roads.near((q[0], q[1], q[0], q[1])):
                        ch = self.R.chains[i]
                        if ch.street and geo.nearest(ch.pts, q)[0] < ch.half():
                            hit = True
                            break
                blocked[c] = hit
            return blocked[c]

        best, heap, back = {(0, 0): 0.0}, [(0.0, (0, 0))], {}
        while heap:
            d, c = heapq.heappop(heap)
            if d > best[c]:
                continue
            q = to(c)
            for eid in sorted(grid.near(geo.grow((q[0], q[1], q[0], q[1]), 1.0))):
                if eid in self.edges and ok(eid) and self.edges[eid]["kind"] not in ("crossing", "steps"):
                    dd, s, v = geo.nearest(self.edges[eid]["points"], q)
                    if dd < 1.0:
                        pts = [v, q]
                        while c in back:
                            c = back[c]
                            pts.append(to(c))
                        pts.append(p)
                        return self.pull(pts[::-1]), eid, s
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    y = (c[0] + dx, c[1] + dz)
                    if y == c or abs(y[0]) > half / cell or abs(y[1]) > half / cell or bad(y) or self.obs.inside_length([q, to(y)]) > 0.02:
                        continue
                    nd = d + math.hypot(dx, dz) * cell
                    if nd < best.get(y, math.inf) - 1e-9:
                        best[y] = nd
                        back[y] = c
                        heapq.heappush(heap, (nd, y))
        return None

    def pull(self, pts):
        """Straightens a raster path."""
        out, i = [pts[0]], 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and self.obs.inside_length([pts[i], pts[j]]) > 0.02:
                j -= 1
            out.append(pts[j])
            i = j
        return out

    # ---------- finish ----------

    def finish(self, around=None):
        """Keeps the one connected graph that holds the doors; drops loose scraps and says so. `around` then bends the lines."""
        parts = self.parts()
        for part in parts[1:]:
            ids = sorted({e for n in part for e in self.at_node[n]})
            p = self.xz[min(part, key=str)]
            self.notes["not connected"].append((ids[0], "%d edges, %.0f m, at %.0f %.0f" % (len(ids), sum(geo.length(self.edges[e]["points"]) for e in ids), *p), [self.door_at[n] for n in part if n in self.door_at]))
            for e in ids:
                self.remove(e)
        self.bent = around() if around else (0, 0)
        # who drives over which crosswalk
        cross = [e for e in self.edges.values() if e["kind"] == "crossing"]
        grid = geo.Grid(15.0)
        for i, e in enumerate(cross):
            grid.add(i, geo.bounds(e["points"]))
        for t in self.R.turns.values():
            t["crosses"] = sorted(cross[i]["id"] for i in grid.near(geo.bounds(t["points"])) if geo.crossings(t["points"], cross[i]["points"]))
