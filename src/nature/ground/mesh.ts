/**
 * Partition -> draped triangle meshes in chunks, plus curb faces and steps.
 * Pure: plain typed arrays, no three.js. Runs in Node, in a worker and in the browser.
 *
 * Crack-free by construction:
 *  - neighbouring polygons share every boundary vertex (partition.makeConforming);
 *  - polygons were clipped to the drape cells, so no triangle spans terrain that bends;
 *  - a vertex height depends only on (x, z) and the surface's offset.
 * Surfaces at different levels (carriageway and sidewalk) are joined by vertical faces.
 */
import earcut from 'earcut';
import type { XZ } from '../../../shared/types';
import { SCALE, type Bounds, type StepsSpec } from './classify';
import { chunkCounts } from './drape';
import type { Partition } from './partition';
import { LOOKS, SURF, type SurfId } from './surfaces';
import type { HeightField, Zone } from './zones';

export interface MeshOptions {
  /** Chunk edge in meters; must be the value the partition was clipped with. */
  chunkSize: number;
  /** A flight of steps with less rise than this (meters) is drawn as a level strip of paving. */
  minStepRise: number;
}

export const DEFAULT_MESH_OPTIONS: MeshOptions = { chunkSize: 256, minStepRise: 0.06 };

/** Value of GroundChunk.triSurf for faces nobody stands on (curb faces, risers, skirts). */
export const NOT_WALKABLE = 255;
/** Bit in the third byte of GroundChunk.surf: vertical face. */
export const VERTEX_WALL = 1;

export interface GroundChunk {
  ix: number;
  iz: number;
  min: [number, number, number];
  max: [number, number, number];
  /** World positions in meters. */
  positions: Float32Array;
  /** Unit normals as signed bytes (x, y, z, 0), normalized. */
  normals: Int8Array;
  /** Per vertex: surface id, edge weight 0..255 (lawn: 0 at the lawn edge, 255 inside), flags, 0. */
  surf: Uint8Array;
  indices: Uint32Array;
  /** Per triangle: surface id, or NOT_WALKABLE. */
  triSurf: Uint8Array;
}

export interface GroundMesh {
  chunks: GroundChunk[];
  bounds: Bounds;
  chunkSize: number;
  triangles: number;
  vertices: number;
  /** Triangles per surface id (index 255: vertical faces). */
  trianglesBySurf: Uint32Array;
  /** Flights of steps that got real treads (the others are level strips of paving). */
  flights: StepsSpec[];
  /** Boundary vertices the triangulation left out (possible hairline T-junctions). Should be 0. */
  unrestored: number;
}

interface V {
  x: number;
  z: number;
  /** Edge weight 0..1. */
  w: number;
}

class ChunkBuilder {
  pos: number[] = [];
  nrm: number[] = [];
  surf: number[] = [];
  idx: number[] = [];
  triSurf: number[] = [];
  /** One vertex map per surface id; key is the quantized (x, z). */
  maps = new Map<number, Map<number, number>>();
  min: [number, number, number] = [Infinity, Infinity, Infinity];
  max: [number, number, number] = [-Infinity, -Infinity, -Infinity];
  constructor(
    readonly ix: number,
    readonly iz: number,
  ) {}

  push(x: number, y: number, z: number, nx: number, ny: number, nz: number, surf: number, w: number, flags: number): number {
    const i = this.pos.length / 3;
    this.pos.push(x, y, z);
    this.nrm.push(Math.round(nx * 127), Math.round(ny * 127), Math.round(nz * 127), 0);
    this.surf.push(surf, Math.round(Math.min(1, Math.max(0, w)) * 255), flags, 0);
    if (x < this.min[0]) this.min[0] = x;
    if (y < this.min[1]) this.min[1] = y;
    if (z < this.min[2]) this.min[2] = z;
    if (x > this.max[0]) this.max[0] = x;
    if (y > this.max[1]) this.max[1] = y;
    if (z > this.max[2]) this.max[2] = z;
    return i;
  }

  finish(): GroundChunk {
    return {
      ix: this.ix,
      iz: this.iz,
      min: this.min,
      max: this.max,
      positions: new Float32Array(this.pos),
      normals: new Int8Array(this.nrm),
      surf: new Uint8Array(this.surf),
      indices: new Uint32Array(this.idx),
      triSurf: new Uint8Array(this.triSurf),
    };
  }
}

