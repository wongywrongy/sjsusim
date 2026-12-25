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
    crosswalk_close: 'pos=-250,-74&look=60,-28&time=15',
    night_corner: 'pos=-262,-83&look=128,-7&time=22',
  },
  furniture: {
    signals_4th: 'pos=-262,-83&look=128,2&time=15',
    signals_7th: 'pos=316,262&look=40,2&time=15',
    stop_5th: 'pos=-170.4,-137.8&look=141,2&time=13',
    names_close: 'pos=-236.5,-59.6&look=50,30&time=15',
    names_post: 'pos=-144.1,-131.2&look=322,13&time=13',
    curbs_painted: 'pos=-229.9,-51.7&look=145,-12&time=14',
    bike_posts: 'pos=60,-241&look=60,-6&time=15',
    signals_night: 'pos=-262,-83&look=128,2&time=21',
    above_7th: 'pos=330,30,272&look=0,-45&time=13',
  },
  cars: {
    near_4th: 'pos=-211.5,-0.1&look=287,-14&time=15.5',
    front_4th: 'pos=-216.5,2.9&look=11,-14&time=15.5',
    near_10th: 'pos=584.7,51.5&look=286,-14&time=15.5',
    row_san_fernando: 'pos=20,-262&look=68,-6&time=15.5',
    lot: 'pos=139,-170&look=150,-10&time=15.5',
    garage_roof: 'pos=215.4,14.4,226&look=160,-10&time=15.5',
    garage_deck: 'pos=226.4,5.8,-440&look=20,-6&time=15.5',
    above: 'pos=-200,45,60&look=20,-50&time=13',
    night: 'pos=-211.5,-0.1&look=300,-8&time=21',
  },
};
const [set = 'paint', query = ''] = process.argv.slice(2);
// one set, several (paint+furniture), or the view parameters of a single picture
const named = set.split('+').every((n) => SETS[n]);
const views = named ? Object.assign({}, ...set.split('+').map((n) => Object.fromEntries(Object.entries(SETS[n]).map(([k, v]) => [`${n}_${k}`, v])))) : { [set.replace(/\W+/g, '_')]: set };
mkdirSync('.tmp/streets', { recursive: true });
const { browser } = await launchChrome();
let failed = 0;
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  await page.routeWebSocket(/.*/, () => {}); // many agents save files at once: no live reload in the middle of a run
  page.on('console', (m) => { if ((m.type() === 'error' || m.type() === 'warning') && !/favicon/.test(m.location()?.url ?? '')) { console.log(`[${m.type()}]`, m.text().slice(0, 400), m.location()?.url ?? ''); if (m.type() === 'error') failed = 1; } });
  page.on('response', (r) => { if (r.status() >= 400) console.log(`[${r.status()}]`, r.url()); });
  page.on('pageerror', (e) => { failed = 1; console.log('[page]', e.message); });
  const first = Object.values(views)[0];
  await page.goto(`${DEV_SERVER}/${process.env.PAGE ?? 'labs/streets/'}?${first}${query ? `&${query}` : ''}`, { waitUntil: 'load', timeout: 120000 });
  await page.waitForFunction('window.__ready === true', null, { timeout: 240000 });
  console.log(await webglRenderer(page));
  for (const [name, v] of Object.entries(views)) {
    await page.evaluate((q) => window.__game.goto(q), v);
    await page.waitForTimeout(400);
    await page.screenshot({ path: `.tmp/streets/${process.env.TAG ? `${process.env.TAG}_` : ''}${name}.png` });
    // what the streets cost here: the same frame with and without them
    const s = await page.evaluate(async () => {
      const frames = (n) => new Promise((ok) => { const f = () => (n-- > 0 ? requestAnimationFrame(f) : ok()); f(); });
      const mine = window.__game.ctx.scene.children.filter((o) => o.name.startsWith('streets:'));
      const read = () => ({ calls: window.__stats.calls, triangles: window.__stats.triangles });
      await frames(3);
      const all = read();
      for (const g of mine) g.visible = false;
      await frames(3);
      const none = read();
      for (const g of mine) g.visible = true;
      await frames(2);
      return { all, streets: { calls: all.calls - none.calls, triangles: all.triangles - none.triangles }, parts: mine.map((g) => [g.name, g.userData]), slots: window.__stats.systems };
    });
    console.log(name, JSON.stringify({ all: s.all, streets: s.streets, parts: s.parts }));
    if (name === Object.keys(views)[0]) console.log(JSON.stringify(s.slots));
  }
} finally {
  await browser.close();
}
process.exit(failed);
