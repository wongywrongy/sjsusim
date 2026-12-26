/**
 * HAND-MADE MODELS AND ZONES: manifest entries with `model`, hero props, and whatever other tracks add with `addZone`
 * (interiors). One loader, one memory ceiling, one way of coming and going for all of them.
 *
 * Models follow the same rules as src/app/models.ts (placement, lod1 distance, what to draw when a file won't load),
 * plus what streaming adds: nearest first, unloading, one texture at a time, and a plain block in a building's place
 * until its first file is there.
 */
import { Box3, type BufferGeometry, DoubleSide, type Frustum, Group, type InterleavedBufferAttribute, type Material, type Mesh, type Object3D, type Side, type Texture, Vector3, type WebGLRenderer } from 'three';
import { addEntry, placeholderMaterial, toMesh } from '../app/buildings';
import { MeshBuilder, extrudePolygon } from '../app/extrude';
import type { Placement } from '../app/placements';
import { prepareModel } from '../light/models';
import type { Cargo } from './cargo';
import type { Compiler } from './compile';
import { type Detail, NO_DETAIL } from './detail';
import type { Fader, Lane } from './fade';
import { type Fine, type Item, type Level, makeItem } from './planner';
import { Passes, cornersOf, inFrustum, isClose, shadowWidth } from './mesh';
import { casters, glassCasts, isGlassMesh } from './shadow';
import type { StreamSettings } from './settings';
import type { Zone, ZoneFiles } from './zones';

export const MODEL_POOL = 'models';
/** For models without a light version: full detail at every distance, as the manifest contract says. */
const EVERYWHERE = 1e9;
/** Shadow views up to this many meters wide always show the full version: they are the ones around the player. */
const NARROW = 200;
/** An object casts in shadow views up to this many times its radius; beyond that its shadow is a few texels. */
const CASTS_UP_TO = 400;
/** A part that was to be drawn and hasn't been after this many frames is hidden by somebody else. */
const HIDDEN_AFTER = 10;

interface Part {
  mesh: Mesh;
  /** The material it came with; fades put another one on for a moment. */
  solid: Material | Material[];
  casts: boolean;
  /** Stops casting while the interior behind it is loaded (shadow.ts). */
  glass: boolean;
  /** `shadowSide` of its materials as they came. */
  sides: (Side | null)[];
  /** The camera may draw it. False for a light version that only throws the shadow of the full one. */
  seen: boolean;
}

export interface Loaded {
  root: Object3D;
  parts: Part[];
  /** Not the shared ones. */
  textures: Texture[];
  geometryBytes: number;
  textureBytes: number;
  triangles: number;
  /** All of it is on the GPU. */
  ready: boolean;
  /** A light version that casts for the full one in wide shadow views. */
  standsIn: boolean;
  /** Its file of sharp pictures: still to be fetched, on its way, or null when they are in (or there are none). */
  sharp: { path: string; bytes: number; state: 'idle' | 'busy'; failures: number } | null;
}

type Load = (files: ZoneFiles) => Promise<Object3D>;

export interface ObjectItem extends Item {
  /** For messages. */
  readonly label: string;
  readonly placement: Placement | null;
  readonly zone: Zone | null;
  /** File per level, for messages and the asset index. */
  readonly paths: readonly [string | null, string | null];
  readonly load: readonly [Load | null, Load | null];
  readonly holder: Group;
  readonly levels: [Loaded | null, Loaded | null];
  /** The plain block that stands in until a file has arrived. */
  block: Mesh | null;
}

const isShared = (o: { userData?: Record<string, unknown> }): boolean => o.userData?.shared === true;

/** RGBA with mipmaps, or the sum of the compressed mipmaps. */
export function textureBytes(t: Texture): number {
  const mips = (t as unknown as { mipmaps?: { data?: { byteLength?: number } }[] }).mipmaps;
  if ((t as { isCompressedTexture?: boolean }).isCompressedTexture && mips?.length) return mips.reduce((s, m) => s + (m.data?.byteLength ?? 0), 0);
  const image = t.image as { width?: number; height?: number } | null;
  return Math.round((image?.width ?? 0) * (image?.height ?? 0) * 4 * (t.generateMipmaps ? 4 / 3 : 1));
}

