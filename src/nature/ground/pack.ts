/**
 * The finished ground mesh as files: what labs/nature/tools/build-ground.ts writes and the ground system reads.
 * Pure (no three.js, no Node), so the same code packs in Node and unpacks in the browser.
 *
 *   models/nature/ground/ground.json   GroundIndex: what there is, and what it was built from
 *   models/nature/ground/c<ix>_<iz>.bin  one chunk, raw deflate of the layout below
 *
 * A chunk is stored as whole numbers in byte planes, each a running difference, which deflate shrinks to
 * about a quarter of the float arrays: x and z in steps of 4 mm from the chunk's corner, y in millimeters
 * above `yBase`. Snapping to 4 mm keeps the mesh closed: a position shared by two surfaces or by two
 * chunks snaps to the same place in both, because both count from the same world grid.
 *
 *   uint32 x 4          "GND1", vertices, triangles, 0
 *   vertices x 2 bytes  x: low bytes of the zigzag differences, then the high bytes
 *   vertices x 2        z, the same
 *   vertices x 2        y, the same
 *   vertices x 3        normal x, normal y, normal z (signed bytes, differences)
 *   vertices x 3        surface id, edge weight, flags
 *   triangles x 3 x 3   indices: zigzag differences, low, middle and high bytes
 *   triangles           surface id per triangle (255: a face nobody stands on)
 */
import type { ContextIndex } from './context';
import type { StepsSpec } from './classify';
import type { Bounds } from './classify';
import type { GroundChunk, GroundMesh } from './mesh';

export const GROUND_DIR = 'models/nature/ground/';
export const GROUND_INDEX = `${GROUND_DIR}ground.json`;
export const GROUND_FORMAT = 1;
const MAGIC = 0x31444e47; // "GND1"

export interface GroundIndexChunk {
  ix: number;
  iz: number;
  file: string;
  /** Bytes of the file, and of what it unpacks to. */
  bytes: number;
  raw: number;
  vertices: number;
  triangles: number;
  min: [number, number, number];
  max: [number, number, number];
  /** Folder of the file when it is not GROUND_DIR. Set in the game only (system.ts withCorner), never in ground.json. */
  dir?: string;
}

export interface GroundIndex {
  format: number;
  /** Hash of everything the ground was built from (data files, options, builder code). */
  source: string;
  /** Size in bytes of each data file it was built from. The game compares these with the files it is served. */
  inputs: Record<string, number>;
  bounds: Bounds;
  chunkSize: number;
  /** Meters per step of x and z, and of y; y counts from `yBase`. */
  step: number;
  yStep: number;
  yBase: number;
  /** Bearing of the street grid in radians: paving joints and mowing stripes follow it. */
  gridAngle: number;
  triangles: number;
  vertices: number;
  trianglesBySurf: number[];
  cells: number;
  tolerance: number;
  unrestored: number;
  flights: StepsSpec[];
  chunks: GroundIndexChunk[];
  /** The context map (context.ts), when one was baked. A ground without it looks as before. */
  context?: ContextIndex;
}

export interface PackGrid {
  /** World x and z of the chunk's corner (bounds.min + index * chunkSize). */
  x0: number;
  z0: number;
  step: number;
  yStep: number;
  yBase: number;
}

/** Positions may stand this far outside their chunk's square (curb faces on a chunk edge) and still fit. */
const PACK_MARGIN = 2;

/** Steps of the pack grid in meters: 4 mm across, 1 mm up. */
export const PACK_STEP = 0.004;
export const PACK_Y_STEP = 0.001;

/** The grid a mesh is packed on: `yBase` sits a meter under its lowest point. */
export function packFrame(mesh: Pick<GroundMesh, 'chunks' | 'bounds' | 'chunkSize'>): Pick<GroundIndex, 'bounds' | 'chunkSize' | 'step' | 'yStep' | 'yBase'> {
  let minY = Infinity;
  for (const c of mesh.chunks) minY = Math.min(minY, c.min[1]);
  return { bounds: mesh.bounds, chunkSize: mesh.chunkSize, step: PACK_STEP, yStep: PACK_Y_STEP, yBase: Math.floor(Number.isFinite(minY) ? minY : 0) - 1 };
}

/** The grid of chunk (ix, iz). Every chunk counts in whole steps from the same world origin, so shared edges stay shared. */
export function packGrid(index: Pick<GroundIndex, 'bounds' | 'chunkSize' | 'step' | 'yStep' | 'yBase'>, ix: number, iz: number): PackGrid {
  return {
    x0: index.bounds.minX + ix * index.chunkSize - PACK_MARGIN,
    z0: index.bounds.minZ + iz * index.chunkSize - PACK_MARGIN,
    step: index.step,
    yStep: index.yStep,
    yBase: index.yBase,
  };
}

const zig = (d: number): number => (d << 1) ^ (d >> 31);
const unzig = (u: number): number => (u >>> 1) ^ -(u & 1);

export function packedLength(vertices: number, triangles: number): number {
  return 16 + vertices * 12 + triangles * 10;
}

