/**
 * The playing field of Dusk Run, worked out from the map each time: which lamps play, where a rider passes them, which
 * quarter of campus each one belongs to. Pure TypeScript, the same in the browser and in Node.
 *
 * Nothing here is a fixed spot. The lamps are the ones the campus is lit with (src/light/lamps.ts: the mapped ones where
 * they are mapped, the rest along the mapped walks), at the resolution of the quality in use: what plays is what one sees.
 * A lamp plays if a rider can get to it past everything that is solid in the current data (static.ts). When the map
 * changes, lamps, passes, needs and distances change with it.
 */
import type { XZ } from '../../shared/types';
import { buildHeightMap, gridFor } from '../light/heightmap';
import { PATH_LAMP, placeLamps } from '../light/lamps';
import { LEVELS } from '../light/options';
import { type CollisionWorld, pointInRing } from '../player/collision';
import { PLAYER } from '../player/state';
import { RIDE } from '../ride/tuning';
import { type PathGraph, buildGraph, nearestNode, nearestOnPath, reach, segmentClear } from './graph';
import { PLACES, type Places } from './places';
import { TUNE, carries } from './rules';
import { type CampusFiles, furnitureId, staticCollision } from './static';

export interface FieldLamp {
  /** The lamp's id in the light: an OSM id, or "<way id>:<n>" for one placed along a walk. */
  id: string;
  /** The lantern, and the height of the ground below it. */
  x: number;
  z: number;
  groundY: number;
  /** Where a rider goes by it: free ground beside the post, on the side of the walk. */
  pass: XZ;
  /** Walkway node next to the pass. */
  node: number;
}

export interface Quarter {
  id: string;
  name: string;
  /** Buildings it is about. */
  buildings: string[];
  x: number;
  z: number;
  /** Lamps by index into Field.lamps, and how many of them have to burn. */
  lamps: number[];
  need: number;
}

/** What the rules and the pictures need: plain data, so a worker can work it out and hand it over. */
export interface FieldData {
  lamps: FieldLamp[];
  quarters: Quarter[];
  /** Lamp index -> quarter indices. */
  quartersOf: number[][];
  /** The lamp the light is taken from. */
  home: number;
  /** Where the light is brought in the end: the walls it has to come near, free ground in front, and the spot it rises to. */
  goal: { id: string; name: string; x: number; z: number; rings: XZ[][]; door: XZ; top: [number, number, number] };
  /** The campus outline. */
  outline: XZ[];
}

/** With the walks and walls it was worked out from, for planning, test riders and checks. */
export interface Field extends FieldData {
  graph: PathGraph;
  collision: CollisionWorld;
}

/** Half the width a rider takes, with a hand's breadth to spare. */
export const RIDER = RIDE.bodyRadius + 0.1;
/** How far from a post a rider passes who wants its light, m. */
const ARM = 1.2;

export function distToRings(rings: XZ[][], x: number, z: number): number {
  let best = Infinity;
  for (const ring of rings) {
    for (let i = 0; i < ring.length; i++) {
      const [ax, az] = ring[i]!;
      const [bx, bz] = ring[(i + 1) % ring.length]!;
      const ex = bx - ax;
      const ez = bz - az;
      const t = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez || 1e-9)));
      best = Math.min(best, Math.hypot(ax + ex * t - x, az + ez * t - z));
    }
  }
  return best;
}

export interface Ground {
  groundAt(x: number, z: number): number;
  bounds: { minX: number; minZ: number; maxX: number; maxZ: number };
}

