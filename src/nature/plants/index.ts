/**
 * Shrubs, clipped hedges, ground cover and climbers of the campus, with the bark under them.
 *
 *   data.ts       public/data/plants.json (where everything stands) as arrays and as a texture
 *   levels.ts     which plants are drawn in a picture, and at which level, within a triangle budget
 *   bark.ts       the ragged layer of bark under them
 *   walls.ts      the low concrete seat walls in front of some beds
 *   material.ts   how leaves, distant shrubs, shadows and bark are lit
 *
 * Nothing here stops a body: that is public/data/plants_solid.json, which the world loads itself. The models come from
 * blender/nature/plants/build.py, both data files from blender/nature/plants/place/place.py.
 */
import {
  BufferAttribute, BufferGeometry, type CompressedTexture, DataTexture, Frustum, Group, LinearFilter, LinearMipmapLinearFilter, Matrix4, type Mesh, NearestFilter, type OrthographicCamera, RepeatWrapping,
  RGBAIntegerFormat, SRGBColorSpace, UnsignedShortType, Vector3,
} from 'three';
import type { GameContext, GameSystem, QualityLevel } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { currentGround, whenGround } from '../ground/current';
import { PictureLoader, PictureStack } from '../trees/assets';
import { Batch } from '../trees/batches';
import { readPlanes, sunFinder } from '../trees/frame';
import { InstanceList } from '../trees/lod';
import { advanceWind, releaseWind } from '../wind';
import { cornerOn } from '../../../shared/corner';
import { BarkSheet } from './bark';
import { decodePlants, plantTexels, type PlantFile, type PlantTable, SHAPES } from './data';
import { type LevelPlan, plantLists, PlantPicker } from './levels';
import { createPlantMaterials, type PlantManifest, plantUniforms, setFrame } from './material';
import { createWalls } from './walls';

/** The corner that gets final quality first has its own list (pipeline/wear/plants.py). */
const DATA = cornerOn ? 'data/nature/wear/plants.json' : 'data/plants.json';
const MODELS = 'models/nature/plants/';
const TEXTURES = 'textures/nature/plants/';
const SHEETS = ['twigs', 'parts', 'mat'] as const;
const MB = 1e6;

/** Limits per picture. Medium: 25 draws and 120,000 triangles with shadows, set by the lead. High is for strong graphics cards. */
export const PLANS: Record<QualityLevel, LevelPlan & { bark: number }> = {
  low: { triangles: 30_000, near: 0, mid: 13, reach: 60, cover: 20, shadow: 0, bark: 40 },
  medium: { triangles: 92_000, near: 7, mid: 28, reach: 130, cover: 32, shadow: 28, bark: 70 },
  high: { triangles: 900_000, near: 24, mid: 75, reach: 220, cover: 80, shadow: 55, bark: 130 },
};

export interface PlantStats {
  plants: number;
  /** The last picture, shadows and bark included. */
  draws: number;
  triangles: number;
  shadowDraws: number;
  shadowTriangles: number;
  barkTriangles: number;
  peakDraws: number;
  peakTriangles: number;
  near: number;
  mid: number;
  far: number;
  /** 1 = every plant at the detail it should have; less = the triangle limit is pulling detail in. */
  scale: number;
  textureMB: number;
  downloadMB: number;
}

export interface PlantSystem extends GameSystem {
  readonly root: Group;
  stats(): PlantStats;
}

