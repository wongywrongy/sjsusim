/**
 * The player simulation: one fixed step at a time, pure data in and out.
 *
 *   stepPlayer(state, command, world)   advances `state` by FIXED_DT
 *
 * No three.js, no DOM, no clocks, no randomness. The same (state, command, world) always gives the same result, so a
 * server can re-run a client's commands and a test can script a walk.
 *
 * THE SEAM FOR THE PLAYER TRACK: a movement mode is an object with an id and a step function. "walk" and "fly" are
 * registered below. Add a skateboard, a scooter or a bike with `registerMode({ id: 'skate', step })` and switch to it
 * by setting `state.mode = 'skate'`. A mode that moves on the ground must go through `world.collision.move()` and end
 * with `y >= world.groundAt(x, z)`; those two rules are what keeps players out of walls and above the ground.
 */
import { type CollisionWorld, newMoveResult } from './collision';
import { FIXED_DT, PLAYER, type PlayerCommand, type PlayerState, headingXZ } from './state';
import { type FloorSource, floorUnder, playerView } from './storeys';

export interface PlayerWorld {
  /** Ground height (Y) at a point. */
  groundAt(x: number, z: number): number;
  collision: CollisionWorld;
  /** The player is kept inside this rectangle (the edge of the loaded terrain). */
  bounds: { minX: number; minZ: number; maxX: number; maxZ: number };
  /** Floors above or below the ground: interiors, terraces. Movement modes never ask; what they get as `world` knows (storeys.ts). */
  floors?: FloorSource;
}

export interface MovementMode {
  id: string;
  /** Advance `s` by `dt` seconds. Mutates `s`. */
  step(s: PlayerState, cmd: PlayerCommand, world: PlayerWorld, dt: number): void;
  /** Called when the player switches to this mode; put the state somewhere legal for it. */
  enter?(s: PlayerState, world: PlayerWorld): void;
}

const modes = new Map<string, MovementMode>();
const hit = newMoveResult();
const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);

export function registerMode(mode: MovementMode): void {
  modes.set(mode.id, mode);
}

export function getMode(id: string): MovementMode | undefined {
  return modes.get(id);
}

export function stepPlayer(s: PlayerState, cmd: PlayerCommand, world: PlayerWorld, dt: number = FIXED_DT): PlayerState {
  (modes.get(s.mode) ?? walk).step(s, cmd, playerView(world, s), dt);
  s.tick++;
  return s;
}

/** Switch movement mode, moving the player to a legal spot for the new mode if needed. */
export function setMode(s: PlayerState, id: string, world: PlayerWorld): void {
  const mode = modes.get(id);
  if (!mode) throw new Error(`unknown movement mode "${id}"`);
  s.mode = id;
  mode.enter?.(s, playerView(world, s));
}

/**
 * Put a walking player on the nearest free ground to (x, z). Returns false if the whole neighbourhood is solid.
 * With `y` (feet) it stands on that storey of a loaded building instead, if there is room.
 */
export function placeOnGround(s: PlayerState, x: number, z: number, world: PlayerWorld, y?: number): boolean {
  if (y !== undefined && world.floors?.near(x, z)) {
    const h = floorUnder(world, x, z, y, PLAYER.stepUp);
    if (world.collision.isFree(x, z, PLAYER.radius, { y: h, height: PLAYER.height, stepUp: PLAYER.stepUp })) {
      Object.assign(s, { x, y: h, z, vx: 0, vy: 0, vz: 0, grounded: true });
      return true;
    }
  }
  const spot = standingSpot(world, x, z);
  if (!spot) return false;
  s.x = spot.x;
  s.z = spot.z;
  s.y = world.groundAt(s.x, s.z);
  s.vx = s.vy = s.vz = 0;
  s.grounded = true;
  return true;
}

const outside = (world: PlayerWorld, x: number, z: number) => x < world.bounds.minX || x > world.bounds.maxX || z < world.bounds.minZ || z > world.bounds.maxZ;

