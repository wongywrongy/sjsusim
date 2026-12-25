/**
 * The scripted player. It walks a path, then walks straight into three different building walls for ten seconds each,
 * then a crowd of random walkers bumps around. After EVERY simulation step it checks the two promises:
 *   1. never inside a building footprint, and never closer to a wall than the player's radius
 *   2. never below the ground
 * Runs on a small synthetic campus always, and on the real public/data/ when Geodata has written it.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import type { BuildingEntry, Manifest, PathFeature, TerrainMeta, XZ } from '../../shared/types';
import { Heightfield } from '../app/heightfield';
import { type World, buildWorld, checkManifest } from '../app/world';
import { EPS } from './collision';
import { placeOnGround, stepPlayer } from './sim';
import { PLAYER, type PlayerState, createPlayerState, emptyCommand } from './state';
import { floorUnder } from './storeys';
import { checkStructures } from './structures';

const R = PLAYER.radius;
const TEN_SECONDS = 10 * PLAYER.hz;
const bearing = (dx: number, dz: number) => Math.atan2(dx, -dz);

class Probe {
  steps = 0;
  minWall = Infinity;
  minAboveGround = Infinity;
  constructor(readonly world: World) {}

  /** Throws on the first illegal state, with enough detail to reproduce it. */
  check(s: PlayerState, what: string): void {
    this.steps++;
    const where = `${what}, tick ${s.tick}, at (${s.x.toFixed(3)}, ${s.y.toFixed(3)}, ${s.z.toFixed(3)})`;
    // Near terraces and stairs a wall has a bottom and a top, so there the question is asked for this body on its floor.
    const floor = floorUnder(this.world, s.x, s.z, s.y, PLAYER.stepUp);
    const body = this.world.floors?.near(s.x, s.z) ? { y: floor, height: PLAYER.height, stepUp: PLAYER.stepUp } : undefined;
    const inside = this.world.collision.solidAt(s.x, s.z, body);
    if (inside) throw new Error(`inside footprint ${inside}: ${where}`);
    const d = this.world.collision.distanceToWalls(s.x, s.z, R + 1, body);
    if (d < R - EPS) throw new Error(`${d.toFixed(4)} m from a wall, less than the radius ${R}: ${where}`);
    const above = s.y - Math.min(floor, this.world.groundAt(s.x, s.z));
    if (above < -1e-6) throw new Error(`${(-above).toFixed(4)} m below the ground: ${where}`);
    if (!Number.isFinite(s.x + s.y + s.z + s.vx + s.vy + s.vz)) throw new Error(`not a number: ${where}`);
    if (d < this.minWall) this.minWall = d;
    if (above < this.minAboveGround) this.minAboveGround = above;
  }
}

function pathLength(points: XZ[]): number {
  let len = 0;
  for (let i = 1; i < points.length; i++) len += Math.hypot(points[i]![0] - points[i - 1]![0], points[i]![1] - points[i - 1]![1]);
  return len;
}

/** Every 0.5 m along a polyline has room for the player. */
function pathIsClear(world: World, points: XZ[]): boolean {
  for (let i = 1; i < points.length; i++) {
    const [ax, az] = points[i - 1]!;
    const [bx, bz] = points[i]!;
    const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az) / 0.5));
    for (let k = 0; k <= n; k++) if (!world.collision.isFree(ax + ((bx - ax) * k) / n, az + ((bz - az) * k) / n, R + 0.05)) return false;
  }
  return true;
}

