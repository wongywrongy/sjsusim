/**
 * The plan: everything that is decided about a building before any triangle is made.
 * Clean rings -> volumes -> storeys -> runs -> bays -> openings. All three lods emit from the
 * same plan, which is what keeps their silhouettes identical.
 */
import type { BuildingEntry, DoorLink, Polygon, RoofShape, XZ } from '../../../shared/types';
import {
  areaUp, cleanRing, convexHull, cornerTurn, dist, distPointSeg, edgeNormal, minAreaRect, oppositeOverlap, orient, pointInPoly, polyArea,
  rectAlong, ringCentroid, type P2, type Poly, type Rect as BRect,
} from './geom';
import { capBrightness, knownMaterial, materialDef, tintKey } from './palette';
import type { ProfilePoint, Rect } from './panel';
import { hashString, mix32, Rng } from './rng';
import { applyFacadeHints, hintsNameWall, readFacadeHints, sideFor, swapWall, tintRoof, windowFromHints, type EntranceHint, type EntranceKind, type FacadeHints, type SideHint } from './spec';
import { freeWall, resolveStyle, wallChoices, type Dims, type DoorSpec, type StyleSpec, type WindowSpec } from './styles';

export interface FacadeOptions {
  lod: 0 | 1 | 2;
  seed?: number;
  /**
   * Unit vector on the ground, from the building toward the street it faces. Optional: without it
   * the front is guessed from the footprint. `streetHints()` computes it from paths.json.
   */
  frontDir?: XZ;
  /**
   * This building's doors from public/data/nav/doors.json (world coordinates). When any of them
   * fits a wall, the entrances are cut exactly there and the kit adds none of its own.
   */
  doors?: readonly DoorLink[];
  /**
   * What stands in the doorways. 'leaf' (the default): the closed door, merged into the mesh.
   * 'dark': no leaf and a dark lobby behind the opening; draw the leaves yourself from `doorLeaves()`.
   * 'open': no leaf and nothing behind, for a building whose interior is drawn.
   */
  doorways?: 'leaf' | 'dark' | 'open';
  /**
   * Height of the ground at a world position (the game's `ctx.groundAt`). `baseY` is the median ground
   * along the outline, so on a slope or beside a sunken court the ground lies lower along some walls.
   * With this, every wall goes down to FOOT_MARGIN below the lowest ground along it. Without it, every
   * wall goes down FOOT_DEPTH below the base, which is deeper than any drop in the data (3.8 m).
   */
  groundAt?: (x: number, z: number) => number;
  /**
   * Wall material for a building whose manifest wall is only the default of its kind (`freeWall()`),
   * as `wallColors()` chose it so that no two neighbours look alike. Without it such a building picks
   * one from its own seed, which varies a street but cannot know the neighbours. Ignored for a building
   * whose wall the manifest or a spec names, and when it is no key of the material library.
   */
  wall?: string;
  /**
   * The roof's colour as measured from above ('#rrggbb'), for example from the city's aerial photos.
   * It wins over the style and over a spec's roof colour, except a spec colour taken from a photo
   * (`facade.confidence === 'photo'`). The same value is read from a top-level `roofColor` of the entry.
   */
  roofColor?: string;
}

/** The brightest a measured roof colour is taken (linear luminance): a white roof with its dirt. */
export const ROOF_SEEN_MAX = 0.55;

/** How far the walls go below the base when nobody says where the ground is. */
export const FOOT_DEPTH = 4.5;
/** How far the walls go below the lowest ground along them when somebody does. */
export const FOOT_MARGIN = 0.5;

export type OpeningKind = 'window' | 'door' | 'storefront' | 'garage_door' | 'rollup' | 'balcony_door';

export interface Opening extends Rect {
  kind: OpeningKind;
  win: WindowSpec | null;
  door: DoorSpec | null;
  /** The side meets solid wall (gets a jamb and a frame member) rather than the next pane of a ribbon. */
  jambL: boolean;
  jambR: boolean;
  floor: number;
  /** Room cell of the fake interior behind the glass. */
  roomCol: number;
  roomRow: number;
  /** Ceiling height of that room, in wall coordinates. */
  ceilT: number;
  /** Centre line of that room along the wall. */
  roomS: number;
  balcony: boolean;
  /** A main entrance: gets the canopy. */
  main: boolean;
  /** Depth of the recess when it is not the style's own (the bays of an arcade). */
  recess?: number;
  /** Entrances only: where it comes from. Unset = the kit's own rule. */
  from?: 'map' | 'spec';
  /** The record of doors.json it was cut for. */
  link?: DoorLink;
}

export type Facing = 'front' | 'side' | 'back' | 'court';

export interface Run {
  ring: number;
  edge: number;
  ax: number;
  az: number;
  bx: number;
  bz: number;
  nx: number;
  nz: number;
  length: number;
  uOff: number;
  /** sin of the turn at each end: > 0 outside corner, < 0 inside corner. */
  turn0: number;
  turn1: number;
  facing: Facing;
  /** On the convex hull of the building, so nothing of the building itself stands in front of it. */
  exposed: boolean;
  /** The wall starts this far above the volume base (a taller part rising behind a lower one). */
  baseT: number;
  /** A wall standing on the ground goes down to here (0 or less, from the volume base): into the ground, so nothing shows under it where the ground falls away. */
  footT: number;
  top: ProfilePoint[];
  bays: { s0: number; s1: number }[];
  openings: Opening[];
  /** Pilaster centre lines. */
  pilasters: number[];
  storefront: boolean;
  hidden: boolean;
  /** From a FacadeSpec side rule: no windows on this wall, or its own window kit and bay spacing (0 = the style's). */
  blank: boolean;
  win: WindowSpec | null;
  bayW: number;
  /** From a FacadeSpec side rule: this wall's own material key; null = the style's wall. */
  wall: string | null;
}

export type RoofKind = 'flat' | 'gabled' | 'hipped' | 'shed' | 'pyramidal';

export interface Crease {
  /** Points with nx*x + nz*z = c lie on the fold. */
  nx: number;
  nz: number;
  c: number;
}

export interface RoofInfo {
  kind: RoofKind;
  rect: BRect;
  rise: number;
  creases: Crease[];
  /** Roof surface height above the eave line at a ground point. 0 everywhere for a flat roof. */
  hAt(x: number, z: number): number;
}

export interface Volume {
  poly: Poly;
  /** [outer, ...holes], oriented so the outward normal of a -> b is (-dz, dx). */
  rings: P2[][];
  /** Base, relative to the anchor. */
  y0: number;
  /** Wall height above y0: parapet top on a flat roof, eave on a pitched one. */
  H: number;
  roof: RoofInfo;
  /** Stands on the ground: gets the plinth, the ground storey and doors. */
  ground: boolean;
  main: boolean;
  /** A part that starts above the ground with nothing under it; gets an underside. */
  floating: boolean;
  /** A plain box standing on a roof (lift overrun, plant room, stair head): no storeys, no openings, no parapet. */
  roofbox: boolean;
  /** Storey lines above y0: [floor0, floor1, ..., top of last storey]. Empty when too low for windows. */
  floors: number[];
  /** Roof deck height above y0 (flat roofs). */
  deckT: number;
  /** Storeys from this index up are plant: blank walls. Set where a FacadeSpec counts fewer storeys than the volume has. */
  blankFrom?: number;
  runs: Run[];
}

export interface BuildingPlan {
  entry: BuildingEntry;
  spec: StyleSpec;
  dims: Dims;
  seed: number;
  rng: Rng;
  volumes: Volume[];
  /** Unit vector toward the street. */
  frontX: number;
  frontZ: number;
  /** The run carrying the porch or garage door, if any. */
  frontRun: Run | null;
  frontVolume: Volume | null;
  /** What `entry.facade` says about this building, checked; null without a spec. */
  hints: FacadeHints | null;
  /** Neither the manifest nor a spec names this building's wall: the kit chose `spec.wall`. */
  wallFree: boolean;
  /** Thin tall things lidar saw standing on a roof: light poles, antennas. Positions relative to the anchor. */
  masts: Mast[];
  /** Heights come from lidar or were set by hand, so roof boxes are the measured ones and none are invented. */
  measured: boolean;
  /** The doors of doors.json that were passed in, checked. */
  links: CheckedLink[];
  /** Those of them no wall could take, and why. */
  unplaced: { door: DoorLink; why: string }[];
}

/** A door of doors.json, checked and moved into the building's own frame. */
export interface CheckedLink {
  link: DoorLink;
  /** Relative to the anchor. */
  x: number;
  z: number;
  /** The way you face walking out; 0,0 when the record has no usable bearing. */
  nx: number;
  nz: number;
  width: number;
}

export interface Mast {
  x: number;
  z: number;
  /** Foot, relative to the anchor. */
  y0: number;
  h: number;
}

// ---------- rings ----------

function relRing(ring: readonly XZ[], ax: number, az: number): P2[] {
  const out: P2[] = [];
  for (const p of ring) {
    const x = Number(p[0]) - ax;
    const z = Number(p[1]) - az;
    if (Number.isFinite(x) && Number.isFinite(z)) out.push([x, z]);
  }
  return out;
}

