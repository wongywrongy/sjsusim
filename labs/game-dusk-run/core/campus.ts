/**
 * The playing field, built from the real map: where the lamps stand, which buildings they wake, what is lawn.
 * Pure TypeScript (no three.js, no DOM): the browser and the test bots build exactly the same field.
 *
 * Lamps. The map has 35 street_lamp points. Nine of them line Paseo de San Antonio in a row that ends at 4th Street,
 * and one stands at the campus gate: those ten are used exactly where they are and open the game. Ten more are on the
 * garage roofs (scenery here). Everything else on campus is unmapped, so lamps are laid along real footpaths.
 */
import type { AreaFeature, BuildingEntry, PathFeature, PointFeature, XZ } from '../../../shared/types';
import { type CollisionWorld, pointInRing } from '../../../src/player/collision';
import { type PathGraph, buildGraph, polylineLength, trace } from './graph';

export interface Lamp {
  x: number;
  z: number;
  /** Index into RUNS, or -1 for a lamp taken from the map. */
  run: number;
  /** OSM id for a mapped lamp. */
  osm: string | null;
}

/** A building (or a group) that wakes when enough of the lamps around it are lit. */
export interface Block {
  ids: string[];
  name: string;
  x: number;
  z: number;
  lamps: number[];
  need: number;
  /** One of the quarters that must be joined before Tower Hall answers. */
  quarter: boolean;
}

export interface Field {
  lamps: Lamp[];
  blocks: Block[];
  quarters: number[];
  /** lamp index -> block indices */
  blocksOf: number[][];
  roofLamps: { x: number; z: number; building: string }[];
  start: { x: number; z: number; yaw: number };
  tower: { id: string; x: number; z: number; ring: XZ[] };
  runs: { name: string; line: XZ[]; length: number }[];
  graph: PathGraph;
  /** The main campus outline. */
  outline: XZ[];
  /** 0 = paving or bare ground, 1 = lawn. */
  lawnAt(x: number, z: number): number;
}

export const TOWER_HALL = 'w25774628';

/** Lamp runs as rough points; `trace` snaps them to the real footpaths. `side` is how far off the centre lamps stand. */
export const RUNS: { name: string; via: XZ[]; gap: number; side: number }[] = [
  { name: 'Washington Square walk', via: [[-88, 145], [-58, 128], [-29, 104]], gap: 21, side: 2 },
  { name: 'Library walk', via: [[-23, 99], [-55, 47], [-69, 24], [-84, 0], [-106, -36]], gap: 22, side: 2 },
  { name: 'North lawn', via: [[-106, -36], [-52, -68], [-36, -78], [5, -102]], gap: 23, side: 2 },
  { name: 'Clark Hall corner', via: [[15, -107], [93, -152], [116, -113]], gap: 23, side: 2 },
  { name: 'Union north side', via: [[120, -106], [193, -160], [231, -183], [271, -208], [303, -226]], gap: 23, side: 1.6 },
  { name: '7th Street paseo, north', via: [[124, -91], [148, -50], [174, -6], [203, 45], [213, 63]], gap: 22, side: 4.6 },
  { name: 'Union south side', via: [[160, -57], [211, -87], [272, -122], [323, -151]], gap: 23, side: 1.6 },
  { name: '9th Street, north', via: [[303, -226], [326, -189], [366, -124], [394, -79], [414, -42]], gap: 22, side: 4.4 },
  { name: '9th Street, south', via: [[423, -25], [442, 6], [460, 36], [474, 60]], gap: 22, side: 4.4 },
  { name: 'San Carlos, east', via: [[388, -21], [365, -7], [308, 27], [258, 57], [238, 68]], gap: 22, side: 4.6 },
  { name: 'Old San Carlos Street', via: [[450, 58], [417, 79], [368, 108], [283, 160]], gap: 24, side: 2.6 },
  { name: '7th Street paseo, south', via: [[263, 147], [244, 109], [238, 84]], gap: 22, side: 3.4 },
  { name: 'San Carlos, west', via: [[206, 75], [173, 94], [135, 118], [71, 155], [22, 185], [-12, 205], [-45, 224]], gap: 22, side: 4.6 },
  { name: 'Duncan Hall loop', via: [[35, 206], [51, 257], [129, 229], [172, 204], [256, 156]], gap: 24, side: 2 },
  { name: 'Uchida Hall cut', via: [[22, 185], [-2, 142], [-10, 133], [-29, 104]], gap: 24, side: 1.8 },
  { name: 'Bentel lane', via: [[16, 77], [32, 69], [75, 43], [125, 41], [159, 21], [174, -6]], gap: 23, side: 1.8 },
  { name: 'Statue lawn', via: [[41, 2], [33, -13], [33, -47], [73, -61], [79, -48], [87, -10], [41, 2]], gap: 25, side: 2 },
  { name: 'Tower Lawn path', via: [[-93, -14], [-59, -33], [-7, -28]], gap: 24, side: 1.8 },
];

