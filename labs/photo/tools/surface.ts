/**
 * What our own ground is made of, as a picture the photo pipeline can read: one byte (SURF id) per 0.25 m cell.
 *
 *   npx tsx labs/photo/tools/surface.ts [out folder] [data folder]      default data/cache/city_photo/ public/data/
 *
 * Writes surface.u8 (row 0 is the north edge, 255 = nothing there) and surface.json (grid, names, target colors).
 * It builds the ground from public/data the way the game does and paints its triangles, highest last.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { AreaFeature, Manifest, PathFeature, TerrainMeta, TreeRecord } from '../../../shared/types';
import { buildGround } from '../../../src/nature/ground/build';
import { LOOKS, SURF_NAMES, type SurfId } from '../../../src/nature/ground/surfaces';
import { decodeTerrainBin, Terrain } from '../../../src/nature/terrain';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const data = process.argv[3] ?? join(root, 'public', 'data');
const json = <T>(path: string): T => JSON.parse(readFileSync(path, 'utf8')) as T;
const out = process.argv[2] ?? join(root, 'data', 'cache', 'city_photo');
const CELL = 0.25;

const meta = json<TerrainMeta>(join(data, 'terrain.json'));
const bin = readFileSync(join(data, 'terrain.bin'));
const terrain = new Terrain(meta, decodeTerrainBin(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer, meta));
const streetsFile = join(root, 'src', 'streets', 'carriageway.json');
const g = buildGround(
  {
    areas: json<AreaFeature[]>(join(data, 'areas.json')),
    paths: json<PathFeature[]>(join(data, 'paths.json')),
    ...(existsSync(streetsFile) ? { streets: json<never>(streetsFile) } : {}),
    footprints: json<Manifest>(join(data, 'manifest.json')).buildings.flatMap((b) => b.footprint),
    trees: json<TreeRecord[]>(join(data, 'trees.json')).map((t) => ({ x: t.x, z: t.z, crownRadius: t.crownRadius })),
    bounds: { minX: meta.minX, minZ: meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
  },
  terrain,
);

const width = Math.round((terrain.maxX - meta.minX) / CELL);
const height = Math.round((terrain.maxZ - meta.minZ) / CELL);
const cells = new Uint8Array(width * height).fill(255);
for (const c of g.mesh.chunks) {
  for (let t = 0; t < c.indices.length; t += 3) {
    const s = c.triSurf[t / 3]!;
    if (s === 255) continue; // curb faces and risers
    const p = [0, 1, 2].map((k) => {
      const i = c.indices[t + k]! * 3;
      return [(c.positions[i]! - meta.minX) / CELL - 0.5, (c.positions[i + 2]! - meta.minZ) / CELL - 0.5] as const;
    });
    const [a, b, d] = p as [readonly [number, number], readonly [number, number], readonly [number, number]];
    const area = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]);
    if (Math.abs(area) < 1e-9) continue;
    const y0 = Math.max(0, Math.ceil(Math.min(a[1], b[1], d[1])));
    const y1 = Math.min(height - 1, Math.floor(Math.max(a[1], b[1], d[1])));
    const x0 = Math.max(0, Math.ceil(Math.min(a[0], b[0], d[0])));
    const x1 = Math.min(width - 1, Math.floor(Math.max(a[0], b[0], d[0])));
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const u = ((b[0] - x) * (d[1] - y) - (b[1] - y) * (d[0] - x)) / area;
        const v = ((d[0] - x) * (a[1] - y) - (d[1] - y) * (a[0] - x)) / area;
        if (u >= -1e-6 && v >= -1e-6 && u + v <= 1 + 1e-6) cells[y * width + x] = s;
      }
    }
  }
}
mkdirSync(out, { recursive: true });
writeFileSync(join(out, 'surface.u8'), cells);
const colors = Object.fromEntries(SURF_NAMES.map((n, i) => [n, LOOKS[i as SurfId].color]));
writeFileSync(join(out, 'surface.json'), `${JSON.stringify({ minX: meta.minX, minZ: meta.minZ, cell: CELL, width, height, names: SURF_NAMES, linear: colors, gridAngle: g.classified.gridAngle }, null, 1)}\n`);
const counts = SURF_NAMES.map((n, i) => `${n} ${Math.round(cells.reduce((k, v) => k + (v === i ? 1 : 0), 0) * CELL * CELL)}`);
console.log(`${width} x ${height}, square meters: ${counts.join(', ')}`);
