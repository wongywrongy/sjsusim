#!/usr/bin/env node
// Triangles, draw calls, GPU ms and CPU ms of a frame at the five heaviest views, for one build or two.
//   LABS=1 npx vite build --outDir .tmp/x/new --emptyOutDir
//   node tools/audit/frame.mjs --new .tmp/x/new [--old .tmp/x/old] [--rounds 2] [--only statue,sf4] [--out .tmp/x/frame]
//   node tools/audit/frame.mjs --new .tmp/x/new --without "window.__stream.visibility.on=false" --with "window.__stream.visibility.on=true"
//                               one build, a part of it switched off and on again at every view: the fairest comparison
// Usual = the game running while the player stands still, all passes, middle of the frames. Worst = every shadow drawn new.
// GPU ms comes from a timer query around the whole frame, CPU ms is the frame's time on the main thread, slowed down 4 times.
// THE TIMES ONLY COMPARE OLD WITH NEW in the same run. They come from an RTX 4090 that others use too and say nothing about
// a laptop. "+-" is half the distance between the best and the worst round.
// Pictures of the frames: <out>/<view>_<old|new>.jpg. Numbers: <out>/frame.json.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { argvOf, parseArgs, root, underLock } from '../assets/lib/chrome.mjs';
import { VIEWS, open } from './lib.mjs';

const o = parseArgs(argvOf());
await underLock(fileURLToPath(import.meta.url), 'gpu');
const out = resolve(root, o.out ?? '.tmp/audit/frame');
mkdirSync(out, { recursive: true });
const views = String(o.only ?? Object.keys(VIEWS).join(',')).split(',');
const rounds = Number(o.rounds ?? 2);
const FRAMES = 150;

/** In the page: time frames of the running game. */
function install() {
  const { renderer, scene, camera } = window.__game.ctx;
  const gl = renderer.getContext();
  const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2');
  const { shadow } = scene.getObjectByName('light:sun');
  const raf = window.requestAnimationFrame.bind(window);
  let on = null;
  const direct = renderer.renderBufferDirect;
  let last = null;
  const close = () => {
    if (!last) return;
    const { calls, triangles } = renderer.info.render;
    on.now[last.k][0] += calls - last.c;
    on.now[last.k][1] += triangles - last.t;
    last = null;
  };
  renderer.renderBufferDirect = function (cam, inScene, ...rest) {
    if (on) {
      close();
      const wide = inScene === null && cam.isOrthographicCamera && cam.right - cam.left > 100;
      last = { k: inScene !== null ? 'picture' : wide ? 'wide' : 'near', c: renderer.info.render.calls, t: renderer.info.render.triangles };
    }
    direct.call(this, cam, inScene, ...rest);
  };
  window.requestAnimationFrame = (f) =>
    raf((t) => {
      if (!on) return f(t);
      const q = ext && !on.query ? gl.createQuery() : null;
      if (q) gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
      if (on.worst) shadow.invalidate();
      on.now = { picture: [0, 0], near: [0, 0], wide: [0, 0] };
      const t0 = performance.now();
      f(t);
      const cpu = performance.now() - t0;
      close();
      if (q) gl.endQuery(ext.TIME_ELAPSED_EXT);
      on.frames.push({ cpu, q, ...on.now });
      if (on.frames.length >= on.n) { const { done } = on; on = null; done(); }
    });
  const middle = (l) => l.sort((a, b) => a - b)[l.length >> 1] ?? NaN;
  window.__frame = async (n, worst) => {
    const run = { n, worst, frames: [], now: null };
    await new Promise((done) => { run.done = done; on = run; });
    const gpu = [];
    for (const f of run.frames) {
      if (!f.q) continue;
      for (let i = 0; i < 200 && !gl.getQueryParameter(f.q, gl.QUERY_RESULT_AVAILABLE); i++) await new Promise((r) => setTimeout(r, 5));
      if (!gl.getParameter(ext.GPU_DISJOINT_EXT)) gpu.push(gl.getQueryParameter(f.q, gl.QUERY_RESULT) / 1e6);
      gl.deleteQuery(f.q);
    }
    const mean = (k, i) => run.frames.reduce((s, f) => s + f[k][i], 0) / run.frames.length;
    const parts = Object.fromEntries(['picture', 'near', 'wide'].map((k) => [k, [Math.round(mean(k, 0)), Math.round(mean(k, 1))]]));
    const most = Math.max(...run.frames.map((f) => f.picture[1] + f.near[1] + f.wide[1]));
    return { ...parts, most, cpu: middle(run.frames.map((f) => f.cpu)), gpu: middle(gpu) };
  };
  void camera;
}

