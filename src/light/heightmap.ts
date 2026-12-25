/**
 * The campus from above, as plain grids: ground height, building tops, tree crowns, ground color. Pure TypeScript.
 *
 * The light needs to know the big shapes everywhere at once: how much sky a doorway sees, whether a street 300 m away
 * is in shadow, what color the ground throws back on a wall. A height map from the manifest, the lidar trees and the
 * mapped lawns and paths answers all of that, needs no scene geometry and is ready before any model has loaded.
 */
import type { AreaFeature, BuildingEntry, PathFeature, Polygon, TreeRecord, XZ } from '../../shared/types';

export interface GridSpec {
  minX: number;
  minZ: number;
  /** Meters between samples. Sample (ix, iz) is the middle of its cell: x = minX + (ix + 0.5) * cell. */
  cell: number;
  width: number;
  depth: number;
}

export interface HeightMap extends GridSpec {
  /** World Y. */
  ground: Float32Array;
  /** World Y of the highest solid thing: building top, or the ground. */
  solid: Float32Array;
  /** Tree crown top above the ground, 0 where there is none. */
  crown: Float32Array;
  /** How much sky the crowns cover, 0..1. */
  cover: Float32Array;
}

export function gridFor(bounds: { minX: number; minZ: number; maxX: number; maxZ: number }, cell: number): GridSpec {
  return {
    minX: bounds.minX, minZ: bounds.minZ, cell,
    width: Math.max(4, Math.round((bounds.maxX - bounds.minX) / cell)),
    depth: Math.max(4, Math.round((bounds.maxZ - bounds.minZ) / cell)),
  };
}

/**
 * Visit every cell whose middle lies inside the polygon (holes excluded). Even-odd scanlines over all rings at once,
 * so it does not matter which way the rings run.
 */
export function fillPolygon(g: GridSpec, p: Polygon, visit: (index: number) => void): void {
  const rings = [p.outer, ...(p.holes ?? [])].filter((r) => r.length >= 3);
  let zMin = Infinity;
  let zMax = -Infinity;
  for (const [, z] of p.outer) {
    if (z < zMin) zMin = z;
    if (z > zMax) zMax = z;
  }
  const from = Math.max(0, Math.ceil((zMin - g.minZ) / g.cell - 0.5));
  const to = Math.min(g.depth - 1, Math.floor((zMax - g.minZ) / g.cell - 0.5));
  const xs: number[] = [];
  for (let iz = from; iz <= to; iz++) {
    const z = g.minZ + (iz + 0.5) * g.cell;
    xs.length = 0;
    for (const ring of rings) {
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i]!;
        const b = ring[(i + 1) % ring.length]!;
        if (a[1] <= z === b[1] <= z) continue;
        xs.push(a[0] + ((z - a[1]) / (b[1] - a[1])) * (b[0] - a[0]));
      }
    }
    xs.sort((a, b) => a - b);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      const x0 = Math.max(0, Math.ceil((xs[k]! - g.minX) / g.cell - 0.5));
      const x1 = Math.min(g.width - 1, Math.floor((xs[k + 1]! - g.minX) / g.cell - 0.5));
      for (let ix = x0; ix <= x1; ix++) visit(iz * g.width + ix);
    }
  }
}

/** Visit every cell within `half` meters of a polyline. */
export function fillLine(g: GridSpec, line: XZ[], half: number, visit: (index: number) => void): void {
  for (let i = 0; i + 1 < line.length; i++) {
    const [ax, az] = line[i]!;
    const [bx, bz] = line[i + 1]!;
    const dx = bx - ax;
    const dz = bz - az;
    const len2 = dx * dx + dz * dz || 1e-9;
    const x0 = Math.max(0, Math.floor((Math.min(ax, bx) - half - g.minX) / g.cell));
    const x1 = Math.min(g.width - 1, Math.floor((Math.max(ax, bx) + half - g.minX) / g.cell));
    const z0 = Math.max(0, Math.floor((Math.min(az, bz) - half - g.minZ) / g.cell));
    const z1 = Math.min(g.depth - 1, Math.floor((Math.max(az, bz) + half - g.minZ) / g.cell));
    for (let iz = z0; iz <= z1; iz++) {
      const z = g.minZ + (iz + 0.5) * g.cell;
      for (let ix = x0; ix <= x1; ix++) {
        const x = g.minX + (ix + 0.5) * g.cell;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / len2));
        const ex = x - ax - dx * t;
        const ez = z - az - dz * t;
        if (ex * ex + ez * ez <= half * half) visit(iz * g.width + ix);
      }
    }
  }
}

