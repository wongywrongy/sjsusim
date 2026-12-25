"""The roadway, curb to curb: where no trunk may stand. Pure standard library.

The outline is src/streets/carriageway.json, which the Streets track exports from the lanes in
public/data/nav/roads.json and the street widths (labs/streets/tools/export_outline.ts). The game
draws its asphalt from the same lines. build.py moves trunks out of it, validate.py checks that none
is left that the rule would move.

The rule is the one of offStreet() in src/streets/surface.ts: a trunk in the roadway goes GAP meters
behind the nearest curb, along the shortest line to it (lidar positions are the middle of the crown, so
the trunk is a guess anyway). build.py leaves the tree out when that would move it more than MAX_MOVE,
or when the place behind the curb is a building or more road.

FILE = None switches the step off (selftest.py does that: its cases bring no streets).
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "src" / "streets" / "carriageway.json"
GAP = 0.75          # m behind the curb
MAX_MOVE = 6.5      # m: a tree that would move further is left out
# Trees whose place behind the curb is the middle of a walkway (tools/nav/check.py names them): left out too.
ON_A_WALK = {"t-30027_-14139", "t17074_-43962", "t66035_-23515"}
ROW = 4.0           # m: rows of the index for "inside"
CELL = 8.0          # m: cells of the index for "nearest curb"; no curb is looked for further away than this


class Roadway:
    def __init__(self, rings):
        self.rows, self.cells = {}, {}
        for ring in rings:
            for i in range(len(ring)):
                ax, az = ring[i - 1]
                bx, bz = ring[i]
                if ax == bx and az == bz:
                    continue
                seg = (ax, az, bx, bz)
                for r in range(math.floor(min(az, bz) / ROW), math.floor(max(az, bz) / ROW) + 1):
                    self.rows.setdefault(r, []).append(seg)
                for ci in range(math.floor(min(ax, bx) / CELL), math.floor(max(ax, bx) / CELL) + 1):
                    for cj in range(math.floor(min(az, bz) / CELL), math.floor(max(az, bz) / CELL) + 1):
                        self.cells.setdefault((ci, cj), []).append(seg)

    def inside(self, x, z):
        """In the asphalt? Islands (holes of the outline) are outside."""
        ins = False
        for ax, az, bx, bz in self.rows.get(math.floor(z / ROW), ()):
            if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
                ins = not ins
        return ins

    def nearest(self, x, z):
        """(distance, (x, z)) of the nearest place on a curb line, or None when none is within CELL meters."""
        best = None
        ci, cj = math.floor(x / CELL), math.floor(z / CELL)
        for i in (ci - 1, ci, ci + 1):
            for j in (cj - 1, cj, cj + 1):
                for ax, az, bx, bz in self.cells.get((i, j), ()):
                    dx, dz = bx - ax, bz - az
                    t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
                    qx, qz = ax + dx * t, az + dz * t
                    d = math.hypot(qx - x, qz - z)
                    if best is None or d < best[0]:
                        best = (d, (qx, qz))
        return best if best is not None and best[0] <= CELL else None

    def way_out(self, x, z):
        """None when (x, z) is not in the roadway. Else (meters to move, place behind the nearest curb);
        the place is None when no curb is near enough to tell."""
        if not self.inside(x, z):
            return None
        near = self.nearest(x, z)
        if near is None or near[0] < 1e-6:
            return (math.inf, None)
        d, (qx, qz) = near
        k = (d + GAP) / d
        return (d + GAP, (x + (qx - x) * k, z + (qz - z) * k))


def load(messages=None):
    """The roadway of FILE, or None when there is no such file (or FILE is None)."""
    if FILE is None or not Path(FILE).exists():
        return None
    try:
        data = json.loads(Path(FILE).read_text(encoding="utf-8"))
        rings = [ring for r in data["roads"] for ring in [r["outer"]] + list(r.get("holes") or [])]
        return Roadway(rings)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if messages is not None:
            messages.append("%s cannot be read (%s): trunks in the roadway were not looked for" % (Path(FILE).name, str(exc)[:80]))
        return None
