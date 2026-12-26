/**
 * Layers -> a partition of the world: every point ends up in exactly one surface class.
 *
 * 1. Walk the layers in priority order; each keeps only what no earlier layer covers.
 * 2. Cut tree wells out of paving and lawn.
 * 3. Split lawns into an edge band and an interior, so the shader can thin the grass at the edge.
 * 4. Clip everything to the drape cells (drape.ts), so triangles follow the terrain and stay
 *    inside their chunk.
 * 5. Make the result conforming: where one polygon has a vertex on another polygon's edge, the
 *    edge gets that vertex too. Without this, draped neighbours open hairline cracks.
 */
import { ClipType, EndType, FillRule, JoinType, PolyTree64, areaPaths, booleanOpWithPolyTree, difference, inflatePaths, intersect, rectClip, union, type Path64, type PolyPath64, type Paths64, type Rect64 } from 'clipper2-ts';
import { SCALE, type Bounds, type Classified } from './classify';
import type { Cell } from './drape';
import type { ZonePath } from './zones';
import { SURF, SURF_COUNT, type SurfId } from './surfaces';

/** Width in meters of the band along a lawn edge where soil shows through. */
export const LAWN_EDGE = 0.3;

export interface RegionPolygon {
  surf: SurfId;
  /** Chunk the polygon belongs to. */
  ix: number;
  iz: number;
  /** Integer millimeters, +Y north. Counter-clockwise outer ring, clockwise holes. */
  outer: Path64;
  holes: Path64[];
  /**
   * 0 for ordinary regions. For lawn: 1 = interior, 2 = edge band. In an edge band, vertices that
   * also lie on the interior boundary get full grass, the others (the true lawn edge) get soil.
   */
  lawnPart: 0 | 1 | 2;
  /** Which of the ground's zones (zones.ts) gives the height here, counted from 1. Missing: the terrain itself. */
  zone?: number;
}

export interface Partition {
  polygons: RegionPolygon[];
  /**
   * Grass cover for a point of a lawn edge band, in integer millimeters: 0 on the lawn's edge,
   * 1 at LAWN_EDGE meters inside it and beyond.
   */
  lawnEdgeWeight: (x: number, y: number) => number;
  /** Area in square meters per surface class, before clipping to cells. */
  area: Float64Array;
  /** The same after clipping to cells; must match `area` (nothing lost at cell borders). */
  cellArea: Float64Array;
  domainArea: number;
  /** Vertices added by the conforming pass. */
  inserted: number;
}

const OFF = 2097152; // 2^21, larger than any coordinate in millimeters in the project box
export const keyOf = (x: number, y: number): number => (x + OFF) * 4194304 + (y + OFF);

const PAVING: SurfId[] = [SURF.concrete, SURF.plates, SURF.pavers, SURF.asphalt, SURF.urban];

function polygonsOf(paths: Paths64, surf: SurfId, lawnPart: 0 | 1 | 2, ix: number, iz: number, out: RegionPolygon[], zone = 0): number {
  if (paths.length === 0) return 0;
  const tree = new PolyTree64();
  booleanOpWithPolyTree(ClipType.Union, paths, null, tree, FillRule.NonZero);
  let a = 0;
  const visit = (node: PolyPath64): void => {
    for (let i = 0; i < node.count; i++) {
      const child = node.child(i);
      const poly = child.poly;
      if (!child.isHole && poly && poly.length >= 3) {
        const holes: Path64[] = [];
        a += areaPaths([poly]);
        for (let j = 0; j < child.count; j++) {
          const h = child.child(j).poly;
          if (h && h.length >= 3) {
            holes.push(h);
            a += areaPaths([h]);
          }
        }
        out.push(zone ? { surf, ix, iz, outer: poly, holes, lawnPart, zone } : { surf, ix, iz, outer: poly, holes, lawnPart });
      }
      visit(child);
    }
  };
  visit(tree);
  return a / (SCALE * SCALE);
}