/** Quantized position key at 0.25 mm; unique for |coordinate| < 8 km. */
const qkey = (x: number, z: number): number => (Math.round(x * 4000) + 33554432) * 67108864 + (Math.round(z * 4000) + 33554432);

interface Flight {
  spec: StepsSpec;
  /** Low end first. */
  pts: XZ[];
  cum: number[];
  length: number;
  lo: number;
  hi: number;
  /** Number of risers; 0 when the flight is drawn as a level strip. */
  n: number;
}

function makeFlight(s: StepsSpec, terrain: HeightField, minRise: number): Flight | null {
  let pts = s.points;
  if (pts.length < 2) return null;
  const h0 = terrain.heightAt(pts[0]![0], pts[0]![1]);
  const h1 = terrain.heightAt(pts[pts.length - 1]![0], pts[pts.length - 1]![1]);
  if (h0 > h1) pts = pts.slice().reverse();
  const lo = Math.min(h0, h1);
  const hi = Math.max(h0, h1);
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1]! + Math.hypot(pts[i]![0] - pts[i - 1]![0], pts[i]![1] - pts[i - 1]![1]));
  const length = cum[cum.length - 1]!;
  if (length < 0.05) return null;
  const rise = hi - lo;
  let n = 0;
  if (rise >= minRise) {
    // A comfortable riser is 0.15 to 0.17 m. The tag is trusted only when it gives a sane riser.
    n = Math.max(1, Math.round(rise / 0.16));
    if (s.count !== null && rise / s.count >= 0.1 && rise / s.count <= 0.2) n = s.count;
    n = Math.max(1, Math.min(n, Math.max(1, Math.floor(length / 0.2)), 200));
  }
  return { spec: s, pts, cum, length, lo, hi, n };
}

interface Rim {
  a: V;
  b: V;
  ya: number;
  yb: number;
  surf: SurfId;
  ch: ChunkBuilder;
}

/** Faces between neighbouring triangles that do not meet: on the higher one's edge, looking out over the lower one. */
function closeRims(rims: Map<string, Rim>, counts: Uint32Array): void {
  for (const [key, high] of rims) {
    const low = rims.get(key.split(':').reverse().join(':'));
    if (!low) continue;
    // the lower triangle runs the other way, so its first corner is this one's second
    const la = Math.min(high.ya, low.yb);
    const lb = Math.min(high.yb, low.ya);
    if (high.ya - la < 1e-3 && high.yb - lb < 1e-3) continue;
    const dx = high.b.x - high.a.x;
    const dz = high.b.z - high.a.z;
    const len = Math.hypot(dx, dz);
    if (len < 1e-6) continue;
    const surf = high.surf === SURF.steps || low.surf === SURF.steps ? SURF.steps : SURF.curb;
    const nx = -dz / len;
    const nz = dx / len;
    const ch = high.ch;
    const a0 = ch.push(high.a.x, la, high.a.z, nx, 0, nz, surf, 0, VERTEX_WALL);
    const b0 = ch.push(high.b.x, lb, high.b.z, nx, 0, nz, surf, 0, VERTEX_WALL);
    const a1 = ch.push(high.a.x, high.ya, high.a.z, nx, 0, nz, surf, 1, VERTEX_WALL);
    const b1 = ch.push(high.b.x, high.yb, high.b.z, nx, 0, nz, surf, 1, VERTEX_WALL);
    ch.idx.push(a0, b0, b1, a0, b1, a1);
    ch.triSurf.push(NOT_WALKABLE, NOT_WALKABLE);
    counts[NOT_WALKABLE]! += 2;
  }
}

/** Distance along and across a flight's centre line for a point; null when off the ends. */
function onFlight(f: Flight, x: number, z: number, slack: number): boolean {
  const half = f.spec.width / 2 + slack;
  for (let i = 1; i < f.pts.length; i++) {
    const a = f.pts[i - 1]!;
    const b = f.pts[i]!;
    const dx = b[0] - a[0];
    const dz = b[1] - a[1];
    const len = Math.hypot(dx, dz);
    if (len < 1e-6) continue;
    const t = ((x - a[0]) * dx + (z - a[1]) * dz) / len;
    const d = Math.abs((x - a[0]) * dz - (z - a[1]) * dx) / len;
    if (t >= -slack && t <= len + slack && d <= half) return true;
  }
  return false;
}

