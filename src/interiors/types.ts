/**
 * An interior as data. One JSON file per building holds everything the game needs to use the building: floors, walls,
 * doors, rooms, lights, furniture. It loads and answers on its own; the GLB files it names only hold what you see.
 * Written by blender/interiors/ (by hand-written plans like student_union/ or from a short spec by kit/simple.py),
 * read by data.ts. README.md in this folder explains how to add a building.
 *
 * Positions are [u, v] in the building's own grid (`frame`), so walls sit on round numbers and a building at an odd
 * angle is as easy to author as a square one. Heights are metres of world Y. They are NOT relative to the manifest
 * anchor: an entry's `baseY` is the lowest ground along its outline and moves whenever the terrain changes.
 * Directions (`yawDeg`) are degrees counter-clockwise from +u, seen from above.
 */
import type { DoorLink, XZ } from '../../shared/types';

export type UV = [u: number, v: number];
export type UVH = [u: number, v: number, h: number];

// ---------- public/data/interiors/index.json: the only file read at start. Small on purpose. ----------

export interface InteriorIndex {
  version: 1;
  /** Path of the KitData file, relative to public/. */
  kit: string;
  buildings: InteriorIndexEntry[];
}

export interface InteriorIndexEntry {
  /** Manifest id, e.g. "w25774831". */
  id: string;
  name: string;
  /** Path of the InteriorData file, relative to public/. */
  data: string;
  /** Every outside door, open or shut. Loading starts when somebody comes near one that opens. */
  doors: DoorBothSides[];
  /** World outline of the ground a loaded interior replaces. Being inside it also counts as near. */
  outline: XZ[];
  /** The parts of the outline where the ground really has to go, if that is not all of it (blender/interiors/kit/ground.py). */
  ground?: XZ[][];
  /** Invented rooms behind a real door (tier 3, blender/interiors/academic/). */
  approximate?: true;
}

/** An outside door from both sides. The first half (DoorLink) is where it stands outdoors, as in data/nav/doors.json, same id. */
export interface DoorBothSides extends DoorLink {
  /** Floor height behind it. */
  y: number;
  /** The level and room it opens into. */
  level: string;
  room: string;
  /** False: visibly shut, nothing built behind it. */
  opens: boolean;
  name?: string;
}

// ---------- one building ----------

export interface InteriorData {
  version: 1;
  id: string;
  name: string;
  /** Grid origin in world x, z, and the grid's rotation: degrees counter-clockwise from east, seen from above. */
  frame: { x: number; z: number; yawDeg: number };
  heights: 'local-y';
  /** Inside this ring the outdoor ground does not exist for anybody: only `surfaces` count. */
  outline: UV[];
  levels: { id: string; name: string; h: number }[];
  surfaces: SurfaceData[];
  /** Walls as [u0, v0, u1, v1, bottom, top]. A body bumps into the ones that cross it. */
  walls: WallRow[];
  /** Solid things with an outline: piers, the space under a stair. Furniture brings its own, from the kit. */
  blocks: BlockData[];
  doors: DoorData[];
  rooms: RoomData[];
  zones: ZoneData[];
  /** Built-in lights. Lamps from the kit bring their own. */
  lights: LightData[];
  /** Openings that let daylight in. */
  windows: WindowData[];
  /** Kit item id -> where each one stands. */
  props: Record<string, PropRow[]>;
  /** Places for people that no piece of furniture brings along: queues, waiting places, a stage. */
  spots: SpotData[];
  stalls?: StallData[];
  tables?: TableData[];
  services?: ServiceData[];
  lifts?: LiftData[];
  light?: BakedLight;
  /**
   * One more furniture kit, for this building only: "data/interiors/<name>_kit.json", a KitData file with its own GLB.
   * Its items join the shared ones while the building is loaded. An id the shared kit already has is an error.
   */
  kit?: string;
  /** Object name prefixes in the building's own (exterior) GLB to hide while this interior is shown. */
  hideExterior?: string[];
  /** Parts of larger exterior objects that stand in a room: triangles wholly inside one of these boxes are not drawn meanwhile. */
  cutExterior?: CutBox[];
  /** Cut out of the exterior along the sides of these boxes, through whatever is there: doorways in a wall that is one large surface, rooms. */
  openExterior?: CutBox[];
  /** Rooms nothing outdoors can be seen from, through no door and no window: the campus is not drawn while the camera is in one (closed.ts). */
  closed?: string[];
}

export type CutBox = [u0: number, v0: number, h0: number, u1: number, v1: number, h1: number];

