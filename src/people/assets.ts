/** Loads bodies (public/models/people/<id>.glb) and motions, and turns them into what the shader wants. */
import {
  type BufferAttribute, BufferGeometry, type CompressedTexture, CompressedArrayTexture, DataArrayTexture, Float32BufferAttribute, Int8BufferAttribute,
  LinearFilter, LinearMipmapLinearFilter, type Mesh, type MeshStandardMaterial, RGBAFormat, type Texture, Uint16BufferAttribute, Uint32BufferAttribute, Uint8BufferAttribute,
} from 'three';
import type { AppContext } from '../app/context';
import { type ClipFile, Motions } from './motion';
import { type JointFile, Rig } from './rig';
import { PART } from './material';
import { CONVERTED_INDEX, Converted } from '../stream/converted';

/** What the crowd needs to know of a body, whoever draws it. */
export interface BodyModel {
  id: string;
  /** Finest first. */
  lods: BufferGeometry[];
  rig: Rig;
  bones: { head: number; neck: number };
  /** Has a backpack: marked in `_part`.y, so that it can be left out while it stands on the floor. */
  pack: boolean;
}
/** A body of public/models/people: pictures of its own, drawn by the crowd's batch. */
export interface PersonModel extends BodyModel {
  color: Texture;
  relief: Texture;
}

/** Own arrays, tightly packed and all alike, so that every body fits in the same batch. */
function plain(src: BufferGeometry, unit: number): BufferGeometry {
  const g = new BufferGeometry();
  const get = (n: string) => src.getAttribute(n) as BufferAttribute;
  const lid = src.getAttribute('_blink') as BufferAttribute | undefined;
  const n = get('position').count;
  const pos = new Float32Array(n * 3), nor = new Int8Array(n * 4), uv = new Uint16Array(n * 2), bones = new Uint8Array(n * 4), weights = new Uint8Array(n * 4), part = new Uint8Array(n * 4), blink = new Int8Array(n * 4);
  const [p, q, u, b, w, k] = [get('position'), get('normal'), get('uv'), get('_bones'), get('_weights'), get('_part')];
  for (let i = 0; i < n; i++) {
    for (let c = 0; c < 3; c++) {
      pos[i * 3 + c] = p.getComponent(i, c) * unit;
      nor[i * 4 + c] = Math.round(q.getComponent(i, c) * 127);
    }
    uv[i * 2] = Math.round(u.getX(i) * 65535);
    uv[i * 2 + 1] = Math.round(u.getY(i) * 65535);
    for (let c = 0; c < 4; c++) {
      bones[i * 4 + c] = b.getComponent(i, c);
      weights[i * 4 + c] = Math.round(w.getComponent(i, c) * 255);
    }
    part[i * 4] = k.getX(i);
    if (lid) for (let c = 0; c < 3; c++) blink[i * 4 + c] = Math.round(lid.getComponent(i, c) * 127);
  }
  // The only plain piece that stays this close to the middle is the backpack with its straps.
  let wide = 0, some = false;
  for (let i = 0; i < n; i++) if (part[i * 4] === PART.plain) [wide, some] = [Math.max(wide, Math.abs(pos[i * 3]!)), true];
  if (some && wide < 0.25) {
    for (let i = 0; i < n; i++) if (part[i * 4] === PART.plain) part[i * 4 + 1] = 1;
    g.userData.pack = true;
  }
  g.setAttribute('position', new Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new Int8BufferAttribute(nor, 4, true));
  g.setAttribute('uv', new Uint16BufferAttribute(uv, 2, true));
  g.setAttribute('_bones', new Uint8BufferAttribute(bones, 4));
  g.setAttribute('_weights', new Uint8BufferAttribute(weights, 4, true));
  g.setAttribute('_part', new Uint8BufferAttribute(part, 4));
  g.setAttribute('_blink', new Int8BufferAttribute(blink, 4, true));
  const index = src.index!;
  const ix = new Uint32Array(index.count);
  for (let i = 0; i < ix.length; i++) ix[i] = index.getX(i);
  g.setIndex(new Uint32BufferAttribute(ix, 1));
  g.computeBoundingBox();
  g.computeBoundingSphere();
  // Arms reach out and people sit: the resting body is not all there is.
  g.boundingSphere!.radius = 1.35;
  return g;
}

