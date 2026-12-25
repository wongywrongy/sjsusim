import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import type { AreaFeature, Manifest, PathFeature, TerrainMeta, TreeRecord } from '../../../shared/types';
import { decodeTerrainBin, Terrain } from '../terrain';
import { buildGround } from './build';
import { openEdges, planArea } from './check';
import type { GroundInput } from './classify';
import { packChunk, packFrame, packGrid, snapChunk, unpackChunk } from './pack';
import { cleanRing } from './partition';
import { GroundQuery, type GroundHit } from './query';
import { CURB_DROP, SURF } from './surfaces';

const bounds = { minX: -60, minZ: -60, maxX: 60, maxZ: 60 };

/** A lawn with a walk across it, a street with a crossing walk, a brick path and a flight of steps. */
function scene(): GroundInput {
  const path = (id: string, kind: string, width: number, points: [number, number][], tags: Record<string, string> = {}): PathFeature => ({ id, kind, width, points, tags });
  const areas: AreaFeature[] = [
    { id: 'lawn', kind: 'grass', polygon: { outer: [[-40, 30], [20, 30], [20, -20], [-40, -20]] }, tags: {} },
    { id: 'campus', kind: 'campus', polygon: { outer: [[-55, 55], [40, 55], [40, -40], [-55, -40]] }, tags: {} },
  ];
  const paths: PathFeature[] = [
    path('street', 'residential', 8, [[50, -60], [50, 60]]),
    path('walk', 'footway', 2.5, [[-50, 5], [30, 5]]),
    path('brick', 'footway', 3, [[-10, -30], [-10, 40]], { surface: 'paving_stones' }),
    path('steps', 'steps', 2.4, [[-30, -25], [-30, -35]], { step_count: '6' }),
    path('indoor', 'corridor', 2, [[0, 0], [10, 10]]),
  ];
  return { areas, paths, footprints: [{ outer: [[25, 50], [35, 50], [35, 40], [25, 40]] }], trees: [{ x: 0, z: 15, crownRadius: 4 }, { x: -10, z: 20, crownRadius: 3 }], bounds };
}

const flat = (): Terrain => Terrain.flat(bounds.minX, bounds.minZ, bounds.maxX, bounds.maxZ, 0, 1);
const hill = (): Terrain => Terrain.fromFunction(bounds.minX, bounds.minZ, bounds.maxX, bounds.maxZ, 1, (x, z) => 0.1 * z + 0.8 * Math.sin(x / 14) * Math.cos(z / 17));

