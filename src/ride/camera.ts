/**
 * The rider's eyes. Numbers in, numbers out: no three.js, no DOM.
 *
 * What keeps it comfortable:
 *   - The view only turns when the player turns it, or with the bike when the keys steer or a wall deflects it.
 *   - Bumps, curbs and stairs go through a critically damped spring, so the eye never jolts and never bounces.
 *   - Shaking and wobble belong to the handlebar (pose.ts), never to the camera.
 *   - Everything the player did not ask for (roll, wider view, leaning in, pedalling) scales with `sway`, 0 to 1.
 */
import type { PlayerState } from '../player/state';
import { type BikePose, ease, smooth } from './pose';
import { RIDE } from './tuning';

const DEG = Math.PI / 180;
const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);

/** Everything about the view, to be tuned here. Meters, seconds, degrees where it says so. */
export const VIEW = {
  /** The eye: above the wheels, and a little behind the rear axle, so the bars show at the bottom of a level view. */
  up: 1.58,
  back: 0.08,
  /** Looking down, the rider leans over the bars: up to this far forward, from and to these angles in degrees. */
  over: 0.24,
  overFrom: 30,
  overTo: 75,
  /** Spring that takes the bumps out, 1/s. */
  spring: 14,
  /** Share of the bike's lean that the head follows, and its limit in degrees. */
  roll: 0.22,
  maxRoll: 7.5,
  /** Leaning into a turn moves the head sideways by up to this. The collision circle leaves room for it. */
  side: 0.15,
  /** Wider view at speed: this many degrees more, between these speeds in m/s, reached over about `fovTime` seconds. */
  fov: 7,
  fovFrom: 4.5,
  fovTo: 11,
  fovTime: 0.45,
  /** Tiny roll with each pedal stroke at full effort, degrees. */
  stroke: 0.28,
  /** Being turned by a wall reaches the view over this time. */
  knockTime: 0.13,
  /** Getting on or off takes the eye this long. */
  blend: 0.34,
  /** From the saddle the bike is drawn with this share of its lean, so the bars don't swing out of view. */
  shownLean: 0.6,
} as const;

export interface Point {
  x: number;
  y: number;
  z: number;
}

export interface Eye extends Point {
  /** Leaning right is positive, radians. */
  roll: number;
  /** Degrees to add to the player's own field of view. */
  fov: number;
}

export class RideCamera {
  /** Comfort setting: 1 everything, 0 no camera movement that the player did not ask for. */
  sway = 1;
  readonly eye: Eye = { x: 0, y: 0, z: 0, roll: 0, fov: 0 };

  private onBike = false;
  /** Height of the eye on its spring. */
  private y = 0;
  private vy = 0;
  private lastTarget = 0;
  /** Last eye relative to the walking eye, and the part of a change of mode that is still fading. */
  private readonly rel: Point = { x: 0, y: 0, z: 0 };
  private readonly off: Point = { x: 0, y: 0, z: 0 };
  private blendAt: number = VIEW.blend;

  private counting = false;
  private carried = 0;
  private knocked = 0;
  private pending = 0;

  /**
   * How far the view turns this frame because the bike turned: by the keys at once, by walls smoothly. Radians.
   * Add it to the player's look angles before drawing.
   */
  turn(prev: PlayerState, now: PlayerState, alpha: number, dt: number): number {
    const r = now.ride;
    if (now.mode !== 'ride' || !r) {
      this.counting = false;
      return 0;
    }
    const p = prev.mode === 'ride' && prev.ride && !prev.ride.rest && prev.tick < now.tick ? prev.ride : r;
    const a = clamp(alpha, 0, 1);
    const carried = p.carried + (r.carried - p.carried) * a;
    const knocked = p.knocked + (r.knocked - p.knocked) * a;
    if (!this.counting) {
      this.counting = true;
      this.carried = this.knocked = this.pending = 0; // the simulation counts from zero after getting on
    }
    this.pending += knocked - this.knocked;
    const eased = this.pending * ease(dt, VIEW.knockTime);
    this.pending -= eased;
    const turned = carried - this.carried + eased;
    this.carried = carried;
    this.knocked = knocked;
    return turned;
  }

