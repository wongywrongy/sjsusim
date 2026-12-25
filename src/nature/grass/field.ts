/**
 * Where the grass blades are. Plain numbers, no three.js: runs in Node, in a worker and in the browser.
 *
 * THE LAWN IS A FIXED PATTERN IN THE WORLD. Space is cut into square cells (2.8 cm at medium quality),
 * each cell holds at most one blade, and everything about that blade (where in the cell it stands, which
 * way it leans, how tall, which green) comes from a hash of the cell's own number. So a blade never
 * changes: not when the player walks away and back, not on the next load, not on another machine.
 *
 * Cells are grouped into tiles of about 1 m. Inside a tile the cells are visited in one fixed shuffled
 * order, and a blade's place in that order is its RANK, 0 to 1. Far from the camera only the blades of low
 * rank are alive; walking closer wakes the higher ranks one by one, each growing from nothing (the shader
 * does the growing, see system.ts). That gives the three things this file is built around:
 *   - a tile needs only the first part of its list while it is far away, so far tiles are cheap to make
 *     and to keep; a tile is extended as the camera comes closer and cut back when it has passed, and the
 *     buffers come in fixed sizes that are handed from tile to tile, so a walk makes no new ones;
 *   - "the blades that can be alive right now" is a prefix of each tile's list, found by a binary search,
 *     and only blades at the edge of the view or near the end of their reach are looked at one by one;
 *   - thinning is even and never pops, because rank is spread evenly over the tile.
 *
 * A blade stands on a lawn triangle of the drawn ground (LawnSource is the ground's height query) and takes
 * its height from that triangle, so it meets the ground exactly on slopes, at curbs and on draped terrain.
 * In the lawn's 0.3 m edge band blades follow what the lawn material draws there: where the edge is worn,
 * bare earth and then thin short grass; elsewhere grass up to the edging cut, taller there and leaning out.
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
  /** Meters from the camera at which the near lawn has thinned to nothing (at most `radius`). */
  mid: number;
  /** Meters from the camera beyond which there are none. */
  radius: number;
  /**
   * How fast the near lawn thins out: the share alive is ((mid - d) / (mid - near)) ^ falloff.
   * Seen from eye height, far blades overlap each other and each is drawn wider, so few are needed there.
   */
  falloff: number;
  /**
   * The far lawn: this share of the blades stays alive out to `farStart` meters and thins from there to none
   * at `radius`. They are the same blades, drawn several times wider and a little taller (system.ts), so a
   * few dozen tufts per square meter keep the lawn rough where single blades are too thin to see. 0 = none.
   */
  far: number;
  farStart: number;
  /** Most blades drawn at once. One blade is one triangle, so this is the triangle budget. */
  maxBlades: number;
  /**
   * Most cells looked at per frame while moving; a jump (first frame, teleport) is filled at once. Tiles are
   * planned every PACK_SLACK meters, and one such step asks for up to about 4,300 cells at medium and 12,300
   * at high: the limit lets one frame make them all, so the lawn is never behind a walker. At 20 m/s (a car)
   * nearly every frame works at the limit and still keeps up.
   */
  cellsPerFrame: number;
}

/**
 * Medium: 45,000 triangles, high: 150,000 (this system's share of the nature budget). The densities are
 * about 5 % under the highest that keep the worst view inside those numbers with nothing thinned: standing
 * (eye 1.65 m) in the middle of a lawn that fills the ring, 16:9 at 65 degrees, looking anywhere, packed
 * with PACK_SLACK and PACK_MARGIN. grass.test.ts holds them to it. A wider screen or a lower eye sees more;
 * pack() then thins every tile by the same factor, so the triangle count never goes over.
 *
 * Blades per square meter on the ground, by meters from a standing player's feet:
 *   medium   2 m 1070 | 4 m 560 | 6 m 220 | 8 to 12 m 59 (tufts) | 14 m 35 | 15 m 21 | none from 16.5 m
 *   high     2 m 3030 | 4 m 1890 | 6 m 990 | 8 m 410 | 10 to 16 m 109 (tufts) | 18 m 63 | 20 m 20 | none from 21 m
 */
