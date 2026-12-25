/**
 * Poses and the motions they come from. No three.js, no clock: `sample` at a time gives the same pose every time.
 * Files: public/data/people/clips.{json,bin}, made by tools/people/clips.ts.
 */
import { BONES, COUNT } from './bones';
import { type Arr, nlerp } from './quat';

/** How somebody stands right now: every bone relative to the one above it, and the hips away from rest in leg lengths. */
export interface Pose {
  q: Float32Array;
  hips: Float32Array;
}
export const newPose = (): Pose => {
  const q = new Float32Array(COUNT * 4);
  for (let i = 0; i < COUNT; i++) q[i * 4 + 3] = 1;
  return { q, hips: new Float32Array(3) };
};
export function copyPose(to: Pose, from: Pose): Pose {
  to.q.set(from.q);
  to.hips.set(from.hips);
  return to;
}

export interface Clip {
  name: string;
  frames: number;
  seconds: number;
  loop: boolean;
  /** Leg lengths travelled in one round, body axes (z forward). Zero for clips on the spot. */
  stride: readonly [number, number, number];
  /** Where in the round, 0 to 1, the left foot comes down. Clips that are mixed line up on it. */
  plant: number;
  /** One per frame: is the foot on the ground? */
  down: { l: string; r: string } | null;
  q: Float32Array;
  hips: Float32Array;
}

interface ClipHeader {
  at: number;
  frames: number;
  seconds: number;
  loop: boolean;
  still: number[];
  stride?: [number, number, number];
  down?: { l: string; r: string };
}
export interface ClipFile {
  fps: number;
  bones: string[];
  hips: number;
  clips: Record<string, ClipHeader>;
}

/** The first frame at which a foot touches down in a loop. */
function plantOf(down: string | undefined): number {
  if (!down) return 0;
  for (let f = 0; f < down.length; f++) if (down[f] === '1' && down[(f + down.length - 1) % down.length] === '0') return f / down.length;
  return 0;
}

export class Motions {
  private readonly clips = new Map<string, Clip>();

  constructor(
    private readonly file: ClipFile,
    private readonly bytes: ArrayBuffer,
  ) {
    if (file.bones.join() !== BONES.join()) throw new Error('clips.json was made for another skeleton: run tools/people/clips.ts');
  }

  get names(): string[] {
    return Object.keys(this.file.clips);
  }

  clip(name: string): Clip {
    const known = this.clips.get(name);
    if (known) return known;
    const h = this.file.clips[name];
    if (!h) throw new Error(`no motion called "${name}"`);
    const still = new Set(h.still);
    const words = new Int16Array(this.bytes, h.at, h.still.length * 3 + (COUNT - h.still.length) * h.frames * 3 + h.frames * 3);
    const q = new Float32Array(h.frames * COUNT * 4);
    let at = 0;
    for (let i = 0; i < COUNT; i++)
      for (let f = 0; f < h.frames; f++) {
        const o = (f * COUNT + i) * 4;
        if (f > 0 && still.has(i)) {
          q.copyWithin(o, i * 4, i * 4 + 4);
          continue;
        }
        const x = words[at++]! / 32767, y = words[at++]! / 32767, z = words[at++]! / 32767;
        q[o] = x;
        q[o + 1] = y;
        q[o + 2] = z;
        q[o + 3] = Math.sqrt(Math.max(0, 1 - x * x - y * y - z * z));
      }
    const hips = new Float32Array(h.frames * 3);
    for (let i = 0; i < hips.length; i++) hips[i] = words[at++]! / this.file.hips;
    const clip: Clip = { name, frames: h.frames, seconds: h.seconds, loop: h.loop, stride: h.stride ?? [0, 0, 0], plant: plantOf(h.down?.l), down: h.down ?? null, q, hips };
    this.clips.set(name, clip);
    return clip;
  }
}

/** The pose at `round`, 0 to 1 through the clip: loops go round, others stop at their ends. */
export function sample(out: Pose, c: Clip, round: number): Pose {
  let f: number, g: number;
  if (c.loop) {
    f = (round - Math.floor(round)) * c.frames;
    g = Math.floor(f) % c.frames;
  } else {
    f = Math.max(0, Math.min(1, round)) * (c.frames - 1);
    g = Math.min(c.frames - 1, Math.floor(f));
  }
  const n = c.loop ? (g + 1) % c.frames : Math.min(c.frames - 1, g + 1);
  const t = f - Math.floor(f);
  for (let i = 0; i < COUNT; i++) nlerp(out.q, i * 4, c.q as Arr, (g * COUNT + i) * 4, c.q as Arr, (n * COUNT + i) * 4, t);
  for (let k = 0; k < 3; k++) out.hips[k] = c.hips[g * 3 + k]! * (1 - t) + c.hips[n * 3 + k]! * t;
  return out;
}

/** `out` = a turned toward b. `mask`, one number per bone, says how much each takes part. */
export function mix(out: Pose, a: Pose, b: Pose, t: number, mask?: Float32Array): Pose {
  for (let i = 0; i < COUNT; i++) nlerp(out.q, i * 4, a.q, i * 4, b.q, i * 4, mask ? t * mask[i]! : t);
  const h = mask ? t * mask[0]! : t;
  for (let k = 0; k < 3; k++) out.hips[k] = a.hips[k]! * (1 - h) + b.hips[k]! * h;
  return out;
}

/** Bones that take part in a mix: 1 for those whose name matches, 0 for the rest. */
export const maskOf = (names: RegExp, weight = 1): Float32Array => Float32Array.from(BONES, (n) => (names.test(n) ? weight : 0));
export const ARMS = maskOf(/^(clavicle|upperarm|lowerarm|hand|index|middle|ring|pinky|thumb)/);
export const ARM_L = maskOf(/^(clavicle|upperarm|lowerarm|hand|index|middle|ring|pinky|thumb).*_l$/);
export const ARM_R = maskOf(/^(clavicle|upperarm|lowerarm|hand|index|middle|ring|pinky|thumb).*_r$/);
export const UPPER = maskOf(/^(spine|neck|head|clavicle|upperarm|lowerarm|hand|index|middle|ring|pinky|thumb)/);
