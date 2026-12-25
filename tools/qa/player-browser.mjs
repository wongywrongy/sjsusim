#!/usr/bin/env node
// The scripted player in the real game. player.mjs covers the whole campus in Node; this proves that Node and the
// browser do the same thing, and looks at what Node can't see:
//   1. same world: walls, solids, bounds and ground heights of the running game against the ones Node builds from the files
//   2. real keys: W and Shift held down for a few seconds of real time, steered along a promenade
//   3. thousands more steps through the game's own input and controller code: into walls, along them, jumping
//   4. every recorded step is replayed in Node; positions must agree to a millimeter
//   5. what you see is what you stand on: the height of the drawn ground against ctx.groundAt, every half meter of campus
// If the game has walls the files don't explain (fences added by systems), they are saved to game_walls.json and
// player.mjs runs again with them.
//   node tools/qa/player-browser.mjs [--site DIR | --url BASE --pub DIR] [--out DIR] [--seconds 5] [--pushes 160]
import { spawn } from 'node:child_process';
import { existsSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { hardLimit, openGame } from './lib/game.mjs';
import { launchChrome, takeGpu } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { openSite } from './lib/serve.mjs';
import { bearing, inPolygon, loadWorld, outlineJudge, pathLength } from './lib/world.mjs';

const o = partArgs({ seconds: 5, pushes: 160 });
const part = startPart('player_browser', 'Scripted player in the real browser, compared with Node', o.out);
const data = await loadWorld(o.pub);
const { world, manifest } = data;
const { stepPlayer, placeOnGround } = data.sim;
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
  return { out, ms: Math.round(performance.now() - t0) };
}

const readWorld = (points) => {
  const { world: w, groundAt } = window.__game.ctx;
  const c = w.collision;
  return { cell: c.cell, seg: Array.from(c.seg), solids: c.solids.map((s) => ({ id: s.id, rings: s.rings, range: s.range })), bounds: w.bounds, ground: points.map(([x, z]) => groundAt(x, z)) };
};

// ---------- under the GPU lock ----------

const site = await openSite(o);
const gpu = await takeGpu('qa: scripted player in the browser');
let browser = null;
const relax = hardLimit(150_000, part.id, () => browser?.close());
let live;
let real;
let many;
let seen;
let page;
try {
  ({ browser } = await launchChrome());
  const start = promenade ? promenade.points[0] : [data.app.DEFAULT_SPAWN.x, data.app.DEFAULT_SPAWN.z];
  const g = await openGame(browser, site.url, { view: `pos=${start.join(',')}&time=13`, size: [1280, 720] });
  page = g.page;
  live = await page.evaluate(readWorld, samples);
  await page.evaluate(record, promenade?.points ?? null);
  await page.keyboard.down('ShiftLeft');
  await page.keyboard.down('KeyW');
  await page.waitForTimeout(o.seconds * 1000);
  await page.keyboard.up('KeyW');
  await page.keyboard.up('ShiftLeft');
  await page.waitForTimeout(500); // roll to a stop, so the camera stands still over the feet
  real = await page.evaluate(stopRecording);
  await page.screenshot({ path: join(o.out, 'player_browser_end.png') });
  many = await page.evaluate(bulk, scenarios);
  seen = await page.evaluate((b) => window.__qa.ground(b), { minX: Math.floor(bx0), minZ: Math.floor(bz0), maxX: Math.ceil(bx1), maxZ: Math.ceil(bz1) });
  for (const e of new Set(g.errors)) part.add('fail', `console:${e.slice(0, 80)}`, e.slice(0, 300), { rank: 100 });
} finally {
  relax();
  await browser?.close().catch(() => {});
  part.numbers.gpuSeconds = Math.round(gpu.heldMs() / 100) / 10;
  part.numbers.gpuWaitSeconds = Math.round(gpu.waitedMs / 100) / 10;
  await gpu.release();
  await site.close();
}

// ---------- 1. the same world? ----------

