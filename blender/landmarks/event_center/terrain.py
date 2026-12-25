"""The game's ground (public/data/terrain.json + .bin), so paving and stairs meet it.

The game does not draw the terrain itself: src/nature/ground drapes its lawns and walks over a copy blurred by about 3.5 m
(DEFAULT_SMOOTH in build.ts) and follows that copy within a few centimetres. Paving that must cover it is laid over the same copy.
"""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "..", "..", "public", "data"))


class Terrain:
    def __init__(self, blur=0.0):
        with open(os.path.join(DATA, "terrain.json"), encoding="utf-8") as f:
            self.meta = m = json.load(f)
        self.w, self.d, self.cell = int(m["width"]), int(m["depth"]), float(m["cell"])
        self.x0, self.z0 = float(m["minX"]), float(m["minZ"])
        self.a = np.fromfile(os.path.join(DATA, "terrain.bin"), dtype="<f4")[: self.w * self.d].reshape(self.d, self.w)
        r = round((math.sqrt(4 * (blur / self.cell) ** 2 + 1) - 1) / 2)
        if r > 0:                                                  # three box passes, as in Terrain.smoothed (src/nature/terrain.ts)
            a = self.a.astype(np.float64)
            for axis in (1, 0) * 3:
                p = np.pad(a, [(r, r) if k == axis else (0, 0) for k in (0, 1)], mode="edge")
                c = np.insert(np.cumsum(p, axis), 0, 0.0, axis)
                n = c.shape[axis]
                a = (np.take(c, range(2 * r + 1, n), axis) - np.take(c, range(0, n - 2 * r - 1), axis)) / (2 * r + 1)
            self.a = a

    def at(self, x, z):
        """Height at a game position, bilinear."""
        fx, fz = (x - self.x0) / self.cell, (z - self.z0) / self.cell
        ix, iz = min(max(int(fx), 0), self.w - 2), min(max(int(fz), 0), self.d - 2)
        tx, tz = fx - ix, fz - iz
        a = self.a
        return float((a[iz, ix] * (1 - tx) + a[iz, ix + 1] * tx) * (1 - tz) + (a[iz + 1, ix] * (1 - tx) + a[iz + 1, ix + 1] * tx) * tz)
