"""One building's interior. Calls on it write the data (what you walk on, what stops you, rooms, doors, lights, places)
and draw into the current zone. `save` checks nothing: the game and tests/ do (src/interiors/data.ts)."""
import glob
import json
import math
import os
import subprocess
import sys

from . import surfaces
from . import mesh
from .mesh import Mesh, ccw

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PUBLIC = os.path.join(ROOT, "public")
TMP = os.path.join(ROOT, ".tmp", "interiors", "build")


def r3(x):
    if isinstance(x, dict):
        return {k: r3(v) for k, v in x.items() if v is not None}
    if isinstance(x, (list, tuple)):
        return [r3(v) for v in x]
    if isinstance(x, float):
        y = round(x, 3)
        return int(y) if y == int(y) else y
    return x


def dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(pretty(r3(obj)) + "\n")


def pretty(o, ind=0):
    """JSON with one record per line, so changes read well in a diff."""
    flat = json.dumps(o, ensure_ascii=False, separators=(", ", ": "))
    if len(flat) < 150 or not isinstance(o, (dict, list)):
        return flat
    pad = " " * (ind + 1)
    if isinstance(o, dict):
        return "{\n" + ",\n".join(pad + json.dumps(k) + ": " + pretty(v, ind + 1) for k, v in o.items()) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + pretty(v, ind + 1) for v in o) + "\n" + " " * ind + "]"


