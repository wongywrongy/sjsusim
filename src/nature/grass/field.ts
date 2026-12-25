/**
 * Where the grass blades are. Plain numbers, no three.js: runs in Node, in a worker and in the browser.
 *
 * THE LAWN IS A FIXED PATTERN IN THE WORLD. Space is cut into square cells (about 3 cm at medium quality),
 * each cell holds at most one blade, and everything about that blade (where in the cell it stands, which
 * way it leans, how tall, which green) comes from a hash of the cell's own number. So a blade never
 * changes: not when the player walks away and back, not on the next load, not on another machine.
 *
 * Cells are grouped into tiles of about 1 m. Inside a tile the cells are visited in one fixed shuffled
 * order, and a blade's place in that order is its RANK, 0 to 1. Far from the camera only the blades of low
 * rank are alive; walking closer wakes the higher ranks one by one, each growing from nothing (the shader
 * does the growing, see system.ts). That gives the three things this file is built around:
 *   - a tile needs only the first part of its list while it is far away, so far tiles are cheap to make
 *     and to keep, and a tile is extended in place as the camera comes closer;
 *   - "the blades that can be alive right now" is a prefix of each tile's list, found by a binary search;
 *   - thinning is even and never pops, because rank is spread evenly over the tile.
 *
 * A blade stands on a lawn triangle of the drawn ground (LawnSource is the ground's height query) and takes
 * its height from that triangle, so it meets the ground exactly on slopes, at curbs and on draped terrain.
 * In the lawn's 0.3 m edge band blades thin out and shorten, following the same ragged line of bare earth
 * the lawn material draws.
 *
 * One blade is four numbers: x, y, z of its root and one packed value (see packBlade).
 */
import type { GroundTri } from '../ground/query';
import { SURF } from '../ground/surfaces';
import { hash2i, mix32, rng } from '../util/hash';
import { sampleNoise } from './noise';

export interface GrassPreset {
  /** Blades per square meter at the camera's feet. */
  density: number;
  /** Meters from the camera within which every blade is alive. */
  near: number;
  /** Meters from the camera beyond which there are none. */
  radius: number;
  /**
   * How fast blades thin out between the two: the share alive is ((radius - d) / (radius - near)) ^ falloff.
   * Seen from eye height, far blades overlap each other and each is drawn wider, so few are needed there.
   */
  falloff: number;
  /** Most blades drawn at once. One blade is one triangle, so this is the triangle budget. */
  maxBlades: number;
  /** Cells looked at per frame while walking. A jump (first frame, teleport) is filled at once. */
  cellsPerFrame: number;
}

/**
 * Medium: 45,000 triangles, high: 150,000 (this system's share of the nature budget). The densities are
 * about 5 % under the highest that keep the worst view inside those numbers with nothing thinned: standing
 * (eye 1.65 m) in the middle of a lawn that fills the ring, 16:9 at 65 degrees, looking anywhere, packed
 * with PACK_SLACK and PACK_MARGIN. grass.test.ts holds them to it. A wider screen or a lower eye sees more;
 * pack() then thins every tile by the same factor, so the triangle count never goes over.
 */
export const PRESETS: Record<'medium' | 'high', GrassPreset> = {
  medium: { density: 900, near: 2, radius: 10, falloff: 2.5, maxBlades: 45_000, cellsPerFrame: 14_000 },
  high: { density: 1700, near: 2.5, radius: 14, falloff: 2.5, maxBlades: 150_000, cellsPerFrame: 30_000 },
};

/** The ground as this file needs it; ground/query.ts GroundQuery fits. */
export interface LawnSource {
  forEachTriangle(minX: number, minZ: number, maxX: number, maxZ: number, visit: (t: GroundTri) => void): void;
  heightAt(x: number, z: number): number;
}

/** The lawn material's noise and street grid turn, for the ragged lawn edge. */
export interface EdgeNoise {
  data: Uint8Array;
  cos: number;
  sin: number;
}

