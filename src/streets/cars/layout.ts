/**
 * Which parking spaces have a car, and what car. Pure: data in, a list of plain cars out. The same data gives the same
 * cars, and each keeps the id of its parking space, so a car can later be driven away and its space stay empty.
 *
 * Curb spaces follow the measured curb, not the middle the road graph gives them, and stay clear of what the vehicle
 * code keeps clear: crossings, corners, hydrants, driveways, bus stops, red curbs.
 */
import type { ParkingSpot, RoadGraph, WalkGraph, XZ } from '../../../shared/types';
import { type CarState, type CarType, TYPES, dealCar } from '../../cars/catalog';
import { seeded } from '../line';
import { stall } from '../paint';
import { STREET_KINDS } from '../surface';
import { openSky } from './sight';
export { openSky };

/** The simple shapes from before, for the kinds of car that have no new model yet. */
export const SHAPES = ['sedan', 'hatch', 'crossover', 'suv', 'pickup', 'minivan'] as const;
export type CarShape = (typeof SHAPES)[number];
/** Length and width in meters, mirrors not counted (blender/streets/cars_spec.py, blender/cars/spec.py). */
export const SIZE = {
  sedan: [4.86, 1.84], hatch: [4.3, 1.79], crossover: [4.68, 1.88], suv: [5.05, 1.98], pickup: [5.82, 2.03], minivan: [5.2, 1.99],
  ...Object.fromEntries(Object.entries(TYPES).map(([k, t]) => [k, [t.length, t.width]])),
} as Record<CarShape | CarType, [length: number, width: number]>;

export interface ParkedCar {
  id: string;
  /** Id of the parking space it stands on. */
  spot: string;
  shape: CarShape | CarType;
  /** Everything about a car with a new model; the fields here say the same. */
  car?: CarState;
  /** sRGB. */
  color: number;
  /** Has flakes in its paint. */
  metallic: boolean;
  /** Dust and road film, 0 to 1. */
  dirt: number;
  x: number;
  y: number;
  z: number;
  /** The front looks along (sin yaw, cos yaw). */
  yaw: number;
  /** Rise of the ground per meter to the east and to the south. */
  slope: [number, number];
  /** Only in a garage: which one, its deck, whether that is the roof, and how far the open edge is. */
  garage?: { id: string; level: number; roof: boolean; edge: number };
}

/** [level, x, y, z, bearing, slope east, slope south, meters to the edge], see labs/streets/tools/garage_spots.py. */
export type GarageSpots = Record<string, number[][]>;

export interface CarInput {
  roads: RoadGraph;
  walk: WalkGraph;
  /** On the street? */
  inside: (x: number, z: number) => boolean;
  heightAt: (x: number, z: number) => number;
  /** Nothing solid within `r` of the place. */
  free: (x: number, z: number, r: number) => boolean;
  hydrants: XZ[];
  busStops: XZ[];
  meters: XZ[];
  /** The fences that close the world. */
  closed?: XZ[][];
  /** Painted curbs: color and line. */
  curbPaint: [string, XZ[]][];
  garages: GarageSpots;
}

/** What stands in San José's parking lots, by how often. */
const MIX: [CarShape | CarType, number][] = [
  ['compact_sedan', 0.17], ['compact_crossover', 0.22], ['midsize_sedan', 0.11], ['electric_sedan', 0.08], ['electric_crossover', 0.05], ['pickup', 0.08], ['boxy_suv', 0.07], ['minivan', 0.07],
  ['hot_hatch', 0.05], ['sport_sedan', 0.035], ['first_car', 0.045], ['rear_drive_coupe', 0.02], ['muscle_coupe', 0.015], ['tuner_coupe', 0.015], ['mid_engine', 0.005],
];
/** Colors by how often they are seen on California streets: [sRGB, share, metallic]. */
const PAINTS: [number, number, boolean][] = [
  [0xe9eae8, 0.17, false], [0xdedcd4, 0.09, true], [0x0a0b0d, 0.14, false], [0x15171b, 0.08, true], [0x4a4e53, 0.11, true], [0x6b6e71, 0.05, true], [0x33363b, 0.05, true],
  [0xa7abae, 0.11, true], [0x1c3557, 0.04, true], [0x2b5286, 0.03, true], [0x141f33, 0.02, true], [0x86171b, 0.05, true], [0x4c0e14, 0.02, true], [0x2b3d31, 0.012, true], [0x8f8471, 0.012, true], [0x7d3b1b, 0.008, true], [0x6d8da1, 0.01, true],
];

