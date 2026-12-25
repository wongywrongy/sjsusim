#!/usr/bin/env node
// Take the fixed viewpoints (views.json: 12 places, day, golden hour and night) and look for what people miss:
//   - the camera had to be moved out of a wall, or something stands right in front of it
//   - the thing a view is about is not in the picture (measured on the drawn scene, so a new tree in the way counts)
//   - pure black or blown-out areas, with the sky left out and the object named; nights too dark to see anything
//   - z-fighting: the same view drawn again with next to nothing changed; what flips is two surfaces in one place
//   - things floating above the ground, sunk into it or buried, walls that end in the air; a close-up of each
//   - materials whose texture has no picture; console errors and failed requests
//   node tools/qa/check-pictures.mjs [--site DIR | --url BASE --pub DIR] [--out DIR] [--only clark] [--times day] [--list views] [--plant]
//                                   [--page "labs/perf/?hud=0"]   the same checks on a lab page that runs the game
// --plant adds known faults to the running page (nothing on disk) and expects every one of them to be found.
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import sharp from 'sharp';
import { addBudget } from './lib/budgets.mjs';
import { loadProbe, serveProbe } from './lib/game.mjs';
import { launchChrome, takeGpu } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { plant } from './lib/plant.mjs';
import { openSite } from './lib/serve.mjs';
import { loadWorld } from './lib/world.mjs';
import { contactSheet, contactSheets, loadList, planShots, resolveTimes, takeShots } from './shots.mjs';

const o = partArgs({ only: '', times: '', list: 'views', page: '', plant: false });
if (o.plant) { o.only ||= 'tower_hall'; o.times ||= 'day'; } // that is where the faults stand
const part = startPart(o.plant ? 'pictures_planted' : 'pictures', `Fixed viewpoints and picture checks${o.plant ? ', with planted faults' : ''}`, o.out);
const { list } = loadList(o.list);
if (o.page) list.defaults = { ...list.defaults, url: '/' + o.page.replace(/^([a-z]:)?.*?(?=labs\/)/i, '').replace(/^\/+/, '') }; // Git Bash turns /labs into C:/Program Files/Git/labs
const data = await loadWorld(o.pub);
const dir = join(o.out, o.plant ? 'views_planted' : 'views');
const times = await resolveTimes(list.times, o.times ? o.times.split(',') : null);
const site = await openSite(o);
const jobs = planShots(list, { base: site.url, out: dir, times, only: o.only ? o.only.toLowerCase().split(',') : null });
const pct = (v) => `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`;
const at = (p) => `(${p.x.toFixed(1)}, ${p.z.toFixed(1)})`;

/** What a view should show, as outlines on the map (grown a little, so walls count) or a circle around a point. */
function subjectOf(id) {
  const b = data.manifest.buildings.find((e) => e.id === id);
  const grow = (ring) => { const cx = ring.reduce((a, p) => a + p[0], 0) / ring.length; const cz = ring.reduce((a, p) => a + p[1], 0) / ring.length; return ring.map(([x, z]) => { const d = Math.hypot(x - cx, z - cz) || 1; return [x + ((x - cx) / d) * 1.5, z + ((z - cz) / d) * 1.5]; }); };
  if (b) return { name: b.name ?? b.id, rings: b.footprint.map((p) => grow(p.outer)) };
  const pt = data.points.find((p) => p.id === id || p.kind === id || p.tags?.memorial === id || (p.name ?? '').toLowerCase().replace(/\W+/g, '_').includes(id)) ?? (id === 'victory_salute' ? data.points.find((p) => /victory salute/i.test(p.name ?? '')) : null);
  if (pt) return { name: pt.name ?? id, x: pt.x, z: pt.z, r: 3 };
  const area = data.areas.find((a) => a.id === id);
  return area ? { name: area.name ?? id, rings: [area.polygon.outer], ground: true } : null;
}

const seen = new Map(); // view id -> what the drawn scene shows (geometry is the same at every hour)
const light = []; // per picture: brightness numbers and odd areas
const flick = [];
const scans = []; // the scene looked through for floating things, from one or more places
const SCAN_MS = 30_000;
let scanFailed = null;
let textures = null;
let closeups = [];

