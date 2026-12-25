/**
 * `entry.facade` (FacadeSpec in shared/types.ts): what one particular building looks like, as
 * collected by the building-spec track. Where a spec says something, it wins over the style preset.
 *
 * Specs are written by hand from photos, so nothing in one is trusted: numbers are range-checked,
 * colours are parsed, unknown words are ignored, and no spec content can make the generator throw.
 * A value that fails its check is dropped and the preset's value stays.
 */
import type { BuildingEntry, FacadeSpec, FacadeWindows } from '../../../shared/types';
import { MATERIALS, materialDef, parseHexColor, tintKey } from './palette';
import { ALIASES, STYLE_KEYS, type StyleKey, type StyleSpec, type WindowSpec } from './styles';

export type EntranceKind = 'single' | 'double' | 'lobby' | 'arcade' | 'garage';

/**
 * FacadeWindows plus what the kit can also do and the shared type does not have yet (read when present):
 * `group` windows side by side in each bay, `groupGap` meters of wall between them, and `through` for
 * one strip per bay that runs past the floors.
 */
export type WindowHints = FacadeWindows & { group?: number; groupGap?: number; through?: boolean };

export interface SideHint {
  /** Unit vector the wall faces, on the ground plane. */
  nx: number;
  nz: number;
  blank: boolean;
  windows: WindowHints | null;
  /** Wall material of this side (a base key) and its colour ('#rrggbb'); null: the building's. */
  wall: string | null;
  /** The spec gave a key of the material library, not words. */
  wallExact: boolean;
  wallColor: string | null;
  /**
   * The stretch of the frontage the rule is for: 0..1 from left to right, looking at the side from
   * outside, measured over the whole outline like an entrance's `along`. 0 and 1: the whole side.
   */
  from: number;
  to: number;
}

export interface EntranceHint {
  nx: number;
  nz: number;
  /** 0..1 from left to right, looking at the wall from outside. */
  along: number;
  width: number;
  kind: EntranceKind;
}

export interface FacadeHints {
  style: StyleKey | null;
  /** Wall, roof material family named in the style text ("brick", "clay tile"), as a base material key. */
  wallBase: string | null;
  roofBase: string | null;
  /** '#rrggbb'. */
  wallColor: string | null;
  trimColor: string | null;
  roofColor: string | null;
  storeys: number | null;
  storeyHeight: number | null;
  groundFloorHeight: number | null;
  windows: WindowHints | null;
  sides: SideHint[];
  /** null: not given, the generator places entrances itself. */
  entrances: EntranceHint[] | null;
  /** Lower-cased feature strings. */
  features: string[];
}

const WINDOW_TYPES = ['punched', 'ribbon', 'curtain', 'slit', 'none'] as const;
const ENTRANCE_KINDS = ['single', 'double', 'lobby', 'arcade', 'garage'] as const;

function num(v: unknown, lo: number, hi: number): number | null {
  return typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi ? v : null;
}

function hex(v: unknown): string | null {
  const c = parseHexColor(v);
  return c === null ? null : `#${c.toString(16).padStart(6, '0')}`;
}

/** Compass bearing a wall faces (0 = north, 90 = east) -> unit vector in (x, z). North is -Z. */
function bearingDir(deg: number): [number, number] {
  const r = (deg * Math.PI) / 180;
  return [Math.sin(r), -Math.cos(r)];
}

function cleanWindows(v: unknown): WindowHints | null {
  if (!v || typeof v !== 'object') return null;
  const w = v as Partial<WindowHints>;
  const type = (WINDOW_TYPES as readonly string[]).includes(w.type as string) ? (w.type as FacadeWindows['type']) : null;
  if (!type) return null;
  const out: WindowHints = { type };
  const group = num(w.group, 1, 6);
  const groupGap = num(w.groupGap, 0.05, 3);
  if (group !== null && Math.round(group) > 1) out.group = Math.round(group);
  if (groupGap !== null) out.groupGap = groupGap;
  if (w.through === true) out.through = true;
  const bay = num(w.bay, 0.8, 30);
  const width = num(w.width, 0.2, 30);
  const height = num(w.height, 0.25, 12);
  const sill = num(w.sill, 0, 6);
  const frame = hex(w.frameColor);
  const glass = hex(w.glassTint);
  if (bay !== null) out.bay = bay;
  if (width !== null) out.width = width;
  if (height !== null) out.height = height;
  if (sill !== null) out.sill = sill;
  if (frame) out.frameColor = frame;
  if (glass) out.glassTint = glass;
  return out;
}

