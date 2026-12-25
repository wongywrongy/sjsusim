/**
 * Map features -> ordered ground layers.
 *
 * Reads tags, not only `kind`, so it keeps working if the data pipeline renames a kind.
 * Everything here is in integer millimeters with +Y north (x = X * 1000, y = -Z * 1000),
 * so counter-clockwise rings have positive area, as Clipper expects.
 */
import { EndType, FillRule, JoinType, area, difference, inflatePaths, intersect, union, type Path64, type Paths64 } from 'clipper2-ts';
import type { AreaFeature, PathFeature, Polygon, XZ } from '../../../shared/types';
import { CURB_WIDTH, SURF, type SurfId } from './surfaces';

/** Integer units per meter. */
export const SCALE = 1000;

/** A leftover strip is paved only when it is at least this big (m2) and this wide on average (m). */
const MIN_STRIP_AREA = 0.25;
const MIN_STRIP_WIDTH = 0.08;

export interface Bounds {
  minX: number;
  minZ: number;
  maxX: number;
  maxZ: number;
}

export interface TreeSpot {
  x: number;
  z: number;
  crownRadius: number;
}

/**
 * Where the asphalt is, from the Streets track (src/streets/surface.ts StreetSurface): carriageway outlines
 * measured curb to curb, which take the place of the buffered centre lines of the ways they list.
 */
export interface StreetOutlines {
  /** Carriageway outlines in world meters. */
  roads: Polygon[];
  /** Ids in paths.json that `roads` covers; their own width is not used. */
  ways: string[];
}

export interface GroundInput {
  areas: AreaFeature[];
  paths: PathFeature[];
  /** Without it every street is its centre line buffered by the width in paths.json. */
  streets?: StreetOutlines;
  /** Building footprints from the manifest. The ground under them becomes a plain slab. */
  footprints?: Polygon[];
  /** Tree trunks. Each one gets a mulch well where it stands in paving or lawn. */
  trees?: TreeSpot[];
  bounds: Bounds;
}

/** Art-direction corrections for single features, keyed by id. Small on purpose. */
export interface PathOverride {
  surface?: 'pavers' | 'concrete' | 'plates' | 'asphalt';
  width?: number;
}

export interface GroundOptions {
  /**
   * Half-width in meters of the paving laid around campus walks, below lawns in priority.
   * Lawn edges in the map were traced from imagery and walks are drawn as thin lines, so the
   * real paved area is "everything between the lawns near a walk", not a 2.5 m strip.
   */
  campusHalo: number;
  /** Width in meters of the sidewalk laid between a street curb and whatever lies beyond. */
  apron: number;
  /**
   * Leftover ground (planting bed, yard, unmapped lot) narrower than this many meters is paved over.
   * Such strips come from two outlines that were traced a little apart, not from real beds.
   */
  minBed: number;
  /** Width in meters of the concrete coping laid around pools and fountain basins. */
  coping: number;
  overrides: Record<string, PathOverride>;
  /** Round paved places the map does not have. Flush with what lies around them. */
  /** Round paving the map lacks. With `band` only a ring of that width is paved, up to `radius`. */
  discs: { x: number; z: number; radius: number; band?: number; surface: 'pavers' | 'concrete' | 'plates' }[];
  /**
   * Driveways the map lacks: asphalt at carriageway level from a garage opening (x, z) along `bearing`
   * (degrees, 0 = north) for `length` meters, through bed, sidewalk and curb. `replaces` names mapped
   * ways that are not drawn any more.
   */
  driveways: { x: number; z: number; bearing: number; length: number; width: number; replaces?: string[] }[];
}

