/**
 * One garage as data: what stands where (public/data/garage/<name>.json, written by blender/landmarks/parking_garages/light.mjs)
 * and the light that was worked out for it. The data answers without any of the pictures: ids, floors, bays, lamps, signs.
 *
 * Grid: u, v in meters on the plan, z above the anchor's height. A bay's id is its row plus two digits ("L2.B07").
 */
import { DataTexture, Data3DTexture, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, NearestFilter, NoColorSpace, RGBAFormat, type Texture, UnsignedByteType } from 'three';
import type { AppContext } from '../app/context';
import { inflateRaw } from '../stream/inflate';

export type LampState = 'on' | 'dim' | 'out' | 'flicker';

export interface GarageLamp { id: string; level: number; kind: 'strip' | 'round'; u: number; v: number; z: number; along: 'u' | 'v'; length: number; power: number; state: LampState }
export interface GarageSign { id: string; level: number; kind: 'sign' | 'box'; u: number; v: number; z: number; face: [number, number]; w: number; h: number; text: string; color: string; ink: string; lit: number }
export interface GarageColumn { id: string; level: number; u: number; v: number; z: number; a: number; b: number; h: number; side: -1 | 0 | 1; text: string; color: string }
export interface GarageFloor { id: string; level: number; kind: 'deck' | 'ramp'; u: [number, number]; v: [number, number]; z: [number, number]; axis: 'u' | 'v' }
/** A row of bays. Bay i: middle of its open end = from + step * (i + 0.5), a car drives in along `into`. `spots[i]`: number of the parked cars' space, -1 = none. */
export interface GarageRow { id: string; level: number; from: [number, number]; step: [number, number]; into: [number, number]; spots: number[] }

export interface GarageData {
  building: string;
  name: string;
  anchor: [number, number, number];
  turn: number;
  levels: { id: string; name: string; color: string }[];
  bounds: [number, number, number, number];
  towers: [number, number, number, number][];
  /** Car openings: middle of the opening at the edge of the deck, and the way out. */
  gates: { id: string; u: number; v: number; out: [number, number]; width: number }[];
  floors: GarageFloor[];
  rows: GarageRow[];
  lamps: GarageLamp[];
  posts: { id: string; u: number; v: number; z: number; height: number; heads: number }[];
  signs: GarageSign[];
  columns: GarageColumn[];
  arrows: { id: string; u: number; v: number; z: number; to: [number, number] }[];
  light: {
    map: { size: [number, number]; gutter: number; lamps: { cols: number; tile: [number, number]; max: number; lens: number }; day: { cols: number; tile: [number, number]; top: number; max: number } };
    air: { box: [number, number, number, number]; size: [nu: number, nv: number, layers: number, levels: number]; lampMax: number; dayMax: number; bytes: number; decks: [number, number] };
    seen: { size: [number, number, number]; bits: string };
    sign: { cell: number; across: number; size: [number, number]; pad: number; glyphs: Record<string, [number, number]> };
    shade: { near: [number, number]; far: [number, number] };
  };
}

/** World to grid. */
export function toGrid(d: GarageData, x: number, y: number, z: number): [u: number, v: number, z: number] {
  const [s, c] = [Math.sin(d.turn), Math.cos(d.turn)];
  const [dx, dz] = [x - d.anchor[0], z - d.anchor[2]];
  return [dx * s - dz * c, -dx * c - dz * s, y - d.anchor[1]];
}

/** Grid to world, on the plan. */
export function toWorld(d: GarageData, u: number, v: number): [x: number, z: number] {
  const [s, c] = [Math.sin(d.turn), Math.cos(d.turn)];
  return [d.anchor[0] + u * s - v * c, d.anchor[2] - u * c - v * s];
}

/** In the joint between two halves of a garage there is no deck: such a point counts to the side it is closest to. */
const JOINT = 0.13;
const ASIDE = [[0, 0], [0, JOINT], [0, -JOINT], [JOINT, 0], [-JOINT, 0]] as const;

/** Heights of all decks over a point, lowest first. Empty outside the building. */
export function deckHeights(d: GarageData, u: number, v: number): number[] {
  const [u0, u1, v0, v1] = d.bounds;
  const out: number[] = [];
  if (u < u0 - 0.01 || u > u1 + 0.01 || v < v0 - 0.01 || v > v1 + 0.01) return out;
  for (const [du, dv] of ASIDE) {
    const p = Math.max(u0, Math.min(u1 - 1e-6, u + du));
    const q = Math.max(v0, Math.min(v1 - 1e-6, v + dv));
    for (const f of d.floors) {
      if (p < f.u[0] || p >= f.u[1] || q < f.v[0] || q >= f.v[1]) continue;
      const [a, x] = f.axis === 'u' ? [f.u, p] : [f.v, q];
      out.push(f.z[0] + ((f.z[1] - f.z[0]) * (x - a[0])) / (a[1] - a[0]));
    }
    if (out.length) break;
  }
  return out.sort((a, b) => a - b);
}

