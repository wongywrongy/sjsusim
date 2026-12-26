#!/usr/bin/env node
// What does the whole game cost? Opens a production build, stands at the 12 fixed viewpoints (tools/qa/views.json) and at
// one spot inside each interior, then visits every hand-made model on campus, and prints one table against budgets.json.
//
//   node tools/assets/measure-sum.mjs             the build in dist/, medium, 1920 x 1080
//   --build         build into .tmp/perf/dist first and measure that
//   --dist DIR      measure another build
//   --quality low|medium|high     --size 1920x1080     --time 22     --only event_center,clark_hall     --no-tour
//
// Draw calls and triangles: the heaviest frame of 130 or more, every pass included. That is one in which the sun's wide shadow
// views are drawn again, about one in 120 while standing and one per 10 m while walking; "usual" is the middle one. Textures and geometry: added up from the
// calls that reserve graphics memory, so nothing is estimated; shadow maps count, screen-sized buffers are listed apart.
// Pictures and all numbers go to .tmp/perf/sum/. Exit code 1: over a limit, a console error or a missing file.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, listen, openChrome, parseArgs, rendererOf, root, underLock } from './lib/chrome.mjs';
import { slowServer } from './lib/slow-server.mjs';

const o = parseArgs(argvOf(), ['build', 'no-tour']);
const quality = o.quality ?? 'medium';
const [width, height] = (o.size ?? { low: '1280x720', high: '2560x1440' }[quality] ?? '1920x1080').split('x').map(Number);
const json = (path) => JSON.parse(readFileSync(join(root, path), 'utf8'));
const { limits } = json('tools/assets/budgets.json');
if (!(quality in limits.drawCalls) || !width || !height) {
  console.error('usage: node tools/assets/measure-sum.mjs [--build | --dist DIR] [--quality low|medium|high] [--size 1920x1080] [--time 22] [--only id,id] [--no-tour]');
  process.exit(2);
}
const dist = o.build ? join(root, '.tmp/perf/dist') : resolve(root, o.dist ?? 'dist');
process.env.SJSU_NO_SERVER = '1'; // the dev server has no part in this
if (o.build && !process.env.PERF_LOCK) {
  const b = spawnSync(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), 'build', '--outDir', dist, '--emptyOutDir', '--logLevel', 'warn'], { cwd: root, stdio: 'inherit' });
  if (b.status !== 0) process.exit(b.status ?? 1);
}
if (!existsSync(join(dist, 'index.html'))) {
  console.error(`[sum] there is no build in ${dist}`);
  process.exit(2);
}
await underLock(fileURLToPath(import.meta.url), GPUS[4090].lock);

// ---------- where to stand ----------
/** Inside: a place in the building's own grid (u, v, floor) with a yaw counter-clockwise from +u, and a pitch. */
const INSIDE = {
  event_center: [-1, 0.85, 0.05, 0, 9], // on the court, the whole bowl in view
  king_library: [-3, -3.8, -0.4, 24, 14], // the atrium
  morris_dailey: [-6.5, 2.5, 1.11, -6, 6], // back of the auditorium toward the stage
  rec_center: [3.6, 4.2, 0.17, 27, 7], // the gym
  student_union: [43.2, -14.5, 0.36, 118, -4], // the atrium
};
const at = `&time=${o.time ?? 15.5}`;
let stops = json('tools/qa/views.json').views.map(({ id, view }) => ({ id, query: `pos=${view.pos}&look=${view.look}${at}` }));
for (const [name, [u, v, floor, yaw, pitch]] of Object.entries(INSIDE)) {
  const { frame } = json(`public/data/interiors/${name}.json`);
  const [c, s] = [Math.cos((frame.yawDeg * Math.PI) / 180), Math.sin((frame.yawDeg * Math.PI) / 180)];
  const pos = [frame.x + u * c - v * s, floor + 1.65, frame.z - (u * s + v * c)].map((n) => n.toFixed(2));
  const query = `pos=${pos}&look=${((90 - yaw - frame.yawDeg + 720) % 360).toFixed(1)},${pitch}${at}`;
  // King Library's outline pushes a walker out before the inside is loaded. Until 25 December "inside king_library" was that spot,
  // against the wall outdoors; it goes on as king_library_north_wall, so that older numbers can still be compared.
  if (name === 'king_library') stops.push({ id: 'king_library_north_wall', inside: true, query });
  stops.push({ id: `inside ${name}`, inside: true, query: name === 'king_library' ? `${query}&fly=1` : query });
}
if (o.only) stops = stops.filter((s) => String(o.only).split(',').some((id) => s.id.includes(id)));

