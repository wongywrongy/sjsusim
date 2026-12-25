/**
 * FacadeResult -> three.js meshes.
 *
 * Parts are merged by material FAMILY (brick, stucco, glass...), so a batch of any number of
 * buildings is at most one draw per family. What distinguishes the keys inside a family (tint,
 * roughness, metalness, glass interior type) and the per-vertex ambient occlusion travel in two
 * byte attributes that `materials.ts` reads:
 *
 *   fkColor  u8 x4 normalized   rgb = tint in sRGB, a = ambient occlusion
 *   fkAux    u8 x4 normalized   x = roughness, y = metalness, z = kind / 255, w = per-building random
 *
 * Vertex layout: position f32 x3, normal i8 x3, uv f32 x2 (meters), fkColor, fkAux = 31 bytes.
 */
import { BufferAttribute, BufferGeometry, Group, type Material, Mesh } from 'three';
import type { FacadeResult } from '../../../shared/types';
import { materialDef, type Family } from '../core/palette';

export const FAMILIES: readonly Family[] = ['brick', 'concrete', 'stucco', 'siding', 'shingle', 'tile', 'gravel', 'metal', 'paint', 'glass', 'void'];

/** Roughness of a family when the key does not set its own. */
export const FAMILY_ROUGHNESS: Readonly<Record<Family, number>> = {
  brick: 0.92, concrete: 0.9, stucco: 0.94, siding: 0.72, shingle: 0.95, tile: 0.82, gravel: 0.96, metal: 0.5, paint: 0.6, glass: 0.07, void: 1,
};

class FamilyBuffer {
  count = 0;
  cap = 1024;
  pos = new Float32Array(this.cap * 3);
  nrm = new Int8Array(this.cap * 3);
  uv = new Float32Array(this.cap * 2);
  col = new Uint8Array(this.cap * 4);
  aux = new Uint8Array(this.cap * 4);
  idxCount = 0;
  idxCap = 2048;
  idx = new Uint32Array(this.idxCap);

  reserve(vertices: number, indices: number): void {
    if (this.count + vertices > this.cap) {
      while (this.count + vertices > this.cap) this.cap *= 2;
      const grow = <T extends Float32Array | Int8Array | Uint8Array>(old: T, size: number): T => {
        const next = new (old.constructor as new (n: number) => T)(size);
        next.set(old);
        return next;
      };
      this.pos = grow(this.pos, this.cap * 3);
      this.nrm = grow(this.nrm, this.cap * 3);
      this.uv = grow(this.uv, this.cap * 2);
      this.col = grow(this.col, this.cap * 4);
      this.aux = grow(this.aux, this.cap * 4);
    }
    if (this.idxCount + indices > this.idxCap) {
      while (this.idxCount + indices > this.idxCap) this.idxCap *= 2;
      const next = new Uint32Array(this.idxCap);
      next.set(this.idx);
      this.idx = next;
    }
  }
}

const byte = (v: number): number => (v <= 0 ? 0 : v >= 1 ? 255 : Math.round(v * 255));

export interface BatchStats {
  buildings: number;
  triangles: number;
  vertices: number;
  /** Bytes of vertex and index data handed to the GPU. */
  bytes: number;
  /** One per family present. */
  draws: number;
}

export interface MeshOptions {
  name?: string;
  castShadow?: boolean;
  receiveShadow?: boolean;
}

/** Collects any number of FacadeResults and turns them into one mesh per material family. */
export class FacadeBatch {
  private readonly bufs = new Map<Family, FamilyBuffer>();
  buildings = 0;
  triangles = 0;

