/**
 * Baked maps on hand-made buildings. A GLB whose manifest entry says `model.baked` carries one more picture on its second
 * set of UVs, in the glTF occlusion slot: R = occlusion, G = share of the sky that is seen, B = light from fixed lamps.
 * Nothing in it depends on the hour. This switches the shader's `LC_BAKED` branch on for those materials (chunks.ts).
 */
import type { Material, Mesh, MeshStandardMaterial, Object3D } from 'three';

const done = new WeakSet<Object3D>();

/**
 * Look through the models below `root` (groups named "model:<building id>") and prepare the ones listed in `ids`.
 * Cheap to call again and again: a model is only looked at once. Returns how many materials were changed.
 */
export function applyBaked(root: Object3D, ids: ReadonlySet<string>): number {
  let changed = 0;
  if (ids.size === 0) return 0;
  for (const holder of root.children) {
    if (!holder.name.startsWith('model:') || !ids.has(holder.name.slice(6))) continue;
    for (const level of holder.children) {
      if (done.has(level)) continue;
      done.add(level);
      level.traverse((o) => {
        const mesh = o as Mesh;
        if (!mesh.isMesh) return;
        for (const m of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) if (setBaked(m)) changed++;
      });
    }
  }
  return changed;
}

/** Switch one material over, for tracks that build their own. False when it has no map on the second UV set. */
export function setBaked(material: Material): boolean {
  const m = material as MeshStandardMaterial;
  if (!m.aoMap || m.aoMap.channel !== 1 || m.defines?.LC_BAKED !== undefined) return false;
  m.defines = { ...m.defines, LC_BAKED: '' };
  m.aoMapIntensity = 1;
  m.needsUpdate = true;
  return true;
}
