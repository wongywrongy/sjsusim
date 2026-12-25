/**
 * Outdoor structures: terraces, outside stairs, ramps and raised walks to stand on, railings, and solid blocks with a
 * bottom and a top. All of it is data (`public/data/structures.json`, `StructuresFile` in shared/types.ts) and answers
 * with no model loaded. Pure TypeScript, no three.js.
 *
 *   const file = checkStructures(json).file;
 *   addStructures(world, file);           // floors into world.floors, railings and blocks into world.collision
 *
 * Nothing here knows a building by name. A file with more buildings in it needs no change here.
 *
 *   floors   the highest one a body can step on from where it is counts (storeys.ts); elsewhere the ground does
 *   walls    stop a body only where their height range crosses it: you walk under a high one and over a low one
 *   blocks   the same for solid outlines. A building that has blocks gets them INSTEAD of its outline in the manifest
 *            (`replaced()` names those buildings; buildWorld leaves their outlines out)
 */
import type { Structure, StructuresFile, XZ } from '../../shared/types';
import type { CollisionWorld } from './collision';
import type { FloorSource } from './storeys';

/** The name of the collision group that holds the railings. */
export const STRUCTURE_WALLS = 'structures';

/** How far around a structure questions are asked with the body's height in mind. Wider than any body is. */
const REACH = 4;
const CELL = 8;
/** Floors a hair above what a body can reach still count: heights in the file are rounded to the millimeter. */
const HAIR = 1e-6;
const key = (ix: number, iz: number) => (ix + 32768) * 65536 + (iz + 32768);

interface Floor {
  ring: XZ[];
  minX: number;
  minZ: number;
  maxX: number;
  maxZ: number;
  /** Height = y0 + t * rise, with t the place between the two lines of a slope, 0 to 1. A level floor has rise 0. */
  y0: number;
  rise: number;
  x0: number;
  z0: number;
  /** Direction of the slope divided by its squared length, so t = (x - x0) * ux + (z - z0) * uz. */
  ux: number;
  uz: number;
  riser: number;
}

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const isRing = (r: unknown): r is XZ[] => Array.isArray(r) && r.length >= 3 && r.every((p) => Array.isArray(p) && isNum(p[0]) && isNum(p[1]));

/**
 * Take what is usable from a parsed structures.json. Anything malformed is left out and named in `dropped`; a file
 * that is not one at all gives an empty list. Never throws: the world must load without this file.
 */
export function checkStructures(json: unknown): { file: StructuresFile; dropped: string[] } {
  const dropped: string[] = [];
  const structures: Structure[] = [];
  const list = (json as Partial<StructuresFile> | null)?.structures;
  if (!Array.isArray(list)) return { file: { structures }, dropped: ['expected { structures: [...] }'] };
  for (const raw of list as Partial<Structure>[]) {
    const building = typeof raw?.building === 'string' ? raw.building : '';
    if (!building) {
      dropped.push('a structure without a building id');
      continue;
    }
    const out: Structure = { building, floors: [], walls: [], blocks: [] };
    for (const f of Array.isArray(raw.floors) ? raw.floors : []) {
      const slope = f?.slope;
      const sloped = Array.isArray(slope) && slope.length === 6 && slope.every(isNum) && (slope[0] !== slope[3] || slope[1] !== slope[4]);
      if (f && isRing(f.ring) && (isNum(f.y) || sloped)) out.floors.push({ id: String(f.id ?? ''), ring: f.ring, ...(sloped ? { slope } : { y: f.y }), ...(isNum(f.riser) && f.riser > 0 ? { riser: f.riser } : {}) });
      else dropped.push(`${building}: floor "${String(f?.id ?? '?')}" needs a ring and a height (y or slope)`);
    }
    for (const w of Array.isArray(raw.walls) ? raw.walls : []) {
      if (Array.isArray(w) && w.length === 6 && w.every(isNum) && w[5] > w[4]) out.walls.push(w);
      else dropped.push(`${building}: a wall needs [x0, z0, x1, z1, lo, hi] with hi above lo`);
    }
    for (const b of Array.isArray(raw.blocks) ? raw.blocks : []) {
      if (b && isRing(b.ring) && isNum(b.lo) && isNum(b.hi) && b.hi > b.lo) out.blocks.push({ ring: b.ring, lo: b.lo, hi: b.hi });
      else dropped.push(`${building}: a block needs a ring and lo below hi`);
    }
    structures.push(out);
  }
  return { file: { structures }, dropped };
}

/** Ids of the buildings and props whose own collision outline gives way to their blocks. */
export function replaced(file: StructuresFile | null | undefined): Set<string> {
  const ids = new Set<string>();
  for (const s of file?.structures ?? []) if (s.blocks.length > 0) ids.add(s.building);
  return ids;
}

