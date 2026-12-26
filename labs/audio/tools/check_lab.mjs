#!/usr/bin/env node
// Click through the sound lab in a real browser: does every sound play, does each walk make sound, are there errors?
//
//   node tools/with-server.mjs -- node labs/audio/tools/check_lab.mjs
//
// with-server.mjs brings up the dev server (http://127.0.0.1:45170) and takes it down again; commands that overlap share
// it. LAB_URL names another page. One headless Chrome, GPU off, speakers muted.
import { chromium } from 'playwright-core';

const url = process.env.LAB_URL ?? 'http://127.0.0.1:45170/labs/audio/';
const problems = [];
const check = (ok, what) => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) problems.push(what);
};
let browser;
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-gpu', '--mute-audio'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } });
  const contexts = [];
  await page.addInitScript(() => {
    // A meter on every context's way out, so "it plays" is measured and not believed.
    const connect = AudioNode.prototype.connect;
    const meters = new Map();
    AudioNode.prototype.connect = function (to, ...rest) {
      if (to instanceof AudioDestinationNode && !(this.context instanceof OfflineAudioContext)) {
        const a = this.context.createAnalyser();
        a.fftSize = 2048;
        connect.call(this, a);
        meters.set(a, true);
      }
      return connect.call(this, to, ...rest);
    };
    window.__out = () => {
      let peak = 0;
      const x = new Float32Array(2048);
      for (const a of meters.keys()) {
        a.getFloatTimeDomainData(x);
        for (const v of x) peak = Math.max(peak, Math.abs(v));
      }
      return peak;
    };
    const Real = window.AudioContext;
    window.__contexts = [];
    window.AudioContext = class extends Real {
      constructor(...a) {
        super(...a);
        window.__contexts.push(this);
      }
    };
  });
  page.on('console', (m) => (m.type() === 'error' || m.type() === 'warning') && contexts.push(`${m.type()}: ${m.text()}`));
  page.on('pageerror', (e) => contexts.push(`page error: ${e.message}`));
  // Many agents share the dev server: without its hot-reload client, an edit elsewhere cannot reload this page. Styles
  // come through that client, so they are put in by hand.
  await page.route('**/@vite/client', (route) =>
    route.fulfill({ contentType: 'text/javascript', body: 'const hot={accept(){},dispose(){},prune(){},decline(){},invalidate(){},on(){},off(){},send(){},data:{}};export const createHotContext=()=>hot;export const updateStyle=(id,css)=>{const s=document.createElement("style");s.textContent=css;document.head.append(s)};export const removeStyle=()=>{};export const injectQuery=(u)=>u;export class ErrorOverlay{}' }),
  );
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 60_000 });
  check((await page.evaluate(() => window.__contexts.length)) === 0, 'no audio context before the first click');

  /** Loudest output within `ms`. */
  const loudest = (ms) => page.evaluate(async (time) => {
    let peak = 0;
    const end = performance.now() + time;
    while (performance.now() < end) {
      peak = Math.max(peak, window.__out());
      await new Promise((r) => setTimeout(r, 20));
    }
    return peak;
  }, ms);
  const db = (p) => `${(20 * Math.log10(p || 1e-9)).toFixed(0)} dB peak`;

  for (const b of await page.locator('.walk button').all()) {
    await b.click();
    const p = await loudest(3500);
    check(p > 0.003 && p < 1, `walk "${await b.locator('xpath=../h3').textContent()}": ${db(p)}`);
    await b.click();
    await page.waitForTimeout(500);
  }
  check((await loudest(300)) < 1e-4, 'silent after Stop');

  const quiet = [];
  const cards = await page.locator('.file').all();
  for (const card of cards) {
    const name = await card.locator('h3').textContent();
    const b = card.locator('.top button');
    await b.click();
    const p = await loudest(700);
    if (!(p > 0.002 && p < 1)) quiet.push(`${name} ${db(p)}`);
    if ((await b.textContent()) === 'Stop') await b.click();
  }
  check(quiet.length === 0, `${cards.length} recordings and textures play${quiet.length ? `; not: ${quiet.join(', ')}` : ''}`);
  await page.waitForTimeout(400);
  const mute = [];
  const cues = await page.locator('.cues button').all();
  for (const c of cues) {
    await c.click();
    if (!((await loudest(120)) > 0.005)) mute.push(await c.textContent());
  }
  check(mute.length === 0, `${cues.length} cues play${mute.length ? `; not: ${mute.join(', ')}` : ''}`);

  // Click the map: walk there. First let the last cues ring out.
  await page.waitForTimeout(3000);
  await page.locator('#map').scrollIntoViewIfNeeded();
  await page.locator('#map').click({ position: { x: 300, y: 330 } });
  const p = await loudest(2500);
  check(p > 0.003, `free walk from the map: ${db(p)}, "${(await page.locator('#where').textContent()).slice(0, 90)}"`);
  check((await page.evaluate(() => window.__contexts.length)) === 1, 'one audio context for everything');
  const links = await page.locator('.file li a').evaluateAll((all) => all.filter((a) => !a.href.startsWith('https://')).length);
  check(links === 0, `${await page.locator('.file li a').count()} credit links`);
  check(contexts.length === 0, `console clean${contexts.length ? `: ${contexts.slice(0, 5).join(' | ')}` : ''}`);
} catch (e) {
  check(false, e.message);
  if (/ERR_CONNECTION_REFUSED/.test(e.message)) console.error('No dev server. Start this with: node tools/with-server.mjs -- node labs/audio/tools/check_lab.mjs');
} finally {
  await browser?.close();
}
process.exit(problems.length ? 1 : 0);
