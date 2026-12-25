"""How much light reaches each leaf through the rest of the crown, from any direction.

The leaves are poured into a grid; rays are marched through it (Beer's law: light fades with the leaf area it crosses).
The result per vertex is a constant plus a direction (first-order spherical harmonics), four numbers that give the sun
visibility at any hour. No sun position is baked in.
"""
import numpy as np

from .core import sphere_dirs


class Leafiness:
    """Leaf area per cubic meter on a grid."""

    def __init__(self, points, area, cell=0.28):
        self.cell = cell
        self.lo = points.min(0) - 3 * cell
        self.shape = (np.ceil((points.max(0) - self.lo) / cell).astype(int) + 4)
        g = np.zeros(self.shape)
        q = (points - self.lo) / cell - 0.5
        i = np.floor(q).astype(int)
        f = q - i
        for c in range(8):
            o = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
            w = np.prod(np.where(o == 1, f, 1 - f), 1) * area
            j = i + o
            np.add.at(g, (j[:, 0], j[:, 1], j[:, 2]), w)
        for ax in range(3):  # a light blur hides the grid
            g = 0.5 * g + 0.25 * (np.roll(g, 1, ax) + np.roll(g, -1, ax))
        self.grid = g / cell**3

    def at(self, p):
        i = np.floor((p - self.lo) / self.cell).astype(int)
        ok = np.all((i >= 0) & (i < self.shape), -1)
        i = np.clip(i, 0, self.shape - 1)
        return self.grid[i[..., 0], i[..., 1], i[..., 2]] * ok

    def visibility(self, p, dirs=96, extinction=0.5, skip=0.22):
        """(n, 4): direction part xyz and average, so light from unit direction l is about avg + xyz . l."""
        w = sphere_dirs(dirs)
        reach = np.linalg.norm(self.shape * self.cell)
        h = self.cell * 1.1
        steps = int(reach / h)
        out = np.zeros((len(p), 4))
        for a in range(0, len(p), 4000):
            q = p[a:a + 4000]
            depth = np.zeros((len(q), dirs))
            for s in range(steps):
                r = skip + (s + 0.5) * h
                x = q[:, None] + w[None] * r
                if np.all((x < self.lo) | (x > self.lo + self.shape * self.cell), axis=-1).all():
                    break
                depth += self.at(x) * h
            t = np.exp(-extinction * depth)
            out[a:a + 4000, :3] = 3 * (t[..., None] * w[None]).mean(1)
            out[a:a + 4000, 3] = t.mean(1)
        return out

    def visibility_at(self, p, dirs=96, spacing=0.42):
        """visibility() on a lattice around the points, then interpolated: much faster, and the light stays soft."""
        q = (p - self.lo) / spacing
        i = np.floor(q).astype(np.int64)
        f = q - i
        corner = np.array([[c & 1, c >> 1 & 1, c >> 2 & 1] for c in range(8)])
        keys = (i[:, None] + corner[None]).reshape(-1, 3)
        code = keys[:, 0] * 4_000_000 + keys[:, 1] * 2_000 + keys[:, 2]
        _, first, back = np.unique(code, return_index=True, return_inverse=True)
        nodes = self.visibility(self.lo + keys[first] * spacing, dirs, skip=0.12)
        w = np.prod(np.where(corner[None] == 1, f[:, None], 1 - f[:, None]), -1)
        return np.einsum("nc,nck->nk", w, nodes[back.reshape(-1, 8)])


def from_cards(cards, info):
    """Spread every card's leaf area over nine points of the card."""
    x0, x1, y0, y1 = cards.extent(info)
    s, d = cards.side(), cards.dir
    pts, area = [], cards.area(info) / 9
    for i in (0.17, 0.5, 0.83):
        for j in (0.17, 0.5, 0.83):
            pts.append(cards.foot + s * (x0 + (x1 - x0) * i)[:, None] + d * (y0 + (y1 - y0) * j)[:, None])
    return Leafiness(np.concatenate(pts), np.tile(area, 9))
