#!/usr/bin/env node
// The whole QA run in one command: build a snapshot of the game, check it from every side, write .tmp/qa/report.md.
//
//   node tools/qa/run.mjs                        everything
//   node tools/qa/run.mjs --only pictures,views  some parts; the report says which were left out
//   node tools/qa/run.mjs --skip code            everything but
//   node tools/qa/run.mjs --site DIR --out DIR   check a finished build instead of making one (the report goes into DIR)
//   node tools/qa/run.mjs --final                the last checks before a release, on the build in dist/ as it is
//                                                (--build: `npm run build` first; --site DIR: another one): the four contact sheets, the three browsers, the scripted player in the running
//                                                game, the map and the models against their sources. Report: .tmp/qa/final/report.md
//   node tools/qa/run.mjs --final --again a,b    run these parts once more, keep the folder's results of the others, write the report anew
//   --jobs N   parts without GPU that may run at once. Default: as many as the free memory allows, at most 4
//
// The build comes first and everything is checked on that one copy, so files that other agents save meanwhile change
// nothing. Then two queues run side by side: parts that need no GPU, several at a time, and those that open a browser on the
// 4090, one by one (--final: all at once). Each takes the GPU lock only while its browser is open. A part that crashes or checks nothing is never a pass.
// Exit code: 0 nothing failed, 1 something did, 2 usage.
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { freemem } from 'node:os';
import { join, relative, resolve, sep } from 'node:path';
import { run } from './lib/build.mjs';
import { root } from './lib/gpu.mjs';
import { readJson } from './lib/world.mjs';

const here = join(root, 'tools', 'qa');
const python = join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const js = (file) => [process.execPath, [join(here, file)]];
const PARTS = [
  { id: 'build', title: 'Production build', run: js('check-build.mjs') },
  { id: 'code', title: 'Types and unit tests', run: js('check-code.mjs'), alone: true },
  { id: 'views', title: 'Fixed viewpoints: where the cameras stand', run: js('check-views.mjs') },
  { id: 'player', title: 'Scripted player: whole campus, simulation in Node', run: js('player.mjs') },
  { id: 'source', title: 'Shipped map against OpenStreetMap and the lidar survey', run: [python, [join(here, 'compare_source.py')]] },
  { id: 'models', title: 'Hand-made models against footprints, lidar and budgets', run: js('check-models.mjs') },
  { id: 'facades', title: 'Generated buildings: loose storeys and walls in the air', run: js('check-facades.mjs') },
  { id: 'pictures', title: 'Fixed viewpoints and picture checks', run: js('check-pictures.mjs'), gpu: true },
  { id: 'sheets', title: 'The 12 fixed viewpoints: noon, golden hour, night; golden hour at high', run: js('sheets.mjs'), gpu: true, finalOnly: true },
  { id: 'cost', title: 'Draw calls, triangles and memory at medium, against the budgets', run: js('cost.mjs'), gpu: true, finalOnly: true },
  { id: 'player_browser', title: 'Scripted player in the real browser, compared with Node', run: js('player-browser.mjs'), gpu: true },
  { id: 'browsers', title: 'Production build in Chrome, Edge and Firefox', run: js('browsers.mjs'), gpu: true },
];

// ---------- arguments ----------