/** Walk a polyline by steering at each vertex in turn. Returns how far from the last vertex the walker ended. */
function walkPath(world: World, probe: Probe, points: XZ[], run: boolean): { missedBy: number; seconds: number } {
  const s = createPlayerState();
  expect(placeOnGround(s, points[0]![0], points[0]![1], world)).toBe(true);
  const speed = run ? PLAYER.runSpeed : PLAYER.walkSpeed;
  const budget = Math.ceil((pathLength(points) / speed) * PLAYER.hz * 1.5) + 600;
  let i = 1;
  let n = 0;
  for (; n < budget && i < points.length; n++) {
    const [tx, tz] = points[i]!;
    if (Math.hypot(tx - s.x, tz - s.z) < 0.6) {
      i++;
      continue;
    }
    stepPlayer(s, { ...emptyCommand(bearing(tx - s.x, tz - s.z)), moveZ: 1, run }, world);
    probe.check(s, 'walking the path');
  }
  const end = points[points.length - 1]!;
  return { missedBy: Math.hypot(end[0] - s.x, end[1] - s.z), seconds: n / PLAYER.hz };
}

interface WallTarget {
  id: string;
  name: string;
  start: XZ;
  /** Bearing from the start toward the wall. */
  yaw: number;
}

/** A spot 10 m outside the middle of a long wall of this building, with a clear run-up. */
function findWall(world: World, b: BuildingEntry): WallTarget | null {
  const edges: { mx: number; mz: number; nx: number; nz: number; len: number }[] = [];
  for (const poly of b.footprint) {
    const ring = poly.outer;
    for (let i = 0; i < ring.length; i++) {
      const [ax, az] = ring[i]!;
      const [bx, bz] = ring[(i + 1) % ring.length]!;
      const len = Math.hypot(bx - ax, bz - az);
      if (len < 3) continue;
      edges.push({ mx: (ax + bx) / 2, mz: (az + bz) / 2, nx: -(bz - az) / len, nz: (bx - ax) / len, len });
    }
  }
  edges.sort((p, q) => q.len - p.len);
  for (const e of edges) {
    for (const side of [1, -1]) {
      const nx = e.nx * side;
      const nz = e.nz * side;
      if (world.collision.solidAt(e.mx - nx * 0.3, e.mz - nz * 0.3) !== b.id) continue; // the building is behind the wall
      let clear = true;
      for (let d = R + 0.1; d <= 10 && clear; d += 0.25) clear = world.collision.isFree(e.mx + nx * d, e.mz + nz * d, R + 0.05);
      if (clear) return { id: b.id, name: b.name ?? b.id, start: [e.mx + nx * 10, e.mz + nz * 10], yaw: bearing(-nx, -nz) };
    }
  }
  return null;
}

/** Run straight at a wall for ten seconds, then push along it at an angle for ten more. */
function ramWall(world: World, probe: Probe, t: WallTarget): { restDistance: number; slid: number } {
  const s = createPlayerState();
  expect(placeOnGround(s, t.start[0], t.start[1], world)).toBe(true);
  for (let i = 0; i < TEN_SECONDS; i++) {
    stepPlayer(s, { ...emptyCommand(t.yaw), moveZ: 1, run: true }, world);
    probe.check(s, `running straight into ${t.name}`);
  }
  const restDistance = world.collision.distanceToWalls(s.x, s.z, 20);
  const [x0, z0] = [s.x, s.z];
  for (let i = 0; i < TEN_SECONDS; i++) {
    stepPlayer(s, { ...emptyCommand(t.yaw + (35 * Math.PI) / 180), moveZ: 1, run: true, jump: i % 90 === 0 }, world);
    probe.check(s, `pushing along ${t.name} at 35 degrees`);
  }
  return { restDistance, slid: Math.hypot(s.x - x0, s.z - z0) };
}