function cleanPolygon(p: Polygon, ax: number, az: number): Poly | null {
  const raw = relRing(p.outer ?? [], ax, az);
  let outer = cleanRing(raw);
  if (!outer) {
    // Too small for the normal tolerances (a 2 m2 shed): keep whatever simple ring is there.
    outer = cleanRing(raw, 0.005);
    if (!outer) return null;
  }
  outer = orient(outer, true);
  const holes: P2[][] = [];
  for (const h of p.holes ?? []) {
    const c = cleanRing(relRing(h, ax, az));
    if (c && Math.abs(areaUp(c)) > 1.0) holes.push(orient(c, false));
  }
  return { outer, holes };
}

function perimeter(p: Poly): number {
  let s = 0;
  for (const ring of [p.outer, ...p.holes]) for (let i = 0; i < ring.length; i++) s += dist(ring[i] as P2, ring[(i + 1) % ring.length] as P2);
  return s;
}

// ---------- roofs ----------

export function makeRoof(kind: RoofKind, rect: BRect, rise: number, highSide: 1 | -1 = 1): RoofInfo {
  const { ux, uz, vx, vz, hu, hv } = rect;
  const uc = rect.cx * ux + rect.cz * uz;
  const vc = rect.cx * vx + rect.cz * vz;
  const a = Math.max(hv, 0.05);
  const b = Math.max(hu, 0.05);
  const creases: Crease[] = [];
  let hAt: (x: number, z: number) => number;
  if (kind === 'flat' || rise <= 0.01) {
    return { kind: 'flat', rect, rise: 0, creases, hAt: () => 0 };
  }
  if (kind === 'gabled') {
    creases.push({ nx: vx, nz: vz, c: vc });
    hAt = (x, z) => rise * (1 - Math.abs(x * vx + z * vz - vc) / a);
  } else if (kind === 'shed') {
    hAt = (x, z) => (rise * (highSide * (x * vx + z * vz - vc) + a)) / (2 * a);
  } else if (kind === 'pyramidal' || b - a < 0.25) {
    // u'/b = +-v'/a
    creases.push({ nx: ux / b - vx / a, nz: uz / b - vz / a, c: uc / b - vc / a });
    creases.push({ nx: ux / b + vx / a, nz: uz / b + vz / a, c: uc / b + vc / a });
    hAt = (x, z) => rise * Math.min(1 - Math.abs(x * vx + z * vz - vc) / a, 1 - Math.abs(x * ux + z * uz - uc) / b);
    kind = 'pyramidal';
  } else {
    // hipped: same slope on all four sides; ridge of length 2(b - a)
    const k = b - a;
    creases.push({ nx: vx, nz: vz, c: vc });
    creases.push({ nx: ux - vx, nz: uz - vz, c: uc - vc + k });
    creases.push({ nx: ux - vx, nz: uz - vz, c: uc - vc - k });
    creases.push({ nx: ux + vx, nz: uz + vz, c: uc + vc + k });
    creases.push({ nx: ux + vx, nz: uz + vz, c: uc + vc - k });
    hAt = (x, z) => rise * Math.min(1 - Math.abs(x * vx + z * vz - vc) / a, (b - Math.abs(x * ux + z * uz - uc)) / a);
  }
  return { kind, rect, rise, creases, hAt };
}

/** Parameters along a -> b (0..1, exclusive) where the segment crosses a roof fold. */
export function creaseCrossings(roof: RoofInfo, ax: number, az: number, bx: number, bz: number): number[] {
  const out: number[] = [];
  for (const c of roof.creases) {
    const da = c.nx * ax + c.nz * az - c.c;
    const db = c.nx * bx + c.nz * bz - c.c;
    if ((da > 1e-7 && db < -1e-7) || (da < -1e-7 && db > 1e-7)) out.push(da / (da - db));
  }
  out.sort((p, q) => p - q);
  const uniq: number[] = [];
  for (const t of out) if (t > 1e-5 && t < 1 - 1e-5 && (uniq.length === 0 || t - (uniq[uniq.length - 1] as number) > 1e-5)) uniq.push(t);
  return uniq;
}

// ---------- storeys ----------

function planFloors(spec: StyleSpec, start: number, top: number, levelsHint: number | null, ground: boolean, forced = false): number[] {
  const usable = top - start;
  if (usable < 1.9) return [];
  let n = 0;
  if (levelsHint && levelsHint >= 1) {
    const f = usable / levelsHint;
    // A count from a FacadeSpec is believed as long as a person can stand up in the result.
    if (forced) n = f >= 2.2 ? Math.round(levelsHint) : Math.max(1, Math.floor(usable / 2.2));
    else if (f >= spec.floorHMin * 0.92 && f <= spec.floorHMax * 1.12) n = Math.round(levelsHint);
  }
  if (!n) {
    n = Math.max(1, Math.round(usable / spec.floorH));
    while (n > 1 && usable / n < spec.floorHMin) n--;
    while (usable / n > spec.floorHMax && usable / (n + 1) >= spec.floorHMin) n++;
  }
  const floors: number[] = [start];
  let g = usable / n;
  if (ground && spec.groundH > 0 && (n >= 3 || (spec.groundHForced && n >= 2))) {
    const rest = (usable - spec.groundH) / (n - 1);
    if (rest >= (spec.groundHForced ? 2.2 : spec.floorHMin)) g = spec.groundH;
  }
  const f = n > 1 ? (usable - g) / (n - 1) : 0;
  for (let i = 0; i < n; i++) floors.push(start + g + f * i);
  floors[floors.length - 1] = top;
  return floors;
}

/**
 * Storey lines for another volume of the same building: the reference volume's lines as far as
 * they fit, and the same rhythm on up for a taller one, so floor lines run through from wing to
 * wing. `shift` is how far this volume's base lies above the reference's.
 */
function floorsLike(spec: StyleSpec, ref: readonly number[], start: number, top: number, shift: number, ground: boolean): number[] {
  if (top - start < 1.9) return [];
  const n = ref.length - 1;
  if (n < 1) return planFloors(spec, start, top, null, ground);
  const typical = n >= 3 ? ((ref[n - 1] as number) - (ref[1] as number)) / (n - 2)
    : n === 2 ? (ref[2] as number) - (ref[1] as number) : (ref[1] as number) - (ref[0] as number);
  const step = Math.max(2.2, typical);
  // the highest line that is a floor rather than the roof
  const last = n >= 2 ? (ref[n - 1] as number) : (ref[0] as number);
  const minTop = Math.max(2.0, spec.floorHMin * 0.8);
  const out: number[] = [start];
  for (let i = 1; i < 400; i++) {
    const line = (i <= n - 1 ? (ref[i] as number) : last + step * (i - Math.max(0, n - 1))) - shift;
    if (line > top - minTop) break;
    if (line >= start + 1.9) out.push(line);
  }
  out.push(top);
  return out;
}

// ---------- runs ----------

function buildRuns(vol: Volume, uSeed: number, hull: readonly P2[]): Run[] {
  const runs: Run[] = [];
  vol.rings.forEach((ring, ri) => {
    let u = uSeed + ri * 37.3;
    const n = ring.length;
    for (let i = 0; i < n; i++) {
      const a = ring[i] as P2;
      const b = ring[(i + 1) % n] as P2;
      const length = dist(a, b);
      const nn = edgeNormal(a, b);
      // top profile: both ends plus every fold the wall passes under
      const ts = [0, ...creaseCrossings(vol.roof, a[0], a[1], b[0], b[1]), 1];
      const top: ProfilePoint[] = ts.map((t) => {
        const x = a[0] + (b[0] - a[0]) * t;
        const z = a[1] + (b[1] - a[1]) * t;
        return { s: length * t, t: vol.H + Math.max(0, vol.roof.hAt(x, z)) };
      });
      let exposed = ri === 0;
      if (exposed) {
        const mx = (a[0] + b[0]) / 2;
        const mz = (a[1] + b[1]) / 2;
        let best = Infinity;
        for (let k = 0; k < hull.length; k++) {
          const p = hull[k] as P2;
          const q = hull[(k + 1) % hull.length] as P2;
          best = Math.min(best, distPointSeg(mx, mz, p[0], p[1], q[0], q[1]));
        }
        exposed = best < 0.6;
      }
      runs.push({
        ring: ri, edge: i, ax: a[0], az: a[1], bx: b[0], bz: b[1], nx: nn[0], nz: nn[1], length, uOff: u,
        turn0: cornerTurn(ring, i), turn1: cornerTurn(ring, (i + 1) % n),
        facing: ri === 0 ? 'side' : 'court', exposed, baseT: 0, footT: 0, top, bays: [], openings: [], pilasters: [], storefront: false, hidden: false,
        blank: false, win: null, bayW: 0, wall: null,
      });
      u += length;
    }
  });
  return runs;
}

function layoutBays(run: Run, spec: StyleSpec): void {
  if (run.blank) return;
  const ws = run.win ?? spec.win;
  const L = run.length;
  const ribbon = ws.mode === 'ribbon';
  const minBay = ribbon ? 1.8 : Math.max(1.1, ws.width * 0.7 + 0.5);
  let m = spec.cornerMargin;
  let usable = L - 2 * m;
  if (usable < minBay) {
    m = 0.35;
    usable = L - 2 * m;
    if (usable < minBay) return;
  }
  const n = Math.max(1, Math.round(usable / (run.bayW > 0 ? run.bayW : spec.bayW)));
  const w = usable / n;
  for (let i = 0; i < n; i++) run.bays.push({ s0: m + i * w, s1: m + (i + 1) * w });
}