export function buildGroundMesh(part: Partition, steps: StepsSpec[], terrain: HeightField, bounds: Bounds, options: MeshOptions = DEFAULT_MESH_OPTIONS, zones: Zone[] = []): GroundMesh {
  const { chunkSize } = options;
  const base = terrain;
  const flat = terrain.isFlat;
  const { nx: nxc, nz: nzc } = chunkCounts(bounds, chunkSize);
  const builders = new Map<number, ChunkBuilder>();
  const trianglesBySurf = new Uint32Array(256);
  const nrm: [number, number, number] = [0, 1, 0];

  const chunk = (ix: number, iz: number): ChunkBuilder => {
    const k = iz * nxc + ix;
    let b = builders.get(k);
    if (!b) builders.set(k, (b = new ChunkBuilder(ix, iz)));
    return b;
  };
  const chunkAt = (x: number, z: number): ChunkBuilder => {
    let ix = Math.floor((x - bounds.minX) / chunkSize);
    let iz = Math.floor((z - bounds.minZ) / chunkSize);
    if (ix < 0) ix = 0;
    else if (ix >= nxc) ix = nxc - 1;
    if (iz < 0) iz = 0;
    else if (iz >= nzc) iz = nzc - 1;
    return chunk(ix, iz);
  };

  /** Top-surface vertex: height and normal from the terrain. */
  const topVertex = (b: ChunkBuilder, surf: SurfId, p: V, zone = 0): number => {
    const terrain = zone ? zones[zone - 1]! : base;
    let map = b.maps.get(surf + zone * 256);
    if (!map) b.maps.set(surf + zone * 256, (map = new Map()));
    const k = qkey(p.x, p.z);
    const hit = map.get(k);
    if (hit !== undefined) return hit;
    const y = terrain.heightAt(p.x, p.z) + LOOKS[surf].yOffset;
    if (flat) {
      nrm[0] = 0;
      nrm[1] = 1;
      nrm[2] = 0;
    } else terrain.normalAt(p.x, p.z, nrm);
    const i = b.push(p.x, y, p.z, nrm[0], nrm[1], nrm[2], surf, p.w, 0);
    map.set(k, i);
    return i;
  };

  // Directed edges of lowered surfaces, to find where a vertical face is needed. Keyed by level.
  const lowered = new Map<number, Map<number, { to: number; a: V; b: V; ch: ChunkBuilder }[]>>();

  // Edges of the ground in and around the zones: where two of them meet at different heights a face closes the gap.
  const rims = new Map<string, Rim>();
  const inZones = (p: V): boolean => zones.some(({ box: b }) => p.x > b.minX - 0.01 && p.x < b.maxX + 0.01 && p.z > b.minZ - 0.01 && p.z < b.maxZ + 0.01);

  const flights: Flight[] = [];
  for (const s of steps) {
    const f = makeFlight(s, terrain, options.minStepRise);
    if (f) flights.push(f);
  }
  const realFlights = flights.filter((f) => f.n > 0);

  // ---------- top surfaces ----------
  let unrestored = 0;
  const verts: V[] = [];
  const coords: number[] = [];
  const holeStarts: number[] = [];
  const ringRange: [number, number][] = [];
  for (const poly of part.polygons) {
    const rings = [poly.outer, ...poly.holes];
    if (poly.surf === SURF.steps && realFlights.length) {
      // The steps mesh fills this hole when the flight really climbs.
      let cx = 0;
      let cz = 0;
      for (const pt of poly.outer) {
        cx += pt.x;
        cz -= pt.y;
      }
      cx /= poly.outer.length * SCALE;
      cz /= poly.outer.length * SCALE;
      if (realFlights.some((f) => onFlight(f, cx, cz, 0.02))) continue;
    }
    verts.length = 0;
    coords.length = 0;
    holeStarts.length = 0;
    ringRange.length = 0;
    for (let r = 0; r < rings.length; r++) {
      const ring = rings[r]!;
      if (r > 0) holeStarts.push(verts.length);
      const start = verts.length;
      for (const pt of ring) {
        const x = pt.x / SCALE;
        const z = -pt.y / SCALE;
        const w = poly.lawnPart === 2 ? part.lawnEdgeWeight(pt.x, pt.y) : 1;
        verts.push({ x, z, w });
        coords.push(x, -z);
      }
      ringRange.push([start, verts.length]);
    }
    if (verts.length < 3) continue;
    const tris = Array.from(earcut(coords, holeStarts, 2));
    if (restoreDroppedVertices(tris, verts.length, ringRange, coords) > 0) unrestored += unusedPositions(tris, coords);
    const ch = chunk(poly.ix, poly.iz);
    const surf = poly.surf;
    const off = LOOKS[surf].yOffset;
    let edges: Map<number, { to: number; a: V; b: V; ch: ChunkBuilder }[]> | undefined;
    if (off < 0) {
      const level = Math.round(off * 1000);
      edges = lowered.get(level);
      if (!edges) lowered.set(level, (edges = new Map()));
    }
    for (let i = 0; i < tris.length; i += 3) {
      const ia = tris[i]!;
      if (ia < 0) continue;
      const a = verts[ia]!;
      let b = verts[tris[i + 1]!]!;
      let c = verts[tris[i + 2]!]!;
      // counter-clockwise seen from above, so the face looks up
      const area2 = (b.x - a.x) * -(c.z - a.z) - -(b.z - a.z) * (c.x - a.x);
      if (Math.abs(area2) < 1e-9) continue;
      if (area2 < 0) [b, c] = [c, b];
      ch.idx.push(topVertex(ch, surf, a, poly.zone), topVertex(ch, surf, b, poly.zone), topVertex(ch, surf, c, poly.zone));
      if (zones.length && (poly.zone || inZones(a))) {
        const h = poly.zone ? zones[poly.zone - 1]! : base;
        for (const [p, q] of [[a, b], [b, c], [c, a]] as const) {
          const key = `${qkey(p.x, p.z)}:${qkey(q.x, q.z)}`;
          rims.set(key, { a: p, b: q, ya: h.heightAt(p.x, p.z) + off, yb: h.heightAt(q.x, q.z) + off, surf, ch });
        }
      }
      ch.triSurf.push(surf);
      trianglesBySurf[surf]!++;
      if (edges) {
        const add = (p: V, q: V): void => {
          const kp = qkey(p.x, p.z);
          let list = edges!.get(kp);
          if (!list) edges!.set(kp, (list = []));
          list.push({ to: qkey(q.x, q.z), a: p, b: q, ch });
        };
        add(a, b);
        add(b, c);
        add(c, a);
      }
    }
  }

  // ---------- vertical faces where a lowered surface meets a higher one ----------
  const EPS = 2e-3;
  const onBorder = (a: V, b: V): boolean =>
    (Math.abs(a.x - bounds.minX) < EPS && Math.abs(b.x - bounds.minX) < EPS) ||
    (Math.abs(a.x - bounds.maxX) < EPS && Math.abs(b.x - bounds.maxX) < EPS) ||
    (Math.abs(a.z - bounds.minZ) < EPS && Math.abs(b.z - bounds.minZ) < EPS) ||
    (Math.abs(a.z - bounds.maxZ) < EPS && Math.abs(b.z - bounds.maxZ) < EPS);
  for (const [level, edges] of lowered) {
    const drop = -level / 1000;
    for (const [from, list] of edges) {
      for (const e of list) {
        const back = edges.get(e.to);
        if (back && back.some((o) => o.to === from)) continue; // interior edge
        if (onBorder(e.a, e.b)) continue;
        // The lowered surface is on the left of a->b seen from above; the face looks into it.
        const dx = e.b.x - e.a.x;
        const dz = e.b.z - e.a.z;
        const len = Math.hypot(dx, dz);
        if (len < 1e-6) continue;
        const nx = dz / len;
        const nz = -dx / len;
        const ch = e.ch;
        const ya = terrain.heightAt(e.a.x, e.a.z);
        const yb = terrain.heightAt(e.b.x, e.b.z);
        const a0 = ch.push(e.a.x, ya - drop, e.a.z, nx, 0, nz, SURF.curb, 0, VERTEX_WALL);
        const b0 = ch.push(e.b.x, yb - drop, e.b.z, nx, 0, nz, SURF.curb, 0, VERTEX_WALL);
        const a1 = ch.push(e.a.x, ya, e.a.z, nx, 0, nz, SURF.curb, 1, VERTEX_WALL);
        const b1 = ch.push(e.b.x, yb, e.b.z, nx, 0, nz, SURF.curb, 1, VERTEX_WALL);
        ch.idx.push(b0, a0, a1, b0, a1, b1);
        ch.triSurf.push(NOT_WALKABLE, NOT_WALKABLE);
        trianglesBySurf[NOT_WALKABLE]! += 2;
      }
    }
  }

  if (zones.length) closeRims(rims, trianglesBySurf);

  // ---------- steps ----------
  for (const f of realFlights) buildSteps(f, terrain, chunkAt, trianglesBySurf);

  const chunks = [...builders.values()]
    .filter((b) => b.idx.length > 0)
    .sort((p, q) => p.iz - q.iz || p.ix - q.ix)
    .map((b) => b.finish());
  let triangles = 0;
  let vertices = 0;
  for (const c of chunks) {
    triangles += c.indices.length / 3;
    vertices += c.positions.length / 3;
  }
  return { chunks, bounds, chunkSize, triangles, vertices, trianglesBySurf, flights: realFlights.map((f) => f.spec), unrestored };
}

