"""Read the geodata track's lidar rasters: data/derived/<name>.npy with a JSON sidecar.

    dsm_height  meters above the ground raster (first surface: roofs, trees)
    dsm_class   lidar class code of the sample
    ground      NAVD88 meters

All three share one node-registered 0.5 m grid in the world frame (+X east, -Z north): sample (ix, iz)
sits at x = minX + ix*cell, z = minZ + iz*cell, row 0 is the north edge. See pipeline/README.md.
Pure numpy, no bpy, so checks can run under system Python as well as inside Blender.
"""
import json
import os

import numpy as np

from . import paths


def available(name="dsm_height"):
    base = os.path.join(paths.DATA_DERIVED, name)
    return os.path.isfile(base + ".npy") and os.path.isfile(base + ".json")


class Raster:
    def __init__(self, name="dsm_height"):
        base = os.path.join(paths.DATA_DERIVED, name)
        with open(base + ".json", encoding="utf-8") as f:
            self.meta = json.load(f)
        self.a = np.load(base + ".npy", mmap_mode="r")
        m = self.meta
        self.cell = float(m["cell"])
        self.min_x = float(m["minX"])
        self.min_z = float(m["minZ"])
        if self.a.shape != (m["depth"], m["width"]):
            raise ValueError("%s: shape %s does not match its sidecar" % (name, self.a.shape))

    def index(self, x, z):
        ix = np.rint((np.asarray(x, dtype=np.float64) - self.min_x) / self.cell).astype(np.int64)
        iz = np.rint((np.asarray(z, dtype=np.float64) - self.min_z) / self.cell).astype(np.int64)
        return ix, iz

    def nearest(self, x, z):
        """Value of the nearest sample; NaN outside the raster."""
        ix, iz = self.index(x, z)
        ok = (ix >= 0) & (iz >= 0) & (ix < self.a.shape[1]) & (iz < self.a.shape[0])
        out = np.full(np.shape(ix), np.nan, dtype=np.float32)
        out[ok] = self.a[iz[ok], ix[ok]]
        return out

    def window(self, x0, z0, x1, z1):
        """(xs, zs, values) for the samples inside the box."""
        ix0, iz0 = self.index(min(x0, x1), min(z0, z1))
        ix1, iz1 = self.index(max(x0, x1), max(z0, z1))
        ix0, iz0 = max(int(ix0), 0), max(int(iz0), 0)
        ix1, iz1 = min(int(ix1), self.a.shape[1] - 1), min(int(iz1), self.a.shape[0] - 1)
        xs = self.min_x + np.arange(ix0, ix1 + 1) * self.cell
        zs = self.min_z + np.arange(iz0, iz1 + 1) * self.cell
        return xs, zs, np.array(self.a[iz0:iz1 + 1, ix0:ix1 + 1])


def sample_grid(frame, u0, u1, v0, v1, step=0.5, name="dsm_height"):
    """Sample a raster on a regular lattice in a building's grid frame (see footprint.Frame).

    Returns (us, vs, values[v, u]) using the nearest lidar sample for each lattice point.
    """
    r = Raster(name)
    us = np.arange(u0, u1 + 1e-9, step)
    vs = np.arange(v0, v1 + 1e-9, step)
    U, V = np.meshgrid(us, vs)
    X = U * frame.c - V * frame.s + frame.ax
    Z = -(U * frame.s + V * frame.c) + frame.az
    return us, vs, r.nearest(X, Z)
