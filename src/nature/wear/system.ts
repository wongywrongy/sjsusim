/**
 * The ground's wear as a game system, in the corner and across campus: gives the ground material its second layer (shader.ts) before the ground is made, then, once
 * there is ground to stand on, loads the pictures and lays the decals. Only made while the corner is on (nature/index.ts), and does
 * nothing on low quality.
 *
 * On the graphics card at medium: the corner's first mask and the puddles' mirror 11.2 MB, campus tiles with the corner's second mask
 * 23.8 MB (tiles.ts), relief 5.6 MB, decal sheet 2.8 MB (high: 11 MB).
 */
import {
  CompressedArrayTexture,
  DataArrayTexture,
  LinearFilter,
  LinearMipmapLinearFilter,
  NoColorSpace,
  RepeatWrapping,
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
import { inflateSync } from 'three/addons/libs/fflate.module.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { CORNER } from '../../../shared/corner';
import type { GameContext, GameSystem } from '../../../shared/types';
import { anisotropyOf, fetchBuffer, fetchJson, hasFile, track } from '../data';
import { whenGround } from '../ground/current';
import { setGroundWear } from '../ground/layer';
import { createDecals, decalGeometry, SEEN, type DecalList } from './decals';
import { WEAR_CAMPUS, WEAR_DIR, WEAR_MARKS, wearOn } from './files';
import { createCampusMarks, readMarks, type CampusIndex, type CampusMarks } from './marks';
import { POOLS, WEAR_DEFINE, WEAR_LATE, WEAR_MAIN, WEAR_PARS } from './shader';
import { CORNER_LAYER, createCampusTiles, LAYERS, type CampusTiles } from './tiles';

const TEXTURES = 'textures/nature/wear/';
const RELIEF = 4;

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
  let tiles: CampusTiles | null = null;
  let marks: CampusMarks | null = null;
  const blankArray = new DataArrayTexture(new Uint8Array(4 * RELIEF).fill(128), 1, 1, RELIEF);
  blankArray.needsUpdate = true;
  const owned: Texture[] = [blankArray];
  const uniforms = { uWearA: { value: blankArray as Texture }, uWearB: { value: blankArray as Texture }, uWearT: { value: Array.from({ length: LAYERS - 1 }, () => new Vector4(0, 0, 0, 0)) }, uWearC: { value: 0 }, uWearD: { value: blankArray as Texture }, uWearOn: { value: 0 }, uWearP: { value: Array.from({ length: POOLS }, () => new Vector4(0, 0, 1, 1)) } };
  let decals: Mesh<BufferGeometry, MeshStandardMaterial> | null = null;
  let gone = false;

  let loader: KTX2Loader | null = null;
  let turn: [number, number] = [1, 0];

  async function load(ctx: GameContext): Promise<void> {
    const ground = await whenGround();
    if (gone) return;
    const ktx2 = (loader = new KTX2Loader().setWorkerLimit(1).detectSupport(ctx.renderer));
    const picture = async (name: string): Promise<CompressedTexture> => {
      const buffer = await fetchBuffer(ctx, `${TEXTURES}${name}.ktx2`);
      const t = await new Promise<CompressedTexture>((resolve, reject) => ktx2.parse(buffer, (p) => resolve(p as CompressedTexture), (e) => reject(e instanceof Error ? e : new Error(String(e)))));
      t.name = `wear:${name}`;
      t.colorSpace = NoColorSpace;
      t.minFilter = LinearMipmapLinearFilter;
      t.magFilter = LinearFilter;
      t.anisotropy = Math.min(4, anisotropyOf(ctx));
      return t;
    };
    const campus = wearOn && hasFile(ctx, WEAR_CAMPUS) ? await fetchJson<CampusIndex>(ctx, WEAR_CAMPUS) : { tiles: [], marks: [], kinds: [] };
    if (gone) return;
    turn = [Math.cos(ground.gridAngle), Math.sin(ground.gridAngle)];
    const set = createCampusTiles(new Set(campus.tiles), uniforms.uWearT.value, (name) => picture(`campus/${name}`), () => (uniforms.uWearB.value = set.texture()!), Math.min(4, anisotropyOf(ctx)));
    {
      const size = ctx.quality === 'high' ? '2k' : '1k';
      const [a, b, mirror, color, nrm, ...relief] = await Promise.all(['mask_a', 'mask_b', 'mirror', `decal_color_${size}`, `decal_nrm_${size}`, 'detail_0', 'detail_1', 'detail_2', 'detail_3'].map(picture)) as [CompressedTexture, CompressedTexture, CompressedTexture, CompressedTexture, CompressedTexture, ...CompressedTexture[]];
      const pools = await fetchJson<{ pools: [number, number][]; exposure: [number, number]; ground: number }>(ctx, `${WEAR_DIR}mirror.json`);
      const list = await fetchJson<DecalList>(ctx, `${WEAR_DIR}decals.json`);
      if (gone) return [a, b, mirror, color, nrm, ...relief].forEach((t) => t.dispose());
      set.put(CORNER_LAYER, b);
      owned.push(color, nrm);
      uniforms.uWearP.value.forEach((p, i) => p.set(...pools.pools[i]!, 1 / pools.exposure[i % 2]!, pools.ground));
      // Few slots: with the aerial photos under it the ground uses all 16 pictures a shader may read.
      const array = stack('wear:detail', relief, anisotropyOf(ctx));
      const masks = stack('wear:mask_a+mirror', [a, mirror], anisotropyOf(ctx));
      owned.push(array, masks);
      uniforms.uWearA.value = masks;
      uniforms.uWearD.value = array;
      uniforms.uWearOn.value = 1;
      uniforms.uWearC.value = campus.tiles.length ? 1 : 0;
      if (campus.tiles.length) tiles = set;
      else owned.push(set.texture()!);
      color.colorSpace = SRGBColorSpace;
      decals = createDecals(decalGeometry(list, (x, z) => ground.heightAt(x, z)), color, nrm);
      ctx.scene.add(decals);
      if (campus.tiles.length && hasFile(ctx, WEAR_MARKS)) {
        const packed = new Uint8Array(await fetchBuffer(ctx, WEAR_MARKS));
        if (gone) return;
        marks = createCampusMarks(readMarks(inflateSync(packed), campus, ground.gridAngle), (x, z) => ground.heightAt(x, z), decals.material);
        ctx.scene.add(marks.mesh);
      }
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
    update(dt, ctx) {
      const { x, z } = ctx.camera.position;
      const round = tiles?.update(x * turn[0] - z * turn[1], x * turn[1] + z * turn[0], dt);
      if (round) void track(ctx, round);
      marks?.update(x * turn[0] - z * turn[1], x * turn[1] + z * turn[0]);
      if (!decals) return;
      decals.visible = Math.max(CORNER.minX - x, x - CORNER.maxX, CORNER.minZ - z, z - CORNER.maxZ) < SEEN[1];
    },
    dispose() {
      gone = true;
      setGroundWear(null);
      marks?.dispose();
      decals?.removeFromParent();
      decals?.geometry.dispose();
      decals?.material.dispose();
      for (const t of owned) t.dispose();
      tiles?.dispose();
      loader?.dispose();
    },
  };
}
