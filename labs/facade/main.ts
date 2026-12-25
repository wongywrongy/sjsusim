/**
 * Facade lab: sample buildings from real footprints, side by side under sun and sky.
 *
 * URL parameters (all optional, so a screenshot can be repeated exactly):
 *   set=five|styles|random         which buildings (default five); ids=w1,w2,... overrides it
 *   seed=7&n=20                    picks the random set
 *   lod=0|1|2                      level of detail for every building (default 0)
 *   focus=2 | focus=w25774762      frame one building (index in the row, or id); default: the whole row
 *   az=200&el=18&dist=90           camera: compass bearing it stands at (0 = north of the target), elevation, meters
 *   tx,ty,tz                       nudge the camera target, meters
 *   views=0:200:15,0:20:25,1:200   several cameras in one picture, as focus:az:el[:dist[:ty[:side]]], drawn in a grid;
 *                                  el=eye stands at eye height, dist meters outside the building (default 22),
 *                                  side steps that many meters to the camera's right
 *   fov=40
 *   sun=225,42                     compass bearing and elevation of the sun
 *   night=0..1                     darkness; lit windows fade in
 *   tex=0                          flat tints, no texture downloads
 *   q=low|medium|high              texture quality
 *   env=1                          build an environment map from the sky (the game's stand-in light has none)
 *   merge=0                        one group per building instead of one merged batch
 *   set=demo                       made-up buildings for the FacadeSpec extras: wall per side, span, pairs, strips
 *   hints=0                        do not use street hints for the front side
 *   doors=0                        ignore public/data/nav/doors.json: the kit places every entrance itself
 *   spec=0                         ignore entry.facade (the per-building specs), show the style presets only
 *   hud=0, fig=0, wire=1, gap=14, row=420, ground=-3 (lower the ground plane: what is under the base)
 *
 * For tools/qa/shots.mjs the page defines window.__shot(query): it rebuilds the scene for a new query
 * without a reload, and window.__stats / window.__ready follow the usual protocol.
 */
import {
  ACESFilmicToneMapping, BoxGeometry, Color, DirectionalLight, Group, HemisphereLight, Mesh, MeshStandardMaterial, PCFShadowMap,
  PerspectiveCamera, PlaneGeometry, PMREMGenerator, Scene, SRGBColorSpace, type Texture, Vector3, WebGLRenderer,
} from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { Sky } from 'three/addons/objects/Sky.js';
import type { BuildingEntry, DoorLink, Manifest, PathFeature } from '../../shared/types';
import { buildFacadeDetailed, doorsByBuilding, roofColorsFrom, wallColors, type FacadeBuild, type FacadeOptions, type FacadeStats } from '../../src/facade/index';
import { FacadeMaterials, type FacadeQuality } from '../../src/facade/materials';
import { streetHints } from '../../src/facade/street';
import { FacadeBatch } from '../../src/facade/three/adapter';

declare global {
  interface Window {
    __ready: boolean;
    __stats: Record<string, unknown>;
    __shot?: (query: Record<string, string>) => Promise<void>;
  }
}

const FIVE = ['w25774770', 'w25774678', 'w25774762', 'w411545207', 'w363686754'];

class Params {
  constructor(readonly q: URLSearchParams) {}
  str(key: string): string | null {
    const v = this.q.get(key);
    return v === null || v === '' ? null : v;
  }
  num(key: string, fallback: number): number {
    const v = this.str(key);
    if (v === null) return fallback;
    const n = Number(v);
    return Number.isFinite(n) ? n : fallback;
  }
  flag(key: string, fallback: boolean): boolean {
    const v = this.q.get(key);
    return v === null ? fallback : v !== '0' && v !== 'false';
  }
}

