/**
 * The streets that carry traffic, one entry per direction, from the shared road data (public/data/nav/roads.json:
 * lanes and signals) or, until that exists, from the map (public/data/paths.json). Pure.
 */
import type { PathFeature, RoadGraph, XZ } from '../../shared/types';
import { closestOnSegment } from './geometry';
import { STREET_KINDS } from './surface';

export interface Street {
  name: string;
  /** Vehicles per hour this way in the busiest hour. An estimate from the road class and lanes, not a count. */
  flow: number;
  /** Meters per second. */
  speed: number;
  /** Lanes this way, and how wide one is. */
  lanes: number;
  laneWidth: number;
  /** The middle of this direction's lanes, meters to the right of the line below. */
  offset: number;
  /** Signals: length of one cycle in seconds and the share of it that is green. */
  cycle: number;
  green: number;
  /** ax, az, bx, bz per segment, in the direction of travel. */
  segments: Float32Array;
}

/** Vehicles per hour and lane in the busiest hour. Estimates for a downtown grid. */
const PER_LANE: Readonly<Record<string, number>> = { motorway: 1500, trunk: 600, primary: 300, secondary: 300, tertiary: 230, residential: 25, unclassified: 40, living_street: 10 };
const LANES: Readonly<Record<string, number>> = { motorway: 6, trunk: 4, primary: 4, secondary: 2, tertiary: 2 };
const MPH = 0.44704;
const CYCLE = 80;
const GREEN = 0.45;

const perLane = (kind: string): number => PER_LANE[kind.replace(/_link$/, '')] ?? 25;

/** Collects pieces of one street; lanes, speed and the rest are averaged by length. */
class Gather {
  readonly flat: number[] = [];
  private length = 0;
  private readonly sums = { flow: 0, speed: 0, lanes: 0, laneWidth: 0, offset: 0, cycle: 0, green: 0 };
  constructor(readonly name: string) {}

  add(points: readonly XZ[], v: Omit<Street, 'name' | 'segments'>): void {
    let length = 0;
    for (let i = 1; i < points.length; i++) {
      const [a, b] = [points[i - 1]!, points[i]!];
      this.flat.push(a[0], a[1], b[0], b[1]);
      length += Math.hypot(b[0] - a[0], b[1] - a[1]);
    }
    this.length += length;
    for (const k of Object.keys(this.sums) as (keyof typeof this.sums)[]) this.sums[k] += v[k] * length;
  }
  street(): Street {
    const mean = (k: keyof typeof this.sums): number => this.sums[k] / (this.length || 1);
    return { name: this.name, flow: Math.round(mean('flow')), speed: mean('speed'), lanes: Math.max(1, Math.round(mean('lanes'))), laneWidth: mean('laneWidth'), offset: mean('offset'), cycle: mean('cycle'), green: mean('green'), segments: Float32Array.from(this.flat) };
  }
}

function gatherer(): { get(key: string, name: string): Gather; all(): Street[] } {
  const map = new Map<string, Gather>();
  return {
    get(key, name) {
      let g = map.get(key);
      if (!g) map.set(key, (g = new Gather(name)));
      return g;
    },
    all: () => [...map.values()].map((g) => g.street()),
  };
}

/** Driveways, service roads on campus and ramps get no made-up cars. */
const carries = (kind: string): boolean => STREET_KINDS.has(kind) && !kind.endsWith('_link');
const onGround = (tags: Record<string, string>): boolean => (tags.tunnel ?? 'no') === 'no' && (tags.layer ?? '0') === '0';