describe('ground on flat terrain', () => {
  const g = buildGround(scene(), flat());
  const q = new GroundQuery(g.mesh, flat());
  const hit: GroundHit = { y: 0, surf: 0, weight: 0, nx: 0, ny: 0, nz: 0 };

  it('covers the whole box exactly once', () => {
    const domain = (bounds.maxX - bounds.minX) * (bounds.maxZ - bounds.minZ);
    expect(planArea(g.mesh).total).toBeCloseTo(domain, 2);
    let sum = 0;
    for (const a of g.partition.area) sum += a;
    expect(sum).toBeCloseTo(domain, 2);
    expect(openEdges(g.mesh)).toHaveLength(0);
    expect(g.mesh.unrestored).toBe(0);
  });

  it('gives every point one surface, by priority', () => {
    const at = (x: number, z: number): number => {
      expect(q.sample(x, z, hit)).toBe(true);
      return hit.surf;
    };
    expect(at(-25, 20)).toBe(SURF.lawn); // open lawn
    expect(at(-25, 5)).toBe(SURF.concrete); // the walk wins over the lawn it crosses
    expect(at(-10, 20.9)).toBe(SURF.pavers); // brick path over lawn
    expect(at(50, 0)).toBe(SURF.road);
    expect(at(50, 5)).toBe(SURF.road); // a street wins over a walk drawn across it
    expect(at(45.9, 30)).toBe(SURF.curb);
    expect(at(44, 30)).toBe(SURF.concrete); // sidewalk apron beside the curb
    expect(at(30, 45)).toBe(SURF.slab); // under the building
    expect(at(30, 20)).toBe(SURF.base); // campus fill: planting bed
    expect(at(57.5, -50)).toBe(SURF.urban); // off-campus fill beyond the sidewalk
    expect(at(0, 15)).toBe(SURF.treeWell); // a tree standing in the lawn
    expect(at(-10, 20)).toBe(SURF.treeWell); // a tree standing in paving
    expect(at(5, 3)).toBe(SURF.lawn); // the indoor corridor is not ground
  });

  it('lowers the carriageway and walls the curb', () => {
    expect(q.heightAt(50, 0)).toBeCloseTo(-CURB_DROP, 5);
    expect(q.heightAt(44, 0)).toBeCloseTo(0, 5);
    expect(g.mesh.trianglesBySurf[255]).toBeGreaterThan(0);
    // wall faces look into the street: their normals point at the road centre line x = 50
    let checked = 0;
    for (const c of g.mesh.chunks) {
      for (let v = 0; v < c.positions.length / 3; v++) {
        if (!(c.surf[v * 4 + 2]! & 1)) continue;
        const x = c.positions[v * 3]!;
        const nx = c.normals[v * 4]! / 127;
        if (Math.abs(x - 46) < 0.01) expect(nx).toBeGreaterThan(0.9);
        if (Math.abs(x - 54) < 0.01) expect(nx).toBeLessThan(-0.9);
        checked++;
      }
    }
    expect(checked).toBeGreaterThan(0);
  });

  it('thins the grass at lawn edges only', () => {
    q.sample(-25, 20, hit);
    expect(hit.weight).toBe(1);
    q.sample(-25, 29.99, hit); // at the lawn's north edge (z = 30 is south... the edge either way)
    expect(hit.surf).toBe(SURF.lawn);
    expect(hit.weight).toBeLessThan(0.1);
    q.sample(-25, 29.85, hit);
    expect(hit.weight).toBeGreaterThan(0.3);
    expect(hit.weight).toBeLessThan(0.7);
  });

  it('draws steps on level ground as a strip of paving', () => {
    expect(g.mesh.flights).toHaveLength(0);
    expect(q.sample(-30, -30, hit)).toBe(true);
    expect(hit.surf).toBe(SURF.steps);
    expect(hit.y).toBe(0);
  });

  it('is deterministic', () => {
    const h = buildGround(scene(), flat());
    expect(h.mesh.chunks.length).toBe(g.mesh.chunks.length);
    for (let i = 0; i < g.mesh.chunks.length; i++) {
      expect(Buffer.from(h.mesh.chunks[i]!.positions.buffer).equals(Buffer.from(g.mesh.chunks[i]!.positions.buffer))).toBe(true);
      expect(Buffer.from(h.mesh.chunks[i]!.indices.buffer).equals(Buffer.from(g.mesh.chunks[i]!.indices.buffer))).toBe(true);
    }
  });
});

