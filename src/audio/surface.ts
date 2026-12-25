/**
 * What the player's feet or wheels are on, from the map data alone (paths.json, areas.json). Pure.
 *
 * In the game the drawn ground answers first (src/nature, see `surfaceFromGround`), so what you hear is what you see.
 * This lookup covers the time before that ground exists, runs without it, and the offline checks.
 */
import type { AreaFeature, PathFeature, Polygon } from '../../shared/types';
import { Buckets, closestOnSegment, insidePolygon } from './geometry';
import type { Surface } from './types';

/** highway=* values that carry general traffic. */
export const STREET_KINDS: ReadonlySet<string> = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'road']);

/** Not at ground level outdoors: a corridor or a tunnel says nothing about the ground above it. */
function hidden(tags: Record<string, string>): boolean {
  return tags.indoor === 'yes' || (tags.tunnel ?? 'no') !== 'no' || (tags.bridge ?? 'no') !== 'no' || (tags.level ?? '0') !== '0' || (tags.layer ?? '0') !== '0';
}

/** OSM surface=* to what it sounds like, or null when it does not say. */
export function surfaceFromTag(tag: string | undefined): Surface | null {
  if (!tag) return null;
  if (/^asphalt|^chipseal|^acrylic|^tartan/.test(tag)) return 'asphalt';
  if (/^concrete|^cement/.test(tag)) return 'concrete';
  if (/^paving_stones|^sett|^brick|^cobblestone|^tiles/.test(tag)) return 'paving';
  if (/^grass|^artificial_turf/.test(tag)) return 'grass';
  if (/^(woodchips|mulch|dirt|earth|ground|mud|sand|gravel|fine_gravel|compacted|unpaved|pebblestone|soil)/.test(tag)) return 'dirt';
  return null;
}

/** The surface of a path. "paved" only says it is hard, so the kind of path decides. */
export function pathSurface(p: PathFeature): Surface {
  if (STREET_KINDS.has(p.kind)) return surfaceFromTag(p.surface) ?? 'asphalt';
  const tagged = surfaceFromTag(p.surface);
  if (tagged) return tagged;
  return p.kind === 'service' || p.kind === 'cycleway' ? 'asphalt' : 'concrete';
}

function areaSurface(a: AreaFeature): Surface | null {
  const tagged = surfaceFromTag(a.tags.surface);
  switch (a.kind) {
    case 'grass':
      return 'grass';
    case 'garden':
      return 'dirt';
    case 'parking':
      return tagged ?? 'asphalt';
    case 'pitch':
      return tagged ?? (/soccer|football|softball|baseball/.test(a.tags.sport ?? '') ? 'grass' : 'asphalt');
    case 'pedestrian':
    case 'outdoor_seating':
      return tagged ?? 'concrete';
    case 'playground':
      return tagged ?? 'dirt';
    default:
      return null;
  }
}

/** Who wins where things overlap: a street over a crosswalk, a walk over the lawn it crosses. */
const RANK_STREET = 5;
const RANK_SERVICE = 4;
const RANK_WALK = 3;
const RANK_AREA = 1;

interface Shape {
  rank: number;
  surface: Surface;
  /** Smaller wins within a rank: the square meters of an area, 0 for paths. */
  size: number;
  points?: readonly (readonly [number, number])[];
  half?: number;
  polygon?: Polygon;
}

export class SurfaceMap {
  private readonly shapes: Shape[] = [];
  /** Path segments and areas share one bucket grid: `shape * 1024 + segment`. */
  private readonly buckets = new Buckets(16);
  private readonly near: [number, number] = [0, 0];

  constructor(paths: readonly PathFeature[], areas: readonly AreaFeature[]) {
    for (const p of paths) {
      if (hidden(p.tags) || p.kind === 'corridor' || p.kind === 'elevator') continue;
      const street = STREET_KINDS.has(p.kind);
      const half = Math.max(0.75, p.width / 2);
      const shape = this.shapes.push({ rank: street ? RANK_STREET : p.kind === 'service' ? RANK_SERVICE : RANK_WALK, surface: pathSurface(p), size: 0, points: p.points, half }) - 1;
      for (let i = 1; i < p.points.length && i < 1024; i++) {
        const [ax, az] = p.points[i - 1]!;
        const [bx, bz] = p.points[i]!;
        this.buckets.add(shape * 1024 + i, Math.min(ax, bx) - half, Math.min(az, bz) - half, Math.max(ax, bx) + half, Math.max(az, bz) + half);
      }
    }
    for (const a of areas) {
      const surface = a.line || hidden(a.tags) ? null : areaSurface(a);
      if (!surface) continue;
      const xs = a.polygon.outer.map((q) => q[0]);
      const zs = a.polygon.outer.map((q) => q[1]);
      const [x0, x1, z0, z1] = [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)];
      const shape = this.shapes.push({ rank: a.kind === 'parking' ? RANK_SERVICE - 1.5 : RANK_AREA, surface, size: (x1 - x0) * (z1 - z0), polygon: a.polygon }) - 1;
      this.buckets.add(shape * 1024, x0, z0, x1, z1);
    }
  }

  /** The surface at a point. Where nothing is mapped it is paved: a city block. */
  at(x: number, z: number): Surface {
    let best: Shape | null = null;
    for (const item of this.buckets.at(x, z)) {
      const shape = this.shapes[Math.floor(item / 1024)]!;
      if (best && (shape.rank < best.rank || (shape.rank === best.rank && shape.size >= best.size))) continue;
      const seg = item % 1024;
      const hit = shape.points
        ? closestOnSegment(x, z, shape.points[seg - 1]![0], shape.points[seg - 1]![1], shape.points[seg]![0], shape.points[seg]![1], this.near) <= shape.half!
        : insidePolygon(x, z, shape.polygon!);
      if (hit) best = shape;
    }
    return best?.surface ?? 'concrete';
  }
}

/**
 * What other tracks call their surfaces, to what they sound like: the drawn ground (src/nature/ground/surfaces.ts) and
 * the bike (src/ride/tuning.ts).
 */
const GROUND: Readonly<Record<string, Surface>> = {
  base: 'dirt',
  mulch: 'dirt',
  dirt: 'dirt',
  lawn: 'grass',
  grass: 'grass',
  concrete: 'concrete',
  plates: 'concrete',
  pavers: 'paving',
  brick: 'paving',
  paving: 'paving',
  asphalt: 'asphalt',
  road: 'asphalt',
  parking: 'asphalt',
  curb: 'concrete',
  slab: 'concrete',
  court: 'asphalt',
  water: 'concrete',
  garden: 'dirt',
  soil: 'dirt',
  steps: 'concrete',
  urban: 'concrete',
  yard: 'grass',
  treeWell: 'dirt',
};

/** Null for a class this file has not met, so the map lookup answers instead. */
export const surfaceFromGround = (name: string | undefined): Surface | null => (name ? (GROUND[name] ?? null) : null);
