/**
 * Sun, sky, shade, lamps and the picture itself. See README.md in this folder.
 *
 *   import { createLight } from '../light';        // src/app/systems.ts, FIRST in the list, in place of light-placeholder
 *   createLight()
 *
 * It lights every built-in three.js material in the scene; other tracks add no lights of their own.
 */
import { Color, CustomToneMapping, DirectionalLight, FogExp2, PCFShadowMap, type Object3D, type Scene, Vector2, type WebGLRenderer } from 'three';
import type { AreaFeature, GameContext, GameSystem, PathFeature, PointFeature, StructuresFile, TreeRecord } from '../../shared/types';
import type { AppContext } from '../app/context';
import { isStreetLight } from '../nature/lamps';
import { casters } from '../stream/shadow';
import { luminance } from './atmosphere';
import { installChunks } from './chunks';
import { type Daylight, daylightFrom } from './daylight';
import { type HeightMap, buildGroundColor, buildHeightMap, gridFor } from './heightmap';
import { LampView, shareLampTable } from './lamp-view';
import { FLOODS } from './floodlights';
import { type Door, type Lamp, PATH_LAMP, buildingLamps, builtUp, lampTable, placeLamps } from './lamps';
import { LightMaps } from './maps';
import { Ease, meterView } from './meter';
import { prepareModels, setStoreys } from './models';
import { LEVELS, type LightLevel, type LightOptions, optionsFromUrl } from './options';
import { Picture } from './picture';
import { SunShadow, closeShadows } from './shadows';
import { Sky } from './sky';
import { DEFAULT_DATE, type LocalDate, skyAtClock } from './solar';
import { starTable } from './stars';
import { MAX_CASCADES, U, placeholderEnvironment, setU } from './uniforms';

export type { LightOptions, LightLevel } from './options';
export type { Lamp } from './lamps';
export { Picture, type PictureOptions } from './picture';
export { prepareModel, prepareModels, setBaked, setEvening, setRooms } from './models';
export { sunTimes, skyAtClock, utcFromClock, isDaylightTime, today, DEFAULT_DATE } from './solar';

/** Light lost to haze per meter: a clear day with a little smog, about 25 km of visibility. */
const HAZE = [0.000119, 0.000158, 0.000229] as const;

export interface LightStats {
  /** Megabytes on the GPU: maps, shadow atlas, panorama, lamps. */
  textureMB: number;
  /** Shadow tiles drawn in the last frame. */
  shadowTiles: number;
  shadowTexels: number[];
  /** Full-screen passes the last sun move cost. They do not run while the sun stands still. */
  sunMovePasses: number;
  lamps: { mapped: number; guessed: number; mostPerCell: number };
  initMs: Record<string, number>;
  exposure: number;
  /** Stops the meter has added for this view. */
  metered: number;
  /** Megabytes of screen buffers of the picture chain; 0 when everything is drawn straight to the canvas. */
  screenMB: number;
}

export interface LightSystem extends GameSystem {
  /** All lamps, mapped and guessed. Filled when init has run. */
  lamps: Lamp[];
  /** What the light is right now. */
  daylight(): Daylight | null;
  setDate(date: LocalDate): void;
  /** The scene changed in a way the cached far shadows should show at once. */
  refreshShadows(): void;
  /** Extra stops on top of everything else, eased in over a second. For rooms: the meter knows nothing about interiors. */
  bias: number;
  stats(): LightStats;
}

async function list<T>(app: AppContext, path: string): Promise<T[]> {
  if (!app.assets?.has(path)) return [];
  try {
    const v = await app.assets.json<unknown>(path);
    return Array.isArray(v) ? (v as T[]) : [];
  } catch (e) {
    console.warn(`[light] ${path} could not be read (${(e as Error).message}); going on without it.`);
    return [];
  }
}

/** Stairs, terraces and railings around the buildings. The app shell reports a broken file; without it only outlines count. */
async function structuresOf(app: AppContext): Promise<StructuresFile['structures']> {
  if (!app.assets?.has('data/structures.json')) return [];
  return app.assets.json<StructuresFile>('data/structures.json').then((f) => f.structures ?? [], () => []);
}

