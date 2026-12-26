// Is the player's own body only ever left out where none of it shows? Plays through standing, looking down, running, jumping,
// reaching and riding, in both views, and draws every checked frame twice: with the test on the body, and with the body always drawn.
//   LABS=1 npx vite build --outDir .tmp/audit/dist --emptyOutDir
//   node tools/audit/body.mjs [--dist .tmp/audit/dist] [--out .tmp/audit/body]
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { argvOf, parseArgs, root, underLock } from '../assets/lib/chrome.mjs';
import { openLab } from './lib.mjs';

const o = parseArgs(argvOf());
const arg = (k, d) => o[k] ?? d;
const at = 'pos=73,185.5&time=15.5&quality=medium';
const CASES = {
  ahead: `${at}&look=57,4`,
  down30: `${at}&look=57,-30`,
  down45: `${at}&look=57,-45`,
  down60: `${at}&look=57,-60`,
  down89: `${at}&look=57,-89`,
  shadow: `${at}&look=65,-25`,
  walk: `${at}&look=57,-5&walk=0,1&for=0.6`,
  run: `${at}&look=57,-5&walk=0,1&run=1&for=1.2`,
  run_down: `${at}&look=57,-40&walk=0,1&run=1&for=1.2`,
  jump: `${at}&look=57,-20&walk=0,1&run=1&for=1.5&jump=1.2`,
  door: `${at}&look=57,0&reach=door`,
  lamp: `${at}&look=57,-15&reach=lamp`,
  bike: `${at}&look=57,-5&bike=1&walk=0,1&for=1.5`,
  bike_down: `${at}&look=57,-40&bike=1&walk=0,1&for=1.5`,
  third: `${at}&look=57,4&body=1`,
  third_run: `${at}&look=57,-5&body=1&walk=0,1&run=1&for=1`,
  third_front: `${at}&look=57,0&body=1&from=0.6,1.5,2.5`,
  third_bike: `${at}&look=57,-5&body=1&bike=1&walk=0,1&for=1.5`,
};
await underLock(fileURLToPath(import.meta.url), 'gpu');
{
  const out = resolve(root, arg('out', '.tmp/audit/body'));
  mkdirSync(out, { recursive: true });
  const { page, said, close } = await openLab(arg('dist', '.tmp/audit/dist'), 'people', `${CASES.ahead}&ui=0`);
  try {
    await page.waitForFunction(() => window.__game.ctx.scene.getObjectByName('people:body'), null, { timeout: 60_000, polling: 250 });
    for (const [name, view] of Object.entries(CASES).filter(([n]) => !arg('only') || arg('only').split(',').includes(n))) {
      await page.evaluate((v) => window.__view(v), view);
      const r = await page.evaluate(async (reach) => {
        const b = window.__people.player.state;
        const me = window.__game.ctx.player.position;
        const held = reach && setInterval(() => (b.hand = { use: reach, side: 'r', x: me.x + 0.62 * Math.sin(1) + 0.12, y: me.y + 1.25, z: me.z - 0.62 * Math.cos(1) + 0.18, amount: 1, left: 1 }), 5);
        if (reach) await new Promise((r) => setTimeout(r, 500));
        const { scene } = window.__game.ctx, A = window.__audit;
        const body = scene.getObjectByName('people:body'), caster = scene.getObjectByName('people:body-shadow');
        const tests = [body.intersectsFrustum, caster.intersectsFrustum];
        const all = { frames: 0, left: 0, worst: 0, noise: 0 };
        let last = null;
        const asked = (f) => { let yes = null; return [(v) => { const r = f(v); yes = r; return r; }, () => yes]; };
        for (let i = 0; i < 12; i++) {
          body.intersectsFrustum = () => true;
          caster.intersectsFrustum = () => true;
          A.reference();
          all.noise = Math.max(all.noise, A.compare(null).mean);
          const [test, answer] = asked(tests[0]);
          body.intersectsFrustum = test;
          caster.intersectsFrustum = tests[1];
          last = A.compare(null, i === 11);
          body.intersectsFrustum = tests[0];
          all.frames++;
          if (body.visible && !answer()) all.left++;
          all.worst = Math.max(all.worst, last.mean);
          for (let k = 0; k < 7; k++) await new Promise((r) => requestAnimationFrame(r));
        }
        if (held) clearInterval(held);
        return { ...all, bodyOn: body.visible, cost: last.cost, url: last.url };
      }, /reach=(\w+)/.exec(view)?.[1]);
      writeFileSync(join(out, `${name}.jpg`), Buffer.from(r.url.split(',')[1], 'base64'));
      console.log(name.padEnd(12), `body on ${r.bodyOn}, left out in ${r.left} of ${r.frames} frames, largest mean change ${r.worst.toFixed(5)} (noise ${r.noise.toFixed(5)}), ${r.cost}`);
    }
  } finally {
    console.log('said', JSON.stringify(said).slice(0, 1500));
    await close();
  }

}
process.exit(0);