/** One stop near every hand-made model, always on to the nearest one left. */
const tour = [];
if (!o['no-tour']) {
  let left = json('public/data/manifest.json').buildings.filter((b) => b.model?.path).map((b) => b.anchor);
  for (let p = [0, 0, 0]; left.length; ) {
    left.sort((a, b) => Math.hypot(a[0] - p[0], a[2] - p[2]) - Math.hypot(b[0] - p[0], b[2] - p[2]));
    p = left[0];
    left = left.filter((a) => Math.hypot(a[0] - p[0], a[2] - p[2]) > 45);
    tour.push(`pos=${p[0].toFixed(1)},${(p[1] + 3).toFixed(1)},${p[2].toFixed(1)}&look=0,0${at}`);
  }
}

// ---------- in the page ----------
/** Runs before the game: adds up what every texture and buffer reserves on the graphics card. */
function countMemory() {
  const gl2 = WebGL2RenderingContext.prototype;
  const sum = (window.__gpu = { textures: 0, buffers: 0, bytes: new WeakMap(), targets: new Set() });
  // bytes per pixel; compressed: bytes per block of 4 x 4
  const PIXEL = { 0x8229: 1, 0x8232: 1, 0x1903: 1, 0x1909: 1, 0x1906: 1, 0x822b: 2, 0x822d: 2, 0x8d48: 2, 0x81a5: 2, 0x8056: 2, 0x8d62: 2, 0x8814: 16, 0x8815: 16, 0x881a: 8, 0x881b: 8, 0x8230: 8, 0x8cad: 8, 0x8d70: 16, 0x8d76: 8 };
  const BLOCK = { 0x83f0: 8, 0x83f1: 8, 0x8c4c: 8, 0x8c4d: 8, 0x8dbb: 8, 0x8dbc: 8, 0x9274: 8, 0x9275: 8, 0x9276: 8, 0x9277: 8 };
  const compressed = (f) => (f >= 0x83f0 && f <= 0x83f3) || (f >= 0x8c4c && f <= 0x8c4f) || (f >= 0x8dbb && f <= 0x8dbe) || (f >= 0x8e8c && f <= 0x8e8f) || (f >= 0x9270 && f <= 0x9279) || (f >= 0x93b0 && f <= 0x93dd);
  const level = (f, w, h, d, type) => (compressed(f) ? Math.ceil(w / 4) * Math.ceil(h / 4) * d * (BLOCK[f] ?? 16) : w * h * d * (PIXEL[f] ?? (type === 0x1406 ? 16 : type === 0x140b ? 8 : 4)));
  const BINDING = { 0x0de1: 0x8069, 0x806f: 0x806a, 0x8c1a: 0x8c1d, 0x8513: 0x8514 };
  const isFace = (t) => t >= 0x8515 && t <= 0x851a;
  const bound = (gl, t) => gl.getParameter(BINDING[isFace(t) ? 0x8513 : t]);
  const set = (gl, target, key, bytes, w, h) => {
    const tex = bound(gl, target);
    if (!tex) return;
    let e = sum.bytes.get(tex);
    if (!e) sum.bytes.set(tex, (e = { total: 0, parts: new Map(), w, h }));
    const more = bytes - (e.parts.get(key) ?? 0);
    e.parts.set(key, bytes);
    e.total += more;
    sum.textures += more;
    if (key.endsWith(' 0') || key === 'all') Object.assign(e, { w, h });
  };
  const wrap = (name, note) => {
    const was = gl2[name];
    gl2[name] = function (...a) {
      const r = was.apply(this, a);
      note(this, a);
      return r;
    };
  };
  wrap('texStorage2D', (gl, [t, n, f, w, h]) => {
    let bytes = 0;
    for (let i = 0; i < n; i++) bytes += level(f, Math.max(1, w >> i), Math.max(1, h >> i), t === 0x8513 ? 6 : 1);
    set(gl, t, 'all', bytes, w, h);
  });
  wrap('texStorage3D', (gl, [t, n, f, w, h, d]) => {
    let bytes = 0;
    for (let i = 0; i < n; i++) bytes += level(f, Math.max(1, w >> i), Math.max(1, h >> i), t === 0x806f ? Math.max(1, d >> i) : d);
    set(gl, t, 'all', bytes, w, h);
  });
  wrap('texImage2D', (gl, a) => {
    const src = a[5];
    const [w, h, type] = a.length > 6 ? [a[3], a[4], a[7]] : [src?.videoWidth ?? src?.displayWidth ?? src?.width ?? 0, src?.videoHeight ?? src?.displayHeight ?? src?.height ?? 0, a[4]];
    set(gl, a[0], `${a[0]} ${a[1]}`, level(a[2], w, h, 1, type), w, h);
  });
  wrap('texImage3D', (gl, a) => set(gl, a[0], `${a[0]} ${a[1]}`, level(a[2], a[3], a[4], a[5], a[8]), a[3], a[4]));
  wrap('compressedTexImage2D', (gl, a) => set(gl, a[0], `${a[0]} ${a[1]}`, level(a[2], a[3], a[4], 1), a[3], a[4]));
  wrap('compressedTexImage3D', (gl, a) => set(gl, a[0], `${a[0]} ${a[1]}`, level(a[2], a[3], a[4], a[5]), a[3], a[4]));
  wrap('generateMipmap', (gl, [t]) => {
    const e = sum.bytes.get(bound(gl, t));
    if (!e || e.parts.has('all')) return; // reserved with all its levels already
    let base = 0;
    for (const [key, n] of e.parts) if (key.endsWith(' 0')) base += n;
    set(gl, t, 'mips', base / 3, e.w, e.h);
  });
  const target = (tex) => {
    const e = tex && sum.bytes.get(tex);
    if (e) sum.targets.add(e);
  };
  wrap('framebufferTexture2D', (gl, a) => target(a[3]));
  wrap('framebufferTextureLayer', (gl, a) => target(a[2]));
  wrap('deleteTexture', (gl, [tex]) => {
    const e = tex && sum.bytes.get(tex);
    if (!e) return;
    sum.textures -= e.total;
    sum.targets.delete(e);
    sum.bytes.delete(tex);
  });
  const BUFFER = { 0x8892: 0x8894, 0x8893: 0x8895, 0x8a11: 0x8a28, 0x88eb: 0x88ed, 0x88ec: 0x88ef, 0x8c8e: 0x8c8f, 0x8f36: 0x8f36, 0x8f37: 0x8f37 };
  const buffers = new WeakMap();
  wrap('bufferData', (gl, a) => {
    const b = gl.getParameter(BUFFER[a[0]]);
    if (!b) return;
    const bytes = typeof a[1] === 'number' ? a[1] : a[4] ? a[4] * (a[1].BYTES_PER_ELEMENT ?? 1) : (a[1]?.byteLength ?? 0);
    sum.buffers += bytes - (buffers.get(b) ?? 0);
    buffers.set(b, bytes);
  });
  wrap('deleteBuffer', (gl, [b]) => {
    sum.buffers -= (b && buffers.get(b)) || 0;
    if (b) buffers.delete(b);
  });
  /** MB now. A drawing target shaped like the picture is a screen buffer, everything else (shadow maps, sky) counts. */
  sum.now = () => {
    const c = window.__game?.ctx.renderer.domElement;
    let screen = 0;
    if (c) for (const e of sum.targets) if (e.h > 1 && Math.abs(e.w / e.h - c.width / c.height) < 0.03) screen += e.total;
    return { textureMB: (sum.textures - screen) / 1e6, screenMB: screen / 1e6, geometryMB: sum.buffers / 1e6 };
  };
}

