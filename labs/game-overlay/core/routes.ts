/**
 * Where the cars and people of a story go. A story never knows a street, it asks `routes`, the only function in this
 * game that does. The answer comes in the shapes of public/data/nav/ (RoadLane, WalkEdge in shared/types.ts).
 *
 * The lanes of 1994 are written down here because San Carlos Street has not been a street since: no road file of today
 * can have it. A story about today would take its lanes and walks from the nav files, in this one place.
 */
import type { RoadLane, WalkEdge, XZ } from '../../../shared/types';

export interface Routes {
  lanes: RoadLane[];
  walks: WalkEdge[];
  /** What to draw of the street itself. */
  curbs: XZ[][];
  middle: XZ[];
}

export interface OnRoute {
  x: number;
  z: number;
  /** Unit vector in the direction of travel. */
  dir: XZ;
}

/** The place `s` meters along a route and `off` meters to its right. Before the start and after the end it goes straight on. */
export function pointOn(points: XZ[], s: number, off = 0): OnRoute {
  let i = 0;
  let walked = 0;
  const long = (k: number) => Math.hypot(points[k + 1]![0] - points[k]![0], points[k + 1]![1] - points[k]![1]);
  while (i + 2 < points.length && walked + long(i) < s) walked += long(i++);
  const [ax, az] = points[i]!;
  const [bx, bz] = points[i + 1]!;
  const l = long(i) || 1;
  const dir: XZ = [(bx - ax) / l, (bz - az) / l];
  const t = s - walked;
  return { x: ax + dir[0] * t - dir[1] * off, z: az + dir[1] * t + dir[0] * off, dir };
}

/** How far along a route the nearest place to (x, z) is. */
export function nearestOn(points: XZ[], x: number, z: number): number {
  let best = Infinity;
  let at = 0;
  let walked = 0;
  for (let i = 0; i + 1 < points.length; i++) {
    const [ax, az] = points[i]!;
    const dx = points[i + 1]![0] - ax;
    const dz = points[i + 1]![1] - az;
    const l = Math.hypot(dx, dz) || 1;
    const t = Math.min(l, Math.max(0, ((x - ax) * dx + (z - az) * dz) / l));
    const d = Math.hypot(ax + (dx / l) * t - x, az + (dz / l) * t - z);
    if (d < best) {
      best = d;
      at = walked + t;
    }
    walked += l;
  }
  return at;
}

/** The same line, shifted to the right of its direction. */
const beside = (points: XZ[], off: number): XZ[] => {
  let walked = 0;
  return points.map((p, i) => {
    if (i) walked += Math.hypot(p[0] - points[i - 1]![0], p[1] - points[i - 1]![1]);
    const q = pointOn(points, walked, off);
    return [q.x, q.z];
  });
};

export type Place = 'san-carlos-1994';

export function routes(place: Place): Routes {
  // The one place so far: San Carlos Street from Fourth to Tenth, along the paseo that lies where it ran.
  const middle: XZ[] = [
    [-40, 236.9],
    [420, -39.1],
  ];
  const lane = (n: number, off: number, east: boolean): RoadLane => {
    const line = beside(middle, off);
    return { id: `${place}:${n}`, way: place, kind: 'secondary', name: 'San Carlos Street', use: 'car', points: east ? line : line.reverse(), width: 3.4, speed: 11 };
  };
  return {
    lanes: [lane(0, 1.9, true), lane(1, -1.9, false), lane(2, 5.3, true), lane(3, -5.3, false)],
    walks: [{ id: `${place}:paseo`, a: 'fourth', b: 'tenth', kind: 'open', points: middle, width: 15 }],
    curbs: [beside(middle, -7.6), beside(middle, 7.6)],
    middle,
  };
}
