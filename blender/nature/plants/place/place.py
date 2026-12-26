"""Where every shrub, hedge and patch of ground cover of the campus stands.

    python blender/nature/plants/place/place.py               writes public/data/plants.json and plants_solid.json (a minute or two)
    python blender/nature/plants/place/place.py --if-stale    the same, but done at once if nothing it reads has changed
    ... --map                                                 also .tmp/plants/map_plants_*.png to look at

Any Python 3.9+ will do: it runs itself again inside .venv, like pipeline/run.py. The fingerprint of everything it reads
stands at the head of plants.json ("inputs").

Reads public/data (buildings, doors, walkways, trees), the ground the game draws (surfaces.ts), low_growth.png (lidar,
see evidence.py) and hedges.json, which holds what was traced by hand: hedges, seat walls, rows and beds. In this
order: the traced ones; along every campus wall a row of taller plants
with a lower one in front; plants wherever the lidar saw low growth; loose groups in the big bark beds; ivy on a few
walls. Nothing stands on a walkway, in front of a door, at a lamp or a bench, on stairs or terraces: checked at the end,
and the script fails if one does. Same input, same bytes.

A change in one place moves only the plants there: every candidate draws from a generator named after its own place, rows along walls
start anew every STRETCH meters, and beds are filled in CELL blocks of four colors, so one plant pushing the next aside ends after a
few blocks. Keep it that way: no generator, counter or list position that runs on across the campus.
SJSU_PLANTS_DATA=<folder> reads and writes another public/data (to try a change).
"""
import hashlib
import json
import os
import subprocess
import sys
import zlib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DATA = Path(os.environ.get("SJSU_PLANTS_DATA") or ROOT / "public" / "data")
VENV = ROOT / ".venv"
READS = ["terrain.json", "terrain.bin", "areas.json", "paths.json", "points.json", "trees.json", "manifest.json", "structures.json", "props.json", "nav/walk.json", "nav/doors.json"]


def fingerprint():
    """Of the data, of this folder, and of the code that turns the data into the ground the game draws."""
    code = [*HERE.glob("*.py"), *HERE.glob("*.ts"), *HERE.glob("*.json"), HERE / "low_growth.png", HERE.parents[1] / "trees" / "treegen" / "core.py", ROOT / "src" / "nature" / "terrain.ts", ROOT / "src" / "nature" / "lamps.ts", ROOT / "src" / "light" / "lamps.ts", ROOT / "src" / "light" / "heightmap.ts"]
    code += [f for d in ("ground", "furniture") for f in (ROOT / "src" / "nature" / d).glob("*.ts") if not f.name.endswith(".test.ts") and f.name != "material.ts"]  # the material only colors the ground
    h = hashlib.sha256()
    for f in sorted(code, key=lambda f: f.relative_to(ROOT).as_posix()) + [DATA / n for n in READS]:
        b = f.read_bytes()
        if f.suffix not in (".bin", ".png"):
            b = b.replace(b"\r\n", b"\n")
        h.update(f"{f.relative_to(ROOT).as_posix()} {len(b)}\n".encode())
        h.update(b)
    return h.hexdigest()[:32]


def start():
    """Before anything is imported that a plain Python lacks: is there work to do, and is this the right Python?"""
    if "--if-stale" in sys.argv:
        old = DATA / "plants.json"
        if old.exists() and (DATA / "plants_solid.json").exists():
            with old.open(encoding="utf-8") as f:
                if f'"inputs":"{fingerprint()}"' in f.read(2000):
                    print("[plants] up to date")
                    raise SystemExit(0)
    if Path(sys.prefix).resolve() != VENV.resolve():
        python = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not python.exists():
            raise SystemExit("[plants] the plants are out of date and .venv is not there. Set it up as pipeline/README.md says, then run this again.")
        sys.stdout.flush()
        raise SystemExit(subprocess.run([str(python), "-X", "utf8", str(Path(__file__).resolve()), *sys.argv[1:]], cwd=ROOT).returncode)


if __name__ == "__main__":
    start()

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from scipy import ndimage as nd  # noqa: E402
from shapely.geometry import LineString, Point, Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402

WORK = ROOT / ".tmp" / "plants" / "place"
sys.path.insert(0, str(HERE.parent))
from plantgen import shapes  # noqa: E402,F401  (puts the tree toolkit on the path)
from treegen.core import rng, value_noise  # noqa: E402

X0, Z0, X1, Z1, C = -240, -520, 600, 440, 0.25
W, H = int((X1 - X0) / C), int((Z1 - Z0) / C)
STRETCH, CELL = 24.0, 8.0
TRACED = json.loads((HERE / "hedges.json").read_text(encoding="utf-8"))
KINDS = ["privet", "blossom", "laurel", "rose", "hedge", "agapanthus", "grass", "paradise", "ball", "box", "fan", "cover", "ivy", "carpet", "climber"]
LOW = ("cover", "ivy", "carpet")
#        radius per meter of height, and the size range: height low, high
SHAPE = {"privet": (0.62, 0.45, 1.5), "blossom": (0.62, 0.45, 1.3), "laurel": (0.50, 0.9, 2.2), "rose": (0.46, 0.7, 1.4), "agapanthus": (0.74, 0.45, 0.8), "grass": (0.80, 0.4, 0.8), "paradise": (0.52, 0.9, 1.5),
         "ball": (0.56, 0.55, 1.2), "box": (0.60, 0.55, 1.05), "fan": (0.68, 0.9, 2.1)}
LAWN, PAVED, BED, HARD = {1}, {2, 3, 4}, {0, 12, 13, 17}, {5, 6, 7, 8, 9, 10, 11, 14, 15, 16, 255}

