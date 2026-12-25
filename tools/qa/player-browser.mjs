#!/usr/bin/env node
// The scripted player in the real game, in Chrome, with every system running: plants, parked cars, masts and furniture solid.
//   1. real keys: W and Shift held down for a few seconds of real time, steered along a promenade
//   2. thousands more steps through the game's own input and controller code: into walls, trees, cars, masts and furniture,
//      along them, jumping. Replayed in Node; both must agree to a millimeter
//   3. interiors: from the nearest street on foot to a door of each building, in, as far as 25 m, and out again to the
//      street. Every other door that opens is reached from the street and crossed both ways
//   4. what you see is what you stand on: the height of the drawn ground against ctx.groundAt, every half meter of campus
//   5. the collision world of the running game is saved, and player.mjs walks the main routes, all footpaths and into all
//      walls of the campus again in it ("player_game_world")
//   node tools/qa/player-browser.mjs [--site DIR | --url BASE --pub DIR] [--out DIR] [--seconds 5] [--pushes 160] [--only tour] [--building name]
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { hardLimit, openGame } from './lib/game.mjs';
import { launchChrome, takeGpu } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { openSite } from './lib/serve.mjs';
import { bearing, dumpCollision, inPolygon, loadWorld, outlineJudge, pathLength, readJson, restoreCollision } from './lib/world.mjs';
import { contactSheet } from './shots.mjs';

const o = partArgs({ seconds: 5, pushes: 160, only: '', building: '' });
const part = startPart('player_browser', 'Scripted player in the real browser', o.out);
const all = !o.only;
const data = await loadWorld(o.pub);
const { world, manifest } = data;
const { stepPlayer, placeOnGround } = data.sim;
let groundPicture = null;
const { PLAYER, createPlayerState } = data.state;
const R = PLAYER.radius;
const at = (x, z) => `(${x.toFixed(1)}, ${z.toFixed(1)})`;
const names = new Map(manifest.buildings.map((b) => [b.id, b.name ?? b.id]));

// ---------- what to do in the browser ----------

const promenade = data.paths.filter((p) => p.kind === 'pedestrian' && p.name).sort((a, b) => pathLength(b.points) - pathLength(a.points))[0];
const campus = data.areas.find((a) => a.kind === 'campus');
const walls = [];
for (const b of manifest.buildings) {
  if (!b.campus || b.collision.type === 'none') continue;
  const ring = b.collision.type === 'polygons' ? b.collision.polygons[0] : b.footprint[0].outer;
  for (let i = 0; i < ring.length; i++) {
    const [[ax, az], [bx, bz]] = [ring[i], ring[(i + 1) % ring.length]];
    const len = Math.hypot(bx - ax, bz - az);
    if (len < 1.5) continue;
    let [nx, nz] = [-(bz - az) / len, (bx - ax) / len];
    const [mx, mz] = [(ax + bx) / 2, (az + bz) / 2];
    if (world.collision.solidAt(mx + nx * 0.05, mz + nz * 0.05)) [nx, nz] = [-nx, -nz];
    if (world.collision.isFree(mx + nx * 2.5, mz + nz * 2.5, R)) walls.push({ what: b.name ?? b.id, x: mx + nx * 2.5, z: mz + nz * 2.5, yaw: (bearing(-nx, -nz) * Math.PI) / 180 });
  }
}
const every = Math.max(1, walls.length / o.pushes);
const deg = Math.PI / 180;
const scenarios = Array.from({ length: Math.min(o.pushes, walls.length) }, (_, i) => walls[Math.floor(i * every)]).map((w) => ({
  what: w.what, x: w.x, z: w.z,
  phases: [
    { keys: ['KeyW', 'ShiftLeft'], yaw: w.yaw, steps: 50 }, { keys: ['KeyW', 'ShiftLeft'], yaw: w.yaw + 40 * deg, steps: 30 }, { keys: ['KeyW', 'KeyD', 'Space'], yaw: w.yaw, steps: 30 },
    { keys: ['KeyA', 'ShiftLeft'], yaw: w.yaw - 20 * deg, steps: 30 }, { keys: ['KeyS'], yaw: w.yaw, steps: 25 }, { keys: [], yaw: w.yaw, steps: 10 },
  ],
}));
// A few places inside buildings: the game must put the player outside, at the same spot as Node.
const inside = manifest.buildings.filter((b) => b.campus && world.collision.solidAt(b.anchor[0], b.anchor[2])).slice(0, 12);
for (const b of inside) scenarios.push({ what: `teleport into ${b.name ?? b.id}`, x: b.anchor[0], z: b.anchor[2], phases: [{ keys: ['KeyW'], yaw: 0, steps: 20 }] });
let seed = 77;
const rnd = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
const [bx0, bz0, bx1, bz1] = campus ? campus.polygon.outer.reduce((b, p) => [Math.min(b[0], p[0]), Math.min(b[1], p[1]), Math.max(b[2], p[0]), Math.max(b[3], p[1])], [Infinity, Infinity, -Infinity, -Infinity]) : [-250, -400, 600, 420];
const samples = Array.from({ length: 2000 }, () => [bx0 + rnd() * (bx1 - bx0), bz0 + rnd() * (bz1 - bz0)]);