function ringArea(r: XZ[]): number {
  let a = 0;
  for (let i = 0; i < r.length; i++) {
    const p = r[i]!;
    const q = r[(i + 1) % r.length]!;
    a += p[0] * q[1] - q[0] * p[1];
  }
  return Math.abs(a) / 2;
}

/** Solid prisms that stand for one building: its parts where they make up most of the footprint, else the whole. */
export function solids(b: BuildingEntry): { polygon: Polygon; top: number }[] {
  // A pitched roof counts as a flat one a bit under half way up to its ridge.
  const lift = b.roof?.ridgeHeight && b.roof.ridgeHeight > b.height ? 0.45 * (b.roof.ridgeHeight - b.height) : 0;
  const out: { polygon: Polygon; top: number }[] = [];
  const parts = (b.parts ?? []).filter((p) => p.height > p.minHeight + 0.05);
  const foot = b.footprint.reduce((a, p) => a + ringArea(p.outer), 0);
  const covered = parts.reduce((a, p) => a + (p.minHeight < 0.5 ? ringArea(p.footprint.outer) : 0), 0);
  if (parts.length === 0 || covered < 0.8 * foot) {
    const h = parts.length && b.heightSource === 'building:part' ? Math.max(3, Math.min(...parts.map((p) => p.height))) : b.height + (parts.length ? 0 : lift);
    for (const polygon of b.footprint) out.push({ polygon, top: b.baseY + h });
  }
  for (const p of parts) out.push({ polygon: p.footprint, top: b.baseY + p.height });
  return out;
}

export function buildHeightMap(g: GridSpec, groundAt: (x: number, z: number) => number, buildings: BuildingEntry[], trees: TreeRecord[]): HeightMap {
  const n = g.width * g.depth;
  const ground = new Float32Array(n);
  for (let iz = 0, i = 0; iz < g.depth; iz++) {
    const z = g.minZ + (iz + 0.5) * g.cell;
    for (let ix = 0; ix < g.width; ix++, i++) ground[i] = groundAt(g.minX + (ix + 0.5) * g.cell, z);
  }
  const solid = ground.slice();
  for (const b of buildings) {
    for (const { polygon, top } of solids(b)) {
      fillPolygon(g, polygon, (i) => {
        if (top > solid[i]!) solid[i] = top;
      });
    }
  }
  const crown = new Float32Array(n);
  const cover = new Float32Array(n);
  for (const t of trees) {
    const r = Math.max(0.8, t.crownRadius);
    const x0 = Math.max(0, Math.floor((t.x - r - g.minX) / g.cell));
    const x1 = Math.min(g.width - 1, Math.floor((t.x + r - g.minX) / g.cell));
    const z0 = Math.max(0, Math.floor((t.z - r - g.minZ) / g.cell));
    const z1 = Math.min(g.depth - 1, Math.floor((t.z + r - g.minZ) / g.cell));
    const palm = t.species?.startsWith('palm') ?? false;
    for (let iz = z0; iz <= z1; iz++) {
      const dz = g.minZ + (iz + 0.5) * g.cell - t.z;
      for (let ix = x0; ix <= x1; ix++) {
        const dx = g.minX + (ix + 0.5) * g.cell - t.x;
        const q = (dx * dx + dz * dz) / (r * r);
        if (q >= 1) continue;
        const i = iz * g.width + ix;
        const dome = Math.sqrt(1 - q);
        const top = t.height * (0.6 + 0.4 * dome);
        if (top > crown[i]!) crown[i] = top;
        cover[i] = 1 - (1 - cover[i]!) * (1 - (palm ? 0.45 : 0.85) * Math.min(1, dome * 1.6));
      }
    }
  }
  return { ...g, ground, solid, crown, cover };
}

