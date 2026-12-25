/**
 * What grows and stops a body: tree trunks, hedges, big shrubs. Pure TypeScript (no three.js, no DOM), built from the
 * data files alone, so the game, Node tests and route planners get exactly the same obstacles, with or without models.
 *
 *   addPlants(collision, data, groundAt)   everything below in one call: use this (buildWorld in src/app/world.ts does)
 *   standPlants(collision, standing)       the same plants again in another collision world, with no rules: for a
 *                                          planner that builds its own, stricter world and must agree with the game
 *   trunkRounds(trees, variants, ...)      a round per mapped tree, as thick as the tree that is drawn there
 *   addRounds(collision, rounds, ...)      rounds into the collision world, under the two rules below
 *   addClumps(collision, clumps, ...)      outlines (hedges, shrubs) into the collision world
 *
 * A round goes in as a ring of eight sides, as wide as the trunk on average: every query the walls answer, it answers.
 * The price: a body heading exactly square at one of the flat sides stops as at a post; at any slant it slides around.
 *
 * A plant stands from just under the ground to its top (a height range), so a body on a terrace above a small tree
 * is not stopped by it. Ids come from the position, not from the order in the file.
 *
 * TWO RULES, so that planting never closes a way:
 *   walkway   a round that would leave a mapped way less than PASSAGE (1.2 m) of clear width is left out
 *   passage   a round that would cut the free ground around it in two (a wall on one side, a wall or another trunk on
 *             the other) is made half as thick, and left out if that is still not enough. Measured twice: for a
 *             1.2 m walkway and for a walker's own width, so a narrow gap that could be walked stays walkable.
 * A round inside a building outline or a solid block is left out too: nobody gets there, or the inside is a room.
 */
import type { AreaFeature, TreeRecord, XZ } from '../../shared/types';
import { type VariantSize, insideRing, placeTrees } from '../nature/trees/placement';
import type { Body, CollisionWorld } from './collision';
import { pointInRing } from './collision';
import { PLAYER } from './state';

/** Clear width a walkway keeps, meters. */
export const PASSAGE = 1.2;
/** Thinnest and thickest round, meters of radius. */
const THIN = 0.06;
const THICK = 0.75;
/** How far below the ground a plant counts, so slopes and a lower drawn street never leave a gap under it. */
const ROOT = 1;
const PROBES = 16;
const SIDES = 8;
/** Indoor ways: no tree stands in them. */
const INDOOR = new Set(['corridor', 'elevator']);

/** Something round that stands on the ground: a trunk, a post, a round shrub. */
export interface Round {
  id: string;
  x: number;
  z: number;
  radius: number;
  /** Ground at its foot and height above it. */
  y: number;
  height: number;
}

/** Something with an outline that stands on the ground: a hedge, a bed of shrubs. */
export interface Clump {
  id: string;
  ring: XZ[];
  y: number;
  height: number;
}

/** One built tree model, as listed in public/models/nature/trees/trees.json: its size and its trunk at breast height. */
export interface TrunkVariant extends VariantSize {
  dbh: number;
}

/** A mapped way with its width: a WalkEdge of the nav data, or a PathFeature. */
export interface Way {
  kind: string;
  width: number;
  points: XZ[];
}

/** One entry of public/data/plants_solid.json: an outline on the ground and its height above it. */
export interface PlantSolid {
  id: string;
  ring: XZ[];
  height: number;
}

/** The files plants are read from. Every one may be missing. */
export interface PlantData {
  trees?: readonly TreeRecord[] | null;
  /** `variants` of public/models/nature/trees/trees.json. Without it there are no trunks: their thickness is unknown. */
  variants?: readonly TrunkVariant[] | null;
  /** For the campus outline, which decides the species of unnamed trees exactly as the drawn trees do. */
  areas?: readonly AreaFeature[] | null;
  /** Mapped ways, for the walkway rule: the edges of public/data/nav/walk.json, or paths.json where there is no nav data. */
  ways?: readonly Way[] | null;
  solid?: readonly PlantSolid[] | null;
}

export interface Skipped {
  id: string;
  x: number;
  z: number;
  why: 'inside' | 'walkway' | 'passage';
}

export interface PlantReport {
  /** Rounds standing in the collision world, and how many of them at half their thickness. */
  trunks: number;
  thinned: number;
  /** Outlines standing in the collision world. */
  clumps: number;
  skipped: Skipped[];
  /** What stands, exactly as it went in (a thinned trunk with its thinner radius). See standPlants(). */
  standing: Standing;
}

export interface Standing {
  rounds: Round[];
  clumps: Clump[];
}

