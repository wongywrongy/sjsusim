/**
 * Facade kit output -> tile data: many buildings merged into few draws. Pure TypeScript, no three.js: the builder runs
 * it in Node, and the generate worker runs it in the browser for a building the tiles don't have.
 *
 *   lod 0  one draw per material family, exactly as the facade kit draws them
 *   lod 1  every opaque family drawn as plain paint: at that distance the textures have averaged out to their tint,
 *          so a whole tile is two or three draws (paint, glass, dark openings)
 *   far    one draw per tile. The kit leaves the windows out at lod 2, so the walls take the mean colour of wall and
 *          glass that lod 1 has, and a street keeps its brightness when it changes over.
 */
import type { MeshPart, XYZ } from '../../shared/types';
import { type Family, type MaterialDef, materialDef } from '../facade/core/palette';
import { type Chunk, MAX_VERTICES, type Part, STEPS, type Tile, linearToSrgb, srgbToLinear } from './format';
import { hash01 } from './hash';

/** Draw order and numbering of the families. Same as FAMILIES in facade/three/adapter.ts (a test compares them). */
export const FAMILY_ORDER: readonly Family[] = ['brick', 'concrete', 'stucco', 'siding', 'shingle', 'tile', 'gravel', 'metal', 'paint', 'glass', 'void'];
/** Same as FAMILY_ROUGHNESS there. */
export const ROUGHNESS: Readonly<Record<Family, number>> = {
  brick: 0.92, concrete: 0.9, stucco: 0.94, siding: 0.72, shingle: 0.95, tile: 0.82, gravel: 0.96, metal: 0.5, paint: 0.6, glass: 0.07, void: 1,
};
const PAINT = FAMILY_ORDER.indexOf('paint');
/** Windows. Theirs is the only shadow that can be switched off (shadow.ts). */
export const GLASS_GROUP = FAMILY_ORDER.indexOf('glass');

/** Mean of the shader's own pattern where it is not 1: lap siding shadows itself, so do the seams of sheet metal. */
const PATTERN_MEAN: Partial<Record<Family, number>> = { siding: 0.93, metal: 0.96 };

/** What a window looks like from far off by day, as a linear colour: a dark room behind a reflection of the sky. */
const FAR_GLASS = [0.14, 0.17, 0.2] as const;
const FAR_VOID = [0.03, 0.03, 0.033] as const;

export interface PackBuilding {
  id: string;
  anchor: XYZ;
  parts: MeshPart[];
  /** Far file: the tile this building belongs to. */
  tile?: number;
  /** Far file: from `facadeMix` on the lod 1 parts. */
  mix?: FacadeMix | null;
}

/** How much of a building's upright faces is openings, and their mean colour (linear). */
export interface FacadeMix {
  share: number;
  color: [number, number, number];
}

/** Brightness of one building, so that neighbours in the same colour don't match exactly. */
export const gainOf = (id: string): number => 0.93 + 0.14 * hash01(id);
export const randomOf = (id: string): number => Math.floor(hash01(`${id}:rooms`) * 256);

const byte = (v: number): number => (v <= 0 ? 0 : v >= 1 ? 255 : Math.round(v * 255));

interface Source {
  building: number;
  key: string;
  group: number;
  part: MeshPart;
  anchor: XYZ;
  style: Pick<Part, 'tint' | 'roughness' | 'metalness' | 'kind' | 'grime'>;
}

/** Area of a part's upright faces, and of all its faces. */
export function areas(p: MeshPart): { upright: number; all: number } {
  let upright = 0;
  let all = 0;
  const { positions: q, indices: ix } = p;
  for (let i = 0; i < ix.length; i += 3) {
    const a = ix[i]! * 3;
    const b = ix[i + 1]! * 3;
    const c = ix[i + 2]! * 3;
    const ux = q[b]! - q[a]!;
    const uy = q[b + 1]! - q[a + 1]!;
    const uz = q[b + 2]! - q[a + 2]!;
    const vx = q[c]! - q[a]!;
    const vy = q[c + 1]! - q[a + 1]!;
    const vz = q[c + 2]! - q[a + 2]!;
    const nx = uy * vz - uz * vy;
    const ny = uz * vx - ux * vz;
    const nz = ux * vy - uy * vx;
    const area = Math.hypot(nx, ny, nz) / 2;
    all += area;
    if (Math.abs(ny) < area) upright += area;
  }
  return { upright, all };
}

