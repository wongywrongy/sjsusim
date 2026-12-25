/**
 * Terraces, outside stairs, railings and blocks from structures.json: what a body stands on and what stops it.
 * First on a made-up building, then on the real Student Union if public/data is there.
 */
import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { BuildingEntry, Manifest, Mover, StructuresFile, TerrainMeta, XZ } from '../../shared/types';
import { Heightfield } from '../app/heightfield';
import { buildWorld, checkManifest } from '../app/world';
import { createWorldQuery, playerMover } from './query';
import { placeOnGround, stepPlayer } from './sim';
import { PLAYER, createPlayerState, emptyCommand } from './state';
import { StructureFloors, checkStructures, replaced } from './structures';

const box = (x0: number, z0: number, x1: number, z1: number): XZ[] => [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
const building = (id: string, ring: XZ[]): BuildingEntry =>
  ({ id, name: id, footprint: [{ outer: ring }], height: 10, baseY: 0, anchor: [ring[0]![0], 0, ring[0]![1]], collision: { type: 'footprint' } }) as unknown as BuildingEntry;
const manifestOf = (...buildings: BuildingEntry[]): Manifest => ({ version: 1, y0: 0, buildings }) as Manifest;

/**
 * A hall from x 0 to 20, z 0 to 20, on flat ground at 0. In front of it (z 20 to 30): a terrace at +1.2 reached by a
 * stair on the west and a ramp on the east, with a railing along its south edge and a canopy overhead.
 */
const hall: StructuresFile = {
  structures: [
    {
      building: 'hall',
      floors: [
        { id: 'terrace', ring: box(5, 20, 15, 30), y: 1.2 },
        { id: 'stair', ring: box(0, 20, 5, 30), slope: [0, 25, 0, 5, 25, 1.2], riser: 0.15 },
        { id: 'ramp', ring: box(15, 20, 25, 30), slope: [25, 0, 0, 15, 0, 1.2] },
        { id: 'bleachers', ring: box(30, 20, 40, 30), slope: [30, 0, 0, 40, 0, 5], riser: 0.5 },
      ],
      walls: [
        [5, 30, 15, 30, 1.2, 2.3], // railing on the terrace's south edge
        [8, 24, 12, 24, 3.6, 4.2], // a beam overhead
        [8, 27, 12, 27, 1.2, 1.4], // a curb on the terrace, lower than a step
      ],
      blocks: [
        { ring: box(0, 0, 20, 20), lo: 0, hi: 10 }, // the hall itself
        { ring: box(5, 20, 15, 30), lo: 0, hi: 1.2 }, // the mass under the terrace
      ],
    },
  ],
};
const world = () => buildWorld(manifestOf(building('hall', box(0, 0, 20, 20)), building('shed', box(60, 0, 70, 10))), Heightfield.flatOver({ minX: -100, minZ: -100, maxX: 200, maxZ: 200 }), [], hall);
const body = (x: number, z: number, y: number, more: Partial<Mover> = {}): Mover => ({ x, y, z, radius: PLAYER.radius, height: PLAYER.height, stepUp: PLAYER.stepUp, ...more });

/** Walk straight toward (tx, tz) for at most `ticks` steps. */
function walkTo(w: ReturnType<typeof world>, s: ReturnType<typeof createPlayerState>, tx: number, tz: number, ticks = 900): void {
  for (let n = 0; n < ticks && Math.hypot(tx - s.x, tz - s.z) > 0.2; n++) {
    const cmd = emptyCommand(Math.atan2(tx - s.x, -(tz - s.z)), 0);
    cmd.moveZ = 1;
    stepPlayer(s, cmd, w);
  }
}

describe('floors from structures.json', () => {
  const floors = new StructureFloors();
  for (const f of hall.structures[0]!.floors) floors.add(f);

  it('gives the highest floor a body can step on, and none where only the ground is', () => {
    expect(floors.floorAt(10, 25, 1.3)).toBe(1.2);
    expect(floors.floorAt(10, 25, 0.4)).toBeNull(); // from the ground the terrace is out of reach
    expect(floors.floorAt(50, 50, 9)).toBeNull();
  });

  it('is linear along a slope and constant beyond its two lines', () => {
    expect(floors.floorAt(2.5, 22, 9)).toBeCloseTo(0.6, 9);
    expect(floors.floorAt(2.5, 29, 9)).toBeCloseTo(0.6, 9); // the lines run across the slope, at any z
    expect(floors.floorAt(20, 25, 9)).toBeCloseTo(0.6, 9); // the ramp climbs toward smaller x
    expect(floors.floorAt(0.01, 25, 9)).toBeCloseTo(0.0024, 6);
    expect(floors.riserAt(2.5, 25, 9)).toBe(0.15);
    expect(floors.riserAt(20, 25, 9)).toBe(0);
  });

  it('knows where it has something to say', () => {
    expect(floors.near(10, 25)).toBe(true);
    expect(floors.near(-80, -80)).toBe(false);
  });
});

describe('the world with a structure in it', () => {
  it('counts what it took and lets the blocks replace that building\'s outline, and only that one', () => {
    const w = world();
    expect(w.structures).toEqual({ buildings: 1, floors: 4, walls: 3, blocks: 2 });
    expect([...replaced(hall)]).toEqual(['hall']);
    expect(w.collision.solidAt(10, 10)).toBe('hall'); // the block, where the outline was
    expect(w.collision.solidAt(65, 5)).toBe('shed'); // a building without blocks keeps its outline
    // The hall's block has a top: a bird at 12 m flies over it, a walker does not get in.
    expect(w.collision.solidAt(10, 10, { y: 12, height: 1.8, stepUp: 0.4 })).toBeNull();
    expect(w.collision.solidAt(10, 10, { y: 0, height: 1.8, stepUp: 0.4 })).toBe('hall');
  });

  it('is the same world as before without the file', () => {
    const plain = buildWorld(manifestOf(building('hall', box(0, 0, 20, 20))), Heightfield.flatOver({ minX: -100, minZ: -100, maxX: 200, maxZ: 200 }));
    expect(plain.structures).toEqual({ buildings: 0, floors: 0, walls: 0, blocks: 0 });
    expect(plain.collision.solidAt(10, 10)).toBe('hall');
    expect(plain.floors.near(10, 25)).toBe(false);
    expect(createWorldQuery(plain).floorAt(body(10, 25, 0))).toBe(0);
  });

  it('walks the player up the stair onto the terrace and down the ramp', () => {
    const w = world();
    const s = createPlayerState();
    placeOnGround(s, -3, 25, w);
    expect(s.y).toBe(0);
    let rise = 0;
    for (const [tx, tz] of [[10, 25.5], [27, 25.5]] as XZ[]) {
      const before = s.y;
      walkTo(w, s, tx, tz);
      rise = Math.max(rise, s.y - before);
    }
    expect(Math.hypot(s.x - 27, s.z - 25.5)).toBeLessThan(0.25);
    expect(s.y).toBeCloseTo(0, 6); // back on the ground past the foot of the ramp
    expect(rise).toBeCloseTo(1.2, 2); // it was up on the terrace in between
  });

  it('stops a walker at the mass under the terrace, the railing on it, and seats too tall to climb', () => {
    const w = world();
    const s = createPlayerState();
    placeOnGround(s, 10, 35, w);
    walkTo(w, s, 10, 25, 300); // from the south, on the ground, straight at the terrace
    expect(s.z).toBeGreaterThan(30 + PLAYER.radius - 0.01);
    expect(s.y).toBe(0);

    placeOnGround(s, 10, 22, w, 1.2);
    expect(s.y).toBe(1.2);
    walkTo(w, s, 10, 35, 300); // on the terrace, south toward the railing: over the curb, under the beam, then stopped
    expect(s.y).toBe(1.2);
    expect(s.z).toBeGreaterThan(28);
    expect(s.z).toBeLessThan(30 - PLAYER.radius + 0.01);

    placeOnGround(s, 28, 25, w);
    walkTo(w, s, 38, 25, 300); // risers of half a meter
    expect(s.x).toBeLessThan(30.1);
  });

  // QA's case, from the Student Union's sunken court: seats with risers of 0.475 m, taller than a step of 0.4 m, on
  // ground half a meter below them. A walker passes under their low edge; a jump lifts it the last step onto them.
  it('never leaves a body for good on seats too tall to climb: it walks along them and down, only not up', () => {
    // Eight rows up a slope that runs along (0.8, 0.6), like the real ones not square to the axes.
    const up: XZ = [0.8, 0.6];
    const bowl: StructuresFile = {
      structures: [{ building: 'bowl', floors: [{ id: 'seats', ring: [[52.4, 18.8], [60.4, 24.8], [55.6, 31.2], [47.6, 25.2]], slope: [50, 22, 0.475, 58, 28, 4.275], riser: 0.475 }], walls: [], blocks: [] }],
    };
    const w = buildWorld(manifestOf(building('shed', box(60, 0, 70, 10))), Heightfield.flatOver({ minX: -100, minZ: -100, maxX: 200, maxZ: 200 }), [], bowl);
    const q = createWorldQuery(w);
    const yawOf = (dx: number, dz: number) => Math.atan2(dx, -dz);
    const push = (s: ReturnType<typeof createPlayerState>, dx: number, dz: number, ticks: number, jump = false) => {
      const cmd = emptyCommand(yawOf(dx, dz), 0);
      cmd.moveZ = 1;
      for (let n = 0; n < ticks; n++) {
        cmd.jump = jump && s.grounded;
        stepPlayer(s, cmd, w);
        expect(q.isFree(playerMover(s))).toBe(true);
      }
    };
    const along = (s: { x: number; z: number }) => (s.x - 50) * up[0] + (s.z - 22) * up[1]; // meters past the low edge

    const s = createPlayerState();
    placeOnGround(s, 50 - 2 * up[0], 22 - 2 * up[1], w);
    push(s, up[0], up[1], 240, true); // at the seats, jumping all the way
    for (let n = 0; n < 60; n++) stepPlayer(s, emptyCommand(yawOf(up[0], up[1]), 0), w);
    expect(s.grounded).toBe(true);
    expect(s.y).toBeGreaterThan(0.475 - 1e-9); // lifted onto the seats
    expect(s.y).toBeCloseTo(q.floorAt(playerMover(s)), 9);
    expect(along(s)).toBeLessThan(1.5); // and no further up them than a jump reaches

    const on = { ...s };
    for (const jump of [false, true]) {
      const t = { ...on };
      push(t, up[0], up[1], 120, jump); // up: too tall, with or without jumping
      expect(along(t) - along(on)).toBeLessThan(0.02);
    }
    for (const side of [1, -1]) {
      const t = { ...on };
      push(t, -up[1] * side, up[0] * side, 60); // along the row, both ways
      expect(Math.hypot(t.x - on.x, t.z - on.z)).toBeGreaterThan(1);
      expect(t.y).toBeCloseTo(on.y, 4);
    }
    for (const turn of [0, 0.7, -0.7]) {
      const t = { ...on };
      const [dx, dz] = [-up[0] * Math.cos(turn) + up[1] * Math.sin(turn), -up[1] * Math.cos(turn) - up[0] * Math.sin(turn)];
      push(t, dx, dz, 120); // down, straight and at a slant: off the seats and back on the ground
      expect(along(t)).toBeLessThan(-1);
      expect(t.y).toBe(0);
    }
  });

  it('pushes a body out that is not free where it stands, on its next step, instead of holding it for good', () => {
    const w = world();
    const q = createWorldQuery(w);
    // In the mass under the terrace, feet on the ground: as if the block had arrived around it.
    const s = createPlayerState();
    Object.assign(s, { x: 10, y: 0, z: 25, grounded: true });
    expect(q.isFree(playerMover(s))).toBe(false);
    const cmd = emptyCommand(0, 0);
    cmd.moveZ = 1;
    stepPlayer(s, cmd, w);
    expect(q.isFree(playerMover(s))).toBe(true);
    expect(Math.hypot(s.x - 10, s.z - 25)).toBeLessThan(6); // the nearest way out, not somewhere across the map
    const out = { x: s.x, z: s.z };
    walkTo(w, s, s.x + (s.x - 10) * 2, s.z + (s.z - 25) * 2, 120); // and on from there
    expect(Math.hypot(s.x - out.x, s.z - out.z)).toBeGreaterThan(1);

    // The same for any body through ctx.query, here a wide one.
    const cart = body(10, 25, 0, { radius: 0.8 });
    const to = q.move(cart, 0.05, 0);
    expect(to.hit).toBe(true);
    expect(q.isFree({ ...cart, x: to.x, z: to.z })).toBe(true);
    // And a body that is free is not moved about: one step is one step.
    const free = body(-3, 25, 0);
    expect(q.move(free, 0.05, 0)).toEqual({ x: -2.95, z: 25, hit: false });
  });

  it('answers ctx.query for any body: floor, walls that cross it, room to stand', () => {
    const q = createWorldQuery(world());
    expect(q.floorAt(body(10, 25, 1.2))).toBe(1.2);
    expect(q.floorAt(body(10, 25, 0))).toBe(0); // under it, if anybody were
    expect(q.floorAt(body(2.5, 25, 0.5))).toBeCloseTo(0.6, 9);
    // The beam at 3.6 m: the player walks under, a 4 m truck on the terrace does not.
    expect(q.move(body(10, 22, 1.2), 0, 1.5).hit).toBe(false);
    const truck = q.move(body(10, 22, 1.2, { height: 4 }), 0, 4);
    expect(truck.hit).toBe(true);
    expect(truck.z).toBeLessThan(24);
    // The curb of 0.2 m: a walker steps over it, small wheels (step 0.05) do not.
    expect(q.move(body(10, 26, 1.2), 0, 2).z).toBeCloseTo(28, 6);
    expect(q.move(body(10, 26, 1.2, { stepUp: 0.05 }), 0, 2).z).toBeLessThan(27);
    // Room to stand: on the terrace yes, inside the mass below it no, inside the hall no.
    expect(q.isFree(body(10, 25, 1.2))).toBe(true);
    expect(q.isFree(body(10, 25, 0))).toBe(false);
    expect(q.isFree(body(10, 10, 0))).toBe(false);
    // A wide body does not fit between the railing and the curb's far side... but the player does.
    expect(q.isFree(body(10, 29, 1.2, { radius: 1.2 }))).toBe(false);
    expect(q.isFree(body(10, 29, 1.2))).toBe(true);
  });
});

describe('a structures file that is not quite right', () => {
  it('keeps what it can use and names the rest', () => {
    const { file, dropped } = checkStructures({
      structures: [
        { building: 'a', floors: [{ id: 'ok', ring: box(0, 0, 1, 1), y: 2 }, { id: 'no height', ring: box(0, 0, 1, 1) }, { id: 'two points', ring: [[0, 0], [1, 1]], y: 0 }], walls: [[0, 0, 1, 0, 0, 1], [0, 0, 1, 0, 1, 1]], blocks: [{ ring: box(0, 0, 1, 1), lo: 0, hi: 2 }, { ring: box(0, 0, 1, 1), lo: 3, hi: 2 }] },
        { floors: [] },
      ],
    });
    expect(file.structures).toHaveLength(1);
    expect(file.structures[0]!.floors.map((f) => f.id)).toEqual(['ok']);
    expect(file.structures[0]!.walls).toHaveLength(1);
    expect(file.structures[0]!.blocks).toHaveLength(1);
    expect(dropped).toHaveLength(5);
  });

  it('is an empty list for anything that is not a structures file, without throwing', () => {
    for (const junk of [null, 7, 'x', {}, { structures: 'no' }]) expect(checkStructures(junk).file.structures).toEqual([]);
    expect(checkStructures({ structures: [] })).toEqual({ file: { structures: [] }, dropped: [] });
  });
});

const dataUrl = (file: string) => new URL(`../../public/data/${file}`, import.meta.url);
const hasRealData = ['manifest.json', 'terrain.json', 'terrain.bin', 'structures.json'].every((f) => existsSync(dataUrl(f)));

describe.skipIf(!hasRealData)('the real campus (public/data/structures.json)', () => {
  const real = () => {
    const { manifest } = checkManifest(JSON.parse(readFileSync(dataUrl('manifest.json'), 'utf8')));
    const bin = readFileSync(dataUrl('terrain.bin'));
    const hf = Heightfield.fromFiles(JSON.parse(readFileSync(dataUrl('terrain.json'), 'utf8')) as TerrainMeta, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength));
    const { file, dropped } = checkStructures(JSON.parse(readFileSync(dataUrl('structures.json'), 'utf8')));
    return { w: buildWorld(manifest, hf, [], file), file, dropped };
  };

  it('loads every part of the file', () => {
    const { w, file, dropped } = real();
    expect(dropped).toEqual([]);
    expect(w.structures.floors).toBe(file.structures.reduce((n, s) => n + s.floors.length, 0));
    expect(w.structures.blocks).toBe(file.structures.reduce((n, s) => n + s.blocks.length, 0));
  });

  // The lead's test case. Skipped by name if the Student Union's court is not in the file.
  it('Student Union: from the plaza down the outside stairs into the sunken court and to the theater doors', () => {
    const { w, file } = real();
    const su = file.structures.find((s) => s.floors.some((f) => f.id === 'court' && f.y !== undefined && Math.abs(f.y + 4.1) < 0.011));
    if (!su) return;
    const mid = (id: string): XZ => {
      const ring = su.floors.find((f) => f.id === id)!.ring;
      return [ring.reduce((n, p) => n + p[0], 0) / ring.length, ring.reduce((n, p) => n + p[1], 0) / ring.length];
    };
    const q = createWorldQuery(w);
    const s = createPlayerState();
    expect(placeOnGround(s, 283.5, -196.5, w)).toBe(true);
    expect(s.y).toBeCloseTo(-0.28, 2); // on the plaza
    let worstRise = 0;
    let stuck = false;
    for (const [tx, tz] of [mid('court stair 2'), mid('court landing'), mid('court stair 1'), [292, -183], [298.7, -173.4]] as XZ[]) {
      for (let n = 0; n < 900 && Math.hypot(tx - s.x, tz - s.z) > 0.25; n++) {
        const cmd = emptyCommand(Math.atan2(tx - s.x, -(tz - s.z)), 0);
        cmd.moveZ = 1;
        const y0 = s.y;
        stepPlayer(s, cmd, w);
        worstRise = Math.max(worstRise, s.y - y0);
        expect(q.isFree(playerMover(s))).toBe(true);
      }
      if (Math.hypot(tx - s.x, tz - s.z) > 0.25) stuck = true;
    }
    expect(stuck).toBe(false);
    expect(Math.hypot(s.x - 298.7, s.z + 173.4)).toBeLessThan(0.25); // at the theater doors
    expect(s.y).toBeCloseTo(-4.1, 2); // on the court's floor
    expect(q.floorAt(playerMover(s))).toBeCloseTo(-4.1, 2);
    expect(worstRise).toBeLessThan(PLAYER.stepUp);
    // And back up the same way.
    for (const [tx, tz] of [[292, -183], mid('court stair 1'), mid('court landing'), mid('court stair 2'), [283.5, -196.5]] as XZ[]) {
      for (let n = 0; n < 900 && Math.hypot(tx - s.x, tz - s.z) > 0.25; n++) {
        const cmd = emptyCommand(Math.atan2(tx - s.x, -(tz - s.z)), 0);
        cmd.moveZ = 1;
        stepPlayer(s, cmd, w);
      }
    }
    expect(Math.hypot(s.x - 283.5, s.z + 196.5)).toBeLessThan(0.25);
    expect(Math.abs(s.y + 0.28)).toBeLessThan(0.05); // the plaza, or the ground right beside its edge
  });
});
