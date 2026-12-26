/**
 * Start the game. One entry point for the real page (main.ts) and for lab pages:
 *
 *   import { startApp } from '../../src/app/start';
 *   const game = await startApp({ replace: { 'light-placeholder': myLight }, add: [myDebugSystem] });
 *
 *   1. renderer and UI            2. asset index, manifest, terrain, props (or the flat fallback)
 *   3. world: ground + collision  4. player start from the URL, the `view` option or the data's spawn
 *   5. systems: the list in systems.ts, changed by `replace` and `add`. Their code is fetched while the data loads.
 *   6. loop (loop.ts): input -> 60 Hz steps: player, then systems.step -> systems.update -> render -> stats
 *
 * `window.__ready` turns true after frames have been drawn with every tracked load settled.
 * `window.__stats` holds the last frame's renderer counts. `window.__game` is the handle this returns.
 */
import { DefaultLoadingManager, PerspectiveCamera, Scene, Vector3, type WebGLRenderer } from 'three';
import type { AreaFeature, GameSystem, HeroProp, Manifest, QualityLevel, TerrainMeta, TreeRecord } from '../../shared/types';
import { PlayerController } from '../player/controller';
import { PlayerInput } from '../player/input';
import type { PlantData, PlantSolid, TrunkVariant, Way } from '../player/plants';
import { createWorldQuery } from '../player/query';
import { checkStructures } from '../player/structures';
import { TextureTier, detailFrom, modelTextures } from './textures';
import { FIXED_DT, PLAYER } from '../player/state';
import { Assets } from './assets';
import { type Composition, composeSystems } from './compose';
import { type AppContext, PLACEHOLDER, QUALITY, type StepClock } from './context';
import { Gate } from './gate';
import { Heightfield } from './heightfield';
import { SystemRunner, connectSteps, runFrame, startSystems } from './loop';
import { type ViewParams, formatView, mergeView, parseParams } from './params';
import { checkProps, resolveModels, resolveProps } from './placements';
import { createRenderer, emptyStats, fitRenderer, readStats } from './renderer';
import { type RenderScale, decide, scaleMode, startState } from './resolution';
import { isDefaultSlot, isSlot } from './slots';
import { nightFactor, sunPosition, wrapHours } from './sun';
import { systems as defaultSystems } from './systems';
import { Compiler } from '../stream/compile';
import { settings as playerSettings } from '../ui/settings';
import { UI } from '../ui/ui';
import { cornerOn } from '../../shared/corner';
import { levelTreads } from '../nature/wear/steps';
import { DEFAULT_HOURS, type World, buildWorld, checkManifest } from './world';

export interface StartOptions extends Composition {
  /**
   * The view to start from when the URL does not give one, written like the query string:
   * `'pos=-22,56&look=20,2&time=18'`. The URL still wins, field by field, and so does every later goto().
   */
  view?: string;
}

/** `window.__game`, and what `startApp` resolves to. */
export interface Game {
  ctx: AppContext;
  controller: PlayerController;
  /** Ids of the running systems, in order. */
  systems: string[];
  /** Stand at (x, z) on the ground. */
  teleport(x: number, z: number): void;
  /** Compass yaw and pitch in degrees. */
  look(yawDeg: number, pitchDeg?: number): void;
  /** The same function as `ctx.setTime`: the one place the time of day is set. */
  setTime(hours: number): void;
  /** The query string that reproduces the current view. */
  view(): string;
  /**
   * Jump to a view written like the query string (`'pos=190,820,-60&look=0,-90&time=9'`). Resolves once it has been
   * drawn with nothing still loading, so a screenshot taken then shows it. Also `window.__view`.
   * A view is complete, as in the URL: what it leaves out goes back to the start value (the `view` option, then the
   * data's spawn at 13:30), not to what the last view had. So the picture is the one a page load with that query gives.
   */
  goto(query: string): Promise<void>;
  /** True while a tracked load is running or its result has not been drawn yet. Screenshot tools wait for false. */
  busy(): boolean;
}

