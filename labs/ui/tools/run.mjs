#!/usr/bin/env node
// Plays the real game through its menus and checks what each step did to the game, not only to the screen.
//
//   node labs/ui/tools/run.mjs                    every part
//   node labs/ui/tools/run.mjs keyboard touch     some of them
//   URL_PATH=/ node labs/ui/tools/run.mjs         the page at /, once the shell uses these menus (default /labs/ui/)
//
// keyboard  no mouse at all: start, walk, pause, every setting, map, credits, reload
// touch     no keys at all: the same with thumbs, then a turn of the phone
// pad       a made-up gamepad: the button that starts must not jump
// slow      the terrain takes 9 s: honest words, a press before it is ready counts, the walk starts at once
// nolock    the browser refuses to hide the mouse, twice
// limits    a game hides the map, the player's place or the clock, and offers prompts
// Takes the GPU lock, which brings the dev server with it.
import { DEV_SERVER, launchChrome, takeGpu } from '../../../tools/qa/lib/gpu.mjs';

const PATH = process.env.URL_PATH || '/labs/ui/';
const PARTS = { keyboard, touch, pad, slow, nolock, limits };
const wanted = process.argv.slice(2);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
let checks = 0;
let part = '';

function check(what, ok, got = '') {
  checks++;
  if (!ok) failed++;
  if (!ok || process.env.VERBOSE) console.log(`${ok ? '  ok  ' : '  FAIL'} ${part}: ${what}${ok ? '' : `   got ${JSON.stringify(got).slice(0, 400)}`}`);
}
const near = (a, b, by = 1e-6) => Math.abs(a - b) <= by;

