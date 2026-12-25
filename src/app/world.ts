/**
 * The walkable world as data: ground heights, walls, bounds. Pure TypeScript (no three.js, no DOM), so the game,
 * the tests and a future server all build the same thing from the same files.
 */
import type { BuildingEntry, HeroProp, Manifest, StructuresFile, TerrainMeta } from '../../shared/types';
import { CollisionWorld, collisionFromBuildings } from '../player/collision';
import type { PlayerWorld } from '../player/sim';
import { type PlantData, type PlantReport, addPlants } from '../player/plants';
import { FloorStack } from '../player/storeys';
import { type StructureCount, addStructures, replaced } from '../player/structures';
import { Heightfield } from './heightfield';

/** Where a new player stands and which way they look. */
export interface Spawn {
  x: number;
  z: number;
  yawDeg: number;
  pitchDeg: number;
}

/**
 * A manifest as this code reads it: with the start point the data may name. `spawn` is not in shared/types.ts yet,
 * so it is read here as an optional extra: "spawn": { "x": -22, "z": 56, "yawDeg": 20, "pitchDeg": 2 }.
 */
export type WorldManifest = Manifest & { spawn?: Spawn };

export interface World extends PlayerWorld {
  manifest: Manifest;
  /** From the manifest if it names one; else the campus default if that lies in this world; else its middle. */
  spawn: Spawn;
  /** Hero props (statue, fountains) from props.json. Their collision outlines are in `collision` as "prop:<id>". */
  props: HeroProp[];
  heightfield: Heightfield;
  collision: CollisionWorld;
  /** Floors that are not the ground. Interiors and terraces add themselves: `world.floors.add(source)`. */
  floors: FloorStack;
  /** What structures.json added: terraces and stairs to stand on, railings, solid blocks. All zero without the file. */
  structures: StructureCount;
  /** Tree trunks, hedges and shrubs standing in `collision`, and the ones left out so that no way is closed. */
  plants: PlantReport;
  /** False on the flat fallback plane with no buildings. */
  hasData: boolean;
}

/**
 * The campus start until the manifest names one: Tower Lawn, south-west of Tower Hall, looking toward the tower.
 * Read `world.spawn`, not this: other data can start elsewhere.
 */
export const DEFAULT_SPAWN = { x: -22, z: 56, yawDeg: 20, pitchDeg: 2 } as const;
export const DEFAULT_HOURS = 13.5;
/** Ground kept around the outermost building when the data has no terrain to give the world its size. */
const FLAT_MARGIN = 100;

export function emptyManifest(): Manifest {
  return { version: 1, y0: 0, buildings: [] };
}

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const isRing = (r: unknown): boolean => Array.isArray(r) && r.length >= 3 && r.every((p) => Array.isArray(p) && isNum(p[0]) && isNum(p[1]));

/**
 * Check a parsed manifest.json and drop entries the game can't use, with a reason each. Throws only if the file as a
 * whole is not a manifest. Geodata validates strictly on its side; this keeps a bad entry from taking the game down.
 */
export function checkManifest(json: unknown): { manifest: WorldManifest; dropped: string[] } {
  const m = json as Partial<WorldManifest> | null;
  if (!m || typeof m !== 'object' || !Array.isArray(m.buildings)) throw new Error('manifest.json: expected { version, y0, buildings: [...] }');
  if (m.version !== 1) throw new Error(`manifest.json: version ${String(m.version)} is not supported (expected 1)`);
  const dropped: string[] = [];
  const buildings: BuildingEntry[] = [];
  const seen = new Set<string>();
  for (const e of m.buildings as Partial<BuildingEntry>[]) {
    const id = typeof e?.id === 'string' ? e.id : '(no id)';
    let why = '';
    if (typeof e?.id !== 'string') why = 'no id';
    else if (seen.has(e.id)) why = 'duplicate id';
    else if (!Array.isArray(e.footprint) || e.footprint.length === 0 || !e.footprint.every((p) => p && isRing(p.outer) && (p.holes ?? []).every(isRing))) why = 'bad footprint';
    else if (!isNum(e.height) || e.height <= 0) why = 'bad height';
    else if (!isNum(e.baseY)) why = 'bad baseY';
    else if (!Array.isArray(e.anchor) || !e.anchor.every(isNum) || e.anchor.length !== 3) why = 'bad anchor';
    else if (!e.collision || !['footprint', 'polygons', 'none'].includes(e.collision.type)) why = 'bad collision';
    else if (e.collision.type === 'polygons' && !(Array.isArray(e.collision.polygons) && e.collision.polygons.every(isRing))) why = 'bad collision polygons';
    if (why) {
      dropped.push(`${id}: ${why}`);
      continue;
    }
    seen.add(e.id!);
    buildings.push(e as BuildingEntry);
  }
  const manifest: WorldManifest = { version: 1, y0: isNum(m.y0) ? m.y0 : 0, buildings };
  if (m.spawn !== undefined) {
    const s = m.spawn as Partial<Spawn> | null;
    if (s && isNum(s.x) && isNum(s.z)) manifest.spawn = { x: s.x, z: s.z, yawDeg: isNum(s.yawDeg) ? s.yawDeg : 0, pitchDeg: isNum(s.pitchDeg) ? s.pitchDeg : 0 };
    else dropped.push('spawn: expected { x, z, yawDeg?, pitchDeg? }');
  }
  return { manifest, dropped };
}

