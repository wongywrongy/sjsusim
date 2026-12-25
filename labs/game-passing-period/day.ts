/**
 * The day's schedule and the numbers of the game. Pure: the same date gives the same day in every browser.
 *
 * Classes are real ones: course, building and room come from the public Fall 2026 schedule (sections.json), and all five
 * meet on the same weekday pattern. Distances come from legs.json, measured between the doors on the collision world.
 */
import legs from './legs.json';
import sections from './sections.json';
import type { XZ } from '../../shared/types';

export const RULES = {
  /** Real seconds per campus minute. The 15 minutes between classes last 75 seconds. */
  minute: 5,
  passing: 15,
  classLength: 75,
  /** Minutes after the bell when the class counts as missed. */
  giveUp: 10,
  /** Seconds per flight of stairs, running and walking. */
  flightRun: 1.3,
  flightWalk: 2.6,
  coffee: {
    /** How much faster you run, and for how many seconds of running. */
    boost: 1.3,
    lasts: 45,
    /** Seconds at the counter, and how close you have to stand. */
    order: 2,
    reach: 2.4,
  },
  bump: { pace: 0.45, seconds: 0.55 },
} as const;

/** The player's real speeds, repeated here so this file stays free of imports from the shell; the test checks them. */
export const WALK = 2.4;
export const RUN = 6;

/**
 * How much of the passing period each class needs from somebody who runs a sensible route: [at least, at most].
 * The first is a stroll and the last leaves about ten seconds for hesitating, looking at the map and the crowd.
 */
const NEEDS: [number, number][] = [
  [0, 1],
  [0.42, 0.56],
  [0.56, 0.7],
  [0.69, 0.82],
  [0.81, 0.92],
];

export interface ClassRow {
  /** Minutes since midnight. */
  start: number;
  course: string;
  code: string;
  room: string;
  /** First digit of the room number; 0 is the basement. */
  floor: number;
}

export interface Day {
  /** "2026-12-24" */
  key: string;
  classes: ClassRow[];
  arrival: { name: string; at: XZ; /** Degrees; looks at the first building's sign. */ yaw: number };
  /** Meters of the best route for each class, taken from the door a good player came out of. */
  meters: number[];
}

export const flights = (floor: number) => Math.abs(floor - 1);

/** Seconds a good runner needs: off the mark, 6 m/s along a route 8% longer than the shortest, up the stairs. */
export function secondsFor(meters: number, floor: number): number {
  return 1.5 + (meters * 1.08) / RUN + flights(floor) * RULES.flightRun;
}

const PERIOD = RULES.passing * RULES.minute;

// ---------- dates ----------

/** Today at the university, wherever the player is. */
export function todayKey(now = new Date()): string {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now);
  const get = (type: string) => parts.find((p) => p.type === type)!.value;
  return `${get('year')}-${get('month')}-${get('day')}`;
}

export function shiftKey(key: string, days: number): string {
  return new Date(Date.parse(`${key}T00:00:00Z`) + days * 86_400_000).toISOString().slice(0, 10);
}

export const isKey = (s: string) => /^\d{4}-\d\d-\d\d$/.test(s) && !Number.isNaN(Date.parse(`${s}T00:00:00Z`));

/** "Thu, Dec 24" */
export function dateLabel(key: string): string {
  const d = new Date(`${key}T00:00:00Z`);
  const w = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][d.getUTCDay()]!;
  const m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][d.getUTCMonth()]!;
  return `${w}, ${m} ${d.getUTCDate()}`;
}

/** 9:05, 1:30. No am or pm: classes run from 9:00 to 4:15. */
export function timeLabel(minutes: number): string {
  const m = Math.floor(minutes + 1e-6);
  return `${((Math.floor(m / 60) + 11) % 12) + 1}:${String(m % 60).padStart(2, '0')}`;
}

// ---------- seeded choice ----------

export type Random = () => number;

