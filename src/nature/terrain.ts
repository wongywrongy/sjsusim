/**
 * Height field sampler over public/data/terrain.json + terrain.bin.
 * Pure (no three.js), so the ground builder can run in Node and in a worker.
 */
import type { TerrainMeta, XZ } from '../../shared/types';

/**
 * Ground that keeps its exact heights when the terrain is blurred: an outline (a pool bed, a sunken entrance:
 * TerrainPatch in structures.json), or a circle with a soft edge (the lawn around a statue's podium).
 */
export interface KeepRegion {
  /** Every grid node inside keeps its height, and is left out of the blur of the ground around it. */
  ring?: XZ[];
  /** Or: nodes within `radius - feather` of (x, z) keep their height, blending out to the blurred one at `radius`. */
  x?: number;
  z?: number;
  radius?: number;
  feather?: number;
}

/** Three box passes of radius `r` nodes over a W x D grid: close to a Gaussian. Edges repeat. */
function boxBlur3(from: Float32Array, W: number, D: number, r: number): Float32Array {
  const n = 2 * r + 1;
  let src = from;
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
  return src;
}

function insideRing(x: number, z: number, ring: XZ[]): boolean {
  let c = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, zi] = ring[i]!;
    const [xj, zj] = ring[j]!;
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c;
  }
  return c;
}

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
   *
   * `keep` lists ground that must come through exactly: see KeepRegion.
   */
  smoothed(sigma: number, keep: KeepRegion[] = []): Terrain {
    const m = this.meta;
    const r = Math.round((Math.sqrt(4 * (sigma / m.cell) ** 2 + 1) - 1) / 2);
    if (r < 1 || this.isFlat) return this;
    const W = m.width;
    const D = m.depth;
    const raw = this.heights.subarray(0, W * D);

    // How much of its own height each node keeps (0: blurred, 1: as given), and which nodes are reshaped
    // ground (inside a ring) that must not drag the ground beside them up or down.
    let weight: Float32Array | null = null;
    let solid: Float32Array | null = null;
    const nodes = (minX: number, minZ: number, maxX: number, maxZ: number, visit: (i: number, x: number, z: number) => void): void => {
      const i0 = Math.max(0, Math.ceil((minX - m.minX) / m.cell));
      const i1 = Math.min(W - 1, Math.floor((maxX - m.minX) / m.cell));
      const j0 = Math.max(0, Math.ceil((minZ - m.minZ) / m.cell));
      const j1 = Math.min(D - 1, Math.floor((maxZ - m.minZ) / m.cell));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) visit(j * W + i, m.minX + i * m.cell, m.minZ + j * m.cell);
    };
    for (const k of keep) {
      if (k.ring && k.ring.length >= 3) {
        let minX = Infinity;
        let minZ = Infinity;
        let maxX = -Infinity;
        let maxZ = -Infinity;
        for (const [x, z] of k.ring) {
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (z < minZ) minZ = z;
          if (z > maxZ) maxZ = z;
        }
        const ring = k.ring;
        nodes(minX, minZ, maxX, maxZ, (i, x, z) => {
          if (!insideRing(x, z, ring)) return;
          weight ??= new Float32Array(W * D);
          solid ??= new Float32Array(W * D).fill(1);
          weight[i] = 1;
          solid[i] = 0;
        });
      } else if (k.x !== undefined && k.z !== undefined && k.radius !== undefined && k.radius > 0) {
        const { x: cx, z: cz, radius } = k;
        const feather = Math.min(radius, Math.max(1e-3, k.feather ?? radius * 0.4));
        nodes(cx - radius, cz - radius, cx + radius, cz + radius, (i, x, z) => {
          const t = Math.min(1, Math.max(0, (radius - Math.hypot(x - cx, z - cz)) / feather));
          const w = t * t * (3 - 2 * t);
          if (w <= 0) return;
          weight ??= new Float32Array(W * D);
          if (w > weight[i]!) weight[i] = w;
        });
      }
    }

    let out: Float32Array;
    if (solid) {
      // Blur of the ordinary ground alone: reshaped nodes count for nothing, and where a node has none of
      // the ordinary ground within reach it keeps its own height.
      const masked = new Float32Array(W * D);
      const mask: Float32Array = solid;
      for (let i = 0; i < masked.length; i++) masked[i] = raw[i]! * mask[i]!;
      const sum = boxBlur3(masked, W, D, r);
      const share = boxBlur3(mask, W, D, r);
      out = sum;
      for (let i = 0; i < out.length; i++) out[i] = share[i]! > 1e-3 ? sum[i]! / share[i]! : raw[i]!;
    } else out = boxBlur3(raw, W, D, r);
    if (weight) {
      const w: Float32Array = weight;
      for (let i = 0; i < out.length; i++) if (w[i]! > 0) out[i] = out[i]! + (raw[i]! - out[i]!) * w[i]!;
    }

    let minY = Infinity;
    let maxY = -Infinity;
    for (let i = 0; i < out.length; i++) {
      const y = out[i]!;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
    return new Terrain({ ...m, minY, maxY }, out);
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
