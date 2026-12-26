#!/usr/bin/env node
// Render scenarios from labs/audio/scenarios.ts to 32-bit float WAVs with the game's own sound engine.
//
//   node labs/audio/tools/render.mjs                      everything: walks, layers, places, cues
//   node labs/audio/tools/render.mjs walk-                only ids starting with "walk-" (several prefixes allowed)
//   node labs/audio/tools/render.mjs loop- --out .tmp/audio/renders-long     sustained layers alone, three minutes each
//   node labs/audio/tools/render.mjs layer-ride --seconds 20 --seed 5
//
// Put `node tools/with-server.mjs -- ` in front: it brings up the dev server (http://127.0.0.1:45170) and takes it down
// again, and commands that overlap share it. LAB_URL names another page. One headless Chrome with the GPU off: there is
// nothing to draw. Writes <id>.wav and <id>.json (peak before the safety stage, update() times, every scheduled sound).
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const root = resolve(fileURLToPath(import.meta.url), '../../../..');
const args = process.argv.slice(2);
const option = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i < 0 ? fallback : args.splice(i, 2)[1];
};
const out = resolve(root, option('out', '.tmp/audio/renders'));
const seconds = Number(option('seconds', 0)) || undefined;
const seed = Number(option('seed', 1));
const url = process.env.LAB_URL ?? 'http://127.0.0.1:45170/labs/audio/?bare';
mkdirSync(out, { recursive: true });

let browser;
let failed = 0;
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-gpu', '--mute-audio'] });
  const page = await browser.newPage({ acceptDownloads: true });
  page.on('console', (m) => (m.type() === 'error' || m.type() === 'warning') && console.log(`[page ${m.type()}] ${m.text()}`));
  page.on('pageerror', (e) => {
    failed++;
    console.error('[page error]', e.message);
  });
  // Many agents share the dev server: without its hot-reload client, an edit elsewhere cannot reload this page mid-render.
  await page.route('**/@vite/client', (route) =>
    route.fulfill({ contentType: 'text/javascript', body: 'const hot={accept(){},dispose(){},prune(){},decline(){},invalidate(){},on(){},off(){},send(){},data:{}};export const createHotContext=()=>hot;export const updateStyle=()=>{};export const removeStyle=()=>{};export const injectQuery=(u)=>u;export class ErrorOverlay{}' }),
  );
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__audio, null, { timeout: 60_000 });
  const { usual, long } = await page.evaluate(() => ({ usual: window.__audio.scenarios, long: window.__audio.long }));
  const ids = args.length ? [...usual, ...long].filter((id) => args.some((a) => id.startsWith(a))) : usual;
  if (!ids.length) throw new Error(`nothing matches ${args.join(' ')}. There are: ${[...usual, ...long].join(', ')}`);
  for (const id of ids) {
    const [download, stats] = await Promise.all([page.waitForEvent('download', { timeout: 240_000 }), page.evaluate(([i, s, n]) => window.__audio.render(i, s, n), [id, seed, seconds])]);
    await download.saveAs(join(out, `${id}.wav`));
    await download.delete();
    writeFileSync(join(out, `${id}.json`), JSON.stringify(stats));
    const db = 20 * Math.log10(stats.preLimiterPeak || 1e-9);
    console.log(`${id.padEnd(26)} ${stats.seconds.toFixed(0).padStart(4)} s  peak ${db.toFixed(1).padStart(6)} dB  ${String(stats.events.length).padStart(4)} sounds  update ${stats.update.mean.toFixed(3)} ms (p99 ${stats.update.p99.toFixed(2)}, max ${stats.update.max.toFixed(2)}, first ${stats.update.first.toFixed(1)})  took ${(stats.took / 1000).toFixed(1)} s`);
  }
} catch (e) {
  failed++;
  console.error(e.message);
  if (/ERR_CONNECTION_REFUSED/.test(e.message)) console.error('No dev server. Start this with: node tools/with-server.mjs -- node labs/audio/tools/render.mjs');
} finally {
  await browser?.close();
}
process.exit(failed ? 1 : 0);