/** Black and blown-out areas of a picture, sky left out. Works on a quarter-size copy: single dark pixels don't count. */
async function exposure(job, png, info, page) {
  const [w, h] = [480, 270];
  const px = await sharp(png).resize(w, h, { fit: 'fill', kernel: 'box' in sharp.kernel ? 'box' : 'cubic' }).removeAlpha().raw().toBuffer();
  const mask = Buffer.from(info.mask, 'base64');
  const isSky = (x, y) => mask[Math.min(info.h - 1, Math.floor((y * info.h) / h)) * info.w + Math.min(info.w - 1, Math.floor((x * info.w) / w))] === 0;
  const kind = new Uint8Array(w * h); // 1 black, 2 white
  const lumas = [];
  let sum = 0;
  let sum2 = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = (y * w + x) * 3;
    const l = 0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2];
    sum += l;
    sum2 += l * l;
    if (isSky(x, y)) continue;
    lumas.push(l);
    const [lo, hi] = [Math.min(px[i], px[i + 1], px[i + 2]), Math.max(px[i], px[i + 1], px[i + 2])];
    if (hi <= 3) kind[y * w + x] = 1;
    else if (lo >= 252) kind[y * w + x] = 2;
  }
  lumas.sort((a, b) => a - b);
  const n = w * h;
  const out = { job, median: lumas.length ? lumas[lumas.length >> 1] / 255 : 0, p90: lumas.length ? lumas[Math.floor(lumas.length * 0.9)] / 255 : 0, spread: Math.sqrt(Math.max(0, sum2 / n - (sum / n) ** 2)), black: 0, white: 0, areas: [] };
  const done = new Uint8Array(n);
  for (let s = 0; s < n; s++) {
    if (!kind[s] || done[s]) continue;
    const stack = [s];
    const cells = [];
    done[s] = 1;
    while (stack.length) {
      const c = stack.pop();
      cells.push(c);
      const x = c % w;
      for (const k of [x > 0 ? c - 1 : -1, x < w - 1 ? c + 1 : -1, c - w, c + w]) if (k >= 0 && k < n && !done[k] && kind[k] === kind[s]) { done[k] = 1; stack.push(k); }
    }
    out[kind[s] === 1 ? 'black' : 'white'] += cells.length / n;
    if (cells.length / n >= 0.003) {
      const c = cells.sort((a, b) => a - b)[cells.length >> 1];
      out.areas.push({ kind: kind[s] === 1 ? 'black' : 'blown out', share: cells.length / n, fx: ((c % w) + 0.5) / w, fy: (Math.floor(c / w) + 0.5) / h });
    }
  }
  out.areas.sort((a, b) => b.share - a.share);
  if (job.timeId !== 'night') for (const a of out.areas.slice(0, 3)) a.what = (await page.evaluate(([x, y]) => window.__qa.pick(x, y), [a.fx, a.fy]))[0] ?? null;
  return out;
}

/**
 * Look through the whole scene once. If parts of it are shown simplified because they are far away, look again from other
 * viewpoints, 200 m apart, so most of the campus is seen in full detail.
 */
async function scan(page) {
  const here = await page.evaluate(() => { const { x, z } = window.__game.ctx.camera.position; return [x, z]; });
  if (scanFailed || (scans.length && (scans.length >= 5 || !scans.at(-1).simplified || scans.some((s) => Math.hypot(s.at[0] - here[0], s.at[1] - here[1]) < 200)))) return;
  // If the scene is too much for it, stop the script in the page: the pictures are worth more than this.
  const cdp = await page.context().newCDPSession(page);
  const giveUp = setTimeout(() => { scanFailed = `took longer than ${SCAN_MS / 1000} s`; cdp.send('Runtime.terminateExecution').catch(() => {}); }, SCAN_MS);
  try { scans.push(await page.evaluate(() => window.__qa.floating())); }
  catch (e) { scanFailed ??= String(e.message).split('\n')[0]; }
  finally { clearTimeout(giveUp); await cdp.detach().catch(() => {}); }
}

