/**
 * Where street furniture stands and which way it faces: map data in, a plain list out.
 * Pure: no three.js, no fetch, no randomness. The same input in any order gives the same list.
 *
 * Positions are the mapped ones (points.json; rows of bollards from the `bollard` lines in areas.json).
 * Two things are derived, because the map does not hold them:
 *   - which way a thing faces: toward the walk it stands beside;
 *   - where a bench, a bin or a bike rack stands when it was mapped on the walk's own line: beside it.
 * Lamp posts are never moved and never filtered: the Light track lights every mapped lamp at its mapped
 * place (lamps.ts), and a light without a post is worse than a post in the wrong spot.
 */
import type { AreaFeature, PathFeature, PointFeature, XZ } from '../../../shared/types';
import { pathOnGround, streetGridAngle } from '../ground/classify';
import { SURF, type SurfId } from '../ground/surfaces';
import { isLamp } from '../lamps';
import type { FurnitureItem, FurnitureKind } from './items';

/** A path further away than this (from its edge) turns nothing toward it. */
export const FACE_RANGE = 25;
/** Spacing of the hoops of one bike rack, along the model's Z. */
export const HOOP_SPACING = 0.9;
/** Hoops of a rack whose capacity is not mapped, and the most one rack gets. Two bikes lean on one hoop. */
export const HOOPS_DEFAULT = 3;
export const HOOPS_MAX = 10;
/** Wanted distance between the bollards of one mapped row. */
export const BOLLARD_SPACING = 1.5;
/** Walks wider than this (half-width, meters) are malls: what is mapped inside one stays where it is. */
export const MALL_HALF_WIDTH = 2;
/** Closer to a path's centre line than this, a point has no side of its own. */
const ON_LINE = 0.05;

/**
 * How far the middle of a thing is kept from the edge of an ordinary walk: half its depth across the walk
 * plus a hand's width. Kinds that are not listed stay exactly where they are mapped.
 */
export const WALK_CLEARANCE: Partial<Record<FurnitureKind, number>> = { bench: 0.45, waste_bin: 0.41, bike_rack: 0.53 };

export interface PlaceInput {
  points: PointFeature[];
  areas: AreaFeature[];
  paths: PathFeature[];
  /**
   * Surface id of the drawn ground under a point, or null where that is not known. A point on
   * SURF.slab stands inside a building footprint and is skipped. Without this nothing is skipped for it.
   */
  surfaceAt?: (x: number, z: number) => SurfId | null;
}

export interface PlaceReport {
  /** Mapped points and rows that were left out, by reason. */
  skipped: Record<string, number>;
  /** Things drawn with a model that only stands in for the real object, by reason. */
  standIns: Record<string, number>;
  /** Points moved off the walk they were mapped on, and the furthest one moved, in meters. */
  moved: number;
  maxMove: number;
}

export const emptyReport = (): PlaceReport => ({ skipped: {}, standIns: {}, moved: 0, maxMove: 0 });

const WALKS = new Set(['footway', 'path', 'pedestrian', 'cycleway', 'bridleway', 'track']);
const NOT_A_WAY = new Set(['steps', 'elevator', 'corridor', 'platform', 'proposed', 'construction', 'via_ferrata']);
const DEG = 180 / Math.PI;

const byId = <T extends { id: string }>(a: T, b: T): number => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
const round = (v: number, digits: number): number => {
  const k = 10 ** digits;
  const r = Math.round(v * k) / k;
  return r === 0 ? 0 : r; // no negative zero in the output
};

/** Compass bearing in [0, 360) of a direction in (x, z): north is -Z, east is +X. */
export function bearingOf(dx: number, dz: number): number {
  const b = round(Math.atan2(dx, -dz) * DEG, 2) % 360;
  return b < 0 ? b + 360 : b;
}

/** Unit vector in (x, z) of a compass bearing in degrees. */
export function directionOf(bearing: number): [number, number] {
  const r = bearing / DEG;
  return [Math.sin(r), -Math.cos(r)];
}

/** The same line the other way round counts as the same direction: fold a bearing into [0, 180). */
const foldLine = (bearing: number): number => (bearing >= 180 ? round(bearing - 180, 2) : bearing);