/** A style name or a free description -> preset key. Exact keys and aliases first, then words. */
export function styleFromText(text: unknown): StyleKey | null {
  if (typeof text !== 'string') return null;
  const raw = text.trim().toLowerCase();
  if (!raw) return null;
  const snake = raw.replace(/[\s-]+/g, '_');
  if ((STYLE_KEYS as readonly string[]).includes(snake)) return snake as StyleKey;
  const alias = ALIASES[snake];
  if (alias) return alias;
  const has = (re: RegExp): boolean => re.test(raw);
  if (has(/parking|car park|garage/)) return 'parking_garage';
  if (has(/canopy|carport/)) return 'canopy';
  if (has(/stadium|arena|gymnasium|field ?house/)) return 'stadium';
  if (has(/church|chapel|cathedral/)) return 'church';
  if (has(/high.?rise|tower/)) return 'highrise';
  if (has(/dorm|residence hall|student housing/)) return 'dormitory';
  if (has(/brutal|mid.?century|international style|modernist|post.?war|concrete frame|classroom block/)) return 'academic';
  if (has(/spanish|mission|colonial|revival|romanesque|mediterranean|historic|beaux|neo.?class|classical|art.?deco|gothic|renaissance/)) return 'academic_historic';
  if (has(/brick/)) return 'academic_brick';
  if (has(/curtain.?wall|glass|contemporary|modern|high.?tech|metal panel/)) return 'academic_modern';
  if (has(/apartment|flats|condo/)) return 'apartment';
  if (has(/storefront|shopfront|retail|commercial|shop|restaurant|office/)) return 'commercial';
  if (has(/warehouse|industrial|workshop|plant/)) return 'industrial';
  if (has(/house|bungalow|victorian|craftsman|cottage/)) return 'house';
  if (has(/civic|library|museum|city hall|courthouse/)) return 'civic';
  if (has(/concrete|academic|classroom|lecture|laborator/)) return 'academic';
  return null;
}

function wallBaseFromText(raw: string): string | null {
  if (/brick/.test(raw)) return /buff|tan|yellow|blond/.test(raw) ? 'brick_buff' : /brown/.test(raw) ? 'brick_brown' : 'brick_red';
  if (/sandstone|limestone/.test(raw)) return 'sandstone';
  if (/stone/.test(raw)) return 'stone';
  if (/stucco|plaster|render/.test(raw)) return 'stucco_cream';
  if (/metal panel|aluminium panel|aluminum panel|corrugated|zinc/.test(raw)) return 'metal_panel';
  if (/siding|clapboard|weatherboard|shiplap/.test(raw)) return 'siding_white';
  if (/concrete|brutal|precast/.test(raw)) return 'concrete';
  return null;
}

/** A side's `wall`: a material key of the library as it is, or words like the style text ("buff brick"). */
function wallKeyFromText(text: string): { key: string; exact: boolean } | null {
  const raw = text.trim().toLowerCase();
  if (!raw || raw.length > 80) return null;
  const key = raw.replace(/[\s-]+/g, '_');
  const known = MATERIALS[key];
  if (known && ['brick', 'concrete', 'stucco', 'siding', 'metal'].includes(known.family) && !/^(roof|glass|door|frame|trim|equip|awning)/.test(key)) return { key, exact: true };
  const base = wallBaseFromText(raw);
  return base ? { key: base, exact: false } : null;
}