/** The chunk as bytes, before deflate. Throws when a position does not fit the grid. */
export function packChunk(c: GroundChunk, g: PackGrid): Uint8Array {
  const nv = c.positions.length / 3;
  const nt = c.indices.length / 3;
  const out = new Uint8Array(packedLength(nv, nt));
  new DataView(out.buffer).setUint32(0, MAGIC, true);
  new DataView(out.buffer).setUint32(4, nv, true);
  new DataView(out.buffer).setUint32(8, nt, true);
  let o = 16;
  const plane16 = (axis: number, origin: number, step: number): void => {
    let prev = 0;
    for (let i = 0; i < nv; i++) {
      const q = Math.round((c.positions[i * 3 + axis]! - origin) / step);
      if (q < 0 || q > 65535) throw new Error(`ground chunk ${c.ix},${c.iz}: ${'xyz'[axis]} = ${c.positions[i * 3 + axis]} does not fit 16 bits at ${step} m`);
      // the difference wraps to 16 bits before it is folded, so any jump across the chunk survives
      const u = zig(((q - prev) << 16) >> 16) & 0xffff;
      prev = q;
      out[o + i] = u & 255;
      out[o + nv + i] = u >>> 8;
    }
    o += nv * 2;
  };
  plane16(0, g.x0, g.step);
  plane16(2, g.z0, g.step);
  plane16(1, g.yBase, g.yStep);
  for (let k = 0; k < 3; k++) {
    let prev = 0;
    for (let i = 0; i < nv; i++) {
      const v = c.normals[i * 4 + k]!;
      out[o + i] = (v - prev) & 255;
      prev = v;
    }
    o += nv;
  }
  for (let k = 0; k < 3; k++) {
    for (let i = 0; i < nv; i++) out[o + i] = c.surf[i * 4 + k]!;
    o += nv;
  }
  const ni = nt * 3;
  let prev = 0;
  for (let i = 0; i < ni; i++) {
    const v = c.indices[i]!;
    const u = zig(v - prev);
    prev = v;
    if (u > 0xffffff) throw new Error(`ground chunk ${c.ix},${c.iz}: an index jump of ${u} does not fit 24 bits`);
    out[o + i] = u & 255;
    out[o + ni + i] = (u >>> 8) & 255;
    out[o + 2 * ni + i] = u >>> 16;
  }
  o += ni * 3;
  out.set(c.triSurf, o);
  return out;
}

/** The chunk as the builder would have made it, with every position on the pack grid. */
export function unpackChunk(bytes: Uint8Array, info: Pick<GroundIndexChunk, 'ix' | 'iz' | 'min' | 'max'>, g: PackGrid): GroundChunk {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (bytes.byteLength < 16 || view.getUint32(0, true) !== MAGIC) throw new Error('not a ground chunk');
  const nv = view.getUint32(4, true);
  const nt = view.getUint32(8, true);
  if (bytes.byteLength !== packedLength(nv, nt)) throw new Error(`ground chunk is ${bytes.byteLength} bytes, expected ${packedLength(nv, nt)}`);
  const positions = new Float32Array(nv * 3);
  const normals = new Int8Array(nv * 4);
  const surf = new Uint8Array(nv * 4);
  const indices = new Uint32Array(nt * 3);
  let o = 16;
  const plane16 = (axis: number, origin: number, step: number): void => {
    let q = 0;
    for (let i = 0; i < nv; i++) {
      q += unzig(bytes[o + i]! | (bytes[o + nv + i]! << 8));
      // differences were kept to 16 bits: wrap the same way
      q &= 0xffff;
      positions[i * 3 + axis] = origin + q * step;
    }
    o += nv * 2;
  };
  plane16(0, g.x0, g.step);
  plane16(2, g.z0, g.step);
  plane16(1, g.yBase, g.yStep);
  for (let k = 0; k < 3; k++) {
    let v = 0;
    for (let i = 0; i < nv; i++) {
      v = (v + bytes[o + i]!) & 255;
      normals[i * 4 + k] = v > 127 ? v - 256 : v;
    }
    o += nv;
  }
  for (let k = 0; k < 3; k++) {
    for (let i = 0; i < nv; i++) surf[i * 4 + k] = bytes[o + i]!;
    o += nv;
  }
  const ni = nt * 3;
  let v = 0;
  for (let i = 0; i < ni; i++) {
    v += unzig(bytes[o + i]! | (bytes[o + ni + i]! << 8) | (bytes[o + 2 * ni + i]! << 16));
    indices[i] = v;
  }
  o += ni * 3;
  const triSurf = bytes.slice(o, o + nt);
  return { ix: info.ix, iz: info.iz, min: [...info.min], max: [...info.max], positions, normals, surf, indices, triSurf };
}

/** Snap a built chunk to the pack grid in place, so that what is built in the browser and what is unpacked agree. */
export function snapChunk(c: GroundChunk, g: PackGrid): void {
  const p = c.positions;
  for (let i = 0; i < p.length; i += 3) {
    p[i] = g.x0 + Math.round((p[i]! - g.x0) / g.step) * g.step;
    p[i + 1] = g.yBase + Math.round((p[i + 1]! - g.yBase) / g.yStep) * g.yStep;
    p[i + 2] = g.z0 + Math.round((p[i + 2]! - g.z0) / g.step) * g.step;
  }
}
