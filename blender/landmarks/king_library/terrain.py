"""The ground as the game draws it (public/data/terrain.bin), bilinear, in the building's (u, v) grid. No bpy."""
import json
import os

import numpy as np

from lib import paths


class Terrain:
    def __init__(self, frame):
        base = os.path.join(paths.PUBLIC, "data")
        with open(os.path.join(base, "terrain.json"), encoding="utf-8") as f:
            m = json.load(f)
        self.h = np.fromfile(os.path.join(base, "terrain.bin"), dtype="<f4").reshape(m["depth"], m["width"])
        self.x0, self.z0, self.cell = m["minX"], m["minZ"], m["cell"]
        self.frame = frame

    def at(self, x, z):
        """Height at a world position. Cells are split along the same diagonal question the game leaves open, so take
        the bilinear value: it differs from either split by millimeters here."""
        fx, fz = (x - self.x0) / self.cell, (z - self.z0) / self.cell
        i, j = int(np.floor(fx)), int(np.floor(fz))
        a, b = fx - i, fz - j
        h = self.h
        return float((h[j, i] * (1 - a) + h[j, i + 1] * a) * (1 - b) + (h[j + 1, i] * (1 - a) + h[j + 1, i + 1] * a) * b)

    def uv(self, u, v):
        return self.at(*self.frame.grid_to_game(u, v))
