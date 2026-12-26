/**
 * The corner's wear as a game system: gives the ground material its second layer (shader.ts) before the ground is made, then, once
 * there is ground to stand on, loads the pictures and lays the decals. Only made while the corner is on (nature/index.ts), and does
 * nothing on low quality.
 *
 * On the graphics card at medium: masks 7.0 MB, the puddles' mirror 5.6 MB, relief 5.6 MB, decal sheet 2.8 MB (high: 11 MB).
 */
import {
  CompressedArrayTexture,
  DataArrayTexture,
  DataTexture,
  LinearFilter,
  LinearMipmapLinearFilter,
  NoColorSpace,
  RepeatWrapping,
  RGBAFormat,
  SRGBColorSpace,
  type BufferGeometry,
  type CompressedPixelFormat,
  type CompressedTexture,
  type Mesh,
  type MeshStandardMaterial,
  type Texture,
  type TextureDataType,
  Vector4,
} from 'three';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { CORNER } from '../../../shared/corner';
import type { GameContext, GameSystem } from '../../../shared/types';
import { anisotropyOf, fetchBuffer, fetchJson, hasFile, track } from '../data';
import { whenGround } from '../ground/current';
import { setGroundWear } from '../ground/layer';
import { createDecals, decalGeometry, type DecalList } from './decals';
import { WEAR_DIR } from './files';
import { POOLS, WEAR_DEFINE, WEAR_LATE, WEAR_MAIN, WEAR_PARS } from './shader';

const TEXTURES = 'textures/nature/wear/';
const RELIEF = 4;
/** The decals leave the picture this far outside the corner, in meters. */
const SEEN = 45;

/** Pictures of one size and format as the layers of one texture. */
function stack(name: string, layers: CompressedTexture[], anisotropy: number): CompressedArrayTexture {
  const top = layers[0]!;
  const data = top.mipmaps!.map((m, i) => {
    const all = new Uint8Array(m.data.byteLength * layers.length);
    layers.forEach((t, l) => {
      const d = t.mipmaps![i]!.data;
      all.set(new Uint8Array(d.buffer, d.byteOffset, d.byteLength), l * d.byteLength);
    });
    return { data: all, width: m.width, height: m.height };
  });
  const array = new CompressedArrayTexture(data as never, top.image.width, top.image.height, layers.length, top.format as CompressedPixelFormat, top.type as TextureDataType);
  array.name = name;
  array.minFilter = data.length > 1 ? LinearMipmapLinearFilter : LinearFilter;
  array.magFilter = LinearFilter;
  array.wrapS = array.wrapT = RepeatWrapping;
  array.colorSpace = NoColorSpace;
  array.anisotropy = Math.min(4, anisotropy);
  array.needsUpdate = true;
  layers.forEach((t) => t.dispose());
  return array;
}

export function createWearSystem(): GameSystem {
  const blank = new DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1, RGBAFormat);
  const blankArray = new DataArrayTexture(new Uint8Array(4 * RELIEF).fill(128), 1, 1, RELIEF);
  blank.needsUpdate = blankArray.needsUpdate = true;
  const owned: Texture[] = [blank, blankArray];
  const uniforms = { uWearA: { value: blankArray as Texture }, uWearB: { value: blank as Texture }, uWearD: { value: blankArray as Texture }, uWearOn: { value: 0 }, uWearP: { value: Array.from({ length: POOLS }, () => new Vector4(0, 0, 1, 1)) } };
  let decals: Mesh<BufferGeometry, MeshStandardMaterial> | null = null;
  let gone = false;

  async function load(ctx: GameContext): Promise<void> {
    const ground = await whenGround();
    if (gone) return;
    const loader = new KTX2Loader().setWorkerLimit(1).detectSupport(ctx.renderer);
    const picture = async (name: string): Promise<CompressedTexture> => {
      const buffer = await fetchBuffer(ctx, `${TEXTURES}${name}.ktx2`);
      const t = await new Promise<CompressedTexture>((resolve, reject) => loader.parse(buffer, (p) => resolve(p as CompressedTexture), (e) => reject(e instanceof Error ? e : new Error(String(e)))));
      t.name = `wear:${name}`;
      t.colorSpace = NoColorSpace;
      t.minFilter = LinearMipmapLinearFilter;
      t.magFilter = LinearFilter;
      t.anisotropy = Math.min(4, anisotropyOf(ctx));
      return t;
    };
    try {
      const size = ctx.quality === 'high' ? '2k' : '1k';
      const [a, b, mirror, color, nrm, ...relief] = await Promise.all(['mask_a', 'mask_b', 'mirror', `decal_color_${size}`, `decal_nrm_${size}`, 'detail_0', 'detail_1', 'detail_2', 'detail_3'].map(picture)) as [CompressedTexture, CompressedTexture, CompressedTexture, CompressedTexture, CompressedTexture, ...CompressedTexture[]];
      const pools = await fetchJson<{ pools: [number, number][]; exposure: [number, number]; ground: number }>(ctx, `${WEAR_DIR}mirror.json`);
      const list = await fetchJson<DecalList>(ctx, `${WEAR_DIR}decals.json`);
      if (gone) return [a, b, mirror, color, nrm, ...relief].forEach((t) => t.dispose());
      owned.push(b, color, nrm);
      uniforms.uWearP.value.forEach((p, i) => p.set(...pools.pools[i]!, 1 / pools.exposure[i % 2]!, pools.ground));
      // Few slots: with the aerial photos under it the ground uses all 16 pictures a shader may read.
      const array = stack('wear:detail', relief, anisotropyOf(ctx));
      const masks = stack('wear:mask_a+mirror', [a, mirror], anisotropyOf(ctx));
      owned.push(array, masks);
      uniforms.uWearA.value = masks;
      uniforms.uWearB.value = b;
      uniforms.uWearD.value = array;
      uniforms.uWearOn.value = 1;
      color.colorSpace = SRGBColorSpace;
      decals = createDecals(decalGeometry(list, (x, z) => ground.heightAt(x, z)), color, nrm);
      ctx.scene.add(decals);
    } finally {
      loader.dispose();
    }
  }

  return {
    id: 'nature-wear',
    init(ctx) {
      if (ctx.quality === 'low' || !hasFile(ctx, `${TEXTURES}mask_a.ktx2`) || !hasFile(ctx, `${WEAR_DIR}decals.json`)) return;
      setGroundWear({ define: WEAR_DEFINE, uniforms, pars: WEAR_PARS, main: WEAR_MAIN, late: WEAR_LATE });
      // not waited for: the player can walk before the ground has its wear
      void track(ctx, load(ctx).catch((e: unknown) => console.warn(`[wear] left out: ${(e as Error).message}`)));
    },
    update(_dt, ctx) {
      if (!decals) return;
      const { x, z } = ctx.camera.position;
      decals.visible = Math.max(CORNER.minX - x, x - CORNER.maxX, CORNER.minZ - z, z - CORNER.maxZ) < SEEN;
    },
    dispose() {
      gone = true;
      setGroundWear(null);
      decals?.removeFromParent();
      decals?.geometry.dispose();
      decals?.material.dispose();
      for (const t of owned) t.dispose();
    },
  };
}
