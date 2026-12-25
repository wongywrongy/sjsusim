/**
 * Plays the game in a real browser with real key presses and mouse movement, and takes a picture of every key moment.
 * It knows where to go, because it tests the game and not the riddle: walking, looking, the lock, the pasts, the
 * shelf, what is remembered, the ending.
 *
 *   npx tsx labs/game-overlay/tools/play.ts first|second|day [out-folder]
 *
 * `first` starts new and plays three plates. `second` finds those three already on the shelf and plays to the end.
 * `day` comes back when all six are done, and finds the plate of the day.
 * It plays on the integrated AMD chip, which keeps nobody waiting for the 4090. Three parts, so no lock is held for long.
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import type { Page } from 'playwright-core';
import { dailyPlate } from '../core/daily';
import { PLATES, type PlateSpec } from '../core/plates';
import { DEG, clamp, wrapPi } from '../core/pose';
import { loadWorld } from './soft';
import { walker } from './way';

const half = process.argv[2] === 'second' ? 'second' : process.argv[2] === 'day' ? 'day' : 'first';
const out = process.argv[3] ?? '.tmp/game-overlay';
const DAY = '2026-12-24';
const SPEED = 0.0022; // radians per mouse pixel, src/player/input.ts
mkdirSync(out, { recursive: true });
const way = walker(loadWorld());
// @ts-expect-error plain JavaScript without types
const gpu = await import('../../../tools/qa/lib/gpu.mjs');

interface Now {
  phase: string;
  t: number;
  plate: string | null;
  warm: number;
  x: number;
  z: number;
  yaw: number;
  pitch: number;
  locked: boolean;
  found: string[];
  days: string[];
  own: string[];
  caption: string;
  errors: string[];
}

const lock = await gpu.takeGpu(`overlay: keyboard play, ${half} half`, 'igpu');
const problems: string[] = [];
const { browser } = await gpu.launchChrome({ adapter: 'amd' });
try {
  const page: Page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
  gpu.watchErrors(page, (e: string) => problems.push(e));
  // The shared dev server reloads the page whenever anybody saves a file. Not in the middle of a game.
  await page.routeWebSocket(/.*/, () => {});
  if (half !== 'first') {
    const found = PLATES.map((p) => p.id).slice(0, half === 'second' ? 3 : 6);
    await page.addInitScript((f) => localStorage.setItem('sjsu-overlay-1', JSON.stringify({ found: f, days: [], own: [] })), found);
  }
  await page.goto(`${gpu.DEV_SERVER}/labs/game-overlay/?ui=1&day=${DAY}${half === 'first' ? '&reset=1' : ''}`);
  await page.waitForFunction(() => window.__ready === true, undefined, { timeout: 60_000 });
  let shot = 0;
  const picture = async (name: string) => {
    await page.screenshot({ path: `${out}/play_${half}_${String(++shot).padStart(2, '0')}_${name}.png` });
  };
  await picture('before_the_first_click');
  await page.mouse.move(640, 500);
  await page.mouse.click(640, 500);
  const look = (): Promise<Now> =>
    page.evaluate(() => {
      const o = window.__overlay.game;
      const c = window.__game.controller;
      const s = c.state;
      return { phase: o.phase, t: o.t, plate: o.spec?.id ?? null, warm: o.warm, x: s.x, z: s.z, yaw: c.input.yaw, pitch: c.input.pitch, locked: c.input.locked, found: [...o.progress.found], days: [...o.progress.days], own: [...o.progress.own], caption: document.querySelector('#ov-story')?.textContent ?? '', errors: o.errors };
    });

  const down = new Set<string>();
  const keys = async (want: string[]) => {
    for (const k of [...down]) if (!want.includes(k)) (await page.keyboard.up(k), down.delete(k));
    for (const k of want) if (!down.has(k)) (await page.keyboard.down(k), down.add(k));
  };
  let mx = 640;
  let my = 360;
  let dragging = false;
  const turn = async (n: Now, yaw: number, pitch: number) => {
    const dy = clamp(wrapPi(yaw - n.yaw) * 0.5, -0.35, 0.35);
    const dp = clamp((pitch - n.pitch) * 0.5, -0.2, 0.2);
    if (Math.abs(dy) < 0.0012 && Math.abs(dp) < 0.0012) return;
    const sign = n.locked ? 1 : -1;
    if (!n.locked && (!dragging || mx < 60 || mx > 1220 || my < 60 || my > 660)) {
      if (dragging) await page.mouse.up();
      await page.mouse.move((mx = 640), (my = 360));
      await page.mouse.down();
      dragging = true;
    }
    mx += (sign * dy) / SPEED;
    my -= (sign * dp) / SPEED;
    await page.mouse.move(mx, my);
  };

  const t0 = Date.now();
  const log: string[] = [];
  const say = (line: string) => (log.push(`${((Date.now() - t0) / 1000).toFixed(1).padStart(6)} s  ${line}`), console.log(log[log.length - 1]));
  let last = '';
  let path: [number, number][] = [];
  let pathFor = '';
  let handed = 0;
  const taken = new Set<string>();
  const once = async (name: string) => {
    if (taken.has(name)) return;
    taken.add(name);
    await picture(name);
  };
  let stage = 0; // of the ending
  while (Date.now() - t0 < 200_000) {
    const n = await look();
    const id = `${n.phase}:${n.plate}`;
    if (id !== last) {
      if (n.phase === 'seek' && !last.startsWith('seek')) handed = Date.now();
      say(`${n.phase.padEnd(7)} ${n.plate ?? ''}${n.phase === 'settle' ? `  found ${((Date.now() - handed) / 1000).toFixed(1)} s after it was in the hand` : ''}  (${n.x.toFixed(1)}, ${n.z.toFixed(1)}) shelf ${n.found.length}`);
      last = id;
    }
    if (n.errors.length) throw new Error(n.errors.join('; '));
    const spec: PlateSpec | null = n.plate ? (PLATES.find((p) => p.id === n.plate) ?? dailyPlate(DAY)) : null;
    if (n.phase === 'arrive') {
      await keys([]);
      if (n.t > 1.2) await once(`${n.plate}_arrives`);
    } else if (n.phase === 'seek' && spec) {
      if (pathFor !== spec.id) {
        path = way([n.x, n.z], [spec.pose.x, spec.pose.z]).slice(0, -1);
        path.push([spec.pose.x, spec.pose.z]);
        pathFor = spec.id;
      }
      while (path.length > 1 && Math.hypot(path[0]![0] - n.x, path[0]![1] - n.z) < 1.6) path.shift();
      const [gx, gz] = path[0]!;
      const dist = Math.hypot(gx - n.x, gz - n.z);
      const end = Math.hypot(spec.pose.x - n.x, spec.pose.z - n.z);
      const go = Math.atan2(gx - n.x, -(gz - n.z));
      if (end < 9 && path.length === 1) {
        // Side steps while looking through the glass.
        await turn(n, spec.pose.yaw, spec.pose.pitch);
        const rel = wrapPi(go - n.yaw);
        const want: string[] = [];
        if (dist > 0.35) {
          if (Math.cos(rel) > 0.38) want.push('KeyW');
          if (Math.cos(rel) < -0.38) want.push('KeyS');
          if (Math.sin(rel) > 0.38) want.push('KeyD');
          if (Math.sin(rel) < -0.38) want.push('KeyA');
        }
        await keys(want);
        if (end < 4) await once(`${n.plate}_almost`);
      } else {
        await turn(n, go, 0.03);
        await keys(Math.abs(wrapPi(go - n.yaw)) < 0.5 ? (dist > 6 || path.length > 1 ? ['KeyW', 'ShiftLeft'] : ['KeyW']) : []);
      }
    } else if (n.phase === 'settle') {
      await keys([]);
    } else if (n.phase === 'hold') {
      await once(`${n.plate}_fits`);
    } else if (n.phase === 'past') {
      // Read the first story to its end. Later ones: look, then skip as an impatient player would.
      if (n.t > 1 && n.t < 2) await once(`${n.plate}_opens`);
      if (n.t > 4) await once(`${n.plate}_past`);
      if (n.plate === 'podium') {
        // Step onto the empty place, stay, and walk away.
        if (n.t > 5 && n.t < 8) await page.keyboard.press('Space');
        if (n.t > 14) {
          const to: [number, number] = taken.has('podium_on_the_step') ? [40, -60] : [62.14, -29.57];
          const go = Math.atan2(to[0] - n.x, -(to[1] - n.z));
          const d = Math.hypot(to[0] - n.x, to[1] - n.z);
          if (d > 0.5) {
            await turn(n, go, 0.08);
            await keys(Math.abs(wrapPi(go - n.yaw)) < 0.6 ? ['KeyW'] : []);
          } else {
            await keys([]);
            await turn(n, 190 * DEG, 0.15);
            if (Math.abs(wrapPi(190 * DEG - n.yaw)) < 0.05) await once('podium_on_the_step');
          }
        }
      } else if (n.plate !== 'tower' && n.t > 5) await page.keyboard.press('Space');
    } else if (n.phase === 'close') {
      await keys([]);
      if (n.t > 0.4) await once(`${n.plate}_closes`);
      if (n.t > 2.3) await once(`${n.plate}_on_the_shelf`);
    } else if (n.phase === 'clear') {
      await keys([]);
      await turn(n, 200 * DEG, 0.08);
      if (n.t > 1) await once('empty_glass');
    } else if (n.phase === 'etch') {
      await once('it_draws_your_view');
    } else if (n.phase === 'keep') {
      if (n.t > 1.5) await once('you_stood_here');
      if (n.t > 6) await once('the_link');
      if (n.t > 7) await keys(['KeyW']);
    } else if (n.phase === 'shelve') {
      await keys([]);
      stage = 1;
    }
    if (half === 'first' && n.found.length === 3 && n.phase === 'arrive' && n.t > 1.4) break;
    if (half === 'second' && stage && n.phase === 'arrive' && n.t > 1.4) break;
    if (half === 'day' && n.days.length && n.phase === 'clear') {
      await once('after_todays_plate');
      break;
    }
    await page.waitForTimeout(12);
  }
  await keys([]);
  const end = await look();
  say(`end: ${end.phase} ${end.plate ?? ''} found ${end.found.join(', ')} days ${end.days.join(', ')} own ${end.own.length} url ${page.url().replace(gpu.DEV_SERVER, '')}`);
  const stats = await page.evaluate(() => window.__stats);
  writeFileSync(`${out}/play_${half}.txt`, `${log.join('\n')}\n${JSON.stringify(stats)}\nproblems: ${problems.length ? problems.join('\n') : 'none'}\n`);
  console.log('problems:', problems.length ? problems : 'none');
} finally {
  await browser.close();
  await lock.release();
  console.log(`GPU held ${(lock.heldMs() / 1000).toFixed(0)} s`);
}
