/**
 * Tile meshes: one vertex buffer set per chunk, one mesh per draw group in it (or one for a region's whole far level),
 * and control over which render pass draws which mesh.
 */
import { Box3, BufferAttribute, BufferGeometry, DoubleSide, type Frustum, type Material, type Matrix4, Mesh, Sphere, Vector3, type WebGLRenderer } from 'three';
import type { GpuChunk, GpuPart } from './format';
import { casters } from './shadow';

/**
 * Tells the camera pass from the shadow passes. three.js asks every object "are you in this frustum?" once per pass,
 * the camera first, but doesn't say which pass it is. The camera's frustum is the first one seen after the frame
 * counter moves.
 */
export class Passes {
  private frame = -1;
  private camera: Frustum | null = null;
  private readonly renderer: WebGLRenderer;

  constructor(renderer: WebGLRenderer) {
    this.renderer = renderer;
  }

  isCamera(frustum: Frustum): boolean {
    if (casters.listing) return false;
    const { frame } = this.renderer.info.render;
    if (frame !== this.frame) {
      this.frame = frame;
      this.camera = frustum;
    }
    return frustum === this.camera;
  }
}

/** Width in meters of a sun shadow's view. 0 for lamps: their views narrow to a point, and they are always close. */
export function shadowWidth(frustum: Frustum): number {
  const [a, b] = frustum.planes;
  return a!.normal.dot(b!.normal) < -0.999 ? a!.constant + b!.constant : 0;
}

/**
 * Up to this many meters from the camera a building throws the shadow of its full version. That is as far as the second
 * square of the sun's shadow map reaches: a wall in there would show it if another version of itself shaded it. What
 * stands further away only throws its outline in there, and for that the light version is enough.
 */
const CASTS_FULL = 60;

/** Eight corners of a box, for tests that are exact for turned boxes. */
export function cornersOf(box: Box3, matrix: Matrix4): Float32Array {
  const out = new Float32Array(24);
  for (let i = 0; i < 8; i++) {
    corner.set(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).applyMatrix4(matrix).toArray(out, i * 3);
  }
  return out;
}
const corner = new Vector3();

/** False if all corners lie outside one of the planes. */
export function inFrustum(frustum: Frustum, c: Float32Array): boolean {
  for (const { normal: n, constant } of frustum.planes) {
    let out = true;
    for (let i = 0; i < 24 && out; i += 3) out = n.x * c[i]! + n.y * c[i + 1]! + n.z * c[i + 2]! + constant < 0;
    if (out) return false;
  }
  return true;
}

/** The camera is close enough to this box for the full version to cast. */
export const isClose = (b: Box3): boolean => {
  const { x, y, z } = casters.eye;
  return Math.hypot(Math.max(b.min.x - x, 0, x - b.max.x), Math.max(b.min.y - y, 0, y - b.max.y), Math.max(b.min.z - z, 0, z - b.max.z)) <= CASTS_FULL;
};

export interface Share {
  full: boolean;
  wide: number;
  box: Box3;
}

export class StreamMesh extends Mesh<BufferGeometry, Material> {
  /** The camera draws it. */
  seen = false;
  /** Drawn once with nothing in it, so its buffers reach the GPU before they are needed. */
  warming = false;
  /** It throws a shadow in shadow views from this many meters wide, up to that many. */
  castFrom = 0;
  castBelow = 0;
  /** Two levels share the views below `wide` meters: the full one casts while `box` is close to the camera, the light one while it isn't. */
  share: Share | null = null;
  /** World bounds. A box culls flat tiles far better than the sphere three.js uses. */
  readonly box: Box3;
  private readonly passes: Passes;

  constructor(geometry: BufferGeometry, material: Material, box: Box3, passes: Passes) {
    super(geometry, material);
    this.box = box;
    this.passes = passes;
    this.matrixAutoUpdate = false;
    this.matrixWorldAutoUpdate = false;
    this.receiveShadow = true;
    this.visible = false;
  }

