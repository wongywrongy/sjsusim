"""Where the lidar flight of 2020 (USGS, public domain) saw something 0.2 to 3 m high: shrubs, hedges, but also cars,
railings and palm fronds, which place.py takes out. Writes low_growth.png next to this file; run once, the result is kept.

    .venv/Scripts/python blender/nature/plants/place/evidence.py

One pixel per half meter from (-240, -520): red = share of the pulses that stopped there, green = height in cm / 1.2.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "shared")]
import laspy  # noqa: E402
from lidar import common, ingest  # noqa: E402

X0, Z0, X1, Z1, C = -240, -520, 600, 440, 0.5
W, H = int((X1 - X0) / C), int((Z1 - Z0) / C)


def main():
    info = json.loads((common.DERIVED / "ground.json").read_text(encoding="utf-8"))
    shift = info["shiftApplied"]
    ground = np.load(common.DERIVED / "ground.npy", mmap_mode="r")
    low, bare, top = np.zeros(W * H), np.zeros(W * H), np.zeros(W * H)
    for tile in ingest.tile_paths():
        with laspy.open(str(tile)) as rd:
            crs = ingest.header_crs(rd.header, tile.name)
            to_local = ingest.LocalPoly(crs["horizontal"], rd.header.mins, rd.header.maxs)
            for pts in rd.chunk_iterator(ingest.CHUNK):
                cl = np.asarray(pts.classification)
                k = (cl >= 1) & (cl <= 5)
                x, z = to_local(np.asarray(pts.x)[k], np.asarray(pts.y)[k])
                x, z, y, cl = x + shift["dx"], z + shift["dz"], np.asarray(pts.z)[k] * crs["verticalUnitMeters"], cl[k]
                ok = (x >= X0) & (x < X1) & (z >= Z0) & (z < Z1)
                x, z, y, cl = x[ok], z[ok], y[ok], cl[ok]
                if not len(x):
                    continue
                i = np.clip(np.rint((z - info["minZ"]) / info["cell"]).astype(int), 0, ground.shape[0] - 1)
                j = np.clip(np.rint((x - info["minX"]) / info["cell"]).astype(int), 0, ground.shape[1] - 1)
                h = y - np.asarray(ground)[i, j]
                c = ((z - Z0) / C).astype(int) * W + ((x - X0) / C).astype(int)
                up = (cl != 2) & (h > 0.2) & (h < 3)
                low += np.bincount(c[up], minlength=W * H)
                bare += np.bincount(c[(cl == 2) | (np.abs(h) <= 0.2)], minlength=W * H)
                np.maximum.at(top, c[up], h[up])
    share = np.where(low >= 2, low / np.maximum(low + bare, 1), 0)
    img = np.zeros((H, W, 3), np.uint8)
    img[..., 0] = np.round(share * 255).reshape(H, W)
    img[..., 1] = np.round(np.where(share > 0, top, 0) * 100 / 1.2).clip(0, 255).reshape(H, W)
    Image.fromarray(img).save(Path(__file__).with_name("low_growth.png"), optimize=True)
    print("[plants] low growth in", int((share > 0.35).sum()), "cells")


main()