/** Take lod 1: there the walls are cut around flush panes, so the areas add up to the facade. */
export function facadeMix(parts: MeshPart[]): FacadeMix | null {
  let wall = 0;
  let open = 0;
  const color: [number, number, number] = [0, 0, 0];
  for (const p of parts) {
    const family = materialDef(p.material).family;
    const { upright } = areas(p);
    if (family !== 'glass' && family !== 'void') {
      wall += upright;
      continue;
    }
    open += upright;
    const c = family === 'glass' ? FAR_GLASS : FAR_VOID;
    for (let i = 0; i < 3; i++) color[i]! += c[i]! * upright;
  }
  return open > 0 ? { share: open / (open + wall), color: [color[0] / open, color[1] / open, color[2] / open] } : null;
}

function tintOf(def: MaterialDef, gain: number, factor: number): [number, number, number] {
  const out: [number, number, number] = [0, 0, 0];
  for (let i = 0; i < 3; i++) {
    const c = byte((((def.color >> (16 - 8 * i)) & 255) / 255) * gain);
    out[i] = factor === 1 ? c : linearToSrgb(srgbToLinear(c) * factor);
  }
  return out;
}

function sourcesOf(b: PackBuilding, building: number, lod: 0 | 1 | 2): Source[] {
  const gain = gainOf(b.id);
  const mix = lod === 2 ? (b.mix ?? null) : null;

  return b.parts.map((part) => {
    const def = materialDef(part.material);
    const f = def.family;
    const see = f === 'glass' || f === 'void';
    const plain = lod > 0 && !see;
    let tint = tintOf(def, see ? 1 : gain, plain ? (PATTERN_MEAN[f] ?? 1) : 1);
    let kind = Math.max(0, Math.min(255, Math.round(def.interior ?? 0)));
    let roughness = byte(def.roughness ?? ROUGHNESS[f]);
    let metalness = byte(def.metalness ?? 0);
    if (lod === 2) {
      if (see) {
        // One draw per tile means one material, so far glass (skylights, all-glass blocks) is a dark plain surface.
        const c = f === 'glass' ? FAR_GLASS : FAR_VOID;
        tint = [linearToSrgb(c[0]), linearToSrgb(c[1]), linearToSrgb(c[2])];
        roughness = byte(0.35);
        metalness = 0;
      } else if (mix) {
        const a = areas(part);
        if (a.all > 0 && a.upright > a.all / 2) {
          tint = tint.map((c, i) => linearToSrgb(srgbToLinear(c) * (1 - mix.share) + mix.color[i]! * mix.share)) as [number, number, number];
        }
      }
      kind = 0;
    }
    const group = lod === 2 ? (b.tile ?? 0) : plain ? PAINT : FAMILY_ORDER.indexOf(f);
    return { building, key: part.material, group, part, anchor: b.anchor, style: { tint, roughness, metalness, kind, grime: plain && f !== 'paint' } };
  });
}

interface Piece {
  source: Source;
  /** Vertices taken from the source part, ascending. */
  used: Uint32Array;
  /** Into `used`. */
  indices: Uint32Array;
}

