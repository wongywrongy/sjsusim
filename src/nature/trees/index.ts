/**
 * The trees of the campus and its streets. One system for src/app/systems.ts:
 *
 *   () => import('../nature/trees'),
 *
 * Every tree stands where public/data/trees.json says, with the height and crown measured there. See README.md.
 *   placement.ts   which model stands where, and how it is stretched
 *   lod.ts         which detail level each tree gets, within a triangle budget
 *   batches.ts     instanced meshes and data textures
 *   material.ts    how leaves, bark and distant trees are lit
 *   assets.ts      loading
 */
import { Frustum, Group, Matrix4, type OrthographicCamera, Vector3 } from 'three';
import type { AreaFeature, GameContext, GameSystem, Manifest, PathFeature, QualityLevel, TreeRecord, XZ } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { currentGround, whenGround } from '../ground/current';
import { advanceWind, releaseWind } from '../wind';
import { casters as shadowCasters } from '../../stream/shadow';
import { Walks, Walls } from './around';
import { LoadQueue, loadModel, MODELS, pictureFiles, PictureLoader, PictureStack, shadeFiles, sheetFile, TEXTURES, type TreeManifest, type TreeVariant } from './assets';
import { Batch, cardShape, treeTexels, variantTexels, viewShape } from './batches';
import { readPlanes, sunFinder } from './frame';
import { FAR, InstanceList, type LevelSettings, LevelPicker, MID, NEAR } from './lod';
import { createTreeMaterials, FIRST_FLECKS, type TreeMaterials, type TreeUniforms } from './material';
import { insideRing, type PlacedTree, type Placement, placeTrees } from './placement';

export { KINDS, type Kind, type PlacedTree, type VariantSize } from './placement';
export type { TreeVariant } from './assets';

interface QualityPlan extends LevelSettings {
  /** Endings of the picture files to load: color of leaves and bark, their light data, distant trees, their light data, shadows. */
  files: [color: '' | '_1024' | '_256', data: '' | '_512' | '_256', far: '' | '_1024', farData: '' | '_512', shade: '' | '_1024'];
  /** Which of the three models are the near and the middle one: 0 close, 1 near, 2 middle. */
  models: [near: 0 | 1, mid: 1 | 2];
  /** Near models kept in memory. */
  keep: number;
}

/**
 * Limits per picture. Medium: 285,000 triangles for all trees. High is for strong graphics cards: the richest models
 * near the eye, and the near models of medium in the middle distance.
 */
export const PLANS: Record<QualityLevel, QualityPlan> = {
  low: { triangles: 62_000, near: 0, mid: 5, midRange: [16, 70], reach: 1500, files: ['_256', '_256', '_1024', '_512', '_1024'], models: [1, 2], keep: 0 },
  medium: { triangles: 280_000, near: 34, mid: 11, midRange: [45, 200], reach: 3000, files: ['_1024', '_512', '_1024', '_512', ''], models: [1, 2], keep: 14 },
  high: { triangles: 2_200_000, near: 48, mid: 11, midRange: [70, 220], reach: 4000, files: ['', '', '', '', ''], models: [0, 1], keep: 40 },
};

export interface TreeOptions {
  /** Stand these trees instead of the mapped ones. For lab pages. */
  place?: (variants: readonly TreeVariant[], ctx: GameContext) => PlacedTree[];
  /** The trees of the first build. Default: ?trees=old in the address. */
  old?: boolean;
  /** Change the limits of a quality level. For lab pages and tests. */
  plan?: Partial<QualityPlan>;
}

export interface TreeStats {
  trees: number;
  kinds: Placement['kinds'];
  /** Records whose size was brought into the range of their species; trees stretched far from their model. */
  adjusted: number;
  stretched: number;
  /** Crowns moved or narrowed for a wall, and records inside a building, which are not drawn. */
  leaning: number;
  inside: number;
  /** The last picture, shadows included. */
  draws: number;
  triangles: number;
  shadowDraws: number;
  shadowTriangles: number;
  /** Most in one picture since the last jump of the camera (cached shadow maps are redrawn only now and then). */
  peakDraws: number;
  peakTriangles: number;
  near: number;
  mid: number;
  far: number;
  /** 1 = every tree at the detail it should have, less = the triangle limit is pulling detail in. */
  scale: number;
  textureMB: number;
  geometryMB: number;
  downloadMB: number;
}