export function createPlantSystem(): PlantSystem {
  const root = new Group();
  root.name = 'plants';
  let gone = false;
  let run: ((dt: number) => void) | null = null;
  const cleanup: (() => void)[] = [];
  const stats: PlantStats = { plants: 0, draws: 0, triangles: 0, shadowDraws: 0, shadowTriangles: 0, barkTriangles: 0, peakDraws: 0, peakTriangles: 0, near: 0, mid: 0, far: 0, scale: 1, textureMB: 0, downloadMB: 0 };

  async function start(app: AppContext): Promise<void> {
    const { assets, renderer } = app;
    const plan = PLANS[app.quality];
    const files = [DATA, `${MODELS}plants.json`, `${MODELS}plants.glb`, `${TEXTURES}mulch.ktx2`, `${TEXTURES}wall.ktx2`, ...SHEETS.flatMap((s) => [`${TEXTURES}${s}.ktx2`, `${TEXTURES}${s}_data.ktx2`])];
    const missing = files.filter((f) => !assets.has(f));
    if (missing.length > 0) {
      console.warn(`[plants] missing: ${missing.join(', ')}. No shrubs. See src/nature/plants/index.ts for how to build them.`);
      return;
    }
    stats.downloadMB = files.reduce((n, f) => n + assets.size(f), 0) / MB;
    const loader = new PictureLoader(assets, renderer);
    cleanup.push(() => loader.close());
    const stacks = [true, false].map((color) => new PictureStack(SHEETS.length, { color, repeat: true, anisotropy: color ? Math.min(app.settings.anisotropy, 4) : 1, name: color ? 'plants color' : 'plants light' }));
    cleanup.push(() => stacks.forEach((s) => s.dispose()));
    const bark: { value: CompressedTexture | null } = { value: null };
    const concrete: { value: CompressedTexture | null } = { value: null };
    cleanup.push(() => [bark, concrete].forEach((t) => t.value?.dispose()));

    const [file, manifest, shapes] = await Promise.all([
      assets.json<PlantFile>(DATA),
      assets.json<PlantManifest>(`${MODELS}plants.json`),
      loadShapes(app),
      ...SHEETS.flatMap((s, layer) => ['', '_data'].map(async (end, i) => {
        const t = await loader.load(`${TEXTURES}${s}${end}.ktx2`);
        if (!gone) stacks[i]!.put(layer, t);
        t.dispose();
      })),
      ...([['mulch', bark], ['wall', concrete]] as const).map(async ([name, into]) => {
        const t = await loader.load(`${TEXTURES}${name}.ktx2`);
        t.wrapS = t.wrapT = RepeatWrapping;
        t.minFilter = LinearMipmapLinearFilter;
        t.magFilter = LinearFilter;
        t.anisotropy = app.settings.anisotropy;
        t.colorSpace = SRGBColorSpace;
        t.needsUpdate = true;
        into.value = t;
      }),
    ] as const);
    loader.close();
    const free = () => {
      for (const g of shapes.values()) g.dispose();
    };
    if (gone) return free();
    cleanup.push(free);

    // ---------- where they stand ----------
    const table = decodePlants(file);
    stats.plants = table.count;
    const heightAt = (x: number, z: number) => currentGround()?.heightAt(x, z) ?? app.groundAt(x, z);
    await footings(table, heightAt, () => gone);
    if (gone) return;
    const uniforms = plantUniforms(manifest);
    const texels = plantTexels(table);
    const places = new DataTexture(texels.data, texels.width, texels.height, RGBAIntegerFormat, UnsignedShortType);
    places.internalFormat = 'RGBA16UI';
    places.name = 'plants:places';
    places.minFilter = places.magFilter = NearestFilter;
    places.generateMipmaps = false;
    places.needsUpdate = true;
    setFrame(uniforms, texels.frame);
    uniforms.uPlants.value = places;
    uniforms.uPlColor.value = stacks[0]!.texture;
    uniforms.uPlData.value = stacks[1]!.texture;
    const smooth = (renderer.getContextAttributes()?.antialias ?? false) === true;
    const materials = createPlantMaterials(uniforms, bark, smooth);
    cleanup.push(() => {
      places.dispose();
      materials.dispose();
    });
    stats.textureMB = (stacks[0]!.bytes + stacks[1]!.bytes + texels.data.byteLength + [bark, concrete].flatMap((t) => t.value?.mipmaps ?? []).reduce((n, m) => n + (m.data as unknown as ArrayBufferView).byteLength, 0)) / MB;

    // ---------- meshes ----------
    const lists = plantLists();
    const batches: Batch[] = [];
    const add = (shape: BufferGeometry, material: (typeof materials)['models'], list: InstanceList, room: number, name: string) => {
      const b = new Batch(shape, material, list, room, name);
      b.mesh.receiveShadow = true;
      root.add(b.mesh);
      batches.push(b);
      cleanup.push(() => b.dispose());
      return b;
    };
    SHAPES.forEach((s, i) => {
      if (plan.near > 0) add(shapes.get(`${s}near`)!, materials.models, lists.near[i]!, table.count, `plants:${s}:near`);
      add(shapes.get(`${s}mid`)!, materials.models, lists.mid[i]!, table.count, `plants:${s}:mid`);
    });
    const cards = quads();
    cleanup.push(() => cards.forEach((g) => g.dispose()));
    add(cards[0]!, materials.pictures, lists.far, table.count, 'plants:far');

    const casters = new InstanceList();
    const shade = new Batch(cards[1]!, materials.shadows, casters, table.count, 'plants:shadows');
    cleanup.push(() => shade.dispose());
    let close = 0;
    const frame = { shadowDraws: 0, shadowTriangles: 0 };
    // Into the sun's nearest shadow maps only: further out, the dark bark under a shrub does it.
    shade.mesh.castShadow = plan.shadow > 0;
    shade.mesh.customDepthMaterial = materials.shadows;
    shade.mesh.onBeforeRender = () => {
      shade.mesh.geometry.instanceCount = 0;
    };
    shade.mesh.onBeforeShadow = (_r, _o, _c, shadowCamera) => {
      const half = (shadowCamera as unknown as OrthographicCamera).right ?? 200;
      const n = half < 12 ? close : half < plan.shadow * 1.4 ? casters.count : 0;
      shade.mesh.geometry.instanceCount = n;
      if (n > 0) {
        frame.shadowDraws++;
        frame.shadowTriangles += n * 4;
      }
    };
    if (plan.shadow > 0) root.add(shade.mesh);

    const sheet = new BarkSheet(file.mulch, table, materials.bark, plan.bark, heightAt);
    root.add(sheet.mesh);
    cleanup.push(() => sheet.dispose());
    const walls = file.walls?.length && concrete.value ? createWalls(file.walls, concrete.value, heightAt) : null;
    if (walls) {
      root.add(walls.mesh);
      cleanup.push(() => walls.dispose());
    }
    const eye = app.camera.getWorldPosition(new Vector3());
    while (!gone && !sheet.prepare(eye.x, eye.z, 4)) await rest();
    if (gone) return;

    const picker = new PlantPicker(table, { near: SHAPES.map((s) => manifest.shapes[s].triangles[0]), mid: SHAPES.map((s) => manifest.shapes[s].triangles[1]) }, plan);

    // ---------- every frame ----------
    const frustum = new Frustum();
    const planes = new Float32Array(24);
    const before = new Float32Array(24);
    const vp = new Matrix4();
    const at = new Vector3();
    const last = new Vector3(Number.NaN, 0, 0);
    const shadeAt = new Vector3(Number.NaN, 0, 0);
    const findSun = sunFinder(app);
    let fresh = true;

    // The ground track may finish after this system: then stand on its ground.
    if (!currentGround()) {
      void whenGround().then(async () => {
        await footings(table, heightAt, () => gone);
        if (gone) return;
        const again = plantTexels(table);
        texels.data.set(again.data);
        setFrame(uniforms, again.frame);
        places.needsUpdate = true;
        picker.settle();
        sheet.reset();
        walls?.stand();
        fresh = true;
      });
    }

    run = (dt) => {
      stats.shadowDraws = frame.shadowDraws;
      stats.shadowTriangles = frame.shadowTriangles;
      frame.shadowDraws = frame.shadowTriangles = 0;
      findSun(uniforms.uSun.value);
      const cam = app.camera;
      cam.updateMatrixWorld();
      at.setFromMatrixPosition(cam.matrixWorld);
      readPlanes(cam, vp, frustum, planes);
      const jump = fresh || !(at.distanceTo(last) < Math.max(2, 60 * dt));
      if (jump) stats.peakDraws = stats.peakTriangles = 0;
      const place = [at.x, at.y, at.z] as const;
      if (jump || at.distanceTo(last) > 0 || planes.some((v, i) => v !== before[i]) || picker.scale !== stats.scale) {
        stats.scale = picker.scale;
        picker.pick(place, planes, jump, lists, dt);
        before.set(planes);
        uniforms.uPlEdge.value.set(plan.cover * picker.scale, plan.bark, 0);
      }
      last.copy(at);
      sheet.update(place, planes);
      if (plan.shadow > 0 && (fresh || !(Math.hypot(at.x - shadeAt.x, at.z - shadeAt.z) < 2))) {
        shadeAt.copy(at);
        close = picker.shadows(at.x, at.z, 15, casters);
        shade.sync();
        shade.mesh.visible = casters.count > 0;
      }
      fresh = false;
      let draws = (sheet.mesh.visible ? 1 : 0) + (walls ? 1 : 0);
      for (const b of batches) {
        b.sync();
        if (b.list.count > 0) draws++;
      }
      Object.assign(stats, picker.drawn);
      stats.barkTriangles = sheet.triangles;
      stats.draws = draws + stats.shadowDraws;
      stats.triangles = picker.triangles + sheet.triangles + stats.shadowTriangles + (walls?.triangles ?? 0);
      stats.peakDraws = Math.max(stats.peakDraws, stats.draws);
      stats.peakTriangles = Math.max(stats.peakTriangles, stats.triangles);
    };
    run(0);
  }

  return {
    id: 'plants',
    root,
    async init(ctx: GameContext) {
      ctx.scene.add(root);
      cleanup.push(() => root.removeFromParent());
      const app = ctx as AppContext;
      const numbers = (globalThis as { __stats?: Record<string, unknown> }).__stats;
      if (numbers) numbers.plants = stats;
      await app.track(start(app));
    },
    update(dt) {
      advanceWind(dt, root);
      run?.(dt);
    },
    stats: () => ({ ...stats }),
    dispose() {
      gone = true;
      run = null;
      releaseWind(root);
      for (const f of cleanup.splice(0).reverse()) f();
    },
  };
}