  /**
   * @param x,y,z   where the building's anchor sits in the batch's space
   * @param gain    brightness factor for this building's walls and roofs (neighbours should not match exactly)
   * @param random  0..1, constant over the building; the glass shader uses it to vary lit windows and blinds
   */
  add(result: FacadeResult, x = 0, y = 0, z = 0, gain = 1, random = 0): void {
    this.buildings++;
    for (const part of result.parts) {
      const def = materialDef(part.material);
      const family = def.family;
      let b = this.bufs.get(family);
      if (!b) this.bufs.set(family, (b = new FamilyBuffer()));
      const n = part.positions.length / 3;
      b.reserve(n, part.indices.length);
      const tinted = family !== 'glass' && family !== 'void';
      const g = tinted ? gain : 1;
      const r8 = byte((((def.color >> 16) & 255) / 255) * g);
      const g8 = byte((((def.color >> 8) & 255) / 255) * g);
      const b8 = byte(((def.color & 255) / 255) * g);
      const rough = byte(def.roughness ?? FAMILY_ROUGHNESS[family]);
      const metal = byte(def.metalness ?? 0);
      const kind = Math.max(0, Math.min(255, Math.round(def.interior ?? 0)));
      const rnd = byte(random);
      const base = b.count;
      const { positions, normals, uvs, ao } = part;
      for (let i = 0; i < n; i++) {
        const o = base + i;
        b.pos[o * 3] = (positions[i * 3] as number) + x;
        b.pos[o * 3 + 1] = (positions[i * 3 + 1] as number) + y;
        b.pos[o * 3 + 2] = (positions[i * 3 + 2] as number) + z;
        b.nrm[o * 3] = Math.round((normals[i * 3] as number) * 127);
        b.nrm[o * 3 + 1] = Math.round((normals[i * 3 + 1] as number) * 127);
        b.nrm[o * 3 + 2] = Math.round((normals[i * 3 + 2] as number) * 127);
        b.uv[o * 2] = uvs[i * 2] as number;
        b.uv[o * 2 + 1] = uvs[i * 2 + 1] as number;
        b.col[o * 4] = r8;
        b.col[o * 4 + 1] = g8;
        b.col[o * 4 + 2] = b8;
        b.col[o * 4 + 3] = ao ? byte(ao[i] as number) : 255;
        b.aux[o * 4] = rough;
        b.aux[o * 4 + 1] = metal;
        b.aux[o * 4 + 2] = kind;
        b.aux[o * 4 + 3] = rnd;
      }
      const src = part.indices;
      for (let i = 0; i < src.length; i++) b.idx[b.idxCount + i] = (src[i] as number) + base;
      b.count += n;
      b.idxCount += src.length;
      this.triangles += src.length / 3;
    }
  }

  get stats(): BatchStats {
    let vertices = 0;
    let bytes = 0;
    let draws = 0;
    for (const b of this.bufs.values()) {
      if (b.idxCount === 0) continue;
      vertices += b.count;
      bytes += b.count * 31 + b.idxCount * (b.count > 65535 ? 4 : 2);
      draws++;
    }
    return { buildings: this.buildings, triangles: this.triangles, vertices, bytes, draws };
  }

  /** One mesh per family, in a fixed order. `material` maps a family to its (shared) material. */
  toGroup(material: (family: Family) => Material, opts: MeshOptions = {}): Group {
    const group = new Group();
    group.name = opts.name ?? 'facade';
    for (const family of FAMILIES) {
      const b = this.bufs.get(family);
      if (!b || b.idxCount === 0) continue;
      const geo = new BufferGeometry();
      geo.setAttribute('position', new BufferAttribute(b.pos.slice(0, b.count * 3), 3));
      geo.setAttribute('normal', new BufferAttribute(b.nrm.slice(0, b.count * 3), 3, true));
      geo.setAttribute('uv', new BufferAttribute(b.uv.slice(0, b.count * 2), 2));
      geo.setAttribute('fkColor', new BufferAttribute(b.col.slice(0, b.count * 4), 4, true));
      geo.setAttribute('fkAux', new BufferAttribute(b.aux.slice(0, b.count * 4), 4, true));
      const idx = b.idx.subarray(0, b.idxCount);
      geo.setIndex(new BufferAttribute(b.count > 65535 ? idx.slice() : Uint16Array.from(idx), 1));
      geo.computeBoundingBox();
      geo.computeBoundingSphere();
      const mesh = new Mesh(geo, material(family));
      mesh.name = `${group.name}:${family}`;
      mesh.castShadow = opts.castShadow ?? true;
      mesh.receiveShadow = opts.receiveShadow ?? true;
      mesh.matrixAutoUpdate = false;
      group.add(mesh);
    }
    group.userData.facade = this.stats;
    return group;
  }
}

/** Free the geometries of a group made by FacadeBatch.toGroup (materials are shared and stay). */
export function disposeFacadeGroup(group: Group): void {
  group.removeFromParent();
  for (const child of group.children) (child as Mesh).geometry?.dispose();
  group.clear();
}

/** One building as its own group, positioned at the origin of its anchor. */
export function facadeToGroup(result: FacadeResult, material: (family: Family) => Material, opts: MeshOptions = {}): Group {
  const batch = new FacadeBatch();
  batch.add(result);
  return batch.toGroup(material, opts);
}