function geometryBytes(g: BufferGeometry, seen: Set<unknown>): number {
  let sum = 0;
  for (const a of [g.index, ...Object.values(g.attributes)]) {
    if (!a) continue;
    const data = (a as InterleavedBufferAttribute).isInterleavedBufferAttribute ? (a as InterleavedBufferAttribute).data : a;
    if (seen.has(data)) continue;
    seen.add(data);
    sum += (data.array as ArrayBufferView).byteLength;
  }
  return sum;
}

/** What a loaded object consists of and weighs. Shared geometry and textures are drawn but not counted. */
export function inspect(root: Object3D): Loaded {
  const parts: Part[] = [];
  const textures = new Set<Texture>();
  const buffers = new Set<unknown>();
  let bytes = 0;
  let triangles = 0;
  root.traverse((o) => {
    // Lines and points are drawn, and freed, like meshes.
    const mesh = o as Mesh;
    if (!mesh.isMesh && !(o as { isLine?: boolean }).isLine && !(o as { isPoints?: boolean }).isPoints) return;
    parts.push({ mesh, solid: mesh.material, casts: mesh.castShadow, glass: mesh.isMesh && isGlassMesh(mesh), sides: [mesh.material].flat().map((m) => m.shadowSide), seen: true });
    const g = mesh.geometry;
    if (!isShared(g)) bytes += geometryBytes(g, buffers);
    if (mesh.isMesh) triangles += ((g.index ? g.index.count : (g.getAttribute('position')?.count ?? 0)) / 3) * ((mesh as { count?: number }).count ?? 1);
    for (const m of [mesh.material].flat()) for (const v of Object.values(m)) if ((v as Texture | null)?.isTexture && !isShared(v as Texture)) textures.add(v as Texture);
  });
  const list = [...textures];
  for (const t of list) t.userData.bytes = textureBytes(t); // its mipmaps leave main memory after the upload
  return { root, parts, textures: list, geometryBytes: bytes, textureBytes: list.reduce((s, t) => s + textureBytes(t), 0), triangles: Math.round(triangles), ready: false, standsIn: false, sharp: null };
}

export class ObjectLayer {
  readonly group = new Group();
  readonly items: ObjectItem[] = [];
  private blockMaterial: ReturnType<typeof placeholderMaterial> | null = null;
  private readonly fader: Fader;
  private readonly renderer: WebGLRenderer;
  private readonly compiler: Compiler;

  private readonly s: Pick<StreamSettings, 'modelNear' | 'early' | 'shadowWidth'>;
  private readonly passes: Passes;
  private readonly detail: Detail;

  constructor(fader: Fader, renderer: WebGLRenderer, compiler: Compiler, settings: Pick<StreamSettings, 'modelNear' | 'early' | 'shadowWidth'>, passes = new Passes(renderer), detail = NO_DETAIL) {
    this.detail = detail;
    this.s = settings;
    this.passes = passes;
    this.fader = fader;
    this.renderer = renderer;
    this.compiler = compiler;
  }

  /** A GLB, or two. `sizeOf` = bytes a file takes on the graphics card; corrected once it is loaded. */
  addModel(p: Placement, sizeOf: (path: string) => number): ObjectItem {
    const r = Math.max(1, p.radius);
    const top = p.entry ? p.entry.height + (p.entry.roof?.ridgeHeight ?? 0) : 4;
    const holder = new Group();
    holder.name = `model:${p.id}`;
    holder.position.set(p.x, p.y, p.z);
    holder.rotation.set(0, p.rotationY, 0);
    holder.scale.setScalar(p.scale);
    this.group.add(holder);
    const guess = (path: string | null): number => (path ? sizeOf(path) : 0);
    // A model a student walks around in counts for more than a bench: meters of shape that a plain block lacks.
    const shape = Math.max(0.6, Math.min(6, r / 6));
    const glb = (path: string | null): Load | null =>
      path === null
        ? null
        : async (files) => {
            const root = await files.glb(path);
            root.traverse((o) => {
              const mesh = o as Mesh;
              if (!mesh.isMesh) return;
              mesh.receiveShadow = mesh.castShadow = true;
            });
            prepareModel(root, p.id);
            return root;
          };
    const item: ObjectItem = Object.assign(
      makeItem({
        id: p.id,
        pool: MODEL_POOL,
        box: [p.x - r, p.y, p.z - r, p.x + r, p.y + top, p.z + r],
        near: p.lod1Path ? Math.max(p.lod1Distance * this.s.modelNear[0], this.s.modelNear[1]) : EVERYWHERE,
        early: this.s.early[1],
        mid: EVERYWHERE,
        size: [guess(p.path), guess(p.lod1Path)],
        gain: p.lod1Path ? [0.4, shape] : [shape, shape],
        state: p.lod1Path ? ['idle', 'idle'] : ['idle', 'absent'],
      }),
      { label: p.label, placement: p, zone: null, paths: [p.path, p.lod1Path] as const, load: [glb(p.path), glb(p.lod1Path)] as const, holder, levels: [null, null] as ObjectItem['levels'], block: null },
    );
    if (p.entry) this.addBlock(item);
    this.items.push(item);
    return item;
  }

