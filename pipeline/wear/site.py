"""The corner of the Student Union (shared/corner.ts): its frame, and where its ground breaks.

u runs along the building's straight walls (30.65 degrees north of east), v to its north-west. The lines below are the
building model's own (blender/landmarks/student_union/params.py), so the ground meets the walls and steps that are drawn.
"""
import json
import math

BOX = (165.0, -155.0, 255.0, -70.0)       # x0, z0, x1, z1
ANCHOR = (225.69, -139.98)
C, S = math.cos(math.radians(30.65)), math.sin(math.radians(30.65))


def uv(x, z):
    a, b = x - ANCHOR[0], -(z - ANCHOR[1])
    return a * C + b * S, -a * S + b * C


def xz(u, v):
    return ANCHOR[0] + u * C - v * S, ANCHOR[1] - (u * S + v * C)


def rect(u0, v0, u1, v1):
    return [xz(u0, v0), xz(u1, v0), xz(u1, v1), xz(u0, v1)]


NORTH = -17.0                              # any v inside the building behind the dining front
BAYS = ((-68.6, -64.9), (-60.1, -55.3), (-50.4, -45.6), (-40.7, -36.9))
GAPS = ((-64.9, -60.1, -65.1), (-55.3, -50.4, -55.5), (-45.6, -40.7, -45.8))   # u0, u1, and the u the model takes its foot height from
EDGE, STEP = -34.5, -34.0                  # v of the terrace edge at a planted bay, and of the first riser of the model's steps
WEST = (-75.2, -68.6)                      # the steps at the west end, measured in the points: 4 risers, treads 0.45 m
WEST_V = (-31.75, 0.45, 4)
JW = (-25.35, 0.79, 5)                     # steps from the dining terrace up to the entrance terrace: top edge u, tread, risers

# The dining front's doors (public/data/nav/doors.json) and the level floor behind them. The canopy hides the paving there from the
# lidar: it is taken to run up to the sills, as at every real door.
SILLS = ((174.79, -99.06), (183.52, -102.87), (192.34, -106.31), (201.22, -109.39))
SILL_Y = -0.435


def sill_points():
    """x, z, y of paving in front of the sills, every 0.25 m, 1.2 m deep."""
    out = []
    for (ax, az), (bx, bz) in zip(SILLS, SILLS[1:]):
        n = int(math.hypot(bx - ax, bz - az) / 0.25)
        for i in range(-6 if (ax, az) == SILLS[0] else 0, n + (6 if (bx, bz) == SILLS[-1] else 0)):
            x, z = ax + (bx - ax) * i / n, az + (bz - az) * i / n
            out += [(x + S * d, z + C * d, SILL_Y - 0.01 * d) for d in (-0.4, 0.0, 0.4, 0.8, 1.2)]
    return out


def flat(name, ring, y, surf=None, sealed=False):
    """sealed: walls stand all round it, so it keeps its height right up to the corner's border and past it."""
    return {"name": name, "ring": ring, "plane": [y, 0.0, 0.0], **({"surf": surf} if surf else {}), **({"sealed": True} if sealed else {})}


