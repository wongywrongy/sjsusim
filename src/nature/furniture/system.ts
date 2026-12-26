/**
 * Street furniture as a game system: benches, picnic tables, lamp posts, bike racks, bins and bollards
 * at the mapped places (place.ts), and the mall lamps, plaza lamps, globe lamps, bollard lights, emergency
 * phones and bins the campus props track surveyed (fixed.ts), and the city's street lights and parking
 * meters (street.ts), standing on the drawn ground, drawn as instances.
 *
 *   - The city's street lights are one mast model, stretched to the height and the arm of each light. Its
 *     lens is where the Light track puts that light (points.json, the same rule), so this system keeps no
 *     lamp list for them. Masts and meters stand exactly where the city's list has them.
 *   - Surveyed spots are drawn exactly as given, with that track's models. Where one stands, the same
 *     thing from the map is left out, and a mapped waste bin elsewhere gets the same precast bin.
 *   - What stands where is plain data (`furnitureItems`, items.ts). It is filled from the map files
 *     and the ground alone, before and whether or not a model arrives, and so are the outlines nobody
 *     walks through.
 *   - Everything stands on the drawn ground. Posts, bins and bollards stand plumb on the ground under
 *     their middle; benches, tables and rack hoops lean with a slope so that every foot touches (layout.ts).
 *   - Each kind has a near model and a far model. The far ones (78 kB together) load at the start; a
 *     kind's near model loads the first time something of that kind comes close, and the far model is
 *     drawn until it has arrived.
 *   - One draw call per kind and level that has something to show: `update()` sorts the items into the
 *     two by their distance to the eye, and rewrites the instance buffers only when that changes.
 *   - One material for everything. The models carry their look in the vertices: colour (albedo x ambient
 *     occlusion), metalness and roughness in the two texture coordinates, and an alpha that is 1 only on
 *     the lamp globe, which glows when the lamps are on.
 *   - Shadows: what is close casts one, and so does every lamp post in sight on medium and high. All of
 *     them are cast by the far model (a third instanced mesh per kind that only the shadow passes draw),
 *     because a shadow pass repeats every triangle and the near models have seven times as many.
 */
