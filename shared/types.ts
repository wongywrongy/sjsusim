/**
 * The one shared contract between tracks. Lead-owned.
 * World frame: meters, origin at Tower Hall, +X east, +Y up, -Z north.
 * Every coordinate below is already in that frame. Game code never sees lat/lon.
 */
import type { PerspectiveCamera, Scene, Vector3, WebGLRenderer } from 'three';

export type XZ = [x: number, z: number];
export type XYZ = [x: number, y: number, z: number];

/** Outer ring counter-clockwise seen from above (+Y), holes clockwise. Rings are not closed. */
export interface Polygon {
  outer: XZ[];
  holes?: XZ[][];
}

// ---------- public/data/manifest.json (Geodata writes, everyone reads) ----------

export interface Manifest {
  version: 1;
  /** NAVD88 elevation in meters that maps to Y = 0. */
  y0: number;
  buildings: BuildingEntry[];
}

export type Tier = 'landmark' | 'campus' | 'backdrop';
export type HeightSource = 'lidar' | 'osm:height' | 'osm:levels' | 'building:part' | 'default' | 'override';
export type RoofShape = 'flat' | 'gabled' | 'hipped' | 'shed' | 'pyramidal' | 'complex';

export interface BuildingEntry {
  /** OSM ID with type prefix: "w25774628" or "r22496". Stable. */
  id: string;
  name: string | null;
  /** OSM building=* value: university, house, apartments, garage... */
  kind: string;
  tier: Tier;
  /** Inside the main campus outline. */
  campus: boolean;
  /** Footprint centroid on the ground. A hand-made GLB's origin is placed here. */
  anchor: XYZ;
  /** One polygon per outer ring. */
  footprint: Polygon[];
  /** Ground height (Y) at the base. */
  baseY: number;
  /** Meters from baseY to the top of the walls (eave or parapet). */
  height: number;
  heightSource: HeightSource;
  levels: number | null;
  roof: { shape: RoofShape; ridgeHeight?: number; ridgeAzimuthDeg?: number };
  /** building:part volumes and lidar roof levels. Positions are world, heights are above baseY. */
  parts?: { footprint: Polygon; minHeight: number; height: number; roof?: RoofShape }[];
  /** Keys into the material library; `style` picks a facade preset. */
  material: { wall: string; roof: string; style?: string };
  /** "#rrggbb" measured from the city aerial photos. Absent when the measurement is unsure. */
  roofColor?: string;
  /** 2.5D collision. "footprint" uses `footprint` as walls of `height`. */
  collision: { type: 'footprint' } | { type: 'polygons'; polygons: XZ[][] } | { type: 'none' };
  /** Present = this GLB replaces the generated building. Path is relative to public/. */
  model?: {
    path: string;
    /** Cheaper GLB shown beyond lod1Distance meters (default 120). */
    lod1Path?: string;
    lod1Distance?: number;
    rotationYDeg?: number;
    scale?: number;
    shapeFinal?: boolean;
    baked?: boolean;
  };
  /** What this particular building looks like. The facade kit fills gaps from the style. */
  facade?: FacadeSpec;
  /** Interior status, see docs/INTERIORS.md. */
  interior?: { tier: 1 | 2 | 3; status: 'done' | 'approximate' | 'not started'; path?: string };
  /** e.g. ["osm:w25774628", "lidar:CA_SantaClaraCounty_2020", "override"]. */
  sources: string[];
  /** Cross-check numbers for the error report. */
  qa?: { osmHeight?: number; lidarHeight?: number; lidarPoints?: number; builtAfterLidar?: boolean };
}

export interface FacadeWindows {
  type: 'punched' | 'ribbon' | 'curtain' | 'slit' | 'none';
  /** Meters: bay spacing, opening width and height, sill height above the floor. */
  bay?: number;
  width?: number;
  height?: number;
  sill?: number;
  frameColor?: string;
  glassTint?: string;
}

/** Facade facts for one building, collected in data/building-specs/<id>.json. Bearings: the way a wall faces, 0 = north, 90 = east. */
export interface FacadeSpec {
  style?: string;
  /** Hex colors judged by eye from several photos. */
  wallColor?: string;
  trimColor?: string;
  roofColor?: string;
  storeys?: number;
  storeyHeight?: number;
  groundFloorHeight?: number;
  windows?: FacadeWindows;
  sides?: { bearingDeg: number; windows?: FacadeWindows; blank?: boolean; note?: string }[];
  /** `along` runs 0..1 from left to right, looking at the wall from outside. */
  entrances?: { bearingDeg: number; along: number; width: number; kind: 'single' | 'double' | 'lobby' | 'arcade' | 'garage' }[];
  features?: string[];
  confidence: 'photo' | 'text' | 'guess';
  sources?: string[];
}

