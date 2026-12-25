/**
 * What the schedule's codes mean and where the doors are. Pure data plus a resolver, no three.js.
 *
 * CODES AND NAMES: https://www.sjsu.edu/map/buildingaccess.php ("Last Updated Jun 6, 2025"), checked against the campus map
 * https://www.sjsu.edu/enrollmentmanagement/docs/fall2025/Campus-Map-2025.pdf. Where the two differ (the map prints FOB and
 * SPX) this uses the codes the class schedule prints (FO, SPXC), because that is what a student holds in their hand.
 *
 * DOORS come from the Nav track: public/data/nav/doors.json, most of them read from maps and photos. Each is snapped to the
 * nearest outer wall, because some real doors stand back in a porch that the gray boxes don't have.
 */
import type { DoorLink, Manifest, XZ } from '../../shared/types';
import type { CollisionWorld } from '../../src/player/collision';

export interface CodeSpec {
  code: string;
  /** What the wall says. Real signs give the name and never the code, so reading one means decoding the other. */
  name: string;
  /** Manifest id. */
  id: string;
  /** False for buildings that are only landmarks: a sign and a place on the map, but no doors to go in by. */
  classes: boolean;
}

export const BUILDINGS: CodeSpec[] = [
  // ---------- buildings with classes in the public Fall 2026 schedule ----------
  { code: 'ART', name: 'Art Building', id: 'w25774609', classes: true },
  { code: 'BBC', name: 'Boccardo Business Complex', id: 'w25774691', classes: true },
  { code: 'CCB', name: 'Central Classroom Building', id: 'w25774674', classes: true },
  { code: 'CL', name: 'Clark Hall', id: 'w411542659', classes: true },
  { code: 'DBH', name: 'Dwight Bentel Hall', id: 'w25774647', classes: true },
  { code: 'DH', name: 'Duncan Hall', id: 'w25774763', classes: true },
  { code: 'DMH', name: 'Dudley Moorhead Hall', id: 'w25774770', classes: true },
  { code: 'ENG', name: 'Engineering Building', id: 'r22601', classes: true },
  { code: 'FO', name: 'Faculty Office Building', id: 'w25774806', classes: true },
  { code: 'HB', name: 'Health Building', id: 'w25774724', classes: true },
  { code: 'HGH', name: 'Hugh Gillis Hall', id: 'w25774784', classes: true },
  { code: 'IS', name: 'Industrial Studies', id: 'w25774737', classes: true },
  { code: 'ISB', name: 'Interdisciplinary Science Building', id: 'w1078071070', classes: true },
  { code: 'MD', name: 'Morris Dailey Auditorium', id: 'w25774628', classes: true },
  { code: 'MH', name: 'MacQuarrie Hall', id: 'w25774678', classes: true },
  { code: 'MUS', name: 'Music Building', id: 'w25774728', classes: true },
  { code: 'SCI', name: 'Science Building', id: 'w467837309', classes: true },
  { code: 'SH', name: 'Sweeney Hall', id: 'r22496', classes: true },
  { code: 'SPXC', name: 'Spartan Complex', id: 'r7974256', classes: true },
  { code: 'WSQ', name: 'Washington Square Hall', id: 'w25774768', classes: true },
  { code: 'YUH', name: 'Yoshihiro Uchida Hall', id: 'w649334874', classes: true },

  // ---------- landmarks: a name on the wall, a code on the map, no classes ----------
  { code: 'ADM', name: 'Administration', id: 'w25774774', classes: false },
  { code: 'ASH', name: 'Associated Students House', id: 'w372288906', classes: false },
  { code: 'BT', name: 'Business Tower', id: 'w25774833', classes: false },
  { code: 'CC', name: 'Computer Center', id: 'w25775903', classes: false },
  { code: 'CV2', name: 'Campus Village 2', id: 'w594034896', classes: false },
  { code: 'CVA', name: 'Campus Village A', id: 'w25774741', classes: false },
  { code: 'CVB', name: 'Campus Village B', id: 'w25774742', classes: false },
  { code: 'CVC', name: 'Campus Village C', id: 'w25774740', classes: false },
  { code: 'DC', name: 'Dining Commons', id: 'w25774754', classes: false },
  { code: 'EC', name: 'Event Center', id: 'w25774723', classes: false },
  { code: 'JWH', name: 'Joe West Hall', id: 'w25774755', classes: false },
  { code: 'KING', name: 'Dr. Martin Luther King, Jr. Library', id: 'w25774796', classes: false },
  { code: 'SM', name: 'Spartan Memorial', id: 'w25780815', classes: false },
  { code: 'SRAC', name: 'Spartan Recreation & Aquatic Center', id: 'w1078136775', classes: false },
  { code: 'SU', name: 'Diaz Compean Student Union', id: 'w25774831', classes: false },
  { code: 'SWC', name: 'Student Wellness Center', id: 'w411545037', classes: false },
  { code: 'WH', name: 'Washburn Hall', id: 'r10631685', classes: false },
];