def zones():
    """In priority order; ground outside all of them is the field "base". `plane`: y = a + b x + c z."""
    out = []
    # Planters: the model has flat brown soil in them; the ground lies 2 cm over it, 3 to 5 cm under the walls' tops.
    for i, (a, b) in enumerate(BAYS):
        out.append(flat(f"bay{i}", rect(a, EDGE + 0.12, b - (0.15 if i == 3 else 0), -31.8), -0.18, "garden"))
    out.append(flat("bed_west", rect(-83.8, -26.5, -75.7, -15.7), 0.02, "garden", True))
    out.append(flat("bed_tower", rect(-29.65, -34.88, -22.12, -27.7), 0.285, "garden"))
    for i, (a, b, m) in enumerate(GAPS):
        foot = -0.79 + 0.02 * (m + 60) / 4
        rise = (-0.24 - foot) / 4
        for k in range(3):
            out.append(flat(f"dining{i}.{k}", rect(a, STEP - 0.38 * (k + 1), b, STEP - 0.38 * k), -0.24 - rise * (k + 1) - 0.004, "steps"))
    top, foot = -0.275, -0.805
    v, tread, n = WEST_V
    for k in range(n - 1):
        out.append(flat(f"west.{k}", rect(WEST[0], v - tread * (k + 1), WEST[1], v - tread * k), top + (foot - top) * (k + 1) / n, "steps"))
    u, tread, n = JW
    top, foot = 0.205, -0.43
    for k in range(n - 1):
        out.append(flat(f"entrance.{k}", rect(u - tread * (k + 1), -27.55, u - tread * k, NORTH), top + (foot - top) * (k + 1) / n, "steps"))
    # under the model's own steps south of the entrance terrace: a slope just below their treads
    slope, y0 = 0.282, 0.19
    # y = y0 + slope (v + 33.05), v = -(x-ax) S - (z-az) C
    out.append({"name": "under_steps", "ring": rect(-8.25, -35.39, 1.05, -33.05),
                "plane": [y0 + slope * (33.05 + ANCHOR[0] * S + ANCHOR[1] * C), -slope * S, -slope * C]})
    st = json.load(open("public/data/structures.json", encoding="utf-8"))
    for s in st["structures"]:
        if s.get("building") == "w25774831":
            for f in s["floors"]:
                if f["id"] == "south terrace":
                    out.append(flat("under_terrace", [tuple(p) for p in f["ring"]], 0.12))
    out.append({"name": "terrace", "ring": rect(WEST[0], STEP, -37.05, -28.2), "field": 1, "surf": "concrete"})
    # a mapped bed that lies across the west steps and the paving in front of them; the photos show neither
    out.append({"name": "apron", "ring": rect(WEST[0], -36.4, -67.3, STEP), "field": 0, "surf": "concrete"})
    out.append({"name": "landing", "ring": rect(JW[0], -27.55, -21.45, NORTH), "field": 2, "surf": "concrete"})
    out.append({"name": "landing_strip", "ring": rect(-22.0, -33.25, -21.45, -27.55), "field": 2, "surf": "concrete"})
    out.append({"name": "ramp", "ring": rect(-22.0, -35.1, -9.35, -33.25), "field": 3, "surf": "concrete"})
    out.append({"name": "platform", "ring": rect(1.95, -35.05, 12.0, -32.9), "field": 4})
    return out


def barriers():
    """Lines the ground does not run smoothly across, as uv segments."""
    B = []
    r = lambda a, b: B.append((a, b))
    r((-75.2, -34.0), (-75.2, -28.2))                                  # west seat wall
    for a, b in ((-83.9, -75.6),):
        r((a, -26.6), (b, -26.6)); r((b, -26.6), (b, -15.6)); r((b, -15.6), (a, -15.6)); r((a, -15.6), (a, -26.6))
    r((-84.6, -12.6), (-69.0, -12.6)); r((-84.6, -13.6), (-69.0, -13.6))
    v = WEST_V[0] - WEST_V[1] * (WEST_V[2] - 1) / 2                    # in the middle of the west steps
    r((WEST[0], v), (WEST[1], v)); r((WEST[1], v), (WEST[1], EDGE))
    r((WEST[1], -34.05), (-36.9, -34.05)); r((-36.9, EDGE), (-36.9, -28.2))
    um = JW[0] - JW[1] * (JW[2] - 1) / 2
    r((um, -27.55), (um, -12.0))
    r((-29.8, -27.55), (-22.0, -27.55)); r((-29.8, -35.0), (-29.8, -27.55)); r((-29.8, -35.0), (-22.0, -35.0)); r((-22.0, -35.1), (-22.0, -27.55))
    r((-22.0, -35.1), (-9.35, -35.1)); r((-22.0, -33.25), (-9.35, -33.25))
    r((-9.35, -33.25), (-9.35, -30.0)); r((-8.25, -34.2), (1.05, -34.2)); r((-9.35, -34.2), (-8.25, -34.2)); r((1.05, -34.2), (1.95, -35.05))
    r((1.95, -35.05), (12.0, -35.05))
    return B
