"""The Silva Family Fountain: a round bowl on a square pedestal in a shallow basin, on the arch's axis."""
import math

import kit
import surfaces
from arch import LIFTS, kit_ring
from dims import ARCH_POS, SILVA, SILVA_POS

R, RIM, WATER = SILVA["bowl_r"], SILVA["rim_z"], SILVA["water_z"]
BAND = 0.15                  # height of the rim band [P]
NECK = (0.355, 0.47, 0.60)   # square block under the bowl: half width, bottom, top [P]
PED = 0.325                  # half width of the pedestal [P]
BASIN = 1.05                 # half size of the square basin [P]
LIFT = LIFTS[2] + 0.012      # stands on the plaza's turquoise panel (arch.py)


def bowl_profile(n):
    """Outside of the bowl from under the neck block's top to the underside of the rim band."""
    z0, z1, r0, r1 = NECK[2] - 0.03, RIM - BAND, 0.20, R - 0.035
    return [(r0 + (r1 - r0) * math.sin(t) ** 0.85, z0 + (z1 - z0) * (1 - math.cos(t))) for t in (math.pi / 2 * i / n for i in range(n + 1))]


def side(k, half):
    a = k * math.pi / 2
    d, t = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    return d, t, kit.geo.WF((d[0] * half - t[0] * half, d[1] * half - t[1] * half), (d[0] * half + t[0] * half, d[1] * half + t[1] * half))


def build_with(f):
    def build(lod):
        m = kit.Mesh("silva_fountain", lod)
        full = lod == 0
        n = 48 if full else 14
        base = f(0.0, 0.0) + LIFT
        m.box(-0.50, 0.50, -0.50, 0.50, -0.4, base + 0.05, "cast_stone", skip="B")
        m.box(-PED, PED, -PED, PED, base + 0.05, NECK[1], "cast_stone", skip="TB")
        m.box(-NECK[0], NECK[0], -NECK[0], NECK[0], NECK[1], NECK[2], "cast_stone")
        for k in range(4):                        # dark granite plaques, left blank
            d, t, wf = side(k, PED)
            m.wbox(wf, PED - 0.24, PED + 0.24, 0.0, 0.012, base + 0.07, NECK[1] - 0.02, "granite", skip="KB" if full else "KBTLR")
        us = (1.4, 0.8)
        m.lathe((0, 0), bowl_profile(12 if full else 4), "bowl_stone", n=n, uv_scale=us)
        zb = RIM - BAND
        m.turned((0, 0), [[(R - 0.035, zb), (R, zb)], [(R, zb), (R, RIM - 0.015)], [(R, RIM - 0.015), (R - 0.02, RIM)], [(R - 0.02, RIM), (R - 0.10, RIM)]]
                 if full else [[(R - 0.035, zb), (R, zb), (R, RIM)], [(R, RIM), (R - 0.10, RIM)]], "bowl_stone", n=n, uv_scale=us)
        m.lathe((0, 0), [(R - 0.10, RIM), (R - 0.13, WATER - 0.08)], "bowl_inside", n=n)
        if full:                                  # lugs with a spout on the diagonals
            for i in range(4):
                a = math.pi / 4 + i * math.pi / 2
                d, t = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
                wf = kit.geo.WF((d[0] * R - t[0] * 0.10, d[1] * R - t[1] * 0.10), (d[0] * R + t[0] * 0.10, d[1] * R + t[1] * 0.10))
                m.wbox(wf, 0.0, 0.055, -0.03, 0.055, zb + 0.005, RIM - 0.01, "bowl_stone", skip="K")
                m.wbox(wf, 0.145, 0.20, -0.03, 0.055, zb + 0.005, RIM - 0.01, "bowl_stone", skip="K")
                m.wbox(wf, 0.055, 0.145, -0.03, 0.055, zb + 0.005, zb + 0.05, "bowl_stone", skip="KLR")
                m.poly([wf.P(0.055, zb + 0.05, 0.006), wf.P(0.145, zb + 0.05, 0.006), wf.P(0.145, RIM - 0.03, 0.006), wf.P(0.055, RIM - 0.03, 0.006)],
                       "slot", wf.n3())
        m.turned((0, 0), [[(0.075, WATER - 0.02), (0.065, WATER + 0.10), (0.04, WATER + 0.22)], [(0.04, WATER + 0.22), (0.0, WATER + 0.22)]],
                 "nozzle", n=14 if full else 6)
        with m.part("water_silva_bowl", (0, 0, WATER)):
            m.disc((0, 0), R - 0.115, WATER, "water", n=n)
        # the basin is sunk into the plaza in reality; here its curb stands 3 cm up, because the ground cannot be cut
        b, w = BASIN, 0.09
        for a0, a1, c0, c1 in ((-b - w, b + w, -b - w, -b), (-b - w, b + w, b, b + w), (-b - w, -b, -b, b), (b, b + w, -b, b)):
            m.box(a0, a1, c0, c1, base - 0.06, base + 0.030, "red_line", skip="B")
        m.poly([(-b, -b, base), (b, -b, base), (b, b, base), (-b, b, base)], "wet_stone", (0, 0, 1))
        if full:                                  # a wide stub fore and aft, a narrow runnel to either side
            for k in range(4):
                d, t, _ = side(k, 1.0)
                far, half = (0.50, 0.22) if k % 2 == 0 else (1.45, 0.05)
                for grow, mat, dz in ((0.06, "red_line", 0.004), (0.0, "dark_tile", 0.008)):
                    q = [(d[0] * r + t[0] * s, d[1] * r + t[1] * s) for r, s in
                         ((b + w, -half - grow), (b + w + far + grow, -half - grow), (b + w + far + grow, half + grow), (b + w, half + grow))]
                    m.poly([(x, y, f(x, y) + LIFT + dz) for x, y in q], mat, (0, 0, 1))
        with m.part("water_silva_basin", (0, 0, base + 0.018)):
            h, z = 0.50, base + 0.018
            for a0, a1, c0, c1 in ((-b, b, -b, -h), (-b, b, h, b), (-b, -h, -h, h), (h, b, -h, h)):
                m.poly([(a0, c0, z), (a1, c0, z), (a1, c1, z), (a0, c1, z)], "water", (0, 0, 1))
        return m
    return build


