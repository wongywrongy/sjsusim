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
 * Outdoors every wall stands from the ground to the sky and the only floor is the ground, so the radius decides
 * everything. Near `world.floors` (storeys.ts) a mover's `y`, `height` and `stepUp` count as well: walls have a bottom
 * and a top there, and the floor is the highest one it could step on from where it is.
 * Ground that is too steep to walk is not an obstacle either: `stepUp` is about steps, and the terrain has none.
 */
import type { Mover, WorldQuery } from '../../shared/types';
import { type Body, nearestSpot, newMoveResult } from './collision';
import type { PlayerWorld } from './sim';
import { PLAYER } from './state';
import { floorUnder, moveOnStorey } from './storeys';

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
  // Filled at the start of each question and done with at its end: any number of bodies can take turns.
  const body: Body = { y: 0, height: 0, stepUp: 0 };
  const onStorey = (m: Mover): Body | undefined => {
    if (!world.floors?.near(m.x, m.z)) return undefined;
    body.y = floorUnder(world, m.x, m.z, m.y, m.stepUp);
    body.height = m.height;
    body.stepUp = m.stepUp;
    return body;
  };
  const query: WorldQuery = {
    floorAt: (m) => (world.floors?.near(m.x, m.z) ? floorUnder(world, m.x, m.z, m.y, m.stepUp) : world.groundAt(m.x, m.z)),

    move(m, dx, dz) {
      const b = world.bounds;
      const tx = clamp(m.x + dx, b.minX, b.maxX);
      const tz = clamp(m.z + dz, b.minZ, b.maxZ);
      if (!Number.isFinite(tx) || !Number.isFinite(tz)) return { x: m.x, z: m.z, hit: true };
      // The edge of the world counts as a wall: whoever steers by `hit` turns around there too.
      const edge = tx !== m.x + dx || tz !== m.z + dz;
      // The same call the player's own step makes, so a body the player's size gets the player's numbers, digit for digit.
      const at = onStorey(m);
      if (at) moveOnStorey(world, m.x, m.z, tx - m.x, tz - m.z, radiusOf(m), at, m.y, slide);
      else world.collision.move(m.x, m.z, tx - m.x, tz - m.z, radiusOf(m), slide);
      if (slide.blocked && !query.isFree(m)) {
        // Not free where it stands (the world changed around it, or it was put there): no move can ever be legal from
        // here, so it goes to the nearest spot it can stand on instead of staying stuck for good.
        const probe = { ...m };
        const spot = nearestSpot(m.x, m.z, Math.hypot(b.maxX - b.minX, b.maxZ - b.minZ), (px, pz) => ((probe.x = px), (probe.z = pz), query.isFree(probe)));
        return spot ? { x: spot.x, z: spot.z, hit: true } : { x: m.x, z: m.z, hit: true };
      }
      // Walls don't know where the world ends. If one pushed the body over the edge, the way is shut.
      if (slide.hit && (slide.x < b.minX - DUST || slide.x > b.maxX + DUST || slide.z < b.minZ - DUST || slide.z > b.maxZ + DUST)) return { x: m.x, z: m.z, hit: true };
      // The clamp only takes off rounding dust at the edge; everywhere else it changes nothing.
      return { x: clamp(slide.x, b.minX, b.maxX), z: clamp(slide.z, b.minZ, b.maxZ), hit: slide.hit || edge };
    },

    isFree(m) {
      const b = world.bounds;
      const inside = m.x >= b.minX - DUST && m.x <= b.maxX + DUST && m.z >= b.minZ - DUST && m.z <= b.maxZ + DUST;
      return inside && world.collision.isFree(m.x, m.z, radiusOf(m), onStorey(m));
    },
  };
  return query;
}

/** The player as one mover among others: the same questions the player's own step asks. */
export function playerMover(at: { x: number; y: number; z: number }): Mover {
  return { x: at.x, y: at.y, z: at.z, radius: PLAYER.radius, height: PLAYER.height, stepUp: PLAYER.stepUp };
}
