/**
 * Style presets. A preset is a plain parameter block: storey heights, bay rhythm, window kit,
 * horizontal bands, roof edge, door, extras and material keys. `resolveStyle` picks one from
 * `entry.material.style` (the keys listed in pipeline/README.md), falls back on kind, size and
 * height for anything unknown, and seeds the small per-building variations.
 *
 * To add a style: add the key to StyleKey, write a function that starts from `base()` and
 * overrides what differs, and add it to PRESETS (and to ALIASES if other names should map to it).
 */
import type { BuildingEntry, RoofShape } from '../../../shared/types';
import { APARTMENT_WALLS, AWNING_COLORS, COMMERCIAL_WALLS, DOOR_COLORS, HOUSE_STUCCO_COLORS, SHINGLE_COLORS, SIDING_COLORS, TOWER_WALLS } from './palette';
import type { Rng } from './rng';

export type StyleKey =
  | 'academic' // mid-century concrete classroom block, ribbon windows
  | 'academic_brick' // brick academic building, punched windows, cast-stone trim
  | 'academic_historic' // Spanish Colonial Revival: cream stucco, deep reveals, clay tile
  | 'academic_modern' // glass and metal curtain wall
  | 'dormitory'
  | 'civic'
  | 'stadium'
  | 'parking_garage'
  | 'highrise' // tall residential or office tower
  | 'apartment' // stucco block with balconies
  | 'commercial' // storefront glazing
  | 'church'
  | 'industrial'
  | 'house' // early-1900s wood or stucco house, gable and porch
  | 'shed' // backyard garage or outbuilding
  | 'canopy' // roof on posts
  | 'kiosk';

export const STYLE_KEYS: readonly StyleKey[] = [
  'academic', 'academic_brick', 'academic_historic', 'academic_modern', 'dormitory', 'civic', 'stadium',
  'parking_garage', 'highrise', 'apartment', 'commercial', 'church', 'industrial', 'house', 'shed', 'canopy', 'kiosk',
];

/** Other spellings that should land on a preset. */
export const ALIASES: Readonly<Record<string, StyleKey>> = {
  classroom: 'academic', university: 'academic', school: 'academic', college: 'academic',
  brick_academic: 'academic_brick', historic: 'academic_historic', modern: 'academic_modern',
  dorm: 'dormitory', residence_hall: 'dormitory',
  government: 'civic', public: 'civic', library: 'civic',
  garage_parking: 'parking_garage', parking: 'parking_garage', parking_structure: 'parking_garage',
  tower: 'highrise', residential_tower: 'highrise', office_tower: 'highrise',
  apartments: 'apartment', apartment_stucco: 'apartment', residential: 'apartment', hotel: 'apartment',
  retail: 'commercial', storefront: 'commercial', office: 'commercial', shop: 'commercial',
  chapel: 'church', warehouse: 'industrial',
  detached: 'house', house_wood: 'house', bungalow: 'house',
  garage: 'shed', garages: 'shed', carport: 'canopy', roof: 'canopy',
};

export interface WindowSpec {
  /** punched: one window per bay. ribbon: the opening fills the bay, so bays join into a band. */
  mode: 'punched' | 'ribbon';
  /** punched: glass width in meters, clamped to the bay. */
  width: number;
  /** Sill above the floor line. */
  sill: number;
  /** Opening height; shortened if the storey cannot hold it. */
  height: number;
  /** Solid wall kept between the window head and the floor line above. */
  minDrop: number;
  /** Recess of the glass behind the wall face. */
  reveal: number;
  frameW: number;
  /** punched: panes across. ribbon: ignored, see colEvery. */
  cols: number;
  /** ribbon: target mullion spacing. */
  colEvery: number;
  /** Panes up the window; 2 = one horizontal bar. */
  rows: number;
  /** Height share of the lowest pane when rows is 2. */
  rowSplit: number;
  sillBox: boolean;
  /** Lintel height above the opening, 0 for none. */
  lintel: number;
  /** Flat trim board around the opening, 0 for none. */
  casing: number;
  glass: string;
  frame: string;
  sillMat: string;
  /** punched: this many windows side by side in each bay (pairs, threes); 1 when absent. */
  group?: number;
  /** Wall between the windows of a group, meters. */
  groupGap?: number;
  /** One strip per bay through every storey instead of a window per storey. */
  through?: boolean;
}

export interface DoorSpec {
  /** Width of one leaf. */
  w: number;
  h: number;
  leaves: 1 | 2;
  /** Glass door in a metal frame, or a solid panel door. */
  glazed: boolean;
  /** Glazed transom above the door, 0 for none. */
  transom: number;
  /** Width of a sidelight on each side, 0 for none. */
  sidelight: number;
  mat: string;
  frame: string;
  glass: string;
  recess: number;
  canopy: 'none' | 'slab' | 'awning';
  /** Flat surround around the doorway (cast stone or trim), 0 for none. */
  surround: number;
  surroundMat: string;
}

