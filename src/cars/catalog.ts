/**
 * What cars there are and how one is dealt: plain data with a stable id, no three.js, survives JSON.
 * The same seed always gives the same car.
 */

import { type CarType, TYPES } from './types';

export { type CarType, TYPES };

/** The after-market wheels that fit every type; each type has two designs of its own (TYPES[type].rims). */
export const AFTERMARKET: readonly string[] = ['fan', 'six'];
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
  /** One of the type's own designs, or one of AFTERMARKET. */
  rim: string;
  finish: (typeof FINISHES)[number];
  redBrakes: boolean;
  stance: keyof typeof STANCES;
  lip: 'stock' | 'blade';
  exhaust: 'stock' | 'quad';
  /** `true`: a blade on two legs. 'duck': a lip that turns up at the end of the lid. */
  wing: boolean | 'duck';
  tape: boolean;
  /** 'one': exactly one, on the rear glass. */
  stickers: boolean | 'one';
  /** Which words the stickers carry; 0 if left out. */
  words?: 0 | 1 | 2 | 3;
  /** One wheel with another rim: a lost hubcap. 0 front left, 1 front right, 2 rear left, 3 rear right. */
  odd?: { at: 0 | 1 | 2 | 3; rim: string };
}

/** How somebody treats their car. The looks are dealt here; when they drive and what they say is up to the people (src/garage, src/people/life). */
export const HABITS = ['loud_early', 'never_runs', 'one_sticker', 'washed_daily', 'not_tuned_yet'] as const;
export type CarHabit = (typeof HABITS)[number];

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
  /** 0 exactly: washed and waxed, the paint mirrors more. */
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
  /** 0 shut .. 1 open: the hood, or the cover over an engine in the middle. For types with TYPES[type].hood, any number of cars at once, seen to about 40 m. */
  hood?: number;
  /** A flat tire: 1 front left, 2 front right, 3 rear left, 4 rear right. Such a car stands. */
  flat?: 1 | 2 | 3 | 4;
  habit?: CarHabit;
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

/**
 * `tuned` 0..1: how far its owner went. Left out, about one car in twelve is modified, more often the types people do that to.
 * `habit` shapes the looks on top; without one nothing changes.
 */
export function dealCar(id: string, seed: number, type: CarType = 'rear_drive_coupe', tuned?: number, habit?: CarHabit): CarState {
  const r = random(seed);
  // a second row of numbers for what was added later, so the first one still deals the same cars
  const late = random(Math.imul(seed ^ 0x2f6e2b1, 0x9e3779b1) >>> 0), later = Array.from({ length: 8 }, () => late());
  const [, paint, metallic] = pick(r, PAINTS.map((p) => [p[0], p] as const));
  const has = (part: string) => (TYPES[type].kit as readonly string[]).includes(part);
  const mid = type === 'mid_engine', mine = !mid && (has('lip_blade') || has('spoiler_wing'));
  const t = mid && has('lip_blade') ? tuned ?? (later[0]! < 0.15 ? 0.35 + 0.65 * later[1]! : 0) : !mine ? 0 : tuned ?? (r() < (TUNED[type] ?? 0.1) ? 0.35 + 0.65 * r() : 0);
  const does = (p: number, part?: string) => r() < p * t && (!part || has(part));
  const [a, b] = TYPES[type].rims;
  const mods: CarMods = {
    rim: pick(r, [[t ? 1 : 3, a], [t ? 1 : 2, b], [t * 6, AFTERMARKET[0]!]]),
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
  if (mods.rim === AFTERMARKET[0] && later[2]! < 0.5) mods.rim = AFTERMARKET[1]!;
  if (mods.wing && has('spoiler_duck') && later[3]! < 0.4) mods.wing = 'duck';
  if (mods.stickers && later[4]! > 0.25) mods.words = Math.floor(later[4]! * 4) as CarMods['words'];
  if (old) {
    car.faded = 0.45 + 0.55 * r();
    if (r() < 0.45 && mods.rim === a) mods.odd = { at: r() < 0.5 ? 1 : 2, rim: b };
  }
  if (habit) lived(car, habit, later[5]!, later[6]! < 0.8 ? later[7]! : null, has);
  return car;
}

/** Paint that goes with a habit, so they are told apart from across the lot: loud, ordinary and light, deep and polished. */
const LIKED: Partial<Record<CarHabit, readonly (readonly [color: number, metallic: boolean])[]>> = {
  loud_early: [[0xc8501a, true], [0xd9a400, false], [0xa5121a, false], [0x1f63b5, true]],
  one_sticker: [[0xb9a58a, true], [0xa9adb0, true], [0x8fa9ba, false], [0xe9eae7, false]],
  washed_daily: [[0x8a1019, true], [0x123f86, true], [0x0f5a3c, true], [0xf1f1ee, true]],
};

/** What a habit does to a car's looks. `color` 0..1: which of the paints above, null: it keeps its own. */
function lived(car: CarState, habit: CarHabit, k: number, color: number | null, has: (part: string) => boolean): void {
  const { mods } = car, [own] = TYPES[car.type].rims;
  car.habit = habit;
  const liked = LIKED[habit];
  if (liked && color !== null) [car.paint, car.metallic] = liked[Math.floor(color * liked.length)]!;
  const as_sold = (): void => {
    Object.assign(mods, stock(car.type));
    delete mods.odd, delete mods.words;
    car.second = null;
  };
  if (habit === 'loud_early') {
    if (has('exhaust_quad')) mods.exhaust = 'quad';
    if (mods.stance === 'stock') mods.stance = 'low';
    car.dirt = Math.max(car.dirt, 0.3);
  } else if (habit === 'never_runs') {
    // a hood from the junkyard, one wheel that isn't its own, a flat tire, a year of dust
    as_sold();
    car.paint = car.faded ? car.paint : faded(car.paint);
    car.metallic = false;
    car.faded = 0.75;
    car.dirt = 0.85;
    car.second = { color: k < 0.5 ? 0x15171b : 0x7c8184, on: k < 0.7 ? 'hood' : 'door' };
    mods.odd = { at: 1, rim: TYPES[car.type].rims[1] };
    car.flat = k < 0.5 ? 1 : 3;
  } else if (habit === 'one_sticker') {
    as_sold();
    mods.stickers = has('sticker_one') ? 'one' : false;
    mods.words = Math.floor(k * 4) as CarMods['words'];
  } else if (habit === 'washed_daily') {
    if (mods.rim !== own && !AFTERMARKET.includes(mods.rim)) mods.rim = own;
    delete mods.odd;
    mods.tape = false;
    car.dirt = car.dent = 0;
    delete car.faded;
    if (car.second && car.second.on !== 'satin' && car.second.on !== 'stripe') car.second = null;
  } else {
    // everything at once
    Object.assign(mods, { rim: AFTERMARKET[k < 0.5 ? 0 : 1]!, finish: k < 0.3 ? 'white' : 'bronze', stance: 'slammed', lip: has('lip_blade') ? 'blade' : 'stock', exhaust: has('exhaust_quad') ? 'quad' : 'stock',
      wing: has('spoiler_wing'), stickers: has('stickers'), redBrakes: true, words: 0 } satisfies Partial<CarMods>);
    car.dirt = Math.min(car.dirt, 0.15);
  }
}
