"""Step 3 of a bake: turn the light at the sample points into the smallest picture that still shows it.

    python tools/bake/fit.py <work folder> [--lod1]

Reads charts.npz and light.npz.   Writes picture.png (R G B, see below), uv1.f32 (2 per corner of the whole model, NaN where
nothing was baked) and fit.json.

    R  what is missing once G has taken away the hidden sky: traced light / the light the game's shader would give, with
       three's multi-bounce curve undone for an average albedo. 1 on everything that stands free.
    G  sky seen / sky an open surface with this normal would see. 1 on open roofs and on open walls.
       Times what is near: corners, reveals, eaves and wall feet are drawn darker than they measure, on purpose.
    B  the building's own lamps and lit windows.

Every chart gets its own grid. The first and the last texel centers lie exactly on the chart's rim, so the filter never
reads a neighbor and no gutters are needed. A chart starts as one texel and gets more only where the light changes.
"""
import json
import os
import sys

import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.sparse.linalg import cg

BLOCKED, BOUNCE = 0.21, 0.20           # src/light: walls without sun, ground, relative to sky light on open level ground
ALBEDO = 0.35                          # for undoing computeMultiBounceOcclusion
R_MIN = 0.16
# Strength. 1 and 0 would be what a light meter reads, which hardly shows next to the sun; the look asks for more depth.
SKY = 1.25                             # power on the share of the sky
NEAR = 1.25                            # power on the share of the view that is free for the first two meters


def layers(ch, li, sky_power=SKY, near_power=NEAR, glass=None):
    """R, G, B and a weight per sample. Glass mirrors more than it takes in: its own bars must not leave smudges on it."""
    ny = ch["s_nrm"][:, 1].astype(float)
    sky, bounce = li["sky"].astype(float), li["bounce"].astype(float)
    open_ = (1 + ny) / 2
    # Not clipped yet: noise around 1 has to average out to 1, not below it.
    g = np.where(open_ > 0.04, np.minimum(sky / np.maximum(open_, 0.04), 1.3), 1.0)
    model = np.minimum(sky, open_) + BLOCKED * np.maximum(open_ - sky, 0) + BOUNCE * (1 - ny) / 2
    want = np.clip((sky + bounce) / np.maximum(model, 1e-3), 0, 1.3)
    if "near" in li.files:
        want *= np.clip(li["near"].astype(float) / 0.985, 0, 1) ** (near_power if glass is None else np.where(glass, 0, near_power))
    g = np.where(g < 1, np.maximum(g, 0) ** sky_power, g)
    x = np.linspace(0, 1, 2001)
    a, b, c = 2.0404 * ALBEDO - 0.3324, -4.7951 * ALBEDO + 0.6417, 2.7552 * ALBEDO + 0.6903
    r = np.where(want < 1, np.interp(want, np.maximum(x, ((x * a + b) * x + c) * x), x), want)
    r = np.maximum(r, R_MIN)
    lamps = np.clip(li["lamps"].astype(float), 0, 1)
    lamps[ch["s_lens"]] = 1.0
    w = ch["s_area"].astype(float)
    # Buried points say nothing about the surface next to them.
    good = np.clip(1.6 - 2.2 * li["back"].astype(float), 0, 1) * ~ch["s_under"]
    return np.stack([r, g, lamps], 1), w * good, w


def solve(n, chart, a, b, nu, nv, val, w):
    """Best grid values for every chart at once. Returns (first node per chart, node values, value at each sample)."""
    first = np.concatenate([[0], np.cumsum(nu * nv)])
    total = first[-1]
    U, V = nu[chart], nv[chart]
    x, y = a * (U - 1), b * (V - 1)
    ix, iy = np.minimum(x.astype(int), np.maximum(U - 2, 0)), np.minimum(y.astype(int), np.maximum(V - 2, 0))
    fx, fy = x - ix, y - iy
    ix1, iy1 = np.minimum(ix + 1, U - 1), np.minimum(iy + 1, V - 1)
    o = first[chart]
    col = np.stack([o + iy * U + ix, o + iy * U + ix1, o + iy1 * U + ix, o + iy1 * U + ix1], 1)
    wt = np.stack([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy], 1)
    A = csr_matrix((wt.ravel(), col.ravel(), np.arange(0, 4 * len(a) + 1, 4)), shape=(len(a), total))
    AtW = A.T.tocsr().multiply(w[None, :]).tocsr()
    N = (AtW @ A).tocsr()
    # Neighbors in a grid pull at each other a little: fills holes (windows cut out of a wall) and calms noise.
    owner = np.repeat(np.arange(n), nu * nv)
    k = np.arange(total) - first[owner]
    gx, gy = k % nu[owner], k // nu[owner]
    i = np.nonzero(gx < nu[owner] - 1)[0]
    j = np.nonzero(gy < nv[owner] - 1)[0]
    p, q = np.concatenate([i, j]), np.concatenate([i + 1, j + nu[owner[j]]])
    mean = np.bincount(chart, w, n) / (nu * nv)
    s = 0.03 * mean[owner[p]] + 1e-9
    L = csr_matrix((np.concatenate([s, s, -s, -s]), (np.concatenate([p, q, p, q]), np.concatenate([p, q, q, p]))), shape=(total, total))
    M = N + L + diags(np.full(total, 1e-9))
    base = np.stack([np.bincount(chart, w * val[:, c], n) for c in range(3)], 1) / np.maximum(np.bincount(chart, w, n), 1e-12)[:, None]
    jac = diags(1 / M.diagonal())
    out = np.empty((total, 3))
    for c in range(3):
        rhs = AtW @ (val[:, c] - base[chart, c])
        out[:, c] = cg(M, rhs, rtol=2e-4, maxiter=250, M=jac)[0] + base[owner, c]
    return first, np.clip(out, 0, 1), A @ np.clip(out, 0, 1)