import { BufferAttribute, type BufferGeometry, DynamicDrawUsage, Group, InstancedMesh, type IUniform, Matrix4, type Mesh, MeshStandardMaterial, type Object3D, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { AreaFeature, GameContext, GameSystem, PathFeature, PointFeature, Polygon, QualityLevel, XZ } from '../../../shared/types';
import { downloadBytes, fetchBuffer, fetchJson, fetchList, hasFile, track } from '../data';
import { currentGround, whenGround } from '../ground/current';
import type { GroundHit } from '../ground/query';
import { SURF } from '../ground/surfaces';
import type { GroundClip } from '../ground/view';
import { groundLampLights, isLamp } from '../lamps';
import { mappedPoints, PROPS_INDEX, surveyedItems, type PropsFile } from './fixed';
import { ALL_FURNITURE_KINDS, furnitureItems, LAMP_KINDS, type FurnitureItem, type FurnitureKind } from './items';
import { FAR, FOOTPRINTS, HIDDEN, NEAR, footprintRing, lodBands, newStand, nextLevel, scaleMatrix, standOn, writeMatrix, type Footprint, type LodBands, type Stand } from './layout';
import { emptyReport, placeFurniture, type PlaceInput, type PlaceReport } from './place';
import { MAST, streetItems } from './street';

export interface FurnitureSystemOptions {
  /** Place only what stands inside this circle (the lab). */
  clip?: GroundClip | null;
  /**
   * More items to draw besides the mapped ones (the lab's showcase row). They are stood on the ground
   * like the others but get no collider and are not added to `furnitureItems`.
   */
  extra?: FurnitureItem[];
  /** Add an outline per item to `world.collision` so nobody walks through a bench. Default true. */
  colliders?: boolean;
}

/** What `scene.getObjectByName('nature:furniture').userData` holds. Kept up to date in place. */
export interface FurnitureStats {
  /** Mapped items on the whole map (the length of `furnitureItems`), and by kind. */
  placed: number;
  placedByKind: Record<FurnitureKind, number>;
  /** Items this system draws: the placed ones inside the circle plus the extra ones. */
  items: Record<FurnitureKind, number>;
  extra: number;
  /** Instances in the picture now, per level of detail and per kind as [near model, far model]. */
  drawn: { lod0: number; lod1: number };
  drawnByKind: Record<FurnitureKind, [number, number]>;
  /** Triangles and draw calls of the main pass, before the camera's own culling. */
  triangles: number;
  drawCalls: number;
  /** Instanced meshes drawn into each shadow pass, and their triangles (per pass, at most; all are far models). */
  shadowCasters: number;
  shadowTriangles: number;
  /** Vertex and index data of the loaded models, and the instance matrices. */
  geometryBytes: number;
  instanceBytes: number;
  /** Bytes downloaded so far from models/nature/furniture/ and of the campus props models drawn here, and the model files. */
  downloadBytes: number;
  files: string[];
  /**
   * Mapped things left out, by kind and reason; things drawn with a stand-in model; things placed otherwise
   * than the plain rules say because of the ground there (a basin, a road, a building); points that do not
   * stand exactly where they are mapped, and the furthest one moved in meters.
   */
  skipped: Record<string, number>;
  standIns: Record<string, number>;
  adjusted: Record<string, number>;
  moved: number;
  maxMove: number;
  /** Wide items with a foot over a curb or a step (ids, 12 at most), and wide items that lean with sloping ground. */
  hanging: number;
  hangingIds: string[];
  leaning: number;
  /** The steepest lean among the drawn items, in percent. */
  maxLean: number;
  /** Outlines this system has in the collision world. They are added once the drawn ground is there. */
  colliders: number;
  /** What the heights were read from. */
  standsOn: 'drawn ground' | 'groundAt' | 'nothing yet';
  /** Meters beyond which nothing is drawn, and how lit the lamp globes are (0 to 1). */
  far: number;
  lampLevel: number;
}

const DIR = 'models/nature/furniture/';
const INDEX = `${DIR}furniture.json`;
const LOD_KEYS = ['lod0', 'lod1'] as const;

/** Meters from the eye within which the near model is drawn. Small things are swapped closer. */
const NEAR_RANGE: Record<FurnitureKind, number> = {
  bench: 25, picnic_table: 25, lamp_post: 25, waste_bin: 25, bike_rack: 15, bollard: 15,
  mall_lamp: 25, mall_lamp_blue: 25, plaza_lamp: 25, globe_lamp: 25, path_bollard_light: 15, emergency_phone: 25, precast_bin: 25, recycling_bin: 25, round_planter: 25,
  street_light: 40, parking_meter: 15, parking_meter_twin: 15,
};
/** Nothing is drawn beyond this, per quality level. */
const FAR_RANGE: Record<QualityLevel, number> = { low: 120, medium: 250, high: 350 };
/**
 * Small things are not drawn as far as that: a rack or a bollard is ten pixels high at 85 m. On high they go on for a while.
 * Everything fades out over the last part of its way (`FADE`), so that nothing pops.
 */
const FAR_CAP: Partial<Record<FurnitureKind, number>> = {
  parking_meter: 90, parking_meter_twin: 90, bike_rack: 85, bollard: 85, path_bollard_light: 100, bench: 120, picnic_table: 130,
  waste_bin: 110, precast_bin: 110, recycling_bin: 110, round_planter: 130, emergency_phone: 180,
};
const FAR_CAP_SCALE: Record<QualityLevel, number> = { low: 0.8, medium: 1, high: 1.6 };
const FADE = 0.25;
/** Kinds whose far model casts a shadow on medium and high: posts tall enough for the shadow to be missed. */
const FAR_SHADOWS: ReadonlySet<FurnitureKind> = new Set<FurnitureKind>([...LAMP_KINDS, 'street_light']);
/** A camera that moves further than this in one frame was put somewhere else: levels start afresh, so a view looks the same however it was reached. */
const JUMP = 10;

/**
 * The lamp globes follow `ctx.time.night`: dark below the first value, fully lit above the second. The
 * same span the Light track switches its lamp light on over (sun 1.2 degrees up to 2.4 degrees down).
 */
const LAMPS_ON: [number, number] = [0.14, 0.55];
/**
 * How bright a lit globe is on the screen: its radiance times the exposure, before its own near-white
 * colour. Through ACES tone mapping this comes out as a warm white, about (246, 233, 208). Much more
 * and the tone mapping bleaches it to plain white.
 */
const GLOW: [number, number, number] = [2.64, 1.45, 0.63];

interface ModelInfo {
  files?: { lod0?: string; lod1?: string };
  bbox?: { min?: number[]; max?: number[] };
  /** What stands on the ground, where the bbox is wider (a street light's arm): [x, z] of two corners. */
  foot?: { min?: number[]; max?: number[] };
  /** Middle of the lamp in the model's frame. For the street light: [0, the height it is built at, its arm]. */
  light?: number[];
}

/** The footprint campus_props.json gives for a model (its "foot": [x, z] of two corners), or null. */
function footOf(foot: { min?: number[]; max?: number[] } | undefined): Footprint | null {
  const min = foot?.min;
  const max = foot?.max;
  if (!min || !max) return null;
  const box: Footprint = { minX: Number(min[0]), maxX: Number(max[0]), minZ: Number(min[1]), maxZ: Number(max[1]) };
  return Number.isFinite(box.minX + box.maxX + box.minZ + box.maxZ) && box.maxX > box.minX && box.maxZ > box.minZ ? box : null;
}

interface Bucket {
  mesh: InstancedMesh;
  geometry: BufferGeometry;
  triangles: number;
  bytes: number;
}

type LoadState = 'none' | 'loading' | 'ready' | 'failed';

interface KindState {
  kind: FurnitureKind;
  bands: LodBands;
  box: Footprint;
  files: [string | null, string | null];
  items: FurnitureItem[];
  /** 16 numbers per item. */
  matrices: Float32Array;
  /** HIDDEN, NEAR or FAR per item: what its distance asks for. */
  levels: Int8Array;
  /** [near model, far model]. */
  buckets: [Bucket | null, Bucket | null];
  state: [LoadState, LoadState];
  drawn: [number, number];
  /** The far model once more, holding the items that are close: drawn in the shadow passes only. */
  shade: InstancedMesh | null;
  /** Items at level NEAR, whichever model shows them. */
  close: number;
  /** The items changed: fill the buckets again whatever the levels say. */
  stale: boolean;
}

/** The shell's collision world, reached without importing the shell. */
interface Walls {
  addRing(id: string, ring: XZ[]): void;
}

/** Outlines already added, per collision world: it has no way to take one out again, so none is added twice. */
const walled = new WeakMap<object, Set<string>>();

const IDENTITY = new Matrix4();
const NEEDED = ['position', 'normal', 'uv', 'color'];

/** The one geometry of a model file: its meshes in the file's own frame, merged when there are several. */
function geometryOf(root: Object3D): BufferGeometry {
  root.updateMatrixWorld(true);
  const parts: BufferGeometry[] = [];
  root.traverse((o) => {
    const m = o as Mesh;
    if (!m.isMesh) return;
    const g = m.matrixWorld.equals(IDENTITY) ? m.geometry : m.geometry.clone().applyMatrix4(m.matrixWorld);
    for (const name of Object.keys(g.attributes)) if (!NEEDED.includes(name)) g.deleteAttribute(name);
    for (const name of NEEDED) if (!g.getAttribute(name)) throw new Error(`a mesh has no "${name}" attribute`);
    if (g.getAttribute('color').itemSize !== 4) throw new Error('vertex colours have no alpha (the lamp mask)');
    parts.push(g);
    // the file's own material is not used
    for (const mat of Array.isArray(m.material) ? m.material : [m.material]) mat.dispose();
  });
  if (parts.length === 0) throw new Error('no mesh inside');
  if (parts.length === 1) return parts[0]!;
  const merged = mergeGeometries(parts, false);
  if (!merged) throw new Error('its meshes have different vertex layouts');
  for (const p of parts) p.dispose();
  return merged;
}

/** The footprint furniture.json gives for a model, or null when it is missing or makes no sense. */
function footprintOf(bbox: ModelInfo['bbox']): Footprint | null {
  const min = bbox?.min;
  const max = bbox?.max;
  if (!min || !max) return null;
  const box: Footprint = { minX: Number(min[0]), maxX: Number(max[0]), minZ: Number(min[2]), maxZ: Number(max[2]) };
  return Number.isFinite(box.minX + box.maxX + box.minZ + box.maxZ) && box.maxX > box.minX && box.maxZ > box.minZ ? box : null;
}

function bytesOf(g: BufferGeometry): number {
  let n = g.index ? g.index.array.byteLength : 0;
  for (const a of Object.values(g.attributes)) n += (a.array as ArrayBufferView).byteLength;
  return n;
}

/**
 * One opaque material for all furniture. Metalness and roughness come from the texture coordinates, the
 * glow from the colour's alpha. It must stay opaque: that is what makes three write an alpha of 1 whatever
 * the vertex alpha says.
 * With `fades` things dissolve towards the reach of their kind (`aReach` on every vertex, meters), each as a whole.
 */
function createMaterial(glow: IUniform<Vector3>, fades = false): MeshStandardMaterial {
  const material = new MeshStandardMaterial({ vertexColors: true });
  material.name = 'nature:furniture';
  material.onBeforeCompile = (shader) => {
    shader.uniforms['uFurnGlow'] = glow;
    const put = (source: string, find: string, text: string): string => {
      if (!source.includes(find)) {
        console.error(`[nature] furniture material: "${find}" is not in this three.js shader; metal, roughness or lamp glow will be wrong`);
        return source;
      }
      return source.replace(find, text);
    };
    let v = shader.vertexShader;
    v = put(v, '#include <common>', '#include <common>\nvarying vec2 vFurn;');
    v = put(v, '#include <color_vertex>', '#include <color_vertex>\n\tvFurn = uv;');
    if (fades) {
      v = put(v, 'varying vec2 vFurn;', 'varying vec2 vFurn;\nattribute float aReach;\nflat varying float vFurnLeft;');
      v = put(v, 'vFurn = uv;', `vFurn = uv;\n\tvFurnLeft = ( aReach - distance( ( modelMatrix * instanceMatrix[ 3 ] ).xyz, cameraPosition ) ) / ( aReach * ${FADE} );`);
    }
    shader.vertexShader = v;
    let f = shader.fragmentShader;
    f = put(f, '#include <common>', '#include <common>\nvarying vec2 vFurn;\nuniform vec3 uFurnGlow;');
    f = put(f, '#include <roughnessmap_fragment>', 'float roughnessFactor = clamp( vFurn.y, 0.05, 1.0 );');
    f = put(f, '#include <metalnessmap_fragment>', 'float metalnessFactor = clamp( vFurn.x, 0.0, 1.0 );');
    f = put(f, '#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n#ifdef USE_COLOR_ALPHA\n\ttotalEmissiveRadiance += uFurnGlow * vColor.rgb * vColor.a;\n#endif');
    if (fades) {
      f = put(f, 'varying vec2 vFurn;', 'varying vec2 vFurn;\nflat varying float vFurnLeft;');
      f = put(f, '#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n\tif ( vFurnLeft < fract( 52.9829189 * fract( dot( gl_FragCoord.xy, vec2( 0.06711056, 0.00583715 ) ) ) ) ) discard;');
    }
    shader.fragmentShader = f;
  };
  material.customProgramCacheKey = () => `nature-furniture-2${fades ? '-fade' : ''}`;
  return material;
}

const perKind = <T>(make: () => T): Record<FurnitureKind, T> => Object.fromEntries(ALL_FURNITURE_KINDS.map((k) => [k, make()])) as Record<FurnitureKind, T>;
const countByKind = (): Record<FurnitureKind, number> => perKind(() => 0);

const emptyStats = (far: number): FurnitureStats => ({
  placed: 0,
  placedByKind: countByKind(),
  items: countByKind(),
  extra: 0,
  drawn: { lod0: 0, lod1: 0 },
  drawnByKind: perKind((): [number, number] => [0, 0]),
  triangles: 0,
  drawCalls: 0,
  shadowCasters: 0,
  shadowTriangles: 0,
  geometryBytes: 0,
  instanceBytes: 0,
  downloadBytes: 0,
  files: [],
  skipped: {},
  standIns: {},
  adjusted: {},
  moved: 0,
  maxMove: 0,
  hanging: 0,
  hangingIds: [],
  leaning: 0,
  maxLean: 0,
  colliders: 0,
  standsOn: 'nothing yet',
  far,
  lampLevel: 0,
});

export function createFurnitureSystem(options: FurnitureSystemOptions = {}): GameSystem {
  /** Goes up on every init() and dispose(): work started for an earlier run drops its result. */
  let run = 0;
  let group: Group | null = null;
  let material: MeshStandardMaterial | null = null;
  /** For the far models. */
  let fading: MeshStandardMaterial | null = null;
  let kinds: KindState[] = [];
  let quality: QualityLevel = 'medium';
  let stats = emptyStats(FAR_RANGE.medium);
  let report: PlaceReport = emptyReport();
  let filled = false;
  let data: Pick<PlaceInput, 'points' | 'areas' | 'paths'> = { points: [], areas: [], paths: [] };
  /** The surveyed spots of the campus props track, the folder of its models, and the building footprints. */
  let surveyed: FurnitureItem[] = [];
  let propsDir = '';
  let footprints: Polygon[] = [];
  /** The size the street light model is built at. */
  let mast = MAST;
  const glow: IUniform<Vector3> = { value: new Vector3() };
  /** Where the eye was at the last update(); NaN makes the next one sort everything afresh. */
  const eye = new Vector3(Number.NaN, 0, 0);
  const at = new Vector3();
  const loader = new GLTFLoader();
  const hit: GroundHit = { y: 0, surf: 0, weight: 1, nx: 0, ny: 1, nz: 0 };
  const stand: Stand = newStand();

  const writeStats = (): void => {
    let triangles = 0;
    let drawCalls = 0;
    let shadowCasters = 0;
    let shadowTriangles = 0;
    let geometryBytes = 0;
    let instanceBytes = 0;
    stats.drawn.lod0 = 0;
    stats.drawn.lod1 = 0;
    for (const k of kinds) {
      stats.items[k.kind] = k.items.length;
      stats.drawnByKind[k.kind] = [k.drawn[0], k.drawn[1]];
      stats.drawn.lod0 += k.drawn[0];
      stats.drawn.lod1 += k.drawn[1];
      for (const lod of [NEAR, FAR] as const) {
        const b = k.buckets[lod];
        if (!b) continue;
        geometryBytes += b.bytes;
        instanceBytes += (b.mesh.instanceMatrix.array as Float32Array).byteLength;
        const n = k.drawn[lod];
        if (n === 0) continue;
        drawCalls++;
        triangles += n * b.triangles;
        if (b.mesh.castShadow) {
          shadowCasters++;
          shadowTriangles += n * b.triangles;
        }
      }
      const far = k.buckets[FAR];
      if (k.shade && far) {
        instanceBytes += (k.shade.instanceMatrix.array as Float32Array).byteLength;
        if (k.close > 0) {
          shadowCasters++;
          shadowTriangles += k.close * far.triangles;
        }
      }
    }
    stats.triangles = triangles;
    stats.drawCalls = drawCalls;
    stats.shadowCasters = shadowCasters;
    stats.shadowTriangles = shadowTriangles;
    stats.geometryBytes = geometryBytes;
    stats.instanceBytes = instanceBytes;
    stats.downloadBytes = downloadBytes(DIR) + (propsDir ? kinds.reduce((n, k) => n + k.files.reduce((m, f) => m + (f?.startsWith(propsDir) ? downloadBytes(f) : 0), 0), 0) : 0);
    stats.files = kinds.flatMap((k) => k.files.filter((f, lod): f is string => f !== null && k.state[lod] === 'ready')).sort();
  };

  /** Put a kind's items into its instanced meshes by their levels. */
  const fill = (k: KindState): void => {
    const near = k.buckets[NEAR];
    const far = k.buckets[FAR];
    const toNear = near ? (near.mesh.instanceMatrix.array as Float32Array) : null;
    const toFar = far ? (far.mesh.instanceMatrix.array as Float32Array) : null;
    const toShade = k.shade ? (k.shade.instanceMatrix.array as Float32Array) : null;
    const from = k.matrices;
    let n0 = 0;
    let n1 = 0;
    let close = 0;
    for (let i = 0; i < k.items.length; i++) {
      const level = k.levels[i]!;
      if (level === HIDDEN) continue;
      if (level === NEAR && toShade) {
        const o = close++ * 16;
        for (let j = 0; j < 16; j++) toShade[o + j] = from[i * 16 + j]!;
      }
      // the far model stands in for a near model that is still on its way
      const to = level === NEAR && toNear ? toNear : toFar;
      if (!to) continue;
      const o = (to === toNear ? n0++ : n1++) * 16;
      for (let j = 0; j < 16; j++) to[o + j] = from[i * 16 + j]!;
    }
    k.drawn = [n0, n1];
    k.close = close;
    for (const [mesh, n] of [[near?.mesh, n0], [far?.mesh, n1], [k.shade, close]] as const) {
      if (!mesh) continue;
      mesh.count = n;
      mesh.visible = n > 0;
      if (n === 0) continue;
      mesh.instanceMatrix.clearUpdateRanges();
      mesh.instanceMatrix.addUpdateRange(0, n * 16);
      mesh.instanceMatrix.needsUpdate = true;
      mesh.computeBoundingSphere();
    }
    k.stale = false;
  };

  const makeMesh = (k: KindState, geometry: BufferGeometry, name: string): InstancedMesh => {
    const mesh = new InstancedMesh(geometry, name === LOD_KEYS[FAR] ? fading! : material!, Math.max(1, k.items.length));
    mesh.name = `furniture:${k.kind}:${name}`;
    mesh.instanceMatrix.setUsage(DynamicDrawUsage);
    mesh.count = 0;
    mesh.visible = false;
    mesh.matrixAutoUpdate = false;
    group!.add(mesh);
    return mesh;
  };

  const makeBucket = (k: KindState, lod: 0 | 1, geometry: BufferGeometry): Bucket => {
    const mesh = makeMesh(k, geometry, LOD_KEYS[lod]);
    // What is close casts through the kind's shadow mesh (makeShade). Far things cast nothing, except lamp
    // posts on medium and high: a post is tall enough for its shadow to be missed.
    mesh.castShadow = lod === FAR && FAR_SHADOWS.has(k.kind) && quality !== 'low';
    mesh.receiveShadow = true;
    return { mesh, geometry, triangles: (geometry.index ? geometry.index.count : geometry.getAttribute('position').count) / 3, bytes: bytesOf(geometry) };
  };

  /**
   * The mesh that casts the shadows of the items that are close, with the far model's geometry. It is in
   * the scene like any other mesh, but holds no instances while the picture itself is drawn (three then
   * skips the draw call), so only the shadow passes, which come first in a frame, draw it.
   */
  const makeShade = (k: KindState, geometry: BufferGeometry): InstancedMesh => {
    const mesh = makeMesh(k, geometry, 'shadow');
    mesh.castShadow = true;
    mesh.receiveShadow = false;
    mesh.onBeforeRender = () => {
      mesh.count = 0;
    };
    mesh.onAfterRender = () => {
      mesh.count = k.close;
    };
    return mesh;
  };

  /** Download one model of a kind and put it to use. Never rejects; the promise ends when the model is in the scene. */
  const load = (ctx: GameContext, k: KindState, lod: 0 | 1): Promise<void> => {
    if (k.state[lod] !== 'none') return Promise.resolve();
    k.state[lod] = 'loading';
    const mine = run;
    const file = k.files[lod];
    return track(
      ctx,
      (async () => {
        try {
          if (!file) throw new Error('no model file is listed for it');
          const gltf = await loader.parseAsync(await fetchBuffer(ctx, file), '');
          const geometry = geometryOf(gltf.scene);
          if (mine !== run || !group) {
            geometry.dispose();
            return;
          }
          if (lod === FAR) geometry.setAttribute('aReach', new BufferAttribute(new Float32Array(geometry.getAttribute('position').count).fill(Math.sqrt(k.bands.farIn)), 1));
          k.buckets[lod] = makeBucket(k, lod, geometry);
          if (lod === FAR) k.shade = makeShade(k, geometry);
          k.state[lod] = 'ready';
          fill(k);
          writeStats();
        } catch (e) {
          if (mine !== run) return;
          k.state[lod] = 'failed';
          console.warn(`[nature] furniture: ${file ?? `${k.kind} ${LOD_KEYS[lod]}`} is not usable (${(e as Error).message})${lod === NEAR ? '; the far model is drawn instead' : ''}`);
        }
      })(),
    );
  };

  /**
   * Place everything from the map data, stand it on the ground as it is now and hand the items to the
   * kinds. Run at the start, and again when the drawn ground arrives after this system.
   */
  const arrange = (ctx: GameContext): void => {
    const ground = currentGround();
    report = emptyReport();
    // Not placed from the map: lamps on roof decks, and what the survey has at the same spot.
    const mapped = mappedPoints(data.points, surveyed, footprints, isLamp);
    const input: PlaceInput = { ...data, points: mapped.points };
    if (ground) input.surfaceAt = (x, z) => (ground.sample(x, z, hit) ? hit.surf : null);
    const fromMap = placeFurniture(input, report);
    for (const [why, n] of Object.entries(mapped.skipped)) report.skipped[why] = (report.skipped[why] ?? 0) + n;
    // A mapped bin gets the precast bin of the survey when that model is there; our own bin is the fallback.
    const bin: FurnitureKind = kinds.some((k) => k.kind === 'precast_bin' && k.files[FAR]) ? 'precast_bin' : 'waste_bin';
    for (const it of fromMap) if (it.kind === 'waste_bin') it.kind = bin;
    // Surveyed spots that have a model, exactly where they were surveyed.
    const fixed = surveyed.filter((s) => kinds.some((k) => k.kind === s.kind && k.files[FAR])).map((s) => ({ ...s }));
    if (fixed.length < surveyed.length) report.skipped['surveyed spot: no model file'] = surveyed.length - fixed.length;
    if (ground) {
      for (const it of fixed) {
        const surf = ground.sample(it.x, it.z, hit) ? hit.surf : null;
        if (surf === SURF.slab) report.adjusted['surveyed spot: stands inside a building footprint'] = (report.adjusted['surveyed spot: stands inside a building footprint'] ?? 0) + 1;
        else if (surf === SURF.road) report.adjusted['surveyed spot: stands on a carriageway'] = (report.adjusted['surveyed spot: stands on a carriageway'] ?? 0) + 1;
      }
    }
    // The city's street lights and parking meters, exactly where its list has them.
    const listed = streetItems(data.points, data.paths, mast);
    const street = listed.filter((s) => kinds.some((k) => k.kind === s.kind && k.files[FAR]));
    if (street.length < listed.length) report.skipped['street light or parking meter: no model file'] = listed.length - street.length;
    if (ground) {
      for (const it of street) {
        const surf = ground.sample(it.x, it.z, hit) ? hit.surf : null;
        const why = surf === SURF.slab ? 'stands inside a building footprint' : surf === SURF.road ? 'stands on a carriageway' : null;
        if (why) report.adjusted[`${it.kind}: ${why}`] = (report.adjusted[`${it.kind}: ${why}`] ?? 0) + 1;
      }
    }
    const placed = [...fromMap, ...fixed, ...street].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
    const heightAt = ground ? (x: number, z: number): number => ground.heightAt(x, z) : (x: number, z: number): number => ctx.groundAt(x, z);
    const hanging: string[] = [];
    const stoodOn = (it: FurnitureItem, box: Footprint): number => {
      standOn(heightAt, it, box, stand);
      if (stand.gap > 0) hanging.push(it.id);
      return Math.round(stand.y * 1000) / 1000;
    };
    const boxOf = (kind: FurnitureKind): Footprint => kinds.find((k) => k.kind === kind)?.box ?? FOOTPRINTS[kind];

    stats.placedByKind = countByKind();
    for (const it of placed) {
      it.y = stoodOn(it, boxOf(it.kind));
      stats.placedByKind[it.kind]++;
    }
    furnitureItems.length = 0;
    for (const it of placed) furnitureItems.push(it);
    filled = true;

    const clip = options.clip ?? null;
    const shown = clip ? placed.filter((it) => Math.hypot(it.x - clip.x, it.z - clip.z) <= clip.radius) : placed;
    // The caller's extra items are left as they are: copies are stood on the ground.
    const extra = (options.extra ?? [])
      .filter((e) => ALL_FURNITURE_KINDS.includes(e.kind) && Number.isFinite(e.x) && Number.isFinite(e.z))
      .map((e) => ({ ...e, kind: e.kind === 'waste_bin' ? bin : e.kind }));
    for (const e of extra) e.y = stoodOn(e, boxOf(e.kind));

    let leaning = 0;
    let maxLean = 0;
    for (const k of kinds) {
      k.items = [...shown, ...extra].filter((it) => it.kind === k.kind);
      k.matrices = new Float32Array(k.items.length * 16);
      k.items.forEach((it, i) => {
        // once more for the lean, which is no part of the item: wide things follow sloping ground with all their feet
        standOn(heightAt, it, k.box, stand);
        writeMatrix(k.matrices, i * 16, it.x, it.y, it.z, it.bearing, stand.slopeX, stand.slopeZ);
        if (it.scale) scaleMatrix(k.matrices, i * 16, it.scale[0], it.scale[1], it.scale[2]);
        const lean = Math.hypot(stand.slopeX, stand.slopeZ);
        if (lean > 0.002) leaning++;
        if (lean > maxLean) maxLean = lean;
      });
      k.levels = new Int8Array(k.items.length).fill(HIDDEN);
      k.stale = true;
      for (const lod of [NEAR, FAR] as const) {
        const b = k.buckets[lod];
        if (!b || b.mesh.instanceMatrix.count >= k.items.length) continue;
        // more items than the mesh was made for: a new mesh on the same geometry
        group?.remove(b.mesh);
        b.mesh.dispose();
        b.mesh = makeBucket(k, lod, b.geometry).mesh;
      }
      const far = k.buckets[FAR];
      if (k.shade && far && k.shade.instanceMatrix.count < k.items.length) {
        group?.remove(k.shade);
        k.shade.dispose();
        k.shade = makeShade(k, far.geometry);
      }
    }
    eye.x = Number.NaN; // the next update() sorts everything afresh

    // Outlines cannot be taken back, so they wait for the drawn ground: only then is it known which
    // mapped things stand inside a building footprint and are left out.
    if (options.colliders !== false && ground) {
      const walls = (ctx as { world?: { collision?: Partial<Walls> } }).world?.collision;
      if (walls && typeof walls.addRing === 'function') {
        let done = walled.get(walls);
        if (!done) walled.set(walls, (done = new Set()));
        let n = 0;
        for (const it of shown) {
          n++;
          if (done.has(it.id)) continue;
          done.add(it.id);
          walls.addRing(`furniture:${it.id}`, footprintRing(it, boxOf(it.kind)));
        }
        stats.colliders = n;
      }
    }

    // The Light track's lamp list gets the heights the posts now stand at.
    groundLampLights(ctx);

    stats.placed = placed.length;
    stats.extra = extra.length;
    stats.skipped = report.skipped;
    stats.standIns = report.standIns;
    stats.adjusted = report.adjusted;
    stats.moved = report.moved;
    stats.maxMove = report.maxMove;
    stats.hanging = hanging.length;
    stats.hangingIds = hanging.slice(0, 12);
    stats.leaning = leaning;
    stats.maxLean = Math.round(maxLean * 1000) / 10;
    stats.standsOn = ground ? 'drawn ground' : 'groundAt';
    writeStats();
  };

  return {
    id: 'nature-furniture',

    async init(ctx) {
      const mine = ++run;
      quality = ctx.quality;
      stats = emptyStats(FAR_RANGE[quality]);
      group = new Group();
      group.name = 'nature:furniture';
      group.userData = stats;
      group.matrixAutoUpdate = false;
      ctx.scene.add(group);
      material = createMaterial(glow);
      fading = createMaterial(glow, true);

      const [index, props, points, areas, paths] = await track(
        ctx,
        Promise.all([
          hasFile(ctx, INDEX)
            ? fetchJson<{ models?: Record<string, ModelInfo | undefined> }>(ctx, INDEX).catch((e: Error) => {
                console.warn(`[nature] furniture: ${INDEX} is not usable (${e.message}); nothing is drawn`);
                return null;
              })
            : Promise.resolve(null),
          hasFile(ctx, PROPS_INDEX)
            ? fetchJson<PropsFile>(ctx, PROPS_INDEX).catch((e: Error) => {
                console.warn(`[nature] furniture: ${PROPS_INDEX} is not usable (${e.message}); the surveyed lamps, phones and bins are not drawn`);
                return null;
              })
            : Promise.resolve(null),
          fetchList<PointFeature>(ctx, 'data/points.json', 'nature'),
          fetchList<AreaFeature>(ctx, 'data/areas.json', 'nature'),
          fetchList<PathFeature>(ctx, 'data/paths.json', 'nature'),
        ]),
      );
      if (mine !== run) return;
      data = { points, areas, paths };
      surveyed = surveyedItems(props);
      propsDir = typeof props?.dir === 'string' ? props.dir.replace(/\/*$/, '/') : '';
      footprints = (ctx.manifest?.buildings ?? []).flatMap((b) => b.footprint ?? []);

      const far = FAR_RANGE[quality];
      const built = index?.models?.['street_light']?.light;
      mast = built && built[1]! > 1 && built[2]! > 0.1 ? { height: built[1]!, arm: built[2]! } : MAST;
      const under = (dir: string, file: string | undefined): string | null => (file && dir ? dir + file : null);
      kinds = ALL_FURNITURE_KINDS.map((kind): KindState => {
        // our own model, else the campus props track's
        const info = index?.models?.[kind];
        const prop = info ? undefined : props?.models?.[kind];
        return {
          kind,
          bands: lodBands(Math.min(NEAR_RANGE[kind], far), Math.min(far, (FAR_CAP[kind] ?? far) * FAR_CAP_SCALE[quality])),
          box: (info ? (footOf(info.foot) ?? footprintOf(info.bbox)) : footOf(prop?.foot)) ?? FOOTPRINTS[kind],
          files: info ? [under(DIR, info.files?.lod0), under(DIR, info.files?.lod1)] : [under(propsDir, prop?.files?.lod0), under(propsDir, prop?.files?.lod1)],
          items: [],
          matrices: new Float32Array(0),
          levels: new Int8Array(0),
          buckets: [null, null],
          state: ['none', 'none'],
          drawn: [0, 0],
          shade: null,
          close: 0,
          stale: false,
        };
      });

      arrange(ctx);
      // The far models of the kinds that have something to show; near models wait until something is close.
      // Not awaited: the game goes on, and screenshots wait for them through track().
      for (const k of kinds) if (k.items.length > 0) void load(ctx, k, FAR);

      // No drawn ground yet (the ground system starts later, or does not run): stand everything again when it comes.
      if (!currentGround()) {
        void whenGround().then(() => {
          if (mine !== run) return;
          arrange(ctx);
          for (const k of kinds) if (k.items.length > 0) void load(ctx, k, FAR);
        });
      }
    },

    update(_dt, ctx) {
      if (!group) return;
      // Lamp globes: a plain function of how dark it is, so a picture at an hour looks the same however the hour was reached.
      // A lamp seen directly is as bright on the screen in the dusk as in the dead of night, so the exposure is divided out.
      const t = Math.min(1, Math.max(0, (ctx.time.night - LAMPS_ON[0]) / (LAMPS_ON[1] - LAMPS_ON[0])));
      const level = t * t * (3 - 2 * t);
      const lit = level / Math.max(0.05, ctx.renderer.toneMappingExposure || 1);
      glow.value.set(GLOW[0] * lit, GLOW[1] * lit, GLOW[2] * lit);
      stats.lampLevel = Math.round(level * 1000) / 1000;
      if (!group.visible) return;

      const p = ctx.camera.getWorldPosition(at);
      const jumped = !(eye.distanceToSquared(p) < JUMP * JUMP);
      eye.copy(p);
      let changed = false;
      for (const k of kinds) {
        let differs = k.stale;
        let close = false;
        const levels = k.levels;
        for (let i = 0; i < k.items.length; i++) {
          const it = k.items[i]!;
          const dx = it.x - p.x;
          const dy = it.y - p.y;
          const dz = it.z - p.z;
          const next = nextLevel(jumped ? HIDDEN : levels[i]!, dx * dx + dy * dy + dz * dz, k.bands);
          if (next !== levels[i]) {
            levels[i] = next;
            differs = true;
          }
          if (next === NEAR) close = true;
        }
        if (close && k.state[NEAR] === 'none') void load(ctx, k, NEAR);
        if (differs) {
          fill(k);
          changed = true;
        }
      }
      if (changed) writeStats();
    },

    dispose() {
      run++;
      for (const k of kinds) {
        for (const b of k.buckets) {
          if (!b) continue;
          b.mesh.removeFromParent();
          b.mesh.dispose();
          b.geometry.dispose();
        }
        k.buckets = [null, null];
        k.shade?.removeFromParent();
        k.shade?.dispose();
        k.shade = null;
      }
      kinds = [];
      group?.removeFromParent();
      group = null;
      material?.dispose();
      fading?.dispose();
      material = fading = null;
      data = { points: [], areas: [], paths: [] };
      surveyed = [];
      footprints = [];
      if (filled) furnitureItems.length = 0;
      filled = false;
    },
  };
}
