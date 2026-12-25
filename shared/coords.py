"""The one coordinate conversion. Lead-owned and frozen.

World frame: meters, origin at Tower Hall, +X east, +Y up, -Z north.
Every lat/lon in the project goes through to_local() here, in the data
pipeline. Game files ship in meters, so the game never converts.

Pure standard library, so Blender's Python can import it too:

    import sys; sys.path.insert(0, "<repo>/shared"); import coords
    x, z = coords.to_local(37.3352426, -121.883248)   # -> (0.0, 0.0)

A local tangent-plane approximation: error is under 5 cm anywhere in the
1.1 km project box, well below the accuracy of the source data.
"""
import json
import math
from pathlib import Path

_FRAME = json.loads((Path(__file__).resolve().parent / "frame.json").read_text(encoding="utf-8"))

LAT0 = _FRAME["origin"]["lat"]
LON0 = _FRAME["origin"]["lon"]
_A = _FRAME["ellipsoid"]["a"]
_E2 = _FRAME["ellipsoid"]["e2"]

_s = math.sin(math.radians(LAT0))
_w = math.sqrt(1.0 - _E2 * _s * _s)
#: meters per degree of latitude / longitude at the origin
M_PER_DEG_LAT = math.radians(1.0) * _A * (1.0 - _E2) / (_w ** 3)
M_PER_DEG_LON = math.radians(1.0) * _A / _w * math.cos(math.radians(LAT0))

#: elevation (meters, NAVD88) that maps to local Y = 0
Y0 = _FRAME["y0"]["navd88Meters"]


def to_local(lat, lon):
    """(lat, lon) in degrees -> (x, z) in meters. +X east, -Z north."""
    return ((lon - LON0) * M_PER_DEG_LON, -(lat - LAT0) * M_PER_DEG_LAT)


def to_latlon(x, z):
    """Inverse of to_local, for reports and debugging only."""
    return (LAT0 - z / M_PER_DEG_LAT, LON0 + x / M_PER_DEG_LON)


def to_local_y(elevation_m):
    """Elevation in meters (NAVD88) -> local Y."""
    return elevation_m - Y0


def r(v, nd=3):
    """Fixed rounding for generated files, so output is byte-stable. No -0.0."""
    v = round(float(v), nd)
    return 0.0 if v == 0 else v


if __name__ == "__main__":
    print("m/deg lat %.4f  m/deg lon %.4f  Y0 %.3f" % (M_PER_DEG_LAT, M_PER_DEG_LON, Y0))
    b = _FRAME["bbox"]
    print("bbox SW", to_local(b["minLat"], b["minLon"]), "NE", to_local(b["maxLat"], b["maxLon"]))