export const emptyReport = (): PlantReport => ({ trunks: 0, thinned: 0, clumps: 0, skipped: [], standing: { rounds: [], clumps: [] } });

/** A stable name for what stands at a spot: decimeters, so a rebuilt file with another order names it the same. */
export const plantId = (kind: string, x: number, z: number): string => `${kind}:${Math.round(x * 10)}:${Math.round(z * 10)}`;

// ---------- trunks from the tree files ----------

/**
 * A round for every mapped tree, as thick as the model the trees track stands there: the same pure choice
 * (`placeTrees`) with the same campus outline, so what stops you is what you see.
 */
export function trunkRounds(
  trees: readonly TreeRecord[],
  variants: readonly TrunkVariant[],
  options: { areas?: readonly AreaFeature[] | null; groundAt?: (x: number, z: number) => number } = {},
): Round[] {
  if (trees.length === 0 || variants.length === 0) return [];
  const ring = options.areas?.find((a) => a.kind === 'campus')?.polygon.outer;
  const placed = placeTrees(trees, variants, ring ? { onCampus: (x, z) => insideRing(ring, x, z) } : {}).trees;
  const out: Round[] = [];
  for (const t of placed) {
    const v = variants[t.variant]!;
    if (!(v.dbh > 0)) continue;
    // A clump palm is several stems around one spot: nobody walks between them.
    const least = v.kind === 'clump_palm' ? 0.3 : THIN;
    const radius = Math.min(THICK, Math.max(least, (v.dbh * t.fit.girth) / 2)); // girth: how much thicker the wood is drawn
    const g = options.groundAt?.(t.x, t.z);
    out.push({ id: plantId('tree', t.x, t.z), x: t.x, z: t.z, radius, y: g !== undefined && Number.isFinite(g) ? g : t.y, height: t.height });
  }
  return out;
}

// ---------- mapped ways ----------

/** The mapped paths in a grid, to ask how much of one a round would leave clear. */
export class Walkways {
  private readonly seg: number[] = []; // ax, az, bx, bz, half width
  private readonly cells = new Map<number, number[]>();
  private widest = 0;

  constructor(paths: readonly Way[], private readonly cell = 16) {
    for (const p of paths) {
      if (INDOOR.has(p.kind) || !(p.width > 0) || !Array.isArray(p.points)) continue;
      for (let i = 0; i + 1 < p.points.length; i++) {
        const a = p.points[i]!;
        const b = p.points[i + 1]!;
        if (![a[0], a[1], b[0], b[1]].every(Number.isFinite)) continue;
        const h = p.width / 2;
        const index = this.seg.length / 5;
        this.seg.push(a[0], a[1], b[0], b[1], h);
        this.widest = Math.max(this.widest, h);
        const x1 = Math.floor((Math.max(a[0], b[0]) + h) / cell);
        const z1 = Math.floor((Math.max(a[1], b[1]) + h) / cell);
        for (let ix = Math.floor((Math.min(a[0], b[0]) - h) / cell); ix <= x1; ix++) {
          for (let iz = Math.floor((Math.min(a[1], b[1]) - h) / cell); iz <= z1; iz++) {
            const k = (ix + 32768) * 65536 + (iz + 32768);
            const list = this.cells.get(k);
            if (list) list.push(index);
            else this.cells.set(k, [index]);
          }
        }
      }
    }
  }

  /**
   * The clear width left beside a round on the tightest path it stands in, or Infinity if it stands in none.
   * Beside means on its wider side: a trunk at the edge of a path leaves nearly all of it.
   */
  clearBeside(x: number, z: number, radius: number): number {
    let least = Infinity;
    const c = this.cell;
    const x0 = Math.floor((x - radius) / c);
    const x1 = Math.floor((x + radius) / c);
    const z0 = Math.floor((z - radius) / c);
    const z1 = Math.floor((z + radius) / c);
    for (let ix = x0; ix <= x1; ix++) {
      for (let iz = z0; iz <= z1; iz++) {
        for (const i of this.cells.get((ix + 32768) * 65536 + (iz + 32768)) ?? []) {
          const s = this.seg;
          const ax = s[i * 5]!;
          const az = s[i * 5 + 1]!;
          const ex = s[i * 5 + 2]! - ax;
          const ez = s[i * 5 + 3]! - az;
          const h = s[i * 5 + 4]!;
          const len2 = ex * ex + ez * ez;
          if (len2 < 1e-9) continue;
          let t = ((x - ax) * ex + (z - az) * ez) / len2;
          t = t < 0 ? 0 : t > 1 ? 1 : t; // round ends, so the outside of a bend belongs to the path too
          const e = Math.hypot(x - (ax + ex * t), z - (az + ez * t));
          if (e - radius >= h) continue; // beside the path, not in it
          least = Math.min(least, h + e - radius);
        }
      }
    }
    return least;
  }