// The first two are what tools/shot.mjs reads on any page, lab pages included, so they are typed loosely here:
// a lab that fills `window.__stats` with its own numbers needs no declaration of its own.
declare global {
  interface Window {
    __ready: boolean;
    /** The game puts a RenderStats (renderer.ts) here. */
    __stats: Record<string, unknown>;
    __game: Game;
    /** What `tools/shot.mjs --view` calls for each extra view. */
    __view: (query: string) => Promise<void>;
  }
}

const DEG = Math.PI / 180;
let started: Promise<Game> | null = null;

export function startApp(options: StartOptions = {}): Promise<Game> {
  if (started) {
    console.warn('[app] startApp was called again; the game is already running.');
    return started;
  }
  window.__ready = false;
  const url = parseParams(location.search);
  const home = options.view ? parseParams(`?${options.view.replace(/^\?/, '')}`) : null;
  for (const p of home?.problems ?? []) url.problems.push(`startApp view: ${p}`);
  const params = mergeView(url, home);
  const ui = new UI(params);
  for (const p of params.problems) console.warn(`[app] ${p}`);
  started = boot(options, params, home, ui).catch((e: unknown) => {
    console.error('[app] could not start:', e);
    ui.fatal(e instanceof Error ? e.message : String(e));
    throw e;
  });
  return started;
}

/** Trees, the table of tree models (for the thickness of each trunk), the campus outline, mapped ways, hedges and shrubs. */
const PLANT_FILES = { trees: 'data/trees.json', table: 'models/nature/trees/trees.json', areas: 'data/areas.json', walk: 'data/nav/walk.json', paths: 'data/paths.json', solid: cornerOn ? 'data/nature/wear/plants_solid.json' : 'data/plants_solid.json' } as const;

