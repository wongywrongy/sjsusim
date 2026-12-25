/**
 * Building geometry from the packed records: boxes with a ridge, extruded outlines, freeway ribbons. Pure numbers in,
 * typed arrays out; three.js is only used for its polygon triangulation.
 *
 * Everything in one direction from campus becomes one mesh (`sector`), so a view draws only the sectors it looks at.
 * Vertices are shared between walls (the material shades flat), which keeps a house at 10 vertices. Walls that nobody
 * on the campus terrain can see, a third of all triangles, are left out.
 */
import { ShapeUtils, Vector2 } from 'three';
import type { BackdropData, Box, Deck, Outline, Rect } from './data';
import { STYLE } from './facade';
import type { Surface } from './surface';

/** Vertex data of one sector. Positions and info are in decimeters. */
export interface CityChunk {
  /** x, y, z, 0 */
  positions: Int16Array;
  /** anchor x, anchor z, ground height, wall height */
  info: Int16Array;
  /** r, g, b, style */
  wall: Uint8Array;
  /** r, g, b, seed */
  roof: Uint8Array;
  indices: Uint32Array;
  /** World-space points whose hull holds the chunk: x, y, z triples. For culling. */
  hull: Float32Array;
}

/** Meters from a rectangle, 0 inside it. */
export const awayFrom = (r: Rect, x: number, z: number): number => Math.hypot(Math.max(r.minX - x, 0, x - r.maxX), Math.max(r.minZ - z, 0, z - r.maxZ));

/** Which way things lie from the middle of the campus terrain. Sector 0 looks down the cross streets (bearing 59). */
export function sectorOf(x: number, z: number, open: Rect, sectors: number): number {
  const a = Math.atan2(x - (open.minX + open.maxX) / 2, -(z - (open.minZ + open.maxZ) / 2));
  const t = (a - (59 * Math.PI) / 180) / (2 * Math.PI) + 0.5 / sectors;
  return Math.floor((t - Math.floor(t)) * sectors) % sectors;
}

/**
 * Can someone on the rectangle, or up to MARGIN meters outside it, see the outer side of the wall from a to b?
 * Outlines run counter-clockwise seen from above.
 */
export function seen(r: Rect, ax: number, az: number, bx: number, bz: number): boolean {
  const nx = az - bz;
  const nz = bx - ax;
  const x = nx > 0 ? r.maxX + MARGIN : r.minX - MARGIN;
  const z = nz > 0 ? r.maxZ + MARGIN : r.minZ - MARGIN;
  return (x - ax) * nx + (z - az) * nz > 0;
}
const MARGIN = 60;

class Builder {
  constructor(readonly open: Rect) {}
  readonly pos: number[] = [];
  readonly info: number[] = [];
  readonly wall: number[] = [];
  readonly roof: number[] = [];
  readonly idx: number[] = [];
  private look: number[] = [];
  private meta: number[] = [];

  begin(anchorX: number, anchorZ: number, ground: number, height: number, wallColor: number, style: number, roofColor: number, seed: number): void {
    this.meta = [Math.round(anchorX * 10), Math.round(anchorZ * 10), Math.round(ground * 10), Math.round(height * 10)];
    this.look = [wallColor >> 16, (wallColor >> 8) & 255, wallColor & 255, style, roofColor >> 16, (roofColor >> 8) & 255, roofColor & 255, seed];
  }

  vertex(x: number, y: number, z: number): number {
    this.pos.push(Math.round(x * 10), Math.round(y * 10), Math.round(z * 10), 0);
    this.info.push(this.meta[0]!, this.meta[1]!, this.meta[2]!, this.meta[3]!);
    const l = this.look;
    this.wall.push(l[0]!, l[1]!, l[2]!, l[3]!);
    this.roof.push(l[4]!, l[5]!, l[6]!, l[7]!);
    return this.pos.length / 4 - 1;
  }

  tri(a: number, b: number, c: number): void {
    this.idx.push(a, b, c);
  }

  quad(a: number, b: number, c: number, d: number): void {
    this.idx.push(a, b, c, a, c, d);
  }

  finish(): CityChunk {
    return {
      positions: new Int16Array(this.pos),
      info: new Int16Array(this.info),
      wall: new Uint8Array(this.wall),
      roof: new Uint8Array(this.roof),
      indices: new Uint32Array(this.idx),
      hull: hullPoints(this.pos),
    };
  }
}

