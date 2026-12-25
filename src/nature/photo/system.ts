/**
 * Loads the photo layer and keeps sharp tiles around the player. See index.ts for what it is and shader.ts for its look.
 *
 * Files are decoded in a worker (KTX2Loader) and go to the graphics card one tile per frame, into one array texture
 * whose layers are used in turn: tile (x, z) always lives in layer (x mod N, z mod N), so walking replaces only the
 * row that fell behind. Until a tile is there the picture of the whole area shows in its place.
 */
import {
  CompressedArrayTexture,
  DataArrayTexture,
  DataTexture,
  LinearFilter,
  LinearMipmapLinearFilter,
  NoColorSpace,
  RGBAFormat,
  Texture,
  type CompressedPixelFormat,
  type CompressedTexture,
  type TextureDataType,
} from 'three';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import type { GameContext, GameSystem, QualityLevel } from '../../../shared/types';
import { anisotropyOf, fetchBuffer, fetchJson, fileSize, hasFile, track } from '../data';
import { setGroundLayer } from '../ground/layer';
import { SURF_COUNT, SURF_NAMES } from '../ground/surfaces';
import type { PhotoGroundState } from './index';
import { PHOTO_MAIN, photoPars, SOFT } from './shader';

/** pipeline/city_photo/tiles.py writes it. */
interface PhotoIndex {
  version: number;
  size: number;
  rim: number;
  px: Record<string, number>;
  far: { file: string; minX: number; minZ: number; width: number; height: number; mPerPx: number };
  tiles: Record<string, string[]>;
  tint: Record<string, [number, number, number]>;
}

/** Which tiles (1: 0.125 m per pixel; 0: 0.0625 m, not made by default) and how many across. GPU: 0.35 MB per tile. */
const PLAN: Record<QualityLevel, { level: string; across: number } | null> = { low: null, medium: { level: '1', across: 7 }, high: { level: '1', across: 9 } };
/** Sizes below this many texels would mix neighbors' borders; the far picture takes over before that. */
const SMALLEST = 32;
const FADE_SECONDS = 1.2;
const NEUTRAL = 128;

interface Slot {
  key: string;
  state: 'empty' | 'loading' | 'ready' | 'placed';
  picture: CompressedTexture | null;
  age: number;
}

const bytesOf = (t: { mipmaps?: { data: { byteLength: number } }[] | null }): number => (t.mipmaps ?? []).reduce((n, m) => n + m.data.byteLength, 0);