/** Everything the scans found, each thing once. What is only wrong in a simplified level is kept apart. */
function merged() {
  if (!scans.length) return null;
  const once = (list) => { const seenAt = new Set(); return list.filter((f) => { const k = `${f.name}:${f.instance}:${Math.round(f.x)}:${Math.round(f.z)}:${Math.round(f.y)}`; return !seenAt.has(k) && seenAt.add(k); }); };
  const all = (key) => once(scans.flatMap((s) => s[key]));
  const full = (key) => all(key).filter((f) => !f.simplified);
  const more = (key, count) => Math.max(0, ...scans.map((s) => s[count] - s[key].length)); // beyond what a scan lists
  const floats = full('floats');
  const gaps = full('gaps').sort((a, b) => b.gap - a.gap);
  const [sunk, buried] = [full('sunk').sort((a, b) => b.below - a.below), full('buried')];
  const max = (key) => Math.max(...scans.map((s) => s[key]));
  return {
    floats, gaps, sunk, buried, floatCount: floats.length + more('floats', 'floatCount'), gapCount: gaps.length + more('gaps', 'gapCount'), sunkCount: sunk.length + more('sunk', 'sunkCount'), buriedCount: buried.length + more('buried', 'buriedCount'),
    simple: all('floats').filter((f) => f.simplified), things: max('things'), simplified: Math.min(...scans.map((s) => s.simplified)), triangles: max('triangles'), inAir: max('inAir'),
    truncated: scans.some((s) => s.truncated), declared: skippedMax('declared'), scenery: skippedMax('scenery'), unreadable: skippedMax('unreadable'), ms: scans.reduce((n, s) => n + s.ms, 0),
  };
}
/** It hangs over a roof or another thing, not over the ground. */
const stands = (f) => f.above !== null && f.above !== undefined && f.above < f.lift - 0.3;
const skippedMax = (key) => Math.max(...scans.map((s) => s.skipped[key]));

const gpu = await takeGpu(`qa: ${jobs.length} fixed views and picture checks`);
let browser = null;
let out;
let endErrors = [];
let planted = null;
const hard = setTimeout(() => { console.error(`[${part.id}] FAILED: hard timeout`); browser?.close(); setTimeout(() => process.exit(124), 3000); }, 240_000);
try {
  const chrome = await launchChrome();
  browser = chrome.browser;
  part.numbers.renderer = chrome.renderer;
  out = await takeShots(browser, jobs, {
    strictViews: list.strict === true,
    log: () => {},
    onContext: serveProbe,
    onOpen: async (page) => {
      await loadProbe(page);
      if (o.plant) planted = await page.evaluate(plant);
    },
    onCapture: async (job, png, result, page) => {
      const first = !seen.has(job.viewId);
      const subject = first && job.subject ? subjectOf(job.subject) : null;
      const info = await page.evaluate((s) => window.__qa.look({ subject: s }), subject);
      if (first) seen.set(job.viewId, { job, subject, share: info.subject, blocked: info.blocked, sky: info.sky });
      light.push(await exposure(job, png, info, page));
      if (first) flick.push({ job, ...(await page.evaluate(() => window.__qa.flicker())) });
      if (first) await scan(page);
    },
    onEnd: async (page, last) => {
      if (!page) return;
      if (!scans.length) await scan(page);
      const scene = merged() ?? { floats: [], gaps: [], sunk: [], buried: [] };
      textures = await page.evaluate(() => window.__qa.materials());
      // A close-up of the worst findings, so nobody has to go and look for them.
      mkdirSync(dir, { recursive: true });
      const odd = [...scene.floats.slice(0, 5).map((f) => ({ ...f, ...(stands(f) && f.edge ? { look: { x: f.edge[0], y: f.edge[1] - f.above - 0.5, z: f.edge[2], size: [3, f.above + 1, 3] } } : {}), why: 'floating' })), ...scene.gaps.slice(0, 3).map((f) => ({ ...f, y: f.ground, size: [3, 3, 3], why: 'gap' })), ...scene.sunk.slice(0, 2).map((f) => ({ ...f, why: 'sunk' })), ...scene.buried.slice(0, 1).map((f) => ({ ...f, why: 'buried' }))];
      for (const [i, f] of odd.entries()) {
        const view = await page.evaluate((b) => window.__qa.viewOf(b), f.look ?? f);
        if (!view) continue;
        await page.evaluate((v) => window.__view(`${v}&time=13`), view);
        const file = join(dir, `closeup_${i + 1}_${f.why}.jpg`);
        await page.screenshot({ path: file, type: 'jpeg', quality: 88 });
        closeups.push({ file, finding: f, view });
      }
      endErrors = last.errors;
    },
  });
} finally {
  clearTimeout(hard);
  await browser?.close().catch(() => {});
  part.numbers.gpuSeconds = Math.round(gpu.heldMs() / 100) / 10;
  part.numbers.gpuWaitSeconds = Math.round(gpu.waitedMs / 100) / 10;
  await gpu.release();
  await site.close();
}
await out.written;

