/**
 * Bakes the ground's context map (context.ts says what it holds). Runs in Node with the ground bake
 * (labs/nature/tools/build-ground.ts); the game never imports this file.
 */
import { FillRule, union, type Paths64 } from 'clipper2-ts';
import type { TreeRecord } from '../../../shared/types';
import { SCALE, type Bounds, type Classified } from './classify';
import { CONTEXT_PLANES, CONTEXT_STEP, contextGrid, type ContextGrid, type ContextPlane } from './context';
import { edgeDistance, resolveLayers } from './partition';
import { SURF, type SurfId } from './surfaces';

/** What sheds soil, mulch and leaves onto the paving beside it. */
const PLANTED: SurfId[] = [SURF.base, SURF.lawn, SURF.garden, SURF.soil, SURF.yard, SURF.treeWell];

/** 1 for every pixel whose centre lies inside the paths (even-odd), by scan line. */
export function coverage(paths: Paths64, g: ContextGrid): Uint8Array {
  const out = new Uint8Array(g.width * g.height);
  const rows: number[][] = [];
  for (let j = 0; j < g.height; j++) rows.push([]);
  // millimeters, +Y north -> pixel coordinates in which a pixel centre is an integer
  const px = (x: number): number => (x / SCALE - g.x0) / g.step - 0.5;
  const pz = (y: number): number => (-y / SCALE - g.z0) / g.step - 0.5;
  for (const ring of paths) {
    const n = ring.length;
    for (let i = 0; i < n; i++) {
      const a = ring[i]!;
      const b = ring[(i + 1) % n]!;
      const ya = pz(a.y);
      const yb = pz(b.y);
      if (ya === yb) continue;
      const xa = px(a.x);
      const xb = px(b.x);
      const lo = Math.min(ya, yb);
      const hi = Math.max(ya, yb);
      // rows with lo <= j < hi: an edge owns its lower end, so a vertex on a row is counted once
      for (let j = Math.max(0, Math.ceil(lo)); j < g.height && j < hi; j++) rows[j]!.push(xa + ((j - ya) * (xb - xa)) / (yb - ya));
    }
  }
  for (let j = 0; j < g.height; j++) {
    const xs = rows[j]!;
    if (xs.length < 2) continue;
    xs.sort((p, q) => p - q);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      const from = Math.max(0, Math.ceil(xs[k]!));
      const to = Math.min(g.width - 1, Math.ceil(xs[k + 1]!) - 1);
      for (let i = from; i <= to; i++) out[j * g.width + i] = 1;
    }
  }
  return out;
}

/** Signed distance to the outline of `paths` at every pixel centre, as bytes of `plane`. */
export function distancePlane(paths: Paths64, g: ContextGrid, plane: ContextPlane): Uint8Array {
  const out = new Uint8Array(g.width * g.height);
  if (!paths.length) return out.fill(255);
  const reach = Math.max(plane.zero, 255 - plane.zero) * plane.unit * SCALE;
  const distance = edgeDistance(paths, reach);
  const inside = coverage(paths, g);
  for (let j = 0; j < g.height; j++) {
    const y = -(g.z0 + (j + 0.5) * g.step) * SCALE;
    for (let i = 0; i < g.width; i++) {
      const k = j * g.width + i;
      const d = distance((g.x0 + (i + 0.5) * g.step) * SCALE, y) / SCALE;
      const v = Math.round(plane.zero + (inside[k] ? -d : d) / plane.unit);
      out[k] = v < 0 ? 0 : v > 255 ? 255 : v;
    }
  }
  return out;
}

/**
 * How much of the sky straight above a crown takes. A broadleaf crown is nearly closed out to half its
 * radius and thins toward its edge; a palm is a tuft of fronds on a pole and shades little; a conifer is
 * dense but narrow at the top.
 */
const CROWN_COVER: Record<string, number> = { palm_fan: 0.4, palm_date: 0.5, palm: 0.4, redwood: 0.85, pine: 0.75, cedar: 0.8, cypress: 0.8 };

export function canopyPlane(trees: readonly TreeRecord[], g: ContextGrid): Uint8Array {
  const open = new Float32Array(g.width * g.height).fill(1);
  for (const t of trees) {
    const r = t.crownRadius;
    if (!(r > 0.3) || !Number.isFinite(t.x) || !Number.isFinite(t.z)) continue;
    const dense = CROWN_COVER[t.species ?? ''] ?? 0.78;
    const edge = r * 1.1;
    const i0 = Math.max(0, Math.floor((t.x - edge - g.x0) / g.step));
    const i1 = Math.min(g.width - 1, Math.ceil((t.x + edge - g.x0) / g.step));
    const j0 = Math.max(0, Math.floor((t.z - edge - g.z0) / g.step));
    const j1 = Math.min(g.height - 1, Math.ceil((t.z + edge - g.z0) / g.step));
    for (let j = j0; j <= j1; j++) {
      const dz = g.z0 + (j + 0.5) * g.step - t.z;
      for (let i = i0; i <= i1; i++) {
        const dx = g.x0 + (i + 0.5) * g.step - t.x;
        const d = Math.hypot(dx, dz);
        if (d >= edge) continue;
        const u = Math.min(1, Math.max(0, (d - r * 0.5) / (edge - r * 0.5)));
        open[j * g.width + i]! *= 1 - dense * (1 - u * u * (3 - 2 * u));
      }
    }
  }
  const out = new Uint8Array(g.width * g.height);
  for (let k = 0; k < out.length; k++) out[k] = Math.round(255 * (1 - open[k]!));
  return out;
}

/** The planes of CONTEXT_PLANES for a classified world. Takes a few seconds for the campus. */
export function bakeContext(c: Classified, trees: readonly TreeRecord[], bounds: Bounds, step: number = CONTEXT_STEP): { grid: ContextGrid; planes: Uint8Array[] } {
  const g = contextGrid(bounds, step);
  const bySurf = resolveLayers(c);
  const planted = union(PLANTED.flatMap((s) => bySurf[s]!), FillRule.NonZero);
  const buildings = union(bySurf[SURF.slab]!, FillRule.NonZero);
  const planes = CONTEXT_PLANES.map((p) => (p.name === 'planted' ? distancePlane(planted, g, p) : p.name === 'walls' ? distancePlane(buildings, g, p) : canopyPlane(trees, g)));
  return { grid: g, planes };
}
