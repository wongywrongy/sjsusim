"""Last stage, here, no Blender: the light meshes of high/lod_*.npz as one file for the game.

    python blender/people/next/pack.py && node blender/people/next/pictures.mjs
Writes public/models/people/next/pieces.bin and pieces.json. Game axes: feet at the origin, +y up, +z the way they face, +x their left.
One vertex, 28 bytes: place 3 x int16 of 2.5 m and a spare, normal 4 x int8, uv 2 x uint16, bones 4 x uint8, weights 4 x uint8, blink 3 x int8 of
3 cm and a spare. All four versions of a piece use the same vertices.
"""
import json

from geom import *

OUT = os.path.join(ROOT, "public", "models", "people", "next")
UNIT, BLINK = 2.5, .03
# sheet, kind (0 skin, 1 cloth, 2 as painted, 3 hair, 4 lashes, 5 eye), color slot (0 none, 1 top, 2 bottom, 3 bag, 4 hair)
PIECES = dict(head=(0, 0, 0), hands=(0, 0, 0), eyes=(0, 5, 0), lashes=(0, 4, 0), hoodie=(1, 1, 1), hood=(1, 1, 1), jeans=(2, 1, 2), socks=(3, 2, 0), shoes=(3, 2, 0), bag=(3, 1, 3), hair=(3, 3, 4))
to = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)

blob, table = [], {}
at = 0


def add(a):
    global at
    b = a.tobytes()
    b += b"\0" * (-len(b) % 4)
    blob.append(b)
    at += len(b)
    return at - len(b)


for name, (sheet, kind, slot) in PIECES.items():
    d = dict(load("lod_" + name))
    if name == "head":          # the skull stays under the hair: in the sun its crown came through between the strands
        from hair import side_line
        d["v"] = d["v"] - d["n"] * (.009 * smooth(.006, .022, side_line(d["v"].astype(float))))[:, None]
    n = len(d["v"])
    r = np.zeros(n, np.dtype([("p", "<i2", 4), ("n", "i1", 4), ("uv", "<u2", 2), ("b", "u1", 4), ("w", "u1", 4), ("k", "i1", 4)]))
    v = to(d["v"].astype(float))
    assert np.abs(v).max() < UNIT
    r["p"][:, :3] = np.round(v / UNIT * 32767)
    r["n"][:, :3] = np.round(to(norm(d["n"].astype(float))) * 127)
    r["uv"] = np.round(np.clip(d["uv"], 0, 1) * 65535)
    w = d["w"].astype(float)
    b = np.argsort(-w, 1, kind="stable")[:, :4]
    w = np.take_along_axis(w, b, 1)
    w /= w.sum(1, keepdims=True)
    q = np.floor(w * 255)
    q[:, 0] += 255 - q.sum(1)
    r["b"], r["w"] = np.where(q > 0, b, 0), q
    r["k"][:, :3] = np.clip(np.round(to(d["blink"].astype(float)) / BLINK * 127), -127, 127)
    start = add(r)
    assert n < 65536
    lods = []
    for k in range(4):
        t = d[f"tri{k}"].astype("<u2")
        lods.append([add(t), int(t.size)])
    table[name] = dict(at=start, count=n, sheet=sheet, kind=kind, slot=slot, lods=lods)
joints = json.load(open(os.path.join(HIGH, "joints.json")))
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, "pieces.bin"), "wb").write(b"".join(blob))
json.dump(dict(unit=UNIT, blink=BLINK, stride=28, joints=joints, pieces=table), open(os.path.join(OUT, "pieces.json"), "w", encoding="utf-8"), separators=(",", ":"))
print("pieces", len(table), "bytes", at, "triangles", [sum(p["lods"][k][1] for p in table.values()) // 3 for k in range(4)])