const result = {};
const note = (side, v, r) => ((result[v] ??= {})[side] ??= []).push(r);
async function measure(g, v, side) {
  const r = { usual: await g.page.evaluate((n) => window.__frame(n, false), FRAMES), worst: await g.page.evaluate((n) => window.__frame(n, true), Math.round(FRAMES / 3)) };
  note(side, v, r);
}
async function session(dist, then) {
  const g = await open(dist, views[0]);
  try {
    await g.page.evaluate(install);
    const cdp = await g.page.context().newCDPSession(g.page);
    for (const v of views) {
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 });
      if (!(await g.go(VIEWS[v]))) console.log(`${v}: still loading`);
      await then(g, v, (rate) => cdp.send('Emulation.setCPUThrottlingRate', { rate }));
    }
    if (g.said.errors.length) console.log('errors', [...new Set(g.said.errors)].slice(0, 5));
  } finally { await g.close(); }
}
const picture = async (g, v, side) => {
  // `picture()` of lib.mjs draws one frozen frame and reads it back
  const url = await g.page.evaluate(() => window.__audit.picture());
  writeFileSync(join(out, `${v}_${side}.jpg`), Buffer.from(url.split(',')[1], 'base64'));
};

if (o.without) {
  await session(o.new, async (g, v, slow) => {
    const sides = [['old', o.without], ['new', o.with]];
    for (let i = 0; i < rounds; i++)
      for (const [side, js] of i % 2 ? [...sides].reverse() : sides) {
        await slow(1);
        await g.page.evaluate(js);
        await g.page.waitForTimeout(1200); // fades
        if (i === 0) await picture(g, v, side);
        await slow(4);
        await measure(g, v, side);
      }
  });
} else {
  const sides = [...(o.old ? [['old', o.old]] : []), ['new', o.new]];
  for (let i = 0; i < rounds; i++)
    for (const [side, dist] of i % 2 ? [...sides].reverse() : sides)
      await session(dist, async (g, v, slow) => {
        if (i === 0) await picture(g, v, side);
        await slow(4);
        await measure(g, v, side);
      });
}

const k = (n) => String(Math.round(n / 1000));
const range = (list, get) => { const l = list.map(get); const [a, b] = [Math.min(...l), Math.max(...l)]; return `${((a + b) / 2).toFixed(1)} +-${((b - a) / 2).toFixed(1)}`; };
console.log('thousand triangles (draws). Times: only old against new, 4090 shared with others, CPU slowed 4 times');
for (const kind of ['usual', 'worst']) {
  console.log(`\n${kind.padEnd(14)}all          picture      near shadows wide shadows ${kind === 'usual' ? 'most   ' : '       '}GPU ms       CPU ms`);
  for (const v of views)
    for (const side of ['old', 'new']) {
      const l = result[v]?.[side];
      if (!l) continue;
      const r = l[0][kind];
      const cell = ([c, t]) => `${k(t)} (${c})`.padEnd(13);
      const all = ['picture', 'near', 'wide'].reduce((s, q) => [s[0] + r[q][0], s[1] + r[q][1]], [0, 0]);
      console.log(`${v} ${side}`.padEnd(14) + [all, r.picture, r.near, r.wide].map(cell).join('') + (kind === 'usual' ? k(r.most) : '').padEnd(7) + range(l, (x) => x[kind].gpu).padEnd(13) + range(l, (x) => x[kind].cpu));
    }
}
writeFileSync(join(out, 'frame.json'), JSON.stringify(result, null, 1));
process.exit(0);