export const PRESETS: Record<'medium' | 'high', GrassPreset> = {
  medium: { density: 1300, near: 2, mid: 11, radius: 16.5, falloff: 2.8, far: 0.045, farStart: 12.5, maxBlades: 45_000, cellsPerFrame: 10_000 },
  high: { density: 3100, near: 2.5, mid: 13, radius: 21, falloff: 2.6, far: 0.035, farStart: 16, maxBlades: 150_000, cellsPerFrame: 24_000 },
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
const LOOKAHEAD = 0.06;
/** Tiles are made this many meters before a blade in them could be alive: more than the camera moves between two plans. */
const AHEAD = 0.6;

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

/**
 * The shader does not stop the near lawn's curve at 1: inside `near` it lets (mid - d) / (mid - near) run on
 * up to this value, so that the last ranks, which begin to grow at `near`, finish growing a little inside it.
 */
export const KEEP_BASE_MAX = 1.5;

/**
 * Share of the blades that are alive at a distance: 1 near the camera, 0 at the radius. The larger of the
 * near lawn's curve and the far lawn's; system.ts (VERT_BLADE) and setReach() below repeat it.
 */
export function keepAt(preset: GrassPreset, distance: number): number {
  const t = (preset.mid - distance) / (preset.mid - preset.near);
  const close = t <= 0 ? 0 : t >= 1 ? 1 : Math.pow(t, preset.falloff);
  const f = (preset.radius - distance) / (preset.radius - preset.farStart);
  const far = f <= 0 ? 0 : preset.far * Math.min(1, f);
  return Math.max(close, far);
}

/** Height of a blade per step of its packed height, as a share of the nominal height: 0.4 at step 0. */
export const TALL_MIN = 0.4;
export const TALL_STEP = 0.06;
/** The tallest blade the mower leaves; taller ones are the tufts along an edge it does not reach, and lean out. */
export const TALL_MOWN = 1.3;

/**
 * The fourth number of a blade, exact in a 32-bit float (24 bits):
 *   rank 0..255 | yaw 0..255 (of a full turn) | height 0..31 (0.4 to 2.26 of the nominal height) | tint 0..7
 */
export function packBlade(rank: number, yaw: number, tall: number, tint: number): number {
  return rank + 256 * (yaw + 256 * (tall + 32 * tint));
}

export function unpackBlade(q: number): { rank: number; yaw: number; tall: number; tint: number } {
  return { rank: q & 255, yaw: (q >>> 8) & 255, tall: (q >>> 16) & 31, tint: (q >>> 21) & 7 };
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
 * `count`. `sym` (0..7) and `shift` (0 .. cells - 1) are the tile's own variation of the order. Returns the new count.
 */
export function scatter(layout: Layout, tx: number, tz: number, sym: number, shift: number, from: number, to: number, tris: Float32Array, ntris: number, edge: EdgeNoise | null, out: Float32Array, count: number): number {
  const { n, cell, order, seed } = layout;
  const cells = n * n;
  let o = count * STRIDE;
  for (let k = from; k < to; k++) {
    // Each tile slides the order along its cells and takes one of eight mirror images of it, so the cells
    // that wake first are different ones in every tile and far grass shows no lattice of tiles.
    let idx = order[k]! + shift;
    if (idx >= cells) idx -= cells;
    let i = idx % n;
    let j = (idx - i) / n;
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
      const wa = tris[p + 3]!;
      const wb = tris[p + 7]!;
      const wc = tris[p + 11]!;
      const weight = u * wa + v * wb + w * wc;
      let tall = 0.75 + (0.55 * ((h >>> 24) & 15)) / 15;
      let yaw = (h >>> 16) & 255;
      if (weight < 0.999) {
        // The lawn's edge band, as the lawn material draws it (ground/material.ts, G_LAWN: the same numbers).
        // Where feet wear the edge: bare earth, then thin short grass. Elsewhere grass up to the edging cut, and
        // within a hand's width of it the tufts the mower does not reach: taller, and leaning out over the paving.
        const inset = weight * 0.3; // meters from the lawn's edge
        let ragged = inset;
        let cutAt = inset;
        let wear = 0;
        if (edge) {
          const gx = x * edge.cos - z * edge.sin;
          const gz = x * edge.sin + z * edge.cos;
          const bu = gx * 0.0885 + 0.37;
          const bv = gz * 0.0885 + 0.11;
          const br = sampleNoise(edge.data, bu, bv, 0) - 0.5;
          ragged += br * 0.1 + (sampleNoise(edge.data, bu, bv, 3) - 0.5) * 0.05;
          cutAt += br * 0.02;
          wear = smoothstep(0.5, 0.78, sampleNoise(edge.data, gx * 0.0031 + 0.61, gz * 0.0031 + 0.23, 2) * 0.5 + sampleNoise(edge.data, gx * 0.0137, gz * 0.0137, 0) * 0.5);
        }
        const bare = 1 - smoothstep(0.03, 0.09, ragged - (-0.06 + 0.19 * wear));
        const full = smoothstep(0.05, 0.3, ragged);
        const thin = (1 - full) * 0.45 * (0.35 + 0.65 * wear) * (1 - smoothstep(0.8, 1, weight));
        const cut = 1 - smoothstep(0.012, 0.04, cutAt);
        // the share of the ground that is grass there
        const h2 = mix32(h ^ 0x51ed270b);
        if ((h2 & 0xffff) / 65536 >= 1 - Math.max(bare, thin, cut)) break;
        const fringe = (1 - wear) * (1 - smoothstep(0.08, 0.26, inset));
        const worn = 0.55 + 0.45 * full;
        tall *= worn + (1.15 + (0.6 * ((h2 >>> 16) & 255)) / 255 - worn) * fringe;
        // Out of the lawn is down the slope of the edge weight over this triangle (d: twice its area, signed).
        const ox = -((wa - wc) * (bz - cz) + (wb - wc) * (cz - az)) / d;
        const oz = -((wa - wc) * (cx - bx) + (wb - wc) * (ax - cx)) / d;
        if ((ox !== 0 || oz !== 0) && ((h2 >>> 24) & 255) / 255 < 0.25 + 0.75 * fringe) {
          // within an eighth of a turn of straight out
          yaw = (Math.round((Math.atan2(oz, ox) / (2 * Math.PI)) * 256 + (((h >>> 16) & 255) / 255 - 0.5) * 64) + 512) & 255;
        }
      }
      out[o] = x;
      out[o + 1] = u * tris[p + 1]! + v * tris[p + 5]! + w * tris[p + 9]!;
      out[o + 2] = z;
      out[o + 3] = packBlade(Math.floor((k * 256) / cells), yaw, Math.min(31, Math.max(0, Math.round((tall - TALL_MIN) / TALL_STEP))), (h >>> 29) & 7);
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
  turned(m, out, 0, -Math.cos(ah), 0, -Math.sin(ah));
  turned(m, out, 3, Math.cos(ah), 0, -Math.sin(ah));
  turned(m, out, 6, 0, -Math.cos(av), -Math.sin(av));
  turned(m, out, 9, 0, Math.cos(av), -Math.sin(av));
  return out;
}

/** A direction in the camera's own axes (the matrix columns; it looks down its -Z) to world, into out[k..k+2]. */
function turned(m: ArrayLike<number>, out: Float64Array, k: number, x: number, y: number, z: number): void {
  out[k] = x * m[0]! + y * m[4]! + z * m[8]!;
  out[k + 1] = x * m[1]! + y * m[5]! + z * m[9]!;
  out[k + 2] = x * m[2]! + y * m[6]! + z * m[10]!;
}

interface Tile {
  key: number;
  tx: number;
  tz: number;
  /** Mirror image of the cell order, 0..7, and how far the order is slid along the tile's cells. */
  sym: number;
  shift: number;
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
}

const EMPTY = new Float32Array(0);

/**
 * Tile buffers come in fixed sizes (blades: 32, then growing by the square root of two up to a full tile),
 * so the buffer a tile gives back when it grows, is cut back or falls out of range is the one the next tile
 * of that size takes: after its first 30 m a walk over a lawn makes next to no new buffers. Tiles in a row
 * across the walk change size together, so a size's stock swings by a row at a time: up to SPARE_MAX
 * given-back buffers are kept per size (all let go when no lawn is in reach), and IDLE_MAX tile records.
 */
const SIZE_MIN = 32;
const SPARE_MAX = 32;
const IDLE_MAX = 256;

export class GrassField {
  readonly layout: Layout;
  /** Factor on keepAt() in the last pack(): below 1 only when the blade budget had to cut. The shader needs it. */
  keepScale = 1;
  /** Blades and tiles in the last pack(), and how many blades it looked at one by one. */
  packed = 0;
  packedTiles = 0;
  tested = 0;
  /** Blades only inside this circle (a lab that draws part of the ground). Set it before the first manage(). */
  clip: { x: number; z: number; radius: number } | null = null;
  /** True while manage() has asked for cells that work() has not looked at yet. */
  backlog = false;
  /** Bytes of tile buffers made new so far (given-back ones are used first): level while walking a lawn. */
  allocated = 0;
  /** Given-back buffers kept per size (a probe may change it). */
  spareMax = SPARE_MAX;
  /** The tiles by world cell, and the same tiles in a row (walked every frame, without an iterator). */
  private readonly tiles = new Map<number, Tile>();
  private readonly list: Tile[] = [];
  /** Buffer sizes in numbers, rising; given-back buffers by size; given-back tile records. */
  private readonly sizes: number[] = [];
  private readonly spare: Float32Array[][] = [];
  private spareBytes = 0;
  private readonly idle: Tile[] = [];
  private readonly held = { tiles: 0, blades: 0, bytes: 0 };
  /** Squared distance within which a blade of each rank can be alive (see setReach); [256] is 0. */
  private readonly reach2 = new Float64Array(257);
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
    const full = this.layout.n * this.layout.n;
    for (let size = SIZE_MIN; ; size *= Math.SQRT2) {
      const blades = Math.min(full, Math.ceil(size));
      this.sizes.push(blades * STRIDE);
      this.spare.push([]);
      if (blades === full) break;
    }
    this.visit = (t) => {
      // lawns, and the mown strips and yards along the streets (same look in the ground material, no edge band)
      if (t.surf !== SURF.lawn && t.surf !== SURF.yard) return;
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

  /**
   * Tiles that hold blades, blades held, and the bytes of every buffer kept for them, given-back ones included
   * (not on the GPU). The same object every time.
   */
  get stored(): { tiles: number; blades: number; bytes: number } {
    let tiles = 0;
    let blades = 0;
    let bytes = 0;
    const list = this.list;
    for (let i = 0; i < list.length; i++) {
      const t = list[i]!;
      if (t.count > 0) tiles++;
      blades += t.count;
      bytes += t.data.byteLength;
    }
    bytes += this.spareBytes;
    const held = this.held;
    held.tiles = tiles;
    held.blades = blades;
    held.bytes = bytes;
    return held;
  }

  /** Every stored blade of the tile that holds (x, z), for tests and debugging. */
  bladesAt(x: number, z: number): Float32Array {
    const t = this.tiles.get(this.key(Math.floor(x / this.layout.tile), Math.floor(z / this.layout.tile)));
    return t ? t.data.subarray(0, t.count * STRIDE) : EMPTY;
  }

  /** Forget every tile and let go of the memory. */
  clear(): void {
    this.tiles.clear();
    this.list.length = 0;
    this.drop();
    this.packed = 0;
    this.packedTiles = 0;
    this.keepScale = 1;
    this.backlog = false;
  }

  private key(tx: number, tz: number): number {
    return (tx + 1048576) * 2097152 + (tz + 1048576);
  }

  /** A buffer for at least `floats` numbers: a given-back one of the size that fits, or a new one. */
  private take(floats: number): Float32Array {
    const sizes = this.sizes;
    let k = 0;
    while (k < sizes.length - 1 && sizes[k]! < floats) k++;
    const size = Math.max(sizes[k]!, floats);
    const spare = this.spare[k]!;
    if (spare.length > 0 && size === sizes[k]) {
      this.spareBytes -= size * 4;
      return spare.pop()!;
    }
    this.allocated += size * 4;
    return new Float32Array(size);
  }

  /** Hand a buffer back for the next tile that needs its size. */
  private give(data: Float32Array): void {
    const k = this.sizes.indexOf(data.length);
    if (k < 0 || this.spare[k]!.length >= this.spareMax) return;
    this.spare[k]!.push(data);
    this.spareBytes += data.byteLength;
  }

  /** A tile that is no longer in the map: keep its buffer and its record for the next one. */
  private release(t: Tile): void {
    this.give(t.data);
    t.data = EMPTY;
    t.count = 0;
    if (this.idle.length < IDLE_MAX) this.idle.push(t);
  }

  /** Let go of everything kept for later. */
  private drop(): void {
    for (let k = 0; k < this.spare.length; k++) this.spare[k]!.length = 0;
    this.spareBytes = 0;
    this.idle.length = 0;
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
   * A tile the camera has left behind holds more of its list than its distance asks for. Cut the list back to
   * that (and a little more) as soon as the rest fits a smaller buffer, so the lawn behind a walker costs no
   * more memory than the lawn ahead, and the buffers it gives back are the ones the tiles ahead grow into.
   */
  private trim(t: Tile, x: number, y: number, z: number): void {
    const cells = this.layout.n * this.layout.n;
    const need = Math.ceil(keepAt(this.preset, Math.max(0, this.distance(t, x, y, z) - AHEAD)) * cells) + Math.ceil(LOOKAHEAD * cells);
    // cut at a whole step of rank: the blades below it are exactly those of the first `done` cells of the order
    const rank = Math.ceil((need * 256) / cells);
    if (rank >= 256) return;
    const done = Math.ceil((rank * cells) / 256);
    if (done >= t.done) return;
    const count = countBelow(t.data, t.count, rank);
    const sizes = this.sizes;
    let k = 0;
    while (k < sizes.length - 1 && sizes[k]! < count * STRIDE) k++;
    if (sizes[k]! >= t.data.length) return;
    const old = t.data;
    const small = count > 0 ? this.take(count * STRIDE) : EMPTY;
    for (let i = count * STRIDE - 1; i >= 0; i--) small[i] = old[i]!;
    this.give(old);
    t.data = small;
    t.count = count;
    t.done = done;
    t.want = done;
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
    let lawn = false;
    const list = this.list;
    // backwards, so that the last tile can take the place of one that goes
    for (let i = list.length - 1; i >= 0; i--) {
      const t = list[i]!;
      const x0 = t.tx * tile;
      const z0 = t.tz * tile;
      const dx = Math.max(x0 - x, 0, x - x0 - tile);
      const dz = Math.max(z0 - z, 0, z - z0 - tile);
      if (tooHigh || dx * dx + dz * dz > (R + 2 * tile) * (R + 2 * tile)) {
        this.tiles.delete(t.key);
        const end = list.pop()!;
        if (i < list.length) list[i] = end;
        this.release(t);
      } else {
        t.want = t.done;
        if (t.count > 0) {
          this.trim(t, x, y, z);
          lawn = true;
        }
      }
    }
    if (tooHigh) {
      // high above the lawn for who knows how long: keep nothing
      this.drop();
      return;
    }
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
          const th = hash2i(tx, tz, this.layout.seed ^ 0x2f6b);
          t = this.idle.pop() ?? { key: 0, tx: 0, tz: 0, sym: 0, shift: 0, empty: false, data: EMPTY, count: 0, done: 0, want: 0, yMin: 0, yMax: 0 };
          t.key = key;
          t.tx = tx;
          t.tz = tz;
          t.sym = th & 7;
          t.shift = (th >>> 3) % cells;
          t.data = EMPTY;
          t.count = 0;
          t.done = 0;
          t.want = 0;
          t.yMin = yc - 0.1;
          t.yMax = yc + 0.1;
          const outside = clip !== null && Math.hypot(x0 + tile / 2 - clip.x, z0 + tile / 2 - clip.z) > clip.radius;
          t.empty = outside || this.gather(t) === 0;
          this.tiles.set(key, t);
          list.push(t);
        }
        if (t.empty) continue;
        const need = Math.ceil(keepAt(this.preset, Math.max(0, this.distance(t, x, y, z) - AHEAD)) * cells);
        if (need > t.done) {
          t.want = Math.min(cells, need + Math.ceil(LOOKAHEAD * cells));
          this.backlog = true;
        }
      }
    }
    // no blade held and none asked for: off the lawn for now, so keep no stock of buffers either
    if (!lawn && !this.backlog) this.drop();
  }

  /**
   * Fill the tiles manage() asked for, nearest to (x, z) first, looking at no more than `cells` cells.
   * Returns the number of cells looked at: 0 when nothing is left to do.
   */
  work(x: number, z: number, cells: number): number {
    const { tile } = this.layout;
    const list = this.list;
    let used = 0;
    while (used < cells) {
      let best: Tile | null = null;
      let bestD = Infinity;
      for (let i = 0; i < list.length; i++) {
        const t = list[i]!;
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
        const grown = this.take(room);
        grown.set(best.data); // all of it, what lies past `count` too: cheaper than a view of the part in use
        this.give(best.data);
        best.data = grown;
      }
      const before = best.count;
      const ntris = this.gather(best); // first: it may replace this.tris by a larger array
      best.count = scatter(this.layout, best.tx, best.tz, best.sym, best.shift, best.done, to, this.tris, ntris, this.edge, best.data, before);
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
   * For each rank, how far from the camera a blade of that rank can be alive, squared, with the slack added:
   * the shader gives a blade height when ((radius - d) / (radius - near)) ^ falloff * keepScale > (rank + 0.5) / 256.
   */
  private setReach(scale: number, slack: number): void {
    const { radius, near, mid, falloff, far, farStart } = this.preset;
    for (let r = 0; r < 256; r++) {
      // alive where keepAt() * scale > q * scale: the further of the near lawn's reach and the far lawn's
      const q = (r + 0.5) / (256 * scale);
      const base = Math.pow(q, 1 / falloff);
      let reach = base >= KEEP_BASE_MAX ? 0 : mid - (mid - near) * base + slack;
      if (q < far) reach = Math.max(reach, radius - (radius - farStart) * (q / far) + slack);
      this.reach2[r] = reach > 0 ? reach * reach : 0;
    }
    this.reach2[256] = 0;
  }

  /** The first rank that is not alive at this squared distance (0 .. 256): reach2 only falls as rank rises. */
  private rankLimit(d2: number): number {
    const reach2 = this.reach2;
    let lo = 0;
    let hi = 256;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (reach2[mid]! > d2) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  }

  /**
   * Copy the blades that can show for this view into `out`. `slack` is how far (meters) the camera may move
   * before the next pack(); the planes should be opened by how far it may turn. A tile wholly in view gives
   * its first blades in one piece; blades of a tile at the edge of the view, and blades near the end of their
   * reach, are tested one by one, so few triangles are spent on blades that cannot be seen.
   * Never more than preset.maxBlades: if the view holds more, every blade's reach is shortened by one factor
   * (keepScale, which the shader applies too), so the lawn thins evenly and nothing is cut off at an edge.
   */
  pack(view: GrassView, out: Float32Array, slack: number): number {
    const cap = Math.min(this.preset.maxBlades, Math.floor(out.length / STRIDE));
    let scale = this.keepScale;
    // thinned last time and now well inside the budget: let it fill out again, a little per pack
    if (scale < 1 && this.packed < cap * 0.9) scale = Math.min(1, scale * 1.06);
    let total = 0;
    for (let attempt = 0; attempt < 6; attempt++) {
      total = this.fill(view, out, slack, scale, cap);
      if (total <= cap) break;
      scale *= (cap / total) * 0.97;
    }
    this.keepScale = scale;
    this.packed = Math.min(total, cap);
    return this.packed;
  }

  /** One pass of pack() at a given thinning. Writes at most `cap` blades and returns how many the view holds. */
  private fill(view: GrassView, out: Float32Array, slack: number, scale: number, cap: number): number {
    const { tile } = this.layout;
    const { radius } = this.preset;
    this.setReach(scale, slack);
    const reach2 = this.reach2;
    const cx = view.x;
    const cy = view.y;
    const cz = view.z;
    const p = view.planes;
    // a blade reaches at most 14 cm from its root (an edge tuft, leaning), and the camera may drift by the slack
    const pad = 0.14 + slack;
    const far = radius + slack;
    let total = 0;
    let tiles = 0;
    let tested = 0;
    let o = 0;
    const list = this.list;
    for (let ti = 0; ti < list.length; ti++) {
      const t = list[ti]!;
      if (t.count === 0) continue;
      // the box around the tile's blade roots, from the camera
      const x0 = t.tx * tile - cx;
      const x1 = x0 + tile;
      const y0 = t.yMin - cy;
      const y1 = t.yMax - cy;
      const z0 = t.tz * tile - cz;
      const z1 = z0 + tile;
      const nx = x0 > 0 ? x0 : x1 < 0 ? x1 : 0;
      const ny = y0 > 0 ? y0 : y1 < 0 ? y1 : 0;
      const nz = z0 > 0 ? z0 : z1 < 0 ? z1 : 0;
      const near2 = nx * nx + ny * ny + nz * nz;
      if (near2 >= far * far) continue;
      const limit = this.rankLimit(near2);
      if (limit === 0) continue;
      // Which of the view's planes cut through the tile: at most two for nearly every tile (an edge or a corner
      // of the view), so the blade loop below tests two; the others are known to hold for the whole tile.
      let cuts = 0;
      let ax = 0;
      let ay = 0;
      let az = 0;
      let bx = 0;
      let by = 0;
      let bz = 0;
      if (p) {
        let outside = false;
        for (let k = 0; k < 12; k += 3) {
          const qx = p[k]!;
          const qy = p[k + 1]!;
          const qz = p[k + 2]!;
          // the box's corner furthest along the plane's normal, and the one furthest against it
          if (qx * (qx > 0 ? x1 : x0) + qy * (qy > 0 ? y1 : y0) + qz * (qz > 0 ? z1 : z0) < -pad) {
            outside = true;
            break;
          }
          if (qx * (qx > 0 ? x0 : x1) + qy * (qy > 0 ? y0 : y1) + qz * (qz > 0 ? z0 : z1) < -pad) {
            if (cuts === 0) {
              ax = qx;
              ay = qy;
              az = qz;
            } else if (cuts === 1) {
              bx = qx;
              by = qy;
              bz = qz;
            }
            cuts++;
          }
        }
        if (outside) continue;
      }
      const src = t.data;
      const take = countBelow(src, t.count, limit);
      if (take === 0) continue;
      // ranks alive even at the tile's far corner need no distance test
      const fx = -x0 > x1 ? x0 : x1;
      const fy = -y0 > y1 ? y0 : y1;
      const fz = -z0 > z1 ? z0 : z1;
      const sureRank = this.rankLimit(fx * fx + fy * fy + fz * fz);
      const sure = sureRank >= limit ? take : countBelow(src, take, sureRank);
      const before = total;
      let i = 0;
      if (cuts === 0) {
        // wholly in view: the sure ones in one piece
        const room = cap - total;
        const whole = sure < room ? sure : room > 0 ? room : 0;
        const len = whole * STRIDE;
        for (let k = 0; k < len; k++) out[o + k] = src[k]!;
        o += len;
        total += sure;
        for (i = sure; i < take; i++) {
          const b = i * STRIDE;
          const px = src[b]! - cx;
          const py = src[b + 1]! - cy;
          const pz = src[b + 2]! - cz;
          const q = src[b + 3]!;
          if (px * px + py * py + pz * pz >= reach2[q & 255]!) continue;
          if (total < cap) {
            out[o] = src[b]!;
            out[o + 1] = src[b + 1]!;
            out[o + 2] = src[b + 2]!;
            out[o + 3] = q;
            o += STRIDE;
          }
          total++;
        }
        tested += take - sure;
      } else if (cuts <= 2) {
        for (; i < take; i++) {
          const b = i * STRIDE;
          const px = src[b]! - cx;
          const py = src[b + 1]! - cy;
          const pz = src[b + 2]! - cz;
          if (ax * px + ay * py + az * pz < -pad || bx * px + by * py + bz * pz < -pad) continue;
          const q = src[b + 3]!;
          if (i >= sure && px * px + py * py + pz * pz >= reach2[q & 255]!) continue;
          if (total < cap) {
            out[o] = src[b]!;
            out[o + 1] = src[b + 1]!;
            out[o + 2] = src[b + 2]!;
            out[o + 3] = q;
            o += STRIDE;
          }
          total++;
        }
        tested += take;
      } else if (p) {
        // the view's whole footprint lies inside this tile (looking straight down at one's feet): all four planes
        for (; i < take; i++) {
          const b = i * STRIDE;
          const px = src[b]! - cx;
          const py = src[b + 1]! - cy;
          const pz = src[b + 2]! - cz;
          if (p[0]! * px + p[1]! * py + p[2]! * pz < -pad || p[3]! * px + p[4]! * py + p[5]! * pz < -pad || p[6]! * px + p[7]! * py + p[8]! * pz < -pad || p[9]! * px + p[10]! * py + p[11]! * pz < -pad) continue;
          const q = src[b + 3]!;
          if (i >= sure && px * px + py * py + pz * pz >= reach2[q & 255]!) continue;
          if (total < cap) {
            out[o] = src[b]!;
            out[o + 1] = src[b + 1]!;
            out[o + 2] = src[b + 2]!;
            out[o + 3] = q;
            o += STRIDE;
          }
          total++;
        }
        tested += take;
      }
      if (total > before) tiles++;
    }
    this.packedTiles = tiles;
    this.tested = tested;
    return total;
  }
}
