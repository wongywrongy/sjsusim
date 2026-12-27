/**
 * What cars there are and how one is dealt: plain data with a stable id, no three.js, survives JSON.
 * The same seed always gives the same car.
 */

import { type CarType, TYPES } from './types';

export { type CarType, TYPES };

/** The after-market wheel that fits every type; each type has two designs of its own (TYPES[type].rims). */
export const AFTERMARKET = 'fan';
export const FINISHES = ['silver', 'black', 'bronze', 'white'] as const;
/** How low the body sits, how far the wheels lean in (degrees) and move in (meters). Checked by blender/cars/levels.py: no tire touches a fender. */
export const STANCES = {
  stock: { drop: 0, camber: 0, inset: 0 },
  low: { drop: 0.025, camber: 1.5, inset: 0 },
  lower: { drop: 0.04, camber: 3, inset: 0.004 },
  slammed: { drop: 0.055, camber: 6, inset: 0.004 },
} as const;
/** Panels that can come from another car, and the number the model gives them. */
export const PANELS = { hood: 1, door: 2, bumper_front: 3, bumper_rear: 4, trunk: 5, fender: 6 } as const;

export interface CarMods {
  /** One of the type's own designs, or AFTERMARKET. */
  rim: string;
  finish: (typeof FINISHES)[number];
  redBrakes: boolean;
  stance: keyof typeof STANCES;
  lip: 'stock' | 'blade';
  exhaust: 'stock' | 'quad';
  wing: boolean;
  tape: boolean;
  stickers: boolean;
  /** One wheel with another rim: a lost hubcap. 0 front left, 1 front right, 2 rear left, 3 rear right. */
  odd?: { at: 0 | 1 | 2 | 3; rim: string };
}

export interface CarState {
  id: string;
  type: CarType;
  /** Middle of the car on the ground, meters. `yaw`: 0 looks along +z. */
  x: number; y: number; z: number; yaw: number;
  /** Rise of the ground per meter along x and z. */
  slope: [number, number];
  /** sRGB, 0xrrggbb. */
  paint: number;
  metallic: boolean;
  /** Another color on one panel, or a wrap over the whole car: satin film, or a wide stripe over the middle. */
  second: { color: number; on: keyof typeof PANELS | 'satin' | 'stripe' } | null;
  dirt: number;
  /** 0: light glass as sold, 1: nearly black film. */
  tint: number;
  dent: number;
  /** 0..1: clear coat burnt off by the sun on what looks up, dull paint, a little rust near the ground. */
  faded?: number;
  plate: 0 | 1 | 2 | 3;
  /** `left`, `right`: a blinker that is lit right now; whoever keeps the car switches it on and off. */
  lights: { head: boolean; tail: boolean; brake: boolean; left?: boolean; right?: boolean; reverse?: boolean };
  /** For a car that drives, radians: how far its wheels have rolled forward, and how far the front ones point to the left. Drawn within about 40 m. */
  roll?: number;
  steer?: number;
  /** 0 shut .. 1 open: the driver's door. Seen on the near model only: within 12 m, one car at a time. */
  door?: number;
  /** Share of the open sky the car stands under. */
  open: number;
  mods: CarMods;
}

const PLAIN: CarMods = { rim: '', finish: 'silver', redBrakes: false, stance: 'stock', lip: 'stock', exhaust: 'stock', wing: false, tape: false, stickers: false };
export const stock = (type: CarType): CarMods => ({ ...PLAIN, rim: TYPES[type].rims[0] });

/** Paint as it is spread over a North American parking lot: mostly white, black, gray and silver. */
const PAINTS: [share: number, color: number, metallic: boolean][] = [
  [17, 0xe9eae7, false], [8, 0xdedcd3, true], [14, 0x0b0c0e, false], [8, 0x15171b, true], [9, 0x55585c, true], [8, 0x34373b, true], [4, 0x7c8184, false],
  [9, 0xa9adb0, true], [5, 0x1d3a66, true], [3, 0x24507f, true], [2, 0x5f7f98, false], [4, 0x8a1019, true], [3, 0xa5121a, false], [2, 0x37422f, true], [1, 0x6f6a55, false], [1, 0xb9a58a, true], [1, 0xc8501a, true], [1, 0xd9a400, false],
];

