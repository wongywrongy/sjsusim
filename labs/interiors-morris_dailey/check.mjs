#!/usr/bin/env node
// Morris Dailey Auditorium in a real browser on the RTX 4090: walks through it with the W key, and takes
// pictures, all in one page load.
//   node labs/interiors-morris_dailey/check.mjs [--walk] [--views hall,lobby,hall@21] [--out .tmp/interior_morris_dailey] [--size 960x540] [--query full]
import { mkdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { argvOf, noReloads, openChrome, parseArgs, underLock } from '../../tools/assets/lib/chrome.mjs';

await underLock(fileURLToPath(import.meta.url), 'gpu');
const o = parseArgs(argvOf(), ['walk']);
const out = resolve(o.out ?? '.tmp/interior_morris_dailey');
const [width, height] = (o.size ?? '960x540').split('x').map(Number);
const AX = -0.89;
// Grid points, one after the other: lawn, portal, lobby, down an aisle, along the stage, back up, stairs, balcony, its rail, and out again.
const ROUTE = [[-26, AX], [-20.4, AX], [-17, AX], [-11, AX], [-11, 4.96], [-8.6, 4.96], [14.6, 4.96], [15.1, AX], [14.6, -6.74], [-8.6, -6.74], [-11, -6.74], [-11.1, -5.4], [-15.9, -5.4], [-16.2, -7.1],
  [-15.4, -7.1], [-10.9, -7.1], [-10.9, -6.74], [-8.7, -6.74], [-2.6, -6.74], [-2.55, AX], [-2.6, 4.96], [-8.7, 4.96], [-10.9, 4.96], [-10.9, 5.3], [-15.4, 5.3], [-16.2, 3.7], [-11.1, 3.7], [-11, AX], [-17, AX], [-24.6, AX]];

const browser = await openChrome('4090');
let code = 0;
try {
  const context = await browser.newContext({ viewport: { width, height } });
  await noReloads(context);
  const page = await context.newPage();
  const errors = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('response', (r) => r.status() >= 400 && errors.push(`${r.status()} ${r.url()}`));
  page.on('pageerror', (e) => errors.push(String(e)));
  const t0 = Date.now();
  await page.goto('http://127.0.0.1:45170/labs/interiors-morris_dailey/?at=outside' + (o.query ? `&${o.query}` : ''), { timeout: 90_000 });
  await page.waitForFunction('window.__ready === true', null, { timeout: 150_000 }).catch(async (e) => {
    console.log('not ready:', await page.evaluate(() => JSON.stringify({ text: document.body.innerText.slice(0, 600), stats: window.__stats ?? null })).catch(String));
    for (const x of [...new Set(errors)].slice(0, 12)) console.log('console error:', x.slice(0, 600));
    mkdirSync(out, { recursive: true });
    await page.screenshot({ path: join(out, `${o.name ?? 'view'}_not_ready.png`) }).catch(() => {});
    throw e;
  });
  console.log(`ready after ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  mkdirSync(out, { recursive: true });
  for (const v of (o.views ?? '').split(',').filter(Boolean)) {
    const [at, time] = v.split('@');
    await page.evaluate(([at, time]) => window.__shot(time ? { at, time } : { at }), [at, time]);
    await page.waitForTimeout(350);
    await page.screenshot({ path: join(out, `${o.name ?? 'view'}_${at}${time ? `_${time}h` : ''}.png`) });
  }
  if (o.walk) {
    await page.evaluate(() => window.__shot({ pos: '-24,23.5', look: '59,0' }));
    const r = await page.evaluate(async (route) => {
      const c = window.__game.controller;
      const T = (31.0374 * Math.PI) / 180;
      const world = ([u, v]) => [0.76 + u * Math.cos(T) - v * Math.sin(T), -1.29 - (u * Math.sin(T) + v * Math.cos(T))];
      const s = c.state;
      [s.x, s.z] = world([-30, -0.89]);
      s.y = 0.4;
      const key = (type) => window.dispatchEvent(new KeyboardEvent(type, { code: 'KeyW', key: 'w', bubbles: true }));
      const log = [];
      let low = 9, high = -9;
      const rooms = [];
      key('keydown');
      for (const p of route) {
        const [x, z] = world(p);
        const start = performance.now();
        let ok = false;
        while (!ok && performance.now() - start < 30_000) {
          await new Promise(requestAnimationFrame);
          c.setView(Math.atan2(x - s.x, -(z - s.z)), 0);
          ok = Math.hypot(x - s.x, z - s.z) < 0.3;
          low = Math.min(low, s.y);
          high = Math.max(high, s.y);
          const room = window.__interiors.indoors.roomAt(s.x, s.y + 1, s.z)?.room.id ?? 'outside';
          if (rooms.at(-1) !== room) rooms.push(room);
        }
        if (!ok) {
          log.push(`did not reach ${p}: at ${s.x.toFixed(2)}, ${s.y.toFixed(2)}, ${s.z.toFixed(2)}`);
          break;
        }
      }
      key('keyup');
      return { log, low, high, rooms };
    }, ROUTE);
    console.log('walk:', JSON.stringify(r));
    if (r.log.length) code = 1;
  }
  await page.evaluate(() => window.__shot({ at: 'hall' }));
  console.log('stats:', JSON.stringify(await page.evaluate(() => window.__stats)));
  for (const e of [...new Set(errors)].slice(0, 12)) console.log('console error:', e.slice(0, 400));
  if (errors.length) code = 1;
} finally {
  await browser.close();
}
process.exit(code);
