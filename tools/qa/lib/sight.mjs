// What a camera should see, worked out from the shipped data alone: a 2.5D ray cast over building volumes and terrain.
// Used to place the fixed viewpoints and to know which building a pixel belongs to.
import { bearing, norm180 } from './world.mjs';

export const FOV_V = 65; // the camera in src/app/start.ts
const DEG = Math.PI / 180;

/** All walls with world heights, from the same volumes the game extrudes. */
export function wallList(data) {
  const walls = [];
  for (const e of data.manifest.buildings) {
    for (const v of data.extrude.entryVolumes(e)) {
      for (const ring of [v.polygon.outer, ...(v.polygon.holes ?? [])]) {
        for (let i = 0; i < ring.length; i++) {
          const a = ring[i];
          const b = ring[(i + 1) % ring.length];
          walls.push({ id: e.id, ax: a[0], az: a[1], bx: b[0], bz: b[1], y0: v.y0, y1: v.y1 });
        }
      }
    }
  }
  return walls;
}

/** Wall crossings along one compass direction, nearest first: [{ id, d, y0, y1 }]. */
export function castWalls(walls, x, z, yaw, maxDist = 1200) {
  const dx = Math.sin(yaw * DEG);
  const dz = -Math.cos(yaw * DEG);
  const hits = [];
  for (const w of walls) {
    const ex = w.bx - w.ax;
    const ez = w.bz - w.az;
    const den = dx * ez - dz * ex;
    if (Math.abs(den) < 1e-12) continue;
    const t = ((w.ax - x) * ez - (w.az - z) * ex) / den;
    if (t <= 0.01 || t > maxDist) continue;
    const u = ((w.ax - x) * dz - (w.az - z) * dx) / den;
    if (u >= 0 && u <= 1) hits.push({ id: w.id, d: t, y0: w.y0, y1: w.y1 });
  }
  return hits.sort((a, b) => a.d - b.d);
}

/**
 * Share of the picture each building fills, and how much of the subject others hide.
 * Trees, fences and props are not in it: it works from building volumes.
 */
export function viewShares(data, walls, view, subject, { aspect = 16 / 9, columns = 240 } = {}) {
  const [x, z] = [view.pos[0], view.pos.at(-1)];
  const eye = data.world.groundAt(x, z) + 1.65;
  const [yaw, pitch] = view.look;
  const tanV = Math.tan((FOV_V / 2) * DEG);
  const tanH = tanV * aspect;
  const shares = new Map();
  let subjectAlone = 0;
  let subjectSeen = 0;
  const rowOf = (elev, off) => {
    // Elevation angle to picture height (-1 bottom .. 1 top) for a camera pitched by `pitch`; `off` is the azimuth offset.
    const c = Math.cos(elev * DEG);
    const fwd = c * Math.cos(off * DEG);
    const up = Math.sin(elev * DEG);
    const cp = Math.cos(pitch * DEG);
    const sp = Math.sin(pitch * DEG);
    const depth = fwd * cp + up * sp;
    return depth > 1e-3 ? Math.max(-1, Math.min(1, (up * cp - fwd * sp) / depth / tanV)) : up > 0 ? 1 : -1;
  };
  for (let i = 0; i < columns; i++) {
    const off = Math.atan(((i + 0.5) / columns * 2 - 1) * tanH * Math.cos(pitch * DEG)) / DEG;
    let horizon = -90; // highest elevation covered so far
    let first = null;
    const alone = { lo: 1, hi: -1 };
    for (const h of castWalls(walls, x, z, yaw + off)) {
      const top = Math.atan2(h.y1 - eye, h.d) / DEG;
      const bottom = Math.atan2(h.y0 - eye, h.d) / DEG;
      if (h.id === subject) {
        alone.lo = Math.min(alone.lo, rowOf(bottom, off));
        alone.hi = Math.max(alone.hi, rowOf(top, off));
      }
      if (top > horizon) {
        const seen = (rowOf(top, off) - rowOf(Math.max(horizon, bottom), off)) / 2 / columns;
        if (seen > 0) shares.set(h.id, (shares.get(h.id) ?? 0) + seen);
        if (h.id === subject) subjectSeen += Math.max(0, seen);
        horizon = top;
      }
      first ??= h;
    }
    if (alone.hi > alone.lo) subjectAlone += (alone.hi - alone.lo) / 2 / columns;
  }
  return { shares, subjectShare: subjectSeen, hidden: subjectAlone > 0 ? Math.max(0, 1 - subjectSeen / subjectAlone) : 1 };
}

/** Distance along the ray to the first building volume that blocks a straight line between two points in space, or null. */
export function blockedBy(walls, from, to, ignoreId = null) {
  const d = Math.hypot(to[0] - from[0], to[2] - from[2]);
  for (const h of castWalls(walls, from[0], from[2], bearing(to[0] - from[0], to[2] - from[2]), d - 0.05)) {
    if (h.id === ignoreId) continue;
    const y = from[1] + ((to[1] - from[1]) * h.d) / d;
    if (y > h.y0 && y < h.y1) return h;
  }
  return null;
}

export const offAxis = (yaw, x, z, tx, tz) => norm180(bearing(tx - x, tz - z) - yaw);