describe('ground on a hill', () => {
  const given = hill();
  const g = buildGround(scene(), given);
  // The ground is draped over a blurred copy of the terrain it is given; every height is measured against that copy.
  const terrain = g.terrain;
  const q = new GroundQuery(g.mesh, terrain);

  it('drapes over a gently blurred copy of the terrain', () => {
    expect(terrain).not.toBe(given);
    let worst = 0;
    for (let z = -50; z <= 50; z += 3.1) for (let x = -50; x <= 50; x += 2.9) worst = Math.max(worst, Math.abs(terrain.heightAt(x, z) - given.heightAt(x, z)));
    expect(worst).toBeGreaterThan(0);
    expect(worst).toBeLessThan(0.05); // these hills are 90 m long: a 3.5 m blur barely moves them
    expect(buildGround(scene(), given, { smooth: 0 }).terrain).toBe(given);
    const level = flat();
    expect(level.smoothed(3.5)).toBe(level);
  });

  it('stays watertight and keeps its area', () => {
    expect(openEdges(g.mesh)).toHaveLength(0);
    expect(g.mesh.unrestored).toBe(0);
    let sum = 0;
    for (const a of g.partition.cellArea) sum += a;
    expect(sum).toBeCloseTo((bounds.maxX - bounds.minX) * (bounds.maxZ - bounds.minZ), 1);
  });

  it('follows the terrain within twice the tolerance', () => {
    expect(g.cells).toBeGreaterThan(4);
    let worst = 0;
    for (let z = -58; z <= 58; z += 1.7) {
      for (let x = -58; x <= 44; x += 1.3) {
        const hit: GroundHit = { y: 0, surf: 0, weight: 0, nx: 0, ny: 0, nz: 0 };
        if (!q.sample(x, z, hit) || hit.surf === SURF.steps) continue;
        worst = Math.max(worst, Math.abs(hit.y - terrain.heightAt(x, z)));
      }
    }
    expect(worst).toBeLessThan(2 * g.tolerance + 1e-3);
  });

  it('puts every vertex on the terrain, plus its surface offset', () => {
    for (const c of g.mesh.chunks) {
      for (let t = 0; t < c.triSurf.length; t++) {
        const s = c.triSurf[t]!;
        if (s === 255 || s === SURF.steps) continue;
        const v = c.indices[t * 3]!;
        const x = c.positions[v * 3]!;
        const z = c.positions[v * 3 + 2]!;
        const offset = s === SURF.road || s === SURF.parking ? -CURB_DROP : s === SURF.water ? -0.1 : 0;
        expect(c.positions[v * 3 + 1]!).toBeCloseTo(terrain.heightAt(x, z) + offset, 3);
      }
    }
  });

  it('builds the flight of steps between the ground at its two ends', () => {
    expect(g.mesh.flights).toHaveLength(1);
    const lo = Math.min(terrain.heightAt(-30, -25), terrain.heightAt(-30, -35));
    const hi = Math.max(terrain.heightAt(-30, -25), terrain.heightAt(-30, -35));
    expect(hi - lo).toBeGreaterThan(0.3);
    const ys = new Set<number>();
    for (const c of g.mesh.chunks) {
      for (let t = 0; t < c.triSurf.length; t++) {
        if (c.triSurf[t] !== SURF.steps) continue;
        ys.add(Math.round(c.positions[c.indices[t * 3]! * 3 + 1]! * 1000) / 1000);
      }
    }
    const treads = [...ys].sort((a, b) => a - b);
    expect(treads.length).toBeGreaterThanOrEqual(2);
    expect(treads[treads.length - 1]!).toBeCloseTo(hi, 3); // top tread flush with the upper ground
    const riser = treads[1]! - treads[0]!;
    expect(riser).toBeGreaterThan(0.09);
    expect(riser).toBeLessThan(0.21);
    // walking up the flight never drops below the low end or rises above the high end
    for (let z = -25.05; z >= -34.95; z -= 0.1) {
      const y = q.heightAt(-30, z);
      expect(y).toBeGreaterThanOrEqual(lo - 1e-3);
      expect(y).toBeLessThanOrEqual(hi + 1e-3);
    }
  });
});

describe('ring cleanup', () => {
  it('cuts spikes and repeats, keeps real collinear vertices', () => {
    const P = (x: number, y: number) => ({ x, y });
    expect(cleanRing([P(0, 0), P(10, 0), P(5, 0), P(5, 5)])).toEqual([P(0, 0), P(5, 0), P(5, 5)]);
    expect(cleanRing([P(0, 0), P(5, 0), P(10, 0), P(10, 10), P(0, 10)])).toHaveLength(5);
    expect(cleanRing([P(0, 0), P(0, 0), P(4, 0), P(4, 4), P(0, 0)])).toEqual([P(0, 0), P(4, 0), P(4, 4)]);
    expect(cleanRing([P(0, 0), P(4, 0), P(0, 0)])).toEqual([]);
  });
});

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const data = join(root, 'public', 'data');
const haveData = ['areas.json', 'paths.json', 'manifest.json', 'terrain.json', 'terrain.bin', 'trees.json'].every((f) => existsSync(join(data, f)));