/** Points spread over a polygon: its centroid and every corner and edge midpoint, pulled a little inward. */
function samplePoints(poly: Poly): P2[] {
  const ring = poly.outer;
  const c = ringCentroid(ring);
  const out: P2[] = [c];
  const n = ring.length;
  for (let i = 0; i < n; i++) {
    const a = ring[i] as P2;
    const b = ring[(i + 1) % n] as P2;
    out.push([a[0] + (c[0] - a[0]) * 0.15, a[1] + (c[1] - a[1]) * 0.15]);
    const mx = (a[0] + b[0]) / 2;
    const mz = (a[1] + b[1]) / 2;
    out.push([mx + (c[0] - mx) * 0.15, mz + (c[1] - mz) * 0.15]);
  }
  return out;
}

/** The volume a part stands on: the one under at least half of it (the tallest, when several are). */
function supportOf(poly: Poly, bodies: readonly Volume[]): Volume | null {
  const pts = samplePoints(poly);
  let best: Volume | null = null;
  let bestN = 0;
  for (const b of bodies) {
    let k = 0;
    for (const p of pts) if (pointInPoly(p[0], p[1], b.poly)) k++;
    if (k > bestN || (k === bestN && k > 0 && best && b.y0 + b.H > best.y0 + best.H)) {
      bestN = k;
      best = b;
    }
  }
  return best && bestN * 2 >= pts.length ? best : null;
}

// ---------- the plan ----------

function blankOpening(kind: OpeningKind, r: Rect, floor: number): Opening {
  return { ...r, kind, win: null, door: null, jambL: true, jambR: true, floor, roomCol: 0, roomRow: 0, ceilT: r.t1 + 0.3, roomS: (r.s0 + r.s1) / 2, balcony: false, main: false };
}

function doorWidth(d: DoorSpec): number {
  return d.w * d.leaves + 2 * d.sidelight;
}

