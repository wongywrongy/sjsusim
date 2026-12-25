/**
 * Hand-made models and where they go: manifest entries with `model`, and hero props from props.json.
 * Pure TypeScript (no three.js, no DOM): the file checks, the level-of-detail rule and the list models.ts draws.
 */
import type { BuildingEntry, HeroProp, Manifest, XZ } from '../../shared/types';

/** Defaults from shared/types.ts: beyond this many meters the cheaper `lod1Path` file is shown. */
export const BUILDING_LOD1_DISTANCE = 120;
export const PROP_LOD1_DISTANCE = 80;
/** The full model starts loading this much before it is needed, so it is there when the player arrives. */
export const PRELOAD = 1.25;

/** One GLB, with an optional cheaper stand-in, at a place in the world. */
export interface Placement {
  /** The manifest id, or "prop:<id>". */
  id: string;
  /** For messages: `w123 (Tower Hall)`. */
  label: string;
  path: string;
  lod1Path: string | null;
  lod1Distance: number;
  x: number;
  y: number;
  z: number;
  /** Radians about +Y: positive turns the model counter-clockwise seen from above. */
  rotationY: number;
  scale: number;
  /** How far the thing reaches from its origin, on the ground. Distances are measured to this circle, not the centre. */
  radius: number;
  /** Buildings: drawn as the plain extrusion if no file will load. */
  entry: BuildingEntry | null;
  /** Props with a collision outline: drawn as a low block if no file will load, so the obstacle is never invisible. */
  outline: XZ[] | null;
}

/** The part of `Assets` this needs. */
export interface FileIndex {
  has(path: string): boolean;
  size(path: string): number;
}

type Warn = (message: string) => void;
const exists = (files: FileIndex, path: unknown): path is string => typeof path === 'string' && path !== '' && files.has(path) && files.size(path) > 0;
const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const isRing = (r: unknown): r is XZ[] => Array.isArray(r) && r.length >= 3 && r.every((p) => Array.isArray(p) && isNum(p[0]) && isNum(p[1]));

/**
 * STOPGAP, to go when the data catches up. Landmark models that exist in public/ but that neither the manifest nor
 * data/overrides/buildings.json names yet. A line here does nothing once the manifest entry has a model of its own.
 * The override that replaces the Tower Hall line:
 *   "w25774628": { "model": { "path": "models/landmarks/tower_hall.glb", "lod1Path": "models/landmarks/tower_hall_lod1.glb" } }
 */
const MODELS_NOT_IN_DATA: Readonly<Record<string, string>> = {
  w25774628: 'models/landmarks/tower_hall', // Tower Hall
};

/** Give the entries above their model, if the files are there. Call before resolveModels(). Returns the ids it changed. */
export function addModelsNotInData(manifest: Manifest, files: FileIndex, list: Readonly<Record<string, string>> = MODELS_NOT_IN_DATA): string[] {
  const changed: string[] = [];
  for (const e of manifest.buildings) {
    const base = list[e.id];
    if (!base || e.model?.path || !exists(files, `${base}.glb`)) continue;
    e.model = { path: `${base}.glb`, ...(exists(files, `${base}_lod1.glb`) ? { lod1Path: `${base}_lod1.glb` } : {}) };
    changed.push(e.id);
  }
  return changed;
}

/**
 * Call before anything draws. An entry whose `model.path` file is missing loses `model`, so the generated building is
 * drawn instead; a missing `lod1Path` is dropped and the full model is used at every distance. Returns the entries
 * that keep a model.
 */
export function resolveModels(manifest: Manifest, files: FileIndex, warn: Warn = console.warn): BuildingEntry[] {
  const present: BuildingEntry[] = [];
  for (const e of manifest.buildings) {
    const m = e.model;
    if (!m) continue;
    const who = `${e.id} (${e.name ?? 'unnamed'})`;
    if (typeof m.path !== 'string' || m.path === '') {
      delete e.model;
      continue;
    }
    if (!exists(files, m.path)) {
      warn(`[models] ${who}: model "${m.path}" is not in public/. Drawing the generated building instead.`);
      delete e.model;
      continue;
    }
    if (m.lod1Path !== undefined && !exists(files, m.lod1Path)) {
      warn(`[models] ${who}: lod1 "${String(m.lod1Path)}" is not in public/. Using the full model at every distance.`);
      delete m.lod1Path;
    }
    present.push(e);
  }
  return present;
}

/**
 * Check a parsed props.json (a list of HeroProp). Entries the game can't use are dropped with a reason each.
 * Throws only if the file is not a list at all.
 */
