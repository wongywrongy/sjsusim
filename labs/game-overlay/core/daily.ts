/**
 * A plate for every day. Everybody gets the same one on the same date. The spots were found and checked offline by
 * tools/pick-daily.ts: reachable, one place only, and looking at the building the fact is about. The 1942 and 1968
 * stories are not in here on purpose: they are not daily puzzles.
 */
import spots from './daily-spots.json';
import { DEG } from './pose';
import type { PlateSpec } from './plates';
import { dayNumber } from './progress';
import { rng } from './rng';

export interface Fact {
  year: number;
  /** Manifest IDs of what the picture has to show. */
  about: string[];
  story: string[];
}

export const FACTS: Record<string, Fact> = {
  move: { year: 1871, about: ['w25774628'], story: ['1871. The state\u2019s school for teachers moved here from San Francisco.', 'It had begun in 1857 as evening classes.'] },
  fire: { year: 1880, about: ['w25774628'], story: ['1880. The first school building on this square burned down.', 'A year later the next one was finished.'] },
  tower: { year: 1910, about: ['w25774628'], story: ['1909. The cornerstone was laid for a new school built around a quadrangle.', 'A year later this tower stood. It is the oldest building on campus.'] },
  quake: { year: 1906, about: ['w25774628'], story: ['1906. The earthquake that wrecked San Francisco shook this square too.', 'Parts of the school were condemned.'] },
  keller: { year: 1914, about: ['w25774628', 'w25774647'], story: ['1914. Helen Keller came to this school to give a lecture.'] },
  spartans: { year: 1924, about: ['w25774628', 'w25774768'], story: ['1924. The students voted on a nickname.', '\u201cSpartans\u201d beat \u201cGolds\u201d by ten votes.'] },
  sameday: { year: 1932, about: ['w649334874', 'w25774768'], story: ['1932. One day, two buildings: the new men\u2019s gymnasium was dedicated,', 'and ground was broken for what is now Washington Square Hall.'] },
  engineers: { year: 1954, about: ['r22601'], story: ['1954. The new Engineering Building opened with a ceremony called \u201cEngineers for Tomorrow\u201d.'] },
  union: { year: 1969, about: ['w25774831'], story: ['Fall 1969. The Student Union opened its doors.'] },
  clark: { year: 1981, about: ['w411542659'], story: ['1981. This building was finished as a library.', 'When the King Library opened it changed jobs. In 2006 it came back as Clark Hall.'] },
  library: { year: 2003, about: ['w25774796'], story: ['1903. The city opened a public library on this corner.', 'A hundred years later it did it again, this time together with the university.'] },
  arena: { year: 1989, about: ['w25774723'], story: ['1943. The college bought land between Seventh and Ninth Street to grow.', 'In 1989 the Event Center was built there.'] },
};

interface Spot {
  fact: string;
  /** x, z, yaw, pitch in degrees. */
  at: [number, number, number, number];
  show: 'whole' | 'skyline' | 'round';
}

const ROUND: [number, number][] = Array.from({ length: 20 }, (_, i) => [0.5 * Math.cos((i / 20) * 2 * Math.PI), 0.7 * Math.sin((i / 20) * 2 * Math.PI) + 0.04]);

export function dailyPlate(day: string): PlateSpec | null {
  const list = spots as unknown as Spot[];
  if (!list.length) return null;
  const n = dayNumber(day);
  // One shuffled pass through all the spots, then another shuffle: nothing repeats within a pass.
  const pass = Math.floor(n / list.length);
  const random = rng(pass * 7919 + 17);
  const order = list.map((_, i) => i);
  for (let i = order.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [order[i], order[j]] = [order[j]!, order[i]!];
  }
  const s = list[order[((n % list.length) + list.length) % list.length]!]!;
  return specFor(s, `day-${day}`);
}

export function specFor(s: Spot, id: string): PlateSpec {
  const f = FACTS[s.fact]!;
  const [x, z, yaw, pitch] = s.at;
  return {
    id,
    year: f.year,
    pose: { x, z, yaw: yaw * DEG, pitch: pitch * DEG },
    ...(s.show === 'skyline' ? { skyline: true } : {}),
    ...(s.show === 'round' ? { piece: ROUND } : {}),
    patience: 30,
    scene: 'quiet',
    story: f.story,
  };
}

export type { Spot };
