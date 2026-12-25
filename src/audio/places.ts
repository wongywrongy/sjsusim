/**
 * What is where, as far as the ears care: streets, trees, meeting places, fountains, machines. Built once from the
 * map data (public/data), then asked "what does it sound like here?" a few times a second.
 *
 * The answer comes from a 10 m grid that is filled in around the player as needed. Each cell adds up the traffic of
 * every street sample within 260 m, ten decibels less for those behind a building. That one sum is why it is loud at
 * 4th Street, quiet in a courtyard and why the traffic comes from the right side. Pure; no Web Audio.
 */
import type { AreaFeature, Manifest, PathFeature, PointFeature, Polygon, RoadGraph, TreeRecord, XZ } from '../../shared/types';
import { Walls, distanceToRing, insidePolygon, insideRing, ringArea, ringCenter } from './geometry';
import { clamp } from './math';
import { type Street, streetsFromPaths, streetsFromRoads } from './streets';
import { SurfaceMap } from './surface';

export interface PlaceData {
  paths: readonly PathFeature[];
  areas: readonly AreaFeature[];
  points: readonly PointFeature[];
  trees: readonly TreeRecord[];
  manifest: Pick<Manifest, 'buildings'>;
  /** The shared road graph, once the nav data has it. */
  roads?: (Pick<RoadGraph, 'lanes' | 'junctions'> & Partial<Pick<RoadGraph, 'turns'>>) | null;
}

/** Somewhere people gather. `meal` places follow meal times, `study` places the library's day. */
export interface Gathering {
  name: string;
  kind: 'meal' | 'study';
  ring: readonly XZ[];
  weight: number;
}

/** A thing that makes a steady sound in one spot. */
export interface Fixture {
  id: string;
  kind: 'fountain' | 'pool' | 'air' | 'plant';
  name: string;
  x: number;
  y: number;
  z: number;
  /** Meters from the middle to the edge; inside it the sound is at full level. */
  radius: number;
}

export interface PlaceInfo {
  /** Traffic heard here in dB, 0 = at the kerb of 4th Street in its busiest hour. */
  trafficDb: number;
  /** Which way it comes from (x, z). Length 0 = all around, 1 = one side. */
  trafficX: number;
  trafficZ: number;
  /** Share of the horizon not blocked by a building within 40 m: 0 a courtyard, 1 an open lawn. */
  open: number;
  /** Leaves around: 0 none, 1 under a dense group of trees. */
  trees: number;
  treesX: number;
  treesZ: number;
  /** Share of lawn and planting within 25 m. */
  green: number;
  /** Closeness to where people sit and eat, and to the library's doors and terraces. */
  meal: number;
  study: number;
}

export const emptyPlace = (): PlaceInfo => ({ trafficDb: -30, trafficX: 0, trafficZ: 0, open: 1, trees: 0, treesX: 0, treesZ: 0, green: 0, meal: 0, study: 0 });

// ---------- gatherings and fixtures ----------

export function buildGatherings(data: PlaceData): Gathering[] {
  const out: Gathering[] = [];
  for (const a of data.areas) {
    if (a.kind !== 'outdoor_seating' || a.line) continue;
    const name = a.name ?? '';
    // Two terraces at the King Library have no name in OSM: anything within reach of the library is its own.
    const meal = /dining|caf[eé]|food|union/i.test(name);
    out.push({ name: name || 'terrace', kind: meal ? 'meal' : 'study', ring: a.polygon.outer, weight: /dining/i.test(name) ? 1 : meal ? 0.6 : name ? 0.4 : 0.7 });
  }
  for (const b of data.manifest.buildings) {
    if (!b.campus || !b.name) continue;
    const kind = /student union|dining commons/i.test(b.name) ? 'meal' : /library/i.test(b.name) ? 'study' : null;
    if (kind) for (const f of b.footprint) out.push({ name: b.name, kind, ring: f.outer, weight: 0.8 });
  }
  return out;
}