const isNew = (shape: ParkedCar['shape']): shape is CarType => shape in TYPES;

function pick<T extends [unknown, number, ...unknown[]]>(list: T[], k: number): T {
  let r = k * list.reduce((n, o) => n + o[1], 0);
  for (const o of list) if ((r -= o[1]) < 0) return o;
  return list[list.length - 1]!;
}

/** Lines in 12 m squares: how far is the nearest one? */
class Near {
  private cells = new Map<number, number[]>();
  constructor(lines: XZ[][]) {
    for (const l of lines) for (let i = Math.min(1, l.length - 1); i < l.length; i++) this.add(l[Math.max(0, i - 1)]!, l[i]!);
  }
  private static key = (i: number, j: number): number => (i + 4096) * 8192 + j + 4096;
  private add(a: XZ, b: XZ): void {
    const c = (v: number): number => Math.floor(v / 12);
    for (let i = c(Math.min(a[0], b[0])); i <= c(Math.max(a[0], b[0])); i++) {
      for (let j = c(Math.min(a[1], b[1])); j <= c(Math.max(a[1], b[1])); j++) {
        const k = Near.key(i, j);
        (this.cells.get(k) ?? this.cells.set(k, []).get(k)!).push(a[0], a[1], b[0], b[1]);
      }
    }
  }
  /** Distance to the nearest line, or `max` when none is closer. At most 12 m. */
  within(x: number, z: number, max: number): number {
    let best = max;
    const i = Math.floor(x / 12);
    const j = Math.floor(z / 12);
    for (let di = -1; di <= 1; di++) {
      for (let dj = -1; dj <= 1; dj++) {
        const s = this.cells.get(Near.key(i + di, j + dj));
        if (s) for (let k = 0; k < s.length; k += 4) {
          const dx = s[k + 2]! - s[k]!;
          const dz = s[k + 3]! - s[k + 1]!;
          const n = dx * dx + dz * dz;
          const t = n > 0 ? Math.max(0, Math.min(1, ((x - s[k]!) * dx + (z - s[k + 1]!) * dz) / n)) : 0;
          best = Math.min(best, Math.hypot(x - s[k]! - dx * t, z - s[k + 1]! - dz * t));
        }
      }
    }
    return best;
  }
}

/** Which car belongs to a key: the same key always gives the same car. */
export function dealLook(key: string): Pick<ParkedCar, 'shape' | 'color' | 'metallic' | 'dirt' | 'car'> {
  const p = pick(PAINTS, seeded(`${key} color`));
  const d = seeded(`${key} dirt`);
  const dirt = d < 0.12 ? 0.75 + d * 2 : 0.12 + 0.55 * d * d + 0.1 * d;
  const shape = pick(MIX, seeded(`${key} shape`))[0];
  if (!isNew(shape)) return { shape, color: p[0], metallic: p[2], dirt };
  const car = { ...dealCar(`car:${key}`, Math.floor(seeded(`${key} car`) * 2 ** 32), shape), dirt };
  return { shape, color: car.paint, metallic: car.metallic, dirt, car };
}

/** Spaces inside the roadworks by North Garage (public/data/people/street.json, "works"): coned off. */
const CONED = new Set(['r8', 'r9', 'r10', 'r11', 'r12'].map((k) => `w8928130.7785837771${k}`));

