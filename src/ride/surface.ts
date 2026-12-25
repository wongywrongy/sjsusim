/**
 * What the wheels are on. Two sources, same answer:
 *   - the drawn ground of the nature track, when it runs: exact to the triangle (`fromDrawnGround`)
 *   - paths.json and areas.json, when it does not: `buildSurfaceMap`, with the same classes in the same order
 * Pure TypeScript.
 */
import type { AreaFeature, PathFeature, XZ } from '../../shared/types';
import type { SurfaceId } from './tuning';

export type SurfaceAt = (x: number, z: number) => SurfaceId;

// ---------- the drawn ground ----------

/** By surface class of src/nature/ground/surfaces.ts, in the order of its ids. surface.test.ts checks the names. */
export const FROM_NATURE: readonly [string, SurfaceId][] = [
  ['base', 'mulch'],
  ['lawn', 'grass'],
  ['concrete', 'concrete'],
  ['plates', 'plates'],
  ['pavers', 'brick'],
  ['asphalt', 'asphalt'],
  ['road', 'asphalt'],
  ['parking', 'asphalt'],
  ['curb', 'concrete'],
  ['slab', 'concrete'],
  ['court', 'court'],
  ['water', 'water'],
  ['garden', 'mulch'],
  ['soil', 'soil'],
  ['steps', 'steps'],
  ['urban', 'concrete'],
  ['yard', 'grass'],
  ['treeWell', 'mulch'],
];

/** The part of nature's GroundQuery that is needed here. */
export interface DrawnGround {
  sample(x: number, z: number, out: { y: number; surf: number; weight: number; nx: number; ny: number; nz: number }): boolean;
}

export function fromDrawnGround(ground: DrawnGround, fallback: SurfaceAt): SurfaceAt {
  const hit = { y: 0, surf: 0, weight: 1, nx: 0, ny: 1, nz: 0 };
  return (x, z) => (ground.sample(x, z, hit) ? (FROM_NATURE[hit.surf]?.[1] ?? 'concrete') : fallback(x, z));
}

// ---------- the map data ----------

const STREET = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'road', 'busway']);
const WALK = new Set(['footway', 'path', 'pedestrian', 'cycleway', 'bridleway', 'track']);
const BRICK = new Set(['paving_stones', 'sett', 'bricks', 'brick', 'cobblestone', 'unhewn_cobblestone', 'paving_stones:lanes']);
const LOOSE = new Set(['compacted', 'unpaved', 'ground', 'dirt', 'earth', 'gravel', 'fine_gravel', 'sand', 'pebblestone', 'mud']);

/** First wins where features overlap. */
const ORDER: SurfaceId[] = ['steps', 'water', 'asphalt', 'brick', 'plates', 'concrete', 'court', 'soil', 'mulch', 'grass'];

const yes = (v: string | undefined) => v !== undefined && v !== 'no';

/** Outdoors, at ground level, and something to roll on. */
function pathSurface(p: PathFeature): SurfaceId | null {
  const t = p.tags;
  if (p.points.length < 2 || yes(t['indoor']) || yes(t['bridge']) || (yes(t['tunnel']) && t['tunnel'] !== 'building_passage')) return null;
  if ((t['level'] !== undefined && Number(t['level']) !== 0) || (t['layer'] !== undefined && Number(t['layer']) !== 0)) return null;
  const s = p.surface ?? t['surface'];
  if (p.kind === 'steps') return 'steps';
  if (STREET.has(p.kind)) return 'asphalt';
  if (p.kind !== 'service' && !WALK.has(p.kind)) return null;
  if (s === 'asphalt') return 'asphalt';
  if (s !== undefined && BRICK.has(s)) return 'brick';
  if (s === 'concrete:plates') return 'plates';
  if (s === 'concrete') return 'concrete';
  if (p.kind === 'service') return 'asphalt';
  if (s === 'woodchips' || s === 'mulch') return 'mulch';
  if (s !== undefined && LOOSE.has(s)) return 'soil';
  if (p.kind === 'pedestrian') return 'plates';
  if (p.kind === 'cycleway' && s === undefined) return 'asphalt';
  return 'concrete';
}

