/**
 * Nature and ground lab: the ground, grass and street furniture around the Tower Hall lawn, under the
 * game's own sun and sky, driven through the same GameSystem factories the game uses.
 *
 *   http://127.0.0.1:5170/labs/nature/            (the shared dev server; see CLAUDE.md)
 *
 * The app shell's parameters work here unchanged (src/app/params.ts):
 *   ?pos=x,z | x,y,z   ?look=yaw,pitch   ?time=hours   ?quality=low|medium|high   ?fly=1   ?debug=1
 * Lab extras:
 *   ?radius=250        meters around the centre that are drawn; 0 = the whole map
 *   ?center=x,z        centre of that circle (default: the Tower Hall lawn)
 *   ?context=0         hide the plain building boxes (use this when quoting numbers)
 *   ?gm=127            ground material feature bits: 1 textures, 2 normals, 4 anti-tiling, 8 joints,
 *                      16 lawn detail, 32 water, 64 slow colour drift
 *   ?grass=0  ?furniture=0  ?marks=0   switch a system off (in a __shot call: hide it)
 *   ?showcase=1        one of each furniture model in a row on the lawn next to a 1.75 m figure, for scale checks
 *   ?light=1           the Light track's sun, sky and lamps instead of the shell's stand-in
 *   ?bumpy=1           replace the terrain with rolling test hills, to see draping and real steps
 *   ?wind=3            freeze the wind clock at this many seconds (automation freezes it at 3 by itself)
 *   ?trees=1           also run the tree track's system if src/nature/trees/system.ts exists
 *
 * Click the view to walk (WASD, mouse, Shift to run). F toggles free flight, P prints the view URL,
 * [ and ] change the hour.
 *
 * Scripts: window.__ready, window.__stats (plus .nature with this track's own numbers), window.__game as
 * in the game, and window.__shot(query) so tools/qa/shots.mjs can take many views from one page load.
 */
import { CapsuleGeometry, Mesh, MeshStandardMaterial, PerspectiveCamera, Scene, Vector3 } from 'three';
import type { GameSystem, Manifest, QualityLevel, TerrainMeta } from '../../shared/types';
import { Assets } from '../../src/app/assets';
import { createPlaceholderBuildings } from '../../src/app/buildings';
import { type AppContext, QUALITY, type StepClock } from '../../src/app/context';
import { Heightfield } from '../../src/app/heightfield';
import { createPlaceholderLight } from '../../src/app/light';
import { SystemRunner, connectSteps, runFrame } from '../../src/app/loop';
import { formatView, parseParams } from '../../src/app/params';
import { type RenderStats, createRenderer, emptyStats, fitRenderer, readStats } from '../../src/app/renderer';
import { nightFactor, sunPosition, wrapHours } from '../../src/app/sun';
import { buildWorld, checkManifest } from '../../src/app/world';
import { downloads } from '../../src/nature/data';
import { FURNITURE_KINDS, type FurnitureItem } from '../../src/nature/furniture/items';
import { createFurnitureSystem } from '../../src/nature/furniture/system';
import { createGrassSystem } from '../../src/nature/grass/system';
import { ALL_FEATURES } from '../../src/nature/ground/material';
import { type GroundSystem, createGroundSystem } from '../../src/nature/ground/system';
import { lampLights, loadLampLights } from '../../src/nature/lamps';
import { createMarkingsSystem } from '../../src/nature/markings/system';
import { wind } from '../../src/nature/wind';
import { PlayerController } from '../../src/player/controller';
import { PlayerInput } from '../../src/player/input';
import { createWorldQuery } from '../../src/player/query';
import { FIXED_DT, PLAYER } from '../../src/player/state';

type Query = Record<string, string>;

/** The script handles this page puts on `window`. Declared here, not globally: other pages declare their own. */
interface LabWindow {
  __ready: boolean;
  __stats: RenderStats & { nature?: Record<string, unknown> };
  __shot: (query: Query) => Promise<void>;
  __game: {
    ctx: AppContext;
    controller: PlayerController;
    teleport(x: number, z: number): void;
    look(yawDeg: number, pitchDeg?: number): void;
    setTime(hours: number): void;
    view(): string;
    busy(): boolean;
  };
}
const page = window as unknown as LabWindow;

