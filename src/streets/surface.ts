/**
 * Where the asphalt is: the outline of every street, curb line to curb line, from the lanes in roads.json.
 *
 * The ground system (src/nature/ground) draws what this returns, so street, curb and sidewalk stay one surface with no
 * overlaps. Pure data in and out, no three.js, no DOM, so it runs in Node too.
 *
 * Each street gets a left and a right curb line: the measured one from curbs.json (the lidar terrain shows both gutters
 * of nearly every block), or half the width in paths.json where there is none; never closer than its lanes and the
 * parked cars beside them. Then the strips are joined and the inner corners rounded to a real curb radius.
 */
import { ClipType, EndType, FillRule, JoinType, PolyTree64, area, booleanOpWithPolyTree, inflatePaths, union, type Path64, type PolyPath64, type Paths64 } from 'clipper2-ts';
import type { GameContext, PathFeature, Polygon, RoadGraph, XZ } from '../../shared/types';
import curbs from './curbs.json';
import islands from './islands.json';
import { loadRoads, loadWalk } from './data';

export const MEASURED = curbs as unknown as MeasuredCurbs;

/** A cut in the curb where a crosswalk meets the sidewalk. */
export interface CurbRamp {
  /** Middle of the ramp, on the curb line. */
  x: number;
  z: number;
  /** Unit vector from the street up to the sidewalk. */
  ux: number;
  uz: number;
  width: number;
  /** Meters from the curb line to where the sidewalk is level again. */
  depth: number;
  flare: number;
}

export interface StreetSurface {
  /** Carriageway outlines in world meters. They replace every street in `ways`. */
  roads: Polygon[];
  /** Ids in paths.json that `roads` covers. */
  ways: string[];
  ramps: CurbRamp[];
}

/** Meters from the middle line of a way to its curbs, seen in the direction the way was drawn. */
export type CurbLines = Record<string, [left: number, right: number]>;
/** curbs.json: the same, measured (labs/streets/tools/fit_curbs.py). null = not readable there. */
export type MeasuredCurbs = Record<string, [left: number | null, right: number | null]>;

export const STREET_KINDS = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'road', 'busway']);

const SCALE = 1000;
/** Curb radius at street corners, meters. */
const CORNER = 4.5;
/** Half a parked car's strip, and the strip of concrete between the last lane and the curb where nobody parks. */
const HALF_PARKING = 1.2;
const GUTTER = 0.3;
/** A hole in the asphalt smaller than this (m2) is a gap between strips, not an island. */
const MIN_ISLAND = 12;

const toPath = (ring: XZ[]): Path64 => ring.map(([x, z]) => ({ x: Math.round(x * SCALE), y: Math.round(-z * SCALE) }));
const toRing = (path: Path64): XZ[] => path.map((p) => [p.x / SCALE, -p.y / SCALE]);

/** Distance to the right of a polyline (negative: left), seen along its direction. */
export function offsetFrom(line: XZ[], x: number, z: number): number {
  let best = Infinity;
  let off = 0;
  for (let i = 1; i < line.length; i++) {
    const [ax, az] = line[i - 1]!;
    const dx = line[i]![0] - ax;
    const dz = line[i]![1] - az;
    const len = Math.hypot(dx, dz);
    if (len < 1e-6) continue;
    const t = Math.min(1, Math.max(0, ((x - ax) * dx + (z - az) * dz) / (len * len)));
    const d = Math.hypot(x - ax - dx * t, z - az - dz * t);
    if (d < best) {
      best = d;
      off = ((z - az) * dx - (x - ax) * dz) / len;
    }
  }
  return off;
}

/** The polyline moved `d` meters to its right, corners mitred. */
export function offsetLine(line: XZ[], d: number): XZ[] {
  const n: XZ[] = [];
  const pts = line.filter((p, i) => i === 0 || Math.hypot(p[0] - line[i - 1]![0], p[1] - line[i - 1]![1]) > 1e-4);
  for (let i = 1; i < pts.length; i++) {
    const dx = pts[i]![0] - pts[i - 1]![0];
    const dz = pts[i]![1] - pts[i - 1]![1];
    const len = Math.hypot(dx, dz);
    n.push([-dz / len, dx / len]);
  }
  if (!n.length) return pts;
  return pts.map((p, i) => {
    const a = n[Math.max(0, i - 1)]!;
    const b = n[Math.min(n.length - 1, i)]!;
    const mx = a[0] + b[0];
    const mz = a[1] + b[1];
    const k = Math.min(2, 2 / Math.max(0.2, mx * mx + mz * mz));
    return [p[0] + mx * k * d, p[1] + mz * k * d];
  });
}

const median = (v: number[]): number => v.sort((a, b) => a - b)[v.length >> 1]!;

/** Curb lines of every street on the ground, from its width, its lanes and its parked cars. */
export function curbLines(graph: RoadGraph, paths: PathFeature[], measured: MeasuredCurbs = {}): CurbLines {
  const out: CurbLines = {};
  const lanes = new Map<string, RoadGraph['lanes']>();
  for (const l of graph.lanes) (lanes.get(l.way) ?? lanes.set(l.way, []).get(l.way)!).push(l);
  const parked = new Map<string, RoadGraph['parking']>();
  for (const s of graph.parking) {
    if (s.kind !== 'curb') continue;
    const way = s.id.split('.')[0]!;
    (parked.get(way) ?? parked.set(way, []).get(way)!).push(s);
  }
  for (const p of paths) {
    const t = p.tags;
    if (!STREET_KINDS.has(p.kind) || p.points.length < 2) continue;
    if ((t['tunnel'] ?? 'no') !== 'no' || (t['bridge'] ?? 'no') !== 'no' || (t['layer'] !== undefined && Number(t['layer']) !== 0)) continue;
    const m = measured[p.id];
    let left = m?.[0] ?? p.width / 2;
    let right = m?.[1] ?? p.width / 2;
    for (const l of lanes.get(p.id) ?? []) {
      const o = median(l.points.map(([x, z]) => offsetFrom(p.points, x, z)));
      left = Math.max(left, l.width / 2 + GUTTER - o);
      right = Math.max(right, l.width / 2 + GUTTER + o);
    }
    const sides: [number[], number[]] = [[], []];
    for (const s of parked.get(p.id) ?? []) {
      const o = offsetFrom(p.points, s.x, s.z);
      sides[o < 0 ? 0 : 1].push(Math.abs(o));
    }
    if (sides[0].length) left = Math.max(left, median(sides[0]) + HALF_PARKING);
    if (sides[1].length) right = Math.max(right, median(sides[1]) + HALF_PARKING);
    out[p.id] = [left, right];
  }
  return out;
}