/** The last one is optional: 1 = clear. Glass or a railing: stops a body, lets light through. */
export type WallRow = [u0: number, v0: number, u1: number, v1: number, lo: number, hi: number, clear?: 1];
/** The last one is optional: index into the kit item's colours. */
export type PropRow = [u: number, v: number, h: number, yawDeg: number, tint?: number];

/** Something to stand on. Level (`h`) or sloped (`slope`): stairs and ramps are sloped surfaces. */
export interface SurfaceData {
  id: string;
  ring: UV[];
  holes?: UV[][];
  h?: number;
  /** Height runs linearly from h0 at (u0, v0) to h1 at (u1, v1), and stays constant across that direction and beyond the ends. */
  slope?: [u0: number, v0: number, h0: number, u1: number, v1: number, h1: number];
  /** Stairs: height of one step. A body that can't climb that much is stopped (a cart, a scooter). Ramps leave it out. */
  riser?: number;
  /** For footsteps. */
  feel?: 'stone' | 'wood' | 'carpet' | 'metal';
}

export interface BlockData {
  ring: UV[];
  lo: number;
  hi: number;
}

export interface DoorData {
  /** Outside doors: "<building id>:<n>", the same id as in data/nav/doors.json. Inside doors: any id unique in the file. */
  id: string;
  /** slide, swing: open for whoever comes near. shut: a door to a space that isn't built. It is a wall. open: an opening without a leaf. */
  kind: 'slide' | 'swing' | 'shut' | 'open';
  /** The two sides of the opening, at floor height `h`. */
  a: UV;
  b: UV;
  h: number;
  height: number;
  level: string;
  /** Leads outdoors. */
  outside?: boolean;
  /** Unit vector pointing out of the building (outside doors) or into the room behind (inside doors). */
  out: UV;
  /** The room it opens into, coming from outdoors or from the busier side. */
  room: string;
  /** Inside doors: the room on the other side. */
  from?: string;
  /** Zone that must be on screen before an outside door opens for the player. */
  zone?: string;
  /** What is behind it. */
  name?: string;
  /** Kit item drawn as its moving leaves. Without it the leaves are part of a zone's GLB (shut doors) or there are none. */
  leaf?: string;
}

/** A volume of air with a purpose. Tells the game where somebody is and what the place is for, and keeps light inside its walls. */
export interface RoomData {
  id: string;
  name?: string;
  level: string;
  /**
   * What the place is for. Used so far: corridor, lobby, atrium, stairs, dining, kitchen, lounge, study, classroom,
   * meeting, office, shop, service, bowling, theater, ballroom, restroom. Add a word when none fits.
   */
  use: string;
  ring: UV[];
  lo: number;
  hi: number;
  zone: string;
  /** People that fit, when known. */
  seats?: number;
}

export type SpotKind =
  /** Somebody sits here. */
  | 'seat'
  /** Stands here to use something: a high table, a screen, a shelf, a ball return. */
  | 'stand'
  /** Staff side of a counter. */
  | 'serve'
  /** Customer side of a counter: the front of its queue. */
  | 'order'
  /** Waits here. `n` counts from 1 behind the `order` spot named in `of`. */
  | 'queue';

/** A place for one person. */
export interface SpotData {
  id: string;
  kind: SpotKind;
  /** Where the feet go (seats: where they stand up). Height of the floor. */
  p: UVH;
  /** Where the person looks. */
  yawDeg: number;
  room: string;
  /** Seats: height of the seat above the floor. */
  seat?: number;
  /** Seats: the middle of the seat, when it is written down. `p` is where somebody stands up from it. */
  at?: UV;
  of?: string;
  n?: number;
}

/** A place that sells something. Its line is the `queue` spots with `of` = `order`; `line` people fit in it. */
export interface StallData {
  id: string;
  name: string;
  /** The room behind the counter. */
  room: string;
  /** Middle of the counter's front on the floor, and the way the counter faces. */
  p: UVH;
  yawDeg: number;
  width: number;
  /** Ids of spots: where one orders, where one waits for the food, where the staff stand. */
  order: string;
  line: number;
  pickup: string[];
  staff: string[];
}

/** A table: `seat` spots with `of` = its id belong to it. */
export interface TableData {
  id: string;
  kind: 'rect' | 'sq' | 'round' | 'comm' | 'booth';
  p: UVH;
  yawDeg: number;
  /** Height of the top above the floor. */
  top: number;
  room: string;
}