// ---------- findings ----------

const { results } = out;
const fileOf = (job) => job.file;
for (const r of results) for (const e of new Set(r.errors)) part.add('fail', `shot:${r.name}:${e.slice(0, 60)}`, `${r.name}: ${e.slice(0, 260)}`, { rank: 100, pictures: [r.file] });
for (const e of new Set(endErrors)) part.add('fail', `console:${e.slice(0, 60)}`, e.slice(0, 260), { rank: 100 });
const warned = new Map();
for (const r of results) for (const w of r.warnings) warned.set(w.slice(0, 160), (warned.get(w.slice(0, 160)) ?? 0) + 1);
for (const [w, n] of warned) if (!/GPU stall due to ReadPixels/.test(w)) part.add('warn', `warning:${w.slice(0, 60)}`, `browser warning (${n}x): ${w}`, { rank: 3 });

for (const v of seen.values()) {
  const pic = [fileOf(v.job)];
  if (v.blocked > 0.2) part.add('fail', `blocked:${v.job.viewId}`, `${v.job.viewId}: something closer than 1.5 m covers ${pct(v.blocked)} of the picture`, { rank: 60, pictures: pic });
  if (!v.job.subject) continue;
  if (!v.subject) part.add('fail', `subject:${v.job.viewId}`, `${v.job.viewId}: its subject "${v.job.subject}" is not in the map data`, { rank: 60 });
  else if (v.share < 0.0005) part.add('fail', `subject:${v.job.viewId}`, `${v.job.viewId}: ${v.subject.name} is not in the picture. ${v.subject.rings ? 'Something hides it, or it is not drawn' : 'Nothing is drawn at its place'}`, { rank: 65, pictures: pic });
  else if (v.share < (v.subject.rings ? 0.02 : 0.004)) part.add('warn', `subject:${v.job.viewId}`, `${v.job.viewId}: ${v.subject.name} fills only ${pct(v.share)} of the picture`, { rank: 30, pictures: pic });
  else part.add('pass', `subject:${v.job.viewId}`, `${v.job.viewId}: ${v.subject.name} fills ${pct(v.share)} of the picture`);
}