/** Outermost points in 16 directions, at the lowest and highest level. */
function hullPoints(pos: number[]): Float32Array {
  const dirs = 16;
  const best = new Array<number>(dirs).fill(-Infinity);
  const px = new Array<number>(dirs).fill(0);
  const pz = new Array<number>(dirs).fill(0);
  let lo = Infinity;
  let hi = -Infinity;
  for (let i = 0; i < pos.length; i += 4) {
    lo = Math.min(lo, pos[i + 1]!);
    hi = Math.max(hi, pos[i + 1]!);
    for (let d = 0; d < dirs; d++) {
      const a = (d / dirs) * Math.PI * 2;
      const v = pos[i]! * Math.cos(a) + pos[i + 2]! * Math.sin(a);
      if (v > best[d]!) {
        best[d] = v;
        px[d] = pos[i]!;
        pz[d] = pos[i + 2]!;
      }
    }
  }
  const out: number[] = [];
  if (pos.length) for (let d = 0; d < dirs; d++) for (const y of [lo, hi]) out.push(px[d]! / 10, y / 10, pz[d]! / 10);
  return new Float32Array(out);
}

/** Walls reach this far into the ground so that nothing floats on a slope. */
const SINK = 0.5;

function addBox(b: Builder, box: Box, surface: Surface): void {
  const c = Math.cos(box.angle);
  const s = Math.sin(box.angle);
  const at = (u: number, v: number): [number, number] => [box.x + c * u - s * v, box.z + s * u + c * v];
  const { halfL: l, halfW: w } = box;
  const corners = [at(-l, w), at(l, w), at(l, -w), at(-l, -w)]; // counter-clockwise from above
  const ground = corners.map(([x, z]) => surface.at(x, z));
  const mean = (ground[0]! + ground[1]! + ground[2]! + ground[3]!) / 4;
  b.begin(box.x, box.z, mean, box.wall, box.wallColor, box.style, box.roofColor, box.seed);
  const lo = corners.map(([x, z], i) => b.vertex(x, ground[i]! - SINK, z));
  const hi = corners.map(([x, z]) => b.vertex(x, mean + box.wall, z));
  for (let i = 0; i < 4; i++) {
    const j = (i + 1) % 4;
    if (seen(b.open, ...corners[i]!, ...corners[j]!)) b.quad(lo[i]!, lo[j]!, hi[j]!, hi[i]!);
  }
  if (box.rise < 0.1) {
    b.quad(hi[0]!, hi[1]!, hi[2]!, hi[3]!);
    return;
  }
  const inset = box.hip ? Math.min(w * 0.95, l * 0.98) : 0;
  const [ax, az] = at(-l + inset, 0);
  const [bx, bz] = at(l - inset, 0);
  const y = mean + box.wall + box.rise;
  const r0 = b.vertex(ax, y, az);
  const r1 = b.vertex(bx, y, bz);
  b.quad(hi[0]!, hi[1]!, r1, r0);
  b.quad(hi[2]!, hi[3]!, r0, r1);
  b.tri(hi[1]!, hi[2]!, r1);
  b.tri(hi[3]!, hi[0]!, r0);
}

function addOutline(b: Builder, o: Outline, surface: Surface): void {
  const n = o.ring.length / 2;
  let cx = 0;
  let cz = 0;
  let mean = 0;
  const ground: number[] = [];
  for (let i = 0; i < n; i++) {
    const x = o.ring[i * 2]!;
    const z = o.ring[i * 2 + 1]!;
    const g = surface.at(x, z);
    ground.push(g);
    cx += x / n;
    cz += z / n;
    mean += g / n;
  }
  b.begin(cx, cz, mean, o.top, o.wallColor, o.style, o.roofColor, o.seed);
  const lo: number[] = [];
  const hi: number[] = [];
  const contour: Vector2[] = [];
  for (let i = 0; i < n; i++) {
    const x = o.ring[i * 2]!;
    const z = o.ring[i * 2 + 1]!;
    lo.push(b.vertex(x, o.bottom > 0 ? mean + o.bottom : ground[i]! - SINK, z));
    hi.push(b.vertex(x, mean + o.top, z));
    contour.push(new Vector2(x, -z));
  }
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    if (seen(b.open, o.ring[i * 2]!, o.ring[i * 2 + 1]!, o.ring[j * 2]!, o.ring[j * 2 + 1]!)) b.quad(lo[i]!, lo[j]!, hi[j]!, hi[i]!);
  }
  for (const [p, q, r] of ShapeUtils.triangulateShape(contour, []) as [number, number, number][]) {
    const P = contour[p]!;
    const Q = contour[q]!;
    const R = contour[r]!;
    const up = (Q.x - P.x) * (R.y - P.y) - (Q.y - P.y) * (R.x - P.x) > 0;
    b.tri(hi[p]!, up ? hi[q]! : hi[r]!, up ? hi[r]! : hi[q]!);
  }
}

