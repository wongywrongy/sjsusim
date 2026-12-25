/** The rules of the game on the real campus, without a browser. Pictures and input are checked by tools/play.ts. */
import { describe, expect, it } from 'vitest';
import { type Drawing, Latch, bestAim, eyeAt, read } from './core/align';
import { FACTS, dailyPlate } from './core/daily';
import { Help } from './core/help';
import { PLATES, drawingFor } from './core/plates';
import { DEG, type Pose } from './core/pose';
import { dayFrom, dayNumber, load, packView, save, unpackView } from './core/progress';
import { nearestOn, pointOn, routes } from './core/routes';
import { campusSoup, loadWorld, render } from './tools/soft';

const world = loadWorld();
const free = (p: { x: number; z: number }, r: number) => world.collision.isFree(p.x, p.z, r);
const drawings = new Map<string, Drawing>();
const drawing = (id: string): Drawing => {
  let d = drawings.get(id);
  if (!d) {
    const p = PLATES.find((k) => k.id === id)!;
    d = drawingFor(p, render(world, campusSoup(world, (b) => (p.without ?? []).includes(b)), p.pose, 700));
    drawings.set(id, d);
  }
  return d;
};

describe('plates', () => {
  it('can all be stood on, and leave out only buildings that exist', () => {
    const known = new Set(world.manifest.buildings.map((b) => b.id));
    for (const p of PLATES) {
      expect(free(p.pose, 1.5), p.id).toBe(true);
      for (const id of p.without ?? []) expect(known.has(id), `${p.id} leaves out ${id}`).toBe(true);
    }
    expect(new Set(PLATES.map((p) => p.id)).size).toBe(PLATES.length);
  });

  it.each(PLATES.map((p) => p.id))('%s fits at its own place and nowhere on a ring around it', (id) => {
    const d = drawing(id);
    const { pose } = d;
    expect(d.strokes.length).toBeGreaterThan(3);
    const here = read(d, d.eye, pose.yaw, pose.pitch);
    expect(here.shape / DEG).toBeLessThan(0.02);
    expect(here.aim / DEG).toBeLessThan(0.02);
    for (let k = 0; k < 12; k++) {
      const x = pose.x + 8 * Math.cos((k / 12) * 2 * Math.PI);
      const z = pose.z + 8 * Math.sin((k / 12) * 2 * Math.PI);
      expect(bestAim(d, eyeAt(x, z, world.groundAt)).shape).toBeGreaterThan(d.tolerance);
    }
    // One step aside the best view is still the same way.
    expect(Math.cos(bestAim(d, eyeAt(pose.x + 1, pose.z, world.groundAt)).yaw - pose.yaw)).toBeGreaterThan(0.99);
  });
});

describe('the statue', () => {
  it('cannot be climbed, the empty step included', () => {
    const { x, z } = PLATES.find((p) => p.id === 'podium')!.pose;
    const step = { x: 62.14, z: -29.57 };
    const me = { x, z };
    for (let i = 0; i < 600; i++) {
      const l = Math.hypot(step.x - me.x, step.z - me.z) || 1;
      const m = world.collision.move(me.x, me.z, ((step.x - me.x) / l) * Math.min(l, 0.04), ((step.z - me.z) / l) * Math.min(l, 0.04), 0.35);
      me.x = m.x;
      me.z = m.z;
    }
    expect(Math.hypot(me.x - step.x, me.z - step.z)).toBeGreaterThan(0.6);
    expect(free(me, 0.3)).toBe(true);
  });
});

describe('the lock', () => {
  const still = { turnRight: 0, turnUp: 0, aim: 0.5 * DEG, shape: 0.3 * DEG };
  const run = (r: typeof still, seconds: number, speed = 0, turning = 0) => {
    const l = new Latch();
    for (let t = 0; t < seconds; t += 1 / 60) if (l.update(1 / 60, r, 0.5 * DEG, speed, turning)) return true;
    return false;
  };
  it('closes at once when it fits, and forgives twice as much when you stand still', () => {
    expect(run(still, 0.3, 2)).toBe(true);
    expect(run({ ...still, shape: 0.9 * DEG }, 1)).toBe(true);
    expect(run({ ...still, shape: 0.9 * DEG }, 1, 2)).toBe(false);
  });
  it('does not close for a head that only sweeps past, nor from the wrong place', () => {
    expect(run(still, 1, 0, 90 * DEG)).toBe(false);
    expect(run({ ...still, shape: 1.1 * DEG }, 5)).toBe(false);
    expect(run({ ...still, aim: 4 * DEG }, 5)).toBe(false);
  });
});

