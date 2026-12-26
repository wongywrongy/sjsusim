#!/usr/bin/env node
// Sound in the real game: nothing before the first click, sound after it, silence when hidden or muted, steps and bike.
//
//   node tools/lock-run.mjs gpu -- node labs/audio/tools/check_game.mjs [out.png]
//   node tools/with-server.mjs -- node labs/audio/tools/check_game.mjs --cpu
//                        no lock and no GPU: a tiny picture drawn in software, without the drawn ground. Slow frames,
//                        so its update() times mean nothing.
//
// The GPU lock brings the dev server (http://127.0.0.1:45170) with it; LAB_URL names another page. One headless Chrome,
// speakers muted. The game needs WebGL, so
// this one waits for the GPU lock like every other page with a picture.
import { chromium } from 'playwright-core';
import { needGpu } from '../../../tools/quiet.mjs';

const cpu = process.argv.includes('--cpu');
const picture = process.argv.slice(2).find((a) => a.endsWith('.png'));
const url = process.env.LAB_URL ?? `http://127.0.0.1:45170/labs/audio/game.html?ui=1${cpu ? '&with=ride&quality=low' : ''}`;
const problems = [];
const check = (ok, what) => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) problems.push(what);
};
if (!cpu) needGpu('a browser');
let browser;
const said = [];
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true, args: [...(cpu ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] : ['--use-angle=d3d11', '--force_high_performance_gpu', '--ignore-gpu-blocklist', '--enable-gpu']), '--mute-audio'] });
  const page = await browser.newPage({ viewport: cpu ? { width: 320, height: 180 } : { width: 1280, height: 720 } });
  const asked = [];
  page.on('console', (m) => (m.type() === 'error' || m.type() === 'warning') && said.push(`${m.type()}: ${m.text()}`));
  page.on('pageerror', (e) => said.push(`page error: ${e.message}`));
  page.on('request', (r) => asked.push(new URL(r.url()).pathname));
  const workers = [];
  page.on('worker', (w) => workers.push(new URL(w.url()).pathname));
  await page.route('**/@vite/client', (route) =>
    route.fulfill({ contentType: 'text/javascript', body: 'const hot={accept(){},dispose(){},prune(){},decline(){},invalidate(){},on(){},off(){},send(){},data:{}};export const createHotContext=()=>hot;export const updateStyle=(id,css)=>{const s=document.createElement("style");s.textContent=css;document.head.append(s)};export const removeStyle=()=>{};export const injectQuery=(u)=>u;export class ErrorOverlay{}' }),
  );
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__ready === true && window.__sound, null, { timeout: 90_000 });
  await page.waitForTimeout(2500);
  const mine = () => asked.filter((p) => /^\/audio\/|\/src\/audio\/(engine|bank|places)\.ts/.test(p));
  check(mine().length === 0, `before the first click: ${mine().length} sound files or engine modules asked for`);
  check(await page.evaluate(() => window.__sound.output.ctx === null), 'before the first click: no audio context');

  const clicked = Date.now();
  await page.mouse.click(cpu ? 160 : 640, cpu ? 90 : 400);
  await page.waitForFunction(() => window.__sound.ears.engine, null, { timeout: 20_000 });
  console.log(`     engine up ${Date.now() - clicked} ms after the click`);
  await page.evaluate(() => {
    const { output, ears } = window.__sound;
    const meter = output.ctx.createAnalyser();
    meter.fftSize = 2048;
    output.mixer.sum.connect(meter);
    const x = new Float32Array(2048);
    window.__loudest = async (ms) => {
      let peak = 0;
      const end = performance.now() + ms;
      while (performance.now() < end) {
        meter.getFloatTimeDomainData(x);
        for (const v of x) peak = Math.max(peak, Math.abs(v));
        await new Promise((r) => setTimeout(r, 20));
      }
      return 20 * Math.log10(peak || 1e-9);
    };
    const { engine } = ears;
    const update = engine.update.bind(engine);
    window.__times = [];
    engine.update = (...a) => {
      const t = performance.now();
      update(...a);
      window.__times.push(performance.now() - t);
    };
  });
  const loudest = (ms) => page.evaluate((t) => window.__loudest(t), ms);
  check(workers.some((p) => p.endsWith('/synth.worker.ts')), 'the synthesized sounds are made in a worker');
  const still = await loudest(4000);
  check(still > -50 && still < -3, `standing on the Tower lawn: ${still.toFixed(0)} dB peak`);

  const pos = () => page.evaluate(() => ({ x: window.__game.ctx.player.position.x, z: window.__game.ctx.player.position.z, surface: window.__sound.ears.engine.surface }));
  const from = await pos();
  await page.keyboard.down('w');
  const walking = await loudest(4000);
  await page.keyboard.up('w');
  const to = await pos();
  const steps = asked.filter((p) => /^\/audio\/step_/.test(p));
  check(Math.hypot(to.x - from.x, to.z - from.z) > 3 && steps.length > 0 && walking > still - 3, `walking ${Math.hypot(to.x - from.x, to.z - from.z).toFixed(1)} m on ${to.surface}: ${walking.toFixed(0)} dB peak, ${steps.join(' ')}`);

  const state = () => page.evaluate(() => window.__sound.output.ctx.state);
  const hide = (on) => page.evaluate((h) => {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => h });
    document.dispatchEvent(new Event('visibilitychange'));
  }, on);
  await hide(true);
  await page.waitForTimeout(400);
  check((await state()) === 'suspended', 'hidden tab: context suspended');
  await hide(false);
  await page.waitForTimeout(600);
  check((await state()) === 'running', 'tab back: running');
  await page.evaluate(() => window.__sound.sound.mute(true));
  await page.waitForTimeout(700);
  check((await state()) === 'suspended', 'muted: context suspended');
  await page.evaluate(() => window.__sound.sound.mute(false));
  await page.waitForTimeout(600);
  check((await state()) === 'running' && (await loudest(2500)) > -50, 'unmuted: running and heard');
  await page.evaluate(() => window.__sound.settings.set('volumes', { master: 0 }));
  await page.waitForTimeout(500);
  check((await loudest(600)) < -80, 'the menu\'s master slider at 0: silent');
  await page.evaluate(() => window.__sound.settings.set('volumes', {}));
  await page.waitForTimeout(300);
  check((await loudest(2500)) > -50, 'the sliders reset: heard again');

  await page.keyboard.press('r');
  await page.waitForTimeout(1200);
  const riding = await page.evaluate(() => window.__game.controller.state.mode);
  await page.keyboard.down('w');
  const bike = await loudest(5000);
  await page.keyboard.up('w');
  await loudest(1500);
  const files = [...new Set(asked.filter((p) => /^\/audio\/(tire|hub|chain|bike)/.test(p)))];
  check(riding === 'ride' && files.length >= 3, `on the bike (mode ${riding}): ${bike.toFixed(0)} dB peak, ${files.join(' ')}`);

  await page.evaluate(async () => window.__game.goto('pos=-234,-62&look=300,0&time=17'));
  const corner = await loudest(8000);
  check(corner > -30 && corner < -2, `teleported to 4th and San Fernando at 17:00: ${corner.toFixed(0)} dB peak`);
  const cost = await page.evaluate(() => {
    const t = window.__times.slice(5).sort((a, b) => a - b);
    return { n: t.length, mean: t.reduce((a, b) => a + b, 0) / t.length, p99: t[Math.floor(t.length * 0.99)], max: t.at(-1), memory: window.__sound.ears.bank.memory / 1e6, bytes: window.__sound.ears.bank.bytes / 1e6 };
  });
  console.log(`     update(): mean ${cost.mean.toFixed(3)} ms, p99 ${cost.p99.toFixed(2)}, max ${cost.max.toFixed(2)} over ${cost.n} frames; ${cost.bytes.toFixed(2)} MB fetched, ${cost.memory.toFixed(0)} MB decoded`);
  const first = await page.evaluate(() => {
    const t = performance.now();
    window.__sound.sound.play('win');
    return performance.now() - t;
  });
  check(first < 5, `first play of the longest cue: ${first.toFixed(1)} ms on the main thread`);
  if (picture) await page.screenshot({ path: picture });
  const sound = said.filter((s) => /audio|sound/i.test(s));
  check(sound.length === 0, `console: nothing about sound${sound.length ? `: ${sound.join(' | ')}` : ''}`);
  if (said.length) console.log(`     other tracks said: ${[...new Set(said)].slice(0, 6).join(' | ').slice(0, 700)}`);
} catch (e) {
  check(false, e.message);
  if (/ERR_CONNECTION_REFUSED/.test(e.message)) console.error('No dev server. Start this with: node tools/lock-run.mjs gpu -- node labs/audio/tools/check_game.mjs');
  for (const line of new Set(said)) console.log(`     the page said: ${line.slice(0, 500)}`);
} finally {
  await browser?.close();
}
process.exit(problems.length ? 1 : 0);
