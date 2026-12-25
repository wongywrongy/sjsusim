/**
 * World questions for any body: the player, later a person, a cart, a car. This is `ctx.query` (WorldQuery in
 * shared/types.ts). Plain data in and out, no three.js, and it answers with no model loaded.
 *
 *   const q = createWorldQuery(world);
 *   const cart = { x, y, z, radius: 1.2, height: 2.5, stepUp: 0.15 };
 *   const to = q.move(cart, dx, dz);          // slides along walls, stays in the world; `cart` is not changed
 *   cart.x = to.x; cart.z = to.z; cart.y = q.floorAt(cart);
 *
 * The promise, for any radius: a body that is free and only moves through `move()` stays free.
 *
 * OUTDOOR VERSION. Outdoors every wall stands from the ground to the sky and the only floor is the ground, so the
 * radius decides everything. A mover's `y`, `height` and `stepUp` are part of the question but change no answer yet;
 * they will with storeys (src/interiors/player), where walls have a bottom and a top and floors lie above the ground.
 * Ground that is too steep to walk is not an obstacle either: `stepUp` is about steps, and the terrain has none.
 */
import type { Mover, WorldQuery } from '../../shared/types';
import { newMoveResult } from './collision';
import type { PlayerWorld } from './sim';
import { PLAYER } from './state';

/** `move()` cuts a move into pieces a quarter of the radius long, so a body needs some size. */
const MIN_RADIUS = 0.05;
/** Rounding left over from adding a move up in pieces. Far below the slack the walls allow. */
const DUST = 1e-9;

const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);
const radiusOf = (m: Mover) => (m.radius > MIN_RADIUS ? m.radius : MIN_RADIUS);

/**
 * `world.groundAt`, `world.collision` and `world.bounds` are read on every call, not kept: a track that swaps one of
 * them (a finer ground, walls that know storeys) changes these answers along with the player's.
 */
export function createWorldQuery(world: PlayerWorld): WorldQuery {
  const slide = newMoveResult();
  return {
    floorAt: (m) => world.groundAt(m.x, m.z),

    move(m, dx, dz) {
      const b = world.bounds;
      const tx = clamp(m.x + dx, b.minX, b.maxX);
      const tz = clamp(m.z + dz, b.minZ, b.maxZ);
      if (!Number.isFinite(tx) || !Number.isFinite(tz)) return { x: m.x, z: m.z, hit: true };
      // The edge of the world counts as a wall: whoever steers by `hit` turns around there too.
      const edge = tx !== m.x + dx || tz !== m.z + dz;
      // The same call the player's own step makes, so a body the player's size gets the player's numbers, digit for digit.
      world.collision.move(m.x, m.z, tx - m.x, tz - m.z, radiusOf(m), slide);
      // Walls don't know where the world ends. If one pushed the body over the edge, the way is shut.
      if (slide.hit && (slide.x < b.minX - DUST || slide.x > b.maxX + DUST || slide.z < b.minZ - DUST || slide.z > b.maxZ + DUST)) return { x: m.x, z: m.z, hit: true };
      // The clamp only takes off rounding dust at the edge; everywhere else it changes nothing.
      return { x: clamp(slide.x, b.minX, b.maxX), z: clamp(slide.z, b.minZ, b.maxZ), hit: slide.hit || edge };
    },

    isFree(m) {
      const b = world.bounds;
      const inside = m.x >= b.minX - DUST && m.x <= b.maxX + DUST && m.z >= b.minZ - DUST && m.z <= b.maxZ + DUST;
      return inside && world.collision.isFree(m.x, m.z, radiusOf(m));
    },
  };
}

/** The player as one mover among others: the same questions the player's own step asks. */
export function playerMover(at: { x: number; y: number; z: number }): Mover {
  return { x: at.x, y: at.y, z: at.z, radius: PLAYER.radius, height: PLAYER.height, stepUp: PLAYER.stepUp };
}
