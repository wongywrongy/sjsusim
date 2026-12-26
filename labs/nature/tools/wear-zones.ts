/**
 * The corner's zones for the ground builder (src/nature/ground/zones.ts), from what pipeline/wear/surface.py measured:
 * fields on a 0.25 m grid, level treads, and slabs that roots have lifted. Fades to the old ground over `FADE` meters inside
 * the corner's border.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { CORNER } from '../../../shared/corner';
import type { TreeRecord, XZ } from '../../../shared/types';
import { SCALE } from '../../../src/nature/ground/classify';
import { SURF, type SurfId } from '../../../src/nature/ground/surfaces';
import type { HeightField, Zone, Zones } from '../../../src/nature/ground/zones';
import type { Terrain } from '../../../src/nature/terrain';
import { hash2i, unit } from '../../../src/nature/util/hash';

export interface SurfaceFile {
  x0: number;
  z0: number;
  cell: number;
  width: number;
  depth: number;
  fields: string[];
  zones: { name: string; ring: XZ[]; surf?: string; sealed?: boolean; field?: number; plane?: [number, number, number] }[];
}

/** Shorter than the look's 6 m, so the steps at the terrace's west end keep their full height. */
export const FADE = 2.5;
export const heightWeight = (x: number, z: number): number => Math.max(0, Math.min(1, Math.min(x - CORNER.minX, CORNER.maxX - x, z - CORNER.minZ, CORNER.maxZ - z) / FADE));

export function readSurface(root: string): { file: SurfaceFile; field: (k: number, x: number, z: number) => number } {
  const file = JSON.parse(readFileSync(join(root, 'pipeline/wear/surface.json'), 'utf8')) as SurfaceFile;
  const raw = readFileSync(join(root, 'pipeline/wear/surface.bin'));
  const n = file.width * file.depth;
  const at = (k: number, i: number, j: number): number => raw.readInt16LE((k * n + j * file.width + i) * 2) / 1000;
  const field = (k: number, x: number, z: number): number => {
    const fx = Math.max(0, Math.min(file.width - 1.001, (x - file.x0) / file.cell));
    const fz = Math.max(0, Math.min(file.depth - 1.001, (z - file.z0) / file.cell));
    const i = Math.floor(fx);
    const j = Math.floor(fz);
    const a = fx - i;
    const b = fz - j;
    return (at(k, i, j) * (1 - a) + at(k, i + 1, j) * a) * (1 - b) + (at(k, i, j + 1) * (1 - a) + at(k, i + 1, j + 1) * a) * b;
  };
  return { file, field };
}

export function insideRing(x: number, z: number, r: XZ[]): boolean {
  let c = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [xi, zi] = r[i]!;
    const [xj, zj] = r[j]!;
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c;
  }
  return c;
}

/** Slope of a height function over 0.3 m, as a normal. */
function slope(h: (x: number, z: number) => number): Terrain['normalAt'] {
  const e = 0.15;
  return (x, z, out) => {
    const dx = (h(x + e, z) - h(x - e, z)) / (2 * e);
    const dz = (h(x, z + e) - h(x, z - e)) / (2 * e);
    const inv = 1 / Math.hypot(dx, 1, dz);
    out[0] = -dx * inv;
    out[1] = inv;
    out[2] = -dz * inv;
    return out;
  };
}

/** Joints of the ground material's plain paving: squares of `side` meters on the street grid (material.ts gGrid). */
const SLAB = 1.5;
export interface Lift {
  ring: XZ[];
  /** Highest rise in meters, and the direction it rises in (unit, x z). */
  rise: number;
}

/** Slabs beside a trunk that its roots have pushed up on the near side, by 1 to 2.8 cm. */
export function rootLifts(trees: TreeRecord[], angle: number, surfAt: (x: number, z: number) => number, free: (x: number, z: number) => boolean): (Lift & { heightAt(x: number, z: number): number })[] {
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  const grid = (x: number, z: number): [number, number] => [x * c - z * s, x * s + z * c];
  const world = (a: number, b: number): XZ => [a * c + b * s, -a * s + b * c];
  const out: (Lift & { heightAt(x: number, z: number): number })[] = [];
  const taken = new Set<string>();
  for (const t of trees) {
    if (heightWeight(t.x, t.z) < 1) continue;
    const [ga, gb] = grid(t.x, t.z);
    const near: { i: number; j: number; d: number }[] = [];
    for (let i = Math.floor(ga / SLAB) - 2; i <= Math.floor(ga / SLAB) + 2; i++) {
      for (let j = Math.floor(gb / SLAB) - 2; j <= Math.floor(gb / SLAB) + 2; j++) {
        const da = Math.max(i * SLAB - ga, 0, ga - (i + 1) * SLAB);
        const db = Math.max(j * SLAB - gb, 0, gb - (j + 1) * SLAB);
        const ring = [0.02, 0.5, 0.98].flatMap((u) => [0.02, 0.5, 0.98].map((v) => world((i + u) * SLAB, (j + v) * SLAB)));
        if (ring.every(([x, z]) => surfAt(x, z) === SURF.concrete && free(x, z))) near.push({ i, j, d: Math.hypot(da, db) });
      }
    }
    near.sort((p, q) => p.d - q.d);
    for (const { i, j, d } of near.slice(0, 2)) {
      if (d > 1.9 || taken.has(`${i},${j}`)) continue;
      taken.add(`${i},${j}`);
      const rise = (0.028 - 0.008 * d) * (0.6 + 0.4 * unit(hash2i(i, j, 77)));
      // tilts about the side away from the trunk
      const ma = (i + 0.5) * SLAB - ga;
      const mb = (j + 0.5) * SLAB - gb;
      const len = Math.hypot(ma, mb) || 1;
      const ea = -ma / len;
      const eb = -mb / len;
      const reach = (SLAB / 2) * (Math.abs(ea) + Math.abs(eb));
      const heightAt = (x: number, z: number): number => {
        const [a, b] = grid(x, z);
        const u = (a - (i + 0.5) * SLAB) * ea + (b - (j + 0.5) * SLAB) * eb;
        return rise * Math.max(0, Math.min(1, 0.5 + u / (2 * reach)));
      };
      out.push({ ring: [world(i * SLAB, j * SLAB), world((i + 1) * SLAB, j * SLAB), world((i + 1) * SLAB, (j + 1) * SLAB), world(i * SLAB, (j + 1) * SLAB)], rise, heightAt });
    }
  }
  return out;
}