export interface BeltSpec {
  h: number;
  out: number;
  mat: string;
  /** Which floor lines get one. */
  at: 'all' | 'first' | 'firstAndTop';
}

export interface PilasterSpec {
  /** A pilaster every n-th bay line. */
  every: number;
  w: number;
  out: number;
  mat: string;
}

export interface StorefrontSpec {
  bulkhead: number;
  /** Head of the glazing above the floor. */
  head: number;
  mullionEvery: number;
  doorEvery: number;
  /** Chance of fabric awnings over the bays. */
  awning: number;
  awningMat: string;
  signBand: string;
  glass: string;
  frame: string;
}

export interface BalconySpec {
  /** Bays between balconies (2 = every second bay). */
  every: number;
  depth: number;
  /** Solid parapet or open metal railing. */
  solid: boolean;
  mat: string;
  railMat: string;
  slabMat: string;
  doorW: number;
  doorH: number;
}

export interface PorchSpec {
  depth: number;
  /** Share of the front run it covers. */
  cover: number;
  postMat: string;
  floorMat: string;
  railing: boolean;
}

export interface StyleSpec {
  key: StyleKey;
  /** Triangle budget at lod 0; detail is stepped down until the building fits. */
  budget: number;
  floorH: number;
  floorHMin: number;
  floorHMax: number;
  /** Preferred ground storey height, 0 = same as the others. */
  groundH: number;
  /** The ground storey height was given for this building (FacadeSpec), so it applies from two storeys up. */
  groundHForced: boolean;
  /** Plinth or foundation. */
  baseH: number;
  baseOut: number;
  baseMat: string;
  bayW: number;
  cornerMargin: number;
  win: WindowSpec;
  /** Ground storey windows when they differ. */
  groundWin: WindowSpec | null;
  /** Storefront on the street-facing runs of the ground storey. */
  storefront: StorefrontSpec | null;
  /** Share of runs that get windows at all (the rest stay blank). */
  windowRuns: number;
  /** No windows anywhere (FacadeSpec `windows.type: "none"`); doors stay. */
  noWindows: boolean;
  belt: BeltSpec | null;
  /** Sun shade slab at the window heads. */
  eyebrow: BeltSpec | null;
  /** Band at the top of the wall. */
  cornice: BeltSpec | null;
  /** Trim board where the foundation meets the wall. */
  waterTable: BeltSpec | null;
  pilaster: PilasterSpec | null;
  cornerBoards: number;
  parapetH: number;
  parapetT: number;
  copingH: number;
  copingOut: number;
  copingMat: string;
  /** Clay tile skirt hung on the parapet (Spanish Colonial Revival flat roofs). */
  pent: { drop: number; out: number; mat: string } | null;
  pitchDeg: number;
  eave: number;
  rake: number;
  roofThick: number;
  /** Replace a default flat roof when the shape was not measured. */
  preferRoof: RoofShape | null;
  wall: string;
  /** Wall material inside gables. */
  gableWall: string;
  trim: string;
  roofMat: string;
  soffitMat: string;
  door: DoorSpec;
  serviceDoor: DoorSpec;
  entrances: number;
  balcony: BalconySpec | null;
  porch: PorchSpec | null;
  chimney: boolean;
  /** Garage door on a shed: 0 none, else maximum width. */
  garageDoor: number;
  /** Roll-up doors on the front run (industrial). */
  rollup: boolean;
  /** Rooftop gear density, 0..1. */
  equipment: number;
  penthouse: boolean;
  /** Front is a short side (houses, churches) rather than the longest side. */
  frontOnShortSide: boolean;
}

export interface Dims {
  area: number;
  perimeter: number;
  height: number;
  levels: number | null;
  /** Long and short side of the bounding rectangle. */
  long: number;
  short: number;
}

function win(over: Partial<WindowSpec>): WindowSpec {
  return {
    mode: 'punched', width: 1.4, sill: 0.9, height: 1.5, minDrop: 0.45, reveal: 0.12, frameW: 0.05,
    cols: 2, colEvery: 1.3, rows: 1, rowSplit: 0.5, sillBox: true, lintel: 0, casing: 0,
    glass: 'glass', frame: 'frame_alu', sillMat: 'concrete_light', ...over,
  };
}

function door(over: Partial<DoorSpec>): DoorSpec {
  return {
    w: 0.92, h: 2.1, leaves: 1, glazed: false, transom: 0, sidelight: 0, mat: 'door_wood', frame: 'trim_white',
    glass: 'glass', recess: 0.12, canopy: 'none', surround: 0, surroundMat: 'concrete_light', ...over,
  };
}

