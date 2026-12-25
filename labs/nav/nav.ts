// How to ask the nav data questions: nearest lane, nearest walkway, shortest walk between two doors.
// Plain TypeScript, no three.js, no DOM. Copy what you need or import it as it is.
//
//   const nav = await loadNav('/data/nav/');
//   nav.nearestLane(x, z, { use: 'car', bearingDeg: 60 });
//   nav.nearestWalkway(x, z);
//   nav.walk('w25774831:3', 'w25774628:1');
import type { DoorLink, RoadGraph, RoadLane, WalkEdge, WalkGraph, XZ } from '../../shared/types.ts';

/** A place on a line: how far from the asker, how far along the line, where, and which way the line runs there. */
export interface Hit<T> {
  item: T;
  distance: number;
  along: number;
  x: number;
  z: number;
  bearingDeg: number;
}

export interface Walk {
  length: number;
  points: XZ[];
  /** The walkway pieces in order; crossings carry the junction and phase to wait for. */
  edges: WalkEdge[];
}

export type Nav = ReturnType<typeof createNav>;

export async function loadNav(base = '/data/nav/'): Promise<Nav> {
  const get = async (file: string) => {
    const answer = await fetch(base + file);
    if (!answer.ok) throw new Error(`${base + file}: ${answer.status}`);
    return answer.json();
  };
  const [roads, walk, doors] = await Promise.all(['roads.json', 'walk.json', 'doors.json'].map(get));
  return createNav(roads as RoadGraph, walk as WalkGraph, doors as DoorLink[]);
}

export function createNav(roads: RoadGraph, walk: WalkGraph, doors: DoorLink[]) {
  const lanes = new Map(roads.lanes.map((l) => [l.id, l]));
  const nodes = new Map(walk.nodes.map((n) => [n.id, n]));
  const nodeOfDoor = new Map(walk.nodes.flatMap((n) => (n.door ? [[n.door, n.id] as const] : [])));
  const next = new Map<string, { edge: WalkEdge; to: string; length: number }[]>(walk.nodes.map((n) => [n.id, []]));
  for (const edge of walk.edges) {
    const length = lengthOf(edge.points);
    next.get(edge.a)!.push({ edge, to: edge.b, length });
    next.get(edge.b)!.push({ edge, to: edge.a, length });
  }
  const laneGrid = grid(roads.lanes);
  const walkGrid = grid(walk.edges);

  /** Nearest lane. With a bearing, only lanes that run within 60 degrees of it. */
  function nearestLane(x: number, z: number, want: { use?: RoadLane['use']; bearingDeg?: number; within?: number } = {}) {
    return laneGrid(x, z, want.within ?? 200, (lane, bearing) =>
      (!want.use || lane.use === want.use) && (want.bearingDeg === undefined || apart(bearing, want.bearingDeg) <= 60));
  }

  function nearestWalkway(x: number, z: number, within = 200) {
    return walkGrid(x, z, within, () => true);
  }

  /** Shortest walk between two doors (A*). `stepFree` keeps off steps. Null if there is no way. */
  function walkBetween(fromDoor: string, toDoor: string, want: { stepFree?: boolean } = {}): Walk | null {
    const start = nodeOfDoor.get(fromDoor);
    const goal = nodeOfDoor.get(toDoor);
    if (!start || !goal) return null;
    const end = nodes.get(goal)!;
    const guess = (id: string) => Math.hypot(nodes.get(id)!.x - end.x, nodes.get(id)!.z - end.z);
    const best = new Map([[start, 0]]);
    const came = new Map<string, { from: string; edge: WalkEdge }>();
    const done = new Set<string>();
    const open = heap();
    open.push(guess(start), start);
    for (let id = open.pop(); id !== undefined; id = open.pop()) {
      if (id === goal) return trace(start, goal, came, best.get(goal)!);
      if (done.has(id)) continue;
      done.add(id);
      for (const way of next.get(id)!) {
        if (want.stepFree && way.edge.kind === 'steps') continue;
        const cost = best.get(id)! + way.length;
        if (cost >= (best.get(way.to) ?? Infinity)) continue;
        best.set(way.to, cost);
        came.set(way.to, { from: id, edge: way.edge });
        open.push(cost + guess(way.to), way.to);
      }
    }
    return null;
  }

  return { roads, walkways: walk, doors, lanes, nodes, nearestLane, nearestWalkway, walk: walkBetween };
}

