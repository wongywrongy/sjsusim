#!/usr/bin/env node
// Pictures of the streets lab on the RTX 4090, several views from one page load.
//   node tools/lock-run.mjs gpu -- node labs/streets/tools/shots.mjs [set] [page query]        pictures: .tmp/streets/<set>_<name>.png
import { mkdirSync } from 'node:fs';
import { DEV_SERVER, launchChrome, webglRenderer } from '../../../tools/qa/lib/gpu.mjs';

const SETS = {
  paint: {
    corner_4th_san_fernando: 'pos=-262,-83&look=128,-7&time=15',
    corner_7th_san_salvador: 'pos=316,262&look=40,-8&time=15',
    along_4th: 'pos=-222,-28&look=150,-5&time=15',
    above_4th_san_fernando: 'pos=-246,55,-64&look=0,-89&time=13',
    along_san_fernando: 'pos=60,-241&look=60,-6&time=15',
    crosswalk_close: 'pos=-244,-86&look=70,-28&time=15',
    night_corner: 'pos=-262,-83&look=128,-7&time=22',
  },
};
const [set = 'paint', query = ''] = process.argv.slice(2);
const views = SETS[set] ?? Object.fromEntries([[set.replace(/\W+/g, '_'), set]]);
mkdirSync('.tmp/streets', { recursive: true });
const { browser } = await launchChrome();
let failed = 0;
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') { console.log(`[${m.type()}]`, m.text().slice(0, 400)); if (m.type() === 'error') failed = 1; } });
  page.on('response', (r) => { if (r.status() >= 400) console.log(`[${r.status()}]`, r.url()); });
  page.on('pageerror', (e) => { failed = 1; console.log('[page]', e.message); });
  const first = Object.values(views)[0];
  await page.goto(`${DEV_SERVER}/labs/streets/?${first}${query ? `&${query}` : ''}`, { waitUntil: 'load', timeout: 120000 });
  await page.waitForFunction('window.__ready === true', null, { timeout: 240000 });
  console.log(await webglRenderer(page));
  for (const [name, v] of Object.entries(views)) {
    await page.evaluate((q) => window.__game.goto(q), v);
    await page.waitForTimeout(400);
    await page.screenshot({ path: `.tmp/streets/${set in SETS ? `${set}_` : ''}${name}.png` });
    const s = await page.evaluate(() => {
      const g = window.__game.ctx.scene.getObjectByName('streets:flat');
      return { calls: window.__stats.calls, triangles: window.__stats.triangles, flat: g?.userData, slots: window.__stats.systems };
    });
    console.log(name, JSON.stringify({ calls: s.calls, triangles: s.triangles, flat: s.flat }));
    if (name === Object.keys(views)[0]) console.log(JSON.stringify(s.slots));
  }
} finally {
  await browser.close();
}
process.exit(failed);
