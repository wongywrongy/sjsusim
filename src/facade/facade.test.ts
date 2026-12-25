/**
 * Facade kit tests. Plain Node: the generator core has no three.js and no DOM.
 *
 * Three groups: the contract on made-up footprints (where the right answer is known), FacadeSpec
 * and door handling, and one pass over every building of the real manifest. The manifest pass runs
 * once in beforeAll and the tests read its findings, so the file stays well under a minute.
 */
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { beforeAll, describe, expect, it } from 'vitest';
import type { BuildingEntry, DoorLink, FacadeResult, FacadeSpec, Manifest, MeshPart, Polygon, XZ } from '../../shared/types';
import { planBuilding } from './core/plan';
import {
  FOOT_DEPTH, FOOT_MARGIN, MATERIALS, STYLE_KEYS, buildFacade, buildFacadeDetailed, doorLeaves, doorsByBuilding, facadeDoors, facadeDoorsDetailed,
  manifestDoors, materialDef, roofColorsFrom, sameWallPairs, wallColors, wallNeighbours, type FacadeBuild,
} from './index';
import { streetHints } from './street';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, '..', '..');
const MANIFEST_PATH = join(ROOT, 'public', 'data', 'manifest.json');
const FAMILIES = ['brick', 'concrete', 'stucco', 'siding', 'shingle', 'tile', 'gravel', 'metal', 'paint', 'glass', 'void'];
const LODS = [0, 1, 2] as const;

// ---------- made-up buildings ----------

/** w x d rectangle around (x, z), counter-clockwise seen from above. */
const rect = (x: number, z: number, w: number, d: number): XZ[] => [[x - w / 2, z + d / 2], [x + w / 2, z + d / 2], [x + w / 2, z - d / 2], [x - w / 2, z - d / 2]];

function entry(id: string, footprint: Polygon[], height: number, over: Partial<BuildingEntry> = {}): BuildingEntry {
  const pts = footprint.flatMap((p) => p.outer);
  const cx = pts.reduce((s, p) => s + p[0], 0) / Math.max(1, pts.length);
  const cz = pts.reduce((s, p) => s + p[1], 0) / Math.max(1, pts.length);
  return {
    id, name: null, kind: 'yes', tier: 'backdrop', campus: false, anchor: [cx, 0, cz], footprint, baseY: 0, height, heightSource: 'osm:height', levels: null,
    roof: { shape: 'flat' }, material: { wall: 'stucco_cream', roof: 'roof_gravel' }, collision: { type: 'footprint' }, sources: ['test'], ...over,
  };
}
const box = (id: string, w: number, d: number, h: number, over: Partial<BuildingEntry> = {}): BuildingEntry => entry(id, [{ outer: rect(0, 0, w, d) }], h, over);
const campusBlock = (id: string, over: Partial<BuildingEntry> = {}): BuildingEntry =>
  box(id, 40, 20, 14, { kind: 'university', tier: 'campus', campus: true, material: { wall: 'concrete', roof: 'roof_gravel', style: 'academic' }, ...over });

// ---------- looking at a mesh ----------

interface Box3 { minX: number; maxX: number; minY: number; maxY: number; minZ: number; maxZ: number }
interface Findings { problems: string[]; triangles: number; degenerate: number; reversed: number; box: Box3; materials: Set<string> }

/** Everything that can be wrong with a mesh without knowing what it shows. */
function inspect(r: FacadeResult): Findings {
  const problems: string[] = [];
  const box: Box3 = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity, minZ: Infinity, maxZ: -Infinity };
  const materials = new Set<string>();
  let triangles = 0;
  let degenerate = 0;
  let reversed = 0;
  const say = (text: string) => {
    if (problems.length < 8) problems.push(text);
  };
  for (const p of r.parts) {
    if (typeof p.material !== 'string' || p.material.length === 0) say('part without a material key');
    if (materials.has(p.material)) say(`two parts for ${p.material}`);
    materials.add(p.material);
    const n = p.positions.length / 3;
    if (!(p.positions instanceof Float32Array) || !(p.normals instanceof Float32Array) || !(p.uvs instanceof Float32Array) || !(p.indices instanceof Uint32Array)) say(`${p.material}: wrong array types`);
    if (!Number.isInteger(n) || p.normals.length !== n * 3 || p.uvs.length !== n * 2) say(`${p.material}: array sizes disagree`);
    if (p.ao && (!(p.ao instanceof Float32Array) || p.ao.length !== n)) say(`${p.material}: ao size`);
    if (p.indices.length === 0 || p.indices.length % 3 !== 0) say(`${p.material}: index count ${p.indices.length}`);
    const P = p.positions;
    const N = p.normals;
    for (let i = 0; i < P.length; i++) if (!Number.isFinite(P[i] as number) || !Number.isFinite(N[i] as number)) { say(`${p.material}: a value is not finite`); break; }
    for (let i = 0; i < p.uvs.length; i++) if (!Number.isFinite(p.uvs[i] as number)) { say(`${p.material}: a uv is not finite`); break; }
    for (let i = 0; i < n; i++) {
      const l = Math.hypot(N[i * 3] as number, N[i * 3 + 1] as number, N[i * 3 + 2] as number);
      if (Math.abs(l - 1) > 2e-3) { say(`${p.material}: normal of length ${l.toFixed(4)}`); break; }
    }
    if (p.ao) for (let i = 0; i < n; i++) if (!((p.ao[i] as number) >= 0 && (p.ao[i] as number) <= 1)) { say(`${p.material}: ao outside 0..1`); break; }
    for (let i = 0; i < P.length; i += 3) {
      const x = P[i] as number;
      const y = P[i + 1] as number;
      const z = P[i + 2] as number;
      if (x < box.minX) box.minX = x;
      if (x > box.maxX) box.maxX = x;
      if (y < box.minY) box.minY = y;
      if (y > box.maxY) box.maxY = y;
      if (z < box.minZ) box.minZ = z;
      if (z > box.maxZ) box.maxZ = z;
    }
    const I = p.indices;
    for (let i = 0; i + 2 < I.length; i += 3) {
      const a = (I[i] as number) * 3;
      const b = (I[i + 1] as number) * 3;
      const c = (I[i + 2] as number) * 3;
      if (a >= P.length || b >= P.length || c >= P.length) { say(`${p.material}: index past the end`); break; }
      const ux = (P[b] as number) - (P[a] as number);
      const uy = (P[b + 1] as number) - (P[a + 1] as number);
      const uz = (P[b + 2] as number) - (P[a + 2] as number);
      const vx = (P[c] as number) - (P[a] as number);
      const vy = (P[c + 1] as number) - (P[a + 1] as number);
      const vz = (P[c + 2] as number) - (P[a + 2] as number);
      const gx = uy * vz - uz * vy;
      const gy = uz * vx - ux * vz;
      const gz = ux * vy - uy * vx;
      const gl = Math.hypot(gx, gy, gz);
      triangles++;
      // under half a square millimeter
      if (gl < 1e-6) { degenerate++; continue; }
      for (const k of [a, b, c]) {
        if ((gx * (N[k] as number) + gy * (N[k + 1] as number) + gz * (N[k + 2] as number)) / gl < 0.2) { reversed++; break; }
      }
    }
  }
  if (r.triangles !== triangles) say(`triangles says ${r.triangles}, the indices say ${triangles}`);
  return { problems, triangles, degenerate, reversed, box, materials };
}

function fingerprint(r: FacadeResult): string {
  let h = 2166136261;
  const eat = (bytes: Uint8Array) => {
    for (let i = 0; i < bytes.length; i++) h = Math.imul(h ^ (bytes[i] as number), 16777619);
  };
  for (const p of r.parts) {
    eat(new TextEncoder().encode(p.material));
    for (const a of [p.positions, p.normals, p.uvs, p.indices, p.ao ?? new Float32Array(0)]) eat(new Uint8Array(a.buffer, a.byteOffset, a.byteLength));
  }
  return `${r.parts.length}:${r.triangles}:${h >>> 0}`;
}

function inRing(ring: readonly XZ[], x: number, z: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i] as XZ;
    const b = ring[j] as XZ;
    if (a[1] > z !== b[1] > z && x < ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}
/** Inside the walls of the entry (anchor-relative point). */
function inSolid(e: BuildingEntry, x: number, z: number): boolean {
  const wx = x + e.anchor[0];
  const wz = z + e.anchor[2];
  return e.footprint.some((p) => inRing(p.outer, wx, wz) && !(p.holes ?? []).some((h) => inRing(h, wx, wz)));
}
function ringsOf(e: BuildingEntry): XZ[][] {
  return [...e.footprint.flatMap((p) => [p.outer, ...(p.holes ?? [])]), ...(e.parts ?? []).flatMap((p) => [p.footprint.outer, ...(p.footprint.holes ?? [])])];
}
/** Distance from a world point to the nearest outline edge, with that edge. */
function nearestEdge(rings: readonly XZ[][], x: number, z: number): { d: number; a: XZ; b: XZ } {
  let best = { d: Infinity, a: [0, 0] as XZ, b: [0, 0] as XZ };
  for (const ring of rings) {
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i] as XZ;
      const b = ring[(i + 1) % ring.length] as XZ;
      const dx = b[0] - a[0];
      const dz = b[1] - a[1];
      const l2 = dx * dx + dz * dz;
      const t = l2 > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / l2)) : 0;
      const d = Math.hypot(x - (a[0] + dx * t), z - (a[1] + dz * t));
      if (d < best.d) best = { d, a, b };
    }
  }
  return best;
}

interface Tri { ax: number; ay: number; az: number; bx: number; by: number; bz: number; cx: number; cy: number; cz: number; nx: number; ny: number; nz: number; part: MeshPart; i: number }
function* trianglesOf(r: FacadeResult): Generator<Tri> {
  for (const part of r.parts) {
    const P = part.positions;
    const N = part.normals;
    const I = part.indices;
    for (let i = 0; i + 2 < I.length; i += 3) {
      const a = (I[i] as number) * 3;
      const b = (I[i + 1] as number) * 3;
      const c = (I[i + 2] as number) * 3;
      yield {
        ax: P[a] as number, ay: P[a + 1] as number, az: P[a + 2] as number, bx: P[b] as number, by: P[b + 1] as number, bz: P[b + 2] as number,
        cx: P[c] as number, cy: P[c + 1] as number, cz: P[c + 2] as number, nx: N[a] as number, ny: N[a + 1] as number, nz: N[a + 2] as number, part, i,
      };
    }
  }
}

/**
 * Walls that stand on the outline must face away from the building. This reads the stored normals
 * only, not the winding, so it also catches a face that is consistently inside out.
 */
function wallsFacingIn(e: BuildingEntry, r: FacadeResult): number {
  const rings = ringsOf(e);
  let wrong = 0;
  for (const t of trianglesOf(r)) {
    if (Math.abs(t.ny) > 0.3) continue;
    const mx = (t.ax + t.bx + t.cx) / 3;
    const mz = (t.az + t.bz + t.cz) / 3;
    const near = nearestEdge(rings, mx + e.anchor[0], mz + e.anchor[2]);
    if (near.d > 0.02) continue;
    // faces in the wall plane only: the end of a sill or of a band also touches the outline, looking along it
    const el = Math.hypot(near.b[0] - near.a[0], near.b[1] - near.a[1]) || 1;
    if (Math.abs((t.nx * (near.b[0] - near.a[0]) + t.nz * (near.b[1] - near.a[1])) / el) > 0.2) continue;
    if (inSolid(e, mx + t.nx * 0.05, mz + t.nz * 0.05) || !inSolid(e, mx - t.nx * 0.05, mz - t.nz * 0.05)) wrong++;
  }
  return wrong;
}