/** The level a point is on (0 = lowest), -1 outside or below. */
export function levelAt(d: GarageData, u: number, v: number, z: number): number {
  const h = deckHeights(d, u, v);
  let k = -1;
  while (k + 1 < h.length && h[k + 1]! <= z + 0.2) k++;
  return k;
}

/** Levels with something in view from here, one bit each. All of them when standing outside or on no deck. */
export function levelsSeen(d: GarageData, bits: Uint8Array, u: number, v: number, z: number): number {
  const all = (1 << d.levels.length) - 1;
  const [u0, u1, v0, v1] = d.bounds;
  if (u <= u0 || u >= u1 || v <= v0 || v >= v1) return all;
  const k = levelAt(d, u, v, z);
  if (k < 0) return all;
  const [nu, nv] = d.light.seen.size;
  const [i, j] = [Math.min(nu - 1, Math.floor(((u - u0) / (u1 - u0)) * nu)), Math.min(nv - 1, Math.floor(((v - v0) / (v1 - v0)) * nv))];
  return bits[(k * nv + j) * nu + i]! | (1 << k);
}

export function seenBits(d: GarageData): Uint8Array {
  return Uint8Array.from(atob(d.light.seen.bits), (c) => c.charCodeAt(0));
}

export interface GaragePictures {
  map: Texture;
  sign: Texture;
  air: Data3DTexture;
  decks: DataTexture;
  bytes: number;
  dispose(): void;
}

/** The baked light and the letters. About 12 MB on the graphics card. */
export async function loadPictures(app: AppContext, d: GarageData): Promise<GaragePictures> {
  const { parsePicture } = await import('../app/gltf');
  let bytes = 0;
  const picture = async (file: string, levels: number): Promise<Texture> => {
    const t = await parsePicture(await app.assets.buffer(`textures/garage/${file}`), app.renderer);
    // Smaller versions than these would mix neighbouring floors.
    if (t.mipmaps && t.mipmaps.length > levels) t.mipmaps.length = levels;
    t.colorSpace = NoColorSpace;
    t.magFilter = LinearFilter;
    t.minFilter = (t.mipmaps?.length ?? 0) > 1 ? LinearMipmapLinearFilter : LinearFilter;
    t.anisotropy = Math.min(4, app.settings.anisotropy);
    t.needsUpdate = true;
    for (const m of (t.mipmaps ?? []) as unknown as { data: Uint8Array }[]) bytes += m.data.byteLength;
    return t;
  };
  const [map, sign, raw] = await Promise.all([
    picture(`${d.name}_light.ktx2`, 4),
    picture('signs.ktx2', 5),
    app.assets.buffer(`textures/garage/${d.name}_air.bin`).then((b) => inflateRaw(new Uint8Array(b), d.light.air.bytes)),
  ]);
  if (raw.byteLength !== d.light.air.bytes) throw new Error(`${d.name}_air.bin holds ${raw.byteLength} bytes, not ${d.light.air.bytes}`);
  const [nu, nv, layers, levels] = d.light.air.size;
  const cells = nu * nv * layers * levels * 3 * 4;
  // Stored channel by channel, in half steps, each dot as the difference to the one before it in its row.
  const dots = new Uint8Array(cells);
  for (let c = 0, i = 0; c < 4; c++) {
    for (let o = c; o < cells; ) {
      let x = 0;
      for (let u = 0; u < nu; u++, o += 4) {
        x = (x + raw[i++]!) & 255;
        dots[o] = Math.min(255, x * 2);
      }
    }
  }
  const air = new Data3DTexture(dots, nu, nv, layers * levels * 3);
  air.format = RGBAFormat;
  air.type = UnsignedByteType;
  air.minFilter = air.magFilter = LinearFilter;
  air.needsUpdate = true;
  const [du, dv] = d.light.air.decks;
  const decks = new DataTexture(new Uint16Array(raw.slice(cells).buffer as ArrayBuffer), du, dv * 2, RGBAFormat, HalfFloatType);
  decks.minFilter = decks.magFilter = NearestFilter;
  decks.needsUpdate = true;
  bytes += raw.byteLength;
  return {
    map, sign, air, decks, bytes,
    dispose: () => {
      for (const t of [map, sign, air, decks]) t.dispose();
    },
  };
}
