/**
 * What stands beside the street and where: signals, walk signals, stop signs, street names, hydrants, bus stops, plastic
 * posts. Pure: nav data in, a list of plain items out. props.ts draws them, index.ts makes them solid.
 *
 * The nav data says which junctions have signals and stop signs, not where the poles are. They go where US streets put
 * them: a mast arm on the far right corner of each approach, walk signals at both ends of a crossing, stop signs at the
 * right curb. Hydrants are not in the data: one about every 95 m, at places seeded by the street's id.
 */
import type { PathFeature, RoadGraph, RoadLane, WalkGraph, XZ } from '../../shared/types';
import { at, lengthOf, place, seeded, type Spot } from './line';
import { distanceTo } from './paint';
import type { CurbLines, StreetSurface } from './surface';
import { STREET_KINDS, offStreet } from './surface';

export type ItemKind = 'pole' | 'arm' | 'head' | 'pedpole' | 'walk' | 'stop' | 'signpost' | 'blade' | 'hydrant' | 'bus' | 'flex' | 'rail' | 'drum' | 'barricade' | 'closed' | 'panel' | 'board';

export interface Item {
  id: string;
  kind: ItemKind;
  x: number;
  z: number;
  /** Height of the item's origin above the ground at `foot`. */
  up: number;
  /** Where it stands: an arm or a head takes its ground height from its pole. */
  foot: XZ;
  /** Turn about the vertical, radians. The front looks along (sin yaw, cos yaw). */
  yaw: number;
  /** Stretch along the item's x: the length of an arm in meters, or by how much a rail or fence panel is longer than usual. */
  long?: number;
  /** Signal head or walk signal: whose lights it shows. */
  signal?: { junction: string; phase: number };
  /** What a street name sign says. */
  text?: string;
}

export interface FurnitureInput {
  roads: RoadGraph;
  walk: WalkGraph;
  paths: PathFeature[];
  curbs: CurbLines;
  surface: StreetSurface;
  busStops: { id: string; x: number; z: number }[];
  /** Middle lines of the painted buffers beside bike tracks. */
  buffers?: XZ[][];
  inside: (x: number, z: number) => boolean;
}

const ARM_UP = 6.2;
const HEAD_UP = 5.92;
const CLEAR = 0.85;

const facing = (dx: number, dz: number): number => Math.atan2(dx, dz);

/** "South 4th Street" as on the sign: "S 4th St". */
export function signText(name: string): string {
  return name
    .replace(/^(North|South|East|West) /, (d) => `${d[0]} `)
    .replace(/ Street$/, ' St')
    .replace(/ Avenue$/, ' Ave')
    .replace(/ Place$/, ' Pl')
    .replace('Saint John', 'St John');
}

