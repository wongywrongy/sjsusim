/** Which sources are heard: fixtures, single vehicles, and the moving things of other systems. */
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { SoundEngine } from './engine';
import { Fixtures, chooseLoudest, fixtureLevel } from './fixtures';
import { Mixer } from './mixer';
import { type MoverKind, MoverList } from './mover-list';
import { moverLevel } from './movers';
import { type PlaceData, Places } from './places';
import { createRng } from './rng';
import { FakeBank, FakeContext } from './test-context';
import { distanceGain, passDistance, platoon, signalPhase } from './traffic';
import { type LayerId, type SoundEvent, emptyFrame } from './types';

const read = <T>(name: string): T => JSON.parse(readFileSync(`public/data/${name}.json`, 'utf8')) as T;
const data: PlaceData = { paths: read('paths'), areas: read('areas'), points: read('points'), trees: read('trees'), manifest: read('manifest') };
const places = new Places(data);

/** The whole engine on a fake context; `run` plays `seconds` at 60 frames a second and calls `each` before every frame. */
function rig(only: LayerId[], more: { light?: boolean; movers?: MoverList } = {}) {
  const ctx = new FakeContext();
  const bank = new FakeBank();
  const events: SoundEvent[] = [];
  const engine = new SoundEngine({ ctx: ctx.real, mixer: new Mixer(ctx.real, ctx.node()), bank, places, seed: 3, only: new Set(only), log: (e) => events.push(e), ...more });
  const frame = emptyFrame();
  const run = (seconds: number, each?: (t: number) => void): void => {
    const end = ctx.currentTime + seconds;
    while (ctx.currentTime < end) {
      each?.(ctx.currentTime);
      engine.update(1 / 60, frame);
      ctx.currentTime += 1 / 60;
    }
  };
  return { ctx, bank, events, engine, frame, run };
}
const stand = (r: { frame: { x: number; z: number } }, x: number, z: number): void => void Object.assign(r.frame, { x, z });

describe('chooseLoudest', () => {
  it('takes the loudest few, in order, and nothing below the floor', () => {
    expect(chooseLoudest([0.1, 0.5, 0.001, 0.3], new Set(), 2)).toEqual([1, 3]);
    expect(chooseLoudest([0.1, 0.5, 0.001, 0.3], new Set(), 9)).toEqual([1, 3, 0]);
    expect(chooseLoudest([0, 0.005], new Set(), 3)).toEqual([]);
  });

  it('keeps what plays until another is clearly louder', () => {
    expect(chooseLoudest([0.5, 0.55], new Set([0]), 1)).toEqual([0]);
    expect(chooseLoudest([0.5, 0.75], new Set([0]), 1)).toEqual([1]);
  });
});