function roofBaseFromText(raw: string): string | null {
  if (/(clay|red|spanish|terra.?cotta|barrel|mission).{0,12}tile|tile(d)? roof/.test(raw)) return 'roof_tile_red';
  if (/standing.?seam|metal roof/.test(raw)) return 'roof_metal';
  if (/shingle/.test(raw)) return 'roof_shingle';
  return null;
}

/** Read and check `entry.facade`. null when there is none or nothing in it is usable. */
export function readFacadeHints(entry: BuildingEntry): FacadeHints | null {
  const f: unknown = entry.facade;
  if (!f || typeof f !== 'object') return null;
  const s = f as Partial<FacadeSpec>;
  const styleText = typeof s.style === 'string' ? s.style.toLowerCase() : '';
  const features: string[] = [];
  if (Array.isArray(s.features)) {
    for (const t of s.features) if (typeof t === 'string' && features.length < 40) features.push(t.toLowerCase().slice(0, 120));
  }
  const sides: SideHint[] = [];
  if (Array.isArray(s.sides)) {
    for (const it of s.sides) {
      if (!it || typeof it !== 'object' || sides.length >= 16) continue;
      const b = num((it as { bearingDeg?: unknown }).bearingDeg, -1e6, 1e6);
      if (b === null) continue;
      const d = bearingDir(b);
      const windows = cleanWindows((it as { windows?: unknown }).windows);
      const blank = (it as { blank?: unknown }).blank === true;
      // not in the shared type yet, read when present: wall, wallColor, span
      const more = it as { wall?: unknown; wallColor?: unknown; span?: unknown };
      const named = typeof more.wall === 'string' ? wallKeyFromText(more.wall) : null;
      const wall = named ? named.key : null;
      const wallColor = hex(more.wallColor);
      let from = 0;
      let to = 1;
      if (Array.isArray(more.span) && more.span.length === 2) {
        const a = num(more.span[0], 0, 1);
        const b = num(more.span[1], 0, 1);
        if (a !== null && b !== null && b - a > 1e-6) {
          from = a;
          to = b;
        }
      }
      if (!blank && !windows && !wall && !wallColor) continue;
      sides.push({ nx: d[0], nz: d[1], blank, windows, wall, wallExact: named ? named.exact : false, wallColor, from, to });
    }
  }
  let entrances: EntranceHint[] | null = null;
  if (Array.isArray(s.entrances) && s.entrances.length > 0) {
    entrances = [];
    for (const it of s.entrances) {
      if (!it || typeof it !== 'object' || entrances.length >= 24) continue;
      const e = it as { bearingDeg?: unknown; along?: unknown; width?: unknown; kind?: unknown };
      const b = num(e.bearingDeg, -1e6, 1e6);
      if (b === null) continue;
      const d = bearingDir(b);
      const kind = (ENTRANCE_KINDS as readonly string[]).includes(e.kind as string) ? (e.kind as EntranceKind) : 'single';
      const along = typeof e.along === 'number' && Number.isFinite(e.along) ? Math.min(1, Math.max(0, e.along)) : 0.5;
      const fallback = kind === 'single' ? 1.0 : kind === 'double' ? 1.9 : kind === 'garage' ? 6 : kind === 'arcade' ? 9 : 4.5;
      const width = typeof e.width === 'number' && Number.isFinite(e.width) && e.width > 0.3 ? Math.min(40, e.width) : fallback;
      entrances.push({ nx: d[0], nz: d[1], along, width, kind });
    }
    if (entrances.length === 0) entrances = null;
  }
  const storeys = num(s.storeys, 1, 90);
  const hints: FacadeHints = {
    style: styleFromText(s.style),
    wallBase: styleText ? wallBaseFromText(styleText) : null,
    roofBase: roofBaseFromText(`${styleText} ${features.join(' ')}`),
    wallColor: hex(s.wallColor),
    trimColor: hex(s.trimColor),
    roofColor: hex(s.roofColor),
    storeys: storeys === null ? null : Math.round(storeys),
    storeyHeight: num(s.storeyHeight, 2.2, 12),
    groundFloorHeight: num(s.groundFloorHeight, 2.2, 15),
    windows: cleanWindows(s.windows),
    sides,
    entrances,
    features,
  };
  const empty = !hints.style && !hints.wallBase && !hints.roofBase && !hints.wallColor && !hints.trimColor && !hints.roofColor
    && hints.storeys === null && hints.storeyHeight === null && hints.groundFloorHeight === null && !hints.windows
    && sides.length === 0 && !entrances && features.length === 0;
  return empty ? null : hints;
}

