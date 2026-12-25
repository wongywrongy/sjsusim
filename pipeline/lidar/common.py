"""Shared pieces of the lidar stage: paths, the raster grid, the CRS conversion."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PIPELINE = HERE.parent
ROOT = PIPELINE.parent
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

import build  # noqa: E402
import geom  # noqa: E402
import osm  # noqa: E402
import rules  # noqa: E402

LIDAR_DIR = ROOT / "data" / "lidar"
CACHE = ROOT / "data" / "cache" / "lidar"      # ignored by git; rebuilt from the tiles
DERIVED = ROOT / "data" / "derived"            # committed
REPORTS = DERIVED / "reports"
SCRATCH = ROOT / ".tmp" / "geodata"

#: cell size of the working rasters (m). The public terrain is every second node of this grid.
CELL = 0.5
#: points are kept this far outside the world box (m), so edge cells interpolate from real data
CLIP_MARGIN = 30.0

US_SURVEY_FOOT = 1200.0 / 3937.0


class Grid:
    """Node-registered raster over the world box.

    Sample (ix, iz) sits at x = min_x + ix * cell, z = min_z + iz * cell and summarizes the
    points within half a cell of it. Arrays are indexed [iz, ix]; row 0 is the north edge.
    The 1 m terrain grid is exactly the even nodes of the 0.5 m grid.
    """

    def __init__(self, box, cell=CELL):
        self.min_x, self.min_z, self.max_x, self.max_z = [float(v) for v in box]
        self.cell = float(cell)
        self.width = int(round((self.max_x - self.min_x) / self.cell)) + 1
        self.depth = int(round((self.max_z - self.min_z) / self.cell)) + 1
        self.shape = (self.depth, self.width)

    def index(self, x, z):
        """Point coordinates (arrays) -> (ix, iz, inside mask)."""
        ix = np.floor((x - self.min_x) / self.cell + 0.5).astype(np.int32)
        iz = np.floor((z - self.min_z) / self.cell + 0.5).astype(np.int32)
        ok = (ix >= 0) & (ix < self.width) & (iz >= 0) & (iz < self.depth)
        return ix, iz, ok

    def xs(self):
        return self.min_x + np.arange(self.width) * self.cell

    def zs(self):
        return self.min_z + np.arange(self.depth) * self.cell

    def sidecar(self, **extra):
        d = {
            "minX": self.min_x, "minZ": self.min_z, "cell": self.cell,
            "width": self.width, "depth": self.depth,
            "indexOrder": "array[iz, ix] (C order, row-major); flat index = iz * width + ix",
            "registration": "node: sample (ix, iz) is at x = minX + ix*cell, z = minZ + iz*cell and "
                            "summarizes the lidar points within cell/2 of it. Nearest sample to a point: "
                            "ix = round((x - minX)/cell), iz = round((z - minZ)/cell). Row 0 is the north edge.",
            "frame": "world frame of shared/coords.py: meters, origin Tower Hall, +X east, -Z north",
            "dtype": "float32, little-endian",
        }
        d.update(extra)
        return d


def load_buildings():
    buildings, _ = osm.load_buildings()
    return buildings


def world_grid(buildings=None, cell=CELL):
    if buildings is None:
        buildings = load_buildings()
    return Grid(build.world_box(buildings), cell)


def write_json(path, obj, indent=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=indent) + "\n")


def write_json_lines(path, obj_by_key):
    """{key: record} with one record per line, sorted keys: small diffs, stable bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = sorted(obj_by_key, key=lambda k: (k[0] != "w", int(k[1:])) if k[1:].isdigit() else (2, 0))
    body = ",\n".join(json.dumps(k) + ":" + json.dumps(obj_by_key[k], sort_keys=True, ensure_ascii=False,
                                                        allow_nan=False, separators=(",", ":")) for k in keys)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n" + body + "\n}\n")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def r(v, nd=3):
    return coords.r(v, nd)