describe('fixtures', () => {
  const near = (kind: string, x: number, z: number) => places.fixtures.find((f) => f.kind === kind && Math.hypot(f.x - x, f.z - z) < 12);

  it('come from the map: fountains, pools and the plant are where they are on campus', () => {
    expect(near('fountain', -13, 59)).toBeDefined();
    expect(near('fountain', 220, 74)).toBeDefined();
    expect(near('pool', 375, 54)).toBeDefined();
    expect(near('plant', 432, -98)).toBeDefined();
    // Four outlines and three points in the map; two of the points are the same fountains again.
    expect(places.fixtures.filter((f) => f.kind === 'fountain').map((f) => f.id).sort()).toEqual(['n7802235493', 'w1203334339', 'w1203991013', 'w356876862', 'w356876863']);
  });

  it('get quieter with distance and are silent far away; the pool is quiet at night', () => {
    const fountain = near('fountain', -13, 59)!;
    const levels = [0, 5, 20, 60, 200].map((d) => fixtureLevel(fountain, fountain.x + fountain.radius + d, 1.6, fountain.z, 12));
    for (let i = 1; i < levels.length; i++) expect(levels[i]!).toBeLessThan(levels[i - 1]!);
    expect(levels.at(-1)).toBe(0);
    const pool = near('pool', 375, 54)!;
    expect(fixtureLevel(pool, 375, 1.6, 28, 23)).toBeLessThan(0.3 * fixtureLevel(pool, 375, 1.6, 28, 14));
  });

  it('never play more than three at once, on a walk across campus', () => {
    const ctx = new FakeContext();
    const fixtures = new Fixtures(ctx.real, ctx.node(), new FakeBank(), createRng(1), places, 3);
    const f = emptyFrame();
    const heard = new Set<string>();
    for (let t = 0; t < 400; t += 0.1) {
      ctx.currentTime = t;
      f.x = -60 + t * 1.4;
      f.z = 60 - 150 * Math.sin(t / 90);
      fixtures.update(f);
      expect(fixtures.count).toBeLessThanOrEqual(3);
      places.fixtures.forEach((q, i) => fixtures.isPlaying(i) && heard.add(q.kind));
    }
    expect(heard).toContain('fountain');
    expect(heard).toContain('air');
  });

  it('downloads the fountain at the fountain and no pool', () => {
    const r = rig(['places']);
    stand(r, -13, 66);
    r.run(3);
    expect(r.bank.asked).toContain('fountain');
    expect(r.bank.asked).not.toContain('pool');
  });
});

describe('single vehicles', () => {
  const passes = (x: number, z: number, from?: number): number => {
    const r = rig(['passby']);
    r.frame.hours = 17;
    stand(r, x, z);
    if (from !== undefined) r.engine.trafficFrom = from;
    r.run(180);
    expect(r.engine.voices.traffic).toBeLessThanOrEqual(5);
    return r.events.length;
  };

  it('go by at the corner of 4th and San Fernando, never in the middle of the lawn', () => {
    expect(passes(-234, -62)).toBeGreaterThan(20);
    expect(passes(-30, 40)).toBe(0);
  });

  it('leave the streets nearby to real cars when told so', () => {
    const all = passes(-234, -62);
    const far = passes(-234, -62, 80);
    expect(far).toBeLessThan(all * 0.6);
    expect(passes(-234, -62, Infinity)).toBe(0);
  });

  it('are as near as their lane, but not nearer than the end of the street', () => {
    // Beside the street, 8 m off; and 100 m past its end, in line with it.
    expect(passDistance(8, 0, 0, 1)).toBeCloseTo(8);
    expect(passDistance(8, 6, 0, 1)).toBeCloseTo(8);
    expect(passDistance(0, 100, 0, 1)).toBeCloseTo(85);
    expect(distanceGain(6)).toBeCloseTo(1, 1);
    expect(distanceGain(60)).toBeLessThan(0.2);
  });

  it('take turns at a crossing, so the corner is never quiet for long in the busy hour', () => {
    const street = (name: string) => places.streets.find((s) => s.name === name)!;
    expect(Math.abs(signalPhase(street('South 4th Street')) - signalPhase(street('East San Fernando Street')))).toBe(0.5);
    const r = rig(['passby']);
    r.frame.hours = 17;
    stand(r, -234, -62);
    r.run(600);
    const starts = r.events.map((e) => e.start);
    expect(Math.max(...starts.slice(1).map((t, i) => t - starts[i]!))).toBeLessThan(20);
  });

  it('come in groups that add up to the average', () => {
    let sum = 0;
    for (let t = 0; t < 80; t += 0.1) sum += platoon(t, 0.3) / 800;
    expect(sum).toBeCloseTo(1, 1);
  });
});