  addZone(zone: Zone): ObjectItem {
    const holder = new Group();
    holder.name = `zone:${zone.id}`;
    this.group.add(holder);
    const item: ObjectItem = Object.assign(
      makeItem({
        id: zone.id,
        pool: MODEL_POOL,
        box: zone.box,
        reach: zone.distance ? (x, y, z) => zone.distance!(x, y, z) : undefined,
        keep: zone.keep ?? zone.within * 1.2 + 15,
        near: -1,
        mid: zone.within,
        size: [0, zone.bytes],
        gain: [0, zone.gain ?? 4],
        state: ['absent', 'idle'],
      }),
      { label: `zone "${zone.id}"`, placement: null, zone, paths: [null, null] as const, load: [null, (files: ZoneFiles) => zone.load(files)] as const, holder, levels: [null, null] as ObjectItem['levels'], block: null },
    );
    this.items.push(item);
    return item;
  }

  remove(item: ObjectItem): void {
    for (const l of [0, 1] as const) this.drop(item, l);
    item.holder.removeFromParent();
    const at = this.items.indexOf(item);
    if (at >= 0) this.items.splice(at, 1);
  }

  private addBlock(item: ObjectItem): void {
    const p = item.placement;
    if (!p) return;
    const b = new MeshBuilder();
    if (p.entry) addEntry(b, p.entry);
    else if (p.outline) extrudePolygon(b, { outer: p.outline }, p.y - 0.5, p.y + 0.8, [0.35, 0.34, 0.32], [0.4, 0.39, 0.37]);
    if (b.triangleCount === 0) return;
    this.blockMaterial ??= placeholderMaterial();
    item.block = toMesh(b, this.blockMaterial);
    item.block.name = `block:${item.id}`;
    this.group.add(item.block);
  }

  /** A file would not load twice in a row. Returns what is shown instead, for the console. */
  gaveUp(item: ObjectItem, level: Fine): string {
    if (item.zone) return 'It stays empty.';
    const other: Fine = level === 0 ? 1 : 0;
    if (item.state[other] !== 'absent' && item.failures[other] < 2) {
      if (level === 1) item.near = EVERYWHERE; // no light version after all: the full model at every distance
      return level === 1 ? 'Using the full model at every distance.' : 'Using lod1 at every distance.';
    }
    if (item.block) return 'Drawing a plain block instead.';
    this.addBlock(item);
    return item.block ? 'Drawing a plain block on its outline instead.' : 'Left out.';
  }

  /** Weigh what has been loaded and compile its programs. Nothing is on the GPU or on screen yet. */
  async prepare(item: ObjectItem, level: Fine, root: Object3D): Promise<Loaded> {
    root.updateMatrixWorld(true);
    if (!item.zone) this.detail.model(root); // first: it adds to what is weighed and uploaded
    const made = inspect(root);
    if (made.triangles === 0 && !item.zone) throw new Error('the file has no triangles');
    // What it will be drawn with, then the fade versions. A second lane would use the same programs.
    const lane = this.fader.lanes[0]!;
    try {
      await this.compiler.ahead(root);
      this.dress(made.parts, lane, 'in');
      await this.compiler.ahead(root);
    } catch (e) {
      console.warn(`[stream] ${item.label}: could not compile ahead of time:`, e);
    }
    for (const p of made.parts) p.mesh.material = p.solid;
    item.size[level] = made.geometryBytes + made.textureBytes;
    return made;
  }