def error(n, chart, res, w):
    """Per chart: the larger of the average miss and a third of what the worst patches miss."""
    e = np.sqrt((res ** 2 * [1.0, 1.0, 0.7]).sum(1))
    tot = np.maximum(np.bincount(chart, w, n), 1e-12)
    rms = np.sqrt(np.bincount(chart, w * e ** 2, n) / tot)
    far = (np.bincount(chart, w * e ** 4, n) / tot) ** 0.25
    return np.maximum(rms, 0.6 * far)


def choose(chart, a, b, size, val, w, finest, limit, noise):
    """Grid size per chart, grown one axis at a time until the light is reproduced to within `limit`."""
    n = len(size)
    top = np.maximum(np.ceil(size / finest).astype(int) + 1, 1)
    top[size < 0.35 * finest] = 1
    grid = np.ones((n, 2), int)
    live = np.arange(n)

    def grown(g, axis, ids):
        h = g.copy()
        h[:, axis] = np.minimum(np.where(g[:, axis] == 1, 2, (g[:, axis] - 1) * 2 + 1), top[ids, axis])
        return h

    order = np.argsort(chart, kind="stable")
    start = np.searchsorted(chart[order], np.arange(n + 1))
    for step in range(24):
        if not len(live):
            break
        take = np.concatenate([order[start[c]:start[c + 1]] for c in live]) if len(live) < n else order
        local = np.full(n, -1)
        local[live] = np.arange(len(live))
        c = local[chart[take]]
        args = (val[take], w[take])

        def miss(g):
            _, _, at = solve(len(live), c, a[take], b[take], g[:, 0], g[:, 1], *args)
            return error(len(live), c, at - args[0], args[1])
        now = miss(grid[live])
        bad = now > limit
        gu, gv = grown(grid[live], 0, live), grown(grid[live], 1, live)
        eu, ev = miss(gu), miss(gv)
        both = np.abs(eu - ev) < 0.12 * now
        pick_u, pick_v = bad & ((eu <= ev) | both), bad & ((ev <= eu) | both)
        new = grid[live].copy()
        new[pick_u, 0], new[pick_v, 1] = gu[pick_u, 0], gv[pick_v, 1]
        moved = (new != grid[live]).any(1)
        # An axis that is at its finest cannot help: try the other one before giving up.
        stuck = bad & ~moved
        new[stuck] = np.maximum(gu[stuck], gv[stuck])
        moved = (new != grid[live]).any(1)
        grid[live] = new
        print(f"[fit] round {step}: {len(live)} charts open, {int((grid[:, 0] * grid[:, 1]).sum())} texels")
        live = live[moved]
    return grid


def pack(w, h, width):
    """Rows of falling height. Returns x, y and the height used."""
    order = np.lexsort((-w, -h))
    x = np.zeros(len(w), int)
    y = np.zeros(len(w), int)
    cx = cy = row = 0
    for i in order:
        if cx + w[i] > width:
            cy += row
            cx = row = 0
        if row == 0:
            row = h[i]
        x[i], y[i] = cx, cy
        cx += w[i]
    return x, y, cy + row