// ---------- ground color ----------

type RGB8 = [number, number, number];
/** Linear reflectance x 255, by eye from the reference photos and usual values for these materials. */
const PAINT: { asphalt: RGB8; concrete: RGB8; brick: RGB8; grass: RGB8; planting: RGB8; water: RGB8; dirt: RGB8; court: RGB8; other: RGB8 } = {
  asphalt: [22, 22, 23], concrete: [104, 97, 84], brick: [78, 44, 34], grass: [26, 42, 12], planting: [24, 32, 14],
  water: [14, 34, 42], dirt: [62, 48, 34], court: [30, 52, 40], other: [56, 51, 42],
};
const AREA_PAINT: Record<string, RGB8> = {
  grass: PAINT.grass, park: PAINT.grass, garden: PAINT.planting, flowerbed: PAINT.planting, hedge: PAINT.planting, pitch: PAINT.court,
  playground: PAINT.dirt, scree: PAINT.dirt, schoolyard: PAINT.concrete, parking: PAINT.asphalt, parking_space: PAINT.asphalt,
  pedestrian: PAINT.concrete, outdoor_seating: PAINT.concrete, pool: PAINT.water, fountain: PAINT.water,
};
const WALKS = new Set(['footway', 'pedestrian', 'path', 'cycleway', 'steps', 'corridor']);

/** What color the ground is, as linear reflectance (RGBA bytes, alpha unused). Big areas first, paving on top. */
export function buildGroundColor(g: GridSpec, areas: AreaFeature[], paths: PathFeature[]): Uint8Array {
  const out = new Uint8Array(g.width * g.depth * 4);
  const put = (c: RGB8) => (i: number) => {
    out[i * 4] = c[0];
    out[i * 4 + 1] = c[1];
    out[i * 4 + 2] = c[2];
    out[i * 4 + 3] = 255;
  };
  const all = put(PAINT.other);
  for (let i = 0; i < g.width * g.depth; i++) all(i);
  const order = Object.keys(AREA_PAINT);
  const known = areas.filter((a) => AREA_PAINT[a.kind] && !a.line).sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
  for (const a of known) fillPolygon(g, a.polygon, put(AREA_PAINT[a.kind]!));
  const roads = paths.filter((p) => !WALKS.has(p.kind) && p.kind !== 'elevator');
  for (const p of roads) fillLine(g, p.points, p.width / 2 + 2.6, put(PAINT.concrete));
  for (const p of roads) fillLine(g, p.points, p.width / 2, put(PAINT.asphalt));
  for (const p of paths) if (WALKS.has(p.kind)) fillLine(g, p.points, Math.max(p.width / 2, g.cell * 0.6), put(/brick|paving/.test(p.surface ?? '') ? PAINT.brick : PAINT.concrete));
  return out;
}

// ---------- looking things up on the CPU ----------

/** Nearest sample, clamped to the map. */
export function sampleGrid(g: GridSpec, data: Float32Array, x: number, z: number): number {
  const ix = Math.max(0, Math.min(g.width - 1, Math.floor((x - g.minX) / g.cell)));
  const iz = Math.max(0, Math.min(g.depth - 1, Math.floor((z - g.minZ) / g.cell)));
  return data[iz * g.width + ix]!;
}

/** Distance (m) a level or sloped ray travels before a building stops it, up to `range`. */
export function clearDistance(m: HeightMap, x: number, y: number, z: number, dx: number, dy: number, dz: number, range: number, first = m.cell): number {
  for (let t = first; t < range; t += Math.max(m.cell * 0.7, t * 0.04)) {
    if (sampleGrid(m, m.solid, x + dx * t, z + dz * t) > y + dy * t + 0.2) return t;
  }
  return range;
}
