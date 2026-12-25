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
  const [app, hf, collision, sim, state, extrude, placements, reader, storeys] = await Promise.all(['src/app/world.ts', 'src/app/heightfield.ts', 'src/player/collision.ts', 'src/player/sim.ts', 'src/player/state.ts', 'src/app/extrude.ts', 'src/app/placements.ts', 'src/player/structures.ts', 'src/player/storeys.ts'].map(src));
  const file = (n) => join(pub, 'data', n);
  for (const n of ['manifest.json', 'terrain.json', 'terrain.bin']) if (!existsSync(file(n))) throw new Error(`${file(n)} is missing`);
  const { manifest, dropped } = app.checkManifest(readJson(file('manifest.json')));
  const bin = readFileSync(file(existsSync(file('terrain16.bin')) ? 'terrain16.bin' : 'terrain.bin')); // the same choice as the game
  const heightfield = hf.Heightfield.fromFiles(readJson(file('terrain.json')), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength));
  const opt = (n) => (existsSync(file(n)) ? readJson(file(n)) : []);
  // Models and props exactly as src/app/start.ts does it: what has no file is left out, a prop's outline is a wall.
  const missing = [];
  const files = { has: (p) => existsSync(join(pub, p)), size: (p) => (existsSync(join(pub, p)) ? statSync(join(pub, p)).size : 0) };
  placements.resolveModels(manifest, files, (m) => missing.push(m));
  const checked = placements.checkProps(opt('props.json'));
  const props = placements.resolveProps(checked.props, files, (m) => missing.push(m));
  // Outside steps, terraces, railings and blocks, through the game's own reader. The file's `terrain` patches are not read
  // here, as in the game: `npm run data` has already worked them into the terrain.
  const structures = reader.checkStructures(existsSync(file('structures.json')) ? readJson(file('structures.json')) : { structures: [] });
  // Trunks, hedges and shrubs, from the files start.ts reads (PLANT_FILES there).
  const some = (p) => (existsSync(join(pub, p)) ? readJson(join(pub, p)) : null);
  const table = some('models/nature/trees/trees.json');
  const ways = some('data/nav/walk.json') ?? some('data/paths.json');
  const plants = { trees: table ? some('data/trees.json') : null, variants: table?.variants ?? null, areas: table ? some('data/areas.json') : null, ways: Array.isArray(ways) ? ways : ways?.edges ?? null, solid: some('data/plants_solid.json') };
  const world = app.buildWorld(manifest, heightfield, props, structures.file, plants);
  const { height, stepUp } = state.PLAYER;
  /** The player's body at (x, z) with its feet at `y`: it stands on the highest floor it could step on from there. */
  const bodyAt = (x, z, y = world.groundAt(x, z)) => ({ y: storeys.floorUnder(world, x, z, y, stepUp), height, stepUp });
  /** Heights at which someone might stand here: on the ground, unless a floor cuts through them, and on the top floor. */
  const levelsAt = (x, z) => {
    const ground = bodyAt(x, z).y;
    const top = world.floors.near(x, z) ? world.floors.floorAt(x, z, Infinity) : null;
    if (top === null || top === ground) return [ground];
    return top > ground && top < ground + height ? [top] : [ground, top];
  };
  return { pub, world, manifest, dropped: [...dropped, ...checked.dropped, ...structures.dropped], missing, heightfield, paths: opt('paths.json'), areas: opt('areas.json'), points: opt('points.json'), trees: opt('trees.json'), props, structures: structures.file.structures, plants, bodyAt, levelsAt, app, collision, sim, state, extrude, placements, storeys };
}

/**
 * The running game's collision world as plain data, and back: `dumpCollision` runs in the page, `restoreCollision` here.
 * Everything a system added while the game started is in it: cars, masts, furniture, railings, decks.
 */
export const dumpCollision = () => {
  const dump = (c) => ({
    cell: c.cell, solids: c.solids.map((s) => ({ id: s.id, rings: s.rings, range: s.range })),
    walls: Array.from({ length: c.seg.length / 4 }, (_, i) => i).filter((i) => c.segSolid[i] === -1).map((i) => [...c.seg.slice(i * 4, i * 4 + 4), c.segRange[i]]),
    groups: Object.fromEntries([...c.groups].map(([name, g]) => [name, dump(g)])),
  });
  return dump(window.__game.ctx.world.collision);
};
export function restoreCollision(CollisionWorld, dump) {
  const c = new CollisionWorld(dump.cell);
  for (const s of dump.solids) c.addPolygon(s.id, { outer: s.rings[0], holes: s.rings.slice(1) }, s.range);
  for (const [ax, az, bx, bz, range] of dump.walls) c.addWall([ax, az], [bx, bz], range);
  for (const [name, g] of Object.entries(dump.groups)) c.groups.set(name, restoreCollision(CollisionWorld, g));
  return c;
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
 * the player checks. Returns an id or null. What has blocks in structures.json counts as those instead of its outline: they
 * have a bottom and a top, so they need the body that asks, { y, height, stepUp }. Without one they are solid all the way up.
 */
export function outlineJudge(manifest, props = [], structures = [], cell = 8) {
  const grid = new Map();
  const key = (i, j) => i * 100003 + j;
  const add = (id, rings, range = null) => {
    const xs = rings[0].map((p) => p[0]);
    const zs = rings[0].map((p) => p[1]);
    for (let i = Math.floor(Math.min(...xs) / cell); i <= Math.floor(Math.max(...xs) / cell); i++) for (let j = Math.floor(Math.min(...zs) / cell); j <= Math.floor(Math.max(...zs) / cell); j++) {
      const k = key(i, j);
      if (!grid.has(k)) grid.set(k, []);
      grid.get(k).push({ id, range, polygon: { outer: rings[0], holes: rings.slice(1) } });
    }
  };
  const blocks = new Set(structures.filter((s) => s.blocks.length).map((s) => s.building));
  for (const s of structures) for (const b of s.blocks) add(s.building, [b.ring], b);
  for (const b of manifest.buildings) {
    if (blocks.has(b.id)) continue;
    if (b.collision.type === 'polygons') for (const r of b.collision.polygons) add(b.id, [r]);
    else if (b.collision.type === 'footprint') for (const p of b.footprint) add(b.id, [p.outer, ...(p.holes ?? [])]);
  }
  for (const p of props) if (p.collision && !blocks.has(p.id)) add(`prop:${p.id}`, [p.collision]);
  const meets = (r, b) => !r || !b || (r.lo < b.y + b.height && r.hi > b.y + b.stepUp);
  return (x, z, body) => grid.get(key(Math.floor(x / cell), Math.floor(z / cell)))?.find((e) => meets(e.range, body) && inPolygon(e.polygon, x, z))?.id ?? null;
}