export function buildFixtures(data: PlaceData): Fixture[] {
  const out: Fixture[] = [];
  const campus = data.areas.find((a) => a.kind === 'campus')?.polygon;
  for (const a of data.areas) {
    if (a.line || (a.kind !== 'fountain' && a.kind !== 'pool')) continue;
    // Backyard pools are private and silent.
    const [x, z] = ringCenter(a.polygon.outer);
    if (a.kind === 'pool' && (a.tags.access === 'private' || !campus || !insidePolygon(x, z, campus))) continue;
    out.push({ id: a.id, kind: a.kind, name: a.name ?? (a.kind === 'pool' ? 'Pool' : 'Fountain'), x, y: 0, z, radius: Math.sqrt(ringArea(a.polygon.outer) / Math.PI) });
  }
  for (const p of data.points) {
    if (p.kind !== 'fountain') continue;
    // The same fountain is often mapped twice, as an outline and as a point.
    const twin = out.find((f) => f.kind === 'fountain' && Math.hypot(f.x - p.x, f.z - p.z) < f.radius + 5);
    if (twin) {
      twin.y = p.y;
      if (p.name) twin.name = p.name;
    } else out.push({ id: p.id, kind: 'fountain', name: p.name ?? 'Fountain', x: p.x, y: p.y, z: p.z, radius: 2 });
  }
  // Air handlers are not mapped. Every large occupied building has them, so each gets one in the middle of its roof.
  for (const b of data.manifest.buildings) {
    if (!b.campus || !b.footprint.length) continue;
    const ring = b.footprint.reduce((best, f) => (ringArea(f.outer) > ringArea(best) ? f.outer : best), b.footprint[0]!.outer);
    const area = ringArea(ring);
    const [x, z] = ringCenter(ring);
    if (/cogeneration|central plant/i.test(b.name ?? '')) out.push({ id: b.id, kind: 'plant', name: b.name!, x, y: b.baseY + 3, z, radius: Math.sqrt(area / Math.PI) * 0.8 });
    else if (area > 700 && b.height > 5.5 && b.name && !/garage|memorial|yard/i.test(b.name)) out.push({ id: b.id, kind: 'air', name: `${b.name}, roof`, x, y: b.baseY + b.height, z, radius: Math.sqrt(area / Math.PI) * 0.35 });
  }
  return out;
}

// ---------- the grid ----------

const CELL = 10;
const REACH = 260;
const SAMPLE = 14;
/** What is left of a sound that has to go around or over a building: -10 dB. */
const BEHIND = 0.1;
/** Energy at the kerb of 4th Street, 5 m from the middle, in its busiest hour, by the same sum. */
const KERB = 0.33;
const FIELDS = 11;

function streetsOf(data: PlaceData): Street[] {
  const lanes = data.roads?.lanes.length ? streetsFromRoads(data.roads) : [];
  return lanes.length ? lanes : streetsFromPaths(data.paths);
}
const wallsOf = (data: PlaceData): Walls => new Walls(data.manifest.buildings.filter((b) => b.height > 3.5 && b.kind !== 'roof').flatMap((b) => b.footprint));

export class Places {
  readonly streets: Street[];
  readonly surface: SurfaceMap;
  readonly walls: Walls;
  readonly gatherings: Gathering[];
  readonly fixtures: Fixture[];
  /** x, y of the crown, z, crown radius per tree. */
  readonly trees: Float32Array;
  readonly campus: Polygon | null;
  private readonly samples: Float32Array;
  private readonly cells = new Map<number, Float32Array>();
  /** How many cells have been worked out, for the lab. */
  get cellCount(): number {
    return this.cells.size;
  }

  /** The same as the constructor, with a pause after each costly part, so that no frame has to wait for all of it. */
  static async spread(data: PlaceData, pause: () => Promise<void>): Promise<Places> {
    const streets = streetsOf(data);
    await pause();
    const surface = new SurfaceMap(data.paths, data.areas);
    await pause();
    const walls = wallsOf(data);
    await pause();
    return new Places(data, { streets, surface, walls });
  }

  constructor(data: PlaceData, parts?: { streets: Street[]; surface: SurfaceMap; walls: Walls }) {
    this.streets = parts?.streets ?? streetsOf(data);
    this.surface = parts?.surface ?? new SurfaceMap(data.paths, data.areas);
    this.walls = parts?.walls ?? wallsOf(data);
    this.gatherings = buildGatherings(data);
    this.fixtures = buildFixtures(data);
    this.campus = data.areas.find((a) => a.kind === 'campus')?.polygon ?? null;
    this.trees = new Float32Array(data.trees.length * 4);
    data.trees.forEach((t, i) => this.trees.set([t.x, t.y + t.height * 0.7, t.z, t.crownRadius], i * 4));
    const samples: number[] = [];
    for (const s of this.streets) {
      for (let i = 0; i < s.segments.length; i += 4) {
        const [ax, az, bx, bz] = [s.segments[i]!, s.segments[i + 1]!, s.segments[i + 2]!, s.segments[i + 3]!];
        const len = Math.hypot(bx - ax, bz - az);
        const n = Math.max(1, Math.round(len / SAMPLE));
        for (let k = 0; k < n; k++) samples.push(ax + ((bx - ax) * (k + 0.5)) / n, az + ((bz - az) * (k + 0.5)) / n, ((s.flow / 1000) * len) / n);
      }
    }
    this.samples = Float32Array.from(samples);
  }

