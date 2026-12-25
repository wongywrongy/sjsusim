"""Build and preview steps for spartan_complex, spartan_memorial and art_building (copied from sweeney_hall/kit.py, plus
windows, curtain walls, flat-roofed blocks and tile roofs). The three folders hold the same file.
"""
import json
import math
import os
import subprocess

import bpy
import numpy as np

from lib import footprint, geo, gltf, lidar, mats, paths, render as R, scene, texgen

PACK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pack.mjs")
YZERO = 26.33                                     # NAVD88 height of world Y = 0


# ------------------------------------------------------------------------------------------------ materials
def half(a):
    h, w = a.shape[:2]
    return a.reshape(h // 2, 2, w // 2, 2, -1).mean(axis=(1, 3))


def library(prefix, specs, folder, far=False):
    """specs: {key: dict(tex=TexSet or None, color, tint, rough, metal, emit, night, normal, far=other key)}.
    Returns ({key: material}, {key: size in meters}). The far set drops normal maps and halves the images."""
    out, size = {}, {}
    for k, s in specs.items():
        if far and s.get("far"):
            continue
        name = "%s_%s%s" % (prefix, k, "_far" if far else "")
        base = normal = None
        ts = s.get("tex")
        if ts is not None:
            img = half(ts.base) if far else ts.base
            base = texgen.write_png(os.path.join(folder, k + ("_far" if far else "") + ".png"), img)
            if s.get("normal") and not far:
                normal = texgen.write_png(os.path.join(folder, k + "_normal.png"), ts.normal(s["normal"]))
            size[k] = ts.meters
        m = mats.pbr(name, color=s.get("color", "#cccccc"), base=base, normal=normal, tint=s.get("tint"), roughness=s.get("rough", 0.8),
                     metallic=s.get("metal", 0.0), emission=s.get("emit"), emission_strength=s.get("power", 1.0))
        for key, v in (s.get("extras") or {}).items():
            m[key] = v
        out[k] = m
    if far:
        for k, s in specs.items():
            if s.get("far"):
                out[k] = out[s["far"]]
                if s["far"] in size:
                    size[k] = size[s["far"]]
    return out, size


def merge_far(mesh, specs):
    """The far model folds some materials into others (specs[key]["far"]), so it needs fewer draw calls."""
    for k, s in specs.items():
        if s.get("far") and k in mesh.mats:
            a, b = mesh.mats.index(k), mesh.slot(s["far"])
            mesh.fmat = [b if i == a else i for i in mesh.fmat]
    used = sorted(set(mesh.fmat))
    mesh.mats = [mesh.mats[i] for i in used]
    mesh.fmat = [used.index(i) for i in mesh.fmat]
    mesh._slot = {n: i for i, n in enumerate(mesh.mats)}


# ------------------------------------------------------------------------------------------------- output
def export(track_file, name, objs, extras=False):
    """Float GLB from Blender, packed by pack.mjs. Returns a budget line."""
    path = os.path.join(paths.MODELS_LANDMARKS, name + ".glb")
    raw = paths.scratch("spartan_art", name + "_raw.glb")
    gltf.export_glb(raw, objs, compression=None, image_quality=88, extra={"export_extras": True} if extras else None)
    r = subprocess.run(["node", PACK, raw, path, track_file], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    line = {"triangles": rep["triangles"], "drawCalls": rep["primitives"], "MB": round(rep["bytes"] / 1048576, 2), "textureMemoryMB": round(rep["textureMemoryMB"], 1)}
    print("[export] %s %s bbox within %.3f m" % (name, line, worst))
    return line


def write_json(folder, file, data):
    text = json.dumps(data, indent=1)
    import re

    text = re.sub(r"\[\s+(-?[\d.]+),\s+(-?[\d.]+)\s+\]", r"[\1,\2]", text)
    text = re.sub(r"\[\s+(-?[\d.]+),\s+(-?[\d.]+),\s+(-?[\d.]+)\s+\]", r"[\1,\2,\3]", text)
    with open(os.path.join(folder, file), "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def game(fr, ring):
    return [[round(c, 2) + 0.0 for c in fr.grid_to_game(*q)] for q in ring]


def override(base, name, rings, **more):
    """One entry of override.json. rings: collision outlines in world meters."""
    model = {"path": "models/landmarks/%s.glb" % name, "lod1Path": "models/landmarks/%s_lod1.glb" % name}
    model.update(more.pop("model", {}))
    return dict({"baseY": base, "model": model, "collision": {"type": "polygons", "polygons": rings}}, **more)


# ------------------------------------------------------------------------------------------------- preview
def terrain(ax, az, base, half_size=200.0, step=2.5, color="#8d8a80", patches=()):
    ras = lidar.Raster("ground")
    xs = np.arange(round(ax) - half_size, round(ax) + half_size + 0.1, step)     # the nodes of the game terrain
    zs = np.arange(round(az) - half_size, round(az) + half_size + 0.1, step)
    X, Z = np.meshgrid(xs, zs)
    H = np.nan_to_num(ras.nearest(X, Z) - YZERO - base, nan=0.0)
    for p in patches:                                            # as pipeline/structures.py applies them
        ring = p["ring"]
        xx, zz = [q[0] for q in ring], [q[1] for q in ring]
        for j, i in zip(*np.nonzero((X > min(xx)) & (X < max(xx)) & (Z > min(zz)) & (Z < max(zz)))):
            x, z = float(X[j, i]), float(Z[j, i])
            if footprint.point_in_ring(x, z, ring):
                if "slope" in p:
                    x0, z0, y0, x1, z1, y1 = p["slope"]
                    t = ((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2)
                    H[j, i] = y0 + (y1 - y0) * min(1.0, max(0.0, t)) - base
                else:
                    H[j, i] = p["y"] - base
    for p in patches:                             # terrain patches of a structure.json
        inside = np.zeros(X.shape, dtype=bool)
        ring = p["ring"]
        for (xa, za), (xb, zb) in zip(ring, ring[1:] + ring[:1]):
            if za != zb:
                inside ^= ((za > Z) != (zb > Z)) & (X < (xb - xa) * (Z - za) / (zb - za) + xa)
        if "slope" in p:
            x0, z0, y0, x1, z1, y1 = p["slope"]
            t = np.clip(((X - x0) * (x1 - x0) + (Z - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2), 0, 1)
            y = y0 + (y1 - y0) * t
        else:
            y = p["y"]
        H = np.where(inside, y - base - 0.02, H)
    w = len(xs)
    P = [(X[j, i] - ax, az - Z[j, i], float(H[j, i])) for j in range(len(zs)) for i in range(w)]
    F = [(j * w + i, (j + 1) * w + i, (j + 1) * w + i + 1, j * w + i + 1) for j in range(len(zs) - 1) for i in range(w - 1)]
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(P, [], F)
    me.materials.append(mats.flat("preview_paving", color, 1.0))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    ob = bpy.data.objects.new("preview_terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    R.ground(2400.0, z=-3.2)


def neighbours(ax, az, base, skip, reach=260.0):
    """Plain blocks from the manifest, so the previews show what stands in front and behind."""
    with open(paths.MANIFEST, encoding="utf-8") as f:
        man = json.load(f)["buildings"]
    V, F = [], []
    for b in man:
        if b["id"] in skip or math.hypot(b["anchor"][0] - ax, b["anchor"][2] - az) > reach or b.get("kind") == "roof":
            continue
        z0, h = b["baseY"] - base, b.get("height") or 5.0
        for p in b["footprint"]:
            ring = [(x - ax, az - z) for x, z in p["outer"]]
            n, k = len(ring), len(V)
            V += [(x, y, z0 - 0.5) for x, y in ring] + [(x, y, z0 + h) for x, y in ring]
            F += [(k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i) for i in range(n)] + [tuple(range(k + n, k + 2 * n))]
    me = bpy.data.meshes.new("preview_blocks")
    me.from_pydata(V, [], F)
    me.materials.append(mats.flat("preview_block", "#b9b3a6", 0.9))
    ob = bpy.data.objects.new("preview_blocks", me)
    bpy.context.scene.collection.objects.link(ob)


def shoot(name, ax, az, base, views, skip, tag="", samples=16, size=(960, 640), cols=3, threads=10, patches=()):
    """views: {label: (eye x, z, height above base, look x, z, height, lens, sun azimuth, sun elevation)} in world meters.
    Writes one contact sheet .tmp/spartan_art/<name><tag>.jpg."""
    terrain(ax, az, base, 160.0, 1.0, patches=patches)
    neighbours(ax, az, base, skip)
    out = os.path.join(paths.REPO, ".tmp", "spartan_art", "views")
    files = []
    for label, (ex, ez, eh, tx, tz, th, lens, saz, sel) in views.items():
        R.sky(sun_elevation=sel, sun_azimuth=saz)
        cam = R.camera("cam_" + label, (ex - ax, az - ez, eh), (tx - ax, az - tz, th), lens=lens)
        f = os.path.join(out, "%s_%s%s.png" % (name, label, tag))
        files.append(R.still(f, cam, mode="cpu", size=size, samples=samples, exposure=-3.55, look="AgX - Medium High Contrast", threads=threads))
    return R.sheet(files, paths.scratch("spartan_art", "%s%s.jpg" % (name, tag)), labels=list(views), cols=cols, cell=(size[0] * 2 // 3, size[1] * 2 // 3))


# ------------------------------------------------------------------------------------------------- shared parts
def frame_of(entry):
    """The building's grid frame from its manifest outline; works for relations too."""
    ring = [tuple(p) for p in entry["footprint"][0]["outer"]]
    return footprint.Frame((entry["anchor"][0], entry["anchor"][2]), footprint.grid_angle(ring))


def railing(m, p, q, z, mat, h=1.07, post=1.8, picket=0.15, rails=(1.07, 0.12), t=0.045, z1=None):
    """Railing from p to q (u, v); z = foot at p, z1 = foot at q when it slopes. picket 0: rails and posts only."""
    if m.lod:
        return
    wf = geo.WF(p, q)
    z1 = z if z1 is None else z1

    def bar(s0, s1, a0, a1, w):                                  # a sloped flat bar, 4 long sides
        za, zb = z + (z1 - z) * s0 / wf.L, z + (z1 - z) * s1 / wf.L
        c = [[wf.P(s, zz + a, o) for o, a in ((-w, a0), (w, a0), (w, a1), (-w, a1))] for s, zz in ((s0, za), (s1, zb))]
        for i, n in ((0, (0, 0, -1)), (1, wf.n3()), (2, (0, 0, 1)), (3, geo.mul(wf.n3(), -1))):
            j = (i + 1) % 4
            m.poly([c[0][i], c[0][j], c[1][j], c[1][i]], mat, n)

    for r in rails:
        bar(0.0, wf.L, r - t, r, t / 2)
    n = max(1, round(wf.L / post))
    for i in range(n + 1):
        s = min(max(wf.L * i / n, t / 2), wf.L - t / 2)
        zz = z + (z1 - z) * s / wf.L
        m.wbox(wf, s - t / 2, s + t / 2, -t / 2, t / 2, zz - 0.12, zz + max(rails) - 0.01, mat, skip="TB")
    if picket:
        k = max(1, round(wf.L / picket))
        for i in range(1, k):
            s = wf.L * i / k
            zz = z + (z1 - z) * s / wf.L
            m.wbox(wf, s - 0.008, s + 0.008, -0.008, 0.008, zz + min(rails) - 0.01, zz + max(rails) - t + 0.005, mat, skip="TB")


def letters(m, text, wf, s, z, size, mat, depth=0.03, align="CENTER", width=None):
    """Plain raised letters on a wall: s = anchor along the wall, z = baseline, width = squeeze the line to this length."""
    if m.lod:
        return
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body, cu.size, cu.align_x, cu.resolution_u = text, size, align, 3
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = ob.to_mesh()
    vs = [tuple(v.co) for v in me.vertices]
    if width:
        k = width / (max(v[0] for v in vs) - min(v[0] for v in vs))
        vs = [(v[0] * k, v[1], v[2]) for v in vs]
    fs = [tuple(p.vertices) for p in me.polygons]
    count = {}
    for f in fs:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            count[(a, b)] = 1
    for f in fs:
        m.poly([wf.P(s + vs[i][0], z + vs[i][1], depth) for i in f], mat, wf.n3())
    for (a, b) in count:
        if (b, a) not in count:
            pa, pb = vs[a], vs[b]
            m.poly([wf.P(s + pa[0], z + pa[1], 0), wf.P(s + pb[0], z + pb[1], 0), wf.P(s + pb[0], z + pb[1], depth), wf.P(s + pa[0], z + pa[1], depth)], mat)
    ob.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)


class Structure:
    """structure.json in world meters from grid coordinates and heights above baseY."""

    def __init__(self, building, fr, base):
        self.b, self.fr, self.base = building, fr, base
        self.d = {"building": building, "floors": [], "walls": [], "blocks": [], "terrain": []}

    def g(self, u, v):
        return [round(c, 3) + 0.0 for c in self.fr.grid_to_game(u, v)]

    def ring(self, r):
        if len(r) == 4 and not isinstance(r[0], (tuple, list)):
            u0, u1, v0, v1 = r
            r = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        return [self.g(*p) for p in r]

    def y(self, z):
        return round(z + self.base, 3)

    def level(self, z, slope):
        if slope is None:
            return {"y": self.y(z)}
        p, za, q, zb = slope
        return {"slope": self.g(*p) + [self.y(za)] + self.g(*q) + [self.y(zb)]}

    def floor(self, name, ring, z=0.0, slope=None, riser=None):
        f = {"id": name, "ring": self.ring(ring)}
        f.update(self.level(z, slope))
        if riser:
            f["riser"] = riser
        self.d["floors"].append(f)

    def ground(self, name, ring, z=0.0, slope=None):
        t = {"name": name, "ring": self.ring(ring)}
        t.update(self.level(z, slope))
        self.d["terrain"].append(t)

    def wall(self, p, q, lo, hi):
        self.d["walls"].append(self.g(*p) + self.g(*q) + [self.y(lo), self.y(hi)])

    def block(self, ring, lo, hi):
        self.d["blocks"].append({"ring": self.ring(ring), "lo": self.y(lo), "hi": self.y(hi)})


# ------------------------------------------------------------------------------------- windows, walls, blocks, roofs
VARIANTS = 8          # panes in the glass picture: 0 clear 1 lit ceiling 2 pale curtain 3 green panel 4 dark tint 5 half blind 6 frosted 7 dark


def glass_atlas(panel="#1d3a33", tint="#1c2a29"):
    w, h = 1024, 256
    img = np.zeros((h, w, 3))
    k = w // VARIANTS
    y = np.linspace(1, 0, h)[:, None, None]                       # row 0 is the top of the image
    for i in range(VARIANTS):
        tone = np.array(texgen.rgb({0: "#2a363c", 1: "#364045", 2: "#8f938a", 3: panel, 4: tint, 5: "#2b373c", 6: "#97a5a2", 7: "#1d2528"}[i]))
        pane = np.repeat(np.repeat(tone[None, None, :], h, 0), k, 1) * (0.88 + 0.24 * y)
        if i == 1:
            for a in (30, 62):
                pane[a:a + 7, 14:k - 14] = np.array(texgen.rgb("#b9b49c"))
        if i in (2, 5):
            fold = 0.90 + 0.10 * np.sin(np.arange(k) * 0.45)[None, :, None]
            n = h if i == 2 else int(h * 0.42)
            pane[:n] = np.array(texgen.rgb("#a9a797"))[None, None, :] * fold
        img[:, i * k:(i + 1) * k] = pane
    return texgen.TexSet(img, np.zeros((h, w)), 0.1, (1.0, 1.0))


def pane_uv(i):
    e = 0.004
    return [(i / VARIANTS + e, 0.004), ((i + 1) / VARIANTS - e, 0.004), ((i + 1) / VARIANTS - e, 0.996), (i / VARIANTS + e, 0.996)]


def quad(m, wf, s0, s1, z0, z1, mat, out=0.0, uv=None):
    m.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3(), uv=uv)


def flat(m, ring, z, mat, up=True):
    m.poly([(u, v, z) for u, v in ring], mat, (0, 0, 1 if up else -1))


def rect(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def pane(m, wf, s0, s1, z0, z1, v, out=0.0):
    quad(m, wf, s0, s1, z0, z1, "glass", out, pane_uv(v))


def window(m, wf, s, w, z0, z1, v=0, bars=(1, 1), d=0.14, mat="white", frame="frame", t=0.06, surround=None):
    """One window in a hole that facade() has cut (near) or laid on the wall (far)."""
    a, b = s - w / 2, s + w / 2
    if m.lod:
        pane(m, wf, a, b, z0, z1, v, 0.03)
        return
    n = wf.n3()
    up = (0, 0, 1)
    for p, q, hint in (((a, z0), (b, z0), up), ((a, z1), (b, z1), (0, 0, -1)), ((a, z0), (a, z1), wf.d3()), ((b, z0), (b, z1), geo.mul(wf.d3(), -1))):
        m.poly([wf.P(*p), wf.P(*q), wf.P(*q, -d), wf.P(*p, -d)], mat, hint)
    pane(m, wf, a, b, z0, z1, v, -d)
    for r in ((a, a + t, z0, z1), (b - t, b, z0, z1), (a + t, b - t, z0, z0 + t), (a + t, b - t, z1 - t, z1)):
        m.wbox(wf, r[0], r[1], -d, -d + 0.05, r[2], r[3], frame, skip="K")
    for i in range(1, bars[0] + 1):
        x = a + w * i / (bars[0] + 1)
        m.wbox(wf, x - t * 0.35, x + t * 0.35, -d, -d + 0.035, z0 + t, z1 - t, frame, skip="KTB")
    for i in range(1, bars[1] + 1):
        z = z0 + (z1 - z0) * i / (bars[1] + 1)
        m.wbox(wf, a + t, b - t, -d, -d + 0.035, z - t * 0.35, z + t * 0.35, frame, skip="KLR")
    if surround:
        for r in ((a - 0.09, a, z0 - 0.09, z1 + 0.09), (b, b + 0.09, z0 - 0.09, z1 + 0.09), (a, b, z0 - 0.09, z0), (a, b, z1, z1 + 0.09)):
            m.wbox(wf, r[0], r[1], 0.0, 0.035, r[2], r[3], surround, skip="K")


def facade(m, wf, z0, z1, mat, rows=(), top=None, **kw):
    """A wall with rows of windows. rows = [(sill, head, [(center, width, variant), ...], options)]."""
    z = z0
    for r in sorted(rows, key=lambda r: r[0]):
        a, b, wins = r[0], r[1], sorted(r[2])
        o = dict(kw, **(r[3] if len(r) > 3 else {}))
        if not m.lod:
            if a > z + 1e-6:
                quad(m, wf, 0, wf.L, z, a, mat)
            s = 0.0
            for c, w, _ in wins:
                if c - w / 2 > s + 1e-6:
                    quad(m, wf, s, c - w / 2, a, b, mat)
                s = c + w / 2
            if s < wf.L - 1e-6:
                quad(m, wf, s, wf.L, a, b, mat)
            z = b
        for c, w, v in wins:
            window(m, wf, c, w, a, b, v, **dict({"mat": mat}, **o))
    m.wall(wf, z, z1, mat, top=top)


def spread(L, bay, w, rng, a=0.0, vs=(0, 0, 5, 7, 2)):
    """Evenly spaced windows: [(center, width, variant)]."""
    n = max(1, int((L - 2 * a) / bay))
    p = (L - 2 * a) / n
    return [(a + p * (i + 0.5), w, int(rng.choice(vs))) for i in range(n)]


def curtain(m, wf, cols, rows, pick, out=0.0, thick=0.07, deep=0.09, thin=(), mat="frame"):
    """Glass wall: cols = positions along the wall, rows = heights, pick(i, j) = pane; thin = columns with a slim dark bar."""
    for i in range(len(cols) - 1):
        for j in range(len(rows) - 1):
            pane(m, wf, cols[i], cols[i + 1], rows[j], rows[j + 1], pick(i, j), out)
    if m.lod:
        return
    for i, s in enumerate(cols):
        t = 0.03 if i in thin else thick
        a, b = max(cols[0], s - t / 2), min(cols[-1], s + t / 2)
        m.wbox(wf, a, b, out, out + (deep * 0.5 if i in thin else deep), rows[0], rows[-1], "dark" if i in thin else mat, skip="KTB")
    for z in rows:
        m.wbox(wf, cols[0], cols[-1], out, out + deep * 0.9, z - thick / 2, z + thick / 2, mat, skip="K")


def doors(m, wf, s, w, z, h, leaves=2, mat="frame", out=0.0, v=0, solid=False, transom=0.0):
    """Door leaves on a wall: glazed (metal frames) or solid with small glazed panels."""
    lw = w / leaves
    for i in range(leaves):
        a, b = s - w / 2 + lw * i, s - w / 2 + lw * (i + 1)
        if solid:
            m.wbox(wf, a + 0.015, b - 0.015, out, out + 0.05, z, z + h, mat, skip="KB")
            if not m.lod:
                for q in ((0.46, 0.66), (0.70, 0.90)):
                    pane(m, wf, a + lw * 0.2, b - lw * 0.2, z + h * q[0], z + h * q[1], 7, out + 0.055)
            continue
        pane(m, wf, a, b, z, z + h, v, out + 0.02)
        if m.lod:
            continue
        for r in ((a, a + .09, z, z + h), (b - .09, b, z, z + h), (a, b, z, z + .22), (a, b, z + h - .1, z + h), (a, b, z + .98, z + 1.05)):
            m.wbox(wf, r[0], r[1], out, out + 0.07, r[2], r[3], mat, skip="KB")
    if transom:
        pane(m, wf, s - w / 2, s + w / 2, z + h, z + h + transom, 1, out + 0.02)
    if not m.lod:
        t = z + h + transom
        for r in ((s - w / 2 - .08, s - w / 2, z, t), (s + w / 2, s + w / 2 + .08, z, t), (s - w / 2 - .08, s + w / 2 + .08, t, t + .08)):
            m.wbox(wf, r[0], r[1], out - 0.05, out + 0.09, r[2], r[3], mat, skip="KB")


def sides(u0, u1, v0, v1):
    """The four outer walls of a rectangle as wall frames, outside on the right."""
    return {"S": geo.WF((u0, v0), (u1, v0)), "E": geo.WF((u1, v0), (u1, v1)), "N": geo.WF((u1, v1), (u0, v1)), "W": geo.WF((u0, v1), (u0, v0))}


def block(m, u0, u1, v0, v1, roof, top, mat, low=-1.0, skip="", coping="frame", rows=None, cap=0.10, over=0.05, roof_mat="roof"):
    """Flat-roofed volume with a low parapet. rows = {side: window rows}; skip = sides built by hand."""
    rows = rows or {}
    for k, wf in sides(u0, u1, v0, v1).items():
        if k not in skip:
            facade(m, wf, low, top, mat, rows.get(k, ()))
        if not m.lod:
            quad(m, geo.WF(wf.p1, wf.p0), 0, wf.L, roof, top, mat, 0.22)
        if coping:
            m.wbox(wf, -over, wf.L + over, -0.24, over, top, top + cap, coping, skip="K" if m.lod else "")
    flat(m, rect(u0, u1, v0, v1), roof, roof_mat)


def tiles(m, p0, p1, z, slope, run, lo=None, hi=None, soffit="wood", t=0.12):
    """Barrel-tile roof plane with a closed underside. The eave runs p0 to p1 with the slope rising to the left."""
    m.roof(p0, p1, z, slope, run, "tile", lo=lo, hi=hi, flat_mat="tile_flat", tex=(1.92, 1.98))
    if soffit and not m.lod:
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        up = (-d[1], d[0])
        lo = lo or [(0, 0), (L, 0)]
        hi = hi or [(0, run), (L, run)]
        P = [(p0[0] + d[0] * a + up[0] * b, p0[1] + d[1] * a + up[1] * b, z + slope * b - t) for a, b in list(lo) + list(hi)[::-1]]
        m.poly(P, soffit, (0, 0, -1))
        if lo[0][1] == 0 and lo[-1][1] == 0:
            m.wbox(geo.WF(p0, p1), lo[0][0], lo[-1][0], -0.06, 0.0, z - t - 0.06, z - 0.02, soffit, skip="K")


def ridge(m, p, q, r=0.12):
    m.ridge_tiles(p, q, "tile" if m.lod == 0 else "tile_flat", r=r)


def barge(m, p, q, mat="wood", h=0.2, t=0.06, side=(0, 0)):
    """Board under a sloping roof edge, from p to q (u, v, z at the top of the board); side = outward direction."""
    if m.lod:
        return
    o = (side[0] * t, side[1] * t, 0)
    A, B = (p, q), (geo.sub(p, (0, 0, h)), geo.sub(q, (0, 0, h)))
    f = [A[0], A[1], B[1], B[0]]
    m.poly([geo.add(x, o) for x in f], mat, (side[0], side[1], 0))
    m.poly(f, mat, (-side[0], -side[1], 0))
    m.poly([B[0], B[1], geo.add(B[1], o), geo.add(B[0], o)], mat, (0, 0, -1))
    m.poly([A[0], A[1], geo.add(A[1], o), geo.add(A[0], o)], mat, (0, 0, 1))


def solids(st, fr, rects, lo, hi):
    """Collision rectangles: blocks of structure.json and outlines for override.json."""
    rings = []
    for r in rects:
        h = r[4] if len(r) > 4 else hi
        st.block(tuple(float(c) for c in r[:4]), lo, h)
        rings.append(game(fr, rect(*r[:4])))
    return rings


def finish(here, name, bid, base, sp, model, solid, views, height=3.8):
    """Everything after the modeling: both GLBs, the .blend, override.json, structure.json, budgets and previews."""
    args = paths.script_args()
    scene.reset()
    entry = footprint.manifest_entry(bid)
    fr = frame_of(entry)
    objs, budgets = {}, {}
    for lod in (0, 1):
        st = Structure(bid, fr, base)
        m = geo.Mesh(name + ("_lod1" if lod else ""), lod=lod)
        model(m, st)
        if lod:
            merge_far(m, sp)
        lib, size = library(name, sp, os.path.join(here, "textures"), far=lod == 1)
        size.pop("glass", None)
        file = name + ("_lod1" if lod else "")
        used = {k: lib[k] for k in m.mats}
        m.to_object(fr, used, scene.collection(file), tex_scale=size)
        objs[lod] = m.objects
        budgets[file] = export(name + "/build.py", file, m.objects, extras=any(q.get("extras") for q in sp.values()))
        print("[materials]", file, [used[k].name for k in m.mats])
    for lod, oo in objs.items():
        for o in oo:
            o.hide_render = lod == 1
    scene.save_blend(paths.landmark(name, name + ".blend"))
    if st.d["floors"]:
        rings = solids(st, fr, solid, -1.0, height)
        with open(os.path.join(here, "structure.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(st.d, separators=(",", ":")).replace('"walls"', '\n"walls"').replace('"blocks"', '\n"blocks"').replace('"terrain"', '\n"terrain"') + "\n")
    else:
        rings = [game(fr, r if isinstance(r[0], tuple) else rect(*r[:4])) for r in solid]     # a rectangle or a free outline
    write_json(here, "override.json", {bid: override(base, name, rings)})
    write_json(here, "budgets.json", budgets)
    if "--no-preview" in args:
        return fr
    far = "--lod1" in args
    for lod, oo in objs.items():
        for o in oo:
            o.hide_render = lod != (1 if far else 0)
    g = fr.grid_to_game
    vv = {k: (*g(q[0], q[1]), q[2], *g(q[3], q[4]), q[5], q[6], q[7], q[8]) for k, q in views.items()}
    pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(vv)
    shoot(name, entry["anchor"][0], entry["anchor"][2], base, {k: v for k, v in vv.items() if any(k.startswith(p) for p in pick)},
          {bid}, tag="_far" if far else "", samples=14, patches=st.d["terrain"])
    return fr
