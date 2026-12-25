"""Building blocks, export and previews shared by the two 1950s halls (Hugh Gillis Hall, Dudley Moorhead Hall).
Everything is authored in the building's grid frame (see blender/lib/geo.py). Textures: fifties_tex.py."""
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import fifties_tex as tex  # noqa: E402
from lib import footprint, geo, gltf, lidar, mats, paths, render as R, scene  # noqa: E402
from lib.geo import WF, add, mul  # noqa: E402

SW, PIC = tex.swatch_uvs(), tex.pictures()
Y0 = 26.33                                    # NAVD88 height of world Y = 0


def h01(*k):
    x = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(k)) + 78.233) * 43758.5453
    return x - math.floor(x)


class Hole:
    def __init__(self, s0, s1, z0, z1):
        self.s0, self.s1, self.z0, self.z1 = s0, s1, z0, z1


BLINDS = (("dark1", .20), ("dark2", .12), ("light1", .10), ("vblind", .16), ("vopen", .10), ("hblind", .12), ("hhalf", .12), ("shade", .08))


class Kit(geo.Mesh):
    far = {}                                  # material -> plain colour in the atlas, for the far model

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if self.lod:
            mat = self.far.get(mat, mat)
        if mat in SW:
            uv, mat = [SW[mat]] * len(idx), "atlas"
        super().face(idx, mat, smooth, uv, isl)

    # ---- flat pieces
    def quad(self, wf, s0, s1, z0, z1, out, mat, uv=None):
        self.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3(), uv=uv)

    def pane(self, wf, s0, s1, z0, z1, out, pic, flip=False, part=(0, 0, 1, 1)):
        u0, v0, u1, v1 = PIC[pic]
        a, b = u0 + (u1 - u0) * part[0], u0 + (u1 - u0) * part[2]
        c, d = v0 + (v1 - v0) * part[1], v0 + (v1 - v0) * part[3]
        if flip:
            a, b = b, a
        self.quad(wf, s0, s1, z0, z1, out, "atlas", uv=[(a, c), (b, c), (b, d), (a, d)])

    def bar(self, wf, s0, s1, z0, z1, back, front, mat, skip="K"):
        self.wbox(wf, s0, s1, back, front, z0, z1, mat, skip=skip)

    # ---- walls
    def wall(self, wf, z0, z1, mat, holes=(), s0=0.0, s1=None, out=0.0, panel=None):
        """A wall plane with rectangular holes. panel = (panels along the wall, height of the top joint): UVs that
        count facing panels, for the material "panel"."""
        s1 = wf.L if s1 is None else s1
        ss = sorted({round(q, 5) for q in [s0, s1] + [k for h in holes for k in (h.s0, h.s1)] if s0 - 1e-6 <= q <= s1 + 1e-6})
        zs = sorted({round(q, 5) for q in [z0, z1] + [k for h in holes for k in (h.z0, h.z1)] if z0 - 1e-6 <= q <= z1 + 1e-6})
        ph = 5 * h01(wf.p0[0], wf.p0[1])
        for a, b in zip(ss[:-1], ss[1:]):
            for c, d in zip(zs[:-1], zs[1:]):
                m = ((a + b) / 2, (c + d) / 2)
                if any(h.s0 < m[0] < h.s1 and h.z0 < m[1] < h.z1 for h in holes):
                    continue
                uv = None
                if panel:
                    n, top = panel
                    f = lambda s, z: ((s - s0) / (s1 - s0) * n / 4.0 + int(ph) / 4.0, (z - top) / 1.70 / 3.0)      # noqa: E731
                    uv = [f(a, c), f(b, c), f(b, d), f(a, d)]
                self.quad(wf, a, b, c, d, out, mat, uv)

    def reveal(self, wf, h, out0, out1, mat, sill=None, skip=""):
        A = wf.P
        if "B" not in skip:
            self.poly([A(h.s0, h.z0, out0), A(h.s1, h.z0, out0), A(h.s1, h.z0, out1), A(h.s0, h.z0, out1)], sill or mat, (0, 0, 1))
        if "T" not in skip:
            self.poly([A(h.s0, h.z1, out0), A(h.s1, h.z1, out0), A(h.s1, h.z1, out1), A(h.s0, h.z1, out1)], mat, (0, 0, -1))
        if "L" not in skip:
            self.poly([A(h.s0, h.z0, out0), A(h.s0, h.z1, out0), A(h.s0, h.z1, out1), A(h.s0, h.z0, out1)], mat, wf.d3())
        if "R" not in skip:
            self.poly([A(h.s1, h.z0, out0), A(h.s1, h.z1, out0), A(h.s1, h.z1, out1), A(h.s1, h.z0, out1)], mat, mul(wf.d3(), -1.0))

    def window(self, wf, h, out, n=1, frame="alu", rows=(), sub=1, fw=0.055, bar=0.03, depth=0.06, reveal=None, wall=0.0, alt=None, pics=BLINDS, sill=None):
        """Glazing in the hole: n main lights with a heavy mullion between them, `sub` columns each, bars at the
        fractions `rows` of the height. alt: other fractions for every second pair of lights. reveal: material."""
        if reveal:
            self.reveal(wf, h, wall, out, reveal, sill=sill)
        w = (h.s1 - h.s0) / n
        if self.lod:
            k = max(1, int(round((h.s1 - h.s0) / 2.4)))
            for i in range(k):
                self.pane(wf, h.s0 + (h.s1 - h.s0) * i / k, h.s0 + (h.s1 - h.s0) * (i + 1) / k, h.z0, h.z1, out, "far")
            return
        group = None
        for i in range(n):
            a, b = h.s0 + w * i, h.s0 + w * (i + 1)
            r = h01(i // 2 if n > 6 else i, h.z0, wf.p0[0], wf.p0[1]) if h01(i, h.z0, wf.p0[1]) < 0.6 or group is None else group
            group = r
            t = 0.0
            pic = pics[-1][0]
            tot = sum(q[1] for q in pics)
            for name, p in pics:
                t += p / tot
                if r < t:
                    pic = name
                    break
            self.pane(wf, a, b, h.z0, h.z1, out, pic, flip=h01(i, 3.3, h.z0) < 0.5)
            rr = alt if alt is not None and (i // 1) % 2 else rows
            for q in rr:
                z = h.z0 + (h.z1 - h.z0) * q
                self.bar(wf, a, b, z - fw * .4, z + fw * .4, out, out + depth * .8, frame, "KLR")
            for j in range(1, sub):
                x = a + w * j / sub
                self.bar(wf, x - bar / 2, x + bar / 2, h.z0, h.z1, out, out + depth * .7, frame, "KTB")
            if i:
                self.bar(wf, a - fw / 2, a + fw / 2, h.z0, h.z1, out, out + depth, frame, "KTB")
        self.bar(wf, h.s0, h.s0 + fw, h.z0, h.z1, out, out + depth, frame, "KLTB")
        self.bar(wf, h.s1 - fw, h.s1, h.z0, h.z1, out, out + depth, frame, "KRTB")
        self.bar(wf, h.s0, h.s1, h.z0, h.z0 + fw, out, out + depth, frame, "KLRB")
        self.bar(wf, h.s0, h.s1, h.z1 - fw, h.z1, out, out + depth, frame, "KLRT")

    def door(self, wf, h, out, leaves=2, frame="greydoor", leaf="greydoor", top=2.13, glazed=(0.12, 0.92), midrail=0.42, wall=0.0, reveal=None, pic="door", solid=False):
        """Doors standing at the bottom of the hole; anything above `top` is a glazed transom."""
        if reveal:
            self.reveal(wf, h, wall, out, reveal, skip="B")
        zt = min(h.z0 + top, h.z1)
        f = 0.06
        if self.lod:
            if not solid:
                self.pane(wf, h.s0, h.s1, h.z0, h.z1, out, pic)
            else:
                self.quad(wf, h.s0, h.s1, h.z0, h.z1, out, leaf)
            return
        self.bar(wf, h.s0, h.s0 + f, h.z0, h.z1, out, out + .09, frame, "KLTB")
        self.bar(wf, h.s1 - f, h.s1, h.z0, h.z1, out, out + .09, frame, "KRTB")
        self.bar(wf, h.s0 + f, h.s1 - f, zt - f / 2, zt + f / 2, out, out + .09, frame, "KLR")
        if h.z1 > zt + 0.1:
            self.pane(wf, h.s0, h.s1, zt, h.z1, out, "dark1")
            self.bar(wf, h.s0 + f, h.s1 - f, h.z1 - f, h.z1, out, out + .09, frame, "KLRT")
        w = (h.s1 - h.s0 - 2 * f) / leaves
        for i in range(leaves):
            a, b = h.s0 + f + w * i + .004, h.s0 + f + w * (i + 1) - .004
            za, zb = h.z0 + 0.012, zt - f / 2 - .004
            if solid:
                self.quad(wf, a, b, za, zb, out + .04, leaf)
            else:
                ga, gb = za + (zb - za) * glazed[0], za + (zb - za) * glazed[1]
                st = 0.10
                self.pane(wf, a, b, za, zb, out + .015, pic, flip=bool(i % 2))
                for s0, s1, z0, z1 in ((a, a + st, za, zb), (b - st, b, za, zb), (a + st, b - st, za, ga), (a + st, b - st, gb, zb)):
                    self.bar(wf, s0, s1, z0, z1, out + .015, out + .045, leaf)
                if midrail:
                    zm = za + (zb - za) * midrail
                    self.bar(wf, a + st, b - st, zm - .07, zm + .07, out + .015, out + .04, leaf, "KLR")
            hx = b - .06 if i % 2 == 0 else a + .06
            self.bar(wf, hx - .014, hx + .014, h.z0 + .92, h.z0 + 1.22, out + .075, out + .10, "steel", "")
            for q in (.94, 1.18):
                self.bar(wf, hx - .010, hx + .010, h.z0 + q, h.z0 + q + .02, out + .04, out + .08, "steel")

    # ---- shading
    def louvres(self, wf, s0, s1, z_top, z_bot, out, mat, n=7, lean=0.14, brackets=3.65, blade=0.115):
        """A hanging screen of level blades; each blade leans, its lower edge outward, and the whole screen kicks
        out by `lean` at the bottom."""
        p = (z_top - z_bot) / n
        for i in range(n):
            z1 = z_top - p * i - 0.03
            z0 = z1 - blade
            o = out + lean * (i + .5) / n
            a, b = o - 0.045, o + 0.03
            A = wf.P
            self.poly([A(s0, z0, b), A(s1, z0, b), A(s1, z1, a), A(s0, z1, a)], mat, add(wf.n3(), (0, 0, .5)))
            self.poly([A(s0, z0, b - .02), A(s1, z0, b - .02), A(s1, z1, a - .02), A(s0, z1, a - .02)], mat, add(mul(wf.n3(), -1), (0, 0, -.5)))
            if not self.lod:
                self.poly([A(s0, z1, a - .02), A(s1, z1, a - .02), A(s1, z1, a), A(s0, z1, a)], mat, (0, 0, 1))
                self.poly([A(s0, z0, b - .02), A(s1, z0, b - .02), A(s1, z0, b), A(s0, z0, b)], mat, (0, 0, -1))
        if self.lod:
            return
        k = max(1, int(round((s1 - s0) / brackets)))
        for i in range(k + 1):
            s = min(max(s0 + (s1 - s0) * i / k, s0 + .03), s1 - .03)
            A = wf.P
            o0, o1 = out - .075, out + lean - .055
            for sg in (-.02, .02):
                self.poly([A(s + sg, z_top, o0 - .04), A(s + sg, z_bot, o1 - .04), A(s + sg, z_bot, o1 + .02), A(s + sg, z_top, o0 + .02)], mat, mul(wf.d3(), sg))
            self.poly([A(s - .02, z_top, o0 + .02), A(s + .02, z_top, o0 + .02), A(s + .02, z_bot, o1 + .02), A(s - .02, z_bot, o1 + .02)], mat, wf.n3())
            self.poly([A(s - .02, z_bot, o1 - .04), A(s + .02, z_bot, o1 - .04), A(s + .02, z_bot, o1 + .02), A(s - .02, z_bot, o1 + .02)], mat, (0, 0, -1))

    # ---- roofs
    def roofs(self, rects, skip_none=True):
        """Flat roofs at many heights: rects (u0, u1, v0, v1, height, roof material, wall material), later ones win.
        Steps between neighbours become walls; outer edges are left to the walls."""
        us = sorted({q for r in rects for q in r[:2]})
        vs = sorted({q for r in rects for q in r[2:4]})

        def at(i, j):
            if not (0 <= i < len(us) - 1 and 0 <= j < len(vs) - 1):
                return None
            u, v = (us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2
            hit = None
            for r in rects:
                if r[0] < u < r[1] and r[2] < v < r[3]:
                    hit = r
            return hit if hit and hit[4] is not None else None
        for i in range(len(us) - 1):
            for j in range(len(vs) - 1):
                r = at(i, j)
                if not r:
                    continue
                a, b, c, d, z = us[i], us[i + 1], vs[j], vs[j + 1], r[4]
                self.poly([(a, c, z), (b, c, z), (b, d, z), (a, d, z)], r[5], (0, 0, 1))
                for di, dj, p, q, n in ((1, 0, (b, c), (b, d), (1, 0, 0)), (-1, 0, (a, c), (a, d), (-1, 0, 0)), (0, 1, (a, d), (b, d), (0, 1, 0)), (0, -1, (a, c), (b, c), (0, -1, 0))):
                    o = at(i + di, j + dj)
                    if o and o[4] < z - 1e-6:
                        self.poly([(*p, o[4]), (*q, o[4]), (*q, z), (*p, z)], r[6], n)

    def coping(self, ring, z, mat, w=0.28, h=0.10, over=0.04, closed=True, soffit=False):
        """A metal or cement cap that follows a roof edge (counter-clockwise ring)."""
        n = len(ring)
        for i in range(n if closed else n - 1):
            f = WF(ring[i], ring[(i + 1) % n])
            prev, nxt = WF(ring[i - 1], ring[i]), WF(ring[(i + 1) % n], ring[(i + 2) % n])
            c0 = over if geo.cross((*prev.d, 0), (*f.d, 0))[2] > 0 else -over
            c1 = over if geo.cross((*f.d, 0), (*nxt.d, 0))[2] > 0 else -over
            self.wbox(f, -c0, f.L + c1, -w, over, z - h, z, mat, skip="LRB" if not soffit else "LR")

    def text(self, wf, s, z, string, h, mat, out=0.0, thick=0.03, center=False, spacing=1.12, fit=None):
        """Plain metal letters (Blender's own bundled font) fixed to a wall; h = height of a capital."""
        if self.lod:
            return 0.0
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.extrude, cu.resolution_u, cu.space_character = string, h / 0.73, thick / 2, 2, spacing
        ob = bpy.data.objects.new("t", cu)
        me = ob.to_mesh()
        V = [tuple(v.co) for v in me.vertices]
        w = max(q[0] for q in V)
        if fit:                                                  # shrink to this length
            V, w = [(q[0] * fit / w, q[1] * fit / w, q[2]) for q in V], fit
        x0 = s - (w / 2 if center else 0)
        for p in me.polygons:
            if p.normal.z < -0.5:
                continue
            nn = add(mul(wf.d3(), p.normal.x), add(mul(wf.n3(), p.normal.z), (0, 0, p.normal.y)))
            self.poly([wf.P(x0 + V[i][0], z + V[i][1], out + V[i][2] + thick / 2) for i in p.vertices], mat, nn)
        ob.to_mesh_clear()
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
        return w

    def lamp(self, wf, s, z, w=0.34):
        """Wall pack light."""
        if self.lod:
            return
        self.bar(wf, s - w / 2, s + w / 2, z, z + .22, 0, .16, "lampbody", "KB")
        self.poly([wf.P(s - w / 2, z, 0), wf.P(s + w / 2, z, 0), wf.P(s + w / 2, z, .16), wf.P(s - w / 2, z, .16)], "lamp", (0, 0, -1))

    def pipe(self, wf, s, z0, z1, mat, r=0.05):
        if self.lod:
            return
        self.cyl(wf.P(s, z0, r + .03), wf.P(s, z1, r + .03), r, mat, n=8)

    def grille(self, wf, s0, s1, z0, z1, mat="grille", out=0.02):
        if self.lod:
            return
        self.bar(wf, s0, s1, z0, z1, 0, out, mat)
        k = max(2, int((z1 - z0) / .07))
        for i in range(k):
            z = z0 + (z1 - z0) * (i + .5) / k
            self.bar(wf, s0 + .03, s1 - .03, z - .009, z + .009, out, out + .012, "dark", "KLR")


# ------------------------------------------------------------------------------------------------- output
def materials(name, spec, folder, far):
    """spec: {material: (texture set, tint)}."""
    out, size = {}, {}
    for k, (t, tint) in spec.items():
        f = tex.files(folder, t, far)
        out[k] = mats.pbr("%s_%s%s" % (name, k, "_far" if far else ""), base=f["base"], normal=f.get("normal"), orm=f.get("orm"), roughness=f.get("roughness", .8), tint=tint)
        if t in tex.METERS:
            size[k] = tex.METERS[t]
    return out, size


def export(path, objs, quality, who):
    raw = paths.scratch("gillis_moorhead", os.path.basename(path).replace(".glb", "_raw.glb"))
    gltf.export_glb(raw, objs, compression=None, image_quality=quality)
    r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path, who], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    print("[%s] %d triangles, %d draw calls, %.2f MB, textures %.1f MB on the GPU" % (os.path.basename(path), rep["triangles"], rep["primitives"], rep["bytes"] / 1e6, rep["textureMemoryMB"]))


def js(o, ind=0):
    flat = json.dumps(o, ensure_ascii=False)
    if len(flat) + ind < 170 or not isinstance(o, (dict, list)):
        return flat
    pad = " " * (ind + 2)
    if isinstance(o, dict):
        return "{\n" + ",\n".join(pad + json.dumps(k) + ": " + js(v, ind + 2) for k, v in o.items()) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + js(v, ind + 2) for v in o) + "\n" + " " * ind + "]"


def run(M):
    """Build the hall described by the module M (NAME, OSM_ID, SPEC, FAR, build(lod), COLLISION, DOORS, structure(game, base), VIEWS, PAVED)."""
    args = paths.script_args()
    t0 = time.time()
    folder = os.path.join(HERE, "textures")
    if "--keep-tex" not in args:
        tex.make(folder)
    scene.reset()
    b = footprint.building(M.OSM_ID)
    fr, base = b["frame"], b["manifest"]["baseY"]
    game = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]      # noqa: E731
    objs = {}
    for lod in (0, 1):
        Kit.far = M.FAR
        m = M.build(lod)
        lib, size = materials(M.NAME, M.SPEC, folder, bool(lod))
        m.to_object(fr, lib, scene.collection(M.NAME + ("_lod1" if lod else "")), tex_scale=size)
        objs[lod] = list(m.objects)
    for o in objs[1]:
        o.hide_render = True
    here = paths.landmark(M.NAME)
    scene.save_blend(os.path.join(here, M.NAME + ".blend"))
    export(os.path.join(paths.MODELS_LANDMARKS, M.NAME + ".glb"), objs[0], 88, M.NAME + "/build.py")
    for o in objs[1]:
        o.hide_render = False
    export(os.path.join(paths.MODELS_LANDMARKS, M.NAME + "_lod1.glb"), objs[1], 80, M.NAME + "/build.py")
    key = "w%d" % M.OSM_ID
    doors = []
    _, _, gz = lidar.sample_grid(fr, -60, 60, -60, 60, 1.0, "ground")
    for i, (name, p, d, w, z, src) in enumerate(M.DOORS, 1):
        e, n = d[0] * fr.c - d[1] * fr.s, d[0] * fr.s + d[1] * fr.c
        x, zz = game(p)
        doors.append({"id": "%s:%d" % (key, i), "name": name, "x": round(x, 2), "z": round(zz, 2), "bearingDeg": round(math.degrees(math.atan2(e, n)) % 360, 1), "width": w, "floorY": round(base + z, 2), "source": src})
        g = [gz[int(round(p[1] + d[1] * k)) + 60, int(round(p[0] + d[0] * k)) + 60] - Y0 - base for k in (1, 2, 4)]
        print("  door %-28s %s floor %.2f, ground 1/2/4 m out %s" % (name, (round(x, 2), round(zz, 2)), z, [round(float(q), 2) for q in g]))
    over = {key: {"baseY": base, "model": {"path": "models/landmarks/%s.glb" % M.NAME, "lod1Path": "models/landmarks/%s_lod1.glb" % M.NAME},
                  "collision": {"type": "polygons", "polygons": [[game(q) for q in ring] for ring in M.COLLISION]}}}
    files = {"override.json": over, "dims.json": {"id": key, "doors": doors, "guessed": M.GUESSED}}
    st = M.structure(game, base)
    if st:
        files["structure.json"] = dict({"building": key}, **st)
    for n, d in files.items():
        with open(os.path.join(here, n), "w", encoding="utf-8", newline="\n") as f:
            f.write(js(d) + "\n")
    print("[build] %s done in %.1f s" % (M.NAME, time.time() - t0))
    if "--preview" in args:
        preview(M, fr, base, args[args.index("--preview") + 1:])