/** Of the two normals of a direction, the one that points more to the south (+Z); east breaks a tie. */
function southernNormal(tx: number, tz: number): [number, number] {
  const ax = -tz;
  const az = tx;
  if (az > 1e-9) return [ax, az];
  if (az < -1e-9) return [-ax, -az];
  return ax >= 0 ? [ax, az] : [-ax, -az];
}

interface Segments {
  /** Per segment: ax, az, bx, bz, half-width, 1 if `a` is the first point of its path, 1 if `b` is the last. */
  data: Float64Array;
  count: number;
}

interface Near {
  /** Distance to the centre line and to the nearest edge (0 when inside the path's width). */
  dist: number;
  edge: number;
  /** Nearest point on the centre line. */
  qx: number;
  qz: number;
  /** Unit direction of the segment there. */
  tx: number;
  tz: number;
  half: number;
  /** The nearest point is the very start or end of the path and the asker lies beyond it. */
  pastEnd: boolean;
}

const STRIDE = 7;

function segmentsOf(paths: PathFeature[]): Segments {
  const out: number[] = [];
  for (const p of paths) {
    const half = Math.max(0.3, (Number.isFinite(p.width) ? p.width : 1.5) / 2);
    const pts = p.points;
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1]!;
      const b = pts[i]!;
      if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6) continue;
      out.push(a[0], a[1], b[0], b[1], half, i === 1 ? 1 : 0, i === pts.length - 1 ? 1 : 0);
    }
  }
  return { data: new Float64Array(out), count: out.length / STRIDE };
}

/** The path nearest to a point by its edge, then by its centre line, then by the order of the list. */
function nearest(segs: Segments, x: number, z: number, range: number): Near | null {
  const d = segs.data;
  let best = -1;
  let bestEdge = Infinity;
  let bestDist = Infinity;
  let bestT = 0;
  for (let s = 0; s < segs.count; s++) {
    const o = s * STRIDE;
    const ax = d[o]!;
    const az = d[o + 1]!;
    const ex = d[o + 2]! - ax;
    const ez = d[o + 3]! - az;
    const raw = ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez);
    const t = raw < 0 ? 0 : raw > 1 ? 1 : raw;
    const dist = Math.hypot(x - (ax + ex * t), z - (az + ez * t));
    const edge = Math.max(0, dist - d[o + 4]!);
    if (edge > range) continue;
    if (edge < bestEdge || (edge === bestEdge && dist < bestDist)) {
      best = s;
      bestEdge = edge;
      bestDist = dist;
      bestT = raw;
    }
  }
  if (best < 0) return null;
  const o = best * STRIDE;
  const ax = d[o]!;
  const az = d[o + 1]!;
  const ex = d[o + 2]! - ax;
  const ez = d[o + 3]! - az;
  const len = Math.hypot(ex, ez);
  const t = bestT < 0 ? 0 : bestT > 1 ? 1 : bestT;
  const beyond = (bestT < 0 && d[o + 5] === 1 ? -bestT : bestT > 1 && d[o + 6] === 1 ? bestT - 1 : 0) * len;
  return { dist: bestDist, edge: bestEdge, qx: ax + ex * t, qz: az + ez * t, tx: ex / len, tz: ez / len, half: d[o + 4]!, pastEnd: beyond > ON_LINE };
}

function kindOf(p: PointFeature): FurnitureKind | null {
  if (isLamp(p)) return 'lamp_post';
  const t = p.tags ?? {};
  const amenity = t['amenity'];
  if (p.kind === 'bench' || amenity === 'bench') return 'bench';
  if (p.kind === 'table' || p.kind === 'picnic_table' || amenity === 'table' || t['leisure'] === 'picnic_table') return 'picnic_table';
  if (p.kind === 'waste_basket' || amenity === 'waste_basket') return 'waste_bin';
  if (p.kind === 'bike_rack' || amenity === 'bicycle_parking') return 'bike_rack';
  if (p.kind === 'bollard' || t['barrier'] === 'bollard') return 'bollard';
  return null;
}

function groundFloor(level: string | undefined): boolean {
  if (level === undefined) return true;
  return level.split(/[;,]/).some((v) => v.trim() !== '' && Number(v) === 0);
}

