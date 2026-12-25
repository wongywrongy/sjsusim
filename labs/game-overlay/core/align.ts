/**
 * How well does a drawing sit on the real campus from here? Pure math, shared by the game, the bots and the scans.
 *
 * Every drawn point knows its place on the glass and its place in the world. From any standing point the difference
 * splits into two parts that a player feels very differently:
 *
 *   aim    the whole drawing is off by one angle: turn your head
 *   shape  what is left once the head is turned as well as it can be: walk
 *
 * The lock is on these angles, never on the distance to the hidden spot, so what the game rewards is exactly what the
 * player sees.
 */
import { DEG, EYE_HEIGHT, type Eye, type Pose, basis, clamp } from './pose';
import type { Stroke } from './trace';

export interface Drawing {
  pose: Pose;
  eye: Eye;
  strokes: Stroke[];
  /** a, b, x, y, z per sample: drawn place on the glass, real place in the world. */
  samples: Float32Array;
  count: number;
  /** Shape error (radians) that still counts as "it fits". */
  tolerance: number;
}

export interface Reading {
  /** How far to turn right and up for the drawing to sit on the real thing, radians. */
  turnRight: number;
  turnUp: number;
  /** Size of that turn. */
  aim: number;
  /** Shape error after the turn, RMS, radians. */
  shape: number;
}

const FAR_OFF = 70 * DEG;

export function makeDrawing(pose: Pose, eye: Eye, strokes: Stroke[], samples = 180): Drawing {
  const total = strokes.reduce((n, s) => n + s.length, 0);
  const step = total / samples;
  const out: number[] = [];
  let next = step / 2;
  let walked = 0;
  for (const s of strokes) {
    for (let k = 0; k + 1 < s.uv.length / 2; k++) {
      const a0 = s.uv[k * 2]!;
      const b0 = s.uv[k * 2 + 1]!;
      const a1 = s.uv[k * 2 + 2]!;
      const b1 = s.uv[k * 2 + 3]!;
      const len = Math.hypot(a1 - a0, b1 - b0);
      while (len > 0 && next <= walked + len) {
        const t = (next - walked) / len;
        // Along a straight edge the inverse depth is linear on the glass, not the depth: weight the ends accordingly.
        const p = pointOn(s, k, t, eye, pose);
        out.push(a0 + (a1 - a0) * t, b0 + (b1 - b0) * t, p[0], p[1], p[2]);
        next += step;
      }
      walked += len;
    }
  }
  const d: Drawing = { pose, eye, strokes, samples: new Float32Array(out), count: out.length / 5, tolerance: DEG };
  d.tolerance = clamp(ring(d, 1.2), 0.4 * DEG, 1.25 * DEG);
  return d;
}

/** World point at plate fraction t between stroke points k and k + 1. */
export function pointOn(s: Stroke, k: number, t: number, eye: Eye, pose: Pose): [number, number, number] {
  const { f } = basis(pose.yaw, pose.pitch);
  const i = k * 3;
  const d0 = (s.p[i]! - eye.x) * f[0] + (s.p[i + 1]! - eye.y) * f[1] + (s.p[i + 2]! - eye.z) * f[2];
  const d1 = (s.p[i + 3]! - eye.x) * f[0] + (s.p[i + 4]! - eye.y) * f[1] + (s.p[i + 5]! - eye.z) * f[2];
  const w = t / d1 / ((1 - t) / d0 + t / d1);
  return [s.p[i]! + (s.p[i + 3]! - s.p[i]!) * w, s.p[i + 1]! + (s.p[i + 4]! - s.p[i + 1]!) * w, s.p[i + 2]! + (s.p[i + 5]! - s.p[i + 2]!) * w];
}

/** Mean shape error on a circle of this radius around the hidden spot. */
export function ring(d: Drawing, radius: number): number {
  let sum = 0;
  for (let k = 0; k < 8; k++) {
    const a = (k / 8) * 2 * Math.PI;
    sum += bestAim(d, { x: d.eye.x + radius * Math.cos(a), y: d.eye.y, z: d.eye.z + radius * Math.sin(a) }).shape;
  }
  return sum / 8;
}

const tmp = basis(0, 0);