describe('moving things of other systems', () => {
  const at = (x: number, z: number, speed = 9) => ({ x, y: 0, z, speed });

  it('are plain data that survives JSON', () => {
    const list = new MoverList();
    list.add('car:1', 'car', at(1, 2));
    list.add('bike:1', 'bike', { ...at(3, 4), surface: 'brick' });
    expect(JSON.parse(JSON.stringify([...list.items.values()]))).toEqual([...list.items.values()]);
    list.move('car:1', at(5, 6, 3));
    expect(list.items.get('car:1')).toMatchObject({ x: 5, z: 6, speed: 3, surface: 'asphalt', kind: 'car' });
    list.move('nobody', at(0, 0));
    expect(list.items.size).toBe(2);
    list.remove('car:1');
    expect([...list.items.keys()]).toEqual(['bike:1']);
  });

  it('are louder when faster and nearer, by kind', () => {
    const level = (kind: MoverKind, speed: number, d: number): number => moverLevel(kind, speed, d);
    expect(level('car', 11, 6)).toBeGreaterThan(level('car', 5, 6));
    expect(level('car', 11, 6)).toBeGreaterThan(level('car', 11, 40));
    expect(level('truck', 11, 6)).toBeGreaterThan(level('car', 11, 6));
    expect(level('cart', 5, 6)).toBeLessThan(level('car', 5, 6));
    expect(level('car', 0, 6)).toBeGreaterThan(0);
    expect(level('footsteps', 0, 2)).toBe(0);
    expect(level('car', 11, 500)).toBe(0);
  });

  it('play eight of a hundred cars, the nearest ones, and stop when they are gone', () => {
    const movers = new MoverList();
    const r = rig(['movers'], { movers });
    for (let i = 0; i < 100; i++) movers.add(`car:${i}`, 'car', at(4 + i * 3, 0));
    r.run(2);
    expect(r.engine.voices.movers).toBe(8);
    // Two textures a car (rolling and engine), nothing for the other ninety-two.
    expect(new Set(r.events.map((e) => e.sound))).toEqual(new Set(['car_roll', 'car_idle']));
    expect(r.ctx.sources.length).toBeLessThanOrEqual(8 * 2 * 3);
    for (let i = 0; i < 100; i++) movers.remove(`car:${i}`);
    r.run(2);
    expect(r.engine.voices.movers).toBe(0);
    const before = r.ctx.sources.length;
    r.run(10);
    expect(r.ctx.sources.length).toBe(before);
  });

  it('cost nothing, not even a download, while the list is empty', () => {
    const r = rig(['movers'], { movers: new MoverList() });
    r.run(5);
    expect(r.ctx.sources).toHaveLength(0);
    expect(r.bank.asked.size).toBe(0);
  });

  it('walk with a step for every stride', () => {
    const movers = new MoverList();
    const r = rig(['movers'], { movers });
    movers.add('walker', 'footsteps', { ...at(3, 0, 1.4), surface: 'lawn' });
    r.run(10);
    expect(r.events.length).toBeGreaterThan(16);
    expect(r.events.length).toBeLessThan(22);
    expect(new Set(r.events.map((e) => e.sound))).toEqual(new Set(['step_grass']));
  });
});

describe('the engine', () => {
  it('plays the same thing again for the same seed', () => {
    const play = (): SoundEvent[] => {
      const r = rig(['city', 'avenue', 'passby', 'wind', 'birds', 'people', 'places', 'steps']);
      stand(r, -203, -37);
      r.run(40, (t) => Object.assign(r.frame, { x: -203 - t, vx: -1, vz: 0 }));
      return r.events;
    };
    expect(play()).toEqual(play());
  });

  it('asks for nothing it does not need: no crickets at noon, no birds at night, no bike without a bike', () => {
    const day = rig(['city', 'avenue', 'passby', 'plane', 'wind', 'birds', 'crickets', 'people', 'places', 'movers', 'steps', 'ride'], { movers: new MoverList() });
    stand(day, -30, 40);
    day.run(30);
    expect(day.bank.asked).toContain('birds');
    for (const id of ['crickets', 'pool', 'passby', 'tire_hard', 'hub', 'bike', 'car_roll'] as const) expect(day.bank.asked).not.toContain(id);
    const night = rig(['birds', 'crickets']);
    stand(night, -30, 40);
    night.frame.hours = 21;
    night.run(30);
    expect([...night.bank.asked]).toEqual(['crickets']);
  });
});
