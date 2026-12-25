"""Writes structure.json: everything outdoors that carries or stops a body, in world meters (`Structure` in shared/types.ts), and the
`terrain` patches where the 1 m ground of the game contradicts the building. `npm run data` merges it.

The ground raster is bumpy under the deck (0.11 to 0.31, with a bank of 2 m behind the east wall that leaks in) and stands up to 0.28 under
the west part of the building, over its floor (0.17). The patches put it a little below the deck, below the pool beds, and below the floor.
They only work when they are applied to the ground after its blur (src/nature/ground/build.ts): the blur spreads them over 9 m.
"""
import json
import math
import os

import params as P
from dims import OTHERS, _pretty, box, outline
from entrance import RAMP, RECESS
from kit import ring_offset
from pool import upper_line
from site_ import STEPS, area, deck_ring, rounded

GUARD = 1.10                       # height of the invisible edge round the pools
NOTE = ("written by blender/landmarks/rec_center/build.py; do not edit by hand. World meters. The rows of `walls` from index `poolEdges[0]` to `poolEdges[1]` of this file (`npm run data` sorts them) are not real: they "
        "keep players out of the water until somebody builds swimming. The pool beds are already there as floors. The block with hi 3.30 is the gate of the deck (last one here; `npm run data` sorts "
        "blocks too): leave it out to let people walk in from the service lane.")


def pools():
    return ring_offset(rounded(area(P.POOL_REC), 2.4, 4), -0.15), ring_offset(rounded(area(P.POOL_LAP), 0.3, 2), -0.15)


def keyhole(ring, hole):
    """One ring that runs into the hole and back out along the same line, so a plain point-in-polygon test sees the hole."""
    i, j = min(((i, j) for i in range(len(ring)) for j in range(len(hole))), key=lambda t: math.dist(ring[t[0]], hole[t[1]]))
    h = hole[::-1]                                                          # the other way round
    k = len(hole) - 1 - j
    return ring[: i + 1] + h[k:] + h[: k + 1] + ring[i:]


def upper_storey():
    """Outside of the second floor: the glass bands, the metal walls and the dark box at the lap pool."""
    line = [p for p in upper_line(1.44)]
    return ([(P.W_BOX, P.N_GLASS), (P.W_BOX, 20.44), (-36.6, 15.8), (-50.6, 15.8), (P.W_METAL, 3.66), (P.W_METAL, P.S_METAL), (-43.85, P.S_METAL), (-43.85, -50.2), (-20.3, -48.2)] + line
            + [(43.1, -22.22), (43.1, -20.0), (62.77, -20.0), (62.77, -2.5), (P.E_WALL, -2.5), (P.E_WALL, P.N_METAL), (21.0, P.N_METAL), (15.0, P.N_GLASS)])


