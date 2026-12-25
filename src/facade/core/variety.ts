/**
 * Wall colours across a whole manifest, so that no two neighbours look alike.
 *
 * One building cannot know what stands next to it, so `buildFacade` alone only varies a street: a
 * building whose wall is free (`freeWall()`: the manifest gives it nothing but the default of its
 * kind) picks from its own seed. This pass looks at all of them together and hands back the wall
 * each free building should get; pass it on as `FacadeOptions.wall`.
 *
 * Plain data in, plain data out, and the same manifest always gives the same map: buildings are
 * taken largest first and by id, and every choice comes from the building's own seed.
 */
import type { BuildingEntry } from '../../../shared/types';
import { distPointSeg } from './geom';
import { SAME_COLOR, colorDistance, parseHexColor } from './palette';
import { planBuilding } from './plan';
import { wallChoices } from './styles';

export interface WallColorOptions {
  /** Outline to outline, meters: two blocks closer than this are neighbours (across a street counts). Default 40. */
  reach?: number;
  /** The same where one of the two is a house: only the houses right beside a block count. Default 12. */
  houseReach?: number;
}

export interface WallNeighbours {
  /** Building id -> wall material key, for every building whose wall is free. */
  walls: Map<string, string>;
  /** Free buildings for which every colour of the palette was taken by a neighbour; they got the one furthest from all of them. */
  crowded: string[];
}

type Ring = (readonly [number, number])[];

interface Site {
  id: string;
  /** Outer rings, world x and z. */
  rings: Ring[];
  x0: number; x1: number; z0: number; z1: number;
  area: number;
  house: boolean;
  free: boolean;
  /** As built. */
  wall: string;
  choices: string[];
}

/**
 * Every generated building that counts as a neighbour, planned. Left out: buildings drawn from a model
 * (the kit does not know their colours) and the small things, sheds, canopies and kiosks.
 */
function survey(entries: readonly BuildingEntry[], walls: ReadonlyMap<string, string> | null): Site[] {
  const sites: Site[] = [];
  for (const e of entries) {
    if (!e || e.model?.path) continue;
    const id = String(e.id);
    let plan;
    try {
      const wall = walls?.get(id);
      plan = planBuilding(e, wall === undefined ? { lod: 2 } : { lod: 2, wall });
    } catch {
      plan = null;
    }
    if (!plan) continue;
    const key = plan.spec.key;
    if (key === 'shed' || key === 'canopy' || key === 'kiosk') continue;
    const rings: Ring[] = [];
    let x0 = Infinity; let x1 = -Infinity; let z0 = Infinity; let z1 = -Infinity;
    for (const p of e.footprint ?? []) {
      const ring: Ring = [];
      for (const q of p?.outer ?? []) {
        const x = Number(q?.[0]);
        const z = Number(q?.[1]);
        if (!Number.isFinite(x) || !Number.isFinite(z)) continue;
        ring.push([x, z]);
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (z < z0) z0 = z;
        if (z > z1) z1 = z;
      }
      if (ring.length >= 3) rings.push(ring);
    }
    if (rings.length === 0) continue;
    sites.push({
      id, rings, x0, x1, z0, z1, area: plan.dims.area, house: key === 'house', free: plan.wallFree, wall: plan.spec.wall,
      choices: plan.wallFree ? wallChoices(key, plan.rng.fork('wall')) : [],
    });
  }
  return sites;
}

/** Outline to outline. Outlines that cross are not looked for: buildings do not overlap, and a few centimeters of overlap still read as 0. */
function gap(a: Site, b: Site): number {
  let best = Infinity;
  for (const [from, to] of [[a, b], [b, a]] as const) {
    for (const ra of from.rings) {
      for (const p of ra) {
        for (const rb of to.rings) {
          const n = rb.length;
          for (let i = 0; i < n; i++) {
            const q = rb[i] as readonly [number, number];
            const r = rb[(i + 1) % n] as readonly [number, number];
            const d = distPointSeg(p[0], p[1], q[0], q[1], r[0], r[1]);
            if (d < best) best = d;
          }
        }
      }
    }
  }
  return best;
}