const SCRATCH = join(root, '.tmp', 'qa');
const FINAL = ['build', 'player_browser', 'browsers', 'sheets', 'cost', 'source', 'models'];
const argv = process.argv.slice(2);
const final = argv.includes('--final');
if (final) argv.splice(argv.indexOf('--final'), 1);
const release = final && argv.includes('--build'); // the real `npm run build`, into dist/
if (release) argv.splice(argv.indexOf('--build'), 1);
const o = { again: '', site: '', out: join(SCRATCH, final ? 'final/run' : 'run'), only: '', skip: '', jobs: 0, report: '' };
const usage = (m) => { console.error(`[qa] ${m}\nusage: node tools/qa/run.mjs [--only a,b | --again a,b] [--skip a,b] [--site DIR] [--out DIR] [--report FILE] [--jobs N] [--final [--build]]\nparts: ${PARTS.map((p) => p.id).join(', ')}`); process.exit(2); };
for (let i = 0; i < argv.length; i++) {
  const k = argv[i].replace(/^--/, '');
  if (!argv[i].startsWith('--') || !(k in o) || argv[i + 1] === undefined) usage(`don't understand "${argv[i]}"`);
  o[k] = k === 'jobs' ? Number(argv[++i]) : argv[++i];
}
const list = (s) => s.split(',').map((x) => x.trim()).filter(Boolean);
const again = Boolean(o.again); // run these parts, keep what the folder has of the others, write the report anew
if (again) o.only = o.again;
for (const id of [...list(o.only), ...list(o.skip)]) if (!PARTS.some((p) => p.id === id)) usage(`there is no part "${id}"`);
o.out = resolve(o.out);
const isDefault = o.out === join(SCRATCH, 'run');
if (final) o.report ||= join(o.out, '..', 'report.md');
o.report = resolve(o.report || (isDefault ? join(SCRATCH, 'report.md') : join(o.out, 'report.md')));
if (final && !o.site) o.site = join(root, 'dist');
if (release) mkdirSync(o.site, { recursive: true });
else if (o.site) { o.site = resolve(o.site); if (!existsSync(join(o.site, 'index.html'))) usage(`${o.site} is not a finished build: it has no index.html`); }
const chosen = PARTS.filter((p) => (o.only ? list(o.only).includes(p.id) : final ? FINAL.includes(p.id) : !p.finalOnly) && !list(o.skip).includes(p.id));
const dist = o.site || join(o.out, 'dist');
if (!again && !o.site && !chosen.some((p) => p.id === 'build') && chosen.some((p) => p.id !== 'code')) chosen.unshift(PARTS[0]); // the others need it

// ---------- a clean folder, one run at a time ----------

const flag = join(o.out, '.running');
if (existsSync(flag)) {
  const pid = Number(readFileSync(flag, 'utf8'));
  let alive = false;
  try { process.kill(pid, 0); alive = pid !== process.pid; } catch { /* left over */ }
  if (alive) usage(`another run (process ${pid}) is using ${o.out}. Give yours its own --out`);
}
const before = existsSync(join(o.out, 'summary.json')) ? readJson(join(o.out, 'summary.json')) : null;
if (existsSync(o.out) && !again) {
  if (!(o.out + sep).startsWith(SCRATCH + sep)) { if (readdirSync(o.out).length) usage(`${o.out} is not empty, and only folders under .tmp/qa/ are emptied`); }
  else for (const e of readdirSync(o.out)) if (join(o.out, e) !== dist) rmSync(join(o.out, e), { recursive: true, force: true });
}
mkdirSync(o.out, { recursive: true });
writeFileSync(flag, String(process.pid));
process.once('exit', () => rmSync(flag, { force: true }));

// ---------- running ----------

const t0 = Date.now();
const started = new Date();
const results = new Map();
const secs = (ms) => `${(ms / 1000).toFixed(ms < 9950 ? 1 : 0)} s`;
const WORD = { pass: 'pass', warn: 'pass, with warnings', fail: 'FAIL', notrun: 'NOT RUN' };

/** Run one part; whatever happens, there is a result. */
async function runPart(p, extra) {
  const file = join(o.out, `${p.id}.json`);
  rmSync(file, { force: true }); // --again: a part that crashes must not pass with its old result
  const [command, args] = p.run;
  // A part may wait a long time for its turn on the GPU; its own time limit starts when it has the lock.
  const r = await run(command, [...args, '--out', o.out, ...extra], { timeout: p.gpu ? 50 * 60_000 : 180_000 });
  writeFileSync(join(o.out, `${p.id}.log`), r.text);
  let res = null;
  try { res = readJson(file); } catch { /* no result file */ }
  const tail = r.text.trim().split('\n').slice(-3).join(' ').replace(/\s+/g, ' ').slice(0, 300);
  if (!res) {
    const waited = r.code === 75;
    res = { id: p.id, title: p.title, status: waited ? 'notrun' : 'fail', checked: 0, fails: waited ? 0 : 1, warns: 0, summary: waited ? 'Gave up waiting for the GPU.' : 'The check itself crashed.', seconds: Math.round(r.ms / 100) / 10, numbers: {}, pictures: [], items: waited ? [] : [{ status: 'fail', key: 'crash', text: `the check crashed (exit code ${r.code}${r.timedOut ? ', too slow' : ''}): ${tail}`, rank: 99, pictures: [] }] };
  } else if (r.code > 1 || r.timedOut) {
    res.items.unshift({ status: 'fail', key: 'crash', text: `the check ended with exit code ${r.code}: ${tail}`, rank: 99, pictures: [] });
    res.status = 'fail';
    res.fails++;
  }
  results.set(p.id, res);
  console.log(`[qa] ${WORD[res.status].padEnd(19)} ${p.id.padEnd(15)} ${res.checked} checked, ${res.fails} failed, ${res.warns} warnings, ${res.seconds} s${res.numbers?.gpuWaitSeconds > 1 ? ` + ${res.numbers.gpuWaitSeconds} s waiting for the GPU` : ''}`);
  return res;
}
const skipPart = (p, why) => results.set(p.id, { id: p.id, title: p.title, status: 'notrun', checked: 0, fails: 0, warns: 0, summary: why, seconds: 0, numbers: {}, pictures: [], items: [] });