export function checkProps(json: unknown): { props: HeroProp[]; dropped: string[] } {
  const list = Array.isArray(json) ? json : json && typeof json === 'object' && Array.isArray((json as { props?: unknown }).props) ? (json as { props: unknown[] }).props : null;
  if (!list) throw new Error('props.json: expected a list of props');
  const props: HeroProp[] = [];
  const dropped: string[] = [];
  const seen = new Set<string>();
  for (const raw of list as Partial<HeroProp>[]) {
    const id = typeof raw?.id === 'string' && raw.id !== '' ? raw.id : '(no id)';
    let why = '';
    if (id === '(no id)') why = 'no id';
    else if (seen.has(id)) why = 'duplicate id';
    else if (typeof raw.path !== 'string' || raw.path === '') why = 'no path';
    else if (!isNum(raw.x) || !isNum(raw.z)) why = 'bad x or z';
    else if (raw.y !== undefined && !isNum(raw.y)) why = 'bad y';
    else if (raw.rotationYDeg !== undefined && !isNum(raw.rotationYDeg)) why = 'bad rotationYDeg';
    else if (raw.lod1Distance !== undefined && !(isNum(raw.lod1Distance) && raw.lod1Distance > 0)) why = 'bad lod1Distance';
    else if (raw.collision !== undefined && !isRing(raw.collision)) why = 'bad collision outline';
    if (why) {
      dropped.push(`${id}: ${why}`);
      continue;
    }
    seen.add(id);
    props.push({ ...(raw as HeroProp), name: typeof raw.name === 'string' ? raw.name : id });
  }
  return { props, dropped };
}

/**
 * Call before the world is built, so a prop that can't be drawn does not leave an invisible wall behind.
 * Returns the props whose file exists; a missing `lod1Path` is dropped from the copy.
 */
export function resolveProps(props: HeroProp[], files: FileIndex, warn: Warn = console.warn): HeroProp[] {
  const present: HeroProp[] = [];
  for (const p of props) {
    if (!exists(files, p.path)) {
      warn(`[models] prop ${p.id} (${p.name}): "${p.path}" is not in public/. Left out.`);
      continue;
    }
    if (p.lod1Path !== undefined && !exists(files, p.lod1Path)) {
      warn(`[models] prop ${p.id} (${p.name}): lod1 "${String(p.lod1Path)}" is not in public/. Using the full model at every distance.`);
      const copy = { ...p };
      delete copy.lod1Path;
      present.push(copy);
    } else {
      present.push(p);
    }
  }
  return present;
}

const lodDistance = (v: unknown, fallback: number): number => (isNum(v) && v > 0 ? v : fallback);
const reachOf = (ring: XZ[], x: number, z: number): number => ring.reduce((r, [px, pz]) => Math.max(r, Math.hypot(px - x, pz - z)), 0);

/** Everything models.ts has to draw. Call after resolveModels and resolveProps. */
export function placementsFrom(manifest: Manifest, props: HeroProp[], groundAt: (x: number, z: number) => number): Placement[] {
  const out: Placement[] = [];
  for (const e of manifest.buildings) {
    const m = e.model;
    if (!m?.path) continue;
    const [x, y, z] = e.anchor;
    out.push({
      id: e.id,
      label: `${e.id} (${e.name ?? 'unnamed'})`,
      path: m.path,
      lod1Path: m.lod1Path ?? null,
      lod1Distance: lodDistance(m.lod1Distance, BUILDING_LOD1_DISTANCE),
      x,
      y,
      z,
      rotationY: ((m.rotationYDeg ?? 0) * Math.PI) / 180,
      scale: isNum(m.scale) && m.scale > 0 ? m.scale : 1,
      radius: e.footprint.reduce((r, poly) => Math.max(r, reachOf(poly.outer, x, z)), 0),
      entry: e,
      outline: null,
    });
  }
  for (const p of props) {
    out.push({
      id: `prop:${p.id}`,
      label: `prop ${p.id} (${p.name})`,
      path: p.path,
      lod1Path: p.lod1Path ?? null,
      lod1Distance: lodDistance(p.lod1Distance, PROP_LOD1_DISTANCE),
      x: p.x,
      y: p.y ?? groundAt(p.x, p.z),
      z: p.z,
      rotationY: ((p.rotationYDeg ?? 0) * Math.PI) / 180,
      scale: 1,
      radius: p.collision ? reachOf(p.collision, p.x, p.z) : 0,
      entry: null,
      outline: p.collision ?? null,
    });
  }
  return out;
}

/** Meters from a camera to a placement: along the ground to the edge of its circle, plus the camera's height above it. */
export function distanceTo(p: Placement, cx: number, cy: number, cz: number): number {
  const along = Math.max(0, Math.hypot(cx - p.x, cz - p.z) - p.radius);
  return Math.hypot(along, cy - p.y);
}

/**
 * Which level to show: 0 = the full model, 1 = lod1. Going out, the switch waits until 5% past the distance; coming
 * back it happens at the distance itself, so standing on the line does not flicker.
 */
export function pickLod(distance: number, lod1Distance: number, current: 0 | 1): 0 | 1 {
  if (current === 0) return distance > lod1Distance * 1.05 ? 1 : 0;
  return distance < lod1Distance ? 0 : 1;
}
