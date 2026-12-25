/** The map's arithmetic: turning, names, fitting text into a footprint. Pure, no DOM. */
import type { AreaFeature, BuildingEntry, PathFeature, PointFeature, Polygon, XZ } from '../../shared/types';

const RAD = Math.PI / 180;

/**
 * Streets around campus run 30.5 degrees off true north (measured from paths.json). The map is turned clockwise by that
 * much, so 4th Street stands upright on the left and San Fernando Street lies along the top, as on the campus' own maps.
 */
export const GRID_DEG = 30.5;
const C = Math.cos(GRID_DEG * RAD);
const N = Math.sin(GRID_DEG * RAD);

/** World meters to map meters: right and down on the sheet. */
export const turn = (x: number, z: number): XZ => [x * C - z * N, x * N + z * C];
export const unturn = (u: number, v: number): XZ => [u * C + v * N, v * C - u * N];
/** A compass heading in radians as an angle on the sheet, clockwise from up. */
export const onSheet = (yaw: number): number => yaw + GRID_DEG * RAD;

/** Compass heading in radians from one point to another: 0 north, a quarter turn is east. */
export const headingTo = (x: number, z: number, tx: number, tz: number): number => Math.atan2(tx - x, z - tz);
/** Which eighth of a circle, 0 to 7, clockwise from straight ahead (or from north). */
export const eighth = (angle: number): number => ((Math.round(angle / (45 * RAD)) % 8) + 8) % 8;

export function inRing(x: number, y: number, ring: XZ[]): boolean {
  let odd = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i]!;
    const b = ring[j]!;
    if (a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0]) odd = !odd;
  }
  return odd;
}
export const inPolygon = (x: number, y: number, p: Polygon): boolean => inRing(x, y, p.outer) && !p.holes?.some((r) => inRing(x, y, r));

/** Distance from a point to a line through `pts`. */
export function toLine(x: number, y: number, pts: XZ[], closed: boolean): number {
  let best = Infinity;
  for (let i = closed ? 0 : 1; i < pts.length; i++) {
    const [ax, ay] = pts[(i || pts.length) - 1]!;
    const [bx, by] = pts[i]!;
    const [dx, dy] = [bx - ax, by - ay];
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    best = Math.min(best, Math.hypot(ax + t * dx - x, ay + t * dy - y));
  }
  return best;
}

// ---------- names ----------

/** What people on campus say. The official name from the map stays in the directory as a second line. */
const COMMON: Record<string, string> = {
  w25774796: 'King Library',
  r22601: 'Engineering',
  w25774831: 'Student Union',
  w411542659: 'Clark Hall',
  w1078136775: 'Recreation and Aquatic Center',
  w1078071070: 'Interdisciplinary Science',
  w649334874: 'Uchida Hall',
  w25775903: 'Technology Services',
  w25774774: 'Administration',
  w25774674: 'Central Classrooms',
  w25774737: 'Industrial Studies',
  w25774765: 'West Garage',
  w25774762: 'South Garage',
  w25774697: 'Cogeneration Plant',
};
export const commonName = (b: { id: string; name?: string | null }): string => COMMON[b.id] ?? b.name ?? '';

/** Street names as the signs have them: "S 7th St". */
export const streetName = (name: string): string =>
  name.replace(/^(North|South|East|West) /, (d) => `${d[0]} `).replace(/ (Street|Avenue|Boulevard|Drive|Place)$/, (_, t: string) => ({ Street: ' St', Avenue: ' Ave', Boulevard: ' Blvd', Drive: ' Dr', Place: ' Pl' })[t]!);

/**
 * What one sheet of the map is drawn from. The campus is one sheet. A floor of a building is another: its rooms as named
 * areas, its corridors as paths, and `level` set to the floor's id, so only markers and route legs of that floor show.
 */
export interface MapSource {
  level?: string;
  buildings: BuildingEntry[];
  areas: AreaFeature[];
  paths: PathFeature[];
  points: PointFeature[];
}

/** An entry of the directory. */
export interface Spot {
  id: string;
  /** Its number on the map, from 1. */
  n: number;
  name: string;
  /** The official name, when people say something shorter. */
  full: string;
  x: number;
  z: number;
  building?: BuildingEntry;
}

/** Named campus buildings and the statue, by name. */
export function directory({ buildings, points }: Pick<MapSource, 'buildings' | 'points'>): Spot[] {
  const list = buildings
    .filter((b) => b.campus && b.name)
    .map((b): Omit<Spot, 'n'> => ({ id: b.id, name: commonName(b), full: commonName(b) === b.name ? '' : b.name!, x: b.anchor[0], z: b.anchor[2], building: b }));
  for (const p of points) if (p.kind === 'statue' && p.name) list.push({ id: p.id, name: p.name, full: '', x: p.x, z: p.z });
  return list.sort((a, b) => a.name.localeCompare(b.name, 'en', { numeric: true })).map((s, i) => ({ ...s, n: i + 1 }));
}

