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
import { LOOKS, dressOf, putOn, wears } from './sheets';
import type { Wear } from './dress';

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
 * With `covers`, a wall whose top stands under a roof, a soffit or a deep eave is known as dry: its second number is 0.
 */
export function wallDrops(positions: ArrayLike<number>, index: ArrayLike<number> | null, covers?: Covers): Float32Array {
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
  const lean = new Float32Array(n * 2); // which way the wall at each vertex faces, on the map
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
      lean[2 * v] += nx / len;
      lean[2 * v + 1] += nz / len;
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
    const far = Math.hypot(lean[2 * i] as number, lean[2 * i + 1] as number);
    const x = p(i, 0) + ((lean[2 * i] as number) / (far || 1)) * REACH;
    const z = p(i, 2) + ((lean[2 * i + 1] as number) / (far || 1)) * REACH;
    out[2 * i + 1] = covers && far > 0 && covers.over(x, z, (top[r] as number) - 0.3, (top[r] as number) + 3) ? 0 : 1;
  }
  return out;
}

/** A roof has to stand out this far (meters) over a wall to keep the rain off its top. Sills and copings do not. */
const REACH = 0.6;
const CELL = 2;
const cell = (x: number, z: number): number => Math.floor(x / CELL) * 73856093 + Math.floor(z / CELL) * 19349663;

/** Everything that faces down (soffits, eaves, the floor above a recessed wall), to ask what stands under a roof. */
export class Covers {
  /** Per triangle: x and z of its three corners, then its mean height. */
  private readonly tris: number[] = [];
  private readonly cells = new Map<number, number[]>();

  add(positions: ArrayLike<number>, index: ArrayLike<number> | null): void {
    const count = index ? Math.floor(index.length / 3) : Math.floor(positions.length / 9);
    const p = (i: number, k: number): number => positions[3 * i + k] as number;
    for (let t = 0; t < count; t++) {
      const a = index ? (index[3 * t] as number) : 3 * t;
      const b = index ? (index[3 * t + 1] as number) : 3 * t + 1;
      const c = index ? (index[3 * t + 2] as number) : 3 * t + 2;
      const ux = p(b, 0) - p(a, 0), uy = p(b, 1) - p(a, 1), uz = p(b, 2) - p(a, 2);
      const vx = p(c, 0) - p(a, 0), vy = p(c, 1) - p(a, 1), vz = p(c, 2) - p(a, 2);
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      const len = Math.hypot(nx, ny, nz);
      if (len < 0.02 || ny > -0.7 * len) continue;
      const x0 = Math.floor(Math.min(p(a, 0), p(b, 0), p(c, 0)) / CELL), x1 = Math.floor(Math.max(p(a, 0), p(b, 0), p(c, 0)) / CELL);
      const z0 = Math.floor(Math.min(p(a, 2), p(b, 2), p(c, 2)) / CELL), z1 = Math.floor(Math.max(p(a, 2), p(b, 2), p(c, 2)) / CELL);
      if ((x1 - x0 + 1) * (z1 - z0 + 1) > 20_000) continue;
      const id = this.tris.length / 7;
      this.tris.push(p(a, 0), p(a, 2), p(b, 0), p(b, 2), p(c, 0), p(c, 2), (p(a, 1) + p(b, 1) + p(c, 1)) / 3);
      for (let ix = x0; ix <= x1; ix++) {
        for (let iz = z0; iz <= z1; iz++) {
          const key = cell(ix * CELL, iz * CELL);
          const list = this.cells.get(key);
          if (list) list.push(id);
          else this.cells.set(key, [id]);
        }
      }
    }
  }

  /** Is there an underside above this spot of the map, between these two heights? */
  over(x: number, z: number, from: number, to: number): boolean {
    const list = this.cells.get(cell(x, z));
    if (!list) return false;
    const q = this.tris;
    for (const id of list) {
      const o = id * 7;
      const y = q[o + 6] as number;
      if (y < from || y > to) continue;
      const ax = q[o] as number, az = q[o + 1] as number, bx = q[o + 2] as number, bz = q[o + 3] as number, cx = q[o + 4] as number, cz = q[o + 5] as number;
      const d1 = (x - bx) * (az - bz) - (ax - bx) * (z - bz);
      const d2 = (x - cx) * (bz - cz) - (bx - cx) * (z - cz);
      const d3 = (x - ax) * (cz - az) - (cx - ax) * (z - az);
      if (!((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0))) return true;
    }
    return false;
  }
}

const scratch = new Vector3();

/** The mesh's corners in world meters, or null for a mesh too large to look through. */
function worldCorners(mesh: Mesh): Float32Array | null {
  const pos = (mesh.geometry as BufferGeometry).getAttribute('position');
  if (!pos || pos.count > 600_000) return null;
  mesh.updateWorldMatrix(true, false);
  const world = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    scratch.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
    world[3 * i] = scratch.x;
    world[3 * i + 1] = scratch.y;
    world[3 * i + 2] = scratch.z;
  }
  return world;
}

/** The undersides of everything below `root` (not its plants), with the corners it had to work out on the way. */
function coversOf(root: Object3D): { covers: Covers; corners: Map<Mesh, Float32Array> } {
  const covers = new Covers();
  const corners = new Map<Mesh, Float32Array>();
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    const first = (Array.isArray(mesh.material) ? mesh.material[0] : mesh.material) as Material | undefined;
    if (first && (first.alphaTest > 0 || /leaf|ivy|plant/i.test(first.name))) return;
    const world = worldCorners(mesh);
    if (!world) return;
    corners.set(mesh, world);
    const index = (mesh.geometry as BufferGeometry).index;
    covers.add(world, index ? index.array : null);
  });
  return { covers, corners };
}

function addEdges(mesh: Mesh, known: { covers: Covers; corners: Map<Mesh, Float32Array> }): boolean {
  const g = mesh.geometry as BufferGeometry;
  if (g.getAttribute('sfEdge')) return true;
  const world = known.corners.get(mesh) ?? worldCorners(mesh);
  if (!world) return false;
  g.setAttribute('sfEdge', new BufferAttribute(wallDrops(world, g.index ? g.index.array : null, known.covers), 2));
  return true;
}

const meshes = new WeakSet<Object3D>();

function materialNames(root: Object3D): Set<string> {
  const names = new Set<string>();
  root.traverse((o) => {
    for (const m of [(o as Mesh).material ?? []].flat()) names.add(m.name);
  });
  return names;
}

/** Every mesh below `root` that has not been looked at yet. Cheap to call every frame. Returns how many were new. */
export function enrolModel(root: Object3D, edges = true): number {
  let fresh = 0;
  let known: { covers: Covers; corners: Map<Mesh, Float32Array> } | null = null;
  let dress: Readonly<Record<string, Wear>> | null | undefined;
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh || meshes.has(mesh)) return;
    if (dress === undefined && (dress = dressOf(materialNames(root)))) wears(root, dress);
    meshes.add(mesh);
    fresh++;
    counts.meshes++;
    for (const worn of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) {
      const wear = dress?.[worn.name];
      const fits = wear && !seen.has(original(worn));
      const cls = enrol(worn, wear && LOOKS[wear.sheet].cls);
      if (fits && cls) putOn(original(worn) as MeshStandardMaterial, wear);
      if (!cls || !edges || uniformsOf(cls).sfB.value.z <= 0) continue;
      const t0 = performance.now();
      known ??= coversOf(root);
      if (addEdges(mesh, known)) enrol(worn, cls, true);
      counts.edgeMs += performance.now() - t0;
    }
  });
  return fresh;
}
