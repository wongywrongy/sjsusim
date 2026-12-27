/**
 * What the wear of the whole campus is made from (campus_wear.py): height and surface class of the drawn ground
 * at every 48 mm (a pixel of the masks), tile by tile, the same at every 60 cm for the walks across campus, and the furniture where the game stands it. Tiles lie along the street grid.
 *
 *   npx tsx labs/nature/tools/wear-tiles.ts [part of]     writes data/cache/wear/tiles/; "0 4": only the first of four parts; "0 1 '3_4 3_5'": only these tiles
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { deflateSync, inflateSync } from 'three/addons/libs/fflate.module.js';
import type { AreaFeature, Manifest, PathFeature, PointFeature } from '../../../shared/types';
import { mappedPoints, PROPS_INDEX, surveyedItems, type PropsFile } from '../../../src/nature/furniture/fixed';
import { placeFurniture } from '../../../src/nature/furniture/place';
import { GROUND_DIR, GROUND_INDEX, packGrid, unpackChunk, type GroundIndex } from '../../../src/nature/ground/pack';
import { GroundQuery, type GroundHit } from '../../../src/nature/ground/query';
import { WEAR_DIR, WEAR_GROUND, type WearGround } from '../../../src/nature/wear/files';
import region from '../../../src/nature/wear/region.json';
import { json, list, pub, root } from './ground-input';

const [part, of] = [Number(process.argv[2] ?? 0), Number(process.argv[3] ?? 1)];
const index = json<GroundIndex>(GROUND_INDEX);
const wear = json<WearGround>(WEAR_GROUND);
if (wear.source !== index.source) throw new Error('run labs/nature/tools/build-wear.ts first');
const own = new Set(wear.chunks.map((c) => `${c.ix},${c.iz}`));
const chunks = [...index.chunks.filter((c) => !own.has(`${c.ix},${c.iz}`)).map((c) => ({ c, dir: GROUND_DIR })), ...wear.chunks.map((c) => ({ c, dir: WEAR_DIR }))]
  .map(({ c, dir }) => unpackChunk(inflateSync(readFileSync(join(pub, dir, c.file))), c, packGrid(index, c.ix, c.iz)));
const q = new GroundQuery({ chunks, bounds: index.bounds, chunkSize: index.chunkSize, triangles: 0, vertices: 0, trianglesBySurf: new Uint32Array(256), flights: [], unrestored: 0 }, { heightAt: () => 0 }, index.gridAngle);
const hit = {} as GroundHit;
const dir = join(root, 'data/cache/wear/tiles');
mkdirSync(dir, { recursive: true });

/** Along the street grid, as the ground material's gGrid: a toward grid east, b toward grid south. */
const [c, s] = [Math.cos(index.gridAngle), Math.sin(index.gridAngle)];
const toWorld = (a: number, b: number): [number, number] => [a * c + b * s, -a * s + b * c];

/** Millimeters and classes; 255 where there is no ground. */
function sample(name: string, a0: number, b0: number, step: number, w: number, d: number): void {
  const y = new Int16Array(w * d);
  const k = new Uint8Array(w * d);
  for (let j = 0; j < d; j++) {
    for (let i = 0; i < w; i++) {
      const [x, z] = toWorld(a0 + (i + 0.5) * step, b0 + (j + 0.5) * step);
      const on = q.sample(x, z, hit);
      k[j * w + i] = on ? hit.surf : 255;
      y[j * w + i] = on ? Math.round(hit.y * 1000) : 0;
    }
  }
  const raw = new Uint8Array(w * d * 3);
  raw.set(new Uint8Array(y.buffer));
  raw.set(k, w * d * 2);
  writeFileSync(join(dir, `${name}.bin`), deflateSync(raw, { level: 1 }));
}

const [a0, b0, a1, b1] = region.box as [number, number, number, number];
const T = region.tile;
const tiles: [number, number][] = [];
for (let j = 0; j * T < b1 - b0; j++) for (let i = 0; i * T < a1 - a0; i++) tiles.push([i, j]);

/** The masks' own pixels, and as many more round them as the distances reach. */
const STEP = (T + 2 * region.rim) / region.px;
const PAD = 64;
const n = region.px + 2 * PAD;
if (part === 0) {
  const step = 0.6;
  const wide = { a0: a0 - 12, b0: b0 - 12, step, w: Math.ceil((a1 - a0 + 24) / step), d: Math.ceil((b1 - b0 + 24) / step) };
  sample('campus', wide.a0, wide.b0, step, wide.w, wide.d);
  const props = existsSync(join(pub, PROPS_INDEX)) ? json<PropsFile>(PROPS_INDEX) : null;
  const surveyed = surveyedItems(props);
  const prints = json<Manifest>('data/manifest.json').buildings.flatMap((b) => b.footprint);
  const lamp = (p: PointFeature): boolean => p.kind === 'street_lamp';
  const { points } = mappedPoints(list<PointFeature>('data/points.json', 'points'), surveyed, prints, lamp);
  const placed = placeFurniture({ points, areas: list<AreaFeature>('data/areas.json', 'areas'), paths: list<PathFeature>('data/paths.json', 'paths'), surfaceAt: (x, z) => (q.sample(x, z, hit) ? hit.surf : null) });
  const things = [...surveyed, ...placed].map((f) => ({ kind: f.kind, x: Math.round(f.x * 100) / 100, z: Math.round(f.z * 100) / 100 })).sort((p, r) => (p.kind < r.kind ? -1 : p.kind > r.kind ? 1 : p.x - r.x || p.z - r.z));
  writeFileSync(join(dir, 'index.json'), JSON.stringify({ source: index.source, angle: index.gridAngle, step: STEP, pad: PAD, size: n, wide, tiles, things }));
  console.log(`[wear] ${tiles.length} tiles of ${T} m, ${n} x ${n}; wide ${wide.w} x ${wide.d}; ${things.length} things`);
}
const only = process.argv[4]?.split(' ');
tiles.forEach(([i, j], k) => {
  if (only ? part >= 0 && only.includes(`${i}_${j}`) : k % of === part) sample(`${i}_${j}`, a0 + i * T - region.rim - PAD * STEP, b0 + j * T - region.rim - PAD * STEP, STEP, n, n);
});
