"""The horizon: the Santa Clara Valley floor and the hills around it, from USGS 3DEP elevation.

A sparse triangle mesh of the real terrain between 1.7 and 39 km from Tower Hall. It is refined where a mistake would
show from campus: the error of a point is its height error divided by its distance, and points that no one on campus
can see count for little. Positions are true, so bearings and heights are right from anywhere on the map.

Earth curvature and normal refraction are baked into the heights: a point at distance d sits d^2 / (2 * 7433 km) lower.
Colour and slope come from two pictures in (bearing, log distance), the same way the horizon is seen.
"""
import heapq
import math

import numpy as np
from scipy import ndimage
from scipy.spatial import Delaunay

import bd_common as bd
from bd_common import coords

D0, D1 = 1700.0, 39000.0
LOG = math.log(D1 / D0)
R_EFF = 7_433_000.0          # 6371 km earth radius with a refraction coefficient of 1/7
EYES = (1.65, 45.0)          # standing, and the highest campus roofs

NA, ND = 1440, 420           # bearings (0.25 deg) and distances sampled while refining
MAP_W, MAP_H = 2048, 256

# Peaks people here know. Coordinates only say where to look; the summit itself is the highest elevation sample nearby.
PEAKS = [
    ("Mount Hamilton", 37.3416, -121.6426), ("Mount Umunhum", 37.1605, -121.8987), ("Loma Prieta", 37.1112, -121.8440),
    ("Mission Peak", 37.5124, -121.8805), ("Monument Peak", 37.4850, -121.8660), ("Black Mountain", 37.3188, -122.1480),
    ("Mount Bielawski", 37.2230, -122.0930),
]


def drop(d):
    return d * d / (2 * R_EFF)


def polar(az, d):
    """Compass bearing (radians) and distance -> local x, z."""
    return np.sin(az) * d, -np.cos(az) * d


def height_curved(dem, x, z):
    return dem.at(x, z) - drop(np.hypot(x, z))


