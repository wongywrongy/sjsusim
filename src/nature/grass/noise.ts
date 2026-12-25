/**
 * The lawn material's slow noise, as bytes. Pure: no three.js.
 *
 * The ground material (ground/material.ts, makeNoise) drives its colour drift, its clumps, stripes, dry,
 * clover and worn patches and the look of a lawn's edge from one small tiling noise texture. Blades have to
 * agree with it, or they would stand on bare earth and differ in colour from the lawn under them. That function is
 * private to the material, so this is the same code again: SAME SEEDS, SAME MATHS. If one changes, change
 * the other (better: export it there and delete this copy).
 */
import { hash2i, unit } from '../util/hash';

export const NOISE_SIZE = 128;

/** Four channels of tiling value noise, two octaves each, row by row. */
export function lawnNoiseData(): Uint8Array {
  const size = NOISE_SIZE;
  const data = new Uint8Array(size * size * 4);
  const lattice = (x: number, y: number, period: number, seed: number): number => {
    const xi = Math.floor(x);
    const yi = Math.floor(y);
    const fx = x - xi;
    const fy = y - yi;
    const sx = fx * fx * (3 - 2 * fx);
    const sy = fy * fy * (3 - 2 * fy);
    const at = (i: number, j: number): number => unit(hash2i(((i % period) + period) % period, ((j % period) + period) % period, seed));
    const a = at(xi, yi);
    const b = at(xi + 1, yi);
    const c = at(xi, yi + 1);
    const d = at(xi + 1, yi + 1);
    return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
  };
  for (let c = 0; c < 4; c++) {
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const v = y / size;
        const n = 0.68 * lattice(u * 16, v * 16, 16, 101 + c * 7) + 0.32 * lattice(u * 32, v * 32, 32, 211 + c * 7);
        data[(y * size + x) * 4 + c] = Math.max(0, Math.min(255, Math.round(255 * (0.5 + (n - 0.5) * 1.7))));
      }
    }
  }
  return data;
}

/**
 * One channel at texture coordinates (u, v), 0..1, as the GPU reads it: repeating, bilinear, largest mip.
 */
export function sampleNoise(data: Uint8Array, u: number, v: number, channel: number): number {
  const size = NOISE_SIZE;
  const fx = u * size - 0.5;
  const fy = v * size - 0.5;
  const x0 = Math.floor(fx);
  const y0 = Math.floor(fy);
  const tx = fx - x0;
  const ty = fy - y0;
  const xa = ((x0 % size) + size) % size;
  const ya = ((y0 % size) + size) % size;
  const xb = (xa + 1) % size;
  const yb = (ya + 1) % size;
  const a = data[(ya * size + xa) * 4 + channel]!;
  const b = data[(ya * size + xb) * 4 + channel]!;
  const c = data[(yb * size + xa) * 4 + channel]!;
  const d = data[(yb * size + xb) * 4 + channel]!;
  return ((a + (b - a) * tx) * (1 - ty) + (c + (d - c) * tx) * ty) / 255;
}