export interface TreeSystem extends GameSystem {
  stats(): TreeStats;
  /** Everything drawn by this system. */
  readonly root: Group;
  /** Lab only: draw every tree at one level (NEAR, MID, FAR), null = back to normal. */
  force(level: number | null): void;
  /** Where tree i changes its level, see LevelPicker. */
  changes(i: number): { far: number; near: number };
}

interface Model {
  state: 'none' | 'loading' | 'ready' | 'missing';
  batch: Batch | null;
  bytes: number;
  /** Seconds since a tree needed it. */
  idle: number;
}

/** Tallest tree that throws a shadow, meters. */
const TALLEST = 36;
/** Meters the camera moves before the list of shadow casters is made again. */
const SHADOW_STEP = 4;
const MB = 1e6;

export function createTreeSystem(options: TreeOptions = {}): TreeSystem {
  const root = new Group();
  root.name = 'trees';
  const uniforms: TreeUniforms = {
    uTrees: { value: null }, uVariants: { value: null }, uColor: { value: null }, uData: { value: null }, uFar: { value: null }, uFarVis: { value: null }, uShade: { value: null }, uViews: { value: null }, uViewsData: { value: null }, uSun: { value: new Vector3(0.3, 0.8, 0.5).normalize() },
  };
  let forced: number | null = null;
  let pickerOf: LevelPicker | null = null;
  let gone = false;
  let run: ((dt: number, ctx: GameContext) => void) | null = null;
  const cleanup: (() => void)[] = [];
  const stats: TreeStats = {
    trees: 0, kinds: {}, adjusted: 0, stretched: 0, leaning: 0, inside: 0, draws: 0, triangles: 0, shadowDraws: 0, shadowTriangles: 0, peakDraws: 0, peakTriangles: 0, near: 0, mid: 0, far: 0, scale: 1, textureMB: 0, geometryMB: 0, downloadMB: 0,
  };
  root.userData.stats = stats; // for the QA tools: the running game keeps its tree system to itself

  async function start(app: AppContext): Promise<void> {
    const { assets, renderer } = app;
    const plan: QualityPlan = { ...PLANS[app.quality], ...options.plan };
    if (!assets.has(`${MODELS}trees.json`)) {
      console.warn(`[trees] public/${MODELS}trees.json is missing: no trees. Build them with: node tools/blender.mjs blender/nature/trees/build.py`);
      return;
    }
    // ?trees=old: everything as first built, to compare. (Trunks stop a body where the new trees stand, in both.)
    // ?trees=trial: trees still being worked on, from pack_new.mjs --trial; only where those files exist.
    const asked = options.old ? 'old' : options.old === undefined ? new URLSearchParams(globalThis.location?.search ?? '').get('trees') : null;
    const list = (asked === 'old' || asked === 'trial') && assets.has(`${MODELS}${asked}.json`) ? asked : 'trees';
    const manifest = await assets.json<TreeManifest>(`${MODELS}${list}.json`);
    const { trees, ...found } = options.place ? { trees: options.place(manifest.variants, app), kinds: {}, adjusted: 0, stretched: 0, leaning: 0, inside: 0 } : await mapped(app, manifest.variants);
    if (gone || trees.length === 0) return;
    Object.assign(stats, found, { trees: trees.length });

    // ---------- the trees and the level picker ----------
    const count = trees.length;
    const pull = (f: (t: PlacedTree) => number) => Float32Array.from(trees, f);
    const variant = Uint16Array.from(trees, (t) => t.variant);
    const picker = new LevelPicker(
      { count, x: pull((t) => t.x), y: pull((t) => t.y), z: pull((t) => t.z), height: pull((t) => t.height), radius: pull((t) => t.radius), base: pull((t) => t.base), variant },
      manifest.variants.map((v) => ({ near: v.triangles[plan.models[0]], mid: v.triangles[plan.models[1]] })),
      4,
      plan,
    );
    pickerOf = picker;
    const uses = new Uint32Array(manifest.variants.length);
    for (const v of variant) uses[v]!++;
    const used = manifest.variants.map((_, i) => i).filter((i) => uses[i]! > 0);

    const places = (uniforms.uTrees.value = treeTexels(trees, manifest));
    // The ground track may finish after this system: then stand on its ground.
    if (!options.place && !currentGround()) {
      void whenGround().then(() => {
        if (gone) return;
        trees.forEach((t, i) => {
          const y = footing(app, t.x, t.z);
          picker.trees.y[i] = y;
          (places.image.data as Float32Array)[i * 16 + 1] = y;
        });
        places.needsUpdate = true;
        picker.reset();
      });
    }
    uniforms.uVariants.value = variantTexels(manifest);
    const smooth = (renderer.getContextAttributes()?.antialias ?? false) === true;
    const materials: TreeMaterials = createTreeMaterials(uniforms, smooth, manifest.views && { level: manifest.views.level, raised: manifest.views.raised, anisotropy: app.settings.anisotropy }, manifest.flecks);
    cleanup.push(() => {
      uniforms.uTrees.value?.dispose();
      uniforms.uVariants.value?.dispose();
      materials.dispose();
    });

    // ---------- meshes ----------
    const lists = [NEAR, MID].map(() => manifest.variants.map(() => new InstanceList()));
    const farList = new InstanceList();
    const models: Model[][] = [NEAR, MID].map(() => manifest.variants.map(() => ({ state: 'none', batch: null, bytes: 0, idle: 0 })));
    const card = cardShape();
    const pictures = new Batch(card, materials.pictures, farList, count, 'trees:far');
    pictures.mesh.receiveShadow = true;
    root.add(pictures.mesh);
    cleanup.push(() => pictures.dispose());

    const views = manifest.views && materials.views ? { list: new InstanceList(), has: (v: number) => manifest.variants[v]!.view !== undefined } : undefined;
    const sides = views && new Batch(viewShape(), materials.views!, views.list, count, 'trees:views');
    if (sides) {
      sides.mesh.receiveShadow = true;
      root.add(sides.mesh);
      cleanup.push(() => sides.dispose());
    }

    const casters = new InstanceList();
    const distances: number[] = [];
    const shade = new Batch(card, materials.shadows, casters, count, 'trees:shadows');
    /** Counted while the shadow maps and the picture are drawn; added up at the start of the next frame. */
    const frame = { draws: 0, triangles: 0, shadowDraws: 0, shadowTriangles: 0 };
    let shadeSeen = -1;
    let shadeShown = false;
    // Drawn into the sun's shadow maps only. Each map gets the nearest trees, as many as can reach it.
    shade.mesh.castShadow = true;
    shade.mesh.customDepthMaterial = materials.shadows;
    shade.mesh.onBeforeRender = () => {
      shade.mesh.geometry.instanceCount = 0;
    };
    shade.mesh.onBeforeShadow = (_r, _o, _c, shadowCamera) => {
      const cam = shadowCamera as unknown as OrthographicCamera;
      const low = Math.max(0.08, uniforms.uSun.value.y);
      const reach = (cam.right ?? 200) * 1.56 + 8 + SHADOW_STEP + Math.min(420, TALLEST * Math.sqrt(1 / (low * low) - 1));
      let n = distances.length;
      if (n > 0 && distances[n - 1]! > reach) {
        let lo = 0;
        while (lo < n) {
          const m = (lo + n) >> 1;
          if (distances[m]! > reach) n = m;
          else lo = m + 1;
        }
      }
      shade.mesh.geometry.instanceCount = n;
      if (n > 0) {
        frame.shadowDraws++;
        frame.shadowTriangles += n * 4;
      }
    };
    root.add(shade.mesh);
    cleanup.push(() => shade.dispose());

    // ---------- loading ----------
    const loader = new PictureLoader(assets, renderer);
    const queue = new LoadQueue(6);
    let open = true;
    const closeLoader = () => {
      if (open) loader.close();
      open = false;
    };
    cleanup.push(() => {
      queue.close();
      closeLoader();
    });
    const layers = manifest.leaf.sheets.length + manifest.bark.sheets.length;
    const aniso = app.settings.anisotropy;
    const stacks = {
      color: new PictureStack(layers, { color: true, repeat: true, anisotropy: aniso, name: 'color' }),
      data: new PictureStack(layers, { color: false, repeat: true, anisotropy: Math.min(aniso, 2), name: 'light' }),
      far: new PictureStack(pictureFiles(manifest.far), { color: true, repeat: false, anisotropy: 1, name: 'far' }),
      farVis: new PictureStack(pictureFiles(manifest.far), { color: false, repeat: false, anisotropy: 1, name: 'far light' }),
      shade: new PictureStack(shadeFiles(manifest.far), { color: false, repeat: false, anisotropy: 1, name: 'shade' }),
      ...(manifest.views && {
        views: new PictureStack(manifest.views.files.length, { color: true, repeat: false, anisotropy: 1, name: 'views' }),
        viewsData: new PictureStack(manifest.views.files.length, { color: false, repeat: false, anisotropy: 1, name: 'views light' }),
      }),
    };
    cleanup.push(() => {
      for (const s of Object.values(stacks)) s.dispose();
    });
    const failed = (what: string) => (e: unknown) => {
      if (!gone) console.error(`[trees] ${what} could not be loaded:`, e);
    };
    const picture = (urgency: number, file: string, stack: PictureStack, layer: number) =>
      queue.add(urgency, async () => {
        const t = await loader.load(`${TEXTURES}${file}.ktx2`);
        if (!gone) stack.put(layer, t);
        t.dispose();
        stats.downloadMB += assets.size(`${TEXTURES}${file}.ktx2`) / MB;
      });
    const model = (level: typeof NEAR | typeof MID, v: number, urgency: number): Promise<void> => {
      const m = models[level]![v]!;
      m.state = 'loading';
      m.idle = 0;
      const file = `${MODELS}${manifest.variants[v]!.name}${['', '_near', '_lod1'][plan.models[level === NEAR ? 0 : 1]]}.glb`;
      return queue
        .add(urgency, () => loadModel(assets, renderer, file))
        .then(({ geometry, bytes, download }) => {
          if (gone) return geometry.dispose();
          m.batch = new Batch(geometry, materials.models, lists[level]![v]!, uses[v]!, `trees:${manifest.variants[v]!.name}:${level === NEAR ? 'near' : 'mid'}`);
          m.batch.mesh.receiveShadow = true;
          m.bytes = bytes;
          m.state = 'ready';
          stats.geometryMB += bytes / MB;
          stats.downloadMB += download / MB;
          root.add(m.batch.mesh);
        })
        .catch((e: unknown) => {
          m.state = 'missing';
          failed(file)(e);
        });
    };

    // 1. Pictures of distant trees: with those, every tree is there at once.
    const first: Promise<void>[] = [];
    const pages = manifest.far.folder ?? '';
    for (let p = 0; p < pictureFiles(manifest.far); p++) first.push(picture(0, `${pages}far_${p}${plan.files[2]}`, stacks.far, p), picture(0.5, `${pages}far_${p}_vis${plan.files[3]}`, stacks.farVis, p));
    for (let p = 0; p < shadeFiles(manifest.far); p++) first.push(picture(0.6, `${pages}shade_${p}${plan.files[4]}`, stacks.shade, p));
    manifest.views?.files.forEach((f, i) => first.push(picture(0, `${f}${plan.files[2]}`, stacks.views!, i), picture(0.5, `${f}_data${plan.files[3]}`, stacks.viewsData!, i)));
    let farReady = false;
    // A picture that is lost for good leaves its own trees blank, not all of them.
    const each = (list: Promise<void>[], what: string) => Promise.all(list.map((p) => p.catch(failed(what))));
    const step1 = each(first, 'a picture of distant trees').then(() => {
      if (Object.entries(stacks).some(([k, s]) => k !== 'color' && k !== 'data' && !s.texture)) return;
      uniforms.uFar.value = stacks.far.texture;
      uniforms.uFarVis.value = stacks.farVis.texture;
      uniforms.uShade.value = stacks.shade.texture;
      uniforms.uViews.value = stacks.views?.texture ?? null;
      uniforms.uViewsData.value = stacks.viewsData?.texture ?? null;
      farReady = true;
    });
    // 2. Leaves and bark, then the middle models of whatever stands closest. The leaves that are
    //    also the pattern of light under any crown are always needed.
    const [fleck, fleck2] = manifest.flecks ?? FIRST_FLECKS;
    const wanted = new Set<number>([fleck, fleck2]);
    for (const v of used) wanted.add(manifest.variants[v]!.leaf).add(manifest.variants[v]!.leaf2 ?? manifest.variants[v]!.leaf).add(manifest.leaf.sheets.length + manifest.variants[v]!.bark).add(manifest.leaf.sheets.length + manifest.variants[v]!.bark2);
    const surfaces: Promise<void>[] = [];
    for (const layer of [...wanted].sort((a, b) => a - b)) {
      const leaves = manifest.leaf.sheets.length;
      const file = (end: string) => (layer < leaves ? sheetFile('leaf', manifest.leaf.sheets[layer]!, end) : sheetFile('bark', manifest.bark.sheets[layer - leaves]!, end));
      surfaces.push(picture(1, file(plan.files[0]), stacks.color, layer), picture(1.5, file(`_data${plan.files[1]}`), stacks.data, layer));
    }
    let leavesReady = false;
    const step2 = each(surfaces, 'leaves or bark').then(() => {
      if (!stacks.color.texture || !stacks.data.texture) return;
      uniforms.uColor.value = stacks.color.texture;
      uniforms.uData.value = stacks.data.texture;
      leavesReady = true;
    });
    const eye = app.camera.getWorldPosition(new Vector3());
    const closest = new Map<number, number>();
    for (const t of trees) closest.set(t.variant, Math.min(closest.get(t.variant) ?? Infinity, Math.hypot(t.x - eye.x, t.z - eye.z)));
    const step3 = plan.mid > 0 ? used.map((v) => model(MID, v, 2 + Math.min(0.9, closest.get(v)! / 1000))) : [];
    void app.track(
      Promise.all([step1, step2, ...step3]).then(() => {
        closeLoader();
        stats.textureMB = (Object.values(stacks).reduce((n, s) => n + s.bytes, 0) + uniforms.uTrees.value!.image.data!.byteLength + uniforms.uVariants.value!.image.data!.byteLength) / MB;
      }),
    );

    // ---------- every frame ----------
    const frustum = new Frustum();
    const planes = new Float32Array(24);
    const vp = new Matrix4();
    const at = new Vector3();
    const ahead = new Vector3();
    const lastAt = new Vector3(Number.NaN, 0, 0);
    const lastAhead = new Vector3();
    const shadeAt = new Vector3(Number.NaN, 0, 0);
    const findSun = sunFinder(app);
    let settle: (() => void) | null = null;
    const ready = (v: number, level: typeof NEAR | typeof MID) => leavesReady && models[level]![v]!.state === 'ready';

    const addUp = () => {
      stats.shadowDraws = frame.shadowDraws;
      stats.shadowTriangles = frame.shadowTriangles;
      stats.draws = frame.draws + frame.shadowDraws;
      stats.triangles = frame.triangles + frame.shadowTriangles;
      stats.peakDraws = Math.max(stats.peakDraws, stats.draws);
      stats.peakTriangles = Math.max(stats.peakTriangles, stats.triangles);
      frame.shadowDraws = frame.shadowTriangles = 0;
    };

    run = (dt) => {
      if (!farReady) return;
      addUp();
      findSun(uniforms.uSun.value);
      const cam = app.camera;
      cam.updateMatrixWorld();
      at.setFromMatrixPosition(cam.matrixWorld);
      cam.getWorldDirection(ahead);
      // A jump (teleport, a new view) shows the right picture at once; only real movement fades.
      if (!(at.distanceTo(lastAt) < Math.max(2, 60 * dt)) || ahead.dot(lastAhead) < 0.8) {
        picker.reset();
        stats.peakDraws = stats.peakTriangles = 0;
      }
      lastAt.copy(at);
      lastAhead.copy(ahead);
      readPlanes(cam, vp, frustum, planes);
      if (picker.force !== forced) picker.reset();
      picker.force = forced;
      picker.pick([at.x, at.y, at.z], planes, dt, ready, lists[NEAR]!, lists[MID]!, farList, views);

      // Near models are big: fetch them on the way to a tree, drop the ones left behind.
      let loaded = 0;
      let loading = 0;
      for (const v of used) {
        const m = models[NEAR]![v]!;
        const c = picker.closest[v]!;
        if (m.state === 'none' && (forced === NEAR ? c < 60 : c < 1.35 && plan.keep > 0)) {
          void app.track(model(NEAR, v, 1.8 + 0.1 * Math.min(1, c)));  // it fades in; no reset here, that would cut every other fade short
        }
        if (m.state === 'loading') loading++;
        if (m.state !== 'ready') continue;
        loaded++;
        m.idle = c < 1.5 ? 0 : m.idle + dt;
      }
      if (loaded > plan.keep) {
        let oldest = -1;
        for (const v of used) {
          const m = models[NEAR]![v]!;
          if (m.state === 'ready' && m.idle > 10 && (oldest < 0 || m.idle > models[NEAR]![oldest]!.idle)) oldest = v;
        }
        if (oldest >= 0) {
          const m = models[NEAR]![oldest]!;
          m.batch!.dispose();
          stats.geometryMB -= m.bytes / MB;
          models[NEAR]![oldest] = { state: 'none', batch: null, bytes: 0, idle: 0 };
        }
      }

      // Who throws shadows into view: by distance, so each shadow map can take a prefix of the list.
      if (!(Math.hypot(at.x - shadeAt.x, at.z - shadeAt.z) < SHADOW_STEP)) {
        shadeAt.copy(at);
        picker.around(at.x, at.z, app.settings.shadowDistance * 1.6 + 420, casters, distances);
      }
      if (shadeSeen !== casters.version) {
        shadeSeen = casters.version;
        shade.sync();
        // The light keeps its shadow maps. Trees never move, and every map takes in more of them than can reach it, so
        // walking on changes nothing; only trees that were not there before do.
        const shown = casters.count > 0;
        if (shown !== shadeShown) shadowCasters.version++;
        shade.mesh.visible = shadeShown = shown;
      }

      let draws = 0;
      const show = (b: Batch | null) => {
        if (!b) return 0;
        b.sync();
        if (b.list.count > 0) draws++;
        return b.list.count;
      };
      stats.near = stats.mid = 0;
      for (const v of used) {
        stats.near += show(models[NEAR]![v]!.batch);
        stats.mid += show(models[MID]![v]!.batch);
      }
      stats.far = show(pictures) + show(sides ?? null);
      stats.scale = picker.scale;
      frame.draws = draws;
      frame.triangles = picker.triangles;

      // Screenshot tools wait until nothing is half faded.
      const busy = picker.fading > 0 || loading > 0;
      if (busy && !settle) void app.track(new Promise<void>((resolve) => (settle = resolve)));
      else if (!busy && settle) {
        settle();
        settle = null;
      }
    };
    cleanup.push(() => settle?.());
  }

  return {
    id: 'trees',
    root,
    async init(ctx) {
      ctx.scene.add(root);
      cleanup.push(() => root.removeFromParent());
      await start(ctx as AppContext);
    },
    update(dt, ctx) {
      advanceWind(dt, root);
      run?.(dt, ctx);
    },
    changes: (i) => pickerOf?.changes(i) ?? { far: 0, near: 0 },
    force(level) {
      forced = level;
    },
    stats: () => ({ ...stats, kinds: { ...stats.kinds } }),
    dispose() {
      gone = true;
      run = null;
      releaseWind(root);
      for (const f of cleanup.splice(0).reverse()) f();
    },
  };
}