export const DEFAULT_GROUND_OPTIONS: GroundOptions = {
  campusHalo: 5,
  apron: 3.2,
  minBed: 1.5,
  coping: 0.45,
  // None: the promenade at Tower Hall (w25774633, w1203334340) was red brick here after a 2017 photo, but the
  // city's 2026 aerial photo shows it grey-beige like the concrete beside it. Surface corrections belong in the
  // data (data/overrides/ground.json), not here.
  overrides: {},
  // The thin ring of red brick set flush in the lawn around the podium of the Victory Salute statue (props.json);
  // lawn inside it, as in the photos.
  discs: [{ x: 61.8, z: -28.2, radius: 4.1, band: 0.2, surface: 'pavers' }],
  // Where the garage models open for cars (blender/landmarks/parking_garages/dims.json, "openings" of kind
  // "garage") and the map has a bed, a sidewalk or a curb in front. Belongs in the data once it carries them.
  driveways: [
    // South Garage, way out to San Salvador Street. The mapped driveway (w764633059) meets the wall 7.4 m east of it.
    { x: 258.48, z: 262.04, bearing: 149.2, length: 15, width: 7, replaces: ['w764633059'] },
    // South Garage, way out to 6th Street: onto the mapped drive along the west side
    { x: 170.99, z: 293.75, bearing: 239.2, length: 3.5, width: 7 },
    // South Garage, way in from 7th Street under the police building
    { x: 273.53, z: 207.94, bearing: 59.2, length: 18, width: 7 },
    // North Garage, way in from San Fernando Street and way out to Elizabeth Street
    { x: 228.5, z: -373.76, bearing: 149.3, length: 13, width: 7.4 },
    { x: 170.02, z: -498.37, bearing: 329.3, length: 4, width: 7.4 },
  ],
};

export interface Layer {
  surf: SurfId;
  /** Why this layer exists; shows up in debug plots. */
  label: string;
  paths: Paths64;
}

export interface StepsSpec {
  id: string;
  points: XZ[];
  width: number;
  /** From the step_count tag, when present. */
  count: number | null;
}

export interface Classified {
  /** Highest priority first. Where layers overlap, the earlier one wins. */
  layers: Layer[];
  /** Marked pedestrian crossings clipped to the carriageway, for painted stripes. */
  crossings: { id: string; points: XZ[]; width: number; markings: string }[];
  steps: StepsSpec[];
  domain: Path64;
  /** Tree wells: squares for paving, rings for lawn. Applied after the layers resolve. */
  wellsSquare: Paths64;
  wellsRound: Paths64;
  /** Bearing of the street grid in radians, in [0, PI/2): paving joints follow it. */
  gridAngle: number;
  /** Counts of features dropped by the filters, by reason. */
  dropped: Record<string, number>;
}

const STREET = new Set([
  'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street',
  'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'road', 'busway',
]);
const WALK = new Set(['footway', 'path', 'pedestrian', 'cycleway', 'bridleway', 'track']);
const NOT_GROUND = new Set(['elevator', 'corridor', 'platform', 'proposed', 'construction', 'via_ferrata']);
const BRICK = new Set(['paving_stones', 'sett', 'bricks', 'brick', 'cobblestone', 'unhewn_cobblestone', 'paving_stones:lanes']);
const LOOSE = new Set(['compacted', 'unpaved', 'ground', 'dirt', 'earth', 'gravel', 'fine_gravel', 'sand', 'pebblestone', 'mud']);

export function toPath(ring: XZ[]): Path64 {
  const out: Path64 = [];
  for (const [x, z] of ring) out.push({ x: Math.round(x * SCALE), y: Math.round(-z * SCALE) });
  return out;
}

/** A polygon with holes as one positive region. */
export function polygonToPaths(p: Polygon): Paths64 {
  const paths: Paths64 = [toPath(p.outer)];
  for (const h of p.holes ?? []) paths.push(toPath(h));
  return union(paths, FillRule.EvenOdd);
}

function levelIsGround(level: string | undefined): boolean {
  if (level === undefined) return true;
  return level.split(/[;,]/).some((v) => Number(v.trim()) === 0) && !level.includes(';');
}

/** False for anything that is not an outdoor surface at ground level. */
export function pathOnGround(p: PathFeature): string | null {
  const t = p.tags;
  if (NOT_GROUND.has(p.kind)) return 'kind:' + p.kind;
  if (t['indoor'] !== undefined && t['indoor'] !== 'no') return 'indoor';
  if (t['tunnel'] !== undefined && t['tunnel'] !== 'no' && t['tunnel'] !== 'building_passage') return 'tunnel';
  if (t['bridge'] !== undefined && t['bridge'] !== 'no') return 'bridge';
  if (!levelIsGround(t['level'])) return 'level';
  if (t['layer'] !== undefined && Number(t['layer']) !== 0) return 'layer';
  if (t['location'] === 'underground' || t['location'] === 'roof') return 'location';
  if (p.points.length < 2) return 'degenerate';
  return null;
}