// Two of each kind of thing that systems and plants put in the way get picked in the page, see `obstacles`.
const interiors = (() => {
  const file = join(o.pub, 'data/interiors/index.json');
  const roads = join(o.pub, 'data/nav/roads.json');
  if (!existsSync(file)) return [];
  const list = readJson(file).buildings.map((b) => ({ ...b, doors: b.doors.filter((d) => d.opens) })).filter((b) => b.doors.length && b.name.toLowerCase().includes(o.building.toLowerCase()));
  const REACH = 260;
  const lanes = existsSync(roads) ? readJson(roads).lanes.filter((l) => l.use === 'car' && l.kind !== 'service') : [];
  for (const b of list) {
    const cells = new Set();
    for (const l of lanes) for (let i = 1; i < l.points.length; i++) {
      const [[ax, az], [bx, bz]] = [l.points[i - 1], l.points[i]];
      const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az) / 0.7));
      for (let k = 0; k <= n; k++) { const [x, z] = [ax + ((bx - ax) * k) / n, az + ((bz - az) * k) / n]; if (Math.hypot(x - b.doors[0].x, z - b.doors[0].z) < REACH + 60) cells.add(`${Math.round(x)},${Math.round(z)}`); }
    }
    b.streets = [...cells];
  }
  return list;
})();
/** The door a visitor would take first: a main entrance if one is named so, else one at street level. */
/** The five interiors of the first tier are entered from the street, through every door; of the others, the main door only. */
const FIRST = new Set(['w25774831', 'w25774796', 'w25774628', 'w25774723', 'w1078136775']);
const mainFirst = (b) => { const rank = (d) => (/main|campus entrance|south entrance|^lobby/i.test(d.name ?? '') ? 0 : d.y > 3 ? 2 : 1); return [...b.doors].sort((p, q) => rank(p) - rank(q)); };

// ---------- in the page ----------

/** Record every update of the player: the command used and where it led. Steers along `route` if there is one. */
function record(route) {
  const c = window.__game.controller;
  const rec = { start: { ...c.state }, steps: [], route };
  let k = 0;
  c.update = (dt) => {
    if (route && k < route.length) {
      const [x, z] = route[k];
      if (Math.hypot(x - c.state.x, z - c.state.z) < 1.2) k++;
      const [tx, tz] = route[Math.min(k, route.length - 1)];
      c.setView(Math.atan2(tx - c.state.x, -(tz - c.state.z)), 0);
    }
    const t0 = c.state.tick;
    Object.getPrototypeOf(c).update.call(c, dt);
    const q = c.command;
    const s = c.state;
    if (s.tick > t0) rec.steps.push([s.tick - t0, q.moveX, q.moveZ, q.moveY, q.run ? 1 : 0, q.jump ? 1 : 0, q.yaw, q.pitch, s.x, s.y, s.z]);
  };
  window.__rec = rec;
}
function stopRecording() {
  delete window.__game.controller.update;
  const { x, y, z } = window.__game.ctx.camera.position;
  return { ...window.__rec, camera: { x, y, z }, ground: window.__game.ctx.groundAt(x, z) };
}

