/**
 * What tools/backdrop/build.py ships, decoded. Pure TypeScript, no three.js, so tests can read the same files.
 *
 * Buildings and trees are stored most visible first. A quality level is "the first N": `meta.tiers`.
 */
import type { QualityLevel } from '../../shared/types';

export interface Rect {
  minX: number;
  minZ: number;
  maxX: number;
  maxZ: number;
}

interface Section {
  offset: number;
  bytes: number;
  count: number;
  stride?: number;
}

/** Break points of the stretched colour map: world meters and texture coordinates. */
export type Warp = [world: number[], uv: number[]];

export interface Peak {
  name: string;
  bearingDeg: number;
  distanceKm: number;
  elevationM: number;
  angleDeg: number;
  meshAngleDeg: number;
  x: number;
  y: number;
  z: number;
}

export interface BackdropMeta {
  version: number;
  /** The detailed area, minX minZ maxX maxZ. Nothing here reaches into it. */
  inner: [number, number, number, number];
  city: [number, number, number, number];
  heightGrid: { x0: number; z0: number; cell: number; n: number };
  map: { x: Warp; z: Warp };
  hills: { d0: number; d1: number };
  streetsNear: number;
  tiers: Record<QualityLevel, { boxes: number; outlines: number; trees: number; lamps: number }>;
  sections: Record<string, Section>;
  /** Where streets leave the detailed area. */
  exits: { kind: string; name: string | null; side: string; width: number; x: number; z: number }[];
  report: { peaks: Peak[]; overlap: { withManifestOver1m2: number; insideDetailedArea: number } } & Record<string, unknown>;
}

/** A building that is a box, with an optional ridge along its local length. */
export interface Box {
  x: number;
  z: number;
  /** Direction of the ridge: (cos, sin) in (x, z). */
  angle: number;
  halfL: number;
  halfW: number;
  wall: number;
  rise: number;
  hip: boolean;
  style: number;
  /** 0xRRGGBB */
  wallColor: number;
  roofColor: number;
  seed: number;
}

/** A building that keeps its outline, or one volume of a tower. Ring is counter-clockwise seen from above. */
export interface Outline {
  ring: Float32Array;
  top: number;
  bottom: number;
  style: number;
  wallColor: number;
  roofColor: number;
  seed: number;
}

/** A freeway carriageway: x, z, deck height triples. */
export interface Deck {
  bridge: boolean;
  width: number;
  points: Float32Array;
}

export interface Street {
  width: number;
  points: Float32Array;
}

/** Packed little-endian records, 8 bytes each; read by trees.ts. */
export interface TreeRecords {
  view: DataView;
  count: number;
}

export interface HillMesh {
  /** x / 2 m, y * 10, z / 2 m */
  vertices: Int16Array;
  /** Painter's order seen from Tower Hall: far triangles first. */
  indices: Uint16Array;
}

export interface BackdropData {
  meta: BackdropMeta;
  heights: Int16Array;
  boxes: Box[];
  outlines: Outline[];
  decks: Deck[];
  streets: Street[];
  /** x0, z0, x1, z1, kind per line; kind 0 = double yellow, 1 = white lane line. Nearest to campus first. */
  lines: Float32Array;
  trees: TreeRecords;
  /** Street lamps, x and z in decimeters. */
  lamps: Int16Array;
  hills: HillMesh;
}

const rgb565 = (v: number): number => {
  const r = Math.round((((v >> 11) & 31) * 255) / 31);
  const g = Math.round((((v >> 5) & 63) * 255) / 63);
  const b = Math.round(((v & 31) * 255) / 31);
  return (r << 16) | (g << 8) | b;
};