function areaSurface(a: AreaFeature): SurfaceId | null {
  const t = a.tags;
  if (a.line || t['indoor'] !== undefined || t['room'] !== undefined) return null;
  if (t['level'] !== undefined && Number(t['level']) !== 0) return null;
  const s = t['surface'];
  switch (a.kind) {
    case 'grass':
    case 'park':
    case 'village_green':
    case 'recreation_ground':
      return 'grass';
    case 'garden':
    case 'flowerbed':
    case 'playground':
      return 'mulch';
    case 'parking':
      return ['underground', 'multi-storey', 'rooftop'].includes(t['parking'] ?? '') ? null : 'asphalt';
    case 'bicycle_parking':
    case 'scooter_parking':
    case 'bicycle_rental':
    case 'outdoor_seating':
      return 'concrete';
    case 'pedestrian':
      return s !== undefined && BRICK.has(s) ? 'brick' : 'plates';
    case 'pitch':
      return s === 'grass' || t['sport'] === 'soccer' ? 'grass' : 'court';
    case 'pool':
    case 'fountain':
      return 'water';
    case 'schoolyard':
      return 'asphalt';
    case 'scree':
      return 'soil';
    default:
      return null;
  }
}

interface Shape {
  surface: SurfaceId;
  /** A band around a line, or filled rings (even-odd). */
  half: number;
  rings: XZ[][];
}

const CELL = 8;
const key = (ix: number, iz: number) => (ix + 32768) * 65536 + (iz + 32768);

function inRings(rings: XZ[][], x: number, z: number): boolean {
  let inside = false;
  for (const ring of rings) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, zi] = ring[i]!;
      const [xj, zj] = ring[j]!;
      if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
    }
  }
  return inside;
}

function nearLine(line: XZ[], half: number, x: number, z: number): boolean {
  for (let i = 1; i < line.length; i++) {
    const [ax, az] = line[i - 1]!;
    const ex = line[i]![0] - ax;
    const ez = line[i]![1] - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez || 1)));
    if ((x - ax - ex * t) ** 2 + (z - az - ez * t) ** 2 <= half * half) return true;
  }
  return false;
}

/** A lookup over the map data. Unmapped ground is bare earth on campus and pavement in the city around it. */
export function buildSurfaceMap(paths: PathFeature[], areas: AreaFeature[]): SurfaceAt {
  const shapes: Shape[] = [];
  const campus: XZ[][] = [];
  for (const p of paths) {
    const surface = pathSurface(p);
    if (surface) shapes.push({ surface, half: Math.max(0.3, p.width / 2), rings: [p.points] });
  }
  for (const a of areas) {
    const rings = [a.polygon.outer, ...(a.polygon.holes ?? [])];
    if (a.kind === 'campus' && !a.line) campus.push(...rings);
    const surface = areaSurface(a);
    if (surface) shapes.push({ surface, half: 0, rings });
  }
  shapes.sort((a, b) => ORDER.indexOf(a.surface) - ORDER.indexOf(b.surface));

  const cells = new Map<number, number[]>();
  const put = (minX: number, minZ: number, maxX: number, maxZ: number, i: number) => {
    for (let ix = Math.floor(minX / CELL); ix <= Math.floor(maxX / CELL); ix++) {
      for (let iz = Math.floor(minZ / CELL); iz <= Math.floor(maxZ / CELL); iz++) {
        const k = key(ix, iz);
        const list = cells.get(k);
        if (!list) cells.set(k, [i]);
        else if (list[list.length - 1] !== i) list.push(i);
      }
    }
  };
  shapes.forEach((s, i) => {
    if (s.half > 0) {
      const line = s.rings[0]!;
      for (let k = 1; k < line.length; k++) {
        const [ax, az] = line[k - 1]!;
        const [bx, bz] = line[k]!;
        put(Math.min(ax, bx) - s.half, Math.min(az, bz) - s.half, Math.max(ax, bx) + s.half, Math.max(az, bz) + s.half, i);
      }
    } else {
      const xs = s.rings[0]!.map((p) => p[0]);
      const zs = s.rings[0]!.map((p) => p[1]);
      put(Math.min(...xs), Math.min(...zs), Math.max(...xs), Math.max(...zs), i);
    }
  });

  return (x, z) => {
    for (const i of cells.get(key(Math.floor(x / CELL), Math.floor(z / CELL))) ?? []) {
      const s = shapes[i]!;
      if (s.half > 0 ? nearLine(s.rings[0]!, s.half, x, z) : inRings(s.rings, x, z)) return s.surface;
    }
    return campus.length > 0 && inRings(campus, x, z) ? 'soil' : 'concrete';
  };
}