/** What the drawing looks like against the world from this eye with this view direction. */
export function read(d: Drawing, eye: Eye, yaw: number, pitch: number, out: Reading = { turnRight: 0, turnUp: 0, aim: 0, shape: 0 }): Reading {
  const { r, u, f } = basis(yaw, pitch, tmp);
  const s = d.samples;
  let sa = 0;
  let sb = 0;
  let saa = 0;
  let sw = 0;
  for (let i = 0; i < d.count; i++) {
    const o = i * 5;
    const a = s[o]!;
    const b = s[o + 1]!;
    const x = s[o + 2]! - eye.x;
    const y = s[o + 3]! - eye.y;
    const z = s[o + 4]! - eye.z;
    const fwd = x * f[0] + y * f[1] + z * f[2];
    const right = x * r[0] + y * r[1] + z * r[2];
    const up = x * u[0] + y * u[1] + z * u[2];
    let da: number;
    let db: number;
    if (fwd > 0.17 * Math.hypot(right, up)) {
      da = Math.atan(right / fwd) - Math.atan(a);
      db = Math.atan(up / fwd) - Math.atan(b);
    } else {
      da = right >= 0 ? FAR_OFF : -FAR_OFF;
      db = 0;
    }
    sa += da;
    sb += db;
    saa += da * da + db * db;
    sw++;
  }
  sa /= sw;
  sb /= sw;
  out.turnRight = sa;
  out.turnUp = sb;
  out.aim = Math.hypot(sa, sb);
  out.shape = Math.sqrt(Math.max(0, saa / sw - sa * sa - sb * sb));
  return out;
}

export interface Aim {
  yaw: number;
  pitch: number;
  shape: number;
}

/** The best view direction from this eye, and the shape error that remains. */
export function bestAim(d: Drawing, eye: Eye, rounds = 5): Aim {
  // Start by looking at the middle of what is drawn.
  let x = 0;
  let z = 0;
  const s = d.samples;
  for (let i = 0; i < d.count; i++) {
    const dx = s[i * 5 + 2]! - eye.x;
    const dz = s[i * 5 + 4]! - eye.z;
    const l = Math.hypot(dx, dz) || 1;
    x += dx / l;
    z += dz / l;
  }
  let yaw = Math.atan2(x, -z);
  let pitch = d.pose.pitch;
  let r: Reading | undefined;
  for (let k = 0; k < rounds; k++) {
    r = read(d, eye, yaw, pitch, r);
    yaw += r.turnRight;
    pitch = clamp(pitch + r.turnUp, -0.7, 0.9);
  }
  r = read(d, eye, yaw, pitch, r);
  return { yaw, pitch, shape: r.shape };
}

/** 0 cold, 1 on the spot. Even steps for every halving of the error, so progress always feels like progress. */
export function warmth(shape: number, tolerance: number): number {
  const cold = 14 * DEG;
  return clamp(Math.log(cold / Math.max(shape, 1e-6)) / Math.log(cold / tolerance), 0, 1);
}

/** Angle within which the head counts as turned right. */
export const AIM_TOLERANCE = 2.1 * DEG;

/**
 * Decides when a drawing has found its place. Good enough while walking through, or nearly good enough while standing
 * still. Never a pixel hunt: the game closes the last bit itself.
 */
export class Latch {
  /** 0..1 how close to closing, for the picture and the sound. */
  charge = 0;
  private fine = 0;
  private wide = 0;

  update(dt: number, r: Reading, tolerance: number, speed: number, turning = 0): boolean {
    const fine = r.shape <= tolerance && r.aim <= AIM_TOLERANCE && turning < 60 * DEG;
    const wide = r.shape <= tolerance * 2 && r.aim <= AIM_TOLERANCE * 1.5 && speed < 0.4 && turning < 15 * DEG;
    this.fine = fine ? this.fine + dt : Math.max(0, this.fine - 2 * dt);
    this.wide = wide ? this.wide + dt : Math.max(0, this.wide - 2 * dt);
    this.charge = clamp(Math.max(this.fine / 0.25, this.wide / 0.8), 0, 1);
    return this.charge >= 1;
  }

  reset(): void {
    this.charge = this.fine = this.wide = 0;
  }
}

export const eyeAt = (x: number, z: number, groundAt: (x: number, z: number) => number): Eye => ({ x, y: groundAt(x, z) + EYE_HEIGHT, z });