  /**
   * The eye for this frame. `walk` is where the walking camera would be (it already stands exactly over the rear axle,
   * between the same two steps); `pitch` is where the player looks. Null: the walking camera is right as it is.
   */
  update(dt: number, now: PlayerState, pose: BikePose | null, walk: Point, pitch: number): Eye | null {
    const e = this.eye;
    const r = now.mode === 'ride' && pose ? now.ride : undefined;
    let tx = 0;
    let ty = 0;
    let tz = 0;
    let roll = 0;
    let fov = 0;
    if (r && pose) {
      const sin = Math.sin(pose.heading);
      const cos = -Math.cos(pose.heading);
      const ahead = VIEW.over * smooth(VIEW.overFrom, VIEW.overTo, -pitch / DEG) - VIEW.back;
      const side = this.sway * VIEW.side * clamp(pose.lean / RIDE.maxLean, -1, 1);
      tx = sin * ahead - cos * side;
      tz = cos * ahead + sin * side;
      ty = this.spring(dt, (pose.rearY + pose.frontY) / 2 + VIEW.up, r.rearAir > 0.02 && r.frontAir > 0.02 ? (r.rearV + r.frontV) / 2 : 0) - walk.y;
      const speed = Math.abs(pose.speed);
      const effort = r.pedalling * smooth(7.5, 10.5, speed);
      roll = this.sway * (clamp(VIEW.roll * pose.lean, -VIEW.maxRoll * DEG, VIEW.maxRoll * DEG) + VIEW.stroke * DEG * effort * Math.sin(pose.crank));
      fov = this.sway * VIEW.fov * smooth(VIEW.fovFrom, VIEW.fovTo, speed);
    }

    if ((r !== undefined) !== this.onBike) {
      // Ease from where the eye was. Both ends move with the player, so only the difference has to fade.
      this.onBike = r !== undefined;
      this.off.x = this.rel.x - tx;
      this.off.y = this.rel.y - ty;
      this.off.z = this.rel.z - tz;
      this.blendAt = 0;
    }
    this.blendAt = Math.min(VIEW.blend, this.blendAt + dt);
    const left = 1 - smooth(0, 1, this.blendAt / VIEW.blend);
    this.rel.x = tx + this.off.x * left;
    this.rel.y = ty + this.off.y * left;
    this.rel.z = tz + this.off.z * left;
    e.x = walk.x + this.rel.x;
    e.y = walk.y + this.rel.y;
    e.z = walk.z + this.rel.z;
    e.roll += (roll - e.roll) * ease(dt, 0.1);
    e.fov += (fov - e.fov) * ease(dt, this.onBike ? VIEW.fovTime : 0.22);
    if (this.onBike || left > 0 || Math.abs(e.fov) > 0.02 || Math.abs(e.roll) > 1e-4) return e;
    e.fov = e.roll = 0;
    return null;
  }

  /** After a teleport: no easing from where the eye was. */
  settle(): void {
    this.onBike = false;
    this.rel.x = this.rel.y = this.rel.z = 0;
    this.off.x = this.off.y = this.off.z = 0;
    this.blendAt = VIEW.blend;
    this.eye.roll = this.eye.fov = 0;
  }

  /** Follow a height with a critically damped spring. `v`: how fast the height is meant to change, in the air. */
  private spring(dt: number, target: number, v: number): number {
    if (!this.onBike || Math.abs(target - this.lastTarget) > 1) {
      // Just got on: level with the bike. The blend above hides the difference to walking.
      this.y = target;
      this.vy = v;
    } else if (dt > 0) {
      const w = VIEW.spring;
      const x = this.y - (target - v * dt);
      const b = this.vy - v + w * x;
      const k = Math.exp(-w * dt);
      this.y = target + (x + b * dt) * k;
      this.vy = v + (b - w * (x + b * dt)) * k;
    }
    this.lastTarget = target;
    return this.y;
  }
}

/** Height of the grips above the ground, for keeping them in front of the eyes. */
const GRIPS = 1.05;

/**
 * How the bike is drawn for its own rider: less lean, and moved sideways so the bars stay in front of the eyes while the
 * tires stay on the ground. As on a real bike, the head keeps its line and the wheels swing out under it.
 */
export function fromTheSaddle(lean: number, sway: number): { side: number; lean: number } {
  const shown = lean * (0.35 + (VIEW.shownLean - 0.35) * sway);
  const head = sway * VIEW.side * clamp(lean / RIDE.maxLean, -1, 1);
  return { side: head - 0.9 * GRIPS * Math.sin(shown), lean: shown };
}