const gpu = await takeGpu('ui run');
const { browser } = await launchChrome();
const stop = setTimeout(() => { console.error('hard timeout'); process.exit(124); }, 170_000);
try {
  for (const name of wanted.length ? wanted : Object.keys(PARTS)) {
    part = name;
    const t0 = Date.now();
    const before = failed;
    try {
      await PARTS[name]();
    } catch (e) {
      check(`ran to the end`, false, String(e.message).split('\n').slice(0, 3).join(' | '));
    }
    for (const c of browser.contexts()) await c.close();
    console.log(`${name}: ${failed === before ? 'passed' : 'FAILED'} in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  }
} finally {
  clearTimeout(stop);
  await browser.close();
  await gpu.release();
}
console.log(`${checks - failed} of ${checks} checks passed`);
process.exit(failed ? 1 : 0);

// ---------- a page and what to ask it ----------

async function open({ size = [1440, 900], query = '', init, route, ...options } = {}) {
  const context = await browser.newContext({ viewport: { width: size[0], height: size[1] }, ...options });
  await context.routeWebSocket(/^wss?:\/\/[^/]+\/\?token=/, () => {}); // others save files; no reload in the middle
  if (init) await context.addInitScript(init);
  if (route) await route(context);
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(`page error: ${e.message}`));
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  await page.goto(`${DEV_SERVER}${PATH}?ui=1${query}`, { waitUntil: 'commit' });
  const cdp = await context.newCDPSession(page);
  const g = {
    page, context, errors, cdp,
    ready: () => page.waitForSelector('#open.ready', { timeout: 60_000 }),
    /** What the game itself says. */
    state: () => page.evaluate(() => {
      const { ctx, controller } = window.__game;
      const s = controller.state;
      return { x: s.x, y: s.y, z: s.z, vy: s.vy, yaw: controller.input.yaw, pitch: controller.input.pitch, grounded: s.grounded, enabled: controller.input.enabled, hours: ctx.time.hours, night: ctx.time.night, fov: ctx.camera.fov, quality: ctx.quality, look: controller.input.lookSpeed, invert: controller.input.invertY, buffer: ctx.renderer.domElement.width };
    }),
    saved: () => page.evaluate(() => JSON.parse(localStorage.getItem('sjsu-campus') ?? '{}').settings ?? {}),
    /** What is on the screen. */
    screen: () => page.evaluate(() => {
      const menu = document.getElementById('menu');
      const open = document.getElementById('open');
      const f = document.activeElement;
      const shown = f?.closest('.row') ?? f;
      const r = shown?.getBoundingClientRect();
      return {
        view: menu.open ? menu.dataset.view : !open.hidden ? 'open' : 'play',
        focus: f === document.body ? '' : f?.getAttribute('aria-label') ?? (f?.labels?.[0] ?? f)?.textContent?.trim().replace(/\s+/g, ' ') ?? '',
        visible: !!r && r.width > 0 && r.top >= -1 && r.left >= -1 && r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1,
        lit: !!shown && (getComputedStyle(shown).outlineStyle !== 'none' || shown.matches('.row, .tile')) && f.matches(':focus-visible, [data-device="pad"] :focus'),
        locked: !!document.pointerLockElement,
        device: document.documentElement.dataset.device,
        go: document.querySelector('#start span')?.textContent.trim(),
        tip: document.querySelector('.tip')?.textContent,
      };
    }),
    module: (file) => page.evaluate((f) => { window[`__${f}`] = import(performance.getEntriesByType('resource').find((e) => new URL(e.name).pathname === `/src/ui/${f}.ts`).name); }, file),
    frames: (n = 3) => page.evaluate((k) => new Promise((done) => { const f = () => (k-- > 0 ? requestAnimationFrame(f) : done()); f(); }), n),
    key: async (k, n = 1) => { for (let i = 0; i < n; i++) await page.keyboard.press(k); await g.frames(2); },
    /** Hold W until the player is this far away. The first steps of a cold start can be slow: shaders are being built. */
    walk: async (from, far) => {
      const t0 = Date.now();
      await page.keyboard.down('KeyW');
      await page.waitForFunction(([x, z, d]) => { const s = window.__game.controller.state; return Math.hypot(s.x - x, s.z - z) > d; }, [from.x, from.z, far], { timeout: 15_000 }).catch(() => {});
      await page.keyboard.up('KeyW');
      return Date.now() - t0;
    },
    hold: async (k, ms) => { await page.keyboard.down(k); await wait(ms); await page.keyboard.up(k); },
    /** Press Down until the row with this name has the focus. */
    to: async (name) => {
      for (let i = 0; i < 80; i++) {
        const s = await g.screen();
        if (s.focus.startsWith(name)) {
          check(`"${name}" can be seen when it has the focus`, s.visible && s.lit, s);
          return;
        }
        await page.keyboard.press('ArrowDown');
      }
      throw new Error(`no row "${name}" by keyboard`);
    },
    touch: (type, points) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y], id) => ({ x, y, id })) }),
    drag: async (from, to, { ms = 0, steps = 8 } = {}) => {
      await g.touch('touchStart', [from]);
      for (let i = 1; i <= steps; i++) await g.touch('touchMove', [[from[0] + ((to[0] - from[0]) * i) / steps, from[1] + ((to[1] - from[1]) * i) / steps]]);
      if (ms) await wait(ms);
      await g.touch('touchEnd', []);
      await g.frames(2);
    },
    box: async (selector) => {
      const el = page.locator(selector).first();
      await el.scrollIntoViewIfNeeded();
      const b = await el.boundingBox();
      if (!b) throw new Error(`${selector} is not on screen`);
      return b;
    },
    tap: async (selector, at = 0.5) => { const b = await g.box(selector); await page.touchscreen.tap(b.x + b.width * at, b.y + b.height / 2); await g.frames(2); },
    settled: async () => { for (let was = -1, at = 0; at !== was; await wait(120)) [was, at] = [at, await page.locator('.body').evaluate((e) => e.scrollTop)]; await wait(100); },
    picture: () => page.evaluate(() => { const c = document.querySelector('.stage canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 52) n = (n * 31 + d[i] + d[i + 1] * 3) | 0; return n; }),
    clean: () => check('no errors in the console', errors.length === 0, errors.slice(0, 3)),
  };
  return g;
}

/** The mouse as pixels of travel, without a mouse: how far does the view turn? */
function mouseTurn(g, dx, dy) {
  return g.page.evaluate(([x, y]) => {
    const { input } = window.__game.controller;
    const [yaw, pitch] = [input.yaw, input.pitch];
    document.dispatchEvent(new MouseEvent('mousemove', { movementX: x, movementY: y }));
    return [input.yaw - yaw, input.pitch - pitch];
  }, [dx, dy]);
}

function inSanJose() {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', hourCycle: 'h23', hour: 'numeric', minute: 'numeric' }).formatToParts(new Date()).map((x) => [x.type, Number(x.value)]));
  return p.hour + p.minute / 60;
}

// ---------- the parts ----------

async function keyboard() {
  const g = await open({ timezoneId: 'Asia/Tokyo' });
  const { page } = g;
  await g.ready();
  await page.evaluate(() => window.__game.ctx.assets.json('data/areas.json')); // a file that comes late
  check('offers one action, and stays with it', (await g.screen()).go === 'Start walking', await g.screen());
  await page.keyboard.press('Space');
  await g.frames(3);
  let s = await g.state();
  check('starts, and the key that started it does not jump', s.enabled && s.grounded && near(s.vy, 0, 0.01), s);
  check('the mouse is captured', (await g.screen()).locked);
  const from = s;
  const ms = await g.walk(from, 0.5);
  s = await g.state();
  check('W walks', Math.hypot(s.x - from.x, s.z - from.z) > 0.3, [from, s]);
  console.log(`  half a metre with W: ${ms} ms`);

  await g.key('Escape');
  await wait(400);
  let v = await g.screen();
  check('Esc opens the menu with Continue in focus', v.view === 'home' && v.focus === 'Continue' && !v.locked, v);
  const still = await g.state();
  await g.hold('KeyW', 250);
  s = await g.state();
  check('no walking behind the menu', !s.enabled && near(s.x, still.x, 0.02) && near(s.z, still.z, 0.02), s);

  await g.to('Settings');
  await g.key('Enter');
  check('settings open on the first row', (await g.screen()).focus === 'Time of day', await g.screen());
  await g.key('ArrowRight', 4);
  s = await g.state();
  check('time of day moves the clock of the game', near(s.hours, from.hours + 1, 0.01) && near((await g.saved()).hours, s.hours, 0.01), s.hours);
  await g.to('Follow the clock');
  await g.key('Space');
  s = await g.state();
  check('follows the San José clock from another time zone', near(s.hours, inSanJose(), 0.05), [s.hours, inSanJose()]);
  await g.key('ArrowLeft');
  check('and stops where it was', (await g.saved()).followClock === false && near((await g.state()).hours, s.hours, 0.05));
  await g.to('Medium');
  await g.key('ArrowRight');
  const q = await g.state();
  check('quality applies at once', q.quality === 'high' && q.buffer >= s.buffer && (await g.saved()).quality === 'high', q);
  check('and says what needs a reload', await page.locator('.hint', { hasText: 'follow when' }).isVisible());
  await g.to('Field of view');
  await g.key('ArrowRight', 10);
  check('field of view', (await g.state()).fov === 75, (await g.state()).fov);
  await g.to('Camera sway');
  await g.key('Space');
  check('camera sway is off for whoever asks', (await g.saved()).cameraSway === false);
  await g.to('Look speed');
  await g.key('ArrowRight', 20);
  await g.to('Invert');
  await g.key('Space');
  s = await g.state();
  check('look speed and invert reach the controls', near(s.look, 2) && s.invert === true, s);
  for (const [label, group] of [['All sound', 'master'], ['Birds', 'ambience'], ['Fountains', 'places'], ['Footsteps', 'steps'], ['Bike', 'ride'], ['Menus', 'ui']]) {
    await g.to(label);
    await g.key('ArrowLeft', 4);
    check(`volume of ${group}`, near((await g.saved()).volumes[group], 0.8), await g.saved());
  }
  await g.key('Escape');
  v = await g.screen();
  check('Esc goes back one step, to where it came from', v.view === 'home' && v.focus === 'Settings', v);

  await g.key('KeyM');
  await page.waitForSelector('.spot');
  await g.frames(4);
  v = await g.screen();
  check('M opens the map', v.view === 'map' && v.focus.startsWith('You are here'), v);
  check('the map lists the buildings', (await page.locator('.spot').count()) > 40, await page.locator('.spot').count());
  let was = await g.picture();
  await g.hold('KeyD', 200);
  await g.frames(2);
  check('D moves the map', was !== (was = await g.picture()));
  await g.key('+');
  check('+ zooms', was !== (was = await g.picture()));
  await g.to('4');
  check('a row in focus is marked on the map', was !== (was = await g.picture()));
  await g.key('Enter');
  check('Enter goes there', was !== (was = await g.picture()));
  await g.key('Escape');
  await g.to('Credits');
  await g.key('Enter');
  await page.waitForSelector('.works');
  const text = await page.locator('.texts').innerText();
  check('the credits name OpenStreetMap, ODbL and the font', /OpenStreetMap/.test(text) && /ODbL/.test(text) && /Barlow/.test(text), text.match(/OpenStreetMap|ODbL|Barlow/g));
  await g.key('ArrowDown', 3);
  check('Down scrolls the credits', (await page.locator('.body').evaluate((e) => e.scrollTop)) > 100);
  await g.key('Escape');
  await g.key('ArrowDown', 1);
  await g.to('Continue');
  await g.key('Enter');
  await wait(1900); // the browser refuses the mouse for a moment after Esc
  v = await g.screen();
  check('Continue goes back to the walk, mouse and all', v.view === 'play' && v.locked && (await g.state()).enabled, v);
  const [yaw, pitch] = await mouseTurn(g, 100, 100);
  check('the mouse now turns twice as far, and up for down', near(yaw, 0.44, 0.001) && near(pitch, 0.44, 0.001), [yaw, pitch]);

  await page.reload({ waitUntil: 'commit' });
  await g.ready();
  s = await g.state();
  check('all of it is there after a reload', s.fov === 75 && s.quality === 'high' && near(s.look, 2) && s.invert, s);
  await page.keyboard.down('KeyW');
  await wait(400);
  await page.keyboard.up('KeyW');
  check('the first step also starts the walk', (await g.screen()).view === 'play' && (await g.state()).enabled);
  await g.key('Escape');
  await wait(400);
  await g.to('Settings');
  await g.key('Enter');
  await g.to('Reset');
  await g.key('Enter');
  s = await g.state();
  check('reset', s.fov === 65 && near(s.look, 1) && !s.invert && s.quality === 'medium' && Object.keys(await g.saved()).length === 0, [s, await g.saved()]);
  g.clean();
}

async function touch() {
  const g = await open({ size: [390, 844], hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  const { page } = g;
  await g.ready();
  const words = await page.locator('#start-help').innerText();
  check('help is about thumbs only', /thumb/.test(words) && !/Shift|Esc|WASD/.test(words), words);
  check('a phone starts on low', (await g.state()).quality === 'low');
  await g.tap('#start');
  let v = await g.screen();
  let s = await g.state();
  check('one tap and you can walk', v.view === 'play' && s.enabled, v);
  check('first time: where the thumbs go', (await page.locator('.ghosts .plate').count()) === 2);
  await g.touch('touchStart', [[90, 640]]);
  for (let y = 640; y >= 560; y -= 10) await g.touch('touchMove', [[90, y]]);
  await wait(600);
  check('the stick shows, and that this is running', await page.locator('#stick[data-run]').isVisible());
  await g.touch('touchEnd', []);
  await g.frames(2);
  const now = await g.state();
  check('the left thumb walks', Math.hypot(now.x - s.x, now.z - s.z) > 0.4, [s, now]);
  await g.drag([300, 600], [220, 600]);
  s = await g.state();
  check('the right thumb turns the view', Math.abs(s.yaw - now.yaw) > 0.2, [now.yaw, s.yaw]);
  await wait(400);
  check('the thumb signs leave once they were followed', (await page.locator('.ghosts .plate').count()) === 0);

  await g.tap('.pause');
  check('the pause button', (await g.screen()).view === 'home' && !(await g.state()).enabled);
  await g.tap('[data-to=settings]');
  const slide = async (label, at, what, test) => {
    await g.tap(`input[aria-label^="${label}"]`, at);
    check(what, await test(), [await g.state(), await g.saved()]);
  };
  await slide('Time of day', 0.9, 'time of day', async () => (await g.state()).hours > 20 && (await g.state()).night > 0.5);
  await wait(300);
  check('the signs dim at night', await page.evaluate(() => document.documentElement.hasAttribute('data-night')));
  await slide('Follow the clock', 0.5, 'follows the clock', async () => near((await g.state()).hours, inSanJose(), 0.05));
  await g.tap('.line label:last-child');
  check('quality', (await g.state()).quality === 'high');
  await slide('Field of view', 0.98, 'field of view', async () => (await g.state()).fov >= 88);
  await slide('Camera sway', 0.5, 'camera sway', async () => (await g.saved()).cameraSway === false);
  await slide('Look speed', 0.02, 'look speed', async () => (await g.state()).look < 0.4);
  await slide('Invert', 0.5, 'invert', async () => (await g.state()).invert === true);
  for (const [label, group] of [['All sound', 'master'], ['Birds', 'ambience'], ['Fountains', 'places'], ['Footsteps', 'steps'], ['Bike', 'ride'], ['Menus', 'ui']]) await slide(label, 0.3, `volume of ${group}`, async () => near((await g.saved()).volumes[group], 0.3, 0.06));
  // A thumb that scrolls the list must not drag a slider with it.
  const kept = JSON.stringify((await g.saved()).volumes);
  const b = await g.box('input[aria-label^="All sound"]');
  await g.drag([b.x + 200, b.y + 10], [b.x + 205, b.y - 180]);
  check('scrolling over a slider leaves it alone', JSON.stringify((await g.saved()).volumes) === kept, await g.saved());
  await g.settled(); // the list glides on; a tap meanwhile only stops it
  await g.tap('.slab header .tile');

  await g.tap('[data-to=map]');
  await page.waitForSelector('.spot');
  await g.frames(4);
  let was = await g.picture();
  await g.drag([200, 300], [120, 220]);
  check('one finger moves the map', was !== (was = await g.picture()));
  await g.touch('touchStart', [[150, 250], [230, 250]]);
  for (let i = 0; i < 8; i++) await g.touch('touchMove', [[150 - i * 8, 250], [230 + i * 8, 250]]);
  await g.touch('touchEnd', []);
  await g.frames(2);
  check('two fingers zoom', was !== (was = await g.picture()));
  await g.tap('.tools .tile:last-child');
  check('so does the button', was !== (was = await g.picture()));
  await page.touchscreen.tap(196, 260);
  await g.frames(3);
  await g.tap('.spot:nth-child(6)');
  check('a row goes there', was !== (was = await g.picture()) && (await page.locator('.spot[data-on]').count()) === 1);
  await g.tap('.slab header .tile');
  await g.tap('[data-to=credits]');
  await page.waitForSelector('.works');
  const c = await g.box('.body');
  await g.drag([200, c.y + 400], [200, c.y + 100]);
  await g.settled();
  check('a thumb scrolls the credits', (await page.locator('.body').evaluate((e) => e.scrollTop)) > 100);
  check('nothing is wider than the phone', await page.evaluate(() => [...document.querySelectorAll('.body *')].every((e) => e.getBoundingClientRect().right <= innerWidth + 1)));
  await g.tap('.slab header .tile');
  await g.tap('[data-first]');
  v = await g.screen();
  check('back in the walk', v.view === 'play' && (await g.state()).enabled, v);
  await page.setViewportSize({ width: 844, height: 390 });
  await wait(300);
  await g.tap('.pause');
  check('turned on its side it still pauses', (await g.screen()).view === 'home');
  const small = await page.evaluate(() => [...document.querySelectorAll('#menu button')].map((e) => [e.textContent.trim() || e.ariaLabel, e.getBoundingClientRect()]).filter(([, r]) => r.width < 44 || r.height < 44).map(([t]) => t));
  check('every button is at least 44 px', small.length === 0, small);
  g.clean();
}

async function pad() {
  const g = await open({
    init: () => {
      const buttons = Array.from({ length: 17 }, () => ({ pressed: false, value: 0 }));
      window.__pad = { id: 'Test pad', connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons, on: false };
      navigator.getGamepads = () => (window.__pad.on ? [window.__pad] : []);
    },
  });
  const { page } = g;
  const set = (i, down) => page.evaluate(([n, d]) => { window.__pad.on = true; window.__pad.buttons[n] = { pressed: d, value: d ? 1 : 0 }; }, [i, down]);
  const press = async (i, ms = 80) => { await set(i, true); await wait(ms); await set(i, false); await g.frames(3); };
  const [A, B, X, VIEW, MENU, DOWN, RIGHT] = [0, 1, 2, 8, 9, 13, 15];
  await g.ready();
  await set(A, true);
  await wait(300);
  let s = await g.state();
  check('A starts, and does not jump while it is down', (await g.screen()).view === 'play' && s.grounded && near(s.vy, 0, 0.01), s);
  await set(A, false);
  await wait(200);
  s = await g.state();
  check('nor when it comes up; then the pad walks', s.enabled && s.grounded, s);
  await page.evaluate(() => { window.__pad.axes = [0, -1, 0, 0]; });
  await wait(500);
  await page.evaluate(() => { window.__pad.axes = [0, 0, 0, 0]; });
  const now = await g.state();
  check('the left stick walks', Math.hypot(now.x - s.x, now.z - s.z) > 0.3);
  await press(MENU);
  let v = await g.screen();
  check('the menu button pauses, help shows the pad', v.view === 'home' && v.device === 'pad' && !/Shift/.test(await page.locator('#menu .help').innerText()), v);
  await press(DOWN);
  await press(DOWN);
  v = await g.screen();
  check('the pad moves the light', v.focus === 'Settings', v);
  await press(A);
  await press(RIGHT, 900); // held: it repeats
  check('a held direction keeps a slider going', (await g.state()).hours - s.hours > 0.9, (await g.state()).hours - s.hours);
  await press(B);
  check('B goes back', (await g.screen()).view === 'home');
  await press(B);
  s = await g.state();
  check('and out, without a run or a jump', (await g.screen()).view === 'play' && s.grounded && s.enabled, s);
  await press(VIEW);
  await page.waitForSelector('.spot');
  await g.frames(4);
  const was = await g.picture();
  await page.evaluate(() => { window.__pad.axes = [0, 0, 1, 0]; });
  await wait(200);
  await page.evaluate(() => { window.__pad.axes = [0, 0, 0, 0]; });
  await g.frames(2);
  check('the right stick moves the map', was !== (await g.picture()));
  await press(VIEW);
  await g.module('hud');
  await page.evaluate(async () => { (await window.__hud).hud.prompt({ id: 'sit:1', label: 'Sit down' }, () => { window.__sat = true; }); });
  await press(X);
  check('X does what the prompt offers', await page.evaluate(() => window.__sat === true && document.querySelector('.asks').textContent.includes('X')));
  g.clean();
}

async function slow() {
  const g = await open({ route: (c) => c.route('**/data/terrain.bin', async (r) => { await wait(9000); await r.continue(); }) });
  const { page } = g;
  await page.waitForFunction(() => /Loading the plan/.test(document.getElementById('start-action')?.textContent ?? ''));
  const p = await page.evaluate(() => Number(getComputedStyle(document.getElementById('open')).getPropertyValue('--n')));
  check('the bar shows a part, not the whole', p > 0 && p < 0.8, p);
  check('the sign is readable while it waits', await page.evaluate(async () => { await document.fonts.ready; return document.fonts.check('600 20px Barlow'); }));
  await page.waitForFunction(() => /Waiting for the network/.test(document.getElementById('start-action').textContent), null, { timeout: 12_000 });
  await page.keyboard.press('Enter');
  check('a press before it is ready is heard', (await g.screen()).go.startsWith('Starting when ready'), await g.screen());
  await page.evaluate(() => { window.__t = {}; new MutationObserver(() => { const o = document.getElementById('open'); if (o.classList.contains('ready')) window.__t.ready ??= performance.now(); if (o.hidden) window.__t.play ??= performance.now(); }).observe(document.getElementById('open'), { attributes: true }); });
  await page.waitForFunction(() => window.__t.play, null, { timeout: 30_000 });
  const t = await page.evaluate(() => window.__t.play - window.__t.ready);
  check('and the walk starts by itself when the world is there', (await g.state()).enabled && t < 500, t);
  console.log(`  ready to walking: ${Math.round(t)} ms`);
  g.clean();
}

async function nolock() {
  const g = await open({ init: () => { Element.prototype.requestPointerLock = () => Promise.reject(new DOMException('refused', 'NotAllowedError')); } });
  await g.ready();
  await g.key('Enter');
  await wait(700);
  let v = await g.screen();
  check('it walks all the same and says how to look', v.view === 'play' && /Click the view/.test(v.tip), v);
  const a = await g.state();
  await g.hold('KeyW', 400);
  const b = await g.state();
  check('W walks', Math.hypot(b.x - a.x, b.z - a.z) > 0.2);
  await g.key('Escape');
  check('Esc pauses without a captured mouse', (await g.screen()).view === 'home', await g.screen());
  await g.key('Enter');
  await wait(600);
  v = await g.screen();
  check('Continue works too', v.view === 'play' && (await g.state()).enabled, v);
  g.clean();
}

async function limits() {
  const g = await open({ reducedMotion: 'reduce' });
  const { page } = g;
  await g.ready();
  await g.module('hud');
  const hud = (code) => page.evaluate(async (c) => new Function('hud', c)((await window.__hud).hud), code);
  await hud('hud.limit({ map: false, time: false })');
  await g.key('Enter');
  await g.module('settings');
  check('camera sway starts off where the system asks for less motion', (await page.evaluate(async () => (await window.__settings).settings.get('cameraSway'))) === false);
  await g.key('KeyM');
  check('no map: M does nothing', (await g.screen()).view === 'play');
  await hud("window.__n = 0; window.__off = hud.prompt({ id: 'door:1', label: 'Open the door' }, () => window.__n++); hud.prompt({ id: 'talk:1', label: 'Talk to Ana', input: 'other' }, () => (window.__n += 10)); hud.message('Hello', { seconds: 1 })");
  await g.key('KeyE');
  await g.key('KeyR');
  check('E and R do what is offered', (await page.evaluate(() => window.__n)) === 11, await page.evaluate(() => window.__n));
  check('the prompt says so', /E\s*Open the door\s*R\s*Talk to Ana/.test(await page.locator('.asks').innerText()), await page.locator('.asks').innerText());
  await page.evaluate(() => window.__off());
  await g.key('KeyE');
  check('gone when it is taken away', (await page.evaluate(() => window.__n)) === 11);
  await wait(1100);
  check('a message leaves by itself', (await page.locator('.say').innerText()) === '');
  await g.key('Escape');
  await wait(400);
  check('nothing slides for who asked for less motion', (await page.evaluate(() => document.getAnimations().length)) === 0);
  check('no map in the menu', (await page.locator('[data-to=map]').count()) === 0);
  await g.to('Settings');
  await g.key('Enter');
  check('the clock belongs to the game', await page.locator('input[aria-label="Time of day"]').isDisabled());
  g.clean();
}