export function planBuilding(entryIn: BuildingEntry, opts: FacadeOptions): BuildingPlan | null {
  // An entry without usable material keys still builds: cream stucco under a gravel roof.
  const m0 = (entryIn.material ?? {}) as Partial<BuildingEntry['material']>;
  const okWall = typeof m0.wall === 'string' && m0.wall.length > 0;
  const okRoof = typeof m0.roof === 'string' && m0.roof.length > 0;
  const entry: BuildingEntry = okWall && okRoof
    ? entryIn
    : { ...entryIn, material: { ...m0, wall: okWall ? (m0.wall as string) : 'stucco_cream', roof: okRoof ? (m0.roof as string) : 'roof_gravel' } };

  const seed = (opts.seed ?? hashString(String(entry.id ?? ''))) >>> 0;
  const rng = new Rng(seed);
  const ax = Number(entry.anchor?.[0]) || 0;
  const ay = Number(entry.anchor?.[1]) || 0;
  const az = Number(entry.anchor?.[2]) || 0;
  const baseY = (Number.isFinite(entry.baseY) ? entry.baseY : ay) - ay;

  const polys: Poly[] = [];
  for (const p of entry.footprint ?? []) {
    const c = cleanPolygon(p, ax, az);
    if (c) polys.push(c);
  }
  if (polys.length === 0) return null;
  polys.sort((p, q) => polyArea(q) - polyArea(p));
  const footArea = polys.reduce((s, p) => s + polyArea(p), 0);

  // ---- parts: building:part volumes and lidar roof levels ----
  interface PartIn { poly: Poly; min: number; h: number; roof: RoofShape | undefined; area: number }
  const partPolys: PartIn[] = [];
  for (const p of entry.parts ?? []) {
    const c = p?.footprint ? cleanPolygon(p.footprint, ax, az) : null;
    const h = Number(p?.height);
    const mn = Math.max(0, Number(p?.minHeight) || 0);
    if (!c || !Number.isFinite(h) || h - mn <= 0.4) continue;
    const area = polyArea(c);
    if (area > 1.5) partPolys.push({ poly: c, min: mn, h, roof: p.roof, area });
  }
  const groundParts = partPolys.filter((p) => p.min < 0.5);
  // Simple 3D Buildings convention: where the parts cover the outline, they are the building and the outline is not drawn.
  const partsReplace = groundParts.length > 0 && groundParts.reduce((s, p) => s + p.area, 0) >= 0.8 * footArea;

  let height = Number(entry.height);
  if (!Number.isFinite(height) || height < 0.4) height = 3;
  // A height borrowed from the tallest part belongs to that part; the body under the parts is as high as the lowest (as the app shell does).
  if (!partsReplace && entry.heightSource === 'building:part' && partPolys.length > 0) height = Math.max(3, Math.min(...partPolys.map((p) => p.h)));
  // For choosing a style, the building is as tall as its tallest substantial piece.
  let tallest = height;
  if (partsReplace) {
    const big = Math.max(60, 0.05 * footArea);
    let top = 0;
    let any = 0;
    for (const p of groundParts) {
      any = Math.max(any, p.h);
      if (p.area >= big) top = Math.max(top, p.h);
    }
    tallest = top > 0 ? top : any;
  }

  const allOuter: P2[] = polys.flatMap((p) => p.outer);
  const mar = minAreaRect(allOuter);
  const dims: Dims = {
    area: footArea,
    perimeter: polys.reduce((s, p) => s + perimeter(p), 0),
    height: tallest,
    levels: entry.levels && entry.levels > 0 ? entry.levels : null,
    long: mar.hu * 2,
    short: mar.hv * 2,
  };
  const hints = readFacadeHints(entry);
  const spec = resolveStyle(entry, dims, rng, hints ? hints.style : null);
  // A wall nobody named: the one chosen among the neighbours, or this building's own pick.
  const wallFree = freeWall(entry, spec.key) && !(hints && hintsNameWall(hints));
  if (wallFree) swapWall(spec, knownMaterial(opts.wall) ? opts.wall : (wallChoices(spec.key, rng.fork('wall'))[0] as string));
  if (hints) applyFacadeHints(spec, hints);
  // A measured roof colour: over the style and over a described one, under one read off a photo.
  const roofSeen = opts.roofColor ?? (entry as { roofColor?: unknown }).roofColor;
  const specRoofFromPhoto = !!hints?.roofColor && (entry.facade as { confidence?: unknown } | undefined)?.confidence === 'photo';
  if (roofSeen !== undefined && !specRoofFromPhoto) tintRoof(spec, capBrightness(roofSeen, ROOF_SEEN_MAX));

  // ---- roof shape ----
  const ridge = Number(entry.roof?.ridgeHeight);
  const hasRidge = Number.isFinite(ridge) && ridge > height + 0.15;
  const measured = entry.heightSource === 'lidar' || hasRidge;
  let shape: RoofShape = entry.roof?.shape ?? 'flat';
  // "complex" with a measured ridge: a hip of modest height stands in for whatever is really up there.
  const complex = shape === 'complex';
  if (complex) shape = hasRidge && ridge - height >= 0.6 ? 'hipped' : 'flat';
  if (shape !== 'gabled' && shape !== 'hipped' && shape !== 'shed' && shape !== 'pyramidal') shape = 'flat';
  // the style would rather have a pitched roof, and nothing measured says the roof is flat
  const preferred = shape === 'flat' && spec.preferRoof !== null && !measured;
  if (preferred) shape = spec.preferRoof as RoofShape;
  if (spec.key === 'parking_garage' || spec.key === 'canopy') shape = 'flat';
  // Pitched roofs make sense on house-like spans; a 60 m wide "gable" from a stray tag would be a mountain.
  if (shape !== 'flat' && dims.short > 28 && !measured) shape = 'flat';
  if (shape !== 'flat' && hints?.roofBase === 'roof_tile_red') spec.pent = null;

  const roofFor = (poly: Poly, H: number, kindIn: RoofShape | undefined, ridgeAbs: number | undefined, useEntryAzimuth: boolean, tame = false): RoofInfo => {
    const pts = poly.outer;
    let rect = minAreaRect(pts);
    const az0 = entry.roof?.ridgeAzimuthDeg;
    if (useEntryAzimuth && az0 !== undefined && Number.isFinite(az0)) {
      const r = (az0 * Math.PI) / 180;
      rect = rectAlong(pts, Math.sin(r), -Math.cos(r));
    }
    const kind: RoofKind = kindIn === 'gabled' || kindIn === 'hipped' || kindIn === 'shed' || kindIn === 'pyramidal' ? kindIn : 'flat';
    if (kind === 'flat') return makeRoof('flat', rect, 0);
    // roof.ridgeHeight is measured from baseY like `height` (pipeline/build.py: height + rise).
    let rise: number;
    if (ridgeAbs !== undefined && Number.isFinite(ridgeAbs) && ridgeAbs > H + 0.15) {
      // measured: believed, within what a roof drawn as one height field can show
      rise = ridgeAbs - H;
      const cap = tame ? Math.min(4.5, rect.hv * 0.9) : Math.min(10, rect.hv * (kind === 'shed' ? 1.5 : 2.2));
      rise = Math.min(rise, Math.max(0.5, cap));
    } else {
      rise = Math.tan((spec.pitchDeg * Math.PI) / 180) * (kind === 'shed' ? rect.hv * 1.1 : rect.hv);
      rise = Math.min(rise, Math.max(0.5, rect.hv * 1.3), 7);
      if (kind === 'shed') rise = Math.min(rise, 2.6);
    }
    return makeRoof(kind, rect, rise, rng.fork('shed').chance(0.5) ? 1 : -1);
  };

  // ---- volumes ----
  const volumes: Volume[] = [];
  const masts: Mast[] = [];
  // A flat roof measured by lidar is the roof level itself, and the parapet stands on top of it
  // (pipeline/README.md: "parapets, usually 0.3 to 1 m more, are not included"). From any other source
  // the height is the top of the walls, and the deck lies a parapet lower.
  const lidarFlat = entry.heightSource === 'lidar' && spec.key !== 'canopy';
  const mkVolume = (poly: Poly, y0: number, H: number, roof: RoofInfo, ground: boolean, main: boolean, floating: boolean, roofbox = false): Volume => {
    const flat = !roofbox && roof.kind === 'flat';
    const parapet = flat ? Math.min(spec.parapetH, H * 0.3, lidarFlat ? 1 : Infinity) : 0;
    const top = flat && lidarFlat ? H + parapet : H;
    return { poly, rings: [poly.outer, ...poly.holes], y0, H: top, roof, ground, main, floating, roofbox, floors: [], deckT: top - parapet, runs: [] };
  };
  /** A part's own roof: its shape, and the building's ridge where that is plausibly this part's. */
  const partRoof = (p: PartIn, y0Rel: number, H: number): RoofInfo => {
    const over = hasRidge ? ridge - (y0Rel + H) : 0;
    return roofFor(p.poly, H, p.roof, over > 0.3 && over < 8 ? H + over : undefined, false, p.roof === 'complex');
  };

  if (partsReplace) {
    let mainIdx = 0;
    let best = -1;
    groundParts.forEach((p, i) => {
      if (p.area > best) {
        best = p.area;
        mainIdx = i;
      }
    });
    groundParts.forEach((p, i) => {
      const H = p.h - p.min;
      volumes.push(mkVolume(p.poly, baseY + p.min, H, partRoof(p, p.min, H), true, i === mainIdx, false));
    });
  } else {
    polys.forEach((poly, i) => {
      const roof = roofFor(poly, height, shape, entry.roof?.ridgeHeight, true, complex);
      // An OSM height is the top of the building, so a roof the style adds has to fit under it.
      const H = preferred && entry.heightSource === 'osm:height' && roof.rise > 0 ? Math.max(height * 0.6, height - roof.rise) : height;
      volumes.push(mkVolume(poly, baseY, H, roof, true, i === 0, false));
    });
  }
  const bodies = volumes.slice();

  // What stands on those: plant rooms and lift overruns (blank boxes), poles (masts), upper storeys set back
  // (more building), and parts hanging in the air with nothing under them.
  for (const p of partsReplace ? partPolys.filter((q) => q.min >= 0.5) : partPolys) {
    const sup = supportOf(p.poly, bodies);
    const top = baseY + p.h;
    if (sup && baseY + p.min <= sup.y0 + sup.H + 0.75) {
      // the roof it stands on: the deck of a flat roof, the eave line of a pitched one
      const roofTop = sup.y0 + sup.deckT;
      const rise = top - roofTop;
      if (rise < 0.6) continue;
      if (p.area < 14 && rise >= 3.5 && rise > 1.5 * Math.sqrt(p.area)) {
        const c = ringCentroid(p.poly.outer);
        const foot = sup.y0 + sup.deckT;
        masts.push({ x: c[0], z: c[1], y0: foot, h: Math.min(top - foot, 14) });
        continue;
      }
      if ((p.area <= 250 || p.area < 0.3 * footArea) && rise <= 8.5) {
        const y0 = sup.roof.kind === 'flat' ? sup.y0 + sup.deckT : roofTop - 0.3;
        volumes.push(mkVolume(p.poly, y0, top - y0, makeRoof('flat', minAreaRect(p.poly.outer), 0), false, false, false, true));
      } else {
        volumes.push(mkVolume(p.poly, roofTop, rise, partRoof(p, roofTop - baseY, rise), false, false, false));
      }
    } else if (p.min >= 0.5) {
      const H = p.h - p.min;
      volumes.push(mkVolume(p.poly, baseY + p.min, H, partRoof(p, p.min, H), false, false, true));
    } else {
      // a ground part lying outside the outline: its own piece of building
      const v = mkVolume(p.poly, baseY, p.h, partRoof(p, 0, p.h), true, false, false);
      volumes.push(v);
      bodies.push(v);
    }
  }

  // ---- front direction ----
  let fx = 0;
  let fz = 0;
  const fd = opts.frontDir;
  if (fd && Number.isFinite(fd[0]) && Number.isFinite(fd[1]) && Math.hypot(fd[0], fd[1]) > 1e-6) {
    const l = Math.hypot(fd[0], fd[1]);
    fx = fd[0] / l;
    fz = fd[1] / l;
  }
  const hull = convexHull(allOuter);
  const uSeed = rng.fork('uv').range(0, 50);

  // ---- storeys: one grid for the whole building, taken from its tallest substantial ground volume ----
  const mainVol = volumes.find((v) => v.main) ?? (volumes[0] as Volume);
  let ref = mainVol;
  // A storey count from a FacadeSpec describes the body whose roof is where the count puts it (or at the
  // entry's height): the grid is set there, taller pieces carry it on up, and what they have above the
  // count is plant. Without a count the tallest substantial piece sets the grid and the lower ones follow.
  const counted = hints?.storeys != null;
  {
    const total = bodies.reduce((a, v) => a + polyArea(v.poly), 0);
    const target = counted && hints?.storeyHeight ? (hints.storeys as number) * hints.storeyHeight : height;
    let miss = Math.abs(ref.deckT - target);
    for (const v of bodies) {
      if (!v.ground || polyArea(v.poly) < 0.08 * total) continue;
      if (counted) {
        const d = Math.abs(v.deckT - target);
        if (d < miss - 0.01) {
          miss = d;
          ref = v;
        }
      } else if (v.deckT > ref.deckT + 0.01) ref = v;
    }
  }
  // A house stands on a raised floor, as far as its eave leaves room for a door under it. Between
  // one storey and two (an eave around 4.5 to 5 m) there is no good single room: with the floor near
  // the ground two low storeys fit, and where they do not, the floor goes up like the raised
  // basements of the old houses around the campus.
  const levelHint = hints?.storeys ?? dims.levels;
  if (spec.key === 'house' && ref.ground) {
    const top = ref.deckT;
    let b = Math.max(0, Math.min(spec.baseH, top * 0.25, top - 2.3));
    const usable = top - b;
    if (usable > spec.floorHMax && usable < 2 * spec.floorHMin) {
      if (levelHint !== 1 && top - 0.2 >= 2 * spec.floorHMin + 0.02) b = Math.max(0.2, top - 2 * spec.floorHMin - 0.01);
      else b = Math.min(1.5, top - spec.floorHMax);
    }
    spec.baseH = b;
  }
  const startOf = (v: Volume): number => (v.ground && spec.key === 'house' ? Math.max(0, Math.min(spec.baseH, v.H * 0.25, v.deckT - 2.3)) : 0);
  const refFloors = spec.key === 'canopy'
    ? []
    : planFloors(spec, startOf(ref), ref.deckT, levelHint, true, hints?.storeys != null);
  // Where a wall stands on the frontage that faces a side's way: 0..1 from left to right seen from
  // outside, over every outline on the ground (the measure of an entrance's `along`).
  const frontage = new Map<SideHint, [number, number]>();
  const alongSide = (side: SideHint, run: Run): number => {
    const tx = side.nz;
    const tz = -side.nx;
    let ext = frontage.get(side);
    if (!ext) {
      let lo = Infinity;
      let hi = -Infinity;
      for (const v of volumes) {
        if (!v.ground) continue;
        for (const q of v.rings[0] as P2[]) {
          const t = q[0] * tx + q[1] * tz;
          if (t < lo) lo = t;
          if (t > hi) hi = t;
        }
      }
      ext = [lo, hi];
      frontage.set(side, ext);
    }
    if (!(ext[1] > ext[0])) return 0.5;
    return (((run.ax + run.bx) / 2) * tx + ((run.az + run.bz) / 2) * tz - ext[0]) / (ext[1] - ext[0]);
  };
  for (const vol of volumes) {
    if (vol.roofbox || spec.key === 'canopy') vol.floors = [];
    else if (vol === ref) vol.floors = refFloors;
    else if (vol.floating) vol.floors = planFloors(spec, 0, vol.deckT, null, false);
    else vol.floors = floorsLike(spec, refFloors, startOf(vol), vol.deckT, vol.y0 - ref.y0, vol.ground);
    if (counted && vol !== ref && vol.floors.length > 1) {
      const refTop = ref.y0 + ref.deckT;
      let k = 0;
      while (k < vol.floors.length - 1 && vol.y0 + (vol.floors[k + 1] as number) <= refTop + 0.6) k++;
      if (k < vol.floors.length - 1) vol.blankFrom = k;
    }
    vol.runs = buildRuns(vol, uSeed, hull);
    if (vol.roofbox) continue;
    for (const run of vol.runs) {
      const side = run.ring === 0 ? sideFor(hints, run.nx, run.nz, (sd) => alongSide(sd, run)) : null;
      if (side) {
        if (side.blank || side.windows?.type === 'none') run.blank = true;
        else if (side.windows) {
          run.win = windowFromHints(spec.win, side.windows);
          if (side.windows.bay !== undefined) run.bayW = side.windows.bay;
        }
        if ((side.wall || side.wallColor) && spec.key !== 'parking_garage' && spec.key !== 'canopy') {
          // another kind of wall only when the side names one; then its colour
          // a key of the library is taken as it is; words ("brick") change the wall only when they name another kind than it is
          let key = spec.wall;
          if (side.wall && (side.wallExact || materialDef(side.wall).family !== materialDef(key).family)) key = side.wall;
          if (side.wallColor) key = tintKey(key, side.wallColor);
          if (key !== spec.wall) run.wall = key;
        }
      }
      layoutBays(run, spec);
    }
  }

  // ---- walls shared between volumes: start the taller one on the roof of the lower one ----
  // The lower one has no wall and no parapet on that side, so its roof (the deck of a flat roof, the eave
  // of a pitched one) runs up to the shared line, and that is where the taller wall has to begin: a
  // parapet's height above it would leave a slot to look into.
  if (volumes.length > 1) {
    for (const va of volumes) {
      for (const run of va.runs) {
        const a: P2 = [run.ax, run.az];
        const b: P2 = [run.bx, run.bz];
        let covered = 0;
        let lowest = Infinity;
        for (const vb of volumes) {
          if (vb === va) continue;
          for (const ring of vb.rings) {
            for (let i = 0; i < ring.length; i++) {
              const o = oppositeOverlap(a, b, ring[i] as P2, ring[(i + 1) % ring.length] as P2);
              if (!o) continue;
              if (vb.y0 > va.y0 + 0.3) continue; // the neighbour starts higher: the wall below it stays visible
              covered += o.t1 - o.t0;
              lowest = Math.min(lowest, vb.y0 + vb.deckT - va.y0);
            }
          }
        }
        if (covered >= 0.85 * run.length && lowest > 0.2) {
          run.baseT = Math.min(lowest, va.H);
          // the neighbour's roof is as high as ours or higher: nothing of this wall shows, and no parapet parts the two roofs
          if (lowest >= va.deckT - 0.02) run.hidden = true;
        }
      }
    }
  }

  // ---- walls on the ground go into it ----
  {
    const groundAt = typeof opts.groundAt === 'function' ? opts.groundAt : null;
    for (const vol of volumes) {
      if (!vol.ground) continue;
      for (const run of vol.runs) {
        if (run.hidden || run.baseT >= 0.05) continue;
        let foot = -FOOT_DEPTH;
        if (groundAt) {
          let low = Infinity;
          const n = Math.max(1, Math.ceil(run.length / 2));
          for (let k = 0; k <= n; k++) {
            let g = Number.NaN;
            try {
              g = Number(groundAt(ax + run.ax + ((run.bx - run.ax) * k) / n, az + run.az + ((run.bz - run.az) * k) / n));
            } catch {
              // a ground that can't answer is no ground: the default depth stands
            }
            if (Number.isFinite(g) && g < low) low = g;
          }
          if (low < Infinity) foot = Math.max(-60, Math.min(0, low - ay - vol.y0) - FOOT_MARGIN);
        }
        run.footT = foot;
      }
    }
  }

  // ---- guess the front when nobody told us ----
  if (fx === 0 && fz === 0) {
    if (spec.frontOnShortSide) {
      const r = minAreaRect(mainVol.poly.outer);
      const sgn = rng.fork('front').chance(0.5) ? 1 : -1;
      fx = r.ux * sgn;
      fz = r.uz * sgn;
    } else {
      let best: Run | null = null;
      for (const run of mainVol.runs) {
        if (run.ring !== 0 || !run.exposed || run.hidden) continue;
        if (!best || run.length > best.length + 0.01) best = run;
      }
      if (!best) for (const run of mainVol.runs) if (!best || run.length > best.length) best = run;
      fx = best ? best.nx : 1;
      fz = best ? best.nz : 0;
    }
  }
  for (const vol of volumes) {
    for (const run of vol.runs) {
      if (run.ring !== 0) continue;
      const d = run.nx * fx + run.nz * fz;
      run.facing = d > 0.75 ? 'front' : d < -0.75 ? 'back' : 'side';
    }
  }

  const plan: BuildingPlan = {
    entry: entryIn, spec, dims, seed, rng, volumes, frontX: fx, frontZ: fz, frontRun: null, frontVolume: null,
    // a height set by hand is the top of the building as much as a lidar one: nothing is invented above it
    hints, wallFree, masts, measured: entry.heightSource === 'lidar' || entry.heightSource === 'override',
    links: checkLinks(String(entry.id ?? ''), opts.doors, ax, az), unplaced: [],
  };

  // The run that carries the porch, the garage door or the roll-up doors: the longest exposed front run.
  {
    let best: Run | null = null;
    let bestScore = 0;
    for (const run of mainVol.runs) {
      if (run.ring !== 0 || run.hidden || run.baseT > 0.1) continue;
      const d = run.nx * fx + run.nz * fz;
      if (d < 0.5) continue;
      const score = run.length * d * d * (run.exposed ? 1 : 0.5);
      if (score > bestScore + 0.01) {
        bestScore = score;
        best = run;
      }
    }
    plan.frontRun = best;
    plan.frontVolume = best ? mainVol : null;
  }

  if (spec.key !== 'parking_garage' && spec.key !== 'canopy') planOpenings(plan);
  return plan;
}