/** Height of the highest face looking up over this anchor-relative point, or -Infinity. */
function roofHeightAt(r: FacadeResult, x: number, z: number): number {
  let best = -Infinity;
  for (const t of trianglesOf(r)) {
    if (t.ny < 0.05) continue;
    const det = (t.bz - t.cz) * (t.ax - t.cx) + (t.cx - t.bx) * (t.az - t.cz);
    if (Math.abs(det) < 1e-12) continue;
    const u = ((t.bz - t.cz) * (x - t.cx) + (t.cx - t.bx) * (z - t.cz)) / det;
    const v = ((t.cz - t.az) * (x - t.cx) + (t.ax - t.cx) * (z - t.cz)) / det;
    if (u < 0 || v < 0 || u + v > 1) continue;
    best = Math.max(best, u * t.ay + v * t.by + (1 - u - v) * t.cy);
  }
  return best;
}
/** Lowest point of the walls that face (nx, nz) and stand on one of these outlines. */
function wallFootFacing(e: BuildingEntry, r: FacadeResult, rings: readonly XZ[][], nx: number, nz: number): number {
  let low = Infinity;
  for (const t of trianglesOf(r)) {
    if (t.nx * nx + t.nz * nz < 0.95) continue;
    if (nearestEdge(rings, (t.ax + t.bx + t.cx) / 3 + e.anchor[0], (t.az + t.bz + t.cz) / 3 + e.anchor[2]).d > 0.02) continue;
    low = Math.min(low, t.ay, t.by, t.cy);
  }
  return low;
}

/** Is there a roof (a face looking up) over this anchor-relative point, above `above`? */
function roofOver(r: FacadeResult, x: number, z: number, above: number): boolean {
  for (const t of trianglesOf(r)) {
    if (t.ny < 0.05 || Math.max(t.ay, t.by, t.cy) < above) continue;
    const d1 = (x - t.bx) * (t.az - t.bz) - (t.ax - t.bx) * (z - t.bz);
    const d2 = (x - t.cx) * (t.bz - t.cz) - (t.bx - t.cx) * (z - t.cz);
    const d3 = (x - t.ax) * (t.cz - t.az) - (t.cx - t.ax) * (z - t.az);
    if (!((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0))) return true;
  }
  return false;
}

const familyOf = (key: string): string => materialDef(key).family;
const count = (r: FacadeResult, pick: (p: MeshPart) => boolean): number => r.parts.filter(pick).reduce((s, p) => s + p.indices.length / 3, 0);
/** Glass triangles on walls that face the compass bearing. */
function glassFacing(r: FacadeResult, bearingDeg: number): number {
  const b = (bearingDeg * Math.PI) / 180;
  let n = 0;
  for (const t of trianglesOf(r)) if (familyOf(t.part.material) === 'glass' && t.nx * Math.sin(b) - t.nz * Math.cos(b) > 0.9) n++;
  return n;
}