const byTime = new Map();
for (const l of light) byTime.set(l.job.timeId, [...(byTime.get(l.job.timeId) ?? []), l]);
for (const [time, group] of byTime) {
  const night = time === 'night' || /^(2[0-3]|0[0-5])/.test(time ?? '');
  part.numbers[`brightness_${time}`] = group.map((l) => Math.round(l.median * 1000) / 1000);
  const blank = group.filter((l) => l.spread < 2.5);
  for (const l of blank) part.add('fail', `blank:${l.job.name}`, `${l.job.name}: the picture is one flat colour`, { rank: 95, pictures: [fileOf(l.job)] });
  if (night) {
    const dark = group.filter((l) => l.median < 0.04 && l.p90 < 0.12);
    if (dark.length) part.add(dark.length > group.length / 2 ? 'fail' : 'warn', `dark:${time}`, `${dark.length} of ${group.length} ${time} pictures are practically black: half of everything drawn is darker than ${pct(Math.max(...dark.map((l) => l.median)))} of full brightness, e.g. ${dark.slice(0, 3).map((l) => l.job.viewId).join(', ')}`, { rank: 55, pictures: dark.slice(0, 3).map((l) => fileOf(l.job)) });
  } else {
    const dim = group.filter((l) => l.median < 0.06);
    if (dim.length) part.add('warn', `dim:${time}`, `${dim.length} of ${group.length} ${time} pictures are very dark: ${dim.slice(0, 4).map((l) => `${l.job.viewId} ${pct(l.median)}`).join(', ')}`, { rank: 35, pictures: dim.slice(0, 3).map((l) => fileOf(l.job)) });
  }
  for (const l of group) for (const a of l.areas.slice(0, 3)) {
    if (night && a.kind === 'black') continue; // told once for the whole night above
    const big = a.share > 0.03;
    if (a.share < (a.kind === 'black' ? 0.004 : 0.006)) continue;
    part.add(big ? 'fail' : 'warn', `${a.kind}:${l.job.name}:${a.what?.name ?? ''}`, `${l.job.name}: ${pct(a.share)} of the picture is ${a.kind === 'black' ? 'pure black' : 'blown out'}${a.what ? `: ${a.what.name} at ${at(a.what)}, ${a.what.distance} m away` : ''}`, { rank: 40 + a.share * 100, pictures: [fileOf(l.job)] });
  }
}

for (const f of flick) {
  if (f.share < 0.0002) continue;
  const p = f.places[0];
  const both = p?.first && p?.second && p.apart < 0.5 ? `${p.first.name}${p.second.name !== p.first.name ? ` and ${p.second.name}` : ''}, ${(p.apart * 100).toFixed(1)} cm apart` : p?.first?.name;
  part.add(f.share > 0.004 ? 'fail' : 'warn', `flicker:${f.job.viewId}:${p?.first?.name ?? ''}`, `${f.job.viewId}: surfaces fight for the same place on ${pct(f.share)} of the picture (${f.blobs} areas), worst at ${p?.first ? `${at(p.first)}, ${p.first.distance} m away: ${both}` : 'an unknown place'}`, { rank: 42 + f.share * 1000, pictures: [fileOf(f.job)], box: p?.box, x: p?.first?.x, z: p?.first?.z });
}
part.numbers.flickerShare = flick.map((f) => Math.round(f.share * 1e5) / 1e5);
part.numbers.unsteadyShare = Math.max(0, ...flick.map((f) => Math.round(f.noise * 1e5) / 1e5));