/**
 * The file to fetch for a body. Only `high` shows the largest size of its pictures, two thirds of the download, so the
 * other levels take the copy without it. `left` = how many of the largest sizes that copy lacks.
 */
async function fileOf(ctx: AppContext, path: string): Promise<{ file: string; left: number }> {
  const { assets } = ctx;
  if (ctx.settings.level !== 'high' && assets.has(CONVERTED_INDEX)) {
    const less = new Converted(await assets.json<unknown>(CONVERTED_INDEX).catch(() => null), assets).less(path);
    if (less) return { file: less, left: 1 };
  }
  return { file: path, left: 0 };
}

export async function loadPerson(ctx: AppContext, id: string): Promise<PersonModel> {
  const { file, left } = await fileOf(ctx, `models/people/${id}.glb`);
  const [bytes, { parseGLB }] = await Promise.all([ctx.assets.buffer(file), import('../app/gltf')]);
  const scene = await parseGLB(bytes, ctx.renderer, '');
  const data = scene.userData as { unit: number; joints: JointFile[] };
  const lods: BufferGeometry[] = [];
  let material: MeshStandardMaterial | null = null;
  scene.traverse((o) => {
    const m = o as Mesh;
    const k = /^lod(\d)$/.exec(o.name)?.[1];
    if (!m.isMesh || k === undefined) return;
    lods[Number(k)] = plain(m.geometry, data.unit);
    m.geometry.dispose();
    material = m.material as MeshStandardMaterial;
  });
  for (const t of [material!.map!, material!.normalMap!]) t.userData.left = left;
  const at = (n: string) => data.joints.findIndex((j) => j.name === n);
  return { id, lods, rig: new Rig(data.joints), color: material!.map!, relief: material!.normalMap!, bones: { head: at('head'), neck: at('neck_01') }, pack: lods[2]!.userData.pack === true };
}

/** The same picture of several bodies as the layers of one texture. `skip` leaves out the largest sizes of the original. */
export function stack(pictures: Texture[], skip: number, anisotropy: number): Texture {
  const first = pictures[0]! as CompressedTexture;
  const levels = (t: Texture) => (t as CompressedTexture).mipmaps as unknown as { data: Uint8Array; width: number; height: number }[];
  const count = levels(first).length;
  const from = Math.min(Math.max(0, skip - ((first.userData.left as number | undefined) ?? 0)), count - 1);
  const mips = levels(first).slice(from).map((m, k) => {
    const data = new Uint8Array(m.data.byteLength * pictures.length);
    pictures.forEach((t, i) => {
      const s = levels(t)[from + k]!.data;
      data.set(new Uint8Array(s.buffer, s.byteOffset, s.byteLength), i * m.data.byteLength);
    });
    return { data, width: m.width, height: m.height };
  });
  const { width, height } = mips[0]!;
  let out: Texture;
  if ((first.format as number) === RGBAFormat) {
    // No compressed format on this device: plain pixels, and the card makes the smaller sizes.
    out = new DataArrayTexture(mips[0]!.data, width, height, pictures.length);
    out.generateMipmaps = true;
  } else out = new CompressedArrayTexture(mips as never, width, height, pictures.length, first.format as never, first.type);
  out.colorSpace = first.colorSpace;
  out.minFilter = LinearMipmapLinearFilter;
  out.magFilter = LinearFilter;
  out.anisotropy = anisotropy;
  out.needsUpdate = true;
  for (const t of pictures) t.dispose();
  return out;
}

export async function loadMotions(ctx: AppContext): Promise<Motions> {
  const [file, bytes] = await Promise.all([ctx.assets.json<ClipFile>('data/people/clips.json'), ctx.assets.buffer('data/people/clips.bin')]);
  return new Motions(file, bytes);
}