  casts(from: number, below: number): void {
    this.castFrom = from;
    this.castBelow = below;
    this.castShadow = below > from;
  }

  /** Call after changing `seen`, `warming` or `casts`: meshes with nothing to do are not even visited. */
  refresh(): void {
    this.visible = this.seen || this.warming || this.castShadow;
  }

  override intersectsFrustum(frustum: Frustum): boolean {
    if (this.passes.isCamera(frustum)) return this.warming || (this.seen && frustum.intersectsBox(this.box));
    if (this.warming) return false;
    const width = shadowWidth(frustum);
    if (!(width >= this.castFrom && width < this.castBelow && frustum.intersectsBox(this.box))) return false;
    const { share } = this;
    return share === null || (width < share.wide && isClose(share.box)) === share.full;
  }

  /** The vertex arrays are dropped once the GPU has them. Collision and picking use the manifest. */
  override raycast(): void {}
}

// ---------- many tiles in one draw call ----------

/** One tile's triangles in a far mesh, and which passes draw them. */
export interface FarRange {
  readonly box: Box3;
  readonly start: number;
  readonly count: number;
  seen: boolean;
  castFrom: number;
  castBelow: number;
}

/** Index ranges for one multi-draw call. */
class DrawList {
  readonly counts: Int32Array;
  /** In bytes. */
  readonly offsets: Int32Array;
  length = 0;
  indices = 0;

  constructor(size: number) {
    this.counts = new Int32Array(size);
    this.offsets = new Int32Array(size);
  }

  clear(): void {
    this.length = this.indices = 0;
  }

  add({ start, count }: FarRange): void {
    this.indices += count;
    const last = this.length - 1;
    if (last >= 0 && this.offsets[last]! + this.counts[last]! * 2 === start * 2) {
      this.counts[last]! += count;
      return;
    }
    this.offsets[this.length] = start * 2;
    this.counts[this.length++] = count;
  }
}

interface MultiDraw {
  multiDrawElementsWEBGL(mode: number, counts: Int32Array, countsOffset: number, type: number, offsets: Int32Array, offsetsOffset: number, drawCount: number): void;
}

/**
 * The far level of a whole region: one draw call per pass instead of one per tile, still leaving out every tile that is
 * out of view or shown in better detail. Through WEBGL_multi_draw, which every current browser has.
 *
 * three.js offers multi-draw only through BatchedMesh, whose shader reads a matrix per object from a texture. This does
 * it without: three binds the program, the textures and the buffers for an empty draw, and calls back right after, when
 * all of that is still bound. The real draw goes out there.
 */
export class FarMesh extends Mesh<BufferGeometry, Material> {
  readonly ranges: readonly FarRange[];
  warming = false;
  private readonly passes: Passes;
  private readonly camera: DrawList;
  private readonly sun: DrawList;

  constructor(geometry: BufferGeometry, material: Material, ranges: readonly FarRange[], passes: Passes) {
    super(geometry, material);
    this.ranges = ranges;
    this.passes = passes;
    this.camera = new DrawList(ranges.length);
    this.sun = new DrawList(ranges.length);
    this.matrixAutoUpdate = false;
    this.matrixWorldAutoUpdate = false;
    this.receiveShadow = this.castShadow = true;
    geometry.setDrawRange(0, 0);
    this.onAfterRender = (renderer) => this.draw(renderer as WebGLRenderer, this.camera);
    this.onAfterShadow = (renderer) => this.draw(renderer as WebGLRenderer, this.sun);
  }

  override intersectsFrustum(frustum: Frustum): boolean {
    const isCamera = this.passes.isCamera(frustum);
    const list = isCamera ? this.camera : this.sun;
    list.clear();
    if (this.warming) return isCamera;
    const width = isCamera ? 0 : shadowWidth(frustum);
    for (const r of this.ranges) {
      if ((isCamera ? r.seen : width >= r.castFrom && width < r.castBelow) && frustum.intersectsBox(r.box)) list.add(r);
    }
    return list.length > 0;
  }

