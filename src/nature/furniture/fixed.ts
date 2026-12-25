/**
 * The surveyed furniture of the campus props track, and how it joins what is placed from the map.
 *
 * public/models/nature/furniture/campus_props.json (written by labs/nature/tools/build-furniture-placements.mjs)
 * lists where mall lamps, plaza lamps, globe lamps, bollard lights, emergency phones and bins stand, and
 * which model each kind has. Those spots are drawn exactly as given: never moved, never filtered.
 * Where a surveyed thing stands, the same thing from the map is left out.
 *
 * Pure: no three.js, no fetch, no builder code. lamps.ts reads it before any ground exists.
 */
import type { PointFeature, Polygon, XZ } from '../../../shared/types';
import { LAMP_KINDS, PROP_KINDS, type FurnitureItem, type FurnitureKind } from './items';
import { toWorld } from './layout';

export const PROPS_INDEX = 'models/nature/furniture/campus_props.json';

export interface PropModel {
  files?: { lod0?: string; lod1?: string };
  /** What stands on the ground, in the model's frame: [x, z] of two corners. */
  foot?: { min?: number[]; max?: number[] };
  /** Where the light is, in the model's frame (+Y up, +Z its front). */
  light?: number[];
}

export interface PropsFile {
  /** Folder of the model files, under public/. */
  dir?: string;
  items?: unknown;
  models?: Record<string, PropModel | undefined>;
}

/** A mapped waste bin this close to a surveyed bin is that bin, and a mapped lamp this close to a surveyed lamp is that lamp. Meters. */
export const SAME_BIN = 3;
export const SAME_LAMP = 6;

const PROP_KIND_SET: ReadonlySet<string> = new Set(PROP_KINDS);
const byId = <T extends { id: string }>(a: T, b: T): number => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

/** The surveyed spots as items, sorted by id, `y` 0. Entries that make no sense are left out. */
export function surveyedItems(file: PropsFile | null | undefined): FurnitureItem[] {
  const list = Array.isArray(file?.items) ? (file.items as Partial<FurnitureItem>[]) : [];
  const seen = new Set<string>();
  const out: FurnitureItem[] = [];
  for (const it of list) {
    if (!it || typeof it.id !== 'string' || it.id === '' || seen.has(it.id)) continue;
    if (typeof it.kind !== 'string' || !PROP_KIND_SET.has(it.kind)) continue;
    const x = Number(it.x);
    const z = Number(it.z);
    const bearing = Number(it.bearing ?? 0);
    if (!Number.isFinite(x) || !Number.isFinite(z) || !Number.isFinite(bearing)) continue;
    seen.add(it.id);
    out.push({ id: it.id, kind: it.kind as FurnitureKind, x, z, y: 0, bearing });
  }
  return out.sort(byId);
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

/** True when (x, z) lies inside one of the building footprints (and not in a courtyard). */
export function insideBuilding(footprints: readonly Polygon[], x: number, z: number): boolean {
  for (const f of footprints) {
    if (!f?.outer || !inRing(f.outer, x, z)) continue;
    if (!(f.holes ?? []).some((h) => inRing(h, x, z))) return true;
  }
  return false;
}

const isBin = (p: PointFeature): boolean => p.kind === 'waste_basket' || p.tags?.['amenity'] === 'waste_basket';

/**
 * The map points that are still placed from the map once the surveyed spots are known:
 *   - a lamp inside a building footprint is left out: it is mapped on a garage's roof deck, and drawn at
 *     ground level it would stand (and shine) indoors;
 *   - a lamp or a waste bin where a surveyed lamp or bin stands is left out: the surveyed one is drawn.
 * `skipped` counts what was left out, by reason. lamps.ts and the furniture system both go through here,
 * so every lamp that lights is a lamp that is drawn.
 */
export function mappedPoints(
  points: readonly PointFeature[],
  surveyed: readonly FurnitureItem[],
  footprints: readonly Polygon[],
  isLamp: (p: PointFeature) => boolean,
): { points: PointFeature[]; skipped: Record<string, number> } {
  const lamps = surveyed.filter((i) => LAMP_KINDS.has(i.kind));
  const bins = surveyed.filter((i) => i.kind === 'precast_bin' || i.kind === 'recycling_bin');
  const near = (list: readonly FurnitureItem[], x: number, z: number, r: number): boolean => list.some((i) => (i.x - x) ** 2 + (i.z - z) ** 2 < r * r);
  const skipped: Record<string, number> = {};
  const note = (why: string): void => {
    skipped[why] = (skipped[why] ?? 0) + 1;
  };
  const ids = new Set(surveyed.map((i) => i.id));
  const kept: PointFeature[] = [];
  for (const p of points) {
    // The survey names a thing it took over from the map by its map id: no two items may share one.
    if (ids.has(p.id)) {
      note(isBin(p) ? 'waste_bin: a surveyed bin stands there' : 'mapped point: the survey has it under the same id');
      continue;
    }
    if (Number.isFinite(p.x) && Number.isFinite(p.z)) {
      if (isLamp(p)) {
        if (insideBuilding(footprints, p.x, p.z)) {
          note('lamp_post: mapped on the roof deck of a building');
          continue;
        }
        if (near(lamps, p.x, p.z, SAME_LAMP)) {
          note('lamp_post: a surveyed lamp stands there');
          continue;
        }
      } else if (isBin(p) && near(bins, p.x, p.z, SAME_BIN)) {
        note('waste_bin: a surveyed bin stands there');
        continue;
      }
    }
    kept.push(p);
  }
  return { points: kept, skipped };
}

/** Where the light of a standing model is: world (x, z) and its height above the foot. Null when the model has none. */
export function lightOf(item: { x: number; z: number; bearing: number }, model: PropModel | undefined): { x: number; z: number; height: number } | null {
  const l = model?.light;
  if (!Array.isArray(l) || l.length < 3 || !l.every((v) => Number.isFinite(v))) return null;
  const [x, z] = toWorld(item, l[0]!, l[2]!);
  return { x, z, height: l[1]! };
}
