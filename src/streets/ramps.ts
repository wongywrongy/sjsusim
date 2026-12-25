/** Curb ramps: one where each crossing meets the curb. Pure. */
import type { RoadGraph, WalkGraph } from '../../shared/types';
import { at, lengthOf } from './line';
import { distanceTo, insideOf } from './paint';
import type { CurbRamp, StreetSurface } from './surface';

export function curbRamps(surface: StreetSurface, roads: RoadGraph, walk: WalkGraph): CurbRamp[] {
  const inside = insideOf(surface);
  const junctions = new Map(roads.junctions.map((j) => [j.id, j]));
  const out: CurbRamp[] = [];
  for (const e of walk.edges) {
    if (e.kind !== 'crossing') continue;
    const j = e.junction ? junctions.get(e.junction) : undefined;
    if (j && distanceTo(e.points, j.x, j.z) < 3) continue; // the diagonals of a scramble use the ramps of the others
    const len = lengthOf(e.points);
    for (const way of [-1, 1]) {
      // from the last place on the asphalt outward, at most 5 m beyond the end of the mapped line
      let last: { x: number; z: number; dx: number; dz: number } | null = null;
      for (let s = len / 2; s >= 0 && s <= len / 2 + len / 2 + 5; s += 0.1) {
        const p = at(e.points, way > 0 ? s : len - s);
        if (inside(p.x, p.z)) last = p;
        else if (last && s > len / 2 + 0.5) break;
      }
      if (!last || inside(last.x + last.dx * way * 0.6, last.z + last.dz * way * 0.6)) continue;
      const [ux, uz] = [last.dx * way, last.dz * way];
      if (out.some((r) => Math.hypot(r.x - last.x, r.z - last.z) < 2.2)) continue;
      out.push({ x: Math.round(last.x * 100) / 100, z: Math.round(last.z * 100) / 100, ux: Math.round(ux * 1e4) / 1e4, uz: Math.round(uz * 1e4) / 1e4, width: 1.5, depth: 1.7, flare: 0.7 });
    }
  }
  return out;
}