/** Resolve overlaps by priority. Returns one path set per surface class. */
export function resolveLayers(c: Classified): Paths64[] {
  const out: Paths64[] = [];
  for (let i = 0; i < SURF_COUNT; i++) out.push([]);
  let covered: Paths64 = [];
  const dom: Paths64 = [c.domain];
  for (const layer of c.layers) {
    if (layer.paths.length === 0) continue;
    let visible = covered.length ? difference(layer.paths, covered, FillRule.NonZero) : layer.paths;
    visible = intersect(visible, dom, FillRule.NonZero);
    if (visible.length) {
      const list = out[layer.surf]!;
      for (const p of visible) list.push(p);
      covered = union(covered, layer.paths, FillRule.NonZero);
    }
  }
  // Tree wells. Square pits in paving, round rings in lawn.
  const wells: Paths64 = [];
  if (c.wellsSquare.length) {
    const sq = union(c.wellsSquare, FillRule.NonZero);
    for (const s of PAVING) {
      const before = out[s]!;
      if (!before.length) continue;
      for (const p of intersect(sq, before, FillRule.NonZero)) wells.push(p);
      out[s] = difference(before, sq, FillRule.NonZero);
    }
  }
  if (c.wellsRound.length && out[SURF.lawn]!.length) {
    const rd = union(c.wellsRound, FillRule.NonZero);
    for (const p of intersect(rd, out[SURF.lawn]!, FillRule.NonZero)) wells.push(p);
    out[SURF.lawn] = difference(out[SURF.lawn]!, rd, FillRule.NonZero);
  }
  if (wells.length) out[SURF.treeWell] = union([...out[SURF.treeWell]!, ...wells], FillRule.NonZero);
  // Layers of one class that touch are merged, so no seams run through a surface.
  for (let i = 0; i < SURF_COUNT; i++) if (out[i]!.length > 1) out[i] = union(out[i]!, FillRule.NonZero);
  return out;
}

/**
 * Insert into every ring the vertices of other rings that lie on its edges.
 * Coordinates are integers, so "on the edge" is exact up to Clipper's rounding of intersection
 * points (under one unit); the tolerance is 2 units = 2 mm.
 */
export function makeConforming(polys: RegionPolygon[]): number {
  const CELL = 2 * SCALE;
  const TOLERANCE = 2;
  const grid = new Map<number, number[]>(); // cell key -> flat [x, y, x, y, ...]
  const seen = new Set<number>();
  const cellKey = (cx: number, cy: number): number => (cx + 4096) * 8192 + (cy + 4096);
  for (const p of polys) {
    for (const r of [p.outer, ...p.holes]) {
      for (const pt of r) {
        const k = keyOf(pt.x, pt.y);
        if (seen.has(k)) continue;
        seen.add(k);
        const ck = cellKey(Math.floor(pt.x / CELL), Math.floor(pt.y / CELL));
        let list = grid.get(ck);
        if (!list) grid.set(ck, (list = []));
        list.push(pt.x, pt.y);
      }
    }
  }
  let inserted = 0;
  const visited = new Set<number>();
  const hits: { t: number; x: number; y: number }[] = [];
  const fix = (ring: Path64): Path64 => {
    const out: Path64 = [];
    const n = ring.length;
    for (let i = 0; i < n; i++) {
      const a = ring[i]!;
      const b = ring[(i + 1) % n]!;
      out.push(a);
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const len2 = dx * dx + dy * dy;
      if (len2 === 0) continue;
      const len = Math.sqrt(len2);
      hits.length = 0;
      visited.clear();
      const stepsN = Math.max(1, Math.ceil(len / CELL));
      for (let s = 0; s <= stepsN; s++) {
        const cx = Math.floor((a.x + (dx * s) / stepsN) / CELL);
        const cy = Math.floor((a.y + (dy * s) / stepsN) / CELL);
        for (let ox = -1; ox <= 1; ox++) {
          for (let oy = -1; oy <= 1; oy++) {
            const ck = cellKey(cx + ox, cy + oy);
            if (visited.has(ck)) continue;
            visited.add(ck);
            const list = grid.get(ck);
            if (!list) continue;
            for (let j = 0; j < list.length; j += 2) {
              const px = list[j]!;
              const py = list[j + 1]!;
              const ex = px - a.x;
              const ey = py - a.y;
              const dot = ex * dx + ey * dy;
              if (dot <= 0 || dot >= len2) continue;
              const cross = dx * ey - dy * ex;
              if (Math.abs(cross) > TOLERANCE * len) continue;
              hits.push({ t: dot / len2, x: px, y: py });
            }
          }
        }
      }
      if (hits.length) {
        hits.sort((p, q) => p.t - q.t || p.x - q.x || p.y - q.y);
        for (const h of hits) {
          const last = out[out.length - 1]!;
          if (last.x === h.x && last.y === h.y) continue;
          out.push({ x: h.x, y: h.y });
          inserted++;
        }
      }
    }
    return out;
  };
  // An inserted vertex bends its edge by up to the tolerance, which can bring another vertex
  // within reach of the new, shorter edges. Repeat until nothing changes; two passes are typical.
  let total = 0;
  for (let pass = 0; pass < 5; pass++) {
    inserted = 0;
    for (const p of polys) {
      p.outer = cleanRing(fix(p.outer));
      p.holes = p.holes.map((h) => cleanRing(fix(h))).filter((h) => h.length >= 3);
    }
    // Slivers thinner than the tolerance have collapsed to nothing; their neighbours now meet.
    let kept = 0;
    for (const p of polys) if (p.outer.length >= 3) polys[kept++] = p;
    polys.length = kept;
    total += inserted;
    if (inserted === 0) break;
  }
  return total;
}