/** A carriageway with its edge beams. Banks reach down to the ground, bridges are 1.7 m deep and open below, where nobody gets to look. */
function addDeck(b: Builder, d: Deck, surface: Surface): void {
  const n = d.points.length / 3;
  const half = d.width / 2;
  const row: [number, number, number, number][] = [];
  // One anchor for the whole ribbon: the material works out surface directions from positions relative to it.
  const x0 = d.points[0]!;
  const z0 = d.points[1]!;
  b.begin(x0, z0, surface.at(x0, z0), 0, d.bridge ? 0xb4b0a6 : 0x86805f, STYLE.deck, 0x707070, 0);
  for (let i = 0; i < n; i++) {
    const p = Math.max(0, i - 1);
    const q = Math.min(n - 1, i + 1);
    let dx = d.points[q * 3]! - d.points[p * 3]!;
    let dz = d.points[q * 3 + 1]! - d.points[p * 3 + 1]!;
    const len = Math.hypot(dx, dz) || 1;
    dx /= len;
    dz /= len;
    const x = d.points[i * 3]!;
    const z = d.points[i * 3 + 1]!;
    const ground = surface.at(x, z);
    const top = Math.max(d.points[i * 3 + 2]!, ground + 0.12);
    const bottom = d.bridge ? top - 1.7 : Math.min(surface.at(x - dz * half, z + dx * half), surface.at(x + dz * half, z - dx * half), top) - SINK;
    // Banks spread out at the foot.
    const foot = d.bridge ? half : half + Math.max(0, top - bottom - SINK) * 1.1;
    row.push([
      b.vertex(x - dz * half, top, z + dx * half), // right of travel
      b.vertex(x + dz * half, top, z - dx * half), // left of travel
      b.vertex(x - dz * foot, bottom, z + dx * foot),
      b.vertex(x + dz * foot, bottom, z - dx * foot),
    ]);
  }
  for (let i = 0; i + 1 < n; i++) {
    const [r0, l0, br0, bl0] = row[i]!;
    const [r1, l1, br1, bl1] = row[i + 1]!;
    const [x, z, , x1, z1] = d.points.subarray(i * 3) as unknown as [number, number, number, number, number];
    b.quad(r0, r1, l1, l0);
    if (seen(b.open, x, z, x1, z1)) b.quad(br0, br1, r1, r0);
    if (seen(b.open, x1, z1, x, z)) b.quad(bl1, bl0, l0, l1);
  }
}

export interface CityOptions {
  sectors: number;
  /** Draw far things first (needed where the far plane squeezes them to one depth) or near things first (faster). */
  farFirst: boolean;
  /** Freeway ribbons further than this from the campus terrain are left out. */
  deckReach: number;
}

export function buildCity(data: BackdropData, surface: Surface, o: CityOptions): CityChunk[] {
  const { open } = surface;
  const away = (x: number, z: number) => awayFrom(open, x, z);
  const items: { d: number; sector: number; add: (b: Builder) => void }[] = [];
  for (const box of data.boxes) items.push({ d: away(box.x, box.z), sector: sectorOf(box.x, box.z, open, o.sectors), add: (b) => addBox(b, box, surface) });
  for (const out of data.outlines) {
    let x = 0;
    let z = 0;
    const n = out.ring.length / 2;
    for (let i = 0; i < n; i++) {
      x += out.ring[i * 2]! / n;
      z += out.ring[i * 2 + 1]! / n;
    }
    items.push({ d: away(x, z), sector: sectorOf(x, z, open, o.sectors), add: (b) => addOutline(b, out, surface) });
  }
  for (const deck of data.decks) {
    const m = Math.floor(deck.points.length / 6) * 3;
    const x = deck.points[m]!;
    const z = deck.points[m + 1]!;
    const d = away(x, z);
    if (o.deckReach > 0 && d <= o.deckReach) items.push({ d, sector: sectorOf(x, z, open, o.sectors), add: (b) => addDeck(b, deck, surface) });
  }
  items.sort((a, b) => (o.farFirst ? b.d - a.d : a.d - b.d));
  const builders = Array.from({ length: o.sectors }, () => new Builder(open));
  for (const it of items) it.add(builders[it.sector]!);
  return builders.map((b) => b.finish()).filter((c) => c.indices.length > 0);
}
