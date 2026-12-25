/**
 * Where the lamps are and which places they light. Pure TypeScript, no three.js.
 *
 * There are no three.js lights for lamps. One small texture lists every lamp, and for each 8 m square of ground the few
 * lamps that reach it; every material works out their light itself (chunks.ts). A lamp also knows how far it can see in
 * 64 directions, so its light stops at walls. The cost per pixel is the same with 40 lamps or 4000.
 *
 * Campus lamps come from the map and the campus survey, street lights from the city's own list (points.json, kind
 * "street_light"). Where neither has any, lamps are placed by rule along mapped walks and streets and marked
 * `source: 'guess'`; `?lamps=mapped` leaves them out.
 */
import type { AreaFeature, BuildingEntry, PathFeature, PointFeature, Structure, XZ } from '../../shared/types';
import type { Flood } from './floodlights';
import type { RGB } from './atmosphere';
import { type HeightMap, clearDistance, fillLine, sampleGrid } from './heightmap';

export interface Lamp {
  /** OSM id for mapped lamps, "<way id>:<n>" for guessed ones. Stable while the map data is. */
  id: string;
  /** Post-top lantern on a walk, a tall lamp on an arm over a street, a small lamp over a door, a floodlight on a facade. */
  kind: 'path' | 'street' | 'door' | 'flood';
  source: 'map' | 'guess';
  /** The light itself. */
  x: number;
  y: number;
  z: number;
  groundY: number;
  /** Where the post stands (differs from x, z for lamps on an arm). */
  foot: XZ;
  /** Linear color with luminance 1. */
  color: RGB;
  /** Light at 1 m, in scene units (daylight.ts). */
  strength: number;
  /** No light beyond this distance, m. */
  radius: number;
  /** Floodlights: unit vector of the beam and the cosine at which it ends. */
  aim?: [x: number, y: number, z: number, edge: number];
}

export const PATH_LAMP = { height: 3.98, strength: 46, radius: 24, color: [1.3, 0.94, 0.58] as RGB, spacing: 24 };
export const STREET_LAMP = { height: 8.6, strength: 118, radius: 38, color: [1.18, 0.97, 0.72] as RGB, spacing: 42, arm: 1.9 };

const DOOR_LAMP = { height: 2.9, strength: 8.5, radius: 9, color: [1.28, 0.95, 0.6] as RGB };
const FLOOD_COLOR: RGB = [1.3, 0.94, 0.56];

/** From public/data/nav/doors.json. */
export interface Door {
  id: string;
  building: string;
  x: number;
  z: number;
  bearingDeg: number;
  width: number;
}

/** A small warm lamp over the main doors of every building, the widest first and never two side by side; and the floodlights. */
export function buildingLamps(doors: Door[], floods: Flood[], groundAt: (x: number, z: number) => number): Lamp[] {
  const out: Lamp[] = [];
  const lit = new Map<string, XZ[]>();
  for (const d of [...doors].sort((a, b) => b.width - a.width || (a.id < b.id ? -1 : 1))) {
    const list = lit.get(d.building) ?? [];
    lit.set(d.building, list);
    if (list.some((p) => Math.hypot(p[0] - d.x, p[1] - d.z) < 9)) continue;
    list.push([d.x, d.z]);
    const a = (d.bearingDeg * Math.PI) / 180;
    const x = d.x + Math.sin(a) * 0.6;
    const z = d.z - Math.cos(a) * 0.6;
    const g = groundAt(d.x + Math.sin(a) * 1.5, d.z - Math.cos(a) * 1.5);
    out.push({ id: `${d.id}:lamp`, source: 'guess', kind: 'door', x, y: g + DOOR_LAMP.height, z, groundY: g, foot: [x, z], color: DOOR_LAMP.color, strength: DOOR_LAMP.strength, radius: DOOR_LAMP.radius });
  }
  for (const f of floods) {
    const g = groundAt(f.at[0], f.at[2]);
    const v = [f.toward[0] - f.at[0], f.toward[1] - f.at[1], f.toward[2] - f.at[2]] as const;
    const l = Math.hypot(...v);
    out.push({
      id: f.id, source: 'guess', kind: 'flood', x: f.at[0], y: g + f.at[1], z: f.at[2], groundY: g, foot: [f.at[0], f.at[2]], color: f.color ?? FLOOD_COLOR, strength: f.strength, radius: f.radius,
      aim: [v[0] / l, v[1] / l, v[2] / l, f.edge],
    });
  }
  return out;
}