/** Seeded random walkers: turn, run, jump and stop at random, starting all over the map. */
function crowd(world: World, probe: Probe, walkers: number, steps: number, seed: number): void {
  let state = seed >>> 0;
  const rnd = () => ((state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296);
  const b = world.bounds;
  for (let w = 0; w < walkers; w++) {
    const s = createPlayerState();
    const near = world.manifest.buildings.length ? world.manifest.buildings[Math.floor(rnd() * world.manifest.buildings.length)]!.anchor : [0, 0, 0];
    const x = Math.min(b.maxX, Math.max(b.minX, near[0]! + (rnd() - 0.5) * 60));
    const z = Math.min(b.maxZ, Math.max(b.minZ, near[2]! + (rnd() - 0.5) * 60));
    if (!placeOnGround(s, x, z, world)) continue;
    probe.check(s, `crowd walker ${w} spawn`);
    let cmd = emptyCommand();
    let hold = 0;
    for (let i = 0; i < steps; i++) {
      if (hold-- <= 0) {
        hold = 20 + Math.floor(rnd() * 100);
        cmd = { moveX: Math.round(rnd() * 2 - 1), moveZ: rnd() < 0.85 ? 1 : -1, moveY: 0, run: rnd() < 0.6, jump: rnd() < 0.15, yaw: rnd() * 2 * Math.PI, pitch: 0 };
      }
      stepPlayer(s, cmd, world);
      probe.check(s, `crowd walker ${w}`);
    }
  }
}

// ---------- the synthetic campus ----------

function syntheticWorld(): { world: World; path: XZ[]; targets: string[] } {
  const entry = (id: string, footprint: BuildingEntry['footprint'], collision: BuildingEntry['collision'] = { type: 'footprint' }): BuildingEntry => ({
    id, name: id, kind: 'university', tier: 'campus', campus: true, anchor: [footprint[0]!.outer[0]![0], 0, footprint[0]!.outer[0]![1]], footprint, baseY: 0, height: 12,
    heightSource: 'default', levels: null, roof: { shape: 'flat' }, material: { wall: 'concrete', roof: 'roof_gravel' }, collision, sources: ['test'],
  });
  const rot = (pts: XZ[], deg: number, ox: number, oz: number): XZ[] => {
    const c = Math.cos((deg * Math.PI) / 180);
    const s = Math.sin((deg * Math.PI) / 180);
    return pts.map(([x, z]) => [ox + x * c - z * s, oz + x * s + z * c]);
  };
  const manifest: Manifest = {
    version: 1,
    y0: 0,
    buildings: [
      // An L, turned 30 degrees like the real street grid.
      entry('l-shape', [{ outer: rot([[0, 0], [40, 0], [40, 15], [15, 15], [15, 40], [0, 40]], 30, 20, -60) }]),
      // A quad with a courtyard.
      entry('quad', [{ outer: rot([[0, 0], [50, 0], [50, 50], [0, 50]], -12, -90, -40), holes: [rot([[15, 15], [15, 35], [35, 35], [35, 15]], -12, -90, -40)] }]),
      // A star with sharp inside corners.
      entry('star', [{ outer: Array.from({ length: 16 }, (_, i): XZ => [60 + Math.sin((i * Math.PI) / 8) * (i % 2 ? 8 : 22), 60 - Math.cos((i * Math.PI) / 8) * (i % 2 ? 8 : 22)]) }]),
      // Two slabs with a 0.5 m slot between them, and a canopy with no collision.
      entry('slab-a', [{ outer: [[-40, 60], [-20, 60], [-20, 80], [-40, 80]] }]),
      entry('slab-b', [{ outer: [[-19.5, 60], [0, 60], [0, 80], [-19.5, 80]] }]),
      entry('canopy', [{ outer: [[-10, 20], [10, 20], [10, 30], [-10, 30]] }], { type: 'none' }),
    ],
  };
  // Rolling ground, so "never below the ground" is a real test.
  const n = 301;
  const h = new Float32Array(n * n);
  for (let iz = 0; iz < n; iz++) for (let ix = 0; ix < n; ix++) h[iz * n + ix] = 3 + 2 * Math.sin(ix / 9) * Math.cos(iz / 13) + 0.4 * Math.sin(ix * 1.7 + iz * 0.9);
  const meta: TerrainMeta = { minX: -150, minZ: -150, cell: 1, width: n, depth: n, minY: 0, maxY: 6, source: 'lidar' };
  const world = buildWorld(checkManifest(manifest).manifest, new Heightfield(meta, h));
  const path: XZ[] = [[-120, 100], [-60, 95], [-10, 50], [0, 25], [10, 0], [0, -30], [-30, -70], [-100, -80], [-120, -20], [-125, 60]];
  return { world, path, targets: ['l-shape', 'quad', 'star'] };
}

// ---------- the real campus ----------

const dataUrl = (name: string) => fileURLToPath(new URL(`../../public/data/${name}`, import.meta.url));
const hasRealData = ['manifest.json', 'terrain.json', 'terrain.bin'].every((f) => existsSync(dataUrl(f)));

function realWorld(): { world: World; path: XZ[]; pathName: string; targets: string[] } {
  const { manifest, dropped } = checkManifest(JSON.parse(readFileSync(dataUrl('manifest.json'), 'utf8')));
  expect(dropped, 'manifest entries the game had to drop').toEqual([]);
  const bin = readFileSync(dataUrl('terrain.bin'));
  const hf = Heightfield.fromFiles(JSON.parse(readFileSync(dataUrl('terrain.json'), 'utf8')) as TerrainMeta, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  // The world as the game builds it: buildings that have blocks in structures.json stand as those, not as their outline.
  const structures = existsSync(dataUrl('structures.json')) ? checkStructures(JSON.parse(readFileSync(dataUrl('structures.json'), 'utf8'))).file : null;
  const world = buildWorld(manifest, hf, [], structures);

  // The path: the clear footpath of at least 80 m that starts closest to where this data starts a player.
  let path: XZ[] = [];
  let pathName = '';
  if (existsSync(dataUrl('paths.json'))) {
    const paths = JSON.parse(readFileSync(dataUrl('paths.json'), 'utf8')) as PathFeature[];
    let best = Infinity;
    for (const p of paths) {
      if (!['footway', 'pedestrian', 'path', 'cycleway'].includes(p.kind) || p.points.length < 3 || pathLength(p.points) < 80) continue;
      const d = Math.hypot(p.points[0]![0] - world.spawn.x, p.points[0]![1] - world.spawn.z);
      if (d < best && pathIsClear(world, p.points)) {
        best = d;
        path = p.points;
        pathName = `${p.kind} ${p.id}${p.name ? ` "${p.name}"` : ''}`;
      }
    }
  }
  expect(path.length, 'a clear footpath of 80 m or more in paths.json').toBeGreaterThan(2);

  // Three different buildings: the landmarks by name if present, else the biggest campus buildings.
  const byName = (re: RegExp) => manifest.buildings.find((b) => b.collision.type === 'footprint' && re.test(b.name ?? ''))?.id;
  const wanted = [byName(/^Tower Hall$/i), byName(/King.*Library/i), byName(/Student Union/i)].filter((id): id is string => !!id);
  const rest = manifest.buildings.filter((b) => b.campus && b.collision.type === 'footprint' && !wanted.includes(b.id)).map((b) => b.id);
  return { world, path, pathName, targets: [...wanted, ...rest].slice(0, 12) };
}

function scenario(world: World, path: XZ[], targetIds: string[]) {
  const probe = new Probe(world);
  const walked = walkPath(world, probe, path, false);
  const ran = walkPath(world, probe, [...path].reverse(), true);
  const walls: (WallTarget & { restDistance: number; slid: number })[] = [];
  for (const id of targetIds) {
    if (walls.length === 3) break;
    const b = world.manifest.buildings.find((e) => e.id === id)!;
    const target = findWall(world, b);
    if (target) walls.push({ ...target, ...ramWall(world, probe, target) });
  }
  return { probe, walked, ran, walls };
}

describe('scripted player on a synthetic campus', () => {
  const { world, path, targets } = syntheticWorld();

  it('walks the path, rams three walls for ten seconds each, and stays legal on every step', () => {
    const r = scenario(world, path, targets);
    expect(r.walked.missedBy).toBeLessThan(1);
    expect(r.ran.missedBy).toBeLessThan(1);
    expect(r.walls.map((w) => w.id)).toEqual(['l-shape', 'quad', 'star']);
    for (const w of r.walls) {
      expect(w.restDistance, `${w.name}: pressed against the wall`).toBeGreaterThanOrEqual(R - EPS);
      expect(w.restDistance, `${w.name}: actually reached the wall`).toBeLessThan(R + 0.01);
      expect(w.slid, `${w.name}: slid along the wall instead of sticking`).toBeGreaterThan(5);
    }
    expect(r.probe.minWall).toBeGreaterThanOrEqual(R - EPS);
    expect(r.probe.minAboveGround).toBeGreaterThanOrEqual(-1e-6);
  });

  it('keeps a random crowd legal, including the slot, the star and the courtyard', () => {
    const probe = new Probe(world);
    crowd(world, probe, 60, 1500, 12345);
    expect(probe.steps).toBeGreaterThan(80_000);
    expect(probe.minWall).toBeLessThan(R + 0.01); // they did touch walls
  });

  it('can stand in the courtyard but not walk out through its walls', () => {
    const probe = new Probe(world);
    const quad = world.manifest.buildings.find((b) => b.id === 'quad')!;
    const hole = quad.footprint[0]!.holes![0]!;
    const cx = hole.reduce((a, p) => a + p[0], 0) / hole.length;
    const cz = hole.reduce((a, p) => a + p[1], 0) / hole.length;
    expect(world.collision.isFree(cx, cz, R)).toBe(true);
    for (let a = 0; a < 360; a += 30) {
      const s = createPlayerState();
      placeOnGround(s, cx, cz, world);
      for (let i = 0; i < 300; i++) {
        stepPlayer(s, { ...emptyCommand((a * Math.PI) / 180), moveZ: 1, run: true }, world);
        probe.check(s, `courtyard, heading ${a}`);
      }
      expect(Math.hypot(s.x - cx, s.z - cz)).toBeLessThan(15); // still inside the 20 m courtyard
    }
  });
});

describe.skipIf(!hasRealData)('scripted player on the real campus (public/data)', () => {
  it('walks a footpath, rams three building walls for ten seconds each, and stays legal on every step', () => {
    const { world, path, pathName, targets } = realWorld();
    const r = scenario(world, path, targets);
    expect(r.walked.missedBy, `reached the end of ${pathName} walking`).toBeLessThan(1);
    expect(r.ran.missedBy, `reached the start of ${pathName} running back`).toBeLessThan(1);
    expect(r.walls.length).toBe(3);
    expect(new Set(r.walls.map((w) => w.id)).size).toBe(3);
    for (const w of r.walls) {
      expect(w.restDistance, `${w.name}: pressed against the wall`).toBeGreaterThanOrEqual(R - EPS);
      expect(w.restDistance, `${w.name}: actually reached the wall`).toBeLessThan(R + 0.01);
    }
    console.log(
      `[scripted player] terrain ${world.heightfield.meta.source}, ${world.manifest.buildings.length} buildings, ${world.collision.wallCount} walls\n` +
        `  path ${pathName}: ${pathLength(path).toFixed(0)} m, walked in ${r.walked.seconds.toFixed(1)} s (missed the end by ${r.walked.missedBy.toFixed(2)} m), ran back in ${r.ran.seconds.toFixed(1)} s\n` +
        r.walls.map((w) => `  wall ${w.id} ${w.name}: 10 s head-on, rest ${w.restDistance.toFixed(4)} m from the wall; 10 s at 35 degrees, slid ${w.slid.toFixed(1)} m`).join('\n') +
        `\n  ${r.probe.steps} steps checked: closest to any wall ${r.probe.minWall.toFixed(4)} m (radius ${R}), lowest above ground ${r.probe.minAboveGround.toFixed(6)} m`,
    );
  });

  it('keeps 150 random walkers legal for 20 seconds each across the whole map', () => {
    const { world } = realWorld();
    const probe = new Probe(world);
    crowd(world, probe, 150, 1200, 20261224);
    expect(probe.steps).toBeGreaterThan(150_000);
    console.log(`[scripted player] crowd: ${probe.steps} steps checked, closest to any wall ${probe.minWall.toFixed(4)} m, lowest above ground ${probe.minAboveGround.toFixed(6)} m`);
  });
});