/** A style's window kit, changed to what the spec says. `curtain` is a ribbon from floor to ceiling. */
export function windowFromHints(base: WindowSpec, fw: WindowHints): WindowSpec {
  const w: WindowSpec = { ...base };
  delete w.group;
  delete w.groupGap;
  delete w.through;
  if (fw.type === 'punched') {
    w.mode = 'punched';
    if (base.mode === 'ribbon') {
      w.width = 1.4;
      w.height = Math.min(base.height, 1.9);
    }
    if (fw.width !== undefined) w.width = fw.width;
    w.cols = Math.max(1, Math.min(6, Math.round(w.width / 0.95)));
  } else if (fw.type === 'ribbon') {
    w.mode = 'ribbon';
    if (fw.width !== undefined && fw.width <= 3) w.colEvery = Math.max(0.6, fw.width);
  } else if (fw.type === 'curtain') {
    w.mode = 'ribbon';
    w.sill = 0.1;
    w.height = 30; // cut to the storey by the planner
    w.minDrop = 0.4;
    w.reveal = 0.05;
    w.rows = 1;
    w.sillBox = false;
    w.lintel = 0;
    w.casing = 0;
    w.glass = 'glass_dark';
    w.frame = 'frame_alu';
    if (fw.width !== undefined && fw.width <= 3) w.colEvery = Math.max(0.6, fw.width);
    else w.colEvery = 1.5;
  } else if (fw.type === 'slit') {
    w.mode = 'punched';
    w.width = fw.width ?? 0.5;
    w.height = 2.0;
    w.sill = 0.6;
    w.cols = 1;
    w.rows = 1;
    w.sillBox = false;
    w.lintel = 0;
    w.casing = 0;
  }
  if (fw.height !== undefined) w.height = fw.height;
  if (fw.sill !== undefined) w.sill = fw.sill;
  if (fw.frameColor) w.frame = tintKey(w.frame, fw.frameColor);
  if (fw.glassTint) w.glass = tintKey(w.glass, fw.glassTint);
  if (fw.group !== undefined && fw.group > 1 && w.mode === 'punched') {
    w.group = fw.group;
    w.groupGap = fw.groupGap ?? 0.3;
  }
  if (fw.through && fw.type !== 'none') {
    w.through = true;
    w.sillBox = false;
    w.lintel = 0;
  }
  return w;
}

/**
 * The spec rule for a wall facing (nx, nz): the side whose bearing is nearest, within 50 degrees.
 * `along` tells where the wall stands on the frontage of a side (0..1, see SideHint.from); with it a
 * rule for a stretch of the side is laid over the rule for the whole side, field by field. Without
 * it only rules for a whole side count.
 */
export function sideFor(hints: FacadeHints | null, nx: number, nz: number, along?: (side: SideHint) => number): SideHint | null {
  if (!hints) return null;
  let whole: SideHint | null = null;
  let part: SideHint | null = null;
  let wholeDot = 0.6428; // cos 50
  let partDot = 0.6428;
  for (const s of hints.sides) {
    const d = nx * s.nx + nz * s.nz;
    if (s.from <= 0 && s.to >= 1) {
      if (d > wholeDot + 1e-9) {
        wholeDot = d;
        whole = s;
      }
      continue;
    }
    if (!along || d <= partDot + 1e-9) continue;
    const a = along(s);
    if (a < s.from - 1e-6 || a > s.to + 1e-6) continue;
    partDot = d;
    part = s;
  }
  if (!part) return whole;
  if (!whole) return part;
  const says = part.blank || part.windows !== null;
  return {
    nx: part.nx, nz: part.nz, from: part.from, to: part.to,
    blank: says ? part.blank : whole.blank,
    windows: says ? part.windows : whole.windows,
    wall: part.wall ?? whole.wall,
    wallExact: part.wall ? part.wallExact : whole.wallExact,
    // a stretch that names its own wall does not take the colour meant for the rest of the side
    wallColor: part.wallColor ?? (part.wall ? null : whole.wallColor),
  };
}