const rest = () => new Promise<void>((resolve) => setTimeout(resolve));

/** Ground under every plant, a few milliseconds at a time. On a slope a plant stands a little lower than its middle. */
async function footings(t: PlantTable, heightAt: (x: number, z: number) => number, stop: () => boolean): Promise<void> {
  let until = performance.now() + 4;
  for (let i = 0; i < t.count; i++) {
    const x = t.x[i]!;
    const z = t.z[i]!;
    const r = Math.min(0.4, t.w[i]! * 0.35);
    const here = heightAt(x, z);
    const low = Math.min(heightAt(x + r, z), heightAt(x - r, z), heightAt(x, z + r), heightAt(x, z - r));
    t.y[i] = Math.max(here - 0.08, Math.min(here, low)) - 0.01;
    if ((i & 63) === 63 && performance.now() > until) {
      await rest();
      if (stop()) return;
      until = performance.now() + 4;
    }
  }
}

/** Every mesh of plants.glb by name, without the colon that three takes out of names. */
async function loadShapes(app: AppContext): Promise<Map<string, BufferGeometry>> {
  const path = `${MODELS}plants.glb`;
  const [{ parseGLB }, file] = await Promise.all([import('../../app/gltf'), app.assets.buffer(path)]);
  const scene = await parseGLB(file, app.renderer, app.assets.url(MODELS));
  const out = new Map<string, BufferGeometry>();
  scene.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    out.set(mesh.name.replace(':', ''), mesh.geometry);
    for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) m.dispose();
  });
  const lost = SHAPES.flatMap((s) => [`${s}near`, `${s}mid`]).filter((n) => !out.has(n));
  if (lost.length > 0) throw new Error(`${path} has no ${lost.join(', ')}`);
  return out;
}

/** A card for distant shrubs, and two for shadows (the second is the top of a hedge). x -1..1, y 0..1, z = which one. */
function quads(): BufferGeometry[] {
  return [1, 2].map((n) => {
    const p: number[] = [];
    const index: number[] = [];
    for (let k = 0; k < n; k++) {
      p.push(-1, 0, k, 1, 0, k, -1, 1, k, 1, 1, k);
      index.push(...[0, 1, 2, 2, 1, 3].map((v) => v + k * 4));
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3));
    g.setIndex(index);
    return g;
  });
}
