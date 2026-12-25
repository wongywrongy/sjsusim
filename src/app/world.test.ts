/**
 * The size of the world and the place a player starts come from the data. These worlds are small and far from the
 * origin, so anything that still assumed the campus (its extent, Tower Lawn) would land outside them.
 */
import { describe, expect, it } from 'vitest';
import type { BuildingEntry, Manifest, TerrainMeta, XZ } from '../../shared/types';
import { EPS } from '../player/collision';
import { createWorldQuery, playerMover } from '../player/query';
import { placeOnGround, setMode, stepPlayer } from '../player/sim';
import { FIXED_DT, PLAYER, createPlayerState, emptyCommand } from '../player/state';
import { Heightfield } from './heightfield';
import { DEFAULT_SPAWN, type World, buildWorld, checkManifest } from './world';

const box = (x0: number, z0: number, x1: number, z1: number): XZ[] => [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
const building = (id: string, outer: XZ[]): BuildingEntry => ({
  id, name: id, kind: 'yes', tier: 'campus', campus: true, anchor: [outer[0]![0], 0, outer[0]![1]], footprint: [{ outer }], baseY: 0, height: 9,
  heightSource: 'default', levels: null, roof: { shape: 'flat' }, material: { wall: 'concrete', roof: 'roof_gravel' }, collision: { type: 'footprint' }, sources: [],
});
const manifestOf = (...buildings: BuildingEntry[]): Manifest => ({ version: 1, y0: 0, buildings });

/** 300 m by 200 m of sloping ground, five kilometers east and nine north of the origin. */
function farTerrain(): Heightfield {
  const meta: TerrainMeta = { minX: 5000, minZ: -9000, cell: 10, width: 31, depth: 21, minY: 0, maxY: 0, source: 'lidar' };
  const heights = new Float32Array(meta.width * meta.depth);
  for (let iz = 0; iz < meta.depth; iz++) for (let ix = 0; ix < meta.width; ix++) heights[iz * meta.width + ix] = 12 + ix * 0.5 - iz * 0.25;
  return new Heightfield(meta, heights);
}

const inside = (w: World, p: { x: number; z: number }) => p.x >= w.bounds.minX && p.x <= w.bounds.maxX && p.z >= w.bounds.minZ && p.z <= w.bounds.maxZ;
const legal = (w: World, p: { x: number; y: number; z: number }) => inside(w, p) && w.collision.isFree(p.x, p.z, PLAYER.radius) && p.y >= w.groundAt(p.x, p.z) - 1e-9;

describe('a world that is not the campus', () => {
  // One block right in the middle, and a long one whose east wall stands two meters outside the east edge.
  const world = buildWorld(manifestOf(building('middle', box(5130, -8920, 5170, -8880)), building('edge', box(5200, -8960, 5300, -8840))), farTerrain());

  it('is as big as its terrain, wherever that lies', () => {
    expect(world.bounds).toEqual({ minX: 5002, minZ: -8998, maxX: 5298, maxZ: -8802 });
    expect(world.groundAt(5000, -9000)).toBe(12);
  });

  it('starts the player in it: the campus start is five kilometers away and not used', () => {
    expect(inside(world, DEFAULT_SPAWN)).toBe(false);
    expect(world.spawn).toEqual({ x: 5150, z: -8900, yawDeg: 0, pitchDeg: 0 }); // the middle, which is inside a block
    const s = createPlayerState();
    expect(placeOnGround(s, world.spawn.x, world.spawn.z, world)).toBe(true);
    expect(legal(world, s)).toBe(true);
    expect(Math.hypot(s.x - 5150, s.z + 8900)).toBeLessThan(21); // just outside that block's nearest wall
  });

  it('keeps a teleport inside, from the origin, from anywhere, and from inside the block on the edge', () => {
    const s = createPlayerState();
    for (const [x, z] of [[0, 0], [-22, 56], [1e7, -1e7], [5299, -8900], [5296, -8961], [5290, -8830], [5001, -8999]] as const) {
      expect(placeOnGround(s, x, z, world)).toBe(true);
      if (!legal(world, s)) throw new Error(`teleport to (${x}, ${z}) ended at (${s.x}, ${s.z}), which is not a free spot inside the world`);
    }
    // Inside the edge block, 3 m from its east wall: the nearest free ground is just beyond that wall, outside the
    // world. The player ends inside instead, at the block's north or south wall 60 m away.
    expect(world.collision.nearestFree(5297, -8900, PLAYER.radius)!.x).toBeGreaterThan(world.bounds.maxX);
    placeOnGround(s, 5297, -8900, world);
    expect(legal(world, s)).toBe(true);
    expect(Math.abs(s.z + 8900)).toBeGreaterThan(60);
    expect(Math.abs(s.z + 8900)).toBeLessThan(62);
  });

  it('keeps a walking player inside for a minute of running at every edge', () => {
    const s = createPlayerState();
    placeOnGround(s, 5150, -8850, world);
    for (let leg = 0; leg < 8; leg++) {
      const cmd = { ...emptyCommand((leg * 45 * Math.PI) / 180, 0), moveZ: 1, run: true };
      for (let i = 0; i < 8 / FIXED_DT; i++) {
        stepPlayer(s, cmd, world);
        if (!legal(world, s)) throw new Error(`leg ${leg}, step ${i}: (${s.x}, ${s.y}, ${s.z}) is not legal`);
      }
    }
  });

  it('brings a flight that left the world back inside when it lands', () => {
    const s = createPlayerState();
    placeOnGround(s, 5150, -8850, world);
    setMode(s, 'fly', world);
    s.x = 6400; // out over nothing
    s.y = 80;
    setMode(s, 'walk', world);
    for (let i = 0; i < 6 / FIXED_DT; i++) stepPlayer(s, emptyCommand(), world);
    expect(legal(world, s)).toBe(true);
    expect(s.grounded).toBe(true);
  });

  it('answers ctx.query inside it and nowhere else', () => {
    const q = createWorldQuery(world);
    const cart = { ...playerMover({ x: 5060, y: 0, z: -8850 }), radius: 1.2, height: 2.5 };
    expect(q.isFree(cart)).toBe(true);
    expect(q.isFree({ ...cart, x: 0, z: 0 })).toBe(false);
    const west = q.move(cart, -500, 0);
    expect(west.hit).toBe(true);
    expect(west.x).toBeGreaterThanOrEqual(5002);
    expect(west.x).toBeCloseTo(5002, 9);
    expect(west.z).toBe(-8850);
    expect(q.floorAt(cart)).toBe(world.groundAt(5060, -8850));
    // East along the north side of the edge block, drifting south: it ends in the corner between the edge of the
    // world and the block's north wall, free on every step.
    let m = { ...cart, x: 5200, z: -8990 };
    for (let i = 0; i < 400; i++) {
      const to = q.move(m, 0.5, 0.1);
      m = { ...m, x: to.x, z: to.z };
      if (!q.isFree(m)) throw new Error(`push ${i}: (${m.x}, ${m.z}) is not free`);
    }
    expect(m.x).toBeLessThanOrEqual(5298);
    expect(m.x).toBeCloseTo(5298, 9);
    expect(m.z).toBeCloseTo(-8960 - 1.2, 3);
  });
});

describe('where the world gets its size and its start', () => {
  it('takes the start from the manifest when it names one', () => {
    const { manifest, dropped } = checkManifest({ version: 1, y0: 0, buildings: [], spawn: { x: 5100, z: -8950, yawDeg: 135 } });
    expect(dropped).toEqual([]);
    const world = buildWorld(manifest, farTerrain());
    expect(world.spawn).toEqual({ x: 5100, z: -8950, yawDeg: 135, pitchDeg: 0 });
  });

  it('says so when the start in the manifest is not one, and goes on without it', () => {
    const { manifest, dropped } = checkManifest({ version: 1, y0: 0, buildings: [], spawn: { x: 'north' } });
    expect(dropped).toEqual(['spawn: expected { x, z, yawDeg?, pitchDeg? }']);
    expect(buildWorld(manifest, null).spawn).toEqual({ ...DEFAULT_SPAWN });
  });

  it('uses the campus start on the campus, with or without terrain', () => {
    const campus = manifestOf(building('tower', box(-29, -23, 29, 23)));
    expect(buildWorld(campus, null).spawn).toEqual({ ...DEFAULT_SPAWN });
    expect(buildWorld(null, null).spawn).toEqual({ ...DEFAULT_SPAWN });
  });

  it('without terrain, lays flat ground under everything the data places, not under the origin', () => {
    const world = buildWorld(manifestOf(building('a', box(3000, 700, 3040, 730)), building('b', box(3400, 900, 3420, 960))), null, [
      { id: 'statue', name: 'Statue', path: 'models/x.glb', x: 3600, z: 650, collision: box(3598, 648, 3602, 652) },
    ]);
    expect(world.heightfield.isFlat).toBe(true);
    expect(world.bounds.minX).toBeLessThan(3000 - 90);
    expect(world.bounds.maxX).toBeGreaterThan(3602 + 90);
    expect(world.bounds.minZ).toBeLessThan(648 - 90);
    expect(world.bounds.maxZ).toBeGreaterThan(960 + 90);
    expect(world.bounds.minX).toBeGreaterThan(2000); // and no more than that: the origin is not in this world
    expect(inside(world, world.spawn)).toBe(true);
    const s = createPlayerState();
    placeOnGround(s, 3010, 715, world); // inside building a
    expect(legal(world, s)).toBe(true);
    expect(world.groundAt(s.x, s.z)).toBe(0);
  });

  it('looks for free ground as far as the world is wide', () => {
    // One block 900 m across: further than any fixed search distance would reach from its middle.
    const meta: TerrainMeta = { minX: -600, minZ: -600, cell: 50, width: 25, depth: 25, minY: 0, maxY: 0, source: 'flat' };
    const world = buildWorld(manifestOf(building('huge', box(-450, -450, 450, 450))), new Heightfield(meta, new Float32Array(25 * 25)));
    const s = createPlayerState();
    expect(placeOnGround(s, 0, 0, world)).toBe(true);
    expect(legal(world, s)).toBe(true);
  });
});