/** Something to use that is neither a seat nor a counter: `p` is where one stands, looking along `yawDeg`. */
export interface ServiceData {
  id: string;
  /** trays, landfill, recycling, compost, microwave, condiments, sanitizer, outlet. */
  kind: string;
  p: UVH;
  yawDeg: number;
  room: string;
  /** The outlet everybody wants. */
  good?: boolean;
}

/** One GLB, loaded and drawn as a unit. */
export interface ZoneData {
  id: string;
  /** Relative to public/. */
  path: string;
  /** Zones that can be seen from this one, itself included. The rest are not drawn. */
  sees: string[];
  /** Load first: the zones right behind the doors. */
  first?: boolean;
  bytes?: number;
}

/** Light baked ahead of time: runtime/baked.ts. Paths relative to public/. */
export interface BakedLight {
  /** Half floats for the cells of these zones in the light field: lamps, then day; 4 numbers a cell, u fastest, then v, then h. */
  probes: string;
  cells: { zone: string; n: [number, number, number] }[];
  /** Maps on the second UV set of a zone's solid mesh. Vertices at (0, 0) have none. Stored: sqrt(light / scale). */
  zones: Record<string, { lamps: string; day: string; scale: [lamps: number, day: number] }>;
}

export interface LightData {
  /** strip: a line from p to q. globe: shines all round. down: a downlight. panel: a glowing ceiling square. up: washes the ceiling. */
  kind: 'strip' | 'globe' | 'down' | 'panel' | 'up';
  p: UVH;
  q?: UVH;
  /** Lumens. */
  lm: number;
  /** Colour temperature, kelvin. */
  k: number;
}

export interface WindowData {
  /** Middle of the glass. */
  p: UVH;
  /** Unit normal pointing into the room. */
  n: UVH;
  /** Width and height (or length) in metres. */
  w: number;
  d: number;
  /** Share of the daylight that gets through: frames, tint, dirt, what stands outside. */
  t: number;
}

/** A lift car that runs between levels. */
export interface LiftData {
  id: string;
  ring: UV[];
  stops: { level: string; h: number; door: string }[];
}

// ---------- public/data/interiors/kit.json: what the shared furniture is, without its looks. Extra kits: same format. ----------

export interface KitData {
  version: 1;
  /** GLB with one mesh per item, named "<item>" and "<item>_lod1". Relative to public/. */
  model: string;
  items: Record<string, KitItem>;
  /** What the numbers in the GLB files' vertex colours mean. Only the visible side reads it. Extra kits use the shared table and leave it out. */
  surfaces?: SurfaceTable;
  /** Set by addKit() when a building brings its own kit, never written in a file: the GLB of the added items. */
  extra?: string;
  /**
   * An own kit with a longer surface table: the folder of its pictures, one KTX2 file per layer. `surfaces` must then start with
   * the shared table; what comes after it is the building's own.
   */
  pictures?: string;
}

/** Written by blender/interiors/kit/surfaces.py. */
export interface SurfaceTable {
  /** Pictures in the texture array, in order. */
  layers: string[];
  /** Per surface: picture, repeat in metres, roughness, metalness, relief, glow, opacity, tone drift. */
  rows: number[][];
  names: string[];
}

/** Item axes: x is where it faces (yaw 0 = +u), y is its left, h is up. Origin on the floor, or at the ceiling for lamps. */
export interface KitItem {
  /** Size along x, y, h. */
  size: [x: number, y: number, h: number];
  /** What a body bumps into: boxes [x0, y0, x1, y1, bottom, top]. */
  solid?: [x0: number, y0: number, x1: number, y1: number, lo: number, hi: number][];
  /** Places it offers. */
  spots?: { kind: SpotKind; p: [x: number, y: number]; yawDeg: number; seat?: number }[];
  /** Light it gives. */
  lights?: { kind: LightData['kind']; p: [x: number, y: number, h: number]; q?: [x: number, y: number, h: number]; lm: number; k: number }[];
  /** Colours to choose from with PropRow's `tint`: sRGB hex, multiplied onto the tintable parts. */
  tints?: string[];
  /** Seen from this many metres on, the simpler mesh "<item>_lod1" is drawn. Without it there is only one mesh. */
  lod?: number;
  /** Small things: from this many metres on they are not drawn at all. They fade out over the last fifth of the way. */
  hide?: number;
  /** Door leaves: how they move. Slide: metres along y. Swing: degrees round the hinge at the origin. */
  opens?: { slide?: number; swing?: number };
}