TOWER, BENTEL, CLARK, KING, UNION = "w25774628", "w25774647", "w411542659", "w25774796", "w25774831"
VILLAGE = {"w25774740", "w25774741", "w25774742", "w594034896"}
GARAGES = {"w25774762", "w25774765", "r13509190"}
# What grows along the walls of a building: tall row, low row, how often a stretch is a clipped hedge, how much is planted
PALETTE = {
    TOWER: (["blossom", "laurel", "ball", "blossom", "paradise", "fan"], ["agapanthus", "carpet", "blossom", "cover"], 0.0, 0.95),
    BENTEL: (["privet", "box", "laurel", "blossom"], ["agapanthus", "carpet", "cover"], 0.45, 0.95),
    CLARK: (["privet", "box", "laurel", "ball"], ["cover", "agapanthus", "carpet"], 0.5, 0.95),
    KING: (["grass", "ball", "privet"], ["grass", "cover"], 0.15, 0.8),
    UNION: (["grass", "agapanthus", "box"], ["grass", "carpet", "agapanthus"], 0.1, 0.85),
    **{v: (["privet", "laurel", "paradise", "ball", "rose"], ["agapanthus", "cover", "carpet", "grass"], 0.35, 0.9) for v in VILLAGE},
    **{g: (["privet", "laurel", "box"], ["cover", "ivy"], 0.3, 0.8) for g in GARAGES},
}
OTHERS = [(["privet", "ball", "laurel", "rose"], ["cover", "agapanthus", "carpet"], 0.3, 0.88), (["blossom", "box", "fan", "privet"], ["agapanthus", "carpet", "grass"], 0.2, 0.88), (["laurel", "paradise", "ball", "privet"], ["cover", "ivy", "carpet"], 0.25, 0.85), (["grass", "rose", "box", "privet"], ["grass", "cover", "agapanthus"], 0.15, 0.85)]

# Each building draws its plants with its own number: its place here. Never reorder; a building that is not listed gets one from its id.
NUMBERED = """
w25774609 w25774628 w25774647 w25774674 w25774678 w25774691 w25774697 w25774723 w25774724 w25774728 w25774737 w25774740 w25774741 w25774742 w25774754
w25774755 w25774762 w25774763 w25774765 w25774768 w25774770 w25774774 w25774784 w25774796 w25774806 w25774831 w25774833 w25775903 w25780815 w25790802
w25790942 w25790948 w359599136 w372243565 w372288906 w411542659 w411542756 w411543435 w411544401 w411545037 w467837309 w594034896 w649334874
w791962166 w791962171 w973338176 w1020998411 w1078071070 w1078136775 r22496 r22601 r7974256 r10631685 r13509190 ovf14e2f696985 w9000000001 w9000000002
w9000000003
""".split()


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def rings(polys, value=1, img=None):
    """Fill polygons into the quarter-meter grid."""
    img = img or Image.new("L", (W, H))
    d = ImageDraw.Draw(img)
    for p in polys:
        if len(p) >= 3:
            d.polygon([((x - X0) / C, (z - Z0) / C) for x, z in p], fill=value)
    return img


def shape_mask(geoms):
    img = Image.new("L", (W, H))
    d = ImageDraw.Draw(img)
    for g in geoms:
        for p in getattr(g, "geoms", [g]):
            if p.is_empty:
                continue
            d.polygon([((x - X0) / C, (z - Z0) / C) for x, z in p.exterior.coords], fill=1)
            for h in p.interiors:
                d.polygon([((x - X0) / C, (z - Z0) / C) for x, z in h.coords], fill=0)
    return np.asarray(img).astype(bool)


def ground():
    WORK.mkdir(parents=True, exist_ok=True)
    subprocess.run(["npx", "tsx", str(HERE / "surfaces.ts"), str(WORK), *map(str, (X0, Z0, X1, Z1))], check=True, cwd=ROOT, shell=sys.platform == "win32")
    info = json.loads((WORK / "surfaces.json").read_text(encoding="utf-8"))
    return np.fromfile(WORK / "surf.bin", np.uint8).reshape(H, W), np.fromfile(WORK / "height.bin", np.float32).reshape(H, W), info["furniture"], info["posts"]