const WALKS = new Set(['footway', 'pedestrian', 'path']);
const STREETS = new Set(['primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'secondary_link', 'primary_link']);

/** A list that answers "is there already one within r meters?" quickly. */
class Spread {
  private readonly cells = new Map<string, XZ[]>();
  constructor(private readonly size: number) {}
  add(x: number, z: number): void {
    const k = `${Math.floor(x / this.size)},${Math.floor(z / this.size)}`;
    const list = this.cells.get(k);
    if (list) list.push([x, z]);
    else this.cells.set(k, [[x, z]]);
  }
  near(x: number, z: number, r: number): boolean {
    const n = Math.ceil(r / this.size);
    const cx = Math.floor(x / this.size);
    const cz = Math.floor(z / this.size);
    for (let i = -n; i <= n; i++) {
      for (let j = -n; j <= n; j++) {
        for (const p of this.cells.get(`${cx + i},${cz + j}`) ?? []) if ((p[0] - x) ** 2 + (p[1] - z) ** 2 < r * r) return true;
      }
    }
    return false;
  }
}

function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

/** Points along a polyline at equal steps, with the direction there. */
function along(points: XZ[], spacing: number): { x: number; z: number; dx: number; dz: number }[] {
  let total = 0;
  for (let i = 0; i + 1 < points.length; i++) total += Math.hypot(points[i + 1]![0] - points[i]![0], points[i + 1]![1] - points[i]![1]);
  const n = Math.round(total / spacing);
  if (n < 1) return [];
  const step = total / n;
  const out: { x: number; z: number; dx: number; dz: number }[] = [];
  let next = step / 2;
  let done = 0;
  for (let i = 0; i + 1 < points.length; i++) {
    const [ax, az] = points[i]!;
    const [bx, bz] = points[i + 1]!;
    const len = Math.hypot(bx - ax, bz - az);
    while (len > 0 && next <= done + len) {
      const t = (next - done) / len;
      out.push({ x: ax + (bx - ax) * t, z: az + (bz - az) * t, dx: (bx - ax) / len, dz: (bz - az) / len });
      next += step;
    }
    done += len;
  }
  return out;
}

/** Squared distance from a point to a line between two points. */
function lineDistance2(x: number, z: number, ax: number, az: number, bx: number, bz: number): number {
  const dx = bx - ax;
  const dz = bz - az;
  const l2 = dx * dx + dz * dz;
  const t = l2 > 0 ? Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / l2)) : 0;
  return (x - ax - t * dx) ** 2 + (z - az - t * dz) ** 2;
}

/**
 * Where nothing may be put by rule: building outlines (their courtyards are fine) and everything in structures.json
 * (stairs, terraces, ramps, railings, solid blocks), each with a margin. Exact outlines; the height map is too coarse for a stair.
 */
export function builtUp(buildings: Pick<BuildingEntry, 'footprint'>[], structures: Pick<Structure, 'floors' | 'walls' | 'blocks'>[], margin = 0.5): (x: number, z: number) => boolean {
  const shapes: { rings: XZ[][]; solid: boolean }[] = [];
  for (const b of buildings) for (const p of b.footprint) shapes.push({ rings: [p.outer, ...(p.holes ?? [])], solid: true });
  for (const s of structures) {
    for (const f of [...s.floors, ...s.blocks]) shapes.push({ rings: [f.ring], solid: true });
    for (const w of s.walls) shapes.push({ rings: [[[w[0], w[1]], [w[2], w[3]]]], solid: false });
  }
  const boxes = shapes.map(({ rings }) => {
    const xs = rings[0]!.map((p) => p[0]);
    const zs = rings[0]!.map((p) => p[1]);
    return [Math.min(...xs) - margin, Math.min(...zs) - margin, Math.max(...xs) + margin, Math.max(...zs) + margin] as const;
  });
  return (x, z) =>
    shapes.some(({ rings, solid }, n) => {
      const b = boxes[n]!;
      if (x < b[0] || z < b[1] || x > b[2] || z > b[3]) return false;
      let inside = false;
      for (const ring of rings) {
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
          const [ax, az] = ring[j]!;
          const [bx, bz] = ring[i]!;
          if (lineDistance2(x, z, ax, az, bx, bz) < margin * margin) return true;
          if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) inside = !inside;
        }
      }
      return solid && inside;
    });
}

