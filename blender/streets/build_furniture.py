"""Street furniture: signal pole, mast arm, signal heads, walk signal, posts, stop sign, hydrant, bus stop post, plastic post.

    node tools/blender.mjs blender/streets/build_furniture.py [-- --preview]

Every part is one mesh object, "<name>" near and "<name>_far" far, foot at the origin, front toward -Y (south in the game).
Materials carry only color, roughness and metalness: src/streets/props.ts bakes them into the vertices, so one material
draws everything. Lit lenses have materials named lens_*. Lettering is put on in the game.
Sizes are the usual US ones (12 inch lenses, 30 inch stop sign, 7 ft clearance), not measured on site.
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bpy  # noqa: E402
from lib import gltf, mats, paths, render, scene  # noqa: E402

MATS = {
    "steel": ("#8e9290", 0.55, 0.6), "dark": ("#17191a", 0.6, 0.0), "backplate": ("#101112", 0.75, 0.0),
    "lens_red": ("#3a0f0d", 0.3, 0.0), "lens_yellow": ("#3a2a0a", 0.3, 0.0), "lens_green": ("#0b2c20", 0.3, 0.0),
    "post": ("#74787a", 0.6, 0.5), "signred": ("#a3161c", 0.5, 0.0), "signback": ("#9a9d9f", 0.5, 0.6),
    "hydrant": ("#c9a227", 0.55, 0.0), "hydrantcap": ("#d9d6c8", 0.55, 0.0), "blue": ("#1d4f8c", 0.5, 0.0),
    "concrete": ("#a19d94", 0.9, 0.0), "orange": ("#c94f12", 0.55, 0.0), "reflex": ("#dcdcd6", 0.4, 0.0), "screen": ("#1f3329", 0.92, 0.0), "screen2": ("#1b2d24", 0.92, 0.0),
    "wood": ("#7b6a57", 0.92, 0.0), "wood2": ("#6d5f50", 0.92, 0.0), "wood3": ("#85776a", 0.92, 0.0),
    "white": ("#d9dad6", 0.6, 0.0), "rubber": ("#1b1b1b", 0.9, 0.0), "button": ("#c9b24a", 0.5, 0.2),
}


class Part:
    def __init__(self, name):
        self.name, self.v, self.f, self.m, self.s = name, [], [], [], []

    def face(self, pts, mat, smooth=False):
        i = len(self.v)
        self.v += pts
        self.f.append(tuple(range(i, i + len(pts))))
        self.m.append(mat)
        self.s.append(smooth)

    def box(self, x0, x1, y0, y1, z0, z1, mat, skip=""):
        a, b, c, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
        lo = [(p[0], p[1], z0) for p in (a, b, c, d)]
        hi = [(p[0], p[1], z1) for p in (a, b, c, d)]
        for n, q in (("f", [lo[0], lo[1], hi[1], hi[0]]), ("r", [lo[1], lo[2], hi[2], hi[1]]), ("b", [lo[2], lo[3], hi[3], hi[2]]),
                     ("l", [lo[3], lo[0], hi[0], hi[3]]), ("t", hi), ("u", lo[::-1])):
            if n not in skip:
                self.face(q, mat)

    def tube(self, rings, sides, mat, axis="z", at=(0, 0, 0), smooth=True, turn=0.0):
        """rings: (radius, distance along the axis). Radius 0 closes the end."""
        def p(r, h, k):
            a = turn + 2 * math.pi * k / sides
            u, w = r * math.cos(a), r * math.sin(a)
            q = {"z": (u, w, h), "x": (h, u, w), "y": (w, h, u)}[axis]
            return (at[0] + q[0], at[1] + q[1], at[2] + q[2])
        for (r0, h0), (r1, h1) in zip(rings, rings[1:]):
            for k in range(sides):
                q = [p(r0, h0, k), p(r0, h0, k + 1), p(r1, h1, k + 1), p(r1, h1, k)]
                if r0 == 0:
                    q = q[1:]
                elif r1 == 0:
                    q = q[:3]
                self.face(q, mat, smooth and h0 != h1)

    def disc(self, x, y, z, r, sides, mat, turn=0.0):
        """Faces -Y."""
        self.face([(x + r * math.cos(turn + 2 * math.pi * k / sides), y, z + r * math.sin(turn + 2 * math.pi * k / sides)) for k in range(sides)], mat)

    def hood(self, x, y, z, r, depth, sides, mat):
        """The visor of a lens: the upper three quarters of a tube, seen from both sides."""
        a0, a1 = math.radians(-35), math.radians(215)
        ring = [(math.cos(a0 + (a1 - a0) * k / sides), math.sin(a0 + (a1 - a0) * k / sides)) for k in range(sides + 1)]
        for (c0, s0), (c1, s1) in zip(ring, ring[1:]):
            d0, d1 = depth * (0.62 + 0.38 * max(0, s0)), depth * (0.62 + 0.38 * max(0, s1))
            q = [(x + r * c0, y, z + r * s0), (x + r * c1, y, z + r * s1), (x + r * c1, y - d1, z + r * s1), (x + r * c0, y - d0, z + r * s0)]
            self.face(q, mat, True)
            self.face(q[::-1], mat, True)

    def object(self, materials, coll):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        used = sorted(set(self.m))
        for n in used:
            me.materials.append(materials[n])
        for poly, m, s in zip(me.polygons, self.m, self.s):
            poly.material_index = used.index(m)
            poly.use_smooth = s
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        # weld per material and shading only: a lens stays apart from its housing
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bm.to_mesh(me)
        bm.free()
        me.set_sharp_from_angle(angle=math.radians(50))
        me.uv_layers.new(name="UVMap")
        o = bpy.data.objects.new(self.name, me)
        scene.link(o, coll)
        return o


def build(far):
    out = []

    def part(name):
        p = Part(name + ("_far" if far else ""))
        out.append(p)
        return p
    n = 5 if far else 10

    p = part("pole")  # tapered steel pole of a mast arm signal
    p.tube([(0.175, 0.0), (0.105, 6.9), (0, 6.95)], n, "steel")
    if not far:
        p.box(-0.24, 0.24, -0.24, 0.24, 0.0, 0.035, "steel", "u")
        for x in (-0.18, 0.18):
            for y in (-0.18, 0.18):
                p.tube([(0.025, 0.03), (0.025, 0.09), (0, 0.095)], 5, "steel", at=(x, y, 0))
        p.box(-0.07, 0.07, -0.185, -0.12, 0.45, 0.72, "steel", "b")

    p = part("arm")  # 1 m long toward +X: stretched to its length in the game
    p.tube([(0.085, 0.0), (0.05, 1.0), (0, 1.0)], 4 if far else 8, "steel", axis="x")

    p = part("head")  # three 12 inch lenses with a back plate, hung on its middle
    if far:
        p.box(-0.3, 0.3, 0.02, 0.05, -0.62, 0.62, "backplate")
        p.box(-0.17, 0.17, -0.12, 0.02, -0.52, 0.52, "dark", "b")
    else:
        p.box(-0.3, 0.3, 0.02, 0.035, -0.64, 0.64, "backplate")
        p.box(-0.175, 0.175, -0.1, 0.17, -0.525, 0.525, "dark")
    for z, lens in ((0.35, "lens_red"), (0.0, "lens_yellow"), (-0.35, "lens_green")):
        p.disc(0, -0.125 if far else -0.112, z, 0.15, 6 if far else 14, lens)
        if not far:
            p.hood(0, -0.1, z, 0.165, 0.24, 9, "dark")

    p = part("pedpole")  # low post of a walk signal, with its button
    p.tube([(0.055, 0.0), (0.055, 2.95), (0, 2.98)], 5 if far else 8, "steel")
    if not far:
        p.tube([(0.13, 0.0), (0.12, 0.12), (0.06, 0.2)], 10, "steel")
        p.box(-0.06, 0.06, -0.13, -0.05, 0.98, 1.16, "button", "b")
        p.tube([(0.03, 0.0), (0.03, -0.02), (0, -0.02)], 8, "dark", axis="y", at=(0, -0.13, 1.05))

    p = part("walk")  # its head, hung on its middle; the picture is put on in the game
    p.box(-0.23, 0.23, -0.1, 0.1, -0.23, 0.23, "dark")
    if not far:
        for q in ([(-0.24, -0.1, 0.24), (0.24, -0.1, 0.24), (0.24, -0.27, 0.22), (-0.24, -0.27, 0.22)],
                  [(-0.24, -0.1, -0.2), (-0.24, -0.1, 0.24), (-0.24, -0.27, 0.22), (-0.24, -0.2, -0.05)],
                  [(0.24, -0.1, 0.24), (0.24, -0.1, -0.2), (0.24, -0.2, -0.05), (0.24, -0.27, 0.22)]):
            p.face(q, "dark")
            p.face(q[::-1], "dark")

    p = part("stop")  # 30 inch octagon, 7 ft clear
    p.box(-0.025, 0.025, -0.02, 0.02, 0.0, 2.95, "post", "u")
    r = 0.381 / math.cos(math.pi / 8)
    p.disc(0, -0.032, 2.55, r, 8, "signred", math.pi / 8)
    back = [(r * math.cos(math.pi / 8 + math.pi * k / 4), -0.026, 2.55 + r * math.sin(math.pi / 8 + math.pi * k / 4)) for k in range(8)]
    p.face(back[::-1], "signback")

    p = part("signpost")  # for two crossed street names
    p.tube([(0.03, 0.0), (0.03, 2.91), (0, 2.92)], 4 if far else 8, "post")

    p = part("hydrant")
    s = 6 if far else 12
    if far:
        p.tube([(0.13, 0.0), (0.11, 0.55), (0.12, 0.6), (0, 0.76)], s, "hydrant")
        p.tube([(0.06, -0.2), (0.06, 0.2)], 4, "hydrantcap", axis="x", at=(0, 0, 0.45))
    else:
        p.tube([(0.17, 0.0), (0.17, 0.05), (0.105, 0.06), (0.105, 0.52), (0.145, 0.53), (0.145, 0.575), (0.13, 0.58), (0.11, 0.66), (0.06, 0.715), (0.03, 0.72), (0.03, 0.765), (0, 0.765)], s, "hydrant")
        for sign in (-1, 1):
            p.tube([(0.055, 0.0), (0.055, sign * 0.15), (0.07, sign * 0.155), (0.07, sign * 0.2), (0.025, sign * 0.205), (0.025, sign * 0.235), (0, sign * 0.235)], 8, "hydrantcap", axis="x", at=(0, 0, 0.44))
        p.tube([(0.075, 0.0), (0.075, -0.14), (0.09, -0.145), (0.09, -0.2), (0.025, -0.205), (0.025, -0.24), (0, -0.24)], 10, "hydrantcap", axis="y", at=(0, 0, 0.38))

    p = part("bus")  # a plain blue flag on a post, no operator
    p.box(-0.025, 0.025, -0.025, 0.025, 0.0, 2.9, "post", "u")
    p.box(-0.225, 0.225, -0.036, -0.026, 2.2, 2.85, "blue")
    if not far:
        p.box(-0.11, 0.11, -0.05, -0.026, 1.25, 1.65, "signback")
        p.box(-0.095, 0.095, -0.054, -0.05, 1.27, 1.63, "white", "b")

    p = part("flex")  # white plastic post beside a bike track
    p.tube([(0.04, 0.03), (0.04, 0.9), (0, 0.91)], 4 if far else 8, "white")
    if not far:
        p.tube([(0.11, 0.0), (0.09, 0.035), (0.04, 0.04)], 8, "rubber")

    # ---- roadworks and fences at the end of the world ----
    p = part("rail")  # concrete barrier, 3 m along X
    prof = [(-0.30, 0.0), (-0.30, 0.08), (-0.13, 0.33), (-0.08, 0.81), (0.08, 0.81), (0.13, 0.33), (0.30, 0.08), (0.30, 0.0)]
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]):
        p.face([(1.485, y0, z0), (1.485, y1, z1), (-1.485, y1, z1), (-1.485, y0, z0)][::-1], "concrete")
    for x in (-1.485, 1.485):
        q = [(x, y, z) for y, z in prof]
        p.face(q[::-1] if x > 0 else q, "concrete")

    p = part("drum")  # orange channelizing drum
    rings = [(0.285, 0.05), (0.275, 0.20), (0.27, 0.34), (0.262, 0.48), (0.255, 0.62), (0.248, 0.76), (0.235, 0.92), (0.2, 0.96), (0, 0.97)]
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        p.tube([a, b], 6 if far else 14, "reflex" if i in (1, 3) else "orange")
    if not far:
        p.tube([(0.36, 0.0), (0.35, 0.05), (0.285, 0.055)], 14, "rubber")
        p.box(-0.09, 0.09, -0.02, 0.02, 0.95, 1.03, "orange", "u")

    p = part("barricade")  # three striped boards on two posts, 1.83 m wide
    for z in (0.55, 0.95, 1.35):
        if far:
            for k in range(6):
                x = -0.915 + k * 0.305
                for y, w in ((-0.02, 1), (0.02, -1)):
                    q = [(x, y, z), (x + 0.305, y, z), (x + 0.305, y, z + 0.2), (x, y, z + 0.2)]
                    p.face(q[::w], "orange" if k % 2 else "reflex")
            continue
        p.box(-0.915, 0.915, -0.014, 0.014, z, z + 0.2, "reflex")
        for k in range(-1, 6):
            q = [(-0.915 + k * 0.305 + a, z + b) for a, b in ((0.1525, 0.0), (0.305, 0.0), (0.505, 0.2), (0.3525, 0.2))]
            lo, hi = -0.914, 0.914
            clip = []
            for (ax, az), (bx, bz) in zip(q, q[1:] + q[:1]):
                for e in (lo, hi):
                    if (ax < e) != (bx < e):
                        t = (e - ax) / (bx - ax)
                        clip.append((t, (ax, az), (e, az + (bz - az) * t)))
            pts = []
            for i, (ax, az) in enumerate(q):
                if lo <= ax <= hi:
                    pts.append((ax, az))
                for t, s, c in sorted(c for c in clip if c[1] == (ax, az)):
                    pts.append(c)
            if len(pts) > 2:
                p.face([(x, -0.0155, zz) for x, zz in pts], "orange")
                p.face([(x, 0.0155, zz) for x, zz in pts][::-1], "orange")
    for x in (-0.68, 0.68):
        p.box(x - 0.025, x + 0.025, 0.016, 0.06, 0.05, 1.6, "post")
        p.box(x - 0.03, x + 0.03, -0.6, 0.66, 0.0, 0.05, "post", "u")
        if not far:
            p.box(x - 0.11, x + 0.11, 0.34, 0.6, 0.05, 0.16, "rubber", "u")

    p = part("panel")  # 3 m of temporary fence with wind screen
    h = 1.95
    cols = 3 if far else 12
    def sway(k, z):
        x = k / cols
        return 0.028 * math.sin(x * 9.4 + z * 2.1) * math.sin(math.pi * x) * (0.3 + z * 0.5) if not far else 0.0
    zs = [0.10, h - 0.04] if far else [0.10, 0.7, 1.35, h - 0.04]
    for k in range(cols):
        for i, (z0, z1) in enumerate(zip(zs, zs[1:])):
            xa, xb = -1.46 + 2.92 * k / cols, -1.46 + 2.92 * (k + 1) / cols
            q = [(xa, sway(k, z0), z0), (xb, sway(k + 1, z0), z0), (xb, sway(k + 1, z1), z1), (xa, sway(k, z1), z1)]
            p.face(q, "screen", True)
            p.face([(a, b + 0.004, c) for a, b, c in q][::-1], "screen2", True)
    for x in (-1.48, 1.48):
        p.tube([(0.024, 0.0), (0.024, h + 0.03), (0, h + 0.04)], 4 if far else 7, "steel", at=(x, 0, 0))
    p.tube([(0.02, -1.48), (0.02, 1.48)], 4 if far else 6, "steel", axis="x", at=(0, 0, h))
    if not far:
        p.tube([(0.02, -1.48), (0.02, 1.48)], 5, "steel", axis="x", at=(0, 0, 0.11))
        p.box(-1.60, -1.36, -0.34, 0.34, 0.0, 0.1, "concrete", "u")

    p = part("board")  # 2.4 m of a weathered board fence
    if far:
        for k in range(4):
            p.box(-1.2 + 0.6 * k, -0.6 + 0.6 * k, -0.02, 0.02, 0.0, 1.83, ("wood", "wood2", "wood3", "wood")[k], "ulr")
    else:
        for k in range(16):
            x = -1.2 + 0.15 * k
            dz, dy = 0.012 * ((k * 7) % 5 - 2), 0.004 * ((k * 5) % 3 - 1)
            p.box(x + 0.003, x + 0.147, -0.02 + dy, 0.0 + dy, 0.03, 1.8 + dz, ("wood", "wood2", "wood3", "wood", "wood2")[(k * 3) % 5], "u")
        for z in (0.35, 1.45):
            p.box(-1.2, 1.2, 0.004, 0.045, z, z + 0.09, "wood2")
        p.box(-1.2, -1.11, 0.004, 0.095, 0.0, 1.9, "wood3", "u")
    return out


def main():
    scene.reset()
    materials = {}
    for name, (color, rough, metal) in MATS.items():
        materials[name] = mats.flat(name, color, rough, metal)
    coll = scene.collection("furniture")
    near = [p.object(materials, coll) for p in build(False)]
    far = [p.object(materials, coll) for p in build(True)]
    for a, b in zip(near, far):
        print("%-9s %5d triangles, far %4d" % (a.name, scene.stats([a])[0], scene.stats([b])[0]))
    gltf.export_glb(os.path.join(paths.REPO, "public", "models", "streets", "furniture.glb"), near + far, image_format="NONE")
    scene.save_blend(os.path.join(os.path.dirname(os.path.abspath(__file__)), "furniture.blend"))
    if "--preview" in paths.script_args():
        x = 0.0
        for o in far:
            o.hide_render = True
        spots = {"pole": 0, "arm": 0, "head": 1.3, "pedpole": 2.5, "walk": 2.5, "stop": 3.7, "signpost": 4.7, "hydrant": 5.5, "bus": 6.4, "flex": 7.2, "rail": -2.2, "drum": -4.3, "barricade": -5.6, "panel": -8.4, "board": -11.3}
        for o in near:
            o.location.x = spots[o.name]
        bpy.data.objects["arm"].location.z = 5.9
        bpy.data.objects["head"].location.z = 1.8
        bpy.data.objects["walk"].location.z = 2.6
        render.sky(40, 200)
        render.ground(200, "#8c8c88")
        render.still(paths.scratch("streets", "furniture_row.png"), render.camera("c", (3.9, -9.5, 1.7), (3.9, 0, 1.6), 38))
        render.still(paths.scratch("streets", "roadworks_row.png"), render.camera("e", (-6.4, -8.5, 1.7), (-6.4, 0, 1.0), 26))
        render.still(paths.scratch("streets", "furniture_close.png"), render.camera("d", (3.4, -3.4, 1.7), (1.9, 0, 1.9), 32))


main()
