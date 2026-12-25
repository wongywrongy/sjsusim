"""Read the city's aerial photos (pipeline/fetch_city_aerial.py) as pictures of any box in world meters.

World meters are the game's: +X east, -Z north, origin at Tower Hall. The only conversion used is `coords.to_local`.
The photos are Web Mercator. Longitude is linear in a photo's columns and latitude depends on the row alone, so the
two axes are separate: `to_local` gives the world x of every column and the world z of every row of a tile, and a
crop looks its own pixel centers up in those two lists. No inverse conversion is needed.

Tiles are opened one at a time and only when a crop touches them, so memory stays at one tile plus the crop.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

CACHE = ROOT / "data" / "cache" / "city_aerial"
RADIUS = 6378137.0   # Web Mercator's sphere


def _axes(extent, px):
    """World x of each column center and world z of each row center of a tile with this Web Mercator extent."""
    x0, y0, x1, y1 = extent
    t = (np.arange(px) + 0.5) / px
    lon = np.degrees((x0 + (x1 - x0) * t) / RADIUS)
    lat = np.degrees(np.arctan(np.sinh((y1 - (y1 - y0) * t) / RADIUS)))
    x, _ = coords.to_local(coords.LAT0, lon)
    _, z = coords.to_local(lat, coords.LON0)
    return x, z


def folder(area="campus", year=2026):
    """Where the photos lie. Other years are fetched as an area of their own (`--area campus_2024 --year 2024`)."""
    return CACHE / (area if year == 2026 else f"{area}_{year}")


def shift_of(area="campus", year=2026):
    """(dx, dz) in meters to add to a position read from the photos to get the game position. align.py measures it."""
    path = folder(area, year) / f"align_{year}.json"
    return tuple(json.loads(path.read_text(encoding="utf-8"))["shift"]) if path.exists() else (0.0, 0.0)


class Photos:
    """The photos of one area and one year. Every position in and out is a game position: the shift is applied here."""

    def __init__(self, area="campus", year=2026):
        self.dir = folder(area, year)
        self.year = year
        self.px = 2048
        self.tiles = []
        step = 0.07464553541190416 * self.px   # fetch_city_aerial.STEP; the grid position is in every file name
        for path in sorted(self.dir.glob(f"r*_c*_{year}_*.jpg")):
            gx, gy = (int(v) for v in path.stem.split("_")[3:5])
            x, z = _axes((gx * step, gy * step, (gx + 1) * step, (gy + 1) * step), self.px)
            half = (x[1] - x[0]) / 2
            self.tiles.append({"path": path, "x": x, "z": z,
                               "box": (x[0] - half, z[0] - half, x[-1] + half, z[-1] + half)})
        self.shift = shift_of(area, year)
        self._open = None

    def to_pixel(self, x, z):
        """Game position -> (tile file name, column, row), pixel centers at whole numbers; None where no photo is."""
        x, z = x - self.shift[0], z - self.shift[1]
        for t in self.tiles:
            b = t["box"]
            if b[0] <= x < b[2] and b[1] <= z < b[3]:
                i = np.arange(self.px)
                return t["path"].name, float(np.interp(x, t["x"], i)), float(np.interp(z, t["z"], i))
        return None

    def to_world(self, name, col, row):
        """(tile file name, column, row) -> game position (x, z)."""
        t = next(t for t in self.tiles if t["path"].name == name)
        i = np.arange(self.px)
        return float(np.interp(col, i, t["x"])) + self.shift[0], float(np.interp(row, i, t["z"])) + self.shift[1]

    def _pixels(self, tile):
        if self._open is None or self._open[0] != tile["path"]:
            with Image.open(tile["path"]) as im:
                self._open = (tile["path"], np.asarray(im.convert("RGB")))
        return self._open[1]

    def crop(self, min_x, min_z, max_x, max_z, m_per_px, shift=None):
        """RGB uint8 picture of the box, north up, and a mask of the pixels a photo covers.

        `shift` replaces the measured one (align.py needs that). Each output pixel is the mean of the photo pixels in it
        when the output is coarser than the photo, else the nearest one.
        """
        shift = self.shift if shift is None else shift
        w = max(1, round((max_x - min_x) / m_per_px))
        h = max(1, round((max_z - min_z) / m_per_px))
        out = np.zeros((h, w, 3), np.uint8)
        have = np.zeros((h, w), bool)
        fine = max(1, int(round(m_per_px / 0.0594)))   # photo pixels per output pixel along one side
        for tile in self.tiles:
            bx0, bz0, bx1, bz1 = tile["box"]
            bx0, bx1, bz0, bz1 = bx0 + shift[0], bx1 + shift[0], bz0 + shift[1], bz1 + shift[1]
            c0 = max(0, math.floor((bx0 - min_x) / m_per_px))
            c1 = min(w, math.ceil((bx1 - min_x) / m_per_px))
            r0 = max(0, math.floor((bz0 - min_z) / m_per_px))
            r1 = min(h, math.ceil((bz1 - min_z) / m_per_px))
            if c0 >= c1 or r0 >= r1:
                continue
            img = self._pixels(tile)
            sub = (np.arange(fine) + 0.5) / fine
            xs = min_x + (np.arange(c0, c1)[:, None] + sub[None]).ravel() * m_per_px - shift[0]
            zs = min_z + (np.arange(r0, r1)[:, None] + sub[None]).ravel() * m_per_px - shift[1]
            ci = np.rint(np.interp(xs, tile["x"], np.arange(self.px))).astype(int)
            ri = np.rint(np.interp(zs, tile["z"], np.arange(self.px))).astype(int)
            # inside the tile's own box, half a pixel beyond the outer pixel centers, so neighbors leave no gap
            okc = (xs >= tile["box"][0]) & (xs <= tile["box"][2])
            okr = (zs >= tile["box"][1]) & (zs <= tile["box"][3])
            nr, nc = r1 - r0, c1 - c0
            total = np.zeros((nr, nc, 3), np.float32)
            count = np.zeros((nr, nc), np.float32)
            # one sub-row at a time: the whole supersampled block would be hundreds of MB for a wide crop
            for s in range(fine):
                rows = ri[s::fine]
                row_ok = okr[s::fine]
                block = img[rows][:, ci].astype(np.float32).reshape(nr, nc, fine, 3)
                ok = (row_ok[:, None, None] & okc.reshape(nc, fine)[None]).astype(np.float32)
                total += (block * ok[..., None]).sum(2)
                count += ok.sum(2)
            hit = count > 0
            old = have[r0:r1, c0:c1]
            put = hit & ~old
            part = out[r0:r1, c0:c1]
            part[put] = np.rint(total[put] / count[put][:, None]).astype(np.uint8)
            old |= put
        return out, have
