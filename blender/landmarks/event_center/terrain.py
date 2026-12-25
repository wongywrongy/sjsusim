"""The game's ground (public/data/terrain.json + .bin), so paving and stairs meet it."""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "..", "..", "public", "data"))


class Terrain:
    def __init__(self):
        with open(os.path.join(DATA, "terrain.json"), encoding="utf-8") as f:
            self.meta = m = json.load(f)
        self.w, self.d, self.cell = int(m["width"]), int(m["depth"]), float(m["cell"])
        self.x0, self.z0 = float(m["minX"]), float(m["minZ"])
        self.a = np.fromfile(os.path.join(DATA, "terrain.bin"), dtype="<f4")[: self.w * self.d].reshape(self.d, self.w)

    def at(self, x, z):
        """Height at a game position, bilinear."""
        fx, fz = (x - self.x0) / self.cell, (z - self.z0) / self.cell
        ix, iz = min(max(int(fx), 0), self.w - 2), min(max(int(fz), 0), self.d - 2)
        tx, tz = fx - ix, fz - iz
        a = self.a
        return float((a[iz, ix] * (1 - tx) + a[iz, ix + 1] * tx) * (1 - tz) + (a[iz + 1, ix] * (1 - tx) + a[iz + 1, ix + 1] * tx) * tz)