/** Many steps without waiting for the clock, through the same key events, input and controller code. */
function bulk(list) {
  const c = window.__game.controller;
  // Only the player: the other systems don't step meanwhile, and the ground is the one from the files, which Node has too.
  const w = window.__game.ctx.world;
  const keep = [c.onStep, w.groundAt];
  c.onStep = null;
  w.groundAt = w.heightfield.heightAt;
  const down = new Set();
  const press = (keys) => {
    for (const k of [...down]) if (!keys.includes(k)) { window.dispatchEvent(new KeyboardEvent('keyup', { code: k })); down.delete(k); }
    for (const k of keys) if (!down.has(k)) { window.dispatchEvent(new KeyboardEvent('keydown', { code: k })); down.add(k); }
  };
  const t0 = performance.now();
  const out = list.map((sc) => {
    press([]);
    c.setView(sc.phases[0].yaw, 0);
    const moved = c.teleport(sc.x, sc.z);
    const start = { ...c.state };
    const steps = [];
    for (const p of sc.phases) {
      press(p.keys);
      c.setView(p.yaw, 0);
      for (let i = 0; i < p.steps; i++) {
        const t = c.state.tick;
        c.update(1 / 60);
        const q = c.command;
        const s = c.state;
        if (s.tick > t) steps.push([s.tick - t, q.moveX, q.moveZ, q.moveY, q.run ? 1 : 0, q.jump ? 1 : 0, q.yaw, q.pitch, s.x, s.y, s.z]);
      }
    }
    return { moved, start, steps };
  });
  press([]);
  [c.onStep, w.groundAt] = keep;
  return { out, ms: Math.round(performance.now() - t0) };
}

// ---------- under the GPU lock ----------

const site = await openSite(o);
const gpu = await takeGpu('qa: scripted player in the main game');
let browser = null;
const relax = hardLimit(720_000, part.id, () => browser?.close());
let live = null;
let ground = [];
let real = null;
let many = null;
let seen = null;
let kinds = {};
let page;
const visits = [];
const inDir = join(o.out, 'interiors');
mkdirSync(inDir, { recursive: true });
const report = (t) => console.log(`[player_browser] ${((gpu.heldMs()) / 1000).toFixed(0)} s: ${t}`);
let errors = [];
try {
  ({ browser } = await launchChrome());
  const start = promenade ? promenade.points[0] : [data.app.DEFAULT_SPAWN.x, data.app.DEFAULT_SPAWN.z];
  const g = await openGame(browser, site.url, { view: `pos=${start.join(',')}&time=15.5&quality=medium`, size: [1280, 720], readyTimeout: 150_000 });
  page = g.page;
  errors = g.errors;
  report(`the game is ready after ${(g.readyMs / 1000).toFixed(1)} s`);
  await page.evaluate(() => import('/__qa/tour.js'));
  await page.evaluate((p) => window.__tour.init(p), { radius: PLAYER.radius, height: PLAYER.height, stepUp: PLAYER.stepUp });
  live = await page.evaluate(dumpCollision);
  kinds = await page.evaluate(() => window.__tour.solids());
  ground = await page.evaluate((points) => points.map(([x, z]) => window.__game.ctx.groundAt(x, z)), samples);
  if (all) {
    await page.evaluate(record, promenade?.points ?? null);
    await page.keyboard.down('ShiftLeft');
    await page.keyboard.down('KeyW');
    await page.waitForTimeout(o.seconds * 1000);
    await page.keyboard.up('KeyW');
    await page.keyboard.up('ShiftLeft');
    await page.waitForTimeout(500); // roll to a stop, so the camera stands still over the feet
    real = await page.evaluate(stopRecording);
    await page.screenshot({ path: join(o.out, 'player_browser_end.png') });
    obstacles();
    many = await page.evaluate(bulk, scenarios);
    report(`${scenarios.length} runs into things done`);
    seen = await page.evaluate((b) => window.__qa.ground(b), { minX: Math.floor(bx0), minZ: Math.floor(bz0), maxX: Math.ceil(bx1), maxZ: Math.ceil(bz1) });
    report('ground measured');
  }
  if (all || o.only === 'tour') for (const b of interiors) await visit(b);
} catch (e) {
  part.add('fail', 'run', `the run broke off: ${String(e.message).split('\n')[0]}`, { rank: 99 });
} finally {
  relax();
  for (const e of new Set(errors)) part.add('fail', `console:${e.slice(0, 80)}`, e.slice(0, 300), { rank: 100 });
  await browser?.close().catch(() => {});
  part.numbers.gpuSeconds = Math.round(gpu.heldMs() / 100) / 10;
  part.numbers.gpuWaitSeconds = Math.round(gpu.waitedMs / 100) / 10;
  await gpu.release();
  await site.close();
}