/** `why`, when given, counts the reasons for spaces left out. */
export function parkedCars(input: CarInput, why?: Record<string, number>): ParkedCar[] {
  const { roads, walk, inside } = input;
  const cars: ParkedCar[] = [];
  const no = (reason: string): null => {
    if (why) why[reason] = (why[reason] ?? 0) + 1;
    return null;
  };
  const street = roads.lanes.filter((l) => STREET_KINDS.has(l.kind));
  const driven = new Near(street.filter((l) => l.use === 'car').map((l) => l.points));
  const cycled = new Near(roads.lanes.filter((l) => l.use !== 'car').map((l) => l.points));
  const drives = new Near(roads.lanes.filter((l) => l.use === 'car' && !STREET_KINDS.has(l.kind)).map((l) => l.points));
  const crossings = new Near(walk.edges.filter((e) => e.kind === 'crossing').map((e) => e.points));
  const point = (p: XZ[]): Near => new Near(p.map((q) => [q]));
  const corners = point(roads.junctions.filter((j) => j.control !== 'none').map((j): XZ => [j.x, j.z]));
  const [wet, stops, meters] = [point(input.hydrants), point(input.busStops), point(input.meters)];
  const fence = new Near(input.closed ?? []);
  const paint = new Map<string, Near>();
  for (const c of new Set(input.curbPaint.map((p) => p[0]))) paint.set(c, new Near(input.curbPaint.filter((p) => p[0] === c).map((p) => p[1])));

  // cars already standing, by 8 m squares
  const taken = new Map<string, [number, number, number][]>();
  const cell = (x: number, z: number, g: string): string => `${g}${Math.floor(x / 8)},${Math.floor(z / 8)}`;
  const circles = (x: number, z: number, yaw: number, shape: ParkedCar['shape']): [number, number, number][] => {
    const [L, W] = SIZE[shape];
    const s = L / 2 - W / 2;
    return [-s, 0, s].map((d) => [x + Math.sin(yaw) * d, z + Math.cos(yaw) * d, W / 2]);
  };
  const fits = (c: [number, number, number][], g: string): boolean =>
    c.every(([x, z, r]) => {
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const o of taken.get(cell(x + i * 8, z + j * 8, g)) ?? []) if (Math.hypot(o[0] - x, o[1] - z) < o[2] + r + 0.12) return false;
      return true;
    });

  const stand = (key: string, spot: string, x: number, z: number, yaw: number, extra?: Partial<ParkedCar>): void => {
    const l = dealLook(key);
    const c = circles(x, z, yaw, l.shape);
    const g = extra?.garage ? `${extra.garage.id}/${extra.garage.level}/` : '';
    if (!fits(c, g)) return void no('beside another car');
    let [y, slope]: [number, [number, number]] = [extra?.y ?? 0, extra?.slope ?? [0, 0]];
    if (!g) {
      if (!c.every(([cx, cz, r]) => input.free(cx, cz, r - 0.08))) return void no('something solid');
      // the ground under the wheels
      const [L, W] = SIZE[l.shape];
      const [fx, fz] = [Math.sin(yaw), Math.cos(yaw)];
      const h = (f: number, s: number): number => input.heightAt(x + fx * f * L * 0.3 + fz * s * W * 0.42, z + fz * f * L * 0.3 - fx * s * W * 0.42);
      const [fl, fr, bl, br] = [h(1, 1), h(1, -1), h(-1, 1), h(-1, -1)];
      const long = (fl + fr - bl - br) / 2 / (L * 0.6);
      const wide = (fl + bl - fr - br) / 2 / (W * 0.84);
      if (Math.abs(long) > 0.14 || Math.abs(wide) > 0.11 || Math.abs(fl + br - fr - bl) > 0.18) return void no('uneven ground');
      y = (fl + fr + bl + br) / 4;
      slope = [long * fx + wide * fz, long * fz - wide * fx];
    }
    for (const o of c) {
      const k = cell(o[0], o[1], g);
      (taken.get(k) ?? taken.set(k, []).get(k)!).push(o);
    }
    const at = { x, y, z, yaw, slope };
    const car = l.car && { ...l.car, ...at, open: openSky(extra ?? {}) };
    cars.push({ id: `car:${spot}`, spot, ...l, ...at, ...(car ? { car } : {}), ...(extra?.garage ? { garage: extra.garage } : {}) });
  };

  /** Where a car at the curb stands: beside the measured curb, along it. */
  const atCurb = (p: ParkingSpot, shape: ParkedCar['shape']): { x: number; z: number; yaw: number; kerb: XZ } | null => {
    const f = stall(p);
    const [L, W] = SIZE[shape];
    const [rx, rz] = [-f.dz, f.dx];
    /** Signed meters to the right of a point where the street ends, the end nearest to it. */
    const edge = (x: number, z: number): number | null => {
      let best: number | null = null;
      for (const s of [1, -1]) {
        for (let d = 0, was = inside(x, z); d <= 4.6; d += 0.05) {
          const now = inside(x + rx * s * d, z + rz * s * d);
          if (now !== was) {
            if (best === null || d < Math.abs(best)) best = s * d;
            break;
          }
        }
      }
      return best;
    };
    const m = edge(f.x, f.z);
    if (m === null) return no('no curb beside it');
    // the street lies on the other side of the curb
    const road = inside(f.x + rx * (m + 0.15), f.z + rz * (m + 0.15)) ? 1 : -1;
    const [a, b] = [edge(f.x + f.dx * 1.8, f.z + f.dz * 1.8), edge(f.x - f.dx * 1.8, f.z - f.dz * 1.8)];
    if (a === null || b === null || Math.abs(a - b) > 0.6 || Math.abs((a + b) / 2 - m) > 0.35) return no('curb not straight');
    const gap = 0.14 + 0.3 * seeded(`${p.id} gap`);
    const turn = Math.atan2(a - b, 3.6);
    const dx = f.dx * Math.cos(turn) + rx * Math.sin(turn);
    const dz = f.dz * Math.cos(turn) + rz * Math.sin(turn);
    const along = (seeded(`${p.id} along`) - 0.5) * Math.max(0, 6.4 - L) * 0.8;
    const out = (off: number): XZ => [f.x + rx * off + dx * along, f.z + rz * off + dz * along];
    const yaw = Math.atan2(dx, dz) + (seeded(`${p.id} turn`) - 0.5) * 0.03;
    const kerb = out(m);
    for (const off of [m + road * (gap + W / 2), 0]) {
      const [x, z] = out(off);
      if (driven.within(x, z, 9) < W / 2 + 1.15 || cycled.within(x, z, 9) < W / 2 + 0.55) continue;
      if ([[1, 1], [1, -1], [-1, 1], [-1, -1]].some(([u, v]) => !inside(x + dx * u! * (L / 2) + -dz * v! * (W / 2 - 0.02), z + dz * u! * (L / 2) + dx * v! * (W / 2 - 0.02)))) continue;
      return { x, z, yaw, kerb };
    }
    return no('in a lane');
  };

  for (const p of roads.parking) {
    const key = p.id;
    if (CONED.has(key)) { no('roadworks'); continue; }
    const l = dealLook(key);
    const L = SIZE[l.shape][0];
    let place: { x: number; z: number; yaw: number; kerb?: XZ } | null;
    let share = 0.5;
    if (p.kind === 'curb') {
      place = atCurb(p, l.shape);
      if (!place) continue;
      share = meters.within(place.x, place.z, 5) < 5 ? 0.8 : 0.62;
      const k = place.kerb!;
      const red = paint.get('red');
      if (red && red.within(k[0], k[1], 9) < 1.5) { no('red curb'); continue; }
      if (['yellow', 'white'].some((c) => (paint.get(c)?.within(k[0], k[1], 9) ?? 9) < 1.2)) share = 0.15;
      else if ((paint.get('blue')?.within(k[0], k[1], 9) ?? 9) < 1.2) share = 0.35;
    } else {
      const f = stall(p);
      const back = seeded(`${key} back`) < 0.17;
      const [side, fore] = [(seeded(`${key} side`) - 0.5) * 0.26, (seeded(`${key} fore`) - 0.5) * 0.5];
      place = { x: f.x - f.dz * side + f.dx * fore, z: f.z + f.dx * side + f.dz * fore, yaw: Math.atan2(f.dx, f.dz) + (back ? Math.PI : 0) + (seeded(`${key} turn`) - 0.5) * 0.06 };
    }
    const ends = [0.5, 0, -0.5].map((u): XZ => [place.x + Math.sin(place.yaw) * L * u, place.z + Math.cos(place.yaw) * L * u]);
    const min = (n: Near, max = 12): number => Math.min(...ends.map((e) => n.within(e[0], e[1], max)));
    if (min(fence) < 6.5) { no('closed street'); continue; }
    if (min(crossings) < (p.kind === 'curb' ? 3.6 : 2.3)) { no('crossing'); continue; }
    if (p.kind === 'curb') {
      if (min(corners) < 10.5) { no('corner'); continue; }
      if (min(wet) < 4) { no('hydrant'); continue; }
      if (min(stops) < 8) { no('bus stop'); continue; }
      if (min(drives) < 2.6) { no('driveway'); continue; }
    }
    if (seeded(`${key} there`) >= share) { no('empty'); continue; }
    stand(key, key, place.x, place.z, place.yaw);
  }

  for (const [id, spots] of Object.entries(input.garages).sort(([a], [b]) => (a < b ? -1 : 1))) {
    const top = Math.max(...spots.map((s) => s[0]!));
    spots.forEach((s, n) => {
      const [level, sx, sy, sz, bearing, ex, ez, edge] = s as [number, number, number, number, number, number, number, number];
      const key = `${id}.${level}.${n}`;
      // people take the first space they find: full below, nearly empty on the roof
      if (seeded(`${key} there`) >= 0.8 - 0.64 * (level / top) ** 1.3) return void no('empty (garage)');
      const a = (bearing * Math.PI) / 180;
      const [dx, dz] = [Math.sin(a), -Math.cos(a)];
      // Bays that end at the outer wall: a long car stands farther back, or its nose would stick out over the street.
      const room = edge - SIZE[dealLook(key).shape][0] / 2 - 0.42;
      const back = edge > 1.9 && room < 0 ? room : 0;
      const [side, fore] = [(seeded(`${key} side`) - 0.5) * 0.24, back ? back - 0.15 * seeded(`${key} fore`) : (seeded(`${key} fore`) - 0.5) * 0.3];
      const [ox, oz] = [-dz * side + dx * fore, dx * side + dz * fore];
      const yaw = Math.atan2(dx, dz) + (seeded(`${key} back`) < 0.17 ? Math.PI : 0) + (seeded(`${key} turn`) - 0.5) * 0.05;
      stand(key, key, sx + ox, sz + oz, yaw, { y: sy + ex * ox + ez * oz, slope: [ex, ez], garage: { id, level, roof: level === top, edge } });
    });
  }
  return cars;
}

/** Outline that stops a walker, corners cut. */
export function carOutline(c: ParkedCar): XZ[] {
  const [L, W] = SIZE[c.shape];
  const [a, b] = [L / 2 - 0.03, W / 2 - 0.02];
  const [s, k] = [Math.sin(c.yaw), Math.cos(c.yaw)];
  return ([[a, b - 0.35], [a - 0.35, b], [-a + 0.3, b], [-a, b - 0.3], [-a, -b + 0.3], [-a + 0.3, -b], [a - 0.35, -b], [a, -b + 0.35]] as const).map(([f, r]): XZ => [c.x + s * f + k * r, c.z + k * f - s * r]);
}

/** Bottom and top of what stops a walker. */
export const carHeight = (c: ParkedCar): { lo: number; hi: number } => ({ lo: c.y - 0.4, hi: c.y + (isNew(c.shape) ? TYPES[c.shape].height : 1.45) });