/**
 * The twelve quarters. Together they cover every district, so the whole campus has to be joined, but each needs only
 * part of its lamps: nobody has to hunt for the last one, and a good rider can choose what to leave out.
 */
const QUARTERS: { name: string; ids: string[]; need: number }[] = [
  { name: 'Washington Square', ids: ['w25774768', 'w467837309'], need: 5 },
  { name: 'King Library', ids: ['w25774796', 'w25774784'], need: 4 },
  { name: 'Clark Hall', ids: ['w411542659', 'w25774774', 'w25774770'], need: 7 },
  { name: 'Engineering', ids: ['r22601'], need: 5 },
  { name: 'Student Union', ids: ['w25774831'], need: 11 },
  { name: 'Business Tower', ids: ['w25774833', 'w25774691', 'w411543435', 'w25774737'], need: 7 },
  { name: 'Event Center', ids: ['w25774723', 'w973338163'], need: 8 },
  { name: 'Campus Village', ids: ['w25774740', 'w25774741', 'w25774742', 'w594034896', 'w1078136776'], need: 7 },
  { name: 'Joe West and Washburn', ids: ['w25774755', 'r10631685', 'w25774754', 'w1020998411', 'w1078136777'], need: 5 },
  { name: 'Duncan Hall', ids: ['w25774763', 'w1078071070', 'w25774678'], need: 7 },
  { name: 'Spartan Complex', ids: ['r7974256', 'r22496'], need: 9 },
  { name: 'Statue lawn', ids: ['w25774674', 'w25774647', 'w25774806'], need: 9 },
];

/** Lamps this close to a building's outline belong to it. */
const REACH = 30;

function distToRings(rings: XZ[][], x: number, z: number): number {
  let best = Infinity;
  for (const ring of rings) {
    for (let i = 0; i < ring.length; i++) {
      const [ax, az] = ring[i]!;
      const [bx, bz] = ring[(i + 1) % ring.length]!;
      const ex = bx - ax;
      const ez = bz - az;
      const l2 = ex * ex + ez * ez || 1e-9;
      const t = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / l2));
      best = Math.min(best, Math.hypot(ax + ex * t - x, az + ez * t - z));
    }
  }
  return best;
}

/** Lamps along a polyline: one every `gap` meters, alternating sides on wide promenades. */
function layRun(line: XZ[], gap: number, side: number, run: number, col: CollisionWorld, lamps: Lamp[]): void {
  const total = polylineLength(line);
  const n = Math.max(1, Math.round(total / gap));
  const step = total / n;
  let flip = 1;
  for (let k = 0; k <= n; k++) {
    let want = k * step;
    let i = 1;
    while (i < line.length - 1 && want > segLen(line, i)) want -= segLen(line, i++);
    const [ax, az] = line[i - 1]!;
    const [bx, bz] = line[i]!;
    const len = segLen(line, i) || 1;
    const t = Math.min(1, want / len);
    const nx = -(bz - az) / len;
    const nz = (bx - ax) / len;
    const px = ax + (bx - ax) * t;
    const pz = az + (bz - az) * t;
    // Preferred side first; then the other one; then closer in.
    let placed = false;
    for (const [s, o] of [[flip, side], [-flip, side], [flip, side * 0.5], [-flip, side * 0.5]] as const) {
      const x = px + nx * s * o;
      const z = pz + nz * s * o;
      if (!col.isFree(x, z, 0.9)) continue;
      if (lamps.some((l) => Math.hypot(l.x - x, l.z - z) < gap * 0.62)) break;
      lamps.push({ x: Math.round(x * 100) / 100, z: Math.round(z * 100) / 100, run, osm: null });
      placed = true;
      break;
    }
    if (placed) flip = -flip;
  }
}

const segLen = (line: XZ[], i: number) => Math.hypot(line[i]![0] - line[i - 1]![0], line[i]![1] - line[i - 1]![1]);