const mm = (v) => Math.round(v * 1000);
const wallKeys = (seg) => {
  const m = new Map();
  for (let i = 0; i < seg.length; i += 4) {
    const [a, b] = [`${mm(seg[i])},${mm(seg[i + 1])}`, `${mm(seg[i + 2])},${mm(seg[i + 3])}`];
    m.set(a < b ? `${a};${b}` : `${b};${a}`, seg.slice(i, i + 4));
  }
  return m;
};
const mine = wallKeys(world.collision.seg);
const theirs = wallKeys(live.seg);
const extra = [...theirs].filter(([k]) => !mine.has(k)).map(([, s]) => s);
const lost = [...mine].filter(([k]) => !theirs.has(k)).map(([, s]) => s);
const groundDiff = samples.reduce((m, [x, z], i) => Math.max(m, Math.abs(live.ground[i] - world.groundAt(x, z))), 0);
const solidEnds = new Set(live.solids.flatMap((s) => s.rings.flatMap((r) => r.map((p, i) => { const q = r[(i + 1) % r.length]; const [a, b] = [`${mm(p[0])},${mm(p[1])}`, `${mm(q[0])},${mm(q[1])}`]; return a < b ? `${a};${b}` : `${b};${a}`; }))));
const free = [...theirs].filter(([k]) => !solidEnds.has(k)).map(([, s]) => s);
if (lost.length) part.add('fail', 'world:lost', `${lost.length} walls from the data files are missing in the running game, e.g. at ${at(lost[0][0], lost[0][1])}`, { rank: 90 });
if (groundDiff > 0.002) part.add('fail', 'world:ground', `ground heights differ by up to ${groundDiff.toFixed(3)} m between the running game and the data files`, { rank: 90 });
if (!lost.length && groundDiff <= 0.002) part.add('pass', 'world', `same world: ${theirs.size} walls, ${live.solids.length} solids, ground within ${(groundDiff * 1000).toFixed(2)} mm at ${samples.length} points${extra.length ? `; ${extra.length} more walls come from systems` : ''}`);
let replayWorld = world;
if (extra.length || lost.length) {
  const dump = join(o.out, 'game_walls.json');
  writeFileSync(dump, JSON.stringify({ cell: live.cell, solids: live.solids, extraWalls: free }));
  const c = new data.collision.CollisionWorld(live.cell);
  for (const s of live.solids) c.addPolygon(s.id, { outer: s.rings[0], holes: s.rings.slice(1) }, s.range);
  c.groups = world.collision.groups; // railings, from structures.json
  for (const w of free) c.addWall([w[0], w[1]], [w[2], w[3]]);
  replayWorld = { ...world, collision: c };
}

// ---------- 2 to 4. replay every step in Node ----------

const insideOf = outlineJudge(manifest, data.props, data.structures);
let worst = { d: 0 };
let steps = 0;
let illegal = 0;
let jumps = 0;
function replay(rec, what, spot) {
  const s = createPlayerState(rec.start);
  if (spot) { // the game's teleport against Node's
    const t = createPlayerState();
    placeOnGround(t, spot.x, spot.z, replayWorld);
    const d = Math.hypot(t.x - rec.start.x, t.y - rec.start.y, t.z - rec.start.z);
    if (d > worst.d) worst = { d, what: `${what} (start)`, x: t.x, z: t.z };
    Object.assign(s, { x: t.x, y: t.y, z: t.z });
  }
  for (const [n, moveX, moveZ, moveY, run, jump, yaw, pitch, x, y, z] of rec.steps) {
    for (let i = 0; i < n; i++) stepPlayer(s, { moveX, moveZ, moveY, run: !!run, jump: !!jump, yaw, pitch }, replayWorld);
    steps += n;
    if (jump) jumps++;
    const d = Math.hypot(s.x - x, s.y - y, s.z - z);
    if (!(d <= worst.d)) worst = { d, what, x, z };
    const body = data.bodyAt(x, z, y);
    const bad = insideOf(x, z, body) || replayWorld.collision.solidAt(x, z, body) ? 'inside a building' : replayWorld.collision.distanceToWalls(x, z, 1, body) < R - 2e-3 ? 'too close to a wall' : y < body.y - 1e-6 ? 'below the ground' : !Number.isFinite(x + y + z) ? 'nowhere' : '';
    if (bad && illegal++ < 5) part.add('fail', `illegal:${what}:${bad}`, `in the browser the player was ${bad} at ${at(x, z)} while ${what}`, { rank: 95 });
  }
}
replay(real, 'walking with real keys');
many.out.forEach((r, i) => replay(r, `running into ${scenarios[i].what}`, scenarios[i]));
if (worst.d > 0.001) part.add('fail', 'agree', `the browser and Node disagree by ${worst.d.toFixed(3)} m while ${worst.what} at ${at(worst.x, worst.z)}`, { rank: 88 });
else part.add('pass', 'agree', `browser and Node agree to ${(worst.d * 1e6).toFixed(3)} micrometers over ${steps} steps`);

