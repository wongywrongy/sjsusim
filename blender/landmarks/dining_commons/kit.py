"""Small kit for the Dining Commons and the Hammer Theatre (blender/landmarks/hammer_theatre imports it too).

Flat colours share one small palette image ("palette"), so they cost one draw call. Textured materials reuse images of
other landmarks, tinted. The far model keeps two materials: palette and glass.
"""
import json
import math
import os
import shutil

import bpy
import numpy as np

from lib import geo, gltf, mats, paths, scene, texgen
from lib.geo import WF, add, mul  # noqa: F401

CELLS = 8


class Kit:
    """Materials and output of one building. flats: {name: (hex, roughness, metallic)};
    textured: {name: (base image, normal image or None, metres, tint, roughness, average hex)}, images as (landmark, file)."""

    def __init__(self, name, flats, textured, glass="#26333a"):
        self.name, self.flats, self.textured, self.glass = name, dict(flats), textured, glass
        for n, t in textured.items():
            self.flats["far_" + n] = (t[5], t[4], 0.0)
        self.cell = {n: i for i, n in enumerate(self.flats)}
        assert len(self.cell) <= CELLS * CELLS
        self.folder = paths.landmark(name, "textures")
        os.makedirs(self.folder, exist_ok=True)

    def uv_of(self, n):
        i = self.cell[n]
        return ((i % CELLS + 0.5) / CELLS, 1.0 - (i // CELLS + 0.5) / CELLS)

    def mesh(self, name, lod):
        return Mesh(self, name, lod)

    def library(self):
        lib = mats.Library()
        px = 8
        base, orm = np.ones((CELLS * px, CELLS * px, 3)), np.ones((CELLS * px, CELLS * px, 3))
        for n, i in self.cell.items():
            r, c = i // CELLS * px, i % CELLS * px
            hexa, rough, metal = self.flats[n]
            base[r:r + px, c:c + px] = texgen.rgb(hexa)
            orm[r:r + px, c:c + px] = (1.0, rough, metal)
        files = [os.path.join(self.folder, "palette_%s.png" % k) for k in ("base", "orm")]
        for f, a in zip(files, (base, orm)):
            texgen.write_png(f, a)
        lib.add(mats.pbr("palette", base=files[0], orm=files[1]))
        lib.glass("glass", self.glass, roughness=0.06, metallic=0.75)
        for n, (b, nm, m, tint, rough, _) in self.textured.items():
            got = []
            for src in (b, nm):
                if src is None:
                    got.append(None)
                    continue
                dst = os.path.join(self.folder, os.path.basename(src[1]))
                if not os.path.exists(dst):
                    shutil.copyfile(paths.landmark(src[0], "textures", src[1]), dst)
                got.append(dst)
            lib.add(mats.pbr(n, base=got[0], normal=got[1], tint=tint, roughness=rough), m if isinstance(m, tuple) else (m, m))
        return lib

    def export(self, m, frame, lib, collection, path):
        m.to_object(frame, lib.materials, scene.collection(collection), tex_scale=lib.tex_scale)
        bpy.context.view_layer.update()
        gltf.export_glb(path, m.objects)
        rep = gltf.inspect(path)
        print("[kit] %s: bbox error %.4f m" % (paths.rel(path), gltf.check_bbox(rep, gltf.expected_game_bbox(m.objects))))
        out = {"triangles": rep["triangles"], "drawCalls": rep["primitives"], "MB": round(rep["bytes"] / 1048576, 2)}
        print("[kit]", out)
        return out


def dump(folder, name, data):
    with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, indent=1) + "\n")


