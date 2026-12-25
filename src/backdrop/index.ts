/**
 * San Jose around the campus: city, streets, trees and the hills on the horizon. See README.md in this folder.
 *
 *   import { createBackdropSystem } from '../backdrop';     // in src/app/systems.ts, after the light
 *   createBackdropSystem()                                  // or lazily: () => import('../backdrop')
 *
 * Nothing here can be walked on or bumped into. Its ground starts where the campus terrain grid ends.
 */
import { BufferAttribute, BufferGeometry, Frustum, Group, HemisphereLight, Matrix4, Mesh, type Points, RedFormat, RepeatWrapping, SRGBColorSpace, Texture, Vector2, type Vector3 } from 'three';
import type { GameContext, GameSystem, QualityLevel } from '../../shared/types';
import type { AppContext } from '../app/context';
import { type CityData, awayFrom, buildCity } from './city';
import { type BackdropData, type BackdropMeta, type Rect, decodeBackdrop } from './data';
import { createFacadeMaterial } from './facade';
import { buildGround } from './ground';
import { buildHills } from './hills';
import { buildLamps } from './lamps';
import { hasSkyPanorama } from './shader';
import { drawSlices, slice } from './slices';
import { HeightGrid, Surface } from './surface';
import { buildTrees, createTreeMaterial } from './trees';

export type BackdropPart = 'city' | 'trees' | 'ground' | 'hills' | 'lamps';

export interface BackdropOptions {
  /** The ground someone else draws, which this one leaves open. Default: the terrain grid (`ctx.world.heightfield`). */
  open?: Rect;
  /**
   * Also draw trees between the edge of the map data and the edge of the terrain grid. Those trees are in
   * public/data/trees.json too, so this is only for as long as no other system draws them.
   */
  rimTrees?: boolean;
  /** Leave parts out, for debugging. */
  hide?: BackdropPart[];
}

interface Level {
  /** Texture widths in pixels. */
  map: number;
  hills: number;
  atlas: number;
  /** Street texture: meters per pixel, and meters it reaches past the terrain grid. */
  cell: number;
  reach: number;
  /** Ground mesh: grid step next to the edge, and how closely its rim follows the campus terrain's, meters. */
  step: number;
  edge: number;
  /** Lane lines and freeway ribbons up to this far from the edge, meters. 0: none. */
  lines: number;
  decks: number;
  /** City and trees are drawn in rings that end at these distances from the edge, meters. One more draw call per ring. */
  rings: number[];
}

/** What each quality level spends. How many buildings, trees and lamps: `tiers` in backdrop.json, set in tools/backdrop/build.py. */
export const LEVELS: Record<QualityLevel, Level> = {
  low: { map: 704, hills: 1024, atlas: 512, cell: 2.5, reach: 160, step: 120, edge: 0.1, lines: 0, decks: 0, rings: [] },
  medium: { map: 1152, hills: 1536, atlas: 1024, cell: 1.5, reach: 230, step: 60, edge: 0.035, lines: 180, decks: 900, rings: [90, 300] },
  high: { map: 1792, hills: 2048, atlas: 1024, cell: 1.1, reach: 250, step: 36, edge: 0.02, lines: 320, decks: 1700, rings: [90, 300, 700] },
};

const DIR = 'data/backdrop/';

/** A mesh that draws only what is in view. `draw` picks that and returns its triangles. */
export interface Part {
  mesh: Mesh;
  triangles: number;
  draw(frustum: Frustum): number;
}

export interface BackdropStats {
  /** Whole backdrop, all directions. */
  triangles: number;
  drawCalls: number;
  geometryMB: number;
  textureMB: number;
  buildings: number;
  trees: number;
  buildMs: number;
  /** In the current view. */
  visibleTriangles: number;
  visibleDrawCalls: number;
  /** Which sky it works with: the light track's panorama, or any sky plus scene.fog. */
  sky: 'panorama' | 'fog';
}

export interface BackdropSystem extends GameSystem {
  /** Settles when everything is in the scene (or has failed, with a console warning). */
  ready: Promise<void>;
  stats(): BackdropStats | null;
  meta(): BackdropMeta | null;
  group: Group;
}

