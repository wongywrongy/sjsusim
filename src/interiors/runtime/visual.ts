/**
 * What you see of one building's inside: its zones, its furniture, its door leaves, its light. Everything that can be
 * walked on or bumped into is Space and does not need this file.
 */
import { BatchedMesh, BufferAttribute, BufferGeometry, Color, Group, Matrix4, Mesh, MeshBasicMaterial, type Object3D, Quaternion, Vector3, Vector4 } from 'three';
import type { AppContext } from '../../app/context';
import type { LightField } from '../light/field';
import type { Space } from '../space';
import type { DoorData, ZoneData } from '../types';
import { type KitLooks, useKit } from './kit';
import { type Baked, loadBaked, putProbes } from './baked';
import { HIDE, type InteriorLook, type InteriorUniforms, applyField, interiorMaterial, interiorUniforms, setHour } from './material';
import { DoorPanes } from './panes';
import { shell } from './shell';
import { touchMap } from './touch';

export interface VisualStats {
  zones: number;
  shown: string[];
  triangles: number;
  furniture: number;
  textureMB: number;
  geometryMB: number;
  lightMs: number;
  missingItems: string[];
}

interface Zone {
  data: ZoneData;
  root: Object3D | null;
  loading: Promise<void> | null;
  triangles: number;
  bytes: number;
}

/** One piece of furniture or one door leaf in the batches. */
interface Piece {
  item: string;
  zone: number;
  solid: number;
  glass: number;
  near: number;
  at: Vector3;
  lod: boolean;
  /** Metres from which it is gone, 0: never. */
  hide: number;
  /** Its zone is on screen; it is close enough. */
  on: boolean;
  close: boolean;
  /** The glass of an outer door, which DoorPanes draws when it can. */
  pane?: boolean;
}

interface Leaf {
  door: DoorData;
  piece: Piece;
  /** Its place in DoorPanes, or -1. */
  pane: number;
  /** Where it stands when shut, and how it moves. */
  p: Vector3;
  yaw: number;
  slide: number;
  swing: number;
}

const UP = new Vector3(0, 1, 0);
const DUSK = new Color();

export class InteriorVisual {
  readonly group = new Group();
  readonly uniforms: InteriorUniforms;
  readonly stats: VisualStats = { zones: 0, shown: [], triangles: 0, furniture: 0, textureMB: 0, geometryMB: 0, lightMs: 0, missingItems: [] };
  private readonly zones: Zone[];
  private readonly names: string[];
  private readonly pieces: Piece[] = [];
  private readonly leaves: Leaf[] = [];
  private readonly lods = new Map<string, { solid: [number, number]; glass: [number, number]; far: number }>();
  /** Walls, floors and ceilings of every loaded zone, seen or not: they keep the sun out of the rooms behind them. */
  private readonly shells: Float32Array[] = [];
  private readonly shade = new Mesh(new BufferGeometry(), new MeshBasicMaterial({ colorWrite: false, depthWrite: false }));
  private solid: BatchedMesh | null = null;
  private glass: BatchedMesh | null = null;
  private panes: DoorPanes | null = null;
  private cursor = 0;
  private hours = Number.NaN;
  /** 1 while the camera stands outdoors, 0 indoors; takes a second to change. -1: not known yet. */
  private outdoors = -1;
  private clock = 0;
  /** Zone the camera was in when the visible ones were last picked, '' outdoors, null: pick again. */
  private seen: string | null = null;
  private gone = false;
  private baked: Baked | null = null;
  /** The building has a kit with pictures of its own: small things fade out, and nothing is drawn while no opening faces the camera. */
  private readonly own: boolean;

