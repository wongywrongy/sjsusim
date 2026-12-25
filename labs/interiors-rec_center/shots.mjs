// Pictures of the lab page's named places, several from one page load, with the numbers of each.
//   node labs/interiors-rec_center/shots.mjs [--gpu amd|4090] [--size 1280x720] [--url "?light=stand-in"] atrium spine@22 reading8 ...
// place@hour. Pictures go to .tmp/interior_rec_center/<place>_<hour>.png. Waits for the lock of the chip it draws on.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, noReloads, openChrome, parseArgs, root, underLock } from '../../tools/assets/lib/chrome.mjs';

const o = parseArgs(argvOf());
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
  await page.goto(`http://127.0.0.1:5170/labs/interiors-rec_center/${o.url ?? ''}`, { waitUntil: 'load' });
  await page.waitForFunction('window.__ready === true', null, { timeout: 240_000 });
  console.log(`ready after ${((Date.now() - t) / 1000).toFixed(1)} s`);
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