/** Why a mapped thing is not standing outdoors on the ground, or has no model. Null when it should be drawn. */
function whyNot(kind: FurnitureKind, tags: Record<string, string>): string | null {
  if (tags['indoor'] !== undefined && tags['indoor'] !== 'no') return 'indoor';
  if (!groundFloor(tags['level'])) return 'on another floor';
  const location = tags['location'];
  if (location === 'underground' || location === 'roof' || location === 'indoor') return 'underground or on a roof';
  if (kind === 'bike_rack') {
    const type = tags['bicycle_parking'];
    if (type === 'lockers' || type === 'shed' || type === 'building') return 'bike lockers or shed (no model)';
  }
  if (kind === 'bollard' && (tags['bollard'] === 'flexible' || tags['material'] === 'plastic')) return 'flexible lane posts (no model)';
  return null;
}

function hoopsOf(tags: Record<string, string>): number {
  const capacity = Number(tags['capacity']);
  if (!Number.isFinite(capacity) || capacity <= 0) return HOOPS_DEFAULT;
  return Math.max(1, Math.min(HOOPS_MAX, Math.ceil(capacity / 2)));
}

/**
 * Everything to draw, sorted by id. `y` is 0: the furniture system stands the items on the ground.
 * Pass a report to learn what was left out and why.
 */