const featured = (hints: FacadeHints, re: RegExp): boolean => hints.features.some((t) => re.test(t));

/**
 * Lay the spec over a resolved style preset: colours, storey heights, the window kit, and the
 * features the kit knows by name (see README: "FacadeSpec").
 */
/** Gives a style another wall. Whatever the preset made of the wall (belts, sills, pilasters, balcony panels) follows. */
export function swapWall(spec: StyleSpec, neu: string): void {
  const old = spec.wall;
  if (neu === old) return;
  if (spec.gableWall === old) spec.gableWall = neu;
  if (spec.pilaster && spec.pilaster.mat === old) spec.pilaster = { ...spec.pilaster, mat: neu };
  if (spec.belt && spec.belt.mat === old) spec.belt = { ...spec.belt, mat: neu };
  if (spec.eyebrow && spec.eyebrow.mat === old) spec.eyebrow = { ...spec.eyebrow, mat: neu };
  if (spec.cornice && spec.cornice.mat === old) spec.cornice = { ...spec.cornice, mat: neu };
  if (spec.balcony && spec.balcony.mat === old) spec.balcony = { ...spec.balcony, mat: neu };
  if (spec.win.sillMat === old) spec.win = { ...spec.win, sillMat: neu };
  if (spec.groundWin && spec.groundWin.sillMat === old) spec.groundWin = { ...spec.groundWin, sillMat: neu };
  spec.wall = neu;
}

/** Colours the roof ('#rrggbb'): the roof itself, a pent roof, and a coping made of roofing. A value that is no colour changes nothing. */
export function tintRoof(spec: StyleSpec, color: unknown): void {
  if (parseHexColor(color) === null) return;
  spec.roofMat = tintKey(spec.roofMat, color);
  if (spec.pent) spec.pent = { ...spec.pent, mat: tintKey(spec.pent.mat, color) };
  if (spec.copingMat.startsWith('roof_')) spec.copingMat = tintKey(spec.copingMat, color);
}

/** The spec says what the walls are made of or what colour they have, for the building or for one side. */
export function hintsNameWall(hints: FacadeHints): boolean {
  return !!(hints.wallColor || hints.wallBase || hints.sides.some((s) => s.wall !== null || s.wallColor !== null));
}