describe('ground packed into files', () => {
  it('comes back as it was built, on a 4 mm grid', () => {
    const g = buildGround(scene(), hill());
    const frame = packFrame(g.mesh);
    for (const c of g.mesh.chunks) {
      const before = Float32Array.from(c.positions);
      const grid = packGrid(frame, c.ix, c.iz);
      snapChunk(c, grid);
      let moved = 0;
      for (let i = 0; i < before.length; i++) moved = Math.max(moved, Math.abs(before[i]! - c.positions[i]!));
      expect(moved).toBeLessThan(0.0021);
      const back = unpackChunk(packChunk(c, grid), c, grid);
      expect(back.positions).toEqual(c.positions);
      expect(back.normals).toEqual(c.normals);
      expect(back.surf).toEqual(c.surf);
      expect(back.indices).toEqual(c.indices);
      expect(back.triSurf).toEqual(c.triSurf);
    }
  });

  it('survives jumps across the whole chunk and across the index range', () => {
    const grid = { x0: -2, z0: -2, step: 0.004, yStep: 0.001, yBase: -1 };
    const positions = new Float32Array([254, 60, 0.4, 0, 0, 256, 128, 30, 1, 0.004, 0.001, 255.996]);
    const chunk = {
      ix: 0,
      iz: 0,
      min: [0, 0, 0] as [number, number, number],
      max: [256, 60, 256] as [number, number, number],
      positions,
      normals: new Int8Array([0, 127, 0, 0, -127, 0, 0, 0, 90, -90, 3, 0, 0, 0, 127, 0]),
      surf: new Uint8Array([1, 255, 0, 0, 17, 0, 1, 0, 6, 128, 0, 0, 255, 1, 1, 0]),
      indices: new Uint32Array([3, 0, 1, 1, 2, 3]),
      triSurf: new Uint8Array([1, 255]),
    };
    snapChunk(chunk, grid);
    const back = unpackChunk(packChunk(chunk, grid), chunk, grid);
    expect(back.positions).toEqual(chunk.positions);
    expect(back.normals).toEqual(chunk.normals);
    expect(back.surf).toEqual(chunk.surf);
    expect(back.indices).toEqual(chunk.indices);
    expect(back.triSurf).toEqual(chunk.triSurf);
    expect(() => packChunk({ ...chunk, positions: new Float32Array([300, 0, 0]) }, grid)).toThrow();
  });
});

describe('ground query on a ground that arrives in parts', () => {
  it('answers from the fallback until the chunk is there', () => {
    const g = buildGround(scene(), flat());
    const chunks = g.mesh.chunks.splice(0);
    const q = new GroundQuery(g.mesh, { heightAt: () => 99 }, 0.3);
    expect(q.covers(0, 0)).toBe(false);
    expect(q.heightAt(-20, 10)).toBe(99);
    for (const c of chunks) q.addChunk(c);
    expect(q.covers(0, 0)).toBe(true);
    expect(q.heightAt(-20, 10)).toBeCloseTo(0, 5);
    expect(q.mesh.chunks.length).toBe(chunks.length);
    expect(q.gridAngle).toBe(0.3);
  });
});

describe.skipIf(!haveData)('ground from public/data', () => {
  it('partitions the real map without gaps, overlaps or a triangle blow-up', () => {
    const json = <T>(name: string): T => JSON.parse(readFileSync(join(data, name), 'utf8')) as T;
    const meta = json<TerrainMeta>('terrain.json');
    const bin = readFileSync(join(data, 'terrain.bin'));
    const terrain = new Terrain(meta, decodeTerrainBin(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer, meta));
    const b = { minX: meta.minX, minZ: meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ };
    const g = buildGround(
      {
        areas: json<AreaFeature[]>('areas.json'),
        paths: json<PathFeature[]>('paths.json'),
        footprints: json<Manifest>('manifest.json').buildings.flatMap((e) => e.footprint),
        trees: json<TreeRecord[]>('trees.json'),
        bounds: b,
      },
      terrain,
    );
    const domain = (b.maxX - b.minX) * (b.maxZ - b.minZ);
    let sum = 0;
    for (const a of g.partition.cellArea) sum += a;
    // Clipper rounds to millimeters; over 5000 polygons that adds up to a few square decimeters
    expect(Math.abs(sum - domain)).toBeLessThan(2);
    expect(Math.abs(planArea(g.mesh).total - domain)).toBeLessThan(15);
    // slivers thinner than the 2 mm conforming tolerance may leave a few unmatched edges
    expect(openEdges(g.mesh).length).toBeLessThan(40);
    // Ring vertices the triangulation left out. The count is not a fault by itself: on the map of 2026-12-25
    // (after the city's 251 sidewalks, 195 curbs and 66 bikeways came in) all 52 are tips of zero-width spikes
    // where two outlines meet. No polygon lost more than 0.01 cm2 there, the height step is under 4 mm, and the
    // game's own build (street outline, patches) has 12. Measure with labs/nature/tools/ground-unrestored.ts.
    // A triangle that is really missing leaves open edges and is caught above; this only catches a blow-up.
    expect(g.mesh.unrestored).toBeLessThan(200);
    expect(g.mesh.triangles).toBeLessThan(400_000);
  });
});
