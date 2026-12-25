/**
 * PUTTING THE LAYER ON A MATERIAL. A material takes part by getting the define `SF_ON` and the uniforms of its class.
 * Nothing in its shader text is replaced here (chunks.ts did that once, for everybody), so this works on top of
 * Light's patches, the facade kit's and the fade materials of the streaming track.
 *
 *   enrol(material)            by the material's name (classes.ts); returns false if it is left alone
 *   enrolModel(root)           every mesh below `root`, plus the data for streaks under edges (see wallDrops)
 */
import { BufferAttribute, type BufferGeometry, DataArrayTexture, type Material, type Mesh, type MeshStandardMaterial, type Object3D, RepeatWrapping, type Texture, Vector3, Vector4 } from 'three';
import { installSurfaceChunks } from './chunks';
import { CLASSES, type SurfaceClass, classOf, classUniforms } from './classes';
import { PACK } from './pack';

type Holder<T> = { value: T };
interface ClassUniforms {
  sfA: Holder<Vector4>;
  sfB: Holder<Vector4>;
  sfC: Holder<Vector4>;
  sfD: Holder<Vector4>;
}

/** A grey stand-in until the real texture is loaded: flat, no hollows, wear in the middle of its range. */
function standIn(): DataArrayTexture {
  const layers = PACK.layers.high;
  const t = new DataArrayTexture(new Uint8Array(layers * 4).fill(128), 1, 1, layers);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.needsUpdate = true;
  return t;
}

/** Shared by every enrolled material: swap `.value` and all of them follow. */
export const shared = {
  sfMap: { value: null as Texture | null },
  /** Street grid (cos, sin), strength, meters at which the grain is gone. */
  sfG: { value: new Vector4(1, 0, 1, 70) },
  sfH: { value: new Vector4(1 / PACK.wearMeters, 0, 0, 0) },
  high: false,
};

const perClass = new Map<SurfaceClass, ClassUniforms>();

/** The uniforms of a class. One set for all its materials, so changing a number here changes every wall of that kind. */
export function uniformsOf(cls: SurfaceClass): ClassUniforms {
  let u = perClass.get(cls);
  if (!u) {
    const [a, b, c, d] = classUniforms(cls);
    u = { sfA: { value: new Vector4(...a) }, sfB: { value: new Vector4(...b) }, sfC: { value: new Vector4(...c) }, sfD: { value: new Vector4(...d) } };
    perClass.set(cls, u);
  }
  return u;
}

/** Set the class numbers again from the table (after the table or the level changed). */
export function refreshClasses(): void {
  for (const cls of CLASSES) {
    const u = uniformsOf(cls);
    const [a, b, c, d] = classUniforms(cls);
    u.sfA.value.set(...(a as [number, number, number, number]));
    u.sfB.value.set(...(b as [number, number, number, number]));
    u.sfC.value.set(...(c as [number, number, number, number]));
    u.sfD.value.set(...(d as [number, number, number, number]));
  }
}

/** A material that borrows everything from another one through its prototype (stream/fade.ts) stands for that one. */
function original(m: Material): Material {
  const p = Object.getPrototypeOf(m) as Material | null;
  return p && Object.hasOwn(p, 'uuid') ? original(p) : m;
}

const seen = new WeakMap<Material, SurfaceClass | null>();
export const counts = { materials: 0, skipped: 0, meshes: 0, edgeMs: 0 };

/**
 * Add the layer to a material. `cls`: its class if the name should not decide. Returns the class, or null when the
 * material is left alone (glass, leaves, unlit materials, names in the table that say so).
 */
export function enrol(material: Material, cls?: SurfaceClass | null, edge = false): SurfaceClass | null {
  const m = original(material) as MeshStandardMaterial;
  const known = seen.get(m);
  if (known !== undefined) {
    if (known && edge && m.defines?.SF_EDGE === undefined) {
      m.defines = { ...m.defines, SF_EDGE: '' };
      m.needsUpdate = true;
    }
    return known;
  }
  const chosen = !m.isMeshStandardMaterial || m.transparent || m.userData.surface === false ? null : cls !== undefined ? cls : classOf(m.name);
  seen.set(m, chosen);
  if (!chosen) {
    counts.skipped++;
    return null;
  }
  installSurfaceChunks();
  shared.sfMap.value ??= standIn();
  const mine = uniformsOf(chosen);
  const before = m.onBeforeCompile;
  m.onBeforeCompile = (shader, renderer) => {
    before.call(m, shader, renderer);
    Object.assign(shader.uniforms, mine, { sfMap: shared.sfMap, sfG: shared.sfG, sfH: shared.sfH });
  };
  m.defines = { ...m.defines, SF_ON: '', ...(shared.high ? { SF_HIGH: '' } : {}), ...(edge ? { SF_EDGE: '' } : {}) };
  m.needsUpdate = true;
  counts.materials++;
  return chosen;
}