function base(key: StyleKey, e: BuildingEntry): StyleSpec {
  return {
    key, budget: 12000,
    floorH: 3.5, floorHMin: 2.9, floorHMax: 4.6, groundH: 0, groundHForced: false,
    baseH: 0.3, baseOut: 0.03, baseMat: 'concrete',
    bayW: 3.2, cornerMargin: 0.8,
    win: win({}), groundWin: null, storefront: null, windowRuns: 1, noWindows: false,
    belt: null, eyebrow: null, cornice: null, waterTable: null, pilaster: null, cornerBoards: 0,
    parapetH: 0.6, parapetT: 0.25, copingH: 0.07, copingOut: 0.03, copingMat: 'concrete_light', pent: null,
    pitchDeg: 24, eave: 0.45, rake: 0.25, roofThick: 0.16, preferRoof: null,
    wall: e.material.wall, gableWall: e.material.wall, trim: 'trim_white', roofMat: e.material.roof, soffitMat: 'trim_white',
    door: door({}), serviceDoor: door({ mat: 'door_metal', frame: 'door_metal', recess: 0.08 }),
    entrances: 1, balcony: null, porch: null, chimney: false, garageDoor: 0, rollup: false,
    equipment: 0.4, penthouse: false, frontOnShortSide: false,
  };
}

const big = (d: Dims) => (d.area > 600 ? 40000 : d.area > 250 ? 20000 : 12000);

type Preset = (e: BuildingEntry, d: Dims, rng: Rng) => StyleSpec;

