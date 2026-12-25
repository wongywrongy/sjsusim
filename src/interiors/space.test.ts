/** A door, the ground outside it, the furniture, and the loader that brings the building in and out. No GLB anywhere. */
import { describe, expect, it } from 'vitest';
import type { Mover } from '../../shared/types';
import { type PlayerWorld, walk } from '../player/sim';
import { PLAYER, createPlayerState, emptyCommand } from '../player/state';
import { addKit, checkIndex, checkInterior, checkKit } from './data';
import { Indoors } from './indoors';
import { CollisionWorld } from './player/collision';
import { createWorldQuery, playerView } from './player/storeys';
import { Space } from './space';
import { Stream } from './stream';
import type { InteriorData, InteriorIndex } from './types';

const kit = checkKit({
  version: 1,
  model: 'none.glb',
  items: {
    chair: { size: [0.5, 0.5, 0.8], solid: [[-0.2, -0.2, 0.2, 0.2, 0, 0.8]], spots: [{ kind: 'seat', p: [0.35, 0], yawDeg: 0, seat: 0.45 }] },
    counter: { size: [0.7, 2, 1], solid: [[-0.35, -1, 0.35, 1, 0, 1]], spots: [{ kind: 'order', p: [0.8, 0], yawDeg: 180 }, { kind: 'serve', p: [-0.8, 0], yawDeg: 0 }] },
  },
});

/** One room, 10 x 8 m, turned 30 degrees, with a sliding door in its south wall and a shut one in the north wall. */
const house = (h: number): InteriorData =>
  checkInterior({
    version: 1,
    id: 'w1',
    name: 'Test house',
    frame: { x: 100, z: -50, yawDeg: 30 },
    heights: 'local-y',
    outline: [[0, 0], [10, 0], [10, 8], [0, 8]],
    levels: [{ id: 'g', name: 'Ground', h }],
    surfaces: [{ id: 'floor', ring: [[0, 0], [10, 0], [10, 8], [0, 8]], h }],
    walls: [[0, 0, 4, 0, h, h + 3], [6, 0, 10, 0, h, h + 3], [10, 0, 10, 8, h, h + 3], [10, 8, 6, 8, h, h + 3], [5, 8, 0, 8, h, h + 3], [0, 8, 0, 0, h, h + 3]],
    blocks: [],
    doors: [
      { id: 'w1:1', kind: 'slide', a: [4, 0], b: [6, 0], h, height: 2.4, level: 'g', outside: true, out: [0, -1], room: 'r', zone: 'z' },
      { id: 'store', kind: 'shut', a: [5, 8], b: [6, 8], h, height: 2.1, level: 'g', out: [0, 1], room: 'store', from: 'r', name: 'Store room' },
    ],
    rooms: [{ id: 'r', level: 'g', use: 'shop', ring: [[0, 0], [10, 0], [10, 8], [0, 8]], lo: h - 0.5, hi: h + 3, zone: 'z' }],
    zones: [{ id: 'z', path: 'none.glb', sees: ['z'] }],
    lights: [],
    windows: [],
    props: { chair: [[8, 6, h, 90]], counter: [[1.5, 5, h, 0]] },
    spots: [{ id: 'line1', kind: 'queue', p: [3.1, 5, h], yawDeg: 180, room: 'r', of: 'counter.0.0', n: 1 }],
  });

const index: InteriorIndex = {
  version: 1,
  kit: 'kit.json',
  buildings: [{ id: 'w1', name: 'Test house', data: 'w1.json', doors: [{ id: 'w1:1', building: 'w1', x: 104.33, z: -52.5, bearingDeg: 150, width: 2, source: 'model', y: 0.37, level: 'g', room: 'r', opens: true }], outline: [[100, -50], [108.66, -55], [104.66, -61.93], [96, -56.93]] }],
};

const bounds = { minX: 0, minZ: -200, maxX: 200, maxZ: 100 };
type World = ConstructorParameters<typeof Indoors>[2] extends infer C ? { groundAt: (x: number, z: number) => number; collision: C & CollisionWorld; bounds: typeof bounds; floors: Indoors } : never;

const makeWorld = (ground: (x: number, z: number) => number, h = 0.37) => {
  const collision = new CollisionWorld();
  const data = house(h);
  collision.addRing('w1', new Space(data, kit, ground).frame.ring(data.outline));
  const reads: string[] = [];
  const indoors = new Indoors(checkIndex(index), kit, collision, ground, async (path) => {
    reads.push(path);
    return JSON.parse(JSON.stringify(data)) as unknown;
  });
  return { groundAt: ground, collision, bounds, floors: indoors, indoors, reads };
};