export function createPhotoSystem(area: string, state: PhotoGroundState): GameSystem {
  const textures = `textures/city/${area}/`;
  const indexFile = `data/city_photo/${area}/index.json`;
  let index: PhotoIndex | null = null;
  let loader: KTX2Loader | null = null;
  let plan: { level: string; across: number } | null = null;
  let known = new Set<string>();
  let slots: Slot[] = [];
  let near: CompressedArrayTexture | null = null;
  let center: [number, number] | null = null;
  let loading = 0;
  let gone = false;
  const owned: Texture[] = [];

  const flatArray = new DataArrayTexture(new Uint8Array([NEUTRAL, NEUTRAL, NEUTRAL, 255]), 1, 1, 1);
  const flat = new DataTexture(new Uint8Array([NEUTRAL, NEUTRAL, NEUTRAL, 255]), 1, 1);
  flatArray.format = flat.format = RGBAFormat;
  flatArray.needsUpdate = flat.needsUpdate = true;
  owned.push(flatArray, flat);

  const uniforms = {
    uPhNear: { value: flatArray as Texture },
    uPhFar: { value: flat as Texture },
    uPhSlot: { value: new Float32Array(0) },
    uPhGrid: { value: [63, 0, 1, 8] },
    uPhBox: { value: [0, 0, 1, 1] },
    uPhTint: { value: new Float32Array(SURF_COUNT * 3).fill(1) },
    uPhView: { value: [0, 1, SOFT] },
  };

  const off = (): void => {
    setGroundLayer(null);
    state.active = false;
  };

  async function picture(ctx: GameContext, file: string): Promise<CompressedTexture> {
    const buffer = await fetchBuffer(ctx, textures + file);
    state.downloadBytes += fileSize(ctx, textures + file) ?? buffer.byteLength;
    return new Promise((resolve, reject) => loader!.parse(buffer, (t) => resolve(t as CompressedTexture), (e) => reject(e instanceof Error ? e : new Error(String(e)))));
  }

  /** The array texture takes its size and format from the first tile: which one the card can read shows only then. */
  function place(ctx: GameContext, layer: number, pic: CompressedTexture): void {
    const mips = pic.mipmaps!.filter((m) => m.width >= SMALLEST);
    const top = mips[0]!;
    const count = plan!.across ** 2;
    if (!near) {
      const data = mips.map((m) => ({ data: new Uint8Array(m.data.byteLength * count), width: m.width, height: m.height }));
      near = new CompressedArrayTexture(data as never, top.width, top.height, count, pic.format as CompressedPixelFormat, pic.type as TextureDataType);
      near.name = 'photo:near';
      near.minFilter = LinearMipmapLinearFilter;
      near.magFilter = LinearFilter;
      near.colorSpace = NoColorSpace;
      near.anisotropy = Math.min(4, anisotropyOf(ctx));
      owned.push(near);
      state.gpuBytes += data.reduce((n, m) => n + m.data.byteLength, 0);
      uniforms.uPhNear.value = near;
    }
    if (pic.format !== near.format || top.width !== near.image.width) throw new Error('tiles of one level must have the same size and format');
    mips.forEach((m, i) => {
      const to = near!.mipmaps![i]!.data as unknown as Uint8Array;
      to.set(new Uint8Array(m.data.buffer, m.data.byteOffset, m.data.byteLength), layer * m.data.byteLength);
    });
    near.addLayerUpdate(layer);
    near.needsUpdate = true;
  }

  const mod = (a: number, n: number): number => ((a % n) + n) % n;

  /** Decide which tile each slot should hold, seen from (x, z). Slots that change go dark at once. */
  function aim(x: number, z: number): void {
    const { size } = index!;
    const n = plan!.across;
    // A new center only well past the edge of a tile: pacing along an edge must not reload a row each time.
    if (center && Math.abs(x / size - center[0] - 0.5) < 0.65 && Math.abs(z / size - center[1] - 0.5) < 0.65) return;
    center = [Math.floor(x / size), Math.floor(z / size)];
    const half = (n - 1) / 2;
    for (let dz = -half; dz <= half; dz++) {
      for (let dx = -half; dx <= half; dx++) {
        const i = center[0] + dx;
        const j = center[1] + dz;
        const at = mod(j, n) * n + mod(i, n);
        const slot = slots[at]!;
        const key = `${i}_${j}`;
        if (slot.key === key) continue;
        slot.picture?.dispose();
        slots[at] = { key, state: 'empty', picture: null, age: 0 };
        uniforms.uPhSlot.value.set([i, j, 0, 0], at * 4);
      }
    }
  }

  /** The nearest tile that still has to come. */
  function next(x: number, z: number): Slot | null {
    let best: Slot | null = null;
    let least = Infinity;
    for (const s of slots) {
      if (s.state !== 'empty' || !known.has(s.key)) continue;
      const [i, j] = s.key.split('_').map(Number) as [number, number];
      const d = Math.hypot((i + 0.5) * index!.size - x, (j + 0.5) * index!.size - z);
      if (d < least) [best, least] = [s, d];
    }
    return best;
  }

  function fetchMore(ctx: GameContext, x: number, z: number): Promise<void> | null {
    const s = next(x, z);
    if (!s) return null;
    s.state = 'loading';
    loading++;
    return picture(ctx, `${plan!.level}/${s.key}.ktx2`)
      .then((pic) => {
        if (gone || !slots.includes(s)) return pic.dispose();
        s.picture = pic;
        s.state = 'ready';
      })
      .catch((e: unknown) => {
        s.state = 'placed'; // not again
        console.warn(`[photo] tile ${s.key} skipped: ${(e as Error).message}`);
      })
      .finally(() => {
        loading--;
      });
  }

  async function load(ctx: GameContext): Promise<void> {
    index = await fetchJson<PhotoIndex>(ctx, indexFile);
    if (gone) return;
    const { far, size, rim } = index;
    const pic = await picture(ctx, far.file);
    if (gone) return pic.dispose();
    if ((pic.format as number) === RGBAFormat) {
      // No compressed format this card can read: the layer would cost four times its share of memory.
      pic.dispose();
      return off();
    }
    pic.colorSpace = NoColorSpace;
    pic.minFilter = LinearMipmapLinearFilter;
    pic.magFilter = LinearFilter;
    pic.anisotropy = Math.min(4, anisotropyOf(ctx));
    pic.name = 'photo:far';
    owned.push(pic);
    state.gpuBytes += bytesOf(pic);
    const px = index.px[plan!.level]!;
    const whole = size + 2 * rim;
    uniforms.uPhGrid.value = [size, rim / whole, size / whole, px / whole];
    uniforms.uPhBox.value = [far.minX, far.minZ, 1 / (far.width * far.mPerPx), 1 / (far.height * far.mPerPx)];
    SURF_NAMES.forEach((name, i) => uniforms.uPhTint.value.set(index!.tint[name] ?? [1, 1, 1], i * 3));
    uniforms.uPhFar.value = pic;
    known = new Set(index.tiles[plan!.level] ?? []);
    state.active = true;
  }

  return {
    id: 'photo',
    init(ctx) {
      plan = PLAN[ctx.quality];
      if (!plan || !hasFile(ctx, indexFile) || !hasFile(ctx, `${textures}far.ktx2`)) return;
      const n = plan.across;
      uniforms.uPhSlot.value = new Float32Array(n * n * 4);
      slots = Array.from({ length: n * n }, () => ({ key: '', state: 'empty' as const, picture: null, age: 0 }));
      loader = new KTX2Loader().setWorkerLimit(ctx.quality === 'high' ? 2 : 1).detectSupport(ctx.renderer);
      // On the ground right away, with plain gray pictures that change nothing: the shader is compiled once.
      setGroundLayer({ define: 'PHOTO_LAYER', uniforms, pars: photoPars(n, SURF_COUNT), main: PHOTO_MAIN });
      void track(
        ctx,
        load(ctx)
          .then(async () => {
            // What a screenshot waits for: the nine tiles around the player.
            if (!state.active || gone) return;
            const { x, z } = ctx.camera.position;
            aim(x, z);
            for (let k = 0; k < 9; k++) await fetchMore(ctx, x, z);
          })
          .catch((e: unknown) => {
            console.warn(`[photo] left out: ${(e as Error).message}`);
            off();
          }),
      );
    },
    update(dt, ctx) {
      if (!state.active || !index) return;
      const { x, y, z } = ctx.camera.position;
      aim(x, z);
      if (loading < 2) void fetchMore(ctx, x, z);
      const values = uniforms.uPhSlot.value;
      let placed = false;
      for (let at = 0; at < slots.length; at++) {
        const s = slots[at]!;
        if (s.state === 'ready' && !placed && s.picture) {
          place(ctx, at, s.picture);
          s.picture.dispose();
          s.picture = null;
          s.state = 'placed';
          values[at * 4 + 3] = 1;
          placed = true;
        }
        if (s.state === 'placed' && s.age < 1) {
          s.age = Math.min(1, s.age + dt / FADE_SECONDS);
          values[at * 4 + 2] = 0.5 * (1 - s.age); // starts as soft as the far picture
        }
      }
      if (placed) state.tiles = slots.filter((s) => s.state === 'placed').length;
      const up = y - ctx.groundAt(x, z);
      const t = Math.min(1, Math.max(0, (up - 25) / 75));
      uniforms.uPhView.value[0] = t * t * (3 - 2 * t);
      // From the air the lines and joints of the photo may be sharp, on the ground they stay soft.
      uniforms.uPhView.value[2] = SOFT * (1 - Math.min(1, Math.max(0, (up - 4) / 16)));
    },
    dispose() {
      gone = true;
      off();
      for (const s of slots) s.picture?.dispose();
      slots = [];
      for (const t of owned) t.dispose();
      loader?.dispose();
      loader = null;
      Object.assign(state, { active: false, gpuBytes: 0, downloadBytes: 0, tiles: 0 });
    },
  };
}