export function buildField(data: { paths: PathFeature[]; points: PointFeature[]; areas: AreaFeature[]; buildings: BuildingEntry[]; collision: CollisionWorld }): Field {
  const { paths, points, areas, buildings, collision: col } = data;
  const graph = buildGraph(paths, col, { minX: -300, maxX: 640, minZ: -420, maxZ: 440 });

  // ---------- lamps ----------
  const lamps: Lamp[] = [];
  const mapped = points.filter((p) => p.kind === 'street_lamp');
  const runway = mapped.filter((p) => p.x > -210 && p.x < -80 && p.z > 140 && p.z < 185).sort((a, b) => a.x - b.x);
  for (const p of runway) lamps.push({ x: p.x, z: p.z, run: -1, osm: p.id });
  const roofLamps = mapped.map((p) => ({ x: p.x, z: p.z, building: col.solidAt(p.x, p.z) })).filter((p): p is { x: number; z: number; building: string } => p.building !== null);

  const runs = RUNS.map((r) => {
    const line = trace(graph, r.via);
    return { name: r.name, line, length: polylineLength(line) };
  });
  RUNS.forEach((r, i) => layRun(runs[i]!.line, r.gap, r.side, i, col, lamps));

  // ---------- buildings the lamps wake ----------
  const byId = new Map(buildings.map((b) => [b.id, b]));
  const blocks: Block[] = [];
  const add = (name: string, ids: string[], need = 0) => {
    const entries = ids.map((id) => byId.get(id)).filter((e): e is BuildingEntry => !!e);
    if (entries.length === 0) return;
    const rings = entries.flatMap((e) => e.footprint.map((p) => p.outer));
    const own: number[] = [];
    lamps.forEach((l, i) => {
      if (distToRings(rings, l.x, l.z) < REACH) own.push(i);
    });
    if (own.length === 0) return;
    // Never ask for more than three quarters of what stands there, whatever the map does to the lamps.
    const wanted = need ? Math.min(need, Math.ceil(own.length * 0.75)) : Math.ceil(own.length * 0.5);
    blocks.push({ ids: entries.map((e) => e.id), name, x: entries[0]!.anchor[0], z: entries[0]!.anchor[2], lamps: own, need: Math.max(1, wanted), quarter: need > 0 });
  };
  for (const q of QUARTERS) add(q.name, q.ids, q.need);
  const taken = new Set(QUARTERS.flatMap((q) => q.ids));
  for (const b of buildings) if (b.campus && b.id !== TOWER_HALL && !taken.has(b.id) && b.collision.type !== 'none') add(b.name ?? b.id, [b.id]);
  const blocksOf: number[][] = lamps.map(() => []);
  blocks.forEach((b, i) => b.lamps.forEach((l) => blocksOf[l]!.push(i)));

  // ---------- lawns, one bit per meter ----------
  const minX = -300;
  const minZ = -420;
  const w = 940;
  const d = 860;
  const grid = new Uint8Array(w * d);
  const paint = (ring: XZ[], v: number) => {
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (const [x, z] of ring) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
    for (let iz = Math.max(0, Math.floor(z0 - minZ)); iz <= Math.min(d - 1, Math.ceil(z1 - minZ)); iz++)
      for (let ix = Math.max(0, Math.floor(x0 - minX)); ix <= Math.min(w - 1, Math.ceil(x1 - minX)); ix++)
        if (pointInRing(ring, minX + ix + 0.5, minZ + iz + 0.5)) grid[iz * w + ix] = v;
  };
  for (const a of areas) if (!a.line && (a.kind === 'grass' || a.kind === 'garden' || a.kind === 'park')) paint(a.polygon.outer, 1);
  for (const p of paths) {
    const r = p.width / 2 + 0.7;
    for (let i = 1; i < p.points.length; i++) {
      const [ax, az] = p.points[i - 1]!;
      const [bx, bz] = p.points[i]!;
      const len = Math.hypot(bx - ax, bz - az);
      if (len < 1e-6 || Math.max(ax, bx) < minX || Math.min(ax, bx) > minX + w || Math.max(az, bz) < minZ || Math.min(az, bz) > minZ + d) continue;
      const nx = (-(bz - az) / len) * r;
      const nz = ((bx - ax) / len) * r;
      paint([[ax + nx, az + nz], [bx + nx, bz + nz], [bx - nx, bz - nz], [ax - nx, az - nz]], 0);
    }
  }

  // ---------- start: rolling up to the first mapped lamp, facing down the row ----------
  const first = runway[0] ?? { x: -204, z: 179 };
  const second = runway[1] ?? { x: -195, z: 174 };
  const dx = second.x - first.x;
  const dz = second.z - first.z;
  const l = Math.hypot(dx, dz);
  const start = { x: first.x - (dx / l) * 13 - (dz / l) * -2.6, z: first.z - (dz / l) * 13 - (dx / l) * 2.6, yaw: Math.atan2(dx, -dz) };
  const towerEntry = byId.get(TOWER_HALL);

  return {
    lamps,
    blocks,
    quarters: blocks.flatMap((b, i) => (b.quarter ? [i] : [])),
    blocksOf,
    roofLamps,
    start,
    // The tower itself is the west tip of the building; the footprint is used to feel for its walls.
    tower: { id: TOWER_HALL, x: -23, z: -6, ring: towerEntry?.footprint[0]?.outer ?? [[-28, -8], [-17, -8], [-17, 2], [-28, 2]] },
    runs,
    graph,
    outline: areas.find((a) => a.kind === 'campus')?.polygon.outer ?? [],
    lawnAt(x, z) {
      const ix = Math.floor(x - minX);
      const iz = Math.floor(z - minZ);
      return ix < 0 || iz < 0 || ix >= w || iz >= d ? 0 : grid[iz * w + ix]!;
    },
  };
}

export { distToRings };
