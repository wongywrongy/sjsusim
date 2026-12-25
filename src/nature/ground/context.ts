/**
 * The ground's context map: for every half meter of the world, how far it is to planted ground and to
 * a building, and how much tree crown hangs over it. It is made with the prebuilt ground
 * (labs/nature/tools/build-ground.ts) and read as one texture, so the ground material can let dirt
 * gather along a lawn edge, darken the foot of a wall and the paving under a tree without one more
 * triangle. (A band of triangles along planted ground was tried first: 88,600 more of them.)
 *
 * One byte per pixel and plane. Pixel (i, j) has its centre at
 *   x = x0 + (i + 0.5) * step,   z = z0 + (j + 0.5) * step,
 * and a byte b means (b - zero) * unit, in the plane's own unit:
 *   planted   meters to the nearest lawn, bed, bare soil, yard or tree well; negative inside one
 *   walls     meters to the nearest building footprint; negative inside one
 *   canopy    share of the sky straight above that tree crowns take, 0 to 1
 * Distances are signed so that the zero line keeps its place when the texture is filtered: a map that
 * stopped at 0 inside would bend every edge by up to a quarter pixel.
 *
 * Pure: no three.js, no DOM, and none of the builder: the game loads this file. The bake itself is in
 * contextBake.ts.
 */

export const CONTEXT_FILE = 'context.bin';
/** Meters per pixel. 0.5 m keeps the whole campus box under 4096 pixels a side (2548 x 2140, 5.5 MB a plane). */
export const CONTEXT_STEP = 0.5;

export type ContextPlaneName = 'planted' | 'walls' | 'canopy';

export interface ContextPlane {
  name: ContextPlaneName;
  /** The byte that means 0. */
  zero: number;
  /** What one step of the byte is worth. */
  unit: number;
}

/** Planes in texture channel order: r, g, b. */
export const CONTEXT_PLANES: ContextPlane[] = [
  { name: 'planted', zero: 100, unit: 0.01 }, // -1.00 .. +1.55 m
  { name: 'walls', zero: 25, unit: 0.02 }, // -0.50 .. +4.60 m
  { name: 'canopy', zero: 0, unit: 1 / 255 },
];

/** The entry in ground.json. Optional there: a ground without it looks as it did before the map existed. */
export interface ContextIndex {
  file: string;
  /** Bytes of the file (raw deflate) and of what it inflates to. */
  bytes: number;
  raw: number;
  width: number;
  height: number;
  x0: number;
  z0: number;
  step: number;
  planes: ContextPlane[];
}

export interface ContextGrid {
  width: number;
  height: number;
  x0: number;
  z0: number;
  step: number;
}

export function contextGrid(b: { minX: number; minZ: number; maxX: number; maxZ: number }, step: number = CONTEXT_STEP): ContextGrid {
  return { width: Math.ceil((b.maxX - b.minX) / step), height: Math.ceil((b.maxZ - b.minZ) / step), x0: b.minX, z0: b.minZ, step };
}

/** Planes one after the other, each byte as the difference to its left neighbour: smooth fields deflate to little. */
export function packContext(planes: readonly Uint8Array[], g: ContextGrid): Uint8Array {
  const n = g.width * g.height;
  const out = new Uint8Array(n * planes.length);
  planes.forEach((p, k) => {
    if (p.length !== n) throw new Error(`context plane ${k} has ${p.length} bytes, expected ${n}`);
    const at = k * n;
    for (let j = 0; j < g.height; j++) {
      let prev = 0;
      for (let i = 0; i < g.width; i++) {
        const v = p[j * g.width + i]!;
        out[at + j * g.width + i] = (v - prev) & 255;
        prev = v;
      }
    }
  });
  return out;
}

export function unpackContext(raw: Uint8Array, index: Pick<ContextIndex, 'width' | 'height' | 'planes'>): Uint8Array[] {
  const n = index.width * index.height;
  if (raw.length !== n * index.planes.length) throw new Error(`context map holds ${raw.length} bytes, expected ${n * index.planes.length}`);
  return index.planes.map((_, k) => {
    const out = new Uint8Array(n);
    const at = k * n;
    for (let j = 0; j < index.height; j++) {
      let prev = 0;
      for (let i = 0; i < index.width; i++) {
        prev = (prev + raw[at + j * index.width + i]!) & 255;
        out[j * index.width + i] = prev;
      }
    }
    return out;
  });
}

/** Texture pixels, RGBA: the first three planes in r, g, b. Row 0 is the north edge (smallest z). */
export function contextPixels(planes: readonly Uint8Array[], index: Pick<ContextIndex, 'width' | 'height'>): Uint8Array {
  const n = index.width * index.height;
  const out = new Uint8Array(n * 4).fill(255);
  for (let k = 0; k < Math.min(3, planes.length); k++) {
    const p = planes[k]!;
    for (let i = 0; i < n; i++) out[i * 4 + k] = p[i]!;
  }
  return out;
}

/** The value of a plane at a world position, filtered like the texture does it. For tests and probes. */
export function sampleContext(plane: Uint8Array, meta: ContextPlane, g: ContextGrid, x: number, z: number): number {
  const fx = Math.min(g.width - 1, Math.max(0, (x - g.x0) / g.step - 0.5));
  const fz = Math.min(g.height - 1, Math.max(0, (z - g.z0) / g.step - 0.5));
  const i = Math.min(g.width - 2, Math.floor(fx));
  const j = Math.min(g.height - 2, Math.floor(fz));
  const tx = fx - i;
  const tz = fz - j;
  const at = (a: number, b: number): number => plane[b * g.width + a]!;
  const v = (at(i, j) * (1 - tx) + at(i + 1, j) * tx) * (1 - tz) + (at(i, j + 1) * (1 - tx) + at(i + 1, j + 1) * tx) * tz;
  return (v - meta.zero) * meta.unit;
}