const GROUNDS = new Set(['grass', 'garden', 'pedestrian', 'outdoor_seating', 'pitch', 'park', 'pool', 'playground']);

/** Where a point is, in words: a named lawn or walk it stands on, or the building it is next to. */
export function placeAt(x: number, z: number, src: MapSource): { name: string; near: boolean } | null {
  for (const a of src.areas) if (a.name && !a.line && GROUNDS.has(a.kind) && inPolygon(x, z, a.polygon)) return { name: a.name, near: false };
  let best: { name: string; near: boolean } | null = null;
  let d = 45;
  for (const b of src.buildings) {
    if (!b.name || Math.hypot(b.anchor[0] - x, b.anchor[2] - z) > 250) continue;
    for (const p of b.footprint) {
      if (inPolygon(x, z, p)) return { name: commonName(b), near: false };
      const far = toLine(x, z, p.outer, true);
      if (far < d) [d, best] = [far, { name: commonName(b), near: true }];
    }
  }
  if (d > 6) for (const w of src.paths) if (w.name && w.points.length > 1 && toLine(x, z, w.points, false) < w.width / 2 + 2) return { name: w.name, near: false };
  return best;
}

/** "1,450 ft" or, from half a mile, "0.6 mi" where people measure that way, "440 m" elsewhere. */
export function distance(m: number, locale: string, unit: { feet: string; miles: string; meters: string }): string {
  const put = (text: string, n: number, digits = 0) => text.replace('{n}', n.toLocaleString(locale, { maximumFractionDigits: digits }));
  if (!/-(US|LR|MM)$/i.test(locale) && locale.toLowerCase() !== 'en') return put(unit.meters, Math.max(5, Math.round(m / 10) * 10));
  const ft = m * 3.28084;
  return ft < 2640 ? put(unit.feet, Math.max(20, Math.round(ft / 50) * 50)) : put(unit.miles, ft / 5280, 1);
}

// ---------- fitting a name into a footprint ----------

/** Smallest max(|x|, |y|) along a segment: how far a square around the origin can grow before touching it. */
function squareGap(x1: number, y1: number, x2: number, y2: number): number {
  let best = Math.min(Math.max(Math.abs(x1), Math.abs(y1)), Math.max(Math.abs(x2), Math.abs(y2)));
  const dx = x2 - x1;
  const dy = y2 - y1;
  for (const t of [(y1 - x1) / (dx - dy), -(x1 + y1) / (dx + dy)]) if (t > 0 && t < 1) best = Math.min(best, Math.max(Math.abs(x1 + t * dx), Math.abs(y1 + t * dy)));
  return best;
}

export interface Fit {
  lines: string[];
  /** Center on the sheet, in map meters. */
  u: number;
  v: number;
  /** The largest letter size that fits, in meters. */
  em: number;
}

/** Where in a shape a text block of `w` by `h` ems can be largest. Rings are in map meters; the first is the outline. */
export function roomFor(rings: XZ[][], lines: string[], w: number, h: number, steps = 13): Fit {
  const xs = rings[0]!.map((p) => p[0]);
  const ys = rings[0]!.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const fit: Fit = { lines, u: (x0 + x1) / 2, v: (y0 + y1) / 2, em: 0 };
  const mid = [fit.u, fit.v];
  for (let i = 0; i < steps; i++) {
    for (let j = 0; j < steps; j++) {
      const u = x0 + ((i + 0.5) / steps) * (x1 - x0);
      const v = y0 + ((j + 0.5) / steps) * (y1 - y0);
      if (!inRing(u, v, rings[0]!) || rings.some((r, k) => k > 0 && inRing(u, v, r))) continue;
      let em = Infinity;
      for (const r of rings) {
        for (let a = r.length - 1, b = 0; b < r.length && em > fit.em; a = b++) em = Math.min(em, squareGap(((r[a]![0] - u) * 2) / w, ((r[a]![1] - v) * 2) / h, ((r[b]![0] - u) * 2) / w, ((r[b]![1] - v) * 2) / h));
      }
      // Among equal rooms, the one nearest the middle looks right.
      em *= 1 - 0.0004 * Math.hypot(u - mid[0]!, v - mid[1]!);
      if (em > fit.em) Object.assign(fit, { u, v, em });
    }
  }
  return fit;
}

/** Split a name into `count` lines as evenly as it goes. */
export function breakName(name: string, count: number, width: (text: string) => number): string[] | null {
  const words = name.split(' ');
  if (count > words.length) return null;
  if (count === 1) return [name];
  let best: string[] | null = null;
  let least = Infinity;
  for (let i = 1; i <= words.length - count + 1; i++) {
    const head = words.slice(0, i).join(' ');
    const rest = breakName(words.slice(i).join(' '), count - 1, width);
    if (!rest) continue;
    const w = Math.max(width(head), ...rest.map(width));
    if (w < least) [least, best] = [w, [head, ...rest]];
  }
  return best;
}
