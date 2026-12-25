/**
 * What the light adds to hand-made buildings (GLBs) once they are in the scene. Three switches, each a shader define that
 * chunks.ts reads:
 *
 *   LC_BAKED   one more picture on the second set of UVs, in the glTF occlusion slot (that it is there is enough; the
 *              manifest's `model.baked` is not read), with R = occlusion, G = share of the sky that is seen, B = light from fixed lamps.
 *   LC_EVENING the material says `"extras": { "night": "windows" }` in the GLB: its emission fades in with the lamps.
 *   LC_ROOMS   some of the rooms behind the glass are lit after dark. Glass is a material with "glass" in its name, or the
 *              dark and smooth part of a material with a roughness picture (atlases, and far models that have it all in one).
 *
 * The loader calls prepareModel() on a building's GLB before its shaders are compiled; what it misses is found later.
 */
import type { Material, Mesh, MeshStandardMaterial, Object3D } from 'three';
import { glassCasts, watchGlass } from '../stream/shadow';

const seen = new WeakSet<Material>();

/** A material that borrows everything from another one through its prototype (stream/fade.ts) stands for that one. */
function original(m: Material): Material {
  const p = Object.getPrototypeOf(m) as Material | null;
  return p && Object.hasOwn(p, 'uuid') ? original(p) : m;
}

/** Material -> how much of the made-up rooms shows. 0 while a building's real rooms are loaded behind clear glass. */
const rooms = new Map<Material, { building: string; open: { value: number } }>();
watchGlass((id) => {
  for (const r of rooms.values()) if (r.building === id) r.open.value = glassCasts(id) ? 1 : 0;
});

/** One hand-made model of building `id` (OSM id with prefix). Returns how many materials were changed. */
export function prepareModel(root: Object3D, id: string): number {
  let changed = 0;
  const building = /^[wr]\d/.test(id);
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    for (const worn of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) {
      const m = original(worn);
      if (seen.has(m)) continue;
      seen.add(m);
      const a = setBaked(m);
      const b = setEvening(m) || (building && setRooms(m, id));
      if (a || b) changed++;
    }
  });
  return changed;
}

/**
 * Look through the models below `root` (groups named "model:<id>"). Cheap to call again and
 * again: a material is only looked at once. Returns how many were changed.
 */
export function prepareModels(root: Object3D): number {
  let changed = 0;
  for (const holder of root.children) {
    if (!holder.name.startsWith('model:')) continue;
    changed += prepareModel(holder, holder.name.slice(6));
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
export function setRooms(material: Material, building = ''): boolean {
  const m = material as MeshStandardMaterial;
  if (!m.isMeshStandardMaterial || m.userData.rooms === false || m.userData.night !== undefined) return false;
  if (!m.roughnessMap && (!/glass/i.test(m.name) || m.emissiveMap)) return false;
  if (!define(m, 'LC_ROOMS')) return false;
  // Glass that nobody can see through hides the real rooms too, so it keeps the made-up ones.
  const open = { value: m.transparent && !glassCasts(building) ? 0 : 1 };
  if (m.transparent) {
    rooms.set(m, { building, open });
    m.addEventListener('dispose', () => rooms.delete(m));
  }
  const before = m.onBeforeCompile;
  const key = m.customProgramCacheKey();
  m.onBeforeCompile = (shader, renderer) => {
    before.call(m, shader, renderer);
    shader.uniforms.lcOpen = open;
  };
  m.customProgramCacheKey = () => `${key}|lc-rooms`;
  return true;
}