def main():
    work = sys.argv[1]
    far = "--lod1" in sys.argv
    finest, limit = (1.0, 0.045) if far else (0.25, 0.028)
    for i, q in enumerate(sys.argv):
        if q == "--limit":
            limit = float(sys.argv[i + 1])
        if q == "--finest":
            finest = float(sys.argv[i + 1])
    ch, li = np.load(os.path.join(work, "charts.npz")), np.load(os.path.join(work, "light.npz"))
    pos = np.fromfile(os.path.join(work, "model/pos.f32"), np.float32).reshape(-1, 3, 3).astype(float)
    u, v, corner = ch["u"], ch["v"], ch["corner"]
    size = np.maximum(ch["size"], 1e-6)
    chart = ch["chart"][ch["s_tri"]]
    n = len(size)
    number = lambda name, d: float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else d
    with open(os.path.join(work, "model/model.json"), encoding="utf-8") as f:
        prims = json.load(f)["prims"]
    glass = np.zeros(int(ch["triangles"]), bool)
    for q in prims:
        glass[q["first"]:q["first"] + q["count"]] = "glass" in q["material"].lower()
    val, w, raw = layers(ch, li, number("--sky", SKY), number("--near", NEAR), glass[ch["ids"]][ch["s_tri"]])
    # A chart that is buried as a whole is never seen; it takes whatever it measured.
    dead = np.bincount(chart, w, n) < 0.02 * np.bincount(chart, raw, n)
    w = np.where(dead[chart], raw, w) + 1e-7 * raw
    P = ch["s_pos"].astype(float)
    a = np.clip(((P * u[chart]).sum(1) - corner[chart, 0]) / size[chart, 0], 0, 1)
    b = np.clip(((P * v[chart]).sum(1) - corner[chart, 1]) / size[chart, 1], 0, 1)

    noise = 0.5 / np.sqrt(float(li["samples"]))
    grid = choose(chart, a, b, size, val, w, finest, max(limit, 1.1 * noise), noise)
    grid[dead] = 1
    first, node, at = solve(n, chart, a, b, grid[:, 0], grid[:, 1], val, w)
    miss = np.sqrt(np.average((at - val) ** 2, axis=0, weights=w))

    # Turn every grid the wide way, then let equal ones share a place.
    image = np.rint(node * 255)
    coarse = np.rint(node * 64)
    turn = grid[:, 1] > grid[:, 0]
    W, H = np.where(turn, grid[:, 1], grid[:, 0]), np.where(turn, grid[:, 0], grid[:, 1])
    blocks, keys, home = [], {}, np.zeros(n, int)
    for c in range(n):
        s = slice(first[c], first[c + 1])
        shape = (grid[c, 1], grid[c, 0], 3)
        full = image[s].reshape(shape)
        rough = coarse[s].reshape(shape)
        if turn[c]:
            full, rough = full.transpose(1, 0, 2), rough.transpose(1, 0, 2)
        k = (full.shape, rough.astype(np.uint8).tobytes())
        if k not in keys:
            keys[k] = len(blocks)
            blocks.append(full)
        home[c] = keys[k]
    bw, bh = np.array([q.shape[1] for q in blocks]), np.array([q.shape[0] for q in blocks])
    texels = int((bw * bh).sum())
    width = max(int(np.ceil(np.sqrt(texels) / 64) * 64), int(-(-bw.max() // 4) * 4), 64)
    bx, by, used = pack(bw, bh, width)
    height = int(-(-used // 4) * 4)
    picture = np.zeros((height, width, 3), np.uint8)
    for q, x, y in zip(blocks, bx, by):
        picture[y:y + q.shape[0], x:x + q.shape[1]] = q

    ids, tri_chart = ch["ids"], ch["chart"]
    p = pos[ids]
    A = np.clip(((p * u[tri_chart][:, None]).sum(2) - corner[tri_chart][:, [0]]) / size[tri_chart][:, [0]], 0, 1)
    B = np.clip(((p * v[tri_chart][:, None]).sum(2) - corner[tri_chart][:, [1]]) / size[tri_chart][:, [1]], 0, 1)
    t = turn[tri_chart][:, None]
    X, Y = np.where(t, B, A), np.where(t, A, B)
    x = bx[home[tri_chart]][:, None] + 0.5 + X * (W[tri_chart][:, None] - 1)
    y = by[home[tri_chart]][:, None] + 0.5 + Y * (H[tri_chart][:, None] - 1)
    uv = np.full((int(ch["triangles"]), 3, 2), np.nan, np.float32)
    uv[ids] = np.stack([x / width, y / height], 2)
    uv.tofile(os.path.join(work, "uv1.f32"))

    import struct
    import zlib
    rows = b"".join(b"\0" + picture[i].tobytes() for i in range(height))
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    with open(os.path.join(work, "picture.png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))

    # Surfaces with nothing in the way have to come out untouched.
    clear = li["near"] > 0.98 if "near" in li.files else True
    free = clear & (li["sky"] / np.maximum((1 + ch["s_nrm"][:, 1]) / 2, 0.04) > 0.985) & (li["back"] < 0.02) & (ch["s_nrm"][:, 1] > -0.05)
    report = {"width": width, "height": height, "charts": int(n), "blocks": len(blocks), "texels": texels, "missRGB": [round(float(q), 4) for q in miss],
              "openRG": [round(float(np.average(at[free, k], weights=raw[free])), 4) for k in (0, 1)] if free.any() else None,
              "meanRGB": [round(float(q), 3) for q in np.average(val, axis=0, weights=w)], "darkest5": [round(float(q), 3) for q in np.percentile(val[w > raw * 0.5][:, :2], 5, axis=0)]}
    with open(os.path.join(work, "fit.json"), "w", encoding="utf-8") as f:
        json.dump(report, f)
    print("[fit]", json.dumps(report))


if __name__ == "__main__":
    main()