/** props.json: hand-made models that aren't buildings (statue, fountains, arch). Source: data/overrides/props.json. */
export interface HeroProp {
  id: string;
  name: string;
  /** Relative to public/. */
  path: string;
  /** Cheaper GLB shown beyond lod1Distance meters (default 80). */
  lod1Path?: string;
  lod1Distance?: number;
  /** Where the GLB origin goes. y is the ground height unless given. */
  x: number;
  z: number;
  y?: number;
  rotationYDeg?: number;
  /** World-space outline the player can't enter. */
  collision?: XZ[];
}

// ---------- other files in public/data/ (Geodata writes) ----------

/** terrain.json; heights are in terrain.bin: Float32 little-endian, index = iz * width + ix. */
export interface TerrainMeta {
  minX: number;
  minZ: number;
  /** Meters per cell. */
  cell: number;
  width: number;
  depth: number;
  minY: number;
  maxY: number;
  source: 'lidar' | 'flat';
}

/** paths.json: roads, footways, cycleways, steps. */
export interface PathFeature {
  id: string;
  /** OSM highway=* value. */
  kind: string;
  name?: string;
  surface?: string;
  /** Meters, estimated from kind, lanes and tags. */
  width: number;
  points: XZ[];
  /** False on stairs that a building's own model already has: people walk it, but nobody draws treads for it. */
  drawn?: false;
  tags: Record<string, string>;
}

/** areas.json: lawns, parking, pitches, pools, fountains, plazas, fences, the campus outline. */
export interface AreaFeature {
  id: string;
  /** grass | parking | pitch | pool | fountain | pedestrian | garden | fence | wall | hedge | campus | ... */
  kind: string;
  name?: string;
  polygon: Polygon;
  /** True for barriers drawn as open lines; then only polygon.outer is used, as a polyline. */
  line?: boolean;
  tags: Record<string, string>;
}

/** points.json: benches, tables, lamps, bike racks, artworks, fountains... */
export interface PointFeature {
  id: string;
  kind: string;
  name?: string;
  x: number;
  y: number;
  z: number;
  tags: Record<string, string>;
}

/** trees.json: from lidar where possible. Never scattered at random. */
export interface TreeRecord {
  /** Stable across rebuilds. Refer to a tree by this, never by its place in the list. */
  id?: string;
  x: number;
  /** Ground height at the trunk. */
  y: number;
  z: number;
  height: number;
  crownRadius: number;
  /** Species key if known or inferred: "palm_fan", "palm_date", "redwood", "plane", "oak"... */
  species?: string;
  source: 'lidar' | 'osm' | 'city';
}

// ---------- public/data/nav/ (Nav track writes; map, sound, ground markings, later cars and people read) ----------
// Ids stay the same across rebuilds. `guessed` names the fields that are defaults, not map data.

/** roads.json: one entry per lane and direction. */
export interface RoadGraph {
  version: 1;
  lanes: RoadLane[];
  turns: LaneTurn[];
  junctions: RoadJunction[];
  parking: ParkingSpot[];
}

export interface RoadLane {
  id: string;
  /** OSM way id and highway=* value: "w8928130", "secondary". */
  way: string;
  kind: string;
  name?: string;
  use: 'car' | 'bike';
  /** Middle of the lane, in the direction of travel. */
  points: XZ[];
  width: number;
  /** Meters per second. */
  speed: number;
  /** Lanes beside it going the same way. */
  left?: string;
  right?: string;
  /** Junctions at its start and end. */
  from?: string;
  to?: string;
  guessed?: string[];
}

/** The way through a junction from the end of one lane to the start of another. */
export interface LaneTurn {
  id: string;
  junction: string;
  from: string;
  to: string;
  kind: 'straight' | 'left' | 'right' | 'uturn';
  points: XZ[];
  /** Ids of the walk graph crossings it drives over. */
  crosses?: string[];
  /** Index into the junction's phases that gives it green. */
  phase?: number;
}

export interface RoadJunction {
  id: string;
  x: number;
  z: number;
  control: 'signal' | 'stop' | 'yield' | 'none';
  /** Lanes that have to stop or yield here. */
  stops?: string[];
  /** Signal timing in seconds. */
  phases?: { green: number; yellow: number; allRed: number }[];
  guessed?: string[];
}

export interface ParkingSpot {
  id: string;
  x: number;
  z: number;
  /** Bearing the parked car faces: 0 = north, 90 = east. */
  bearingDeg: number;
  kind: 'curb' | 'lot';
  guessed?: string[];
}

/** walk.json: where people walk outdoors. Door nodes join it to the floors inside a building. */
export interface WalkGraph {
  version: 1;
  nodes: { id: string; x: number; z: number; door?: string }[];
  edges: WalkEdge[];
}

export interface WalkEdge {
  id: string;
  a: string;
  b: string;
  kind: 'sidewalk' | 'path' | 'crossing' | 'steps' | 'ramp' | 'open';
  points: XZ[];
  width: number;
  /** Crossings: the junction whose signal they obey and the phase in which people walk. */
  junction?: string;
  phase?: number;
  guessed?: string[];
}

