/** Small helpers for polylines on the ground. Right of travel is (-dz, dx): +X east, -Z north. */
import type { XZ } from '../../shared/types';

export interface Spot {
  x: number;
  z: number;
  /** Unit direction of travel. */
  dx: number;
  dz: number;
}

export function lengthOf(line: XZ[]): number {
  let n = 0;
  for (let i = 1; i < line.length; i++) n += Math.hypot(line[i]![0] - line[i - 1]![0], line[i]![1] - line[i - 1]![1]);
  return n;
}

/** The place `s` meters along the line; straight on beyond its ends. */
export function at(line: XZ[], s: number): Spot {
  let rest = s;
  for (let i = 1; i < line.length; i++) {
    const [ax, az] = line[i - 1]!;
    const dx = line[i]![0] - ax;
    const dz = line[i]![1] - az;
    const len = Math.hypot(dx, dz);
    if (len < 1e-6) continue;
    if (rest <= len || i === line.length - 1) return { x: ax + (dx * rest) / len, z: az + (dz * rest) / len, dx: dx / len, dz: dz / len };
    rest -= len;
  }
  return { x: line[0]![0], z: line[0]![1], dx: 1, dz: 0 };
}

/** The part of the line between two distances. */
export function part(line: XZ[], s0: number, s1: number): XZ[] {
  const a = at(line, s0);
  const b = at(line, s1);
  const out: XZ[] = [[a.x, a.z]];
  let s = 0;
  for (let i = 1; i < line.length - 1; i++) {
    s += Math.hypot(line[i]![0] - line[i - 1]![0], line[i]![1] - line[i - 1]![1]);
    if (s > s0 + 0.01 && s < s1 - 0.01) out.push(line[i]!);
  }
  out.push([b.x, b.z]);
  return out;
}

/** World place of a point given as (right, forward) of a spot. */
export const place = (s: Spot, right: number, forward: number): XZ => [s.x - s.dz * right + s.dx * forward, s.z + s.dx * right + s.dz * forward];

/** Same input, same number in [0, 1): for everything that varies from place to place. */
export function seeded(key: string): number {
  let h = 2166136261;
  for (let i = 0; i < key.length; i++) h = Math.imul(h ^ key.charCodeAt(i), 16777619);
  h ^= h >>> 15;
  h = Math.imul(h, 2246822507);
  h ^= h >>> 13;
  h = Math.imul(h, 3266489909);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}