class Interior:
    def __init__(self, id, name, x, z, yaw, outline, levels, slug, hide=(), kit=None):
        """slug: name of the building's folder in blender/interiors/ and of its files. kit: True when it has furniture of its own (furniture.save_own)."""
        self.id, self.name, self.slug = id, name, slug
        self.kit = "data/interiors/%s_kit.json" % slug if kit else None
        self.frame = dict(x=x, z=z, yawDeg=yaw)
        self.outline = [list(p) for p in ccw(outline)]
        self.levels = [dict(id=i, name=n, h=h) for i, n, h in levels]
        self.hide = list(hide)
        self.cuts = []                                       # boxes [u0, v0, h0, u1, v1, h1]: parts of the outside model that stand in a room, see intrude.mjs
        self.opens = []                                      # the same, but cut along the sides of the box: doorways, whole rooms
        self.approximate = False                             # True: invented rooms, see simple.py
        self.surfaces, self.walls, self.blocks, self.doors, self.rooms = [], [], [], [], []
        self.lights, self.windows, self.props, self.spots, self.lifts = [], [], {}, [], []
        self.zones = {}
        self.sees = {}
        self.first = set()
        self.m = None
        self.level = None

    # ---- where the next calls draw
    def zone(self, id, sees=None, first=False):
        self.m = self.zones.setdefault(id, Mesh())
        self.at = id
        if sees is not None:
            self.sees[id] = [id] + [s for s in sees if s != id]
        if first:
            self.first.add(id)
        return self.m

    def on(self, level):
        self.level = level
        self.h = next(l["h"] for l in self.levels if l["id"] == level)
        return self.h

    # ---- walking
    def walk(self, id, ring, h=None, slope=None, holes=None, riser=None, feel="stone"):
        self.surfaces.append(dict(id=id, ring=ccw(ring), holes=[list(q) for q in holes] if holes else None, h=h, slope=list(slope) if slope else None,
                                  riser=riser, feel=feel))

    def stop(self, a, b, lo, hi, clear=False):
        """Something thin that stops a body: from a to b, between the heights lo and hi. clear: glass or a railing, light passes."""
        if math.dist(a[:2], b[:2]) > 0.005 and hi - lo > 0.02:
            self.walls.append([a[0], a[1], b[0], b[1], lo, hi] + ([1] if clear else []))

    def stops(self, path, lo, hi, closed=False, clear=False):
        for i in range(len(path) - (0 if closed else 1)):
            self.stop(path[i], path[(i + 1) % len(path)], lo, hi, clear)

    def block(self, ring, lo, hi):
        self.blocks.append(dict(ring=ccw(ring), lo=lo, hi=hi))

    # ---- places
    def room(self, id, use, ring, lo, hi, name=None, level=None, zone=None, seats=None):
        self.rooms.append(dict(id=id, name=name, level=level or self.level, use=use, ring=ccw(ring), lo=lo, hi=hi, zone=zone or self.at, seats=seats))

    def door(self, id, kind, a, b, h, height, out, room, frm=None, outside=False, name=None, leaf=None, zone=None, level=None, source=None):
        self.doors.append(dict(id=id, kind=kind, a=list(a), b=list(b), h=h, height=height, level=level or self.level, outside=outside or None, out=list(out),
                               room=room, **{"from": frm}, zone=(zone or self.at) if outside else zone, name=name, leaf=leaf, _source=source))

    def light(self, kind, p, lm, k=3500, q=None):
        self.lights.append(dict(kind=kind, p=list(p), q=list(q) if q else None, lm=lm, k=k))

    def window(self, p, n, w, d, t):
        """Daylight comes in through a rectangle at p (its middle), w wide and d high (or long), facing along n into the room."""
        self.windows.append(dict(p=list(p), n=list(n), w=w, d=d, t=t))

    def prop(self, item, u, v, h=None, yaw=0.0, tint=None):
        row = [u, v, self.h if h is None else h, yaw % 360]
        if tint is not None:
            row.append(tint)
        self.props.setdefault(item, []).append(row)

    def spot(self, id, kind, u, v, yaw, room, h=None, seat=None, of=None, n=None):
        self.spots.append(dict(id=id, kind=kind, p=[u, v, self.h if h is None else h], yawDeg=yaw % 360, room=room, seat=seat, of=of, n=n))

    def queue(self, id, u, v, yaw, room, n, dir, gap=0.75, h=None):
        """A counter's customer place and the line behind it. dir: unit vector the line grows along."""
        self.spot(id, "order", u, v, yaw, room, h)
        back = math.degrees(math.atan2(-dir[1], -dir[0]))
        for i in range(1, n + 1):
            self.spot("%s.%d" % (id, i), "queue", u + dir[0] * gap * i, v + dir[1] * gap * i, back, room, h, of=id, n=i)

    # ---- the world side of an outside door
    def to_world(self, u, v):
        c, s = math.cos(math.radians(self.frame["yawDeg"])), math.sin(math.radians(self.frame["yawDeg"]))
        return self.frame["x"] + u * c - v * s, self.frame["z"] - (u * s + v * c)

    def index_entry(self, doors_order=None):
        rows = []
        for d in self.doors:
            if not d["outside"]:
                continue
            a, b = d["a"], d["b"]
            x, z = self.to_world((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            yaw = math.degrees(math.atan2(d["out"][1], d["out"][0])) + self.frame["yawDeg"]
            rows.append(dict(id=d["id"], building=self.id, x=x, z=z, bearingDeg=(90 - yaw) % 360, width=math.dist(a, b), source=d["_source"] or "model",
                             y=d["h"], level=d["level"], room=d["room"], opens=d["kind"] not in ("shut",), name=d["name"]))
        rows.sort(key=lambda r: int(r["id"].split(":")[1]))
        return dict(id=self.id, name=self.name, data="data/interiors/%s.json" % self.slug, doors=rows, outline=[self.to_world(*p) for p in self.outline], **(dict(approximate=True) if self.approximate else {}))

    # ---- files
    def data(self, sizes=None):
        sizes = sizes or {}
        clean = lambda d: {k: v for k, v in d.items() if v is not None and not k.startswith("_")}
        have = [z for z in self.zones if self.zones[z].tris()]
        zones = [dict(id=z, path="models/interiors/%s/%s.glb" % (self.slug, z), sees=[s for s in self.sees.get(z, [z]) if s in have], first=(z in self.first) or None, bytes=sizes.get(z))
                 for z in have]
        return dict(version=1, id=self.id, name=self.name, kit=self.kit, frame=self.frame, heights="local-y", outline=self.outline, levels=self.levels,
                    surfaces=[clean(s) for s in self.surfaces], walls=self.walls, blocks=self.blocks, doors=[clean(d) for d in self.doors],
                    rooms=[clean(r) for r in self.rooms], zones=[clean(z) for z in zones], lights=[clean(l) for l in self.lights], windows=self.windows,
                    props={k: self.props[k] for k in sorted(self.props)}, spots=[clean(s) for s in self.spots], lifts=self.lifts or [], hideExterior=self.hide or [], **(dict(cutExterior=self.cuts) if self.cuts else {}), **(dict(openExterior=self.opens) if self.opens else {}))

    def save(self, public=PUBLIC, models=True):
        """Writes the zone GLBs (through pack.mjs) and the JSON file."""
        sizes = {}
        if models:
            raw = os.path.join(TMP, self.slug)
            out = os.path.join(public, "models", "interiors", self.slug)
            os.makedirs(raw, exist_ok=True)
            os.makedirs(out, exist_ok=True)
            jobs = []
            for z, m in self.zones.items():
                if m.tris():
                    mesh.glb([(z, m, True)], os.path.join(raw, z + ".glb"))
                    jobs.append(z + ".glb")
            for old in os.listdir(out):
                if old not in jobs:
                    os.remove(os.path.join(out, old))
            pack(raw, out, jobs)
            sizes = {j[:-4]: os.path.getsize(os.path.join(out, j)) for j in jobs}
        dump(self.data(sizes), os.path.join(public, "data", "interiors", self.slug + ".json"))
        if public == PUBLIC:
            dump(self.index_entry(), os.path.join(ROOT, "blender", "interiors", self.slug, "index_entry.json"))
            save_index()
        return sizes


def pack(raw, out, names):
    subprocess.run(["node", os.path.join(ROOT, "blender", "interiors", "kit", "pack.mjs"), raw, out, *names], check=True, cwd=ROOT)


def save_index(entries=None, public=PUBLIC):
    """The list the game reads at start. Put together from every building's own blender/interiors/<slug>/index_entry.json, so
    any build may write it and nobody edits it by hand."""
    if entries is None:
        entries = []
        for path in sorted(glob.glob(os.path.join(ROOT, "blender", "interiors", "*", "index_entry.json"))):
            with open(path, encoding="utf-8") as f:
                entries.append(json.load(f))
    path = os.path.join(public, "data", "interiors", "index.json")
    dump(dict(version=1, kit="data/interiors/kit.json", buildings=entries), path)
    if public == PUBLIC:
        # Adds "ground". It needs shapely, which only the pipeline's own Python has.
        venv = [p for p in (os.path.join(ROOT, ".venv", "Scripts", "python.exe"), os.path.join(ROOT, ".venv", "bin", "python")) if os.path.exists(p)]
        subprocess.run([*venv, sys.executable][:1] + [os.path.join(ROOT, "blender", "interiors", "kit", "ground.py"), path], check=True, cwd=ROOT)


def save_kit(items, slug=None, public=PUBLIC):
    """kit.json, or with a slug a building's own <slug>_kit.json. The surface table stands in the shared one only."""
    name = slug + "_kit" if slug else "kit"
    dump({k: v for k, v in dict(version=1, model="models/interiors/%s.glb" % name, surfaces=None if slug else surfaces.table(), items=items).items() if v is not None},
         os.path.join(public, "data", "interiors", name + ".json"))
