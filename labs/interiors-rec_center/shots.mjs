// Pictures of the lab page's named places, several from one page load, with the numbers of each.
//   node labs/interiors-rec_center/shots.mjs [--walk] [--size 1280x720] [--url "?light=stand-in"] lobby gym@21 ...
// --walk: first runs through the building with the W key, along `visit` in route.json, nothing loaded beforehand.
// --game: the main game at / instead of the lab: at medium (--quality): walks in from the paseo through every stop of `visit` in
//         route.json and out again, with a picture (game_<n>_<room>.png) at each stop. Places are left out.
// place@hour. Pictures go to .tmp/interior_rec_center/<place>_<hour>.png. Waits for the lock of the chip it draws on.
import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, noReloads, openChrome, parseArgs, root, underLock } from '../../tools/assets/lib/chrome.mjs';

const o = parseArgs(argvOf(), ['walk', 'game']);
const gpu = o.gpu ?? 'amd';
await underLock(fileURLToPath(import.meta.url), GPUS[gpu].lock);
const [width, height] = (o.size ?? '1280x720').split('x').map(Number);
const out = join(root, '.tmp', 'interior_rec_center');
mkdirSync(out, { recursive: true });
const browser = await openChrome(gpu);
const kill = setTimeout(() => { console.error('gave up after 9 minutes'); void browser.close().finally(() => process.exit(124)); }, 540_000);
let errors = 0;
try {
  const context = await browser.newContext({ viewport: { width, height } });
  await noReloads(context);
  const page = await context.newPage();
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) { if (m.type() === 'error') errors++; console.log(`[${m.type()}]`, m.text().slice(0, 300), m.location().url); } });
  context.on('response', (r) => { if (r.status() >= 400) console.log('[http]', r.status(), r.url()); });
  page.on('pageerror', (e) => { errors++; console.log('[page error]', e.message); });
  const t = Date.now();
  await page.goto(o.game ? `http://127.0.0.1:45170/?pos=254,62&look=150,0&time=13&quality=${o.quality ?? 'medium'}` : `http://127.0.0.1:45170/labs/interiors-rec_center/${o.url ?? ''}`, { waitUntil: 'load' });
  await page.waitForFunction('window.__ready === true', null, { timeout: 240_000 });
  console.log(`ready after ${((Date.now() - t) / 1000).toFixed(1)} s`);
  if (o.walk) {
    const visit = JSON.parse(readFileSync(new URL('./route.json', import.meta.url), 'utf8')).visit;
    const r = await page.evaluate(async (visit) => {
      const T = (30.67 * Math.PI) / 180;
      const world = ([u, v]) => [301.4 + u * Math.cos(T) - v * Math.sin(T), 87.75 - (u * Math.sin(T) + v * Math.cos(T))];
      const c = window.__game.controller;
      const s = c.state;
      const [x0, z0] = world(visit[0].path[0]);
      await window.__game.goto(`pos=${x0},${z0}&look=150,0&time=13`);
      const key = (type, code, k) => window.dispatchEvent(new KeyboardEvent(type, { code, key: k, bubbles: true }));
      const log = [], rooms = [];
      const before = window.__interiors.stats().length;
      const t0 = performance.now();
      key('keydown', 'KeyW', 'w');
      out: for (const leg of visit)
        for (const p of leg.path) {
          const [x, z] = world(p);
          const start = performance.now();
          while (Math.hypot(x - s.x, z - s.z) > 0.25) {
            await new Promise(requestAnimationFrame);
            c.setView(Math.atan2(x - s.x, -(z - s.z)), 0);
            const room = window.__interiors.indoors.roomAt(s.x, s.y + 1, s.z)?.room.id ?? 'outside';
            if (rooms.at(-1) !== room) rooms.push(room);
            if (performance.now() - start > 25_000) { log.push(`${leg.name}: did not reach ${p}, at ${s.x.toFixed(2)}, ${s.y.toFixed(2)}, ${s.z.toFixed(2)}`); break out; }
          }
          if (Math.abs(s.y - p[2]) > 0.7) log.push(`${leg.name}: feet at ${s.y.toFixed(2)}, path at ${p[2]}`);
        }
      key('keyup', 'KeyW', 'w');
      return { loadedBefore: before, seconds: Math.round((performance.now() - t0) / 1000), rooms, log };
    }, visit);
    console.log('walk:', JSON.stringify(r));
    if (r.log.length) errors++;
  }
  if (o.game) {
    const visit = JSON.parse(readFileSync(new URL('./route.json', import.meta.url), 'utf8')).visit;
    const T = (30.67 * Math.PI) / 180;
    const world = ([u, v]) => [301.4 + u * Math.cos(T) - v * Math.sin(T), 87.75 - (u * Math.sin(T) + v * Math.cos(T))];
    const [x0, z0] = world(visit[0].path[0]);
    await page.evaluate(([x, z]) => window.__game.goto(`pos=${x},${z}&look=150,3&time=13`), [x0, z0]);
    await page.screenshot({ path: join(out, 'game_0_paseo.png') });
    for (const [n, leg] of visit.entries()) {
      const r = await page.evaluate(async (path) => {
        const c = window.__game.controller, s = c.state, t0 = performance.now();
        const key = (type) => window.dispatchEvent(new KeyboardEvent(type, { code: 'KeyW', key: 'w', bubbles: true }));
        let why = '';
        key('keydown');
        out: for (const [x, z, y] of path) {
          const start = performance.now();
          while (Math.hypot(x - s.x, z - s.z) > 0.25) {
            await new Promise(requestAnimationFrame);
            c.setView(Math.atan2(x - s.x, -(z - s.z)), 0);
            if (performance.now() - start > 40_000) { why = `did not reach ${x.toFixed(1)}, ${z.toFixed(1)}`; break out; }
          }
          if (Math.abs(s.y - y) > 0.7) why = `feet at ${s.y.toFixed(2)}, path at ${y}`;
        }
        key('keyup');
        return { why, at: [s.x, s.y, s.z].map((q) => +q.toFixed(2)), seconds: Math.round((performance.now() - t0) / 1000) };
      }, leg.path.map((p) => [...world(p), p[2]]));
      const look = o.look?.split(';')[n]?.split(',').map(Number);
      if (look) await page.evaluate(([yaw, pitch]) => window.__game.look(yaw, pitch), look);
      await page.waitForTimeout(1500);
      const st = await page.evaluate(() => ({ ...window.__stats }));
      console.log(`game ${n + 1} ${leg.name}: ${JSON.stringify(r)} calls ${st.calls ?? st.drawCalls}, triangles ${st.triangles}`);
      if (r.why) errors++;
      await page.screenshot({ path: join(out, `game_${n + 1}_${leg.name.replace(/\W+/g, '-')}.png`) });
      if (r.why) break;
    }
  }
  for (const [i, name] of o._.entries()) {
    const [at, hour = '13'] = name.split('@');
    const s = Date.now();
    await page.evaluate(([a, h]) => window.__shot({ at: a, time: h }), [at, hour]);
    const n = await page.evaluate(() => ({ ...window.__stats }));
    const b = n.interiors?.[0] ?? {};
    if (i === 0) console.log(JSON.stringify(b));
    console.log(`${name}: calls ${n.calls ?? n.drawCalls}, triangles ${n.triangles}, interior ${b.triangles} in ${b.zones?.length} zones, ${b.furniture} pieces, room ${b.room}, ${((Date.now() - s) / 1000).toFixed(1)} s`);
    await page.screenshot({ path: join(out, `${at}_${hour}.png`) });
  }
} finally {
  clearTimeout(kill);
  await browser.close();
}
console.log(`${errors} errors`);
process.exitCode = errors ? 1 : 0;
