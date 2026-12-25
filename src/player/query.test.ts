/**
 * ctx.query, the world's answers for a body of any size. The player is one such body; a cart is wider, a truck is
 * wider and taller. Outdoors only the radius can matter, and the last tests pin that down.
 */
import { describe, expect, it } from 'vitest';
import type { Mover } from '../../shared/types';
import { CollisionWorld, EPS } from './collision';
import { createWorldQuery, playerMover } from './query';
import { type PlayerWorld, placeOnGround, stepPlayer } from './sim';
import { FIXED_DT, PLAYER, createPlayerState, emptyCommand } from './state';

/**
 * Two blocks with a slot 1 m wide between them (x from -0.5 to 0.5, z from -5 to 5) on ground that rises to the east.
 *
 *        north (-Z)
 *   +-----------+ +-----------+   z = -5
 *   |   west    | |   east    |
 *   +-----------+ +-----------+   z = 5
 *        south: open ground
 */
function town(): PlayerWorld {
  const collision = new CollisionWorld();
  collision.addRing('west', [[-20, -5], [-0.5, -5], [-0.5, 5], [-20, 5]]);
  collision.addRing('east', [[0.5, -5], [20, -5], [20, 5], [0.5, 5]]);
  return { groundAt: (x) => 2 + 0.1 * x, collision, bounds: { minX: -60, minZ: -60, maxX: 60, maxZ: 60 } };
}

const body = (x: number, z: number, radius: number, height: number, stepUp = 0.3): Mover => ({ x, y: 0, z, radius, height, stepUp });
/** A long move is added up in short pieces, so where it ends is right to a hair, not to the last digit. */
function expectAt(to: { x: number; z: number; hit: boolean }, x: number, z: number, hit: boolean): void {
  expect(to.hit).toBe(hit);
  expect(Math.hypot(to.x - x, to.z - z)).toBeLessThan(1e-9);
}
const cart = (x: number, z: number) => body(x, z, 1.2, 2.5, 0.15);

/** Push a body north in small moves, the way something that steps at 60 Hz would. */
function pushNorth(world: PlayerWorld, m: Mover, meters: number): { m: Mover; hits: number } {
  const q = createWorldQuery(world);
  let hits = 0;
  for (let i = 0; i < Math.round(meters * 10); i++) {
    const to = q.move(m, 0, -0.1);
    if (to.hit) hits++;
    m = { ...m, x: to.x, z: to.z };
    m.y = q.floorAt(m);
  }
  return { m, hits };
}

describe('a body the size of the player', () => {
  it('is free wherever the player walks, with the floor at the player\'s feet', () => {
    const world = town();
    const q = createWorldQuery(world);
    const s = createPlayerState();
    placeOnGround(s, 0.1, 20, world);
    const cmd = { ...emptyCommand(0, 0), moveZ: 1, run: true };
    let worstFloor = 0;
    for (let i = 0; i < 8 / FIXED_DT; i++) {
      stepPlayer(s, cmd, world);
      const me = playerMover(s);
      expect(q.isFree(me)).toBe(true);
      worstFloor = Math.max(worstFloor, Math.abs(q.floorAt(me) - s.y));
    }
    expect(s.z).toBeLessThan(-20); // through the slot and out the other side
    expect(worstFloor).toBe(0);
  });

  it('is moved as the player\'s own step moves, digit for digit', () => {
    const world = town();
    const q = createWorldQuery(world);
    // Into a wall head-on, at an angle, into the slot's corner, along a wall for 30 m, and across open ground.
    for (const [x, z, dx, dz] of [[-10, 8, 0, -6], [-10, 8, 3, -6], [0, 8, 0.2, -4], [15, 5.5, -30, -0.4], [30, 30, 1, 1], [7.3, 31.7, -13.9, 6.1]] as const) {
      const direct = world.collision.move(x, z, dx, dz, PLAYER.radius);
      expect(q.move(playerMover({ x, y: 0, z }), dx, dz)).toEqual({ x: direct.x, z: direct.z, hit: direct.hit });
    }
  });

  it('ends pressed against a wall where the player does', () => {
    const world = town();
    const s = createPlayerState();
    placeOnGround(s, -10, 20, world);
    for (let i = 0; i < 12 / FIXED_DT; i++) stepPlayer(s, { ...emptyCommand(0, 0), moveZ: 1 }, world);
    const { m } = pushNorth(world, playerMover({ x: -10, y: 0, z: 20 }), 30);
    expect(m.z).toBeCloseTo(s.z, 3);
    expect(m.z).toBeCloseTo(5 + PLAYER.radius, 3);
    expect(m.y).toBe(world.groundAt(m.x, m.z));
  });
});

