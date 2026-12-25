/** Lamps, exposure meter, stars and the baked-map switch: the parts of the light that are plain data. */
import { BufferGeometry, Group, Mesh, MeshStandardMaterial, Texture } from 'three';
import { describe, expect, test } from 'vitest';
import type { BuildingEntry, PathFeature, Polygon, XZ } from '../../shared/types';
import { prepareModels, setRooms } from './models';
import { daylightFrom } from './daylight';
import { buildHeightMap, gridFor } from './heightmap';
import { LAMP_CELL, PATH_LAMP, STREET_LAMP, lampTable, placeLamps } from './lamps';
import { EV_LIMITS, Ease, type MeterView, meterView } from './meter';
import { DEFAULT_DATE, skyAtClock } from './solar';
import { starTable } from './stars';

const box = (x0: number, z0: number, x1: number, z1: number): Polygon => ({ outer: [[x0, z0], [x1, z0], [x1, z1], [x0, z1]] });
const block = (id: string, foot: Polygon, height: number) => ({ id, footprint: [foot], baseY: 0, height, roof: { shape: 'flat' } }) as unknown as BuildingEntry;
const path = (id: string, kind: string, points: XZ[], width: number) => ({ id, kind, points, width, tags: {} }) as unknown as PathFeature;
const flat = () => 0;

// A 200 m square with a 30 m high block across the middle, and nothing else.
const map = buildHeightMap(gridFor({ minX: -100, minZ: -100, maxX: 100, maxZ: 100 }, 1.5), flat, [block('w1', box(-60, -10, 60, 10), 30)], []);

describe('lamps', () => {
  const paths = [path('w10', 'footway', [[-80, 40], [80, 40]], 3), path('w11', 'residential', [[-80, -50], [80, -50]], 9), path('w12', 'footway', [[-50, 0], [50, 0]], 3)];
  const place = (guess = true) => placeLamps({ mapped: [{ id: 'n1', x: -70, y: 4, z: 43, groundY: 0 }], paths, areas: [], map, groundAt: flat, guess });
  const lamps = place();

  test('mapped lamps are kept as they are; the rest say that they are guesses', () => {
    expect(lamps[0]).toMatchObject({ id: 'n1', source: 'map', x: -70, z: 43 });
    expect(lamps.slice(1).every((l) => l.source === 'guess')).toBe(true);
    expect(place(false).map((l) => l.id)).toEqual(['n1']);
    expect(new Set(lamps.map((l) => l.id)).size).toBe(lamps.length);
    expect(place()).toEqual(lamps);
  });

  test('posts stand beside the way, not on it and not inside a building', () => {
    const walk = lamps.filter((l) => l.kind === 'path' && l.source === 'guess');
    const street = lamps.filter((l) => l.kind === 'street');
    expect(walk.length).toBeGreaterThan(3);
    expect(street.length).toBeGreaterThan(2);
    for (const l of walk) expect(Math.abs(l.foot[1] - 40)).toBeGreaterThan(1.5);
    for (const l of street) {
      expect(Math.abs(l.foot[1] + 50)).toBeGreaterThan(4.5);
      expect(Math.abs(l.z + 50)).toBeLessThan(Math.abs(l.foot[1] + 50)); // the arm reaches over the street
    }
    for (const l of lamps) expect(Math.abs(l.foot[1]) > 10 || Math.abs(l.foot[0]) > 60, l.id).toBe(true);
  });

  test('every cell lists the lamps that reach it, brightest first, and light stops at the wall', () => {
    const t = lampTable(lamps, map);
    const l = lamps[1]!;
    const c = Math.floor((l.x - t.minX) / LAMP_CELL);
    const r = Math.floor((l.z - t.minZ) / LAMP_CELL);
    expect(t.data[(r * t.width + c * 2) * 4]).toBe(2);
    expect(t.data[(t.listRow * t.width + 2) * 4 + 3]).toBe(PATH_LAMP.strength);
    // A lamp 5 m in front of the block sees 5 m toward it and all the way out the other side.
    const near = lampTable([{ ...l, x: 0, z: 15, foot: [0, 15], y: 4 }], map);
    const reach = (turn: number) => near.data[near.reachRow * near.width * 4 + Math.floor(turn * 64)]!;
    expect(reach(0.75)).toBeGreaterThan(3.5); // -z, the block
    expect(reach(0.75)).toBeLessThan(6.6);
    expect(reach(0.25)).toBeGreaterThanOrEqual(PATH_LAMP.radius);
    expect(STREET_LAMP.radius).toBeGreaterThan(PATH_LAMP.radius);
  });
});