export interface LampSources {
  /** Mapped lamps: id and position of the light. */
  mapped: { id: string; x: number; y: number; z: number; groundY: number }[];
  /** The city's street lights: points of kind "street_light", standing at the foot of the pole. */
  streetLights?: PointFeature[];
  paths: PathFeature[];
  areas: AreaFeature[];
  map: HeightMap;
  groundAt(x: number, z: number): number;
  /** Add lamps by rule where none are mapped. */
  guess: boolean;
  /** Where no post may be put by rule, see builtUp(). */
  taken?(x: number, z: number): boolean;
}

const pathLamp = (id: string, source: Lamp['source'], x: number, y: number, z: number, groundY: number): Lamp => ({
  id, source, kind: 'path', x, y, z, groundY, foot: [x, z], color: PATH_LAMP.color, strength: PATH_LAMP.strength, radius: PATH_LAMP.radius,
});

/** No street lamp by rule this close to one of the city's: there the city's list is complete, gaps and all. */
const CITY_REACH = 100;
/** Lumens of an ordinary street light in the city's list; brighter and weaker ones follow, within reason. */
const USUAL_LUMENS = 13000;

/** One light of the city's list, with its own height, arm and brightness. Without a bearing the arm reaches for the nearest street. */
function cityLight(p: PointFeature, streets: PathFeature[], groundAt: LampSources['groundAt']): Lamp {
  const tag = (k: string, or: number) => {
    const v = Number.parseFloat(p.tags[k] ?? '');
    return Number.isFinite(v) ? v : or;
  };
  const height = Math.max(4, tag('height', STREET_LAMP.height));
  const arm = Math.max(0.3, tag('arm', STREET_LAMP.arm));
  let a = (tag('bearing', Number.NaN) * Math.PI) / 180;
  if (Number.isNaN(a)) {
    a = 0;
    let best = Infinity;
    for (const s of streets) {
      for (let i = 0; i + 1 < s.points.length; i++) {
        const [ax, az] = s.points[i]!;
        const dx = s.points[i + 1]![0] - ax;
        const dz = s.points[i + 1]![1] - az;
        const t = Math.max(0, Math.min(1, ((p.x - ax) * dx + (p.z - az) * dz) / (dx * dx + dz * dz || 1)));
        const vx = ax + t * dx - p.x;
        const vz = az + t * dz - p.z;
        if (vx * vx + vz * vz < best) {
          best = vx * vx + vz * vz;
          a = Math.atan2(vx, -vz);
        }
      }
    }
  }
  const g = groundAt(p.x, p.z);
  const strength = STREET_LAMP.strength * Math.max(0.6, Math.min(1.5, tag('lumens', USUAL_LUMENS) / USUAL_LUMENS));
  return { id: p.id, source: 'map', kind: 'street', x: p.x + Math.sin(a) * arm, y: g + height, z: p.z - Math.cos(a) * arm, groundY: g, foot: [p.x, p.z], color: STREET_LAMP.color, strength, radius: STREET_LAMP.radius };
}