/** Watches the game for a moment: the heaviest frame, and who drew it. */
async function watch(ms) {
  const { renderer, scene } = window.__game.ctx;
  const names = new WeakMap();
  const nameOf = (object) => {
    let name = names.get(object);
    if (!name) {
      let top = object;
      const path = [];
      for (let q = object; q && q !== scene; q = q.parent) {
        path.unshift(q.name || q.type);
        top = q;
      }
      names.set(object, (name = [top.name || top.type, ...path.slice(1, 3)].join(' > ')));
    }
    return name;
  };
  const was = renderer.renderBufferDirect;
  let now = new Map();
  renderer.renderBufferDirect = function (camera, inScene, geometry, material, object, group) {
    const { render } = renderer.info;
    const [calls, triangles] = [render.calls, render.triangles];
    was.call(this, camera, inScene, geometry, material, object, group);
    const key = `${inScene === null ? 'shadow' : 'main'}|${nameOf(object)}`;
    const e = now.get(key) ?? [0, 0];
    e[0] += render.calls - calls;
    e[1] += render.triangles - triangles;
    now.set(key, e);
  };
  const frame = () => new Promise((r) => requestAnimationFrame(r));
  const calls = [];
  const triangles = [];
  let who = [];
  await frame();
  now = new Map();
  for (const t0 = performance.now(); performance.now() - t0 < ms || calls.length < 130; ) {
    await frame();
    const s = window.__stats;
    if (s.calls > Math.max(0, ...calls)) who = [...now].map(([key, [c, t]]) => [key, c, t]);
    calls.push(s.calls);
    triangles.push(s.triangles);
    now = new Map();
  }
  renderer.renderBufferDirect = was;
  const mid = (a) => [...a].sort((x, y) => x - y)[a.length >> 1];

  // Whose textures? The first group of the scene that uses one owns it.
  const seen = new Set();
  const owners = {};
  const take = (tex, name) => {
    if (!tex?.isTexture || seen.has(tex)) return;
    seen.add(tex);
    const e = window.__gpu.bytes.get(renderer.properties.get(tex).__webglTexture);
    if (e && !seen.has(e)) {
      seen.add(e);
      owners[name] = (owners[name] ?? 0) + e.total / 1e6;
    }
  };
  for (const top of scene.children)
    top.traverse((q) => {
      for (const m of [q.material, q.customDepthMaterial].flat()) {
        if (!m) continue;
        for (const v of Object.values(m)) take(v, top.name || top.type);
        for (const u of Object.values(m.uniforms ?? {})) for (const v of [u?.value].flat()) take(v, top.name || top.type);
      }
    });
  return { calls: Math.max(...calls), callsMid: mid(calls), triangles: Math.max(...triangles), trianglesMid: mid(triangles), frames: calls.length, who, owners, ...window.__gpu.now() };
}