const has = (id) => chosen.find((p) => p.id === id);
const jobs = o.jobs || Math.max(1, Math.min(4, Math.floor((freemem() / 2 ** 30 - 2) / 0.7)));
console.log(`[qa] ${chosen.length} parts, up to ${jobs} at once without the GPU (${(freemem() / 2 ** 30).toFixed(1)} GB of memory free). Results: ${o.out}`);

const code = has('code') ? runPart(has('code'), []) : null; // doesn't need the build
if (release) {
  const r = await run(process.platform === 'win32' ? 'cmd.exe' : 'sh', process.platform === 'win32' ? ['/d', '/s', '/c', 'npm run build'] : ['-c', 'npm run build'], { timeout: 900_000 });
  writeFileSync(join(o.out, 'npm-run-build.log'), r.text);
  if (r.code) { console.error(`[qa] npm run build failed (exit code ${r.code}), nothing was checked:\n${r.text.trim().split('\n').slice(-15).join('\n')}`); process.exit(1); }
  console.log(`[qa] npm run build: ${secs(r.ms)}`);
}
let where = ['--site', dist];
let site = true;
if (has('build')) {
  const b = await runPart(has('build'), o.site ? ['--site', o.site] : []);
  if (!o.site && b.items.some((i) => i.key === 'build' && i.status === 'fail')) { // data can still be checked, the game can't
    where = [];
    site = false;
  }
}
const queue = chosen.filter((p) => !p.gpu && !['build', 'code'].includes(p.id));
const cpu = Array.from({ length: jobs }, async () => { for (let p = queue.shift(); p; p = queue.shift()) await runPart(p, where); });
const browse = async () => {
  const one = (p) => (site ? runPart(p, where) : skipPart(p, 'The production build failed, so there is no game to open.'));
  if (final) await Promise.all(chosen.filter((c) => c.gpu).map(one)); // the GPU lock lets up to three in
  else for (const p of chosen.filter((c) => c.gpu)) await one(p);
};
await Promise.all([code, ...cpu, browse()]);

// A part may have started another one (player_browser does, when the game has walls the files don't know).
for (const f of readdirSync(o.out).filter((f) => /^[a-z_]+\.json$/.test(f))) {
  const r = readJson(join(o.out, f));
  if (r?.id && r.status && r.items && !results.has(r.id)) results.set(r.id, r);
}

// ---------- the report ----------

