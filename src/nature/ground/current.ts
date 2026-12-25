/**
 * The ground that is drawn right now, for systems that must meet it exactly: grass, street
 * furniture, trees. Tiny on purpose: importing this pulls in no builder code.
 *
 *   const y = currentGround()?.heightAt(x, z) ?? ctx.groundAt(x, z);
 */
import type { GroundQuery } from './query';

let current: GroundQuery | null = null;
let waiters: ((q: GroundQuery) => void)[] = [];

/** The live ground, or null before the ground system has built it (or when that system is not running). */
export function currentGround(): GroundQuery | null {
  return current;
}

/** Resolves once a ground exists. Never rejects, and never resolves if no ground system runs: don't await it in init(). */
export function whenGround(): Promise<GroundQuery> {
  if (current) return Promise.resolve(current);
  return new Promise((resolve) => waiters.push(resolve));
}

/** Called by the ground system. */
export function setCurrentGround(q: GroundQuery | null): void {
  current = q;
  if (!q) return;
  const list = waiters;
  waiters = [];
  for (const w of list) w(q);
}
