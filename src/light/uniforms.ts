/**
 * Everything the light sends to the shaders, in one place.
 *
 * Every built-in material in the game reads the same few textures and one shared array of vec4 (`lcU`). three.js copies
 * a material's uniforms when it first builds it, but typed arrays are passed on by reference and these textures return
 * themselves when cloned, so one write here reaches every material.
 */
import { type Texture, CubeTexture, Data3DTexture, DataTexture, LinearFilter, RGBAFormat, RepeatWrapping, UnsignedByteType } from 'three';

/** Slots in `lcU`. */
export const U = {
  /** Height maps: min x, min z, 1 / size x, 1 / size z. */
  MAP: 0,
  /** Meters per far-shadow texel, sky-volume layers, height of its top layer, 1 = maps are ready. */
  MAP2: 1,
  /** Direction to the sun (or moon), tangent of its elevation. */
  SUN: 2,
  /** Half width of a shadow's edge (m, across the rays) per meter of level distance to what casts it; cosine of the elevation; shadow strength; 1 / atlas size. */
  SUN2: 3,
  /** Four sectors each: sky light on level ground, on a facing wall, light from the walls standing there. */
  UP: 4,
  WALL: 8,
  BLOCKED: 12,
  /** rgb: light leaving average ground; w: how much color is taken out of what rough things mirror. */
  GROUND: 16,
  /** Haze: extinction per meter (rgb), far plane. */
  HAZE: 17,
  /** 1 / drawing width, 1 / drawing height, tan of half the horizontal and vertical view angle. */
  VIEW: 18,
  /** Night 0..1, lamp level 0..1, blur level of the roughest reflection, exposure for the high dynamic range target (0 = drawing to the screen). */
  NIGHT: 19,
  /** Lamp grid: min x, min z, 1 / cell, cells per row. */
  LAMPS: 20,
  /** Lamp grid rows, first texel row of the lamp list, first row of the reach table, reach range in meters. */
  LAMPS2: 21,
  /** rgb of baked lamp layers, w: strength of screen-space occlusion. */
  BAKED: 22,
  /** Toggles for debugging: ambient, reflections, far shadow, near shadow. */
  DEBUG: 23,
  /** Shadow cascades: 3 rows of the world-to-atlas matrix each, then (texel in meters or 0 = off, tile min u, tile min v, smallest filter radius in texels). */
  CASCADES: 24,
  /** Last frame's view-projection for screen-space occlusion: rows x, y, w; then the drawn share of its map (width, height) and the last drawn pixel's middle. */
  PREV: 40,
  /** Per cascade: middle of the part of its square that is in use (from the square's middle, -1 to 1), 1 / half its width. */
  WINDOWS: 44,
  COUNT: 48,
} as const;

/** The shadow atlas is always 2 x 2 tiles. */
export const MAX_CASCADES = 4;

/** The shared array. The first element must stay a number (three checks it to tell an array from a list of vectors). */
export const lcU = new Float32Array(U.COUNT * 4);

export function setU(slot: number, x: number, y: number, z: number, w: number): void {
  const i = slot * 4;
  lcU[i] = x;
  lcU[i + 1] = y;
  lcU[i + 2] = z;
  lcU[i + 3] = w;
}

/** Make a texture safe to hand to every material: a clone is the texture itself. */
export function shared<T extends Texture>(t: T): T {
  t.clone = () => t as never;
  // cloneUniforms() refuses textures of render targets; with version 0 nothing else reads this flag.
  (t as Texture & { isRenderTargetTexture: boolean }).isRenderTargetTexture = false;
  return t;
}

/** Holders whose `value` is swapped before the first material is built. */
export const samplers = {
  lcSky: { value: shared(pixel([90, 110, 140, 255])) as Texture },
  lcFar: { value: shared(pixel([0, 0, 0, 0])) as Texture },
  lcGround: { value: shared(pixel([40, 38, 32, 0])) as Texture },
  lcVis: { value: shared(voxel()) as Texture },
  /** The height map itself: solid top, crown height, ground, crown cover. Only window glass reads it. */
  lcHigh: { value: shared(pixel([0, 0, 0, 0])) as Texture },
  lcLamp: { value: shared(pixel([0, 0, 0, 0])) as Texture },
  lcAO: { value: shared(pixel([255, 255, 255, 255])) as Texture },
};

function pixel(rgba: [number, number, number, number]): DataTexture {
  const t = new DataTexture(new Uint8Array(rgba), 1, 1, RGBAFormat, UnsignedByteType);
  t.needsUpdate = true;
  return t;
}
function voxel(): Data3DTexture {
  const t = new Data3DTexture(new Uint8Array(4), 1, 1, 1);
  t.format = RGBAFormat;
  t.minFilter = t.magFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

/**
 * `scene.environment` has to be set so that materials compile their reflections. The reflections themselves come from
 * the sky panorama (chunks.ts), so this cube is a placeholder one pixel wide that nothing samples.
 */
export function placeholderEnvironment(): CubeTexture {
  const face = () => pixel([128, 128, 128, 255]);
  const t = new CubeTexture([face(), face(), face(), face(), face(), face()] as never[]);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.name = 'light:environment-placeholder';
  // A cube that says it is already filtered is used as it is; three then asks for the size of its first mip level.
  (t as CubeTexture & { isPMREMTexture: boolean }).isPMREMTexture = true;
  t.mipmaps = [{ width: 16, height: 16 }] as never[];
  t.needsUpdate = true;
  return t;
}