export function createBackdropSystem(options: BackdropOptions = {}): BackdropSystem {
  const group = new Group();
  group.name = 'backdrop';
  const cleanup: (() => void)[] = [];
  const parts: Part[] = [];
  const night = { value: 0 };
  const sky = { value: { r: 0, g: 0, b: 0 } };
  const viewport = { value: new Vector2(1920, 1080) };
  let lamps: Points | null = null;
  let hills: { follow(scene: GameContext['scene']): void } | null = null;
  let stats: BackdropStats | null = null;
  let meta: BackdropMeta | null = null;
  let gone = false;
  let settle: () => void = () => {};
  const ready = new Promise<void>((r) => (settle = r));
  const frustum = new Frustum();
  const matrix = new Matrix4();

  async function load(ctx: AppContext): Promise<void> {
    const files = ['backdrop.json', 'backdrop.bin', 'ground.webp', 'trees.webp', 'hills.webp', 'hills_slope.png'];
    const missing = files.filter((f) => !ctx.assets.has(DIR + f));
    if (missing.length) {
      console.warn(`[backdrop] public/${DIR} is incomplete (${missing.join(', ')}). Run tools/backdrop/build.py. No surroundings.`);
      return;
    }
    const level = LEVELS[ctx.quality];
    const picture = (name: string, size: number) => loadTexture(ctx.assets.url(DIR + name), size);
    const [json, bin, map, atlas, hillColor, hillSlope] = await Promise.all([
      ctx.assets.json<BackdropMeta>(`${DIR}backdrop.json`),
      ctx.assets.buffer(`${DIR}backdrop.bin`),
      picture('ground.webp', level.map),
      picture('trees.webp', level.atlas),
      picture('hills.webp', level.hills),
      picture('hills_slope.png', level.hills / 2),
    ]);
    if (gone) return;
    const t0 = performance.now();
    meta = json;
    const data: BackdropData = decodeBackdrop(json, bin, ctx.quality);
    const panorama = hasSkyPanorama();
    const field = ctx.world.heightfield;
    const open = options.open ?? { minX: field.meta.minX, minZ: field.meta.minZ, maxX: field.maxX, maxZ: field.maxZ };
    const surface = new Surface(new HeightGrid(json.heightGrid, data.heights), {
      open,
      city: { minX: json.city[0], minZ: json.city[1], maxX: json.city[2], maxZ: json.city[3] },
      breaksX: json.map.x[0].slice(1, -1),
      breaksZ: json.map.z[0].slice(1, -1),
      step: level.step,
      groundAt: ctx.groundAt,
    });
    const farFirst = ctx.camera.far < 3300;
    const show = (part: BackdropPart) => !options.hide?.includes(part);
    let textureBytes = 0;
    let trees = 0;

    if (show('hills')) {
      hillColor.colorSpace = SRGBColorSpace;
      hillColor.anisotropy = 8;
      hillSlope.format = RedFormat;
      hillSlope.generateMipmaps = false;
      hillSlope.minFilter = hillSlope.magFilter;
      hillColor.wrapS = hillSlope.wrapS = RepeatWrapping; // the bearing goes round
      map.colorSpace = SRGBColorSpace;
      const h = buildHills(data.hills, json, { color: hillColor, slope: hillSlope, city: map }, night, panorama);
      hills = h;
      const all = data.hills.indices.length / 3; // drawn whole, from far to near
      parts.push({ mesh: h.mesh, triangles: all, draw: () => all });
      textureBytes += bytesOf(hillColor, 4 * 1.333) + bytesOf(hillSlope, 1);
      cleanup.push(() => [hillColor, hillSlope, map].forEach((t) => t.dispose()));
    }

    if (show('ground')) {
      map.colorSpace = SRGBColorSpace;
      const ground = buildGround(data, surface, map, {
        cell: level.cell,
        reach: level.reach,
        edge: level.edge,
        anisotropy: ctx.settings.anisotropy,
        lineReach: level.lines,
        shadows: ctx.settings.shadows && ctx.quality !== 'low',
        panorama,
        uNight: night,
        viewport,
      });
      for (const mesh of [ground.mesh, ground.lines]) if (mesh) parts.push(...sliceMesh(mesh, mesh.geometry.index!.array, open));
      textureBytes += ground.textureBytes;
      cleanup.push(() => map.dispose());
    }

    if (show('city')) {
      const material = createFacadeMaterial({ uNight: night, uSky: sky }, panorama, !farFirst);
      const c = buildCity(data, surface, { farFirst, deckReach: level.decks });
      const mesh = new Mesh(cityGeometry(c), material);
      mesh.name = 'backdrop:city';
      mesh.scale.setScalar(0.1); // positions are decimeters
      parts.push(...sliceMesh(mesh, c.indices, open, level.rings));
      cleanup.push(() => material.dispose());
    }

    if (show('trees')) {
      const material = createTreeMaterial(atlas, ctx.settings.antialias, panorama);
      atlas.anisotropy = 2;
      const t = buildTrees(data.trees, surface, { farFirst, rim: options.rimTrees === true });
      const mesh = new Mesh(t.geometry, material);
      mesh.name = 'backdrop:trees';
      mesh.scale.setScalar(0.1);
      trees = t.count;
      parts.push(...sliceMesh(mesh, t.triangles, open, level.rings, { side: 7, up: 32 }));
      textureBytes += bytesOf(atlas, 4 * 1.333);
      cleanup.push(() => (material.dispose(), atlas.dispose()));
    }

    if (show('lamps')) {
      const l = (lamps = buildLamps(data, surface, night, viewport));
      l.matrixAutoUpdate = false;
      group.add(l);
      cleanup.push(() => (l.geometry.dispose(), l.material.dispose()));
    }

    for (const { mesh } of parts) {
      mesh.frustumCulled = false;
      mesh.matrixAutoUpdate = false;
      mesh.updateMatrix();
      group.add(mesh);
    }
    ctx.scene.add(group);

    const buffers = new Set<ArrayLike<number> & { byteLength: number }>(); // rings share their vertices
    group.traverse((o) => {
      const g = (o as Mesh).geometry as BufferGeometry | undefined;
      if (!g) return;
      for (const a of [...Object.values(g.attributes), g.index]) if (a) buffers.add(a.array as never);
    });
    const geometryBytes = [...buffers].reduce((s, b) => s + b.byteLength, 0);
    stats = {
      triangles: parts.reduce((s, m) => s + m.triangles, 0),
      drawCalls: parts.length + (lamps ? 1 : 0),
      geometryMB: geometryBytes / 1e6,
      textureMB: textureBytes / 1e6,
      buildings: data.boxes.length + data.outlines.length,
      trees,
      buildMs: Math.round(performance.now() - t0),
      visibleTriangles: 0,
      visibleDrawCalls: 0,
      sky: panorama ? 'panorama' : 'fog',
    };
    system.update?.(0, ctx);
  }

  /** Without an environment map glass would be black; give it the sky light as a plain colour instead. */
  let hemi: HemisphereLight | null = null;
  function reflectSky(ctx: GameContext): void {
    const c = sky.value;
    c.r = c.g = c.b = 0;
    if (ctx.scene.environment) return;
    if (!hemi?.parent) hemi = (ctx.scene.children.find((o) => o instanceof HemisphereLight) as HemisphereLight | undefined) ?? null;
    if (!hemi) return;
    const k = hemi.intensity * 0.5;
    c.r = hemi.color.r * k;
    c.g = hemi.color.g * k;
    c.b = hemi.color.b * k;
  }

  const system: BackdropSystem = {
    id: 'backdrop',
    group,
    ready,
    stats: () => stats,
    meta: () => meta,

    init(ctx) {
      const app = ctx as AppContext;
      // Not awaited: people can walk before the surroundings are in. `track` makes screenshots wait for it.
      const work = load(app).catch((e: unknown) => console.error('[backdrop] could not be built:', e));
      app.track(work);
      void work.then(settle);
    },

    update(_dt, ctx) {
      if (!stats) return;
      night.value = ctx.time.night;
      hills?.follow(ctx.scene);
      reflectSky(ctx);
      viewport.value.set(ctx.renderer.domElement.width, ctx.renderer.domElement.height);
      if (lamps) lamps.visible = night.value > 0.05;
      const { camera } = ctx;
      camera.updateMatrixWorld();
      frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
      stats.visibleTriangles = 0;
      stats.visibleDrawCalls = lamps?.visible ? 1 : 0;
      for (const p of parts) {
        const triangles = p.draw(frustum);
        p.mesh.visible = triangles > 0;
        stats.visibleTriangles += triangles;
        if (triangles) stats.visibleDrawCalls++;
      }
    },

    dispose() {
      gone = true;
      for (const { mesh } of parts) {
        mesh.geometry.dispose();
        mesh.dispatchEvent({ type: 'dispose' } as never);
      }
      for (const f of cleanup) f();
      group.removeFromParent();
      group.clear();
      stats = null;
    },
  };
  return system;
}