// ---------- run ----------
const out = join(root, '.tmp/perf/sum');
mkdirSync(out, { recursive: true });
const server = await slowServer(dist, { mbps: 0, latency: 0 });
const browser = await openChrome('4090');
const hard = setTimeout(() => {
  console.error('[sum] FAILED: took longer than 9 minutes; closing the browser');
  void browser.close().finally(() => process.exit(124));
}, 540_000);
const max = { calls: limits.drawCalls[quality], triangles: limits.triangles[quality], textureMB: limits.textureMB[quality], geometryMB: limits.geometryMB[quality] };
const over = [];
const cell = (row, key, text, w) => {
  const bad = row[key] > max[key];
  if (bad) over.push(`${row.id}: ${key} ${text} (limit ${key === 'triangles' ? `${max[key] / 1e6} M` : max[key]})`);
  return `${text}${bad ? '!' : ' '}`.padStart(w);
};
const line = (r) => `${r.id.padEnd(26)}${cell(r, 'calls', String(r.calls), 8)}${cell(r, 'triangles', `${(r.triangles / 1e6).toFixed(2)} M`, 10)}${cell(r, 'textureMB', r.textureMB.toFixed(0), 10)}${cell(r, 'geometryMB', r.geometryMB.toFixed(0), 10)}`;
const rows = [];
let failed = false;
try {
  const t0 = Date.now();
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const said = listen(page);
  await page.addInitScript(countMemory);
  await page.goto(`${server.url}?quality=${quality}&ui=0&${stops[0].query}`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 240_000, polling: 250 });
  console.log(`${await rendererOf(page)}\nready after ${((Date.now() - t0) / 1000).toFixed(0)} s, ${quality}, ${width} x ${height}. "!" is over the limit.\n`);
  const go = (query, ms) => page.evaluate(([q, limit]) => Promise.race([window.__view(q).then(() => true), new Promise((r) => setTimeout(() => r(false), limit))]), [query, ms]);

  console.log(`${''.padEnd(26)}${'draws '.padStart(8)}${'triangles '.padStart(10)}${'textures '.padStart(10)}${'geometry '.padStart(10)}  usual frame          most of the heaviest frame`);
  console.log(line({ id: `limit (${quality})`, ...max }));
  for (const s of stops) {
    let rest = await go(s.query, 30_000);
    // Inside, the floor is there only once the building is loaded: stand there again.
    if (s.inside) rest = await go(s.query, 15_000);
    const w = await page.evaluate(watch, 1500);
    await page.screenshot({ path: join(out, `${quality}_${s.id.replaceAll(' ', '_')}.jpg`), type: 'jpeg', quality: 88 });
    const row = { id: s.id, rest, ...w };
    rows.push(row);
    const groups = new Map();
    for (const [key, c, t] of w.who) {
      const e = groups.get(key.split(' > ')[0]) ?? [0, 0];
      groups.set(key.split(' > ')[0], [e[0] + c, e[1] + t]);
    }
    const top = [...groups].sort((a, b) => b[1][1] - a[1][1]).slice(0, 3).map(([key, [c, t]]) => `${key.replace('|', ' ')} ${c} / ${(t / 1e6).toFixed(2)} M`).join(', ');
    console.log(`${line(row)}  ${`${w.callsMid} / ${(w.trianglesMid / 1e6).toFixed(2)} M`.padEnd(19)}  ${top}${rest ? '' : '   (still loading after 30 s)'}`);
  }

  if (tour.length) {
    const peak = { textureMB: 0, geometryMB: 0 };
    let tired = 0;
    for (const query of tour) {
      if (!(await go(query, 8000))) tired++;
      const m = await page.evaluate(() => window.__gpu.now());
      for (const k of Object.keys(peak)) peak[k] = Math.max(peak[k], m[k]);
    }
    await go(stops[0].query, 30_000);
    const back = await page.evaluate(watch, 1000);
    rows.push({ id: 'tour', stops: tour.length, peak, back });
    const t = { calls: 0, triangles: 0 };
    console.log(`\nAll of campus, ${tour.length} stops${tired ? ` (${tired} left after 8 s, still loading)` : ''}:`);
    for (const [id, m] of [['highest on the way', peak], ['back at the first view', back]]) {
      const r = { id, ...t, ...m };
      console.log(`${id.padEnd(26)}${''.padStart(18)}${cell(r, 'textureMB', m.textureMB.toFixed(0), 10)}${cell(r, 'geometryMB', m.geometryMB.toFixed(0), 10)}`);
    }
    console.log(`Not counted above: ${back.screenMB.toFixed(0)} MB of screen buffers.`);
  }

  // The worst view in detail, by group and by pass.
  const seen = rows.filter((r) => r.who);
  const worst = seen.reduce((a, b) => (Math.max(b.calls / max.calls, b.triangles / max.triangles) > Math.max(a.calls / max.calls, a.triangles / max.triangles) ? b : a));
  console.log(`\nHeaviest view: ${worst.id}. Everything of 10 draws or 50,000 triangles and more:`);
  for (const [key, c, t] of worst.who.filter(([, c, t]) => c >= 10 || t >= 50_000).sort((a, b) => b[1] - a[1])) console.log(`  ${key.replace('|', '  ').padEnd(70)}${String(c).padStart(6)} draws${(t / 1000).toFixed(0).padStart(7)} k`);
  const fat = seen.reduce((a, b) => (b.textureMB > a.textureMB ? b : a));
  const owned = Object.values(fat.owners).reduce((a, b) => a + b, 0);
  console.log(`Most textures: ${fat.id}, ${fat.textureMB.toFixed(0)} MB: ${Object.entries(fat.owners).filter(([, v]) => v >= 3).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${v.toFixed(0)}`).join(', ')}, the rest (shadows, sky, kept in reserve) ${(fat.textureMB - owned).toFixed(0)}`);

  const missing = [...new Set(server.log.filter((e) => e.status !== 200).map((e) => e.path))];
  const errors = [...new Set(said.errors)];
  if (missing.length) console.log(`\nMissing files: ${missing.join(', ')}`);
  if (errors.length) console.log(`\nErrors in the console:\n${errors.slice(0, 10).map((e) => `  ${e.slice(0, 300)}`).join('\n')}`);
  failed = over.length > 0 || missing.length > 0 || errors.length > 0;
  console.log(`\n${over.length ? `OVER: ${over.join('; ')}` : 'Everything is inside the limits.'}\n${((Date.now() - t0) / 1000).toFixed(0)} s, pictures and numbers in .tmp/perf/sum/`);
  writeFileSync(join(out, `${quality}.json`), JSON.stringify({ quality, width, height, max, rows, over, missing, errors }, null, 1));
} catch (e) {
  failed = true;
  console.error(`[sum] FAILED: ${e.stack ?? e}`);
} finally {
  clearTimeout(hard);
  await browser.close();
  await server.close?.();
}
process.exit(failed ? 1 : 0);
