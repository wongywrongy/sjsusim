/**
 * HAND-MADE MODELS (app shell core, not a stand-in): the building replacement rule, and hero props.
 *
 * A manifest entry with `model.path` is drawn from that GLB instead of being generated: origin at the entry's
 * `anchor`, turned by `rotationYDeg`, scaled by `scale`. A prop from props.json is drawn at (x, z) on the ground.
 *
 *   rotationYDeg  degrees about +Y, right-handed: positive turns the model counter-clockwise seen from above.
 *   lod1Path      a cheaper GLB, shown when the camera is more than `lod1Distance` meters from the thing's edge
 *                 (default 120 for buildings, 80 for props). With one, the full model is only downloaded when the
 *                 camera first comes near; without one, the full model loads at start.
 *
 * Files that are not there are sorted out before this runs (placements.ts): the building is generated instead, the
 * prop is left out. A file that is there but will not load: a warning, the other level if there is one, otherwise the
 * plain extrusion (building) or a low block on the collision outline (prop). Meshopt, Draco and KTX2 all load (gltf.ts).
 */
import { Group, type Material, type Mesh, type MeshStandardMaterial, type Object3D, type Texture } from 'three';
import type { GameSystem } from '../../shared/types';
import { castsShadow } from '../stream/shadow';
import { addEntry, placeholderMaterial, toMesh } from './buildings';
import type { AppContext } from './context';
import { MeshBuilder, extrudePolygon } from './extrude';
import { PRELOAD, type Placement, distanceTo, pickLod, placementsFrom } from './placements';

interface Level {
  path: string;
  state: 'idle' | 'loading' | 'ready' | 'failed';
  root: Object3D | null;
}

interface Item {
  p: Placement;
  /** Sits at the placement; the loaded levels are its children, one visible at a time. */
  holder: Group;
  full: Level;
  lod1: Level | null;
  want: 0 | 1;
  counted: boolean;
  fallback: boolean;
}

export interface ModelStats {
  /** Placements: buildings with a model, plus props. */
  wanted: number;
  /** Placements with at least one level on screen-ready. */
  loaded: number;
  /** Placements where no file would load (the fallback is drawn). */
  failed: number;
  props: number;
  withLod1: number;
  fullLoaded: number;
  lod1Loaded: number;
  /** Totals over everything loaded so far, both levels. */
  meshes: number;
  triangles: number;
  bytes: number;
}

function prepare(root: Object3D): { meshes: number; triangles: number } {
  let meshes = 0;
  let triangles = 0;
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    meshes++;
    mesh.castShadow = castsShadow(mesh); // the streaming track's rule, so a model casts the same shadow whichever system draws it
    mesh.receiveShadow = true;
    const geo = mesh.geometry;
    triangles += (geo.index ? geo.index.count : (geo.getAttribute('position')?.count ?? 0)) / 3;
  });
  return { meshes, triangles: Math.round(triangles) };
}

function disposeTree(root: Object3D): void {
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    mesh.geometry.dispose();
    for (const m of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) {
      for (const v of Object.values(m)) if ((v as Texture | null)?.isTexture) (v as Texture).dispose();
      m.dispose();
    }
  });
}