function mulberry(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

async function loadJson<T>(url: string): Promise<T | null> {
  try {
    const res = await fetch(url);
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

let manifestOnce: Promise<{ manifest: Manifest; source: string }> | null = null;
function loadManifest(): Promise<{ manifest: Manifest; source: string }> {
  manifestOnce ??= (async () => {
    const live = await loadJson<Manifest>(`${import.meta.env.BASE_URL}data/manifest.json`);
    if (live && Array.isArray(live.buildings) && live.buildings.length > 0) return { manifest: live, source: 'public/data/manifest.json' };
    const fixture = (await import('../../src/facade/fixtures/samples.json')).default as unknown as Manifest;
    return { manifest: fixture, source: 'fixture (src/facade/fixtures/samples.json)' };
  })();
  return manifestOnce;
}
let doorsOnce: Promise<Map<string, DoorLink[]>> | null = null;
function loadDoors(): Promise<Map<string, DoorLink[]>> {
  doorsOnce ??= loadJson<unknown>(`${import.meta.env.BASE_URL}data/nav/doors.json`).then((file) => doorsByBuilding(file));
  return doorsOnce;
}
/** Roof colours measured from the city photos: derived data outside public/, so only the dev server has it. */
let roofsOnce: Promise<Map<string, string>> | null = null;
function loadRoofs(): Promise<Map<string, string>> {
  roofsOnce ??= loadJson<unknown>('/data/derived/roof_colors.json').then((file) => roofColorsFrom(file));
  return roofsOnce;
}
let pathsOnce: Promise<PathFeature[] | null> | null = null;
function loadPaths(): Promise<PathFeature[] | null> {
  pathsOnce ??= loadJson<PathFeature[]>(`${import.meta.env.BASE_URL}data/paths.json`);
  return pathsOnce;
}

/**
 * Made-up buildings that show what a FacadeSpec can ask for beyond the shared type: a wall material and
 * colour per side, a rule for a stretch of a side (`span`), windows in pairs, strips through the storeys.
 */
function demoEntries(): BuildingEntry[] {
  const rect = (w: number, d: number): [number, number][] => [[-w / 2, d / 2], [w / 2, d / 2], [w / 2, -d / 2], [-w / 2, -d / 2]];
  const u: [number, number][] = [[-30, 20], [-15, 20], [-15, 0], [15, 0], [15, 20], [30, 20], [30, -15], [-30, -15]];
  const make = (id: string, name: string, outer: [number, number][], facade: Record<string, unknown>): BuildingEntry => ({
    id, name, kind: 'university', tier: 'campus', campus: true, anchor: [0, 0, 0], footprint: [{ outer }], baseY: 0, height: 14, heightSource: 'osm:height', levels: null,
    roof: { shape: 'flat' }, material: { wall: 'concrete', roof: 'roof_gravel', style: 'academic' }, collision: { type: 'footprint' }, sources: ['demo'],
    facade: { confidence: 'guess', ...facade } as BuildingEntry['facade'],
  });
  return [
    make('demo-sides', 'a wall per side', rect(40, 20), {
      wallColor: '#d8cfc0',
      sides: [{ bearingDeg: 180, wallColor: '#b5968a' }, { bearingDeg: 0, wall: 'brick' }, { bearingDeg: 90, wall: 'metal_panel', wallColor: '#6a7a88', blank: true }],
    }),
    make('demo-span', 'two walls with one bearing', u, {
      wallColor: '#c9b089',
      sides: [{ bearingDeg: 180, span: [0, 0.3], wall: 'brick', blank: true }, { bearingDeg: 180, span: [0.7, 1], wall: 'metal panel', wallColor: '#6a7a88' }],
    }),
    make('demo-pairs', 'windows in pairs', rect(40, 20), { windows: { type: 'punched', width: 0.8, height: 1.8, bay: 4, group: 2, groupGap: 0.25 } }),
    make('demo-through', 'strips through the storeys', rect(40, 20), {
      windows: { type: 'punched', width: 1.2, bay: 4 },
      sides: [{ bearingDeg: 180, windows: { type: 'slit', width: 0.7, bay: 3, through: true } }, { bearingDeg: 90, windows: { type: 'punched', width: 2.2, bay: 5, through: true } }],
    }),
  ];
}

const wallsByManifest = new WeakMap<Manifest, Map<string, string>>();
function wallsOf(manifest: Manifest): Map<string, string> {
  let m = wallsByManifest.get(manifest);
  if (!m) {
    m = wallColors(manifest.buildings);
    wallsByManifest.set(manifest, m);
  }
  return m;
}

function pick(manifest: Manifest, p: Params): BuildingEntry[] {
  const byId = new Map(manifest.buildings.map((b) => [b.id, b]));
  const ids = p.str('ids');
  const set = p.str('set') ?? 'five';
  const list = (want: string[]) => want.map((id) => byId.get(id)).filter((b): b is BuildingEntry => !!b);
  if (ids) return list(ids.split(',').map((s) => s.trim()));
  if (set === 'random') {
    const rnd = mulberry(p.num('seed', 1));
    const pool = manifest.buildings.filter((b) => !b.model?.path);
    const out: BuildingEntry[] = [];
    const n = Math.min(p.num('n', 20), pool.length);
    while (out.length < n) {
      const b = pool[Math.floor(rnd() * pool.length)] as BuildingEntry;
      if (!out.includes(b)) out.push(b);
    }
    return out;
  }
  if (set === 'styles') {
    // the first building of each style key
    const seen = new Map<string, BuildingEntry>();
    for (const b of manifest.buildings) {
      const k = b.material?.style ?? 'none';
      if (!seen.has(k) && !b.model?.path) seen.set(k, b);
    }
    return [...seen.values()];
  }
  if (set === 'specs') return manifest.buildings.filter((b) => !!b.facade && !b.model?.path).slice(0, p.num('n', 12));
  if (set === 'demo') return demoEntries();
  const five = list(FIVE);
  return five.length > 0 ? five : manifest.buildings.slice(0, 5);
}

interface Placed {
  entry: BuildingEntry;
  x: number;
  z: number;
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
  height: number;
  stats: FacadeStats;
  triangles: number;
}

function bounds(e: BuildingEntry): { minX: number; maxX: number; minZ: number; maxZ: number } {
  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  for (const poly of e.footprint) {
    for (const pt of poly.outer) {
      minX = Math.min(minX, pt[0] - e.anchor[0]);
      maxX = Math.max(maxX, pt[0] - e.anchor[0]);
      minZ = Math.min(minZ, pt[1] - e.anchor[2]);
      maxZ = Math.max(maxZ, pt[1] - e.anchor[2]);
    }
  }
  return { minX, maxX, minZ, maxZ };
}

interface View {
  camera: PerspectiveCamera;
  target: Vector3;
  radius: number;
}

/** Everything that depends on the query. Rebuilt by window.__shot, so one page load serves many pictures. */
interface Stage {
  draw(): void;
  resize(): void;
  stats(): Record<string, unknown>;
  loaded: Promise<void>;
  dispose(): void;
}

const materialsByKey = new Map<string, FacadeMaterials>();

async function buildStage(renderer: WebGLRenderer, canvas: HTMLCanvasElement, hud: HTMLDivElement, p: Params): Promise<Stage> {
  const lod = Math.max(0, Math.min(2, Math.round(p.num('lod', 0)))) as 0 | 1 | 2;
  const night = Math.max(0, Math.min(1, p.num('night', 0)));
  renderer.toneMappingExposure = 0.62 + 0.5 * night;
  const scene = new Scene();
  const owned: { dispose(): void }[] = [];

  // ---- data ----
  const { manifest, source } = await loadManifest();
  let entries = pick(manifest, p);
  if (!p.flag('spec', true)) entries = entries.map((e) => ({ ...e, facade: undefined }) as BuildingEntry);
  const paths = p.flag('hints', true) ? await loadPaths() : null;
  const hints = paths ? streetHints(entries, paths) : new Map<string, [number, number]>();
  const doors = p.flag('doors', true) ? await loadDoors() : new Map<string, DoorLink[]>();
  // walls=0: every building with the wall it picks by itself, without looking at its neighbours
  const walls = p.flag('walls', true) ? wallsOf(manifest) : new Map<string, string>();
  const roofs = p.flag('roofs', true) ? await loadRoofs() : new Map<string, string>();

  // ---- light: the same numbers as the game's stand-in light at midday, so what is judged here is what the game shows ----
  const sunParam = (p.str('sun') ?? '225,42').split(',').map(Number);
  const sunAz = ((sunParam[0] ?? 225) * Math.PI) / 180;
  const sunEl = ((sunParam[1] ?? 42) * Math.PI) / 180;
  const sunDir = new Vector3(Math.sin(sunAz) * Math.cos(sunEl), Math.sin(sunEl), -Math.cos(sunAz) * Math.cos(sunEl));
  const day = 1 - night;
  const sun = new DirectionalLight(new Color(1.0, 0.955, 0.89), 4.2 * day + 0.22 * night);
  if (night > 0.5) sun.color.setRGB(0.55, 0.66, 1.0);
  const hemi = new HemisphereLight(new Color(0.58, 0.72, 1.0).lerp(new Color(0.1, 0.14, 0.28), night), new Color(0.6, 0.55, 0.47).lerp(new Color(0.04, 0.045, 0.06), night), 0.32 + 1.5 * day);
  scene.add(sun, sun.target, hemi);
  owned.push(sun, hemi);

  const sky = new Sky();
  sky.scale.setScalar(5000);
  const su = sky.material.uniforms;
  (su.sunPosition as { value: Vector3 }).value.copy(night > 0.5 ? new Vector3(sunDir.x, -0.3, sunDir.z).normalize() : sunDir);
  (su.rayleigh as { value: number }).value = 1.1;
  (su.mieCoefficient as { value: number }).value = 0.006;
  (su.mieDirectionalG as { value: number }).value = 0.8;
  if (su.cloudCoverage) (su.cloudCoverage as { value: number }).value = 0.28;
  if (su.cloudDensity) (su.cloudDensity as { value: number }).value = 0.45;
  scene.add(sky);
  owned.push(sky.geometry, sky.material);

  // ---- materials: shared between stages of the same quality ----
  const quality = (['low', 'medium', 'high'].includes(p.str('q') ?? '') ? p.str('q') : 'medium') as FacadeQuality;
  const textured = p.flag('tex', true);
  const key = `${quality}|${textured}`;
  let materials = materialsByKey.get(key);
  if (!materials) {
    materials = new FacadeMaterials({ quality, textures: textured, anisotropy: renderer.capabilities.getMaxAnisotropy() >= 8 ? 8 : 4 });
    materialsByKey.set(key, materials);
  }
  materials.setNight(night);
  materials.setSkyFromTime(sunDir, night);
  const mats = materials;

  // ---- buildings: laid out in rows along +X, each at its own origin ----
  const gap = p.num('gap', 14);
  const rowWidth = p.num('row', 420);
  const placed: Placed[] = [];
  let cx = 0;
  let cz = 0;
  let rowDepth = 0;
  const t0 = performance.now();
  const results: FacadeBuild[] = entries.map((entry) => {
    const opts: FacadeOptions = { lod };
    const hint = hints.get(entry.id);
    const links = doors.get(entry.id);
    if (hint) opts.frontDir = hint;
    if (links) opts.doors = links;
    const wall = walls.get(entry.id);
    if (wall) opts.wall = wall;
    const roofColor = roofs.get(entry.id);
    if (roofColor) opts.roofColor = roofColor;
    return buildFacadeDetailed(entry, opts);
  });
  const buildMs = performance.now() - t0;
  entries.forEach((entry, i) => {
    const b = bounds(entry);
    const w = b.maxX - b.minX;
    if (cx > 0 && cx + w > rowWidth) {
      cx = 0;
      cz += rowDepth + gap * 1.5;
      rowDepth = 0;
    }
    const r = results[i] as FacadeBuild;
    placed.push({ entry, x: cx - b.minX, z: cz - b.maxZ, ...b, height: entry.height, stats: r.stats, triangles: r.triangles });
    cx += w + gap;
    rowDepth = Math.max(rowDepth, b.maxZ - b.minZ);
  });

  const world = new Group();
  let draws = 0;
  let bytes = 0;
  if (p.flag('merge', true)) {
    const batch = new FacadeBatch();
    placed.forEach((pl, i) => batch.add(results[i] as FacadeBuild, pl.x, 0, pl.z, 1, (i * 0.37) % 1));
    world.add(batch.toGroup(mats.get));
    draws = batch.stats.draws;
    bytes = batch.stats.bytes;
  } else {
    placed.forEach((pl, i) => {
      const batch = new FacadeBatch();
      batch.add(results[i] as FacadeBuild, pl.x, 0, pl.z, 1, (i * 0.37) % 1);
      world.add(batch.toGroup(mats.get, { name: pl.entry.id }));
      draws += batch.stats.draws;
      bytes += batch.stats.bytes;
    });
  }
  const wire = p.flag('wire', false);
  world.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    owned.push(mesh.geometry);
    (mesh.material as MeshStandardMaterial).wireframe = wire;
  });
  scene.add(world);

  // ---- ground and scale figures (1.75 m) ----
  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  let maxH = 0;
  for (const pl of placed) {
    minX = Math.min(minX, pl.x + pl.minX);
    maxX = Math.max(maxX, pl.x + pl.maxX);
    minZ = Math.min(minZ, pl.z + pl.minZ);
    maxZ = Math.max(maxZ, pl.z + pl.maxZ);
    maxH = Math.max(maxH, pl.height + 6);
  }
  if (placed.length === 0) {
    minX = minZ = -10;
    maxX = maxZ = 10;
    maxH = 10;
  }
  const groundMat = new MeshStandardMaterial({ color: new Color(0.3, 0.3, 0.29), roughness: 0.95 });
  const ground = new Mesh(new PlaneGeometry(4000, 4000), groundMat);
  ground.rotation.x = -Math.PI / 2;
  // ground=-3 lowers the plane, to see what the walls do where the real ground falls away from the base
  ground.position.set((minX + maxX) / 2, Math.min(-0.01, p.num('ground', -0.01)), (minZ + maxZ) / 2);
  ground.receiveShadow = true;
  scene.add(ground);
  owned.push(ground.geometry, groundMat);
  if (p.flag('fig', true)) {
    const figMat = new MeshStandardMaterial({ color: new Color(0.75, 0.2, 0.15), roughness: 0.8 });
    const figGeo = new BoxGeometry(0.45, 1.75, 0.28);
    owned.push(figMat, figGeo);
    for (const pl of placed) {
      const fig = new Mesh(figGeo, figMat);
      fig.position.set(pl.x + pl.maxX + 1.2, 0.875, pl.z + pl.maxZ + 1.5);
      fig.castShadow = true;
      scene.add(fig);
    }
  }

  // ---- cameras: one, or a grid of views in the same picture ----
  const findFocus = (v: string | null): Placed | null => {
    if (v === null || v === '' || v === 'all') return null;
    const idx = Number(v);
    return Number.isInteger(idx) ? (placed[idx] ?? null) : (placed.find((pl) => pl.entry.id === v) ?? null);
  };
  const makeView = (focus: Placed | null, azDeg: number, elDeg: number, distIn: number | null, ty: number, eye = false, side = 0): View => {
    const target = new Vector3();
    let radius: number;
    if (eye && focus) {
      // a student on the pavement: 1.7 m up, standing off the bounding box on the bearing asked for
      const a = (azDeg * Math.PI) / 180;
      const dx = Math.sin(a);
      const dz = -Math.cos(a);
      const hx = (focus.maxX - focus.minX) / 2;
      const hz = (focus.maxZ - focus.minZ) / 2;
      const reach = Math.min(Math.abs(dx) > 1e-6 ? hx / Math.abs(dx) : Infinity, Math.abs(dz) > 1e-6 ? hz / Math.abs(dz) : Infinity);
      const cxw = focus.x + (focus.minX + focus.maxX) / 2;
      const czw = focus.z + (focus.minZ + focus.maxZ) / 2;
      const stand = distIn ?? 22;
      const cam = new PerspectiveCamera(p.num('fov', 55), 1, 0.1, 6000);
      // step sideways: the camera's right, seen from above, is the view direction turned a quarter
      const rx = dz * side;
      const rz = -dx * side;
      cam.position.set(cxw + dx * (reach + stand) + rx, 1.7, czw + dz * (reach + stand) + rz);
      target.set(cxw + dx * reach + rx + p.num('tx', 0), Math.min(focus.height * 0.5, 1.7 + stand * 0.28) + ty, czw + dz * reach + rz + p.num('tz', 0));
      cam.lookAt(target);
      return { camera: cam, target, radius: Math.max(stand * 1.6, 30) };
    }
    if (focus) {
      target.set(focus.x + (focus.minX + focus.maxX) / 2, focus.height * 0.45, focus.z + (focus.minZ + focus.maxZ) / 2);
      radius = Math.hypot(focus.maxX - focus.minX, focus.maxZ - focus.minZ, focus.height) / 2;
    } else {
      target.set((minX + maxX) / 2, maxH * 0.3, (minZ + maxZ) / 2);
      radius = Math.hypot(maxX - minX, maxZ - minZ, maxH) / 2;
    }
    target.x += p.num('tx', 0);
    target.y += p.num('ty', 0) + ty;
    target.z += p.num('tz', 0);
    const cam = new PerspectiveCamera(p.num('fov', 40), 1, 0.3, 6000);
    const az = (azDeg * Math.PI) / 180;
    const el = (elDeg * Math.PI) / 180;
    const dist = distIn ?? (radius / Math.tan((cam.fov * Math.PI) / 360)) * 0.8;
    cam.position.set(target.x + Math.sin(az) * Math.cos(el) * dist, target.y + Math.sin(el) * dist, target.z - Math.cos(az) * Math.cos(el) * dist);
    cam.position.y = Math.max(0.4, cam.position.y);
    cam.far = Math.max(3000, dist * 4);
    cam.lookAt(target);
    return { camera: cam, target, radius };
  };
  const views: View[] = [];
  const viewsParam = p.str('views');
  if (viewsParam) {
    for (const spec of viewsParam.split(',')) {
      const f = spec.split(':');
      const d = f[3] !== undefined && f[3] !== '' ? Number(f[3]) : null;
      const eye = f[2] === 'eye';
      views.push(makeView(findFocus(f[0] ?? null), Number(f[1] ?? 200), eye ? 0 : Number(f[2] ?? 16), d !== null && Number.isFinite(d) ? d : null, Number(f[4] ?? 0) || 0, eye, Number(f[5] ?? 0) || 0));
    }
  }
  if (views.length === 0) {
    const d = p.str('dist');
    const eye = p.str('el') === 'eye';
    views.push(makeView(findFocus(p.str('focus')), p.num('az', 200), eye ? 0 : p.num('el', 16), d !== null ? Number(d) : null, 0, eye, p.num('side', 0)));
  }
  const first = views[0] as View;
  const controls = new OrbitControls(first.camera, canvas);
  controls.target.copy(first.target);
  controls.enableDamping = false;
  controls.enabled = views.length === 1;
  controls.update();
  owned.push(controls);

  // ---- sun shadow: one map, refitted to each view before it is drawn ----
  sun.castShadow = night < 0.5;
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.bias = -0.0002;
  const fitShadow = (v: View) => {
    const shadowR = Math.min(Math.max(v.radius * 1.3, 30), 260);
    sun.position.copy(v.target).addScaledVector(sunDir, 600);
    sun.target.position.copy(v.target);
    sun.target.updateMatrixWorld();
    const sc = sun.shadow.camera;
    sc.left = -shadowR;
    sc.right = shadowR;
    sc.top = shadowR;
    sc.bottom = -shadowR;
    sc.near = 50;
    sc.far = 1400;
    sc.updateProjectionMatrix();
    sun.shadow.normalBias = ((shadowR * 2) / 4096) * 1.6;
  };

  let envTexture: Texture | null = null;
  if (p.flag('env', false)) {
    const pmrem = new PMREMGenerator(renderer);
    const envScene = new Scene();
    const envSky = new Sky();
    envSky.scale.setScalar(1000);
    for (const k of Object.keys(su)) {
      const dst = envSky.material.uniforms[k];
      const src = su[k];
      if (dst && src && typeof src.value === 'number') dst.value = src.value;
    }
    (envSky.material.uniforms.sunPosition as { value: Vector3 }).value.copy(sunDir);
    envScene.add(envSky);
    envTexture = pmrem.fromScene(envScene, 0, 1, 2000).texture;
    scene.environment = envTexture;
    scene.environmentIntensity = 0.6;
    pmrem.dispose();
    envSky.geometry.dispose();
    envSky.material.dispose();
    owned.push(envTexture);
  }

  // ---- report ----
  const total = placed.reduce((s, pl) => s + pl.triangles, 0);
  const lines = [`facade lab   lod ${lod}   ${placed.length} buildings   ${total.toLocaleString('en-US')} triangles   ${draws} draws   ${source}`];
  if (placed.length <= 8) for (const pl of placed) lines.push(`${pl.entry.id}  ${pl.entry.name ?? '(unnamed)'}  ${pl.stats.style}  ${pl.triangles.toLocaleString('en-US')} tris  detail ${pl.stats.detail}${pl.entry.facade ? '  spec' : ''}${doors.has(pl.entry.id) ? `  ${(doors.get(pl.entry.id) as DoorLink[]).length} doors from nav` : ''}`);
  hud.textContent = p.flag('hud', true) ? lines.join('\n') : '';

  const cols = views.length <= 1 ? 1 : views.length <= 4 ? 2 : 3;
  const rows = Math.ceil(views.length / cols);
  const resize = () => {
    renderer.setSize(window.innerWidth, window.innerHeight, false);
    for (const v of views) {
      v.camera.aspect = window.innerWidth / cols / (window.innerHeight / rows);
      v.camera.updateProjectionMatrix();
    }
  };
  resize();

  const draw = () => {
    renderer.info.reset();
    const cw = Math.floor(window.innerWidth / cols);
    const ch = Math.floor(window.innerHeight / rows);
    renderer.setScissorTest(views.length > 1);
    views.forEach((v, i) => {
      const col = i % cols;
      const row = Math.floor(i / cols);
      // viewport origin is bottom left; the first view goes top left
      renderer.setViewport(col * cw, (rows - 1 - row) * ch, cw, ch);
      renderer.setScissor(col * cw, (rows - 1 - row) * ch, cw, ch);
      sky.position.copy(v.camera.position);
      fitShadow(v);
      renderer.render(scene, v.camera);
    });
  };

  const stats = (): Record<string, unknown> => ({
    lod, source, quality, night,
    buildings: placed.map((pl) => ({ id: pl.entry.id, name: pl.entry.name, style: pl.stats.style, triangles: pl.triangles, detail: pl.stats.detail, budget: pl.stats.budget, dropped: pl.stats.dropped, spec: !!pl.entry.facade })),
    triangles: total,
    buildMs: Math.round(buildMs),
    views: views.length,
    facadeDraws: draws,
    geometryMB: Math.round((bytes / 1048576) * 100) / 100,
    textureMB: Math.round((mats.textureBytes / 1048576) * 100) / 100,
    textureDownloadMB: Math.round((mats.downloadBytes / 1048576) * 100) / 100,
    // what the last frame cost, all views of the page together (tools/qa/shots.mjs prints `calls`)
    calls: renderer.info.render.calls,
    frame: { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles },
    // the three counts tools/qa/shots.mjs watches to know the page has settled
    geometries: renderer.info.memory.geometries,
    textures: renderer.info.memory.textures,
    programs: renderer.info.programs?.length ?? 0,
  });

  return {
    draw,
    resize,
    stats,
    loaded: mats.load().then(() => mats.refined()),
    dispose: () => {
      scene.environment = null;
      for (const o of owned) o.dispose();
      world.clear();
      scene.clear();
    },
  };
}

async function main(): Promise<void> {
  const canvas = document.getElementById('view') as HTMLCanvasElement;
  const hud = document.getElementById('hud') as HTMLDivElement;
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: false, stencil: false, powerPreference: 'high-performance' });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  renderer.setPixelRatio(1);
  renderer.setSize(window.innerWidth, window.innerHeight, false);
  renderer.info.autoReset = false;

  let stage: Stage | null = null;
  let texturesIn = false;
  let framesSince = 0;
  let whenReady: (() => void) | null = null;

  const show = async (q: URLSearchParams): Promise<void> => {
    window.__ready = false;
    texturesIn = false;
    framesSince = 0;
    stage?.dispose();
    stage = null;
    const next = await buildStage(renderer, canvas, hud, new Params(q));
    stage = next;
    const ready = new Promise<void>((resolve) => {
      whenReady = resolve;
    });
    next.loaded.then(() => {
      if (stage === next) texturesIn = true;
    });
    await ready;
  };

  window.addEventListener('resize', () => stage?.resize());
  const frame = () => {
    if (stage) {
      stage.draw();
      window.__stats = stage.stats();
      // ready once the textures are in and a few frames have been drawn with them
      if (texturesIn && !window.__ready) {
        framesSince++;
        if (framesSince >= 4) {
          window.__ready = true;
          whenReady?.();
          whenReady = null;
        }
      }
    }
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);

  window.__shot = (query) => show(new URLSearchParams(query));
  await show(new URLSearchParams(location.search));
}

main().catch((err) => {
  console.error(err);
  const hud = document.getElementById('hud');
  if (hud) hud.textContent = `facade lab failed: ${err instanceof Error ? err.message : String(err)}`;
});
