/**
 * The one skeleton everybody shares, and what "the same pose" means for bodies of different build.
 *
 * Every bone gets a frame of its own that is read off the joints: along the limb, and toward where it bends. A motion
 * is stored as the way those frames turn, so it fits any body with these joints, short or tall, whatever pose the body
 * was modeled in. Body axes: +x the person's left, +y up, +z the way they face. Meters, feet at y = 0.
 */
import { type Arr, axis, frame } from './quat';

const FINGERS = ['index', 'middle', 'ring', 'pinky', 'thumb'] as const;
const arm = (s: 'l' | 'r') => [`clavicle_${s}`, `upperarm_${s}`, `lowerarm_${s}`, `hand_${s}`, ...FINGERS.flatMap((f) => [1, 2, 3].map((k) => `${f}_0${k}_${s}`))];
const leg = (s: 'l' | 'r') => [`thigh_${s}`, `calf_${s}`, `foot_${s}`, `ball_${s}`];

/** Parents come before their children. */
export const BONES: readonly string[] = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head', ...arm('l'), ...arm('r'), ...leg('l'), ...leg('r')];
export const COUNT = BONES.length;
export const B: Readonly<Record<string, number>> = Object.fromEntries(BONES.map((n, i) => [n, i]));

const parentName = (n: string): string | null => {
  const s = n.slice(-2);
  if (n === 'pelvis') return null;
  if (n === 'spine_01') return 'pelvis';
  if (n === 'spine_02') return 'spine_01';
  if (n === 'spine_03') return 'spine_02';
  if (n === 'neck_01' || n.startsWith('clavicle')) return 'spine_03';
  if (n === 'head') return 'neck_01';
  if (n.startsWith('upperarm')) return `clavicle${s}`;
  if (n.startsWith('lowerarm')) return `upperarm${s}`;
  if (n.startsWith('hand')) return `lowerarm${s}`;
  if (n.startsWith('thigh')) return 'pelvis';
  if (n.startsWith('calf')) return `thigh${s}`;
  if (n.startsWith('foot')) return `calf${s}`;
  if (n.startsWith('ball')) return `foot${s}`;
  const k = Number(n.slice(-3, -2));
  return k === 1 ? `hand${s}` : `${n.slice(0, -4)}0${k - 1}${s}`;
};
export const PARENT: readonly number[] = BONES.map((n) => {
  const p = parentName(n);
  return p === null ? -1 : B[p]!;
});

export type V3 = readonly [number, number, number];

/** Where the joints are before anybody moves, by bone name; `tail` only matters for the last bone of a finger. */
export type RestJoints = Readonly<Record<string, { head: V3; tail: V3 }>>;

const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = (a: V3) => Math.hypot(...a);

/** The frame of every bone at rest, four numbers each. */
export function restFrames(j: RestJoints): Float32Array {
  const out = new Float32Array(COUNT * 4);
  const at = (n: string) => j[n]!.head;
  for (let i = 0; i < COUNT; i++) {
    const n = BONES[i]!;
    const s = n.slice(-2);
    const set = (along: V3, side: V3) => frame(out as Arr, i * 4, along as unknown as number[], side as unknown as number[]);
    if (/^(upper|lower)arm/.test(n)) {
      const upper = sub(at(`lowerarm${s}`), at(`upperarm${s}`));
      const lower = sub(at(`hand${s}`), at(`lowerarm${s}`));
      let hinge = cross(upper, lower);
      // An arm that is straight at rest does not show where it bends: forward, with the palm down.
      if (len(hinge) < 0.14 * len(upper) * len(lower)) hinge = cross(upper, [0, 0, 1]);
      set(n.startsWith('upper') ? upper : lower, hinge);
    } else if (/^(thigh|calf)/.test(n)) {
      const toes = sub(at(`ball${s}`), at(`foot${s}`));
      set(n.startsWith('thigh') ? sub(at(`calf${s}`), at(n)) : sub(at(`foot${s}`), at(n)), [toes[0], 0, toes[2]]);
    } else if (/^(foot|ball)/.test(n)) {
      const toes = sub(at(`ball${s}`), at(`foot${s}`));
      axis(out as Arr, i * 4, 0, 1, 0, Math.atan2(toes[0], toes[2]));
    } else if (/^(hand|index|middle|ring|pinky|thumb)/.test(n)) {
      const palm = sub(at(`middle_01${s}`), at(`hand${s}`));
      const across = sub(at(`index_01${s}`), at(`pinky_01${s}`));
      if (n.startsWith('hand')) set(palm, across);
      else {
        const k = Number(n.slice(-3, -2));
        const next = k < 3 ? at(`${n.slice(0, -4)}0${k + 1}${s}`) : j[n]!.tail;
        set(sub(next, at(n)), n.startsWith('thumb') ? across : cross(palm, across));
      }
    } else axis(out as Arr, i * 4, 0, 1, 0, 0);
  }
  return out;
}

/** What lengths are measured in: how high the hip joints are above the ground. */
export const legOf = (j: RestJoints): number => (j.thigh_l!.head[1] + j.thigh_r!.head[1]) / 2;