  private constructor(
    private readonly app: AppContext,
    readonly space: Space,
    private readonly kit: KitLooks,
    private readonly look: InteriorLook,
  ) {
    this.own = kit.kit.pictures !== undefined;
    if (this.own) this.look = { ...look, own: true };
    const table = kit.kit.surfaces;
    if (!table) throw new Error('kit.json has no surfaces: run blender/interiors/kit/furniture.py');
    this.uniforms = interiorUniforms(table, kit.pictures);
    this.names = space.data.zones.map((z) => z.id);
    this.zones = space.data.zones.map((data) => ({ data, root: null, loading: null, triangles: 0, bytes: 0 }));
    const f = space.frame;
    this.group.name = `interior:${space.id}`;
    this.group.position.set(f.x, 0, f.z);
    this.group.rotation.y = f.yaw(0);
    this.shade.name = 'interior sun blocker';
    this.shade.castShadow = true;
    this.shade.visible = false;
    this.group.add(this.shade);
    this.group.updateMatrixWorld(true);
    this.group.matrixAutoUpdate = false;
    this.uniforms.iGrid.value.copy(this.group.matrixWorld).invert();
    const empty = this.uniforms.iTouch.value;
    this.uniforms.iTouch.value = touchMap(space, this.uniforms.iLevels.value, this.uniforms.iTouchA.value);
    empty.dispose();
    this.stats.textureMB = kit.textureBytes / 1e6;
  }

  /** Loads what is behind the doors first; resolves when that is on the graphics card. The rest follows by itself. */
  static async load(app: AppContext, space: Space, look: InteriorLook): Promise<InteriorVisual> {
    if (!space.kit) throw new Error('interiors/kit.json is missing');
    const looks = await useKit(app, space.kit);
    const v = new InteriorVisual(app, space, looks, look);
    const ahead = space.data.light;
    const baked = ahead ? loadBaked(app, ahead).then((b) => {
      if (v.gone) b.dispose();
      else {
        v.baked = b;
        v.stats.textureMB += b.bytes / 1e6;
      }
      return b;
    }) : null;
    const light = Promise.all([computeLight(space), baked]).then(([f, b]) => {
      if (v.gone) return;
      if (ahead && b?.probes) {
        const bad = putProbes(f, ahead, b.probes);
        if (bad.length) console.warn(`[interiors] ${space.id}: baked light does not fit ${bad.join(', ')}: bake again`);
      }
      applyField(v.uniforms, f, v.names);
      v.stats.lightMs = f.ms;
      v.stats.textureMB += (f.lamps.byteLength + f.day.byteLength) / 1e6;
    });
    v.furnish();
    if (baked) await baked;
    const first = v.zones.filter((z) => z.data.first);
    const rest = v.zones.filter((z) => !z.data.first);
    await Promise.all([light, ...first.map((z) => v.loadZone(z))]);
    void app.track(rest.reduce((p, z) => p.then(() => v.loadZone(z)), Promise.resolve())).catch((e: unknown) => console.error('[interiors]', e));
    return v;
  }

  private async loadZone(z: Zone): Promise<void> {
    if (z.root || this.gone) return;
    const { parseGLB } = await import('../../app/gltf');
    const bytes = await this.app.assets.buffer(z.data.path);
    if (this.gone) return;
    const root = await parseGLB(bytes, this.app.renderer, '');
    if (this.gone) return;
    const index = this.names.indexOf(z.data.id);
    const maps = this.baked?.maps.get(z.data.id);
    const materials = { solid: interiorMaterial(this.uniforms, index, false, this.look, { maps }), glass: interiorMaterial(this.uniforms, index, true, this.look) };
    root.traverse((o) => {
      const mesh = o as Mesh;
      if (!mesh.isMesh) return;
      const part = (mesh.material as { name?: string }).name === 'glass' ? 'glass' : 'solid';
      const g = mesh.geometry;
      g.setAttribute('iTint', g.getAttribute('color'));
      g.setAttribute('iUv', g.getAttribute('uv'));
      // The second UV set is for a light map. Most zones have none yet.
      if (maps && part === 'solid') g.setAttribute('iUv1', g.getAttribute('uv1'));
      for (const a of ['color', 'uv', 'uv1']) g.deleteAttribute(a);
      mesh.material = materials[part];
      mesh.receiveShadow = true;
      mesh.renderOrder = part === 'glass' ? 2 : 0;
      z.triangles += (g.index?.count ?? 0) / 3;
      for (const a of Object.values(g.attributes)) z.bytes += (a as unknown as { array?: ArrayLike<number> & { byteLength: number }; count: number; itemSize: number }).count * 8;
      z.bytes += g.index?.array.byteLength ?? 0;
    });
    root.visible = false;
    root.name = `interior zone ${z.data.id}`;
    root.updateMatrixWorld(true);
    this.block(root);
    z.root = root;
    this.group.add(root);
    root.updateMatrixWorld(true);
    this.stats.zones++;
    this.stats.triangles += z.triangles;
    this.stats.geometryMB += z.bytes / 1e6;
    this.seen = null; // '' is what it is outdoors: the new zone would stay hidden from there
  }