/**
 * earcut drops ring vertices that are exactly collinear with their neighbours. Conforming vertices
 * often are. Put them back by fanning the triangle that owns the straight edge.
 * Dead triangles are marked by a negative first index. `coords` is the flat (x, y) list given to
 * earcut; a run of dropped vertices is restored only if it really lies on the edge, in order.
 * Returns the number of dropped vertices that could not be restored.
 */
export function restoreDroppedVertices(tris: number[], vertexCount: number, ringRange: [number, number][], coords: number[]): number {
  let failed = 0;
  const onEdge = (u: number, w: number, run: number[]): boolean => {
    const ux = coords[u * 2]!;
    const uy = coords[u * 2 + 1]!;
    const dx = coords[w * 2]! - ux;
    const dy = coords[w * 2 + 1]! - uy;
    const len2 = dx * dx + dy * dy;
    if (len2 === 0) return false;
    let last = 0;
    for (const r of run) {
      const ex = coords[r * 2]! - ux;
      const ey = coords[r * 2 + 1]! - uy;
      const t = (ex * dx + ey * dy) / len2;
      const off = Math.abs(ex * dy - ey * dx);
      if (t <= last || t >= 1 || off * off > 1e-12 * len2) return false;
      last = t;
    }
    return true;
  };
  // Rings that touch (a hole meeting the outer ring, a ring pinched at a point) hold the same
  // position under two indices. Work with one index per position.
  const canon = new Int32Array(vertexCount);
  {
    const first = new Map<number, number>();
    let merged = false;
    for (let v = 0; v < vertexCount; v++) {
      const k = qkey(coords[v * 2]!, coords[v * 2 + 1]!);
      const f = first.get(k);
      if (f === undefined) {
        first.set(k, v);
        canon[v] = v;
      } else {
        canon[v] = f;
        merged = true;
      }
    }
    if (merged) for (let i = 0; i < tris.length; i++) tris[i] = canon[tris[i]!]!;
  }
  // earcut sometimes emits a zero-area triangle for a collinear vertex instead of dropping it.
  // Such a triangle fills nothing; the vertex still has to be stitched into the real one behind it.
  const used = new Uint8Array(vertexCount);
  for (let t = 0; t < tris.length; t += 3) {
    const a = tris[t]! * 2;
    const b = tris[t + 1]! * 2;
    const c = tris[t + 2]! * 2;
    const area2 = (coords[b]! - coords[a]!) * (coords[c + 1]! - coords[a + 1]!) - (coords[b + 1]! - coords[a + 1]!) * (coords[c]! - coords[a]!);
    if (Math.abs(area2) < 1e-9) tris[t] = -1;
    else {
      used[a / 2] = 1;
      used[b / 2] = 1;
      used[c / 2] = 1;
    }
  }
  let any = false;
  for (let i = 0; i < vertexCount; i++) {
    if (!used[i]) {
      any = true;
      break;
    }
  }
  if (!any) return 0;
  const edge = new Map<number, number>(); // directed edge i*N+j -> triangle offset
  const N = vertexCount;
  const register = (t: number): void => {
    const a = tris[t]!;
    const b = tris[t + 1]!;
    const c = tris[t + 2]!;
    edge.set(a * N + b, t);
    edge.set(b * N + c, t);
    edge.set(c * N + a, t);
  };
  for (let t = 0; t < tris.length; t += 3) if (tris[t]! >= 0) register(t);
  for (const [start, end] of ringRange) {
    const n = end - start;
    if (n < 3) continue;
    // find a used vertex to start from
    let first = -1;
    for (let i = 0; i < n; i++) {
      if (used[canon[start + i]!]) {
        first = i;
        break;
      }
    }
    if (first < 0) continue;
    let i = first;
    for (let guard = 0; guard < n; ) {
      const u = canon[start + i]!;
      const run: number[] = [];
      let j = (i + 1) % n;
      let stepsTaken = 1;
      while (!used[canon[start + j]!] && stepsTaken < n) {
        run.push(canon[start + j]!);
        j = (j + 1) % n;
        stepsTaken++;
      }
      const w = canon[start + j]!;
      if (run.length && (u === w || !onEdge(u, w, run))) failed += run.length;
      else if (run.length) {
        let t = edge.get(u * N + w);
        let forward = true;
        if (t === undefined) {
          t = edge.get(w * N + u);
          forward = false;
        }
        if (t === undefined || tris[t]! < 0) failed += run.length;
        else {
          const a = tris[t]!;
          const b = tris[t + 1]!;
          const c = tris[t + 2]!;
          const x = a !== u && a !== w ? a : b !== u && b !== w ? b : c;
          tris[t] = -1;
          const chain = forward ? [u, ...run, w] : [w, ...run.slice().reverse(), u];
          for (let k = 0; k + 1 < chain.length; k++) {
            const off = tris.length;
            tris.push(chain[k]!, chain[k + 1]!, x);
            register(off);
          }
        }
      }
      guard += stepsTaken;
      i = j;
    }
  }
  return failed;
}