class Site:
    """Everything the rules ask about a point."""

    def __init__(self):
        self.surf, height, furniture, self.posts = ground()
        manifest = load("manifest.json")["buildings"]
        self.campus = [b for b in manifest if b.get("campus")]
        structures = {s["building"]: s for s in load("structures.json")["structures"]}
        outlines, self.walls = [], {}
        for b in manifest:
            col = b.get("collision", {})
            real = [Polygon(p) for p in col["polygons"]] if col.get("type") == "polygons" else []
            foot = [Polygon(p["outer"], p.get("holes") or []) for p in b["footprint"]]
            solid = unary_union([g.buffer(0) for g in foot + real])
            outlines.append(solid)
            if b.get("campus"):
                self.walls[b["id"]] = solid
        self.building = shape_mask(outlines)
        built = [Polygon(f["ring"]).buffer(0.35) for s in structures.values() for f in s["floors"]] + [Polygon(k["ring"]).buffer(0.12) for s in structures.values() for k in s["blocks"]]
        built += [LineString([w["a"], w["b"]] if "a" in w else w["line"]).buffer(0.2) for s in structures.values() for w in s["walls"] if "a" in w or "line" in w]
        props = [Polygon(p["collision"]).buffer(1.0) for p in load("props.json") if p.get("collision")]

        # Walkways of every kind, as wide as they are mapped, and a hand's width more
        edges = load("nav/walk.json")["edges"]
        self.walks = [(LineString(e["points"]), e["width"]) for e in edges if len(e["points"]) > 1 and LineString(e["points"]).length > 0.05]
        # "open" ways are lines somebody could walk over a plaza, not paths with a width: a low wall may stand beside one
        self.beside = [g.buffer(0.3 if e["kind"] == "open" else min(w, 8) / 2 + 0.22, cap_style="flat") for (g, w), e in zip(self.walks, [e for e in edges if len(e["points"]) > 1 and LineString(e["points"]).length > 0.05])]
        walk = [g.buffer(min(w, 8) / 2 + 0.35, cap_style="flat" if g.length > 2 else "round") for g, w in self.walks]
        feet = [p for p in load("paths.json") if p["kind"] in ("footway", "path", "pedestrian", "steps", "cycleway", "corridor", "service") and len(p["points"]) > 1]
        walk += [LineString(p["points"]).buffer(min(p.get("width") or 2, 8) / 2 + 0.3) for p in feet]
        doors = []
        for d in load("nav/doors.json"):
            a = np.radians(d["bearingDeg"])
            v = np.array([np.sin(a), -np.cos(a)])
            p = np.array([d["x"], d["z"]])
            doors.append(LineString([p - v * 2.5, p + v * 5.5]).buffer(d["width"] / 2 + 0.7, cap_style="flat"))
        self.doors = doors
        gap = {"lamp_post": 0.75, "bench": 1.4, "picnic_table": 1.9, "bike_rack": 1.3, "waste_bin": 0.9, "bollard": 0.7}
        things = [Point(x, z).buffer(gap.get(k, 1.0)) for k, x, z in furniture]
        # a bench or a rack needs room in front, on whichever side
        signs = [Point(p["x"], p["z"]).buffer(1.2) for p in load("points.json") if p["kind"] in ("information", "statue", "memorial", "artwork", "fountain", "telephone", "atm", "vending_machine", "post_box", "library_dropoff", "bicycle_rental")]
        signs += [Point(p["x"], p["z"]).buffer(0.9) for p in load("points.json") if p["kind"] in ("street_light", "traffic_signals", "parking_meter")]
        self.trees = load("trees.json")
        trunks = [Point(t["x"], t["z"]).buffer(0.55) for t in self.trees if X0 < t["x"] < X1 and Z0 < t["z"] < Z1]
        self.keep = shape_mask(walk + doors) | shape_mask(built + props) | shape_mask(things + signs + trunks)
        slope = np.hypot(*np.gradient(nd.uniform_filter(np.nan_to_num(height), 3), C))
        ok = ~np.isin(self.surf, list(HARD)) & ~self.keep & ~self.building & (slope < 0.6)

        # Lawns and paving that were drawn after the photos of 2026: the lidar of 2020 knows nothing about them
        areas = load("areas.json")
        clear = TRACED["clear"]
        shape = {a["id"]: Polygon(a["polygon"]["outer"], a["polygon"].get("holes") or []).buffer(0) for a in areas if a["kind"] in ("grass", "pedestrian", "garden") and len(a["polygon"]["outer"]) > 3}
        new = shape_mask([shape[a["id"]] for a in areas if a["id"].startswith("photo_") and a["kind"] in ("grass", "pedestrian")])
        beds = shape_mask([shape[a["id"]] for a in areas if a["id"].startswith("photo_") and a["kind"] == "garden"])
        ok &= ~(shape_mask([shape[i].buffer(0.4) for i in clear["areas"] if i in shape]) & ~beds)
        ok &= ~(shape_mask([Polygon(p) for p in clear["paved"]]) & np.isin(self.surf, list(PAVED)))

        # Only on campus: inside the outline, or close to a campus building beyond the street
        outline = next(a for a in areas if a["kind"] == "campus")["polygon"]["outer"]
        near = [g.buffer(12) for g in self.walls.values()]
        self.ok = ok & (np.asarray(rings([outline])).astype(bool) | shape_mask(near))
        self.free = nd.distance_transform_edt(self.ok) * C  # room around a point
        self.wall = nd.distance_transform_edt(~self.building) * C
        self.bed = np.isin(self.surf, list(BED))
        self.paved = np.isin(self.surf, list(PAVED))

        img = np.asarray(Image.open(HERE / "low_growth.png")).astype(float)
        share, top = img[..., 0] / 255, img[..., 1] * 0.012
        seen = (share > 0.35) & (top < 2.4)
        # fronds of low palms, parasols and railings are not shrubs
        no = shape_mask([Point(t["x"], t["z"]).buffer(3.2) for t in self.trees if str(t.get("species", "")).startswith("palm") and t["height"] < 9])
        no |= np.isin(self.surf, [3, 4]) & (np.repeat(np.repeat(top, 2, 0), 2, 1) > 1.4)
        no |= new & ~beds
        seen &= ~no[::2, ::2]
        seen = nd.binary_opening(seen, np.ones((2, 2)))
        lab, n = nd.label(seen, np.ones((3, 3)))
        size = nd.sum(seen, lab, np.arange(n + 1))
        seen &= size[lab] >= 6
        tall = np.where(seen, top, 0)
        w = nd.gaussian_filter(seen.astype(float), 1.0)
        self.height = np.repeat(np.repeat(np.where(w > 0.05, nd.gaussian_filter(tall, 1.0) / np.maximum(w, 0.05), 0), 2, 0), 2, 1)
        self.seen = np.repeat(np.repeat(seen, 2, 0), 2, 1) & self.ok
        self.sill = {b["id"]: ((b.get("facade") or {}).get("windows") or {}).get("sill", 0.8) for b in self.campus}

    def at(self, x, z):
        return int((z - Z0) / C), int((x - X0) / C)

    def inside(self, x, z):
        return X0 + 1 < x < X1 - 1 and Z0 + 1 < z < Z1 - 1


