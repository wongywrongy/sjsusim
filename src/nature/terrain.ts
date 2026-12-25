/**
 * Height field sampler over public/data/terrain.json + terrain.bin.
 * Pure (no three.js), so the ground builder can run in Node and in a worker.
 */
import type { TerrainMeta } from '../../shared/types';

export class Terrain {
  readonly maxX: number;
  readonly maxZ: number;

  constructor(
    readonly meta: TerrainMeta,
    readonly heights: Float32Array,
  ) {
    if (heights.length < meta.width * meta.depth) {
      throw new Error(`terrain.bin holds ${heights.length} samples, expected ${meta.width * meta.depth}`);
    }
    this.maxX = meta.minX + (meta.width - 1) * meta.cell;
    this.maxZ = meta.minZ + (meta.depth - 1) * meta.cell;
  }

  /** A flat terrain, for tests and for the time before the lidar terrain exists. */
  static flat(minX: number, minZ: number, maxX: number, maxZ: number, y = 0, cell = 4): Terrain {
    const width = Math.max(2, Math.ceil((maxX - minX) / cell) + 1);
    const depth = Math.max(2, Math.ceil((maxZ - minZ) / cell) + 1);
    const heights = new Float32Array(width * depth).fill(y);
    return new Terrain({ minX, minZ, cell, width, depth, minY: y, maxY: y, source: 'flat' }, heights);
  }

  /** Build from an analytic function, for tests of draping and steps. */
  static fromFunction(
    minX: number,
    minZ: number,
    maxX: number,
    maxZ: number,
    cell: number,
    f: (x: number, z: number) => number,
  ): Terrain {
    const width = Math.max(2, Math.ceil((maxX - minX) / cell) + 1);
    const depth = Math.max(2, Math.ceil((maxZ - minZ) / cell) + 1);
    const heights = new Float32Array(width * depth);
    let minY = Infinity;
    let maxY = -Infinity;
    for (let iz = 0; iz < depth; iz++) {
      for (let ix = 0; ix < width; ix++) {
        const y = f(minX + ix * cell, minZ + iz * cell);
        heights[iz * width + ix] = y;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
    return new Terrain({ minX, minZ, cell, width, depth, minY, maxY, source: 'lidar' }, heights);
  }

  get isFlat(): boolean {
    return this.meta.maxY - this.meta.minY < 1e-4;
  }

  /**
   * A copy blurred to about `sigma` meters (three box passes, close to a Gaussian).
   *
   * The ground is draped over this, not over the raw lidar grid. The 1 m lidar grid holds the real
   * gutters and curbs as steps of about 10 cm smeared over a meter or two, and they lie up to a few
   * meters beside the curbs the map draws (measured across 4th Street: the map's carriageway is 11.5 m
   * wide, the lidar's gutters are 18.5 m apart). The ground builder makes its own curbs, so the lidar
   * ones would show as a second, soft step beside each crisp one, and following them would cost tens of
   * thousands of small triangles along every street. Blurred, they become a slope nobody sees; what is
   * left is the lie of the land and the crown of the streets.
   */
  smoothed(sigma: number): Terrain {
    const m = this.meta;
    const r = Math.round((Math.sqrt(4 * (sigma / m.cell) ** 2 + 1) - 1) / 2);
    if (r < 1 || this.isFlat) return this;
    const W = m.width;
    const D = m.depth;
    const n = 2 * r + 1;
    let src: Float32Array = this.heights.subarray(0, W * D);
    const tmp = new Float32Array(W * D);
    for (let pass = 0; pass < 3; pass++) {
      const out = new Float32Array(W * D);
      for (let z = 0; z < D; z++) {
        const row = z * W;
        let acc = 0;
        for (let i = -r; i <= r; i++) acc += src[row + Math.min(W - 1, Math.max(0, i))]!;
        for (let x = 0; x < W; x++) {
          tmp[row + x] = acc / n;
          acc += src[row + Math.min(W - 1, x + r + 1)]! - src[row + Math.max(0, x - r)]!;
        }
      }
      for (let x = 0; x < W; x++) {
        let acc = 0;
        for (let i = -r; i <= r; i++) acc += tmp[Math.min(D - 1, Math.max(0, i)) * W + x]!;
        for (let z = 0; z < D; z++) {
          out[z * W + x] = acc / n;
          acc += tmp[Math.min(D - 1, z + r + 1) * W + x]! - tmp[Math.max(0, z - r) * W + x]!;
        }
      }
      src = out;
    }
    let minY = Infinity;
    let maxY = -Infinity;
    for (let i = 0; i < src.length; i++) {
      const y = src[i]!;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
    return new Terrain({ ...m, minY, maxY }, src);
  }

  /** Bilinear height. Points outside the grid take the height of the nearest edge. */
  heightAt(x: number, z: number): number {
    const m = this.meta;
    let gx = (x - m.minX) / m.cell;
    let gz = (z - m.minZ) / m.cell;
    if (gx < 0) gx = 0;
    else if (gx > m.width - 1) gx = m.width - 1;
    if (gz < 0) gz = 0;
    else if (gz > m.depth - 1) gz = m.depth - 1;
    let ix = Math.floor(gx);
    let iz = Math.floor(gz);
    if (ix > m.width - 2) ix = m.width - 2;
    if (iz > m.depth - 2) iz = m.depth - 2;
    const fx = gx - ix;
    const fz = gz - iz;
    const h = this.heights;
    const i = iz * m.width + ix;
    const a = h[i]!;
    const b = h[i + 1]!;
    const c = h[i + m.width]!;
    const d = h[i + m.width + 1]!;
    return a + (b - a) * fx + (c - a) * fz + (a - b - c + d) * fx * fz;
  }

  /** Unit surface normal from central differences over one cell. Writes into `out`. */
  normalAt(x: number, z: number, out: [number, number, number]): [number, number, number] {
    const e = this.meta.cell;
    const dx = (this.heightAt(x + e, z) - this.heightAt(x - e, z)) / (2 * e);
    const dz = (this.heightAt(x, z + e) - this.heightAt(x, z - e)) / (2 * e);
    const inv = 1 / Math.sqrt(dx * dx + 1 + dz * dz);
    out[0] = -dx * inv;
    out[1] = inv;
    out[2] = -dz * inv;
    return out;
  }
}

/** Decode terrain.bin (Float32 little-endian) regardless of host byte order. */
export function decodeTerrainBin(buffer: ArrayBuffer, meta: TerrainMeta): Float32Array {
  const n = meta.width * meta.depth;
  const littleEndianHost = new Uint8Array(new Uint16Array([1]).buffer)[0] === 1;
  if (littleEndianHost && buffer.byteLength >= n * 4) return new Float32Array(buffer, 0, n);
  const view = new DataView(buffer);
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) out[i] = view.getFloat32(i * 4, true);
  return out;
}