  private draw(renderer: WebGLRenderer, list: DrawList): void {
    if (list.length === 0) return;
    const gl = renderer.getContext();
    const multi = renderer.extensions.get('WEBGL_multi_draw') as MultiDraw | null;
    if (multi) multi.multiDrawElementsWEBGL(gl.TRIANGLES, list.counts, 0, gl.UNSIGNED_SHORT, list.offsets, 0, list.length);
    else for (let i = 0; i < list.length; i++) gl.drawElements(gl.TRIANGLES, list.counts[i]!, gl.UNSIGNED_SHORT, list.offsets[i]!);
    // three has counted the empty draw as one call; the triangles are ours to add.
    renderer.info.render.triangles += list.indices / 3;
    if (!multi) renderer.info.render.calls += list.length - 1;
  }

  override raycast(): void {}
}

// ---------- buffers ----------

type AnyArray = Float32Array | Int8Array | Uint8Array | Uint16Array;

/** Put on the GPU, then let go of the copy in main memory. */
function once<T extends AnyArray>(array: T, size: number, normalized: boolean, done?: () => void): BufferAttribute {
  const a = new BufferAttribute(array, size, normalized);
  a.onUpload(() => {
    a.array = new (array.constructor as new (n: number) => T)(0);
    done?.();
  });
  return a;
}

export interface ChunkMeshes {
  /** In draw-group order. */
  meshes: { group: number; mesh: StreamMesh }[];
  /** Vertex and index buffers are on the GPU. */
  uploaded(): boolean;
  /** Draw the first mesh once, empty. */
  warm(on: boolean): void;
  /** Ask again which parts let the sun through. */
  shade(): void;
  bytes: number;
  triangles: number;
  dispose(): void;
}

/** Buffers of a chunk, shared by every mesh made from it. Disposing one geometry frees them for all, so go together. */
class Buffers {
  uploaded = false;
  private readonly attributes: [string, BufferAttribute][];
  private readonly index: BufferAttribute;

  constructor(c: GpuChunk) {
    this.attributes = [
      ['position', once(c.position, 3, false)],
      ['normal', once(c.normal, 4, true)],
      ['uv', once(c.uv, 2, false)],
      ['fkColor', once(c.color, 4, true)],
      ['fkAux', once(c.aux, 4, true)],
    ];
    this.index = once(c.index, 1, false, () => (this.uploaded = true));
  }

  /** The bounds are given, because the arrays they would be computed from are gone after the upload. */
  geometry(bounds: Box3): BufferGeometry {
    const geo = new BufferGeometry();
    for (const [name, a] of this.attributes) geo.setAttribute(name, a);
    geo.setIndex(this.index);
    geo.boundingBox = bounds;
    geo.boundingSphere = bounds.getBoundingSphere(new Sphere());
    return geo;
  }
}

const place = (mesh: Mesh, at: Vector3): void => {
  mesh.matrix.makeTranslation(at);
  mesh.matrixWorld.copy(mesh.matrix);
};

export interface FarChunk {
  mesh: FarMesh;
  /** For crossfades: a mesh of its own for one tile, normally not visible. In the order of the chunk's groups. */
  tiles: { group: number; range: FarRange; mesh: StreamMesh }[];
  uploaded(): boolean;
  warm(on: boolean): void;
  bytes: number;
  triangles: number;
  dispose(): void;
}

/** A chunk of a region's far file. `boxOf` gives the world bounds of a group's tile. */
export function farChunk(c: GpuChunk, origin: readonly [number, number, number], material: Material, passes: Passes, boxOf: (group: number) => Box3): FarChunk {
  const buffers = new Buffers(c);
  const at = new Vector3(...origin);
  const local = new Box3(new Vector3(...c.min), new Vector3(...c.max));
  const tiles = c.groups.map(({ group, start, count }) => {
    const box = boxOf(group);
    const geo = buffers.geometry(box.clone().translate(at.clone().negate()));
    geo.setDrawRange(start, count);
    const mesh = new StreamMesh(geo, material, box, passes);
    place(mesh, at);
    return { group, mesh, range: { box, start, count, seen: false, castFrom: 0, castBelow: 0 } satisfies FarRange };
  });
  const mesh = new FarMesh(buffers.geometry(local), material, tiles.map((t) => t.range), passes);
  place(mesh, at);
  return {
    mesh,
    tiles,
    uploaded: () => buffers.uploaded,
    warm: (on) => void (mesh.warming = on),
    bytes: c.vertexCount * 32 + c.index.length * 2,
    triangles: c.index.length / 3,
    dispose() {
      for (const m of [mesh, ...tiles.map((t) => t.mesh)]) {
        m.removeFromParent();
        m.geometry.dispose();
      }
    },
  };
}

