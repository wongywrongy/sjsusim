"""Moves the light meshes with the bones of high/bones.json (written by pose.mjs) and writes high/pose_<name>.npz for view.py."""
import json

from geom import *

P = json.load(open(os.path.join(HIGH, "bones.json")))
PIECES = "head hands eyes lashes hoodie hood jeans shoes socks bag hair".split()
to = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)       # Blender to game axes
back = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
turn = lambda q, v: v + 2 * np.cross(q[:3], np.cross(q[:3], v) + q[3] * v)
J = [j["name"] for j in json.loads(str(load("posed_student")["joints"]))]
for name, p in P.items():
    out = {}
    m = np.array(p["bones"]).reshape(-1, 8)
    yaw, pitch = np.radians(p["head"])
    for k in PIECES:
        d = load("lod_" + k)
        v, n, w = to(d["v"].astype(float)), to(d["n"].astype(float)), d["w"] / d["w"].sum(1, keepdims=True)
        a, b, h = np.zeros_like(v), np.zeros_like(v), np.zeros(len(v))
        for i in range(len(m)):
            s = w[:, i] > 0
            if s.any():
                a[s] += w[s, i, None] * (turn(m[i, :4], v[s]) + m[i, 4:7])
                b[s] += w[s, i, None] * turn(m[i, :4], n[s])
        h = w[:, J.index("head")] + .45 * w[:, J.index("neck_01")]
        c = np.array(p["joint"])
        for ax, ang in ((0, pitch), (1, yaw)):
            t = ang * h
            r = a - c
            i, j = ((1, 2) if ax == 0 else (2, 0))
            for x, o in ((r, a), (b, b)):
                xi, xj = x[:, i].copy(), x[:, j].copy()
                y = x.copy()
                y[:, i], y[:, j] = xi * np.cos(t) - xj * np.sin(t), xi * np.sin(t) + xj * np.cos(t)
                if o is a:
                    a = y + c
                else:
                    b = y
        out[k + "_v"], out[k + "_n"] = back(a).astype(np.float32), back(norm(b)).astype(np.float32)
    save("pose_" + name, **out)
print("poses", len(P))