/**
 * Remove repeated points and zero-width spikes from a ring: a vertex whose two edges run back
 * along the same line (A, B, A, or B folding back part of the way).
 * A wedge thinner than the conforming tolerance gets the same neighbour vertex inserted into both
 * of its sides, which folds the ring back on itself; the fold is cut off here.
 */
export function cleanRing(ring: Path64): Path64 {
  type P = { x: number; y: number };
  const same = (a: P, b: P): boolean => a.x === b.x && a.y === b.y;
  /** True when b is the tip of a spike between a and c. Exact: the products fit in a double. */
  const spike = (a: P, b: P, c: P): boolean => {
    const ux = b.x - a.x;
    const uy = b.y - a.y;
    const vx = c.x - b.x;
    const vy = c.y - b.y;
    return ux * vy - uy * vx === 0 && ux * vx + uy * vy < 0;
  };
  const out: Path64 = [];
  for (const p of ring) {
    for (;;) {
      const n = out.length;
      if (n >= 1 && same(out[n - 1]!, p)) break;
      if (n >= 2 && spike(out[n - 2]!, out[n - 1]!, p)) {
        out.pop();
        continue;
      }
      out.push(p);
      break;
    }
  }
  // the seam between the last and the first vertex
  for (;;) {
    const n = out.length;
    if (n < 3) break;
    if (same(out[0]!, out[n - 1]!)) out.pop();
    else if (spike(out[n - 2]!, out[n - 1]!, out[0]!)) out.pop();
    else if (spike(out[n - 1]!, out[0]!, out[1]!)) out.shift();
    else break;
  }
  return out.length >= 3 ? out : [];
}

interface Binned {
  paths: Paths64;
  bounds: Rect64[];
}

function bin(paths: Paths64): Binned {
  const bounds: Rect64[] = [];
  for (const p of paths) {
    let l = Infinity;
    let t = Infinity;
    let r = -Infinity;
    let b = -Infinity;
    for (const pt of p) {
      if (pt.x < l) l = pt.x;
      if (pt.x > r) r = pt.x;
      if (pt.y < t) t = pt.y;
      if (pt.y > b) b = pt.y;
    }
    bounds.push({ left: l, top: t, right: r, bottom: b });
  }
  return { paths, bounds };
}

const rectOf = (c: { minX: number; minZ: number; maxX: number; maxZ: number }): Rect64 => ({
  left: Math.round(c.minX * SCALE),
  right: Math.round(c.maxX * SCALE),
  top: Math.round(-c.maxZ * SCALE),
  bottom: Math.round(-c.minZ * SCALE),
});

function clipTo(rect: Rect64, b: Binned): Paths64 {
  const pick: Paths64 = [];
  const { paths, bounds } = b;
  for (let i = 0; i < paths.length; i++) {
    const bb = bounds[i]!;
    if (bb.right <= rect.left || bb.left >= rect.right || bb.bottom <= rect.top || bb.top >= rect.bottom) continue;
    pick.push(paths[i]!);
  }
  return pick.length ? rectClip(rect, pick) : pick;
}

/** Distance in millimeters from a point to the nearest ring edge, looked up through a hash grid. */
export function edgeDistance(rings: Paths64, reach: number): (x: number, y: number) => number {
  const CELL = Math.max(500, Math.ceil(reach));
  const grid = new Map<number, number[]>(); // cell -> flat [ax, ay, bx, by, ...]
  const cellKey = (cx: number, cy: number): number => (cx + 8192) * 16384 + (cy + 8192);
  for (const ring of rings) {
    const n = ring.length;
    for (let i = 0; i < n; i++) {
      const a = ring[i]!;
      const b = ring[(i + 1) % n]!;
      const x0 = Math.floor(Math.min(a.x, b.x) / CELL);
      const x1 = Math.floor(Math.max(a.x, b.x) / CELL);
      const y0 = Math.floor(Math.min(a.y, b.y) / CELL);
      const y1 = Math.floor(Math.max(a.y, b.y) / CELL);
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          const k = cellKey(cx, cy);
          let list = grid.get(k);
          if (!list) grid.set(k, (list = []));
          list.push(a.x, a.y, b.x, b.y);
        }
      }
    }
  }
  return (x, y) => {
    const cx = Math.floor(x / CELL);
    const cy = Math.floor(y / CELL);
    let best = reach * reach;
    for (let ox = -1; ox <= 1; ox++) {
      for (let oy = -1; oy <= 1; oy++) {
        const list = grid.get(cellKey(cx + ox, cy + oy));
        if (!list) continue;
        for (let i = 0; i < list.length; i += 4) {
          const ax = list[i]!;
          const ay = list[i + 1]!;
          const dx = list[i + 2]! - ax;
          const dy = list[i + 3]! - ay;
          const len2 = dx * dx + dy * dy;
          let t = len2 > 0 ? ((x - ax) * dx + (y - ay) * dy) / len2 : 0;
          if (t < 0) t = 0;
          else if (t > 1) t = 1;
          const ex = ax + dx * t - x;
          const ey = ay + dy * t - y;
          const d2 = ex * ex + ey * ey;
          if (d2 < best) best = d2;
        }
      }
    }
    return Math.sqrt(best);
  };
}

