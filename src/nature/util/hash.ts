/**
 * Deterministic hashing and random numbers for the nature track.
 * Seeds come from quantized world positions, never from array indices, because the
 * data files are regenerated and their order may change.
 */

/** 32-bit integer mix (lowbias32). */
export function mix32(n: number): number {
  let x = n | 0;
  x ^= x >>> 16;
  x = Math.imul(x, 0x7feb352d);
  x ^= x >>> 15;
  x = Math.imul(x, 0x846ca68b);
  x ^= x >>> 16;
  return x >>> 0;
}

/** Hash of two integers to an unsigned 32-bit integer. */
export function hash2i(a: number, b: number, seed = 0): number {
  return mix32(mix32((a | 0) ^ Math.imul(seed | 0, 0x9e3779b1)) ^ Math.imul(b | 0, 0x85ebca6b));
}

/** Seed for something standing at a world position; stable to 5 cm. */
export function seedAt(x: number, z: number, salt = 0): number {
  return hash2i(Math.round(x * 20), Math.round(z * 20), salt);
}

/** Unsigned 32-bit integer to a float in [0, 1). */
export function unit(h: number): number {
  return (h >>> 0) / 4294967296;
}

/** Small fast seeded generator (mulberry32). Returns floats in [0, 1). */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Smooth value noise in 2D, range [0, 1]. Used for slow spatial variation (species drift, tint). */
export function valueNoise2(x: number, z: number, seed = 0): number {
  const xi = Math.floor(x);
  const zi = Math.floor(z);
  const fx = x - xi;
  const fz = z - zi;
  const sx = fx * fx * (3 - 2 * fx);
  const sz = fz * fz * (3 - 2 * fz);
  const a = unit(hash2i(xi, zi, seed));
  const b = unit(hash2i(xi + 1, zi, seed));
  const c = unit(hash2i(xi, zi + 1, seed));
  const d = unit(hash2i(xi + 1, zi + 1, seed));
  return a + (b - a) * sx + (c - a) * sz + (a - b - c + d) * sx * sz;
}