function mulberry(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------- the contract ----------

describe('buildFacade: the contract', () => {
  it('returns plain typed arrays that hang together, at every lod', () => {
    for (const lod of LODS) {
      const f = inspect(buildFacade(campusBlock('t1'), { lod }));
      expect(f.problems, `lod ${lod}`).toEqual([]);
      expect(f.triangles).toBeGreaterThan(10);
      expect(f.degenerate).toBe(0);
      expect(f.reversed).toBe(0);
    }
  });

  it('is deterministic, and does not depend on what was built before', () => {
    const a = campusBlock('det-a');
    const b = box('det-b', 9, 12, 3.2, { kind: 'house', material: { wall: 'wood', roof: 'roof_shingle', style: 'house' }, roof: { shape: 'gabled' } });
    for (const lod of LODS) {
      const first = fingerprint(buildFacade(a, { lod }));
      const other = fingerprint(buildFacade(b, { lod }));
      expect(fingerprint(buildFacade(a, { lod }))).toBe(first);
      expect(fingerprint(buildFacade(b, { lod }))).toBe(other);
      expect(fingerprint(buildFacade(JSON.parse(JSON.stringify(a)) as BuildingEntry, { lod }))).toBe(first);
    }
    // the seed is the id unless one is given, and a given seed decides
    expect(fingerprint(buildFacade(b, { lod: 0, seed: 5 }))).toBe(fingerprint(buildFacade({ ...b, id: 'other-id' }, { lod: 0, seed: 5 })));
    expect(fingerprint(buildFacade(b, { lod: 0, seed: 5 }))).not.toBe(fingerprint(buildFacade(b, { lod: 0, seed: 6 })));
  });

  it('puts positions relative to the anchor, in meters, with y = 0 at the base', () => {
    const e = entry('far', [{ outer: rect(520, -340, 30, 18) }], 12, { baseY: 7.5, anchor: [520, 7.5, -340] });
    for (const lod of LODS) {
      const r = buildFacade(e, { lod });
      const f = inspect(r);
      // the walls go into the ground; the roof is where the height says, measured from y = 0
      expect(f.box.minY).toBeCloseTo(-FOOT_DEPTH, 3);
      expect(roofHeightAt(r, 3, 2)).toBeGreaterThan(11);
      expect(roofHeightAt(r, 3, 2)).toBeLessThan(12.01);
      expect(f.box.maxY).toBeGreaterThan(11.5);
      expect(f.box.maxY).toBeLessThan(15);
      expect(f.box.minX).toBeGreaterThan(-18);
      expect(f.box.maxX).toBeLessThan(18);
      expect(f.box.minX).toBeLessThan(-14.9);
      expect(f.box.maxZ).toBeGreaterThan(8.9);
    }
  });

  it('turns walls outward whichever way the outline is wound, also around a courtyard', () => {
    const outer = rect(0, 0, 40, 30);
    const hole = rect(0, 0, 16, 10).reverse();
    const cases: [string, Polygon[]][] = [
      ['counter-clockwise', [{ outer }]],
      ['clockwise', [{ outer: outer.slice().reverse() }]],
      ['courtyard', [{ outer, holes: [hole] }]],
      ['courtyard wound the other way', [{ outer: outer.slice().reverse(), holes: [hole.slice().reverse()] }]],
      ['L shape', [{ outer: [[0, 0], [30, 0], [30, -10], [12, -10], [12, -24], [0, -24]] }]],
      ['two outlines', [{ outer: rect(0, 0, 20, 12) }, { outer: rect(40, 3, 14, 14) }]],
    ];
    for (const [name, footprint] of cases) {
      const e = entry(`out-${name}`, footprint, 13, { kind: 'university', material: { wall: 'concrete', roof: 'roof_gravel', style: 'academic' } });
      for (const lod of LODS) {
        const r = buildFacade(e, { lod });
        const f = inspect(r);
        expect(f.problems, `${name} lod ${lod}`).toEqual([]);
        expect(f.reversed, `${name} lod ${lod}: winding against normals`).toBe(0);
        expect(wallsFacingIn(e, r), `${name} lod ${lod}: walls facing in`).toBe(0);
      }
    }
  });

  it('closes every roof shape over the footprint and leaves a courtyard open', () => {
    const shapes = ['flat', 'gabled', 'hipped', 'shed', 'pyramidal', 'complex'] as const;
    for (const shape of shapes) {
      const e = box(`roof-${shape}`, 14, 9, 6, { kind: 'house', material: { wall: 'wood', roof: 'roof_shingle', style: 'house' }, roof: { shape, ridgeHeight: 8.6 } });
      for (const lod of LODS) {
        const r = buildFacade(e, { lod });
        expect(inspect(r).problems, `${shape} lod ${lod}`).toEqual([]);
        for (let ix = 0; ix < 9; ix++) {
          for (let iz = 0; iz < 7; iz++) {
            const x = -6.6 + (13.2 * ix) / 8;
            const z = -4.1 + (8.2 * iz) / 6;
            expect(roofOver(r, x, z, 3), `${shape} lod ${lod}: hole in the roof at ${x.toFixed(1)}, ${z.toFixed(1)}`).toBe(true);
          }
        }
        if (shape !== 'flat' && shape !== 'complex') expect(inspect(r).box.maxY, `${shape} lod ${lod}: ridge`).toBeGreaterThan(7.2);
      }
    }
    const court = entry('court', [{ outer: rect(0, 0, 40, 30), holes: [rect(0, 0, 16, 10).reverse()] }], 12, { kind: 'university', material: { wall: 'concrete', roof: 'roof_gravel', style: 'academic' } });
    for (const lod of LODS) {
      const r = buildFacade(court, { lod });
      expect(roofOver(r, 14, 0, 6), `lod ${lod}: roof over the wing`).toBe(true);
      expect(roofOver(r, -14, 11, 6), `lod ${lod}: roof over the corner`).toBe(true);
      expect(roofOver(r, 0, 0, 1), `lod ${lod}: the courtyard is roofed over`).toBe(false);
      expect(roofOver(r, 6, -3, 1), `lod ${lod}: the courtyard is roofed over`).toBe(false);
    }
  });

  it('gives uv in meters', () => {
    // On a wall, a step in uv is as long as the step in space it belongs to.
    const e = campusBlock('uv');
    const rings = ringsOf(e);
    for (const lod of LODS) {
      let seen = 0;
      const r = buildFacade(e, { lod });
      for (const t of trianglesOf(r)) {
        const fam = familyOf(t.part.material);
        if (Math.abs(t.ny) > 0.01 || fam === 'glass' || fam === 'void') continue;
        if (nearestEdge(rings, (t.ax + t.bx + t.cx) / 3, (t.az + t.bz + t.cz) / 3).d > 0.02) continue;
        const I = t.part.indices;
        const U = t.part.uvs;
        const P = t.part.positions;
        for (const [p, q] of [[0, 1], [1, 2], [2, 0]] as const) {
          const a = I[t.i + p] as number;
          const b = I[t.i + q] as number;
          const space = Math.hypot((P[a * 3] as number) - (P[b * 3] as number), (P[a * 3 + 1] as number) - (P[b * 3 + 1] as number), (P[a * 3 + 2] as number) - (P[b * 3 + 2] as number));
          const uv = Math.hypot((U[a * 2] as number) - (U[b * 2] as number), (U[a * 2 + 1] as number) - (U[b * 2 + 1] as number));
          expect(Math.abs(uv - space), `lod ${lod} ${t.part.material}`).toBeLessThan(0.002 + space * 0.002);
        }
        seen++;
      }
      expect(seen, `lod ${lod}: wall triangles checked`).toBeGreaterThan(8);
    }
  });

  it('keeps the silhouette from lod to lod and gets lighter', () => {
    for (const e of [campusBlock('sil-a'), box('sil-b', 11, 8, 3.1, { kind: 'house', material: { wall: 'wood', roof: 'roof_shingle', style: 'house' }, roof: { shape: 'hipped' } })]) {
      const [l0, l1, l2] = LODS.map((lod) => buildFacade(e, { lod })) as [FacadeResult, FacadeResult, FacadeResult];
      expect(l1.triangles).toBeLessThan(l0.triangles);
      expect(l2.triangles).toBeLessThan(l1.triangles);
      // lod 2 is massing and roof: no glass at all; lod 1 still has its windows
      expect(count(l2, (p) => familyOf(p.material) === 'glass')).toBe(0);
      expect(count(l1, (p) => familyOf(p.material) === 'glass')).toBeGreaterThan(0);
      const b0 = inspect(l0).box;
      for (const r of [l1, l2]) {
        const b = inspect(r).box;
        expect(Math.abs(b.maxY - b0.maxY)).toBeLessThan(1.5);
      }
    }
  });

  it('takes its walls into the ground, as far as the ground falls away', () => {
    const e = entry('slope', [{ outer: rect(100, -50, 20, 10) }], 9, { baseY: 5, anchor: [100, 5, -50] });
    const rings = ringsOf(e);
    // a slope falling to the east, 0.2 m per meter: level with the base at the anchor, 2 m under it at the east wall
    const ground = (x: number): number => 5 - (x - 100) * 0.2;
    for (const lod of LODS) {
      // nobody says where the ground is: every wall goes down by the default depth
      const blind = buildFacade(e, { lod });
      for (const [nx, nz] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) expect(wallFootFacing(e, blind, rings, nx, nz), `lod ${lod}`).toBeCloseTo(-FOOT_DEPTH, 4);
      // somebody does: every wall ends a margin below the lowest ground along it, and never above the base
      const r = buildFacade(e, { lod, groundAt: ground });
      expect(inspect(r).problems).toEqual([]);
      expect(wallFootFacing(e, r, rings, 1, 0), `lod ${lod} east`).toBeCloseTo(-2 - FOOT_MARGIN, 4);
      expect(wallFootFacing(e, r, rings, -1, 0), `lod ${lod} west`).toBeCloseTo(-FOOT_MARGIN, 4);
      expect(wallFootFacing(e, r, rings, 0, 1), `lod ${lod} south`).toBeCloseTo(-2 - FOOT_MARGIN, 4);
      expect(wallFootFacing(e, r, rings, 0, -1), `lod ${lod} north`).toBeCloseTo(-2 - FOOT_MARGIN, 4);
      // only the depth differs
      expect(r.triangles).toBe(blind.triangles);
      expect(inspect(r).box.maxY).toBeCloseTo(inspect(blind).box.maxY, 5);
      // a ground that can't answer is no ground
      const broken = buildFacade(e, { lod, groundAt: () => { throw new Error('no terrain here'); } });
      expect(fingerprint(broken)).toBe(fingerprint(blind));
      expect(fingerprint(buildFacade(e, { lod, groundAt: () => Number.NaN }))).toBe(fingerprint(blind));
    }
  });

  it('starts a taller part on the roof of the lower one beside it', () => {
    // lidar roof levels: a 30 x 20 m body whose roof is at 10 m, and a 10 x 8 m block rising out of its middle to 14 m
    const inner = rect(0, 0, 10, 8);
    const style = { wall: 'concrete', roof: 'roof_gravel', style: 'academic' };
    const e = entry('levels', [{ outer: rect(0, 0, 30, 20) }], 10, {
      kind: 'university', heightSource: 'lidar', material: style,
      parts: [{ footprint: { outer: rect(0, 0, 30, 20), holes: [inner.slice().reverse()] }, minHeight: 0, height: 10 }, { footprint: { outer: inner }, minHeight: 0, height: 14 }],
    });
    const plan = planBuilding(e, { lod: 0 });
    const low = plan?.volumes.find((v) => v.ground && Math.abs(v.deckT - 10) < 0.01);
    const tall = plan?.volumes.find((v) => v.ground && Math.abs(v.deckT - 14) < 0.01);
    expect(low && tall).toBeTruthy();
    // a lidar level is the roof itself; the parapet stands on top of it
    expect((low?.H ?? 0) - (low?.deckT ?? 0)).toBeGreaterThan(0.2);
    for (const run of tall?.runs ?? []) expect(run.baseT).toBeCloseTo(10, 6);
    for (const run of (low?.runs ?? []).filter((q) => q.ring > 0)) expect(run.hidden).toBe(true);
    for (const lod of LODS) {
      const r = buildFacade(e, { lod });
      expect(inspect(r).problems).toEqual([]);
      // the block's walls come down to the roof around it, not to the top of a parapet above it
      for (const [nx, nz] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) expect(wallFootFacing(e, r, [inner], nx, nz), `lod ${lod}`).toBeCloseTo(10, 4);
      // and that roof runs up to them
      // (half a meter out: nearer, the block's own coping hangs over)
      // far away the roof is a lid at the top of the parapet, and the walls of the block pass through it
      for (const [x, z] of [[-5.5, 0], [5.5, 0], [0, 4.5], [0, -4.5], [-12, 7]] as const) expect(roofHeightAt(r, x, z), `lod ${lod} at ${x}, ${z}`).toBeCloseTo(lod === 2 ? (low?.H ?? 0) : 10, 3);
      expect(roofHeightAt(r, 0, 0)).toBeGreaterThan(13.9);
    }
    // two roofs at one height are one roof: no wall and no parapet between them
    const twin = (h2: number) => planBuilding(entry('twin', [{ outer: rect(0, 0, 30, 20) }], 10, {
      kind: 'university', heightSource: 'lidar', material: style,
      parts: [{ footprint: { outer: rect(-7.5, 0, 15, 20) }, minHeight: 0, height: 10 }, { footprint: { outer: rect(7.5, 0, 15, 20) }, minHeight: 0, height: h2 }],
    }), { lod: 0 });
    const shared = (p: ReturnType<typeof planBuilding>) => (p?.volumes ?? []).map((v) => v.runs.filter((q) => Math.abs(q.ax) < 0.01 && Math.abs(q.bx) < 0.01)[0]);
    expect(shared(twin(10)).map((q) => q?.hidden)).toEqual([true, true]);
    // a step of 0.4 m: the higher one shows its wall from the lower roof up, the lower one nothing
    const stepped = shared(twin(10.4));
    expect(stepped.map((q) => q?.hidden)).toEqual([true, false]);
    expect(stepped[1]?.baseT).toBeCloseTo(10, 6);
  });

  it('never throws on a broken entry', () => {
    const bad: unknown[] = [
      entry('empty', [], 5),
      entry('nan', [{ outer: [[0, 0], [Number.NaN, 4], [5, 5]] }], 5),
      entry('two-points', [{ outer: [[0, 0], [4, 0]] }], 5),
      entry('sliver', [{ outer: [[0, 0], [30, 0], [30, 0.01], [0, 0.01]] }], 5),
      entry('point', [{ outer: [[1, 1], [1, 1], [1, 1], [1, 1]] }], 5),
      entry('doubled', [{ outer: [[0, 0], [0, 0], [8, 0], [8, 0], [8, -6], [0, -6], [0, -6]] }], 5),
      entry('bow-tie', [{ outer: [[0, 0], [10, -8], [10, 0], [0, -8]] }], 5),
      entry('tiny-shed', [{ outer: rect(0, 0, 2.5, 2) }], 2.1, { kind: 'shed' }),
      entry('no-height', [{ outer: rect(0, 0, 10, 8) }], Number.NaN),
      entry('negative-height', [{ outer: rect(0, 0, 10, 8) }], -4),
      entry('huge', [{ outer: rect(4e5, -3e5, 300, 220) }], 190, { levels: 60 }),
      { ...box('no-material', 10, 8, 5), material: undefined },
      { ...box('no-roof', 10, 8, 5), roof: undefined },
      { ...box('odd-parts', 10, 8, 5), parts: [null, { footprint: null, height: 3 }, { footprint: { outer: rect(0, 0, 3, 3) }, minHeight: 5, height: 'x' }] },
      { ...box('odd-spec', 10, 8, 5), facade: { confidence: 'guess', storeys: -3, windows: { type: 'spiral', bay: 0 }, sides: 'north', entrances: [{}, null, { bearingDeg: 'up', along: 9, width: -1, kind: 'trapdoor' }] } },
      { id: 7, footprint: [{ outer: rect(0, 0, 10, 8) }] },
    ];
    for (const raw of bad) {
      const e = raw as BuildingEntry;
      for (const lod of LODS) {
        const r = buildFacadeDetailed(e, { lod });
        expect(inspect(r).problems, `${String(e.id)} lod ${lod}`).toEqual([]);
        expect(Number.isFinite(r.triangles)).toBe(true);
      }
      expect(() => facadeDoorsDetailed(e)).not.toThrow();
      expect(() => doorLeaves(e)).not.toThrow();
    }
    expect(buildFacade(entry('empty', [], 5), { lod: 0 })).toEqual({ parts: [], triangles: 0 });
  });

  it('builds every style key, big and small, inside its budget and with known materials', () => {
    for (const key of [...STYLE_KEYS, 'no_such_style', '']) {
      const style = key === '' ? undefined : key;
      const big = box(`style-big-${key}`, 46, 24, 17, { kind: 'yes', tier: 'campus', material: { wall: 'concrete', roof: 'roof_gravel', style } });
      const small = box(`style-small-${key}`, 9, 11, 3.3, { kind: 'yes', material: { wall: 'stucco_tan', roof: 'roof_shingle', style }, roof: { shape: 'gabled' } });
      const tower = box(`style-tall-${key}`, 30, 26, 70, { kind: 'yes', levels: 22, material: { wall: 'concrete', roof: 'roof_gravel', style } });
      for (const e of [big, small, tower]) {
        for (const lod of LODS) {
          const r = buildFacadeDetailed(e, { lod });
          const f = inspect(r);
          expect(f.problems, `${e.id} lod ${lod}`).toEqual([]);
          expect(f.degenerate + f.reversed, `${e.id} lod ${lod}`).toBe(0);
          expect(r.stats.dropped, `${e.id} lod ${lod}`).toBe(0);
          expect(r.stats.style, `${e.id}`).not.toBeNull();
          expect(STYLE_KEYS).toContain(r.stats.style);
          if (lod === 0) expect(r.triangles, `${e.id}: budget`).toBeLessThanOrEqual(r.stats.budget);
          for (const m of f.materials) {
            expect(MATERIALS[m.split('#')[0] as string], `${e.id}: material ${m} is not in the palette`).toBeDefined();
            expect(FAMILIES).toContain(familyOf(m));
          }
        }
      }
      // a key the kit knows is used as it is, where the size allows
      if ((STYLE_KEYS as readonly string[]).includes(key) && !['parking_garage', 'house', 'shed', 'kiosk', 'apartment', 'commercial', 'academic'].includes(key)) {
        expect(buildFacadeDetailed(big, { lod: 2 }).stats.style).toBe(key);
      }
    }
  });

  it('keeps the generator free of three.js and the DOM', () => {
    const files = [...readdirSync(join(HERE, 'core')).filter((f) => f.endsWith('.ts')).map((f) => join(HERE, 'core', f)), join(HERE, 'index.ts'), join(HERE, 'street.ts')];
    expect(files.length).toBeGreaterThan(10);
    for (const file of files) {
      const text = readFileSync(file, 'utf8');
      expect(/from\s+['"]three(\/|['"])/.test(text), `${file} imports three.js`).toBe(false);
      expect(/\b(document|window|navigator|HTMLElement|requestAnimationFrame)\s*[.(]/.test(text), `${file} touches the DOM`).toBe(false);
      expect(/Math\.random\s*\(|Date\.now\s*\(|performance\.now\s*\(/.test(text), `${file} is not deterministic`).toBe(false);
    }
  });
});

// ---------- FacadeSpec ----------

describe('FacadeSpec', () => {
  const sides = (over: Record<number, object> = {}) => [0, 90, 180, 270].map((bearingDeg) => ({ bearingDeg, windows: { type: 'ribbon' as const, bay: 4 }, ...over[bearingDeg] }));

  it('takes colours, storeys and window types from the spec', () => {
    const plain = campusBlock('spec-a');
    const spec: FacadeSpec = { confidence: 'photo', wallColor: '#c9ab7c', trimColor: '#e4decb', roofColor: '#806050', storeys: 4, storeyHeight: 3.5, windows: { type: 'ribbon', bay: 4, frameColor: '#6b4033', glassTint: '#39424a' }, sides: sides() };
    const e = { ...plain, facade: spec };
    const r = buildFacade(e, { lod: 0 });
    const keys = [...inspect(r).materials];
    for (const hex of ['#c9ab7c', '#806050', '#6b4033', '#39424a']) expect(keys.some((k) => k.endsWith(hex)), `${hex} in ${keys.join(' ')}`).toBe(true);
    for (const k of keys) expect(MATERIALS[k.split('#')[0] as string], k).toBeDefined();
    expect((planBuilding(e, { lod: 0 })?.volumes[0]?.floors.length ?? 0) - 1).toBe(4);
    expect((planBuilding({ ...e, facade: { ...spec, storeys: 3 } }, { lod: 0 })?.volumes[0]?.floors.length ?? 0) - 1).toBe(3);
    // without the spec nothing of it shows
    expect([...inspect(buildFacade(plain, { lod: 0 })).materials].some((k) => k.includes('#'))).toBe(false);
  });

  it('counts storeys on the main body, not on a taller lift block', () => {
    // 10 storeys under the main roof at 38.6 m; a lift block of the same building reaches 42.5 m
    const main = rect(0, 0, 28, 20);
    const lift = rect(20, 0, 12, 20);
    const e = entry('tower', [{ outer: rect(4, 0, 36, 20) }], 38.6, {
      kind: 'university', tier: 'campus', heightSource: 'lidar', material: { wall: 'concrete', roof: 'roof_gravel', style: 'academic' },
      parts: [{ footprint: { outer: main }, minHeight: 0, height: 38.6 }, { footprint: { outer: lift }, minHeight: 0, height: 42.5 }],
      facade: { confidence: 'photo', storeys: 10, storeyHeight: 3.8, groundFloorHeight: 4.3, windows: { type: 'punched', bay: 3 } },
    });
    const plan = planBuilding(e, { lod: 0 });
    const vols = (plan?.volumes ?? []).filter((v) => v.ground && !v.roofbox);
    const body = vols.find((v) => Math.abs(v.deckT - 38.6) < 0.01);
    const block = vols.find((v) => Math.abs(v.deckT - 42.5) < 0.01);
    expect(body && body.floors.length - 1).toBe(10);
    expect(body?.floors[1]).toBeCloseTo(4.3, 2);
    // the lift block carries the same floor lines and is blank above the count
    expect(block?.floors.slice(0, 11).map((v) => Math.round(v * 100))).toEqual(body?.floors.map((v) => Math.round(v * 100)));
    expect(block?.blankFrom).toBe(10);
  });

  it('leaves a blank side blank and a windowless building without windows', () => {
    const base = campusBlock('spec-blank');
    const open = buildFacade({ ...base, facade: { confidence: 'photo', windows: { type: 'ribbon', bay: 4 }, sides: sides() } }, { lod: 0 });
    for (const b of [0, 90, 180, 270]) expect(glassFacing(open, b), `glass facing ${b}`).toBeGreaterThan(0);
    const shut = { ...base, facade: { confidence: 'photo' as const, windows: { type: 'ribbon' as const, bay: 4 }, sides: sides({ 90: { blank: true, windows: undefined } }), entrances: [{ bearingDeg: 180, along: 0.5, width: 1.8, kind: 'double' as const }] } };
    for (const lod of [0, 1] as const) {
      const r = buildFacade(shut, { lod });
      expect(glassFacing(r, 90), `lod ${lod}: glass on the blank side`).toBe(0);
      expect(glassFacing(r, 270), `lod ${lod}`).toBeGreaterThan(0);
    }
    const none = buildFacade({ ...base, facade: { confidence: 'photo', windows: { type: 'none' }, entrances: [{ bearingDeg: 180, along: 0.5, width: 1, kind: 'single' }] } }, { lod: 0 });
    expect(glassFacing(none, 0) + glassFacing(none, 90) + glassFacing(none, 270)).toBe(0);
  });

  it('cuts the entrances where the spec has them', () => {
    // the wall facing south (bearing 180) runs from x = -20 (left, seen from outside) to x = 20
    const e = { ...campusBlock('spec-door'), facade: { confidence: 'photo' as const, entrances: [{ bearingDeg: 180, along: 0.25, width: 1.8, kind: 'double' as const }, { bearingDeg: 90, along: 0.5, width: 1, kind: 'single' as const }] } };
    const doors = facadeDoors(e);
    expect(doors.length).toBe(2);
    const south = doors.find((d) => Math.abs(d.bearingDeg - 180) < 1);
    const east = doors.find((d) => Math.abs(d.bearingDeg - 90) < 1);
    expect(south && Math.abs(south.x - -10)).toBeLessThan(0.35);
    expect(south?.z).toBeCloseTo(10, 2);
    expect(south && south.width).toBeGreaterThan(1.5);
    expect(east?.x).toBeCloseTo(20, 2);
    expect(east && Math.abs(east.z)).toBeLessThan(0.35);
    expect(doors.every((d) => d.source === 'photo' && d.building === 'spec-door')).toBe(true);
    expect(doors.map((d) => d.id).sort()).toEqual(['spec-door:0', 'spec-door:1']);
  });

  it('gives a side its own wall and colour, and a stretch of a side its own rule', () => {
    // fields the shared type does not have yet: sides[].wall, sides[].wallColor, sides[].span
    const spec = {
      confidence: 'photo', wallColor: '#d8cfc0',
      sides: [{ bearingDeg: 180, wallColor: '#aa3322' }, { bearingDeg: 0, wall: 'brick' }, { bearingDeg: 90, wall: 'metal_panel', wallColor: '#6a7a88', blank: true }],
    } as unknown as FacadeSpec;
    const e = campusBlock('side-walls', { facade: spec });
    for (const lod of LODS) {
      const r = buildFacade(e, { lod });
      expect(inspect(r).problems, `lod ${lod}`).toEqual([]);
      const tris = [...trianglesOf(r)].filter((t) => Math.max(t.ay, t.by, t.cy) > 3);
      const on = (keep: (t: Tri) => boolean): Set<string> => new Set(tris.filter(keep).map((t) => t.part.material));
      const south = on((t) => t.nz > 0.9 && [t.az, t.bz, t.cz].every((z) => Math.abs(z - 10) < 0.02));
      const north = on((t) => t.nz < -0.9 && [t.az, t.bz, t.cz].every((z) => Math.abs(z + 10) < 0.02));
      const east = on((t) => t.nx > 0.9 && [t.ax, t.bx, t.cx].every((x) => Math.abs(x - 20) < 0.02));
      const west = on((t) => t.nx < -0.9 && [t.ax, t.bx, t.cx].every((x) => Math.abs(x + 20) < 0.02));
      expect(south.has('concrete#aa3322') && !south.has('concrete#d8cfc0'), `south, lod ${lod}: ${[...south].join(' ')}`).toBe(true);
      expect(north.has('brick_red') && !north.has('concrete#d8cfc0'), `north, lod ${lod}: ${[...north].join(' ')}`).toBe(true);
      expect(east.has('metal_panel#6a7a88') && !east.has('concrete#d8cfc0'), `east, lod ${lod}: ${[...east].join(' ')}`).toBe(true);
      expect(west.has('concrete#d8cfc0'), `west, lod ${lod}: ${[...west].join(' ')}`).toBe(true);
      for (const m of inspect(r).materials) expect(FAMILIES).toContain(materialDef(m).family);
    }
    // a U open to the south: the two wing ends and the back of the court face the same way and differ
    const u: XZ[] = [[-30, 20], [-15, 20], [-15, 0], [15, 0], [15, 20], [30, 20], [30, -15], [-30, -15]];
    const spans = {
      confidence: 'photo',
      sides: [{ bearingDeg: 180, wallColor: '#c9b089' }, { bearingDeg: 180, span: [0, 0.3], wall: 'brick', blank: true }, { bearingDeg: 180, span: [0.7, 1], wall: 'metal panel', wallColor: '#6a7a88' }],
    } as unknown as FacadeSpec;
    const ue = entry('u-walls', [{ outer: u }], 14, { kind: 'university', tier: 'campus', campus: true, material: { wall: 'concrete', roof: 'roof_gravel', style: 'academic' }, facade: spans });
    const plan = planBuilding(ue, { lod: 0 });
    const facingSouth = (plan?.volumes ?? []).flatMap((v) => v.runs).filter((r) => r.nz > 0.9).sort((a, b) => a.ax + a.bx - (b.ax + b.bx));
    expect(facingSouth.map((r) => r.wall)).toEqual(['brick_red', 'concrete#c9b089', 'metal_panel#6a7a88']);
    expect(facingSouth.map((r) => r.blank)).toEqual([true, false, false]);
    for (const lod of LODS) expect(inspect(buildFacade(ue, { lod })).problems, `u lod ${lod}`).toEqual([]);
  });

  it('sets windows in pairs and runs a strip of glass through the storeys', () => {
    // fields the shared type does not have yet: windows.group, windows.groupGap, windows.through
    const pairs = campusBlock('pairs', { facade: { confidence: 'photo', windows: { type: 'punched', width: 0.8, height: 1.8, bay: 4, group: 2, groupGap: 0.25 } } as unknown as FacadeSpec });
    const single = campusBlock('pairs', { facade: { confidence: 'photo', windows: { type: 'punched', width: 0.8, height: 1.8, bay: 4 } } });
    const windowsOf = (e: BuildingEntry) => (planBuilding(e, { lod: 0 })?.volumes ?? []).flatMap((v) => v.runs).map((r) => r.openings.filter((o) => o.kind === 'window'));
    const two = windowsOf(pairs);
    const one = windowsOf(single);
    two.forEach((wins, i) => expect(wins.length).toBe((one[i] as unknown[]).length * 2));
    // the two of a pair stand 0.25 m apart
    const top = (two[0] ?? []).filter((o) => o.floor === 2).sort((a, b) => a.s0 - b.s0);
    expect(top.length).toBeGreaterThan(3);
    expect((top[1] as { s0: number }).s0 - (top[0] as { s1: number }).s1).toBeCloseTo(0.25, 3);
    expect((top[0] as { s0: number; s1: number }).s1 - (top[0] as { s0: number }).s0).toBeCloseTo(0.8, 3);

    const strips = campusBlock('strips', { facade: { confidence: 'photo', sides: [{ bearingDeg: 180, windows: { type: 'slit', width: 0.7, bay: 3, through: true } }] } as unknown as FacadeSpec });
    const plan = planBuilding(strips, { lod: 0 });
    const south = (plan?.volumes ?? []).flatMap((v) => v.runs).find((r) => r.nz > 0.9);
    const floors = plan?.volumes[0]?.floors ?? [];
    const wins = (south?.openings ?? []).filter((o) => o.kind === 'window');
    expect(wins.length).toBeGreaterThan(5);
    expect(wins.length).toBeLessThanOrEqual(south?.bays.length ?? 0);
    // each runs past the floors: from the ground storey to the top one, or from above the door in the entrance bay
    for (const o of wins) {
      expect(o.t1).toBeGreaterThan(floors[2] as number);
      expect(o.t1 - o.t0).toBeGreaterThan((floors[2] as number) - (floors[1] as number));
    }
    expect(wins.filter((o) => o.t0 < (floors[1] as number)).length).toBeGreaterThanOrEqual(wins.length - 1);
    for (const e of [pairs, strips]) {
      for (const lod of LODS) {
        const r = buildFacadeDetailed(e, { lod });
        const f = inspect(r);
        expect(f.problems, `${e.id} lod ${lod}`).toEqual([]);
        expect(f.degenerate + f.reversed, `${e.id} lod ${lod}`).toBe(0);
        expect(r.triangles).toBeLessThanOrEqual(r.stats.budget);
      }
    }
  });

  it('survives any spec on real outlines', () => {
    const pool = loadEntries().entries;
    const rnd = mulberry(20261224);
    const pick = <T,>(list: readonly T[]): T => list[Math.floor(rnd() * list.length)] as T;
    const hex = () => pick(['#c9ab7c', '#fff', 'e4decb', 'red', '', '#12345', 7 as unknown as string]);
    const num = () => pick([0, -1, 0.3, 1, 2.2, 3.6, 4, 7.5, 40, 1e9, Number.NaN, '3' as unknown as number]);
    const win = () => ({ type: pick(['punched', 'ribbon', 'curtain', 'slit', 'none', 'gallery', 'bay', 5]), bay: num(), width: num(), height: num(), sill: num(), frameColor: hex(), glassTint: hex(), group: num(), groupGap: num(), depth: num(), through: rnd() < 0.3 });
    const step = Math.max(1, Math.floor(pool.length / 45));
    let built = 0;
    for (let i = 0; i < pool.length; i += step) {
      const spec = {
        style: pick(['academic', 'parking_garage', 'house', 'spanish revival', 'concrete dormitory', 'nonsense', '', 3]),
        wallColor: hex(), trimColor: hex(), roofColor: hex(), storeys: num(), storeyHeight: num(), groundFloorHeight: num(), windows: rnd() < 0.8 ? win() : undefined,
        sides: Array.from({ length: Math.floor(rnd() * 6) }, () => ({ bearingDeg: rnd() < 0.9 ? Math.round(rnd() * 720 - 180) : num(), windows: rnd() < 0.6 ? win() : undefined, blank: rnd() < 0.25, wallColor: hex(), wall: pick(['brick_red', 'concrete', 'nope', 4]), span: pick([[0, 0.5], [0.7, 0.2], [num(), num()], 'all', undefined]) })),
        entrances: Array.from({ length: Math.floor(rnd() * 5) }, () => ({ bearingDeg: Math.round(rnd() * 360), along: rnd() < 0.9 ? rnd() : num(), width: num(), kind: pick(['single', 'double', 'lobby', 'arcade', 'garage', 'hatch']) })),
        features: ['red tile roof', 'arcade', 'tower', 'fins'].filter(() => rnd() < 0.4),
        confidence: pick(['photo', 'text', 'guess']),
      };
      const e = { ...(pool[i] as BuildingEntry), facade: spec as unknown as FacadeSpec };
      for (const lod of LODS) {
        const r = buildFacadeDetailed(e, { lod });
        const f = inspect(r);
        expect(f.problems, `${e.id} lod ${lod} with ${JSON.stringify(spec)}`).toEqual([]);
        expect(f.degenerate, `${e.id} lod ${lod}`).toBe(0);
        expect(f.reversed, `${e.id} lod ${lod}`).toBe(0);
        if (lod === 0) expect(r.triangles, `${e.id} budget`).toBeLessThanOrEqual(Math.max(r.stats.budget, 1));
      }
      expect(() => facadeDoorsDetailed(e)).not.toThrow();
      built++;
    }
    expect(built).toBeGreaterThan(10);
  });
});

// ---------- doors ----------

describe('doors', () => {
  const block = campusBlock('b1');
  const link = (over: Partial<DoorLink> = {}): DoorLink => ({ id: 'b1:7', building: 'b1', x: 12.5, z: 10, bearingDeg: 180, width: 0.95, source: 'map', ...over });

  it('publishes its own entrances on the outline, facing out', () => {
    for (const e of [block, box('h1', 9, 12, 3.2, { kind: 'house', material: { wall: 'wood', roof: 'roof_shingle', style: 'house' }, roof: { shape: 'gabled' } })]) {
      const doors = facadeDoors(e);
      expect(doors.length).toBeGreaterThan(0);
      doors.forEach((d, n) => {
        expect(d.id).toBe(`${e.id}:${n}`);
        expect(d.building).toBe(e.id);
        expect(d.source).toBe('guess');
        expect(d.width).toBeGreaterThan(0.6);
        const near = nearestEdge(ringsOf(e), d.x, d.z);
        expect(near.d).toBeLessThan(0.01);
        // walking out, you leave the building behind
        const b = (d.bearingDeg * Math.PI) / 180;
        expect(inSolid(e, d.x - e.anchor[0] + Math.sin(b) * 0.3, d.z - e.anchor[2] - Math.cos(b) * 0.3)).toBe(false);
        expect(inSolid(e, d.x - e.anchor[0] - Math.sin(b) * 0.3, d.z - e.anchor[2] + Math.cos(b) * 0.3)).toBe(true);
      });
      // plain data: survives JSON, and asking twice gives the same answer
      expect(JSON.parse(JSON.stringify(doors))).toEqual(doors);
      expect(facadeDoors(e)).toEqual(doors);
    }
  });

  it('cuts a door from doors.json exactly where the file has it, and adds none of its own', () => {
    const rep = facadeDoorsDetailed(block, { doors: [link()] });
    expect(rep.unplaced).toEqual([]);
    expect(rep.doors.length).toBe(1);
    const d = rep.doors[0] as DoorLink;
    expect(d.id).toBe('b1:7');
    expect(d.source).toBe('map');
    expect(Math.hypot(d.x - 12.5, d.z - 10)).toBeLessThan(0.01);
    expect(d.bearingDeg).toBeCloseTo(180, 1);
    expect(d.width).toBeCloseTo(0.95, 2);
    // the leaf hangs in that opening
    const leaves = doorLeaves(block, { doors: [link()] });
    expect(leaves.length).toBe(1);
    const leaf = leaves[0]!;
    expect(leaf.door).toBe('b1:7');
    expect(Math.abs(leaf.hinge[0] - 12.5)).toBeLessThan(0.6);
    // set back by the depth of the doorway
    expect(Math.abs(leaf.hinge[2] - 10)).toBeLessThan(0.8);
    expect(leaf.width).toBeGreaterThan(0.8);
    expect(leaf.height).toBeGreaterThan(1.95);
    // and the wall is really open there: no wall triangle covers the middle of the doorway at 1 m
    const r = buildFacade(block, { lod: 0, doors: [link()], doorways: 'open' });
    let covered = 0;
    for (const t of trianglesOf(r)) {
      if (t.nz < 0.9 || Math.abs(t.az - 10) > 0.02) continue;
      const lo = Math.min(t.ax, t.bx, t.cx);
      const hi = Math.max(t.ax, t.bx, t.cx);
      if (lo < 12.4 && hi > 12.6 && Math.min(t.ay, t.by, t.cy) < 0.9 && Math.max(t.ay, t.by, t.cy) > 1.1 && lo > 12.5 - 0.45 && hi < 12.5 + 0.45) covered++;
    }
    expect(covered).toBe(0);
    // a wide record becomes a lobby front, a very wide one on a garage a driveway; both stay where they are
    const lobby = facadeDoors(block, { doors: [link({ id: 'b1:1', x: -4, width: 5 })] });
    expect(lobby.length).toBe(1);
    expect(Math.hypot((lobby[0] as DoorLink).x - -4, (lobby[0] as DoorLink).z - 10)).toBeLessThan(0.01);
  });

  it('narrows a door of doors.json that stands near the end of its wall, rather than moving or dropping it', () => {
    // 0.8 m from the corner of the block: two leaves do not fit, one does
    const rep = facadeDoorsDetailed(block, { doors: [link({ id: 'b1:4', x: 19.2, width: 2 })] });
    expect(rep.unplaced).toEqual([]);
    expect(rep.doors.map((d) => d.id)).toEqual(['b1:4']);
    const d = rep.doors[0] as DoorLink;
    expect(Math.hypot(d.x - 19.2, d.z - 10)).toBeLessThan(0.01);
    expect(d.width).toBeLessThan(1.5);
    expect(d.width).toBeGreaterThan(0.7);
    expect(inspect(buildFacade(block, { lod: 0, doors: [link({ id: 'b1:4', x: 19.2, width: 2 })] })).problems).toEqual([]);
  });

  it('gives a parking garage every driveway and door of doors.json, where the file has them', () => {
    const g = box('g1', 90, 50, 12.6, { kind: 'parking', levels: 4, material: { wall: 'concrete', roof: 'roof_concrete', style: 'parking_garage' } });
    const at = (n: number, x: number, z: number, bearingDeg: number, width: number): DoorLink => ({ id: `g1:${n}`, building: 'g1', x, z, bearingDeg, width, source: 'map' });
    // two driveways on the south side and one on the east, a pair of doors on the north and a single door near a corner
    const doors = [at(1, -20, 25, 180, 6), at(2, 10, 25, 180, 5), at(3, 45, 4, 90, 6), at(4, 0, -25, 0, 1.8), at(5, -42, 25, 180, 0.95)];
    const rep = facadeDoorsDetailed(g, { doors });
    expect(rep.unplaced).toEqual([]);
    expect(rep.doors.map((d) => d.id).sort()).toEqual(doors.map((d) => d.id));
    for (const want of doors) {
      const got = rep.doors.find((d) => d.id === want.id) as DoorLink;
      expect(Math.hypot(got.x - want.x, got.z - want.z), want.id).toBeLessThan(0.01);
      expect(got.width, want.id).toBeCloseTo(want.width, 2);
      expect(Math.abs(((got.bearingDeg - want.bearingDeg + 540) % 360) - 180), want.id).toBeLessThan(0.5);
    }
    for (const lod of LODS) {
      const r = buildFacadeDetailed(g, { lod, doors });
      expect(inspect(r).problems, `lod ${lod}`).toEqual([]);
      expect(r.triangles).toBeLessThanOrEqual(r.stats.budget);
    }
    // the wall is open down to the ground where the cars drive in: nothing in the wall plane covers a point 1 m up
    const inTri = (t: Tri, x: number, y: number): boolean => {
      const d1 = (x - t.bx) * (t.ay - t.by) - (t.ax - t.bx) * (y - t.by);
      const d2 = (x - t.cx) * (t.by - t.cy) - (t.bx - t.cx) * (y - t.cy);
      const d3 = (x - t.ax) * (t.cy - t.ay) - (t.cx - t.ax) * (y - t.ay);
      return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
    };
    const south = [...trianglesOf(buildFacade(g, { lod: 0, doors }))].filter((t) => t.nz > 0.9 && Math.abs(t.az - 25) < 0.02 && Math.abs(t.bz - 25) < 0.02 && Math.abs(t.cz - 25) < 0.02);
    expect(south.length).toBeGreaterThan(10);
    for (const x of [-20, 10, -22.5, 12]) expect(south.filter((t) => inTri(t, x, 1)).length, `driveway at ${x}`).toBe(0);
    // and closed beside them
    for (const x of [-24.5, 14.5]) expect(south.filter((t) => inTri(t, x, 0.5)).length, `wall at ${x}`).toBeGreaterThan(0);

    // with no data there is one way in for the cars, and the kit's own ids keep clear of the file's
    const own = facadeDoors(g);
    expect(own.filter((d) => d.width > 2.5).length).toBe(1);
    const mixed = facadeDoors(g, { doors: [at(0, 0, -25, 0, 0.95)] });
    expect(mixed.length).toBeGreaterThan(1);
    expect(new Set(mixed.map((d) => d.id)).size).toBe(mixed.length);
    expect(mixed.filter((d) => d.id === 'g1:0').length).toBe(1);
    expect(Math.hypot((mixed.find((d) => d.id === 'g1:0') as DoorLink).x, (mixed.find((d) => d.id === 'g1:0') as DoorLink).z + 25)).toBeLessThan(0.01);
    // a FacadeSpec may list several driveways too
    const spec: FacadeSpec = { confidence: 'photo', entrances: [{ bearingDeg: 180, along: 0.25, width: 6, kind: 'garage' }, { bearingDeg: 0, along: 0.5, width: 6, kind: 'garage' }] };
    const fromSpec = facadeDoors({ ...g, facade: spec });
    expect(fromSpec.filter((d) => d.width > 2.5).length).toBe(2);
  });

  it('reports a door that no wall can take, and never throws on rubbish', () => {
    const away = facadeDoorsDetailed(block, { doors: [link({ id: 'b1:9', x: 300, z: 300 }), link()] });
    expect(away.unplaced.map((u) => u.door.id)).toEqual(['b1:9']);
    expect(away.unplaced[0]?.why.length).toBeGreaterThan(5);
    expect(away.doors.map((d) => d.id)).toEqual(['b1:7']);
    const rubbish = [null, 5, 'door', {}, { building: 'b1' }, { building: 'b1', x: Number.NaN, z: 0 }, link({ building: 'someone-else', id: 'x:0' }), link({ id: 'b1:2', x: 1e9, z: -1e9, width: -5, source: 'nope' as DoorLink['source'] }), link({ id: 'b1:3', bearingDeg: Number.NaN, width: 900 })] as unknown as DoorLink[];
    for (const lod of LODS) {
      const r = buildFacadeDetailed(block, { lod, doors: rubbish });
      expect(inspect(r).problems, `lod ${lod}`).toEqual([]);
    }
    expect(() => facadeDoorsDetailed(block, { doors: rubbish })).not.toThrow();
    expect(() => doorLeaves(block, { doors: rubbish })).not.toThrow();
    expect(() => buildFacade(block, { lod: 0, doors: 'no' as unknown as DoorLink[] })).not.toThrow();
    // doors of another building change nothing
    expect(fingerprint(buildFacade(block, { lod: 0, doors: [link({ building: 'someone-else' })] }))).toBe(fingerprint(buildFacade(block, { lod: 0 })));
  });

  it('keeps the leaf apart when asked, so it can be hidden or swung', () => {
    const withLeaf = buildFacade(block, { lod: 0 });
    const dark = buildFacade(block, { lod: 0, doorways: 'dark' });
    const open = buildFacade(block, { lod: 0, doorways: 'open' });
    for (const r of [dark, open]) expect(inspect(r).problems).toEqual([]);
    const leaves = doorLeaves(block);
    expect(leaves.length).toBeGreaterThan(0);
    const leafTris = leaves.reduce((s, l) => s + l.triangles, 0);
    expect(withLeaf.triangles - open.triangles).toBe(leafTris);
    expect(dark.triangles).toBeGreaterThan(open.triangles);
    expect(inspect(dark).materials.has('doorway_dark')).toBe(true);
    expect(inspect(open).materials.has('doorway_dark')).toBe(false);
    expect(inspect(withLeaf).materials.has('doorway_dark')).toBe(false);
    const ids = new Set(facadeDoors(block).map((d) => d.id));
    for (const l of leaves) {
      expect(ids.has(l.door)).toBe(true);
      const f = inspect({ parts: l.parts, triangles: l.triangles });
      expect(f.problems).toEqual([]);
      expect(f.degenerate + f.reversed).toBe(0);
      // relative to the hinge foot: the leaf starts at the hinge, stands on its foot and is as wide as it says
      expect(Math.hypot(l.along[0], l.along[1])).toBeCloseTo(1, 5);
      expect(Math.hypot(l.out[0], l.out[1])).toBeCloseTo(1, 5);
      expect(f.box.minY).toBeGreaterThan(-0.01);
      expect(f.box.maxY).toBeLessThan(l.height + 0.01);
      const reach = Math.max(...[...trianglesOf({ parts: l.parts, triangles: l.triangles })].map((t) => t.ax * l.along[0] + t.az * l.along[1]));
      expect(reach).toBeLessThan(l.width + 0.01);
      expect(reach).toBeGreaterThan(l.width - 0.15);
      // the hinge is on the wall of the building, within the depth of a reveal
      expect(nearestEdge(ringsOf(block), l.hinge[0] + block.anchor[0], l.hinge[2] + block.anchor[2]).d).toBeLessThan(1.0);
    }
  });

  it('groups doors.json by building and walks a manifest', () => {
    const a = link();
    const b = link({ id: 'h1:0', building: 'h1' });
    expect(doorsByBuilding([a, b, null, 3, { id: 'x' }]).get('b1')).toEqual([a]);
    expect(doorsByBuilding({ version: 1, doors: [a, b] }).get('h1')).toEqual([b]);
    expect(doorsByBuilding('nothing').size).toBe(0);
    expect(doorsByBuilding(null).size).toBe(0);
    const modelled = { ...campusBlock('m1'), model: { path: 'models/landmarks/x.glb' } };
    const all = manifestDoors([block, modelled], { doors: doorsByBuilding([a]) });
    expect(all.map((d) => d.id)).toEqual(['b1:7']);
    expect(manifestDoors([block, modelled]).every((d) => d.building === 'b1')).toBe(true);
  });
});

// ---------- walls nobody named, roofs seen from above, balconies ----------

describe('colours and balconies', () => {
  const block = (id: string, x = 0, over: Partial<BuildingEntry> = {}): BuildingEntry =>
    entry(id, [{ outer: rect(x, 0, 30, 16) }], 12, { kind: 'apartments', material: { wall: 'stucco_tan', roof: 'roof_gravel', style: 'apartment' }, ...over });
  const wallOf = (e: BuildingEntry, o: object = {}): string | undefined => planBuilding(e, { lod: 0, ...o })?.spec.wall;
  const roofOf = (e: BuildingEntry, o: object = {}): string | undefined => planBuilding(e, { lod: 0, ...o })?.spec.roofMat;

  it('picks a wall for a block that arrives in the default of its kind, the same one every time', () => {
    const seen = new Set<string>();
    for (let i = 0; i < 40; i++) {
      const e = block(`free-${i}`);
      const p = planBuilding(e, { lod: 0 });
      expect(p?.wallFree, e.id).toBe(true);
      const wall = p?.spec.wall as string;
      expect(wallOf(e), e.id).toBe(wall);
      expect(MATERIALS[wall.split('#')[0] as string], wall).toBeDefined();
      seen.add(wall);
      // the pick is drawn apart from everything else: given another wall, the building is the same building
      const other = buildFacade(e, { lod: 0, wall: 'brick_red' });
      expect(other.triangles, e.id).toBe(buildFacade(e, { lod: 0 }).triangles);
    }
    expect(seen.size).toBeGreaterThan(6);
  });

  it('takes the wall it is given, unless the manifest or a spec names one', () => {
    const e = block('given');
    expect(wallOf(e, { wall: 'brick_red' })).toBe('brick_red');
    expect(wallOf(e, { wall: 'stucco_gray#a89c8a' })).toBe('stucco_gray#a89c8a');
    for (const bad of ['no_such_key', 'stucco_gray#zz', '', 7, null]) expect(wallOf(e, { wall: bad }), String(bad)).toBe(wallOf(e));
    // sills, belts and whatever else the style made of the wall follow it: the manifest's tan is gone
    const mats = [...inspect(buildFacade(e, { lod: 0, wall: 'stucco_sage' })).materials];
    expect(mats).toContain('stucco_sage');
    expect(mats).not.toContain('stucco_tan');
    // a wall somebody named stays
    const named = block('named', 0, { material: { wall: 'brick_buff', roof: 'roof_gravel', style: 'apartment' } });
    expect(planBuilding(named, { lod: 0 })?.wallFree).toBe(false);
    expect(wallOf(named, { wall: 'stucco_sage' })).toBe('brick_buff');
    const spec: BuildingEntry = { ...e, facade: { confidence: 'text', wallColor: '#a0b0c0' } };
    expect(wallOf(spec, { wall: 'brick_red' })).toBe('stucco_tan#a0b0c0');
    const side: BuildingEntry = { ...e, facade: { confidence: 'text', sides: [{ bearingDeg: 0, wallColor: '#a0b0c0' } as never] } };
    expect(wallOf(side, { wall: 'brick_red' })).toBe('stucco_tan');
    // and so does the wall of a kind of building the pass is not for
    expect(wallOf(campusBlock('not-free', { material: { wall: 'stucco_cream', roof: 'roof_gravel', style: 'academic' } }), { wall: 'brick_red' })).toBe('stucco_cream');
  });

  it('never gives two neighbours the same colour', () => {
    // a street of blocks 8 m apart, and a second row across the street
    const street = [
      ...Array.from({ length: 24 }, (_, i) => block(`row-${i}`, i * 38)),
      ...Array.from({ length: 24 }, (_, i) => entry(`far-${i}`, [{ outer: rect(i * 38 + 10, 40, 30, 16) }], 9, { kind: 'retail', material: { wall: 'stucco_cream', roof: 'roof_gravel', style: 'commercial' } })),
    ];
    const { walls, crowded } = wallNeighbours(street);
    expect(walls.size).toBe(48);
    expect(crowded).toEqual([]);
    expect(sameWallPairs(street, walls)).toEqual([]);
    // every building gets what the map says
    for (const e of street) expect(wallOf(e, { wall: walls.get(e.id) }), e.id).toBe(walls.get(e.id));
    // the same manifest gives the same map, in whatever order it comes
    expect([...wallColors(street)]).toEqual([...walls]);
    expect([...wallColors([...street].reverse())].sort()).toEqual([...walls].sort());
    // a wall that is not free is a neighbour like any other
    const fixed = block('fixed', 12 * 38 + 19, { material: { wall: 'brick_red', roof: 'roof_gravel', style: 'apartment' } });
    const around = wallNeighbours([...street, { ...fixed, footprint: [{ outer: rect(12 * 38 + 19, 20, 6, 6) }] }]);
    expect(around.walls.has('fixed')).toBe(false);
    expect(sameWallPairs([...street, { ...fixed, footprint: [{ outer: rect(12 * 38 + 19, 20, 6, 6) }] }], around.walls)).toEqual([]);
  });

  it('colours the roof as measured from above, under a spec read off a photo', () => {
    const e = block('roof');
    expect(roofOf(e)).toBe('roof_gravel');
    expect(roofOf(e, { roofColor: '#8a8d90' })).toBe('roof_gravel#8a8d90');
    expect(roofOf({ ...e, roofColor: '#8A8D90' } as BuildingEntry)).toBe('roof_gravel#8a8d90');
    for (const bad of ['grey', '#12', 5, null, {}]) expect(roofOf(e, { roofColor: bad }), String(bad)).toBe('roof_gravel');
    const described: BuildingEntry = { ...e, facade: { confidence: 'text', roofColor: '#806050' } };
    expect(roofOf(described)).toBe('roof_gravel#806050');
    expect(roofOf(described, { roofColor: '#8a8d90' })).toBe('roof_gravel#8a8d90');
    const photographed: BuildingEntry = { ...e, facade: { confidence: 'photo', roofColor: '#806050' } };
    expect(roofOf(photographed, { roofColor: '#8a8d90' })).toBe('roof_gravel#806050');
    // a colour and nothing else: the mesh is the same mesh
    const plain = buildFacade(e, { lod: 0 });
    const tinted = buildFacade(e, { lod: 0, roofColor: '#8a8d90' });
    expect(tinted.triangles).toBe(plain.triangles);
    expect([...inspect(tinted).materials]).toContain('roof_gravel#8a8d90');
    // a measured white is held down to what a white roof photographs as; darker colours pass untouched
    expect(roofOf(e, { roofColor: '#ffffff' })).toBe('roof_gravel#c4c4c4');
    expect(roofOf(e, { roofColor: '#d1d2d7' })).toMatch(/^roof_gravel#c[0-9a-f]c[0-9a-f]c[0-9a-f]$/);
    // the file of measured colours: only what was measured well, and no rubbish
    const file = { a: { srgb: '#C6C8CE', confidence: 'high', share: 0.4 }, b: { srgb: '#101010', confidence: 'low' }, c: '#abc', d: { srgb: 'red', confidence: 'high' }, e: 5, f: null };
    expect([...roofColorsFrom(file)]).toEqual([['a', '#c6c8ce'], ['c', '#aabbcc']]);
    for (const bad of [null, undefined, 4, 'x', [1, 2]]) expect(roofColorsFrom(bad).size).toBe(0);
    // a pitched roof takes it too
    const house = box('roof-house', 9, 11, 6, { kind: 'house', roof: { shape: 'gabled' }, material: { wall: 'wood_siding', roof: 'roof_shingle', style: 'house' } });
    expect(roofOf(house, { roofColor: '#5a5048' })?.endsWith('#5a5048')).toBe(true);
  });

  it('draws a balcony as a thin slab with a railing one sees through', () => {
    const e = block('balcony', 0, { height: 15 });
    const plan = planBuilding(e, { lod: 0 });
    expect(plan?.spec.balcony?.solid).toBe(false);
    let balconies = 0;
    for (const v of plan?.volumes ?? []) for (const r of v.runs) for (const o of r.openings) if (o.balcony) balconies++;
    expect(balconies).toBeGreaterThan(3);
    const wall = plan?.spec.wall as string;
    // how far a material reaches out beyond the outline, and how much of it there is
    const reach = (r: FacadeResult, mat: string, above = 2): number => {
      let out = 0;
      for (const p of r.parts) {
        if (p.material !== mat) continue;
        for (let i = 0; i < p.positions.length; i += 3) {
          if ((p.positions[i + 1] as number) < above) continue;
          out = Math.max(out, Math.abs(p.positions[i] as number) - 15, Math.abs(p.positions[i + 2] as number) - 8);
        }
      }
      return out;
    };
    const area = (r: FacadeResult, mat: string): number => {
      let a = 0;
      for (const p of r.parts) {
        if (p.material !== mat) continue;
        for (let i = 0; i < p.indices.length; i += 3) {
          const [ia, ib, ic] = [p.indices[i] as number, p.indices[i + 1] as number, p.indices[i + 2] as number];
          const v = (k: number, c: number): number => p.positions[k * 3 + c] as number;
          const ux = v(ib, 0) - v(ia, 0); const uy = v(ib, 1) - v(ia, 1); const uz = v(ib, 2) - v(ia, 2);
          const wx = v(ic, 0) - v(ia, 0); const wy = v(ic, 1) - v(ia, 1); const wz = v(ic, 2) - v(ia, 2);
          a += 0.5 * Math.hypot(uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx);
        }
      }
      return a;
    };
    const depth = plan?.spec.balcony?.depth as number;
    for (const lod of [0, 1] as const) {
      const r = buildFacade(e, { lod });
      // nothing of the wall stands out there: no parapet
      expect(reach(r, wall), `wall, lod ${lod}`).toBeLessThan(0.5);
      // the railing does, as far as the slab
      expect(reach(r, 'railing'), `railing, lod ${lod}`).toBeGreaterThan(depth - 0.1);
      expect(reach(r, 'concrete'), `slab, lod ${lod}`).toBeGreaterThan(depth - 0.1);
      // and it is mostly air: both faces of every bar together cover well under half of what a closed guard would
      const guard = balconies * (2.4 + 2 * depth) * 1.05;
      expect(area(r, 'railing') / guard, `railing area, lod ${lod}`).toBeLessThan(0.5);
      expect(area(r, 'railing') / guard, `railing area, lod ${lod}`).toBeGreaterThan(0.02);
    }
    // a spec can still ask for a parapet
    const solid: BuildingEntry = { ...e, facade: { confidence: 'text', features: ['solid stucco balconies'] } };
    expect(planBuilding(solid, { lod: 0 })?.spec.balcony?.solid).toBe(true);
    expect(reach(buildFacade(solid, { lod: 0 }), wall)).toBeGreaterThan(depth - 0.1);
  });

  it('lightens the railings of a tower before its windows, and stays in budget', () => {
    const tower = entry('many-balconies', [{ outer: rect(0, 0, 60, 30) }], 70, { kind: 'apartments', levels: 22, material: { wall: 'stucco_tan', roof: 'roof_gravel', style: 'apartment' } });
    const r = buildFacadeDetailed(tower, { lod: 0 });
    expect(r.triangles).toBeLessThanOrEqual(r.stats.budget);
    expect(inspect(r).problems).toEqual([]);
    expect([...inspect(r).materials]).toContain('railing');
  });
});

// ---------- the real manifest ----------

interface Loaded { entries: BuildingEntry[]; real: boolean }
let loaded: Loaded | null = null;
function loadEntries(): Loaded {
  if (loaded) return loaded;
  if (existsSync(MANIFEST_PATH)) {
    const m = JSON.parse(readFileSync(MANIFEST_PATH, 'utf8')) as Manifest;
    loaded = { entries: m.buildings, real: true };
  } else {
    const m = JSON.parse(readFileSync(join(HERE, 'fixtures', 'samples.json'), 'utf8')) as Manifest;
    loaded = { entries: m.buildings, real: false };
  }
  return loaded;
}

interface Row {
  id: string;
  name: string | null;
  style: string;
  tier: string;
  thrown: string | null;
  tris: [number, number, number];
  budget: number;
  detail: [number, number, number];
  problems: string[];
  degenerate: number;
  reversed: number;
  dropped: number;
  flipped: number;
  boxes: [Box3, Box3, Box3];
  /** Footprint and parts, anchor-relative. */
  foot: Box3;
  /** The highest thing the data knows about, above the base. */
  expectedTop: number;
  materials: string[];
  doors: DoorLink[];
  doorsOff: number;
  roundTrip: string | null;
  generated: boolean;
  /** Walls that begin above the roof they rise from, and parts that begin above the roof they stand on. */
  slots: number;
}

describe('every building of the manifest', () => {
  const rows: Row[] = [];
  let source: Loaded;
  let seconds = 0;

  beforeAll(() => {
    source = loadEntries();
    const t0 = Date.now();
    for (const e of source.entries) {
      const row: Row = {
        id: e.id, name: e.name, style: '', tier: e.tier, thrown: null, tris: [0, 0, 0], budget: 0, detail: [0, 0, 0], problems: [], degenerate: 0, reversed: 0, dropped: 0, flipped: 0,
        boxes: [] as unknown as [Box3, Box3, Box3], foot: { minX: Infinity, maxX: -Infinity, minY: 0, maxY: 0, minZ: Infinity, maxZ: -Infinity },
        expectedTop: 0, materials: [], doors: [], doorsOff: 0, roundTrip: null, generated: !e.model?.path, slots: 0,
      };
      rows.push(row);
      try {
        const mats = new Set<string>();
        LODS.forEach((lod) => {
          const r: FacadeBuild = buildFacadeDetailed(e, { lod });
          const f = inspect(r);
          row.tris[lod] = r.triangles;
          row.detail[lod] = r.stats.detail;
          row.boxes[lod] = f.box;
          row.problems.push(...f.problems.map((p) => `lod ${lod}: ${p}`));
          row.degenerate += f.degenerate;
          row.reversed += f.reversed;
          row.dropped += r.stats.dropped;
          row.flipped += r.stats.flipped;
          if (lod === 0) {
            row.style = r.stats.style ?? '';
            row.budget = r.stats.budget;
          }
          for (const m of f.materials) mats.add(m);
        });
        row.materials = [...mats];
        for (const ring of ringsOf(e)) {
          for (const q of ring) {
            const x = q[0] - e.anchor[0];
            const z = q[1] - e.anchor[2];
            if (x < row.foot.minX) row.foot.minX = x;
            if (x > row.foot.maxX) row.foot.maxX = x;
            if (z < row.foot.minZ) row.foot.minZ = z;
            if (z > row.foot.maxZ) row.foot.maxZ = z;
          }
        }
        row.expectedTop = Math.max(e.height, e.roof?.ridgeHeight ?? 0, ...(e.parts ?? []).map((p) => p.height));
        const plan = planBuilding(e, { lod: 0 });
        for (const va of plan?.volumes ?? []) {
          const roofs = (plan?.volumes ?? []).filter((vb) => vb !== va).map((vb) => vb.y0 + vb.deckT);
          if (!va.ground && !va.floating && !roofs.some((y) => va.y0 <= y + 1e-6 && va.y0 >= y - 0.31)) row.slots++;
          for (const run of va.runs) if (!run.hidden && run.baseT > 0.05 && !roofs.some((y) => Math.abs(y - va.y0 - run.baseT) < 1e-6)) row.slots++;
        }
        const rep = facadeDoorsDetailed(e);
        row.doors = rep.doors;
        const rings = ringsOf(e);
        for (const d of rep.doors) if (nearestEdge(rings, d.x, d.z).d > 0.05) row.doorsOff++;
        if (rep.doors.length > 0) {
          // hand the published doors back: the same doorways must come out, and none may be refused
          const again = facadeDoorsDetailed(e, { doors: rep.doors });
          if (again.unplaced.length > 0) row.roundTrip = `refused ${again.unplaced.map((u) => `${u.door.id} (${u.why})`).join(', ')}`;
          else if (again.doors.length !== rep.doors.length) row.roundTrip = `${rep.doors.length} doors became ${again.doors.length}`;
          else {
            for (const d of rep.doors) {
              const twin = again.doors.find((x) => x.id === d.id);
              if (!twin || Math.hypot(twin.x - d.x, twin.z - d.z) > 0.01) row.roundTrip = `${d.id} moved`;
            }
          }
        }
      } catch (err) {
        row.thrown = err instanceof Error ? `${err.message}\n${err.stack ?? ''}` : String(err);
      }
    }
    seconds = (Date.now() - t0) / 1000;
  }, 120_000);

  const built = () => rows.filter((r) => !r.thrown && r.tris[0] > 0);
  const list = (bad: Row[], show: (r: Row) => string) => bad.slice(0, 12).map((r) => `${r.id} ${r.name ?? ''} [${r.style}] ${show(r)}`);

  it('is the real manifest when there is one', () => {
    if (!source.real) console.warn('facade tests: public/data/manifest.json is missing, the 16-building fixture was used instead');
    expect(rows.length).toBe(source.entries.length);
    if (source.real) expect(rows.length).toBeGreaterThan(100);
    console.log(`facade tests: ${rows.length} buildings x 3 lods and their doors in ${seconds.toFixed(1)} s (${source.real ? 'public/data/manifest.json' : 'fixture'}); triangles per lod ${LODS.map((l) => rows.reduce((s, r) => s + r.tris[l], 0)).join(' / ')}`);
    expect(seconds).toBeLessThan(60);
  });

  it('builds without throwing, at three lods', () => {
    expect(list(rows.filter((r) => r.thrown), (r) => r.thrown ?? '')).toEqual([]);
    // nothing comes out empty at one lod and not at another
    expect(list(rows.filter((r) => !r.thrown && r.tris.some((t) => t === 0) !== r.tris.every((t) => t === 0)), (r) => r.tris.join('/'))).toEqual([]);
    expect(built().length).toBeGreaterThan(rows.length * 0.97);
  });

  it('gives valid arrays: sizes, indices, finite values, unit normals, ao in 0..1', () => {
    expect(list(rows.filter((r) => r.problems.length > 0), (r) => r.problems.join('; '))).toEqual([]);
  });

  it('has no degenerate triangles and none wound against its normals', () => {
    expect(list(rows.filter((r) => r.degenerate > 0), (r) => `${r.degenerate} degenerate`)).toEqual([]);
    expect(list(rows.filter((r) => r.reversed > 0), (r) => `${r.reversed} reversed`)).toEqual([]);
    expect(list(rows.filter((r) => r.dropped > 0), (r) => `${r.dropped} dropped by the writer`)).toEqual([]);
    // The writer turns round what it finds reversed. That is for slivers at spikes in an outline
    // (two on The 88); more than a handful would mean an emitter draws something inside out.
    const flipped = rows.reduce((s, r) => s + r.flipped, 0);
    expect(flipped, list(rows.filter((r) => r.flipped > 0), (r) => `${r.flipped} flipped`).join('\n')).toBeLessThanOrEqual(12);
    expect(rows.filter((r) => r.flipped > 0).length).toBeLessThanOrEqual(3);
  });

  it('stays inside the triangle budgets, and each lod is lighter than the one before', () => {
    expect(list(built().filter((r) => r.tris[0] > r.budget), (r) => `${r.tris[0]} > ${r.budget}`)).toEqual([]);
    expect(list(built().filter((r) => r.style === 'house' && r.tris[0] > 5000), (r) => `${r.tris[0]}`)).toEqual([]);
    expect(list(built().filter((r) => r.tris[0] > 40000), (r) => `${r.tris[0]}`)).toEqual([]);
    expect(list(built().filter((r) => r.tris[1] > r.tris[0] || r.tris[2] > r.tris[1]), (r) => r.tris.join(' / '))).toEqual([]);
    // far away a building is massing and roof: under 500 triangles for the most intricate house, about
    // 2,500 for the largest complex (Campus Village B, with some forty roof levels)
    expect(list(built().filter((r) => r.tris[2] > 3200), (r) => `${r.tris[2]} at lod 2`)).toEqual([]);
    expect(list(built().filter((r) => r.style === 'house' && r.tris[2] > 600), (r) => `${r.tris[2]} at lod 2`)).toEqual([]);
  });

  it('stands where the data says: on the base, on the footprint, as high as measured', () => {
    const b = built();
    // walls go FOOT_DEPTH into the ground (nobody passes a ground here), and nothing goes deeper
    expect(list(b.filter((r) => r.boxes.some((x) => x.minY < -FOOT_DEPTH - 0.001)), (r) => `lowest point ${Math.min(...r.boxes.map((x) => x.minY)).toFixed(2)}`)).toEqual([]);
    expect(list(b.filter((r) => r.style !== 'canopy' && r.boxes.some((x) => x.minY > -FOOT_DEPTH + 0.001)), (r) => `walls end at ${Math.max(...r.boxes.map((x) => x.minY)).toFixed(2)}`)).toEqual([]);
    // no slot between a roof and what rises from it or stands on it
    expect(list(rows.filter((r) => r.slots > 0), (r) => `${r.slots} walls or parts begin above the roof below them`)).toEqual([]);
    expect(list(b.filter((r) => r.boxes[0].minY > 0.3), (r) => `floats at ${r.boxes[0].minY.toFixed(2)}`)).toEqual([]);
    // Beyond the outline: eaves, sun shades, canopies, and the porch and steps of a house (up to 2.9 m measured).
    const over = (r: Row, x: Box3) => Math.max(r.foot.minX - x.minX, x.maxX - r.foot.maxX, r.foot.minZ - x.minZ, x.maxZ - r.foot.maxZ);
    expect(list(b.filter((r) => over(r, r.boxes[0]) > 3.3), (r) => `${over(r, r.boxes[0]).toFixed(2)} m outside the outline`)).toEqual([]);
    expect(list(b.filter((r) => over(r, r.boxes[0]) < -0.6), (r) => `${(-over(r, r.boxes[0])).toFixed(2)} m short of the outline`)).toEqual([]);
    // Above what was measured: a parapet (up to 1 m on a lidar roof level), roof gear, chimneys;
    // on a parking garage the stair heads and the light poles, which are invented.
    const above = (r: Row) => r.boxes[0].maxY - r.expectedTop;
    expect(list(b.filter((r) => above(r) > (r.style === 'parking_garage' ? 7 : 2.7)), (r) => `${above(r).toFixed(2)} m above the data`)).toEqual([]);
    // Below: one known case, the glass dome of the Janet Gray Hayes Rotunda, which the kit draws as a low hip.
    const dome = new Set(['w356876848']);
    expect(list(b.filter((r) => above(r) < -1.0 && !dome.has(r.id)), (r) => `${(-above(r)).toFixed(2)} m below the data`)).toEqual([]);
  });

  it('keeps its outline and height from lod to lod', () => {
    const b = built();
    const xz = (p: Box3, q: Box3) => Math.max(Math.abs(p.minX - q.minX), Math.abs(p.maxX - q.maxX), Math.abs(p.minZ - q.minZ), Math.abs(p.maxZ - q.maxZ));
    const y = (p: Box3, q: Box3) => Math.abs(p.maxY - q.maxY);
    const garage = (r: Row) => r.style === 'parking_garage';
    // lod 1: same silhouette (thin trim may go: 0.5 m). Garages lose their light poles.
    expect(list(b.filter((r) => xz(r.boxes[1], r.boxes[0]) > 0.6), (r) => `lod 1 outline off by ${xz(r.boxes[1], r.boxes[0]).toFixed(2)}`)).toEqual([]);
    expect(list(b.filter((r) => y(r.boxes[1], r.boxes[0]) > (garage(r) ? 6 : 2.6)), (r) => `lod 1 top off by ${y(r.boxes[1], r.boxes[0]).toFixed(2)}`)).toEqual([]);
    // lod 2: massing and roof. Porches, canopies, roof gear and masts are gone.
    expect(list(b.filter((r) => xz(r.boxes[2], r.boxes[0]) > 3.3), (r) => `lod 2 outline off by ${xz(r.boxes[2], r.boxes[0]).toFixed(2)}`)).toEqual([]);
    expect(list(b.filter((r) => y(r.boxes[2], r.boxes[0]) > (garage(r) ? 9 : 2.7)), (r) => `lod 2 top off by ${y(r.boxes[2], r.boxes[0]).toFixed(2)}`)).toEqual([]);
  });

  it('uses only materials the library knows', () => {
    const unknown = new Set<string>();
    for (const r of rows) for (const m of r.materials) if (!MATERIALS[m.split('#')[0] as string] || !FAMILIES.includes(familyOf(m))) unknown.add(m);
    expect([...unknown]).toEqual([]);
  });

  it('gives every building but sheds and canopies a door, on its outline, and takes its own doors back', () => {
    const b = built().filter((r) => r.generated);
    expect(list(b.filter((r) => r.doors.length === 0 && r.style !== 'shed' && r.style !== 'canopy'), () => 'no door')).toEqual([]);
    expect(list(b.filter((r) => r.doorsOff > 0), (r) => `${r.doorsOff} doors off the outline`)).toEqual([]);
    expect(list(b.filter((r) => r.roundTrip), (r) => r.roundTrip ?? '')).toEqual([]);
    const ids = b.flatMap((r) => r.doors.map((d) => d.id));
    expect(new Set(ids).size).toBe(ids.length);
    for (const r of b) for (const d of r.doors) expect(d.building).toBe(r.id);
  });

  it('places the doors of the real doors.json where that file has them', () => {
    const file = join(ROOT, 'public', 'data', 'nav', 'doors.json');
    if (!source.real || !existsSync(file)) return;
    const by = doorsByBuilding(JSON.parse(readFileSync(file, 'utf8')));
    let given = 0;
    let placed = 0;
    const errs: number[] = [];
    const bad: string[] = [];
    for (const e of source.entries) {
      const doors = by.get(e.id);
      if (!doors || e.model?.path) continue;
      given += doors.length;
      const rep = facadeDoorsDetailed(e, { doors });
      const ids = rep.doors.map((d) => d.id);
      if (new Set(ids).size !== ids.length) bad.push(`${e.id}: two doors share an id`);
      if (rep.doors.length + rep.unplaced.length < doors.length) bad.push(`${e.id}: a door is neither placed nor reported`);
      const rings = ringsOf(e);
      for (const want of doors) {
        const got = rep.doors.find((d) => d.id === want.id);
        if (!got) continue;
        placed++;
        const err = Math.hypot(got.x - want.x, got.z - want.z);
        errs.push(err);
        // never further than the reach to the wall plus the slide along it
        if (err > 3.6) bad.push(`${want.id}: ${err.toFixed(2)} m from where the file has it`);
        if (nearestEdge(rings, got.x, got.z).d > 0.05) bad.push(`${want.id}: off the outline`);
      }
      for (const lod of LODS) {
        const r = buildFacadeDetailed(e, { lod, doors });
        const f = inspect(r);
        if (f.problems.length > 0) bad.push(`${e.id} lod ${lod}: ${f.problems[0]}`);
        if (lod === 0 && r.triangles > r.stats.budget) bad.push(`${e.id}: ${r.triangles} triangles with its doors, budget ${r.stats.budget}`);
      }
    }
    expect(bad).toEqual([]);
    if (given === 0) return;
    errs.sort((a, b) => a - b);
    expect(placed / given).toBeGreaterThan(0.9);
    expect(errs[Math.floor(errs.length / 2)] as number).toBeLessThan(0.1);
  });

  it('gives no two neighbours the same wall colour', () => {
    if (!source.real) return;
    const { walls, crowded } = wallNeighbours(source.entries);
    expect(crowded).toEqual([]);
    expect(sameWallPairs(source.entries, walls)).toEqual([]);
    // the pass matters: left to themselves, some neighbours pick alike; and nobody keeps the one tan of before
    const used = new Set(walls.values());
    if (walls.size > 20) expect(used.size).toBeGreaterThan(8);
    for (const e of source.entries) {
      const wall = walls.get(e.id);
      if (wall === undefined) continue;
      const r = buildFacadeDetailed(e, { lod: 0, wall });
      expect(r.triangles, e.id).toBeLessThanOrEqual(r.stats.budget);
      expect([...inspect(r).materials], e.id).toContain(wall);
    }
  });

  it('builds the five sample buildings', () => {
    if (!source.real) return;
    for (const id of ['w25774770', 'w25774678', 'w25774762', 'w411545207', 'w363686754']) {
      const r = rows.find((x) => x.id === id);
      expect(r, id).toBeDefined();
      expect(r?.thrown, id).toBeNull();
      expect(r?.tris[0], id).toBeGreaterThan(500);
    }
  });

  it('finds the street side of most buildings from paths.json', () => {
    const file = join(ROOT, 'public', 'data', 'paths.json');
    if (!source.real || !existsSync(file)) return;
    const hints = streetHints(source.entries, JSON.parse(readFileSync(file, 'utf8')));
    expect(hints.size).toBeGreaterThan(source.entries.length * 0.8);
    for (const v of hints.values()) expect(Math.hypot(v[0], v[1])).toBeCloseTo(1, 4);
    // a hint changes where the front is, never whether the building builds
    let n = 0;
    for (const e of source.entries) {
      const front = hints.get(e.id);
      if (!front || n++ % 9 !== 0) continue;
      const r = buildFacadeDetailed(e, { lod: 0, frontDir: front });
      expect(inspect(r).problems, e.id).toEqual([]);
      expect(r.triangles, e.id).toBeLessThanOrEqual(r.stats.budget);
    }
  });
});
