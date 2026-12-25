"""The Tower Lawn fountain: a flat round pad of unit paving flush with the lawn, low jets in the middle, no basin."""
import math

import kit
import surfaces
from arch import skirt
from dims import LAWN_JET_R, LAWN_POS, LAWN_R

LIFT = 0.045                 # over the drawn ground (see kit.Ground.top)


def build_with(f):
    def build(lod):
        full = lod == 0
        m = kit.Mesh("paving_tower_lawn", lod)
        seg = 72 if full else 24
        # rings of pavers: u runs round the ring, v out, so the joints follow the circle
        radii = [0.95, 1.8, 2.9, 4.2, 5.6, LAWN_R - 0.35] if full else [0.95, 3.4, LAWN_R - 0.35]

        def ring(r0, r1, mat, lift, rep):
            for j in range(seg):
                t0, t1 = kit.TAU * j / seg, kit.TAU * (j + 1) / seg
                q = [(r0, t0), (r1, t0), (r1, t1), (r0, t1)]
                pts = [(r * math.cos(t), r * math.sin(t)) for r, t in q]
                p3 = [(x, y, f(x, y) + lift) for x, y in pts]
                uv = [(rep * t / kit.TAU, r / 1.6) for r, t in q]
                for tri in ((0, 1, 2), (0, 2, 3)):
                    m.poly([p3[k] for k in tri], mat, (0, 0, 1), uv=[uv[k] for k in tri] if rep else None)
        for a, b in zip(radii, radii[1:]):
            ring(a, b, "ring_paver", LIFT, max(1, round(kit.TAU * (a + b) / 2 / 1.8)))
        ring(LAWN_R - 0.35, LAWN_R, "ring_border", LIFT, round(kit.TAU * LAWN_R / 1.8))
        ring(0.80, 0.95, "drain", LIFT - 0.004, 0)                     # slot drain round the jets
        skirt(m, [(LAWN_R * math.cos(kit.TAU * j / seg), LAWN_R * math.sin(kit.TAU * j / seg)) for j in range(seg)], f, LIFT, "foot")
        for j in range(seg):                                           # wet middle, slightly darker
            t0, t1 = kit.TAU * j / seg, kit.TAU * (j + 1) / seg
            a, b = (0.8 * math.cos(t0), 0.8 * math.sin(t0)), (0.8 * math.cos(t1), 0.8 * math.sin(t1))
            pts = [(0.0, 0.0), a, b]
            m.poly([(x, y, f(x, y) + LIFT) for x, y in pts], "ring_wet", (0, 0, 1), uv=[(x / 1.8, y / 1.6) for x, y in pts])
        if full:
            for x, y in jets():
                z = f(x, y) + LIFT
                m.disc((x, y), 0.055, z + 0.004, "steel", n=12)
                m.disc((x, y), 0.02, z + 0.007, "slot", n=8)
        if not full:
            return m
        with m.part("water_lawn_film", (0, 0, 0)):
            n = 32 if full else 16
            for j in range(n):
                t0, t1 = kit.TAU * j / n, kit.TAU * (j + 1) / n
                pts = [(0.0, 0.0), (0.72 * math.cos(t0), 0.72 * math.sin(t0)), (0.72 * math.cos(t1), 0.72 * math.sin(t1))]
                m.poly([(x, y, f(x, y) + LIFT + 0.006) for x, y in pts], "water", (0, 0, 1))
        return m
    return build


def jets():
    out = [(0.0, 0.0)]
    for i in range(6):
        a = i * math.pi / 3
        out.append((0.42 * LAWN_JET_R / 0.75 * math.cos(a), 0.42 * LAWN_JET_R / 0.75 * math.sin(a)))
    return out


def run():
    kit.scene.reset()
    lib = kit.library()
    surfaces.add_lawn_pad(lib)
    lib.add_set("ring_border", "ring_paver", tint="#d8d0c4")
    lib.add_set("ring_wet", "ring_paver", tint="#8f8a80")
    surfaces.add_water(lib)
    f = kit.Ground().top(LAWN_POS)
    marks = {"jet_lawn_%d" % i: (x, y, f(x, y) + LIFT) for i, (x, y) in enumerate(jets())}
    kit.emit("tower_lawn_fountain", build_with(f), lib, marks=marks, max_tris=15000)
    kit.save("tower_lawn_fountain")


def shots():
    kit.shots("lawn", {"eye": ((-11.0, 3.0, 1.65), (0, 0, 0.3), 32), "above": ((-7.0, -7.0, 6.0), (0, 0, 0.1), 28)}, ground="#5f7a3c")