/** What throws the shadow: everything but the parts that are `clear`, in as few ranges as possible. */
export function shadowRanges(parts: readonly GpuPart[], clear: (part: GpuPart) => boolean): { start: number; count: number }[] {
  const out: { start: number; count: number }[] = [];
  for (const p of parts) {
    if (clear(p)) continue;
    const last = out[out.length - 1];
    if (last && last.start + last.count === p.start) last.count += p.count;
    else out.push({ start: p.start, count: p.count });
  }
  return out;
}

/**
 * One mesh per draw group, all on the same buffers.
 *
 * Shadows: a shadow map needs no materials, so the first mesh draws the whole chunk there in one call. three.js reads
 * `geometry.drawRange` at the moment it draws, and has a hook right before and after. Parts that are `clear` (the glass
 * of a building whose interior is loaded) are left out; what comes after them is drawn from the second hook, while
 * everything is still bound (as in FarMesh). A chunk with such a building casts from both sides, so that no sun comes
 * through a roof. three.js sets the side again before every shadow draw, so this holds for one draw only.
 */
export function chunkMeshes(c: GpuChunk, origin: readonly [number, number, number], material: (group: number) => Material, passes: Passes, clear: (part: GpuPart) => boolean): ChunkMeshes {
  const buffers = new Buffers(c);
  const count = c.index.length;
  const at = new Vector3(...origin);
  const local = new Box3(new Vector3(...c.min), new Vector3(...c.max));
  const world = local.clone().translate(at);

  const meshes = c.groups.map(({ group, start, count: n }) => {
    const geo = buffers.geometry(local);
    geo.setDrawRange(start, n);
    const mesh = new StreamMesh(geo, material(group), world, passes);
    place(mesh, at);
    return { group, mesh, start, n };
  });
  const first = meshes[0]!;
  const { parts } = c;
  let shadow = shadowRanges(parts, clear);
  let open = parts.some(clear);
  first.mesh.onBeforeShadow = (_renderer, _object, _camera, _shadowCamera, _geometry, depthMaterial) => {
    first.mesh.geometry.setDrawRange(shadow[0]?.start ?? 0, shadow[0]?.count ?? 0);
    if (open) depthMaterial.side = DoubleSide;
  };
  first.mesh.onAfterShadow = (renderer) => {
    first.mesh.geometry.setDrawRange(first.start, first.n);
    const { info } = renderer as WebGLRenderer;
    const gl = renderer.getContext();
    for (let i = 1; i < shadow.length; i++) {
      const r = shadow[i]!;
      gl.drawElements(gl.TRIANGLES, r.count, gl.UNSIGNED_SHORT, r.start * 2);
      info.render.calls++;
      info.render.triangles += r.count / 3;
    }
  };

  return {
    meshes,
    uploaded: () => buffers.uploaded,
    warm(on) {
      first.mesh.warming = on;
      first.mesh.geometry.setDrawRange(first.start, on ? 0 : first.n);
      first.mesh.refresh();
    },
    shade() {
      shadow = shadowRanges(parts, clear);
      open = parts.some(clear);
    },
    bytes: c.vertexCount * 32 + count * 2,
    triangles: count / 3,
    dispose() {
      for (const { mesh } of meshes) {
        mesh.removeFromParent();
        mesh.geometry.dispose();
      }
    },
  };
}
