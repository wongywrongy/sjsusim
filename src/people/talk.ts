/**
 * Which line somebody says next. Pure: no DOM, no clock, no Math.random. The lines are data (public/data/people/lines.json).
 *
 * A line that was heard stays quiet for ten minutes, whoever said it: two CS majors never repeat each other. When a type
 * has nothing new left it says nothing. The memory is plain data (line id -> second it was last said) and survives JSON.
 */
export interface Line {
  id: string;
  /** Said in one go, beat by beat. The couple takes turns. */
  say: string[];
}
export interface Exchange {
  id: string;
  /** Types of the two people; `a` speaks to `b`. */
  a: string;
  b: string;
  say: { who: 'a' | 'b'; text: string }[];
}
export interface TalkType {
  name: string;
  where: string[];
  does: string;
  lines: Line[];
}
export interface TalkFile {
  version: number;
  quietMinutes: number;
  types: Record<string, TalkType>;
  exchanges: Exchange[];
}
/** Line id -> game second it was last said. */
export type Heard = Record<string, number>;

/** One of the lines that have been quiet long enough, and remember it. `random` is 0 to 1, from the caller's seeded source. */
export function pick<T extends { id: string }>(from: readonly T[], heard: Heard, now: number, quietSeconds: number, random: number): T | null {
  const free = from.filter((l) => heard[l.id] === undefined || now - heard[l.id]! >= quietSeconds);
  if (!free.length) return null;
  const line = free[Math.min(free.length - 1, Math.floor(random * free.length))]!;
  heard[line.id] = now;
  return line;
}

/** What two types can say to each other, whichever of them comes first. */
export const between = (file: TalkFile, one: string, other: string): Exchange[] =>
  file.exchanges.filter((e) => (e.a === one && e.b === other) || (e.a === other && e.b === one));