  /** Does a mapped way run through this outline? Then whatever it is would stand across the way. */
  crosses(ring: readonly XZ[]): boolean {
    let minX = Infinity;
    let minZ = Infinity;
    let maxX = -Infinity;
    let maxZ = -Infinity;
    for (const [x, z] of ring) {
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minZ = Math.min(minZ, z);
      maxZ = Math.max(maxZ, z);
    }
    const c = this.cell;
    const seen = new Set<number>();
    for (let ix = Math.floor(minX / c); ix <= Math.floor(maxX / c); ix++) {
      for (let iz = Math.floor(minZ / c); iz <= Math.floor(maxZ / c); iz++) {
        for (const i of this.cells.get((ix + 32768) * 65536 + (iz + 32768)) ?? []) {
          if (seen.has(i)) continue;
          seen.add(i);
          const a: XZ = [this.seg[i * 5]!, this.seg[i * 5 + 1]!];
          const b: XZ = [this.seg[i * 5 + 2]!, this.seg[i * 5 + 3]!];
          if (pointInRing(ring as XZ[], a[0], a[1]) || pointInRing(ring as XZ[], b[0], b[1])) return true;
          for (let k = 0; k < ring.length; k++) if (segmentsCross(a, b, ring[k]!, ring[(k + 1) % ring.length]!)) return true;
        }
      }
    }
    return false;
  }
}

function segmentsCross(a: XZ, b: XZ, c: XZ, d: XZ): boolean {
  const side = (p: XZ, q: XZ, r: XZ) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
  const d1 = side(c, d, a);
  const d2 = side(c, d, b);
  const d3 = side(a, b, c);
  const d4 = side(a, b, d);
  return d1 * d2 < 0 && d3 * d4 < 0;
}

// ---------- into the collision world ----------

export interface PlantOptions {
  walkways?: Walkways | null;
}

/** Stretches of free ground around a spot: 1 is open or a dead end, 2 or more means the spot lies in a way through. */
function freeArcs(collision: CollisionWorld, x: number, z: number, radius: number, room: number, body: Body): number {
  let arcs = 0;
  let first = false;
  let before = false;
  for (let k = 0; k < PROBES; k++) {
    const a = (k / PROBES) * Math.PI * 2;
    const free = collision.isFree(x + Math.cos(a) * (radius + room), z + Math.sin(a) * (radius + room), room, body);
    if (k === 0) first = free;
    else if (free && !before) arcs++;
    before = free;
  }
  if (first && !before) arcs++; // the run that starts at probe 0 began after a blocked probe at the end of the circle
  return first && before && arcs === 0 ? 1 : arcs;
}

/** Would a round here cut a way through, for a 1.2 m walkway or for a walker? */
function cutsAWay(collision: CollisionWorld, x: number, z: number, radius: number, body: Body): boolean {
  return freeArcs(collision, x, z, radius, PASSAGE / 2, body) >= 2 || freeArcs(collision, x, z, radius, PLAYER.radius + 0.05, body) >= 2;
}

function polygonAround(x: number, z: number, radius: number): XZ[] {
  // Between the circle through the corners and the one touching the sides, so it is as wide as the trunk on average.
  const r = radius / ((1 + Math.cos(Math.PI / SIDES)) / 2);
  const ring: XZ[] = [];
  for (let k = 0; k < SIDES; k++) {
    const a = ((k + 0.5) / SIDES) * Math.PI * 2;
    ring.push([x + Math.cos(a) * r, z + Math.sin(a) * r]);
  }
  return ring;
}

/**
 * Stand rounds in a collision world that already holds the buildings, props and structures. In a fixed order (west to
 * east), because each round is measured against the ones before it.
 */
