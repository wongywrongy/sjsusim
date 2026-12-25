/**
 * What the light adds to hand-made buildings (GLBs) once they are in the scene. Three switches, each a shader define that
 * chunks.ts reads:
 *
 *   LC_BAKED   the manifest entry says `model.baked`: one more picture on the second set of UVs, in the glTF occlusion
 *              slot, with R = occlusion, G = share of the sky that is seen, B = light from fixed lamps.
 *   LC_EVENING the material says `"extras": { "night": "windows" }` in the GLB: its emission fades in with the lamps.
 *   LC_ROOMS   glass (by its name) that has no emission of its own: some of the rooms behind it are lit after dark.
 */
import type { Material, Mesh, MeshStandardMaterial, Object3D } from 'three';

const seen = new WeakSet<Material>();

/** A material that borrows everything from another one through its prototype (stream/fade.ts) stands for that one. */
function original(m: Material): Material {
  const p = Object.getPrototypeOf(m) as Material | null;
  return p && Object.hasOwn(p, 'uuid') ? original(p) : m;
}

/**
 * Look through the models below `root` (groups named "model:<id>"). `baked` lists the ids with baked maps. Cheap to call
 * again and again: a material is only looked at once. Returns how many were changed.
 */
export function prepareModels(root: Object3D, baked: ReadonlySet<string>): number {
  let changed = 0;
  for (const holder of root.children) {
    if (!holder.name.startsWith('model:')) continue;
    const isBaked = baked.has(holder.name.slice(6));
    holder.traverse((o) => {
      const mesh = o as Mesh;
      if (!mesh.isMesh) return;
      for (const worn of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) {
        const m = original(worn);
        if (seen.has(m)) continue;
        seen.add(m);
        const a = isBaked && setBaked(m);
        const b = setEvening(m) || setRooms(m);
        if (a || b) changed++;
      }
    });
  }
  return changed;
}

function define(m: Material, name: string): boolean {
  if (m.defines?.[name] !== undefined) return false;
  m.defines = { ...m.defines, [name]: '' };
  m.needsUpdate = true;
  return true;
}

/** Baked maps on. False when the material has no picture on the second UV set. */
export function setBaked(material: Material): boolean {
  const m = material as MeshStandardMaterial;
  if (!m.aoMap || m.aoMap.channel !== 1 || !define(m, 'LC_BAKED')) return false;
  m.aoMapIntensity = 1;
  return true;
}

/** Emission that belongs to the evening: off by day, fading in with the lamps. */
export function setEvening(material: Material): boolean {
  return material.userData.night !== undefined && define(material, 'LC_EVENING');
}

/** Lit rooms behind plain glass. Railings and canopies stay dark: give them a name without "glass", or `userData.rooms = false`. */
export function setRooms(material: Material): boolean {
  const m = material as MeshStandardMaterial;
  if (!m.isMeshStandardMaterial || !/glass/i.test(m.name) || m.emissiveMap || m.userData.rooms === false || m.userData.night !== undefined) return false;
  return define(m, 'LC_ROOMS');
}