def marks():
    out = {"jet_silva_middle": (0, 0, WATER + 0.23)}
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        out["jet_silva_spout_%d" % (i + 1)] = ((R + 0.055) * math.cos(a), (R + 0.055) * math.sin(a), RIM - 0.10)
    return out


def collision():
    return kit_ring(SILVA_POS, [((R - 0.02) * math.cos(kit.TAU * i / 12), (R - 0.02) * math.sin(kit.TAU * i / 12)) for i in range(12)])


def run():
    kit.scene.reset()
    lib = kit.library()
    surfaces.add_stone(lib)
    surfaces.add_bowl(lib)
    surfaces.add_water(lib)
    g = kit.Ground()
    kit.emit("silva_fountain", build_with(g.top(SILVA_POS)), lib, marks=marks(), max_tris=15000)
    kit.save("silva_fountain")


def shots():
    # stand the plaza and the arch round it, for the pictures only
    import arch
    lib = kit.library()
    surfaces.add_paving(lib)
    surfaces.add_arch(lib)
    g = kit.Ground()
    dz = g.at(g.raw, *ARCH_POS) - g.at(g.raw, *SILVA_POS)
    for b in (arch.plaza(g), arch.build, arch.footing):
        o = b(0).to_object(kit.FRAME, lib.materials, kit.scene.collection("preview_plaza"), tex_scale=lib.tex_scale)
        o.location = (ARCH_POS[0] - SILVA_POS[0], ARCH_POS[1] - SILVA_POS[1], dz)
    kit.shots("silva", {"eye_west": ((-5.2, 0.5, 1.65), (3.0, 0, 1.5), 32), "eye_diag": ((-2.2, -2.2, 1.7), (0, 0, 0.6), 35),
                        "above": ((-12.0, 9.0, 5.5), (1.5, -0.4, 1.2), 32), "plaza_nw": ((-13.0, 6.0, 1.7), (4.5, -0.6, 2.0), 32)}, ground_z=0.0)