async function loadWorld(assets: Assets, params: ViewParams): Promise<World> {
  const files = { manifest: 'data/manifest.json', terrainMeta: 'data/terrain.json', terrainBin: assets.has('data/terrain16.bin') ? 'data/terrain16.bin' : 'data/terrain.bin', props: 'data/props.json', structures: 'data/structures.json' };
  const haveManifest = assets.has(files.manifest);
  const haveTerrain = assets.has(files.terrainMeta) && assets.has(files.terrainBin);
  const haveProps = assets.has(files.props);
  const haveStructures = assets.has(files.structures);
  if (!haveManifest && !haveTerrain && !haveProps) {
    if (!params.flat) console.info('[app] public/data is empty: running on the flat plane with no buildings.');
    return buildWorld(null, null);
  }
  assets.plan([...(haveManifest ? [files.manifest] : []), ...(haveTerrain ? [files.terrainMeta, files.terrainBin] : []), ...(haveProps ? [files.props] : []), ...(haveStructures ? [files.structures] : [])]);

  const manifest = haveManifest
    ? assets
        .json<unknown>(files.manifest)
        .then((json): Manifest => {
          const { manifest: m, dropped } = checkManifest(json);
          if (dropped.length) console.warn(`[app] manifest.json: ${dropped.length} entries dropped: ${dropped.slice(0, 8).join('; ')}`);
          resolveModels(m, assets);
          return m;
        })
        .catch((e: Error) => {
          console.warn(`[app] manifest.json could not be used (${e.message}). No buildings.`);
          return null;
        })
    : Promise.resolve(null);

  const terrain = haveTerrain
    ? Promise.all([assets.json<TerrainMeta>(files.terrainMeta), assets.buffer(files.terrainBin)])
        .then(([meta, bin]) => Heightfield.fromFiles(meta, bin))
        .catch((e: Error) => {
          console.warn(`[app] terrain could not be used (${e.message}). Flat ground.`);
          return null;
        })
    : Promise.resolve(null);

  // What grows and stops a body. All optional; the files are the ones the ground and the trees read anyway.
  const maybe = <T,>(path: string): Promise<T | null> =>
    assets.has(path)
      ? assets.json<T>(path).catch((e: Error) => {
          console.warn(`[app] ${path} could not be used (${e.message}).`);
          return null;
        })
      : Promise.resolve(null);
  const list = <T,>(v: unknown): T[] | null => (Array.isArray(v) ? (v as T[]).filter((r) => r !== null && typeof r === 'object') : null);
  // Without the tree table nobody knows how thick a trunk is: then there are no trunks, and no reason to read the trees.
  const haveTrees = assets.has(PLANT_FILES.trees) && assets.has(PLANT_FILES.table);
  const haveSolid = assets.has(PLANT_FILES.solid);
  const waysFile = assets.has(PLANT_FILES.walk) ? PLANT_FILES.walk : PLANT_FILES.paths;
  if (haveTrees || haveSolid) {
    assets.plan([...(haveTrees ? [PLANT_FILES.trees, PLANT_FILES.table, PLANT_FILES.areas] : []), waysFile, ...(haveSolid ? [PLANT_FILES.solid] : [])].filter((p) => assets.has(p)));
  }
  const plants: Promise<PlantData | null> =
    haveTrees || haveSolid
      ? Promise.all([
          haveTrees ? maybe<unknown>(PLANT_FILES.trees) : null,
          haveTrees ? maybe<{ variants?: unknown }>(PLANT_FILES.table) : null,
          haveTrees ? maybe<unknown>(PLANT_FILES.areas) : null,
          // Walkways are the nav track's; the map's own paths only where there is no nav data.
          maybe<{ edges?: unknown } | unknown[]>(waysFile).then((w) => (Array.isArray(w) ? w : (w?.edges ?? null))),
          haveSolid ? maybe<unknown>(PLANT_FILES.solid) : null,
        ]).then(([trees, table, areas, ways, solid]) => ({
          trees: list<TreeRecord>(trees),
          variants: list<TrunkVariant>(table?.variants),
          areas: list<AreaFeature>(areas),
          ways: list<Way>(ways),
          solid: list<PlantSolid>(solid),
        }))
      : Promise.resolve(null);

  // No props.json is normal: no props. A prop whose file is missing is left out before its outline becomes a wall.
  const props = haveProps
    ? assets
        .json<unknown>(files.props)
        .then((json): HeroProp[] => {
          const { props: list, dropped } = checkProps(json);
          if (dropped.length) console.warn(`[app] props.json: ${dropped.length} entries dropped: ${dropped.slice(0, 8).join('; ')}`);
          return resolveProps(list, assets);
        })
        .catch((e: Error) => {
          console.warn(`[app] props.json could not be used (${e.message}). No props.`);
          return [];
        })
    : Promise.resolve<HeroProp[]>([]);

  // No structures.json is normal: every building keeps its outline and the only floor is the ground.
  const structures = haveStructures
    ? assets
        .json<unknown>(files.structures)
        .then((json) => {
          const { file, dropped } = checkStructures(json);
          if (dropped.length) console.warn(`[app] structures.json: ${dropped.length} parts left out: ${dropped.slice(0, 8).join('; ')}`);
          return cornerOn ? levelTreads(file) : file;
        })
        .catch((e: Error) => {
          console.warn(`[app] structures.json could not be used (${e.message}). No terraces or outside stairs.`);
          return null;
        })
    : Promise.resolve(null);

  return buildWorld(await manifest, await terrain, await props, await structures, await plants);
}