export function placeFurniture(input: PlaceInput, report: PlaceReport = emptyReport()): FurnitureItem[] {
  const note = (bag: Record<string, number>, why: string): void => {
    bag[why] = (bag[why] ?? 0) + 1;
  };

  // Paths in id order, so that the nearest one never depends on the order of the file.
  const usable = input.paths.filter((p) => !NOT_A_WAY.has(p.kind) && pathOnGround(p) === null).sort(byId);
  const isCrossing = (p: PathFeature): boolean => p.tags['footway'] === 'crossing' || p.tags['cycleway'] === 'crossing' || p.tags['pedestrian'] === 'crossing';
  const walks = segmentsOf(usable.filter((p) => WALKS.has(p.kind) && !isCrossing(p)));
  const roads = segmentsOf(usable.filter((p) => !WALKS.has(p.kind)));

  // With nothing to face: along the street grid, front to its most southern direction.
  const grid = streetGridAngle(input.paths) * DEG; // counter-clockwise from east, in [0, 90)
  let gridSouth = 0;
  let southmost = -Infinity;
  for (let k = 0; k < 4; k++) {
    const b = bearingOf(...directionOf(90 - grid + k * 90));
    const south = -Math.cos(b / DEG);
    if (south > southmost + 1e-9) {
      southmost = south;
      gridSouth = b;
    }
  }

  const items: FurnitureItem[] = [];
  const add = (id: string, kind: FurnitureKind, x: number, z: number, bearing: number): void => {
    items.push({ id, kind, x: round(x, 3), z: round(z, 3), y: 0, bearing });
  };

  for (const p of input.points.slice().sort(byId)) {
    const kind = kindOf(p);
    if (!kind) continue;
    if (!Number.isFinite(p.x) || !Number.isFinite(p.z)) {
      note(report.skipped, `${kind}: no position`);
      continue;
    }
    const tags = p.tags ?? {};
    const lamp = kind === 'lamp_post';
    if (!lamp) {
      const why = whyNot(kind, tags) ?? (input.surfaceAt?.(p.x, p.z) === SURF.slab ? 'inside a building footprint' : null);
      if (why) {
        note(report.skipped, `${kind}: ${why}`);
        continue;
      }
    }

    let x = p.x;
    let z = p.z;
    // Step aside from a walk it was mapped on. Twice, for the corner where two walks meet.
    const clearance = WALK_CLEARANCE[kind];
    let across: [number, number] | null = null;
    if (clearance !== undefined) {
      for (let pass = 0; pass < 2; pass++) {
        const w = nearest(walks, x, z, clearance);
        if (!w || w.half > MALL_HALF_WIDTH || w.pastEnd || w.dist >= w.half + clearance - 1e-6) break;
        // Its own side of the walk; a point on the line itself goes to the northern side and looks south.
        let nx: number;
        let nz: number;
        if (w.dist >= ON_LINE) {
          nx = (x - w.qx) / w.dist;
          nz = (z - w.qz) / w.dist;
        } else {
          const s = southernNormal(w.tx, w.tz);
          nx = -s[0];
          nz = -s[1];
        }
        x = w.qx + nx * (w.half + clearance);
        z = w.qz + nz * (w.half + clearance);
        across = [-nx, -nz];
      }
      const moved = Math.hypot(x - p.x, z - p.z);
      if (moved > 1e-6) {
        report.moved++;
        report.maxMove = Math.max(report.maxMove, round(moved, 3));
      }
    }

    // What it turns toward: a walk in range, else a road or lane in range, else the street grid.
    const near = nearest(walks, x, z, FACE_RANGE) ?? nearest(roads, x, z, FACE_RANGE);
    let facing = gridSouth;
    let alongLine = foldLine(gridSouth);
    if (near) {
      alongLine = foldLine(bearingOf(near.tx, near.tz));
      if (across) facing = bearingOf(across[0], across[1]);
      else if (near.dist >= ON_LINE) facing = bearingOf(near.qx - x, near.qz - z);
      else facing = bearingOf(...southernNormal(near.tx, near.tz));
    }

    if (kind === 'bike_rack') {
      // One hoop per two bikes, in a row along the walk; the bikes stand across it.
      const type = tags['bicycle_parking'];
      if (type !== undefined && type !== 'stands' && type !== 'bollard') note(report.standIns, `bike_rack: "${type}" drawn as hoops`);
      const n = hoopsOf(tags);
      const [dx, dz] = directionOf(alongLine);
      for (let i = 0; i < n; i++) {
        const s = (i - (n - 1) / 2) * HOOP_SPACING;
        add(`${p.id}:${i}`, kind, x + dx * s, z + dz * s, alongLine);
      }
    } else if (kind === 'picnic_table' || kind === 'bollard') {
      add(p.id, kind, x, z, alongLine);
    } else {
      if (kind === 'bench' && (tags['backrest'] === 'no' || tags['material'] === 'stone')) note(report.standIns, 'bench: stone or backless bench drawn as the slatted bench');
      add(p.id, kind, x, z, facing);
    }
  }

  // Rows of bollards: evenly along each mapped line, both ends included.
  for (const a of input.areas.slice().sort(byId)) {
    if (a.kind !== 'bollard' && a.tags?.['barrier'] !== 'bollard') continue;
    const tags = a.tags ?? {};
    const why = whyNot('bollard', tags);
    if (why) {
      note(report.skipped, `bollard: ${why}`);
      continue;
    }
    const line: XZ[] = (a.polygon?.outer ?? []).filter((q) => Number.isFinite(q[0]) && Number.isFinite(q[1]));
    const cum = [0];
    for (let i = 1; i < line.length; i++) cum.push(cum[i - 1]! + Math.hypot(line[i]![0] - line[i - 1]![0], line[i]![1] - line[i - 1]![1]));
    const length = cum[cum.length - 1] ?? 0;
    if (line.length === 0) {
      note(report.skipped, 'bollard: no position');
      continue;
    }
    if (length < 0.3) {
      add(`${a.id}:0`, 'bollard', line[0]![0], line[0]![1], foldLine(gridSouth));
      continue;
    }
    const n = Math.max(2, Math.round(length / BOLLARD_SPACING) + 1);
    let seg = 1;
    for (let i = 0; i < n; i++) {
      const s = (length * i) / (n - 1);
      while (seg < line.length - 1 && cum[seg]! < s) seg++;
      const p0 = line[seg - 1]!;
      const p1 = line[seg]!;
      const span = cum[seg]! - cum[seg - 1]!;
      const t = span > 0 ? Math.min(1, Math.max(0, (s - cum[seg - 1]!) / span)) : 0;
      const x = p0[0] + (p1[0] - p0[0]) * t;
      const z = p0[1] + (p1[1] - p0[1]) * t;
      if (input.surfaceAt?.(x, z) === SURF.slab) {
        note(report.skipped, 'bollard: inside a building footprint');
        continue;
      }
      add(`${a.id}:${i}`, 'bollard', x, z, span > 0 ? foldLine(bearingOf(p1[0] - p0[0], p1[1] - p0[1])) : foldLine(gridSouth));
    }
  }

  return items.sort(byId);
}