/** Merge buildings into chunks. Same input, same output: nothing here depends on time, locale or object identity. */
export function packTile(buildings: PackBuilding[], lod: 0 | 1 | 2, origin: readonly [number, number, number]): Tile {
  const step = STEPS[lod];
  const sources: Source[] = [];
  buildings.forEach((b, i) => {
    for (const s of sourcesOf(b, i, lod)) if (s.part.indices.length > 0) sources.push(s);
  });
  // Glass comes last in a tile, so the shadow of a building without its glass takes few draws (mesh.ts).
  const rank = (s: Source): number => (lod < 2 && s.group === GLASS_GROUP ? FAMILY_ORDER.length : s.group);
  sources.sort((a, b) => rank(a) - rank(b) || a.building - b.building || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));

  const chunks: Chunk[] = [];
  let pieces: Piece[] = [];
  let room = MAX_VERTICES;
  const flush = (): void => {
    if (pieces.length > 0) chunks.push(buildChunk(pieces, step, origin));
    pieces = [];
    room = MAX_VERTICES;
  };

  for (const source of sources) {
    const { part, anchor } = source;
    const ix = part.indices;
    const n = part.positions.length / 3;
    // Triangles that rounding has flattened to a line are dropped here, so they never reach the GPU.
    const q = new Int32Array(part.positions.length);
    for (let i = 0; i < q.length; i++) q[i] = Math.round((part.positions[i]! + anchor[i % 3]! - origin[i % 3]!) * step);
    const same = (a: number, b: number): boolean => q[a * 3] === q[b * 3] && q[a * 3 + 1] === q[b * 3 + 1] && q[a * 3 + 2] === q[b * 3 + 2];

    let at = 0;
    while (at < ix.length) {
      const slot = new Int32Array(n).fill(-1);
      const tris: number[] = [];
      let used = 0;
      for (; at < ix.length; at += 3) {
        const a = ix[at]!;
        const b = ix[at + 1]!;
        const c = ix[at + 2]!;
        if (same(a, b) || same(b, c) || same(a, c)) continue;
        const fresh = (slot[a] === -1 ? 1 : 0) + (slot[b] === -1 ? 1 : 0) + (slot[c] === -1 ? 1 : 0);
        if (used + fresh > room) break;
        used += fresh;
        slot[a] = slot[b] = slot[c] = 0;
        tris.push(a, b, c);
      }
      if (tris.length > 0) {
        const list = new Uint32Array(used);
        let k = 0;
        for (let i = 0; i < n; i++) {
          if (slot[i] === -1) continue;
          slot[i] = k;
          list[k++] = i;
        }
        pieces.push({ source, used: list, indices: Uint32Array.from(tris, (v) => slot[v]!) });
        room -= used;
      }
      if (at < ix.length) flush();
    }
  }
  flush();
  return { step, origin, buildings: buildings.map((b) => ({ id: b.id, random: randomOf(b.id) })), chunks };
}

function buildChunk(pieces: Piece[], step: number, origin: readonly [number, number, number]): Chunk {
  let n = 0;
  let m = 0;
  for (const p of pieces) {
    n += p.used.length;
    m += p.indices.length;
  }
  const positions = new Int32Array(n * 3);
  const normals = new Int8Array(n * 3);
  const uvs = new Int32Array(n * 2);
  const ao = new Uint8Array(n);
  const indices = new Uint16Array(m);
  const parts: Part[] = [];
  let v = 0;
  let t = 0;
  for (const { source, used, indices: ix } of pieces) {
    const { part, anchor, style } = source;
    for (let i = 0; i < used.length; i++) {
      const s = used[i]!;
      const d = v + i;
      for (let a = 0; a < 3; a++) {
        positions[d * 3 + a] = Math.round((part.positions[s * 3 + a]! + anchor[a]! - origin[a]!) * step);
        normals[d * 3 + a] = Math.round(part.normals[s * 3 + a]! * 127);
      }
      uvs[d * 2] = Math.round(part.uvs[s * 2]! * step);
      uvs[d * 2 + 1] = Math.round(part.uvs[s * 2 + 1]! * step);
      ao[d] = part.ao ? byte(part.ao[s]!) : 255;
    }
    for (let i = 0; i < ix.length; i++) indices[t + i] = v + ix[i]!;
    parts.push({ building: source.building, group: source.group, ...style, vertexCount: used.length, indexCount: ix.length });
    v += used.length;
    t += ix.length;
  }
  return { parts, positions, normals, uvs, ao, indices };
}
