/**
 * Can this point be seen from here? Exact against the campus as upright prisms (footprints and building parts), which
 * is plenty to stop a line from glowing for an edge that is behind a building. Pure TypeScript.
 */
import type { Manifest, XZ } from '../../../shared/types';
import { entryVolumes } from '../../../src/app/extrude';
import type { Eye } from './pose';

export interface Prism {
  id: string;
  rings: XZ[][];
  y0: number;
  y1: number;
  cx: number;
  cz: number;
  radius: number;
}

export function prisms(manifest: Manifest, skip: (id: string) => boolean = () => false): Prism[] {
  const out: Prism[] = [];
  for (const e of manifest.buildings) {
    if (skip(e.id)) continue;
    for (const v of entryVolumes(e)) {
      const rings = [v.polygon.outer, ...(v.polygon.holes ?? [])];
      let x0 = Infinity;
      let x1 = -Infinity;
      let z0 = Infinity;
      let z1 = -Infinity;
      for (const [x, z] of v.polygon.outer) {
        x0 = Math.min(x0, x);
        x1 = Math.max(x1, x);
        z0 = Math.min(z0, z);
        z1 = Math.max(z1, z);
      }
      out.push({ id: e.id, rings, y0: v.y0, y1: v.y1, cx: (x0 + x1) / 2, cz: (z0 + z1) / 2, radius: Math.hypot(x1 - x0, z1 - z0) / 2 });
    }
  }
  return out;
}

const cuts: number[] = [];

/** `slack` meters before the point do not count, so an edge is not hidden by its own building. */
export function canSee(list: Prism[], eye: Eye, x: number, y: number, z: number, slack = 0.6): boolean {
  const dx = x - eye.x;
  const dz = z - eye.z;
  const flat = Math.hypot(dx, dz);
  if (flat < 0.01) return true;
  const end = 1 - slack / Math.max(slack * 1.01, Math.hypot(flat, y - eye.y));
  for (const p of list) {
    // Nearest approach of the segment to the prism's bounding circle.
    const t = Math.min(1, Math.max(0, ((p.cx - eye.x) * dx + (p.cz - eye.z) * dz) / (flat * flat)));
    if (Math.hypot(eye.x + dx * t - p.cx, eye.z + dz * t - p.cz) > p.radius) continue;
    const top = Math.max(eye.y, y);
    if (p.y1 < Math.min(eye.y, y) || p.y0 > top) continue;
    cuts.length = 0;
    for (const ring of p.rings) {
      for (let i = 0; i < ring.length; i++) {
        const [ax, az] = ring[i]!;
        const [bx, bz] = ring[(i + 1) % ring.length]!;
        const ex = bx - ax;
        const ez = bz - az;
        const den = dx * ez - dz * ex;
        if (Math.abs(den) < 1e-12) continue;
        const s = ((ax - eye.x) * ez - (az - eye.z) * ex) / den;
        const q = ((ax - eye.x) * dz - (az - eye.z) * dx) / den;
        if (q >= 0 && q < 1) cuts.push(s);
      }
    }
    if (cuts.length < 2) continue;
    cuts.sort((m, n) => m - n);
    for (let i = 0; i + 1 < cuts.length; i += 2) {
      const s0 = Math.max(0.0001, cuts[i]!);
      const s1 = Math.min(end, cuts[i + 1]!);
      if (s1 <= s0) continue;
      const h0 = eye.y + (y - eye.y) * s0;
      const h1 = eye.y + (y - eye.y) * s1;
      if (Math.min(h0, h1) < p.y1 - 0.05 && Math.max(h0, h1) > p.y0 + 0.05) return false;
    }
  }
  return true;
}