def write(folder, frame):
    def w(p):
        x, z = frame.grid_to_game(float(p[0]), float(p[1]))
        return [round(x, 3), round(z, 3)]

    ring = lambda q: [w(p) for p in q]
    slope = lambda a, ya, b, yb: [*w(a), round(ya, 3), *w(b), round(yb, 3)]
    rec, lap = pools()
    deck = keyhole(keyhole(deck_ring(), rec), lap)
    (r0, h0), (r1, h1) = RAMP
    n_terr = [(-50.42, 15.8), (-36.6, 15.8), (-36.6, 20.4), (-50.42, 20.4)]
    s_line = [p for p in upper_line(1.44) if p[1] < -32.0]
    s_terr = [(-20.3, -50.2), (-14.9, -50.2), (-14.9, -32.0), (-17.6, -32.0)] + s_line[::-1]
    s0, s3 = STEPS[0], STEPS[3]
    mid = lambda s: ((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2)
    floors = [
        {"id": "entrance", "ring": ring(RECESS), "slope": slope((r0, 30.0), h0, (r1, 30.0), h1)},
        {"id": "deck", "ring": ring(deck), "y": P.DECK},
        {"id": "pool_rec_bed", "ring": ring(rec), "slope": slope(mid(s0), P.BED_REC, (mid(s3)[0] + .35, mid(s3)[1] + .1), P.WATER_REC - .1), "riser": 0.25},
        {"id": "pool_lap_bed", "ring": ring(lap), "y": P.BED_LAP},
        {"id": "terrace_north", "ring": ring(n_terr), "y": P.FLOOR2},
        {"id": "terrace_south", "ring": ring(s_terr), "y": P.FLOOR2},
        {"id": "bleachers", "ring": ring(box(62.4, 65.75, -19.5, 15.3)), "slope": slope((62.7, 0), 2.08, (65.9, 0), P.DECK), "riser": 0.21},
    ]
    walls = []

    def wall(a, b, lo, hi):
        walls.append([*w(a), *w(b), round(lo, 3), round(hi, 3)])

    def path(q, lo, hi, closed=False):
        for a, b in zip(q, q[1:] + (q[:1] if closed else [])):
            wall(a, b, lo, hi)

    f2 = P.FLOOR2
    path([(-50.22, 15.8), (-50.22, 20.2), (-36.6, 20.2)], f2, f2 + 1.05)                 # rail of the north terrace, parapet included
    path([(-20.3, -50.05), (-15.0, -50.05), (-15.0, -32.1), (-17.6, -32.1)], f2, f2 + 1.05)
    path([(P.E_WALL, 33.0), (63.8, 33.0)], P.DECK, 2.45)                                 # pickets at the north pool building
    first = len(walls)
    path(rec, P.BED_REC, P.DECK + GUARD, True)
    path(lap, P.BED_LAP, P.DECK + GUARD, True)
    edges = [first, len(walls) - 1]
    lo = -0.3
    top = {"south pool": 5.0, "north pool": 4.95, "pool wall, south": 3.12, "pool wall, east": 3.25, "bleacher wall": 3.18, "gate": 3.30}
    blocks = [{"ring": ring(outline()), "lo": lo, "hi": 4.5}, {"ring": ring(upper_storey()), "lo": 4.5, "hi": P.PARAPET}]
    for name, q in OTHERS:
        hi = next((h for k, h in top.items() if name.startswith(k)), None)
        if hi:
            blocks.append({"ring": ring(q), "lo": lo, "hi": hi})
    big = lambda q, d: ring_offset(q, -d)
    around = [(-15.4, -48.9), (59.0, -48.9), (59.0, -42.4), (97.0, -42.4), (97.0, 20.3), (64.3, 20.3), (64.3, 33.0), (60.3, 33.0)] + deck_ring()[7:]
    terrain = [
        {"name": "under the pool deck", "ring": ring(around), "y": round(P.DECK - 0.05, 3)},
        {"name": "under the recreation pool", "ring": ring(big(rec, 1.45)), "y": round(P.BED_REC - 0.15, 3)},
        {"name": "under the 50 m pool", "ring": ring(big(lap, 1.45)), "y": round(P.BED_LAP - 0.15, 3)},
        {"name": "foot of the 7th Street wall", "ring": ring(box(-51.9, -49.0, -30.0, 9.0)), "y": 0.15},
        {"name": "foot of the paseo wall", "ring": ring(box(10.0, 60.3, 33.0, 35.3)), "y": 0.15},
        {"name": "under the building", "ring": ring(ring_offset(outline(), 0.3)), "y": round(P.FLOOR - 0.15, 3)},
    ]
    data = {"about": NOTE, "poolEdges": edges, "building": P.OSM_ID, "floors": floors, "walls": walls, "blocks": blocks, "terrain": terrain}
    with open(os.path.join(folder, "structure.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(_pretty(data, 3))
    print("[structure] %d floors, %d walls, %d blocks, %d terrain patches" % (len(floors), len(walls), len(blocks), len(terrain)))