  private block(root: Object3D): void {
    this.shells.push(shell(root));
    const all = new Float32Array(this.shells.reduce((n, s) => n + s.length, 0));
    let at = 0;
    for (const s of this.shells) {
      all.set(s, at);
      at += s.length;
    }
    this.shade.geometry.dispose();
    this.shade.geometry = new BufferGeometry().setAttribute('position', new BufferAttribute(all, 3));
    this.shade.visible = at > 0;
  }

  // ---------- furniture and door leaves: two batches ----------

  private furnish(): void {
    const { data } = this.space;
    const wanted = new Map<string, number>();
    for (const [item, rows] of Object.entries(data.props)) wanted.set(item, rows.length);
    for (const d of data.doors) if (d.leaf) wanted.set(d.leaf, (wanted.get(d.leaf) ?? 0) + 4);
    let count = 0;
    const size = { solid: [0, 0] as [number, number], glass: [0, 0] as [number, number] };
    for (const [item, n] of wanted) {
      if (!this.kit.items.has(item)) {
        this.stats.missingItems.push(item);
        continue;
      }
      count += n;
      for (const name of [item, `${item}_lod1`]) {
        const look = this.kit.items.get(name);
        for (const part of ['solid', 'glass'] as const) {
          const g = look?.[part];
          if (!g) continue;
          size[part][0] += g.getAttribute('position').count;
          size[part][1] += g.index!.count;
        }
      }
    }
    if (this.stats.missingItems.length) console.warn(`[interiors] ${this.space.id}: not in the furniture kit yet: ${this.stats.missingItems.join(', ')}`);
    if (!count) return;
    for (const part of ['solid', 'glass'] as const) {
      if (!size[part][0]) continue;
      const b = new BatchedMesh(count, size[part][0], size[part][1], interiorMaterial(this.uniforms, 0, part === 'glass', this.look, { fade: true }));
      b.name = `interior furniture ${part}`;
      b.frustumCulled = false;
      b.receiveShadow = true;
      b.sortObjects = part === 'glass';
      b.renderOrder = part === 'glass' ? 1 : 0;
      this[part] = b;
      this.group.add(b);
      this.stats.geometryMB += (size[part][0] * 24 + size[part][1] * 4) / 1e6;
    }
    for (const item of wanted.keys()) {
      const full = this.kit.items.get(item);
      if (!full) continue;
      const simple = this.kit.items.get(`${item}_lod1`);
      const id = (part: 'solid' | 'glass'): [number, number] => {
        const a = full[part] ? this[part]!.addGeometry(full[part]) : -1;
        const b = simple?.[part] ? this[part]!.addGeometry(simple[part]) : a;
        return [a, b];
      };
      this.lods.set(item, { solid: id('solid'), glass: id('glass'), far: simple ? (this.kit.kit.items[item]?.lod ?? 14) : Infinity });
    }
    for (const [item, rows] of Object.entries(data.props)) {
      const tints = this.kit.kit.items[item]?.tints;
      for (const [u, v, h, yaw, tint] of rows) {
        const zone = this.zoneOf(u, v, h);
        this.add(item, u, v, h, yaw, zone, tints?.[tint ?? 0]);
      }
    }
    if (this.own) this.panes = new DoorPanes(`model:${this.space.id}`);
    for (const d of data.doors) if (d.leaf) this.hang(d);
    if (this.panes) {
      const at = this.leaves.filter((l) => l.pane >= 0).map((l) => this.leafAt(l, 0).clone());
      this.panes.build((i) => at[i]!);
      this.group.add(this.panes.mesh);
      this.panes.mesh.updateMatrixWorld(true);
    }
    this.stats.furniture = this.pieces.length;
  }

