/**
 * The masks of the whole campus (labs/nature/tools/campus_wear.py), streamed: 48 m tiles along the street grid, the 4 by 4 round the
 * player in one array texture. A tile's layer follows from its place (i mod 4, j mod 4), so the shader needs no table to find it.
 * One more layer at the end is lent to the corner's second mask: the ground has no texture slot to spare.
 *
 * On the graphics card at any time: 17 layers of 1024 px, one byte per pixel, 23.8 MB.
 */
import { ClampToEdgeWrapping, CompressedArrayTexture, LinearFilter, LinearMipmapLinearFilter, NoColorSpace, type CompressedPixelFormat, type CompressedTexture, type TextureDataType, type Vector4 } from 'three';
import region from './region.json';

export const SIDE = 4;
export const LAYERS = SIDE * SIDE + 1;
export const CORNER_LAYER = LAYERS - 1;
export const REGION = { a0: region.box[0]!, b0: region.box[1]!, a1: region.box[2]!, b1: region.box[3]!, tile: region.tile, rim: region.rim, px: region.px, blend: region.blend } as const;
/** Tiles fade away between these distances from the eye, in meters: always inside what is loaded (1.5 tiles). */
export const NEAR = [50, 66] as const;
const FADE = 0.7;

export const layerOf = (i: number, j: number): number => (((j % SIDE) + SIDE) % SIDE) * SIDE + (((i % SIDE) + SIDE) % SIDE);

/** The tiles wanted by an eye at street grid (a, b), nearest first. */
export function tilesAround(a: number, b: number): { i: number; j: number; far: number }[] {
  const u = (a - REGION.a0) / REGION.tile;
  const v = (b - REGION.b0) / REGION.tile;
  const i0 = Math.round(u) - SIDE / 2;
  const j0 = Math.round(v) - SIDE / 2;
  const out: { i: number; j: number; far: number }[] = [];
  for (let j = j0; j < j0 + SIDE; j++) for (let i = i0; i < i0 + SIDE; i++) out.push({ i, j, far: Math.hypot(Math.max(i - u, 0, u - i - 1), Math.max(j - v, 0, v - j - 1)) });
  return out.sort((p, q) => p.far - q.far);
}

interface Slot {
  key: string;
  state: 'empty' | 'loading' | 'here' | 'none';
  age: number;
}

export interface CampusTiles {
  /** Null until the first picture is in; then always the same texture. */
  texture(): CompressedArrayTexture | null;
  put(layer: number, picture: CompressedTexture): void;
  /** Look round from a place; at most `parallel` loads at a time. When it starts on a new round: a promise for the end of it. */
  update(a: number, b: number, dt: number): Promise<void> | null;
  dispose(): void;
}

/** `slots`: 16 vectors for the shader: tile i, tile j, how far it has faded in. */
export function createCampusTiles(have: Set<string>, slots: Vector4[], load: (name: string) => Promise<CompressedTexture>, changed: () => void, anisotropy: number, parallel = 3): CampusTiles {
  let array: CompressedArrayTexture | null = null;
  let gone = false;
  let busy = 0;
  let started = false;
  let finish: (() => void) | null = null;
  const state: Slot[] = Array.from({ length: SIDE * SIDE }, () => ({ key: '', state: 'empty', age: 0 }));

  const put = (layer: number, picture: CompressedTexture): void => {
    const mips = picture.mipmaps!;
    if (!array) {
      const data = mips.map((m) => ({ data: new Uint8Array(m.data.byteLength * LAYERS), width: m.width, height: m.height }));
      array = new CompressedArrayTexture(data as never, picture.image.width, picture.image.height, LAYERS, picture.format as CompressedPixelFormat, picture.type as TextureDataType);
      array.name = 'wear:campus';
      array.minFilter = LinearMipmapLinearFilter;
      array.magFilter = LinearFilter;
      array.wrapS = array.wrapT = ClampToEdgeWrapping;
      array.colorSpace = NoColorSpace;
      array.anisotropy = anisotropy;
    }
    if (picture.format !== array.format || mips.length !== array.mipmaps!.length || mips[0]!.width !== array.mipmaps![0]!.width) throw new Error(`${picture.name} has another size or format`);
    mips.forEach((m, k) => {
      const d = m.data;
      (array!.mipmaps![k]!.data as Uint8Array).set(new Uint8Array(d.buffer, d.byteOffset, d.byteLength), layer * d.byteLength);
    });
    array.addLayerUpdate(layer);
    array.needsUpdate = true;
    picture.dispose();
    changed();
  };

  return {
    texture: () => array,
    put,
    update(a, b, dt) {
      const want = tilesAround(a, b);
      for (const { i, j } of want) {
        const at = layerOf(i, j);
        const slot = state[at]!;
        const key = `${i}_${j}`;
        if (slot.key !== key) {
          state[at] = { key, state: have.has(key) ? 'empty' : 'none', age: 0 };
          slots[at]!.set(i, j, 0, 0);
        }
      }
      for (const { i, j } of want) {
        const at = layerOf(i, j);
        const slot = state[at]!;
        if (slot.state === 'here' && slot.age < FADE) {
          slot.age += dt;
          slots[at]!.z = Math.min(1, slot.age / FADE);
        }
        if (slot.state !== 'empty' || busy >= parallel) continue;
        slot.state = 'loading';
        busy++;
        void load(slot.key)
            .then((p) => {
              if (gone || state[at] !== slot) return p.dispose();
              put(at, p);
              slot.state = 'here';
              // the first ones are there before anybody has looked
              slot.age = started ? 0 : FADE;
              slots[at]!.z = started ? 0 : 1;
            })
            .catch((e: unknown) => {
              slot.state = 'none';
              if (!gone) console.warn(`[wear] tile ${slot.key} left out: ${(e as Error).message}`);
            })
            .finally(() => busy--);
      }
      if (state.every((s) => s.state === 'none' || (s.state === 'here' && s.age >= FADE))) {
        started = true;
        finish?.();
        finish = null;
        return null;
      }
      return finish ? null : new Promise((resolve) => (finish = resolve));
    },
    dispose() {
      gone = true;
      finish?.();
      array?.dispose();
      array = null;
    },
  };
}