export function addRounds(collision: CollisionWorld, rounds: readonly Round[], options: PlantOptions = {}, report: PlantReport = emptyReport()): PlantReport {
  const sorted = [...rounds].sort((a, b) => a.x - b.x || a.z - b.z || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  const body: Body = { y: 0, height: PLAYER.height, stepUp: PLAYER.stepUp };
  for (const t of sorted) {
    if (![t.x, t.z, t.y, t.radius, t.height].every(Number.isFinite) || !(t.radius > 0) || !(t.height > 0)) continue;
    const skip = (why: Skipped['why']) => void report.skipped.push({ id: t.id, x: t.x, z: t.z, why });
    body.y = t.y;
    // In a building or a solid block at its own height. A canopy overhead does not count: the tree stands under it.
    if (collision.solidAt(t.x, t.z, body) !== null) {
      skip('inside');
      continue;
    }
    let radius = Math.min(THICK, Math.max(THIN, t.radius));
    if (options.walkways && options.walkways.clearBeside(t.x, t.z, radius) < PASSAGE) {
      skip('walkway');
      continue;
    }
    // Nothing within a walkway's width: the common case, and the cheap one.
    if (collision.distanceToWalls(t.x, t.z, radius + PASSAGE + 0.01, body) !== Infinity && cutsAWay(collision, t.x, t.z, radius, body)) {
      radius = Math.max(THIN, radius / 2);
      if (cutsAWay(collision, t.x, t.z, radius, body)) {
        skip('passage');
        continue;
      }
      report.thinned++;
    }
    const stands = radius === t.radius ? t : { ...t, radius };
    standRound(collision, stands);
    report.standing.rounds.push(stands);
    report.trunks++;
  }
  return report;
}

function standRound(collision: CollisionWorld, t: Round): void {
  collision.addRing(t.id, polygonAround(t.x, t.z, t.radius), { lo: t.y - ROOT, hi: t.y + t.height });
}

function standClump(collision: CollisionWorld, c: Clump): void {
  collision.addRing(c.id, c.ring, { lo: c.y - ROOT, hi: c.y + c.height });
}

/**
 * The plants that stand in the game, into another collision world, with no rules applied again. For whoever builds a
 * world of their own (a route planner with more in it): rules measured against a different world would decide
 * differently, and a route would run through a trunk that stands in the game.
 */
export function standPlants(collision: CollisionWorld, standing: Standing): void {
  for (const c of standing.clumps) standClump(collision, c);
  for (const t of standing.rounds) standRound(collision, t);
}

/** Stand outlines (hedges, shrubs) in the collision world. One across a mapped way, or inside a building, is left out. */
export function addClumps(collision: CollisionWorld, clumps: readonly Clump[], options: PlantOptions = {}, report: PlantReport = emptyReport()): PlantReport {
  for (const c of clumps) {
    if (!Array.isArray(c.ring) || c.ring.length < 3 || !c.ring.every((p) => Array.isArray(p) && Number.isFinite(p[0]) && Number.isFinite(p[1]))) continue;
    if (!Number.isFinite(c.y) || !(c.height > 0)) continue;
    const x = c.ring.reduce((n, p) => n + p[0], 0) / c.ring.length;
    const z = c.ring.reduce((n, p) => n + p[1], 0) / c.ring.length;
    if (collision.solidAt(x, z, { y: c.y, height: PLAYER.height, stepUp: PLAYER.stepUp }) !== null) {
      report.skipped.push({ id: c.id, x, z, why: 'inside' });
      continue;
    }
    if (options.walkways?.crosses(c.ring)) {
      report.skipped.push({ id: c.id, x, z, why: 'walkway' });
      continue;
    }
    standClump(collision, c);
    report.standing.clumps.push(c);
    report.clumps++;
  }
  return report;
}

/**
 * Trunks, hedges and shrubs from the data files into a collision world that already holds everything built.
 * Missing files are fine: each part is simply absent. `groundAt` gives the height each plant stands at.
 */
export function addPlants(collision: CollisionWorld, data: PlantData, groundAt: (x: number, z: number) => number): PlantReport {
  const report = emptyReport();
  const walkways = data.ways?.length ? new Walkways(data.ways) : null;
  // Hedges and shrubs first: they stand where they are mapped, and each trunk is then measured against them too.
  if (data.solid?.length) {
    const clumps: Clump[] = [];
    for (const s of data.solid) {
      if (!Array.isArray(s?.ring) || s.ring.length < 3) continue;
      let y = Infinity;
      for (const p of s.ring) y = Math.min(y, groundAt(p[0], p[1]));
      // The top counts from the highest ground under it, so a hedge on a slope is not short at its upper end.
      let top = -Infinity;
      for (const p of s.ring) top = Math.max(top, groundAt(p[0], p[1]));
      clumps.push({ id: String(s.id), ring: s.ring, y, height: top - y + s.height });
    }
    addClumps(collision, clumps, { walkways }, report);
  }
  if (data.trees?.length && data.variants?.length) addRounds(collision, trunkRounds(data.trees, data.variants, { areas: data.areas, groundAt }), { walkways }, report);
  return report;
}