  private zoneOf(u: number, v: number, h: number): number {
    const [x, z] = this.space.frame.point(u, v);
    const room = this.space.roomAt(x, h + 0.3, z) ?? this.space.roomAt(x, h - 0.6, z) ?? this.space.roomAt(x, h + 1.2, z);
    return Math.max(0, this.names.indexOf(room?.zone ?? ''));
  }

  private add(item: string, u: number, v: number, h: number, yaw: number, zone: number, tint?: string): Piece | null {
    const g = this.lods.get(item);
    if (!g) return null;
    const c = new Color(tint ?? '#ffffff');
    const hide = this.own ? (this.kit.kit.items[item]?.hide ?? 0) : 0;
    const colour = new Vector4(c.r, c.g, c.b, zone + HIDE * hide);
    const piece: Piece = { item, zone, solid: -1, glass: -1, near: 0, at: new Vector3(u, h, -v), lod: g.far < Infinity || hide > 0, hide, on: true, close: true };
    for (const part of ['solid', 'glass'] as const) {
      if (g[part][0] < 0) continue;
      const id = this[part]!.addInstance(g[part][0]);
      this[part]!.setColorAt(id, colour);
      piece[part] = id;
    }
    this.place(piece, piece.at, (yaw * Math.PI) / 180);
    this.pieces.push(piece);
    return piece;
  }

  private place(p: Piece, at: Vector3, yaw: number): void {
    M.compose(at, Q.setFromAxisAngle(UP, yaw), ONE);
    if (p.solid >= 0) this.solid!.setMatrixAt(p.solid, M);
    if (p.glass >= 0) this.glass!.setMatrixAt(p.glass, M);
  }