export function placeLamps(o: LampSources): Lamp[] {
  const { map } = o;
  const lamps = o.mapped.map((l) => pathLamp(l.id, 'map', l.x, l.y, l.z, l.groundY));
  const streets = o.paths.filter((p) => STREETS.has(p.kind)).sort((a, b) => b.width - a.width || (a.id < b.id ? -1 : 1));
  const city = new Spread(CITY_REACH);
  for (const p of o.streetLights ?? []) {
    lamps.push(cityLight(p, streets, o.groundAt));
    city.add(p.x, p.z);
  }
  if (!o.guess) return lamps;

  const taken = new Spread(25);
  for (const l of lamps) taken.add(l.foot[0], l.foot[1]);
  // Where a post must not stand: carriageways, walks, buildings and right beside them.
  const busy = new Uint8Array(map.width * map.depth);
  for (const p of o.paths) {
    const walk = WALKS.has(p.kind) || p.kind === 'steps' || p.kind === 'cycleway';
    if (!walk && !STREETS.has(p.kind) && p.kind !== 'service') continue;
    fillLine(map, p.points, Math.max(p.width / 2 - 0.1, map.cell * 0.5), (i) => {
      busy[i] = Math.max(busy[i]!, walk ? 1 : 2);
    });
  }
  const at = (x: number, z: number) => {
    const ix = Math.floor((x - map.minX) / map.cell);
    const iz = Math.floor((z - map.minZ) / map.cell);
    return ix < 0 || iz < 0 || ix >= map.width || iz >= map.depth ? -1 : iz * map.width + ix;
  };
  const free = (x: number, z: number, walkOk: boolean) => {
    const i = at(x, z);
    if (i < 0 || busy[i]! > (walkOk ? 1 : 0) || o.taken?.(x, z)) return false;
    for (const [dx, dz] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
      if (sampleGrid(map, map.solid, x + dx * 0.9, z + dz * 0.9) - sampleGrid(map, map.ground, x + dx * 0.9, z + dz * 0.9) > 0.6) return false;
    }
    return true;
  };

  // Walks through campus and parks. Sidewalks and crossings get their light from the street.
  const walks = o.paths
    .filter((p) => WALKS.has(p.kind) && !['sidewalk', 'crossing', 'traffic_island', 'access_aisle'].includes(p.tags.footway ?? ''))
    .sort((a, b) => b.width - a.width || (a.id < b.id ? -1 : 1));
  for (const p of walks) {
    let side = hash(p.id) & 1 ? 1 : -1;
    along(p.points, PATH_LAMP.spacing).forEach((q, n) => {
      for (const s of [side, -side]) {
        const off = p.width / 2 + 0.55;
        const x = q.x - q.dz * off * s;
        const z = q.z + q.dx * off * s;
        if (!free(x, z, false) || taken.near(x, z, 17)) continue;
        const g = o.groundAt(x, z);
        lamps.push(pathLamp(`${p.id}:${n}`, 'guess', x, g + PATH_LAMP.height, z, g));
        taken.add(x, z);
        side = -s;
        break;
      }
    });
  }

  for (const p of streets) {
    let side = hash(p.id) & 1 ? 1 : -1;
    along(p.points, STREET_LAMP.spacing).forEach((q, n) => {
      for (const s of [side, -side]) {
        const off = p.width / 2 + 0.7;
        const nx = -q.dz * s;
        const nz = q.dx * s;
        const x = q.x + nx * off;
        const z = q.z + nz * off;
        if (city.near(x, z, CITY_REACH) || !free(x, z, true) || taken.near(x, z, 24)) continue;
        const g = o.groundAt(x, z);
        lamps.push({
          id: `${p.id}:${n}`, source: 'guess', kind: 'street', x: x - nx * STREET_LAMP.arm, y: g + STREET_LAMP.height, z: z - nz * STREET_LAMP.arm, groundY: g, foot: [x, z],
          color: STREET_LAMP.color, strength: STREET_LAMP.strength, radius: STREET_LAMP.radius,
        });
        taken.add(x, z);
        side = -s;
        break;
      }
    });
  }
  return lamps;
}

// ---------- the texture ----------

export const LAMP_CELL = 8;
/** Directions in the reach table. */
const TURNS = 64;

export interface LampTable {
  /** RGBA32F, `width` x `height`. Layout: chunks.ts reads it, uniforms.ts names the slots. */
  data: Float32Array<ArrayBuffer>;
  width: number;
  height: number;
  minX: number;
  minZ: number;
  columns: number;
  rows: number;
  /** Rows where the list of lamps and the reach table start. */
  listRow: number;
  reachRow: number;
  /** Lamps that would reach the fullest cell at their full radius. */
  most: number;
}