/** The nearest spot to (x, z) where a player can stand: inside the world and clear of every wall. Null if there is none. */
function standingSpot(world: PlayerWorld, x: number, z: number): { x: number; z: number } | null {
  const b = world.bounds;
  const cx = clamp(x, b.minX, b.maxX);
  const cz = clamp(z, b.minZ, b.maxZ);
  // Look as far as the world is wide, whatever its size.
  const reach = Math.hypot(b.maxX - b.minX, b.maxZ - b.minZ);
  const spot = world.collision.nearestFree(cx, cz, PLAYER.radius, reach);
  // Next to a building on the edge, the nearest free spot can lie outside the world. Then only spots inside count.
  return spot && outside(world, spot.x, spot.z) ? (nearestFreeInside(world, cx, cz, reach) ?? spot) : spot;
}

/**
 * The same search as CollisionWorld.nearestFree, in rings around a point inside the world, skipping every spot outside
 * it. The way back from a spot inside to that point stays inside, so walking back along it needs no second look.
 */
function nearestFreeInside(world: PlayerWorld, x: number, z: number, reach: number): { x: number; z: number } | null {
  const b = world.bounds;
  const free = (px: number, pz: number) => world.collision.isFree(px, pz, PLAYER.radius);
  for (let r = 0.25; r <= reach; r = r * 1.25 + 0.1) {
    const n = Math.max(12, Math.min(96, Math.ceil((2 * Math.PI * r) / 0.75)));
    for (let i = 0; i < n; i++) {
      const a = (i / n) * 2 * Math.PI;
      const px = x + Math.sin(a) * r;
      const pz = z - Math.cos(a) * r;
      if (px < b.minX || px > b.maxX || pz < b.minZ || pz > b.maxZ || !free(px, pz)) continue;
      // Walk back toward the wanted point as far as it stays free.
      let lo = 0;
      let hi = 1;
      for (let k = 0; k < 12; k++) {
        const mid = (lo + hi) / 2;
        if (free(x + (px - x) * mid, z + (pz - z) * mid)) hi = mid;
        else lo = mid;
      }
      return { x: x + (px - x) * hi, z: z + (pz - z) * hi };
    }
  }
  return null;
}

// ---------- walk ----------

