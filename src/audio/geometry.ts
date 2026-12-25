/** Plan-view geometry on (x, z). Pure. */
import type { Polygon, XZ } from '../../shared/types';

export function insideRing(x: number, z: number, ring: readonly XZ[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, zi] = ring[i]!;
    const [xj, zj] = ring[j]!;
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

export function insidePolygon(x: number, z: number, p: Polygon): boolean {
  if (!insideRing(x, z, p.outer)) return false;
  for (const hole of p.holes ?? []) if (insideRing(x, z, hole)) return false;
  return true;
}

/** Closest point to (x, z) on segment a-b: writes [x, z] into `out`, returns the distance. */
export function closestOnSegment(x: number, z: number, ax: number, az: number, bx: number, bz: number, out: [number, number]): number {
  const dx = bx - ax;
  const dz = bz - az;
  const len2 = dx * dx + dz * dz;
  const t = len2 > 0 ? Math.min(1, Math.max(0, ((x - ax) * dx + (z - az) * dz) / len2)) : 0;
  out[0] = ax + dx * t;
  out[1] = az + dz * t;
  return Math.hypot(x - out[0], z - out[1]);
}

const scratch: [number, number] = [0, 0];

/** Meters from (x, z) to the outline of a ring, whether inside or outside. */
export function distanceToRing(x: number, z: number, ring: readonly XZ[]): number {
  let best = Infinity;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) best = Math.min(best, closestOnSegment(x, z, ring[j]![0], ring[j]![1], ring[i]![0], ring[i]![1], scratch));
  return best;
}

export function ringArea(ring: readonly XZ[]): number {
  let a = 0;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) a += ring[j]![0] * ring[i]![1] - ring[i]![0] * ring[j]![1];
  return Math.abs(a) / 2;
}

/** Area centroid of a ring (the average of its corners if it has no area). */
export function ringCenter(ring: readonly XZ[]): XZ {
  let [a, cx, cz, mx, mz] = [0, 0, 0, 0, 0];
  const [ox, oz] = ring[0]!;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [px, pz, qx, qz] = [ring[j]![0] - ox, ring[j]![1] - oz, ring[i]![0] - ox, ring[i]![1] - oz];
    const c = px * qz - qx * pz;
    a += c;
    cx += (px + qx) * c;
    cz += (pz + qz) * c;
    mx += qx / ring.length;
    mz += qz / ring.length;
  }
  return Math.abs(a) < 1e-6 ? [ox + mx, oz + mz] : [ox + cx / (3 * a), oz + cz / (3 * a)];
}

/** Square buckets over the plane. Items are stored in every bucket their box touches. */
export class Buckets {
  private readonly map = new Map<number, number[]>();
  constructor(readonly size: number) {}

  private key(ix: number, iz: number): number {
    return (ix + 4096) * 8192 + (iz + 4096);
  }
  add(item: number, x0: number, z0: number, x1: number, z1: number): void {
    for (let ix = Math.floor(x0 / this.size); ix <= Math.floor(x1 / this.size); ix++)
      for (let iz = Math.floor(z0 / this.size); iz <= Math.floor(z1 / this.size); iz++) {
        const k = this.key(ix, iz);
        const list = this.map.get(k);
        if (list) list.push(item);
        else this.map.set(k, [item]);
      }
  }
  at(x: number, z: number): readonly number[] {
    return this.map.get(this.key(Math.floor(x / this.size), Math.floor(z / this.size))) ?? EMPTY;
  }
  cell(ix: number, iz: number): readonly number[] {
    return this.map.get(this.key(ix, iz)) ?? EMPTY;
  }
}
const EMPTY: readonly number[] = [];

/** Building walls, for asking whether one place can hear another in a straight line. */
export class Walls {
  private readonly edges: Float32Array;
  private readonly buckets = new Buckets(32);

  constructor(footprints: Iterable<Polygon>) {
    const flat: number[] = [];
    for (const p of footprints)
      for (const ring of [p.outer, ...(p.holes ?? [])])
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
          const [ax, az] = ring[j]!;
          const [bx, bz] = ring[i]!;
          this.buckets.add(flat.length / 4, Math.min(ax, bx), Math.min(az, bz), Math.max(ax, bx), Math.max(az, bz));
          flat.push(ax, az, bx, bz);
        }
    this.edges = Float32Array.from(flat);
  }

  get count(): number {
    return this.edges.length / 4;
  }

  /** Does the straight line from a to b cross a wall? Walks the buckets along the line. */
  between(ax: number, az: number, bx: number, bz: number): boolean {
    const s = this.buckets.size;
    let ix = Math.floor(ax / s);
    let iz = Math.floor(az / s);
    const ex = Math.floor(bx / s);
    const ez = Math.floor(bz / s);
    const dx = bx - ax;
    const dz = bz - az;
    const stepX = dx > 0 ? 1 : -1;
    const stepZ = dz > 0 ? 1 : -1;
    const perX = dx === 0 ? Infinity : Math.abs(s / dx);
    const perZ = dz === 0 ? Infinity : Math.abs(s / dz);
    let tx = dx === 0 ? Infinity : ((dx > 0 ? (ix + 1) * s : ix * s) - ax) / dx;
    let tz = dz === 0 ? Infinity : ((dz > 0 ? (iz + 1) * s : iz * s) - az) / dz;
    for (let guard = 0; guard < 400; guard++) {
      for (const e of this.buckets.cell(ix, iz)) if (this.crosses(e, ax, az, dx, dz)) return true;
      if (ix === ex && iz === ez) return false;
      if (tx < tz) {
        ix += stepX;
        tx += perX;
      } else {
        iz += stepZ;
        tz += perZ;
      }
    }
    return false;
  }

  private crosses(e: number, ax: number, az: number, dx: number, dz: number): boolean {
    const w = this.edges;
    const px = w[e * 4]!;
    const pz = w[e * 4 + 1]!;
    const qx = w[e * 4 + 2]! - px;
    const qz = w[e * 4 + 3]! - pz;
    const den = dx * qz - dz * qx;
    if (den === 0) return false;
    const t = ((px - ax) * qz - (pz - az) * qx) / den;
    if (t < 0 || t > 1) return false;
    const u = ((px - ax) * dz - (pz - az) * dx) / den;
    return u >= 0 && u <= 1;
  }
}