/**
 * Ring vertices whose position no triangle touches. A vertex the triangulation skipped is harmless
 * when another vertex at the same place is used (rings that touch themselves do that).
 */
export function unusedPositions(tris: number[], coords: number[]): number {
  const used = new Set<number>();
  for (let i = 0; i < tris.length; i += 3) {
    if (tris[i]! < 0) continue;
    for (let k = 0; k < 3; k++) {
      const v = tris[i + k]!;
      used.add(qkey(coords[v * 2]!, coords[v * 2 + 1]!));
    }
  }
  let n = 0;
  for (let v = 0; v < coords.length / 2; v++) if (!used.has(qkey(coords[v * 2]!, coords[v * 2 + 1]!))) n++;
  return n;
}

/** Position and unit direction at distance `s` along a polyline. */
function along(points: XZ[], cum: number[], s: number): { x: number; z: number; dx: number; dz: number } {
  let i = 1;
  while (i < cum.length - 1 && cum[i]! < s) i++;
  const a = points[i - 1]!;
  const b = points[i]!;
  const seg = cum[i]! - cum[i - 1]!;
  const t = seg > 0 ? (s - cum[i - 1]!) / seg : 0;
  const dx = seg > 0 ? (b[0] - a[0]) / seg : 1;
  const dz = seg > 0 ? (b[1] - a[1]) / seg : 0;
  return { x: a[0] + (b[0] - a[0]) * t, z: a[1] + (b[1] - a[1]) * t, dx, dz };
}