/** Follows the trail back and turns each piece to run the way it is walked. */
function trace(start: string, goal: string, came: Map<string, { from: string; edge: WalkEdge }>, length: number): Walk {
  const edges: WalkEdge[] = [];
  const parts: XZ[][] = [];
  for (let id = goal; id !== start; ) {
    const { from, edge } = came.get(id)!;
    edges.unshift(edge);
    parts.unshift(edge.a === from ? edge.points : [...edge.points].reverse());
    id = from;
  }
  return { length, edges, points: parts.flatMap((p, i) => (i ? p.slice(1) : p)) };
}

function lengthOf(points: XZ[]) {
  let sum = 0;
  for (let i = 1; i < points.length; i++) sum += Math.hypot(points[i]![0] - points[i - 1]![0], points[i]![1] - points[i - 1]![1]);
  return sum;
}

/** Smallest angle between two bearings. */
function apart(a: number, b: number) {
  return Math.abs(((((a - b) % 360) + 540) % 360) - 180);
}

const CELL = 20;

/** Files every segment under the squares it touches, and searches outward ring by ring until nothing nearer can follow. */
function grid<T extends { points: XZ[] }>(items: T[]) {
  type Piece = { item: T; a: XZ; b: XZ; before: number };
  const cells = new Map<string, Piece[]>();
  for (const item of items) {
    let before = 0;
    for (let i = 1; i < item.points.length; i++) {
      const [a, b] = [item.points[i - 1]!, item.points[i]!];
      const piece = { item, a, b, before };
      before += Math.hypot(b[0] - a[0], b[1] - a[1]);
      for (let cx = Math.floor(Math.min(a[0], b[0]) / CELL); cx <= Math.floor(Math.max(a[0], b[0]) / CELL); cx++)
        for (let cz = Math.floor(Math.min(a[1], b[1]) / CELL); cz <= Math.floor(Math.max(a[1], b[1]) / CELL); cz++) {
          const key = `${cx},${cz}`;
          if (!cells.get(key)?.push(piece)) cells.set(key, [piece]);
        }
    }
  }
  return (x: number, z: number, within: number, ok: (item: T, bearingDeg: number) => boolean): Hit<T> | null => {
    const [cx, cz] = [Math.floor(x / CELL), Math.floor(z / CELL)];
    let best: Hit<T> | null = null;
    // everything outside ring r is at least r * CELL away
    for (let r = 0; (r - 1) * CELL <= Math.min(within, best?.distance ?? Infinity); r++)
      for (let i = -r; i <= r; i++)
        for (let j = -r; j <= r; j += Math.abs(i) === r ? 1 : Math.max(1, 2 * r))
          for (const { item, a, b, before } of cells.get(`${cx + i},${cz + j}`) ?? []) {
            const [dx, dz] = [b[0] - a[0], b[1] - a[1]];
            const size = Math.hypot(dx, dz);
            if (!size) continue;
            const t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / (size * size)));
            const [px, pz] = [a[0] + dx * t, a[1] + dz * t];
            const distance = Math.hypot(x - px, z - pz);
            const bearingDeg = ((Math.atan2(dx, -dz) * 180) / Math.PI + 360) % 360;
            if (distance <= within && distance < (best?.distance ?? Infinity) && ok(item, bearingDeg))
              best = { item, distance, along: before + size * t, x: px, z: pz, bearingDeg };
          }
    return best;
  };
}

/** The usual binary heap: cheapest first. */
function heap() {
  const rows: [number, string][] = [];
  return {
    push(cost: number, id: string) {
      let i = rows.push([cost, id]) - 1;
      for (let up = (i - 1) >> 1; i > 0 && rows[up]![0] > rows[i]![0]; i = up, up = (i - 1) >> 1) [rows[i], rows[up]] = [rows[up]!, rows[i]!];
    },
    pop(): string | undefined {
      const top = rows[0];
      const last = rows.pop();
      if (rows.length && last) {
        rows[0] = last;
        for (let i = 0, down = 1; down < rows.length; i = down, down = 2 * i + 1) {
          if (down + 1 < rows.length && rows[down + 1]![0] < rows[down]![0]) down++;
          if (rows[i]![0] <= rows[down]![0]) break;
          [rows[i], rows[down]] = [rows[down]!, rows[i]!];
        }
      }
      return top?.[1];
    },
  };
}