const DEG = Math.PI / 180;
/** The Tower Hall lawn. */
const CENTER = { x: -20, z: 30 };
const DEFAULT_VIEW = { x: -22, z: 56, yaw: 20, pitch: 2, hours: 12 };
/** ?showcase=1: one of each model in a row on the lawn, fronts to the south, and a figure 1.75 m tall. Look from pos=-22,57&look=0,-4. */
const SHOWCASE = { x0: -27.5, z: 49.5, gap: 0.9, figureHeight: 1.75 };
/** Footprint widths along the row, for even gaps. */
const SHOWCASE_WIDTH: Record<(typeof FURNITURE_KINDS)[number], number> = { bench: 1.82, picnic_table: 1.92, lamp_post: 0.4, bike_rack: 0.86, waste_bin: 0.62, bollard: 0.26 };

const search = new URLSearchParams(location.search);
const params = parseParams(location.search);
for (const p of params.problems) console.warn(`[lab] ${p}`);
const num = (q: URLSearchParams | Query, key: string, fallback: number): number => {
  const raw = q instanceof URLSearchParams ? q.get(key) : q[key];
  const v = raw === null || raw === undefined || raw === '' ? Number.NaN : Number(raw);
  return Number.isFinite(v) ? v : fallback;
};
const on = (q: URLSearchParams | Query, key: string, fallback: boolean): boolean => {
  const raw = q instanceof URLSearchParams ? q.get(key) : q[key];
  return raw === null || raw === undefined ? fallback : !(raw === '0' || raw === 'false' || raw === 'off');
};

const canvas = document.getElementById('view') as HTMLCanvasElement;
const hud = document.getElementById('hud') as HTMLDivElement;
const automated = navigator.webdriver === true;

function fatal(message: string): void {
  const el = document.getElementById('fatal') as HTMLDivElement;
  el.textContent = message;
  el.style.display = 'flex';
}

boot().catch((e: unknown) => {
  console.error('[lab] could not start:', e);
  fatal(e instanceof Error ? e.message : String(e));
});

