/** Seeded randomness, so a render can be repeated exactly. Pure. */

export type Rng = () => number;

/** mulberry32: small, fast, good enough for picking takes. */
export function createRng(seed: number): Rng {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const between = (rng: Rng, lo: number, hi: number): number => lo + (hi - lo) * rng();

/** Seconds until the next event of a random process that happens `perSecond` times a second on average. */
export const waitFor = (rng: Rng, perSecond: number): number => (perSecond <= 1e-9 ? Infinity : -Math.log(1 - rng() * 0.999999) / perSecond);

/**
 * Deals takes so that the same one never comes back within the last few. `memory` is how many recent takes are off
 * limits; it shrinks by itself for short lists.
 */
export class Picker {
  private readonly recent: number[] = [];
  constructor(
    private readonly rng: Rng,
    private readonly memory = 3,
  ) {}

  /** Index 0..count-1. `weight` is optional; a weight of 0 is never picked. */
  pick(count: number, weight?: (index: number) => number): number {
    if (count <= 1) return 0;
    const off = Math.min(this.memory, count - 1);
    while (this.recent.length > off) this.recent.shift();
    let total = 0;
    for (let i = 0; i < count; i++) if (!this.recent.includes(i)) total += weight ? weight(i) : 1;
    let chosen = -1;
    if (total > 0) {
      let r = this.rng() * total;
      for (let i = 0; i < count; i++) {
        if (this.recent.includes(i)) continue;
        const w = weight ? weight(i) : 1;
        if (w <= 0) continue;
        chosen = i;
        r -= w;
        if (r < 0) break;
      }
    }
    // Only recent takes carry any weight: take the one heard longest ago.
    if (chosen < 0) chosen = this.recent.find((i) => i < count && (!weight || weight(i) > 0)) ?? 0;
    const at = this.recent.indexOf(chosen);
    if (at >= 0) this.recent.splice(at, 1);
    this.recent.push(chosen);
    return chosen;
  }
}
