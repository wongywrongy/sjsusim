/** Fingers and grips, for both hands, on top of any pose. */
import { B } from './bones';
import type { Pose } from './motion';
import { type Arr, axis, frame, mul, nlerp } from './quat';

const base = new Float64Array(4), bend = new Float64Array(4), want = new Float64Array(4);
/** From the frame of a hand to that of a straight finger: a quarter turn about the direction both point in. */
axis(base, 0, 1, 0, 0, Math.PI / 2);

/** Radians each joint bends, first to last, per finger: index, middle, ring, pinky. */
export type Curl = readonly (readonly [number, number, number])[];
export const RELAXED: Curl = [[0.18, 0.3, 0.2], [0.25, 0.38, 0.25], [0.3, 0.42, 0.28], [0.34, 0.45, 0.3]];
export const FLAT: Curl = [[0.02, 0.06, 0.04], [0.04, 0.08, 0.05], [0.06, 0.1, 0.06], [0.08, 0.12, 0.08]];
export const BAR: Curl = [[0.75, 1.0, 0.6], [1.05, 1.25, 0.8], [1.1, 1.3, 0.85], [1.05, 1.3, 0.85]];
export const PHONE: Curl = [[0.35, 0.7, 0.4], [0.55, 0.85, 0.5], [0.65, 0.95, 0.55], [0.7, 0.95, 0.6]];
export const CUP: Curl = [[0.55, 0.85, 0.5], [0.6, 0.9, 0.55], [0.65, 0.95, 0.55], [0.7, 1.0, 0.6]];

const NAMES = ['index', 'middle', 'ring', 'pinky'] as const;

export function curl(pose: Pose, side: 'l' | 'r', c: Curl, amount = 1): void {
  // A left palm faces the other way along the finger's third axis than a right one does.
  const sign = side === 'l' ? -1 : 1;
  NAMES.forEach((n, f) => {
    for (let k = 0; k < 3; k++) {
      const i = B[`${n}_0${k + 1}_${side}`]! * 4;
      axis(bend, 0, 0, 1, 0, sign * c[f]![k]!);
      if (k === 0) mul(want, 0, base, 0, bend, 0);
      else want.set(bend);
      nlerp(pose.q, i, pose.q, i, want, 0, amount);
    }
  });
}

/** The frame of a hand whose knuckles point along `along`, with the index finger on the side of `index` (body space). */
export function handFrame(along: readonly [number, number, number], index: readonly [number, number, number]): Arr {
  const out = [0, 0, 0, 1];
  frame(out, 0, along as unknown as number[], index as unknown as number[]);
  return out;
}