/** How far a triangle may stand off the measured surface: least on paving, more in a bed, and under a building it does not matter. */
const PAVED = 0.015;
const PLANTED = 0.035;
const BUILT = 0.1;

/**
 * `drawn`: the height of the ground as it is without the corner. The corner fades to that and not to the terrain under it, so
 * nothing shifts where its triangles end.
 */
export function cornerZones(root: string, given: Terrain, drawn: (x: number, z: number) => number, trees: TreeRecord[], angle: number, surfAt: (x: number, z: number) => number): Zones & { lifts: Lift[]; sealed: XZ[][] } {
  const { file, field } = readSurface(root);
  const old = { heightAt: drawn, meta: given.meta };
  const blend = (h: (x: number, z: number) => number) => (x: number, z: number): number => {
    const w = heightWeight(x, z);
    if (w <= 0) return old.heightAt(x, z);
    return w >= 1 ? h(x, z) : old.heightAt(x, z) + (h(x, z) - old.heightAt(x, z)) * w;
  };
  const base = blend((x, z) => field(0, x, z));
  const baseSlope = slope(base);
  const terrain: HeightField = {
    isFlat: false,
    meta: old.meta,
    heightAt: base,
    normalAt: (x, z, out) => (heightWeight(x, z) > 0 ? baseSlope(x, z, out) : given.normalAt(x, z, out)),
  };
  const zone = (name: string, ring: XZ[], h: (x: number, z: number) => number, surf?: SurfId): Zone => {
    const xs = ring.map((p) => p[0]);
    const zs = ring.map((p) => p[1]);
    let path = ring.map(([x, z]) => ({ x: Math.round(x * SCALE), y: Math.round(-z * SCALE) }));
    let area = 0;
    path.forEach((p, i) => {
      const q = path[(i + 1) % path.length]!;
      area += p.x * q.y - q.x * p.y;
    });
    if (area < 0) path = path.reverse();
    return { name, path, heightAt: h, covers: (x, z) => insideRing(x, z, ring), normalAt: slope(h), box: { minX: Math.min(...xs), minZ: Math.min(...zs), maxX: Math.max(...xs), maxZ: Math.max(...zs) }, ...(surf !== undefined && { surf }) };
  };
  const zones = file.zones.map((z) => {
    const h = z.plane ? (x: number, y: number): number => z.plane![0] + z.plane![1] * x + z.plane![2] * y : (x: number, y: number): number => field(z.field!, x, y);
    return zone(z.name, z.ring, z.sealed ? h : blend(h), z.surf ? SURF[z.surf as keyof typeof SURF] : undefined);
  });
  const free = (x: number, z: number): boolean => !file.zones.some((q) => insideRing(x, z, q.ring));
  const lifts = rootLifts(trees, angle, surfAt, free);
  lifts.forEach((l, i) => zones.push(zone(`root${i}`, l.ring, (x, z) => base(x, z) + l.heightAt(x, z))));
  return {
    terrain,
    zones,
    lifts,
    sealed: file.zones.filter((z) => z.sealed).map((z) => z.ring),
    fine: {
      box: { minX: CORNER.minX, minZ: CORNER.minZ, maxX: CORNER.maxX, maxZ: CORNER.maxZ },
      minCell: 0.5,
      maxCell: 16,
      sample: 0.25,
      toleranceAt: (x, z) => {
        const s = surfAt(x, z);
        if (heightWeight(x, z) === 0) return PAVED;
        return s === SURF.slab ? BUILT : s === SURF.lawn || s === SURF.garden || s === SURF.base || s === SURF.treeWell ? PLANTED : PAVED;
      },
      patches: [{ box: { minX: -1e6, minZ: -1e6, maxX: 1e6, maxZ: 1e6 }, heightAt: base, covers: (x, z) => !zones.some((q) => q.covers!(x, z)) }, ...zones],
    },
  };
}