export function random(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), a | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function pick<T>(r: () => number, list: readonly (readonly [number, T])[]): T {
  let k = r() * list.reduce((n, [w]) => n + w, 0);
  for (const [w, v] of list) if ((k -= w) < 0) return v;
  return list[list.length - 1]![1];
}

/** The same color after twenty summers: a third of the way to a light gray. */
const faded = (c: number): number => [16, 8, 0].reduce((n, s) => n | (Math.round(((c >> s) & 255) * 0.7 + 150 * 0.3) << s), 0);

/** Types people modify, by how often: a crossover is driven as it came. */
const TUNED: Partial<Record<CarType, number>> = { rear_drive_coupe: 0.5, compact_sedan: 0.22, hot_hatch: 0.3, sport_sedan: 0.25, muscle_coupe: 0.35, tuner_coupe: 0.6 };

/** `tuned` 0..1: how far its owner went. Left out, about one car in twelve is modified, more often the types people do that to. */
export function dealCar(id: string, seed: number, type: CarType = 'rear_drive_coupe', tuned?: number): CarState {
  const r = random(seed);
  const [, paint, metallic] = pick(r, PAINTS.map((p) => [p[0], p] as const));
  const has = (part: string) => (TYPES[type].kit as readonly string[]).includes(part);
  const mine = has('lip_blade') || has('spoiler_wing');
  const t = !mine ? 0 : tuned ?? (r() < (TUNED[type] ?? 0.1) ? 0.35 + 0.65 * r() : 0);
  const does = (p: number, part?: string) => r() < p * t && (!part || has(part));
  const [a, b] = TYPES[type].rims;
  const mods: CarMods = {
    rim: pick(r, [[t ? 1 : 3, a], [t ? 1 : 2, b], [t * 6, AFTERMARKET]]),
    finish: pick(r, [[t ? 2 : 8, 'silver'], [t ? 3 : 1.5, 'black'], [t * 3, 'bronze'], [t * 1.5, 'white']]),
    stance: !t ? 'stock' : pick(r, [[1.2 - t, 'low'], [t, 'lower'], [t > 0.7 ? 0.6 : 0, 'slammed']]),
    lip: does(0.8, 'lip_blade') ? 'blade' : 'stock',
    exhaust: does(0.8, 'exhaust_quad') ? 'quad' : 'stock',
    wing: does(0.6, 'spoiler_wing'),
    tape: r() < 0.05 && has('tape'),
    stickers: r() < 0.1 + 0.4 * t && has('stickers'),
    redBrakes: does(0.6),
  };
  const old = type === 'first_car';                                       // years in the sun: dull paint, dents, a panel from another car
  const worn = old ? 0.7 + 0.25 * r() : r();
  // only the coupe's fender ends at a joint; on the others fender, sill and roof are one piece, on the boxy SUV the hood too
  const others = PAINTS.filter((p) => p[1] !== paint);
  const second = does(0.35) ? { color: pick(r, [[2, 0x15171b], [1, 0x3d4a44], [1, 0x6a5a86], [1, 0xe9eae7]]), on: pick(r, [[2, 'satin'], [1, 'stripe']] as const) }
    : worn > (old ? 0.87 : 0.95) ? { color: others[Math.floor(r() * others.length)]![1], on: pick(r, [[type === 'rear_drive_coupe' ? 3 : 0, 'fender'], [2, 'door'], [type === 'boxy_suv' ? 0 : 2, 'hood'], [2, 'bumper_front'], [1, 'trunk']] as const) } : null;
  const car: CarState = {
    id, type, x: 0, y: 0, z: 0, yaw: 0, slope: [0, 0], paint: old ? faded(paint) : paint, metallic: metallic && !old, second,
    dirt: 0.08 + 0.12 * worn + 0.5 * worn ** 4, tint: pick(r, [[5, 0.1], [3, 0.45], [1 + 3 * t, 0.85]]), dent: r() < (old ? 0.6 : 0.12) ? 0.4 + 0.6 * r() : 0, plate: Math.floor(r() * 4) as CarState['plate'],
    lights: { head: false, tail: false, brake: false }, open: 1, mods,
  };
  if (old) {
    car.faded = 0.45 + 0.55 * r();
    if (r() < 0.45 && mods.rim === a) mods.odd = { at: r() < 0.5 ? 1 : 2, rim: b };
  }
  return car;
}