const PRESETS: Record<StyleKey, Preset> = {
  // Mid-century classroom block: expressed concrete frame, ribbon windows, spandrel panels.
  academic(e, d, rng) {
    const s = base('academic', e);
    s.budget = 40000;
    s.floorH = 4.1; s.floorHMin = 3.5; s.floorHMax = 4.9;
    s.baseH = 0.5; s.baseOut = 0.04; s.baseMat = 'concrete_dark';
    s.bayW = rng.range(3.5, 4.3); s.cornerMargin = 0.9;
    s.win = win({ mode: 'ribbon', sill: 0.95, height: 2.2, minDrop: 0.8, reveal: 0.1, frameW: 0.055, colEvery: 1.25, rows: 2, rowSplit: 0.3, sillMat: 'concrete_light' });
    s.pilaster = { every: 1, w: 0.4, out: rng.range(0.1, 0.2), mat: 'concrete' };
    s.belt = { h: 0.3, out: 0.05, mat: 'concrete_light', at: 'all' };
    if (rng.chance(0.45)) s.eyebrow = { h: 0.1, out: rng.range(0.5, 0.8), mat: 'concrete_light', at: 'all' };
    s.parapetH = 0.75; s.copingMat = 'concrete_light';
    s.door = door({ w: 0.95, h: 2.35, leaves: 2, glazed: true, transom: 0.5, sidelight: 0.9, mat: 'frame_alu', frame: 'frame_alu', recess: 0.5, canopy: 'slab' });
    s.entrances = d.area > 1500 ? 2 : 1;
    s.equipment = 0.7; s.penthouse = d.area > 500;
    return s;
  },

  academic_brick(e, d, rng) {
    const s = base('academic_brick', e);
    s.budget = 40000;
    s.floorH = 4.0; s.floorHMin = 3.4; s.floorHMax = 4.8;
    s.baseH = 0.8; s.baseOut = 0.05; s.baseMat = 'concrete_light';
    s.bayW = rng.range(3.1, 3.6); s.cornerMargin = 1.0;
    const dark = rng.chance(0.4);
    s.win = win({ width: 1.55, sill: 0.95, height: 2.0, minDrop: 0.6, reveal: 0.2, frameW: 0.06, cols: 2, rows: 3, lintel: 0.25, frame: dark ? 'frame_bronze' : 'frame_white', sillMat: 'concrete_light' });
    s.belt = { h: 0.22, out: 0.05, mat: 'concrete_light', at: 'first' };
    s.cornice = { h: 0.4, out: 0.16, mat: 'concrete_light', at: 'all' };
    s.parapetH = 0.8; s.copingMat = 'concrete_light';
    s.door = door({ w: 0.95, h: 2.4, leaves: 2, glazed: false, transom: 0.6, mat: 'door_wood', frame: 'trim_dark', recess: 0.35, surround: 0.35, surroundMat: 'concrete_light' });
    s.entrances = d.area > 1500 ? 2 : 1;
    s.equipment = 0.6; s.penthouse = d.area > 600;
    return s;
  },

  academic_historic(e, d, rng) {
    const s = base('academic_historic', e);
    s.budget = 40000;
    s.floorH = 4.2; s.floorHMin = 3.5; s.floorHMax = 5.0;
    s.baseH = 0.6; s.baseOut = 0.06; s.baseMat = 'concrete_warm';
    s.bayW = rng.range(2.9, 3.4); s.cornerMargin = 1.1;
    s.win = win({ width: 1.2, sill: 0.9, height: 2.3, minDrop: 0.6, reveal: 0.28, frameW: 0.05, cols: 2, rows: 4, frame: 'frame_bronze', sillMat: 'concrete_warm' });
    s.belt = { h: 0.18, out: 0.04, mat: 'concrete_warm', at: 'first' };
    s.parapetH = 0.7; s.copingMat = 'roof_tile_red';
    s.pent = { drop: 0.6, out: 0.5, mat: 'roof_tile_red' };
    s.pitchDeg = 22; s.eave = 0.6; s.rake = 0.3; s.soffitMat = 'trim_brown';
    s.door = door({ w: 0.95, h: 2.5, leaves: 2, transom: 0.7, mat: 'door_wood', frame: 'trim_brown', recess: 0.5, surround: 0.4, surroundMat: 'concrete_warm' });
    s.entrances = d.area > 1500 ? 2 : 1;
    s.equipment = 0.4; s.penthouse = false;
    return s;
  },

  academic_modern(e, d, rng) {
    const s = base('academic_modern', e);
    s.budget = 40000;
    s.floorH = 4.3; s.floorHMin = 3.6; s.floorHMax = 5.2; s.groundH = 5.0;
    s.baseH = 0.15; s.baseOut = 0.0; s.baseMat = 'concrete_dark';
    s.bayW = rng.range(2.8, 3.4); s.cornerMargin = 0.4;
    s.wall = e.material.wall === 'glass' ? rng.pick(['metal_panel_white', 'concrete_light', 'metal_panel']) : e.material.wall;
    s.win = win({ mode: 'ribbon', sill: 0.1, height: 3.3, minDrop: 0.75, reveal: 0.05, frameW: 0.05, colEvery: 1.5, rows: 1, sillBox: false, glass: 'glass_dark', frame: 'frame_alu' });
    s.belt = { h: 0.14, out: 0.04, mat: 'frame_alu', at: 'all' };
    s.parapetH = 0.9; s.copingMat = 'frame_alu';
    s.door = door({ w: 1.0, h: 2.5, leaves: 2, glazed: true, transom: 0.8, sidelight: 1.2, mat: 'frame_alu', frame: 'frame_alu', glass: 'glass_dark', recess: 0.3, canopy: 'slab' });
    s.entrances = 2; s.equipment = 0.7; s.penthouse = true;
    return s;
  },

  dormitory(e, d, rng) {
    const s = base('dormitory', e);
    s.budget = 40000;
    s.floorH = 3.05; s.floorHMin = 2.7; s.floorHMax = 3.6; s.groundH = 3.8;
    s.baseH = 0.5; s.baseMat = 'concrete';
    s.bayW = rng.range(3.2, 3.7); s.cornerMargin = 0.9;
    s.win = win({ width: 1.35, sill: 0.95, height: 1.35, reveal: 0.15, cols: 2, rows: 1, sillMat: 'concrete_light' });
    s.belt = { h: 0.24, out: 0.03, mat: 'concrete_light', at: 'all' };
    s.parapetH = 0.6;
    s.door = door({ w: 0.95, h: 2.3, leaves: 2, glazed: true, transom: 0.45, sidelight: 0.8, mat: 'frame_alu', frame: 'frame_alu', recess: 0.4, canopy: 'slab' });
    s.entrances = d.area > 1200 ? 2 : 1;
    s.equipment = 0.5; s.penthouse = d.height > 14;
    return s;
  },

  civic(e, d, rng) {
    const s = base('civic', e);
    s.budget = 40000;
    s.floorH = 4.3; s.floorHMin = 3.6; s.floorHMax = 5.2; s.groundH = 5.0;
    s.baseH = 0.9; s.baseOut = 0.06; s.baseMat = 'stone';
    s.bayW = rng.range(3.6, 4.2); s.cornerMargin = 1.2;
    s.win = win({ width: 1.8, sill: 0.8, height: 2.6, minDrop: 0.7, reveal: 0.25, frameW: 0.06, cols: 2, rows: 2, rowSplit: 0.7, frame: 'frame_bronze', glass: 'glass_dark' });
    s.pilaster = { every: 1, w: 0.6, out: 0.18, mat: e.material.wall };
    s.cornice = { h: 0.5, out: 0.22, mat: 'concrete_light', at: 'all' };
    s.parapetH = 0.9;
    s.door = door({ w: 1.0, h: 2.5, leaves: 2, glazed: true, transom: 0.7, sidelight: 1.0, mat: 'frame_bronze', frame: 'frame_bronze', glass: 'glass_dark', recess: 0.6, canopy: 'slab' });
    s.entrances = 2; s.equipment = 0.6; s.penthouse = true;
    return s;
  },

  stadium(e, d, rng) {
    const s = base('stadium', e);
    s.budget = 40000;
    s.floorH = 5.0; s.floorHMin = 4.0; s.floorHMax = 7.0;
    s.baseH = 1.0; s.baseOut = 0.06; s.baseMat = 'concrete';
    s.bayW = rng.range(5.5, 7.0); s.cornerMargin = 1.5;
    s.win = win({ width: 2.6, sill: 2.6, height: 1.3, minDrop: 0.8, reveal: 0.2, cols: 3, rows: 1, frame: 'frame_bronze', glass: 'glass_dark' });
    s.pilaster = { every: 1, w: 0.8, out: 0.22, mat: e.material.wall };
    s.belt = { h: 0.3, out: 0.06, mat: 'concrete_light', at: 'all' };
    s.parapetH = 1.0;
    s.door = door({ w: 1.0, h: 2.5, leaves: 2, glazed: true, transom: 0.9, sidelight: 1.5, mat: 'frame_bronze', frame: 'frame_bronze', glass: 'glass_dark', recess: 0.6, canopy: 'slab' });
    s.entrances = 3; s.equipment = 0.5; s.penthouse = true;
    return s;
  },

  parking_garage(e) {
    const s = base('parking_garage', e);
    s.budget = 40000;
    s.floorH = 3.2; s.floorHMin = 2.8; s.floorHMax = 3.8;
    s.baseH = 0; s.bayW = 8.4; s.cornerMargin = 0.5;
    s.parapetH = 1.07; s.copingMat = 'concrete_light';
    s.equipment = 0; s.penthouse = false;
    return s;
  },

  highrise(e, d, rng) {
    const s = base('highrise', e);
    s.budget = 40000;
    const residential = e.kind === 'residential' || e.kind === 'apartments' || e.kind === 'dormitory' || e.kind === 'hotel';
    s.floorH = residential ? 3.15 : 3.9; s.floorHMin = 2.8; s.floorHMax = 4.5; s.groundH = 5.5;
    s.baseH = 0.2; s.baseOut = 0; s.baseMat = 'concrete_dark';
    s.bayW = rng.range(2.9, 3.5); s.cornerMargin = 0.35;
    s.wall = e.material.wall === 'glass' ? rng.pick(['concrete_light', 'metal_panel_white', 'metal_panel']) : e.material.wall;
    s.win = win({ mode: 'ribbon', sill: 0.12, height: 2.6, minDrop: 0.45, reveal: 0.06, frameW: 0.05, colEvery: 1.55, rows: 1, sillBox: false, glass: 'glass_dark', frame: residential ? 'frame_bronze' : 'frame_alu' });
    s.belt = { h: 0.3, out: 0.08, mat: s.wall, at: 'all' };
    if (residential) s.balcony = { every: 3, depth: 1.5, solid: false, mat: s.wall, railMat: 'railing', slabMat: 'concrete_light', doorW: 2.4, doorH: 2.4 };
    s.parapetH = 1.4; s.copingMat = 'frame_alu';
    s.door = door({ w: 1.0, h: 2.6, leaves: 2, glazed: true, transom: 1.0, sidelight: 1.4, mat: 'frame_bronze', frame: 'frame_bronze', glass: 'glass_dark', recess: 0.4, canopy: 'slab' });
    s.entrances = 2; s.equipment = 0.6; s.penthouse = true;
    return s;
  },

  apartment(e, d, rng) {
    const s = base('apartment', e);
    s.budget = big(d);
    s.floorH = 2.95; s.floorHMin = 2.6; s.floorHMax = 3.4;
    s.baseH = 0.25; s.baseOut = 0.02; s.baseMat = 'concrete';
    s.bayW = rng.range(3.3, 3.9); s.cornerMargin = 0.8;
    const white = rng.chance(0.5);
    s.win = win({ width: rng.range(1.4, 1.8), sill: 0.95, height: 1.25, reveal: 0.09, cols: 2, rows: 1, frame: white ? 'frame_white' : 'frame_alu', sillMat: s.wall, glass: 'glass_home' });
    if (rng.chance(0.5)) s.belt = { h: 0.16, out: 0.03, mat: s.wall, at: 'all' };
    const balconyDepth = rng.range(1.15, 1.45);
    rng.chance(0.6); // this draw once made six in ten parapets solid; it stays so that nothing after it shifts
    // Open railings unless a spec asks for solid ones: as solid boxes, block after block of them read as crates on the wall.
    s.balcony = { every: 2, depth: balconyDepth, solid: false, mat: s.wall, railMat: 'railing', slabMat: 'concrete', doorW: 1.8, doorH: 2.05 };
    s.parapetH = 0.5; s.copingMat = white ? 'trim_white' : 'concrete_light';
    s.pitchDeg = 20; s.eave = 0.6; s.rake = 0.4; s.soffitMat = 'trim_white';
    s.door = door({ w: 0.95, h: 2.1, leaves: 1, glazed: true, transom: 0.3, sidelight: 0.5, mat: 'frame_alu', frame: 'frame_alu', glass: 'glass_home', recess: 0.25, canopy: 'slab' });
    s.entrances = d.long > 35 ? 2 : 1;
    s.equipment = 0.35;
    return s;
  },

  commercial(e, d, rng) {
    const s = base('commercial', e);
    s.budget = big(d);
    s.floorH = 3.9; s.floorHMin = 3.0; s.floorHMax = 6.0;
    s.baseH = 0; s.bayW = rng.range(4.2, 5.4); s.cornerMargin = 0.5;
    s.win = win({ width: 1.6, sill: 1.0, height: 1.5, reveal: 0.1, cols: 2, rows: 1 });
    s.windowRuns = 0.35;
    s.storefront = {
      bulkhead: rng.range(0.3, 0.6), head: 2.8, mullionEvery: rng.range(1.3, 1.9), doorEvery: 9,
      awning: 0.55, awningMat: rng.pick(AWNING_COLORS), signBand: 'sign_band', glass: 'glass_store', frame: rng.chance(0.6) ? 'frame_alu' : 'frame_bronze',
    };
    s.parapetH = rng.range(0.6, 1.0); s.copingMat = 'concrete_light';
    s.door = door({ w: 0.95, h: 2.15, leaves: 1, glazed: true, transom: 0.45, mat: 'frame_alu', frame: 'frame_alu', glass: 'glass_store', recess: 0.1 });
    s.entrances = 0; s.equipment = 0.8;
    return s;
  },

  church(e, d, rng) {
    const s = base('church', e);
    s.budget = 20000;
    s.floorH = 6.0; s.floorHMin = 3.2; s.floorHMax = 12;
    s.baseH = 0.5; s.baseOut = 0.04; s.baseMat = 'concrete';
    s.bayW = rng.range(3.0, 3.6); s.cornerMargin = 1.0;
    s.win = win({ width: 0.9, sill: 1.3, height: 3.2, minDrop: 0.8, reveal: 0.2, cols: 1, rows: 3, frame: 'frame_bronze', glass: 'glass_dark' });
    s.pitchDeg = rng.range(32, 40); s.eave = 0.4; s.rake = 0.3; s.preferRoof = 'gabled';
    s.roofMat = e.material.roof === 'roof_gravel' ? 'roof_shingle' : e.material.roof;
    s.door = door({ w: 0.95, h: 2.4, leaves: 2, transom: 0.5, mat: 'door_wood', frame: 'trim_dark', recess: 0.3, surround: 0.25, surroundMat: 'concrete_light' });
    s.frontOnShortSide = true; s.equipment = 0.2;
    return s;
  },

  industrial(e, d, rng) {
    const s = base('industrial', e);
    s.budget = 20000;
    s.floorH = 5.5; s.floorHMin = 3.5; s.floorHMax = 10;
    s.baseH = 1.0; s.baseOut = 0.02; s.baseMat = 'concrete';
    s.bayW = rng.range(5.5, 6.5); s.cornerMargin = 0.8;
    s.win = win({ mode: 'ribbon', sill: 3.0, height: 0.9, minDrop: 0.6, reveal: 0.06, colEvery: 1.4, rows: 1, sillBox: false, frame: 'frame_alu' });
    s.windowRuns = 0.6; s.rollup = true;
    s.parapetH = 0.3; s.copingMat = 'frame_alu'; s.pitchDeg = 8; s.eave = 0.2; s.rake = 0.1;
    s.door = door({ w: 0.95, h: 2.15, mat: 'door_metal', frame: 'door_metal', recess: 0.06 });
    s.equipment = 0.7;
    return s;
  },

  // Early-1900s house: raised foundation, lap siding or stucco, double-hung windows, gable, porch.
  house(e, d, rng) {
    const s = base('house', e);
    s.budget = 5000;
    s.floorH = 2.95; s.floorHMin = 2.35; s.floorHMax = 3.7;
    s.baseH = rng.range(0.45, 0.9); s.baseOut = 0.03; s.baseMat = rng.pick(['concrete', 'concrete', 'brick_red', 'concrete_dark']);
    s.bayW = rng.range(2.6, 3.3); s.cornerMargin = 0.55;
    const wood = e.material.wall.startsWith('wood') || e.material.wall.startsWith('siding');
    s.wall = wood ? rng.pick(SIDING_COLORS) : rng.chance(0.55) ? e.material.wall : rng.pick(HOUSE_STUCCO_COLORS);
    s.gableWall = s.wall;
    const darkTrim = !wood && rng.chance(0.5);
    s.trim = darkTrim ? rng.pick(['trim_dark', 'trim_brown', 'trim_green']) : rng.pick(['trim_white', 'trim_white', 'trim_cream']);
    const frame = darkTrim ? 'frame_bronze' : 'frame_white';
    s.win = win({ width: rng.range(0.85, 1.1), sill: 0.8, height: 1.5, minDrop: 0.35, reveal: wood ? 0.05 : 0.12, frameW: 0.045, cols: rng.chance(0.25) ? 2 : 1, rows: 2, rowSplit: 0.5, casing: wood ? 0.1 : 0, frame, sillMat: wood ? s.trim : s.wall, glass: 'glass_home' });
    s.waterTable = wood ? { h: 0.14, out: 0.03, mat: s.trim, at: 'all' } : null;
    s.cornice = wood ? { h: 0.2, out: 0.025, mat: s.trim, at: 'all' } : null;
    s.cornerBoards = wood ? 0.1 : 0;
    s.parapetH = 0.35; s.copingMat = s.trim;
    s.pitchDeg = rng.range(27, 36); s.eave = rng.range(0.35, 0.6); s.rake = 0.3; s.soffitMat = s.trim;
    s.preferRoof = 'gabled';
    if (e.material.roof === 'roof_shingle') s.roofMat = rng.pick(SHINGLE_COLORS);
    s.door = door({ w: 0.92, h: 2.05, mat: rng.pick(DOOR_COLORS), frame: s.trim, transom: rng.chance(0.3) ? 0.3 : 0, recess: 0.1, surround: wood ? 0.1 : 0, surroundMat: s.trim, glass: 'glass_home' });
    s.porch = rng.chance(0.9) ? { depth: rng.range(1.7, 2.4), cover: rng.pick([0.55, 0.7, 1, 1]), postMat: s.trim, floorMat: 'wood_deck', railing: rng.chance(0.7) } : null;
    s.chimney = rng.chance(0.4);
    s.frontOnShortSide = true; s.equipment = 0;
    return s;
  },

  shed(e, d, rng) {
    const s = base('shed', e);
    s.budget = 1500;
    s.floorH = 2.6; s.floorHMin = 2.0; s.floorHMax = 4.0;
    s.baseH = 0.12; s.baseOut = 0.0; s.baseMat = 'concrete';
    s.bayW = 2.6; s.cornerMargin = 0.5;
    const wood = e.material.wall.startsWith('wood') || e.material.wall.startsWith('siding');
    s.wall = wood ? rng.pick(['siding_white', 'siding_gray', 'siding_cream', 'siding_brown', 'siding_sage', 'stucco_cream', 'stucco_white']) : e.material.wall;
    s.gableWall = s.wall;
    s.trim = 'trim_white';
    s.win = win({ width: 0.8, sill: 1.1, height: 0.8, minDrop: 0.25, reveal: 0.05, cols: 1, rows: 1, casing: 0.08, frame: 'frame_white', sillBox: false, glass: 'glass_home' });
    s.windowRuns = 0.3;
    s.cornerBoards = wood ? 0.08 : 0;
    s.parapetH = 0.2; s.parapetT = 0.15; s.copingMat = 'trim_white';
    s.pitchDeg = rng.range(18, 28); s.eave = 0.25; s.rake = 0.15; s.roofThick = 0.1;
    s.preferRoof = rng.chance(0.7) ? 'gabled' : 'shed';
    if (e.material.roof === 'roof_shingle') s.roofMat = rng.pick(SHINGLE_COLORS);
    s.door = door({ w: 0.85, h: 2.0, mat: rng.pick(['door_white', 'door_wood', 'door_green']), frame: 'trim_white', recess: 0.05 });
    s.garageDoor = 4.9; s.equipment = 0; s.frontOnShortSide = true;
    return s;
  },

  canopy(e) {
    const s = base('canopy', e);
    s.budget = 1500; s.baseH = 0; s.bayW = 5; s.equipment = 0;
    return s;
  },

  kiosk(e, d, rng) {
    const s = base('kiosk', e);
    s.budget = 1500;
    s.floorH = 2.8; s.floorHMin = 2.2; s.floorHMax = 3.6;
    s.baseH = 0.15; s.baseOut = 0; s.bayW = 2.4; s.cornerMargin = 0.35;
    s.win = win({ width: 1.6, sill: 1.0, height: 1.1, reveal: 0.06, cols: 2, rows: 1, glass: 'glass_store' });
    s.parapetH = 0.2; s.parapetT = 0.12; s.copingMat = 'frame_alu';
    s.cornice = { h: 0.18, out: 0.35, mat: 'frame_alu', at: 'all' };
    s.door = door({ w: 0.85, h: 2.05, mat: 'door_metal', frame: 'frame_alu', recess: 0.05 });
    s.equipment = 0.3; s.wall = e.material.wall;
    if (rng.chance(0.5)) s.win.frame = 'frame_bronze';
    return s;
  },
};

