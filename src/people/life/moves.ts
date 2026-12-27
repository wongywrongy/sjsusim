/**
 * What a body does, put together from recorded clips and a few key points (public/data/people/moves.json), and fitted to
 * each build: hands that reach the tray, a seat under who sits, feet on the floor. No three.js.
 * Body space as in rig.ts: +x their left, +y up, +z ahead. On a seat the origin is the middle of the seat, on the floor.
 */
import { type Curl, BAR, CUP, PHONE, RELAXED, curl, handFrame } from '../hands';
import { type Motions, type Pose, UPPER, mix, newPose, sample } from '../motion';
import { B } from '../bones';
import type { Arr } from '../quat';
import { axis, rotate } from '../quat';
import type { Rig } from '../rig';

type HandKey = [when: number, left: number, up: number, ahead: number] | [when: number, at: 'mouth' | 'brow'];
export interface Move {
  clip: string;
  /** Another clip for everything above the hips. */
  upper?: string;
  seconds?: number;
  walk?: boolean;
  /** Played from its start whenever somebody begins it, and only once. */
  once?: boolean;
  seat?: boolean;
  social?: boolean;
  /** Feet on pedals: [metres up, metres ahead], instead of on the floor under a chair. */
  pedals?: [number, number];
  /** Weight from foot to foot: [when, metres to the left]. */
  hips?: [number, number][];
  lean?: [number, number][];
  /** Leaning out to a side: [when, degrees to the left]. */
  side?: [number, number][];
  head?: [number, number, number][];
  l?: HandKey[];
  r?: HandKey[];
  /** front: the hand points up, palm ahead. */
  palm?: 'down' | 'up' | 'in' | 'front';
  curl?: 'cup' | 'phone';
  /** Table height hands may not go under. */
  reach?: number;
  holds?: string;
  /** Held in front with the left hand, or with both: at a point of the body, tipped back by degrees. */
  with?: { thing: string; at: [number, number, number]; tilt?: number };
  /** Feet wide apart: metres from the middle to each. */
  stance?: number;
  /** On one knee, the right one. */
  kneel?: boolean;
  /** Eyes shut. */
  shut?: boolean;
  /** Does not look at whom they are with. */
  away?: boolean;
}
export interface Thing {
  /** Looks like this one of things.ts, if not like its own name. */
  shape?: string;
  walk?: string;
  stand?: string;
  /** Where it is while carried: a point of the body, or the right hand. */
  carry: [number, number, number] | 'hand';
  table: [number, number, number];
  /** Worn on the body: on foot and on a seat. `over`: what holds it there. */
  worn?: { stand: [number, number, number]; sit: [number, number, number]; over?: string };
  /** Metres up to which it is drawn when it stands somewhere by itself, if farther than small things. */
  far?: number;
}
export interface MoveFile {
  version: number;
  moves: Record<string, Move>;
  things: Record<string, Thing>;
}

/** Hip joints over a chair's seat, and where the feet are. */
const SIT = 0.45 + 0.085;
const FEET = 0.36;
const DEG = Math.PI / 180;

const soft = (t: number) => t * t * (3 - 2 * t);
/** Keys around the loop, eased. */
function key<K extends [number, ...unknown[]]>(keys: readonly K[], t: number, value: (k: K) => number): number {
  if (keys.length === 1) return value(keys[0]!);
  let i = keys.length - 1;
  while (i > 0 && keys[i]![0] > t) i--;
  const a = keys[i]!;
  if (a[0] > t) return value(a);
  const b = keys[(i + 1) % keys.length]!;
  const long = (i + 1 < keys.length ? b[0] : 1 + b[0]) - a[0];
  return value(a) + (value(b) - value(a)) * soft(Math.min(1, (t - a[0]) / Math.max(1e-6, long)));
}

const under = newPose();
const q = new Float64Array(4), q2 = new Float64Array(4), v = new Float64Array(3);
const CURL: Record<string, Curl> = { cup: CUP, phone: PHONE };

