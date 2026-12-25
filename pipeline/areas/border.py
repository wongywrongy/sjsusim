"""Where two areas meet: the higher one keeps its files, the lower one fits itself to them.

  heights   edge_heights(), before the build: on every node of a higher area's terrain the ground takes the height that area
            ships (its landmarks may have changed it), and the difference fades out over FADE meters. finish(): the terrain is
            cut to the area's own box. Its first row is the higher area's last row, to the centimeter.
  roads     finish(): the higher area has every road that touches its boundary, at full length. Of such a road the lower area
            keeps only what lies outside the higher terrain. The cut is made on the terrain's edge line, from the same map
            points, so it is the spot where the higher area's road leaves its terrain. All other roads stay whole.
  ground    finish(): lawns, plazas, walls, curbs and sidewalks the same way.
  ids       a piece of something the higher area also has is called <id>@<area>, so an id means one thing in the whole world.
"""
import json
from array import array

import areas as cfg

import coords

FADE = 8.0


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def shipped(area):
    """Heights of a built area in centimeters. -> function (x, z) of whole-meter nodes on its terrain."""
    import terrain16
    meta = read(area.public / "terrain.json")
    w, d, per_meter, q = terrain16.unpack((area.public / "terrain16.bin").read_bytes())
    x0, z0 = int(meta["minX"]), int(meta["minZ"])
    if meta["cell"] != 1.0 or per_meter != 100 or (w, d) != (meta["width"], meta["depth"]):
        raise SystemExit("%s: the terrain is not on the 1 m grid" % area.name)
    return lambda x, z: q[(z - z0) * w + (x - x0)]


def edge_heights(area, log=print):
    """Fit derived/ground_1m.f32 to the areas above. Run once, on a fresh raster."""
    meta = read(area.derived / "ground_1m.json")
    path = area.derived / "ground_1m.f32"
    a = array("f")
    a.frombytes(path.read_bytes())
    w, d, x0, z0 = meta["width"], meta["depth"], int(meta["minX"]), int(meta["minZ"])
    worst = 0.0
    for b in reversed(area.above):                      # the highest last, so it wins
        bx0, bz0, bx1, bz1 = (int(v) for v in b.terrain)
        if not cfg.overlap((bx0 - FADE, bz0 - FADE, bx1 + FADE, bz1 + FADE), (x0, z0, x0 + w - 1, z0 + d - 1)):
            continue
        height = shipped(b)
        before = array("f", a)
        for iz in range(d):
            z = z0 + iz
            cz = min(max(z, bz0), bz1)
            for ix in range(w):
                x = x0 + ix
                cx = min(max(x, bx0), bx1)
                far = max(abs(x - cx), abs(z - cz))
                if far >= FADE or not (x0 <= cx < x0 + w and z0 <= cz < z0 + d):
                    continue
                own = before[(cz - z0) * w + cx - x0]
                diff = height(cx, cz) / 100 + coords.Y0 - own
                a[iz * w + ix] = before[iz * w + ix] + diff * (1 - far / FADE)
                if far == 0 and (cx in (bx0, bx1) or cz in (bz0, bz1)):
                    worst = max(worst, abs(diff))
    path.write_bytes(a.tobytes())
    log("  ground fitted to %s; largest step on the shared edge was %.2f m" % (", ".join(b.name for b in area.above) or "nothing", worst))


def outside(points, box):
    """The pieces of a line that lie outside a box, cut exactly on its edge."""
    x0, z0, x1, z1 = box
    out, line = [], []

    def add(p):
        if not line or line[-1] != p:
            line.append(p)

    def close():
        if len(line) > 1:
            out.append(list(line))
        line.clear()

    for (ax, az), (bx, bz) in zip(points, points[1:]):
        lo, hi, edge_in, edge_out = 0.0, 1.0, None, None
        dx, dz = bx - ax, bz - az
        hit = True
        for p, q, edge in ((-dx, ax - x0, ("x", x0)), (dx, x1 - ax, ("x", x1)), (-dz, az - z0, ("z", z0)), (dz, z1 - az, ("z", z1))):
            if p == 0:
                hit = hit and q > 0
            elif p < 0 and q / p > lo:
                lo, edge_in = q / p, edge
            elif p > 0 and q / p < hi:
                hi, edge_out = q / p, edge

        def at(t, edge):
            x, z = coords.r(ax + t * dx, 2), coords.r(az + t * dz, 2)
            return [edge[1] if edge and edge[0] == "x" else x, edge[1] if edge and edge[0] == "z" else z]

        if not hit or lo >= hi:                         # the segment misses the inside of the box
            add([ax, az])
            add([bx, bz])
            continue
        if lo > 0:
            add([ax, az])
            add(at(lo, edge_in))
        close()
        if hi < 1:
            add(at(hi, edge_out))
            add([bx, bz])
    close()
    return out


