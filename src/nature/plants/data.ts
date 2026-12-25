/**
 * public/data/plants.json as arrays, and as the small texture the shaders read. Pure TypeScript.
 * The file is written by blender/nature/plants/place/place.py; its format is described there and in `PlantFile`.
 */

/** In the order of the file. The number of a kind is its place here (four bits: 16 at most); from `cover` on they are flat patches. */
export const KINDS = ['privet', 'blossom', 'laurel', 'rose', 'hedge', 'agapanthus', 'grass', 'paradise', 'ball', 'box', 'fan', 'cover', 'ivy', 'carpet', 'climber'] as const;
export type Kind = (typeof KINDS)[number];
export const SHAPES = ['bush', 'arch', 'hedge', 'patch', 'tuft', 'paradise', 'ball', 'fanpalm'] as const;
export type Shape = (typeof SHAPES)[number];

export const HEDGE = KINDS.indexOf('hedge');
export const CLIMBER = KINDS.indexOf('climber');

export interface KindLook {
  shape: Shape;
  /** Place of its leaves on the twig sheet. */
  species: number;
  /** Straw-colored blades instead of green ones. */
  reed?: boolean;
  /** Next to the pictures, linear. */
  tone: readonly [number, number, number];
  /** Flower colors (numbers into FLOWERS) that turn up in this kind, 0 = none. */
  flowers: readonly number[];
  /** Meters over which neighbours have the same flowers. */
  group: number;
}

/** Linear colors of petals, which are white in the pictures. 0 = this plant has no flowers. */
export const FLOWERS: readonly (readonly [number, number, number])[] = [
  [1, 1, 1], [1, 1, 1], [0.95, 0.42, 0.55], [0.62, 0.03, 0.045], [0.30, 0.32, 0.95], [1, 0.78, 0.22], [0.90, 0.66, 0.70], [0.62, 0.70, 1.1],
];

export const LOOKS: Record<Kind, KindLook> = {
  privet: { shape: 'bush', species: 0, tone: [0.95, 0.95, 0.95], flowers: [0], group: 1 },
  blossom: { shape: 'bush', species: 1, tone: [0.95, 0.92, 0.9], flowers: [1, 6, 1, 2], group: 14 },
  laurel: { shape: 'arch', species: 2, tone: [1.05, 1.0, 0.95], flowers: [0], group: 1 },
  rose: { shape: 'arch', species: 1, tone: [1.05, 0.95, 0.95], flowers: [3, 2, 1, 5, 3, 6], group: 2.4 },
  hedge: { shape: 'hedge', species: 0, tone: [1.0, 1.0, 0.95], flowers: [0], group: 1 },
  agapanthus: { shape: 'tuft', species: 0, tone: [1, 1, 1], flowers: [0, 4, 0, 0, 7, 0, 1], group: 0 },
  grass: { shape: 'tuft', species: 0, reed: true, tone: [1, 1, 1], flowers: [0], group: 1 },
  paradise: { shape: 'paradise', species: 0, tone: [1, 1, 1], flowers: [0], group: 1 },
  ball: { shape: 'ball', species: 0, tone: [1.02, 1.0, 0.92], flowers: [0], group: 1 },
  box: { shape: 'ball', species: 1, tone: [0.92, 0.92, 0.92], flowers: [6, 2, 6, 1], group: 12 },
  fan: { shape: 'fanpalm', species: 0, tone: [1, 1, 1], flowers: [0], group: 1 },
  cover: { shape: 'patch', species: 0, tone: [1.1, 1.08, 1.0], flowers: [0], group: 1 },
  ivy: { shape: 'patch', species: 3, tone: [1.0, 1.0, 1.0], flowers: [0], group: 1 },
  carpet: { shape: 'patch', species: 1, tone: [0.95, 0.95, 0.9], flowers: [3, 2, 1, 3, 4], group: 7 },
  climber: { shape: 'patch', species: 3, tone: [1.0, 1.0, 0.95], flowers: [0], group: 1 },
};

/** One kind in the file: x, z as steps in centimeters; h, w, y in units of 2 cm; turn in degrees. */
export interface PlantColumns {
  x: number[];
  z: number[];
  h: number[];
  w: number[];
  turn?: number[];
  /** Hedges: thickness. Climbers: height of the patch above the ground. */
  y?: number[];
}
export interface PlantFile {
  version: number;
  plants: Record<string, PlantColumns>;
  mulch: { cell: number; minX: number; minZ: number; rows: string[] };
  walls?: SeatWall[];
}

/** A low concrete wall: from, to; steps of [width, height], the first one along the line, the others to its right. */
export interface SeatWall {
  line: [[number, number], [number, number]];
  steps: [number, number][];
}