const order = [...PARTS.map((p) => p.id), ...[...results.keys()].filter((id) => !PARTS.some((p) => p.id === id))];
const parts = order.filter((id) => results.has(id)).map((id) => results.get(id));
const left = PARTS.filter((p) => !results.has(p.id) && (!final || FINAL.includes(p.id)));
const findings = parts.flatMap((r) => r.items.filter((i) => i.status !== 'pass').map((i) => ({ ...i, part: r.id }))).sort((a, b) => (b.status === 'fail') - (a.status === 'fail') || b.rank - a.rank);
const fails = findings.filter((f) => f.status === 'fail');
const warns = findings.filter((f) => f.status === 'warn');
const failing = parts.filter((r) => r.status === 'fail');
const notrun = parts.filter((r) => r.status === 'notrun');
const time = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
const link = (p) => encodeURI(relative(join(o.report, '..'), resolve(o.out, p)).replace(/\\/g, '/'));
const md = (t) => String(t).replace(/[|<>*`]|\b_|_\b(?!\w)/g, (c) => ({ '|': '\\|', '<': '&lt;', '>': '&gt;' })[c] ?? `\\${c}`).replace(/\s*\n\s*/g, ' ');
const pics = (i) => (i.pictures ?? []).slice(0, 3).map((p, k, a) => ` [picture${a.length > 1 ? ` ${k + 1}` : ''}](${link(p)})`).join('');
const sum = (key) => parts.reduce((a, r) => a + (r.numbers?.[key] ?? 0), 0);

const L = [];
const verdict = failing.length ? `FAIL: ${failing.length} of ${parts.length} parts` : notrun.length ? `INCOMPLETE: ${notrun.length} of ${parts.length} parts did not run` : `PASS: all ${parts.length} parts${warns.length ? `, ${warns.length} warnings` : ''}`;
L.push(`# QA report: ${verdict}`, '');
L.push(`${time(started)}. Took ${secs(Date.now() - t0)}, of which ${sum('gpuSeconds').toFixed(0)} s held the GPU${sum('gpuWaitSeconds') > 1 ? ` and ${sum('gpuWaitSeconds').toFixed(0)} s waited for it` : ''}. ` +
  (release ? 'Checked: `npm run build` of the state at that time, behind `vite preview`.' : o.site ? `Checked: the finished build${final ? ` of ${time(statSync(join(o.site, 'index.html')).mtime)}` : ''} in \`${relative(root, o.site).replace(/\\/g, '/')}\`.` : site && results.get('build') ? `Checked: a production build of the sources and data as they were at that time (${results.get('build').numbers.files} files, ${results.get('build').numbers.totalMB} MB).` : 'Checked: `public/` and the sources; the build failed or was left out.'), '');
L.push('| Part | Result | Checked | Failed | Warnings | Time |', '|---|---|---:|---:|---:|---:|');
for (const r of parts) L.push(`| ${md(r.title)} (\`${r.id}\`) | ${r.status === 'fail' || r.status === 'notrun' ? `**${WORD[r.status]}**` : WORD[r.status]} | ${r.checked.toLocaleString('en-US')} | ${r.fails} | ${r.warns} | ${r.seconds} s |`);
for (const p of left) L.push(`| ${md(p.title)} (\`${p.id}\`) | **LEFT OUT** | 0 | | | |`);

const table = results.get('source')?.numbers?.table;
if (table?.length) {
  const three = (v) => (v ? v.map((x) => x.toFixed(2)).join(' / ') : '');
  L.push('', '## Positions and heights against OpenStreetMap and the lidar survey', '', 'In meters: typical / 90% are better than / worst.', '',
    '| | Buildings | Outline off | Roof shape off | Height off | Height within 1 m |', '|---|---:|---:|---:|---:|---:|');
  for (const t of table) L.push(`| ${md(t.group)} | ${t.buildings} | ${three(t.outline)} | ${three(t.fit)} | ${three(t.height)} | ${t.within1}% of ${t.measured} |`);
}
const cost = results.get('cost')?.numbers?.cost;
if (cost?.length) {
  const NAME = { calls: 'Draw calls, heaviest frame', triangles: 'Triangles, heaviest frame', textureMB: 'Textures, MB', geometryMB: 'Geometry, MB' };
  L.push('', '## Cost at medium (measured, all passes)', '', '| | Worst | Where | Limit |', '|---|---:|---|---:|');
  for (const c of cost) L.push(`| ${NAME[c.key]} | ${c.worst.toLocaleString('en-US')} | ${md(c.at)} | ${c.limit.toLocaleString('en-US')} |`);
}
L.push('', `## Failures, worst first (${fails.length})`, '');
if (!fails.length) L.push(notrun.length ? 'None in the parts that ran.' : 'None.');
fails.forEach((f, i) => L.push(`${i + 1}. ${md(f.text)}${pics(f)} (\`${f.part}\`)`));
L.push('', `## Warnings, worst first (${warns.length})`, '');
if (!warns.length) L.push('None.');
warns.forEach((f, i) => L.push(`${i + 1}. ${md(f.text)}${pics(f)} (\`${f.part}\`)`));

if (before) {
  const id = (f) => `${f.part}/${f.key}`;
  const had = new Map(before.findings.map((f) => [id(f), f]));
  const now = new Map(findings.map((f) => [id(f), f]));
  const ran = new Set(parts.filter((r) => r.status !== 'notrun').map((r) => r.id));
  const fresh = findings.filter((f) => !had.has(id(f)) && before.parts.some((r) => r.id === f.part && r.status !== 'notrun'));
  const gone = before.findings.filter((f) => !now.has(id(f)) && ran.has(f.part));
  L.push('', `## Changed since the last run (${before.time})`, '');
  if (!fresh.length && !gone.length) L.push('The same findings as last time.');
  for (const f of fresh.slice(0, 15)) L.push(`- new: ${md(f.text)}`);
  if (fresh.length > 15) L.push(`- new: ${fresh.length - 15} more`);
  for (const f of gone.slice(0, 15)) L.push(`- gone: ${md(f.text)}`);
  if (gone.length > 15) L.push(`- gone: ${gone.length - 15} more`);
}

const budget = parts.flatMap((r) => Object.entries(r.numbers ?? {}).filter(([k]) => k.startsWith('budget_')).map(([k, v]) => ({ key: k.slice(7), ...v })));
if (budget.length) {
  const NAME = { drawCalls: 'Draw calls, heaviest fixed view', triangles: 'Triangles, heaviest fixed view', textureMB: 'Texture memory, MB (estimated)', beforeWalkMB: 'Download before the player can move, MB', totalMB: 'Download of the whole site, MB' };
  L.push('', '## Budgets (medium quality, `tools/assets/budgets.json`)', '', '| | Now | Limit | Used |', '|---|---:|---:|---:|');
  for (const b of budget) L.push(`| ${NAME[b.key] ?? b.key} | ${b.value.toLocaleString('en-US')} | ${b.limit.toLocaleString('en-US')} | ${Math.round((b.value / b.limit) * 100)}% |`);
}

L.push('', '## Pictures', '');
for (const r of parts) for (const p of r.pictures ?? []) L.push(`- [${p}](${link(p)}) (\`${r.id}\`)`);
if (existsSync(join(o.out, 'views'))) L.push(`- all fixed views in full size: [views/](${link('views')}/)`);

L.push('', '## What this run says nothing about', '');
for (const t of parts.flatMap((r) => r.notTested ?? [])) L.push(`- ${md(t)}`);
if (!parts.some((r) => r.id === 'browsers' && r.status !== 'notrun')) L.push('- Safari, Edge and Firefox: the browser part did not run');
L.push('- Frame rate: this PC has an RTX 4090, so only draw calls, triangles and megabytes are reported', '- Whether it looks real or like San José State: a person or the critic has to open the pictures', '- Places far from the 12 fixed viewpoints, for z-fighting, black or blown-out areas. Floating, sunk and missing things are searched everywhere');
const self = join(SCRATCH, 'selftest.json');
if (existsSync(self)) { const s = readJson(self); L.push('', `Can the checks be trusted? Self-test of ${s.time}: ${s.caught} of ${s.planted} planted faults caught, ${s.falseAlarms} false alarms (\`node tools/qa/selftest.mjs\`).`); }

L.push('', '## Every item', '');
for (const r of parts) {
  L.push(`<details><summary>${md(r.title)}: ${WORD[r.status]}, ${r.items.length} items</summary>`, '', md(r.summary), '');
  for (const i of r.items) L.push(`- ${{ pass: 'PASS', warn: 'warn', fail: '**FAIL**' }[i.status]} ${md(i.text)}${pics(i)}`);
  L.push('', '</details>', '');
}
mkdirSync(join(o.report, '..'), { recursive: true });
writeFileSync(o.report, L.join('\n') + '\n');
writeFileSync(join(o.out, 'summary.json'), JSON.stringify({ time: time(started), verdict, site: o.site || null, parts: parts.map(({ items, ...r }) => r), findings }, null, 1));

console.log(`\n[qa] ${verdict}. ${fails.length} failures, ${warns.length} warnings in ${secs(Date.now() - t0)}`);
for (const f of fails.slice(0, 12)) console.log(`  FAIL  ${f.text.slice(0, 220)}`);
if (fails.length > 12) console.log(`  ... ${fails.length - 12} more`);
console.log(`[qa] report: ${o.report}`);
process.exitCode = fails.length || failing.length || notrun.length ? 1 : 0;
