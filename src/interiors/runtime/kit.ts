/**
 * The looks of the furniture: one GLB with a mesh per item, and the pictures every interior surface uses. The shared kit
 * is loaded with the first building that needs it and freed with the last. A building's own kit comes and goes with it.
 */
import {
  type BufferAttribute, BufferGeometry, CompressedArrayTexture, type CompressedPixelFormat, DataArrayTexture, Float32BufferAttribute, Int16BufferAttribute, Int8BufferAttribute,
  LinearFilter, LinearMipmapLinearFilter, type Mesh, type Object3D, RGBAFormat, RepeatWrapping, SRGBColorSpace, type Texture, Uint8BufferAttribute, UnsignedByteType, Vector3, type WebGLRenderer,
} from 'three';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import type { AppContext } from '../../app/context';
import type { KitData } from '../types';
import { plainPictures } from './material';

export interface ItemLook {
  solid?: BufferGeometry;
  glass?: BufferGeometry;
}

export type ItemLooks = Map<string, ItemLook>;

export interface KitLooks {
  /** Items of the shared kit and of the building's own one. */
  kit: KitData;
  /** Item name, or "<item>_lod1". */
  items: ItemLooks;
  pictures: Texture;
  textureBytes: number;
  /** Lets go of what this building was using. */
  release(): void;
}

interface SharedLooks {
  items: ItemLooks;
  pictures: Texture;
  textureBytes: number;
}

/** Pictures: public/textures are not ours, so they live beside the models: models/interiors/kit/<layer>.ktx2 (or .webp while they change a lot). */
export const pictureOf = (kit: KitData, layer: string, ext: string) => kit.model.replace(/\.glb$/, `/${layer}.${ext}`);

let shared: { looks: Promise<SharedLooks>; users: number } | null = null;

/** `kit`: the building's, with its own items already added to the shared ones (data.ts, addKit). */
export async function useKit(app: AppContext, kit: KitData): Promise<KitLooks> {
  shared ??= { looks: load(app, kit), users: 0 };
  shared.users++;
  let own: ItemLooks | null = null;
  try {
    const [all, extra] = await Promise.all([shared.looks, kit.extra ? loadItems(app, kit.extra) : null]);
    own = extra;
    let used = true;
    return {
      kit,
      items: extra ? new Map([...all.items, ...extra]) : all.items,
      pictures: all.pictures,
      textureBytes: all.textureBytes,
      release() {
        if (!used) return;
        used = false;
        if (own) drop(own);
        releaseShared();
      },
    };
  } catch (e) {
    releaseShared();
    throw e;
  }
}

function releaseShared(): void {
  if (!shared || --shared.users > 0) return;
  const old = shared;
  shared = null;
  void old.looks.then((k) => {
    k.pictures.dispose();
    drop(k.items);
  }, () => undefined);
}

function drop(items: ItemLooks): void {
  for (const i of items.values()) {
    i.solid?.dispose();
    i.glass?.dispose();
  }
}

async function load(app: AppContext, kit: KitData): Promise<SharedLooks> {
  const [items, pictures] = await Promise.all([loadItems(app, kit.model), loadPictures(app, kit)]);
  return { items, pictures: pictures.texture, textureBytes: pictures.bytes };
}

async function loadItems(app: AppContext, model: string): Promise<ItemLooks> {
  const items: ItemLooks = new Map();
  if (!app.assets.has(model)) return items;
  const { parseGLB } = await import('../../app/gltf');
  const root = await parseGLB(await app.assets.buffer(model), app.renderer, '');
  root.updateMatrixWorld(true);
  for (const node of root.children) items.set(node.name, itemLook(node));
  return items;
}

/** Splits a kit node into its solid and its glass part, with plain arrays a batch can copy. */
export function itemLook(node: Object3D): ItemLook {
  const look: ItemLook = {};
  node.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    const part = (mesh.material as { name?: string }).name === 'glass' ? 'glass' : 'solid';
    look[part] = plainGeometry(mesh);
    mesh.geometry.dispose();
  });
  return look;
}

const v = new Vector3();

export function plainGeometry(mesh: Mesh): BufferGeometry {
  const g = mesh.geometry;
  const pos = g.getAttribute('position');
  const nor = g.getAttribute('normal');
  const uv = g.getAttribute('uv');
  const tint = g.getAttribute('color');
  const n = pos.count;
  const P = new Float32Array(n * 3);
  const N = new Int8Array(n * 4);
  const U = new Int16Array(n * 2);
  const T = new Uint8Array(n * 4);
  for (let i = 0; i < n; i++) {
    v.fromBufferAttribute(pos as BufferAttribute, i).applyMatrix4(mesh.matrixWorld).toArray(P, i * 3);
    N[i * 4] = Math.round(nor.getX(i) * 127);
    N[i * 4 + 1] = Math.round(nor.getY(i) * 127);
    N[i * 4 + 2] = Math.round(nor.getZ(i) * 127);
    U[i * 2] = uv.getX(i);
    U[i * 2 + 1] = uv.getY(i);
    T[i * 4] = Math.round(tint.getX(i) * 255);
    T[i * 4 + 1] = Math.round(tint.getY(i) * 255);
    T[i * 4 + 2] = Math.round(tint.getZ(i) * 255);
    T[i * 4 + 3] = Math.round(tint.getW(i) * 255);
  }
  const out = new BufferGeometry();
  out.setAttribute('position', new Float32BufferAttribute(P, 3));
  const normal = new Int8BufferAttribute(N, 4);
  normal.normalized = true;
  out.setAttribute('normal', normal);
  out.setAttribute('iUv', new Int16BufferAttribute(U, 2));
  const t = new Uint8BufferAttribute(T, 4);
  t.normalized = true;
  out.setAttribute('iTint', t);
  out.setIndex(Array.from(g.getIndex()!.array));
  out.computeBoundingBox();
  out.computeBoundingSphere();
  return out;
}