describe('a body wider and taller than the player', () => {
  it('stops its own radius short of a wall', () => {
    const world = town();
    const { m, hits } = pushNorth(world, cart(-10, 20), 30);
    expect(m.z).toBeCloseTo(5 + 1.2, 3);
    expect(world.collision.distanceToWalls(m.x, m.z, 5)).toBeGreaterThanOrEqual(1.2 - EPS);
    expect(hits).toBeGreaterThan(100);
  });

  it('is refused a gap the player walks through', () => {
    const world = town();
    const walker = pushNorth(world, playerMover({ x: 0, y: 0, z: 20 }), 45).m;
    expect(walker.z).toBeCloseTo(-25, 6); // 0.7 m of player in a 1 m slot
    const wide = pushNorth(world, cart(0, 20), 45).m;
    // A circle of radius 1.2 on the slot's centre line touches both corners 1.09 m from the wall line: no closer than
    // that, and no further away than one push.
    const mouth = 5 + Math.sqrt(1.2 * 1.2 - 0.5 * 0.5);
    expect(wide.z).toBeGreaterThan(mouth - 1e-3);
    expect(wide.z).toBeLessThan(mouth + 0.1);
    expect(Math.abs(wide.x)).toBeLessThan(0.05);
    expect(world.collision.distanceToWalls(wide.x, wide.z, 5)).toBeGreaterThanOrEqual(1.2 - EPS);
  });

  it('says so before it moves: the same spot is free for one size and not for the other', () => {
    const q = createWorldQuery(town());
    expect(q.isFree(playerMover({ x: 0, y: 0, z: 0 }))).toBe(true); // standing in the slot
    expect(q.isFree(cart(0, 0))).toBe(false);
    expect(q.isFree(cart(0, 5.9))).toBe(false); // 0.9 m from the wall line, needs 1.2
    expect(q.isFree(playerMover({ x: 0, y: 0, z: 5.9 }))).toBe(true);
    expect(q.isFree(cart(0, 6.3))).toBe(true);
    expect(q.isFree(cart(-10, 0))).toBe(false); // inside a block
  });

  it('stays free through thousands of pushes in every direction, whatever its size', () => {
    const world = town();
    const q = createWorldQuery(world);
    let seed = 2024;
    const rnd = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
    for (const radius of [0.2, PLAYER.radius, 1.2, 2.4]) {
      let m = body(0, 30, radius, 1 + radius * 2);
      expect(q.isFree(m)).toBe(true);
      let hits = 0;
      for (let i = 0; i < 4000; i++) {
        // Mostly toward the buildings, so that it spends its time against walls and corners.
        const aim = Math.atan2(-m.x, m.z) + (rnd() - 0.5) * 3;
        const far = rnd() < 0.02 ? 25 : rnd() * 0.6;
        const to = q.move(m, Math.sin(aim) * far, -Math.cos(aim) * far);
        if (to.hit) hits++;
        m = { ...m, x: to.x, z: to.z };
        if (!q.isFree(m) || world.collision.solidAt(m.x, m.z) !== null || world.collision.distanceToWalls(m.x, m.z, radius + 1) < radius - EPS) {
          throw new Error(`radius ${radius}: not free at (${m.x}, ${m.z}) after push ${i}`);
        }
      }
      expect(hits).toBeGreaterThan(200);
    }
  });

  it('gets the same answers as a short body of the same width: outdoors every wall reaches the sky', () => {
    const world = town();
    const low = pushNorth(world, body(-3, 20, 1.2, 1.0), 30);
    const tall = pushNorth(world, { ...body(-3, 20, 1.2, 6.0, 1.5), y: 40 }, 30);
    expect([tall.m.x, tall.m.z, tall.hits]).toEqual([low.m.x, low.m.z, low.hits]);
    const q = createWorldQuery(world);
    expect(q.floorAt({ ...body(7, 9, 1.2, 6.0), y: 40 })).toBe(world.groundAt(7, 9)); // the only floor is the ground
  });
});