/** Preset for a building that carries no usable style key: decide from kind, size and height. */
export function classify(e: BuildingEntry, d: Dims): StyleKey {
  const k = e.kind;
  if (k === 'roof' || k === 'carport') return 'canopy';
  if (k === 'kiosk') return 'kiosk';
  if (k === 'parking') return 'parking_garage';
  if (k === 'stadium') return 'stadium';
  if (k === 'church' || k === 'chapel' || k === 'cathedral') return 'church';
  if (e.campus || k === 'university' || k === 'college' || k === 'school') return k === 'dormitory' ? 'dormitory' : 'academic';
  if (k === 'civic' || k === 'public' || k === 'government') return 'civic';
  if (d.height >= 40) return 'highrise';
  if (k === 'garage' || k === 'garages' || k === 'shed' || k === 'hut') return d.area < 150 ? 'shed' : 'commercial';
  if (k === 'retail' || k === 'commercial' || k === 'office' || k === 'supermarket') return 'commercial';
  if (k === 'apartments' || k === 'dormitory' || k === 'hotel') return 'apartment';
  if (k === 'house' || k === 'detached' || k === 'residential' || k === 'bungalow' || k === 'terrace') return d.area < 450 && d.height < 12.5 ? 'house' : 'apartment';
  if (k === 'industrial' || k === 'warehouse') return 'industrial';
  if (d.area < 60 && d.height < 4.5) return 'shed';
  if (d.area < 350 && d.height < 11) return 'house';
  if (d.height < 9) return 'commercial';
  return 'apartment';
}