/**
 * A flight of steps: `n` risers between the terrain height at the low end and at the high end.
 * Tread i is level; the last tread is flush with the upper ground. Risers and side skirts reach
 * below the lowest ground nearby, so the hole in the ground mesh is closed on any terrain.
 */
function buildSteps(f: Flight, terrain: HeightField, chunkAt: (x: number, z: number) => ChunkBuilder, counts: Uint32Array): void {
  const { pts, cum, length: L, lo, hi, n } = f;
  const r = (hi - lo) / n;
  const half = f.spec.width / 2;
  const SKIRT = 0.3;
  type P = { x: number; z: number; dx: number; dz: number };
  // left of travel seen from above, in (x, z): (dz, -dx)
  const corner = (p: P, side: number): [number, number] => [p.x + p.dz * half * side, p.z - p.dx * half * side];
  const wall = (ch: ChunkBuilder, x0: number, z0: number, x1: number, z1: number, b0: number, b1: number, t0: number, t1: number, nx: number, nz: number): void => {
    const e = ch.push(x0, b0, z0, nx, 0, nz, SURF.steps, 0, VERTEX_WALL);
    const g = ch.push(x1, b1, z1, nx, 0, nz, SURF.steps, 0, VERTEX_WALL);
    const h = ch.push(x1, t1, z1, nx, 0, nz, SURF.steps, 1, VERTEX_WALL);
    const k = ch.push(x0, t0, z0, nx, 0, nz, SURF.steps, 1, VERTEX_WALL);
    // both windings: these faces are seen from either side depending on the terrain
    ch.idx.push(e, g, h, e, h, k, e, h, g, e, k, h);
    ch.triSurf.push(NOT_WALKABLE, NOT_WALKABLE, NOT_WALKABLE, NOT_WALKABLE);
    counts[NOT_WALKABLE]! += 4;
  };
  for (let i = 0; i < n; i++) {
    const s0 = (i * L) / n;
    const s1 = ((i + 1) * L) / n;
    const y = lo + (i + 1) * r;
    const p0 = along(pts, cum, s0 + 1e-6);
    const p1 = along(pts, cum, s1 - 1e-6);
    const [lx0, lz0] = corner(p0, 1);
    const [rx0, rz0] = corner(p0, -1);
    const [lx1, lz1] = corner(p1, 1);
    const [rx1, rz1] = corner(p1, -1);
    const ch = chunkAt((p0.x + p1.x) / 2, (p0.z + p1.z) / 2);
    // tread, facing up
    const a = ch.push(rx0, y, rz0, 0, 1, 0, SURF.steps, 1, 0);
    const b = ch.push(lx0, y, lz0, 0, 1, 0, SURF.steps, 1, 0);
    const c = ch.push(lx1, y, lz1, 0, 1, 0, SURF.steps, 1, 0);
    const d = ch.push(rx1, y, rz1, 0, 1, 0, SURF.steps, 1, 0);
    const area2 = (lx0 - rx0) * -(lz1 - rz0) - -(lz0 - rz0) * (lx1 - rx0);
    if (area2 > 0) ch.idx.push(a, b, c, a, c, d);
    else ch.idx.push(a, c, b, a, d, c);
    ch.triSurf.push(SURF.steps, SURF.steps);
    counts[SURF.steps]! += 2;
    // riser at the near edge, facing back down the flight; it reaches below the tread before it
    const bottom = Math.min(lo + i * r, terrain.heightAt(rx0, rz0), terrain.heightAt(lx0, lz0)) - (i === 0 ? SKIRT : 0);
    wall(ch, rx0, rz0, lx0, lz0, bottom, bottom, y, y, -p0.dx, -p0.dz);
    // side skirts
    for (const side of [1, -1]) {
      const [x0, z0] = corner(p0, side);
      const [x1, z1] = corner(p1, side);
      const g0 = terrain.heightAt(x0, z0);
      const g1 = terrain.heightAt(x1, z1);
      wall(ch, x0, z0, x1, z1, Math.min(g0, y) - SKIRT, Math.min(g1, y) - SKIRT, Math.max(g0, y), Math.max(g1, y), p0.dz * side, -p0.dx * side);
    }
    // back skirt at the top of the flight, where the last tread meets the upper ground
    if (i === n - 1) {
      const gl = terrain.heightAt(lx1, lz1);
      const gr = terrain.heightAt(rx1, rz1);
      wall(ch, rx1, rz1, lx1, lz1, Math.min(gr, y) - SKIRT, Math.min(gl, y) - SKIRT, Math.max(gr, y), Math.max(gl, y), p1.dx, p1.dz);
    }
  }
}
