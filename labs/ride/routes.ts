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

/** Something that stands on the line of a walk: riders pass it on the +z side, `r` meters from its middle. */
interface Around {
  x: number;
  z: number;
  r: number;
}

const ROUTES: { id: string; name: string; loop?: boolean; pieces: Piece[]; around?: Around[] }[] = [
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
    around: [{ x: 220.6, z: 73.8, r: 6.5 }], // the paseo fountain and its seats
  },
  {
    id: 'lawn',
    name: 'around the Tower Hall lawn',
    loop: true,
    pieces: [{ way: 'w25780869' }, { way: 'w25774646', from: 1, to: 4 }, { way: 'w25774633', from: 1 }, { way: 'w25774630', to: 4, reverse: true }, { way: 'w25774801', from: 8, to: 11 }],
  },
];

const apart = (a: XZ, b: XZ) => Math.hypot(a[0] - b[0], a[1] - b[1]);

/** The line with every stretch that comes closer than r replaced by an arc. */
function goAround(points: XZ[], { x, z, r }: Around): XZ[] {
  const dense: XZ[] = [];
  for (const [i, p] of points.entries()) {
    const q = points[i + 1];
    const n = q ? Math.max(1, Math.round(apart(p, q))) : 1;
    for (let k = 0; k < n; k++) dense.push(q ? [p[0] + ((q[0] - p[0]) * k) / n, p[1] + ((q[1] - p[1]) * k) / n] : p);
  }
  const near = (p: XZ) => Math.hypot(p[0] - x, p[1] - z) < r * 1.6;
  const first = dense.findIndex(near);
  if (first < 1) return points;
  let last = first;
  while (last + 1 < dense.length && near(dense[last + 1]!)) last++;
  const from = dense[first - 1]!;
  const to = dense[last + 1] ?? dense[last]!;
  const a0 = Math.atan2(from[1] - z, from[0] - x);
  let a1 = Math.atan2(to[1] - z, to[0] - x);
  if (Math.sin((a0 + a1) / 2) < 0) a1 += a1 < a0 ? 2 * Math.PI : -2 * Math.PI;
  const arc = [1, 2, 3, 4, 5].map((k): XZ => [x + r * Math.cos(a0 + ((a1 - a0) * k) / 6), z + r * Math.sin(a0 + ((a1 - a0) * k) / 6)]);
  return [...dense.slice(0, first), ...arc, ...dense.slice(last + 1)];
}

export function routes(paths: PathFeature[]): Route[] {
  const by = new Map(paths.map((p) => [p.id, p]));
  return ROUTES.map(({ id, name, loop, pieces, around = [] }) => {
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
    return { id, name, points: around.reduce(goAround, points), loop };
  });
}

export function routeLength(points: readonly XZ[]): number {
  let sum = 0;
  for (let i = 1; i < points.length; i++) sum += apart(points[i - 1]!, points[i]!);
  return sum;
}