/**
 * Surveyed sidewalks (areas of kind "sidewalk"), in meters. A mapped sidewalk line within `replaces` of one is
 * not drawn. The guessed band along the curb within `reach` of one becomes planting strip where it is at least
 * `minStrip` wide: grass within `lawnNear` of a lawn, yard grass within `yardNear` of a residential block.
 * Anywhere else it stays paved: the 2026 aerials show concrete from the walk to the curb on 4th Street and on
 * the downtown blocks, with the street trees in wells (which the tree wells add by themselves).
 */
const SIDEWALK = { replaces: 4, reach: 3.5, minStrip: 0.8, lawnNear: 6, yardNear: 1.5 };

function walkSurface(p: PathFeature, o: PathOverride | undefined): SurfId {
  if (o?.surface) return SURF[o.surface];
  const s = p.surface ?? p.tags['surface'];
  if (s === 'asphalt') return SURF.asphalt;
  if (s !== undefined && BRICK.has(s)) return SURF.pavers;
  if (s === 'woodchips' || s === 'mulch') return SURF.base;
  if (s !== undefined && LOOSE.has(s)) return SURF.soil;
  if (s === 'concrete:plates' || p.kind === 'pedestrian') return SURF.plates;
  if (p.kind === 'cycleway' && s === undefined) return SURF.asphalt;
  return SURF.concrete;
}

function areaSurface(a: AreaFeature): SurfId | null {
  const t = a.tags;
  if (a.line) return null;
  if (t['indoor'] !== undefined || t['room'] !== undefined) return null;
  if (!levelIsGround(t['level'])) return null;
  if (t['location'] === 'underground' || t['location'] === 'indoor' || t['location'] === 'roof') return null;
  const s = t['surface'];
  switch (a.kind) {
    case 'grass':
    case 'park':
    case 'village_green':
    case 'recreation_ground':
      return SURF.lawn;
    case 'garden':
    case 'flowerbed':
      return SURF.garden;
    case 'parking':
      if (t['parking'] === 'underground' || t['parking'] === 'multi-storey' || t['parking'] === 'rooftop') return null;
      return SURF.parking;
    case 'bicycle_parking':
    case 'scooter_parking':
    case 'bicycle_rental':
    case 'outdoor_seating':
      return SURF.concrete;
    case 'pedestrian':
      return s !== undefined && BRICK.has(s) ? SURF.pavers : SURF.plates;
    case 'pitch':
      return s === 'grass' || t['sport'] === 'soccer' ? SURF.lawn : SURF.court;
    case 'pool':
    case 'fountain':
      return SURF.water;
    case 'playground':
      return SURF.base;
    case 'schoolyard':
      return SURF.asphalt;
    case 'scree':
      return SURF.soil;
    default:
      return null;
  }
}

function buffer(points: XZ[], halfWidth: number, end: EndType): Paths64 {
  const path = toPath(points);
  const closed = path.length > 3 && path[0]!.x === path[path.length - 1]!.x && path[0]!.y === path[path.length - 1]!.y;
  if (closed) path.pop();
  const arcTolerance = Math.max(15, halfWidth * 8);
  return inflatePaths([path], halfWidth * SCALE, JoinType.Round, closed ? EndType.Joined : end, 2, arcTolerance);
}

function square(x: number, z: number, half: number, angle: number): Path64 {
  const c = Math.cos(angle) * half;
  const s = Math.sin(angle) * half;
  // corners (+-1, +-1) rotated by `angle`, in north-up integer space
  const X = x * SCALE;
  const Y = -z * SCALE;
  const pts: [number, number][] = [
    [c - s, s + c],
    [-c - s, -s + c],
    [-c + s, -s - c],
    [c + s, s - c],
  ];
  return pts.map(([dx, dy]) => ({ x: Math.round(X + dx * SCALE), y: Math.round(Y + dy * SCALE) }));
}