export function streetSurface(graph: RoadGraph, paths: PathFeature[], measured: MeasuredCurbs = {}): StreetSurface {
  const lines = curbLines(graph, paths, measured);
  const strips: Paths64 = [];
  const streetLanes = new Set<string>();
  for (const p of paths) {
    const c = lines[p.id];
    if (!c) continue;
    // the old street keeps junctions filled and way ends joined
    for (const q of inflatePaths([toPath(p.points)], Math.min(p.width / 2, c[0], c[1]) * SCALE, JoinType.Round, EndType.Round, 2, 30)) strips.push(q);
    strips.push(toPath([...offsetLine(p.points, c[1]), ...offsetLine(p.points, -c[0]).reverse()]));
  }
  for (const l of graph.lanes) if (lines[l.way]) streetLanes.add(l.id);
  for (const t of graph.turns) {
    // straight on through a junction, at lane width: joins the wide parts of two streets across it
    if (t.kind !== 'straight' || !streetLanes.has(t.from) || !streetLanes.has(t.to) || t.points.length < 2) continue;
    for (const q of inflatePaths([toPath(t.points)], 1.8 * SCALE, JoinType.Round, EndType.Butt, 2, 30)) strips.push(q);
  }
  // self-crossing strips have either winding: give each a positive area before joining
  const joined = union(strips.map((s) => (area(s) < 0 ? s.slice().reverse() : s)), FillRule.NonZero);
  // growing and shrinking back rounds the inner corners, and only those
  const grown = inflatePaths(joined, CORNER * SCALE, JoinType.Round, EndType.Polygon, 2, 25);
  const rounded = inflatePaths(grown, -CORNER * SCALE, JoinType.Round, EndType.Polygon, 2, 25);
  const tree = new PolyTree64();
  // raised medians are not asphalt
  const raised = (islands.rings as XZ[][]).map(toPath).map((p) => (area(p) < 0 ? p.reverse() : p));
  booleanOpWithPolyTree(ClipType.Difference, rounded, raised, tree, FillRule.NonZero);
  const roads: Polygon[] = [];
  const visit = (node: PolyPath64): void => {
    for (let i = 0; i < node.count; i++) {
      const c = node.child(i);
      if (!c.isHole && c.poly && c.poly.length >= 3) {
        const holes: XZ[][] = [];
        for (let j = 0; j < c.count; j++) {
          const h = c.child(j).poly;
          if (h && Math.abs(area(h)) >= MIN_ISLAND * SCALE * SCALE) holes.push(toRing(h));
        }
        roads.push(holes.length ? { outer: toRing(c.poly), holes } : { outer: toRing(c.poly) });
      }
      visit(c);
    }
  };
  visit(tree);
  return { roads, ways: Object.keys(lines).sort(), ramps: [] };
}

/** For the ground system: call it with the paths it has already loaded. Rejects when the lanes can't be read. */
export async function loadStreetSurface(ctx: GameContext, paths: PathFeature[]): Promise<StreetSurface> {
  const [roads, walk, { curbRamps }] = await Promise.all([loadRoads(ctx), loadWalk(ctx), import('./ramps')]);
  const s = streetSurface(roads, paths, MEASURED);
  s.ramps = curbRamps(s, roads, walk);
  return s;
}

/**
 * For whatever must not stand in the road (lamp posts, tree trunks): where it goes instead, `gap` meters behind the
 * nearest curb. Null when it stands clear already.
 */
export function offStreet(s: { roads: Polygon[] }, gap = 0.75): (x: number, z: number) => XZ | null {
  const rings = s.roads.flatMap((r) => [r.outer, ...(r.holes ?? [])]).map((ring) => {
    const xs = ring.map((p) => p[0]);
    const zs = ring.map((p) => p[1]);
    return { ring, minX: Math.min(...xs), maxX: Math.max(...xs), minZ: Math.min(...zs), maxZ: Math.max(...zs) };
  });
  return (x, z) => {
    let inside = false;
    let d = Infinity;
    let best: XZ = [x, z];
    for (const { ring, minX, maxX, minZ, maxZ } of rings) {
      if (Math.max(minX - x, x - maxX, minZ - z, z - maxZ) > 30) continue;
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const [ax, az] = ring[j]!;
        const [bx, bz] = ring[i]!;
        if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) inside = !inside;
        const l2 = (bx - ax) ** 2 + (bz - az) ** 2;
        const t = l2 > 0 ? Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / l2)) : 0;
        const q: XZ = [ax + (bx - ax) * t, az + (bz - az) * t];
        const e = Math.hypot(q[0] - x, q[1] - z);
        if (e < d) {
          d = e;
          best = q;
        }
      }
    }
    if (!inside || d === Infinity) return null;
    const k = d > 1e-6 ? (d + gap) / d : 1;
    return [x + (best[0] - x) * k, z + (best[1] - z) * k];
  };
}