/** Flat ground under everything the data places, for data without terrain. Null when it places nothing. */
function flatUnder(buildings: BuildingEntry[], props: HeroProp[]): Heightfield | null {
  const box = { minX: Infinity, minZ: Infinity, maxX: -Infinity, maxZ: -Infinity };
  const grow = (x: number, z: number) => {
    if (x < box.minX) box.minX = x;
    if (x > box.maxX) box.maxX = x;
    if (z < box.minZ) box.minZ = z;
    if (z > box.maxZ) box.maxZ = z;
  };
  for (const b of buildings) for (const poly of b.footprint) for (const [x, z] of poly.outer) grow(x, z);
  for (const p of props) {
    grow(p.x, p.z);
    for (const [x, z] of p.collision ?? []) grow(x, z);
  }
  if (box.minX > box.maxX) return null;
  return Heightfield.flatOver({ minX: box.minX - FLAT_MARGIN, minZ: box.minZ - FLAT_MARGIN, maxX: box.maxX + FLAT_MARGIN, maxZ: box.maxZ + FLAT_MARGIN });
}

/**
 * The size of the world is the size of its terrain. Without terrain it is whatever the buildings and props cover,
 * and with no data at all the flat square around the origin. Nothing here knows how big the campus is.
 */
export function buildWorld(
  manifest: Manifest | null,
  heightfield: Heightfield | null,
  props: HeroProp[] = [],
  structures: StructuresFile | null = null,
  plants: PlantData | null = null,
): World {
  const mf: WorldManifest = manifest ?? emptyManifest();
  const hf = heightfield ?? flatUnder(mf.buildings, props) ?? Heightfield.flat();
  const margin = Math.min(2, hf.meta.cell);
  // A building or prop with blocks in structures.json gets those instead of its own outline: they have a bottom and a top.
  const blocks = replaced(structures);
  const collision = collisionFromBuildings(mf.buildings.filter((b) => !blocks.has(b.id)));
  for (const p of props) if (p.collision && !blocks.has(p.id)) collision.addRing(`prop:${p.id}`, p.collision);
  const floors = new FloorStack();
  const added = structures ? addStructures({ collision, floors }, structures) : { buildings: 0, floors: 0, walls: 0, blocks: 0 };
  // After everything built: a trunk is measured against the walls around it.
  const planted = plantsInto(collision, plants, hf.heightAt);
  const bounds = { minX: hf.meta.minX + margin, minZ: hf.meta.minZ + margin, maxX: hf.maxX - margin, maxZ: hf.maxZ - margin };
  const inside = (p: { x: number; z: number }) => p.x >= bounds.minX && p.x <= bounds.maxX && p.z >= bounds.minZ && p.z <= bounds.maxZ;
  const spawn: Spawn = mf.spawn ?? (inside(DEFAULT_SPAWN) ? { ...DEFAULT_SPAWN } : { x: (bounds.minX + bounds.maxX) / 2, z: (bounds.minZ + bounds.maxZ) / 2, yawDeg: 0, pitchDeg: 0 });
  return {
    manifest: mf,
    spawn,
    props,
    heightfield: hf,
    collision,
    floors,
    structures: added,
    plants: planted,
    groundAt: hf.heightAt,
    bounds,
    hasData: manifest !== null || heightfield !== null,
  };
}

/** Plants are decoration that stops you: a broken file must not cost the world. */
function plantsInto(collision: CollisionWorld, plants: PlantData | null, groundAt: (x: number, z: number) => number): PlantReport {
  try {
    return addPlants(collision, plants ?? {}, groundAt);
  } catch (e) {
    console.warn(`[app] trees and hedges could not be made solid (${(e as Error).message}).`);
    return { trunks: 0, thinned: 0, clumps: 0, skipped: [] };
  }
}

export type { TerrainMeta };