  cargo(item: ObjectItem, level: Fine, made: Loaded): Cargo {
    const textures = [...made.textures];
    const parts = made.parts.map(({ mesh }) => ({ mesh, culled: mesh.frustumCulled, before: mesh.onBeforeRender, after: mesh.onAfterRender, bytes: geometryBytes(mesh.geometry, new Set()), handed: false, frames: 0, drawn: false, ready: false }));
    const left = [...parts];
    item.levels[level] = made;
    if (!item.zone) this.choosePasses(item, level, made);
    for (const p of made.parts) p.seen = false;
    for (const p of parts) {
      p.mesh.visible = false;
      p.mesh.castShadow = false;
    }
    item.holder.add(made.root);
    made.root.updateMatrixWorld(true);
    let closed = false;
    return {
      nextBytes: () => (textures[0] ? Math.max(1, textureBytes(textures[0])) : left[0] ? Math.max(1, left[0].bytes) : 0),
      next: () => {
        const t = textures.shift();
        if (t) {
          this.renderer.initTexture(t);
          return;
        }
        const p = left.shift();
        if (!p) return;
        // Draw it once with no triangles: that uploads its buffers. The range is empty during the draw only, because
        // interiors cut doorways into these shapes and leave one alone whose range is not its own.
        const { geometry } = p.mesh;
        let range = { ...geometry.drawRange };
        p.handed = true;
        p.mesh.frustumCulled = false;
        p.mesh.visible = true;
        p.mesh.onBeforeRender = () => {
          range = { ...geometry.drawRange };
          geometry.setDrawRange(0, 0);
        };
        p.mesh.onAfterRender = () => {
          geometry.setDrawRange(range.start, range.count);
          p.drawn = true;
        };
      },
      done: () => {
        for (const p of parts) {
          if (!p.handed || p.ready) continue;
          // Interiors hide the doors of the outside model, and what is hidden is never drawn. Waiting for it would keep
          // the whole building simple for as long as the player is near; it uploads whenever it is drawn after all.
          if (!p.drawn && ++p.frames <= HIDDEN_AFTER) continue;
          p.ready = true;
          p.mesh.frustumCulled = p.culled;
          p.mesh.visible = false;
          p.mesh.onBeforeRender = p.before;
          p.mesh.onAfterRender = p.after;
        }
        if (textures.length > 0 || left.length > 0 || parts.some((p) => !p.ready)) return false;
        if (!closed) {
          closed = true;
          // The decoded pictures are on the GPU now; a 2048 px one also holds 16 MB of main memory until it is closed.
          for (const t of made.textures) {
            (t.image as Partial<ImageBitmap> | null)?.close?.();
            if ((t as { isCompressedTexture?: boolean }).isCompressedTexture) t.mipmaps = [];
          }
          made.ready = true;
          if (level === 1 && !item.fading) this.standIn(item);
        }
        return true;
      },
      discard: () => this.drop(item, level),
    };
  }

  /** Free a level: every geometry, material and texture that is not marked as shared. */
  drop(item: ObjectItem, level: Fine): void {
    const made = item.levels[level];
    if (!made) return;
    casters.version++;
    item.zone?.onFree?.();
    item.levels[level] = null;
    made.root.removeFromParent();
    for (const { mesh, solid } of made.parts) {
      if (!isShared(mesh.geometry)) mesh.geometry.dispose();
      for (const m of [solid].flat()) {
        this.fader.forget(m);
        if (!isShared(m)) m.dispose();
      }
      (mesh as { dispose?: () => void }).dispose?.(); // instanced and skinned meshes hold buffers of their own
    }
    for (const t of made.textures) t.dispose();
  }

  private parts(item: ObjectItem, level: Level): Part[] {
    if (level === 2) return item.block ? [{ mesh: item.block, solid: item.block.material, casts: true, glass: false, sides: [null], seen: true }] : [];
    return item.levels[level]?.parts ?? [];
  }

  /** Zones decide for themselves what casts. The plain block's material is shared, and nobody looks out of it. */
  private cast(item: ObjectItem, p: Part): void {
    casters.version++;
    const open = !item.zone && !glassCasts(item.id);
    p.mesh.castShadow = p.casts && !(open && p.glass);
    if (!item.zone && p.mesh !== item.block) [p.solid].flat().forEach((m, i) => (m.shadowSide = open ? DoubleSide : p.sides[i]!));
  }