// ---------- openings ----------

/**
 * Where on the building a FacadeSpec entrance goes: on the walls facing its bearing, the one that
 * covers the position `along` the whole frontage, and of those the one standing furthest out.
 */
export function locateEntrance(plan: BuildingPlan, h: EntranceHint): { vol: Volume; run: Run; s: number } | null {
  // A wall facing N runs left to right (seen from outside) along (N.z, -N.x).
  const tx = h.nz;
  const tz = -h.nx;
  let lo = Infinity;
  let hi = -Infinity;
  for (const vol of plan.volumes) {
    if (!vol.ground) continue;
    for (const p of vol.rings[0] as P2[]) {
      const t = p[0] * tx + p[1] * tz;
      if (t < lo) lo = t;
      if (t > hi) hi = t;
    }
  }
  if (!(hi > lo)) return null;
  const target = lo + h.along * (hi - lo);
  let best: { vol: Volume; run: Run; s: number } | null = null;
  let bestScore = -Infinity;
  for (const vol of plan.volumes) {
    if (!vol.ground || vol.floors.length < 2) continue;
    for (const run of vol.runs) {
      if (run.ring !== 0 || run.hidden || run.baseT > 0.1 || run.length < 1.4) continue;
      const facing = run.nx * h.nx + run.nz * h.nz;
      if (facing < 0.64) continue;
      const ta = run.ax * tx + run.az * tz;
      const tb = run.bx * tx + run.bz * tz;
      if (tb - ta < 1e-6) continue;
      const miss = target < ta ? ta - target : target > tb ? target - tb : 0;
      const out = ((run.ax + run.bx) / 2) * h.nx + ((run.az + run.bz) / 2) * h.nz;
      const score = -100 * miss + out + facing;
      if (score > bestScore + 1e-9) {
        bestScore = score;
        best = { vol, run, s: Math.min(1, Math.max(0, (target - ta) / (tb - ta))) * run.length };
      }
    }
  }
  return best;
}

/** How far a door of doors.json may lie from the wall it is cut into, meters. */
const LINK_REACH = 3;

function checkLinks(id: string, doors: unknown, ax: number, az: number): CheckedLink[] {
  const out: CheckedLink[] = [];
  if (!Array.isArray(doors)) return out;
  for (const raw of doors as unknown[]) {
    if (out.length >= 64) break;
    if (!raw || typeof raw !== 'object') continue;
    const d = raw as Partial<DoorLink>;
    if (typeof d.building === 'string' && d.building !== id) continue;
    if (typeof d.x !== 'number' || typeof d.z !== 'number' || !Number.isFinite(d.x) || !Number.isFinite(d.z)) continue;
    const has = typeof d.bearingDeg === 'number' && Number.isFinite(d.bearingDeg);
    const bearing = has ? (((d.bearingDeg as number) % 360) + 360) % 360 : 0;
    const rad = (bearing * Math.PI) / 180;
    const width = typeof d.width === 'number' && Number.isFinite(d.width) && d.width > 0 ? Math.min(12, Math.max(0.6, d.width)) : 0.95;
    const source = d.source === 'map' || d.source === 'model' || d.source === 'photo' || d.source === 'guess' ? d.source : 'map';
    const link: DoorLink = {
      id: typeof d.id === 'string' && d.id.length > 0 ? d.id : `${id}:${out.length}`,
      building: id, x: d.x, z: d.z, bearingDeg: bearing, width, source,
    };
    out.push({ link, x: d.x - ax, z: d.z - az, nx: has ? Math.sin(rad) : 0, nz: has ? -Math.cos(rad) : 0, width });
  }
  return out;
}

/** The wall a door of doors.json belongs to (the nearest one that faces its way) and where along it. */
export function locateLink(plan: BuildingPlan, c: CheckedLink): { vol: Volume; run: Run; s: number; miss: number } | null {
  let best: { vol: Volume; run: Run; s: number; miss: number } | null = null;
  let bestScore = Infinity;
  for (const vol of plan.volumes) {
    if (!vol.ground || vol.roofbox) continue;
    for (const run of vol.runs) {
      if (run.hidden || run.baseT > 0.1 || run.length < 0.9) continue;
      const facing = c.nx === 0 && c.nz === 0 ? 1 : run.nx * c.nx + run.nz * c.nz;
      if (facing < 0.2) continue;
      const ux = (run.bx - run.ax) / run.length;
      const uz = (run.bz - run.az) / run.length;
      const s = Math.min(run.length, Math.max(0, (c.x - run.ax) * ux + (c.z - run.az) * uz));
      const miss = Math.hypot(c.x - (run.ax + ux * s), c.z - (run.az + uz * s));
      const score = miss + (1 - facing) * 2;
      if (score < bestScore - 1e-9) {
        bestScore = score;
        best = { vol, run, s, miss };
      }
    }
  }
  return best && best.miss <= LINK_REACH ? best : null;
}

