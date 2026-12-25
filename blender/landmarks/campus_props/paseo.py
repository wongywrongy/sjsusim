"""The fountain where the two paseos meet: a bowl on a four-finned pedestal with a polished ball, on flagstones, with
a ring of twelve seat cubes. The cubes are one model placed twelve times, so each can be sat on and walked round."""
import math

import kit
import surfaces
from arch import drape_disc, kit_ring, skirt
from dims import PASEO, PASEO_PAD_R, PASEO_POS

R, RIM, BR, BTOP = PASEO["bowl_r"], PASEO["rim_z"], PASEO["ball_r"], PASEO["ball_top"]
LIFT = 0.018                 # over the drawn ground (see kit.Ground.top)
CW, CH = PASEO["cube_w"], PASEO["cube_h"]


def bowl(n):
    r0, r1, z0, z1 = 0.36, R - 0.03, 1.66, RIM - 0.12
    return [(r0 + (r1 - r0) * math.sin(t) ** 0.95, z0 + (z1 - z0) * (1 - math.cos(t) ** 1.15)) for t in (math.pi / 2 * i / n for i in range(n + 1))]


def stem_ring(h, z, slot, deep):
    """Square section with a narrow slot in the middle of every side; the four corners are the fins."""
    ring = []
    for k in range(4):
        a = k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        for x, y in ((-h, -h), (-slot, -h), (-slot * 0.8, -h + deep), (slot * 0.8, -h + deep), (slot, -h)):
            ring.append((x * c - y * s, x * s + y * c, z))
    return ring


def build_with(f):
    def build(lod):
        full = lod == 0
        m = kit.Mesh("paseo_fountain", lod)
        base = f(0.0, 0.0) + LIFT
        n = 56 if full else 16
        top = max(0.20, base + 0.14)
        c = 0.015 if full else 0.0
        if full:
            m.square_loft((0, 0), [(0.74, -0.5), (0.74, top - c), (0.74 - c, top)], "plinth_stone", cap1="plinth_stone")
        else:
            m.box(-0.74, 0.74, -0.74, 0.74, -0.5, top, "plinth_stone", skip="B")
        prof = [(0.48, top), (0.425, 0.75), (0.375, 1.25), (0.335, 1.70)]
        if full:
            m.loft([stem_ring(h, z, 0.028, 0.085) for h, z in prof], "cast_stone", cap1="cast_stone")
        else:
            m.square_loft((0, 0), [prof[0], prof[-1]], "cast_stone")
        m.lathe((0, 0), bowl(12 if full else 4), "cast_stone", n=n)
        zb = RIM - 0.12
        runs = [[(R - 0.03, zb), (R, zb + 0.01)], [(R, zb + 0.01), (R, RIM - 0.015)], [(R, RIM - 0.015), (R - 0.015, RIM)],
                [(R - 0.015, RIM), (R - 0.10, RIM)]] if full else [[(R - 0.03, zb), (R, zb), (R, RIM)], [(R, RIM), (R - 0.10, RIM)]]
        m.turned((0, 0), runs, "cast_stone", n=n)
        water = RIM - 0.05
        m.lathe((0, 0), [(R - 0.10, RIM), (R - 0.13, water - 0.06)], "wet_stone", n=n)
        if full:
            for i in range(4):                                   # dark lips where the water leaves over the stem's corners
                a = math.pi / 4 + i * math.pi / 2
                d, t = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
                q = [(R - 0.11, -0.05), (R + 0.02, -0.05), (R + 0.02, 0.05), (R - 0.11, 0.05)]
                m.poly([(d[0] * r + t[0] * s, d[1] * r + t[1] * s, RIM + 0.004) for r, s in q], "wet_stone", (0, 0, 1))
                m.poly([(d[0] * (R + 0.004) + t[0] * s, d[1] * (R + 0.004) + t[1] * s, z)
                        for s, z in ((-0.05, zb), (0.05, zb), (0.05, RIM + 0.004), (-0.05, RIM + 0.004))], "wet_stone", (d[0], d[1], 0))
        zc = BTOP - BR
        k = 18 if full else 6
        m.lathe((0, 0), [(BR * math.cos(t), zc + BR * math.sin(t)) for t in (-math.pi / 2 + math.pi * i / k for i in range(k + 1))], "ball",
                n=36 if full else 10)
        m.lathe((0, 0), [(0.24, water - 0.05), (0.20, zc - 0.22)], "wet_stone", n=20 if full else 8)
        with m.part("water_paseo_bowl", (0, 0, water)):
            m.disc((0, 0), R - 0.115, water, "water", n=n)
        return m
    return build


