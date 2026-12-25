/**
 * Builds the ground and everything painted on it in Node: counts, and plan pictures without a GPU.
 *   npx tsx labs/streets/tools/report.ts [x,z,half ...]      pictures go to .tmp/streets/paint_*.png
 */
import { mkdirSync, readFileSync } from 'node:fs';
import sharp from 'sharp';
import { buildGround } from '../../../src/nature/ground/build';
import { GroundQuery } from '../../../src/nature/ground/query';
import { decodeTerrainBin, Terrain } from '../../../src/nature/terrain';
import { drape } from '../../../src/streets/drape';
import { INK, paintStreets } from '../../../src/streets/paint';
import { MEASURED, curbLines, streetSurface } from '../../../src/streets/surface';

const J = (f: string) => JSON.parse(readFileSync(`public/data/${f}`, 'utf8'));
const meta = J('terrain.json');
const bin = readFileSync('public/data/terrain.bin');
const terrain = new Terrain(meta, decodeTerrainBin(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer, meta));
const paths = J('paths.json');
const roads = J('nav/roads.json');
const walk = J('nav/walk.json');
const surface = streetSurface(roads, paths, MEASURED);
const input = {
  areas: J('areas.json'), paths, streets: surface,
  footprints: J('manifest.json').buildings.flatMap((b: { footprint: unknown[] }) => b.footprint),
  trees: J('trees.json').map((t: { x: number; z: number; crownRadius: number }) => ({ x: t.x, z: t.z, crownRadius: t.crownRadius })),
  bounds: { minX: meta.minX, minZ: meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
};
const hooked = readFileSync('src/nature/ground/classify.ts', 'utf8').includes('streets?:');
if (!hooked) input.areas = [...input.areas, ...surface.roads.map((polygon, i) => ({ id: `s${i}`, kind: 'parking', polygon, tags: {} }))];
let t = performance.now();
const g = buildGround(input as Parameters<typeof buildGround>[0], terrain);
console.log(`ground ${(performance.now() - t).toFixed(0)} ms, ${g.mesh.triangles} triangles, outline hook in the ground: ${hooked}`);
const query = new GroundQuery(g.mesh, g.terrain);
t = performance.now();
const schools = input.areas.filter((a: { kind: string }) => a.kind === 'school_grounds').map((a: { polygon: { outer: [number, number][] } }) => a.polygon.outer[0]);
const shapes = paintStreets({ roads, walk, paths, curbs: curbLines(roads, paths, MEASURED), surface, schools });
const t1 = performance.now();
const t3 = performance.now();
const d = await drape(shapes, query);
const names = Object.keys(INK);
console.log(`paint ${(t1 - t).toFixed(0)} ms, ${shapes.length} shapes; draping ${(performance.now() - t3).toFixed(0)} ms, ${d.triangles} triangles in ${d.chunks.length} chunks, largest ${Math.max(...d.chunks.map((c) => c.indices.length / 3))}`);
console.log(names.map((n, i) => `${n} ${d.byInk[i]}`).join(', '));
console.log(`${(d.chunks.reduce((n, c) => n + c.positions.byteLength + c.normals.byteLength + c.ink.byteLength + c.indices.byteLength, 0) / 1e6).toFixed(1)} MB`);
if ((globalThis as { process?: NodeJS.Process }).process!.argv.includes('--counts')) process.exit(0);

mkdirSync('.tmp/streets', { recursive: true });
const INKS = ['#1a1a1a55', '#a5a39a', '#33333388', '#6b4a2a', '#2f9a5a', '#f4f4ee', '#f0b81e'];
const SURFS: Record<number, string> = { 1: '#5a8f4a', 4: '#a8573f', 5: '#77777c', 6: '#4a4a4e', 7: '#5c5c60', 8: '#e8e8e2', 9: '#8b7f6a' };
const places = process.argv.slice(2).filter((a) => /^-?\d/.test(a)).map((a) => a.split(',').map(Number));
for (const [cx, cz, h] of (places.length ? places : [[-246, -65, 45], [39, -240, 45], [313, -405, 45], [330, 240, 45]]) as [number, number, number][]) {
  const S = 1100;
  const k = S / (2 * h);
  const X = (x: number) => ((x - cx + h) * k).toFixed(1);
  const Z = (z: number) => ((z - cz + h) * k).toFixed(1);
  let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${S}" height="${S}"><rect width="100%" height="100%" fill="#bdb9ae"/>`;
  query.forEachTriangle(cx - h, cz - h, cx + h, cz + h, (q) => {
    const c = SURFS[q.surf] ?? '#c4c1b8';
    svg += `<path d="M${X(q.ax)} ${Z(q.az)}L${X(q.bx)} ${Z(q.bz)}L${X(q.cx)} ${Z(q.cz)}Z" fill="${c}" stroke="${c}" stroke-width=".5"/>`;
  });
  for (let ink = 0; ink < INKS.length; ink++) {
    for (const c of d.chunks) {
      const p = c.positions;
      for (let i = 0; i < c.indices.length; i += 3) {
        const [a, b, e] = [c.indices[i]!, c.indices[i + 1]!, c.indices[i + 2]!];
        if (c.ink[a * 4] !== ink || Math.abs(p[a * 3]! - cx) > h + 5 || Math.abs(p[a * 3 + 2]! - cz) > h + 5) continue;
        svg += `<path d="M${X(p[a * 3]!)} ${Z(p[a * 3 + 2]!)}L${X(p[b * 3]!)} ${Z(p[b * 3 + 2]!)}L${X(p[e * 3]!)} ${Z(p[e * 3 + 2]!)}Z" fill="${INKS[ink]}"/>`;
      }
    }
  }
  await sharp(Buffer.from(svg + '</svg>')).png().toFile(`.tmp/streets/paint_${cx}_${cz}.png`);
}