/** doors.json: every way into a building. An interior uses the same door id on its side. */
export interface DoorLink {
  /** "<building id>:<n>". */
  id: string;
  building: string;
  /** Middle of the doorway, and the bearing you face when you walk out. */
  x: number;
  z: number;
  /** Floor height in the doorway, where known. */
  y?: number;
  bearingDeg: number;
  width: number;
  source: 'map' | 'model' | 'photo' | 'guess';
  /** Staff or delivery door: in the list, but it has no walk node and is never a destination. */
  service?: true;
}

// ---------- structures.json: outdoor floors and walls that are built, not ground ----------

/** Terraces, outside stairs, bridges, raised walks. World meters. Written per landmark in blender/landmarks/<name>/structure.json. */
export interface StructuresFile {
  structures: Structure[];
  /**
   * Where the ground was reshaped to fit a building (pool beds, sunken entrances), in the order they apply: a later one
   * wins. terrain.bin already has them; whoever smooths the terrain has to put them back afterwards.
   */
  terrain?: TerrainPatch[];
}

export interface TerrainPatch {
  name: string;
  /** Landmark folder it comes from. */
  from: string;
  ring: XZ[];
  y?: number;
  /** As in Structure.floors. */
  slope?: [number, number, number, number, number, number];
}

export interface Structure {
  /** Manifest entry or prop it belongs to. */
  building: string;
  /** Something to stand on. Level (`y`) or sloped: [x0, z0, y0, x1, z1, y1], linear between the two lines, constant beyond. */
  floors: { id: string; ring: XZ[]; y?: number; slope?: [number, number, number, number, number, number]; /** Step height on stairs. */ riser?: number }[];
  /** Railings and thin walls: x0, z0, x1, z1, lower and upper height. */
  walls: [number, number, number, number, number, number][];
  /** Solid outlines between two heights. If a building has any, they replace its `collision` in the manifest. */
  blocks: { ring: XZ[]; lo: number; hi: number }[];
}

// ---------- world questions for any body (App shell provides) ----------

/** Whoever is asking: the player, later a person, a cart, a car. Never assume it is the player. Meters. */
export interface Mover {
  x: number;
  /** Feet or wheel height. */
  y: number;
  z: number;
  radius: number;
  height: number;
  /** Tallest step it can climb. */
  stepUp: number;
}

/** Plain data in and out, no three.js, and it works with no GLB loaded. */
export interface WorldQuery {
  /** Height of the floor or ground under the mover: the highest one it could stand on from where it is. */
  floorAt(m: Mover): number;
  /** Slide the mover by (dx, dz) along the walls and closed doors that cross its body. */
  move(m: Mover, dx: number, dz: number): { x: number; z: number; hit: boolean };
  isFree(m: Mover): boolean;
}

// ---------- app systems (App shell provides, visual tracks plug in) ----------

export type QualityLevel = 'low' | 'medium' | 'high';

export interface GameContext {
  scene: Scene;
  camera: PerspectiveCamera;
  renderer: WebGLRenderer;
  manifest: Manifest;
  quality: QualityLevel;
  /** Ground height at a point; flat 0 until terrain loads. */
  groundAt(x: number, z: number): number;
  /** Player feet position, updated every frame. */
  player: { position: Vector3; velocity: Vector3 };
  /** Local solar time in hours [0, 24) and how dark it is (0 day, 1 night). */
  time: { hours: number; night: number; sunDir: Vector3 };
  /** Floors and walls for anything with a body, indoors or out. Use this, not groundAt, for new code that moves things. */
  query?: WorldQuery;
}

/** A track's entry point. The app shell awaits init(), then calls update() each frame. */
export interface GameSystem {
  id: string;
  init(ctx: GameContext): void | Promise<void>;
  /** Fixed 60 Hz tick on the player's clock, before update(). Everything that moves or decides runs here. */
  step?(dt: number, ctx: GameContext): void;
  /** Once per drawn frame. Drawing only. */
  update?(dt: number, ctx: GameContext): void;
  dispose?(): void;
}

// ---------- facade kit output (Facade kit writes, app and build tools read) ----------

/** Plain arrays, no three.js, so the kit runs in Node and in the browser. */
export interface MeshPart {
  /** Material library key: "brick_red", "glass", "concrete"... */
  material: string;
  positions: Float32Array;
  normals: Float32Array;
  uvs: Float32Array;
  indices: Uint32Array;
  /** Optional per-vertex ambient occlusion, 0..1. */
  ao?: Float32Array;
}

export interface FacadeResult {
  /** Vertex positions are relative to the entry's anchor. */
  parts: MeshPart[];
  triangles: number;
}

export type BuildFacade = (entry: BuildingEntry, opts: { lod: 0 | 1 | 2; seed?: number }) => FacadeResult;
