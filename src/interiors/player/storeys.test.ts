/**
 * The storey extension must change nothing outdoors. Same random worlds, same random walks, old collision against new:
 * every number must be identical. Then the new rules on their own: heights, open outlines, stairs, many bodies in turn.
 */
import { describe, expect, it } from 'vitest';
import type { Mover, XZ } from '../../../shared/types';
import { CollisionWorld as Plain } from '../../player/collision';
import { createWorldQuery as outdoorQuery } from '../../player/query';
import { type PlayerWorld, stepPlayer, walk } from '../../player/sim';
import { PLAYER, createPlayerState, emptyCommand } from '../../player/state';
import { FloorSet, floorFromData } from '../floors';
import { Frame } from '../frame';
import { CollisionWorld } from './collision';
import { type StoreyWorld, createWorldQuery, playerView, withStoreys } from './storeys';

const R = PLAYER.radius;
const random = (seed: number) => () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
const body = (y: number) => ({ y, height: 1.8, stepUp: 0.4 });

function randomWorld(seed: number, make: { addPolygon(id: string, p: { outer: XZ[]; holes?: XZ[][] }): void; addWall(a: XZ, b: XZ): void }): void {
  const rnd = random(seed);
  for (let i = 0; i < 30; i++) {
    const cx = (rnd() - 0.5) * 80;
    const cz = (rnd() - 0.5) * 80;
    const n = 3 + Math.floor(rnd() * 6);
    const r = 2 + rnd() * 8;
    const ring = Array.from({ length: n }, (_, k): XZ => [cx + Math.cos((k / n) * 6.2832) * r * (0.6 + rnd() * 0.4), cz + Math.sin((k / n) * 6.2832) * r * (0.6 + rnd() * 0.4)]);
    const hole = r > 7 ? [[[cx - 1, cz - 1], [cx + 1, cz - 1], [cx + 1, cz + 1], [cx - 1, cz + 1]] as XZ[]] : undefined;
    make.addPolygon(`b${i}`, { outer: ring, holes: hole });
  }
  for (let i = 0; i < 20; i++) {
    const a: XZ = [(rnd() - 0.5) * 80, (rnd() - 0.5) * 80];
    make.addWall(a, [a[0] + (rnd() - 0.5) * 12, a[1] + (rnd() - 0.5) * 12]);
  }
}

/** Floors that say they are everywhere but have none: every question takes the indoor path and must answer the same. */
const everywhere = { near: () => true, floorAt: () => null, riserAt: () => 0 };
const bounds = { minX: -60, minZ: -60, maxX: 60, maxZ: 60 };

