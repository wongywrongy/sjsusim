/**
 * Where you can stand inside a building. Pure: no three.js.
 *
 * A stack of flat or sloped outlines. A question is always "at (x, z), what is the highest floor not above this
 * height?", so rooms above each other, bridges and folded stairs need nothing special.
 */
import type { XZ } from '../../shared/types';
import type { SurfaceData } from './types';
import type { Frame } from './frame';

export interface Floor {
  id: string;
  ring: XZ[];
  holes: XZ[][];
  /** Height = h0 + (x - x0) * gx + (z - z0) * gz, kept between lo and hi. */
  x0: number;
  z0: number;
  h0: number;
  gx: number;
  gz: number;
  lo: number;
  hi: number;
  /** Height of one step, 0 for level floors and ramps. */
  riser: number;
  feel: string;
}

const CELL = 4;
const key = (ix: number, iz: number) => (ix + 32768) * 65536 + (iz + 32768);

function inRing(ring: XZ[], x: number, z: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i]!;
    const b = ring[j]!;
    if (a[1] > z !== b[1] > z && x < ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

export function floorFromData(s: SurfaceData, frame: Frame): Floor {
  const ring = frame.ring(s.ring);
  const holes = (s.holes ?? []).map((h) => frame.ring(h));
  const feel = s.feel ?? 'stone';
  if (s.slope) {
    const [u0, v0, h0, u1, v1, h1] = s.slope;
    const [x0, z0] = frame.point(u0, v0);
    const [x1, z1] = frame.point(u1, v1);
    const len2 = (x1 - x0) ** 2 + (z1 - z0) ** 2;
    const g = (h1 - h0) / len2;
    return { id: s.id, ring, holes, x0, z0, h0, gx: (x1 - x0) * g, gz: (z1 - z0) * g, lo: Math.min(h0, h1), hi: Math.max(h0, h1), riser: s.riser ?? 0, feel };
  }
  const h = s.h ?? 0;
  return { id: s.id, ring, holes, x0: 0, z0: 0, h0: h, gx: 0, gz: 0, lo: h, hi: h, riser: 0, feel };
}

/** One number per question, no garbage: many bodies ask many times a second. */
export class FloorSet {
  readonly floors: Floor[] = [];
  private cells = new Map<number, number[]>();

  add(f: Floor): void {
    const index = this.floors.push(f) - 1;
    let x0 = Infinity;
    let z0 = Infinity;
    let x1 = -Infinity;
    let z1 = -Infinity;
    for (const [x, z] of f.ring) {
      x0 = Math.min(x0, x);
      x1 = Math.max(x1, x);
      z0 = Math.min(z0, z);
      z1 = Math.max(z1, z);
    }
    for (let ix = Math.floor(x0 / CELL); ix <= Math.floor(x1 / CELL); ix++) {
      for (let iz = Math.floor(z0 / CELL); iz <= Math.floor(z1 / CELL); iz++) {
        const k = key(ix, iz);
        const list = this.cells.get(k);
        if (list) list.push(index);
        else this.cells.set(k, [index]);
      }
    }
  }

  static height(f: Floor, x: number, z: number): number {
    if (f.gx === 0 && f.gz === 0) return f.h0;
    const h = f.h0 + (x - f.x0) * f.gx + (z - f.z0) * f.gz;
    return h < f.lo ? f.lo : h > f.hi ? f.hi : h;
  }

  /** Every floor at this point, any height. */
  each(x: number, z: number, fn: (f: Floor, h: number) => void): void {
    const list = this.cells.get(key(Math.floor(x / CELL), Math.floor(z / CELL)));
    if (list) for (const i of list) if (covers(this.floors[i]!, x, z)) fn(this.floors[i]!, FloorSet.height(this.floors[i]!, x, z));
  }

  /** The floor you stand on when your feet are just under `top`. */
  find(x: number, z: number, top: number): Floor | null {
    let best: Floor | null = null;
    let bestH = -Infinity;
    let lowest: Floor | null = null;
    let lowestH = Infinity;
    const list = this.cells.get(key(Math.floor(x / CELL), Math.floor(z / CELL)));
    if (!list) return null;
    for (const i of list) {
      const f = this.floors[i]!;
      if (f.lo > top && f.lo >= lowestH) continue;
      if (!covers(f, x, z)) continue;
      const h = FloorSet.height(f, x, z);
      if (h <= top && h > bestH) [best, bestH] = [f, h];
      if (h < lowestH) [lowest, lowestH] = [f, h];
    }
    // Below every floor (it should not happen): come up on the lowest one rather than fall for ever.
    return best ?? lowest;
  }

  floorAt(x: number, z: number, top: number): number | null {
    const f = this.find(x, z, top);
    return f ? FloorSet.height(f, x, z) : null;
  }

  riserAt(x: number, z: number, top: number): number {
    return this.find(x, z, top)?.riser ?? 0;
  }
}

function covers(f: Floor, x: number, z: number): boolean {
  if (!inRing(f.ring, x, z)) return false;
  for (const h of f.holes) if (inRing(h, x, z)) return false;
  return true;
}

export { inRing };