/** Integer arithmetic only, so every engine agrees. */
export function seeded(text: string): Random {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return () => {
    h = (h + 0x6d2b79f5) | 0;
    let t = Math.imul(h ^ (h >>> 15), 1 | h);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function shuffled<T>(list: readonly T[], random: Random): T[] {
  const a = [...list];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [a[i], a[j]] = [a[j]!, a[i]!];
  }
  return a;
}

// ---------- the day ----------

type To = [meters: number, door: number];
type Slots = Record<string, Record<string, string[]>>;
const DOORS = legs.doors as unknown as Record<string, { at: number[]; to: Record<string, To> }[]>;
const ARRIVALS = legs.arrivals as unknown as { name: string; at: XZ; sees: Record<string, { to: To; yaw: number }> }[];

export function daySchedule(key: string): Day {
  const random = seeded(`passing period ${key}`);
  const weekday = new Date(`${key}T00:00:00Z`).getUTCDay();
  // Mon and Wed classes meet together, and so do Tue and Thu. Few classes meet on Friday, so it borrows a pattern.
  const pattern = weekday === 1 || weekday === 3 ? 'MW' : weekday === 2 || weekday === 4 ? 'TR' : random() < 0.5 ? 'MW' : 'TR';
  const slots = sections[pattern] as unknown as Slots;
  const starts = Object.keys(slots).map(Number).sort((a, b) => a - b);

  interface Stop {
    row: ClassRow;
    door: number;
    meters: number;
  }

  const roomsAt = (start: number, code: string): ClassRow[] =>
    (slots[String(start)]![code] ?? []).map((entry) => {
      const [course, room] = entry.split('|') as [string, string];
      return { start, course, code, room, floor: Number(room[0]) };
    });

  /** Depth-first: take the first shuffled choice that still leaves a way to finish the day. */
  const extend = (stops: Stop[]): Stop[] | null => {
    const k = stops.length;
    if (k === starts.length) return stops;
    const from = stops[k - 1]!;
    const used = new Set(stops.map((s) => s.row.code));
    const [lo, hi] = NEEDS[k]!;
    // A day with DH in it wants DMH or DBH in it too: telling them apart is half the game.
    // (Drawn before sorting: engines call a sort's compare function in different orders, and every browser must agree.)
    const codes = shuffled(Object.keys(slots[String(starts[k]!)]!), random).map((code) => ({ code, twin: random() < 0.45 && [...used].some((u) => u[0] === code[0]) }));
    for (const { code } of [...codes.filter((c) => c.twin), ...codes.filter((c) => !c.twin)]) {
      if (used.has(code)) continue;
      const here = DOORS[from.row.code]!;
      const [meters, door] = here[from.door]!.to[code]!;
      const worst = Math.max(...here.map((d) => d.to[code]![0]));
      for (const row of shuffled(roomsAt(starts[k]!, code), random)) {
        const share = secondsFor(meters, row.floor) / PERIOD;
        // Whichever door the player really came out of, a clean run has to make it.
        if (share < lo || share > hi || secondsFor(worst, row.floor) / PERIOD > 1) continue;
        const rest = extend([...stops, { row, door, meters }]);
        if (rest) return rest;
        break;
      }
    }
    return null;
  };

  const firsts = shuffled(
    ARRIVALS.flatMap((arrival) => Object.entries(arrival.sees).map(([code, s]) => ({ arrival, code, ...s }))).filter((f) => f.to[0] >= 50 && f.to[0] <= 130),
    random,
  );
  for (const f of firsts) {
    // The first room is on the ground floor or one flight up, so the stairs are met gently.
    const row = shuffled(roomsAt(starts[0]!, f.code), random).find((r) => r.floor === 1 || r.floor === 2);
    if (!row) continue;
    const stops = extend([{ row, door: f.to[1], meters: f.to[0] }]);
    if (stops) return { key, classes: stops.map((s) => s.row), arrival: { name: f.arrival.name, at: f.arrival.at, yaw: f.yaw }, meters: stops.map((s) => s.meters) };
  }
  throw new Error(`no schedule fits ${key}`);
}

// ---------- grades ----------

const SCALE: [string, number][] = [
  ['A', 4],
  ['A\u2212', 3.7],
  ['B+', 3.3],
  ['B', 3],
  ['B\u2212', 2.7],
  ['C+', 2.3],
  ['C', 2],
  ['C\u2212', 1.7],
  ['D+', 1.3],
  ['D', 1],
  ['D\u2212', 0.7],
];

/** On time is an A. Every minute late, or part of one, costs a third of a grade. A+ is for not needing the map. */
export function gradeFor(spareMinutes: number, byHeart: boolean): { letter: string; points: number } {
  const late = spareMinutes >= 0 ? 0 : Math.ceil(-spareMinutes);
  if (late === 0 && byHeart) return { letter: 'A+', points: 4 };
  const [letter, points] = SCALE[late] ?? ['F', 0];
  return { letter, points };
}

/** The honors are real: President's Scholars have a 4.0 and Dean's Scholars at least a 3.65 (policy S17-13). */
export function standing(gpa: number): string {
  if (gpa >= 3.995) return 'President\u2019s Scholar';
  if (gpa >= 3.65) return 'Dean\u2019s Scholar';
  if (gpa >= 2) return 'Passing';
  return 'See me';
}
