"""Writes a tree as a plain GLB with small integer attributes; pack.mjs compresses it afterwards.

Axes change here, once: Blender (x, y, z up) to game (x, y up, -z north). Positions and pivots are int16 where the full
range means 32 m, for every tree, so the shader needs no per-model scale.
"""
import json
import struct
from pathlib import Path

import numpy as np

SPAN = 32.0
BARK_UV = 32.0  # bark repeats many times along a trunk; leaf uv stays inside 0..1


def game(v):
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)


def s16(v):
    return np.clip(np.round(v / SPAN * 32767), -32767, 32767).astype("<i2")


def u8(v):
    return np.clip(np.round(v * 255), 0, 255).astype("u1")


def order_triangles(a):
    """Bark first, then leaves in shells from the outside in: outer leaves hide inner ones, which the GPU can then skip.
    Inside a shell, neighbours in space are neighbours in the file, which makes it a quarter smaller."""
    T, piece = a["tri"], a["patch"]
    n = piece.max() + 1
    count = np.maximum(np.bincount(piece, minlength=n), 1)
    c = a["pos"][T].mean(1)
    center = np.stack([np.bincount(piece, c[:, k], n) / count for k in range(3)], 1)
    leaf = np.bincount(piece, a["data"][T[:, 0], 0] > 0.5, n) / count > 0.5
    mid = center[leaf].mean(0) if leaf.any() else center.mean(0)
    far = np.linalg.norm((center - mid) * [1, 1, 0.8], axis=1)
    rank = np.empty(n)
    rank[np.argsort(-far, kind="stable")] = np.arange(n) / n
    shell = np.where(leaf, 1 + np.floor(rank * 5), 0)
    q = np.clip((center + SPAN) / (2 * SPAN) * 1023, 0, 1023).astype(np.int64)
    curve = np.zeros(n, np.int64)
    for bit in range(9, -1, -1):
        for k in range(3):
            curve = curve << 1 | (q[:, k] >> bit & 1)
    order = np.empty(n)
    order[np.lexsort((curve, shell))] = np.arange(n)
    return T[np.argsort(order[piece], kind="stable")]


def write(path, meshes, name):
    """meshes: list of (name, arrays)."""
    blob = bytearray()
    views, accessors, nodes, out = [], [], [], []

    def put(arr, target, comp, kind, normalized=False, bounds=False):
        while len(blob) % 4:
            blob.append(0)
        raw = arr.tobytes()
        stride = arr.dtype.itemsize * (arr.shape[1] if arr.ndim > 1 else 1)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": target}
        if target == 34962:
            v["byteStride"] = stride
        views.append(v)
        blob.extend(raw)
        a = {"bufferView": len(views) - 1, "componentType": comp, "count": len(arr), "type": kind}
        if normalized:
            a["normalized"] = True
        if bounds:
            a["min"], a["max"] = [int(x) for x in arr[:, :3].min(0)], [int(x) for x in arr[:, :3].max(0)]
        accessors.append(a)
        return len(accessors) - 1

    def pad(v, dtype):  # vec3 rows padded to 4 values keep the stride a multiple of 4
        return np.hstack([v, np.zeros((len(v), 1), dtype)]).astype(dtype)

    for mname, a in meshes:
        tri = order_triangles(a)
        # drop vertices nothing uses, renumber in order of use
        used, first = np.unique(tri.ravel(), return_index=True)
        order = used[np.argsort(first, kind="stable")]
        new = np.full(len(a["pos"]), -1)
        new[order] = np.arange(len(order))
        tri = new[tri]
        assert len(order) < 65536, f"{name}: too many vertices"
        g = {k: a[k][order] for k in ("pos", "nrm", "uv", "pivot", "data", "vis")}
        leaf = g["data"][:, :1] > 0.5
        uv = np.where(leaf, g["uv"], g["uv"] / BARK_UV)
        vis = np.hstack([game(g["vis"][:, :3]) * 0.5 + 0.5, g["vis"][:, 3:]])
        attrs = {
            "POSITION": put(pad(s16(game(g["pos"])), "<i2"), 34962, 5122, "VEC3", True, True),
            "NORMAL": put(pad(np.clip(np.round(game(g["nrm"]) * 127), -127, 127).astype("i1"), "i1"), 34962, 5120, "VEC3", True),
            "TEXCOORD_0": put(np.clip(np.round(uv * 65535), 0, 65535).astype("<u2"), 34962, 5123, "VEC2", True),
            "COLOR_0": put(u8(np.clip(vis, 0, 1)), 34962, 5121, "VEC4", True),
            "_DATA": put(u8(np.clip(g["data"], 0, 1)), 34962, 5121, "VEC4", True),
            "_PIVOT": put(pad(s16(game(g["pivot"])), "<i2"), 34962, 5122, "VEC3", True),
        }
        idx = put(tri.astype("<u2").reshape(-1), 34963, 5123, "SCALAR")
        out.append({"name": mname, "primitives": [{"attributes": attrs, "indices": idx, "material": 0}]})
        nodes.append({"name": mname, "mesh": len(out) - 1, "scale": [SPAN] * 3})
    doc = {
        "asset": {"version": "2.0", "generator": "sjsu-campus tree builder"},
        "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
        "scene": 0, "scenes": [{"name": name, "nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": out,
        "materials": [{"name": "tree", "doubleSided": True, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.8}}],
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()
    js += b" " * (-len(js) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