export interface GrassView {
  x: number;
  y: number;
  z: number;
  /** Inward unit normals of the view's four side planes (12 numbers), or null to keep every direction. */
  planes: Float64Array | null;
}

export interface Layout {
  /** Cell edge in meters. */
  cell: number;
  /** Cells along one tile edge. */
  n: number;
  /** Tile edge in meters: n * cell. */
  tile: number;
  /** The order in which a tile's cells are visited: a fixed shuffle of 0 .. n*n-1. */
  order: Uint16Array;
  seed: number;
}

/** Tile edge aimed for, meters. Small tiles follow the view and the distance closely; see pack(). */
const TILE_TARGET = 1;
/** How far the camera may move (meters) and turn (radians) before the blades must be packed again. */
export const PACK_SLACK = 0.2;
export const PACK_MARGIN = (5 * Math.PI) / 180;
/** Floats per blade. */
export const STRIDE = 4;
/** How much further than needed (in rank, 0..1) a tile is extended, so that it is not touched again at once. */
const LOOKAHEAD = 0.12;
/** Tiles are made this many meters before a blade in them could be alive. */
const AHEAD = 1;

export function makeLayout(density: number, seed = 7001, tileTarget = TILE_TARGET): Layout {
  const d = Math.min(8000, Math.max(16, density));
  const cell = 1 / Math.sqrt(d);
  const n = Math.max(4, Math.min(255, Math.round(tileTarget / cell)));
  const order = new Uint16Array(n * n);
  for (let i = 0; i < order.length; i++) order[i] = i;
  const r = rng(seed);
  for (let i = order.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    const s = order[i]!;
    order[i] = order[j]!;
    order[j] = s;
  }
  return { cell, n, tile: n * cell, order, seed };
}

/** Share of the blades that are alive at a distance: 1 near the camera, 0 at the radius. */
export function keepAt(preset: GrassPreset, distance: number): number {
  const t = (preset.radius - distance) / (preset.radius - preset.near);
  if (t <= 0) return 0;
  if (t >= 1) return 1;
  return Math.pow(t, preset.falloff);
}

/**
 * The fourth number of a blade, exact in a 32-bit float (24 bits):
 *   rank 0..255 | yaw 0..255 (of a full turn) | height 0..15 (0.4 to 1.3 of the nominal height) | tint 0..15
 */
export function packBlade(rank: number, yaw: number, tall: number, tint: number): number {
  return rank + 256 * (yaw + 256 * (tall + 16 * tint));
}

export function unpackBlade(q: number): { rank: number; yaw: number; tall: number; tint: number } {
  return { rank: q & 255, yaw: (q >>> 8) & 255, tall: (q >>> 16) & 15, tint: (q >>> 20) & 15 };
}

const smoothstep = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** Floats per gathered triangle: three corners of x, y, z, edge weight. */
const TRI = 12;

/**
 * Try cells `from` .. `to` of a tile's order and append a blade for each one that stands on a lawn triangle.
 * `tris` holds `ntris` lawn triangles (TRI floats each). `out` must have room for `to - from` more blades after
 * `count`. Returns the new count.
 */
