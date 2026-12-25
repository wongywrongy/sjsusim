/**
 * Shared by the tests and the lab: small worlds with known shapes, and a probe that checks the promises after every
 * step. Not imported by the game.
 */
import { PerspectiveCamera, Vector3 } from 'three';
import { CollisionWorld, EPS } from '../player/collision';
import { PlayerController } from '../player/controller';
import type { PlayerInput } from '../player/input';
import { type PlayerWorld, stepPlayer } from '../player/sim';
import { PLAYER, type PlayerCommand, type PlayerState, clonePlayerState, createPlayerState, emptyCommand } from '../player/state';
import { RideCamera } from './camera';
import { type RideWorld, getOn } from './physics';
import { BikeMotion, type BikePose } from './pose';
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

export interface Frame {
  t: number;
  dt: number;
  x: number;
  y: number;
  z: number;
  /** Radians, right and up are positive. */
  yaw: number;
  pitch: number;
  roll: number;
  fov: number;
}

/**
 * Everything between the simulation and the picture, without a browser: the real PlayerController turns frames of any
 * length into steps, and the pose and the camera are worked out in between, in the order of src/ride/index.ts.
 */
export class Viewer {
  readonly camera = new PerspectiveCamera(65, 16 / 9, 0.1, 1000);
  readonly motion = new BikeMotion();
  readonly view = new RideCamera();
  readonly controller: PlayerController;
  pose: BikePose | null = null;
  t = 0;
  private before: PlayerState;
  private after: PlayerState;
  private readonly look: { yaw: number; pitch: number };
  private readonly feet = new Vector3();
  private readonly velocity = new Vector3();

  /** `intent` gets the state and may leave out the view, which then stays where the bike turned it. */
  constructor(world: PlayerWorld, start: PlayerState, intent: (s: PlayerState, t: number) => Intent, readonly onStep?: (s: PlayerState) => void) {
    const look = { yaw: start.yaw, pitch: start.pitch };
    this.look = look;
    const input = {
      get yaw() {
        return look.yaw;
      },
      get pitch() {
        return look.pitch;
      },
      setView(yaw: number, pitch: number) {
        look.yaw = yaw;
        look.pitch = pitch;
      },
      poll: () => {
        const cmd = { ...emptyCommand(look.yaw, look.pitch), ...intent(this.controller?.state ?? start, this.t) };
        look.yaw = cmd.yaw;
        look.pitch = cmd.pitch;
        return cmd;
      },
    };
    this.controller = new PlayerController(world, input as unknown as PlayerInput);
    this.controller.state = start;
    this.before = this.after = clonePlayerState(start);
    this.controller.onStep = () => {
      this.onStep?.(this.controller.state);
      this.before = this.after;
      this.after = clonePlayerState(this.controller.state);
    };
    this.frame(1 / 60);
  }

  frame(dt: number): Frame {
    const c = this.controller;
    c.update(dt);
    c.apply(this.camera, this.feet, this.velocity, dt);
    this.t += dt;
    this.pose = this.motion.update(this.before, this.after, c.alpha, dt);
    this.look.yaw += this.view.turn(this.before, this.after, c.alpha, dt);
    const walk = this.camera.position;
    const eye = this.view.update(dt, this.after, this.pose, walk, this.look.pitch);
    return { t: this.t, dt, x: eye?.x ?? walk.x, y: eye?.y ?? walk.y, z: eye?.z ?? walk.z, yaw: this.look.yaw, pitch: this.look.pitch, roll: eye?.roll ?? 0, fov: eye?.fov ?? 0 };
  }

  /** Frames for some seconds. `rate`: frames per second, or a function that gives each frame's length. */
  run(seconds: number, rate: number | (() => number)): Frame[] {
    const out: Frame[] = [];
    for (let t = 0; t < seconds; ) {
      const dt = typeof rate === 'number' ? 1 / rate : rate();
      out.push(this.frame(dt));
      t += dt;
    }
    return out;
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
