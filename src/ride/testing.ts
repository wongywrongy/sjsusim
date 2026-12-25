/**
 * Shared by the tests and the lab: small worlds with known shapes, and a probe that checks the promises after every
 * step. Not imported by the game.
 */
import { CollisionWorld, EPS } from '../player/collision';
import { type PlayerWorld, stepPlayer } from '../player/sim';
import { PLAYER, type PlayerCommand, type PlayerState, createPlayerState, emptyCommand } from '../player/state';
import { type RideWorld, getOn } from './physics';
import { rideSpeed } from './state';
import { RIDE, type SurfaceId } from './tuning';

export const DEG = Math.PI / 180;

export interface TestWorld extends RideWorld {
  collision: CollisionWorld;
}

/** A 400 m square world. Heights and surfaces are functions of (x, z); walls are added by the caller. */
export function makeWorld(height: (x: number, z: number) => number = () => 0, surface: SurfaceId | ((x: number, z: number) => SurfaceId) = 'concrete'): TestWorld {
  return {
    groundAt: height,
    collision: new CollisionWorld(),
    bounds: { minX: -200, minZ: -200, maxX: 200, maxZ: 200 },
    surfaceAt: typeof surface === 'function' ? surface : () => surface,
  };
}

/** A rider at (x, z) heading along `yaw` at `speed`, already on the bike. */
export function rider(world: PlayerWorld, x: number, z: number, yaw: number, speed = 0): PlayerState {
  const s = createPlayerState({ x, z, y: world.groundAt(x, z), yaw, vx: Math.sin(yaw) * speed, vz: -Math.cos(yaw) * speed });
  if (!getOn(s, world)) throw new Error(`no room for a bike at (${x}, ${z})`);
  return s;
}

export type Intent = Partial<PlayerCommand>;

/** Run the simulation for some seconds. `intent` may depend on the state. Checks every step if given a probe. */
export function run(s: PlayerState, world: PlayerWorld, seconds: number, intent: Intent | ((s: PlayerState, t: number) => Intent), probe?: Probe, what = ''): PlayerState {
  const n = Math.round(seconds * PLAYER.hz);
  for (let i = 0; i < n; i++) {
    const want = typeof intent === 'function' ? intent(s, i / PLAYER.hz) : intent;
    stepPlayer(s, { ...emptyCommand(s.yaw, s.pitch), ...want }, world);
    probe?.check(s, what);
  }
  return s;
}

/**
 * Energy per kilogram of bike and rider: moving along, each wheel moving up and down with half the mass, and height.
 * Without pedals, hops or heaving it must never go up.
 */
export function energy(s: PlayerState): number {
  const r = s.ride!;
  const v = rideSpeed(s);
  const g = RIDE.gravity;
  return 0.5 * v * v + 0.5 * (0.5 * r.rearV ** 2 + g * r.rearY) + 0.5 * (0.5 * r.frontV ** 2 + g * r.frontY);
}

/** Path of the first NaN or Infinity anywhere in plain data, or null. */
export function notFinite(value: unknown, path = 'state'): string | null {
  if (typeof value === 'number') return Number.isFinite(value) ? null : path;
  if (value === undefined) return `${path} (undefined)`;
  if (value === null || typeof value !== 'object') return null;
  for (const [key, v] of Object.entries(value)) {
    const found = notFinite(v, `${path}.${key}`);
    if (found) return found;
  }
  return null;
}

/** Checks after every step that nothing is in a wall, under the ground, or broken. Throws with the place and time. */
export class Probe {
  steps = 0;
  riding = 0;
  minWall = Infinity;
  minWheelGap = Infinity;
  maxSpeed = 0;
  maxLeanDeg = 0;

  constructor(readonly world: PlayerWorld) {}

  check(s: PlayerState, what: string): void {
    this.steps++;
    const c = this.world.collision;
    const where = () => `${what}, tick ${s.tick}, mode ${s.mode}, at (${s.x.toFixed(3)}, ${s.y.toFixed(3)}, ${s.z.toFixed(3)})`;
    const circle = (x: number, z: number, radius: number, name: string) => {
      const inside = c.solidAt(x, z);
      if (inside) throw new Error(`${name} inside ${inside}: ${where()}`);
      const d = c.distanceToWalls(x, z, radius + 1);
      if (d < radius - EPS) throw new Error(`${name} ${d.toFixed(4)} m from a wall, less than ${radius}: ${where()}`);
      return d;
    };
    this.minWall = Math.min(this.minWall, circle(s.x, s.z, PLAYER.radius, 'the rider'));
    if (s.y - this.world.groundAt(s.x, s.z) < -1e-6) throw new Error(`the rider is ${(this.world.groundAt(s.x, s.z) - s.y).toFixed(4)} m below the ground: ${where()}`);
    const broken = notFinite(s);
    if (broken) throw new Error(`${broken} is not a number: ${where()}`);
    if (s.mode !== 'ride') return;

    this.riding++;
    const r = s.ride!;
    this.minWall = Math.min(this.minWall, circle(r.fx, r.fz, RIDE.bodyRadius, 'the front wheel'));
    circle(r.mx, r.mz, RIDE.middleRadius, 'the frame');
    const gapR = r.rearY - this.world.groundAt(s.x, s.z);
    const gapF = r.frontY - this.world.groundAt(r.fx, r.fz);
    if (gapR < -1e-6) throw new Error(`the rear wheel is ${(-gapR).toFixed(4)} m below the ground: ${where()}`);
    if (gapF < -1e-6) throw new Error(`the front wheel is ${(-gapF).toFixed(4)} m below the ground: ${where()}`);
    this.minWheelGap = Math.min(this.minWheelGap, gapR, gapF);
    const base = Math.hypot(r.fx - s.x, r.fz - s.z);
    if (Math.abs(base - RIDE.wheelbase) > 0.031) throw new Error(`the wheels are ${base.toFixed(3)} m apart: ${where()}`);
    this.maxSpeed = Math.max(this.maxSpeed, Math.abs(rideSpeed(s)));
    this.maxLeanDeg = Math.max(this.maxLeanDeg, Math.abs(r.lean) / DEG);
  }
}

/** Seeded random numbers, 0..1. */
export function random(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