const walkTo = (world: World, s: ReturnType<typeof createPlayerState>, frame: Space['frame'], u: number, v: number, seconds = 10): boolean => {
  const [x, z] = frame.point(u, v);
  for (let i = 0; i < seconds * 60; i++) {
    if (Math.hypot(x - s.x, z - s.z) < 0.3) return true;
    walk.step(s, { ...emptyCommand(Math.atan2(x - s.x, -(z - s.z))), moveZ: 1 }, playerView(world as unknown as PlayerWorld, s), 1 / 60);
  }
  return false;
};

describe('a building in the world', () => {
  // Ground level with the floor, half a metre above and below it, and sloping along the wall.
  for (const [name, ground] of Object.entries({ level: () => 0.37, flat: () => 0, high: () => 0.9, sloping: (x: number) => (x - 100) * 0.04 }))
    it(`is solid, then open through its door, then solid again (${name} ground)`, async () => {
      const world = makeWorld(ground);
      const frame = new Space(house(0.37), kit, ground).frame;
      const [sx, sz] = frame.point(5, -6);
      const s = createPlayerState({ x: sx, z: sz, y: ground(sx) });

      expect(walkTo(world, s, frame, 5, 4, 5)).toBe(false); // nobody has loaded it: the outline is a wall
      const space = await world.indoors.enter('w1', 'test');
      space.setDoor('w1:1', false);
      expect(walkTo(world, s, frame, 5, 4, 5)).toBe(false); // door closed
      expect(frame.grid(s.x, s.z)[1]).toBeLessThan(-PLAYER.radius + 0.01);
      space.setDoor('w1:1', true);
      expect(walkTo(world, s, frame, 5, 4)).toBe(true);
      expect(s.y).toBeCloseTo(0.37, 6);
      space.setDoor('store', true); // nothing is built there: it stays shut
      expect(space.doors['store']).toBe(false);
      expect(walkTo(world, s, frame, 5.5, 12, 5)).toBe(false);
      expect(frame.grid(s.x, s.z)[1]).toBeLessThan(8 - PLAYER.radius + 0.01);
      expect(walkTo(world, s, frame, 5, 2)).toBe(true);
      expect(walkTo(world, s, frame, 5, -6)).toBe(true); // back outside, on the outdoor ground
      expect(s.y).toBeCloseTo(ground(s.x), 2);
      world.indoors.leave('w1', 'test');
      expect(walkTo(world, s, frame, 5, 4, 5)).toBe(false);
    });

  it('works for somebody the player never sees, and stays while anybody is inside', async () => {
    const world = makeWorld(() => 0.37);
    const q = createWorldQuery(world);
    const space = await world.indoors.enter('w1', 'visitor-17');
    await world.indoors.enter('w1', 'player');
    world.indoors.leave('w1', 'player');
    const [x, z] = space.frame.point(5, -2);
    const m: Mover = { x, y: 0.37, z, radius: 0.25, height: 1.7, stepUp: 0.4 };
    const [tx, tz] = space.frame.point(5, 5);
    for (let i = 0; i < 300; i++) {
      const d = Math.hypot(tx - m.x, tz - m.z) || 1;
      const to = q.move(m, ((tx - m.x) / d) * 0.03, ((tz - m.z) / d) * 0.03);
      m.x = to.x;
      m.z = to.z;
      m.y = q.floorAt(m);
    }
    expect(world.indoors.roomAt(m.x, m.y + 1, m.z)?.room.use).toBe('shop');
    expect(Math.hypot(tx - m.x, tz - m.z)).toBeLessThan(0.05);
    world.indoors.leave('w1', 'visitor-17');
    expect(world.indoors.roomAt(m.x, m.y + 1, m.z)).toBeNull();
    expect(q.isFree(m)).toBe(false);
  });

  it('is loaded once for many, and not entered when everybody left in the meantime', async () => {
    const world = makeWorld(() => 0);
    const [a, b] = await Promise.all([world.indoors.enter('w1', 'a'), world.indoors.enter('w1', 'b')]);
    expect(a).toBe(b);
    expect(world.reads).toEqual(['w1.json']);
    world.indoors.leave('w1', 'a');
    world.indoors.leave('w1', 'b');
    const late = world.indoors.enter('w1', 'c');
    world.indoors.leave('w1', 'c');
    await late;
    expect(world.indoors.get('w1')).toBeUndefined();
  });

  it('gives furniture its body and its places', async () => {
    const world = makeWorld(() => 0);
    const space = await world.indoors.enter('w1', 'test');
    const spots = space.spots();
    expect(spots.map((s) => [s.id, s.kind, s.room])).toEqual([
      ['w1:chair.0.0', 'seat', 'r'],
      ['w1:counter.0.0', 'order', 'r'],
      ['w1:counter.0.1', 'serve', 'r'],
      ['w1:line1', 'queue', 'r'],
    ]);
    expect(spots[3]!.of).toBe('w1:counter.0.0');
    // The chair faces +v, which points to compass bearing 330 in a grid turned 30 degrees; whoever sits looks that way.
    expect(spots[0]!.bearingDeg).toBeCloseTo(330, 6);
    const [cx, cz] = space.frame.point(1.5, 5);
    const at = { y: 0.37, height: 1.8, stepUp: 0.4 };
    expect(world.collision.solidAt(cx, cz, at)).toBe('interior:w1:counter.0');
    for (const s of spots) if (s.kind !== 'seat') expect(world.collision.isFree(s.x, s.z, 0.25, at)).toBe(true);
    expect(JSON.parse(JSON.stringify(spots))).toEqual(spots);
    expect(space.doorStates()[0]).toMatchObject({ id: 'w1:1', open: true, outside: true, room: 'r' });
    expect(space.doorStates()[0]!.bearingDeg).toBeCloseTo(150, 6);
  });
});