describe('without interiors, storeys change nothing', () => {
  it('gives the same answers as the old collision on random worlds, with and without a body', () => {
    let moves = 0;
    for (let seed = 1; seed <= 12; seed++) {
      const a = new Plain();
      const b = new CollisionWorld();
      randomWorld(seed, a);
      randomWorld(seed, b);
      const c = withStoreys(a);
      const rnd = random(seed * 77);
      for (let w = 0; w < 25; w++) {
        const x = (rnd() - 0.5) * 90;
        const z = (rnd() - 0.5) * 90;
        const p = a.nearestFree(x, z, R);
        expect(b.nearestFree(x, z, R)).toEqual(p);
        expect(b.nearestFree(x, z, R, 300, body(0))).toEqual(p);
        expect(c.nearestFree(x, z, R, 300, body(3))).toEqual(p);
        expect(b.solidAt(x, z)).toBe(a.solidAt(x, z));
        expect(b.distanceToWalls(x, z, 9)).toBe(a.distanceToWalls(x, z, 9));
        if (!p) continue;
        let [px, pz] = [p.x, p.z];
        for (let i = 0; i < 80; i++) {
          const dx = (rnd() - 0.5) * 1.6;
          const dz = (rnd() - 0.5) * 1.6;
          const m = a.move(px, pz, dx, dz, R);
          expect(b.move(px, pz, dx, dz, R)).toEqual(m);
          expect(b.move(px, pz, dx, dz, R, undefined, body(1.5))).toEqual(m);
          expect(c.move(px, pz, dx, dz, R, undefined, body(-4))).toEqual(m);
          [px, pz] = [m.x, m.z];
          moves++;
        }
      }
    }
    expect(moves).toBeGreaterThan(20_000);
  });

  it('walks, runs and jumps exactly as before on the storey view, and answers ctx.query the same', () => {
    const a = new Plain();
    randomWorld(5, a);
    const groundAt = (x: number, z: number) => Math.sin(x * 0.1) * 1.5 + Math.cos(z * 0.13);
    const plain: PlayerWorld = { groundAt, collision: a, bounds };
    const storeys = { groundAt, collision: withStoreys(a), bounds, floors: everywhere };
    const rnd = random(9);
    const start = a.nearestFree(0, 0, R)!;
    const p = createPlayerState({ x: start.x, z: start.z, y: groundAt(start.x, start.z) });
    const q = { ...p };
    const before = outdoorQuery(plain);
    const after = createWorldQuery(storeys);
    let cmd = emptyCommand();
    for (let i = 0; i < 6000; i++) {
      if (i % 40 === 0) cmd = { ...emptyCommand(rnd() * 6.28), moveZ: 1, moveX: rnd() - 0.5, run: rnd() > 0.5, jump: rnd() > 0.6 };
      stepPlayer(p, cmd, plain);
      walk.step(q, cmd, playerView(storeys as unknown as PlayerWorld, q), 1 / PLAYER.hz);
      expect([q.x, q.y, q.z, q.vx, q.vz]).toEqual([p.x, p.y, p.z, p.vx, p.vz]);
      if (i % 10) continue;
      const m: Mover = { x: p.x, y: p.y, z: p.z, radius: 0.1 + rnd() * 0.25, height: 0.5 + rnd() * 3, stepUp: rnd() * 0.4 };
      const d = [(rnd() - 0.5) * 2, (rnd() - 0.5) * 2] as const;
      expect(after.move(m, ...d)).toEqual(before.move(m, ...d));
      expect(after.floorAt(m)).toBe(before.floorAt(m));
      expect(after.isFree(m)).toBe(before.isFree(m));
    }
  });

  it('hands back the outdoor world itself away from interiors', () => {
    const world = { groundAt: () => 0, collision: new CollisionWorld(), bounds, floors: { ...everywhere, near: (x: number) => x > 10 } } as unknown as PlayerWorld;
    expect(playerView(world, { x: 0, y: 0, z: 0 })).toBe(world);
    expect(playerView(world, { x: 11, y: 0, z: 0 })).not.toBe(world);
  });
});