function ngon(x: number, z: number, r: number, n: number, phase: number): Path64 {
  const out: Path64 = [];
  for (let i = 0; i < n; i++) {
    const a = phase + (i / n) * Math.PI * 2;
    out.push({ x: Math.round((x + Math.cos(a) * r) * SCALE), y: Math.round((-z + Math.sin(a) * r) * SCALE) });
  }
  return out;
}

/** Dominant street direction modulo 90 degrees, from length-weighted street segments. */
export function streetGridAngle(paths: PathFeature[]): number {
  let sx = 0;
  let sy = 0;
  for (const p of paths) {
    if (!STREET.has(p.kind)) continue;
    for (let i = 1; i < p.points.length; i++) {
      const dx = p.points[i]![0] - p.points[i - 1]![0];
      const dn = -(p.points[i]![1] - p.points[i - 1]![1]);
      const len = Math.hypot(dx, dn);
      if (len < 1) continue;
      const a4 = 4 * Math.atan2(dn, dx);
      sx += Math.cos(a4) * len;
      sy += Math.sin(a4) * len;
    }
  }
  if (sx === 0 && sy === 0) return 0;
  let a = Math.atan2(sy, sx) / 4;
  if (a < 0) a += Math.PI / 2;
  return a;
}

export function classify(input: GroundInput, opts: GroundOptions = DEFAULT_GROUND_OPTIONS): Classified {
  const { bounds } = input;
  const domain: Path64 = toPath([
    [bounds.minX, bounds.maxZ],
    [bounds.maxX, bounds.maxZ],
    [bounds.maxX, bounds.minZ],
    [bounds.minX, bounds.minZ],
  ]);
  const dropped: Record<string, number> = {};
  const drop = (why: string): void => {
    dropped[why] = (dropped[why] ?? 0) + 1;
  };
  const gridAngle = streetGridAngle(input.paths);

  const bySurf = new Map<SurfId, Paths64>();
  const add = (surf: SurfId, paths: Paths64): void => {
    let list = bySurf.get(surf);
    if (!list) bySurf.set(surf, (list = []));
    for (const p of paths) list.push(p);
  };

  const streets: Paths64 = [];
  const haloPavers: Paths64 = [];
  const haloConcrete: Paths64 = [];
  const steps: StepsSpec[] = [];
  const stepsPaths: Paths64 = [];
  const crossingsRaw: { id: string; points: XZ[]; width: number; markings: string }[] = [];
  const sidewalkLines: { surf: SurfId; paths: Paths64 }[] = [];
  /** Sidewalks as surveyed outlines (areas of kind "sidewalk", from the city). */
  const surveyed: Paths64 = [];

  // ---- campus outline and block fills ----
  const campus: Paths64 = [];
  const residential: Paths64 = [];
  for (const a of input.areas) {
    if (a.line) continue;
    if (a.kind === 'campus' || a.tags['amenity'] === 'university') for (const p of polygonToPaths(a.polygon)) campus.push(p);
    else if (a.kind === 'landuse_residential' || a.tags['landuse'] === 'residential') for (const p of polygonToPaths(a.polygon)) residential.push(p);
  }
  const campusU = union(campus, FillRule.NonZero);

  // ---- paths ----
  const outlined = new Set(input.streets?.ways ?? []);
  for (const poly of input.streets?.roads ?? []) {
    const paths = polygonToPaths(poly);
    add(SURF.road, paths);
    for (const q of paths) streets.push(q);
  }
  for (const d of opts.discs) {
    if (!d.band) add(SURF[d.surface], [ngon(d.x, d.z, d.radius, 48, 0)]);
    else {
      const r = d.radius - d.band / 2;
      const line = Array.from({ length: 49 }, (_, i): XZ => [d.x + r * Math.cos((i / 48) * 2 * Math.PI), d.z + r * Math.sin((i / 48) * 2 * Math.PI)]);
      add(SURF[d.surface], buffer(line, d.band / 2, EndType.Butt));
    }
  }
  const replaced = new Set<string>();
  for (const d of opts.driveways) {
    const b = (d.bearing * Math.PI) / 180;
    const ux = Math.sin(b);
    const uz = -Math.cos(b);
    // one meter back under the building, so no sliver of bed is left at the wall
    add(SURF.parking, buffer([[d.x - ux, d.z - uz], [d.x + ux * d.length, d.z + uz * d.length]], d.width / 2, EndType.Butt));
    for (const id of d.replaces ?? []) replaced.add(id);
  }
  for (const p of input.paths) {
    const why = pathOnGround(p);
    if (why) {
      drop('path ' + why);
      continue;
    }
    if (replaced.has(p.id)) {
      drop('path replaced by a driveway');
      continue;
    }
    const o = opts.overrides[p.id];
    const width = o?.width ?? p.width;
    const half = Math.max(0.3, width / 2);
    if (p.kind === 'steps') {
      if ((p as { drawn?: boolean }).drawn === false) {
        // A landmark models these steps itself (paths.json `drawn: false`): no treads here, but the strip
        // stays a walk, because part of it may lie beyond the model's own floors.
        add(walkSurface(p, o), buffer(p.points, half, EndType.Butt));
        continue;
      }
      const n = Number(p.tags['step_count']);
      steps.push({ id: p.id, points: p.points, width, count: Number.isFinite(n) && n > 0 ? Math.round(n) : null });
      for (const q of buffer(p.points, half, EndType.Butt)) stepsPaths.push(q);
      continue;
    }
    if (STREET.has(p.kind)) {
      if (outlined.has(p.id)) continue; // drawn from the measured outline instead
      const poly = buffer(p.points, half, EndType.Round);
      add(SURF.road, poly);
      for (const q of poly) streets.push(q);
      continue;
    }
    if (p.kind === 'service') {
      const s = p.surface ?? p.tags['surface'];
      if (s === 'concrete' || s === 'concrete:plates' || (s !== undefined && BRICK.has(s))) {
        add(s === 'concrete' ? SURF.concrete : s === 'concrete:plates' ? SURF.plates : SURF.pavers, buffer(p.points, half, EndType.Round));
      } else {
        add(SURF.parking, buffer(p.points, half, EndType.Round));
      }
      continue;
    }
    if (!WALK.has(p.kind)) {
      drop('path kind ' + p.kind);
      continue;
    }
    if (p.tags['footway'] === 'crossing' || p.tags['cycleway'] === 'crossing' || p.tags['pedestrian'] === 'crossing') {
      crossingsRaw.push({ id: p.id, points: p.points, width: Math.max(width, 3), markings: p.tags['crossing:markings'] ?? p.tags['crossing'] ?? 'yes' });
      // Off the carriageway a crossing is ordinary sidewalk (the road layer wins on it).
      add(SURF.concrete, buffer(p.points, half, EndType.Round));
      continue;
    }
    const surf = walkSurface(p, o);
    if (p.tags['footway'] === 'sidewalk') {
      // a line someone drew along the street: a surveyed sidewalk beside it replaces it (below)
      sidewalkLines.push({ surf, paths: buffer(p.points, half, EndType.Round) });
      continue;
    }
    add(surf, buffer(p.points, half, EndType.Round));
    // Halo: only real campus walks, not street sidewalks, and only hard paving.
    const hard = surf === SURF.concrete || surf === SURF.plates || surf === SURF.pavers;
    if (hard && opts.campusHalo > half && p.tags['footway'] !== 'sidewalk' && p.tags['footway'] !== 'traffic_island') {
      const halo = buffer(p.points, opts.campusHalo, EndType.Round);
      for (const q of halo) (surf === SURF.pavers ? haloPavers : haloConcrete).push(q);
    }
  }

  // ---- areas ----
  // Fountains that are models with their own pad, water and jets (props.json: tower_lawn_fountain, and
  // paseo_fountain with paseo_paving). No basin is drawn there. Plain paving a hand narrower than the
  // model's pad lies under it, so that neither water nor grass comes through.
  const modelFountains = [
    { x: -13.4, z: 59.4, radius: 6.9 },
    { x: 220.44, z: 73.47, radius: 4.5 },
  ];
  for (const f of modelFountains) add(SURF.concrete, [ngon(f.x, f.z, f.radius, 48, 0)]);
  for (const a of input.areas) {
    if (!a.line && a.kind === 'sidewalk') {
      const paths = polygonToPaths(a.polygon);
      add(SURF.concrete, paths);
      for (const q of paths) surveyed.push(q);
      continue;
    }
    const surf = areaSurface(a);
    if (surf === null) {
      if (!a.line) drop('area ' + a.kind);
      continue;
    }
    if (surf === SURF.water && modelFountains.some((f) => a.polygon.outer.some((q) => Math.hypot(q[0] - f.x, q[1] - f.z) < f.radius))) {
      drop('fountain basin where a model stands');
      continue;
    }
    add(surf, polygonToPaths(a.polygon));
  }

  // ---- sidewalks ----
  const surveyedU = union(surveyed, FillRule.NonZero);
  const beside = surveyedU.length ? inflatePaths(surveyedU, SIDEWALK.replaces * SCALE, JoinType.Round, EndType.Polygon, 2, 100) : [];
  for (const l of sidewalkLines) add(l.surf, beside.length ? difference(l.paths, beside, FillRule.NonZero) : l.paths);

  // ---- buildings ----
  const slab: Paths64 = [];
  for (const f of input.footprints ?? []) for (const p of polygonToPaths(f)) slab.push(p);

  // ---- trees ----
  const wellsSquare: Paths64 = [];
  const wellsRound: Paths64 = [];
  for (const t of input.trees ?? []) {
    const half = Math.min(0.95, Math.max(0.55, 0.45 + t.crownRadius * 0.06));
    wellsSquare.push(square(t.x, t.z, half, gridAngle));
    wellsRound.push(ngon(t.x, t.z, half * 1.15, 12, gridAngle));
  }

  const u = (surf: SurfId): Paths64 => union(bySurf.get(surf) ?? [], FillRule.NonZero);
  const carriage = union([...(bySurf.get(SURF.road) ?? []), ...(bySurf.get(SURF.parking) ?? [])], FillRule.NonZero);
  const curb = inflatePaths(carriage, CURB_WIDTH * SCALE, JoinType.Miter, EndType.Polygon, 2);
  const streetU = union(streets, FillRule.NonZero);
  const apron = inflatePaths(streetU, (CURB_WIDTH + opts.apron) * SCALE, JoinType.Round, EndType.Polygon, 2, 30);

  // Where a sidewalk was surveyed, the band along the curb is no longer a guess: what is left of it beside
  // the sidewalk is the planting strip. Grass next to a lawn, dry grass next to a yard; paved otherwise
  // (it falls through to 'street sidewalks'). Slivers narrower than SIDEWALK.minStrip stay paved.
  let strip: Paths64 = [];
  if (surveyedU.length) {
    const near = inflatePaths(surveyedU, SIDEWALK.reach * SCALE, JoinType.Round, EndType.Polygon, 2, 100);
    const band = difference(intersect(apron, near, FillRule.NonZero), union([...surveyedU, ...curb], FillRule.NonZero), FillRule.NonZero);
    const half = (SIDEWALK.minStrip / 2) * SCALE;
    strip = inflatePaths(inflatePaths(band, -half, JoinType.Miter, EndType.Polygon, 2), half, JoinType.Miter, EndType.Polygon, 2);
  }
  const stripLawn = strip.length ? intersect(strip, inflatePaths(u(SURF.lawn), SIDEWALK.lawnNear * SCALE, JoinType.Round, EndType.Polygon, 2, 200), FillRule.NonZero) : [];
  const stripYard = strip.length && residential.length ? intersect(strip, inflatePaths(union(residential, FillRule.NonZero), SIDEWALK.yardNear * SCALE, JoinType.Round, EndType.Polygon, 2, 200), FillRule.NonZero) : [];

  const water = u(SURF.water);
  const coping = opts.coping > 0 && water.length ? inflatePaths(water, opts.coping * SCALE, JoinType.Round, EndType.Polygon, 2, 15) : [];

  const layers: Layer[] = [
    { surf: SURF.slab, label: 'building footprints', paths: union(slab, FillRule.NonZero) },
    { surf: SURF.steps, label: 'steps', paths: union(stepsPaths, FillRule.NonZero) },
    { surf: SURF.water, label: 'pools and fountains', paths: water },
    { surf: SURF.curb, label: 'pool coping', paths: coping },
    { surf: SURF.road, label: 'streets', paths: u(SURF.road) },
    { surf: SURF.parking, label: 'parking and service lanes', paths: u(SURF.parking) },
    { surf: SURF.curb, label: 'curbs', paths: curb },
    { surf: SURF.pavers, label: 'brick paving', paths: u(SURF.pavers) },
    { surf: SURF.plates, label: 'malls and plazas', paths: u(SURF.plates) },
    { surf: SURF.concrete, label: 'walks', paths: u(SURF.concrete) },
    { surf: SURF.asphalt, label: 'asphalt paths', paths: u(SURF.asphalt) },
    { surf: SURF.court, label: 'courts', paths: u(SURF.court) },
    { surf: SURF.soil, label: 'unpaved paths', paths: u(SURF.soil) },
    { surf: SURF.garden, label: 'gardens', paths: u(SURF.garden) },
    { surf: SURF.lawn, label: 'lawns', paths: u(SURF.lawn) },
    { surf: SURF.pavers, label: 'brick paving around promenades', paths: intersect(union(haloPavers, FillRule.NonZero), campusU, FillRule.NonZero) },
    { surf: SURF.concrete, label: 'paving around campus walks', paths: intersect(union(haloConcrete, FillRule.NonZero), campusU, FillRule.NonZero) },
    { surf: SURF.lawn, label: 'planting strips beside lawns', paths: stripLawn },
    { surf: SURF.yard, label: 'planting strips beside yards', paths: stripYard },
    { surf: SURF.concrete, label: 'street sidewalks', paths: apron },
    { surf: SURF.base, label: 'explicit mulch', paths: u(SURF.base) },
  ];

  // ---- the fills: whatever no feature claimed ----
  const residentialU = union(residential, FillRule.NonZero);
  const fills: Layer[] = [
    { surf: SURF.base, label: 'campus planting beds', paths: campusU },
    { surf: SURF.yard, label: 'residential blocks', paths: residentialU },
    { surf: SURF.urban, label: 'everything else', paths: [domain] },
  ];
  if (opts.minBed > 0) {
    // Opening each fill (shrink, then grow back) keeps only the parts wide enough to be real. What it
    // loses is a strip between two outlines traced a little apart; pave it like the walk beside it.
    const half = (opts.minBed / 2) * SCALE;
    const narrow: Paths64 = [];
    let claimed: Paths64 = [];
    for (const l of layers) for (const p of l.paths) claimed.push(p);
    claimed = union(claimed, FillRule.NonZero);
    for (const f of fills) {
      const region = difference(f.paths, claimed, FillRule.NonZero);
      const core = inflatePaths(region, -half, JoinType.Miter, EndType.Polygon, 2);
      // Grown back 3 cm further than it shrank, so an ordinary edge leaves no hairline behind.
      const wide = core.length ? inflatePaths(core, half + 30, JoinType.Miter, EndType.Polygon, 2) : [];
      for (const p of difference(region, wide, FillRule.NonZero)) {
        // Hairlines and crumbs stay with their fill: as a surface of their own they only make
        // degenerate triangles.
        const a = Math.abs(area(p));
        let perimeter = 0;
        for (let i = 0; i < p.length; i++) {
          const q = p[(i + 1) % p.length]!;
          perimeter += Math.hypot(q.x - p[i]!.x, q.y - p[i]!.y);
        }
        const meanWidth = perimeter > 0 ? (2 * a) / perimeter : 0;
        if (a >= MIN_STRIP_AREA * SCALE * SCALE && meanWidth >= MIN_STRIP_WIDTH * SCALE) narrow.push(p);
        else drop('strip too small to pave');
      }
      claimed = union(claimed, f.paths, FillRule.NonZero);
    }
    // The strips were cut along edges the partition computes again by itself, a rounding step apart.
    // Grown by 2 cm they overlap those neighbours (which win), so no hairline of fill is left between.
    layers.push({ surf: SURF.concrete, label: 'strips too narrow to be beds', paths: narrow.length ? inflatePaths(union(narrow, FillRule.NonZero), 20, JoinType.Miter, EndType.Polygon, 2) : [] });
  }
  for (const f of fills) layers.push(f);

  const crossings = crossingsRaw.filter((c) => c.markings !== 'no');
  return { layers, crossings, steps, domain, wellsSquare, wellsRound, gridAngle, dropped };
}