def preview(M, fr, base, argv):
    """CPU pictures into .tmp/gillis_moorhead/<name>/: view names or `all`; --far for the far model; --size WxH."""
    far = "--far" in argv
    size = (960, 540)
    if "--size" in argv:
        size = tuple(int(q) for q in argv[argv.index("--size") + 1].split("x"))
    names = [a for a in argv if a in M.VIEWS] or list(M.VIEWS)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = ("_lod1" in o.users_collection[0].name) != far
    half = 75.0
    _, _, G = lidar.sample_grid(fr, -half, half, -half, half, 1.0, "ground")
    n = G.shape[0]
    U = np.linspace(-half, half, n)
    H = np.nan_to_num(G - Y0 - base, nan=0.0) - .02
    P = [(*fr.grid_to_blender(u, v), float(H[j, i])) for j, v in enumerate(U) for i, u in enumerate(U)]
    F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
    me = bpy.data.meshes.new("ground")
    me.from_pydata(P, [], F)
    me.materials.append(mats.flat("preview_grass", "#5c6b3c", 1.0))
    me.materials.append(mats.flat("preview_paving", "#a59c8e", .95))
    me.polygons.foreach_set("material_index", np.array([int(any(a <= U[i] + .5 <= b and c <= U[j] + .5 <= d for a, b, c, d in M.PAVED)) for j in range(n - 1) for i in range(n - 1)], dtype=np.int32))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("ground", me))
    R.ground(1600.0, z=-1.4)
    out = os.path.join(paths.REPO, ".tmp", "gillis_moorhead", M.NAME)
    os.makedirs(out, exist_ok=True)
    for v in names:
        eye, tgt, lens, sun = M.VIEWS[v]
        R.sky(sun_elevation=sun[1], sun_azimuth=sun[0])
        w = lambda q: (*fr.grid_to_blender(q[0], q[1]), q[2])              # noqa: E731
        R.still(os.path.join(out, "%s%s.png" % (v, "_far" if far else "")), R.camera("cam_" + v, w(eye), w(tgt), lens=lens), size=size, samples=20, exposure=-3.15, look="AgX - Medium High Contrast", threads=12)