const near = (f) => { const b = data.manifest.buildings.find((e) => Math.hypot(e.anchor[0] - f.x, e.anchor[2] - f.z) < 120 && e.footprint.some((p) => { let inside = false; const r = p.outer; for (let i = 0, j = r.length - 1; i < r.length; j = i++) if (r[i][1] > f.z !== r[j][1] > f.z && f.x < ((r[j][0] - r[i][0]) * (f.z - r[i][1])) / (r[j][1] - r[i][1]) + r[i][0]) inside = !inside; return inside; })); return b ? ` (${b.name ?? b.id})` : ''; };
const scene = merged();
if (scanFailed) part.add('fail', 'scene:gave-up', `the search for floating things did not finish: ${scanFailed}. ${scans.length} of the places were looked at`, { rank: 80 });
const shot = (f) => closeups.filter((c) => c.finding.name === f.name && c.finding.x === f.x && c.finding.z === f.z).map((c) => c.file);
if (scene) {
  part.numbers.scene = { parts: scene.things, triangles: scene.triangles, inTheAir: scene.inAir, floating: scene.floatCount, sunk: scene.sunkCount, buried: scene.buriedCount, gaps: scene.gapCount, inSimplifiedLevels: scene.simple.length, declaredFloating: scene.declared, scenery: scene.scenery, unreadable: scene.unreadable, scans: scans.length, ms: scene.ms };
  const describe = (f) => `${f.name}${f.instance !== null ? ` #${f.instance}` : ''}${near(f)}, ${f.size.join(' x ')} m`;
  // One line per building: what hangs there usually has one cause. Bars thinner than 5 cm are hardly visible: a warning.
  const groups = new Map();
  for (const f of scene.floats) { const k = near(f) || `${f.name}:${f.instance}:${f.x}:${f.z}`; groups.set(k, [...(groups.get(k) ?? []), f]); }
  const thin = (f) => [...f.size].sort((a, b) => a - b)[1] < 0.05 || /interior/i.test(f.name); // or behind glass
  const lines = [...groups.values()].map((g) => { const f = g.find((x) => !thin(x)) ?? g[0]; return { f, more: g.length - 1, small: thin(f) || (stands(f) && f.above < 0.3), pictures: g.flatMap(shot).slice(0, 3) }; });
  lines.slice(0, 20).forEach(({ f, more, small, pictures }) => part.add(small ? 'warn' : 'fail', `float:${f.name}:${Math.round(f.x)},${Math.round(f.z)}`, `${stands(f) ? `hangs ${f.above.toFixed(2)} m above what is under it, ${f.lift.toFixed(1)} m above the ground,` : `floating ${f.lift.toFixed(2)} m above the ground`} at ${at(f)}: ${describe(f)}${more ? `, and ${more} more piece${more > 1 ? 's' : ''} of this building` : ''}`, { rank: (stands(f) ? 62 : 70) + Math.min(9, Math.max(...f.size) / 4) - (small ? 30 : 0), pictures, x: f.x, z: f.z }));
  const rest = scene.floatCount - lines.slice(0, 20).reduce((n, l) => n + 1 + l.more, 0);
  if (rest > 0) part.add('fail', 'float:more', `${rest} more floating things`, { rank: 60 });
  scene.gaps.slice(0, 8).forEach((f) => part.add(f.gap > 0.4 ? 'fail' : 'warn', `gap:${f.name}:${Math.round(f.x)},${Math.round(f.z)}`, `a wall ends ${f.gap.toFixed(2)} m above the ground at ${at(f)}: ${describe(f)}`, { rank: 50 + f.gap, pictures: shot(f), x: f.x, z: f.z }));
  if (scene.sunkCount) part.add(scene.sunkCount > 20 ? 'fail' : 'warn', 'sunk', `${scene.sunkCount} things are sunk into the ground, worst ${scene.sunk.slice(0, 3).map((f) => `${f.name} at ${at(f)} by ${f.below.toFixed(2)} of ${f.size[1].toFixed(2)} m`).join('; ')}`, { rank: 45, pictures: scene.sunk.slice(0, 2).flatMap(shot) });
  if (scene.buriedCount) part.add('fail', 'buried', `${scene.buriedCount} things are completely under the ground, e.g. ${scene.buried.slice(0, 3).map((f) => `${f.name} at ${at(f)}`).join('; ')}`, { rank: 46, pictures: scene.buried.slice(0, 1).flatMap(shot) });
  if (scene.simple.length) part.add('warn', 'float:simplified', `${scene.simple.length} parts hang in the air in the simplified models shown from afar, largest ${scene.simple.slice(0, 3).map((f) => `${f.name}${near(f)} at ${at(f)}, ${f.size.join(' x ')} m, ${(f.above ?? f.lift).toFixed(2)} m above what is under it`).join('; ')}`, { rank: 12 });
  if (scene.unreadable) part.add('warn', 'scene:unreadable', `${scene.unreadable} meshes could not be read back (instances placed by their own shader?), so nothing is known about whether they float`, { rank: 24 });
  if (scene.simplified > 0) part.add('pass', 'scene:simplified', `looked through the scene from ${scans.length} places; from the best one ${scene.simplified} of ${scene.things} parts were shown simplified, because they are far away`);
  if (scene.truncated) part.add('warn', 'scene:truncated', 'the scene has more triangles than the floating check can hold; some meshes were not looked at', { rank: 25 });
  if (!scene.floatCount && !scene.gapCount && !scene.sunkCount && !scene.buriedCount && !scene.unreadable) part.add('pass', 'scene', `${scene.things} separate parts: none floats, none is sunk or buried`);
}
if (textures) {
  part.numbers.textures = { materials: textures.materials, textures: textures.textures, megabytes: textures.megabytes };
  for (const t of textures.bad) part.add('fail', `texture:${t.object}:${t.slot}`, `missing texture: ${t.object}, material ${t.material}, ${t.slot}: ${t.why}`, { rank: 62 });
  if (!textures.bad.length) part.add('pass', 'textures', `${textures.textures} textures in ${textures.materials} materials all have their picture (${textures.megabytes} MB on the GPU, estimated${textures.closed ? `; ${textures.closed} of them are only on the GPU any more, their size comes from the stream system` : ''})`);
}
const calls = results.map((r) => r.stats?.calls ?? 0);
const tris = results.map((r) => r.stats?.triangles ?? 0);
Object.assign(part.numbers, { pictures: results.length, maxDrawCalls: Math.max(...calls), maxTriangles: Math.max(...tris) });
if (!o.plant) {
  const heaviest = (list) => results[list.indexOf(Math.max(...list))];
  addBudget(part, 'drawCalls', part.numbers.maxDrawCalls, `draw calls in the heaviest picture, ${heaviest(calls).name}`, { more: { pictures: [heaviest(calls).file] } });
  addBudget(part, 'triangles', part.numbers.maxTriangles, `triangles in the heaviest picture, ${heaviest(tris).name}`, { more: { pictures: [heaviest(tris).file] } });
  if (textures) addBudget(part, 'textureMB', textures.megabytes, 'texture memory (estimated, MB)');
}