function neighbours(a: Site, b: Site, opts: WallColorOptions): boolean {
  const r = a.house || b.house ? (opts.houseReach ?? 12) : (opts.reach ?? 40);
  if (b.x0 - a.x1 > r || a.x0 - b.x1 > r || b.z0 - a.z1 > r || a.z0 - b.z1 > r) return false;
  return gap(a, b) <= r;
}

/** The wall of every free building in the manifest, with the neighbours taken into account. */
export function wallNeighbours(entries: readonly BuildingEntry[], opts: WallColorOptions = {}): WallNeighbours {
  const sites = survey(entries, null);
  // Largest first: the big blocks keep their own pick, the small ones give way.
  const free = sites.filter((s) => s.free).sort((a, b) => b.area - a.area || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  const settled = sites.filter((s) => !s.free);
  const walls = new Map<string, string>();
  const crowded: string[] = [];
  for (const s of free) {
    const near: string[] = [];
    for (const o of settled) if (neighbours(s, o, opts)) near.push(o.wall);
    let pick: string | null = null;
    let bestKey = s.choices[0] as string;
    let bestGap = -1;
    for (const c of s.choices) {
      let d = Infinity;
      for (const w of near) d = Math.min(d, colorDistance(c, w));
      if (d >= SAME_COLOR) {
        pick = c;
        break;
      }
      if (d > bestGap) {
        bestGap = d;
        bestKey = c;
      }
    }
    if (pick === null) {
      pick = bestKey;
      crowded.push(s.id);
    }
    s.wall = pick;
    walls.set(s.id, pick);
    settled.push(s);
  }
  return { walls, crowded };
}

/** Building id -> wall material key for every free building: `buildFacade(entry, { lod, wall: map.get(entry.id) })`. */
export function wallColors(entries: readonly BuildingEntry[], opts: WallColorOptions = {}): Map<string, string> {
  return wallNeighbours(entries, opts).walls;
}

/**
 * For checks: the pairs of neighbours, at least one of them with a free wall, whose walls as built read as
 * the same colour. `walls` is what `wallColors()` returned; without it every building has its own pick.
 */
export function sameWallPairs(entries: readonly BuildingEntry[], walls: ReadonlyMap<string, string> | null = null, opts: WallColorOptions = {}): [string, string][] {
  const sites = survey(entries, walls);
  const pairs: [string, string][] = [];
  for (let i = 0; i < sites.length; i++) {
    const a = sites[i] as Site;
    for (let j = i + 1; j < sites.length; j++) {
      const b = sites[j] as Site;
      if (!a.free && !b.free) continue;
      if (colorDistance(a.wall, b.wall) >= SAME_COLOR) continue;
      if (neighbours(a, b, opts)) pairs.push([a.id, b.id]);
    }
  }
  return pairs;
}

/**
 * Roof colours measured from above, by building id, out of a file like data/derived/roof_colors.json
 * (`{ "<id>": { "srgb": "#rrggbb", "confidence": "high" | "low", ... } }`): pass each on as
 * `FacadeOptions.roofColor`, or write it into the manifest entry as a top-level `roofColor`.
 * Only the measurements marked "high" are taken; a plain `{ "<id>": "#rrggbb" }` is read as well.
 * Anything else in the file is skipped, and a file that is no object gives an empty map.
 */
export function roofColorsFrom(file: unknown): Map<string, string> {
  const out = new Map<string, string>();
  if (!file || typeof file !== 'object' || Array.isArray(file)) return out;
  for (const [id, v] of Object.entries(file as Record<string, unknown>)) {
    let hex: unknown = v;
    if (v && typeof v === 'object') {
      const rec = v as { srgb?: unknown; confidence?: unknown };
      if (rec.confidence !== 'high') continue;
      hex = rec.srgb;
    }
    const c = parseHexColor(hex);
    if (c !== null) out.set(id, `#${c.toString(16).padStart(6, '0')}`);
  }
  return out;
}