export function applyFacadeHints(spec: StyleSpec, hints: FacadeHints): void {
  // ---- what the wall is made of, then its colour ----
  // only when the spec names another kind of wall than the manifest's key already is
  if (hints.wallBase && spec.key !== 'parking_garage' && materialDef(hints.wallBase).family !== materialDef(spec.wall).family) swapWall(spec, hints.wallBase);
  if (hints.wallColor) swapWall(spec, tintKey(spec.wall, hints.wallColor));

  if (hints.trimColor) {
    const c = hints.trimColor;
    const trim = (key: string): string => (key === spec.wall ? key : tintKey(key, c));
    spec.trim = tintKey(spec.trim, c);
    spec.soffitMat = tintKey(spec.soffitMat, c);
    if (!spec.copingMat.startsWith('roof_')) spec.copingMat = trim(spec.copingMat);
    if (spec.belt) spec.belt = { ...spec.belt, mat: trim(spec.belt.mat) };
    if (spec.eyebrow) spec.eyebrow = { ...spec.eyebrow, mat: trim(spec.eyebrow.mat) };
    if (spec.cornice) spec.cornice = { ...spec.cornice, mat: trim(spec.cornice.mat) };
    if (spec.waterTable) spec.waterTable = { ...spec.waterTable, mat: trim(spec.waterTable.mat) };
    if (spec.pilaster) spec.pilaster = { ...spec.pilaster, mat: trim(spec.pilaster.mat) };
    spec.win = { ...spec.win, sillMat: trim(spec.win.sillMat) };
    spec.door = { ...spec.door, surroundMat: trim(spec.door.surroundMat) };
  }

  if (hints.roofBase) {
    spec.roofMat = hints.roofBase;
    if (hints.roofBase === 'roof_tile_red' && !spec.pent && spec.key !== 'parking_garage' && spec.key !== 'canopy') {
      spec.pent = { drop: 0.6, out: 0.5, mat: 'roof_tile_red' };
    }
  }
  if (hints.roofColor) tintRoof(spec, hints.roofColor);

  // ---- storeys ----
  if (hints.storeyHeight !== null) {
    spec.floorH = hints.storeyHeight;
    spec.floorHMin = Math.min(spec.floorHMin, hints.storeyHeight * 0.85);
    spec.floorHMax = Math.max(spec.floorHMax, hints.storeyHeight * 1.2);
  }
  if (hints.groundFloorHeight !== null) {
    spec.groundH = hints.groundFloorHeight;
    spec.groundHForced = true;
  }

  // ---- windows ----
  if (hints.windows) {
    if (hints.windows.type === 'none') spec.noWindows = true;
    else {
      spec.win = windowFromHints(spec.win, hints.windows);
      spec.groundWin = null;
      spec.windowRuns = 1;
    }
    if (hints.windows.bay !== undefined) spec.bayW = hints.windows.bay;
  }

  // ---- features by name ----
  if (hints.features.length === 0) return;
  const trimMat = spec.belt?.mat ?? spec.copingMat;
  if (featured(hints, /\bno balcon/)) spec.balcony = null;
  else if (featured(hints, /balcon/) && !spec.balcony && spec.key !== 'parking_garage' && spec.key !== 'canopy') {
    spec.balcony = { every: 2, depth: 1.3, solid: featured(hints, /solid|concrete balcon/), mat: spec.wall, railMat: 'railing', slabMat: 'concrete', doorW: 1.8, doorH: 2.1 };
  } else if (spec.balcony && featured(hints, /(solid|concrete|stucco|masonry)[\w ,-]*balcon|balcon[\w ,-]*(solid|concrete|stucco|masonry|parapet)/)) {
    // a style's balconies have open railings; a parapet takes a spec that says so
    spec.balcony = { ...spec.balcony, solid: true };
  }
  if (featured(hints, /sun.?shade|brise|eyebrow|overhang|sun.?screen|horizontal fin|projecting slab/) && !spec.eyebrow) {
    spec.eyebrow = { h: 0.1, out: 0.6, mat: trimMat.startsWith('roof_') ? 'concrete_light' : trimMat, at: 'all' };
  }
  if (featured(hints, /pilaster|colonnade|column|expressed frame|\bpiers?\b|vertical fin/) && !spec.pilaster) {
    spec.pilaster = { every: 1, w: 0.45, out: 0.15, mat: spec.wall };
  }
  if (featured(hints, /cornice/) && !spec.cornice) spec.cornice = { h: 0.4, out: 0.18, mat: 'concrete_light', at: 'all' };
  if (featured(hints, /belt course|string course|floor band|horizontal band|spandrel/) && !spec.belt) {
    spec.belt = { h: 0.25, out: 0.05, mat: 'concrete_light', at: 'all' };
  }
  if (featured(hints, /penthouse|mechanical (floor|level|storey|story)/)) spec.penthouse = true;
  if (featured(hints, /roof.?top (equipment|units|plant|mechanical)|hvac|air handl/)) spec.equipment = Math.max(spec.equipment, 0.8);
  if (featured(hints, /awning/) && spec.storefront) spec.storefront = { ...spec.storefront, awning: 1 };
  if (featured(hints, /\bno (porch|veranda)/)) spec.porch = null;
  if (featured(hints, /chimney/)) spec.chimney = true;
}
