/**
 * The walkable world as data: ground heights, walls, bounds. Pure TypeScript (no three.js, no DOM), so the game,
 * the tests and a future server all build the same thing from the same files.
 */
import type { BuildingEntry, HeroProp, Manifest, TerrainMeta } from '../../shared/types';
import { CollisionWorld, collisionFromBuildings } from '../player/collision';
import type { PlayerWorld } from '../player/sim';
import { Heightfield } from './heightfield';

export interface World extends PlayerWorld {
  manifest: Manifest;
  /** Hero props (statue, fountains) from props.json. Their collision outlines are in `collision` as "prop:<id>". */
  props: HeroProp[];
  heightfield: Heightfield;
  collision: CollisionWorld;
  /** False on the flat fallback plane with no buildings. */
  hasData: boolean;
}

/** Tower Lawn, south-west of Tower Hall, looking toward the tower. */
export const DEFAULT_SPAWN = { x: -22, z: 56, yawDeg: 20, pitchDeg: 2 } as const;
export const DEFAULT_HOURS = 13.5;

export function emptyManifest(): Manifest {
  return { version: 1, y0: 0, buildings: [] };
}

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const isRing = (r: unknown): boolean => Array.isArray(r) && r.length >= 3 && r.every((p) => Array.isArray(p) && isNum(p[0]) && isNum(p[1]));

/**
 * Check a parsed manifest.json and drop entries the game can't use, with a reason each. Throws only if the file as a
 * whole is not a manifest. Geodata validates strictly on its side; this keeps a bad entry from taking the game down.
 */
export function checkManifest(json: unknown): { manifest: Manifest; dropped: string[] } {
  const m = json as Partial<Manifest> | null;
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
  return { manifest: { version: 1, y0: isNum(m.y0) ? m.y0 : 0, buildings }, dropped };
}

export function buildWorld(manifest: Manifest | null, heightfield: Heightfield | null, props: HeroProp[] = []): World {
  const hf = heightfield ?? Heightfield.flat();
  const mf = manifest ?? emptyManifest();
  const margin = Math.min(2, hf.meta.cell);
  const collision = collisionFromBuildings(mf.buildings);
  for (const p of props) if (p.collision) collision.addRing(`prop:${p.id}`, p.collision);
  return {
    manifest: mf,
    props,
    heightfield: hf,
    collision,
    groundAt: hf.heightAt,
    bounds: { minX: hf.meta.minX + margin, minZ: hf.meta.minZ + margin, maxX: hf.maxX - margin, maxZ: hf.maxZ - margin },
    hasData: manifest !== null || heightfield !== null,
  };
}

export type { TerrainMeta };