export function scatter(layout: Layout, tx: number, tz: number, sym: number, from: number, to: number, tris: Float32Array, ntris: number, edge: EdgeNoise | null, out: Float32Array, count: number): number {
  const { n, cell, order, seed } = layout;
  const cells = n * n;
  let o = count * STRIDE;
  for (let k = from; k < to; k++) {
    const idx = order[k]!;
    let i = idx % n;
    let j = (idx - i) / n;
    // one of eight mirror images per tile, so the shuffle does not repeat from tile to tile
    if (sym & 1) i = n - 1 - i;
    if (sym & 2) j = n - 1 - j;
    if (sym & 4) {
      const s = i;
      i = j;
      j = s;
    }
    const gi = tx * n + i;
    const gj = tz * n + j;
    const h = hash2i(gi, gj, seed);
    const x = (gi + (h & 255) / 256) * cell;
    const z = (gj + ((h >>> 8) & 255) / 256) * cell;
    for (let t = 0; t < ntris; t++) {
      const p = t * TRI;
      const ax = tris[p]!;
      const az = tris[p + 2]!;
      const bx = tris[p + 4]!;
      const bz = tris[p + 6]!;
      const cx = tris[p + 8]!;
      const cz = tris[p + 10]!;
      const d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
      if (d === 0) continue;
      const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d;
      if (u < -1e-7 || u > 1.0000001) continue;
      const v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d;
      if (v < -1e-7) continue;
      const w = 1 - u - v;
      if (w < -1e-7) continue;
      // on this triangle; a cell holds one blade, so stop looking either way
      const weight = u * tris[p + 3]! + v * tris[p + 7]! + w * tris[p + 11]!;
      let tall = 0.75 + (0.55 * ((h >>> 24) & 15)) / 15;
      if (weight < 0.999) {
        // The lawn material's cut edge: bare earth first, then thin grass (ground/material.ts, G_LAWN).
        let ragged = weight * 0.3;
        if (edge) {
          const gu = (x * edge.cos - z * edge.sin) * 0.0885 + 0.37;
          const gv = (x * edge.sin + z * edge.cos) * 0.0885 + 0.11;
          ragged += (sampleNoise(edge.data, gu, gv, 0) - 0.5) * 0.1 + (sampleNoise(edge.data, gu, gv, 3) - 0.5) * 0.05;
        }
        const bare = 1 - smoothstep(0.03, 0.09, ragged);
        const full = smoothstep(0.05, 0.3, ragged);
        // the share of the ground that is grass there: 1 - max( bare, thin )
        const chance = Math.min(1 - bare, 0.55 + 0.45 * full);
        if ((mix32(h ^ 0x51ed270b) & 0xffff) / 65536 >= chance) break;
        tall *= 0.55 + 0.45 * full;
      }
      out[o] = x;
      out[o + 1] = u * tris[p + 1]! + v * tris[p + 5]! + w * tris[p + 9]!;
      out[o + 2] = z;
      out[o + 3] = packBlade(Math.floor((k * 256) / cells), (h >>> 16) & 255, Math.min(15, Math.max(0, Math.round(((tall - 0.4) / 0.9) * 15))), (h >>> 28) & 15);
      o += STRIDE;
      break;
    }
  }
  return o / STRIDE;
}