export function createLight(given: LightOptions = {}): LightSystem {
  const url = typeof location === 'undefined' ? {} : optionsFromUrl(location.search);
  const o: LightOptions = { ...given, ...url, level: { ...given.level, ...url.level } };
  const lamps: Lamp[] = [];
  let date = o.date ?? DEFAULT_DATE;

  let level: LightLevel = LEVELS.medium;
  let scene: Scene | null = null;
  let renderer: WebGLRenderer | null = null;
  let map: HeightMap | null = null;
  let maps: LightMaps | null = null;
  let sky: Sky | null = null;
  let shadow: SunShadow | null = null;
  let sun: DirectionalLight | null = null;
  let view: LampView | null = null;
  let now: Daylight | null = null;
  let lampBytes = 0;
  let mostPerCell = 0;
  let hours = Number.NaN;
  let geometries = -1;
  let castersSeen = -1;
  let picture: Picture | null = null;
  let share: AppContext['renderScale'];
  let models: Object3D | null = null;
  let modelCheck = 0;
  let sideCheck = 0;
  let postsElsewhere = 0;
  const eased = new Ease(1.2);
  let metered = 0;
  let facing = { x: Number.NaN, y: 0, z: 0 };
  let before = { x: Number.NaN, y: 0, z: 0 };
  const fog = new FogExp2(0xffffff, 0.00031);
  const size = new Vector2();
  const initMs: Record<string, number> = {};

  /** Exposure follows the view: gently while walking and looking about, at once after a jump in place, hour or direction. */
  function meterFor(ctx: GameContext, dt: number, jumped: boolean): void {
    const e = ctx.camera.matrixWorld.elements;
    const f = { x: -e[8]!, y: -e[9]!, z: -e[10]! };
    const turned = f.x * facing.x + f.y * facing.y + f.z * facing.z < 0.75;
    facing = f;
    const tanY = Math.tan((ctx.camera.fov * Math.PI) / 360);
    if (o.adapt !== false && map && now) {
      const p = ctx.camera.position;
      const ev = meterView(map, now, { x: p.x, y: p.y, z: p.z, forward: [f.x, f.y, f.z], right: [e[0]!, e[1]!, e[2]!], up: [e[4]!, e[5]!, e[6]!], tanX: tanY * ctx.camera.aspect, tanY });
      if (ev !== null) metered = ev;
    } else metered = 0;
    const want = metered + system.bias;
    if (jumped || turned || !Number.isFinite(facing.x)) eased.jump(want);
    else eased.follow(want, dt);
  }

  /** New sun position: everything that depends on it and nothing else. */
  function setSun(ctx: GameContext): void {
    const state = skyAtClock(date, ctx.time.hours);
    const d = daylightFrom(state);
    now = d;
    const l = d.light.dir;
    const cosE = Math.max(0.02, Math.sqrt(Math.max(0, 1 - l.y * l.y)));
    setU(U.SUN, l.x, l.y, l.z, Math.max(0.02, l.y) / cosE);
    setU(U.SUN2, 0.00465 / cosE, cosE, 1, 1 / (2 * level.tile));
    for (let i = 0; i < 4; i++) {
      setU(U.UP + i, ...d.up[i]!, 0);
      setU(U.WALL + i, ...d.wall[i]!, 0);
      setU(U.BLOCKED + i, ...d.blocked[i]!, 0);
    }
    setU(U.GROUND, ...d.ground, d.neutral);
    const haze = o.off?.includes('haze') ? 0 : 1;
    setU(U.HAZE, HAZE[0] * haze, HAZE[1] * haze, HAZE[2] * haze, ctx.camera.far);
    setU(U.NIGHT, d.night, d.lamps, sky!.roughLevel, 0);

    // Clouds drift with the clock of the game, so the same hour always shows the same sky.
    const day = Date.UTC(date.year, date.month - 1, date.day) / 86_400_000;
    const km = (day % 97) * 7.3 + ctx.time.hours * 34;
    sky!.update(renderer!, d, HAZE, [-km * 0.94, -km * 0.34], (state.sidereal * Math.PI) / 180);
    maps!.updateFar(renderer!, l);
    maps!.updateGround(renderer!, d.light.color);

    sun!.color.setRGB(...d.light.color);
    sun!.position.set(l.x, l.y, l.z).multiplyScalar(100);
    sun!.updateMatrixWorld();
    shadow!.toLight.set(l.x, l.y, l.z);
    // For the few shaders that read three's fog themselves: about the color of the haze near the horizon.
    const e = d.wall.reduce((a, w) => [a[0]! + w[0], a[1]! + w[1], a[2]! + w[2]], [0, 0, 0]);
    fog.color = new Color(e[0]! / 4 / 1.57, e[1]! / 4 / 1.57, e[2]! / 4 / 1.57);
    ctx.time.night = d.night;
  }

  const system: LightSystem = {
    id: 'light',
    lamps,
    bias: 0,

    async init(ctx) {
      const app = ctx as AppContext;
      const t0 = performance.now();
      let t = t0;
      const lap = (name: string) => {
        const n = performance.now();
        initMs[name] = Math.round(n - t);
        t = n;
      };
      level = { ...LEVELS[ctx.quality], ...o.level };
      scene = ctx.scene;
      renderer = ctx.renderer;
      setStoreys(ctx.manifest.buildings);
      installChunks({ taps: level.taps, lamps: level.lamps, lampReach: level.lampReach, mirror: level.mirror, screenAO: level.corners > 0 });

      const nature = import('../nature').then((n) => n.loadLampLights(ctx)).catch(() => null);
      const [trees, areas, paths, points, doors, built, fromNature] = await Promise.all([list<TreeRecord>(app, 'data/trees.json'), list<AreaFeature>(app, 'data/areas.json'), list<PathFeature>(app, 'data/paths.json'), list<PointFeature>(app, 'data/points.json'), list<Door>(app, 'data/nav/doors.json'), structuresOf(app), nature]);
      lap('data');

      // The world is as big as its terrain. A larger one gets coarser cells instead of larger textures.
      const w = app.world?.bounds ?? { minX: -500, minZ: -500, maxX: 500, maxZ: 500 };
      const area = (w.maxX - w.minX) * (w.maxZ - w.minZ);
      const grow = Math.max(1, Math.sqrt(area / 1.5e6));
      map = buildHeightMap(gridFor(w, level.cell * grow), ctx.groundAt, ctx.manifest.buildings, trees);
      const paint = gridFor(w, level.paintCell * grow);
      lap('height map');
      maps = new LightMaps(map, { ...paint, rgba: buildGroundColor(paint, areas, paths) }, { volumeCell: level.volumeCell * grow, layers: level.layers, rays: level.rays });
      maps.share();
      lap('ground colors');

      const mapped = fromNature?.length
        ? fromNature
        : points.filter((p) => p.kind === 'street_lamp' && !isStreetLight(p)).map((p) => {
            const g = ctx.groundAt(p.x, p.z);
            return { id: p.id, x: p.x, y: g + PATH_LAMP.height, z: p.z, groundY: g };
          });
      const streetLights = points.filter((p) => (p.kind === 'street_light' || p.kind === 'street_lamp') && isStreetLight(p));
      lamps.push(...placeLamps({ mapped, streetLights, paths, areas, map, groundAt: ctx.groundAt, guess: o.guessLamps !== false, taken: builtUp(ctx.manifest.buildings, built) }));
      lamps.push(...buildingLamps(doors, FLOODS, ctx.groundAt));
      const lampsTable = lampTable(lamps, map, level.lamps);
      mostPerCell = lampsTable.most;
      lampBytes = lampsTable.data.byteLength;
      shareLampTable(lampsTable);
      lap('lamps');

      sky = new Sky({ size: level.sky, clouds: o.clouds ?? 1 }, starTable());
      sky.share();
      for (let i = 0; i < MAX_CASCADES; i++) setU(U.CASCADES + i * 4 + 3, 0, 0, 0, 0);
      const off = (k: 'ambient' | 'reflections' | 'far' | 'near') => (o.off?.includes(k) ? 0 : 1);
      setU(U.DEBUG, off('ambient'), off('reflections'), off('far'), off('near'));
      setU(U.BAKED, 1.36, 0.93, 0.5, 0);
      lap('sky tables');

      maps.buildVolume(renderer);
      lap('sky volume');

      sun = new DirectionalLight(0xffffff, 1);
      sun.name = 'light:sun';
      shadow = new SunShadow({ tile: level.tile, reach: level.cascades, live: level.live, refresh: level.refresh }, renderer, ctx.scene);
      (sun as { shadow: unknown }).shadow = shadow;
      sun.castShadow = true;
      ctx.scene.add(sun, sun.target, sky.dome);
      if (sky.stars) ctx.scene.add(sky.stars);

      view = new LampView(lamps, { ...level.posts, tile: level.tile });
      ctx.scene.add(view.group);

      ctx.scene.environment = placeholderEnvironment();
      ctx.scene.fog = fog;
      renderer.toneMapping = CustomToneMapping;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = PCFShadowMap;
      if (level.hdr || level.corners > 0) {
        picture = new Picture(renderer, ctx.scene, { samples: 4, corners: level.corners, glow: level.hdr ? 0.035 : 0, hdr: level.hdr });
        picture.share();
        picture.install();
        share = app.renderScale;
        if (share) share.handled = true;
      }
      setSun(ctx);
      hours = ctx.time.hours;
      system.update!(0, ctx); // so that a frame drawn while the other systems start is a proper one
      lap('first light');
      initMs.total = Math.round(performance.now() - t0);
    },

    update(dt, ctx) {
      if (!now || !renderer || !shadow || !view) return;
      const cam = ctx.camera;
      // The sun moves a quarter of a degree per minute: a step every 12 seconds of game time cannot be seen.
      const turned = Math.abs(ctx.time.hours - hours);
      let jumped = false;
      if (!(turned < 0.0033)) {
        setSun(ctx);
        jumped = !(turned < 0.02);
        hours = ctx.time.hours;
      }
      const l = now.sun;
      ctx.time.sunDir.set(l.x, l.y, l.z);
      ctx.time.night = now.night;

      if (picture) {
        picture.scale = share?.value ?? 1;
        picture.drawnSize(size);
      } else renderer.getDrawingBufferSize(size);
      const tv = Math.tan((cam.fov * Math.PI) / 360);
      setU(U.VIEW, 1 / size.x, 1 / size.y, tv * cam.aspect, tv);
      const p = cam.position;
      if (!(Math.hypot(p.x - before.x, p.y - before.y, p.z - before.z) <= 6)) jumped = true;
      before = { x: p.x, y: p.y, z: p.z };
      cam.updateMatrixWorld();
      meterFor(ctx, dt, jumped);
      renderer.toneMappingExposure = now.exposure * 2 ** (eased.value + (o.ev ?? 0));
      if (jumped) picture?.cut();

      // A jump needs new shadows at once; models that arrive, leave or change their level of detail can wait for their turn.
      if (jumped) shadow.invalidate();
      if (renderer.info.memory.geometries !== geometries || casters.version !== castersSeen) shadow.changed();
      castersSeen = casters.version;
      if (renderer.info.memory.geometries !== geometries || ++sideCheck % 120 === 0) closeShadows(ctx.scene);
      geometries = renderer.info.memory.geometries;
      shadow.prepare(cam);
      view.update(cam, now.lamps, size.y);
      sky!.setPixels(size.y);

      // Hand-made models come and go with streaming: look for new ones twice a second.
      if (++modelCheck % 30 === 1) {
        models = models?.parent ? models : (ctx.scene.getObjectByName('models') ?? null);
        if (models) prepareModels(models);
        // Mapped lamps have real models once the furniture is there: path lamps at once, street masts when they have been placed.
        const posts = ctx.scene.getObjectByName('nature:furniture');
        const masts = ((posts?.userData as { items?: Record<string, number> } | undefined)?.items?.street_light ?? 0) > 0;
        const elsewhere = posts ? (masts ? 2 : 1) : 0;
        if (elsewhere !== postsElsewhere) {
          postsElsewhere = elsewhere;
          view.drawnElsewhere(lamps.filter((l) => l.source === 'map' && (l.kind === 'path' || (masts && l.kind === 'street'))).map((l) => l.id));
        }
      }
    },

    daylight: () => now,
    setDate(d) {
      date = d;
      hours = Number.NaN;
    },
    refreshShadows: () => shadow?.changed(),
    stats: () => ({
      textureMB: Math.round(((maps?.bytes ?? 0) + (shadow?.bytes ?? 0) + (sky?.bytes ?? 0) + lampBytes) / 1e4) / 100,
      shadowTiles: shadow?.drawn ?? 0,
      shadowTexels: shadow?.texels() ?? [],
      sunMovePasses: (maps?.passes ?? 0) + 1,
      lamps: { mapped: lamps.filter((l) => l.source === 'map').length, guessed: lamps.filter((l) => l.source === 'guess').length, mostPerCell },
      initMs,
      exposure: renderer?.toneMappingExposure ?? 0,
      metered: Math.round(metered * 100) / 100,
      screenMB: Math.round(picture?.megabytes ?? 0),
    }),

    dispose() {
      picture?.dispose();
      picture = null;
      if (share) share.handled = false;
      sun?.removeFromParent();
      sun?.target.removeFromParent();
      sky?.dome.removeFromParent();
      sky?.stars?.removeFromParent();
      shadow?.dispose();
      view?.dispose();
      sky?.dispose();
      maps?.dispose();
      if (scene) {
        scene.environment = null;
        if (scene.fog === fog) scene.fog = null;
      }
      scene = null;
      now = null;
    },
  };
  return system;
}

/** For tests and tools: how bright a color is. */
export { luminance };

export default createLight;