export function createModelSystem(): GameSystem {
  let group: Group | null = null;
  let app: AppContext | null = null;
  let fallbackMaterial: MeshStandardMaterial | null = null;
  let items: Item[] = [];
  const stats: ModelStats = { wanted: 0, loaded: 0, failed: 0, props: 0, withLod1: 0, fullLoaded: 0, lod1Loaded: 0, meshes: 0, triangles: 0, bytes: 0 };

  /** Show the level that is wanted, or the other one while (or if) the wanted one is not there. */
  const refresh = (item: Item): void => {
    const fullReady = item.full.state === 'ready';
    const lodReady = item.lod1?.state === 'ready';
    const showFull = fullReady && (item.want === 0 || !lodReady);
    if (item.full.root) item.full.root.visible = showFull;
    if (item.lod1?.root) item.lod1.root.visible = !!lodReady && !showFull;
    if ((fullReady || lodReady) && !item.counted) {
      item.counted = true;
      stats.loaded++;
    }
    const dead = item.full.state === 'failed' && (!item.lod1 || item.lod1.state === 'failed');
    if (dead && !item.fallback && group) {
      item.fallback = true;
      stats.failed++;
      const b = new MeshBuilder();
      if (item.p.entry) addEntry(b, item.p.entry, app?.groundAt);
      else if (item.p.outline) extrudePolygon(b, { outer: item.p.outline }, item.p.y - 0.5, item.p.y + 0.8, [0.35, 0.34, 0.32], [0.4, 0.39, 0.37]);
      if (b.triangleCount > 0) {
        fallbackMaterial ??= placeholderMaterial();
        const mesh = toMesh(b, fallbackMaterial);
        mesh.name = `fallback:${item.p.id}`;
        group.add(mesh);
      }
    }
  };

  const load = (item: Item, level: Level): void => {
    if (!app || level.state !== 'idle') return;
    const shell = app;
    const isFull = level === item.full;
    level.state = 'loading';
    const job = (async (): Promise<void> => {
      try {
        const [{ parseGLB }, bytes] = await Promise.all([import('./gltf'), shell.assets.buffer(level.path)]);
        const url = shell.assets.url(level.path);
        const root = await parseGLB(bytes, shell.renderer, url.slice(0, url.lastIndexOf('/') + 1));
        if (!group) return; // disposed while loading
        const n = prepare(root);
        if (n.triangles === 0) throw new Error('the file has no triangles');
        root.name = isFull ? 'lod0' : 'lod1';
        root.visible = false;
        item.holder.add(root);
        level.root = root;
        level.state = 'ready';
        if (isFull) stats.fullLoaded++;
        else stats.lod1Loaded++;
        stats.meshes += n.meshes;
        stats.triangles += n.triangles;
        stats.bytes += bytes.byteLength;
      } catch (err) {
        if (!group) return;
        level.state = 'failed';
        const other = isFull ? item.lod1 : item.full;
        const next = other && other.state !== 'failed' ? `Using ${isFull ? 'lod1' : 'the full model'} at every distance.` : item.p.entry ? 'Drawing the generated building instead.' : item.p.outline ? 'Drawing a plain block on its outline instead.' : 'Left out.';
        console.warn(`[models] ${item.p.label}: "${level.path}" would not load (${(err as Error).message}). ${next}`);
        // Nothing else to show from far away: fetch the full model now.
        if (!isFull && item.full.state === 'idle') load(item, item.full);
      }
      refresh(item);
    })();
    void shell.track(job);
  };

  /** Pick levels for where the camera is, and start any download that has come into range. */
  const select = (): void => {
    if (!app) return;
    const cam = app.camera.position;
    for (const item of items) {
      if (!item.lod1) continue;
      const d = distanceTo(item.p, cam.x, cam.y, cam.z);
      if (item.full.state === 'idle' && d < item.p.lod1Distance * PRELOAD) load(item, item.full);
      const want = pickLod(d, item.p.lod1Distance, item.want);
      if (want !== item.want) {
        item.want = want;
        refresh(item);
      }
    }
  };

  return {
    id: 'models',

    init(ctx) {
      app = ctx as AppContext;
      group = new Group();
      group.name = 'models';
      group.userData = stats;
      ctx.scene.add(group);

      const placements = placementsFrom(app.manifest, app.world.props, app.groundAt);
      stats.wanted = placements.length;
      const cam = ctx.camera.position;
      items = placements.map((p) => {
        const holder = new Group();
        holder.name = `model:${p.id}`;
        holder.position.set(p.x, p.y, p.z);
        holder.rotation.set(0, p.rotationY, 0);
        holder.scale.setScalar(p.scale);
        group!.add(holder);
        if (p.entry === null) stats.props++;
        if (p.lod1Path) stats.withLod1++;
        return {
          p,
          holder,
          full: { path: p.path, state: 'idle', root: null },
          lod1: p.lod1Path ? { path: p.lod1Path, state: 'idle', root: null } : null,
          want: p.lod1Path ? pickLod(distanceTo(p, cam.x, cam.y, cam.z), p.lod1Distance, 1) : 0,
          counted: false,
          fallback: false,
        };
      });
      // Not awaited: models stream in while the player can already walk. `track` holds window.__ready until they settle.
      for (const item of items) load(item, item.lod1 ?? item.full);
      select();
    },

    update() {
      select();
    },

    dispose() {
      if (group) {
        group.removeFromParent();
        for (const item of items) {
          if (item.full.root) disposeTree(item.full.root);
          if (item.lod1?.root) disposeTree(item.lod1.root);
        }
        group.traverse((o) => {
          if ((o as Mesh).isMesh && o.name.startsWith('fallback:')) (o as Mesh).geometry.dispose();
        });
      }
      fallbackMaterial?.dispose();
      group = null;
      app = null;
      fallbackMaterial = null;
      items = [];
    },
  };
}