/** Rolling hills for ?bumpy=1: the same shape the unit tests drape over, plus a slope. */
function bumpyField(meta: TerrainMeta): Heightfield {
  const heights = new Float32Array(meta.width * meta.depth);
  let minY = Infinity;
  let maxY = -Infinity;
  for (let iz = 0; iz < meta.depth; iz++) {
    for (let ix = 0; ix < meta.width; ix++) {
      const x = meta.minX + ix * meta.cell;
      const z = meta.minZ + iz * meta.cell;
      const y = 1.2 * Math.sin(x / 23) * Math.cos(z / 31) + 0.004 * x;
      heights[iz * meta.width + ix] = y;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
  }
  return new Heightfield({ ...meta, minY, maxY, source: 'lidar' }, heights);
}

async function boot(): Promise<void> {
  const level: QualityLevel = params.quality ?? 'medium';
  const settings = QUALITY[level];
  const renderer = createRenderer(canvas, settings);
  const scene = new Scene();
  const camera = new PerspectiveCamera(65, 1, 0.1, settings.viewDistance);
  const resize = () => fitRenderer(renderer, camera, settings);
  resize();
  window.addEventListener('resize', resize);

  // ---------- data: the same files and the same World the game builds ----------
  const assets = await Assets.load();
  const manifest: Manifest | null = assets.has('data/manifest.json') ? checkManifest(await assets.json<unknown>('data/manifest.json')).manifest : null;
  let heightfield: Heightfield | null = null;
  if (assets.has('data/terrain.json') && assets.has('data/terrain.bin')) {
    const [meta, bin] = await Promise.all([assets.json<TerrainMeta>('data/terrain.json'), assets.buffer('data/terrain.bin')]);
    heightfield = on(search, 'bumpy', false) ? bumpyField(meta) : Heightfield.fromFiles(meta, bin);
  }
  const world = buildWorld(manifest, heightfield);

  // The time of day, set in one place as in the game (src/app/start.ts).
  const time = { hours: DEFAULT_VIEW.hours, night: 0, sunDir: new Vector3(0, 1, 0) };
  let timeSet = Number.NaN;
  const setTime = (hours: number): void => {
    if (!Number.isFinite(hours)) return;
    time.hours = wrapHours(hours);
    const s = sunPosition(time.hours);
    time.sunDir.set(s.x, s.y, s.z);
    time.night = nightFactor(s.elevation);
    timeSet = time.hours;
  };
  /** A system that writes ctx.time.hours itself is taken through setTime before anything reads the sun. */
  const syncTime = (): void => {
    if (time.hours !== timeSet) setTime(time.hours);
  };
  setTime(params.time ?? DEFAULT_VIEW.hours);
  const clock: StepClock = { dt: FIXED_DT, tick: 0, alpha: 0 };

  const pending = new Set<Promise<unknown>>();
  const ctx: AppContext = {
    scene,
    camera,
    renderer,
    manifest: world.manifest,
    quality: level,
    groundAt: (x, z) => world.groundAt(x, z),
    player: { position: new Vector3(), velocity: new Vector3() },
    time,
    query: createWorldQuery(world),
    world,
    clock,
    setTime,
    assets,
    settings,
    params,
    track<T>(load: Promise<T>): Promise<T> {
      pending.add(load);
      const done = () => pending.delete(load);
      load.then(done, done);
      return load;
    },
  };

  // ---------- systems ----------
  const radius = num(search, 'radius', 250);
  const centerRaw = (search.get('center') ?? '').split(',').map(Number);
  const center = centerRaw.length === 2 && centerRaw.every(Number.isFinite) ? { x: centerRaw[0]!, z: centerRaw[1]! } : CENTER;
  const clip = radius > 0 ? { x: center.x, z: center.z, radius } : null;
  const inClip = (x: number, z: number): boolean => !clip || Math.hypot(x - clip.x, z - clip.z) <= clip.radius;

  // ?showcase=1: the row is handed to the furniture system as extra items; nothing in the system knows about it.
  const showcase: FurnitureItem[] = [];
  let figureX = SHOWCASE.x0;
  if (on(search, 'showcase', false)) {
    let x = SHOWCASE.x0;
    for (const kind of FURNITURE_KINDS) {
      const w = SHOWCASE_WIDTH[kind];
      showcase.push({ id: `showcase:${kind}`, kind, x: x + w / 2, z: SHOWCASE.z, y: 0, bearing: 180 });
      x += w + SHOWCASE.gap;
    }
    figureX = x + 0.22;
  }

  // The Light track's system when asked for and present; import.meta.glob finds nothing until it exists.
  let light: GameSystem = createPlaceholderLight();
  if (on(search, 'light', false)) {
    const found = import.meta.glob<{ default?: () => GameSystem }>('../../src/light/index.ts');
    for (const load of Object.values(found)) {
      const make = (await load()).default;
      if (make) light = make();
    }
  }

  const ground: GroundSystem = createGroundSystem({ clip, features: num(search, 'gm', ALL_FEATURES), ownGroundAt: true });
  const buildings = createPlaceholderBuildings();
  const markings = createMarkingsSystem({ clip });
  const furniture = createFurnitureSystem({ clip, extra: showcase });
  const grass = createGrassSystem();
  const entries: { sys: GameSystem; ctx: AppContext; enabled: boolean }[] = [
    { sys: light, ctx, enabled: true },
    { sys: ground, ctx, enabled: true },
    // Plain boxes for scale and shadows only; the manifest is cut to the lab circle for them.
    { sys: buildings, ctx: { ...ctx, manifest: { ...world.manifest, buildings: world.manifest.buildings.filter((b) => inClip(b.anchor[0], b.anchor[2])) } }, enabled: on(search, 'context', true) },
    { sys: markings, ctx, enabled: on(search, 'marks', true) },
    { sys: furniture, ctx, enabled: on(search, 'furniture', true) },
    { sys: grass, ctx, enabled: on(search, 'grass', true) },
  ];
  if (on(search, 'trees', false)) {
    // The tree track's system, if it has one. import.meta.glob finds nothing, and so loads nothing, until it exists.
    const found = import.meta.glob<{ default?: GameSystem; system?: GameSystem }>('../../src/nature/trees/system.ts');
    for (const load of Object.values(found)) {
      const mod = await load();
      const sys = mod.default ?? mod.system;
      if (sys) entries.push({ sys, ctx, enabled: true });
    }
  }
  void loadLampLights(ctx);

  // ---------- camera: the game's own player ----------
  const input = new PlayerInput(canvas);
  const controller = new PlayerController(world, input);
  const place = (pos: { x: number; y: number | null; z: number }, fly: boolean): void => {
    const standingEye = world.groundAt(pos.x, pos.z) + PLAYER.eyeHeight;
    if (fly || (pos.y !== null && pos.y > standingEye + 0.5)) controller.flyTo(pos.x, pos.y ?? standingEye, pos.z);
    else controller.teleport(pos.x, pos.z);
  };

  const running: GameSystem[] = [];
  const report: Record<string, number | string> = {};
  for (const e of entries) {
    if (!e.enabled) continue;
    const t0 = performance.now();
    try {
      await e.sys.init(e.ctx);
      running.push(e.sys);
      report[e.sys.id] = Math.round(performance.now() - t0);
    } catch (err) {
      console.error(`[lab] system "${e.sys.id}" failed to start:`, err);
      report[e.sys.id] = `failed: ${err instanceof Error ? err.message : String(err)}`;
    }
  }
  const setShown = (sys: GameSystem, name: string, shown: boolean): void => {
    if (!running.includes(sys)) return;
    const o = scene.getObjectByName(name);
    if (o) o.visible = shown;
  };
  if (showcase.length) {
    // A plain figure of a person's height at the end of the row: the scale everything else is judged by.
    const r = 0.22;
    const figure = new Mesh(new CapsuleGeometry(r, SHOWCASE.figureHeight - 2 * r, 6, 16), new MeshStandardMaterial({ color: 0x8a8f96, roughness: 0.8 }));
    figure.name = 'lab:figure';
    figure.position.set(figureX, world.groundAt(figureX, SHOWCASE.z) + SHOWCASE.figureHeight / 2, SHOWCASE.z);
    figure.castShadow = true;
    figure.receiveShadow = true;
    scene.add(figure);
  }

  controller.setView((params.look?.yaw ?? DEFAULT_VIEW.yaw) * DEG, (params.look?.pitch ?? DEFAULT_VIEW.pitch) * DEG);
  place(params.pos ?? { x: DEFAULT_VIEW.x, y: null, z: DEFAULT_VIEW.z }, params.fly);
  controller.apply(camera, ctx.player.position, ctx.player.velocity);

  input.enabled = true;
  canvas.addEventListener('click', () => input.requestLock());
  input.onKey = (code) => {
    if (code === 'KeyF') controller.toggleFly();
    else if (code === 'BracketRight') setTime(time.hours + 0.5);
    else if (code === 'BracketLeft') setTime(time.hours - 0.5);
    else if (code === 'KeyP') console.info(`[lab] view: ${location.origin}${location.pathname}${page.__game.view()}`);
  };

  // Wind: frozen for screenshots so they repeat exactly.
  const freezeWind = (q: URLSearchParams | Query): void => {
    const raw = q instanceof URLSearchParams ? q.get('wind') : q.wind;
    if (raw !== null && raw !== undefined) {
      wind.paused = true;
      wind.time = num(q, 'wind', 3);
    } else if (automated) {
      wind.paused = true;
      wind.time = 3;
    }
  };
  freezeWind(search);

  // ---------- stats and script handles ----------
  const stats: RenderStats & { nature?: Record<string, unknown> } = emptyStats();
  stats.systems = report;
  const natureStats = (): Record<string, unknown> => ({
    radius: clip ? clip.radius : 'whole map',
    ground: ground.stats(),
    markings: scene.getObjectByName('nature:markings')?.userData ?? null,
    furniture: scene.getObjectByName('nature:furniture')?.userData ?? null,
    grass: scene.getObjectByName('nature:grass')?.userData ?? null,
    lamps: lampLights.length,
    downloads: Object.fromEntries(downloads),
    downloadBytes: [...downloads.values()].reduce((a, b) => a + b, 0),
  });
  page.__stats = stats;

  let settled = 0;
  let busy = false;
  page.__game = {
    ctx,
    controller,
    teleport: (x, z) => void controller.teleport(x, z),
    look: (yawDeg, pitchDeg = 0) => controller.setView(yawDeg * DEG, pitchDeg * DEG),
    setTime,
    view: () => formatView(controller.eye(), controller.state.yaw, controller.state.pitch, time.hours, level),
    busy: () => busy || pending.size > 0,
  };

  /** Move the lab to another view without a reload (tools/qa/shots.mjs). Keys not given keep their value. */
  const loaded = { quality: level, radius: String(radius), bumpy: on(search, 'bumpy', false) };
  page.__shot = async (q: Query) => {
    busy = true;
    try {
      const p = parseParams(`?${new URLSearchParams(q).toString()}`);
      if (p.quality && p.quality !== loaded.quality) console.warn(`[lab] quality=${p.quality} needs a fresh load (add "fresh": true); still showing ${loaded.quality}`);
      if (q.radius !== undefined && q.radius !== loaded.radius) console.warn('[lab] a different radius needs a fresh load');
      if (q.bumpy !== undefined && on(q, 'bumpy', false) !== loaded.bumpy) console.warn('[lab] bumpy needs a fresh load');
      if (p.look) controller.setView(p.look.yaw * DEG, p.look.pitch * DEG);
      if (p.pos) place(p.pos, p.fly);
      if (p.time !== null) setTime(p.time);
      ground.material()?.setFeatures(num(q, 'gm', ALL_FEATURES));
      setShown(buildings, 'placeholder:buildings', on(q, 'context', true));
      setShown(markings, 'nature:markings', on(q, 'marks', true));
      setShown(furniture, 'nature:furniture', on(q, 'furniture', true));
      setShown(grass, 'nature:grass', on(q, 'grass', true));
      freezeWind(q);
      controller.apply(camera, ctx.player.position, ctx.player.velocity);
      settled = 0;
      // Two frames so everything that follows the camera (shadows, grass) has caught up.
      await new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
    } finally {
      busy = false;
    }
  };

  // ---------- the loop ----------
  let last = performance.now();
  let frame = 0;
  let hudAt = 0;
  const showHud = on(search, 'hud', !automated);
  // The game's own frame order (src/app/loop.ts): the player's 60 Hz steps, each followed by every system's step(),
  // then the camera, then every update(). A system that throws is switched off with one report.
  const runner = new SystemRunner(running, ctx, (message, error) => console.error(message.replace('[app]', '[lab]'), error));
  connectSteps(controller, runner, () => {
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
  const tick = (now: number) => {
    requestAnimationFrame(tick);
    const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
    last = now;
    runFrame(dt, controller, runner, placeCamera);
    renderer.info.reset();
    renderer.render(scene, camera);
    frame++;
    readStats(renderer, stats, frame, level);

    settled = pending.size === 0 ? settled + 1 : 0;
    if (settled === 3) stats.nature = natureStats();
    if (!page.__ready && settled >= 3) page.__ready = true;

    if (showHud && now - hudAt > 250) {
      hudAt = now;
      const e = controller.eye();
      const yaw = (((controller.state.yaw / DEG) % 360) + 360) % 360;
      const g = ground.stats();
      hud.textContent =
        `eye ${e.x.toFixed(1)}, ${e.y.toFixed(2)}, ${e.z.toFixed(1)}  look ${yaw.toFixed(0)}, ${(controller.state.pitch / DEG).toFixed(0)}  ${controller.state.mode}  time ${time.hours.toFixed(2)} h  ${level}  ${stats.width}x${stats.height}\n` +
        `draw calls ${stats.calls}  triangles ${stats.triangles.toLocaleString('en-US')}  textures ${stats.textures}  geometries ${stats.geometries}\n` +
        (g ? `ground ${g.drawnChunks} chunks, ${g.drawnTriangles.toLocaleString('en-US')} triangles, built in ${g.buildMs} ms, textures ${(g.textureBytes / 1048576).toFixed(1)} MB\n` : '') +
        `click to walk   F fly   P print view URL   [ ] hour`;
    }
  };
  requestAnimationFrame(tick);
}