const travelled = real.steps.reduce((a, s, i) => a + (i ? Math.hypot(s[8] - real.steps[i - 1][8], s[10] - real.steps[i - 1][10]) : 0), 0);
const seconds = real.steps.reduce((a, s) => a + s[0], 0) / PLAYER.hz;
const expected = PLAYER.runSpeed * (o.seconds - 0.35);
if (travelled < expected * 0.8) part.add('fail', 'keys', `with W and Shift held for ${o.seconds} s the player went ${travelled.toFixed(1)} m; ${expected.toFixed(0)} m expected`, { rank: 92 });
else part.add('pass', 'keys', `W and Shift held for ${o.seconds} s: ${travelled.toFixed(1)} m along ${promenade?.name ?? 'the lawn'} in ${seconds.toFixed(1)} simulated seconds`);
const eye = real.camera.y - real.ground;
if (Math.abs(eye - PLAYER.eyeHeight) > 0.03) part.add('fail', 'eye', `the camera is ${eye.toFixed(2)} m above the ground while standing, not ${PLAYER.eyeHeight} m`, { rank: 60 });
else part.add('pass', 'eye', `standing eye height ${eye.toFixed(2)} m`);

// ---------- 5. the drawn ground ----------

const cm = new Int16Array(Uint8Array.from(Buffer.from(seen.cm, 'base64')).buffer);
const rgb = Buffer.alloc(seen.w * seen.h * 3);
const count = { walk: 0, off: 0, hole: 0 };
const offs = [];
const spots = new Map(); // 8 m squares with bad ground
for (let j = 0; j < seen.h; j++) for (let i = 0; i < seen.w; i++) {
  const v = cm[j * seen.w + i];
  const x = seen.minX + (i + 0.5) * seen.cell;
  const z = seen.minZ + (j + 0.5) * seen.cell;
  const walkable = (!campus || inPolygon(campus.polygon, x, z)) && replayWorld.collision.isFree(x, z, 0.75);
  let c = [70, 74, 80];
  if (walkable) {
    count.walk++;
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
const groundPicture = join(o.out, 'player_browser_ground.png');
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

// ---------- fences the files don't know about: walk the whole campus again with them ----------

if (extra.length || lost.length) {
  const code = await new Promise((r) => spawn(process.execPath, [join(dirname(fileURLToPath(import.meta.url)), 'player.mjs'), '--walls', join(o.out, 'game_walls.json'), '--pub', o.pub, '--out', o.out], { stdio: 'inherit', windowsHide: true }).once('exit', r));
  part.add(code ? 'fail' : 'pass', 'walls', `${extra.length} walls added by the game's systems: the Node player ran the campus again with them, see "player_game_world"${code ? ' (it failed)' : ''}`, { rank: 70 });
}
Object.assign(part.numbers, { steps, jumps, wallPushes: scenarios.length - inside.length, teleportsIntoBuildings: inside.length, bulkMs: many.ms, realMeters: Math.round(travelled * 10) / 10, extraWalls: extra.length, worstDisagreementMm: Math.round(worst.d * 1e6) / 1e3 });
process.exitCode = part.finish({
  checked: steps, pictures: [join(o.out, 'player_browser_end.png'), groundPicture].filter(existsSync),
  summary: `${travelled.toFixed(0)} m with real keys, ${steps} steps replayed in Node, largest difference ${(worst.d * 1000).toFixed(4)} mm. Drawn ground: median ${part.numbers.groundMedianCm} cm off. GPU ${part.numbers.gpuSeconds} s.`,
});
