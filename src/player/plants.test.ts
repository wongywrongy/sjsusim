/**
 * Tree trunks, hedges and shrubs as things that stop a body, and the two rules that keep ways open.
 * First on made-up ground, then on the real campus if public/data is there.
 */
import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { AreaFeature, BuildingEntry, Manifest, TerrainMeta, TreeRecord, XZ } from '../../shared/types';
import { Heightfield } from '../app/heightfield';
import { buildWorld, checkManifest } from '../app/world';
import { CollisionWorld, newMoveResult } from './collision';
import { PASSAGE, type PlantData, type Round, type TrunkVariant, Walkways, addClumps, addPlants, addRounds, plantId, standPlants, trunkRounds } from './plants';
import { createWorldQuery, playerMover } from './query';
import { placeOnGround, stepPlayer } from './sim';
import { PLAYER, createPlayerState, emptyCommand } from './state';
import { checkStructures } from './structures';

const box = (x0: number, z0: number, x1: number, z1: number): XZ[] => [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
const round = (x: number, z: number, radius = 0.3, more: Partial<Round> = {}): Round => ({ id: plantId('tree', x, z), x, z, radius, y: 0, height: 8, ...more });
const walker = (y = 0) => ({ y, height: PLAYER.height, stepUp: PLAYER.stepUp });

/** Push a walker's circle straight at a point for a while; where it ends up. */
function push(c: CollisionWorld, from: XZ, to: XZ, y = 0, steps = 400): XZ {
  const out = newMoveResult();
  let [x, z] = from;
  for (let n = 0; n < steps; n++) {
    const d = Math.hypot(to[0] - x, to[1] - z);
    if (d < 0.05) break;
    c.move(x, z, ((to[0] - x) / d) * 0.04, ((to[1] - z) / d) * 0.04, PLAYER.radius, out, walker(y));
    x = out.x;
    z = out.z;
    expect(c.isFree(x, z, PLAYER.radius, walker(y))).toBe(true);
  }
  return [x, z];
}

describe('a trunk in open ground', () => {
  it('stops a walker at its bark and lets them slide around it', () => {
    const c = new CollisionWorld();
    const report = addRounds(c, [round(10, 0, 0.3)]);
    expect(report).toMatchObject({ trunks: 1, thinned: 0, skipped: [] });
    expect(c.solidAt(10, 0, walker())).toBe('tree:100:0');
    // Head-on: stopped a trunk's and a body's radius away, give or take the eight flat sides.
    const [x, z] = push(c, [5, 0], [10, 0]);
    expect(z).toBeCloseTo(0, 3);
    expect(10 - x).toBeGreaterThan(0.3 + PLAYER.radius - 0.03);
    expect(10 - x).toBeLessThan(0.3 + PLAYER.radius + 0.03);
    // On a slanted line through the trunk: around it and on to the far side.
    const [fx, fz] = push(c, [5, -1], [15, 1], 0, 600);
    expect(Math.hypot(fx - 15, fz - 1)).toBeLessThan(0.1);
  });

  it('is as thick from every side', () => {
    const c = new CollisionWorld();
    addRounds(c, [round(0, 0, 0.5)]);
    for (let k = 0; k < 16; k++) {
      const a = (k / 16) * Math.PI * 2;
      const [x, z] = push(c, [Math.cos(a) * 4, Math.sin(a) * 4], [0, 0]);
      expect(Math.hypot(x, z)).toBeGreaterThan(0.5 + PLAYER.radius - 0.04);
      expect(Math.hypot(x, z)).toBeLessThan(0.5 + PLAYER.radius + 0.04);
    }
  });

  it('stands from under the ground to its top and no higher', () => {
    const c = new CollisionWorld();
    addRounds(c, [round(0, 0, 0.3, { y: 2, height: 4 })]);
    expect(c.solidAt(0, 0, walker(2))).not.toBeNull(); // at its foot
    expect(c.solidAt(0, 0, walker(1.86))).not.toBeNull(); // on a street drawn 0.14 m lower
    expect(c.solidAt(0, 0, walker(5.5))).not.toBeNull(); // a head still in the crown
    expect(c.solidAt(0, 0, walker(6.2))).toBeNull(); // on a terrace above the tree
    expect(c.solidAt(0, 0)).not.toBeNull(); // whoever does not say how high they are is kept out
    // A tree under a canopy stands; one inside a block at its own height does not.
    const d = new CollisionWorld();
    d.addRing('canopy', box(-5, -5, 5, 5), { lo: 3, hi: 3.4 });
    d.addRing('planter', box(10, -5, 20, 5), { lo: 0, hi: 0.9 });
    const report = addRounds(d, [round(0, 0), round(15, 0)]);
    expect(report.trunks).toBe(1);
    expect(report.skipped.map((s) => `${s.id} ${s.why}`)).toEqual(['tree:150:0 inside']);
  });

  it('gives the same world whatever the order of the file', () => {
    const rounds = [round(3, 1), round(1, 5), round(3.9, 1.2), round(-4, 0), round(1, 5.8)];
    const a = new CollisionWorld();
    const b = new CollisionWorld();
    const ra = addRounds(a, rounds);
    const rb = addRounds(b, [...rounds].reverse());
    expect(rb).toEqual(ra);
    for (const p of rounds) expect(b.solidAt(p.x, p.z, walker())).toBe(a.solidAt(p.x, p.z, walker()));
  });

  it('can be stood again in another world exactly as they went in, with no rules', () => {
    const game = new CollisionWorld();
    game.addRing('hall', box(0, 0, 20, 10));
    game.addRing('shed', box(0, 13, 20, 20));
    const report = addRounds(game, [round(10, 11.5, 0.6), round(30, 5, 0.2), round(10, 5)]); // thinned, kept, inside
    expect(report.standing.rounds.map((t) => [t.id, t.radius])).toEqual([['tree:100:115', 0.3], ['tree:300:50', 0.2]]);
    // A planner's world with a lamp post right beside the thinned trunk: the rules would now leave that trunk out.
    const planner = new CollisionWorld();
    planner.addRing('hall', box(0, 0, 20, 10));
    planner.addRing('shed', box(0, 13, 20, 20));
    planner.addRing('lamp', box(9.9, 10.1, 10.1, 10.3));
    standPlants(planner, report.standing);
    for (const [x, z] of [[10, 11.5], [30, 5], [10.3, 11.5], [30.25, 5]] as XZ[]) expect(planner.solidAt(x, z, walker()) !== null).toBe(game.solidAt(x, z, walker()) !== null);
    expect(planner.solidAt(10, 11.5, walker())).toBe('tree:100:115');
  });

  it('ignores rounds that are not numbers', () => {
    const c = new CollisionWorld();
    const report = addRounds(c, [round(Number.NaN, 0), round(0, 0, -1), round(0, 0, 0.3, { height: 0 }), round(5, 5)]);
    expect(report.trunks).toBe(1);
  });
});

describe('the rules that keep ways open', () => {
  const hall = () => {
    const c = new CollisionWorld();
    c.addRing('hall', box(0, 0, 20, 10));
    return c;
  };

  it('leaves out a trunk inside a building', () => {
    const c = hall();
    const report = addRounds(c, [round(10, 5)]);
    expect(report.trunks).toBe(0);
    expect(report.skipped).toEqual([{ id: 'tree:100:50', x: 10, z: 5, why: 'inside' }]);
  });

  it('keeps a trunk beside one wall: the other side is open', () => {
    const c = hall();
    const report = addRounds(c, [round(10, 11, 0.3)]); // 1 m from the wall, too close to pass between
    expect(report).toMatchObject({ trunks: 1, thinned: 0, skipped: [] });
    const [x, z] = push(c, [5, 10.6], [15, 12.4], 0, 800); // a line that brushes the trunk: past it on the open side
    expect(Math.hypot(x - 15, z - 12.4)).toBeLessThan(0.1);
  });

  it('leaves out a trunk in a gap between two buildings that it would close', () => {
    const c = hall();
    c.addRing('shed', box(0, 12, 20, 20)); // a 2 m wide alley
    const report = addRounds(c, [round(10, 11, 0.3)]);
    expect(report.skipped.map((s) => s.why)).toEqual(['passage']);
    const [x] = push(c, [-2, 11], [22, 11], 0, 900);
    expect(x).toBeGreaterThan(21.9); // still a way through
  });

  it('leaves out a trunk in a gap only a walker fits through', () => {
    const c = hall();
    c.addRing('shed', box(0, 11, 20, 20)); // 1 m wide: less than a walkway, but walkable
    const report = addRounds(c, [round(10, 10.5, 0.1)]);
    expect(report.skipped.map((s) => s.why)).toEqual(['passage']);
  });

  it('makes a thick trunk thinner where that leaves a walkway on each side', () => {
    const c = hall();
    c.addRing('shed', box(0, 13, 20, 20)); // 3 m between the walls
    const report = addRounds(c, [round(10, 11.5, 0.6)]);
    expect(report).toMatchObject({ trunks: 1, thinned: 1, skipped: [] });
    // 1.5 m to each wall, 0.3 m of trunk: 1.2 m of walkway on either side.
    expect(c.isFree(10, 10.6, PASSAGE / 2, walker())).toBe(true);
    expect(c.isFree(10, 12.4, PASSAGE / 2, walker())).toBe(true);
    expect(c.solidAt(10, 11.5, walker())).not.toBeNull();
  });

  it('keeps a trunk in a wide gap as it is', () => {
    const c = hall();
    c.addRing('shed', box(0, 14, 20, 20)); // 4 m
    expect(addRounds(c, [round(10, 12, 0.3)])).toMatchObject({ trunks: 1, thinned: 0, skipped: [] });
  });

  it('does not let two trunks and a wall close a way between them', () => {
    const c = hall();
    // A row beside the wall, 1 m apart: each one alone leaves the open side free; none may close the strip behind the row.
    const row = [round(8, 11.2, 0.3), round(9, 11.2, 0.3), round(10, 11.2, 0.3)];
    addRounds(c, row);
    const [x] = push(c, [5, 13], [15, 13], 0, 800);
    expect(x).toBeGreaterThan(14.9);
  });

  it('leaves out a trunk that would leave a mapped way less than 1.2 m wide', () => {
    const ways = new Walkways([
      { kind: 'path', width: 2, points: [[0, 0], [50, 0]] },
      { kind: 'path', width: 3, points: [[0, 20], [25, 20], [50, 22]] },
      { kind: 'corridor', width: 2, points: [[0, 40], [50, 40]] }, // indoors: not a way a tree stands in
    ]);
    expect(ways.clearBeside(10, 0, 0.3)).toBeCloseTo(0.7, 6); // in the middle of 2 m
    expect(ways.clearBeside(10, 0.8, 0.3)).toBeCloseTo(1.5, 6); // near its edge: the other side is nearly whole
    expect(ways.clearBeside(10, 1.4, 0.3)).toBe(Infinity); // beside it
    expect(ways.clearBeside(10, 20, 0.3)).toBeCloseTo(1.2, 6);
    expect(ways.clearBeside(10, 40, 0.3)).toBe(Infinity);
    const c = new CollisionWorld();
    const report = addRounds(c, [round(10, 0), round(20, 0.8), round(30, 1.4), round(10, 20), round(40, 40)], { walkways: ways });
    expect(report.trunks).toBe(4);
    expect(report.skipped).toEqual([{ id: 'tree:100:0', x: 10, z: 0, why: 'walkway' }]);
  });
});

describe('hedges and shrubs', () => {
  it('stand as outlines with a height, except across a mapped way or inside a building', () => {
    const c = new CollisionWorld();
    c.addRing('hall', box(0, 0, 20, 10));
    const ways = new Walkways([{ kind: 'path', width: 2, points: [[30, -10], [30, 30]] }]);
    const report = addClumps(
      c,
      [
        { id: 'plant:0', ring: box(22, 12, 28, 13), y: 0, height: 1.1 }, // a hedge beside the way
        { id: 'plant:1', ring: box(26, 20, 34, 21), y: 0, height: 1.1 }, // one drawn across it
        { id: 'plant:2', ring: box(5, 4, 6, 5), y: 0, height: 1.1 }, // one inside the hall
        { id: 'plant:3', ring: [[0, 0]] as XZ[], y: 0, height: 1 }, // not an outline
      ],
      { walkways: ways },
    );
    expect(report.clumps).toBe(1);
    expect(report.skipped.map((s) => `${s.id} ${s.why}`)).toEqual(['plant:1 walkway', 'plant:2 inside']);
    expect(c.solidAt(25, 12.5, walker())).toBe('plant:0');
    expect(c.solidAt(25, 12.5, walker(1.5))).toBeNull(); // a body standing higher than the hedge
    const [, z] = push(c, [25, 16], [25, 8]);
    expect(z).toBeGreaterThan(13 + PLAYER.radius - 0.01);
  });
});

describe('trunks from the tree files', () => {
  const variants: TrunkVariant[] = [
    { kind: 'elm', height: 10, radius: 3, base: 3, reach: [0.5, 0.5], dbh: 0.4 },
    { kind: 'clump_palm', height: 4, radius: 1.2, base: 1, reach: [0.3, 0.3], dbh: 0.16 },
  ];
  const tree = (x: number, z: number, more: Partial<TreeRecord> = {}): TreeRecord => ({ x, y: 0, z, height: 10, crownRadius: 3, source: 'lidar', ...more });

  it('are as thick as the model that stands there, at its real size', () => {
    const [same, tall] = trunkRounds([tree(0, 0, { species: 'elm' }), tree(20, 0, { species: 'elm', height: 15, crownRadius: 4.5 })], variants);
    expect(same).toMatchObject({ id: 'tree:0:0', x: 0, z: 0, y: 0, height: 10 });
    expect(same!.radius).toBeCloseTo(0.2, 6); // 0.4 m across at breast height
    expect(tall!.radius).toBeCloseTo(0.3, 6); // one and a half times the model
    expect(tall!.height).toBe(15);
  });

  it('take the ground they are given, and name trees by where they stand', () => {
    const [a] = trunkRounds([tree(12.34, -7.06, { species: 'elm', y: 3 })], variants, { groundAt: () => 2.5 });
    expect(a).toMatchObject({ id: 'tree:123:-71', y: 2.5 });
    const [b] = trunkRounds([tree(12.34, -7.06, { species: 'elm', y: 3 })], variants);
    expect(b!.y).toBe(3);
  });

  it('give a clump of palm stems one body', () => {
    const [clump] = trunkRounds([tree(0, 0, { species: 'palm_clump', height: 4, crownRadius: 1.2 })], variants);
    expect(clump!.radius).toBeGreaterThanOrEqual(0.3);
  });

  it('are none without trees or without the table of models', () => {
    expect(trunkRounds([], variants)).toEqual([]);
    expect(trunkRounds([tree(0, 0)], [])).toEqual([]);
    const c = new CollisionWorld();
    expect(addPlants(c, {}, () => 0)).toEqual({ trunks: 0, thinned: 0, clumps: 0, skipped: [], standing: { rounds: [], clumps: [] } });
    expect(addPlants(c, { trees: [tree(0, 0)], variants: null, solid: null }, () => 0).trunks).toBe(0);
    expect(c.wallCount).toBe(0);
  });

  it('go into the world with everything else, and a broken file costs only the plants', () => {
    const flat = Heightfield.flatOver({ minX: -50, minZ: -50, maxX: 50, maxZ: 50 });
    const hall = { id: 'hall', name: 'hall', footprint: [{ outer: box(0, 0, 20, 10) }], height: 10, baseY: 0, anchor: [0, 0, 0], collision: { type: 'footprint' } } as unknown as BuildingEntry;
    const manifest = { version: 1, y0: 0, buildings: [hall] } as Manifest;
    const data: PlantData = { trees: [tree(-10, -10, { species: 'elm' }), tree(10, 5, { species: 'elm' })], variants, solid: [{ id: 'plant:0', ring: box(-20, 20, -10, 21), height: 1.2 }] };
    const w = buildWorld(manifest, flat, [], null, data);
    expect(w.plants).toMatchObject({ trunks: 1, clumps: 1 });
    expect(w.plants.skipped.map((s) => s.why)).toEqual(['inside']);
    const q = createWorldQuery(w);
    expect(q.isFree({ x: -10, y: 0, z: -10, radius: 0.35, height: 1.8, stepUp: 0.4 })).toBe(false);
    expect(q.isFree({ x: -12, y: 0, z: -10, radius: 0.35, height: 1.8, stepUp: 0.4 })).toBe(true);
    expect(q.isFree({ x: -15, y: 0, z: 20.5, radius: 0.35, height: 1.8, stepUp: 0.4 })).toBe(false); // in the hedge
    // A cart with small wheels and a low body is stopped by the same trunk.
    expect(q.isFree({ x: -10, y: 0, z: -10, radius: 0.6, height: 0.9, stepUp: 0.1 })).toBe(false);
    const broken = buildWorld(manifest, flat, [], null, { trees: [null, 7, 'tree'] as unknown as TreeRecord[], variants, solid: [{ id: 'x', ring: null, height: 1 }] as unknown as PlantData['solid'] });
    expect(broken.plants.trunks).toBe(0);
    expect(broken.collision.solidAt(10, 5)).toBe('hall');
    expect(buildWorld(manifest, flat).plants).toMatchObject({ trunks: 0, thinned: 0, clumps: 0, skipped: [] });
  });
});

const url = (file: string) => new URL(`../../public/${file}`, import.meta.url);
const FILES = ['data/manifest.json', 'data/terrain.json', 'data/terrain.bin', 'data/structures.json', 'data/trees.json', 'data/areas.json', 'data/nav/walk.json', 'models/nature/trees/trees.json'];

describe.skipIf(!FILES.every((f) => existsSync(url(f))))('the real campus (public/data/trees.json)', () => {
  const json = <T>(file: string): T => JSON.parse(readFileSync(url(file), 'utf8')) as T;
  const load = () => {
    const { manifest } = checkManifest(json('data/manifest.json'));
    const bin = readFileSync(url('data/terrain.bin'));
    const hf = Heightfield.fromFiles(json<TerrainMeta>('data/terrain.json'), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
    const { file } = checkStructures(json('data/structures.json'));
    const data: PlantData = {
      trees: json<TreeRecord[]>('data/trees.json'),
      variants: json<{ variants: TrunkVariant[] }>('models/nature/trees/trees.json').variants,
      areas: json<AreaFeature[]>('data/areas.json'),
      ways: json<{ edges: { kind: string; width: number; points: XZ[] }[] }>('data/nav/walk.json').edges,
    };
    return { bare: buildWorld(manifest, hf, [], file), w: buildWorld(manifest, hf, [], file, data), data, hf };
  };
  const world = load();

  it('makes nearly every mapped tree solid, and says which ones it left out', () => {
    const { w, data, hf } = world;
    const rounds = trunkRounds(data.trees!, data.variants!, { areas: data.areas, groundAt: hf.heightAt });
    expect(rounds.length).toBeGreaterThan(data.trees!.length * 0.98);
    expect(w.plants.trunks + w.plants.skipped.length).toBe(rounds.length);
    expect(w.plants.trunks).toBeGreaterThan(rounds.length * 0.95);
    const left = new Set(w.plants.skipped.map((s) => s.id));
    for (const t of rounds) {
      if (left.has(t.id)) continue;
      expect(w.collision.solidAt(t.x, t.z, walker(t.y)), `${t.id} at ${t.x}, ${t.z}`).not.toBeNull();
    }
  });

  it('stops a walker at twelve trunks on campus, from four sides each', () => {
    const { w, data, hf } = world;
    const left = new Set(w.plants.skipped.map((s) => s.id));
    const rounds = trunkRounds(data.trees!, data.variants!, { areas: data.areas, groundAt: hf.heightAt }).filter((t) => !left.has(t.id) && Math.hypot(t.x, t.z) < 350);
    expect(rounds.length).toBeGreaterThan(100);
    let tried = 0;
    for (let i = 0; i < 12; i++) {
      const t = rounds[Math.floor(((i + 0.5) / 12) * rounds.length)]!;
      for (const [dx, dz] of [[3, 0], [-3, 0], [0, 3], [0, -3]] as XZ[]) {
        const s = createPlayerState();
        // Start 3 m away on open, level ground; other trees, walls and steps are not this test.
        if (!w.collision.isFree(t.x + dx, t.z + dz, 1.5, walker(hf.heightAt(t.x + dx, t.z + dz))) || w.floors.near(t.x, t.z)) continue;
        if (Math.abs(hf.heightAt(t.x + dx, t.z + dz) - t.y) > 0.3 || !placeOnGround(s, t.x + dx, t.z + dz, w)) continue;
        tried++;
        for (let n = 0; n < 240; n++) {
          const cmd = emptyCommand(Math.atan2(t.x - s.x, -(t.z - s.z)), 0);
          cmd.moveZ = 1;
          stepPlayer(s, cmd, w);
        }
        const d = Math.hypot(s.x - t.x, s.z - t.z);
        expect(d, `${t.id} from ${dx}, ${dz}`).toBeGreaterThan(t.radius * 0.9 + PLAYER.radius - 0.02);
        expect(d, `${t.id} from ${dx}, ${dz}`).toBeLessThan(t.radius * 1.1 + PLAYER.radius + 0.08);
      }
    }
    expect(tried).toBeGreaterThanOrEqual(24);
  });

  it('leaves every way of the walk graph as wide as the rule says', () => {
    const { w, data } = world;
    const ways = new Walkways(data.ways!);
    const left = new Set(w.plants.skipped.map((s) => s.id));
    for (const t of trunkRounds(data.trees!, data.variants!, { areas: data.areas })) {
      if (!left.has(t.id)) expect(ways.clearBeside(t.x, t.z, t.radius), t.id).toBeGreaterThanOrEqual(PASSAGE);
    }
  });

  it('still lets the walker down the Student Union stairs to the theater doors', () => {
    const { w } = world;
    const { file } = checkStructures(json('data/structures.json'));
    const su = file.structures.find((s) => s.floors.some((f) => f.id === 'court' && f.y !== undefined && Math.abs(f.y + 4.1) < 0.011));
    if (!su) return;
    const mid = (id: string): XZ => {
      const ring = su.floors.find((f) => f.id === id)!.ring;
      return [ring.reduce((n, p) => n + p[0], 0) / ring.length, ring.reduce((n, p) => n + p[1], 0) / ring.length];
    };
    const q = createWorldQuery(w);
    const s = createPlayerState();
    expect(placeOnGround(s, 283.5, -196.5, w)).toBe(true);
    for (const [tx, tz] of [mid('court stair 2'), mid('court landing'), mid('court stair 1'), [292, -183], [298.7, -173.4]] as XZ[]) {
      for (let n = 0; n < 900 && Math.hypot(tx - s.x, tz - s.z) > 0.25; n++) {
        const cmd = emptyCommand(Math.atan2(tx - s.x, -(tz - s.z)), 0);
        cmd.moveZ = 1;
        stepPlayer(s, cmd, w);
        expect(q.isFree(playerMover(s))).toBe(true);
      }
    }
    expect(Math.hypot(s.x - 298.7, s.z + 173.4)).toBeLessThan(0.25);
    expect(s.y).toBeCloseTo(-4.1, 2);
  });
});
