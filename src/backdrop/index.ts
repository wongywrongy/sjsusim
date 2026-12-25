/**
 * San Jose around the campus: city, streets, trees and the hills on the horizon. See README.md in this folder.
 *
 *   import { createBackdropSystem } from '../backdrop';     // in src/app/systems.ts, after the light
 *   createBackdropSystem()                                  // or lazily: () => import('../backdrop')
 *
 * Nothing here can be walked on or bumped into. Its ground starts where the campus terrain grid ends.
 */
import { type BufferGeometry, BufferAttribute, Frustum, Group, HemisphereLight, Matrix4, Mesh, type Points, RedFormat, RepeatWrapping, SRGBColorSpace, Texture, Vector2, Vector3 } from 'three';
import type { GameContext, GameSystem, QualityLevel } from '../../shared/types';
import type { AppContext } from '../app/context';
import { type CityChunk, buildCity } from './city';
import { type BackdropData, type BackdropMeta, type Rect, decodeBackdrop } from './data';
import { createFacadeMaterial } from './facade';
import { buildGround } from './ground';
import { buildHills } from './hills';
import { buildLamps } from './lamps';
import { hasSkyPanorama } from './shader';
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
  /** Meshes per part: a view draws only the directions it looks at. */
  city: number;
  trees: number;
  /** Texture widths in pixels. */
  map: number;
  hills: number;
  atlas: number;
  /** Street texture: meters per pixel, and meters it reaches past the terrain grid. */
  cell: number;
  reach: number;
  /** Ground mesh: grid step next to the edge, and spacing along the edge itself, meters. */
  step: number;
  edge: number;
  /** Lane lines and freeway ribbons up to this far from the edge, meters. 0: none. */
  lines: number;
  decks: number;
}

/** What each quality level spends. How many buildings, trees and lamps: `tiers` in backdrop.json, set in tools/backdrop/build.py. */
export const LEVELS: Record<QualityLevel, Level> = {
  low: { city: 1, trees: 1, map: 704, hills: 1024, atlas: 512, cell: 2.5, reach: 160, step: 120, edge: 24, lines: 0, decks: 0 },
  medium: { city: 6, trees: 3, map: 1152, hills: 1536, atlas: 1024, cell: 1.5, reach: 230, step: 60, edge: 12, lines: 180, decks: 900 },
  high: { city: 10, trees: 6, map: 1792, hills: 2048, atlas: 1024, cell: 1.1, reach: 250, step: 36, edge: 5, lines: 320, decks: 1700 },
};

const DIR = 'data/backdrop/';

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
  const chunks: { mesh: Mesh; hull: Float32Array; triangles: number }[] = [];
  const fixed: { mesh: Mesh; triangles: number }[] = [];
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
      fixed.push({ mesh: h.mesh, triangles: data.hills.indices.length / 3 });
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
      fixed.push({ mesh: ground.mesh, triangles: ground.triangles });
      if (ground.lines) fixed.push({ mesh: ground.lines, triangles: ground.lines.geometry.index!.count / 3 });
      textureBytes += ground.textureBytes;
      cleanup.push(() => map.dispose());
    }

    if (show('city')) {
      const material = createFacadeMaterial({ uNight: night, uSky: sky }, panorama);
      for (const [i, c] of buildCity(data, surface, { sectors: level.city, farFirst, deckReach: level.decks }).entries()) {
        const mesh = new Mesh(cityGeometry(c), material);
        mesh.name = `backdrop:city:${i}`;
        mesh.scale.setScalar(0.1); // positions are decimeters
        mesh.frustumCulled = false;
        chunks.push({ mesh, hull: c.hull, triangles: c.indices.length / 3 });
      }
      cleanup.push(() => material.dispose());
    }

    if (show('trees')) {
      const material = createTreeMaterial(atlas, ctx.settings.antialias, panorama);
      atlas.anisotropy = 2;
      for (const t of buildTrees(data.trees, surface, material, { sectors: level.trees, farFirst, rim: options.rimTrees === true })) chunks.push({ mesh: t.mesh, hull: t.hull, triangles: t.count * 2 });
      textureBytes += bytesOf(atlas, 4 * 1.333);
      cleanup.push(() => (material.dispose(), atlas.dispose()));
    }

    if (show('lamps')) {
      const l = (lamps = buildLamps(data, surface, night, viewport));
      l.matrixAutoUpdate = false;
      group.add(l);
      cleanup.push(() => (l.geometry.dispose(), l.material.dispose()));
    }

    for (const { mesh } of [...fixed, ...chunks]) {
      mesh.matrixAutoUpdate = false;
      mesh.updateMatrix();
      group.add(mesh);
    }
    ctx.scene.add(group);

    let geometryBytes = 0;
    group.traverse((o) => {
      const g = (o as Mesh).geometry as BufferGeometry | undefined;
      if (!g) return;
      for (const a of Object.values(g.attributes)) geometryBytes += (a.array as { byteLength: number }).byteLength;
      if (g.index) geometryBytes += g.index.array.byteLength;
    });
    const all = [...fixed, ...chunks];
    stats = {
      triangles: all.reduce((s, m) => s + m.triangles, 0),
      drawCalls: all.length + (lamps ? 1 : 0),
      geometryMB: geometryBytes / 1e6,
      textureMB: textureBytes / 1e6,
      buildings: data.boxes.length + data.outlines.length,
      trees: chunks.reduce((s, c) => s + (c.mesh.name.startsWith('backdrop:trees') ? c.triangles / 2 : 0), 0),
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
      let triangles = 0;
      let calls = 0;
      for (const c of chunks) {
        const visible = inView(c.hull, frustum);
        c.mesh.visible = visible;
        if (visible) {
          triangles += c.triangles;
          calls++;
        }
      }
      stats.visibleTriangles = triangles + fixed.reduce((s, m) => s + m.triangles, 0);
      stats.visibleDrawCalls = calls + fixed.length + (lamps?.visible ? 1 : 0);
    },

    dispose() {
      gone = true;
      for (const { mesh } of [...fixed, ...chunks]) {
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

const point = new Vector3();

/**
 * Tighter than a bounding sphere: out of view only if every hull point is outside one and the same side. The far plane
 * is left out on purpose; the shaders squeeze what lies beyond it onto it.
 */
export function inView(hull: Float32Array, frustum: Frustum): boolean {
  for (let p = 0; p < 4; p++) {
    const plane = frustum.planes[p]!;
    let some = false;
    for (let i = 0; i < hull.length && !some; i += 3) some = plane.distanceToPoint(point.set(hull[i]!, hull[i + 1]!, hull[i + 2]!)) > -8;
    if (!some) return false;
  }
  return true;
}

function cityGeometry(c: CityChunk): BufferGeometry {
  const g = new Mesh().geometry;
  g.setAttribute('position', new BufferAttribute(c.positions, 4));
  g.setAttribute('aInfo', new BufferAttribute(c.info, 4));
  g.setAttribute('aWall', new BufferAttribute(c.wall, 4, true));
  g.setAttribute('aRoof', new BufferAttribute(c.roof, 4, true));
  g.setIndex(c.positions.length / 4 < 65536 ? new BufferAttribute(new Uint16Array(c.indices), 1) : new BufferAttribute(c.indices, 1));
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