  onCampus(x: number, z: number): boolean {
    return this.campus !== null && insidePolygon(x, z, this.campus);
  }

  /**
   * What it is like at a point, blended between the four nearest cells. `fresh` limits how many cells may be worked
   * out in this call; the others are left out of the blend until next time, so a frame never pays for four at once.
   */
  info(x: number, z: number, out: PlaceInfo, fresh = 4): PlaceInfo {
    const gx = x / CELL - 0.5;
    const gz = z / CELL - 0.5;
    const ix = Math.floor(gx);
    const iz = Math.floor(gz);
    const fx = gx - ix;
    const fz = gz - iz;
    sum.fill(0);
    let total = 0;
    // Nearest corner first, so the one that matters most is never the one left out.
    const nx = fx > 0.5 ? 1 : 0;
    const nz = fz > 0.5 ? 1 : 0;
    for (let k = 0; k < 4; k++) {
      const cx = k & 1 ? 1 - nx : nx;
      const cz = k & 2 ? 1 - nz : nz;
      const w = (cx ? fx : 1 - fx) * (cz ? fz : 1 - fz);
      if (w < 1e-4) continue;
      const key = (ix + cx + 4096) * 8192 + (iz + cz + 4096);
      let cell = this.cells.get(key);
      if (!cell) {
        if (fresh <= 0) continue;
        fresh--;
        cell = this.measure((ix + cx + 0.5) * CELL, (iz + cz + 0.5) * CELL);
        this.cells.set(key, cell);
      }
      total += w;
      for (let i = 0; i < FIELDS; i++) sum[i]! += cell[i]! * w;
    }
    if (total === 0) return out;
    const f = (i: number): number => sum[i]! / total;
    const energy = Math.max(f(0), 1e-6);
    out.trafficDb = 10 * Math.log10(energy / KERB);
    out.trafficX = f(1) / energy;
    out.trafficZ = f(2) / energy;
    out.open = f(3);
    const leaves = f(4);
    out.trees = clamp(leaves, 0, 1);
    out.treesX = leaves > 1e-3 ? f(5) / leaves : 0;
    out.treesZ = leaves > 1e-3 ? f(6) / leaves : 0;
    out.green = f(7);
    out.meal = f(8);
    out.study = f(9);
    return out;
  }

  /** One cell, from scratch. */
  private measure(x: number, z: number): Float32Array {
    const out = new Float32Array(FIELDS);
    const s = this.samples;
    for (let i = 0; i < s.length; i += 3) {
      const dx = s[i]! - x;
      const dz = s[i + 1]! - z;
      const d2 = dx * dx + dz * dz;
      if (d2 > REACH * REACH) continue;
      let e = s[i + 2]! / (d2 + 16);
      if (d2 > 36 && this.walls.between(x, z, s[i]!, s[i + 1]!)) e *= BEHIND;
      const d = Math.sqrt(d2) + 4;
      out[0]! += e;
      out[1]! += (e * dx) / d;
      out[2]! += (e * dz) / d;
    }
    // The horizon: 16 lines of 40 m.
    let clear = 0;
    for (let k = 0; k < 16; k++) {
      const a = (k / 16) * 2 * Math.PI;
      if (!this.walls.between(x, z, x + Math.sin(a) * 40, z + Math.cos(a) * 40)) clear++;
    }
    out[3] = clear / 16;
    // Leaves: crown area over distance squared.
    const t = this.trees;
    for (let i = 0; i < t.length; i += 4) {
      const dx = t[i]! - x;
      const dz = t[i + 2]! - z;
      const d2 = dx * dx + dz * dz;
      if (d2 > 2500) continue;
      const e = (t[i + 3]! * t[i + 3]!) / (d2 + 60) / 1.6;
      const d = Math.sqrt(d2) + 6;
      out[4]! += e;
      out[5]! += (e * dx) / d;
      out[6]! += (e * dz) / d;
    }
    let green = 0;
    for (let k = 0; k < 12; k++) {
      const a = (k / 12) * 2 * Math.PI;
      const r = k % 2 ? 9 : 22;
      const surf = this.surface.at(x + Math.sin(a) * r, z + Math.cos(a) * r);
      if (surf === 'grass' || surf === 'dirt') green++;
    }
    out[7] = green / 12;
    for (const g of this.gatherings) {
      const d = insideRing(x, z, g.ring) ? 0 : distanceToRing(x, z, g.ring);
      if (d > 120) continue;
      const v = g.weight / (1 + (d / 13) ** 2);
      const i = g.kind === 'meal' ? 8 : 9;
      out[i] = Math.max(out[i]!, v);
    }
    return out;
  }
}
const sum = new Float32Array(FIELDS);
