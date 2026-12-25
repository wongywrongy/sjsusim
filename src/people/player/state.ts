/**
 * What the player's body is doing, as plain data that follows from PlayerState. Stepped at 60 Hz, never drawn from here.
 * Another player's body is a second BodyState stepped with that player's PlayerState: nothing in here knows whose it is.
 *
 * Angles are compass radians like PlayerState.yaw: 0 north, growing to the right.
 */
import { type PlayerState, wrapAngle } from '../../player/state';
import type { Motions } from '../motion';

export type HandUse = 'door' | 'lamp';

export interface BodyState {
  v: 1;
  /** Where the hips and the chest face. The head follows the view. */
  heading: number;
  /** Which way the legs go, relative to that. Walking sideways turns them, the chest stays. */
  lead: number;
  /** Rounds walked, whole and part: two steps are one round. */
  round: number;
  /** Speed over ground, eased, m/s. */
  speed: number;
  back: boolean;
  /** 0..1: feet shuffling round while standing. */
  turning: number;
  /** Seconds off the ground (0 on it), seconds since landing, and how hard that was, m/s. */
  air: number;
  landed: number;
  impact: number;
  /** Seconds this body has existed: breathing and the like. */
  age: number;
  /** What the hands are busy with. `amount` 0..1 is how far the arm is out. World coordinates. */
  hand: { use: HandUse; side: 'l' | 'r'; x: number; y: number; z: number; amount: number; left: number } | null;
  /** 0 on foot .. 1 in the saddle. */
  riding: number;
}

export const createBody = (heading = 0): BodyState => ({ v: 1, heading, lead: 0, round: 0, speed: 0, back: false, turning: 0, air: 0, landed: 9, impact: 0, age: 0, hand: null, riding: 0 });

/** Gaits by speed, m/s, slow to fast. Between two of them both are mixed, and so is the length of a round. */
export const GAITS = [
  { clip: 'walk_easy', speed: 1.25 },
  { clip: 'run_f', speed: 3.4 },
  { clip: 'sprint', speed: 8.5 },
] as const;

/** How the gaits share a speed: index of the slower one, and how much of the next. */
export function gaitAt(speed: number): { i: number; t: number } {
  let i = 0;
  while (i < GAITS.length - 2 && speed > GAITS[i + 1]!.speed) i++;
  const t = (speed - GAITS[i]!.speed) / (GAITS[i + 1]!.speed - GAITS[i]!.speed);
  return { i, t: Math.max(0, Math.min(1, t)) };
}

/** Meters covered in one round at a speed, for legs this long. */
export function strideAt(motions: Motions, speed: number, leg: number): number {
  const { i, t } = gaitAt(speed);
  const [a, b] = [motions.clip(GAITS[i]!.clip).stride[2], motions.clip(GAITS[i + 1]!.clip).stride[2]];
  return (a + (b - a) * t) * leg;
}

/** A place a hand could go to, if the body is near enough. */
export interface Reachable {
  use: HandUse;
  x: number;
  y: number;
  z: number;
  /** Which hand, or the one on that side. */
  side?: 'l' | 'r';
  /** Stay out this long, s. */
  hold: number;
}

const ease = (dt: number, time: number) => 1 - Math.exp(-dt / time);
/** Standing, the feet stay where they are until the view has turned this far. */
const LAG = 0.95;
const ARM_OUT = 0.22;
const ARM_BACK = 0.34;

export function stepBody(b: BodyState, p: PlayerState, dt: number, stride: (speed: number) => number, near: Reachable | null): void {
  b.age += dt;
  const speed = Math.hypot(p.vx, p.vz);
  const riding = p.mode === 'ride';
  b.riding = Math.max(0, Math.min(1, b.riding + (riding ? dt / 0.34 : -dt / 0.42)));
  b.speed += ((riding ? 0 : speed) - b.speed) * ease(dt, 0.07);

  const off = wrapAngle(p.yaw - b.heading);
  if (riding) {
    b.heading = p.yaw;
    b.lead = 0;
    b.turning = 0;
  } else if (speed > 0.3) {
    const go = wrapAngle(Math.atan2(p.vx, -p.vz) - p.yaw);
    // Straight sideways counts as forward until it clearly goes back, and the other way round: no flicker in between.
    if (Math.abs(go) > (b.back ? 1.7 : 2.0)) b.back = true;
    else if (Math.abs(go) < (b.back ? 1.4 : 1.7)) b.back = false;
    const lead = b.back ? wrapAngle(go + Math.PI) : go;
    b.lead += (Math.max(-1.4, Math.min(1.4, lead)) - b.lead) * ease(dt, 0.1);
    b.heading = wrapAngle(b.heading + off * ease(dt, 0.06));
    b.turning *= 1 - ease(dt, 0.1);
  } else {
    b.lead *= 1 - ease(dt, 0.15);
    if (Math.abs(off) > LAG || (b.turning > 0.2 && Math.abs(off) > 0.06)) {
      b.turning += (1 - b.turning) * ease(dt, 0.08);
      const by = Math.sign(off) * Math.min(Math.abs(off), Math.max(2.4, Math.abs(off) * 5) * dt);
      b.heading = wrapAngle(b.heading + by);
      b.round += Math.abs(by) / 2.2;
    } else b.turning *= 1 - ease(dt, 0.12);
  }
  if (p.grounded && !riding) b.round += ((b.back ? -1 : 1) * speed * dt) / Math.max(0.3, stride(b.speed));

  if (!p.grounded && !riding && p.mode !== 'fly') {
    b.air += dt;
    b.impact = Math.max(0, -p.vy);
  } else {
    if (b.air > 0.1) b.landed = 0;
    b.air = 0;
    b.landed = Math.min(9, b.landed + dt);
  }

  // Hands: start for what is near, let go when the time is over or it is behind.
  const h = b.hand;
  if (h) {
    h.left -= dt;
    const [sin, cos] = [Math.sin(b.heading), Math.cos(b.heading)];
    const ahead = (h.x - p.x) * sin - (h.z - p.z) * cos;
    const wanted = h.left > 0 && !riding && (h.use === 'lamp' || (ahead > 0.12 && Math.hypot(h.x - p.x, h.z - p.z) < 1.4));
    if (!wanted) h.left = Math.min(h.left, 0);
    h.amount = Math.max(0, Math.min(1, h.amount + (wanted ? dt / ARM_OUT : -dt / ARM_BACK)));
    if (h.amount <= 0 && !wanted) b.hand = null;
  }
  if (near && !riding && (!b.hand || (b.hand.use === 'door' && near.use === 'lamp'))) {
    const right = (near.x - p.x) * Math.cos(b.heading) + (near.z - p.z) * Math.sin(b.heading);
    b.hand = { use: near.use, side: near.side ?? (right >= -0.05 ? 'r' : 'l'), x: near.x, y: near.y, z: near.z, amount: 0, left: near.hold };
  }
}