/** Runs at things that stand on open ground: some of every kind, straight at the middle, from the first side that is free. */
function obstacles() {
  const w = restoreCollision(data.collision.CollisionWorld, live);
  for (const [kind, list] of Object.entries(kinds)) {
    if (kind === 'building' || / \(/.test(kind)) continue;
    const some = list.filter((_, i) => i % Math.max(1, Math.floor(list.length / 40)) === 0);
    let n = 0;
    for (const s of some) {
      for (let a = 0; a < 360 && n < 25; a += 45) {
        const d = s.r + 2.5;
        const [x, z] = [s.x + Math.sin(a * deg) * d, s.z - Math.cos(a * deg) * d];
        const body = data.bodyAt(x, z);
        if (![0, 0.35, 0.7].every((t) => w.isFree(x + (s.x - x) * t * (2 / d), z + (s.z - z) * t * (2 / d), R, body))) continue;
        n++;
        scenarios.push({ what: `${kind} ${s.id}`, kind, x, z, target: s, phases: [{ keys: ['KeyW', 'ShiftLeft'], yaw: Math.atan2(s.x - x, -(s.z - z)), steps: 60 }] });
        break;
      }
    }
  }
}

async function visit(b) {
  const call = (name, ...args) => page.evaluate(([n, a]) => window.__tour[n](...a), [name, args]);
  const v = { id: b.id, name: b.name, doors: [], pictures: [] };
  visits.push(v);
  let full = false;
  for (const d of mainFirst(b)) {
    const r = { id: d.id, name: d.name, x: d.x, z: d.z, ok: false, problems: [], full: false };
    v.doors.push(r);
    const way = await call('way', d, b.streets, 260);
    if (!way.outside) { r.problems.push('there is no free spot in front of it'); continue; }
    if (!way.points) { r.problems.push(`no way on foot from a street within 260 m (${way.reached.toFixed(0)} m2 around the door can be reached)`); }
    else r.street = way.points.length;
    const here = way.outside;
    const back = way.points ? [...way.points].reverse() : null;
    const walk = async (points, what, options) => {
      const w = await call('go', points, options);
      r.meters = (r.meters ?? 0) + w.meters;
      for (const i of w.illegal.slice(0, 2)) r.problems.push(`${what}: ${i.why} at ${at(i.x, i.z)}, height ${i.y.toFixed(2)}${i.near.length ? `, near ${i.near.join(', ')}` : ''}`);
      if (!w.ok) r.problems.push(`${what}: stuck at ${at(w.stuckAt.x, w.stuckAt.z)}, height ${w.stuckAt.y.toFixed(2)}, ${w.left} steps to go${w.stuckAt.near.length ? `, near ${w.stuckAt.near.join(', ')}` : ''}`);
      return w.ok;
    };
    if (!full && way.points && FIRST.has(b.id)) { // the whole way, from the street
      full = r.full = true;
      const [x, z] = way.points[0];
      await call('put', x, z);
      if (!(await walk(way.points, 'from the street', { run: true }))) await call('put', here[0], here[1], here[2]);
    } else await call('put', here[0], here[1], here[2]);
    const t0 = Date.now();
    let open = false;
    while (!(open = await call('open', d)) && Date.now() - t0 < 45_000) await page.waitForTimeout(200);
    r.openAfter = (Date.now() - t0) / 1000;
    const blocked = (w) => (w.near?.length ? `${w.near.join(', ')} in the way ${w.at < 0 ? `${-w.at} m before` : `${w.at} m behind`} the threshold at ${at(w.x, w.z)}` : w.free ? `the threshold itself is free` : `a step of ${w.step} m at ${at(w.x, w.z)}`);
    if (!open) { r.problems.push(`the door did not open within 45 s: ${blocked(await call('why', d))}`); continue; }
    // In as far as the doors allow. A second pair of doors behind the first opens only when somebody stands there.
    const path = [];
    let inner = null;
    for (let round = 0; round < 4; round++) {
      inner = await call('inside', b.outline, r.full ? 60 : 12, r.full ? 25 : 5);
      if (!inner.points && round < 2) { await page.waitForTimeout(700); continue; }
      if (!inner.points || !(await walk(inner.points, 'going in', { run: false, speed: 6 }))) break;
      path.push(...inner.points);
      if (inner.deepest >= (r.full ? 15 : 3) || inner.square >= 60) break;
      await page.waitForTimeout(1200);
    }
    r.square = inner.square;
    if (!path.length) { r.problems.push(`the door is open but there is no way in: ${blocked(await call('why', d))}`); continue; }
    if (r.problems.length) continue;
    r.depth = path.length;
    if (r.square < 6) r.problems.push(`only ${r.square} m2 can be reached behind it`);
    if (r.full || !FIRST.has(b.id)) {
      await page.waitForTimeout(400);
      const file = join(inDir, `${b.name.toLowerCase().replace(/\W+/g, '_').slice(0, 24)}.png`);
      await page.screenshot({ path: file.replace('.png', '_ahead.png') });
      await page.evaluate(() => { const c = window.__game.controller; c.setView(c.state.yaw + Math.PI, 0); }); // toward the way in
      await page.waitForTimeout(300);
      await page.screenshot({ path: file });
      v.pictures.push(file);
    }
    if (!(await walk([...path].reverse(), 'coming out', { run: false, speed: 6 }))) continue;
    if (r.full && back && !(await walk(back, 'back to the street', { run: true }))) continue;
    r.ok = !r.problems.length;
  }
  report(`${b.name}: ${v.doors.filter((d) => d.ok).length} of ${v.doors.length} doors fine`);
}

// ---------- the world of the running game ----------

if (live) {
  const dump = join(o.out, 'game_walls.json');
  writeFileSync(dump, JSON.stringify(live));
  // The survey has one height per meter, so beside a wall or a steep edge it can't say on which side of a cell the drop is:
  // the game's height counts against the survey's heights within one cell. The plain difference is reported too.
  const cell = Array.from({ length: 81 }, (_, i) => [((i % 9) - 4) / 4, (Math.floor(i / 9) - 4) / 4]).filter(([a, b]) => Math.hypot(a, b) <= 1);
  const off = samples.map(([x, z], i) => {
    const near = cell.map(([a, b]) => world.groundAt(x + a, z + b));
    return { x, z, game: ground[i], file: world.groundAt(x, z), plain: Math.abs(ground[i] - world.groundAt(x, z)), d: Math.max(0, ground[i] - Math.max(...near), Math.min(...near) - ground[i]) };
  }).sort((a, b) => b.d - a.d);
  const diffs = off.map((q) => q.d);
  const plain = [...off].sort((a, b) => b.plain - a.plain);
  part.numbers.groundPlainWorst = plain.slice(0, 8).map((q) => Object.fromEntries(Object.entries(q).map(([k, n]) => [k, Math.round(n * 100) / 100])));
  const count = (re) => Object.entries(kinds).reduce((n, [k, l]) => n + (re.test(k) ? l.length : 0), 0);
  const solid = { trees: count(/^tree/), hedges: count(/hedge|shrub|clump|plant|bed/), cars: count(/car/), masts: count(/pole|stop|signpost|hydrant|bus/), furniture: count(/^furniture/), props: count(/^prop/), buildings: count(/^building/) };
  part.numbers.solid = solid;
  part.numbers.solidKinds = Object.fromEntries(Object.entries(kinds).map(([k, l]) => [k, l.length]));
  part.numbers.groundDifferenceM = Math.round(diffs[0] * 1000) / 1000;
  for (const k of ['trees', 'cars', 'masts', 'furniture', 'buildings']) if (!solid[k]) part.add('fail', `solid:${k}`, `no ${k} are solid in the running game`, { rank: 90 });
  if (diffs[0] > 0.6) part.add('fail', 'world:ground', `the running game's ground is up to ${diffs[0].toFixed(2)} m off the survey ground of the data files, at ${off.filter((q) => q.d > 0.6).slice(0, 4).map((q) => at(q.x, q.z)).join(', ')}`, { rank: 80 });
  else part.add('pass', 'world', `solid in the running game: ${Object.entries(solid).map(([k, n]) => `${n} ${k}`).join(', ')}. Its ground is within ${diffs[0].toFixed(2)} m of the survey within one 1 m cell (plain difference at most ${plain[0].plain.toFixed(2)} m, at ${at(plain[0].x, plain[0].z)})`);
}
const gameWorld = live ? { ...world, collision: restoreCollision(data.collision.CollisionWorld, live) } : world;
const R2 = R - 2e-3;

// ---------- 1 and 2. every step of the runs into things ----------

const insideOf = outlineJudge(manifest, data.props, data.structures);
let steps = 0;
let illegal = 0;
let jumps = 0;
const judge = (x, y, z, what) => {
  const body = data.bodyAt(x, z, y);
  const solid = gameWorld.collision.solidAt(x, z, body);
  const bad = insideOf(x, z, body) || solid ? `inside ${solid ?? 'a building'}` : gameWorld.collision.distanceToWalls(x, z, 1, body) < R2 ? 'too close to a wall' : !Number.isFinite(x + y + z) ? 'nowhere' : '';
  if (bad && illegal++ < 8) part.add('fail', `illegal:${what}:${bad}`, `the player was ${bad} at ${at(x, z)} while ${what}`, { rank: 95 });
};
if (many) {
  let worst = { d: 0 };
  const touched = {};
  many.out.forEach((rec, i) => {
    const sc = scenarios[i];
    const what = sc.kind ? `running at ${sc.what}` : `running into ${sc.what}`;
    const s = createPlayerState(rec.start);
    const t = createPlayerState();
    placeOnGround(t, sc.x, sc.z, gameWorld);
    Object.assign(s, { x: t.x, y: t.y, z: t.z });
    for (const [n, moveX, moveZ, moveY, run, jump, yaw, pitch, x, y, z] of rec.steps) {
      for (let k = 0; k < n; k++) stepPlayer(s, { moveX, moveZ, moveY, run: !!run, jump: !!jump, yaw, pitch }, gameWorld);
      steps += n;
      if (jump) jumps++;
      const d = Math.hypot(s.x - x, s.y - y, s.z - z);
      if (!(d <= worst.d)) worst = { d, what, x, z };
      judge(x, y, z, what);
    }
    if (sc.kind) { // did it get there at all, or did it stop at something else?
      const k = (touched[sc.kind] ??= { tried: 0, stopped: 0 });
      k.tried++;
      if (rec.steps.some((q) => Math.hypot(q[8] - sc.target.x, q[10] - sc.target.z) < sc.target.r + R + 0.5)) k.stopped++;
    }
  });
  part.numbers.ranAt = touched;
  part.numbers.worstDisagreementMm = Math.round(worst.d * 1e6) / 1e3;
  if (worst.d > 0.001) part.add('warn', 'agree', `the browser and Node disagree by ${worst.d.toFixed(3)} m while ${worst.what} at ${at(worst.x, worst.z)}`, { rank: 30 });
  else part.add('pass', 'agree', `browser and Node agree to ${(worst.d * 1e6).toFixed(3)} micrometers over ${steps} steps`);
  if (!illegal) part.add('pass', 'legal', `${scenarios.length} runs into walls and things, never inside one: ${Object.entries(touched).map(([k, t]) => `${t.tried} at ${k}`).join(', ')}`);
}
if (real) {
  for (const q of real.steps) judge(q[8], q[9], q[10], 'walking with real keys');
  steps += real.steps.length;
  const travelled = real.steps.reduce((a, s, i) => a + (i ? Math.hypot(s[8] - real.steps[i - 1][8], s[10] - real.steps[i - 1][10]) : 0), 0);
  const expected = PLAYER.runSpeed * (real.steps.reduce((a, s) => a + s[0], 0) / PLAYER.hz - 1);
  if (travelled < expected * 0.7) part.add('fail', 'keys', `with W and Shift held for ${o.seconds} s the player went ${travelled.toFixed(1)} m; ${expected.toFixed(0)} m expected`, { rank: 92 });
  else part.add('pass', 'keys', `W and Shift held for ${o.seconds} s: ${travelled.toFixed(1)} m along ${promenade?.name ?? 'the lawn'}`);
  const eye = real.camera.y - real.ground;
  if (Math.abs(eye - PLAYER.eyeHeight) > 0.08) part.add('fail', 'eye', `the camera is ${eye.toFixed(2)} m above the ground while standing, not ${PLAYER.eyeHeight} m`, { rank: 60 });
  else part.add('pass', 'eye', `standing eye height ${eye.toFixed(2)} m`);
  part.numbers.realMeters = Math.round(travelled * 10) / 10;
}

// ---------- 3. the interiors ----------

for (const v of visits) {
  const lobby = !FIRST.has(v.id);
  const through = v.doors.find((d) => d.full) ?? (lobby ? v.doors[0] : undefined);
  const pictures = v.pictures;
  if (!through?.ok) part.add('fail', `interior:${v.id}`, `${v.name}: ${through ? `${through.name} (${through.id}) at ${at(through.x, through.z)}: ${through.problems.join('; ')}` : `no door can be reached from a street: ${v.doors.map((d) => `${d.id} ${d.problems[0] ?? ''}`).slice(0, 3).join('; ')}`}`, { rank: 97, pictures });
  else part.add('pass', `interior:${v.id}`, `${v.name}: ${lobby ? 'a way leads there from the street; in' : 'from the street'} through "${through.name}" (${through.id}), ${through.square} m2 of floor reached behind it, ${lobby ? 'and out again' : 'back out to the street'}; ${(through.meters ?? 0).toFixed(0)} m in all. The door opened ${through.openAfter.toFixed(1)} s after arriving`, { pictures });
  for (const d of v.doors) if (d !== through && !d.ok) part.add(/no way on foot/.test(d.problems[0] ?? '') && d.problems.length === 1 ? 'warn' : 'fail', `door:${d.id}`, `${v.name}, ${d.name} (${d.id}) at ${at(d.x, d.z)}: ${d.problems.slice(0, 2).join('; ')}`, { rank: 75, x: d.x, z: d.z });
  const fine = v.doors.filter((d) => d !== through && d.ok).length;
  if (fine) part.add('pass', `doors:${v.id}`, `${v.name}: ${fine} more doors reached from the street and crossed both ways`);
}
part.numbers.interiors = visits.map((v) => ({ name: v.name, doors: v.doors.length, fine: v.doors.filter((d) => d.ok).length, detail: v.doors }));

// ---------- 4. the drawn ground ----------

if (seen) {

const cm = new Int16Array(Uint8Array.from(Buffer.from(seen.cm, 'base64')).buffer);
const rgb = Buffer.alloc(seen.w * seen.h * 3);
const count = { walk: 0, off: 0, hole: 0 };
const offs = [];
const spots = new Map(); // 8 m squares with bad ground
for (let j = 0; j < seen.h; j++) for (let i = 0; i < seen.w; i++) {
  let v = cm[j * seen.w + i];
  const x = seen.minX + (i + 0.5) * seen.cell;
  const z = seen.minZ + (j + 0.5) * seen.cell;
  const walkable = (!campus || inPolygon(campus.polygon, x, z)) && gameWorld.collision.isFree(x, z, 0.75);
  let c = [70, 74, 80];
  if (walkable) {
    count.walk++;
    if (v !== 32767 && Math.abs(v) > 10 && world.floors) { // a deck, stairs or a terrace: compare with the floor there
      const y = world.groundAt(x, z) + v / 100;
      const f = world.floors.floorAt(x, z, y + 0.3);
      if (f !== null && f !== undefined && Math.abs(f - y) < 0.2) v = 0;
    }
    if (v === 32767) { count.hole++; c = [255, 0, 255]; } else {
      const a = Math.min(1, Math.abs(v) / 30);
      c = v > 0 ? [235, 235 - 200 * a, 230 - 200 * a] : [235 - 200 * a, 235 - 120 * a, 235];
      offs.push(Math.abs(v));
      if (Math.abs(v) > 10) count.off++;
    }
    if (v === 32767 || Math.abs(v) > 10) {
      const k = `${Math.floor(x / 8)},${Math.floor(z / 8)}`;
      const s = spots.get(k) ?? { n: 0, x, z, worst: 0, hole: 0 };
      s.n++;
      if (v === 32767) { s.hole++; if (s.hole === 1 && !s.worst) { s.x = x; s.z = z; } } else if (Math.abs(v) > Math.abs(s.worst)) { s.worst = v; s.x = x; s.z = z; }
      spots.set(k, s);
    }
  }
  c.forEach((q, k) => { rgb[(j * seen.w + i) * 3 + k] = Math.round(q); });
}
groundPicture = join(o.out, 'player_browser_ground.png');
await sharp(rgb, { raw: { width: seen.w, height: seen.h, channels: 3 } }).png().toFile(groundPicture);
offs.sort((a, b) => a - b);
const share = count.off / (count.walk || 1);
const holes = count.hole / (count.walk || 1);
const weight = (s) => (s.hole ? 1e4 + s.hole : Math.abs(s.worst)); // the worst point of each square; one stray sample is no spot
const bad = [...spots.values()].filter((s) => s.n >= 4).sort((a, b) => weight(b) - weight(a)).slice(0, 4).map((s) => `${at(s.x, s.z)} ${s.hole ? 'nothing drawn' : `${s.worst > 0 ? '+' : ''}${s.worst} cm`}`);
Object.assign(part.numbers, { groundMedianCm: offs[Math.floor(offs.length / 2)] ?? null, ground95Cm: offs[Math.floor(offs.length * 0.95)] ?? null, groundOffShare: Math.round(share * 1e4) / 1e4, groundHoleShare: Math.round(holes * 1e4) / 1e4 });
if (holes > 0.0005) part.add('fail', 'ground:holes', `no ground is drawn on ${(holes * 100).toFixed(2)}% of the walkable campus: ${bad.join(', ')}`, { rank: 80, pictures: [groundPicture] });
if (share > 0.002) part.add(share > 0.05 ? 'fail' : 'warn', 'ground:off', `the drawn surface is more than 10 cm off the walking height on ${(share * 100).toFixed(1)}% of the walkable campus (objects standing there count too). Worst: ${bad.join(', ')}`, { rank: 40 + share * 100, pictures: [groundPicture] });
if (holes <= 0.0005 && share <= 0.002) part.add('pass', 'ground', `drawn ground and walking height agree: median ${part.numbers.groundMedianCm} cm, 95% within ${part.numbers.ground95Cm} cm, over ${count.walk} points half a meter apart`);
}

// ---------- 5. the main routes, every footpath and every wall, in the world of the running game ----------

if (live && all) {
  const code = await new Promise((r) => spawn(process.execPath, [join(dirname(fileURLToPath(import.meta.url)), 'player.mjs'), '--walls', join(o.out, 'game_walls.json'), '--pub', o.pub, '--out', o.out], { stdio: 'inherit', windowsHide: true }).once('exit', r));
  part.add(code ? 'fail' : 'pass', 'walls', `the Node player walked the whole campus in the world of the running game, see "player_game_world"${code ? ' (it failed)' : ''}`, { rank: 70 });
}
const sheet = join(o.out, 'interiors.jpg');
const cells = visits.flatMap((v) => v.pictures.map((file) => ({ file, label: v.name, note: v.doors[0]?.name ?? '', bad: !v.doors[0]?.ok })));
const first = visits.filter((v) => FIRST.has(v.id));
const rest = visits.filter((v) => !FIRST.has(v.id));
if (cells.length) await contactSheet(cells, sheet, { columns: Math.min(4, cells.length), title: 'Inside the interiors, looking back to the door' });
Object.assign(part.numbers, { steps, jumps, runs: scenarios.length, bulkMs: many?.ms ?? null });
const doors = visits.flatMap((v) => v.doors);
process.exitCode = part.finish({
  checked: steps + doors.length, pictures: [sheet, join(o.out, 'player_browser_end.png'), groundPicture].filter((f) => f && existsSync(f)),
  summary: `${first.filter((v) => v.doors.find((d) => d.full)?.ok).length} of ${first.length} first-tier interiors entered from the street and left again, ${rest.filter((v) => v.doors[0]?.ok).length} of ${rest.length} lobbies entered, ${doors.filter((d) => d.ok).length} of ${doors.length} doors fine. ${scenarios.length} runs into walls and things, ${illegal} illegal steps. GPU ${part.numbers.gpuSeconds} s.`,
});