interface EntranceJob {
  vol: Volume;
  run: Run;
  /** Centre of the doorway along the run. */
  s: number;
  kind: EntranceKind;
  width: number;
  /** A door of doors.json: it keeps its place, and is narrowed rather than moved when a wall end is near. */
  link: DoorLink | null;
}

/** Cuts one entrance into its wall. Returns the doorway, or null when the wall cannot take it. */
function cutEntrance(plan: BuildingPlan, job: EntranceJob, nth: number): Opening | null {
  const { spec } = plan;
  const { vol, run } = job;
  const L = run.length;
  const topMin = Math.min(...run.top.map((p) => p.t));
  const storeys = vol.floors.length >= 2;
  const ft0 = storeys ? (vol.floors[0] as number) : 0;
  const ft1 = storeys ? (vol.floors[1] as number) : topMin + 0.1;
  const headMax = Math.min(ft1 - 0.1, topMin - 0.05);
  const base = spec.key === 'house' ? ft0 : 0;
  const exact = job.link !== null;
  const edge = exact ? 0.06 : 0.25;
  // An exact door keeps its place: the room it has is twice the distance to the nearer end of the wall.
  const room = exact ? Math.max(2 * Math.min(job.s - edge, L - edge - job.s), Math.min(0.9, L - 2 * edge)) : L - 2 * edge;
  const put = (o: Opening): boolean => {
    if (o.s0 < 0.04 || o.s1 > L - 0.04 || o.t1 > topMin - 0.02 || o.s1 - o.s0 < 0.3) return false;
    if (run.openings.some((p) => p.s0 < o.s1 + 0.05 && p.s1 > o.s0 - 0.05)) return false;
    o.roomCol = 11 + nth * 7;
    o.ceilT = Math.max(o.t1 + 0.2, Math.min(ft1 - 0.25, ft0 + 3.4));
    run.openings.push(o);
    return true;
  };
  const centre = (w: number): number => Math.min(L - w / 2 - edge, Math.max(w / 2 + edge, job.s));
  const tag = (o: Opening): Opening => {
    o.from = exact ? 'map' : 'spec';
    if (job.link) o.link = job.link;
    return o;
  };

  if (job.kind === 'garage') {
    const w = Math.min(Math.max(2.4, job.width), 7, room);
    const hgt = Math.min(4.2, headMax - 0.3);
    if (w < 2.2 || hgt < 2.0) return null;
    const c = centre(w);
    const o = tag(blankOpening('rollup', { s0: c - w / 2, s1: c + w / 2, t0: 0, t1: hgt }, 0));
    return put(o) ? o : null;
  }

  const glazedMat = spec.door.glazed ? spec.door.mat : 'frame_alu';
  const glazedFrame = spec.door.glazed ? spec.door.frame : 'frame_alu';
  let d: DoorSpec;
  let kind = job.kind;
  if ((kind === 'lobby' || kind === 'arcade') && room < 2.4) kind = 'double';
  if (kind === 'double' && room < 1.6) kind = 'single';
  // A door of doors.json with as many leaves as the style's own door is that door, sidelights and canopy
  // included; anything else is a secondary door, and on the plainer sides of a shop or a works a service door.
  const own = exact && spec.door.leaves === (kind === 'single' ? 1 : 2);
  const service = exact && kind === 'single' && run.facing !== 'front' && !run.storefront
    && (spec.key === 'commercial' || spec.key === 'industrial' || spec.key === 'stadium');
  // Like the kit's own entrances, it keeps its sidelights only while they fit the bay it stands in.
  let bayRoom = Infinity;
  if (exact) {
    const bay = run.bays.find((b) => job.s >= b.s0 - 1e-6 && job.s <= b.s1 + 1e-6);
    if (bay) {
      const pil = spec.pilaster;
      const pilHalf = pil && bay.s1 - bay.s0 > pil.w * 2.5 ? pil.w / 2 : 0;
      bayRoom = 2 * Math.min(job.s - bay.s0, bay.s1 - job.s) - 0.3 - 2 * pilHalf;
    }
  }
  if (kind === 'single') {
    const w = Math.min(1.25, Math.max(0.8, job.width), Math.max(0.7, room));
    d = service ? { ...spec.serviceDoor, leaves: 1, sidelight: 0, w } : { ...spec.door, leaves: 1, sidelight: own ? spec.door.sidelight : 0, w, canopy: own ? spec.door.canopy : 'none' };
  } else if (kind === 'double') d = { ...spec.door, leaves: 2, sidelight: own ? spec.door.sidelight : 0, w: Math.min(1.15, Math.max(0.75, job.width / 2)) };
  else {
    const total = Math.min(Math.max(2.4, kind === 'arcade' ? Math.min(job.width, 4.2) : job.width), 14, room);
    d = {
      ...spec.door, leaves: 2, w: 0.95, glazed: true, mat: glazedMat, frame: glazedFrame, sidelight: Math.max(0, (total - 1.9) / 2),
      canopy: kind === 'lobby' ? 'slab' : 'none', recess: kind === 'arcade' ? 0.9 : Math.max(spec.door.recess, 0.3),
    };
  }
  if (d.w * d.leaves + 2 * d.sidelight > Math.min(room, kind === 'single' || kind === 'double' ? bayRoom : Infinity)) d = { ...d, sidelight: 0 };
  if (exact && d.w * d.leaves > room + 1e-9) {
    // a door of doors.json keeps its place: narrower leaves, or one leaf, rather than no door
    if (d.leaves === 2 && room / 2 >= 0.75) d = { ...d, w: room / 2 };
    else if (room >= 0.7) d = { ...d, leaves: 1, w: Math.min(1.25, room) };
  }
  if (d.w * d.leaves > room + 1e-9) return null;
  // a lobby or an arcade is glazed up to the head; other doors keep the style's transom
  let transom = kind === 'lobby' || kind === 'arcade' ? Math.max(0, Math.min(headMax, base + d.h + 1.0) - (base + d.h)) : d.transom;
  if (base + d.h + transom > headMax) transom = 0;
  // a low storey gets a low door rather than none
  if (base + d.h > headMax && headMax - base >= 1.95) d = { ...d, h: headMax - base };
  if (base + d.h > headMax) return null;
  d = { ...d, transom };
  const w = doorWidth(d);
  const c = centre(w);
  const head = base + d.h + transom;
  const door = tag(blankOpening('door', { s0: c - w / 2, s1: c + w / 2, t0: base, t1: head }, 0));
  door.door = d;
  door.main = !service;
  if (!put(door)) return null;

  if (kind === 'arcade') {
    // glazed bays between piers on both sides of the doorway, set back as deep as it is
    const want = Math.min(Math.max(job.width, w), 40);
    const module = Math.max(2.6, w + 0.5);
    const each = Math.max(0, Math.min(6, Math.round((want - w) / 2 / module)));
    for (const dir of [-1, 1]) {
      for (let k = 1; k <= each; k++) {
        const mid = c + dir * k * module;
        const bay = blankOpening('storefront', { s0: mid - (module - 0.5) / 2, s1: mid + (module - 0.5) / 2, t0: base + 0.12, t1: head }, 0);
        bay.recess = 0.9;
        bay.roomS = mid;
        if (!put(bay)) break;
      }
    }
  }
  return door;
}

/** Entrances a FacadeSpec lists, cut where it says. Returns how many were placed. */
function placeHintEntrances(plan: BuildingPlan): number {
  let placed = 0;
  for (const h of plan.hints?.entrances ?? []) {
    const at = locateEntrance(plan, h);
    if (at && cutEntrance(plan, { vol: at.vol, run: at.run, s: at.s, kind: h.kind, width: h.width, link: null }, placed)) {
      if (placed === 0) porchFollows(plan, at.vol, at.run);
      placed++;
    }
  }
  return placed;
}

/** The porch of a house or a church stands where its first door is. */
function porchFollows(plan: BuildingPlan, vol: Volume, run: Run): void {
  if (!vol.main || run.ring !== 0 || (plan.spec.key !== 'house' && plan.spec.key !== 'church')) return;
  plan.frontRun = run;
  plan.frontVolume = vol;
}

/**
 * The doors of doors.json, cut where that file has them. A FacadeSpec entrance near one of them
 * lends its kind (lobby, arcade...); otherwise the width decides. Returns how many were placed.
 */
function placeLinkedDoors(plan: BuildingPlan): number {
  if (plan.links.length === 0) return 0;
  const told = (plan.hints?.entrances ?? []).map((h) => ({ h, at: locateEntrance(plan, h) }));
  let placed = 0;
  for (const c of plan.links) {
    const at = locateLink(plan, c);
    if (!at) {
      plan.unplaced.push({ door: c.link, why: `no wall within ${LINK_REACH} m faces that way` });
      continue;
    }
    let kind: EntranceKind = c.width >= 2.7 ? 'lobby' : c.width >= 1.5 ? 'double' : 'single';
    let width = c.width;
    let near = 3;
    for (const t of told) {
      if (!t.at || t.at.run !== at.run) continue;
      const gap = Math.abs(t.at.s - at.s);
      if (gap < near) {
        near = gap;
        kind = t.h.kind;
        // the record gives the clear width of the door; the spec, the whole glazed front around it
        width = kind === 'lobby' || kind === 'arcade' ? Math.max(c.width, t.h.width) : c.width;
      }
    }
    if (kind === 'garage' && c.width < 2.2) kind = 'single';
    const door = cutEntrance(plan, { vol: at.vol, run: at.run, s: at.s, kind, width, link: c.link }, placed);
    if (!door) {
      plan.unplaced.push({ door: c.link, why: 'the wall there cannot take a door of that size' });
      continue;
    }
    if (placed === 0) porchFollows(plan, at.vol, at.run);
    placed++;
  }
  return placed;
}