/**
 * The bearing the campus grid is turned by: East San Fernando Street runs 30.8 degrees off east. The printed map and the
 * view from above both put San Fernando Street along the top, the way the campus prints its own maps.
 */
export const GRID_TURN = 30.84 * (Math.PI / 180);

/**
 * Where a day can begin: places people really arrive from. The first class is always one whose sign can be read from
 * here, so the first leg needs no map and no explanation.
 */
export const ARRIVALS: { name: string; at: XZ }[] = [
  { name: 'lawn between the library and Tower Hall', at: [-50, 10] },
  { name: 'Tower Lawn', at: [-38, 40] },
  { name: 'San Carlos paseo, west end', at: [52, 196] },
  { name: 'Seventh Street paseo', at: [112, -2] },
  { name: 'between MacQuarrie Hall and Duncan Hall', at: [124, 226] },
  { name: 'Seventh Street paseo, north end', at: [142, -74] },
  { name: 'Fourth and San Salvador', at: [-128, 160] },
  { name: 'San Fernando Street, middle', at: [-14, -218] },
  { name: 'Fourth and San Fernando', at: [-170, -146] },
  { name: 'Ninth Street gate', at: [262, -290] },
  { name: 'by the North Garage', at: [328, -186] },
  { name: 'Clark Hall plaza', at: [88, -80] },
  { name: 'by Campus Village', at: [412, -42] },
];

/**
 * Coffee. "osm" and "map" are real places to buy one (OpenStreetMap cafe nodes, eateries on the 2025 campus map);
 * "invented" is a cart I put where the west side has none.
 */
export const STANDS: { at: XZ; from: 'osm' | 'map' | 'invented' }[] = [
  { at: [124, 158], from: 'osm' }, // MacQuarrie Hall
  { at: [212, -107], from: 'map' }, // Student Union
  { at: [-146, 172], from: 'osm' }, // Fourth and San Salvador
  { at: [-86, 8], from: 'invented' }, // between the library and Tower Hall
  { at: [346, 16], from: 'invented' }, // San Carlos paseo behind the Event Center
];

export interface Door {
  /** Index into Campus.doors. */
  index: number;
  /** The Nav track's id, the same one an interior uses on its side. */
  id: string;
  code: string;
  /** The threshold: on the wall. */
  x: number;
  z: number;
  /** Unit normal pointing out of the building. */
  nx: number;
  nz: number;
  /** Where a player stands in front of it. */
  outX: number;
  outZ: number;
}

export interface Building {
  code: string;
  name: string;
  id: string;
  doors: Door[];
  /** For labels: the footprint centroid, and the height of the walls. */
  x: number;
  z: number;
  baseY: number;
  height: number;
  /** Straight outer walls, longest first, for signs. */
  walls: { ax: number; az: number; bx: number; bz: number; nx: number; nz: number; length: number }[];
}

export interface Campus {
  buildings: Building[];
  byCode: Map<string, Building>;
  doors: Door[];
  /** Doors or buildings that could not be placed on this manifest, with the reason. */
  problems: string[];
}

/** Outer rings run counter-clockwise seen from above, but measure instead of trusting that. */
function signedArea(ring: XZ[]): number {
  let a = 0;
  for (let i = 0; i < ring.length; i++) {
    const p = ring[i]!;
    const q = ring[(i + 1) % ring.length]!;
    a += p[0] * q[1] - q[0] * p[1];
  }
  return a / 2;
}

