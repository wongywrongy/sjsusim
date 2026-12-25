/**
 * The one height function of the backdrop. Streets, buildings, trees and the ground mesh all stand on `Surface.at`,
 * which reads the triangles that are drawn, so nothing floats or sinks.
 *
 * The campus terrain grid is somebody else's ground. This surface starts exactly at its edge (`open`), with a narrow
 * collar of fine triangles that follows the last row of terrain heights, and eases over to the shipped elevation
 * within BLEND meters. Things that stand inside the grid, like the first houses past the map data, use `groundAt`.
 */
import type { BackdropMeta, Rect } from './data';

const BLEND = 260;
/** Width of the strip between the fine edge and the coarse grid, meters. */
const COLLAR = 14;

const smooth = (t: number): number => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
const clamp = (v: number, lo: number, hi: number): number => (v < lo ? lo : v > hi ? hi : v);

/** Real elevation (local Y) from the shipped 40 m grid. */
export class HeightGrid {
  constructor(
    private readonly g: BackdropMeta['heightGrid'],
    private readonly dm: Int16Array,
  ) {}

  at(x: number, z: number): number {
    const { x0, z0, cell, n } = this.g;
    const fx = clamp((x - x0) / cell, 0, n - 1.001);
    const fz = clamp((z - z0) / cell, 0, n - 1.001);
    const ix = Math.floor(fx);
    const iz = Math.floor(fz);
    const tx = fx - ix;
    const tz = fz - iz;
    const h = this.dm;
    const i = iz * n + ix;
    return ((h[i]! * (1 - tx) + h[i + 1]! * tx) * (1 - tz) + (h[i + n]! * (1 - tx) + h[i + n + 1]! * tx) * tz) / 10;
  }
}

export interface SurfaceOptions {
  /** The ground another track draws: the campus terrain grid. Left open. */
  open: Rect;
  city: Rect;
  /** Lines the mesh must have, so the stretched colour map stays exact. */
  breaksX: number[];
  breaksZ: number[];
  /** Grid step next to the open rectangle, in meters. Coarser further out. */
  step: number;
  groundAt(x: number, z: number): number;
}

/** Grid lines: even across the open rectangle, growing toward the city limits. */
function gridLines(c0: number, c1: number, r0: number, r1: number, breaks: number[], step: number): number[] {
  const need = [c0, c1, r0, r1, ...breaks.filter((b) => b < r0 || b > r1)];
  const out = new Set<number>(need);
  const n = Math.max(1, Math.round((r1 - r0) / (step * 1.4)));
  for (let k = 1; k < n; k++) out.add(r0 + ((r1 - r0) * k) / n);
  for (const [edge, end, dir] of [[r0, c0, -1], [r1, c1, 1]] as const) {
    let at = edge;
    let s = step;
    while ((end - at) * dir > s * 1.5) {
      at += dir * s;
      out.add(at);
      s = Math.min(s * 1.28, 260);
    }
  }
  // Drop lines that crowd a required one.
  return [...out].sort((a, b) => a - b).filter((v) => need.includes(v) || !need.some((q) => Math.abs(q - v) < step * 0.4));
}

export class Surface {
  readonly xs: number[];
  readonly zs: number[];
  /** Height per grid vertex, [iz * xs.length + ix]. */
  readonly y: Float32Array;
  readonly open: Rect;
  /** Where the coarse grid starts: `open` plus the collar. Its sides are grid lines. */
  readonly rim: Rect;
  private readonly groundAt: (x: number, z: number) => number;

  constructor(grid: HeightGrid, o: SurfaceOptions) {
    const { open, city } = o;
    this.open = open;
    this.rim = { minX: open.minX - COLLAR, minZ: open.minZ - COLLAR, maxX: open.maxX + COLLAR, maxZ: open.maxZ + COLLAR };
    this.groundAt = o.groundAt;
    this.xs = gridLines(city.minX, city.maxX, this.rim.minX, this.rim.maxX, o.breaksX, o.step);
    this.zs = gridLines(city.minZ, city.maxZ, this.rim.minZ, this.rim.maxZ, o.breaksZ, o.step);
    const nx = this.xs.length;
    this.y = new Float32Array(nx * this.zs.length);
    /** How far the campus terrain is off the shipped elevation near its edge, evened out over some 30 m. */
    const offset = (x: number, z: number): number => {
      let sum = 0;
      for (let a = -1; a <= 1; a++) {
        for (let b = -1; b <= 1; b++) {
          const px = clamp(x + a * 15, open.minX, open.maxX);
          const pz = clamp(z + b * 15, open.minZ, open.maxZ);
          sum += o.groundAt(px, pz) - grid.at(px, pz);
        }
      }
      return sum / 9;
    };
    this.zs.forEach((z, iz) => {
      this.xs.forEach((x, ix) => {
        const d = Math.hypot(Math.max(open.minX - x, 0, x - open.maxX), Math.max(open.minZ - z, 0, z - open.maxZ));
        const y = d === 0 ? o.groundAt(x, z) : d >= BLEND ? grid.at(x, z) : grid.at(x, z) + offset(x, z) * (1 - smooth(d / BLEND));
        this.y[iz * nx + ix] = y;
      });
    });
  }

  /** Height of the ground that is drawn at this place, whoever draws it. */
  at(x: number, z: number): number {
    const { open, rim } = this;
    if (x <= rim.minX || x >= rim.maxX || z <= rim.minZ || z >= rim.maxZ) return this.gridAt(x, z);
    const px = clamp(x, open.minX, open.maxX);
    const pz = clamp(z, open.minZ, open.maxZ);
    const t = Math.max(Math.abs(x - px), Math.abs(z - pz)) / COLLAR;
    if (t <= 0) return this.groundAt(x, z);
    return this.groundAt(px, pz) * (1 - t) + this.gridAt(px + (x - px) / t, pz + (z - pz) / t) * t;
  }

  private gridAt(x: number, z: number): number {
    const ix = locate(this.xs, x);
    const iz = locate(this.zs, z);
    const x0 = this.xs[ix]!;
    const z0 = this.zs[iz]!;
    const tx = clamp((x - x0) / (this.xs[ix + 1]! - x0), 0, 1);
    const tz = clamp((z - z0) / (this.zs[iz + 1]! - z0), 0, 1);
    const nx = this.xs.length;
    const i = iz * nx + ix;
    const a = this.y[i]!;
    const b = this.y[i + 1]!;
    const c = this.y[i + nx]!;
    const d = this.y[i + nx + 1]!;
    // Same diagonal as the mesh: (x0, z1) to (x1, z0).
    return tx + tz <= 1 ? a + (b - a) * tx + (c - a) * tz : d + (c - d) * (1 - tx) + (b - d) * (1 - tz);
  }

  /** True for grid cells inside the rim, which the coarse mesh leaves out. */
  isOpen(ix: number, iz: number): boolean {
    const x = (this.xs[ix]! + this.xs[ix + 1]!) / 2;
    const z = (this.zs[iz]! + this.zs[iz + 1]!) / 2;
    const r = this.rim;
    return x > r.minX && x < r.maxX && z > r.minZ && z < r.maxZ;
  }
}

function locate(lines: number[], v: number): number {
  let lo = 0;
  let hi = lines.length - 2;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (lines[mid]! <= v) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}