function planOpenings(plan: BuildingPlan): void {
  const { spec, rng } = plan;
  let roomCol = rng.fork('rooms').int(0, 900);
  const roomRow0 = rng.fork('rooms2').int(0, 900);

  // ---- doors from doors.json come first; failing those, the entrances a FacadeSpec lists; then the kit's own ----
  const linked = placeLinkedDoors(plan) > 0;
  const fromSpec = linked ? 0 : placeHintEntrances(plan);

  // ---- which bays hold the main entrances ----
  const entranceAt = new Map<Run, number>();
  if (!linked && fromSpec === 0) {
    const cands: { run: Run; score: number }[] = [];
    for (const vol of plan.volumes) {
      if (!vol.ground || vol.floors.length < 2) continue;
      for (const run of vol.runs) {
        if (run.hidden || run.baseT > 0.1 || run.bays.length === 0) continue;
        const bayW = (run.bays[0] as { s0: number; s1: number }).s1 - (run.bays[0] as { s0: number; s1: number }).s0;
        if (bayW < spec.door.w * spec.door.leaves + 0.4) continue;
        const w = run.facing === 'front' ? 1.6 : run.facing === 'side' ? 1 : run.facing === 'back' ? 0.7 : 0.45;
        cands.push({ run, score: run.length * w * (run.exposed ? 1 : 0.6) * (vol.main ? 1 : 0.5) });
      }
    }
    cands.sort((p, q) => q.score - p.score || p.run.ring - q.run.ring || p.run.edge - q.run.edge);
    const want = spec.key === 'house' || spec.key === 'shed' || spec.key === 'church' || spec.key === 'kiosk' ? 1 : spec.entrances;
    const used: Run[] = [];
    for (const c of cands) {
      if (used.length >= want) break;
      // spread entrances over different sides
      if (used.some((u) => u.nx * c.run.nx + u.nz * c.run.nz > 0.5)) continue;
      used.push(c.run);
    }
    if ((spec.key === 'house' || spec.key === 'church') && plan.frontRun && plan.frontRun.bays.length > 0) {
      used.length = 0;
      used.push(plan.frontRun);
    } else if ((spec.key === 'house' || spec.key === 'church') && used.length > 0) {
      // the wall toward the street cannot take a door: the house is entered where one fits, and its porch goes there
      const run = used[0] as Run;
      const vol = plan.volumes.find((v) => v.runs.includes(run));
      if (vol) porchFollows(plan, vol, run);
    }
    const er = rng.fork('entrance');
    for (const run of used) {
      const n = run.bays.length;
      let bay = Math.floor((n - 1) / 2);
      if (spec.key === 'house' && n >= 2) bay = er.chance(0.5) ? 0 : n - 1;
      entranceAt.set(run, bay);
    }
  }

  for (const vol of plan.volumes) {
    const floors = vol.floors;
    const nFloors = floors.length - 1;
    if (nFloors < 1) continue;
    for (const run of vol.runs) {
      if (run.hidden || run.bays.length === 0) continue;
      const runRng = new Rng(mix32(plan.seed, mix32(run.ring * 7919 + run.edge, hashString('run'))));
      const roll = runRng.next();
      const runWindows = !spec.noWindows && (run.win !== null || run.facing === 'front' || roll < spec.windowRuns);
      const balconyPhase = runRng.int(0, 5);
      const serviceBay = runRng.int(0, Math.max(0, run.bays.length - 1));
      const topMin = Math.min(...run.top.map((p) => p.t));
      const bayW = (run.bays[0] as { s0: number; s1: number }).s1 - (run.bays[0] as { s0: number; s1: number }).s0;
      const pil = spec.pilaster;
      const pilHalf = pil && bayW > pil.w * 2.5 ? pil.w / 2 : 0;
      if (pilHalf > 0) {
        const every = Math.max(1, (pil as { every: number }).every);
        for (let i = 0; i <= run.bays.length; i++) {
          if (i % every !== 0 && i !== run.bays.length) continue;
          run.pilasters.push(i < run.bays.length ? (run.bays[i] as { s0: number }).s0 : (run.bays[i - 1] as { s1: number }).s1);
        }
      }
      const isFrontRun = run === plan.frontRun;
      const sf = vol.ground && spec.storefront && run.facing === 'front' && run.baseT < 0.1 && !run.win ? spec.storefront : null;
      run.storefront = !!sf;
      /** Bays whose window runs up through the storeys (WindowSpec.through). */
      const strips = new Map<number, Opening[]>();

      for (let f = 0; f < nFloors; f++) {
        const ft0 = floors[f] as number;
        const ft1 = floors[f + 1] as number;
        if (ft0 < run.baseT - 0.05) continue;
        if (vol.blankFrom !== undefined && f >= vol.blankFrom) continue;
        const groundFloor = vol.ground && f === 0;
        const ws = run.win ?? (groundFloor && spec.groundWin ? spec.groundWin : spec.win);
        // Blank side walls are a low-building thing: from three storeys up, the upper floors are always lit.
        const wantsWindows = runWindows || (!spec.noWindows && nFloors >= 3 && !groundFloor);
        const ceilT = Math.min(ft1 - 0.25, ft0 + 3.4);
        const roomRow = roomRow0 + f;

        // ---- special ground storey of a shed: one garage door (or a plain door) on the front run ----
        if (groundFloor && spec.garageDoor > 0) {
          if (isFrontRun) {
            const L = run.length;
            const hgt = Math.min(2.15, Math.min(ft1, topMin) - ft0 - 0.25);
            const w = Math.min(spec.garageDoor, L >= 5.9 ? 4.9 : 2.5, L - 0.7);
            if (w >= 2.1 && hgt >= 1.8) {
              const o = blankOpening('garage_door', { s0: L / 2 - w / 2, s1: L / 2 + w / 2, t0: 0, t1: ft0 + hgt }, f);
              run.openings.push(o);
            } else if (!linked && L >= spec.door.w + 0.5 && Math.min(ft1, topMin) - ft0 >= spec.door.h + 0.15) {
              const o = blankOpening('door', { s0: L / 2 - spec.door.w / 2, s1: L / 2 + spec.door.w / 2, t0: 0, t1: ft0 + spec.door.h }, f);
              o.door = spec.door;
              run.openings.push(o);
            }
            continue;
          }
        }

        for (let bi = 0; bi < run.bays.length; bi++) {
          const bay = run.bays[bi] as { s0: number; s1: number };
          const bw = bay.s1 - bay.s0;
          const bc = (bay.s0 + bay.s1) / 2;
          const col = roomCol;
          roomCol += 3;

          // ---- main entrance ----
          if (groundFloor && entranceAt.get(run) === bi) {
            let d = spec.door;
            if (doorWidth(d) > bw - 0.3 - 2 * pilHalf) d = { ...d, sidelight: 0 };
            if (doorWidth(d) > bw - 0.3 - 2 * pilHalf && d.leaves === 2) d = { ...d, leaves: 1 };
            const w = doorWidth(d);
            const doorBase = spec.key === 'house' ? ft0 : 0;
            let h = d.h + d.transom;
            // the same limits as cutEntrance, so a door published and handed back is the same door
            if (doorBase + h > Math.min(ft1 - 0.1, topMin - 0.05)) {
              d = { ...d, transom: 0 };
              h = d.h;
            }
            // a low storey gets a low door rather than none
            const headRoom = Math.min(ft1 - 0.1, topMin - 0.05) - doorBase;
            if (h > headRoom && headRoom >= 1.95) {
              d = { ...d, h: headRoom };
              h = headRoom;
            }
            if (w <= bw - 0.2 - 2 * pilHalf && doorBase + h <= Math.min(ft1 - 0.1, topMin - 0.05)) {
              const o = blankOpening('door', { s0: bc - w / 2, s1: bc + w / 2, t0: doorBase, t1: doorBase + h }, f);
              o.door = d;
              o.main = true;
              o.roomCol = col;
              o.roomRow = roomRow;
              o.ceilT = ceilT;
              run.openings.push(o);
              continue;
            }
          }

          // ---- storefront bay ----
          if (groundFloor && sf) {
            const head = Math.min(sf.head, ft1 - 0.45, topMin - 0.3);
            if (head - sf.bulkhead >= 1.2 && bw >= 1.6) {
              const s0 = bay.s0 + 0.18;
              const s1 = bay.s1 - 0.18;
              // An entrance the data placed in this bay: the shopfront closes up to it on both sides.
              const given = run.openings.find((o) => o.from !== undefined && o.kind === 'door' && o.door !== null && o.s0 < s1 - 0.05 && o.s1 > s0 + 0.05);
              if (given && given.door) {
                const gd = given.door;
                const fits = head >= given.t0 + gd.h + 0.05;
                if (fits) {
                  // one leaf frame between two panes, glazed up to the head of the shopfront like the kit's own shop doors
                  const c = (given.s0 + given.s1) / 2;
                  const lw = Math.min(gd.w * gd.leaves, given.s1 - given.s0);
                  given.s0 = c - lw / 2;
                  given.s1 = c + lw / 2;
                  given.t1 = head;
                  given.door = { ...gd, sidelight: 0, transom: Math.max(0, head - given.t0 - gd.h), recess: 0.1, canopy: 'none', surround: 0 };
                  given.ceilT = Math.max(head + 0.2, ceilT);
                }
                const gap = fits ? 0 : 0.12;
                for (const side of [-1, 1]) {
                  const a = side < 0 ? s0 : given.s1 + gap;
                  const b = side < 0 ? given.s0 - gap : s1;
                  if (b - a < 0.3) continue;
                  const pane = blankOpening('storefront', { s0: a, s1: b, t0: sf.bulkhead, t1: head }, f);
                  if (fits) {
                    if (side < 0) {
                      pane.jambR = false;
                      given.jambL = false;
                    } else {
                      pane.jambL = false;
                      given.jambR = false;
                    }
                  }
                  pane.roomS = bc;
                  pane.roomCol = col;
                  pane.roomRow = roomRow;
                  pane.ceilT = Math.max(head + 0.2, ceilT);
                  run.openings.push(pane);
                }
                continue;
              }
              const step = Math.max(1, Math.round(sf.doorEvery / bw));
              const doorBay = bi % step === Math.min(Math.floor(step / 2), run.bays.length - 1);
              const d = spec.door;
              if (doorBay && !linked && head >= d.h + 0.05 && s1 - s0 >= d.w + 0.9) {
                const dx0 = bc - d.w / 2;
                const dx1 = bc + d.w / 2;
                const left = blankOpening('storefront', { s0, s1: dx0, t0: sf.bulkhead, t1: head }, f);
                const mid = blankOpening('door', { s0: dx0, s1: dx1, t0: 0, t1: head }, f);
                const right = blankOpening('storefront', { s0: dx1, s1, t0: sf.bulkhead, t1: head }, f);
                left.jambR = false;
                right.jambL = false;
                mid.jambL = false;
                mid.jambR = false;
                mid.door = { ...d, transom: Math.max(0, head - d.h), sidelight: 0, leaves: 1 };
                for (const o of [left, mid, right]) {
                  o.roomS = bc;
                  o.roomCol = col;
                  o.roomRow = roomRow;
                  o.ceilT = Math.max(head + 0.2, ceilT);
                  run.openings.push(o);
                }
              } else {
                const o = blankOpening('storefront', { s0, s1, t0: sf.bulkhead, t1: head }, f);
                o.roomCol = col;
                o.roomRow = roomRow;
                o.ceilT = Math.max(head + 0.2, ceilT);
                run.openings.push(o);
              }
              continue;
            }
          }

          // ---- roll-up doors on an industrial front ----
          if (groundFloor && spec.rollup && isFrontRun && bi % 2 === 0) {
            const w = Math.min(3.8, bw - 1.0);
            const h = Math.min(4.2, Math.min(ft1, topMin) - 0.7);
            if (w >= 2.6 && h >= 2.6) {
              run.openings.push(blankOpening('rollup', { s0: bc - w / 2, s1: bc + w / 2, t0: 0, t1: h }, f));
              continue;
            }
          }

          // ---- a service door on plainer runs ----
          if (groundFloor && !linked && run.facing !== 'front' && bi === serviceBay && !entranceAt.has(run) && run.length > 7
            && (spec.key === 'commercial' || spec.key === 'industrial' || spec.key === 'stadium' || (spec.key === 'shed' && plan.dims.area > 18 && run.facing === 'side' && runRng.chance(0.5)))) {
            const d = spec.key === 'shed' ? spec.door : spec.serviceDoor;
            if (bw >= d.w + 0.5 && Math.min(ft1, topMin) >= d.h + 0.2) {
              const o = blankOpening('door', { s0: bc - d.w / 2, s1: bc + d.w / 2, t0: 0, t1: d.h }, f);
              o.door = d;
              run.openings.push(o);
              continue;
            }
          }

          // a bay with an entrance from the data has nothing else on its ground floor, like the kit's own entrance bays
          if (groundFloor && run.openings.some((o) => o.from !== undefined && o.floor === 0 && (o.s0 + o.s1) / 2 >= bay.s0 && (o.s0 + o.s1) / 2 <= bay.s1)) continue;

          if (!wantsWindows) continue;

          // ---- balcony door ----
          const bal = spec.balcony;
          if (bal && !groundFloor && f >= (spec.key === 'highrise' ? 2 : 1) && (bi + balconyPhase) % bal.every === 0) {
            const nearInside0 = run.turn0 < -0.3 && bay.s0 < bal.depth + 0.4;
            const nearInside1 = run.turn1 < -0.3 && run.length - bay.s1 < bal.depth + 0.4;
            const w = Math.min(bal.doorW, bw - 0.7);
            const h = Math.min(bal.doorH, ft1 - ft0 - 0.4);
            if (!nearInside0 && !nearInside1 && w >= 1.2 && h >= 1.9 && ft0 + h <= topMin - 0.05) {
              const o = blankOpening('balcony_door', { s0: bc - w / 2, s1: bc + w / 2, t0: ft0 + 0.03, t1: ft0 + h }, f);
              o.win = { ...ws, cols: 2, rows: 1, sillBox: false, lintel: 0, casing: 0 };
              o.balcony = true;
              o.roomCol = col;
              o.roomRow = roomRow;
              o.ceilT = ceilT;
              run.openings.push(o);
              continue;
            }
          }

          // ---- the ordinary window ----
          const sill = Math.max(ws.sill, groundFloor && spec.key !== 'house' ? spec.baseH + 0.12 : 0);
          let t0 = ft0 + sill;
          let t1 = Math.min(t0 + ws.height, ft1 - ws.minDrop, topMin - 0.12);
          if (t1 - t0 < Math.min(0.55, ws.height * 0.6)) {
            // storey too low for the normal window: slide the sill down a little before giving up
            t0 = ft0 + Math.max(0.3, sill - 0.5);
            t1 = Math.min(t0 + ws.height, ft1 - Math.min(ws.minDrop, 0.3), topMin - 0.12);
            if (t1 - t0 < 0.45) continue;
          }
          if (ws.through) {
            // one strip per bay through the storeys: the window of a storey above lengthens the one below
            const below = strips.get(bi);
            if (below) {
              const storeys = (below[0] as Opening).win ? ((below[0] as Opening).win as WindowSpec).rows + 1 : 2;
              for (const o of below) {
                o.t1 = t1;
                o.win = { ...ws, rows: storeys, rowSplit: 0.5 };
              }
              continue;
            }
          }
          const spans: [number, number][] = [];
          if (ws.mode === 'ribbon') spans.push([bay.s0 + pilHalf, bay.s1 - pilHalf]);
          else {
            // a group stands as a whole in the middle of the bay; it loses windows until it fits
            const room = bw - Math.min(0.5, bw * 0.35);
            const gap = ws.groupGap ?? 0.3;
            let n = Math.max(1, ws.group ?? 1);
            while (n > 1 && n * ws.width + (n - 1) * gap > room) n--;
            const w = n > 1 ? ws.width : Math.min(ws.width, room);
            if (w < 0.3) continue;
            const total = n * w + (n - 1) * gap;
            for (let k = 0; k < n; k++) spans.push([bc - total / 2 + k * (w + gap), bc - total / 2 + k * (w + gap) + w]);
          }
          const made: Opening[] = [];
          for (const [s0, s1] of spans) {
            if (s1 - s0 < 0.4) continue;
            const o = blankOpening('window', { s0, s1, t0, t1 }, f);
            o.win = ws.through ? { ...ws, rows: 1 } : ws;
            o.roomCol = col;
            o.roomRow = roomRow;
            o.ceilT = ceilT;
            run.openings.push(o);
            made.push(o);
          }
          if (ws.through && made.length > 0) strips.set(bi, made);
        }
      }
      // Keep only openings that sit inside the wall and do not overlap an earlier one.
      {
        const ok: Opening[] = [];
        for (const o of run.openings) {
          if (o.s0 < 0.04 || o.s1 > run.length - 0.04 || o.t0 < run.baseT - 1e-6 || o.t1 > topMin - 0.02) continue;
          if (o.s1 - o.s0 < 0.3 || o.t1 - o.t0 < 0.3) continue;
          if (ok.some((p) => p.s0 < o.s1 - 1e-4 && p.s1 > o.s0 + 1e-4 && p.t0 < o.t1 - 1e-4 && p.t1 > o.t0 + 1e-4)) continue;
          ok.push(o);
        }
        run.openings = ok;
      }
      // A pilaster never stands in a doorway (FacadeSpec entrances are not tied to the bays).
      if (pilHalf > 0) run.pilasters = run.pilasters.filter((c) => !run.openings.some((o) => o.s0 < c + pilHalf - 0.02 && o.s1 > c - pilHalf + 0.02));
      // Panes of a ribbon that touch share a mullion instead of each getting a jamb.
      for (const o of run.openings) {
        if (o.kind !== 'window') continue;
        for (const p of run.openings) {
          if (p === o || p.kind !== 'window' || Math.abs(p.t0 - o.t0) > 1e-4 || Math.abs(p.t1 - o.t1) > 1e-4) continue;
          if (Math.abs(p.s1 - o.s0) < 1e-4) o.jambL = false;
          if (Math.abs(p.s0 - o.s1) < 1e-4) o.jambR = false;
        }
      }
    }
  }
}