export function streetsFromPaths(paths: readonly PathFeature[]): Street[] {
  const out = gatherer();
  for (const p of paths) {
    if (!carries(p.kind) || !onGround(p.tags) || p.points.length < 2) continue;
    const total = Number(p.tags.lanes) || LANES[p.kind] || 2;
    const mph = Number.parseFloat(p.tags.maxspeed ?? '') || (p.kind === 'residential' ? 22 : p.kind === 'primary' ? 30 : 25);
    const oneway = p.tags.oneway === 'yes';
    const lanes = oneway ? total : Math.max(1, total / 2);
    const v = { flow: perLane(p.kind) * lanes, speed: mph * MPH, lanes, laneWidth: Math.min(3.6, p.width / total), offset: oneway ? 0 : p.width / 4, cycle: CYCLE, green: GREEN };
    // One street changes class along its way; pieces are kept apart where the traffic differs.
    const key = `${p.name ?? p.id}|${p.kind}|${oneway}`;
    out.get(`${key}|a`, p.name ?? '').add(p.points, v);
    if (!oneway) out.get(`${key}|b`, p.name ?? '').add([...p.points].reverse(), v);
  }
  return out.all();
}

/** From the shared road graph: lanes that run side by side in one direction become one street with that many lanes. */
export function streetsFromRoads(roads: Pick<RoadGraph, 'lanes' | 'junctions'> & Partial<Pick<RoadGraph, 'turns'>>): Street[] {
  const cars = roads.lanes.filter((l) => l.use === 'car' && carries(l.kind) && l.points.length > 1);
  const junctions = new Map(roads.junctions.map((j) => [j.id, j]));
  const byId = new Map(cars.map((l) => [l.id, l]));
  // Lanes end at the stop line; straight on, the street crosses the junction.
  const across = new Map((roads.turns ?? []).filter((t) => t.kind === 'straight' && t.points.length > 1).map((t) => [t.from, t.points]));
  const heading = (l: { points: XZ[] }): XZ => [l.points.at(-1)![0] - l.points[0]![0], l.points.at(-1)![1] - l.points[0]![1]];
  const axis = new Map<string, XZ>();
  const out = gatherer();
  for (const lane of cars) {
    // Each bundle of parallel lanes is counted once, by its leftmost lane.
    if (lane.left && byId.has(lane.left)) continue;
    let lanes = 1;
    let next = lane.right;
    let on = across.get(lane.id);
    for (let guard = 0; next && guard < 12; guard++) {
      const l = byId.get(next);
      if (!l) break;
      lanes++;
      on ??= across.get(l.id);
      next = l.right;
    }
    const name = lane.name ?? lane.way;
    const h = heading(lane);
    const ref = axis.get(name) ?? h;
    axis.set(name, ref);
    const way = ref[0] * h[0] + ref[1] * h[1] >= 0 ? 'a' : 'b';
    const phases = junctions.get(lane.to ?? '')?.phases;
    const cycle = phases?.reduce((sum, p) => sum + p.green + p.yellow + p.allRed, 0) || CYCLE;
    const green = phases?.length ? Math.max(...phases.map((p) => p.green)) / cycle : GREEN;
    const v = { flow: perLane(lane.kind) * lanes, speed: lane.speed, lanes, laneWidth: lane.width, offset: ((lanes - 1) * lane.width) / 2, cycle, green };
    const street = out.get(`${name}|${lane.kind}|${way}`, lane.name ?? '');
    street.add(lane.points, v);
    if (on) street.add(on, v);
  }
  return out.all();
}

export interface StreetPoint {
  distance: number;
  x: number;
  z: number;
  /** Unit vector in the direction of travel. */
  tx: number;
  tz: number;
}
export const emptyStreetPoint = (): StreetPoint => ({ distance: Infinity, x: 0, z: 0, tx: 1, tz: 0 });

const near: [number, number] = [0, 0];

export function nearestOnStreet(s: Street, x: number, z: number, out: StreetPoint): StreetPoint {
  out.distance = Infinity;
  const g = s.segments;
  for (let i = 0; i < g.length; i += 4) {
    const d = closestOnSegment(x, z, g[i]!, g[i + 1]!, g[i + 2]!, g[i + 3]!, near);
    if (d >= out.distance) continue;
    const len = Math.hypot(g[i + 2]! - g[i]!, g[i + 3]! - g[i + 1]!) || 1;
    out.distance = d;
    out.x = near[0];
    out.z = near[1];
    out.tx = (g[i + 2]! - g[i]!) / len;
    out.tz = (g[i + 3]! - g[i + 1]!) / len;
  }
  return out;
}