/** Snap every door to its wall on the current manifest. Doors that end up inside something are dropped and reported. */
export function resolveCampus(manifest: Manifest, collision: CollisionWorld, links: DoorLink[]): Campus {
  const out: Campus = { buildings: [], byCode: new Map(), doors: [], problems: [] };
  const entries = new Map(manifest.buildings.map((b) => [b.id, b]));
  for (const spec of BUILDINGS) {
    const e = entries.get(spec.id);
    if (!e) {
      out.problems.push(`${spec.code}: ${spec.id} is not in the manifest`);
      continue;
    }
    const walls: Building['walls'] = [];
    // The walls people bump into: a modeled building brings its own outline, the others stand on their footprint.
    const rings = e.collision.type === 'polygons' ? e.collision.polygons : e.footprint.map((poly) => poly.outer);
    for (const ring of rings) {
      const s = Math.sign(signedArea(ring)) || 1;
      for (let i = 0; i < ring.length; i++) {
        const [ax, az] = ring[i]!;
        const [bx, bz] = ring[(i + 1) % ring.length]!;
        const length = Math.hypot(bx - ax, bz - az);
        if (length < 1e-3) continue;
        // With x east and z south a positive area means the inside is on the right-hand side of a -> b in (x, z).
        walls.push({ ax, az, bx, bz, nx: (s * (bz - az)) / length, nz: (-s * (bx - ax)) / length, length });
      }
    }
    const b: Building = { code: spec.code, name: spec.name, id: spec.id, doors: [], x: e.anchor[0], z: e.anchor[2], baseY: e.baseY, height: e.height, walls: [...walls].sort((p, q) => q.length - p.length) };
    const mine = spec.classes ? links.filter((l) => l.building === spec.id).sort((p, q) => p.id.localeCompare(q.id, 'en', { numeric: true })) : [];
    for (const link of mine) {
      const spot = snap(walls, link.x, link.z);
      // Doors side by side are one door here: every door is drawn as a double one.
      if (!spot || b.doors.some((d) => Math.hypot(d.x - spot.x, d.z - spot.z) < 3)) continue;
      const outX = spot.x + spot.nx * 0.9;
      const outZ = spot.z + spot.nz * 0.9;
      if (!collision.isFree(outX, outZ, 0.4)) {
        out.problems.push(`${spec.code}: door ${link.id} opens into something`);
        continue;
      }
      const door: Door = { index: out.doors.length, id: link.id, code: spec.code, ...spot, outX, outZ };
      b.doors.push(door);
      out.doors.push(door);
    }
    if (spec.classes && !b.doors.length) out.problems.push(`${spec.code}: no usable door`);
    out.buildings.push(b);
    out.byCode.set(b.code, b);
  }
  return out;
}

export interface Sign {
  code: string;
  /** Centre of the sign, just off the wall. `y` is above the building's base. */
  x: number;
  y: number;
  z: number;
  nx: number;
  nz: number;
  /** Room for it along the wall. */
  width: number;
}

/** One name per side of the building, on the longest wall that faces that way and has open ground in front. */
export function signsOf(b: Building, collision: CollisionWorld): Sign[] {
  const sides: (Sign | null)[] = [null, null, null, null];
  for (const w of b.walls) {
    if (w.length < 8) break; // longest first
    const turn = (Math.atan2(w.nz, w.nx) + GRID_TURN) / (Math.PI / 2);
    const side = ((Math.round(turn) % 4) + 4) % 4;
    if (sides[side] || Math.abs(turn - Math.round(turn)) > 0.36) continue;
    const x = (w.ax + w.bx) / 2;
    const z = (w.az + w.bz) / 2;
    if (![3, 7, 11].every((d) => collision.solidAt(x + w.nx * d, z + w.nz * d) === null)) continue;
    const y = Math.max(3.4, Math.min(7.5, b.height - 1.4));
    sides[side] = { code: b.code, x: x + w.nx * 0.12, y, z: z + w.nz * 0.12, nx: w.nx, nz: w.nz, width: w.length - 1 };
  }
  return sides.filter((s) => s !== null);
}

/** Can somebody standing at (x, z) read this sign? Not too far, not from the side, nothing in between. */
export function canRead(collision: CollisionWorld, x: number, z: number, s: Sign, maxDist = 125): boolean {
  const dx = x - s.x;
  const dz = z - s.z;
  const d = Math.hypot(dx, dz);
  if (d > maxDist || d < 1 || (dx * s.nx + dz * s.nz) / d < 0.42) return false;
  for (let t = 0.8; t < d; t += 0.8) if (collision.solidAt(s.x + (dx * t) / d, s.z + (dz * t) / d) !== null) return false;
  return true;
}

/** The nearest wall long enough for a double door, and the point on it at least 1.3 m from its ends. */
function snap(walls: Building['walls'], px: number, pz: number): { x: number; z: number; nx: number; nz: number } | null {
  let best: { x: number; z: number; nx: number; nz: number } | null = null;
  let bestD = Infinity;
  for (const w of walls) {
    if (w.length < 2.6) continue;
    const ux = (w.bx - w.ax) / w.length;
    const uz = (w.bz - w.az) / w.length;
    const t = Math.max(1.3, Math.min(w.length - 1.3, (px - w.ax) * ux + (pz - w.az) * uz));
    const x = w.ax + ux * t;
    const z = w.az + uz * t;
    const d = Math.hypot(px - x, pz - z);
    if (d < bestD) {
      bestD = d;
      best = { x, z, nx: w.nx, nz: w.nz };
    }
  }
  return best;
}
