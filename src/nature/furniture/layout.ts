/**
 * The parts of standing furniture that need no three.js: how a bearing turns a model, the outline a
 * body may not walk into, the height its feet stand at, and which level of detail it is drawn at.
 *
 * The drawn matrix and the collision outline come from the same two lines of trigonometry (`toWorld`
 * and `writeMatrix`), so what blocks the way is what is seen.
 */
import type { XZ } from '../../../shared/types';
import type { FurnitureKind } from './items';

const RAD = Math.PI / 180;

/** The footprint of a model around its origin, in its own frame: +X to its left hand side, +Z its front. */
export interface Footprint {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

/**
 * Footprints as built (furniture.json has the same numbers and wins when it loads). They are here so
 * that the outlines exist without a model file.
 */
export const FOOTPRINTS: Record<FurnitureKind, Footprint> = {
  bench: { minX: -0.907, maxX: 0.907, minZ: -0.3287, maxZ: 0.3307 },
  picnic_table: { minX: -0.955, maxX: 0.955, minZ: -0.955, maxZ: 0.955 },
  lamp_post: { minX: -0.192, maxX: 0.192, minZ: -0.192, maxZ: 0.192 },
  bike_rack: { minX: -0.425, maxX: 0.425, minZ: -0.075, maxZ: 0.075 },
  waste_bin: { minX: -0.308, maxX: 0.308, minZ: -0.308, maxZ: 0.308 },
  bollard: { minX: -0.125, maxX: 0.125, minZ: -0.125, maxZ: 0.125 },
  // The campus props models: what stands on the ground (a lamp's arm and banners reach further than its foot).
  mall_lamp: { minX: -0.2, maxX: 0.2, minZ: -0.2, maxZ: 0.2 },
  mall_lamp_blue: { minX: -0.2, maxX: 0.2, minZ: -0.2, maxZ: 0.2 },
  plaza_lamp: { minX: -0.18, maxX: 0.18, minZ: -0.18, maxZ: 0.18 },
  globe_lamp: { minX: -0.16, maxX: 0.16, minZ: -0.16, maxZ: 0.16 },
  path_bollard_light: { minX: -0.14, maxX: 0.14, minZ: -0.139, maxZ: 0.139 },
  emergency_phone: { minX: -0.21, maxX: 0.21, minZ: -0.21, maxZ: 0.21 },
  precast_bin: { minX: -0.29, maxX: 0.29, minZ: -0.29, maxZ: 0.312 },
  recycling_bin: { minX: -0.29, maxX: 0.29, minZ: -0.29, maxZ: 0.29 },
  round_planter: { minX: -0.44, maxX: 0.44, minZ: -0.44, maxZ: 0.44 },
  // The city's street things: the shaft only, so a mast or a meter never closes a walk.
  street_light: { minX: -0.11, maxX: 0.11, minZ: -0.11, maxZ: 0.11 },
  parking_meter: { minX: -0.05, maxX: 0.05, minZ: -0.05, maxZ: 0.05 },
  parking_meter_twin: { minX: -0.05, maxX: 0.05, minZ: -0.05, maxZ: 0.05 },
};

interface Standing {
  x: number;
  z: number;
  bearing: number;
}

/**
 * World (x, z) of a point (lx, lz) of a model that stands at `item` with its front (+Z) turned to the
 * item's compass bearing. The same turn as `rotation.y = Math.PI - bearing * Math.PI / 180`.
 */
export function toWorld(item: Standing, lx: number, lz: number): XZ {
  const t = Math.PI - item.bearing * RAD;
  const c = Math.cos(t);
  const s = Math.sin(t);
  return [item.x + lx * c + lz * s, item.z - lx * s + lz * c];
}

/**
 * The same turn as a column-major 4x4 at `out[o..o+15]`: a model with its origin at (x, y, z).
 * `slopeX` and `slopeZ` lean it onto sloping ground: meters of height gained per meter along the model's
 * own X and Z. What is vertical in the model stays vertical (legs stay plumb), the footprint does not
 * change, and every foot meets the plane.
 */
export function writeMatrix(out: Float32Array, o: number, x: number, y: number, z: number, bearing: number, slopeX = 0, slopeZ = 0): void {
  const t = Math.PI - bearing * RAD;
  const c = Math.cos(t);
  const s = Math.sin(t);
  out[o] = c;
  out[o + 1] = slopeX;
  out[o + 2] = -s;
  out[o + 3] = 0;
  out[o + 4] = 0;
  out[o + 5] = 1;
  out[o + 6] = 0;
  out[o + 7] = 0;
  out[o + 8] = s;
  out[o + 9] = slopeZ;
  out[o + 10] = c;
  out[o + 11] = 0;
  out[o + 12] = x;
  out[o + 13] = y;
  out[o + 14] = z;
  out[o + 15] = 1;
}

/** Stretch the model of a matrix written by `writeMatrix` along its own side, height and front. Where it stands does not change. */
export function scaleMatrix(out: Float32Array, o: number, side: number, height: number, front: number): void {
  for (let j = 0; j < 3; j++) {
    out[o + j] = out[o + j]! * side;
    out[o + 4 + j] = out[o + 4 + j]! * height;
    out[o + 8 + j] = out[o + 8 + j]! * front;
  }
}

/** The footprint as a ring in the world: four corners, for CollisionWorld.addRing. */
export function footprintRing(item: Standing, box: Footprint): XZ[] {
  return [toWorld(item, box.minX, box.minZ), toWorld(item, box.maxX, box.minZ), toWorld(item, box.maxX, box.maxZ), toWorld(item, box.minX, box.maxZ)];
}

/** Footprints reaching further than this from the origin have feet apart: the ground is read under each corner. */
export const WIDE_FOOTPRINT = 0.4;
/** Where the feet stand: this far in from the corners of the footprint. */
const FEET_INSET = 0.9;
/** Ground steeper than this is not leaned onto: a bench on a 12 % slope is a bench somebody put there on purpose. */
export const MAX_SLOPE = 0.12;
/** How far a foot, or the ground under the middle, may be off the plane through the feet before that plane is not believed. */
const MAX_TWIST = 0.02;
const MAX_BUMP = 0.03;
/** On ground that is no plane: a foot more than this below the middle hangs over a curb or a step, and the thing is not lowered for it. */
export const MAX_SINK = 0.08;

export interface Stand {
  /** Height the model's origin is put at. */
  y: number;
  /** Lean, for writeMatrix: height gained per meter along the model's own X and Z. 0 unless it stands on a slope. */
  slopeX: number;
  slopeZ: number;
  /** How far the lowest foot hangs in the air, in meters; 0 when every foot is on or in the ground. */
  gap: number;
}

export const newStand = (): Stand => ({ y: 0, slopeX: 0, slopeZ: 0, gap: 0 });

/**
 * How a thing stands. Narrow things (posts, bins, bollards) stand plumb on the ground under their middle.
 * Under a wide one the ground is read at the four feet:
 *   - on a slope (the feet lie in one plane, and so does the ground under the middle) it leans with the
 *     ground, as anything with legs of one length does, and every foot touches;
 *   - on anything else (a curb or a step runs under it) it stands level, lowered until its lowest foot
 *     touches, but by MAX_SINK at most: beyond that the middle rules and `gap` says how far a foot hangs.
 */
export function standOn(heightAt: (x: number, z: number) => number, item: Standing, box: Footprint, out: Stand = newStand()): Stand {
  const mid = heightAt(item.x, item.z);
  out.y = mid;
  out.slopeX = 0;
  out.slopeZ = 0;
  out.gap = 0;
  if (Math.max(-box.minX, box.maxX, -box.minZ, box.maxZ) < WIDE_FOOTPRINT) return out;
  const x0 = box.minX * FEET_INSET;
  const x1 = box.maxX * FEET_INSET;
  const z0 = box.minZ * FEET_INSET;
  const z1 = box.maxZ * FEET_INSET;
  const at = (lx: number, lz: number): number => {
    const p = toWorld(item, lx, lz);
    return heightAt(p[0], p[1]);
  };
  const h00 = at(x0, z0);
  const h10 = at(x1, z0);
  const h01 = at(x0, z1);
  const h11 = at(x1, z1);
  if (!Number.isFinite(h00 + h10 + h01 + h11 + mid)) return out;

  // The plane through the four feet, by least squares: h = y + slopeX * lx + slopeZ * lz.
  const slopeX = (h10 + h11 - h00 - h01) / (2 * (x1 - x0));
  const slopeZ = (h01 + h11 - h00 - h10) / (2 * (z1 - z0));
  const y = (h00 + h10 + h01 + h11) / 4 - (slopeX * (x0 + x1)) / 2 - (slopeZ * (z0 + z1)) / 2;
  const twist = Math.abs(h00 - h10 - h01 + h11) / 4;
  if (Math.abs(slopeX) <= MAX_SLOPE && Math.abs(slopeZ) <= MAX_SLOPE && twist <= MAX_TWIST && Math.abs(mid - y) <= MAX_BUMP) {
    out.y = y;
    out.slopeX = slopeX;
    out.slopeZ = slopeZ;
    return out;
  }
  const low = Math.min(mid, h00, h10, h01, h11);
  if (mid - low <= MAX_SINK) out.y = low;
  else out.gap = mid - low;
  return out;
}

// ---------- levels of detail ----------

/** Not drawn, the near model, the far model. */
export const HIDDEN = -1;
export const NEAR = 0;
export const FAR = 1;

/** Squared distances at which an item changes level; coming closer and going away differ so nothing flickers on the line. */
export interface LodBands {
  nearIn: number;
  nearOut: number;
  farIn: number;
  farOut: number;
}

export function lodBands(near: number, far: number): LodBands {
  const sq = (v: number): number => v * v;
  return { nearIn: sq(near * 0.9), nearOut: sq(near * 1.1), farIn: sq(far * 0.97), farOut: sq(far * 1.03) };
}

/** The level an item is drawn at, from the level it has now and its squared distance to the eye. */
export function nextLevel(now: number, d2: number, b: LodBands): number {
  if (now === HIDDEN) return d2 >= b.farIn ? HIDDEN : d2 < b.nearIn ? NEAR : FAR;
  if (d2 > b.farOut) return HIDDEN;
  if (now === NEAR) return d2 > b.nearOut ? FAR : NEAR;
  return d2 < b.nearIn ? NEAR : FAR;
}