describe('the world a body moves in', () => {
  it('ends at the edge, and the edge counts as a hit', () => {
    const world = town();
    const q = createWorldQuery(world);
    const to = q.move(cart(50, 30), 25, 0);
    expectAt(to, 60, 30, true);
    expect(to.x).toBeLessThanOrEqual(60); // at the edge or a hair inside, never beyond
    expect(q.isFree({ ...cart(0, 0), x: to.x, z: to.z })).toBe(true);
    expectAt(q.move(cart(50, 30), 5, 0), 55, 30, false);
    expect(q.isFree(cart(61, 30))).toBe(false);
    expect(q.isFree(cart(60, 30))).toBe(true);
    // In every direction, from anywhere: the answer lies in the world.
    for (const [x, z, dx, dz] of [[50, 30, 99, 0.7], [-50, -30, -99, 0.3], [30, 50, 0.1, 99], [-30, -50, 0.9, -99], [59.9, 59.9, 7, 7], [-59.9, -59.9, -7, -7]] as const) {
      const end = q.move(cart(x, z), dx, dz);
      expect(end.hit).toBe(true);
      expect(Math.max(Math.abs(end.x), Math.abs(end.z))).toBeLessThanOrEqual(60);
    }
  });

  it('is not pushed over the edge by a wall beside it: the way is shut, and the body stays free', () => {
    const world = town();
    // A shed whose east wall stands one meter inside the east edge. The player fits past it, the cart does not.
    world.collision.addRing('shed', [[52, 0], [59, 0], [59, 10], [52, 10]]);
    const q = createWorldQuery(world);
    const walker = pushNorth(world, playerMover({ x: 59.6, y: 0, z: 25 }), 40).m;
    expect(walker.z).toBeCloseTo(-15, 6);
    let m = cart(59.9, 25);
    let shut = 0;
    for (let i = 0; i < 400; i++) {
      const to = q.move(m, 0, -0.1);
      if (to.hit && to.x === m.x && to.z === m.z) shut++;
      m = { ...m, x: to.x, z: to.z };
      if (!q.isFree(m)) throw new Error(`push ${i}: (${m.x}, ${m.z}) is not free`);
    }
    expect(m.x).toBeLessThanOrEqual(60);
    expect(m.z).toBeGreaterThan(10); // never got past the shed's corner
    expect(shut).toBeGreaterThan(200);
  });

  it('follows a ground and walls that a track swaps in later', () => {
    const world = town();
    const q = createWorldQuery(world);
    const m = cart(0, 20);
    expect(q.floorAt(m)).toBe(2);
    world.groundAt = () => 7.5;
    expect(q.floorAt(m)).toBe(7.5);
    world.collision = new CollisionWorld(); // nothing built
    expectAt(q.move(m, 0, -40), 0, -20, false);
    world.bounds = { minX: -5, minZ: 0, maxX: 5, maxZ: 40 };
    expectAt(q.move(m, 0, -40), 0, 0, true);
  });

  it('leaves the mover alone and hands back a new answer each time', () => {
    const q = createWorldQuery(town());
    const m = Object.freeze(cart(-10, 20));
    const a = q.move(m, 0, -1);
    const b = q.move(m, 0, -2);
    expectAt(a, -10, 19, false);
    expectAt(b, -10, 18, false);
    expect(a).not.toBe(b);
    expect(m).toEqual(cart(-10, 20));
  });

  it('answers for a body with no size and for numbers that are not numbers, instead of hanging', () => {
    const q = createWorldQuery(town());
    const dot = q.move(body(-10, 20, 0, 0), 0, -30);
    expect(dot.hit).toBe(true);
    expect(dot.z).toBeCloseTo(5.05, 3); // treated as the smallest body there is, 5 cm
    expect(q.move(body(-10, 20, Number.NaN, 1), 0, -30).z).toBeCloseTo(dot.z, 9);
    expect(q.move(cart(-10, 20), Number.NaN, 0)).toEqual({ x: -10, z: 20, hit: true });
    expectAt(q.move(cart(30, 20), Number.POSITIVE_INFINITY, 0), 60, 20, true);
    expect(q.isFree(body(Number.NaN, 0, 1, 1))).toBe(false);
  });
});
