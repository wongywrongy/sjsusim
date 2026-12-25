/**
 * What the light adds to hand-made buildings (GLBs) once they are in the scene. Three switches, each a shader define that
 * chunks.ts reads:
 *
 *   LC_BAKED   one more picture on the second set of UVs, in the glTF occlusion slot (that it is there is enough; the
 *              manifest's `model.baked` is not read), with R = occlusion, G = share of the sky that is seen, B = light from fixed lamps.
 *   LC_EVENING the material says `"extras": { "night": "windows" }` in the GLB: its emission fades in with the lamps.
 *   LC_ROOMS   window glass: mirrors what stands around and has rooms behind it, some of them lit after dark (glass.ts;
 *              LC_PANES: the geometry says where each window is, see panes.ts). Glass is a material with "glass" in its name, or the
 *              dark and smooth part of a material with a roughness picture (atlases, and far models that have it all in one).
 *
 * The loader calls prepareModel() on a building's GLB before its shaders are compiled; what it misses is found later.
 */
import { type Material, Matrix4, type Mesh, type MeshStandardMaterial, type Object3D, Vector2 } from 'three';
import type { BuildingEntry } from '../../shared/types';
import { glassCasts, watchGlass } from '../stream/shadow';
import { addPanes } from './panes';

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

/** Ground floor level and height of a storey, for rooms behind glass whose windows cannot be told apart. */
const storeys = new Map<string, Vector2>();
const NO_STOREY = new Vector2(0, 4);
const storeyOf = (id: string): Vector2 => {
  let v = storeys.get(id);
  if (!v) storeys.set(id, (v = NO_STOREY.clone()));
  return v;
};
/** From the manifest. Materials made earlier follow, because they hold the same vector. */
export function setStoreys(buildings: Pick<BuildingEntry, 'id' | 'baseY' | 'height' | 'levels'>[]): void {
  for (const b of buildings) {
    const n = Math.max(1, b.levels ?? Math.round(b.height / 4.2));
    storeyOf(b.id).set(b.baseY, Math.max(3, Math.min(5.2, b.height / n)));
  }
}

/** One hand-made model of building `id` (OSM id with prefix). Returns how many materials were changed. */
export function prepareModel(root: Object3D, id: string): number {
  let changed = 0;
  const building = /^[wr]\d/.test(id);
  let toRoot: Matrix4 | null = null;
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    for (const worn of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) {
      const m = original(worn);
      if (!seen.has(m)) {
        seen.add(m);
        const a = setBaked(m);
        const b = setEvening(m) || (building && setRooms(m, id));
        if (a || b) changed++;
      }
      if (m.defines?.LC_PANES === undefined || mesh.geometry.getAttribute('lcPaneAt')) continue;
      if (!toRoot) {
        root.updateWorldMatrix(true, true);
        toRoot = root.matrixWorld.clone().invert();
      }
      addPanes(mesh.geometry, new Matrix4().multiplyMatrices(toRoot, mesh.matrixWorld));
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
  if (/glass/i.test(m.name)) define(m, 'LC_PANES');
  const storey = storeyOf(building);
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
    shader.uniforms.lcStorey = { value: storey };
  };
  m.customProgramCacheKey = () => `${key}|lc-rooms`;
  return true;
}