  /**
   * Which pass draws which part. The widest sun-shadow view spans all of campus with texels the size of a window, so
   * there the light version casts for the full one, as with tiles (`shadowWidth`), and things of a few texels nothing.
   */
  private choosePasses(item: ObjectItem, level: Fine, made: Loaded): void {
    const radius = item.placement?.radius ?? Infinity;
    // A statue's details are lost in the shadow of the middle distance already.
    const wide = Math.min(Math.max(this.s.shadowWidth[0], NARROW), Math.max(40, radius * 8));
    const [x0, y0, z0, x1, y1, z1] = item.box;
    const turf = new Box3(new Vector3(x0, y0, z0), new Vector3(x1, y1, z1));
    const widest = radius * CASTS_UP_TO;
    for (const p of made.parts) {
      const { mesh } = p;
      if (!mesh.isMesh) continue;
      // Its own box, turned with it: the sphere three.js uses is far too big for a wall or a roof.
      const boxed = !(mesh as { isInstancedMesh?: boolean }).isInstancedMesh && !(mesh as { isSkinnedMesh?: boolean }).isSkinnedMesh && mesh.geometry.morphAttributes.position === undefined;
      let corners: Float32Array | null = null;
      let [atX, atZ, turn] = [0, 0, 0];
      const inside = (frustum: Frustum): boolean => {
        if (!boxed || !mesh.frustumCulled) return frustum.intersectsObject(mesh);
        const e = mesh.matrixWorld.elements;
        if (!corners || e[12] !== atX || e[14] !== atZ || e[0] !== turn) {
          [atX, atZ, turn] = [e[12]!, e[14]!, e[0]!];
          if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
          corners = cornersOf(mesh.geometry.boundingBox!, mesh.matrixWorld);
        }
        return inFrustum(frustum, corners);
      };
      mesh.intersectsFrustum = (frustum: Frustum) => {
        if (this.passes.isCamera(frustum)) return p.seen && inside(frustum);
        const width = shadowWidth(frustum);
        if (width > widest) return false;
        // The light version casts in wide views, and in every view for a building that is not close.
        const light = width >= wide || !isClose(turf);
        if (level === 0 ? light && item.levels[1]?.standsIn : made.standsIn && !light) return false;
        return inside(frustum);
      };
    }
  }

  /** The full version is on screen and the light one in memory: let that cast in the wide views. */
  private standIn(item: ObjectItem): void {
    const light = item.levels[1];
    if (item.zone || item.shown !== 0 || !light?.ready || !light.parts.every((p) => p.mesh.isMesh)) return;
    light.standsIn = true;
    for (const p of light.parts) {
      p.mesh.material = p.solid;
      p.seen = false;
      p.mesh.visible = true;
      this.cast(item, p);
    }
  }

  /** The glass of this building has started or stopped casting. During a fade the end of it sees to that. */
  shade(buildingId: string): void {
    const item = this.items.find((i) => i.id === buildingId && !i.zone);
    if (item && !item.fading) for (const p of this.parts(item, item.shown)) this.cast(item, p);
  }

  private dress(list: Part[], lane: Lane, side: 'in' | 'out'): void {
    for (const p of list) p.mesh.material = Array.isArray(p.solid) ? p.solid.map((m) => lane.material(m, side)) : lane.material(p.solid, side);
  }

  /** Change the level on screen, with a crossfade unless `cut`. False: no fade lane is free, ask again next frame. */
  show(item: ObjectItem, level: Level, cut: boolean): boolean {
    if (item.shown === level || item.fading) return true;
    const old = this.parts(item, item.shown);
    const next = this.parts(item, level);
    const tell = (): void => {
      const made = level === 2 ? null : item.levels[level];
      if (made) item.zone?.onShow?.(made.root);
    };
    const settle = (): void => {
      item.fading = false;
      for (const p of old) {
        p.mesh.material = p.solid;
        p.seen = p.mesh.visible = false; // whoever makes it visible again: not to the camera
        p.mesh.castShadow = false;
      }
      for (const p of next) {
        p.mesh.material = p.solid;
        p.seen = p.mesh.visible = true;
        this.cast(item, p);
      }
      const light = item.levels[1];
      if (light) light.standsIn = false;
      this.standIn(item);
    };
    if (cut) {
      item.shown = level;
      settle();
      tell();
      return true;
    }
    return this.fader.start({
      begin: (lane) => {
        item.shown = level;
        item.fading = true;
        this.dress(old, lane, 'out');
        this.dress(next, lane, 'in');
        for (const p of next) p.seen = p.mesh.visible = true;
        tell();
      },
      end: settle,
    });
  }

  dispose(): void {
    this.group.removeFromParent();
    for (const it of this.items) {
      for (const l of [0, 1] as const) this.drop(it, l);
      it.block?.geometry.dispose();
    }
    if (this.blockMaterial) this.fader.forget(this.blockMaterial);
    this.blockMaterial?.dispose();
    this.items.length = 0;
  }
}