/** `cell`: how fine the light's height map is at the quality in use, so that the lamps that play are the lamps one sees. */
export function buildField(files: CampusFiles, ground: Ground, places: Places = PLACES, cell = LEVELS.medium.cell): Field {
  const collision = staticCollision(files, ground.groundAt);
  const graph = buildGraph(files.walk, collision, RIDER);
  const outline = files.areas.find((a) => a.kind === 'campus')?.polygon.outer ?? [];

  // ---------- lamps: the campus' own, seen from the walks ----------
  const mapped = files.points.filter((p) => p.kind === 'street_lamp').map((p) => {
    const g = ground.groundAt(p.x, p.z);
    return { id: p.id, x: p.x, y: g + PATH_LAMP.height, z: p.z, groundY: g };
  });
  // The same grid as src/light/index.ts, which coarsens it for a larger world.
  const b = ground.bounds;
  const grow = Math.max(1, Math.sqrt(((b.maxX - b.minX) * (b.maxZ - b.minZ)) / 1.5e6));
  const map = buildHeightMap(gridFor(b, cell * grow), ground.groundAt, files.buildings, files.trees);
  const near = (x: number, z: number) => outline.length < 3 || pointInRing(outline, x, z) || distToRings([outline], x, z) < 3;
  let lamps: FieldLamp[] = [];
  for (const l of placeLamps({ mapped, paths: files.paths, areas: files.areas, map, groundAt: ground.groundAt, guess: true })) {
    // Street lamps belong to the city and burn anyway.
    if (l.kind !== 'path' || !near(l.x, l.z)) continue;
    // One that ended up inside a building or a planter is out. Its own post is what it may stand in.
    const inside = collision.solidAt(l.x, l.z);
    if (inside !== null && inside !== furnitureId(l.id)) continue;
    const spot = passBeside(l.x, l.z, collision, graph);
    if (spot) lamps.push({ id: l.id, x: l.x, z: l.z, groundY: l.groundY, ...spot });
  }

  // The light is taken from here. A lamp plays if somebody on foot, the slowest carrier, can bring the light to it from
  // there, resting at burning lamps on the way: nobody can be stranded, whatever the map does.
  const closest = (list: FieldLamp[]) => list.reduce((b, l, i) => (Math.hypot(l.x - places.home[0], l.z - places.home[1]) < Math.hypot(list[b]!.x - places.home[0], list[b]!.z - places.home[1]) ? i : b), 0);
  lamps = within(lamps, closest(lamps), hop(PLAYER.walkSpeed), collision, graph);
  const home = closest(lamps);

  // ---------- quarters ----------
  const byBuilding = new Map(files.buildings.map((b) => [b.id, b]));
  const quarters: Quarter[] = [];
  for (const q of places.quarters) {
    const entries = q.buildings.flatMap((id) => byBuilding.get(id) ?? []);
    const rings = entries.flatMap((e) => e.footprint.map((p) => p.outer));
    const own = lamps.flatMap((l, i) => (distToRings(rings, l.x, l.z) < places.reach ? [i] : []));
    // A quarter with next to no lamps is no quarter: the campus is joined without it.
    if (own.length < 3) continue;
    quarters.push({ id: q.id, name: q.name, buildings: entries.map((e) => e.id), x: entries[0]!.anchor[0], z: entries[0]!.anchor[2], lamps: own, need: Math.max(2, Math.round(own.length * places.share)) });
  }
  const quartersOf: number[][] = lamps.map(() => []);
  quarters.forEach((q, i) => q.lamps.forEach((l) => quartersOf[l]!.push(i)));

  // ---------- where it starts and ends ----------
  const goalEntry = byBuilding.get(places.goal.building);
  const rings = goalEntry?.footprint.map((p) => p.outer) ?? [];
  const [gx, gz] = places.goal.front;
  const door = nearestOnPath(graph, gx, gz, 60, (p) => distToRings(rings, p[0], p[1]) < TUNE.goalReach - 1 && collision.isFree(p[0], p[1], RIDER)) ?? freeNear(collision, gx, gz);

  return {
    lamps, quarters, quartersOf, home, graph, collision, outline,
    goal: { id: places.goal.building, name: places.goal.name, x: gx, z: gz, rings, door, top: places.goal.top },
  };
}

function freeNear(col: CollisionWorld, x: number, z: number): XZ {
  const p = col.nearestFree(x, z, RIDER);
  return p ? [p.x, p.z] : [x, z];
}

/**
 * Free ground to pass a lamp on: an arm's length from the post on the side of the nearest walk, or else as near as
 * that walk gets. Null if no rider gets close enough to light it. The lamp's own post is solid and stays where it is:
 * it is the spot beside it that has to be free, not the spot it stands on.
 */
function passBeside(x: number, z: number, col: CollisionWorld, g: PathGraph): { pass: XZ; node: number } | null {
  const most = TUNE.reach - 1;
  const on = nearestOnPath(g, x, z, most, (p) => col.isFree(p[0], p[1], RIDER));
  if (!on) return null;
  const d = Math.hypot(on[0] - x, on[1] - z);
  let pass = on;
  if (d > ARM) {
    const p: XZ = [x + ((on[0] - x) / d) * ARM, z + ((on[1] - z) / d) * ARM];
    if (segmentClear(col, on, p, RIDER)) pass = p;
  }
  const node = nearestNode(g, on[0], on[1], (i, far) => far < 40 && segmentClear(col, on, [g.x[i]!, g.z[i]!], RIDER * 0.9));
  return node < 0 ? null : { pass, node };
}

/** The furthest apart two lamps may be, pass to pass, for a light fetched at the one to reach the other at this speed. */
export const hop = (speed: number): number => carries(TUNE.relight, speed) + 2 * (TUNE.reach - ARM);

/** Way between the passes of two lamps: straight if there is room, else along the walks. `along` = reach() from a's node. */
function between(a: FieldLamp, b: FieldLamp, along: Float64Array, col: CollisionWorld, g: PathGraph): number {
  const straight = Math.hypot(a.pass[0] - b.pass[0], a.pass[1] - b.pass[1]);
  if (straight < 60 && segmentClear(col, a.pass, b.pass, RIDER * 0.9)) return straight;
  return along[b.node]! + Math.hypot(g.x[a.node]! - a.pass[0], g.z[a.node]! - a.pass[1]) + Math.hypot(g.x[b.node]! - b.pass[0], g.z[b.node]! - b.pass[1]);
}

/** The lamps that can be reached from one of them in hops of at most `most` meters. */
function within(lamps: FieldLamp[], from: number, most: number, col: CollisionWorld, g: PathGraph): FieldLamp[] {
  const seen = new Set([from]);
  for (const a of seen) {
    const l = lamps[a]!;
    const { dist } = reach(g, l.node, undefined, -1, most);
    lamps.forEach((m, b) => {
      if (!seen.has(b) && Math.hypot(m.pass[0] - l.pass[0], m.pass[1] - l.pass[1]) < most && between(l, m, dist, col, g) < most) seen.add(b);
    });
  }
  return lamps.filter((_, i) => seen.has(i));
}

/** Distance between the passes of two lamps, for every pair: rows of `lamps`. Slow; for planning and tests. */
export function lampDistances(field: Field): Float64Array[] {
  return field.lamps.map((l) => {
    const { dist } = reach(field.graph, l.node);
    return Float64Array.from(field.lamps, (m) => between(l, m, dist, field.collision, field.graph));
  });
}