describe('storeys', () => {
  // A 20 x 10 m building on two floors: a stair along the north wall, a railing round its opening upstairs, and a low
  // duct (1.2 m clear) across the ground floor at u 16.
  const frame = new Frame(0, 0, 0);
  const at = (u: number, v: number): XZ => frame.point(u, v);
  const make = () => {
    const walls = new CollisionWorld();
    const box: XZ[] = [[0, 0], [20, 0], [20, -10], [0, -10]];
    walls.addRing('house', box);
    const g = walls.group('in');
    for (let i = 0; i < 4; i++) g.addWall(box[i]!, box[(i + 1) % 4]!, { lo: 0, hi: 7 });
    // stair: v 8..10, from u 4 (floor 0) to u 12 (floor 3.5)
    for (let u = 4; u < 12; u++) {
      const h = ((u - 4) / 8) * 3.5;
      g.addWall(at(u, 8), at(u + 1, 8), { lo: h - 0.4, hi: h + 0.44 + 1.0 });
    }
    g.addRing('under', [at(4, 8), at(8, 8), at(8, 10), at(4, 10)], { lo: -1, hi: 0.01 });
    g.addRing('under2', [at(8, 8), at(12, 8), at(12, 10), at(8, 10)], { lo: -1, hi: 0.5 });
    g.addWall(at(4, 8), at(12, 8), { lo: 3.5, hi: 4.6 });
    g.addWall(at(4, 8), at(4, 10), { lo: 3.5, hi: 4.6 });
    g.addWall(at(16, 0), at(16, 7.9), { lo: 1.2, hi: 3.4 });
    walls.setOpen('house', true);
    const floors = Object.assign(new FloorSet(), { near: () => true });
    floors.add(floorFromData({ id: 'g', ring: [[0, 0], [20, 0], [20, 10], [12, 10], [12, 8], [4, 8], [4, 10], [0, 10]], h: 0 }, frame));
    floors.add(floorFromData({ id: 's', ring: [[4, 8], [12, 8], [12, 10], [4, 10]], slope: [4, 9, 0, 12, 9, 3.5], riser: 0.17 }, frame));
    floors.add(floorFromData({ id: 'u', ring: [[0, 0], [20, 0], [20, 10], [12, 10], [12, 8], [4, 8], [4, 10], [0, 10]], h: 3.5 }, frame));
    const world = { groundAt: () => -0.2, collision: walls, bounds: { minX: -50, minZ: -50, maxX: 50, maxZ: 50 }, floors } satisfies StoreyWorld & { bounds: unknown };
    return { world, walls };
  };
  type World = ReturnType<typeof make>['world'];
  const player = (world: World) => world as unknown as PlayerWorld;
  const go = (world: World, s: ReturnType<typeof createPlayerState>, u: number, v: number, seconds = 12) => {
    for (let i = 0; i < seconds * 60; i++) {
      const [gu, gv] = frame.grid(s.x, s.z);
      if (Math.hypot(u - gu, v - gv) < 0.25) return true;
      const [wx, wz] = frame.point(u, v);
      walk.step(s, { ...emptyCommand(Math.atan2(wx - s.x, -(wz - s.z))), moveZ: 1 }, playerView(player(world), s), 1 / 60);
    }
    return false;
  };

  it('goes up the stair, walks above the ground floor, and comes back down', () => {
    const { world } = make();
    const s = createPlayerState({ x: 2, z: -9, y: 0 });
    expect(go(world, s, 13, 9)).toBe(true);
    expect(s.y).toBeCloseTo(3.5, 5);
    expect(go(world, s, 13.5, 7)).toBe(true);
    expect(go(world, s, 6, 4)).toBe(true); // above the ground floor
    expect(s.y).toBeCloseTo(3.5, 5);
    expect(go(world, s, 13.5, 7)).toBe(true);
    expect(go(world, s, 13.5, 9)).toBe(true);
    expect(go(world, s, 2, 9)).toBe(true);
    expect(s.y).toBeCloseTo(0, 5);
  });

  it('cannot fall through the railing upstairs, not even with a running jump', () => {
    const { world } = make();
    const s = createPlayerState({ x: 8, z: -5, y: 3.5 });
    for (let i = 0; i < 600; i++) {
      walk.step(s, { ...emptyCommand(0.2), moveZ: 1, run: true, jump: i % 50 === 0 }, playerView(player(world), s), 1 / 60);
      expect(s.y).toBeGreaterThan(3.49);
    }
  });

  it('keeps the building solid for code that passes no body, and for everybody once it is closed', () => {
    const { walls } = make();
    expect(walls.solidAt(10, -5)).toBe('house');
    expect(walls.isFree(10, -5, R)).toBe(false);
    expect(walls.isFree(10, -5, R, body(0))).toBe(true);
    walls.setOpen('house', false);
    walls.removeGroup('in');
    expect(walls.isFree(10, -5, R, body(0))).toBe(false);
  });

  it('answers for each body by its own size', () => {
    const { world } = make();
    const q = createWorldQuery(world);
    const [x, z] = at(15, 4);
    const base = { x, y: 0, z, radius: 0.3, stepUp: 0.4 };
    expect(q.move({ ...base, height: 1.8 }, 2, 0).hit).toBe(true); // a person meets the duct
    const under = q.move({ ...base, height: 1.0 }, 2, 0); // a dog walks under it
    expect([under.hit, under.x.toFixed(6), under.z]).toEqual([false, (x + 2).toFixed(6), z]);
    const [ux, uz] = at(8, 9);
    expect(q.floorAt({ ...base, height: 1.8, x: ux, z: uz, y: 1.6 })).toBeCloseTo(1.75, 6); // on the stair
    expect(q.floorAt({ ...base, height: 1.8, x: at(2, 2)[0], z: at(2, 2)[1], y: 3.4 })).toBe(3.5);
    // Someone who can climb a step goes up the stair, a trolley stays at its foot.
    const climb = (stepUp: number) => {
      const m: Mover = { x: at(3.5, 9)[0], z: at(3.5, 9)[1], y: 0, radius: 0.3, height: 1.2, stepUp };
      for (let i = 0; i < 200; i++) {
        const to = q.move(m, 0.05, 0);
        m.x = to.x;
        m.z = to.z;
        m.y = q.floorAt(m);
      }
      return m;
    };
    expect(climb(0.4).y).toBe(3.5);
    expect(climb(0.05).y).toBe(0);
    expect(climb(0.05).x).toBeLessThan(4.01);
  });

  it('gives every body the same answers when many take turns as when it is alone', () => {
    const { world } = make();
    const q = createWorldQuery(world);
    const kinds = [{ radius: 0.35, height: 1.8, stepUp: 0.4 }, { radius: 0.2, height: 1.1, stepUp: 0.25 }, { radius: 0.6, height: 1.4, stepUp: 0.05 }, { radius: 0.3, height: 2.1, stepUp: 0.3 }];
    const starts: [number, number, number][] = [[2, 2, 0], [2, 2, 3.5], [3, 9, 0], [13.5, 9, 3.5], [18, 5, 0], [18, 5, 3.5]];
    const bodies = kinds.flatMap((k, i) => starts.map(([u, v, y], j) => ({ m: { x: at(u, v)[0], y, z: at(u, v)[1], ...k } as Mover, rnd: random(i * 10 + j + 1) })));
    const players = [createPlayerState({ x: 2, z: -5, y: 0 }), createPlayerState({ x: 3, z: -5, y: 3.5 })];
    const step = (b: (typeof bodies)[number]) => {
      const to = q.move(b.m, (b.rnd() - 0.42) * 0.2, (b.rnd() - 0.5) * 0.2);
      b.m.x = to.x;
      b.m.z = to.z;
      b.m.y = q.floorAt(b.m);
      expect(q.isFree(b.m)).toBe(true);
    };
    const cmd = (i: number, k: number) => ({ ...emptyCommand(i * 0.03 + k), moveZ: 1, run: true });
    const alone = bodies.map((b, i) => {
      const c = { m: { ...b.m }, rnd: random(Math.floor(i / starts.length) * 10 + (i % starts.length) + 1) };
      for (let t = 0; t < 400; t++) step(c);
      return c.m;
    });
    const solo = players.map((p, k) => {
      const s = { ...p };
      for (let t = 0; t < 400; t++) walk.step(s, cmd(t, k), playerView(player(world), s), 1 / 60);
      return s;
    });
    for (let t = 0; t < 400; t++) {
      // Two players hold their views at the same time while everybody else asks in between.
      const held = players.map((s) => playerView(player(world), s));
      for (const b of bodies) step(b);
      players.forEach((s, k) => walk.step(s, cmd(t, k), held[k]!, 1 / 60));
    }
    expect(bodies.map((b) => b.m)).toEqual(alone);
    expect(players).toEqual(solo);
  });
});