/** How many of the first `count` blades (in rank order) have a rank below `limit` (0..256). */
export function countBelow(data: Float32Array, count: number, limit: number): number {
  if (limit >= 256) return count;
  let lo = 0;
  let hi = count;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if ((data[mid * STRIDE + 3]! & 255) < limit) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/**
 * The four side planes of a perspective view, opened by `margin` radians, as inward unit normals in world space.
 * `m` is the camera's world matrix (column-major, as three.js stores it); `fovDeg` is the vertical field of view.
 */
export function viewPlanes(m: ArrayLike<number>, fovDeg: number, aspect: number, margin: number, out: Float64Array): Float64Array {
  const LIMIT = 1.55;
  const av = Math.min(LIMIT, (fovDeg * Math.PI) / 360 + margin);
  const ah = Math.min(LIMIT, Math.atan(Math.tan((fovDeg * Math.PI) / 360) * aspect) + margin);
  const set = (k: number, x: number, y: number, z: number): void => {
    // camera axes are the matrix columns; the camera looks down its own -Z
    out[k] = x * m[0]! + y * m[4]! + z * m[8]!;
    out[k + 1] = x * m[1]! + y * m[5]! + z * m[9]!;
    out[k + 2] = x * m[2]! + y * m[6]! + z * m[10]!;
  };
  set(0, -Math.cos(ah), 0, -Math.sin(ah));
  set(3, Math.cos(ah), 0, -Math.sin(ah));
  set(6, 0, -Math.cos(av), -Math.sin(av));
  set(9, 0, Math.cos(av), -Math.sin(av));
  return out;
}

interface Tile {
  key: number;
  tx: number;
  tz: number;
  /** Mirror image of the cell order, 0..7. */
  sym: number;
  /** No lawn triangle comes near it: nothing to make, ever. */
  empty: boolean;
  /** Blades in rank order, STRIDE floats each. */
  data: Float32Array;
  count: number;
  /** Cells of the order already tried, and how many the camera needs tried. */
  done: number;
  want: number;
  yMin: number;
  yMax: number;
  // scratch for pack()
  keep: number;
  take: number;
}

const EMPTY = new Float32Array(0);

export class GrassField {
  readonly layout: Layout;
  /** Factor on keepAt() in the last pack(): below 1 only when the blade budget had to cut. The shader needs it. */
  keepScale = 1;
  /** Blades and tiles in the last pack(). */
  packed = 0;
  packedTiles = 0;
  /** Blades only inside this circle (a lab that draws part of the ground). Set it before the first manage(). */
  clip: { x: number; z: number; radius: number } | null = null;
  /** True while manage() has asked for cells that work() has not looked at yet. */
  backlog = false;
  private readonly tiles = new Map<number, Tile>();
  private readonly candidates: Tile[] = [];
  private tris = new Float32Array(TRI * 64);
  private ntris = 0;
  private box = [0, 0, 0, 0];
  private readonly visit: (t: GroundTri) => void;

  constructor(
    readonly preset: GrassPreset,
    readonly source: LawnSource,
    readonly edge: EdgeNoise | null = null,
    seed = 7001,
    tileTarget = TILE_TARGET,
  ) {
    this.layout = makeLayout(preset.density, seed, tileTarget);
    this.visit = (t) => {
      if (t.surf !== SURF.lawn) return;
      const b = this.box;
      if (Math.max(t.ax, t.bx, t.cx) < b[0]! || Math.min(t.ax, t.bx, t.cx) > b[2]! || Math.max(t.az, t.bz, t.cz) < b[1]! || Math.min(t.az, t.bz, t.cz) > b[3]!) return;
      if ((this.ntris + 1) * TRI > this.tris.length) {
        const grown = new Float32Array(this.tris.length * 2);
        grown.set(this.tris);
        this.tris = grown;
      }
      const a = this.tris;
      const o = this.ntris++ * TRI;
      a[o] = t.ax;
      a[o + 1] = t.ay;
      a[o + 2] = t.az;
      a[o + 3] = t.wa;
      a[o + 4] = t.bx;
      a[o + 5] = t.by;
      a[o + 6] = t.bz;
      a[o + 7] = t.wb;
      a[o + 8] = t.cx;
      a[o + 9] = t.cy;
      a[o + 10] = t.cz;
      a[o + 11] = t.wc;
    };
  }

  /** Tiles that hold blades, blades held, and the bytes they take (not on the GPU). */
  get stored(): { tiles: number; blades: number; bytes: number } {
    let tiles = 0;
    let blades = 0;
    let bytes = 0;
    for (const t of this.tiles.values()) {
      if (t.count > 0) tiles++;
      blades += t.count;
      bytes += t.data.byteLength;
    }
    return { tiles, blades, bytes };
  }

  /** Every stored blade of the tile that holds (x, z), for tests and debugging. */
  bladesAt(x: number, z: number): Float32Array {
    const t = this.tiles.get(this.key(Math.floor(x / this.layout.tile), Math.floor(z / this.layout.tile)));
    return t ? t.data.subarray(0, t.count * STRIDE) : EMPTY;
  }

  clear(): void {
    this.tiles.clear();
    this.packed = 0;
    this.packedTiles = 0;
    this.keepScale = 1;
    this.backlog = false;
  }

  private key(tx: number, tz: number): number {
    return (tx + 1048576) * 2097152 + (tz + 1048576);
  }

  /** The lawn triangles that may touch the tile, into this.tris. */
  private gather(t: Tile): number {
    const { tile } = this.layout;
    const b = this.box;
    b[0] = t.tx * tile;
    b[1] = t.tz * tile;
    b[2] = b[0] + tile;
    b[3] = b[1] + tile;
    this.ntris = 0;
    this.source.forEachTriangle(b[0], b[1], b[2], b[3], this.visit);
    return this.ntris;
  }

  /** Meters from a point to the box around a tile's blades. */
  private distance(t: Tile, x: number, y: number, z: number): number {
    const { tile } = this.layout;
    const x0 = t.tx * tile;
    const z0 = t.tz * tile;
    const dx = Math.max(x0 - x, 0, x - x0 - tile);
    const dz = Math.max(z0 - z, 0, z - z0 - tile);
    const dy = Math.max(t.yMin - y, 0, y - t.yMax);
    return Math.sqrt(dx * dx + dy * dy + dz * dz);
  }

  /**
   * Decide which tiles exist for a camera at (x, y, z) and how far each must be filled. Cheap; call it when the
   * camera has moved, then work() until it returns 0.
   */
  manage(x: number, y: number, z: number): void {
    const { tile, n } = this.layout;
    const R = this.preset.radius + AHEAD;
    const cells = n * n;
    const tooHigh = y - this.source.heightAt(x, z) > R + 2;
    const clip = this.clip;
    this.backlog = false;
    for (const t of this.tiles.values()) {
      const x0 = t.tx * tile;
      const z0 = t.tz * tile;
      const dx = Math.max(x0 - x, 0, x - x0 - tile);
      const dz = Math.max(z0 - z, 0, z - z0 - tile);
      if (tooHigh || dx * dx + dz * dz > (R + 2 * tile) * (R + 2 * tile)) this.tiles.delete(t.key);
      else t.want = t.done;
    }
    if (tooHigh) return;
    const tx0 = Math.floor((x - R) / tile);
    const tx1 = Math.floor((x + R) / tile);
    const tz0 = Math.floor((z - R) / tile);
    const tz1 = Math.floor((z + R) / tile);
    for (let tz = tz0; tz <= tz1; tz++) {
      for (let tx = tx0; tx <= tx1; tx++) {
        const x0 = tx * tile;
        const z0 = tz * tile;
        const dx = Math.max(x0 - x, 0, x - x0 - tile);
        const dz = Math.max(z0 - z, 0, z - z0 - tile);
        if (dx * dx + dz * dz > R * R) continue;
        const key = this.key(tx, tz);
        let t = this.tiles.get(key);
        if (!t) {
          const yc = this.source.heightAt(x0 + tile / 2, z0 + tile / 2);
          t = { key, tx, tz, sym: hash2i(tx, tz, this.layout.seed ^ 0x2f6b) & 7, empty: false, data: EMPTY, count: 0, done: 0, want: 0, yMin: yc - 0.1, yMax: yc + 0.1, keep: 0, take: 0 };
          const outside = clip !== null && Math.hypot(x0 + tile / 2 - clip.x, z0 + tile / 2 - clip.z) > clip.radius;
          t.empty = outside || this.gather(t) === 0;
          this.tiles.set(key, t);
        }
        if (t.empty) continue;
        const need = Math.ceil(keepAt(this.preset, Math.max(0, this.distance(t, x, y, z) - AHEAD)) * cells);
        if (need > t.done) {
          t.want = Math.min(cells, need + Math.ceil(LOOKAHEAD * cells));
          this.backlog = true;
        }
      }
    }
  }

  /**
   * Fill the tiles manage() asked for, nearest to (x, z) first, looking at no more than `cells` cells.
   * Returns the number of cells looked at: 0 when nothing is left to do.
   */
  work(x: number, z: number, cells: number): number {
    const { tile } = this.layout;
    let used = 0;
    while (used < cells) {
      let best: Tile | null = null;
      let bestD = Infinity;
      for (const t of this.tiles.values()) {
        if (t.want <= t.done) continue;
        const dx = (t.tx + 0.5) * tile - x;
        const dz = (t.tz + 0.5) * tile - z;
        const d = dx * dx + dz * dz;
        if (d < bestD) {
          bestD = d;
          best = t;
        }
      }
      if (!best) {
        this.backlog = false;
        break;
      }
      const to = Math.min(best.want, best.done + (cells - used));
      const room = (best.count + (to - best.done)) * STRIDE;
      if (best.data.length < room) {
        const grown = new Float32Array(Math.max(room, Math.ceil((best.data.length * 1.5) / STRIDE) * STRIDE));
        grown.set(best.data.subarray(0, best.count * STRIDE));
        best.data = grown;
      }
      const before = best.count;
      const ntris = this.gather(best); // first: it may replace this.tris by a larger array
      best.count = scatter(this.layout, best.tx, best.tz, best.sym, best.done, to, this.tris, ntris, this.edge, best.data, before);
      for (let i = before; i < best.count; i++) {
        const y = best.data[i * STRIDE + 1]!;
        if (y < best.yMin) best.yMin = y;
        if (y > best.yMax) best.yMax = y;
      }
      used += to - best.done;
      best.done = to;
    }
    return used;
  }

  /**
   * Copy the blades that can be alive for this view into `out`, tile by tile. `slack` is how far (meters) the
   * camera may move before the next pack(); the planes should be opened to cover how far it may turn.
   * Never more than preset.maxBlades: if the view holds more, every tile is thinned by the same factor
   * (keepScale), which the shader applies too, so nothing is cut off at an edge.
   */
  pack(view: GrassView, out: Float32Array, slack: number): number {
    const { tile } = this.layout;
    const cap = Math.min(this.preset.maxBlades, Math.floor(out.length / STRIDE));
    const cand = this.candidates;
    cand.length = 0;
    const p = view.planes;
    for (const t of this.tiles.values()) {
      if (t.count === 0) continue;
      const keep = keepAt(this.preset, Math.max(0, this.distance(t, view.x, view.y, view.z) - slack));
      if (keep <= 0) continue;
      if (p) {
        // The box around the tile's blades (a blade reaches about 10 cm), grown by the slack, against each
        // plane: outside when even its corner furthest along the plane's normal is behind the plane.
        const e = 0.1 + slack;
        const x0 = t.tx * tile - e - view.x;
        const x1 = x0 + tile + 2 * e;
        const y0 = t.yMin - e - view.y;
        const y1 = t.yMax + e - view.y;
        const z0 = t.tz * tile - e - view.z;
        const z1 = z0 + tile + 2 * e;
        let out = false;
        for (let k = 0; k < 12; k += 3) {
          const nx = p[k]!;
          const ny = p[k + 1]!;
          const nz = p[k + 2]!;
          if (nx * (nx > 0 ? x1 : x0) + ny * (ny > 0 ? y1 : y0) + nz * (nz > 0 ? z1 : z0) < 0) {
            out = true;
            break;
          }
        }
        if (out) continue;
      }
      t.keep = keep;
      cand.push(t);
    }
    let scale = 1;
    let total = 0;
    for (let pass = 0; pass < 8; pass++) {
      total = 0;
      for (let i = 0; i < cand.length; i++) {
        const t = cand[i]!;
        t.take = countBelow(t.data, t.count, Math.min(256, Math.ceil(t.keep * scale * 256)));
        total += t.take;
      }
      if (total <= cap) break;
      scale *= (cap / total) * 0.98;
    }
    let o = 0;
    let tiles = 0;
    total = 0;
    for (let i = 0; i < cand.length; i++) {
      const t = cand[i]!;
      const take = Math.min(t.take, cap - total);
      if (take <= 0) continue;
      const src = t.data;
      const len = take * STRIDE;
      for (let k = 0; k < len; k++) out[o + k] = src[k]!;
      o += len;
      total += take;
      tiles++;
    }
    this.keepScale = scale;
    this.packed = total;
    this.packedTiles = tiles;
    return total;
  }
}
