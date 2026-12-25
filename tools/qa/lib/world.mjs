// The game's world in Node, built by the game's own code (src/app/world.ts, src/player/*) from the shipped data files.
import { existsSync, readFileSync, statSync } from 'node:fs';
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
  const [app, hf, collision, sim, state, extrude, placements] = await Promise.all(['src/app/world.ts', 'src/app/heightfield.ts', 'src/player/collision.ts', 'src/player/sim.ts', 'src/player/state.ts', 'src/app/extrude.ts', 'src/app/placements.ts'].map(src));
  const file = (n) => join(pub, 'data', n);
  for (const n of ['manifest.json', 'terrain.json', 'terrain.bin']) if (!existsSync(file(n))) throw new Error(`${file(n)} is missing`);
  const { manifest, dropped } = app.checkManifest(readJson(file('manifest.json')));
  const bin = readFileSync(file('terrain.bin'));
  const heightfield = hf.Heightfield.fromFiles(readJson(file('terrain.json')), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength));
  const opt = (n) => (existsSync(file(n)) ? readJson(file(n)) : []);
  // Models and props exactly as src/app/start.ts does it: what has no file is left out, a prop's outline is a wall.
  const missing = [];
  const files = { has: (p) => existsSync(join(pub, p)), size: (p) => (existsSync(join(pub, p)) ? statSync(join(pub, p)).size : 0) };
  placements.resolveModels(manifest, files, (m) => missing.push(m));
  const checked = placements.checkProps(opt('props.json'));
  const props = placements.resolveProps(checked.props, files, (m) => missing.push(m));
  const world = app.buildWorld(manifest, heightfield, props);
  return { pub, world, manifest, dropped: [...dropped, ...checked.dropped], missing, heightfield, paths: opt('paths.json'), areas: opt('areas.json'), points: opt('points.json'), trees: opt('trees.json'), props, app, collision, sim, state, extrude, placements };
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

/**
 * Which building or prop contains a point, from the map's own outlines, without the game's collision code: the judge for
 * the player checks. Returns an id or null.
 */
export function outlineJudge(manifest, props = [], cell = 8) {
  const grid = new Map();
  const key = (i, j) => i * 100003 + j;
  const add = (id, rings) => {
    const xs = rings[0].map((p) => p[0]);
    const zs = rings[0].map((p) => p[1]);
    for (let i = Math.floor(Math.min(...xs) / cell); i <= Math.floor(Math.max(...xs) / cell); i++) for (let j = Math.floor(Math.min(...zs) / cell); j <= Math.floor(Math.max(...zs) / cell); j++) {
      const k = key(i, j);
      if (!grid.has(k)) grid.set(k, []);
      grid.get(k).push({ id, polygon: { outer: rings[0], holes: rings.slice(1) } });
    }
  };
  for (const b of manifest.buildings) {
    if (b.collision.type === 'polygons') for (const r of b.collision.polygons) add(b.id, [r]);
    else if (b.collision.type === 'footprint') for (const p of b.footprint) add(b.id, [p.outer, ...(p.holes ?? [])]);
  }
  for (const p of props) if (p.collision) add(`prop:${p.id}`, [p.collision]);
  return (x, z) => grid.get(key(Math.floor(x / cell), Math.floor(z / cell)))?.find((e) => inPolygon(e.polygon, x, z))?.id ?? null;
}