describe('exposure meter', () => {
  const at = (hours: number) => daylightFrom(skyAtClock(DEFAULT_DATE, hours));
  const look = (x: number, z: number, yaw: number, y = 1.65): MeterView => {
    const a = (yaw * Math.PI) / 180;
    return { x, y, z, forward: [Math.sin(a), 0, -Math.cos(a)], right: [Math.cos(a), 0, Math.sin(a)], up: [0, 1, 0], tanX: 1.13, tanY: 0.637 };
  };

  test('an open sunny place needs no correction; the shade behind a building opens up, within limits', () => {
    const open = meterView(map, at(13), look(0, 90, 90))!;
    expect(Math.abs(open)).toBeLessThan(0.25);
    // At 9:00 the sun stands in the south-east: north of the block is shade.
    const shade = meterView(map, at(9), look(0, -13, 180))!;
    expect(shade).toBeGreaterThan(open + 0.2);
    expect(shade).toBeLessThanOrEqual(EV_LIMITS[1]);
  });

  test('says nothing inside a building and nothing at night', () => {
    expect(meterView(map, at(13), look(0, 0, 90))).toBeNull();
    expect(Math.abs(meterView(map, at(22), look(0, -13, 180))!)).toBe(0);
  });

  test('is fast enough to ask every frame', () => {
    const d = at(13);
    const v = look(0, 60, 0);
    const t0 = performance.now();
    for (let i = 0; i < 200; i++) meterView(map, d, v);
    expect((performance.now() - t0) / 200).toBeLessThan(1);
  });

  test('eases in about a second, the same for any frame rate', () => {
    const run = (fps: number) => {
      const e = new Ease(1.2);
      for (let i = 0; i < 1.2 * fps; i++) e.follow(1, 1 / fps);
      return e.value;
    };
    expect(run(60)).toBeCloseTo(0.63, 2);
    expect(run(30)).toBeCloseTo(run(120), 2);
  });
});

test('stars: Sirius first, all of them able to rise here', () => {
  const s = starTable();
  expect(s.length % 4).toBe(0);
  expect(s.length / 4).toBeGreaterThan(200);
  expect((s[0]! * 180) / Math.PI).toBeCloseTo(101.3, 0);
  expect((s[1]! * 180) / Math.PI).toBeCloseTo(-16.7, 0);
  for (let i = 0; i < s.length; i += 4) expect(s[i + 1]!).toBeGreaterThan((-50 * Math.PI) / 180);
});

test('baked maps: only on listed buildings, only from the second UV set, only once', () => {
  const make = (channel: number) => {
    const m = new MeshStandardMaterial();
    m.aoMap = new Texture();
    m.aoMap.channel = channel;
    return m;
  };
  const models = new Group();
  const add = (id: string, m: MeshStandardMaterial) => {
    const holder = new Group();
    holder.name = `model:${id}`;
    const level = new Group();
    level.add(new Mesh(new BufferGeometry(), m));
    holder.add(level);
    models.add(holder);
  };
  const [a, b, c] = [make(1), make(0), make(1)];
  add('w1', a);
  add('w1', b);
  add('w2', c);
  expect(prepareModels(models, new Set(['w1']))).toBe(1);
  expect(a.defines).toHaveProperty('LC_BAKED');
  expect(a.defines).toHaveProperty('STANDARD');
  expect(b.defines).not.toHaveProperty('LC_BAKED');
  expect(c.defines).not.toHaveProperty('LC_BAKED');
  expect(prepareModels(models, new Set(['w1']))).toBe(0);
});

test('night windows: marked emission and plain glass, nothing else', () => {
  const make = (name: string, userData = {}) => Object.assign(new MeshStandardMaterial(), { name, userData });
  expect(setRooms(make('su_glass'))).toBe(true);
  expect(setRooms(make('stucco'))).toBe(false);
  expect(setRooms(make('glass_rail', { rooms: false }))).toBe(false);
  const models = new Group();
  const holder = new Group();
  holder.name = 'model:w9';
  const [marked, glass, wall] = [make('cv_rooms_night', { night: 'windows' }), make('glass'), make('brick')];
  holder.add(...[marked, glass, wall].map((m) => new Mesh(new BufferGeometry(), m)));
  models.add(holder);
  // Caught in the middle of a cross-fade: the mesh wears a stand-in that inherits from the real material.
  const fading = Object.create(glass) as MeshStandardMaterial;
  Object.defineProperty(fading, 'uuid', { value: 'stand-in' });
  (holder.children[1] as Mesh).material = fading;
  expect(prepareModels(models, new Set())).toBe(2);
  expect(Object.hasOwn(fading, 'defines')).toBe(false);
  expect(marked.defines).toHaveProperty('LC_EVENING');
  expect(glass.defines).toHaveProperty('LC_ROOMS');
  expect(wall.defines).toEqual({ STANDARD: '' });
});
