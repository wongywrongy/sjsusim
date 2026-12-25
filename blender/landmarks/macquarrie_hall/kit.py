"""Shared build steps for macquarrie_hall and music_building: mesh with colour swatches, walls with holes, letters,
materials, GLB export, override.json / structure.json and CPU previews. Based on the kits of dwight_bentel_hall and city_hall.
All textures are made in code.
"""
import json
import math
import os
import re
import subprocess

import bpy
import numpy as np

from lib import footprint, geo, gltf, lidar, mats, paths, render as R, scene, texgen as T
from lib.geo import WF, add, mul

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(HERE, "pack.mjs")
TRACK = "macquarrie_music"
YZERO = 26.33                                     # NAVD88 height of world Y = 0


def h01(*k):
    """A stable random number 0..1 for a tuple of numbers."""
    x = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(k)) + 78.233) * 43758.5453
    return x - math.floor(x)


# ------------------------------------------------------------------------------------------------------ mesh
class Kit(geo.Mesh):
    """geo.Mesh where a material name found in `swatches` means one flat colour of the shared "paint" material."""

    def __init__(self, name, lod, swatches, far):
        super().__init__(name, lod)
        self.sw, self.far = list(swatches), far

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if self.lod:
            mat = self.far.get(mat, mat)
        if mat in self.sw:
            i = self.sw.index(mat)
            uv = [((i % 8 + 0.5) / 8, 1 - (i // 8 + 0.5) / 8)] * len(idx)
            mat = "paint"
        super().face(idx, mat, smooth, uv, isl)

    def quad(self, wf, s0, s1, z0, z1, out, mat, uv=None):
        self.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3(), uv=uv)

    def ledge(self, wf, s0, s1, o0, o1, z, mat, up=True):
        self.poly([wf.P(s0, z, o0), wf.P(s1, z, o0), wf.P(s1, z, o1), wf.P(s0, z, o1)], mat, (0, 0, 1 if up else -1))

    def wallgrid(self, wf, z0, z1, mat, holes=(), s0=0.0, s1=None, out=0.0, depth=0.0, side=None):
        """A wall plane with rectangular holes (s0, s1, z0, z1); depth: how far their sides run back."""
        s1 = wf.L if s1 is None else s1
        ss = sorted({round(x, 5) for x in [s0, s1] + [q for h in holes for q in h[:2]]})
        zs = sorted({round(x, 5) for x in [z0, z1] + [q for h in holes for q in h[2:]]})
        for a, b in zip(ss, ss[1:]):
            for c, d in zip(zs, zs[1:]):
                x, y = (a + b) / 2, (c + d) / 2
                if not any(h[0] < x < h[1] and h[2] < y < h[3] for h in holes):
                    self.quad(wf, a, b, c, d, out, mat)
        if depth:
            for h in holes:
                self.reveal(wf, *h, out, out - depth, side or mat)

    def reveal(self, wf, a, b, c, d, o0, o1, mat):
        if self.lod and o0 - o1 < 0.3:
            return
        self.poly([wf.P(a, c, o0), wf.P(b, c, o0), wf.P(b, c, o1), wf.P(a, c, o1)], mat, (0, 0, 1))
        self.poly([wf.P(a, d, o0), wf.P(b, d, o0), wf.P(b, d, o1), wf.P(a, d, o1)], mat, (0, 0, -1))
        self.poly([wf.P(a, c, o0), wf.P(a, d, o0), wf.P(a, d, o1), wf.P(a, c, o1)], mat, wf.d3())
        self.poly([wf.P(b, c, o0), wf.P(b, d, o0), wf.P(b, d, o1), wf.P(b, c, o1)], mat, mul(wf.d3(), -1.0))

    def bar(self, wf, s0, s1, z0, z1, o0, o1, mat, skip="K"):
        """Joinery: a box in the near model, a flat strip (or nothing, if thin) in the far one."""
        if self.lod:
            if min(s1 - s0, z1 - z0) >= 0.09:
                self.quad(wf, s0, s1, z0, z1, o0 + 0.02, mat)
            return
        self.wbox(wf, s0, s1, o0, o1, z0, z1, mat, skip=skip)

    def leaf(self, wf, s0, s1, z0, z1, out, frame="white", glass="glass", panel=None, stile=0.11, hinge="L"):
        """One glazed door leaf with a push bar."""
        self.quad(wf, s0, s1, z0, z1, out, glass)
        f0, f1 = out, out + 0.045
        self.bar(wf, s0, s0 + stile, z0, z1, f0, f1, frame)
        self.bar(wf, s1 - stile, s1, z0, z1, f0, f1, frame)
        self.bar(wf, s0 + stile, s1 - stile, z0, z0 + 0.25, f0, f1, frame, skip="KLRB")
        self.bar(wf, s0 + stile, s1 - stile, z1 - 0.12, z1, f0, f1, frame, skip="KLRT")
        if self.lod:
            return
        m = z0 + 0.92
        for z in (m, m + 0.32):
            self.wbox(wf, s0 + stile, s1 - stile, f0, f1 - 0.01, z - 0.02, z + 0.02, frame, skip="KLR")
        if panel:
            self.quad(wf, s0 + stile, s1 - stile, m + 0.02, m + 0.3, f0 + 0.01, panel)
        x = s1 - 0.075 if hinge == "L" else s0 + 0.02
        self.wbox(wf, x, x + 0.055, f1, f1 + 0.03, m - 0.08, m + 0.36, "metal", skip="K")

    def rail(self, pts, mat="black", r=0.022, posts=()):
        """A pipe rail along 3D points; posts: (point, z of its foot)."""
        if self.lod:
            return
        for a, b in zip(pts, pts[1:]):
            self.cyl(a, b, r, mat, n=6, caps=True)
        for p, z in posts:
            self.cyl((p[0], p[1], z), p, r, mat, n=6)

    def fret(self, wf, s0, z1, nx, ny, px, py, slot, margin, segs, out, depth, mat, back="void", scale=1.0):
        """A pierced panel. Its slots run along segments (x0, y0, x1, y1) of a grid of nx by ny nodes, y down from the top."""
        w, h = (nx - 1) * px + slot + 2 * margin, (ny - 1) * py + slot + 2 * margin
        if self.lod:
            self.quad(wf, s0, s0 + w, z1 - h, z1, out, mat + "_far")
            return w, h
        xs, ys = [0.0], [0.0]
        for i in range(nx):
            xs += [margin + i * px, margin + i * px + slot]
        for i in range(ny):
            ys += [margin + i * py, margin + i * py + slot]
        xs.append(w), ys.append(h)
        C, D = len(xs) - 1, len(ys) - 1
        hole = np.zeros((D, C), dtype=bool)
        for x0, y0, x1, y1 in segs:
            hole[2 * min(y0, y1) + 1:2 * max(y0, y1) + 2, 2 * min(x0, x1) + 1:2 * max(x0, x1) + 2] = True
        self.quad(wf, s0, s0 + w, z1 - h, z1, out - depth, back)
        for j in range(D):
            i = 0
            while i < C:
                k = i
                while k < C and hole[j, k] == hole[j, i]:
                    k += 1
                a, b, c, d = s0 + xs[i], s0 + xs[k], z1 - ys[j + 1], z1 - ys[j]
                if not hole[j, i]:
                    self.quad(wf, a, b, c, d, out, mat)
                else:
                    self.poly([wf.P(a, c, out), wf.P(a, d, out), wf.P(a, d, out - depth), wf.P(a, c, out - depth)], mat, wf.d3())
                    self.poly([wf.P(b, c, out), wf.P(b, d, out), wf.P(b, d, out - depth), wf.P(b, c, out - depth)], mat, mul(wf.d3(), -1.0))
                    for q in range(i, k):
                        a, b = s0 + xs[q], s0 + xs[q + 1]
                        if not hole[j + 1, q]:
                            self.ledge(wf, a, b, out - depth, out, c, mat)
                        if not hole[j - 1, q]:
                            self.ledge(wf, a, b, out - depth, out, d, mat, up=False)
                i = k
        return w, h


# ---- plain capitals drawn with straight strokes, my own shapes: width, [(x0, y0, x1, y1)] in letter heights
_L = {
    "M": (0.78, [(0, 0, 0, 1), (0, 1, .39, .25), (.39, .25, .78, 1), (.78, 1, .78, 0)]),
    "A": (0.74, [(0, 0, .37, 1), (.37, 1, .74, 0), (.14, .36, .6, .36)]),
    "C": (0.62, [(.62, .8, .42, 1), (.42, 1, .2, 1), (.2, 1, 0, .76), (0, .76, 0, .24), (0, .24, .2, 0), (.2, 0, .42, 0), (.42, 0, .62, .2)]),
    "Q": (0.72, [(.5, 1, .22, 1), (.22, 1, 0, .76), (0, .76, 0, .24), (0, .24, .22, 0), (.22, 0, .5, 0), (.5, 0, .72, .24), (.72, .24, .72, .76), (.72, .76, .5, 1), (.44, .28, .76, -.06)]),
    "U": (0.64, [(0, 1, 0, .25), (0, .25, .18, 0), (.18, 0, .46, 0), (.46, 0, .64, .25), (.64, .25, .64, 1)]),
    "R": (0.58, [(0, 0, 0, 1), (0, 1, .4, 1), (.4, 1, .56, .86), (.56, .86, .56, .62), (.56, .62, .4, .48), (0, .48, .4, .48), (.32, .48, .58, 0)]),
    "I": (0.0, [(0, 0, 0, 1)]),
    "E": (0.5, [(0, 0, 0, 1), (0, 1, .5, 1), (0, .52, .42, .52), (0, 0, .5, 0)]),
    "H": (0.62, [(0, 0, 0, 1), (.62, 0, .62, 1), (0, .52, .62, .52)]),
    "L": (0.48, [(0, 1, 0, 0), (0, 0, .48, 0)]),
    "S": (0.54, [(.54, .82, .38, 1), (.38, 1, .16, 1), (.16, 1, 0, .84), (0, .84, 0, .66), (0, .66, .54, .34), (.54, .34, .54, .16), (.54, .16, .38, 0), (.38, 0, .16, 0), (.16, 0, 0, .18)]),
}


def text_width(text, h, gap=0.3, space=0.5):
    return sum((space if c == " " else _L[c][0] + gap) for c in text) * h - gap * h


def letters(m, wf, centre, z, text, h, mat, out=0.0, thick=0.05, stroke=0.15, gap=0.3, space=0.5):
    """Plain metal letters centred on the wall, baseline z."""
    if m.lod:
        return
    x, w = centre - text_width(text, h, gap, space) / 2, stroke * h / 2.0
    for ch in text:
        if ch == " ":
            x += space * h
            continue
        adv, strokes = _L[ch]
        for i, (x0, y0, x1, y1) in enumerate(strokes):
            ax, ay, bx, by = x + x0 * h, z + y0 * h, x + x1 * h, z + y1 * h
            ln = math.hypot(bx - ax, by - ay)
            dx, dy = (bx - ax) / ln, (by - ay) / ln
            ax, ay, bx, by = ax - dx * w, ay - dy * w, bx + dx * w, by + dy * w
            nx, ny = -dy * w, dx * w
            ring = [(ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny), (ax + nx, ay + ny)]
            f = out + thick + 0.0015 * i
            m.poly([wf.P(p, q, f) for p, q in ring], mat, wf.n3())
            for k in range(4):
                (p0, q0), (p1, q1) = ring[k], ring[(k + 1) % 4]
                m.poly([wf.P(p0, q0, out - 0.01), wf.P(p1, q1, out - 0.01), wf.P(p1, q1, f), wf.P(p0, q0, f)], mat, add(mul(wf.d3(), q1 - q0), (0, 0, p0 - p1)))
        x += (adv + gap) * h


# ------------------------------------------------------------------------------------------------- materials
def half(a):
    h, w = a.shape[:2]
    return a.reshape(h // 2, 2, w // 2, 2, -1).mean(axis=(1, 3))


def palette(folder, swatches):
    """swatches: {name: (colour, roughness, metallic)} -> base and ORM image of 8 x 8 cells."""
    base, orm = np.zeros((128, 128, 3)), np.ones((128, 128, 3))
    for i, (c, r, me) in enumerate(swatches.values()):
        y, x = i // 8 * 16, i % 8 * 16
        base[y:y + 16, x:x + 16] = T.rgb(c)
        orm[y:y + 16, x:x + 16] = (1.0, r, me)
    return T.write_png(os.path.join(folder, "paint.png"), base), T.write_png(os.path.join(folder, "paint_orm.png"), orm)


def library(prefix, specs, swatches, folder, far, used):
    """specs: {key: dict(tex=TexSet, like=key, tint, color, rough, metal, normal)} -> materials and texture sizes."""
    out, size, img = {}, {}, {}
    os.makedirs(folder, exist_ok=True)
    tag = "_far" if far else ""
    if "paint" in used:
        b, o = palette(folder, swatches)
        out["paint"] = mats.pbr(prefix + "_paint" + tag, base=b, orm=o)
    for k in used:
        if k == "paint":
            continue
        s = specs[k]
        src = s.get("like", k)
        ts = specs[src].get("tex")
        base = normal = None
        if ts is not None:
            if src not in img:
                n = specs[src].get("normal")
                img[src] = (T.write_png(os.path.join(folder, src + tag + ".png"), half(ts.base) if far else ts.base),
                            T.write_png(os.path.join(folder, src + "_normal.png"), ts.normal(n)) if n and not far else None)
            base, normal = img[src]
            size[k] = ts.meters
        out[k] = mats.pbr("%s_%s%s" % (prefix, k, tag), color=s.get("color", "#cccccc"), base=base, normal=normal, tint=s.get("tint"),
                          roughness=s.get("rough", 0.85), metallic=s.get("metal", 0.0))
    return out, size


# ---------------------------------------------------------------------------------------------------- output
def export(name, objs, source):
    path = os.path.join(paths.MODELS_LANDMARKS, name + ".glb")
    raw = paths.scratch(TRACK, name + "_raw.glb")
    gltf.export_glb(raw, objs, compression=None, image_quality=88)
    r = subprocess.run(["node", PACK, raw, path, source], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    print("[export] %s: %d triangles, %d draw calls, %.2f MB, %.1f MB textures in memory, bbox within %.3f m"
          % (name, rep["triangles"], rep["primitives"], rep["bytes"] / 1048576, rep["textureMemoryMB"], worst))


def write_json(folder, file, data):
    text = json.dumps(data, indent=1)
    text = re.sub(r"\[\s+(-?[\d.]+(?:,\s+-?[\d.]+)*)\s+\]", lambda k: "[" + re.sub(r"\s+", "", k.group(1)) + "]", text)
    with open(os.path.join(folder, file), "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def game(fr, q):
    return [round(c, 3) + 0.0 for c in fr.grid_to_game(q[0], q[1])]


def build(name, osm, model, specs, swatches, far, folder, collision, structure=None, views=None):
    """The whole job: both models, .blend, override.json, structure.json, then the preview views asked for."""
    args = paths.script_args()
    scene.reset()
    b = footprint.building(osm)
    fr, base = b["frame"], b["manifest"]["baseY"]
    near = None
    for lod in (0, 1):
        m = Kit(name, lod, swatches, far)
        model(m)
        lib, size = library(name, specs, swatches, os.path.join(folder, "textures"), lod == 1, m.mats)
        m.to_object(fr, lib, scene.collection(name + ("_lod1" if lod else "")), tex_scale=size)
        export(name + ("_lod1" if lod else ""), m.objects, name + "/build.py")
        for o in m.objects:
            o.hide_render = (lod == 1) != ("--far" in args)
    scene.save_blend(paths.landmark(name, name + ".blend"))
    write_json(folder, "override.json", {"w%d" % osm: {
        "baseY": base, "model": {"path": "models/landmarks/%s.glb" % name, "lod1Path": "models/landmarks/%s_lod1.glb" % name},
        "collision": {"type": "polygons", "polygons": [[game(fr, q) for q in ring] for ring in collision]}}})
    if structure:
        y = lambda z: round(base + z, 3)  # noqa: E731
        floors = []
        for f in structure["floors"]:
            o = {"id": f["id"], "ring": [game(fr, q) for q in f["ring"]]}
            if "slope" in f:
                p, za, q, zb = f["slope"]
                o["slope"] = [*game(fr, p), y(za), *game(fr, q), y(zb)]
            else:
                o["y"] = y(f["y"])
            if "riser" in f:
                o["riser"] = f["riser"]
            floors.append(o)
        write_json(folder, "structure.json", {"building": "w%d" % osm, "floors": floors,
                                              "walls": [[*game(fr, w[:2]), *game(fr, w[2:4]), y(w[4]), y(w[5])] for w in structure["walls"]], "blocks": [], "terrain": []})
    if "--views" in args:
        pick = args[args.index("--views") + 1].split(",")
        shoot(name, fr, base, {k: v for k, v in views.items() if pick == ["all"] or any(k.startswith(p) for p in pick)}, "w%d" % osm, "_far" if "--far" in args else "")


# --------------------------------------------------------------------------------------------------- preview
def shoot(name, fr, base, views, own, tag):
    """views: {label: (eye u, v, z, target u, v, z, lens, sun azimuth, sun elevation)} in the grid frame."""
    us = np.arange(-90, 90.1, 2.0)
    ras = lidar.Raster("ground")
    P = []
    for v in us:
        for u in us:
            h = float(np.nan_to_num(ras.nearest(*fr.grid_to_game(u, v)) - YZERO - base, nan=0.0))
            P.append((*fr.grid_to_blender(u, v), h - 0.02))
    n = len(us)
    F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(P, [], F)
    me.materials.append(mats.flat("preview_paving", "#a09a8d", 1.0))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("preview_terrain", me))
    R.ground(2000.0, z=-1.5)
    files = []
    for label, (a, b, c, d, e, f, lens, saz, sel) in views.items():
        R.sky(sun_elevation=sel, sun_azimuth=saz)
        cam = R.camera("cam_" + label, (*fr.grid_to_blender(a, b), c), (*fr.grid_to_blender(d, e), f), lens=lens)
        out = os.path.join(paths.REPO, ".tmp", TRACK, "views", "%s_%s%s.png" % (name, label, tag))
        files.append(R.still(out, cam, mode="cpu", size=(960, 600), samples=20, exposure=-3.15, look="AgX - Medium High Contrast", threads=10))
    R.sheet(files, paths.scratch(TRACK, "%s%s.jpg" % (name, tag)), labels=list(views), cols=2, cell=(960, 600))
