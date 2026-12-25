/**
 * Build the ground from public/data in Node, print timings and counts, and draw the result.
 *
 *   npx tsx labs/nature/tools/ground-report.ts [out.png] [cx cz radius] [--bumpy] [--areas=<file.json>]
 *
 * --areas adds the areas of another file (an array, or an object with `areas`) to areas.json: a way to
 * try data that is not in public/data yet.
 *
 * The picture shows the actual triangles, coloured by surface, so overlaps, holes and slivers
 * are visible without the GPU.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import type { AreaFeature, Manifest, PathFeature, RoadGraph, StructuresFile, TerrainMeta, TreeRecord } from '../../../shared/types';
import { buildGround } from '../../../src/nature/ground/build';
import { openEdges, planArea } from '../../../src/nature/ground/check';
import { groundPlan } from '../../../src/nature/ground/input';
import { SURF_NAMES } from '../../../src/nature/ground/surfaces';
import { decodeTerrainBin, Terrain } from '../../../src/nature/terrain';
import { MEASURED, streetSurface } from '../../../src/streets/surface';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const data = join(root, 'public', 'data');
const json = <T>(name: string): T => JSON.parse(readFileSync(join(data, name), 'utf8')) as T;

const args = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const bumpy = process.argv.includes('--bumpy');
const out = args[0] ?? join(root, '.tmp', 'nature', 'ground.png');
const noPicture = process.argv.includes('--no-picture');
const cx = Number(args[1] ?? -20);
const cz = Number(args[2] ?? 10);
const radius = Number(args[3] ?? 130);

const meta = json<TerrainMeta>('terrain.json');
const bin = readFileSync(join(data, 'terrain.bin'));
let terrain = new Terrain(meta, decodeTerrainBin(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer, meta));
if (bumpy) {
  terrain = Terrain.fromFunction(meta.minX, meta.minZ, terrain.maxX, terrain.maxZ, 1, (x, z) => 1.2 * Math.sin(x / 23) * Math.cos(z / 31) + 0.004 * x);
}
const manifest = json<Manifest>('manifest.json');
const areas = json<AreaFeature[]>('areas.json');
const extra = process.argv.find((a) => a.startsWith('--areas='));
if (extra) {
  const d = JSON.parse(readFileSync(extra.slice(8), 'utf8')) as AreaFeature[] | { areas: AreaFeature[] };
  const have = new Set(areas.map((a) => a.id));
  for (const a of Array.isArray(d) ? d : d.areas) if (!have.has(a.id)) areas.push(a);
  console.log(`with ${areas.length - have.size} more areas from ${extra.slice(8)}`);
}
const paths = json<PathFeature[]>('paths.json');
const streets = bumpy ? null : streetSurface(json<RoadGraph>('nav/roads.json'), paths, MEASURED);
// the same plan the bake uses (ground/input.ts)
const plan = groundPlan({
  areas,
  paths,
  footprints: manifest.buildings.flatMap((b) => b.footprint),
  trees: json<TreeRecord[]>('trees.json'),
  bounds: { minX: meta.minX, minZ: meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
  streets,
  patches: bumpy ? [] : json<StructuresFile>('structures.json').terrain ?? [],
  props: json<{ id: string; x: number; z: number }[]>('props.json'),
});
const input = plan.input;

const t0 = performance.now();
const g = buildGround(input, terrain, plan.options);
const total = performance.now() - t0;
console.log(`build ${total.toFixed(0)} ms  (classify ${g.timing.classify.toFixed(0)}, partition ${g.timing.partition.toFixed(0)}, mesh ${g.timing.mesh.toFixed(0)})`);
console.log(`chunks ${g.mesh.chunks.length}  cells ${g.cells}  tolerance ${g.tolerance} m  triangles ${g.mesh.triangles}  vertices ${g.mesh.vertices}  grid angle ${((g.classified.gridAngle * 180) / Math.PI).toFixed(2)} deg`);
console.log(`polygons ${g.partition.polygons.length}  conforming vertices inserted ${g.partition.inserted}  flights of steps with treads ${g.mesh.flights.length} of ${g.classified.steps.length}  unrestored vertices ${g.mesh.unrestored}`);
let bytes = 0;
let maxTris = 0;
for (const c of g.mesh.chunks) {
  bytes += c.positions.byteLength + c.normals.byteLength + c.surf.byteLength + (c.positions.length / 3 > 65535 ? c.indices.byteLength : c.indices.byteLength / 2);
  maxTris = Math.max(maxTris, c.indices.length / 3);
}
console.log(`largest chunk ${maxTris} triangles`);
console.log(`geometry ${(bytes / 1048576).toFixed(1)} MB`);
console.log('dropped by filters:', JSON.stringify(g.classified.dropped));
let sum = 0;
let cellSum = 0;
for (let s = 0; s < g.partition.area.length; s++) {
  const a = g.partition.area[s]!;
  sum += a;
  cellSum += g.partition.cellArea[s]!;
  if (a > 0) console.log(`  ${SURF_NAMES[s]!.padEnd(9)} ${a.toFixed(0).padStart(8)} m2  ${String(g.mesh.trianglesBySurf[s]).padStart(7)} tris`);
}
console.log(`  walls/risers ${g.mesh.trianglesBySurf[255]} tris`);
console.log(`area sum ${sum.toFixed(2)} m2, after cell clipping ${cellSum.toFixed(2)} m2, domain ${g.partition.domainArea.toFixed(2)} m2, difference ${(sum - g.partition.domainArea).toFixed(4)} m2`);
const open = openEdges(g.mesh);
console.log(`triangle area (plan view) ${planArea(g.mesh).total.toFixed(2)} m2   open edges ${open.length}`);
for (const e of open.slice(0, 12)) console.log(`   open edge ${SURF_NAMES[e.surf]} (${e.ax.toFixed(3)}, ${e.az.toFixed(3)}) -> (${e.bx.toFixed(3)}, ${e.bz.toFixed(3)})  length ${Math.hypot(e.bx - e.ax, e.bz - e.az).toFixed(3)} m`);

// ---------- picture ----------
if (noPicture) process.exit(0);
const COLORS: Record<string, string> = {
  base: '#7a5a3c', lawn: '#5fae4c', concrete: '#c9c6bd', plates: '#dad2c0', pavers: '#a8573f', asphalt: '#6a6a6e', road: '#3c3c40',
  parking: '#55555a', curb: '#f2f2ee', slab: '#e6dcc8', court: '#3f8f6e', water: '#3a8ac0', garden: '#9c7a3a', soil: '#9a7b55', steps: '#ff00ff',
  urban: '#aaa69c', yard: '#a9b56a', treeWell: '#4a3524',
};
const W = 1600;
const scale = W / (2 * radius);
const px = (x: number): string => ((x - (cx - radius)) * scale).toFixed(1);
const pz = (z: number): string => ((z - (cz - radius)) * scale).toFixed(1);
const parts: string[] = [`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${W}" viewBox="0 0 ${W} ${W}"><rect width="100%" height="100%" fill="#ff2222"/>`];
for (const c of g.mesh.chunks) {
  if (c.max[0] < cx - radius || c.min[0] > cx + radius || c.max[2] < cz - radius || c.min[2] > cz + radius) continue;
  const p = c.positions;
  for (let t = 0; t < c.indices.length; t += 3) {
    const s = c.triSurf[t / 3]!;
    if (s === 255) continue;
    const a = c.indices[t]! * 3;
    const b = c.indices[t + 1]! * 3;
    const d = c.indices[t + 2]! * 3;
    const lawnEdge = s === 1 ? (c.surf[c.indices[t]! * 4 + 1]! + c.surf[c.indices[t + 1]! * 4 + 1]! + c.surf[c.indices[t + 2]! * 4 + 1]!) / 765 : 1;
    const fill = s === 1 && lawnEdge < 0.99 ? '#8a9a4a' : (COLORS[SURF_NAMES[s]!] ?? '#000');
    parts.push(`<path d="M${px(p[a]!)} ${pz(p[a + 2]!)}L${px(p[b]!)} ${pz(p[b + 2]!)}L${px(p[d]!)} ${pz(p[d + 2]!)}Z" fill="${fill}" stroke="#000" stroke-opacity="0.22" stroke-width="0.3"/>`);
  }
}
parts.push('</svg>');
const svg = parts.join('');
writeFileSync(out.replace(/\.png$/, '.svg'), svg);
await sharp(Buffer.from(svg)).png().toFile(out);
console.log('wrote', out);