describe('the light in the rim', () => {
  const place: Pose = { x: 10, z: 0, yaw: 0, pitch: 0 };
  it('waits, then points to the place, and steps back when the drawing leads', () => {
    const h = new Help();
    const run = (seconds: number, warm: number, yaw = 0) => {
      for (let t = 0; t < seconds; t += 1 / 60) h.step(1 / 60, warm, place, 10, { x: 0, z: 0, yaw });
    };
    run(9, 0);
    expect(h.strength).toBeLessThan(0.02);
    run(10, 0);
    expect(h.strength).toBeGreaterThan(0.9);
    expect(h.x).toBeGreaterThan(0.95); // east, seen by somebody who looks north
    run(2, 0, Math.PI / 2);
    expect(h.y).toBeGreaterThan(0.95); // straight on, once turned east
    run(5, 0.9);
    expect(h.strength).toBeLessThan(0.1);
    run(3, 0);
    expect(h.strength).toBeGreaterThan(0.8); // lost again: it is back at once
  });
});

describe('days and links', () => {
  it('gives everybody the same plate on the same day, and another one tomorrow', () => {
    const start = dayNumber('2026-12-24');
    const places = new Set<string>();
    for (let k = 0; k < 40; k++) {
      const day = dayFrom(start + k);
      const p = dailyPlate(day)!;
      expect(dailyPlate(day)).toEqual(p);
      expect(free(p.pose, 0.6), `${day} (${p.pose.x}, ${p.pose.z})`).toBe(true);
      expect(Object.values(FACTS).some((f) => f.story === p.story)).toBe(true);
      places.add(`${p.pose.x},${p.pose.z}`);
      const q = dailyPlate(dayFrom(start + k + 1))!;
      expect(`${q.pose.x},${q.pose.z}`).not.toBe(`${p.pose.x},${p.pose.z}`);
    }
    expect(places.size).toBeGreaterThan(20);
  });

  it('packs a view and its day into fourteen letters and back', () => {
    for (const [x, z, yaw, pitch, day] of [[-34, 62, 8, 10, '2026-12-24'], [123.4, -223.5, -170, -20, '2031-02-28'], [0, 0, 359.9, 45, '2026-01-01']] as const) {
      const code = packView({ pose: { x, z, yaw: yaw * DEG, pitch: pitch * DEG }, day });
      expect(code).toMatch(/^[0-9A-Z]{14}$/);
      const v = unpackView(code)!;
      expect(v.day).toBe(day);
      expect(v.pose.x).toBeCloseTo(x, 1);
      expect(v.pose.z).toBeCloseTo(z, 1);
      expect(Math.abs(Math.sin((v.pose.yaw - yaw * DEG) / 2))).toBeLessThan(0.002);
      const typo = (code[3] === '7' ? '8' : '7') + code.slice(4);
      expect(unpackView(code.slice(0, 3) + typo)).toBeNull();
    }
    expect(unpackView('hello')).toBeNull();
  });

  it('remembers, and shrugs off a broken memory', () => {
    const box = new Map<string, string>();
    const storage = { getItem: (k: string) => box.get(k) ?? null, setItem: (k: string, v: string) => void box.set(k, v) };
    save(storage, { found: ['tower'], days: ['2026-12-24'], own: ['ABC'] });
    expect(load(storage)).toEqual({ found: ['tower'], days: ['2026-12-24'], own: ['ABC'] });
    for (const k of box.keys()) box.set(k, '{"found": 3,');
    expect(load(storage)).toEqual({ found: [], days: [], own: [] });
  });
});

describe('routes', () => {
  it('leads the 1994 traffic past the player, not through walls or through them', () => {
    const way = routes('san-carlos-1994');
    const { x, z } = PLATES.find((p) => p.id === 'street')!.pose;
    for (const lane of way.lanes) {
      const s = nearestOn(lane.points, x, z);
      const at = pointOn(lane.points, s);
      expect(Math.hypot(at.x - x, at.z - z), lane.id).toBeGreaterThan(1.3);
      for (let d = -40; d <= 60; d += 4) expect(free(pointOn(lane.points, s + d), 0.9), `${lane.id} ${d}`).toBe(true);
    }
  });
});