export const walk: MovementMode = {
  id: 'walk',

  enter(s, world) {
    // Coming out of free flight: never start walking from inside a wall, from outside the world or from under the ground.
    if (outside(world, s.x, s.z) || !world.collision.isFree(s.x, s.z, PLAYER.radius)) {
      const spot = standingSpot(world, s.x, s.z);
      if (spot) {
        s.x = spot.x;
        s.z = spot.z;
      }
    }
    const ground = world.groundAt(s.x, s.z);
    if (s.y <= ground) {
      s.y = ground;
      s.vy = 0;
      s.grounded = true;
    } else {
      s.grounded = false;
    }
  },

  step(s, cmd, world, dt) {
    s.yaw = cmd.yaw;
    s.pitch = clamp(cmd.pitch, -PLAYER.maxPitch, PLAYER.maxPitch);

    // Wanted ground velocity. An analog stick at half tilt walks at half speed.
    let mx = clamp(cmd.moveX, -1, 1);
    let mz = clamp(cmd.moveZ, -1, 1);
    const len = Math.hypot(mx, mz);
    if (len > 1) {
      mx /= len;
      mz /= len;
    }
    const speed = cmd.run ? PLAYER.runSpeed : PLAYER.walkSpeed;
    const [fx, fz] = headingXZ(s.yaw);
    const wantX = (fx * mz - fz * mx) * speed;
    const wantZ = (fz * mz + fx * mx) * speed;

    // Smooth acceleration: velocity eases toward the wanted velocity, quickly on the ground, barely in the air.
    const moving = len > 0.01;
    const rate = s.grounded ? (moving ? PLAYER.accel : PLAYER.decel) : PLAYER.airControl;
    const blend = 1 - Math.exp(-rate * dt);
    s.vx += (wantX - s.vx) * blend;
    s.vz += (wantZ - s.vz) * blend;
    if (!moving && s.grounded && Math.hypot(s.vx, s.vz) < 0.02) s.vx = s.vz = 0;

    // Horizontal move: slide along walls, stay inside the world.
    const b = world.bounds;
    const tx = clamp(s.x + s.vx * dt, b.minX, b.maxX);
    const tz = clamp(s.z + s.vz * dt, b.minZ, b.maxZ);
    world.collision.move(s.x, s.z, tx - s.x, tz - s.z, PLAYER.radius, hit);
    if (hit.blocked && !world.collision.isFree(s.x, s.z, PLAYER.radius)) {
      // Not free where it stands, so no move can ever be legal: the world changed around the body (an inside was put
      // away, a block arrived) or a jump lifted it to a floor where something crosses it. Out to the nearest spot it
      // can stand on, instead of standing there for good.
      const spot = standingSpot(world, s.x, s.z);
      if (spot) {
        hit.x = spot.x;
        hit.z = spot.z;
      }
    }
    s.x = hit.x;
    s.z = hit.z;
    if (hit.blocked) {
      s.vx = s.vz = 0;
    } else if (hit.hit) {
      const into = s.vx * hit.nx + s.vz * hit.nz;
      if (into < 0) {
        s.vx -= into * hit.nx;
        s.vz -= into * hit.nz;
      }
    }

    // Vertical: follow the ground, jump, fall.
    const ground = world.groundAt(s.x, s.z);
    if (s.grounded) {
      if (cmd.jump) {
        s.vy = PLAYER.jumpSpeed;
        s.grounded = false;
      } else if (ground >= s.y - PLAYER.stepDown) {
        s.y = ground;
        s.vy = 0;
      } else {
        s.grounded = false;
      }
    }
    if (!s.grounded) {
      s.vy -= PLAYER.gravity * dt;
      s.y += s.vy * dt;
      if (s.y <= ground) {
        s.y = ground;
        s.vy = 0;
        s.grounded = true;
      }
    }
    if (s.y < ground) s.y = ground;
  },
};

// ---------- fly (free camera for overviews and debugging; no collision by design) ----------

export const fly: MovementMode = {
  id: 'fly',

  enter(s) {
    s.grounded = false;
    s.vy = 0;
  },

  step(s, cmd, world, dt) {
    s.yaw = cmd.yaw;
    s.pitch = clamp(cmd.pitch, -PLAYER.maxPitch, PLAYER.maxPitch);
    const speed = cmd.run ? PLAYER.flyFastSpeed : PLAYER.flySpeed;
    const [fx, fz] = headingXZ(s.yaw);
    const cp = Math.cos(s.pitch);
    const mx = clamp(cmd.moveX, -1, 1);
    const mz = clamp(cmd.moveZ, -1, 1);
    const my = clamp(cmd.moveY + (cmd.jump ? 1 : 0), -1, 1);
    const wantX = (fx * cp * mz - fz * mx) * speed;
    const wantZ = (fz * cp * mz + fx * mx) * speed;
    const wantY = (Math.sin(s.pitch) * mz + my) * speed;
    const blend = 1 - Math.exp(-8 * dt);
    s.vx += (wantX - s.vx) * blend;
    s.vy += (wantY - s.vy) * blend;
    s.vz += (wantZ - s.vz) * blend;
    s.x += s.vx * dt;
    s.y += s.vy * dt;
    s.z += s.vz * dt;
    s.grounded = false;
    const ground = world.groundAt(s.x, s.z);
    if (s.y < ground) {
      s.y = ground;
      if (s.vy < 0) s.vy = 0;
    }
  },
};

registerMode(walk);
registerMode(fly);