class Garden:
    """The plants so far. Knows who stands too close."""

    def __init__(self, site):
        self.s, self.items, self.cells, self.walls = site, [], {}, []

    def block(self, geoms):
        """Nothing may grow here from now on."""
        self.s.ok &= ~shape_mask(geoms)
        self.s.free = nd.distance_transform_edt(self.s.ok) * C

    def crowded(self, x, z, r, near=0.70):
        for i in range(int(x // 2) - 1, int(x // 2) + 2):
            for j in range(int(z // 2) - 1, int(z // 2) + 2):
                for a, b, q in self.cells.get((i, j), ()):
                    if (a - x) ** 2 + (b - z) ** 2 < (near * (q + r)) ** 2:
                        return True
        return False

    def add(self, kind, x, z, h, w, turn=0.0, y=0.0, near=0.70, room=0.72, check=True):
        s = self.s
        if not s.inside(x, z):
            return False
        i, j = s.at(x, z)
        r = w / 2
        if check and (not s.ok[i, j] or s.free[i, j] < r * room or self.crowded(x, z, r, near)):
            return False
        self.items.append((kind, float(x), float(z), float(h), float(w), float(turn), float(y)))
        self.cells.setdefault((int(x // 2), int(z // 2)), []).append((x, z, r))
        return True

    def bush(self, kind, x, z, h, r, near=0.70, room=0.72):
        """One plant of a kind, its size inside what the kind can have."""
        if kind in LOW:
            w = r.uniform(1.0, 1.5)
            return self.add(kind, x, z, r.uniform(0.18, 0.30), w, near=0.56, room=0.45)
        k, lo, hi = SHAPE[kind]
        h = float(np.clip(h * r.uniform(0.86, 1.14), lo, hi))
        return self.add(kind, x, z, h, 2 * k * h * r.uniform(0.92, 1.12), near=near, room=room)

    def hedge(self, line, height, width=0.85, check=True, open_=None):
        """Pieces of about one meter along a line; pieces that would stand in the way are left out.
        open_: the only ground that counts as in the way, for a hedge seen in the photo on ground mapped as paved."""
        g = LineString(line)
        n = max(1, round(g.length / 1.0))
        done = 0
        for k in range(n):
            a, b = g.interpolate(k / n, normalized=True), g.interpolate((k + 1) / n, normalized=True)
            x, z, L = (a.x + b.x) / 2, (a.y + b.y) / 2, a.distance(b)
            i, j = self.s.at(x, z)
            if open_ is not None:
                if open_.intersects(LineString([a, b]).buffer(width / 2, cap_style="flat")):
                    continue
            elif check and (not self.s.ok[i, j] or self.s.free[i, j] < width * 0.48 or self.crowded(x, z, 0.35, 0.7)):
                continue
            self.items.append(("hedge", x, z, height, L, float(np.degrees(np.arctan2(-(b.y - a.y), b.x - a.x)) % 180), width))
            self.cells.setdefault((int(x // 2), int(z // 2)), []).append((x, z, width * 0.55))
            done += 1
        return done


_FIELDS = {}


def spread(x, z, size, seed, other=0):
    """0..1, much the same over a stretch of about `size` meters, every value equally common."""
    if (size, seed) not in _FIELDS:
        gx, gz = np.meshgrid(np.arange(X0, X1 + 1, 1.0), np.arange(Z0, Z1 + 1, 1.0))
        f = value_noise(np.stack([gx.ravel() / size, gz.ravel() / size, np.zeros(gx.size)], 1), seed, 2)
        rank = np.empty(f.size)
        rank[np.argsort(f, kind="stable")] = np.arange(f.size) / f.size
        _FIELDS[size, seed] = rank.reshape(gx.shape)
    f = _FIELDS[size, seed]
    # each building looks at another part of the same field
    u, v = (x - X0 + 37.3 * other) % (X1 - X0 - 1), (z - Z0 + 91.7 * other) % (Z1 - Z0 - 1)
    i, j = int(v), int(u)
    a, b = v - i, u - j
    return float((f[i, j] * (1 - b) + f[i, j + 1] * b) * (1 - a) + (f[i + 1, j] * (1 - b) + f[i + 1, j + 1] * b) * a)


def pick(kinds, x, z, seed, size=9.0, other=0):
    return kinds[min(len(kinds) - 1, int(spread(x, z, size, seed, other) * len(kinds)))]


def traced():
    """hedges.json with every place in game meters."""
    doc = TRACED
    for key in ("hedges", "walls", "rows", "masses"):
        for one in doc[key]:
            f = doc["frames"].get(one.get("frame"))
            if f:
                a = np.radians(f["bearing"])
                u = np.array([np.sin(a), -np.cos(a)])
                v = np.array([-u[1], u[0]])
                for k in ("line", "ring"):
                    if k in one:
                        one[k] = [tuple(np.array(f["origin"]) + u * s + v * q) for s, q in one[k]]
    return doc


def seat_walls(g, walls):
    """Low concrete walls beside the walkways, cut where a way or a door goes through. Returns [{line, steps}]."""
    open_ = unary_union(g.s.beside + g.s.doors)
    out, feet = [], []
    for w in walls:
        wide = sum(a for a, _ in w["steps"])
        a, b = np.array(w["line"][0]), np.array(w["line"][-1])
        d = (b - a) / np.hypot(*(b - a))
        n = np.array([-d[1], d[0]])
        middle = LineString([a + n * wide / 2, b + n * wide / 2]).difference(open_.buffer(wide / 2, join_style="mitre"))
        for part in getattr(middle, "geoms", [middle]):
            if part.length < 1.2:
                continue
            p, q = (np.array(c) - n * wide / 2 for c in part.coords)
            out.append({"line": [[round(float(c), 2) for c in e] for e in (p, q)], "steps": w["steps"]})
            feet.append(Polygon([p, q, q + n * wide, p + n * wide]))
    g.block([f.buffer(0.12) for f in feet])
    g.walls = out
    return sum(LineString(w["line"]).length for w in out)


def by_hand(g):
    doc = traced()
    wall = seat_walls(g, doc["walls"])
    n, open_ = 0, unary_union(g.s.beside + g.s.doors)
    for h in doc["hedges"]:
        wide = h.get("width", 0.85)
        n += g.hedge(h["line"], h["height"], wide, open_=open_ if h.get("on_paving") else None)
        if h.get("on_paving"):
            g.block([LineString(h["line"]).buffer(wide / 2 + 0.45)])
    for a in load("areas.json"):
        if a["kind"] == "hedge":
            n += g.hedge(a["polygon"]["outer"], 1.0)
    for row in doc["rows"]:
        r, ln = rng("plants row", row["name"]), LineString(row["line"])
        k = max(1, round(ln.length / row["every"]))
        for i in range(k + 1):
            p = ln.interpolate(i / k, normalized=True)
            g.bush(row["kinds"][i % len(row["kinds"])], p.x + r.normal(0, 0.05), p.y + r.normal(0, 0.05), row["height"], r, near=0.62)
    for m in doc["masses"]:
        mass(g, m)
    print(f"[plants] by hand: {n} m of hedge, {wall:.0f} m of seat wall, {len(g.items)} plants")


def mass(g, m):
    """A dense bed: tall shrubs in the middle, low flowering ones at the rim."""
    poly = Polygon(m["ring"]) if "ring" in m else Polygon([(m["oval"][0] + m["oval"][2] * np.cos(a), m["oval"][1] + m["oval"][3] * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 40)[:-1]])
    seed = int(rng("plants mass", m["name"]).integers(1 << 16))
    mask = shape_mask([poly]) & g.s.ok
    inner = nd.distance_transform_edt(mask) * C

    def tall(x, z, a, b, r):
        if not m["tall"] or inner[a, b] < m["rim"]:
            return None
        return pick(m["tall"], x, z, 111, 3.2, seed % 97), m["height"] * r.uniform(0.70, 1.12) * float(np.interp(inner[a, b], [m["rim"], m["rim"] + 2], [0.8, 1.05]))

    def low(x, z, a, b, r):
        return pick(m["low"], x, z, 112, 2.6, seed % 89), m["height"] if not m["tall"] else 0.6

    fill(g, mask, 0.5, f"mass {m['name']}", tall)
    fill(g, mask, 0.5, f"mass low {m['name']}", low)


def wall_rows(g):
    """Along every campus wall: a row of taller plants close to it, a lower one in front where there is room."""
    s = g.s
    for b in s.campus:
        solid = s.walls[b["id"]]
        index = NUMBERED.index(b["id"]) if b["id"] in NUMBERED else 100 + zlib.crc32(b["id"].encode()) % 97
        tall, low, clipped, much = PALETTE.get(b["id"], OTHERS[index % len(OTHERS)])
        limit = max(0.75, min(1.35, s.sill[b["id"]] + 0.25))
        outlines = [p.exterior for p in getattr(solid, "geoms", [solid])] + [h for p in getattr(solid, "geoms", [solid]) for h in p.interiors if Polygon(h).area > 120]
        for ring in outlines:
            pts = np.array(ring.coords)
            for a, c in zip(pts[:-1], pts[1:]):
                d = c - a
                length = float(np.hypot(*d))
                if length < 1.6:
                    continue
                d = d / length
                n = np.array([d[1], -d[0]])
                m = (a + c) / 2 + n * 0.4
                if solid.contains(Point(m)):
                    n = -n
                pieces = max(1, round(length / STRETCH))
                for piece in range(pieces):
                    r = rng("plants wall", b["id"], *np.round([*a, *c], 1).tolist(), piece)
                    t, stop = 0.45 + length * piece / pieces, length * (piece + 1) / pieces - 0.4
                    while t < stop:
                        p = a + d * t
                        q = p + n * 0.85
                        if not s.inside(*q):
                            t += 2
                            continue
                        i, j = s.at(*q)
                        seen = s.seen[max(0, i - 3):i + 4, max(0, j - 3):j + 4].mean() > 0.2
                        on = seen or spread(*q, 7.0, 21, index) < much * (1.0 if s.bed[i, j] else 0.72)
                        if not on:
                            t += 0.8
                            continue
                        h = float(np.clip(s.height[i, j], 0.55, 2.0)) if seen and s.height[i, j] > 0.3 else limit * (0.75 + 0.35 * spread(*q, 5.0, 31))
                        # plants in front of windows stay low; where the lidar saw higher ones there is no window
                        if not seen:
                            h = min(h, limit)
                        if spread(*q, 16.0, 41, index) < clipped and b["id"] != TOWER:
                            end = min(stop + 0.1, t + r.uniform(5, 11))
                            if end - t > 1.6:
                                g.hedge([p + n * 0.80, a + d * end + n * 0.80], float(np.clip(h, 0.6, 1.15)), 0.8)
                            front(g, a, d, n, t, end, low, r, 1.65)
                            t = end + r.uniform(0.3, 1.0)
                            continue
                        kind = pick(tall, *q, 51, 6.0, index)
                        if kind in ("grass", "agapanthus"):
                            h = min(h, 0.8)
                        k = SHAPE[kind][0]
                        hh = float(np.clip(h, SHAPE[kind][1], SHAPE[kind][2]))
                        off = max(0.5, k * hh * 0.9 + 0.12) + r.uniform(0, 0.18)
                        g.bush(kind, *(p + n * off), hh, r)
                        front(g, a, d, n, t - 0.4, t + k * hh, low, r, off + k * hh * 0.8 + 0.38)
                        t += 2 * k * hh * r.uniform(0.80, 1.02)


def front(g, a, d, n, t0, t1, low, r, off):
    t = t0 + r.uniform(0, 0.3)
    while t < t1:
        p = a + d * t + n * (off + r.uniform(-0.12, 0.16))
        kind = pick(low, *p, 61, 6.0)
        if g.s.inside(*p):
            g.bush(kind, *p, 0.5 + 0.12 * r.random(), r, near=0.62)
        t += (0.85 if kind in LOW else 0.60) * r.uniform(0.85, 1.15)


def fill(g, mask, step, seed, choose):
    """A jittered grid over a mask, block by block, in each the tall ones first."""
    rows, cols = np.nonzero(mask[:: int(step / C), :: int(step / C)])
    chosen = []
    for i, j in zip(rows, cols):
        r = rng("plants fill", seed, i, j)
        x, z = X0 + j * step + r.uniform(0, step), Z0 + i * step + r.uniform(0, step)
        if not g.s.inside(x, z):
            continue
        a, b = g.s.at(x, z)
        c = choose(x, z, a, b, r) if mask[a, b] else None
        if c:
            u, v = int(x // CELL), int(z // CELL)
            chosen.append((u % 2, v % 2, u, v, -c[1], x, z, *c, r))
    for *_, x, z, kind, h, r in sorted(chosen, key=lambda q: q[:7]):
        g.bush(kind, x, z, h, r)


def grown(g):
    """What the lidar saw away from the walls."""
    s = g.s

    def choose(x, z, a, b, r):
        h = float(s.height[a, b])
        u = spread(x, z, 6.0, 71)
        if h < 0.45:
            return (["cover", "agapanthus", "carpet", "grass", "cover"][int(u * 5)], 0.45)
        if h < 0.85:
            return (["blossom", "box", "agapanthus", "ball", "rose"][int(u * 5)], h)
        return (["laurel", "privet", "blossom", "fan", "laurel"][int(u * 5)], min(h, 1.9))

    fill(g, s.seen, 0.5, "seen", choose)


def bark_beds(g):
    """The big beds of bark: groups of shrubs with low cover around them, thicker towards walls, open in between."""
    s = g.s
    bed = s.ok & s.bed

    def choose(x, z, a, b, r):
        d = s.wall[a, b]
        group = spread(x, z, 7.5, 81) + (0.16 if d < 4 else 0)
        if group < 0.36:
            return None
        u = spread(x, z, 11.0, 82)
        if group > 0.58 and r.random() < 0.65:
            kind = ["privet", "laurel", "box", "blossom", "grass", "ball", "agapanthus", "fan", "rose"][int(u * 9)]
            return (kind, {"grass": 0.65, "agapanthus": 0.6, "fan": 1.0 + 0.8 * r.random()}.get(kind, 0.75 + 0.6 * r.random()))
        return (["cover", "ivy", "carpet", "cover", "agapanthus"][int(u * 5)], 0.45) if r.random() < 0.85 else None

    fill(g, bed, 0.75, "beds", choose)
    # The outer half meter of a bed: low plants that hang over its edge, so that no edge stays straight
    other = s.ok & ~s.bed | s.keep
    rim = bed & (nd.distance_transform_edt(~other) * C < 0.7)

    def low(x, z, a, b, r):
        u = spread(x, z, 5.0, 91)
        return (["cover", "carpet", "ivy", "agapanthus"][int(u * 4)], 0.45) if spread(x, z, 4.0, 92) > 0.30 else None

    fill(g, rim, 0.75, "rim", low)


def gardens(g):
    """The rose garden has rows of roses, the community gardens rows of low green."""
    for a in load("areas.json"):
        if a["kind"] != "garden":
            continue
        poly = Polygon(a["polygon"]["outer"]).buffer(-1.0)
        r = rng("plants garden", a["id"])
        ang = np.radians(-30.7)
        d, n = np.array([np.cos(ang), np.sin(ang)]), np.array([-np.sin(ang), np.cos(ang)])
        c = np.array(poly.centroid.coords[0])
        roses = "Rose" in a.get("name", "")
        for i in range(-20, 21):
            for j in range(-24, 25):
                p = c + n * i * (2.0 if roses else 1.7) + d * j * (1.25 if roses else 0.9) + r.normal(0, 0.06, 2)
                if poly.contains(Point(p)):
                    g.bush("rose" if roses else ["cover", "agapanthus", "privet", "grass"][(i + 40) // 2 % 4], *p, 0.95 if roses else 0.5, r)


def climbers(g):
    """Ivy on walls: thick at the foot, thinner and more broken higher up. Only where the wall line is the drawn one."""
    s = g.s
    todo = [(TOWER, [(-31.5, -7.4), (-28.9, -9.0), (-28.0, -7.5), (-21.8, -11.3)], 4.2), (TOWER, [(-11.1, 17.0), (-8.2, 21.7), (-5.9, 20.3)], 2.6), (TOWER, [(6.2, 11.7), (9.0, 16.4)], 3.0)]
    r = rng("plants climbers")
    for _, line, top in todo:
        for a, c in zip(line[:-1], line[1:]):
            a, c = np.array(a), np.array(c)
            L = float(np.hypot(*(c - a)))
            d = (c - a) / L
            n = np.array([d[1], -d[0]])
            m = (a + c) / 2 + n * 0.6
            i, j = s.at(*m)
            if s.building[i, j]:
                n = -n
            turn = float(np.degrees(np.arctan2(n[0], n[1])) % 360)  # the way the wall faces: 0 = +z, 90 = +x
            t = 0.35
            while t < L - 0.25:
                p = a + d * t
                high = top * (0.35 + 0.75 * spread(*p, 2.6, 101))
                y = 0.25
                while y < high:
                    q = p + d * r.uniform(-0.2, 0.2) + n * 0.03
                    if not any(k.buffer(0.2).contains(Point(q + n * 0.3)) for k in s.doors):
                        g.add("climber", *q, 0.22, r.uniform(0.95, 1.35), turn, y, check=False)
                    y += r.uniform(0.5, 0.75)
                t += r.uniform(0.55, 0.8)


def mulch(g):
    """Bark under every plant (on bark, paving or lawn), and a ragged rim around the bark beds. Shares 0..9 per half-meter corner.
    The game also shades it under the plants, and paints it green where low cover is too far away to be drawn."""
    s = g.s
    img = Image.new("L", (W, H))
    d = ImageDraw.Draw(img)
    for kind, x, z, h, w, turn, y in g.items:
        if kind == "climber":
            continue
        q = (w / 2 if kind != "hedge" else 0.62) + 0.30
        d.ellipse([(x - q - X0) / C, (z - q - Z0) / C, (x + q - X0) / C, (z + q - Z0) / C], fill=1)
    under = nd.binary_closing(np.asarray(img).astype(bool), iterations=3)
    edge = s.bed & (nd.distance_transform_edt(s.bed) * C < 0.6)
    want = under | nd.binary_dilation(edge, iterations=1) & (under | edge)
    paths = nd.binary_erosion(s.keep, iterations=2)
    want &= ~paths & ~np.isin(s.surf, list(HARD)) & ~nd.binary_erosion(s.building, iterations=1)
    soft = nd.uniform_filter(want.astype(float), 3)[::2, ::2]
    return np.clip(np.round(soft * 9), 0, 9).astype(int)


def clear_posts(g):
    """Takes out what would stand on a lamp post the light sets up along a walk. Last, so no other plant moves for it."""
    tree = STRtree([Point(p).buffer(0.15) for p in g.s.posts])

    def on_post(p):
        kind, x, z, _, w, turn, y = p
        if kind in LOW or kind == "climber":
            return False
        a = np.radians(turn)
        v = np.array([np.cos(a), -np.sin(a)]) * w / 2
        shape = LineString([(x - v[0], z - v[1]), (x + v[0], z + v[1])]).buffer(y / 2, cap_style="flat") if kind == "hedge" else Point(x, z).buffer(w / 2 * 0.68)
        return len(tree.query(shape, predicate="intersects")) > 0

    gone = [p for p in g.items if on_post(p)]
    g.items = [p for p in g.items if not on_post(p)]
    print("[plants] taken off lamp posts", len(gone), [(p[0], round(p[1], 1), round(p[2], 1)) for p in gone])


def solids(g):
    """Outlines of what stops a person, joined where plants touch."""
    parts = []
    for kind, x, z, h, w, turn, y in g.items:
        if kind == "hedge":
            a = np.radians(turn)
            v = np.array([np.cos(a), -np.sin(a)]) * (w / 2 + 0.02)
            parts.append((LineString([(x - v[0], z - v[1]), (x + v[0], z + v[1])]).buffer(y / 2 - 0.08, cap_style="flat"), h))
        elif kind in ("privet", "blossom", "laurel", "paradise", "ball", "box", "fan") and h >= (0.75 if kind in ("ball", "box") else 0.95):  # lower or thinner ones are waded through
            parts.append((Point(x, z).buffer(w / 2 * 0.68, quad_segs=2), h))
    walks = [ln.buffer(min(w, 8) / 2 + 0.2, cap_style="flat") for ln, w in g.s.walks]
    merged = unary_union([p for p, _ in parts]).buffer(0.2, join_style="mitre").buffer(-0.2, join_style="mitre").difference(unary_union(walks + g.s.doors))
    tree = STRtree([p for p, _ in parts])
    out = []
    for p in getattr(merged, "geoms", [merged]):
        pieces = [p]
        while any(q.interiors for q in pieces):  # a closed loop would make its middle solid: cut it open
            nxt = []
            for q in pieces:
                if q.interiors:
                    c = Polygon(q.interiors[0]).representative_point()
                    x0, _, x1, _ = q.bounds
                    nxt += [k for k in q.difference(LineString([(c.x, c.y - 1000), (c.x, c.y + 1000)]).buffer(0.01)).geoms]
                else:
                    nxt.append(q)
            pieces = nxt
        for q in pieces:
            q = q.simplify(0.12)
            if q.area < 0.15 or q.geom_type != "Polygon":
                continue
            h = max(parts[k][1] for k in tree.query(q) if parts[k][0].intersects(q))
            out.append({"id": "", "ring": [[round(x, 2), round(z, 2)] for x, z in list(q.exterior.coords)[:-1]], "height": round(float(h), 2)})
    return out


def wall_solids(g):
    out = []
    for wl in g.walls:
        (x0, z0), (x1, z1) = wl["line"]
        L = np.hypot(x1 - x0, z1 - z0)
        n, at = np.array([-(z1 - z0), x1 - x0]) / L, 0.0
        for wide, high in wl["steps"]:
            a, b = n * at, n * (at + wide)
            out.append({"id": "", "ring": [[round(float(x), 2), round(float(z), 2)] for x, z in ((x0 + a[0], z0 + a[1]), (x1 + a[0], z1 + a[1]), (x1 + b[0], z1 + b[1]), (x0 + b[0], z0 + b[1]))], "height": high})
            at += wide
    return out


def numbered(out):
    out.sort(key=lambda o: (o["ring"][0], len(o["ring"])))
    for i, o in enumerate(out):
        o["id"] = f"plant:{i}"
    return out


def check(g, solid):
    """Fails if anything stands in the way of someone walking. Seat walls are cut to measure in seat_walls()."""
    walks = [ln.buffer(min(w, 8) / 2 + 0.15, cap_style="flat") for ln, w in g.s.walks]
    tree, doors = STRtree(walks), STRtree(g.s.doors)
    bad = []
    for o in solid:
        p = Polygon(o["ring"]).buffer(0)
        hit = max([walks[k].intersection(p).area for k in tree.query(p)] + [g.s.doors[k].intersection(p).area for k in doors.query(p)] + [0])
        if hit > 0.02:
            bad.append((o["ring"][0], round(hit, 2)))
    if bad:
        raise SystemExit(f"[plants] {len(bad)} plants stand on a walkway or before a door: {bad[:8]}")


def write(g, cover, solid, inputs):
    order = sorted(range(len(g.items)), key=lambda i: (KINDS.index(g.items[i][0]), g.items[i][1] // 24, g.items[i][2] // 24, g.items[i][1], g.items[i][2]))
    plants = {}
    for k in KINDS:
        rows = [g.items[i] for i in order if g.items[i][0] == k]
        cm = np.round(np.array([[p[1], p[2]] for p in rows]).reshape(-1, 2) * 100).astype(int)
        step = np.diff(np.vstack([[0, 0], cm]), axis=0)
        one = {"x": step[:, 0].tolist(), "z": step[:, 1].tolist(), "h": [round(p[3] * 50) for p in rows], "w": [round(p[4] * 50) for p in rows]}
        if k in ("hedge", "climber"):
            one["turn"] = [round(p[5]) for p in rows]
            one["y"] = [round(p[6] * 50) for p in rows]
        plants[k] = one
    lines = []
    for row in cover:
        out, i = [], 0
        vals = row.tolist()
        last = len(vals)
        while last and vals[last - 1] == 0:
            last -= 1
        while i < last:
            j = i
            while j < last and vals[j] == vals[i]:
                j += 1
            out.append(f"{'abcdefghij'[vals[i]]}{j - i if j - i > 1 else ''}")
            i = j
        lines.append("".join(out))
    head = "Written by blender/nature/plants/place/place.py. Do not edit. x, z: steps in cm; h, w, y: 2 cm; turn: degrees. mulch: rows of half-meter corners from (minX, minZ), a..j = 0..9 followed by how many. walls: from, to; steps [width, height], first one along the line, the others to the right of it."
    doc = {"about": head, "inputs": inputs, "version": 1, "plants": plants, "mulch": {"cell": 0.5, "minX": X0, "minZ": Z0, "rows": lines}, "walls": g.walls}
    (DATA / "plants.json").write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    (DATA / "plants_solid.json").write_text(json.dumps(solid, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


COLORS = {"privet": (30, 90, 30), "blossom": (255, 255, 255), "laurel": (20, 130, 60), "rose": (255, 120, 170), "hedge": (0, 60, 0), "agapanthus": (110, 110, 255), "grass": (220, 210, 90), "paradise": (255, 140, 0), "cover": (110, 170, 80), "ivy": (70, 120, 60), "climber": (0, 255, 160), "ball": (0, 150, 90), "box": (255, 90, 160), "fan": (0, 230, 230), "carpet": (230, 60, 60)}


def picture(g, solid, cover, name, x0, z0, x1, z1, m=0.09):
    base = {0: (120, 92, 66), 1: (120, 160, 90), 2: (200, 196, 188), 3: (205, 195, 175), 4: (205, 170, 150), 5: (90, 90, 95), 6: (70, 70, 74), 7: (84, 84, 92), 8: (150, 150, 150), 9: (60, 40, 40), 11: (80, 130, 200), 12: (150, 110, 60), 14: (230, 215, 140)}
    look = np.zeros((256, 3), np.uint8)
    for k, v in base.items():
        look[k] = v
    i = ((np.arange(int((z1 - z0) / m)) * m + z0 - Z0) / C).astype(int)
    j = ((np.arange(int((x1 - x0) / m)) * m + x0 - X0) / C).astype(int)
    px = look[g.s.surf[i[:, None], j[None]]].astype(float)
    c = np.repeat(np.repeat(cover, 2, 0), 2, 1)[i[:, None], j[None]] / 9
    px = px * (1 - c[..., None] * 0.8) + np.array([96, 66, 44]) * c[..., None] * 0.8
    px[g.s.keep[i[:, None], j[None]]] = px[g.s.keep[i[:, None], j[None]]] * 0.75 + np.array([255, 80, 80]) * 0.25
    im = Image.fromarray(px.astype(np.uint8))
    d = ImageDraw.Draw(im)
    for kind, x, z, h, w, turn, y in g.items:
        if x0 < x < x1 and z0 < z < z1:
            if kind == "hedge":
                a = np.radians(turn)
                v = np.array([np.cos(a), -np.sin(a)]) * w / 2
                d.line([(x - v[0] - x0) / m, (z - v[1] - z0) / m, (x + v[0] - x0) / m, (z + v[1] - z0) / m], fill=COLORS[kind], width=int(y / m))
            else:
                q = w / 2 if kind != "climber" else 0.2
                d.ellipse([(x - q - x0) / m, (z - q - z0) / m, (x + q - x0) / m, (z + q - z0) / m], fill=COLORS[kind], outline=(20, 40, 20))
    for o in solid:
        d.line([((x - x0) / m, (z - z0) / m) for x, z in o["ring"] + o["ring"][:1]], fill=(255, 0, 0), width=1)
    im.save(ROOT / ".tmp" / "plants" / f"map_plants_{name}.png")


def main():
    inputs = fingerprint()  # before reading: whatever changes meanwhile makes the result stale
    s = Site()
    g = Garden(s)
    by_hand(g)
    climbers(g)
    wall_rows(g)
    print("[plants] along walls", len(g.items))
    grown(g)
    print("[plants] with what the lidar saw", len(g.items))
    gardens(g)
    bark_beds(g)
    clear_posts(g)
    cover, solid = mulch(g), solids(g)
    check(g, solid)
    solid = numbered(solid + wall_solids(g))
    write(g, cover, solid, inputs)
    print("[plants]", len(g.items), "plants", dict(sorted(Counter(p[0] for p in g.items).items())))
    print("[plants] mulch cells", int((cover > 0).sum()), " solid outlines", len(solid), "with", sum(len(o["ring"]) for o in solid), "corners")
    for f in ("plants.json", "plants_solid.json"):
        import gzip
        b = (DATA / f).read_bytes()
        print(f"[plants] {f} {len(b) / 1e3:.0f} KB, packed {len(gzip.compress(b, 9)) / 1e3:.0f} KB")
    # what the worst view asks for: plants within the distances the game draws them at
    p = np.array([[q[1], q[2]] for q in g.items])
    eyes = np.array([ln.interpolate(0.5, normalized=True).coords[0] for ln, _ in s.walks])
    eyes = eyes[(eyes[:, 0] > X0) & (eyes[:, 0] < X1) & (eyes[:, 1] > Z0) & (eyes[:, 1] < Z1)]
    n = np.array([[(np.hypot(*(p - e).T) < d).sum() for d in (8, 25, 60)] for e in eyes])
    w = n[:, 2].argmax()
    print("[plants] most plants around a walkway point within 8, 25, 60 m:", n.max(0).tolist(), "at", eyes[w].round(0).tolist())
    if "--map" in sys.argv:
        picture(g, solid, cover, "tower", -60, -80, 100, 60)
        picture(g, solid, cover, "paseo", 90, -120, 250, 80)
        picture(g, solid, cover, "union", 120, -240, 280, -60)
        picture(g, solid, cover, "king", -240, -90, -60, 60)
        picture(g, solid, cover, "village", 380, -60, 560, 120)
        picture(g, solid, cover, "science", -90, 120, 170, 270)
        picture(g, solid, cover, "portables", 260, -280, 360, -190)


if __name__ == "__main__":
    main()