def refine(dem, limit):
    az = np.arange(NA) * (2 * math.pi / NA)
    lv = (np.arange(ND) + 0.5) / ND * LOG
    d = D0 * np.exp(lv)
    ga, gl = np.meshgrid(az, lv, indexing="ij")
    gd = D0 * np.exp(gl)
    x, z = polar(ga, gd)
    y = height_curved(dem, x, z)

    seen = np.zeros_like(y, dtype=bool)
    roof = np.full_like(y, -np.inf)
    for eye in EYES:
        tan = (y - eye) / gd
        run = np.maximum.accumulate(tan, axis=1)
        seen |= tan >= run - 2e-4
        roof = np.maximum(roof, run * gd + eye) if eye == EYES[0] else roof
    seen = ndimage.binary_dilation(seen, iterations=2)
    # What would show: height error over distance, in radians.
    weight = np.where(seen, 1.0, 0.1) / gd

    # Seed: a coarse ring pattern, plus the crest of the horizon every 1.5 degrees.
    pts = set()
    for i in range(0, NA, 48):
        for j in range(0, ND, 60):
            pts.add((i, j))
        pts.add((i, ND - 1))
    crest = np.argmax((y - EYES[0]) / gd, axis=1)
    for i in range(0, NA, 6):
        pts.add((i, int(crest[i])))
    pts = sorted(pts)

    aa, ll = ga.ravel(), gl.ravel()
    history = []
    while True:
        p = np.array(pts)
        pa, pl = az[p[:, 0]], lv[p[:, 1]]
        n = len(p)
        # Bearings wrap round: triangulate three turns, keep the middle one.
        P = np.concatenate([np.stack([pa + k * 2 * math.pi, pl], 1) for k in (0, 1, -1)])
        lo, hi = -0.6, 2 * math.pi + 0.6
        pick = np.nonzero((P[:, 0] > lo) & (P[:, 0] < hi))[0]
        # Closing rows just outside the domain so every sample is inside some triangle.
        cap_a = np.arange(-0.7, 2 * math.pi + 0.71, 0.1)
        ends = [(0, -1e-3), (ND - 1, LOG + 1e-3)]
        cap = np.concatenate([np.stack([cap_a, np.full_like(cap_a, v)], 1) for _, v in ends])
        cap_idx = np.concatenate([np.round(cap_a / (2 * math.pi) * NA).astype(int) % NA for _ in ends])
        cap_j = np.concatenate([np.full(len(cap_a), j) for j, _ in ends])
        # Between closing rows nothing gets refined: take the lowest ground nearby so they never stick up over a ridge.
        span = np.arange(-24, 25)
        cap_y = np.array([y[(i + span) % NA, j].min() for i, j in zip(cap_idx, cap_j)])
        V = np.concatenate([P[pick], cap])
        Y = np.concatenate([np.tile(y[p[:, 0], p[:, 1]], 3)[pick], cap_y])
        tri = Delaunay(V)
        s = tri.find_simplex(np.stack([aa, ll], 1))
        T = tri.transform[s]
        b = np.einsum("ijk,ik->ij", T[:, :2], np.stack([aa, ll], 1) - T[:, 2])
        bary = np.concatenate([b, 1 - b.sum(1, keepdims=True)], 1)
        yi = (Y[tri.simplices[s]] * bary).sum(1).reshape(y.shape)
        err = np.abs(yi - y) * weight
        # A hidden point that would stick up over the horizon shows after all.
        poke = np.maximum(yi - roof, 0) / gd
        err = np.maximum(err, poke)
        history.append((n, float(err.max()), float(np.sqrt((err[seen] ** 2).mean()))))
        if n >= limit:
            break
        flat = err.ravel()
        order = np.lexsort((np.arange(len(flat)), -flat, s))
        first = np.ones(len(order), dtype=bool)
        first[1:] = s[order][1:] != s[order][:-1]
        cand = order[first]
        cand = cand[np.argsort(-flat[cand], kind="stable")]
        room = min(limit - n, max(40, n // 3))
        have = set(pts)
        added = 0
        for c in cand:
            q = (int(c // ND), int(c % ND))
            if q in have or flat[c] < 1.5e-4:
                continue
            have.add(q)
            added += 1
            if added >= room:
                break
        if not added:
            break
        pts = sorted(have)

    # Collect the middle turn, with real vertices only (caps become vertices of their own).
    src = np.concatenate([np.tile(np.arange(n), 3)[pick], n + np.arange(len(cap))])
    verts = [(az[i], d[j], y[i, j]) for i, j in pts]
    for (a, v), yy in zip(cap, cap_y):
        verts.append((float(a), D0 * math.exp(min(max(v, 0.0), LOG)), float(yy)))
    tris = []
    for t in tri.simplices:
        c = V[t, 0].mean()
        if 0 <= c < 2 * math.pi:
            tris.append([int(src[k]) for k in t])
    used = sorted({k for t in tris for k in t})
    remap = {k: m for m, k in enumerate(used)}
    out_v = []
    for k in used:
        a, dd, yy = verts[k]
        xx, zz = polar(a, dd)
        out_v.append((float(xx), float(yy), float(zz)))
    out_v = np.array(out_v)
    out_t = np.array([[remap[k] for k in t] for t in tris])
    e1 = out_v[out_t[:, 1]] - out_v[out_t[:, 0]]
    e2 = out_v[out_t[:, 2]] - out_v[out_t[:, 0]]
    down = (e1[:, 2] * e2[:, 0] - e1[:, 0] * e2[:, 2]) < 0
    out_t[down] = out_t[down][:, [0, 2, 1]]     # facing up
    return out_v, back_to_front(out_v, out_t), history


def back_to_front(v, t):
    """Triangles in painter's order from Tower Hall, so the hills can be drawn without a depth buffer.

    Two triangles that share an edge: the one on the far side of that edge is drawn first. Along any line of sight the
    mesh has no gaps, so settling every pair of neighbours settles everything.
    """
    p = v[:, [0, 2]]
    mid = p[t].mean(1)
    dist = np.hypot(mid[:, 0], mid[:, 1])
    sides = {}
    for k, tri in enumerate(t):
        for a in range(3):
            i, j = int(tri[a]), int(tri[(a + 1) % 3])
            sides.setdefault((min(i, j), max(i, j)), []).append(k)
    unlocks = [[] for _ in t]
    waits = [0] * len(t)
    for (i, j), pair in sorted(sides.items()):
        if len(pair) != 2:
            continue
        e = p[j] - p[i]
        eye = e[1] * p[i][0] - e[0] * p[i][1]                   # which side of the edge the eye (0, 0) is on
        first = e[0] * (mid[pair[0]][1] - p[i][1]) - e[1] * (mid[pair[0]][0] - p[i][0])
        near, far = pair if (first > 0) == (eye > 0) else pair[::-1]
        unlocks[far].append(near)
        waits[near] += 1
    ready = [(-dist[k], k) for k in range(len(t)) if waits[k] == 0]
    heapq.heapify(ready)
    order, done = [], [False] * len(t)
    while len(order) < len(t):
        if not ready:                                           # a ring of triangles that hide each other: cut it
            k = max((k for k in range(len(t)) if not done[k]), key=lambda k: (dist[k], k))
            ready = [(-dist[k], k)]
        _, k = heapq.heappop(ready)
        if done[k]:
            continue
        done[k] = True
        order.append(k)
        for n in unlocks[k]:
            waits[n] -= 1
            if waits[n] == 0 and not done[n]:
                heapq.heappush(ready, (-dist[n], n))
    return t[np.array(order)]


def pictures(dem, tiles):
    """Colour (sRGB) and slope (x and z of the unit normal) in bearing by log distance."""
    az = (np.arange(MAP_W) + 0.5) / MAP_W * 2 * math.pi
    dist = D0 * np.exp((np.arange(MAP_H) + 0.5) / MAP_H * LOG)
    ga, gd = np.meshgrid(az, dist)
    x, z = polar(ga, gd)
    acc = np.zeros(x.shape + (3,))
    for da, dl in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
        sx, sz = polar(ga + da * 2 * math.pi / MAP_W, gd * math.exp(dl * LOG / MAP_H))
        acc += tiles.sample(sx, sz)
    s = acc / 4
    lin = bd.srgb_to_linear(s)
    black = s.sum(-1) < 0.03  # no picture out at sea
    lin[black] = (0.05, 0.07, 0.09)
    a = np.clip((lin * np.array([1.05, 0.96, 1.0]) - 0.01) * 0.62, 0.012, 0.5)
    lum = a.mean(-1, keepdims=True)
    a = np.clip(lum + (a - lum) * 1.25, 0.01, 0.5)
    a *= np.array([0.907, 0.913, 0.98])     # measured: makes the valley match the city's ground map where they meet
    # Late summer, like the default date of the light: open grass on the hills is gold, woods stay dark green.
    hill = np.clip((dem.at(x, z) - 90) / 160, 0, 1)[..., None]
    grass = np.clip((lum - 0.045) / 0.05, 0, 1) * hill * 0.55
    a = a * (1 - grass) + lum * np.array([1.20, 1.04, 0.62]) * grass
    color = np.round(bd.linear_to_srgb(a) * 255).astype(np.uint8)
    e = np.maximum(60.0, gd * 0.004)
    gx = (dem.at(x + e, z) - dem.at(x - e, z)) / (2 * e)
    gz = (dem.at(x, z + e) - dem.at(x, z - e)) / (2 * e)
    n = np.stack([-gx, np.ones_like(gx), -gz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    slope = np.round((np.stack([n[..., 0], n[..., 2]], -1) * 0.5 + 0.5) * 255).astype(np.uint8)
    return color, slope


def check_peaks(dem, verts, tris, report):
    """Bearing and elevation angle of known summits: from the elevation data, and as the built mesh shows them."""
    eye = EYES[0]
    rows = []
    v = verts
    for name, lat, lon in PEAKS:
        px, pz = coords.to_local(lat, lon)
        g = np.arange(-450, 451, 25.0)
        gx, gz = np.meshgrid(px + g, pz + g)
        h = dem.at(gx, gz)
        k = np.unravel_index(int(np.argmax(h)), h.shape)
        sx, sz = float(gx[k]), float(gz[k])
        d = math.hypot(sx, sz)
        top = float(h[k])
        want = math.degrees(math.atan2(top - drop(d) - eye, d))
        brg = math.degrees(math.atan2(sx, -sz)) % 360
        # Skyline of the mesh along that bearing: cut every triangle with the vertical plane through the eye.
        got = skyline(v, tris, math.radians(brg), eye)
        near = [skyline(v, tris, math.radians(brg + da), eye) for da in np.arange(-0.5, 0.51, 0.1)]
        rows.append({"name": name, "bearingDeg": coords.r(brg, 1), "distanceKm": coords.r(d / 1000, 1), "elevationM": coords.r(top + coords.Y0, 0),
                     "x": coords.r(sx, 0), "y": coords.r(top - drop(d), 0), "z": coords.r(sz, 0),
                     "angleDeg": coords.r(want, 2), "meshAngleDeg": coords.r(math.degrees(math.atan(got)), 2),
                     "meshMaxNearbyDeg": coords.r(math.degrees(math.atan(max(near))), 2)})
    report["peaks"] = rows
    return rows


def skyline(v, tris, brg, eye):
    """Highest tan(elevation) of the mesh along one bearing."""
    dx, dz = math.sin(brg), -math.cos(brg)
    side = v[:, 0] * dz - v[:, 2] * dx      # signed distance from the plane
    along = v[:, 0] * dx + v[:, 2] * dz
    best = -1.0
    for a, b in ((0, 1), (1, 2), (2, 0)):
        i, j = tris[:, a], tris[:, b]
        cross = (side[i] * side[j]) <= 0
        i, j = i[cross], j[cross]
        den = side[i] - side[j]
        t = np.where(np.abs(den) > 1e-9, side[i] / np.where(np.abs(den) > 1e-9, den, 1), 0.0)
        s = along[i] + (along[j] - along[i]) * t
        h = v[i, 1] + (v[j, 1] - v[i, 1]) * t
        ok = s > 100
        if ok.any():
            best = max(best, float(((h[ok] - eye) / s[ok]).max()))
    return best