export interface PlantTable {
  count: number;
  kind: Uint8Array;
  x: Float32Array;
  z: Float32Array;
  /** Ground at its foot. Filled in once the ground is known. */
  y: Float32Array;
  h: Float32Array;
  /** Width; for a hedge the length of the piece. */
  w: Float32Array;
  /** Hedges: thickness. Climbers: height above the ground. */
  extra: Float32Array;
  yaw: Float32Array;
  /** Flower (3 bits), shade (5), warmth (4), phase (4). */
  look: Uint16Array;
}

/** 0..1 from a place and a number: the same plant looks the same in every session. */
export function chance(x: number, z: number, salt: number): number {
  let h = Math.imul(Math.round(x * 100) | 0, 0x27d4eb2d) ^ Math.imul(Math.round(z * 100) | 0, 0x165667b1) ^ Math.imul(salt + 1, 0x9e3779b1);
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export function decodePlants(file: PlantFile): PlantTable {
  if (file.version !== 1) throw new Error(`plants.json has version ${file.version}, this code reads 1`);
  const count = KINDS.reduce((n, k) => n + (file.plants[k]?.x.length ?? 0), 0);
  const f = () => new Float32Array(count);
  const t: PlantTable = { count, kind: new Uint8Array(count), x: f(), z: f(), y: f(), h: f(), w: f(), extra: f(), yaw: f(), look: new Uint16Array(count) };
  let i = 0;
  KINDS.forEach((name, kind) => {
    const c = file.plants[name];
    if (!c) return;
    const look = LOOKS[name];
    let x = 0;
    let z = 0;
    for (let k = 0; k < c.x.length; k++, i++) {
      x += c.x[k]!;
      z += c.z[k]!;
      const X = x / 100;
      const Z = z / 100;
      t.kind[i] = kind;
      t.x[i] = X;
      t.z[i] = Z;
      t.h[i] = c.h[k]! / 50;
      t.w[i] = c.w[k]! / 50;
      t.extra[i] = (c.y?.[k] ?? 0) / 50;
      const turn = ((c.turn?.[k] ?? 0) * Math.PI) / 180;
      // a piece of hedge may stand either way round, everything else in any direction
      t.yaw[i] = kind === CLIMBER ? turn : kind === HEDGE ? turn + (chance(X, Z, 1) < 0.5 ? Math.PI : 0) : chance(X, Z, 1) * Math.PI * 2;
      const g = look.group > 0 ? chance(Math.floor(X / look.group), Math.floor(Z / look.group), 2) : chance(X, Z, 2);
      const flower = look.flowers[Math.floor(g * look.flowers.length)]!;
      t.look[i] = flower | (Math.floor(chance(X, Z, 3) * 32) << 3) | (Math.floor(chance(X, Z, 4) * 16) << 8) | (Math.floor(chance(X, Z, 5) * 16) << 12);
    }
  });
  return t;
}

/** Plants per row of the texture. */
export const ROW = 256;

/** How the numbers in the texture become meters: origin + number * step. */
export interface PlantFrame {
  origin: [number, number, number];
  step: [number, number, number];
}

/** Two texels of four 16-bit numbers per plant: place and turn; width, height, thickness and kind, look. */
export function plantTexels(t: PlantTable): { data: Uint16Array; width: number; height: number; frame: PlantFrame } {
  const range = (a: Float32Array) => {
    let lo = Infinity;
    let hi = -Infinity;
    for (const v of a) {
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
    return a.length ? [lo, Math.max((hi - lo) / 65535, 1e-5)] : [0, 1e-5];
  };
  const lift = Float32Array.from(t.y, (y, i) => y + (t.kind[i] === CLIMBER ? t.extra[i]! : 0));
  const [x0, dx] = range(t.x) as [number, number];
  const [y0, dy] = range(lift) as [number, number];
  const [z0, dz] = range(t.z) as [number, number];
  const height = Math.max(1, Math.ceil(t.count / ROW));
  const data = new Uint16Array(ROW * 2 * height * 4);
  const turn = 65536 / (Math.PI * 2);
  for (let i = 0; i < t.count; i++) {
    data.set([
      Math.round((t.x[i]! - x0) / dx), Math.round((lift[i]! - y0) / dy), Math.round((t.z[i]! - z0) / dz), Math.round((((t.yaw[i]! % 6.2831853) + 6.2831853) % 6.2831853) * turn) & 65535,
      Math.round(t.w[i]! * 100), Math.round(t.h[i]! * 100), ((t.kind[i] === HEDGE ? Math.round(t.extra[i]! * 100) : 0) << 4) | t.kind[i]!, t.look[i]!,
    ], i * 8);
  }
  return { data, width: ROW * 2, height, frame: { origin: [x0, y0, z0], step: [dx, dy, dz] } };
}