/** How long a round of a move takes, and in how many pictures it is kept. */
export function lengthOf(motions: Motions, m: Move): { seconds: number; frames: number } {
  const c = motions.clip(m.clip);
  if (m.walk) return { seconds: c.seconds, frames: c.frames };
  const seconds = m.seconds ?? c.seconds;
  return { seconds, frames: Math.max(8, Math.round(seconds * 5)) };
}

/** The body at a moment of a move, 0 to 1. Leaves the rig solved. */
export function strike(motions: Motions, rig: Rig, m: Move, t: number, out: Pose): void {
  const long = lengthOf(motions, m).seconds;
  // Clips go round a whole number of times, so that the move closes.
  const turn = (name: string) => {
    const c = motions.clip(name);
    return m.walk ? t + c.plant : t * Math.max(1, Math.round(long / c.seconds));
  };
  sample(out, motions.clip(m.clip), turn(m.clip));
  if (m.upper) mix(out, out, sample(under, motions.clip(m.upper), turn(m.upper)), 1, UPPER);
  const scale = m.seat ? 1 : rig.leg / 0.9;
  if (m.seat) {
    const hip = B.thigh_l! * 3;
    rig.solve(out);
    out.hips[1]! += (SIT - rig.p[hip + 1]!) / rig.leg;
    out.hips[2]! += (-0.05 - rig.p[hip + 2]!) / rig.leg;
  }
  rig.solve(out);
  // Who stands keeps the feet where they were at the start, under the hips: weight shifts, soles do not.
  let feet: [number, number, number][] | null = null;
  if (m.seat) feet = [[0, 0, 0], [0, 0, 0]];
  else if (!m.walk) {
    sample(under, motions.clip(m.clip), 0);
    rig.solve(under);
    const [mid, , deep] = rig.at('pelvis');
    const both = (rig.at('foot_l')[2] + rig.at('foot_r')[2]) / 2;
    feet = (['l', 'r'] as const).map((s, i) => {
      const [x, y, z] = rig.at(`foot_${s}`);
      const wide = Math.max(-0.11, Math.min(0.11, x - mid)) * scale;
      if (m.stance) return [mid + (i ? -m.stance : m.stance), y, deep - 0.02];
      return [mid + (i ? Math.min(-0.075, wide) : Math.max(0.075, wide)), y, deep - 0.02 + (z - both) * 0.4];
    });
    rig.solve(out);
  }
  if (m.kneel) {
    const hip = B.thigh_l! * 3;
    out.hips[1]! += (0.51 * scale - rig.p[hip + 1]!) / rig.leg;
    feet = [[0.1, rig.rest[B.foot_l! * 3 + 1]!, 0.4 * scale], [-0.1, 0.11, -0.4 * scale]];
  }
  if (m.hips) out.hips[0]! += key(m.hips, t, (k) => k[1]) / rig.leg;
  if (feet && !m.seat && !m.kneel) {
    // Up until the leg that carries is nearly straight; the other one bends.
    rig.solve(out);
    let up = Infinity;
    feet.forEach((f, i) => {
      const s = i ? 'r' : 'l';
      const [a, k, e] = [rig.at(`thigh_${s}`), rig.at(`calf_${s}`), rig.at(`foot_${s}`)];
      const long = (Math.hypot(a[0] - k[0], a[1] - k[1], a[2] - k[2]) + Math.hypot(e[0] - k[0], e[1] - k[1], e[2] - k[2])) * 0.994;
      up = Math.min(up, f[1] + Math.sqrt(Math.max(0, long * long - (a[0] - f[0]) ** 2 - (a[2] - f[2]) ** 2)) - a[1]);
    });
    out.hips[1]! += up / rig.leg;
    rig.solve(out);
  }
  if (m.side) {
    const a = key(m.side, t, (k) => k[1]) * DEG;
    for (const [bone, part] of [['spine_01', 0.45], ['spine_02', 0.35], ['spine_03', 0.2]] as const) {
      axis(q, 0, 0, 0, 1, -a * part);
      rig.solve(out).turn(out, bone, q);
    }
  }
  if (m.lean) {
    // A back bends over its whole length.
    const a = key(m.lean, t, (k) => k[1]) * DEG;
    for (const [bone, part] of [['spine_01', 0.42], ['spine_02', 0.33], ['spine_03', 0.25]] as const) {
      axis(q, 0, 1, 0, 0, a * part);
      rig.solve(out).turn(out, bone, q);
    }
  }
  if (m.head) {
    const down = key(m.head, t, (k) => k[1]) * DEG, left = key(m.head, t, (k) => k[2]) * DEG;
    for (const [bone, part] of [['neck_01', 0.4], ['head', 0.6]] as const) {
      axis(q, 0, 1, 0, 0, down * part);
      rig.solve(out).turn(out, bone, q);
      axis(q2, 0, 0, 1, 0, left * part);
      rig.solve(out).turn(out, bone, q2);
    }
  }
  rig.solve(out);
  if (feet)
    feet.forEach((f, i) => {
      const s = i ? 'r' : 'l', side = i ? -1 : 1;
      const [up, ahead] = m.pedals ?? [0, FEET];
      if (m.seat) rig.reach(out, `foot_${s}`, side * 0.12, rig.rest[B[`foot_${s}`]! * 3 + 1]! + up, ahead + side * 0.03, 1, [side * 0.15, 1, 0.6]);
      else rig.reach(out, `foot_${s}`, f[0], f[1], f[2], 1, m.kneel ? (i ? [0, -0.6, 1] : [0, 0.8, 1]) : undefined);
    });
  rig.solve(out);
  if (feet) for (const s of ['l', 'r'] as const) if (m.seat) rig.aim(out, `foot_${s}`, [0, s === 'l' ? 0.09 : -0.09, 0, 0.996]);
  rig.solve(out);
  // Where a hand holds food to the mouth: the wrist, a little below and ahead.
  rotate(v, 0, rig.c, B.head! * 4, 0, 0, 1);
  const head = rig.at('head');
  for (const s of ['l', 'r'] as const) {
    const keys = m[s];
    if (!keys) continue;
    const side = s === 'l' ? 1 : -1;
    const at = [0, 1, 2].map((n) => key(keys, t, (k) => {
      if (k[1] === 'brow') return n === 0 ? head[0] + side * 0.14 + v[0]! * 0.1 : n === 1 ? head[1] + 0.125 + v[1]! * 0.1 : head[2] + v[2]! * 0.13;
      if (k[1] !== 'mouth') return (k[n + 1] as number) * scale;
      return n === 0 ? head[0] + side * 0.07 + v[0]! * 0.14 : n === 1 ? head[1] - 0.05 + v[1]! * 0.14 : head[2] + v[2]! * 0.17;
    })) as [number, number, number];
    const brow = keys.some((k) => k[1] === 'brow');
    rig.reach(out, `hand_${s}`, at[0], at[1], at[2], 1, brow ? [side, 0.1, 0.1] : [side * 0.75, -0.7, -0.35]);
    rig.solve(out);
    const palm = m.palm ?? 'down';
    // Fingers ahead and a little inward; the thumb's side says which way the palm looks.
    const index: [number, number, number] = brow ? [0, 0.2, -1] : palm === 'front' || palm === 'down' ? [-side, 0, 0] : palm === 'up' ? [side, 0, 0.1] : [0, 1, 0.1];
    const ahead: [number, number, number] = brow ? [-side, 0.12, 0.25] : palm === 'front' ? [-side * 0.05, 1, 0.08] : m.seat ? [-side * 0.45, at[1] > 0.86 ? 0.35 : -0.08, 0.9] : [-side * 0.12, palm === 'in' && m.walk && s === 'l' ? -0.5 : 0.02, 1];
    rig.aim(out, `hand_${s}`, handFrame(ahead, index) as Arr);
    curl(out, s, m.curl ? CURL[m.curl]! : m.holds && s === 'r' ? BAR : RELAXED);
    rig.solve(out);
  }
}
