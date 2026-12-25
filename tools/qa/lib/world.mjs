// The game's world in Node, built by the game's own code (src/app/world.ts, src/player/*) from the shipped data files.
import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { register } from 'tsx/esm/api';
import { root } from './gpu.mjs';

register(); // lets Node import the TypeScript sources

const src = (p) => import(pathToFileURL(join(root, p)).href);

export const readJson = (file) => JSON.parse(readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));

/** Load <pub>/data/*. `pub` is the public folder (or a build's output folder). Missing optional files give []. */
export async function loadWorld(pub = join(root, 'public')) {
  pub = resolve(pub);
  const [app, hf, collision, sim, state, extrude] = await Promise.all([src('src/app/world.ts'), src('src/app/heightfield.ts'), src('src/player/collision.ts'), src('src/player/sim.ts'), src('src/player/state.ts'), src('src/app/extrude.ts')]);
  const file = (n) => join(pub, 'data', n);
  for (const n of ['manifest.json', 'terrain.json', 'terrain.bin']) if (!existsSync(file(n))) throw new Error(`${file(n)} is missing`);
  const { manifest, dropped } = app.checkManifest(readJson(file('manifest.json')));
  const bin = readFileSync(file('terrain.bin'));
  const heightfield = hf.Heightfield.fromFiles(readJson(file('terrain.json')), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength));
  const world = app.buildWorld(manifest, heightfield);
  const opt = (n) => (existsSync(file(n)) ? readJson(file(n)) : []);
  return { pub, world, manifest, dropped, heightfield, paths: opt('paths.json'), areas: opt('areas.json'), points: opt('points.json'), trees: opt('trees.json'), props: opt('props.json'), app, collision, sim, state, extrude };
}

// ---------- plane geometry ----------

export const bearing = (dx, dz) => (Math.atan2(dx, -dz) * 180) / Math.PI; // compass degrees: 0 north, 90 east
export const norm180 = (a) => ((((a + 180) % 360) + 360) % 360) - 180;

export function pathLength(points) {
  let len = 0;
  for (let i = 1; i < points.length; i++) len += Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]);
  return len;
}

/** Distance from a point to a polyline. */
export function distToLine(points, x, z) {
  let best = Infinity;
  for (let i = 1; i < points.length; i++) {
    const [ax, az] = points[i - 1];
    const ex = points[i][0] - ax;
    const ez = points[i][1] - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez || 1)));
    best = Math.min(best, Math.hypot(x - ax - ex * t, z - az - ez * t));
  }
  return best;
}

export function inRing(ring, x, z) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, zi] = ring[i];
    const [xj, zj] = ring[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

export const inPolygon = (p, x, z) => inRing(p.outer, x, z) && !(p.holes ?? []).some((h) => inRing(h, x, z));
export const inFootprint = (b, x, z) => b.footprint.some((p) => inPolygon(p, x, z));
