"""Shared by the backdrop build steps: the frame, the raw files, stable picks and small helpers.

Everything downstream works in local meters (+X east, -Z north). Lat/lon only ever goes through shared/coords.py.
"""
import json
import math
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
for _p in (ROOT / "shared", ROOT / "pipeline"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import coords  # noqa: E402
import rules  # noqa: E402,F401  (street widths and default heights: the same table the detailed area uses)

Image.MAX_IMAGE_PIXELS = None

#: The mapped, detailed area: everything inside belongs to other tracks. Local meters (minX, minZ, maxX, maxZ).
_b = coords._FRAME["bbox"]
_x0, _z1 = coords.to_local(_b["minLat"], _b["minLon"])
_x1, _z0 = coords.to_local(_b["maxLat"], _b["maxLon"])
INNER = (_x0, _z0, _x1, _z1)

#: The surrounding city that is modelled, about 2 km past the detailed area on every side.
CITY = (-2380.0, -2570.0, 2820.0, 2460.0)

#: How far a player normally stays inside the edge. Used to rank things by apparent size.
STANDOFF = 60.0


def dist_to_inner(x, z):
    """Meters from a point (or arrays) to the detailed area; 0 inside."""
    dx = np.maximum(np.maximum(INNER[0] - x, x - INNER[2]), 0.0)
    dz = np.maximum(np.maximum(INNER[1] - z, z - INNER[3]), 0.0)
    return np.hypot(dx, dz)


def apparent(area_m2, x, z):
    """Ranking value: facing area over squared distance, seen from the nearest place a player can stand."""
    return area_m2 / (dist_to_inner(x, z) + STANDOFF) ** 2


def stable(key, salt=""):
    """Repeatable number in [0, 1) from a string. No global random state."""
    return (zlib.crc32(("%s|%s" % (salt, key)).encode("utf-8")) & 0xFFFFFFFF) / 4294967296.0


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------- colour ----------

def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def rgb565(srgb01):
    r, g, b = (min(1.0, max(0.0, float(v))) for v in srgb01)
    return (int(r * 31 + 0.5) << 11) | (int(g * 63 + 0.5) << 5) | int(b * 31 + 0.5)


# ---------- rasters ----------

class Tiles:
    """A stitched Web Mercator picture that can be sampled in local meters. sRGB floats 0..1."""

    def __init__(self, stem):
        meta = read_json(RAW / (stem + ".json"))
        img = Image.open(RAW / (stem + ".png")).convert("RGB")
        self.rgb = np.asarray(img, dtype=np.uint8)
        self.ox = meta["tileX0"] * meta["tileSize"]
        self.oy = meta["tileY0"] * meta["tileSize"]
        self.world = meta["tileSize"] * 2 ** meta["zoom"]

    def pixel(self, x, z):
        """Local meters -> pixel coordinates (float, pixel centers at .5)."""
        lat, lon = coords.to_latlon(np.asarray(x, dtype=np.float64), np.asarray(z, dtype=np.float64))
        px = (lon + 180.0) / 360.0 * self.world - self.ox
        s = np.sin(np.radians(lat))
        py = (0.5 - np.log((1 + s) / (1 - s)) / (4 * math.pi)) * self.world - self.oy
        return px, py

    def sample(self, x, z, img=None):
        """Bilinear. `img` may be any array on the same pixel grid."""
        a = self.rgb if img is None else img
        px, py = self.pixel(x, z)
        return bilinear(a, px - 0.5, py - 0.5) / (255.0 if img is None else 1.0)


def bilinear(a, fx, fy):
    h, w = a.shape[:2]
    fx = np.clip(fx, 0, w - 1.001)
    fy = np.clip(fy, 0, h - 1.001)
    ix, iy = fx.astype(np.int64), fy.astype(np.int64)
    tx, ty = fx - ix, fy - iy
    if a.ndim == 3:
        tx, ty = tx[..., None], ty[..., None]
    return ((a[iy, ix] * (1 - tx) + a[iy, ix + 1] * tx) * (1 - ty)
            + (a[iy + 1, ix] * (1 - tx) + a[iy + 1, ix + 1] * tx) * ty)


class Dem:
    """A geographic float32 raster of elevations (m, NAVD88) sampled in local meters. Returns local Y."""

    def __init__(self, name, lon0, lat0, step):
        self.z = np.asarray(Image.open(RAW / name), dtype=np.float32).copy()
        self.lon0, self.lat0, self.step = lon0, lat0, step
        bad = ~np.isfinite(self.z) | (self.z < -100) | (self.z > 3000)
        self.z[bad] = 0.0  # open ocean and the bay hold nothing or garbage: sea level
        self.bad = int(bad.sum())

    def at(self, x, z):
        lat, lon = coords.to_latlon(np.asarray(x, dtype=np.float64), np.asarray(z, dtype=np.float64))
        fx = (lon - self.lon0) / self.step - 0.5
        fy = (self.lat0 - lat) / self.step - 0.5
        return bilinear(self.z, fx, fy) - coords.Y0


def dem_near():
    return Dem("backdrop_dem_near.tif", -121.914104, 37.362417, 0.00006)


def dem_far():
    return Dem("backdrop_dem_far.tif", -122.42, 37.72, 0.0005)
