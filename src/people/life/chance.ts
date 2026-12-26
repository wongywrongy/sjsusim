/**
 * Chance without a die that is passed around: the same question always gets the same answer. A person's habits, plan and
 * looks are questions about their number, so anybody can be looked up at any time, in any order.
 */
export function chance(seed: number, who: number, what: number): number {
  let h = Math.imul(seed ^ 0x9e3779b9, 0x85ebca6b) ^ Math.imul(who + 0x7f4a7c15, 0xc2b2ae35) ^ Math.imul(what + 0x165667b1, 0x27d4eb2f);
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d);
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39);
  return ((h ^ (h >>> 15)) >>> 0) / 4294967296;
}

/** A number for a word, to ask questions by name. */
export function word(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

export const between = ([a, b]: readonly [number, number], t: number): number => a + (b - a) * t;

/** One of a list with weights. */
export function pickBy<T>(list: readonly T[], weight: (v: T) => number, t: number): T | null {
  let sum = 0;
  for (const v of list) sum += Math.max(0, weight(v));
  if (sum <= 0) return null;
  let k = t * sum;
  for (const v of list) if ((k -= Math.max(0, weight(v))) < 0) return v;
  return list[list.length - 1] ?? null;
}