export function resolveStyleKey(e: BuildingEntry, d: Dims): StyleKey {
  const raw = (e.material.style ?? '').toLowerCase();
  let key: StyleKey | undefined = (STYLE_KEYS as readonly string[]).includes(raw) ? (raw as StyleKey) : ALIASES[raw];
  if (!key) key = classify(e, d);
  // The brick academic building is the academic key on a brick wall.
  if (key === 'academic' && e.material.wall.startsWith('brick')) key = 'academic_brick';
  if (key === 'academic' && e.material.wall === 'glass') key = 'academic_modern';
  return sizeGuard(key, d);
}

/** Guards for entries whose size contradicts their key. */
function sizeGuard(key: StyleKey, d: Dims): StyleKey {
  if (key === 'parking_garage' && (d.area < 300 || d.height < 4)) key = 'shed';
  if (key === 'house' && d.area < 28) key = 'shed';
  // far beyond any house or kiosk in the data (374 m2 and 10.8 m; 74 m2 and 3.3 m): the key is wrong, not the size
  if (key === 'house' && (d.area > 600 || d.height > 14)) key = 'apartment';
  if (key === 'kiosk' && (d.area > 120 || d.height > 7)) key = 'commercial';
  if (key === 'shed' && d.area > 220) key = 'commercial';
  if ((key === 'apartment' || key === 'commercial') && d.height >= 45) key = 'highrise';
  return key;
}