// ---------- pictures ----------

async function loadPictures(app: AppContext, kit: KitData): Promise<{ texture: Texture; bytes: number }> {
  const layers = kit.surfaces?.layers ?? ['plain'];
  const small = app.settings.level === 'low';
  if (layers.every((l) => app.assets.has(pictureOf(kit, l, 'ktx2')))) return ktx2Pictures(app, layers.map((l) => pictureOf(kit, l, 'ktx2')), small);
  const have = layers.map((l) => pictureOf(kit, l, 'webp'));
  if (!have.some((p) => app.assets.has(p))) return { texture: plainPictures(layers.length), bytes: 0 };
  return webpPictures(app, have, small ? 512 : 1024);
}

/** Uncompressed: for the time while the pictures are being made. */
async function webpPictures(app: AppContext, paths: string[], size: number): Promise<{ texture: Texture; bytes: number }> {
  const data = new Uint8Array(size * size * 4 * paths.length);
  for (let i = 0; i < data.length; i += 4) data.set([188, 188, 188, 128], i);
  await Promise.all(
    paths.map(async (p, i) => {
      if (!app.assets.has(p)) return;
      // colour without its alpha multiplied in: the alpha holds the relief
      const bmp = await createImageBitmap(new Blob([await app.assets.buffer(p)]), { premultiplyAlpha: 'none', colorSpaceConversion: 'none', resizeWidth: size, resizeHeight: size });
      data.set(await pixels(bmp, app.renderer), i * size * size * 4);
      bmp.close();
    }),
  );
  const t = new DataArrayTexture(data, size, size, paths.length);
  t.format = RGBAFormat;
  t.type = UnsignedByteType;
  t.colorSpace = SRGBColorSpace;
  finish(t, app);
  t.generateMipmaps = true;
  return { texture: t, bytes: data.length * 1.33 };
}

/** Reads a bitmap back through WebGL, because a 2D canvas would multiply the alpha in and lose colour. */
async function pixels(bmp: ImageBitmap, renderer: WebGLRenderer): Promise<Uint8Array> {
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const tex = gl.createTexture();
  const fb = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, bmp);
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  const out = new Uint8Array(bmp.width * bmp.height * 4);
  gl.readPixels(0, 0, bmp.width, bmp.height, gl.RGBA, gl.UNSIGNED_BYTE, out);
  gl.deleteFramebuffer(fb);
  gl.deleteTexture(tex);
  renderer.resetState();
  return out;
}

function finish(t: Texture, app: AppContext): void {
  t.wrapS = t.wrapT = RepeatWrapping;
  t.magFilter = LinearFilter;
  t.minFilter = LinearMipmapLinearFilter;
  t.anisotropy = Math.min(app.settings.anisotropy, app.renderer.capabilities.getMaxAnisotropy());
  t.userData.shared = true;
  t.needsUpdate = true;
}

interface Level {
  data: Uint8Array;
  width: number;
  height: number;
}

/** One file per layer, joined into one array texture in the format the graphics card reads directly. */
async function ktx2Pictures(app: AppContext, paths: string[], small: boolean): Promise<{ texture: Texture; bytes: number }> {
  const loader = new KTX2Loader().detectSupport(app.renderer);
  try {
    const parts = await Promise.all(paths.map(async (p) => parse(loader, await app.assets.buffer(p))));
    const first = parts[0]!;
    const drop = small ? 1 : 0;
    const count = (first.mipmaps as unknown as Level[]).length;
    const mips: Level[] = [];
    let bytes = 0;
    for (let l = drop; l < count; l++) {
      const levels = parts.map((p) => (p.mipmaps as unknown as Level[])[l]!);
      const size = levels[0]!.data.length;
      if (levels.some((x) => x.data.length !== size)) throw new Error('interior pictures differ in size or format');
      const data = new Uint8Array(size * levels.length);
      levels.forEach((x, i) => data.set(x.data, i * size));
      bytes += data.length;
      mips.push({ data, width: levels[0]!.width, height: levels[0]!.height });
    }
    const t = new CompressedArrayTexture(mips as never, mips[0]!.width, mips[0]!.height, parts.length, first.format as CompressedPixelFormat, UnsignedByteType);
    t.colorSpace = SRGBColorSpace;
    finish(t, app);
    t.generateMipmaps = false;
    for (const p of parts) p.dispose();
    return { texture: t, bytes };
  } finally {
    loader.dispose();
  }
}

function parse(loader: KTX2Loader, buffer: ArrayBuffer): Promise<Texture> {
  return new Promise((resolve, reject) => (loader as unknown as { parse(b: ArrayBuffer, ok: (t: Texture) => void, bad: (e: unknown) => void): void }).parse(buffer, resolve, reject));
}