function inRing(ring: XZ[], x: number, z: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i]!;
    const b = ring[j]!;
    if (a[1] > z !== b[1] > z && x < ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

/** Every floor of every structure, as one source for `world.floors`. Allocates nothing per question. */
export class StructureFloors implements FloorSource {
  private readonly floors: Floor[] = [];
  private readonly cells = new Map<number, number[]>();
  /** Cells within REACH of anything a structure has: floors, railings, blocks. */
  private readonly close = new Set<number>();

  get count(): number {
    return this.floors.length;
  }

  add(f: Structure['floors'][number]): void {
    let minX = Infinity;
    let minZ = Infinity;
    let maxX = -Infinity;
    let maxZ = -Infinity;
    for (const [x, z] of f.ring) {
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (z < minZ) minZ = z;
      if (z > maxZ) maxZ = z;
    }
    const floor: Floor = { ring: f.ring, minX, minZ, maxX, maxZ, y0: f.y ?? 0, rise: 0, x0: 0, z0: 0, ux: 0, uz: 0, riser: f.riser ?? 0 };
    if (f.slope) {
      const [x0, z0, y0, x1, z1, y1] = f.slope;
      const len2 = (x1 - x0) ** 2 + (z1 - z0) ** 2;
      Object.assign(floor, { y0, rise: y1 - y0, x0, z0, ux: (x1 - x0) / len2, uz: (z1 - z0) / len2 });
    }
    const index = this.floors.push(floor) - 1;
    for (let ix = Math.floor(minX / CELL); ix <= Math.floor(maxX / CELL); ix++) {
      for (let iz = Math.floor(minZ / CELL); iz <= Math.floor(maxZ / CELL); iz++) {
        const k = key(ix, iz);
        const list = this.cells.get(k);
        if (list) list.push(index);
        else this.cells.set(k, [index]);
      }
    }
    this.reach(minX, minZ, maxX, maxZ);
  }

  /** Questions inside this box (and REACH around it) are asked with the body's height in mind. */
  reach(minX: number, minZ: number, maxX: number, maxZ: number): void {
    for (let ix = Math.floor((minX - REACH) / CELL); ix <= Math.floor((maxX + REACH) / CELL); ix++) {
      for (let iz = Math.floor((minZ - REACH) / CELL); iz <= Math.floor((maxZ + REACH) / CELL); iz++) this.close.add(key(ix, iz));
    }
  }

  near(x: number, z: number): boolean {
    return this.close.has(key(Math.floor(x / CELL), Math.floor(z / CELL)));
  }

  floorAt(x: number, z: number, top: number): number | null {
    const i = this.find(x, z, top);
    return i < 0 ? null : this.found;
  }

  riserAt(x: number, z: number, top: number): number {
    const i = this.find(x, z, top);
    return i < 0 ? 0 : this.floors[i]!.riser;
  }

  private found = 0;

  /** Index of the highest floor at (x, z) that is not above `top`, with its height in `found`. -1: none. */
  private find(x: number, z: number, top: number): number {
    const list = this.cells.get(key(Math.floor(x / CELL), Math.floor(z / CELL)));
    if (!list) return -1;
    let best = -1;
    let bestH = -Infinity;
    for (const i of list) {
      const f = this.floors[i]!;
      if (x < f.minX || x > f.maxX || z < f.minZ || z > f.maxZ) continue;
      let h = f.y0;
      if (f.rise !== 0) {
        const t = (x - f.x0) * f.ux + (z - f.z0) * f.uz;
        h += (t < 0 ? 0 : t > 1 ? 1 : t) * f.rise;
      }
      if (h > top + HAIR || h <= bestH || !inRing(f.ring, x, z)) continue;
      best = i;
      bestH = h;
    }
    this.found = bestH;
    return best;
  }
}

export interface StructureWorld {
  collision: CollisionWorld;
  floors: { add(source: FloorSource): void };
}

export interface StructureCount {
  buildings: number;
  floors: number;
  walls: number;
  blocks: number;
}

/**
 * Put the structures into the world. Floors go to `world.floors`. Railings go into a collision group, where they only
 * stop a body they cross. Blocks go into the collision world itself with their height range: a body near a structure
 * is always asked about with its height (see `near`), and whoever asks without one (a teleport looking for free
 * ground) finds a block solid at every height, which errs on the safe side.
 */
export function addStructures(world: StructureWorld, file: StructuresFile): StructureCount {
  const floors = new StructureFloors();
  const count: StructureCount = { buildings: 0, floors: 0, walls: 0, blocks: 0 };
  for (const s of file.structures) {
    if (s.floors.length + s.walls.length + s.blocks.length > 0) count.buildings++;
    for (const f of s.floors) {
      floors.add(f);
      count.floors++;
    }
    for (const [x0, z0, x1, z1, lo, hi] of s.walls) {
      world.collision.group(STRUCTURE_WALLS).addWall([x0, z0], [x1, z1], { lo, hi });
      floors.reach(Math.min(x0, x1), Math.min(z0, z1), Math.max(x0, x1), Math.max(z0, z1));
      count.walls++;
    }
    for (const b of s.blocks) {
      world.collision.addRing(s.building, b.ring, { lo: b.lo, hi: b.hi });
      let minX = Infinity;
      let minZ = Infinity;
      let maxX = -Infinity;
      let maxZ = -Infinity;
      for (const [x, z] of b.ring) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (z < minZ) minZ = z;
        if (z > maxZ) maxZ = z;
      }
      floors.reach(minX, minZ, maxX, maxZ);
      count.blocks++;
    }
  }
  if (count.buildings > 0) world.floors.add(floors);
  return count;
}