/**
 * The manifest's wall says nothing about this building: it is the key every building of its kind gets
 * (tan stucco on an apartment block, cream on a shop). Such a wall is the kit's to choose.
 */
export function freeWall(e: BuildingEntry, key: StyleKey): boolean {
  const w = e.material.wall;
  return (key === 'apartment' || key === 'commercial' || key === 'highrise') && (w === 'stucco_tan' || w === 'stucco_cream');
}

/**
 * The walls a free building may have, each once, in this building's own order: the first is what it gets
 * by itself, the rest are what `wallColors()` falls back on when a neighbour already has that colour.
 * Pass `plan.rng.fork('wall')`: a fork, so the choice shifts no other draw.
 */
export function wallChoices(key: StyleKey, rng: Rng): string[] {
  const list: readonly string[] = key === 'highrise' ? TOWER_WALLS : key === 'commercial' ? COMMERCIAL_WALLS : APARTMENT_WALLS;
  const pool = list.slice();
  const out: string[] = [];
  while (pool.length > 0) {
    const pick = pool[rng.int(0, pool.length - 1)] as string;
    out.push(pick);
    for (let i = pool.length - 1; i >= 0; i--) if (pool[i] === pick) pool.splice(i, 1);
  }
  return out;
}

/**
 * The preset for an entry. `override` is the style a FacadeSpec names; it wins over the manifest's
 * key, except that a parking garage or a canopy stays what it is (a spec describing how a garage
 * looks must not turn it into a classroom block).
 */
export function resolveStyle(e: BuildingEntry, d: Dims, rng: Rng, override: StyleKey | null = null): StyleSpec {
  let key = resolveStyleKey(e, d);
  if (override && override !== key && key !== 'parking_garage' && key !== 'canopy') key = sizeGuard(override, d);
  return PRESETS[key](e, d, rng.fork('style'));
}