/**
 * Split a mesh into rings around the campus, farthest first, and each ring into slices, so that only the arc in view is
 * drawn. All rings share the vertices. The mesh's scale has to be set already.
 */
export function sliceMesh(mesh: Mesh, triangles: ArrayLike<number>, open: Rect, rings: number[] = [], grow?: { side: number; up: number }): Part[] {
  const p = mesh.geometry.getAttribute('position');
  const k = mesh.scale.x;
  const place = (v: number, out: Vector3) => void out.set(p.getX(v) * k, p.getY(v) * k, p.getZ(v) * k);
  const lists: number[][] = [...rings.map(() => []), []];
  for (let t = 0; t < triangles.length; t += 3) {
    const [a, b, c] = [triangles[t]!, triangles[t + 1]!, triangles[t + 2]!];
    const d = awayFrom(open, ((p.getX(a) + p.getX(b) + p.getX(c)) * k) / 3, ((p.getZ(a) + p.getZ(b) + p.getZ(c)) * k) / 3);
    const ring = rings.findIndex((end) => d < end);
    lists[ring < 0 ? rings.length : ring]!.push(a, b, c);
  }
  const out: Part[] = [];
  for (const [i, list] of [...lists.entries()].reverse()) {
    if (!list.length) continue;
    const m = i ? new Mesh(new BufferGeometry(), mesh.material) : mesh;
    if (i) {
      for (const [name, a] of Object.entries(mesh.geometry.attributes)) m.geometry.setAttribute(name, a);
      m.name = `${mesh.name}:${i}`;
      m.scale.copy(mesh.scale);
      m.receiveShadow = mesh.receiveShadow;
      m.renderOrder = mesh.renderOrder;
    }
    out.push({ mesh: m, triangles: list.length / 3, draw: drawSlices(m.geometry, slice(list, p.count, place, open, grow)) });
  }
  return out;
}