describe('a building with a kit of its own', () => {
  const own = { version: 1, model: 'hall_kit.glb', items: { hall_seat: { size: [0.6, 0.5, 0.9], solid: [[-0.25, -0.25, 0.25, 0.25, 0, 0.9]], spots: [{ kind: 'seat', p: [0.4, 0], yawDeg: 0, seat: 0.45 }] } } };
  const world = (extra: unknown) => {
    const data = { ...house(0), kit: 'hall_kit.json', props: { chair: [[8, 6, 0, 90]], hall_seat: [[3, 3, 0, 0], [3, 4, 0, 0]] } };
    const collision = new CollisionWorld();
    return { collision, indoors: new Indoors(checkIndex(index), kit, collision, () => 0, async (path) => (path === 'w1.json' ? data : extra)) };
  };

  it('adds its items to the shared ones, for that building only', async () => {
    const { indoors, collision } = world(own);
    const space = await indoors.enter('w1', 'test');
    expect(space.spots().filter((s) => s.kind === 'seat').map((s) => s.id)).toEqual(['w1:chair.0.0', 'w1:hall_seat.0.0', 'w1:hall_seat.1.0']);
    const [x, z] = space.frame.point(3, 3);
    expect(collision.solidAt(x, z, { y: 0, height: 1.8, stepUp: 0.4 })).toBe('interior:w1:hall_seat.0');
    expect(space.kit!.extra).toBe('hall_kit.glb');
    expect(Object.keys(kit.items)).toEqual(['chair', 'counter']);
    expect(indoors.kit!.extra).toBeUndefined();
  });

  it('may not redefine a shared item, and says which file is wrong', async () => {
    await expect(world({ ...own, items: { chair: own.items.hall_seat } }).indoors.enter('w1', 'test')).rejects.toThrow(/hall_kit\.json: the shared kit already has chair/);
    await expect(world({ version: 1 }).indoors.enter('w1', 'test')).rejects.toThrow(/hall_kit\.json: expected/);
    expect(() => addKit(kit, checkKit(own))).not.toThrow();
  });
});

describe('loading by distance', () => {
  it('loads near a door or inside, lets go later than it came, and starts over after a failure', () => {
    const st = new Stream([[0, 0]], [[0, 0], [200, 0], [200, 60], [0, 60]]);
    expect(st.update(-60, 0)).toBeNull();
    expect(st.update(-39, 0)).toBe('load');
    expect(st.update(-20, 0)).toBeNull();
    st.loaded();
    expect(st.phase).toBe('ready');
    expect(st.update(150, 30)).toBeNull(); // deep inside, 150 m from the door
    expect(st.phase).toBe('ready');
    expect(st.update(-60, 0)).toBeNull(); // between near and far: stays
    expect(st.update(-71, 0)).toBe('unload');
    expect(st.update(150, 30)).toBe('load'); // a spawn inside
    st.failed();
    expect(st.phase).toBe('far');
  });

  it('stays for somebody on an upper floor that reaches past the outline', () => {
    const st = new Stream([[0, 0]], [[0, 0], [70, 0], [70, 20], [0, 20]]);
    st.update(0, 0);
    st.loaded();
    expect(st.update(78, 10, true)).toBeNull();
    expect(st.phase).toBe('ready');
    expect(st.update(78, 10)).toBe('unload');
  });
});

describe('checking files', () => {
  it('says what is wrong', () => {
    expect(() => checkInterior({ version: 2 })).toThrow(/version/);
    const d = JSON.parse(JSON.stringify(house(0))) as { doors: { zone?: string; id: string }[]; walls: number[][]; rooms: { use?: string }[] };
    d.doors[0]!.zone = 'nowhere';
    d.walls[0] = [0, 0, 1, 0, 3, 1];
    delete d.rooms[0]!.use;
    expect(() => checkInterior(d)).toThrow(/3 problem\(s\).*wall 0.*nowhere.*use/);
    d.doors[0]!.id = 'front';
    expect(() => checkInterior(d)).toThrow(/w1:<n>/);
    expect(() => checkIndex({ version: 1, kit: 'k', buildings: [{ ...index.buildings[0], doors: [{ ...index.buildings[0]!.doors[0], id: 'w2:1' }] }] })).toThrow(/w1:1/);
  });
});