/**
 * Where rain runs down a wall. For every vertex: how many meters it lies below the top of the piece of wall it belongs
 * to, and 1 if that is known (0 on roofs, floors and small parts). A "piece of wall" is what is connected and faces
 * the same way, so each wall plane of a building hangs its streaks from its own top edge.
 * `positions`: x, y, z per vertex in world meters. Returns two numbers per vertex.
 */
export function wallDrops(positions: ArrayLike<number>, index: ArrayLike<number> | null): Float32Array {
  const n = Math.floor(positions.length / 3);
  const parent = new Int32Array(n);
  for (let i = 0; i < n; i++) parent[i] = i;
  const find = (i: number): number => {
    while (parent[i] !== i) {
      parent[i] = parent[parent[i] as number] as number;
      i = parent[i] as number;
    }
    return i;
  };
  const union = (a: number, b: number): void => {
    const ra = find(a);
    const rb = find(b);
    if (ra !== rb) parent[ra] = rb;
  };
  const wall = new Uint8Array(n);
  const welded = new Map<string, number>();
  const count = index ? Math.floor(index.length / 3) : Math.floor(n / 3);
  const at = (t: number, k: number): number => (index ? (index[3 * t + k] as number) : 3 * t + k);
  const p = (i: number, k: number): number => positions[3 * i + k] as number;
  for (let t = 0; t < count; t++) {
    const a = at(t, 0);
    const b = at(t, 1);
    const c = at(t, 2);
    const ux = p(b, 0) - p(a, 0), uy = p(b, 1) - p(a, 1), uz = p(b, 2) - p(a, 2);
    const vx = p(c, 0) - p(a, 0), vy = p(c, 1) - p(a, 1), vz = p(c, 2) - p(a, 2);
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const len = Math.hypot(nx, ny, nz);
    if (len < 1e-8 || Math.abs(ny) > 0.35 * len) continue;
    union(a, b);
    union(a, c);
    // Vertices at the same place on walls that face the same way belong together even if the model split them.
    const facing = Math.round((Math.atan2(nz, nx) / Math.PI) * 8);
    for (const v of [a, b, c]) {
      wall[v] = 1;
      const key = `${Math.round(p(v, 0) * 50)},${Math.round(p(v, 1) * 50)},${Math.round(p(v, 2) * 50)},${facing}`;
      const first = welded.get(key);
      if (first === undefined) welded.set(key, v);
      else union(first, v);
    }
  }
  const top = new Float32Array(n).fill(-Infinity);
  const bottom = new Float32Array(n).fill(Infinity);
  for (let i = 0; i < n; i++) {
    if (!wall[i]) continue;
    const r = find(i);
    const y = p(i, 1);
    if (y > (top[r] as number)) top[r] = y;
    if (y < (bottom[r] as number)) bottom[r] = y;
  }
  const out = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) {
    if (!wall[i]) continue;
    const r = find(i);
    if ((top[r] as number) - (bottom[r] as number) < 0.6) continue; // kerbs, frames, trim: too small to streak
    out[2 * i] = (top[r] as number) - p(i, 1);
    out[2 * i + 1] = 1;
  }
  return out;
}

const scratch = new Vector3();

function addEdges(mesh: Mesh): boolean {
  const g = mesh.geometry as BufferGeometry;
  if (g.getAttribute('sfEdge')) return true;
  const pos = g.getAttribute('position');
  if (!pos || pos.count > 600_000) return false;
  mesh.updateWorldMatrix(true, false);
  const world = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    scratch.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
    world[3 * i] = scratch.x;
    world[3 * i + 1] = scratch.y;
    world[3 * i + 2] = scratch.z;
  }
  g.setAttribute('sfEdge', new BufferAttribute(wallDrops(world, g.index ? g.index.array : null), 2));
  return true;
}

const meshes = new WeakSet<Object3D>();

/** Every mesh below `root` that has not been looked at yet. Cheap to call every frame. Returns how many were new. */
export function enrolModel(root: Object3D, edges = true): number {
  let fresh = 0;
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh || meshes.has(mesh)) return;
    meshes.add(mesh);
    fresh++;
    counts.meshes++;
    for (const worn of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) {
      const cls = enrol(worn);
      if (!cls || !edges || uniformsOf(cls).sfB.value.z <= 0) continue;
      const t0 = performance.now();
      if (addEdges(mesh)) enrol(worn, cls, true);
      counts.edgeMs += performance.now() - t0;
    }
  });
  return fresh;
}