function cityGeometry(c: CityData): BufferGeometry {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(c.positions, 4));
  g.setAttribute('aInfo', new BufferAttribute(c.info, 4));
  g.setAttribute('aWall', new BufferAttribute(c.wall, 4, true));
  g.setAttribute('aRoof', new BufferAttribute(c.roof, 4, true));
  return g;
}

/** Every quality level downloads the same picture and shrinks it here to `width`. */
async function loadTexture(url: string, width: number): Promise<Texture> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  const blob = await res.blob();
  const as: ImageBitmapOptions = { premultiplyAlpha: 'none', colorSpaceConversion: 'none' };
  let image = await createImageBitmap(blob, as);
  if (width < image.width) {
    const small = await createImageBitmap(blob, { ...as, resizeWidth: width, resizeHeight: Math.round((image.height * width) / image.width), resizeQuality: 'high' });
    image.close();
    image = small;
  }
  const texture = new Texture(image as unknown as HTMLImageElement);
  texture.name = `backdrop:${url.split('/').pop()}`;
  texture.flipY = false;
  texture.needsUpdate = true;
  return texture;
}

const bytesOf = (t: Texture, perPixel: number): number => {
  const i = t.image as { width: number; height: number };
  return Math.round(i.width * i.height * perPixel);
};

export default createBackdropSystem();
