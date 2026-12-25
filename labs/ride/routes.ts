/**
 * Where the scripted riders go: real walks of the campus, joined from paths.json by id. Pure data, used by the tests in
 * Node and by the lab page.
 */
import type { PathFeature, XZ } from '../../shared/types';

export interface Route {
  id: string;
  name: string;
  points: XZ[];
  /** The end is the start: go around again. */
  loop?: boolean;
}

/** A way, or its points from `from` up to and not including `to`. */
interface Piece {
  way: string;
  from?: number;
  to?: number;
  reverse?: boolean;
}

const ROUTES: { id: string; name: string; loop?: boolean; pieces: Piece[] }[] = [
  {
    id: 'seventh',
    name: '7th Street paseo, north to south',
    // The last way goes on in a circle around the crossing at its end: left out.
    pieces: [{ way: 'w649334872' }, { way: 'w649334873' }, { way: 'w25795475' }, { way: 'w766804482', to: 11 }],
  },
  {
    id: 'carlos',
    name: 'Paseo de San Carlos, 4th to 10th Street',
    pieces: [{ way: 'w25774675' }, { way: 'w766804483' }, { way: 'w547322532' }],
  },
  {
    id: 'lawn',
    name: 'around the Tower Hall lawn',
    loop: true,
    pieces: [{ way: 'w25780869' }, { way: 'w25774646', from: 1, to: 4 }, { way: 'w25774633', from: 1 }, { way: 'w25774630', to: 4, reverse: true }, { way: 'w25774801', from: 8, to: 11 }],
  },
];

const apart = (a: XZ, b: XZ) => Math.hypot(a[0] - b[0], a[1] - b[1]);

export function routes(paths: PathFeature[]): Route[] {
  const by = new Map(paths.map((p) => [p.id, p]));
  return ROUTES.map(({ id, name, loop, pieces }) => {
    const points: XZ[] = [];
    for (const p of pieces) {
      const way = by.get(p.way);
      if (!way) throw new Error(`route "${id}": ${p.way} is not in paths.json any more`);
      const part = way.points.slice(p.from ?? 0, p.to ?? way.points.length);
      if (p.reverse) part.reverse();
      const last = points[points.length - 1];
      if (last && apart(last, part[0]!) > 30) throw new Error(`route "${id}": ${apart(last, part[0]!).toFixed(0)} m from ${p.way} to the way before it`);
      for (const q of part) if (!points.length || apart(points[points.length - 1]!, q) > 0.05) points.push(q);
    }
    return { id, name, points, loop };
  });
}

export function routeLength(points: readonly XZ[]): number {
  let sum = 0;
  for (let i = 1; i < points.length; i++) sum += apart(points[i - 1]!, points[i]!);
  return sum;
}
