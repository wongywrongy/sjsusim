/**
 * Where does the triangulation leave a ring vertex unused (GroundMesh.unrestored), and is anything missing there?
 *
 *   npx tsx labs/nature/tools/ground-unrestored.ts [game|test]
 *
 * 'game' builds what the game ships (street outline, patches, props), 'test' what ground.test.ts builds.
 * Per vertex: how far it is from the mesh edge that passes it, the height step there and the area the
 * polygon lost. A vertex far from the edge with no area lost is the tip of a zero-width spike: nothing to see.
 */
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import earcut from 'earcut';
import type { AreaFeature, Manifest, PathFeature, RoadGraph, StructuresFile, TerrainMeta, TreeRecord } from '../../../shared/types';
import { buildGround } from '../../../src/nature/ground/build';
import type { StreetOutlines } from '../../../src/nature/ground/classify';
import { GROUND_FILES, groundPlan } from '../../../src/nature/ground/input';
import { restoreDroppedVertices } from '../../../src/nature/ground/mesh';
import { openEdges, planArea } from '../../../src/nature/ground/check';
import { decodeTerrainBin, Terrain } from '../../../src/nature/terrain';
import { MEASURED, streetSurface } from '../../../src/streets/surface';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const mode = process.argv[2] ?? 'game';
const pub = join(root, 'public');
const json = <T>(path: string): T => JSON.parse(readFileSync(join(pub, path), 'utf8')) as T;
const list = <T>(path: string, key: string): T[] => {
  const d = json<T[] | Record<string, T[]>>(path);
  return Array.isArray(d) ? d : (d[key] ?? []);
};
const meta = json<TerrainMeta>(GROUND_FILES.terrainMeta);
const bin = readFileSync(join(pub, GROUND_FILES.terrain));
const terrain = new Terrain(meta, decodeTerrainBin(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer, meta));
const paths = list<PathFeature>(GROUND_FILES.paths, 'paths');
const bounds = { minX: meta.minX, minZ: meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ };
const base = {
  areas: list<AreaFeature>(GROUND_FILES.areas, 'areas'),
  paths,
  footprints: json<Manifest>('data/manifest.json').buildings.flatMap((b) => b.footprint),
  trees: list<TreeRecord>(GROUND_FILES.trees, 'trees'),
  bounds,
};
let built;
if (mode === 'test') built = buildGround(base, terrain);
else {
  const s = streetSurface(json<RoadGraph>(GROUND_FILES.roads), paths, MEASURED);
  const streets: StreetOutlines = { roads: s.roads, ways: s.ways };
  const structures = existsSync(join(pub, GROUND_FILES.structures)) ? json<StructuresFile>(GROUND_FILES.structures) : null;
  const plan = groundPlan({ ...base, streets, patches: structures?.terrain ?? [], props: list<{ id: string; x: number; z: number }>(GROUND_FILES.props, 'props') });
  built = buildGround(plan.input, terrain, plan.options);
}
const SCALE = 1000;
const t = built.terrain ?? terrain;
const rows: { x: number; z: number; surf: number; gap: number; off: number; dy: number; n: number; polyArea: number }[] = [];
let polysHit = 0;
for (const poly of built.partition.polygons) {
  const rings = [poly.outer, ...poly.holes];
  const coords: number[] = [];
  const holeStarts: number[] = [];
  const ringRange: [number, number][] = [];
  let n = 0;
  for (let r = 0; r < rings.length; r++) {
    if (r > 0) holeStarts.push(n);
    const start = n;
    for (const pt of rings[r]!) {
      coords.push(pt.x / SCALE, pt.y / SCALE);
      n++;
    }
    ringRange.push([start, n]);
  }
  if (n < 3) continue;
  const tris = Array.from(earcut(coords, holeStarts, 2));
  if (restoreDroppedVertices(tris, n, ringRange, coords) === 0) continue;
  const key = (v: number): string => `${Math.round(coords[v * 2]! * 1000)},${Math.round(coords[v * 2 + 1]! * 1000)}`;
  const used = new Set<string>();
  let triArea = 0;
  for (let i = 0; i < tris.length; i += 3) {
    if (tris[i]! < 0) continue;
    const [a, b, c] = [tris[i]!, tris[i + 1]!, tris[i + 2]!];
    for (const v of [a, b, c]) used.add(key(v));
    triArea += Math.abs((coords[b * 2]! - coords[a * 2]!) * (coords[c * 2 + 1]! - coords[a * 2 + 1]!) - (coords[b * 2 + 1]! - coords[a * 2 + 1]!) * (coords[c * 2]! - coords[a * 2]!)) / 2;
  }
  let polyArea = 0;
  for (const [s, e] of ringRange) {
    let a = 0;
    for (let i = s; i < e; i++) {
      const j = i + 1 < e ? i + 1 : s;
      a += coords[i * 2]! * coords[j * 2 + 1]! - coords[j * 2]! * coords[i * 2 + 1]!;
    }
    polyArea += a / 2;
  }
  polyArea = Math.abs(polyArea);
  let hit = false;
  for (const [s, e] of ringRange) {
    const len = e - s;
    for (let i = s; i < e; i++) {
      if (used.has(key(i))) continue;
      hit = true;
      // the nearest used ring vertices before and after: the mesh edge runs between them
      let p = i;
      let q = i;
      for (let k = 1; k < len; k++) { p = s + ((i - s - k + len * 4) % len); if (used.has(key(p))) break; }
      for (let k = 1; k < len; k++) { q = s + ((i - s + k) % len); if (used.has(key(q))) break; }
      const ax = coords[p * 2]!, ay = coords[p * 2 + 1]!, bx = coords[q * 2]!, by = coords[q * 2 + 1]!;
      const vx = coords[i * 2]!, vy = coords[i * 2 + 1]!;
      const dx = bx - ax, dy = by - ay;
      const l2 = dx * dx + dy * dy;
      const u = l2 > 0 ? Math.max(0, Math.min(1, ((vx - ax) * dx + (vy - ay) * dy) / l2)) : 0;
      const off = Math.hypot(vx - (ax + dx * u), vy - (ay + dy * u));
      const hv = t.heightAt(vx, -vy);
      const he = t.heightAt(ax, -ay) * (1 - u) + t.heightAt(bx, -by) * u;
      rows.push({ x: vx, z: -vy, surf: poly.surf, gap: polyArea - triArea, off, dy: Math.abs(hv - he), n: len, polyArea });
    }
  }
  if (hit) polysHit++;
}
rows.sort((a, b) => b.off - a.off);
console.log(`[${mode}] mesh.unrestored ${built.mesh.unrestored}; ${rows.length} unused ring vertices in ${polysHit} polygons; triangles ${built.mesh.triangles}`);
const q = (f: (r: (typeof rows)[number]) => number, lim: number): number => rows.filter((r) => f(r) > lim).length;
console.log(`  off the mesh edge by > 1 mm: ${q((r) => r.off, 0.001)}, > 5 mm: ${q((r) => r.off, 0.005)}, > 2 cm: ${q((r) => r.off, 0.02)}, > 5 cm: ${q((r) => r.off, 0.05)}`);
console.log(`  height step > 1 cm: ${q((r) => r.dy, 0.01)}, > 3 cm: ${q((r) => r.dy, 0.03)}; missing area > 1 cm2: ${q((r) => Math.abs(r.gap), 1e-4)}, > 25 cm2: ${q((r) => Math.abs(r.gap), 25e-4)}`);
for (const r of rows.slice(0, 14)) console.log(`  (${r.x.toFixed(2)}, ${r.z.toFixed(2)}) surf ${r.surf} off ${(r.off * 1000).toFixed(1)} mm, dy ${(r.dy * 1000).toFixed(1)} mm, gap ${(r.gap * 1e4).toFixed(2)} cm2 of ${r.polyArea.toFixed(3)} m2, ring of ${r.n}`);
const open = openEdges(built.mesh);
const domain = (bounds.maxX - bounds.minX) * (bounds.maxZ - bounds.minZ);
console.log(`  open edges ${open.length}; plan area off by ${(planArea(built.mesh).total - domain).toFixed(3)} m2`);
