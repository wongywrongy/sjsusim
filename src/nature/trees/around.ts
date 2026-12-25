/**
 * What stands around a tree: walls its crown has to stay out of, and walks and paving people pass under.
 * Pure TypeScript, built from the data files (manifest.json, areas.json, paths.json).
 */
import type { AreaFeature, BuildingEntry, XZ } from '../../../shared/types';

/** Leaves reach a little past the crown radius (which leaves out the outermost 3 %). */
const FRINGE = 1.1;
const GAP = 0.15;
const CELL = 16;
/** Lowest leaf above walks and paving, and above lawns. Meters. */
export const CLEAR_WALK = 2.45;
export const CLEAR_LAWN = 1.7;
const LAWN = new Set(['grass', 'garden', 'planting', 'flowerbed', 'scrub', 'wood']);
const PAVED = new Set(['sidewalk', 'pedestrian', 'parking', 'plaza', 'road', 'footway', 'pitch']);

interface Ring {
  /** Corners: x, z, x, z ... */
  at: Float64Array;
  top: number;
}

class Grid<T> {
  private readonly cells = new Map<number, T[]>();
  add(x0: number, z0: number, x1: number, z1: number, item: T): void {
    for (let i = Math.floor(x0 / CELL); i <= Math.floor(x1 / CELL); i++) {
      for (let j = Math.floor(z0 / CELL); j <= Math.floor(z1 / CELL); j++) {
        const k = (i + 32768) * 65536 + j + 32768;
        const list = this.cells.get(k);
        if (list) list.push(item);
        else this.cells.set(k, [item]);
      }
    }
  }
  near(x: number, z: number, reach: number): Set<T> {
    const out = new Set<T>();
    for (let i = Math.floor((x - reach) / CELL); i <= Math.floor((x + reach) / CELL); i++) {
      for (let j = Math.floor((z - reach) / CELL); j <= Math.floor((z + reach) / CELL); j++) for (const t of this.cells.get((i + 32768) * 65536 + j + 32768) ?? []) out.add(t);
    }
    return out;
  }
}

function box(points: readonly XZ[]): [number, number, number, number] {
  let [x0, z0, x1, z1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [x, z] of points) {
    x0 = Math.min(x0, x);
    z0 = Math.min(z0, z);
    x1 = Math.max(x1, x);
    z1 = Math.max(z1, z);
  }
  return [x0, z0, x1, z1];
}

/** Distance from a point to the outline, negative inside. */
function toRing(at: Float64Array, x: number, z: number): number {
  let inside = false;
  let least = Infinity;
  for (let i = 0, j = at.length - 2; i < at.length; j = i, i += 2) {
    const ax = at[j]!;
    const az = at[j + 1]!;
    const bx = at[i]!;
    const bz = at[i + 1]!;
    if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) inside = !inside;
    const ex = bx - ax;
    const ez = bz - az;
    const t = Math.min(1, Math.max(0, ((x - ax) * ex + (z - az) * ez) / Math.max(1e-9, ex * ex + ez * ez)));
    least = Math.min(least, (x - ax - ex * t) ** 2 + (z - az - ez * t) ** 2);
  }
  return (inside ? -1 : 1) * Math.sqrt(least);
}

export interface Room {
  /** Where the middle of the crown goes, next to the trunk, and the radius that fits there. */
  lean: [number, number];
  radius: number;
}

/** Building outlines around a tree. */
export class Walls {
  private readonly grid = new Grid<Ring>();

  constructor(buildings: readonly Pick<BuildingEntry, 'footprint' | 'baseY' | 'height'>[]) {
    for (const b of buildings) {
      if (!(b.height > 0)) continue;
      for (const p of b.footprint ?? []) {
        if (!p.outer || p.outer.length < 3) continue;
        const ring: Ring = { at: Float64Array.from(p.outer.flat()), top: b.baseY + b.height };
        this.grid.add(...box(p.outer), ring);
        // a tree in a courtyard has the walls around it
        for (const h of p.holes ?? []) if (h.length >= 3) this.holes.set(ring, [...(this.holes.get(ring) ?? []), Float64Array.from(h.flat())]);
      }
    }
  }
  private readonly holes = new Map<Ring, Float64Array[]>();

  private clear(r: Ring, x: number, z: number): number {
    let d = toRing(r.at, x, z);
    if (d < 0) for (const h of this.holes.get(r) ?? []) d = Math.max(d, -toRing(h, x, z));
    return d;
  }