export function streetFurniture(input: FurnitureInput): Item[] {
  const { roads, walk, curbs, inside } = input;
  const items: Item[] = [];
  const paths = new Map(input.paths.map((p) => [p.id, p]));
  const lanes = new Map(roads.lanes.map((l) => [l.id, l]));
  const off = offStreet(input.surface, CLEAR);
  const onStreet = (l: RoadLane): boolean => l.use === 'car' && curbs[l.way] !== undefined && STREET_KINDS.has(l.kind);

  /** From a place on the road straight on until the curb, and a little further. Null when there is none within `reach`. */
  const toCurb = (s: Spot, reach: number, clear = CLEAR): XZ | null => {
    for (let d = 0; d <= reach; d += 0.2) {
      const x = s.x + s.dx * d;
      const z = s.z + s.dz * d;
      if (inside(x, z)) continue;
      const p: XZ = [x + s.dx * clear, z + s.dz * clear];
      return inside(p[0], p[1]) ? null : p;
    }
    return null;
  };
  const rightOf = (s: Spot): Spot => ({ x: s.x, z: s.z, dx: -s.dz, dz: s.dx });
  const standing: { x: number; z: number; r: number }[] = [];
  const free = (x: number, z: number, r: number): boolean => standing.every((o) => Math.hypot(o.x - x, o.z - z) > o.r + r);

  const into = new Map<string, RoadLane[]>();
  const names = new Map<string, Map<string, Spot>>();
  for (const l of roads.lanes) {
    if (!onStreet(l) || lengthOf(l.points) < 3) continue;
    if (l.to) (into.get(l.to) ?? into.set(l.to, []).get(l.to)!).push(l);
    for (const [j, s] of [[l.from, at(l.points, 0)], [l.to, at(l.points, lengthOf(l.points))]] as const) {
      if (!j || !l.name) continue;
      const m = names.get(j) ?? names.set(j, new Map()).get(j)!;
      if (!m.has(l.name)) m.set(l.name, s);
    }
  }
  const turnsOf = new Map<string, RoadGraph['turns']>();
  for (const t of roads.turns) (turnsOf.get(t.from) ?? turnsOf.set(t.from, []).get(t.from)!).push(t);

  /** The lanes that arrive at a junction, one group per street and direction, right lane first. */
  const approaches = (id: string): { lanes: RoadLane[]; end: Spot }[] => {
    const groups: { lanes: RoadLane[]; end: Spot }[] = [];
    for (const l of into.get(id) ?? []) {
      const end = at(l.points, lengthOf(l.points));
      const g = groups.find((o) => o.end.dx * end.dx + o.end.dz * end.dz > 0.9);
      if (g) g.lanes.push(l);
      else groups.push({ lanes: [l], end });
    }
    for (const g of groups) {
      const side = (l: RoadLane): number => {
        const e = at(l.points, lengthOf(l.points));
        return (e.x - g.end.x) * -g.end.dz + (e.z - g.end.z) * g.end.dx;
      };
      g.lanes.sort((a, b) => side(b) - side(a));
      g.end = at(g.lanes[0]!.points, lengthOf(g.lanes[0]!.points));
    }
    return groups;
  };

  for (const j of roads.junctions) {
    const signalled = j.control === 'signal' && !!j.phases?.length;
    if (signalled) {
      approaches(j.id).forEach((a, n) => {
        const h = a.end;
        const id = `${j.id}.${n}`;
        // where does this street go on? The pole stands at its right curb there
        let pole: XZ | null = null;
        for (const l of a.lanes) {
          const t = (turnsOf.get(l.id) ?? []).find((o) => o.kind === 'straight' && lanes.get(o.to)?.use === 'car');
          if (!t) continue;
          const e = t.points[t.points.length - 1]!;
          pole = toCurb(rightOf({ x: e[0], z: e[1], dx: h.dx, dz: h.dz }), 14);
          if (pole) break;
        }
        // it ends here: straight across
        pole ??= toCurb({ x: h.x + h.dx * 8, z: h.z + h.dz * 8, dx: h.dx, dz: h.dz }, 34);
        if (!pole) return;
        if (!free(pole[0], pole[1], 0.4)) return;
        standing.push({ x: pole[0], z: pole[1], r: 0.4 });
        const yaw = facing(-h.dx, -h.dz);
        const foot = pole;
        items.push({ id: `pole:${id}`, kind: 'pole', x: foot[0], z: foot[1], up: 0, foot, yaw });
        // meters from the pole, to the left, to the middle of each lane straight ahead
        const lateral = (l: RoadLane): number => {
          const e = at(l.points, lengthOf(l.points));
          return -((e.x - foot[0]) * -h.dz + (e.z - foot[1]) * h.dx);
        };
        const phaseOf = (l: RoadLane): number => {
          const t = turnsOf.get(l.id) ?? [];
          return (t.find((o) => o.kind === 'straight') ?? t[0])?.phase ?? 0;
        };
        const over = a.lanes.map((l) => ({ l, d: lateral(l) })).filter((o) => o.d > 2.2 && o.d < 12.5).slice(0, 3);
        const long = over.length ? Math.max(...over.map((o) => o.d)) + 0.45 : 0;
        const beside = (d: number, front: number): XZ => [foot[0] + h.dz * d - h.dx * front, foot[1] - h.dx * d - h.dz * front];
        if (long) {
          items.push({ id: `arm:${id}`, kind: 'arm', x: foot[0], z: foot[1], up: ARM_UP, foot, yaw: yaw + Math.PI, long });
          over.forEach(({ l, d }, k) => {
            const p = beside(d, 0.22);
            items.push({ id: `head:${id}.${k}`, kind: 'head', x: p[0], z: p[1], up: HEAD_UP, foot, yaw, signal: { junction: j.id, phase: phaseOf(l) } });
          });
          // the name of the street that crosses, between the pole and the first head
          const own = a.lanes[0]!.name;
          const cross = [...(names.get(j.id)?.keys() ?? [])].find((o) => o !== own);
          const room = Math.min(...over.map((o) => o.d)) - 0.35;
          if (cross && room > 1.6) {
            const p = beside(Math.min(1.5, room / 2 + 0.1), 0.12);
            items.push({ id: `name:${id}`, kind: 'blade', x: p[0], z: p[1], up: ARM_UP - 0.4, foot, yaw, long: 1.5, text: signText(cross) });
          }
        }
        // one head on the pole itself, for the first car at the line
        const p = beside(0.42, 0.05);
        items.push({ id: `head:${id}.p`, kind: 'head', x: p[0], z: p[1], up: 3.6, foot, yaw, signal: { junction: j.id, phase: phaseOf(a.lanes[0]!) } });
      });
    } else if (j.control === 'stop') {
      const stops = new Set(j.stops ?? []);
      approaches(j.id).forEach((a, n) => {
        if (!a.lanes.some((l) => stops.has(l.id))) return;
        const p = toCurb(rightOf(a.end), 8, 0.7);
        if (!p || !free(p[0], p[1], 0.3)) return;
        standing.push({ x: p[0], z: p[1], r: 0.3 });
        items.push({ id: `stop:${j.id}.${n}`, kind: 'stop', x: p[0], z: p[1], up: 0, foot: p, yaw: facing(-a.end.dx, -a.end.dz) });
      });
    }
    // a post with both street names on one corner, where no mast arm carries them
    const here = [...(names.get(j.id) ?? [])];
    if (!signalled && here.length >= 2) {
      const [a, b] = here as [[string, Spot], [string, Spot]];
      const flip = Math.abs(a[1].dx * b[1].dx + a[1].dz * b[1].dz);
      if (flip < 0.8) {
        for (const [sa, sb] of [[1, 1], [-1, -1], [1, -1], [-1, 1]] as const) {
          const dx = a[1].dx * sa + b[1].dx * sb;
          const dz = a[1].dz * sa + b[1].dz * sb;
          const n = Math.hypot(dx, dz) || 1;
          const p = toCurb({ x: j.x, z: j.z, dx: dx / n, dz: dz / n }, 22, 1.1);
          if (!p || !free(p[0], p[1], 0.3)) continue;
          standing.push({ x: p[0], z: p[1], r: 0.3 });
          items.push({ id: `post:${j.id}`, kind: 'signpost', x: p[0], z: p[1], up: 0, foot: p, yaw: facing(a[1].dx, a[1].dz) });
          [a, b].forEach(([name, s], k) =>
            items.push({ id: `name:${j.id}.${k}`, kind: 'blade', x: p[0], z: p[1], up: 3.02 + k * 0.25, foot: p, yaw: facing(-s.dz, s.dx), long: 1, text: signText(name) }),
          );
          break;
        }
      }
    }
  }

  // ---- walk signals: one post at each end of a crossing, off to the side that faces away from the junction ----
  const junctions = new Map(roads.junctions.map((j) => [j.id, j]));
  for (const e of walk.edges) {
    if (e.kind !== 'crossing' || e.phase === undefined || !e.junction) continue;
    const j = junctions.get(e.junction);
    if (j?.control !== 'signal' || !j.phases?.length) continue;
    const len = lengthOf(e.points);
    if (len < 5 || distanceTo(e.points, j.x, j.z) < 3) continue; // not the diagonals of a scramble
    for (const [n, s] of [at(e.points, 0), at(e.points, len)].entries()) {
      const over = n === 0 ? 1 : -1; // the way to the other side
      const away = (s.x - j.x) * -s.dz + (s.z - j.z) * s.dx > 0 ? 1 : -1;
      const m = place(s, away * 2, 0);
      const p = off(m[0], m[1]) ?? m;
      const yaw = facing(s.dx * over, s.dz * over);
      const near = items.find((o) => (o.kind === 'pedpole' || o.kind === 'pole') && Math.hypot(o.x - p[0], o.z - p[1]) < 1.5);
      const foot: XZ = near ? [near.x, near.z] : p;
      if (!near) {
        standing.push({ x: p[0], z: p[1], r: 0.3 });
        items.push({ id: `walkpost:${e.id}.${n}`, kind: 'pedpole', x: p[0], z: p[1], up: 0, foot: p, yaw });
      }
      const front = near?.kind === 'pole' ? 0.3 : 0.17;
      items.push({ id: `walk:${e.id}.${n}`, kind: 'walk', x: foot[0] + s.dx * over * front, z: foot[1] + s.dz * over * front, up: 2.62, foot, yaw, signal: { junction: e.junction, phase: e.phase } });
    }
  }

  // ---- bus stops ----
  for (const b of input.busStops) {
    let near: Spot | null = null;
    let d = 16;
    for (const l of roads.lanes) {
      if (!onStreet(l)) continue;
      for (let i = 1; i < l.points.length; i++) {
        const [ax, az] = l.points[i - 1]!;
        const [bx, bz] = l.points[i]!;
        const n = Math.hypot(bx - ax, bz - az) || 1;
        const t = Math.max(0, Math.min(1, ((b.x - ax) * (bx - ax) + (b.z - az) * (bz - az)) / (n * n)));
        const e = Math.hypot(ax + (bx - ax) * t - b.x, az + (bz - az) * t - b.z);
        if (e < d) {
          d = e;
          near = { x: ax + (bx - ax) * t, z: az + (bz - az) * t, dx: (bx - ax) / n, dz: (bz - az) / n };
        }
      }
    }
    if (!near) continue;
    const p = toCurb({ x: near.x, z: near.z, dx: (b.x - near.x) / (d || 1), dz: (b.z - near.z) / (d || 1) }, 12, 0.6);
    if (!p || !free(p[0], p[1], 0.5)) continue;
    standing.push({ x: p[0], z: p[1], r: 0.5 });
    items.push({ id: `bus:${b.id}`, kind: 'bus', x: p[0], z: p[1], up: 0, foot: p, yaw: facing(-near.dx, -near.dz) });
  }

  // ---- hydrants ----
  const drives = roads.lanes.filter((l) => l.use === 'car' && !onStreet(l)).flatMap((l) => [l.points[0]!, l.points[l.points.length - 1]!]);
  const wet: XZ[] = [];
  for (const [way, c] of Object.entries(curbs).sort(([a], [b]) => (a < b ? -1 : 1))) {
    const p = paths.get(way)!;
    const len = lengthOf(p.points);
    if (!p.name && !p.tags['name']) continue;
    for (let s = 14 + seeded(`hydrant ${way}`) * 30, k = 0; s < len - 14; s += 95, k++) {
      const m = at(p.points, s);
      const side = seeded(`hydrant ${way} ${k}`) < 0.5 ? 1 : -1;
      const q = place(m, side > 0 ? c[1] + 0.6 : -(c[0] + 0.6), 0);
      if (inside(q[0], q[1]) || !inside(...place(m, side > 0 ? c[1] - 0.8 : -(c[0] - 0.8), 0))) continue;
      if (!free(q[0], q[1], 2) || wet.some((w) => Math.hypot(w[0] - q[0], w[1] - q[1]) < 60) || drives.some((w) => Math.hypot(w[0] - q[0], w[1] - q[1]) < 5)) continue;
      if (roads.junctions.some((j) => j.control !== 'none' && Math.hypot(j.x - q[0], j.z - q[1]) < 12)) continue;
      wet.push(q);
      standing.push({ x: q[0], z: q[1], r: 0.4 });
      items.push({ id: `hydrant:${way}.${k}`, kind: 'hydrant', x: q[0], z: q[1], up: 0, foot: q, yaw: facing((m.x - q[0]) / 1, (m.z - q[1]) / 1) });
    }
  }

  // ---- plastic posts in the buffer of the protected bike lanes ----
  (input.buffers ?? []).forEach((line, n) => {
    const len = lengthOf(line);
    for (let s = 3, k = 0; s < len - 2; s += 7.5, k++) {
      const m = at(line, s);
      items.push({ id: `flex:${n}.${k}`, kind: 'flex', x: m.x, z: m.z, up: 0, foot: [m.x, m.z], yaw: 0 });
    }
  });
  return items;
}