/** Cut one surface along the zones: each part knows which zone's heights it follows. */
function inZones<T extends { surf: SurfId; b: Binned }>(set: T, zones: ZonePath[]): (T & { zone?: number })[] {
  const out: (T & { zone?: number })[] = [];
  let rest = set.b.paths;
  zones.forEach((z, i) => {
    const part = intersect(rest, [z.path], FillRule.NonZero);
    if (!part.length) return;
    out.push({ ...set, surf: z.surf !== undefined && set.surf !== SURF.slab && !(set.surf === SURF.treeWell && z.surf === SURF.concrete) ? z.surf : set.surf, b: bin(part), zone: i + 1 });
    rest = difference(rest, [z.path], FillRule.NonZero);
  });
  if (!out.length) return [set];
  if (rest.length) out.push({ ...set, b: bin(rest) });
  return out;
}

export function partition(c: Classified, cells: Cell[], chunkSize: number, b: Bounds, zones: ZonePath[] = []): Partition {
  const bySurf = resolveLayers(c);
  const area = new Float64Array(SURF_COUNT);
  const cellArea = new Float64Array(SURF_COUNT);
  // (surface, lawn part) -> paths, before cell clipping
  let sets: { surf: SurfId; lawnPart: 0 | 1 | 2; b: Binned; zone?: number }[] = [];
  const band = LAWN_EDGE * SCALE;
  const lawnDistance = edgeDistance(bySurf[SURF.lawn]!, band);
  // 3 mm of slack: band vertices on the inner boundary sit a rounding error short of the full band
  const lawnEdgeWeight = (x: number, y: number): number => Math.min(1, lawnDistance(x, y) / (band - 3));
  for (let s = 0; s < SURF_COUNT; s++) {
    const paths = bySurf[s]!;
    if (!paths.length) continue;
    area[s] = areaPaths(paths) / (SCALE * SCALE);
    if (s === SURF.lawn) {
      const inner = inflatePaths(paths, -band, JoinType.Miter, EndType.Polygon, 2);
      const edge = difference(paths, inner, FillRule.NonZero);
      sets.push({ surf: SURF.lawn, lawnPart: 1, b: bin(inner) }, { surf: SURF.lawn, lawnPart: 2, b: bin(edge) });
    } else {
      sets.push({ surf: s as SurfId, lawnPart: 0, b: bin(paths) });
    }
  }
  if (zones.length) sets = sets.flatMap((s) => inZones(s, zones));
  // Clip to chunks first, then each chunk's share to its cells: a big polygon is walked once per
  // chunk, not once per cell.
  const byChunk = new Map<number, Cell[]>();
  for (const cell of cells) {
    const k = cell.iz * 65536 + cell.ix;
    let list = byChunk.get(k);
    if (!list) byChunk.set(k, (list = []));
    list.push(cell);
  }
  const polygons: RegionPolygon[] = [];
  for (const list of byChunk.values()) {
    const first = list[0]!;
    const x0 = b.minX + first.ix * chunkSize;
    const z0 = b.minZ + first.iz * chunkSize;
    const chunkRect = rectOf({ minX: x0, minZ: z0, maxX: Math.min(b.maxX, x0 + chunkSize), maxZ: Math.min(b.maxZ, z0 + chunkSize) });
    for (const set of sets) {
      const inChunk = clipTo(chunkRect, set.b);
      if (!inChunk.length) continue;
      if (list.length === 1) {
        cellArea[set.surf]! += polygonsOf(inChunk, set.surf, set.lawnPart, first.ix, first.iz, polygons, set.zone);
        continue;
      }
      const binned = bin(inChunk);
      for (const cell of list) {
        const clipped = clipTo(rectOf(cell), binned);
        if (clipped.length) cellArea[set.surf]! += polygonsOf(clipped, set.surf, set.lawnPart, cell.ix, cell.iz, polygons, set.zone);
      }
    }
  }
  const inserted = makeConforming(polygons);
  const domainArea = Math.abs(areaPaths([c.domain])) / (SCALE * SCALE);
  return { polygons, lawnEdgeWeight, area, cellArea, domainArea, inserted };
}