  /** Meters from a point to the nearest building higher than `above`, negative inside one. */
  distance(x: number, z: number, above: number, reach: number): number {
    let least = Infinity;
    for (const r of this.grid.near(x, z, reach)) if (r.top > above) least = Math.min(least, this.clear(r, x, z));
    return least;
  }

  /** The highest roof under this circle that is not higher than `below`, or -Infinity: a big tree hangs over a low roof. */
  roofUnder(x: number, z: number, radius: number, below: number): number {
    let top = -Infinity;
    for (const r of this.grid.near(x, z, radius)) if (r.top <= below && this.clear(r, x, z) < radius) top = Math.max(top, r.top);
    return top;
  }

  /** Lean the crown away from walls higher than `above`, by at most `far`, and narrow it only as much as is still needed. */
  room(x: number, z: number, radius: number, above: number, far: number): Room {
    const need = radius * FRINGE + GAP;
    let best = this.distance(x, z, above, need + far);
    if (best >= need) return { lean: [0, 0], radius };
    const rings = [...this.grid.near(x, z, need + far)].filter((r) => r.top > above);
    let cx = 0;
    let cz = 0;
    for (let step = 0.4; step > 0.04; step /= 2) {
      for (let moved = true; moved && best < need; ) {
        moved = false;
        let to: [number, number] | null = null;
        for (let k = 0; k < 16; k++) {
          const nx = cx + Math.cos((k * Math.PI) / 8) * step;
          const nz = cz + Math.sin((k * Math.PI) / 8) * step;
          if (Math.hypot(nx, nz) > far) continue;
          let d = Infinity;
          for (const r of rings) d = Math.min(d, this.clear(r, x + nx, z + nz));
          if (d > best + 0.02) {
            best = d;
            to = [nx, nz];
          }
        }
        if (to) {
          [cx, cz] = to;
          moved = true;
        }
      }
    }
    return { lean: [cx, cz], radius: Math.min(radius, Math.max(0, (best - GAP) / FRINGE)) };
  }
}

/** Do people walk under a crown here? */
export class Walks {
  private readonly lawns = new Grid<Float64Array>();
  private readonly paved = new Grid<Float64Array>();
  private readonly ways = new Grid<[number, number, number, number, number]>();

  constructor(areas: readonly AreaFeature[], paths: readonly { width: number; points: XZ[] }[]) {
    for (const a of areas) {
      const to = a.line ? null : LAWN.has(a.kind) ? this.lawns : PAVED.has(a.kind) ? this.paved : null;
      if (to && a.polygon.outer.length >= 3) to.add(...box(a.polygon.outer), Float64Array.from(a.polygon.outer.flat()));
    }
    for (const p of paths) {
      const h = Math.max(0.6, (p.width || 1.5) / 2);
      for (let i = 0; i + 1 < (p.points?.length ?? 0); i++) {
        const [a, b] = [p.points[i]!, p.points[i + 1]!];
        this.ways.add(Math.min(a[0], b[0]) - h, Math.min(a[1], b[1]) - h, Math.max(a[0], b[0]) + h, Math.max(a[1], b[1]) + h, [a[0], a[1], b[0], b[1], h]);
      }
    }
  }

  /** Clear height the crown needs: a lawn only counts if there is nothing else under it. */
  clearance(x: number, z: number, radius: number): number {
    for (let k = 0; k <= 12; k++) {
      const r = k === 0 ? 0 : k <= 4 ? radius * 0.5 : radius;
      const px = x + Math.cos((k * Math.PI) / 4) * r;
      const pz = z + Math.sin((k * Math.PI) / 4) * r;
      for (const w of this.ways.near(px, pz, 0.1)) {
        const [ax, az, bx, bz, h] = w;
        const [ex, ez] = [bx - ax, bz - az];
        const t = Math.min(1, Math.max(0, ((px - ax) * ex + (pz - az) * ez) / Math.max(1e-9, ex * ex + ez * ez)));
        if (Math.hypot(px - ax - ex * t, pz - az - ez * t) < h) return CLEAR_WALK;
      }
      for (const a of this.paved.near(px, pz, 0.1)) if (toRing(a, px, pz) < 0) return CLEAR_WALK;
      let lawn = false;
      for (const a of this.lawns.near(px, pz, 0.1)) lawn ||= toRing(a, px, pz) < 0;
      if (!lawn) return CLEAR_WALK;
    }
    return CLEAR_LAWN;
  }
}