  /** A door with a leaf item: one leaf up to 1.3 m, else two. The item is modelled 1 m wide and stretched to fit. */
  private hang(d: DoorData): void {
    // Wide openings have two pairs side by side, like the doors to the terrace.
    if (Math.hypot(d.b[0] - d.a[0], d.b[1] - d.a[1]) > 3.4) {
      const m: [number, number] = [(d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2];
      this.hang({ ...d, b: m });
      this.hang({ ...d, a: m });
      return;
    }
    const how = this.kit.kit.items[d.leaf!]?.opens ?? { swing: 88 };
    const L = Math.hypot(d.b[0] - d.a[0], d.b[1] - d.a[1]);
    const k = L > 1.3 ? 2 : 1;
    const zone = Math.max(0, this.names.indexOf(d.zone ?? '') >= 0 ? this.names.indexOf(d.zone!) : this.zoneOf((d.a[0] + d.b[0]) / 2 - d.out[0], (d.a[1] + d.b[1]) / 2 - d.out[1], d.h));
    for (let i = 0; i < k; i++) {
      const from = i === 0 ? d.a : d.b;
      const to = i === 0 ? d.b : d.a;
      const yaw = Math.atan2(to[1] - from[1], to[0] - from[0]);
      const piece = this.add(d.leaf!, from[0], from[1], d.h, (yaw * 180) / Math.PI, zone);
      if (!piece) return;
      const cross = (to[0] - from[0]) * d.out[1] - (to[1] - from[1]) * d.out[0];
      const leaf: Leaf = { door: d, piece, pane: -1, p: piece.at.clone(), yaw, slide: how.slide ? (L / k) * 0.94 : 0, swing: how.swing ? ((how.swing * Math.PI) / 180) * Math.sign(cross) : 0 };
      this.leaves.push(leaf);
      this.leafAt(leaf, 0);
      if (piece.solid >= 0) this.solid!.setMatrixAt(piece.solid, M);
      if (piece.glass >= 0) this.glass!.setMatrixAt(piece.glass, M);
      const pane = this.kit.items.get(d.leaf!)?.glass;
      if (this.panes && pane && d.outside) {
        pane.computeBoundingBox();
        piece.pane = true;
        leaf.pane = this.panes.add(pane.boundingBox!.clone(), M, new Vector3(d.out[0], 0, -d.out[1]));
      }
    }
  }

  /** Where a leaf is, 0 shut to 1 open. */
  private leafAt(l: Leaf, t: number): Matrix4 {
    const L = Math.hypot(l.door.b[0] - l.door.a[0], l.door.b[1] - l.door.a[1]);
    const k = L > 1.3 ? 2 : 1;
    const at = l.p.clone();
    at.x -= Math.cos(l.yaw) * l.slide * t;
    at.z += Math.sin(l.yaw) * l.slide * t;
    return M.compose(at, Q.setFromAxisAngle(UP, l.yaw + l.swing * t), S.set(L / k, l.door.height / 2.1, 1));
  }

  /** Move the leaves of a door: 0 shut, 1 open. */
  setDoor(id: string, open: number): void {
    const t = open * open * (3 - 2 * open);
    for (const l of this.leaves) {
      if (l.door.id !== id) continue; // half of a wide opening keeps the id of the whole
      this.leafAt(l, t);
      if (l.piece.solid >= 0) this.solid!.setMatrixAt(l.piece.solid, M);
      if (l.piece.glass >= 0) this.glass!.setMatrixAt(l.piece.glass, M);
      if (l.pane >= 0) this.panes!.set(l.pane, M);
    }
  }

  // ---------- every frame ----------

  update(): void {
    const { app, space } = this;
    const c = app.camera.position;
    const room = space.roomAt(c.x, c.y, c.z) ?? space.roomAt(c.x, c.y - 1.5, c.z);
    const now = performance.now();
    const goal = room || space.holds(c.x, c.y - 1.6, c.z) ? 0 : 1;
    const step = Math.min(0.1, (now - this.clock) / 1000);
    const out = this.outdoors < 0 ? goal : this.outdoors + Math.max(-step, Math.min(step, goal - this.outdoors));
    this.clock = now;
    if (app.time.hours !== this.hours || out !== this.outdoors) {
      this.hours = app.time.hours;
      this.outdoors = out;
      const low = Math.max(0, Math.min(1, app.time.sunDir.y / 0.2));
      DUSK.setRGB(1.12, 0.86, 0.72).lerp(WHITE, low);
      setHour(this.uniforms, app.time.sunDir.y, app.time.night, DUSK);
      // From outside by day the eye is set for the sun: a room behind glass is a little darker than the shaded wall beside it.
      const sun = low * (1 - app.time.night) * out * out * (3 - 2 * out);
      const dim = 1 - (1 - (this.own ? SEEN_BY_DAY_CLEAR : SEEN_BY_DAY)) * sun;
      this.uniforms.iLampC.value.multiplyScalar(dim);
      this.uniforms.iDayC.value.multiplyScalar(dim);
      this.uniforms.iGlow.value.x *= 1 - 0.5 * sun; // lamps still show that they are on
    }
    // which zones can be seen from where the camera is
    const zone = room ? space.data.zones.find((z) => z.id === room.zone) : null;
    const key = zone ? zone.id : '';
    if (key !== this.seen) this.show(zone ?? null, key);
    if (this.own) this.group.visible = goal === 0 || this.facing(c);
    if (this.panes) {
      const was = this.panes.mesh.visible;
      if (this.panes.look(app.scene) !== was) for (const l of this.leaves) this.showPiece(l.piece);
    }
    this.pickDetail(c);
  }

  private show(from: ZoneData | null, key: string): void {
    const list = new Set<string>();
    if (from) for (const id of from.sees) list.add(id);
    else for (const z of this.space.data.zones) if (z.first) for (const id of z.sees) list.add(id);
    this.seen = key;
    this.stats.shown = [];
    for (const z of this.zones) {
      const on = list.has(z.data.id);
      if (z.root) z.root.visible = on;
      if (on) this.stats.shown.push(z.data.id);
    }
    for (const p of this.pieces) {
      p.on = this.zones[p.zone]!.root !== null && list.has(this.names[p.zone]!); // no floor yet, no furniture
      this.showPiece(p);
    }
  }

  private showPiece(p: Piece): void {
    if (p.solid >= 0) this.solid!.setVisibleAt(p.solid, p.on && p.close);
    if (p.glass >= 0) this.glass!.setVisibleAt(p.glass, p.on && p.close && !(p.pane && this.panes?.mesh.visible));
  }

  /** Can anything inside be seen from this place outdoors? Only through a door or a window that faces it and is not too far off. */
  private facing(c: Vector3): boolean {
    A.copy(c).applyMatrix4(this.uniforms.iGrid.value);
    const [u, v, h] = [A.x, -A.z, A.y];
    const { doors, windows } = this.space.data;
    for (const d of doors) {
      if (!d.outside || d.kind === 'shut') continue;
      const [x, y] = [u - (d.a[0] + d.b[0]) / 2, v - (d.a[1] + d.b[1]) / 2];
      if (x * d.out[0] + y * d.out[1] > -0.5 && Math.hypot(x, y) < SEEN_FROM) return true;
    }
    for (const w of windows) {
      const [x, y, z] = [u - w.p[0], v - w.p[1], h - w.p[2]];
      if (x * w.n[0] + y * w.n[1] + z * w.n[2] < 0.5 && Math.hypot(x, y, z) < SEEN_FROM) return true;
    }
    return false;
  }

  /** Far furniture gets its simple mesh. A tenth of the pieces per frame. */
  private pickDetail(camera: Vector3): void {
    const n = this.pieces.length;
    if (!n) return;
    A.copy(camera).applyMatrix4(this.uniforms.iGrid.value);
    for (let i = Math.ceil(n / 10); i > 0; i--) {
      const p = this.pieces[(this.cursor = (this.cursor + 1) % n)]!;
      if (!p.lod) continue;
      const g = this.lods.get(p.item)!;
      const d = A.distanceTo(p.at);
      if (p.hide) {
        const close = d < p.hide + 1.5; // the shader has faded it out by then
        if (close !== p.close) {
          p.close = close;
          this.showPiece(p);
        }
      }
      const want = p.near ? (d > g.far * 0.92 ? 1 : 0) : d > g.far ? 1 : 0;
      if (want === p.near) continue;
      p.near = want;
      if (p.solid >= 0 && g.solid[want]! >= 0) this.solid!.setGeometryIdAt(p.solid, g.solid[want]!);
      if (p.glass >= 0 && g.glass[want]! >= 0) this.glass!.setGeometryIdAt(p.glass, g.glass[want]!);
    }
  }

  dispose(): void {
    if (this.gone) return;
    this.gone = true;
    this.panes?.dispose();
    this.group.removeFromParent();
    this.group.traverse((o) => {
      const mesh = o as Mesh;
      if (!mesh.isMesh) return;
      (mesh.material as { dispose(): void }).dispose();
      if ((mesh as unknown as BatchedMesh).isBatchedMesh) (mesh as unknown as BatchedMesh).dispose();
      else mesh.geometry.dispose();
    });
    const u = this.uniforms;
    for (const t of [u.iSurf, u.iLampT, u.iDayT, u.iTouch]) t.value.dispose();
    this.baked?.dispose();
    this.kit.release();
  }
}

const M = new Matrix4();
const Q = new Quaternion();
const S = new Vector3(1, 1, 1);
const ONE = new Vector3(1, 1, 1);
const A = new Vector3();
const WHITE = new Color(1, 1, 1);
/** Metres from which nobody outdoors makes out what is behind the glass. */
const SEEN_FROM = 110;
/** Brightness of the rooms for somebody who stands outdoors in full daylight, against what it is indoors. */
const SEEN_BY_DAY = 0.28;
/** The same behind clear shop glass (Student Union with ?corner=1), where the lit room is meant to be seen at noon. */
const SEEN_BY_DAY_CLEAR = 0.85;

/** In a worker, or here when there is none. */
function computeLight(space: Space): Promise<LightField & { ms: number }> {
  const t0 = performance.now();
  return new Promise((resolve, reject) => {
    const w = new Worker(new URL('../light/worker.ts', import.meta.url), { type: 'module' });
    w.onmessage = (e: MessageEvent<LightField>) => {
      w.terminate();
      resolve({ ...e.data, ms: Math.round(performance.now() - t0) });
    };
    w.onerror = (e) => {
      w.terminate();
      reject(new Error(`light worker: ${e.message}`));
    };
    w.postMessage({ data: space.data, kit: space.kit });
  });
}