def pad_with(f):
    def build(lod):
        m = kit.Mesh("paving_paseo", lod)
        seg, rings = (56, 6) if lod == 0 else (24, 2)

        def uv(u, v):
            return (u / 3.0016, v / 3.0)
        drape_disc(m, f, 0.0, PASEO_PAD_R, seg, rings, "flagstone", LIFT, uv=uv)
        skirt(m, [(PASEO_PAD_R * math.cos(kit.TAU * j / seg), PASEO_PAD_R * math.sin(kit.TAU * j / seg)) for j in range(seg)], f, LIFT, "foot")
        return m
    return build


def cube(lod):
    m = kit.Mesh("paseo_seat_cube", lod)
    h = CW / 2
    if lod == 0:
        c = 0.012
        m.box(-h, h, -h, h, -0.35, CH - c, "cube_stone", skip="TB")
        m.square_loft((0, 0), [(h, CH - c), (h - c, CH)], "cube_stone", cap1="cube_stone")
    else:
        m.box(-h, h, -h, h, -0.35, CH, "cube_stone", skip="B")
    return m


def cubes():
    """[(e, n, rotation about up in degrees, counter-clockwise, height of its foot over the fountain's origin)]"""
    f = kit.Ground().top(PASEO_POS)
    out = []
    for i in range(PASEO["cubes"]):
        a = math.radians(15 + 30 * i)
        u, v = PASEO["cube_r"] * math.cos(a), PASEO["cube_r"] * math.sin(a)
        e, n = kit.FRAME.grid_to_blender(u, v)
        out.append((PASEO_POS[0] + e, PASEO_POS[1] + n, 15 + 30 * i, f(u, v) + LIFT))
    return out


def marks():
    out = {"jet_paseo_ball": (0, 0, BTOP)}
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        out["jet_paseo_rim_%d" % (i + 1)] = ((R + 0.02) * math.cos(a), (R + 0.02) * math.sin(a), RIM)
    return out


def collision():
    return kit_ring(PASEO_POS, [(-0.74, -0.74), (0.74, -0.74), (0.74, 0.74), (-0.74, 0.74)])


def cube_collision(e, n, rot):
    a = math.radians(rot + 31.0)
    h = CW / 2
    return [[round(e + x * math.cos(a) - y * math.sin(a), 2), round(-(n + x * math.sin(a) + y * math.cos(a)), 2)]
            for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]


def run():
    kit.scene.reset()
    lib = kit.library()
    surfaces.add_stone(lib)
    lib.add_set("plinth_stone", "cast_stone", tint="#dbbd86")      # the wet foot is ochre, shaft and bowl are cream
    surfaces.add_flagstone(lib)
    surfaces.add_water(lib)
    f = kit.Ground().top(PASEO_POS)
    kit.emit("paseo_fountain", build_with(f), lib, marks=marks(), max_tris=15000)
    kit.emit("paseo_paving", pad_with(f), lib, max_tris=2000, lod1_tris=400)
    lib.add_set("cube_stone", "cast_stone", tint="#bfbdcf")
    kit.emit("paseo_seat_cube", cube, lib, max_tris=100)
    kit.save("paseo_fountain")


def shots():
    src = kit.bpy.data.objects["paseo_seat_cube"]
    src.hide_render = True
    for i, (e, n, rot, z) in enumerate(cubes()):
        o = kit.bpy.data.objects.new("preview_cube_%d" % i, src.data)
        o.location = (e - PASEO_POS[0], n - PASEO_POS[1], z)
        o.rotation_euler = (0, 0, math.radians(rot))
        kit.scene.collection("preview_cubes").objects.link(o)
    kit.shots("paseo", {"eye_a": ((-4.6, -3.0, 1.65), (0, 0, 1.35), 32), "eye_b": ((0.4, 7.5, 1.65), (0, 0, 1.3), 35),
                        "eye_c": ((6.0, -4.5, 1.65), (0, 0, 1.3), 35), "above": ((-6.5, 5.0, 5.0), (0, 0, 0.8), 32)}, ground="#a39e96")
