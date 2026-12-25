/**
 * Which way does a building face? The manifest does not say, so this works it out from paths.json:
 * the front is the side toward the nearest street (or, with no street near, the nearest walk).
 *
 * Pure TypeScript, no three.js: usable in Node. Pass a hint to buildFacade as `frontDir`.
 */
import type { BuildingEntry, PathFeature, XZ } from '../../shared/types';

/** Smaller = more likely to be what a front door faces. Kinds not listed are ignored (indoor corridors, steps...). */
const KIND_WEIGHT: Readonly<Record<string, number>> = {
  primary: 1, secondary: 1, tertiary: 1, residential: 1, unclassified: 1, living_street: 1,
  primary_link: 1.3, secondary_link: 1.3, tertiary_link: 1.3,
  pedestrian: 1.9, service: 2.2, footway: 2.6, cycleway: 2.8, path: 3,
};

interface Segment {
  ax: number;
  az: number;
  bx: number;
  bz: number;
  weight: number;
}

const CELL = 48;

export interface StreetHintOptions {
  /** Ignore ways farther than this from the footprint, meters. Default 70. */
  reach?: number;
}

/** id -> unit vector on the ground from the building toward the street it faces. Buildings with nothing in reach get no entry. */
export function streetHints(entries: readonly BuildingEntry[], paths: readonly PathFeature[], opts: StreetHintOptions = {}): Map<string, XZ> {
  const reach = opts.reach ?? 70;
  const grid = new Map<string, Segment[]>();
  for (const p of paths) {
    let weight = KIND_WEIGHT[p.kind];
    if (weight === undefined || !Array.isArray(p.points)) continue;
    const tags = p.tags ?? {};
    if (tags.indoor || tags.tunnel === 'yes' || tags.tunnel === 'building_passage' || tags.level) continue;
    if (p.kind === 'footway' && tags.footway === 'sidewalk') weight = 1.25; // a sidewalk runs along its street
    if (p.kind === 'service' && (tags.service === 'alley' || tags.service === 'driveway' || tags.service === 'parking_aisle')) weight = 3.2;
    for (let i = 0; i + 1 < p.points.length; i++) {
      const a = p.points[i] as XZ;
      const b = p.points[i + 1] as XZ;
      const seg: Segment = { ax: a[0], az: a[1], bx: b[0], bz: b[1], weight };
      const x0 = Math.floor(Math.min(a[0], b[0]) / CELL);
      const x1 = Math.floor(Math.max(a[0], b[0]) / CELL);
      const z0 = Math.floor(Math.min(a[1], b[1]) / CELL);
      const z1 = Math.floor(Math.max(a[1], b[1]) / CELL);
      for (let gx = x0; gx <= x1; gx++) {
        for (let gz = z0; gz <= z1; gz++) {
          const key = `${gx},${gz}`;
          let cell = grid.get(key);
          if (!cell) grid.set(key, (cell = []));
          cell.push(seg);
        }
      }
    }
  }

  const out = new Map<string, XZ>();
  for (const e of entries) {
    // sample points: the outline's corners and edge midpoints
    const pts: XZ[] = [];
    let minX = Infinity;
    let maxX = -Infinity;
    let minZ = Infinity;
    let maxZ = -Infinity;
    for (const poly of e.footprint ?? []) {
      const ring = poly.outer ?? [];
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i] as XZ;
        const b = ring[(i + 1) % ring.length] as XZ;
        pts.push(a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]);
        minX = Math.min(minX, a[0]);
        maxX = Math.max(maxX, a[0]);
        minZ = Math.min(minZ, a[1]);
        maxZ = Math.max(maxZ, a[1]);
      }
    }
    if (pts.length === 0) continue;
    const seen = new Set<Segment>();
    let best = Infinity;
    let bestX = 0;
    let bestZ = 0;
    for (let gx = Math.floor((minX - reach) / CELL); gx <= Math.floor((maxX + reach) / CELL); gx++) {
      for (let gz = Math.floor((minZ - reach) / CELL); gz <= Math.floor((maxZ + reach) / CELL); gz++) {
        for (const s of grid.get(`${gx},${gz}`) ?? []) {
          if (seen.has(s)) continue;
          seen.add(s);
          const dx = s.bx - s.ax;
          const dz = s.bz - s.az;
          const l2 = dx * dx + dz * dz;
          for (const p of pts) {
            let t = l2 > 0 ? ((p[0] - s.ax) * dx + (p[1] - s.az) * dz) / l2 : 0;
            t = t < 0 ? 0 : t > 1 ? 1 : t;
            const qx = s.ax + dx * t;
            const qz = s.az + dz * t;
            const d = Math.hypot(p[0] - qx, p[1] - qz);
            if (d > reach) continue;
            const score = (d + 3) * s.weight;
            if (score < best) {
              best = score;
              // from that point of the outline straight to the way: the outward direction of the facing side
              bestX = qx - p[0];
              bestZ = qz - p[1];
              if (d < 0.5) {
                bestX = qx - e.anchor[0];
                bestZ = qz - e.anchor[2];
              }
            }
          }
        }
      }
    }
    const len = Math.hypot(bestX, bestZ);
    if (best < Infinity && len > 1e-6) out.set(e.id, [bestX / len, bestZ / len]);
  }
  return out;
}