def outside_polygon(poly, box):
    """The same for {"outer", "holes"}: [polygon]."""
    import shapely
    from shapely.geometry import Polygon
    import geom
    whole = shapely.make_valid(Polygon(poly["outer"], poly.get("holes") or []))
    out = []
    ring = lambda g, up: [list(p) for p in geom.orient(geom.clean_ring([(coords.r(x, 2), coords.r(z, 2)) for x, z in g.coords]), ccw_up=up)]  # noqa: E731
    for g in shapely.get_parts(shapely.difference(whole, shapely.box(*box))):
        if g.geom_type == "Polygon" and g.area > 0.05:
            q = {"outer": ring(g.exterior, True)}
            holes = [h for h in (ring(h, False) for h in g.interiors) if len(h) > 2]
            out.append({**q, "holes": holes} if holes else q)
    return sorted(out, key=lambda q: q["outer"])


def cut(items, area, taken, line_of):
    """Cut every feature that a higher area has too. -> (features, how many were cut, how many fell away)."""
    out, n_cut, gone = [], 0, 0
    for f in items:
        pieces, shared = [f], False
        for b in area.above:
            if f["id"] not in taken[b.name]:
                continue
            shared, left = True, []
            for q in pieces:
                pts = line_of(q)
                if pts is not None:
                    parts = outside(pts, b.terrain)
                    left += [{**q, "points": p} if "points" in q else {**q, "polygon": {"outer": p}} for p in parts]
                else:
                    left += [{**q, "polygon": p} for p in outside_polygon(q["polygon"], b.terrain)]
            pieces = left
        n_cut, gone = n_cut + shared, gone + (shared and not pieces)
        out += [{**q, "id": "%s@%s%s" % (f["id"], area.name, ".%d" % (k + 1) if k else "")} if shared else q for k, q in enumerate(pieces)]
    return out, n_cut, gone


def finish(area, log=print):
    """After every build: the terrain down to the area's box, shared roads and ground cut, nothing that a higher area owns."""
    import build
    write = lambda name, items: build.write_array(area.public / name, items)  # noqa: E731
    t = read(area.public / "terrain.json")
    h = array("f")
    h.frombytes((area.public / "terrain.bin").read_bytes())
    x0, z0, x1, z1 = (int(v) for v in area.terrain)
    if (t["minX"], t["minZ"], t["width"], t["depth"]) != (x0, z0, x1 - x0 + 1, z1 - z0 + 1):
        ix, w = x0 - int(t["minX"]), x1 - x0 + 1
        small = array("f")
        for iz in range(z0 - int(t["minZ"]), z1 - int(t["minZ"]) + 1):
            small.extend(h[iz * t["width"] + ix:iz * t["width"] + ix + w])
        build.Terrain(x0, z0, t["cell"], w, z1 - z0 + 1, small, t["source"]).write(area.public)
    ids = {n: {b.name: {f["id"] for f in read(b.public / n)} for b in area.above if (b.public / n).exists()} for n in ("paths.json", "areas.json", "points.json")}
    for n in ids:
        for b in area.above:
            ids[n].setdefault(b.name, set())
    paths, c1, g1 = cut(read(area.public / "paths.json"), area, ids["paths.json"], lambda f: f["points"])
    write("paths.json", paths)
    ground = [f for f in read(area.public / "areas.json") if f["kind"] != "campus"]
    ground, c2, g2 = cut(ground, area, ids["areas.json"], lambda f: f["polygon"]["outer"] if f.get("line") else None)
    write("areas.json", ground)
    have = set().union(*ids["points.json"].values()) if area.above else set()
    points = read(area.public / "points.json")
    mine = [p for p in points if p["id"] not in have and p["kind"] != "statue"
            and (cfg.on_terrain(area, p["x"], p["z"]) or not p["id"].startswith("city-"))]
    write("points.json", mine)
    write("trees.json", [q for q in read(area.public / "trees.json") if cfg.on_terrain(area, q["x"], q["z"])])
    log("  roads %d (%d cut at the border, %d wholly on the other side), ground %d (%d cut, %d on the other side), points %d of %d"
        % (len(paths), c1, g1, len(ground), c2, g2, len(mine), len(points)))