/** The mapped trees, on the drawn ground. */
async function mapped(app: AppContext, variants: readonly TreeVariant[]): Promise<Placement> {
  const none: Placement = { trees: [], kinds: {}, adjusted: 0, stretched: 0, leaning: 0, inside: 0 };
  if (!app.assets.has('data/trees.json')) {
    console.warn('[trees] public/data/trees.json is missing: no trees.');
    return none;
  }
  const maybe = <T>(path: string) => (app.assets.has(path) ? app.assets.json<T>(path).catch(() => null) : Promise.resolve(null));
  const [file, areas, paths, town] = await Promise.all([
    app.assets.json<TreeRecord[]>('data/trees.json'),
    maybe<AreaFeature[]>('data/areas.json'),
    maybe<PathFeature[]>('data/paths.json'),
    maybe<Manifest>('data/manifest.json'),
  ]);
  const records = Array.isArray(file) ? file : [];
  const ring: readonly XZ[] | undefined = areas?.find((a) => a.kind === 'campus')?.polygon.outer;
  return placeTrees(records, variants, { walls: new Walls(town?.buildings ?? []), walks: new Walks(areas ?? [], paths ?? []), groundAt: (x, z) => footing(app, x, z), ...(ring && { onCampus: (x: number, z: number) => insideRing(ring, x, z) }) });
}

/** Height of the drawn ground at a trunk; on a slope, of its lower side. */
function footing(app: AppContext, x: number, z: number): number {
  const ground = currentGround();
  const at = (dx: number, dz: number) => ground?.heightAt(x + dx, z + dz) ?? app.groundAt(x + dx, z + dz);
  const here = at(0, 0);
  // not further down than a step: next to a wall or a curb the tree stands on its own side
  const low = Math.min(at(0.3, 0), at(-0.3, 0), at(0, 0.3), at(0, -0.3));
  return Math.max(here - 0.15, Math.min(here, low));
}

export { FAR, MID, NEAR };
export const system: GameSystem = createTreeSystem();
export default system;