// ---------- sheets ----------

const bad = new Set(part.items.filter((i) => i.status === 'fail').flatMap((i) => i.pictures));
for (const r of results) if (bad.has(part.picture(r.file))) r.ok = false; // red frame on the sheet
const sheets = await contactSheets(results, join(o.out, o.plant ? 'views_planted.jpg' : 'views.jpg'), { columns: Math.min(3, times.length || 3), title: list.title ?? 'Fixed viewpoints' });
if (closeups.length) sheets.push(await contactSheet(closeups.map((c) => ({ file: c.file, label: `${c.finding.why}: ${c.finding.name.replace(/^models \/ model:/, '').replace(/ \/ lod\d( \/ .*)?$/, '')}`.slice(0, 62), note: at(c.finding), bad: true })), join(o.out, o.plant ? 'closeups_planted.jpg' : 'closeups.jpg'), { title: 'Close-ups of floating, sunk and badly based things' }));
writeFileSync(join(o.out, `${part.id}_shots.json`), JSON.stringify(results, null, 1));

// ---------- did the planted faults show up? ----------

if (o.plant) {
  const { faults = [], fine = [] } = planted ?? {};
  const findings = part.items.filter((i) => i.status !== 'pass');
  let caught = 0;
  for (const p of faults) {
    const hit = findings.find((i) => new RegExp(p.expect, 'i').test(i.text) && (!p.key || i.key.startsWith(p.key)));
    console.log(`  ${hit ? 'caught' : 'MISSED'}  ${p.what}${hit ? `  ->  ${hit.text.slice(0, 150)}` : ''}`);
    if (hit) caught++;
  }
  const wolf = fine.flatMap((name) => findings.filter((i) => new RegExp(`${name}\\b`).test(i.text)).map((i) => `${name}: ${i.text}`));
  for (const w of wolf) console.log(`  FALSE ALARM  ${w.slice(0, 200)}`);
  const good = faults.length > 0 && caught === faults.length && !wolf.length;
  const summary = `${caught} of ${faults.length} planted faults caught, ${wolf.length} false alarms on ${fine.length} things that are fine.`;
  part.numbers.selfTest = { caught, planted: faults.length, falseAlarms: wolf.length };
  part.finish({ checked: results.length, pictures: sheets.filter(existsSync), summary, quiet: true });
  console.log(`[${part.id}] ${good ? 'PASS' : 'FAIL'}  ${summary}`);
  process.exitCode = good ? 0 : 1;
} else {
  process.exitCode = part.finish({
    checked: results.length, pictures: sheets.filter(existsSync),
    summary: `${results.length} pictures, ${scene?.things ?? 0} parts of the scene checked for floating. At most ${part.numbers.maxDrawCalls} draw calls and ${(part.numbers.maxTriangles / 1000).toFixed(0)}k triangles. GPU ${part.numbers.gpuSeconds} s.`,
  });
}
