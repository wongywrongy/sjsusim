"""Where the corner's marks and litter lie: one short list, from the masks' own layers, the doors, tables, benches, bins and trees.

    .venv/Scripts/python.exe -m pipeline.wear.scatter      after pipeline.wear.masks (its drains) and pipeline.wear.decals

Writes public/data/nature/wear/decals.json. Same seed, same bytes. Each mark lies on paving of one class, flat to 12 mm, clear of
walls, steps and the building model's own floors. Undermost first: covers, stains and marks, then litter, then leaves.
"""
import json

import numpy as np

from . import site
from .masks import STEP, TABLES as SEATS, X0, Z0, build, smooth

GRID = np.radians(30.71)
TABLES = [site.xz(u, v) for u, v in SEATS]
DOORS = list(site.SILLS) + [(206.4, -73.5), (232.02, -89.47), (232.99, -118.61)]
BINS = [(245.64, -108.51), (198.1, -82.47)]
BENCHES = [(239.33, -104.14), (237.08, -103.06)]


def main():
    atlas = json.load(open("src/nature/wear/atlas.json"))["items"]
    names = list(atlas)
    _, _, info, m = build()
    r = np.random.default_rng(20251225)
    gx, gz, h = m["gx"], m["gz"], m["h"]
    free = m["hard"] & ~m["floor"] & ~m["tread"] & (m["toWall"] > 0.02)
    room = np.minimum(np.minimum(gx - site.BOX[0], site.BOX[2] - gx), np.minimum(gz - site.BOX[1], site.BOX[3] - gz)) > 3
    free &= room
    out = []

    def near(points, reach):
        d = np.min([np.hypot(gx - x, gz - z) for x, z in points], axis=0)
        return 1 - smooth(0.15 * reach, reach, d)

    def fits(x, z, turn, w, d, tol=0.012, on=None):
        c, s = np.cos(turn), np.sin(turn)
        a, b = np.meshgrid(np.linspace(-w / 2, w / 2, max(3, int(w / 0.12))), np.linspace(-d / 2, d / 2, max(3, int(d / 0.12))))
        i = np.round((x + a * c + b * s - X0) / STEP - 0.5).astype(int).ravel()
        j = np.round((z - a * s + b * c - Z0) / STEP - 0.5).astype(int).ravel()
        if i.min() < 0 or j.min() < 0 or i.max() >= h.shape[1] or j.max() >= h.shape[0] or not (free if on is None else on)[j, i].all():
            return False
        y = h[j, i]
        q = np.c_[a.ravel(), b.ravel(), np.ones(a.size)]
        return np.abs(y - q @ np.linalg.lstsq(q, y, rcond=None)[0]).max() < tol

    def put(name, x, z, turn, size=1.0, tone=1.0, alpha=1.0, tol=0.012, on=None):
        _, _, cw, ch, width = atlas[name]
        w = width * size
        core = 0.5 if name.startswith("pile") else 1           # a pile's picture is mostly loose leaves round its middle
        if not fits(x, z, turn, w * core, w * ch / cw * core, tol, on):
            return False
        out.append([names.index(name), round(x * 100), round(z * 100), round(np.degrees(turn)) % 360, round(size * 100), round(tone * 100), round(alpha * 100)])
        return True

    def scatter(kinds, count, weight, size=(0.8, 1.2), tone=(0.85, 1.1), alpha=(1, 1), turn=None, apart=0.0, tol=0.012, on=None):
        w = np.where(free if on is None else on, weight, 0).ravel()
        w = np.cumsum(w) / w.sum()
        had, tries = [], 0
        while len(had) < count and tries < count * 30:
            tries += 1
            k = int(np.searchsorted(w, r.random()))
            x, z = gx.ravel()[k] + r.uniform(-0.025, 0.025), gz.ravel()[k] + r.uniform(-0.025, 0.025)
            if apart and any(np.hypot(x - a, z - b) < apart for a, b in had):
                continue
            t = r.uniform(0, 2 * np.pi) if turn is None else turn(x, z)
            if put(kinds[r.integers(len(kinds))], x, z, t, r.uniform(*size), r.uniform(*tone), r.uniform(*alpha), tol, on):
                had.append((x, z))
        return len(had)

    square = lambda *_: GRID + np.pi / 2 * r.integers(4)
    feet = np.maximum.reduce([near(DOORS, 9), 0.8 * near(TABLES, 2.4), 0.9 * near(BENCHES, 3), near(BINS, 3)])
    eat = np.maximum(near(TABLES, 2.2), near(BINS, 2.5))
    along = 1 - smooth(0.08, 0.55, m["toWall"])                                            # the wind leaves things along walls
    crown, lee = m["crown"], np.maximum(np.maximum(m["corner"], 0.7 * m["foot"]), 0.45 * along)
    walk = smooth(0.8, 3, np.minimum(m["toWall"], np.minimum(m["toBed"], m["toLawn"])))
    count = {}

    # covers and drains: square to the paving, never two together
    for x, z, _ in info["drains"]:
        for dx, dz in ((0, 0), (.3, 0), (-.3, 0), (0, .3), (0, -.3), (.6, .3), (-.6, -.3), (.6, 0), (-.6, 0), (0, .6), (0, -.6), (.9, .5), (-.9, -.5), (.5, -.9), (-.5, .9)):
            if put("grate", x + dx, z + dz, GRID, tol=0.03):
                break
        else:
            print("no room for the drain at", x, z)
    count["trench"] = 0
    for (x, z), deg in zip(site.SILLS, (155.3, 157.6, 159.8, 162.0)):                     # a slot drain in front of each door of the dining front
        t = np.radians(180 - deg)
        n = np.array([np.sin(np.radians(deg)), -np.cos(np.radians(deg))])                  # out of the door
        for i in range(-3, 4):
            count["trench"] += put("trench", x + n[0] * 1.5 + np.cos(t) * 0.8 * i, z + n[1] * 1.5 - np.sin(t) * 0.8 * i, t, tol=0.03)
    for kind, n, t in (("manhole", 2, 0.85), ("pullbox", 4, 0.62), ("valve", 5, 0.7), ("cleanout", 3, 0.6)):
        count[kind] = scatter([kind], n, walk, (1, 1), (t - 0.05, t + 0.05), turn=square, apart=9)
    count["patch"] = scatter(["patch"], 7, walk, (0.8, 1.7), (0.86, 1.04), (0.6, 0.9), turn=square, apart=5)

    # marks
    count["stains"] = scatter(["stain_a", "stain_b"], 60, 0.03 + eat + 0.5 * near(DOORS, 6), (0.35, 1.1), (0.8, 1.2), (0.3, 0.75), apart=0.5)
    count["splash"] = scatter(["splash"], 45, eat + 0.01, (0.5, 1.2), (0.8, 1.2), (0.5, 0.9), apart=0.2)
    count["drip"] = scatter(["drip"], 12, near(BINS, 3) + near(DOORS, 6) + 0.02, (0.7, 1.1), alpha=(0.4, 0.8), apart=1)
    count["tire"] = scatter(["tire"], 9, walk, (0.7, 1.2), alpha=(0.35, 0.7), apart=4)
    count["scooter"] = scatter(["scooter"], 22, walk + near(DOORS, 10), (0.6, 1.2), alpha=(0.35, 0.8), apart=1.5)
    count["scuff"] = scatter(["scuff"], 26, near(DOORS, 5) + m["foot"] + 0.02, (0.4, 1), alpha=(0.4, 0.8), apart=0.5)
    count["paint"] = scatter(["paint"], 5, smooth(0.5, 0.05, m["toWall"]) * 0.01 + 0.002, (0.5, 1), alpha=(0.35, 0.6), turn=square, apart=8)
    count["tape"] = scatter(["arrow", "cross", "tape_l", "strip"], 9, near(site.SILLS, 5), (0.8, 1.05), alpha=(0.6, 0.95), turn=square, apart=1.4)
    count["rust"] = 0
    for x, z in TABLES:                                                                     # rings where the four stools of a table have stood
        for i in range(4):
            if r.random() < 0.6:
                t = GRID + i * np.pi / 2 + r.uniform(-0.3, 0.3)
                count["rust"] += put(("rust_ring", "rust_foot")[r.integers(2)], x + 0.75 * np.cos(t), z + 0.75 * np.sin(t), r.uniform(0, 6.28), r.uniform(0.7, 1.1), 0.9, r.uniform(0.35, 0.8))
    count["gum"] = scatter(["gum_a", "gum_b", "gum_c"], 420, 0.035 + feet, (0.6, 1.2), (0.7, 1.4), (0.6, 0.95), apart=0.06)

    # what lies about
    count["trash"] = scatter(["napkin", "wrapper", "lid", "butt", "cap", "butt"], 46, 0.01 + 1.2 * near(BINS, 2.2) + 0.5 * eat + 1.5 * m["corner"], apart=0.25)
    count["cup"] = scatter(["cup"], 3, near(BINS, 2) + m["corner"], (1, 1.05), apart=5)
    under = crown * (0.5 + lee) + 1.6 * lee + 0.25 * smooth(0.8, 0.0, m["toBed"]) + 0.004
    count["twigs"] = scatter(["twig_a", "twig_b", "twig_c", "pod_a", "pod_b", "pod_a"], 210, under, (0.6, 1.15), (0.75, 1.15), tol=0.02)
    # Leaves gather: heaps in corners and in stretches along the planter walls and steps, single ones round every heap, few elsewhere.
    foot = 1 - smooth(0.12, 0.5, m["toFoot"])
    first = len(out)
    count["piles"] = scatter(["pile_a", "pile_b", "pile_c"], 130, 1.3 * m["corner"] + foot * (0.22 + m["drift"]) * (0.5 + crown), (0.55, 1.1), (0.8, 1.05), apart=0.4, tol=0.03)
    heaps = [(o[1] / 100, o[2] / 100) for o in out[first:]]
    kinds, count["round"] = [f"leaf_{i}" for i in range(16)], 0
    for x, z in heaps:
        for _ in range(16):
            q = r.normal(0, 0.42, 2)
            j, i = int((z + q[1] - Z0) / STEP), int((x + q[0] - X0) / STEP)
            if m["toFoot"][j, i] < 0.75 * r.random() + 0.1:
                count["round"] += put(kinds[r.integers(16)], x + q[0], z + q[1], r.uniform(0, 2 * np.pi), r.uniform(0.8, 1.5), r.uniform(0.7, 1.15), 1.0, 0.03)
    count["leaves"] = scatter(kinds, 650, crown * (0.3 + lee) + 1.4 * foot * m["drift"] + 0.004, (0.7, 1.5), (0.7, 1.15), tol=0.03)

    cols = {k: [o[i] for o in out] for i, k in enumerate(("kind", "x", "z", "turn", "size", "tone", "alpha"))}
    json.dump({"kinds": names, **cols}, open("public/data/nature/wear/decals.json", "w", newline="\n"), separators=(",", ":"))
    print(len(out), count)


if __name__ == "__main__":
    main()
