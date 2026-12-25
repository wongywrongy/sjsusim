/**
 * Terrain heights and `groundAt`. Pure TypeScript.
 *
 * Layout (shared/types.ts TerrainMeta): sample (ix, iz) sits at world x = minX + ix * cell, z = minZ + iz * cell,
 * stored at index iz * width + ix. Heights between samples are bilinear. Outside the grid the edge value continues.
 */
import type { TerrainMeta } from '../../shared/types';

export class Heightfield {
  readonly meta: TerrainMeta;
  readonly heights: Float32Array;
  readonly maxX: number;
  readonly maxZ: number;

  constructor(meta: TerrainMeta, heights: Float32Array) {
    if (!(meta.width >= 2 && meta.depth >= 2 && meta.cell > 0)) throw new Error('terrain: width and depth must be at least 2 and cell positive');
    if (heights.length !== meta.width * meta.depth) {
      throw new Error(`terrain: ${heights.length} heights, expected width * depth = ${meta.width * meta.depth}`);
    }
    this.meta = meta;
    this.heights = heights;
    this.maxX = meta.minX + (meta.width - 1) * meta.cell;
    this.maxZ = meta.minZ + (meta.depth - 1) * meta.cell;
  }

  /** The no-data world: a flat square at Y = 0, centred on the origin. */
  static flat(size = 1400, cell = 100): Heightfield {
    return Heightfield.flatOver({ minX: -size / 2, minZ: -size / 2, maxX: size / 2, maxZ: size / 2 }, cell);
  }

  /** Flat ground at Y = 0 that covers a rectangle, wherever it lies: for data that comes without terrain. */
  static flatOver(box: { minX: number; minZ: number; maxX: number; maxZ: number }, cell = 100): Heightfield {
    const width = Math.max(2, Math.ceil((box.maxX - box.minX) / cell) + 1);
    const depth = Math.max(2, Math.ceil((box.maxZ - box.minZ) / cell) + 1);
    return new Heightfield({ minX: box.minX, minZ: box.minZ, cell, width, depth, minY: 0, maxY: 0, source: 'flat' }, new Float32Array(width * depth));
  }

  /** From the two files Geodata writes. Throws with a clear message if they don't match each other. */
  static fromFiles(meta: TerrainMeta, bin: ArrayBuffer): Heightfield {
    for (const k of ['minX', 'minZ', 'cell', 'width', 'depth'] as const) {
      if (typeof meta?.[k] !== 'number' || !Number.isFinite(meta[k])) throw new Error(`terrain.json: "${k}" is missing or not a number`);
    }
    if (bin.byteLength !== meta.width * meta.depth * 4) {
      throw new Error(`terrain.bin is ${bin.byteLength} bytes, expected width * depth * 4 = ${meta.width * meta.depth * 4}`);
    }
    // Float32 little-endian. Every platform we run on is little-endian; copy so the array owns aligned memory.
    return new Heightfield(meta, new Float32Array(bin.slice(0)));
  }

  /** Ground height at a world point. */
  heightAt = (x: number, z: number): number => {
    const { minX, minZ, cell, width, depth } = this.meta;
    let fx = (x - minX) / cell;
    let fz = (z - minZ) / cell;
    fx = fx < 0 ? 0 : fx > width - 1 ? width - 1 : fx;
    fz = fz < 0 ? 0 : fz > depth - 1 ? depth - 1 : fz;
    const ix = Math.min(Math.floor(fx), width - 2);
    const iz = Math.min(Math.floor(fz), depth - 2);
    const tx = fx - ix;
    const tz = fz - iz;
    const h = this.heights;
    const i = iz * width + ix;
    const a = h[i]!;
    const b = h[i + 1]!;
    const c = h[i + width]!;
    const d = h[i + width + 1]!;
    return (a + (b - a) * tx) * (1 - tz) + (c + (d - c) * tx) * tz;
  };

  /** Height at a grid sample, clamped to the grid. */
  sample(ix: number, iz: number): number {
    const { width, depth } = this.meta;
    const cx = ix < 0 ? 0 : ix > width - 1 ? width - 1 : ix;
    const cz = iz < 0 ? 0 : iz > depth - 1 ? depth - 1 : iz;
    return this.heights[cz * width + cx]!;
  }

  get isFlat(): boolean {
    return this.meta.source === 'flat';
  }
}