/** `perPoint`: how many lamps the shader looks at for one point (options.ts, `lamps`). */
export function lampTable(lamps: Lamp[], map: HeightMap, perPoint = 8): LampTable {
  const columns = Math.ceil((map.width * map.cell) / LAMP_CELL);
  const rows = Math.ceil((map.depth * map.cell) / LAMP_CELL);
  const width = Math.max(32, columns * 2);
  const listRow = rows;
  const reachRow = listRow + Math.max(1, Math.ceil((lamps.length * 2) / width));
  const height = reachRow + Math.max(1, Math.ceil((lamps.length * (TURNS / 4)) / width));
  const data = new Float32Array(width * height * 4);

  let cells: { i: number; e: number; near: number }[][] = [];
  const radius = lamps.map((l) => l.radius);
  const fill = () => {
    cells = Array.from({ length: columns * rows }, () => []);
    lamps.forEach((l, i) => {
      const reach = radius[i]!;
      const c0 = Math.max(0, Math.floor((l.x - reach - map.minX) / LAMP_CELL));
      const c1 = Math.min(columns - 1, Math.floor((l.x + reach - map.minX) / LAMP_CELL));
      const r0 = Math.max(0, Math.floor((l.z - reach - map.minZ) / LAMP_CELL));
      const r1 = Math.min(rows - 1, Math.floor((l.z + reach - map.minZ) / LAMP_CELL));
      const h = l.y - l.groundY;
      for (let r = r0; r <= r1; r++) {
        for (let c = c0; c <= c1; c++) {
          // Nearest point of the cell to the lamp decides whether the lamp is listed and how high.
          const x0 = map.minX + c * LAMP_CELL;
          const z0 = map.minZ + r * LAMP_CELL;
          const dx = Math.max(x0 - l.x, 0, l.x - x0 - LAMP_CELL);
          const dz = Math.max(z0 - l.z, 0, l.z - z0 - LAMP_CELL);
          const d2 = dx * dx + dz * dz + 0.25 * h * h;
          if (d2 >= reach * reach) continue;
          // Nothing behind a floodlight.
          if (l.aim && (x0 + LAMP_CELL / 2 - l.x) * l.aim[0] + (z0 + LAMP_CELL / 2 - l.z) * l.aim[2] < -LAMP_CELL * 0.4) continue;
          cells[r * columns + c]!.push({ i, e: (l.strength * (1 - (d2 / reach ** 2) ** 2) ** 2) / (d2 + 3.5), near: Math.sqrt(d2) });
        }
      }
    });
    for (const list of cells) list.sort((a, b) => b.e - a.e);
  };
  fill();
  const most = cells.reduce((n, list) => Math.max(n, list.length), 0);
  // A lamp that is one too many somewhere must not stop at the border of the cell, which would draw a line on the road. It
  // gets a shorter reach instead and fades out before it comes there; never less than half, or lamps would lose their pool.
  for (let pass = 0; pass < 6; pass++) {
    let changed = false;
    for (const list of cells) {
      if (list.length <= perPoint) continue;
      const seen = 0.03 * list.reduce((sum, q) => sum + q.e, 0);
      for (const { i, e, near } of list.slice(perPoint)) {
        if (e < seen) break; // nobody will miss it
        const l = lamps[i]!;
        const to = Math.max(l.radius * 0.5, near);
        if (l.aim || to >= radius[i]! - 0.01) continue;
        radius[i] = to;
        changed = true;
      }
    }
    if (!changed) break;
    fill();
  }

  lamps.forEach((l, i) => {
    const h = l.y - l.groundY;
    const at = (listRow * width + i * 2) * 4;
    // A negative radius says floodlight: its row in the reach table holds the beam instead.
    data.set([l.x, l.y, l.z, l.strength, l.color[0], l.color[1], l.color[2], l.aim ? -radius[i]! : radius[i]!], at);
    // How far the light gets before a building stops it, along rays that fall to half the lamp's height at its limit.
    const row = (reachRow * width + i * (TURNS / 4)) * 4;
    if (l.aim || l.kind === 'door') {
      // Too close to its wall for the coarse height map to know which side it is on, and too weak to need walls.
      data.fill(l.radius + 4, row, row + TURNS);
      if (l.aim) data.set(l.aim, row);
      return;
    }
    for (let t = 0; t < TURNS; t++) {
      const a = ((t + 0.5) / TURNS) * Math.PI * 2;
      const reach = clearDistance(map, l.x, l.y - 0.4, l.z, Math.cos(a), (-0.5 * h) / l.radius, Math.sin(a), l.radius, 0.4);
      data[row + t] = reach >= l.radius ? l.radius + 4 : reach + 0.35 * map.cell;
    }
  });
  cells.forEach((list, n) => {
    if (!list.length) return;
    const r = Math.floor(n / columns);
    const c = n % columns;
    for (let k = 0; k < Math.min(8, list.length); k++) data[(r * width + c * 2) * 4 + k] = list[k]!.i + 1;
  });
  return { data, width, height, minX: map.minX, minZ: map.minZ, columns, rows, listRow, reachRow, most };
}