class Mesh(geo.Mesh):
    def __init__(self, kit, name, lod):
        super().__init__(name, lod)
        self.kit = kit

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if self.lod and mat in self.kit.textured:
            mat = "far_" + mat
        if mat in self.kit.cell:
            uv, mat = [self.kit.uv_of(mat)] * len(idx), "palette"
        super().face(idx, mat, smooth, uv, isl)

    # ---- flat things
    def quad(self, wf, s0, s1, z0, z1, mat, out=0.0):
        self.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3())

    def ring(self, a, b, z, mat, up=True):
        """Flat frame between the rectangles a (outer) and b (inner), each (u0, u1, v0, v1)."""
        for r in ((a[0], a[1], a[2], b[2]), (a[0], a[1], b[3], a[3]), (a[0], b[0], b[2], b[3]), (b[1], a[1], b[2], b[3])):
            if r[1] - r[0] > 1e-6 and r[3] - r[2] > 1e-6:
                self.poly([(r[0], r[2], z), (r[1], r[2], z), (r[1], r[3], z), (r[0], r[3], z)], mat, (0, 0, 1 if up else -1))

    def beam(self, a, b, w, h, mat, caps=True):
        """Rectangular bar between two 3D points, w across, h high."""
        ax = geo.norm(geo.sub(b, a))
        side = geo.norm(geo.cross(ax, (0.0, 0.0, 1.0))) if abs(ax[2]) < 0.98 else (1.0, 0.0, 0.0)
        up = geo.cross(side, ax)
        c = [add(mul(side, sx * w / 2), mul(up, sy * h / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i + 1) % 4
            self.poly([add(a, c[i]), add(a, c[j]), add(b, c[j]), add(b, c[i])], mat, add(c[i], c[j]))
        if caps:
            self.poly([add(a, x) for x in c], mat, mul(ax, -1.0))
            self.poly([add(b, x) for x in c], mat, ax)

    def joints(self, wf, xs, z0, z1, out=0.0, mat="joint", w=0.022):
        """Dark upright panel joints."""
        if not self.lod:
            for x in xs:
                self.quad(wf, x - w / 2, x + w / 2, z0, z1, mat, out + 0.012)

    def hjoints(self, wf, s0, s1, zs, out=0.0, mat="joint", w=0.022):
        if not self.lod:
            for z in zs:
                self.quad(wf, s0, s1, z - w / 2, z + w / 2, mat, out + 0.012)

    # ---- glass and doors
    def glazing(self, wf, s0, s1, z0, z1, step=1.2, transoms=(), frame="frame", out=0.0, w=0.06, d=0.12, edge=True):
        """Glass with real mullions in front of it. The far model gets the glass only."""
        self.quad(wf, s0, s1, z0, z1, "glass", out)
        if self.lod:
            return
        n = max(1, int(round((s1 - s0) / step)))
        for i in range(0 if edge else 1, n + (1 if edge else 0)):
            x = min(max(s0 + (s1 - s0) * i / n, s0 + w / 2), s1 - w / 2)
            self.wbox(wf, x - w / 2, x + w / 2, out - 0.02, out + d, z0, z1, frame, skip="KTB")
        for z in (z0, *transoms, z1 - w):
            self.wbox(wf, s0, s1, out - 0.02, out + d - 0.015, z, z + w, frame, skip="KLR")

    def door_pair(self, wf, s, z0, h=2.25, leaf=0.92, out=0.0, frame="frame", leaf_mat="door_metal", glass=True):
        """Two leaves with stiles, a push bar and glass, centred at s, standing in front of the wall plane."""
        if self.lod:
            return
        for sg in (-1, 1):
            a, b = sorted((s + sg * 0.01, s + sg * leaf))
            if not glass:
                self.wbox(wf, a, b, out, out + 0.05, z0, z0 + h, leaf_mat, skip="KB")
                self.wbox(wf, s + sg * 0.10 - 0.02, s + sg * 0.10 + 0.02, out + 0.05, out + 0.11, z0 + 0.95, z0 + 1.15, "steel", skip="K")
                continue
            for x0, x1, y0, y1 in ((a, a + 0.09, 0, h), (b - 0.09, b, 0, h), (a + 0.09, b - 0.09, 0, 0.25), (a + 0.09, b - 0.09, h - 0.10, h)):
                self.wbox(wf, x0, x1, out, out + 0.06, z0 + y0, z0 + y1, leaf_mat, skip="KB")
            self.quad(wf, a + 0.09, b - 0.09, z0 + 0.25, z0 + h - 0.10, "glass", out + 0.03)
            self.wbox(wf, a + 0.06, b - 0.06, out + 0.09, out + 0.12, z0 + 0.98, z0 + 1.03, "steel")
        for x0, x1 in ((s - leaf - 0.08, s - leaf), (s + leaf, s + leaf + 0.08)):
            self.wbox(wf, x0, x1, out - 0.02, out + 0.10, z0, z0 + h + 0.08, frame, skip="KB")
        self.wbox(wf, s - leaf, s + leaf, out - 0.02, out + 0.10, z0 + h, z0 + h + 0.08, frame, skip="KLR")

    # ---- rails and letters
    def rail(self, a, b, h=1.07, gap=1.6, bars=0, pickets=0.0, mat="steel", r=0.045):
        """Guard rail from floor point a to floor point b (3D): top rail, posts, bars or pickets."""
        if self.lod:
            return
        L = math.dist(a, b)
        at = lambda t, z: tuple(a[i] + (b[i] - a[i]) * t + (z if i == 2 else 0.0) for i in range(3))  # noqa: E731
        self.beam(at(0, h), at(1, h), r, r, mat)
        n = max(1, int(round(L / gap)))
        for i in range(n + 1):
            self.beam(at(i / n, -0.06), at(i / n, h), r * 0.9, r * 0.9, mat, caps=False)
        for k in range(1, bars + 1):
            z = h * k / (bars + 1)
            self.beam(at(0, z), at(1, z), 0.02, 0.02, mat, caps=False)
        if pickets:
            self.beam(at(0, 0.10), at(1, 0.10), 0.03, 0.03, mat, caps=False)
            k = max(1, int(round(L / pickets)))
            for i in range(1, k):
                self.beam(at(i / k, 0.10), at(i / k, h), 0.016, 0.016, mat, caps=False)

    def text(self, place, words, h, mat, thick=0.03, centre=True, spacing=1.05, back=0.02):
        """Plain raised letters. place(x, y, out) -> 3D point; x along, y up the wall. Returns the width."""
        cu = bpy.data.curves.new("txt", "FONT")
        cu.body, cu.size, cu.resolution_u, cu.space_character = words, h / 0.729, 2, spacing
        ob = bpy.data.objects.new("txt", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        x1 = max(v.co.x for v in me.vertices)
        pts = [(v.co.x - (x1 / 2 if centre else 0.0), v.co.y) for v in me.vertices]
        O, X, Y = place(0, 0, 0), place(1, 0, 0), place(0, 1, 0)
        n = geo.norm(geo.cross(geo.sub(X, O), geo.sub(Y, O)))
        edges = {}
        if not self.lod:
            for p in me.polygons:
                q = list(p.vertices) if p.normal.z > 0 else list(p.vertices)[::-1]
                self.poly([place(*pts[i], thick) for i in q], mat, n)
                for a, b in zip(q, q[1:] + q[:1]):
                    edges[(a, b)] = 1
            for a, b in edges:
                if (b, a) not in edges:
                    (xa, ya), (xb, yb) = pts[a], pts[b]
                    self.poly([place(xa, ya, -back), place(xb, yb, -back), place(xb, yb, thick), place(xa, ya, thick)], mat)
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
        return x1