export function decodeBackdrop(meta: BackdropMeta, bin: ArrayBuffer, quality: QualityLevel): BackdropData {
  if (meta.version !== 1) throw new Error(`backdrop.json: version ${meta.version} is not supported`);
  const view = new DataView(bin);
  const at = (name: string): Section => {
    const s = meta.sections[name];
    if (!s || s.offset + s.bytes > bin.byteLength) throw new Error(`backdrop.bin: section "${name}" is missing or cut off`);
    return s;
  };
  const tier = meta.tiers[quality];

  const boxes: Box[] = [];
  {
    const s = at('boxes');
    for (let i = 0; i < Math.min(tier.boxes, s.count); i++) {
      const o = s.offset + i * 18;
      boxes.push({
        x: view.getInt16(o, true) / 10,
        z: view.getInt16(o + 2, true) / 10,
        angle: (view.getUint16(o + 4, true) / 65535) * Math.PI,
        halfL: view.getUint8(o + 6) * 0.15,
        halfW: view.getUint8(o + 7) * 0.15,
        wall: view.getUint8(o + 8) / 10,
        rise: view.getUint8(o + 9) / 20,
        hip: (view.getUint8(o + 10) & 1) === 1,
        style: view.getUint8(o + 11),
        wallColor: rgb565(view.getUint16(o + 12, true)),
        roofColor: rgb565(view.getUint16(o + 14, true)),
        seed: view.getUint8(o + 16),
      });
    }
  }

  const points = (o: number, n: number, per: number): Float32Array => {
    const out = new Float32Array(n * per);
    for (let k = 0; k < out.length; k++) out[k] = view.getInt16(o + k * 2, true) / 10;
    return out;
  };

  const outlines: Outline[] = [];
  {
    const s = at('outlines');
    let o = s.offset;
    for (let i = 0; i < Math.min(tier.outlines, s.count); i++) {
      const n = view.getUint8(o);
      outlines.push({
        style: view.getUint8(o + 1),
        seed: view.getUint8(o + 2),
        top: view.getUint16(o + 4, true) / 10,
        bottom: view.getUint16(o + 6, true) / 10,
        wallColor: rgb565(view.getUint16(o + 8, true)),
        roofColor: rgb565(view.getUint16(o + 10, true)),
        ring: points(o + 12, n, 2),
      });
      o += 12 + n * 4;
    }
  }

  const decks: Deck[] = [];
  {
    const s = at('decks');
    let o = s.offset;
    for (let i = 0; i < s.count; i++) {
      const n = view.getUint8(o);
      decks.push({ bridge: view.getUint8(o + 1) === 1, width: view.getUint16(o + 2, true) / 10, points: points(o + 4, n, 3) });
      o += 4 + n * 6;
    }
  }

  const streets: Street[] = [];
  {
    const s = at('streets');
    let o = s.offset;
    for (let i = 0; i < s.count; i++) {
      const n = view.getUint8(o);
      streets.push({ width: view.getUint16(o + 2, true) / 10, points: points(o + 4, n, 2) });
      o += 4 + n * 4;
    }
  }

  const sl = at('lines');
  const lines = new Float32Array(sl.count * 5);
  for (let i = 0; i < sl.count; i++) {
    const o = sl.offset + i * 10;
    for (let k = 0; k < 4; k++) lines[i * 5 + k] = view.getInt16(o + k * 2, true) / 10;
    lines[i * 5 + 4] = view.getUint16(o + 8, true);
  }

  const st = at('trees');
  const sm = at('lamps');
  const sh = at('heights');
  const level = quality === 'high' ? 'high' : 'low';
  const sv = at(`hills_${level}_vertices`);
  const si = at(`hills_${level}_triangles`);
  return {
    meta,
    heights: new Int16Array(bin.slice(sh.offset, sh.offset + sh.bytes)),
    boxes,
    outlines,
    decks,
    streets,
    lines,
    trees: { view: new DataView(bin, st.offset, st.bytes), count: Math.min(tier.trees, st.count) },
    lamps: new Int16Array(bin.slice(sm.offset, sm.offset + Math.min(tier.lamps, sm.count) * 4)),
    hills: {
      vertices: new Int16Array(bin.slice(sv.offset, sv.offset + sv.bytes)),
      indices: new Uint16Array(bin.slice(si.offset, si.offset + si.bytes)),
    },
  };
}