/** `params` is the URL on top of the `view` option; `home` is that option alone, which goto() falls back to as well. */
async function boot(options: StartOptions, params: ViewParams, home: ViewParams | null, ui: UI): Promise<Game> {
  // ?bench=1 (src/bench): nobody else ever loads it. It holds resolution and textures still, so it comes first.
  const bench = params.bench ? await (await import('../bench')).prepare(params.bench) : null;
  // The URL, else what the player chose last time, else what suits the device.
  const level: QualityLevel = ui.startQuality(params.quality);
  // A copy: the player can change the quality in the menu while the game runs.
  const settings = { ...QUALITY[level] };
  modelTextures.anisotropy = level === 'low' ? 4 : 8;

  // `max` comes from the same place as the level: a URL that names a level also decides this.
  const chosen = params.quality ? params.preset : level === 'medium' ? playerSettings.get('preset') : null;
  const asked = bench ? 'standard' : (detailFrom(location.search) ?? (navigator.webdriver === true ? 'standard' : null));
  const textures = new TextureTier(level, asked ?? playerSettings.get('textures'), chosen);
  window.addEventListener('pagehide', () => textures.goodbye());

  let renderer: WebGLRenderer;
  try {
    renderer = createRenderer(ui.canvas, settings);
  } catch {
    throw new Error('This browser or device could not start WebGL 2, which the campus needs. Try a current Chrome, Firefox or Safari.');
  }
  ui.canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    textures.lost();
    ui.fatal('The graphics context was lost. Reload the page to continue.');
  });

  const scene = new Scene();
  const camera = new PerspectiveCamera(65, 1, 0.1, settings.viewDistance);
  const wantedScale = bench ? 1 : scaleMode(location.search, navigator.webdriver === true);
  const renderScale: RenderScale = { value: wantedScale === 'auto' ? 1 : wantedScale, handled: false };
  /** What the canvas itself is scaled by: nothing if the light draws at `value` and enlarges the result. */
  const canvasScale = (): number => (renderScale.handled ? 1 : renderScale.value);
  let fitted = 1;
  const resize = () => fitRenderer(renderer, camera, settings, (fitted = canvasScale()));
  resize();
  window.addEventListener('resize', resize);

  // ---------- systems: which ones run here, and their code on its way while the data loads ----------
  const without = new Set(params.without);
  const composing = composeSystems(defaultSystems, options).then((c) => {
    const names: string[] = [];
    for (const sys of c.list) {
      if (!isSlot(sys)) continue;
      names.push(sys.name);
      if (without.has(sys.name)) sys.leaveOut(`?without=${sys.name}`);
      else if (params.flat) sys.leaveOut('?flat=1');
      else sys.prepare();
    }
    for (const name of without) if (!names.includes(name)) c.warnings.push(`without=${name}: no part of this page has that name (it has: ${names.join(', ') || 'none'})`);
    return c;
  });

  // ---------- data ----------
  ui.progress(0.02, 'Finding the campus\u2026');
  const assets = params.flat ? Assets.empty() : await Assets.load();
  const walking = assets.hold();
  DefaultLoadingManager.setURLModifier((url) => assets.stamp(url)); // for loaders that get a folder and a file name
  assets.onProgress = (f) => ui.progress(0.05 + 0.75 * f, 'Loading the campus\u2026');
  const world = await loadWorld(assets, params);
  const dataMs = Math.round(performance.now());

  // ---------- context ----------
  const time = { hours: DEFAULT_HOURS, night: 0, sunDir: new Vector3(0, 1, 0) };
  let timeSet = Number.NaN;
  let timeWarned = false;
  /** The one place the time of day is set: the URL, goto(), the debug keys, labs and tools all end up here. */
  const setTime = (hours: number): void => {
    if (!Number.isFinite(hours)) {
      if (!timeWarned) console.warn(`[app] setTime(${hours}) ignored: the time of day is a number of hours.`);
      timeWarned = true;
      time.hours = Number.isFinite(timeSet) ? timeSet : DEFAULT_HOURS;
      return;
    }
    time.hours = wrapHours(hours);
    const s = sunPosition(time.hours);
    time.sunDir.set(s.x, s.y, s.z);
    time.night = nightFactor(s.elevation);
    timeSet = time.hours;
  };
  /** A lab or system that writes ctx.time.hours itself is taken through setTime before a step or a frame reads the sun. */
  const syncTime = (): void => {
    if (time.hours !== timeSet) setTime(time.hours);
  };
  setTime(params.time ?? DEFAULT_HOURS);

  const clock: StepClock = { dt: FIXED_DT, tick: 0, alpha: 0 };
  const pending = new Set<Promise<unknown>>();
  const input = new PlayerInput(ui.canvas);
  const controller = new PlayerController(world, input);
  const ctx: AppContext = {
    scene,
    camera,
    renderer,
    manifest: world.manifest,
    quality: level,
    // Asked through `world` on every call, so a track that swaps world.groundAt changes the player and the systems alike.
    groundAt: (x, z) => world.groundAt(x, z),
    player: { position: new Vector3(), velocity: new Vector3() },
    time,
    query: createWorldQuery(world),
    world,
    clock,
    controller,
    setTime,
    assets,
    settings,
    renderScale,
    textures,
    preset: chosen,
    params,
    track<T>(load: Promise<T>): Promise<T> {
      pending.add(load);
      const done = () => pending.delete(load);
      load.then(done, done);
      return load;
    },
  };

  // ---------- player ----------
  /** Same rule for the URL and for goto(): two numbers stand on the ground, three put the camera exactly there. */
  const place = (pos: { x: number; y: number | null; z: number }, fly: boolean): void => {
    const standingEye = world.groundAt(pos.x, pos.z) + PLAYER.eyeHeight;
    if (fly || (pos.y !== null && pos.y > standingEye + 0.5)) {
      controller.flyTo(pos.x, pos.y ?? standingEye, pos.z);
    } else {
      const moved = controller.teleport(pos.x, pos.z);
      if (moved > 0.05) console.warn(`[app] (${pos.x}, ${pos.z}) is inside a building or outside the map; standing ${moved.toFixed(1)} m away at (${controller.state.x.toFixed(2)}, ${controller.state.z.toFixed(2)}).`);
    }
  };
  /** Show a view in full. What it leaves out is the start value (the data's spawn, 13:30), never what the last view had. */
  const show = (v: ViewParams): void => {
    setTime(v.time ?? DEFAULT_HOURS);
    controller.setView((v.look?.yaw ?? world.spawn.yawDeg) * DEG, (v.look?.pitch ?? world.spawn.pitchDeg) * DEG);
    place(v.pos ?? { x: world.spawn.x, y: null, z: world.spawn.z }, v.fly);
  };
  show(params);
  controller.apply(camera, ctx.player.position, ctx.player.velocity);

  // ---------- systems ----------
  const systemReport: Record<string, number | string> = {};
  /** What each slot of the default list ended up running: the real system, or its stand-in and why. */
  const slotReport: Record<string, string> = {};
  const composed = await composing;
  // A world with nothing in it has nothing for the real systems to load: the stand-ins draw the empty plane.
  if (!world.hasData) for (const sys of composed.list) if (isSlot(sys)) sys.leaveOut('no data in public/data');
  composed.errors.forEach((message, i) => {
    console.error(`[app] ${message}`);
    systemReport[`not loaded #${i}`] = `failed: ${message}`;
  });
  for (const message of composed.warnings) console.warn(`[app] ${message}`);

  /** The systems that have started. The frame runs these, in list order. */
  const up = new Set<GameSystem>();
  // Walking waits for the ground, the walls and what stands close by. Slots marked `background` start after that.
  const inBackground = (sys: GameSystem): boolean => isSlot(sys) && sys.background;
  const needed = composed.list.filter((sys) => !inBackground(sys));
  const rest = composed.list.filter(inBackground);
  const startOptions = {
    // Only two neighbours of the default list that say so start together; a page's own systems never do.
    together: (sys: GameSystem, before: GameSystem) => isSlot(sys) && sys.early && isSlot(before),
    onUp: (sys: GameSystem) => void up.add(sys),
  };
  const noteStart = (ms: Record<string, number | string>): void => {
    Object.assign(systemReport, ms);
    for (const sys of composed.list) if (isDefaultSlot(sys)) slotReport[sys.id] = sys.ran;
  };
  noteStart((await startSystems(needed, ctx, { ...startOptions, progress: (i, of) => ui.progress(0.8 + (0.2 * i) / of, 'Building the campus\u2026', needed[i]!.id) })).ms);

  // ---------- UI wiring ----------
  ui.progress(1, '');
  // Hand the running game to the menus: settings take effect now and with every change.
  const inside = (): GameSystem[] => composed.list.flatMap((s) => (isSlot(s) ? s.running : [s]));
  ui.connect({
    ctx,
    input,
    setQuality: (q) => {
      Object.assign(settings, QUALITY[q]);
      ctx.quality = q;
      camera.far = Math.max(camera.far, settings.viewDistance); // the backdrop chose how to draw the hills when it started
      resize();
    },
    // For whoever knows about days: today that is the light (src/light/index.ts, setDate).
    setDate: (d) => {
      for (const sys of inside()) (sys as { setDate?(day: typeof d): void }).setDate?.(d);
    },
  });
  // Both at once: a preset and the texture detail take effect without a reload. The first call only reports what is known.
  let told = false;
  const choose = (): void => {
    if (!told) return;
    ctx.preset = ctx.quality === 'medium' ? playerSettings.get('preset') : null;
    textures.choose(playerSettings.get('textures'), ctx.preset);
  };
  playerSettings.on('preset', choose);
  playerSettings.on('textures', choose);
  told = true;
  // "Camera sway" belongs to whoever sways the camera: today that is the ride (src/ride/index.ts, setSway).
  playerSettings.on('cameraSway', (on) => {
    for (const sys of inside()) (sys as { setSway?(amount: number): void }).setSway?.(on ? 1 : 0);
  });
  // A menu is up: the player's keys and the mouse are the menu's.
  ui.onPause = () => {
    input.enabled = false;
    input.exitLock();
  };
  ui.loaded();
  // Milliseconds since the page was opened. From here on the player can press start and walk.
  const walkableMs = Math.round(performance.now());
  walking();
  input.enabled = !ui.needsStart;
  ui.onStart = (touch) => {
    input.enabled = true;
    ui.hideStart();
    if (touch) ui.setTouchHints();
    else input.requestLock();
  };
  input.onLockChange = (locked) => {
    if (locked || input.touchSeen || !ui.needsStart) return;
    input.enabled = false;
    ui.showStart(true);
  };
  const debug = params.debug || controller.state.mode === 'fly';
  input.onKey = (code) => {
    if (!debug) return;
    if (code === 'KeyF') controller.toggleFly();
    else if (code === 'BracketRight') setTime(time.hours + 0.5);
    else if (code === 'BracketLeft') setTime(time.hours - 0.5);
    else if (code === 'KeyP') {
      const q = game.view();
      console.info(`[app] view: ${location.origin}${location.pathname}${q}`);
      void navigator.clipboard?.writeText(`${location.origin}${location.pathname}${q}`).catch(() => {});
    }
  };

  // ---------- stats and the script handle ----------
  const stats = emptyStats();
  stats.systems = systemReport;
  stats.slots = slotReport;
  stats.start = { dataMs, walkableMs };
  const describeWorld = () => ({
    hasData: world.hasData,
    bounds: world.bounds,
    spawn: world.spawn,
    terrain: { source: world.heightfield.meta.source, width: world.heightfield.meta.width, depth: world.heightfield.meta.depth, cell: world.heightfield.meta.cell, ...scene.getObjectByName(PLACEHOLDER.terrain)?.userData },
    buildings: { inManifest: world.manifest.buildings.length, walls: world.collision.wallCount, generated: scene.getObjectByName(PLACEHOLDER.buildings)?.userData ?? null },
    props: world.props.length,
    structures: world.structures,
    plants: { trunks: world.plants.trunks, thinned: world.plants.thinned, clumps: world.plants.clumps, leftOut: world.plants.skipped.reduce<Record<string, number>>((n, s) => ((n[s.why] = (n[s.why] ?? 0) + 1), n), {}) },
    models: { ...scene.getObjectByName('models')?.userData },
  });

  // "Settled" = three frames in a row drawn with nothing still loading. It sets __ready the first time and
  // answers goto() every time.
  let settled = 0;
  const waiting: (() => void)[] = [];
  const whenSettled = (): Promise<void> =>
    new Promise((resolve) => {
      settled = 0;
      waiting.push(resolve);
    });

  const game: Game = {
    ctx,
    controller,
    get systems() {
      return composed.list.filter((s) => up.has(s)).map((s) => s.id);
    },
    teleport: (x, z) => void controller.teleport(x, z),
    look: (yawDeg, pitchDeg = 0) => controller.setView(yawDeg * DEG, pitchDeg * DEG),
    setTime,
    view: () => formatView(controller.eye(), controller.state.yaw, controller.state.pitch, time.hours, ctx.preset ?? level),
    goto: (query) => {
      const v = parseParams(`?${query.replace(/^\?/, '')}`);
      for (const p of v.problems) console.warn(`[app] goto: ${p}`);
      if (v.quality && v.quality !== level) console.warn(`[app] goto: quality is fixed at start (${level}); "${v.quality}" needs a page load.`);
      show(mergeView(v, home));
      return whenSettled();
    },
    busy: () => pending.size > 0 || settled < 3,
  };
  window.__stats = stats;
  window.__game = game;
  window.__view = game.goto;

  // ---------- the loop ----------
  // The order is in loop.ts. Each 60 Hz step: the player, then every system's step(). Then every update(), then the picture.
  const runner = new SystemRunner(composed.list, ctx, undefined, up);
  connectSteps(controller, runner, () => {
    // In step() the player is exactly where the simulation has it; update() gets the smoothed position below.
    const s = controller.state;
    ctx.player.position.set(s.x, s.y, s.z);
    ctx.player.velocity.set(s.vx, s.vy, s.vz);
    clock.tick++;
    syncTime();
  });
  const placeCamera = (dt: number): void => {
    controller.apply(camera, ctx.player.position, ctx.player.velocity, dt);
    clock.alpha = controller.alpha;
    syncTime();
  };

  const compiler = new Compiler(renderer, scene, camera);
  const gate = new Gate(renderer, scene, { build: (what) => compiler.ahead(what), track: (job) => ctx.track(job) });

  let last = performance.now();
  let frame = 0;
  let hudAt = 0;
  const adapting = wantedScale === 'auto' ? startState() : null;
  const tick = (now: number) => {
    requestAnimationFrame(tick);
    bench?.begin(now);
    const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
    const loading = pending.size > 0 || settled < 3;
    textures.frame(now - last, loading, renderScale.value);
    // While there are extra textures on the card, those give way first.
    if (adapting) renderScale.value = decide(adapting, now - last, loading || textures.givesWay);
    if (canvasScale() !== fitted) resize();
    last = now;

    // Counted from here, so a pass that a system draws in its update() is in window.__stats like the picture itself.
    renderer.info.reset();
    runFrame(dt, controller, runner, placeCamera);

    // Only while something loads: afterwards there is nothing new, and looking costs a walk through the scene.
    const watch = pending.size > 0 || settled < 3;
    if (watch) gate.before();
    renderer.render(scene, camera);
    if (watch) gate.after();
    frame++;
    readStats(renderer, stats, frame, level);
    stats.scale = renderScale.value;
    ui.drawStick(input.stick);

    settled = pending.size === 0 ? settled + 1 : 0;
    if (settled === 3) {
      stats.world = describeWorld();
      window.__ready = true;
      for (const resolve of waiting.splice(0)) resolve();
    }
    if (params.debug && now - hudAt > 200) {
      hudAt = now;
      const s = controller.state;
      const e = controller.eye();
      const yaw = (((s.yaw / DEG) % 360) + 360) % 360;
      ui.setHud(
        `eye  ${e.x.toFixed(1)}, ${e.y.toFixed(2)}, ${e.z.toFixed(1)}   look ${yaw.toFixed(0)}, ${(s.pitch / DEG).toFixed(0)}   ${s.mode}${s.grounded ? '' : ' (air)'}\n` +
          `time ${time.hours.toFixed(2)} h   ${level}   ${stats.width}x${stats.height}${renderScale.value < 1 ? ` at ${Math.round(renderScale.value * 100)}%` : ''}\n` +
          `draw calls ${stats.calls}   triangles ${stats.triangles.toLocaleString('en-US')}   textures ${stats.textures}   geometries ${stats.geometries}\n` +
          `F fly   P copy view URL   [ ] time`,
      );
    }
    bench?.end();
  };
  bench?.attach(game);
  requestAnimationFrame(tick);

  // The rest starts while the player can already walk. window.__ready and startApp() still wait for all of it.
  // Trees first: a campus without them is what one would notice. They need none of the others, only the ground.
  const isTrees = (sys: GameSystem): boolean => isSlot(sys) && sys.name === 'trees';
  const go = (list: GameSystem[]): Promise<void> => startSystems(list, ctx, startOptions).then((r) => noteStart(r.ms));
  await ctx.track(go(rest.filter(isTrees)).then(() => go(rest.filter((sys) => !isTrees(sys)))));
  return game;
}
