#!/usr/bin/env node
// Photograph the game from the fixed cameras in views.json, take two of the views apart into layers, and keep it all.
//
//   node tools/making-of/checkpoint.mjs "gray-boxes"               the project as it is right now
//   node tools/making-of/checkpoint.mjs "evening-one" --at 20:32   the project as it was then (or a commit of history.git)
//
//   --slot NAME[:id,id]  Also put the "same spot" pictures in this column of the strips: gray-boxes, laser-heights,
//                        facade, landmark or final. ":tower-hall-air" limits it to one place. Default: the label, if
//                        it is one of these.
//   --minutes N          How long to keep trying for the GPU. Default 25. It never queues: it asks for 12 s, then waits.
//   --camera "NAME=?pos=x,y,z&look=yaw,pitch"   Only this picture, from any place (repeat it for more). With --at it
//                        shows a fault that is long gone. Goes to making-of/moments/ and stays out of the timelapse.
//   --trial              Into .tmp/making-of/trial instead of the record. For trying out cameras.
//
// The subject is a snapshot from the shadow history, not the live folder: 25 agents are typing in that one, and a
// picture of half an edit is worth nothing. If the newest snapshot can't be built, the reason goes on record and the
// last one that can be built is photographed instead. No dev server: the snapshot is built once and served from inside
// this process, which ends with the last picture. The camera work is tools/qa/shots.mjs, one GPU turn for everything.
//
// Writes making-of/checkpoints/<date-time of the moment>_<label>/
//   views/<id>.png   passes/<id>/<layer>.png   same-spot/<id>.png and <id>_footprint.png   _sheet.jpg   checkpoint.json
import { spawn } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { snapshot } from './lib/history.mjs';
import { build, find, groundReader, serve, snapshots, unpack } from './lib/moment.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const args = process.argv.slice(2);
const flag = (f) => { const i = args.indexOf(f); return i >= 0 ? args.splice(i, 1).length > 0 : false; };
const value = (f, d) => { const i = args.indexOf(f); return i >= 0 ? args.splice(i, 2)[1] : d; };
const cameras = [];
for (let c; (c = value('--camera')) !== undefined;) {
  const m = /^([\w-]+)=(\?pos=[-\d.,]+&look=[-\d.,]+\S*)$/.exec(c);
  if (!m) { console.error('a camera looks like "NAME=?pos=x,y,z&look=yaw,pitch"'); process.exit(2); }
  cameras.push({ name: m[1], query: m[2] });
}
const at = value('--at'), slotArg = value('--slot'), minutes = Number(value('--minutes', 25)), trial = flag('--trial');
const label = args[0];
if (args.length !== 1 || !/^[\w .-]+$/.test(label) || !Number.isFinite(minutes)) {
  console.error('usage: node tools/making-of/checkpoint.mjs "<label>" [--at HH:MM|commit] [--slot gray-boxes|laser-heights|facade|landmark|final[:id,id]] [--camera "NAME=?pos=x,y,z&look=yaw,pitch"] [--minutes 25] [--trial]');
  process.exit(2);
}

const SLOTS = ['gray-boxes', 'laser-heights', 'facade', 'landmark', 'final']; // columns 3 to 7; 1 is the lidar, 2 the footprint
const PASSES = ['final', 'light', 'color', 'normals', 'depth', 'wireframe', 'footprint'];
const say = (...a) => console.log('[checkpoint]', ...a);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pad = (n) => String(n).padStart(2, '0');
const now = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`; };

// ---------- which moment ----------

const history = join(root, 'making-of/raw/history.git');
if (!at) {
  for (let i = 0; ; i++) {
    try { snapshot(root, history, `snapshot ${now()}`); break; } catch (e) {
      if (i === 4) { say(`no new snapshot (${e.message}); using the last one`); break; }
      await sleep(4000); // the watcher is taking one
    }
  }
}
const wanted = find(root, at);
if (!wanted) { console.error(`[checkpoint] there is no snapshot at or before "${at}"`); process.exit(2); }
const broken = [];
let moment = null, dir = '';
for (const s of snapshots(root).slice(snapshots(root).findIndex((x) => x.commit === wanted.commit))) {
  dir = unpack(root, s.commit);
  const why = build(root, dir);
  if (!why) { moment = s; break; }
  broken.push({ time: s.time, commit: s.commit, why });
  say(`${s.time} can't be built: ${why}`);
}
const stampOf = (t) => t.replace(/[-:]/g, '').replace(' ', '-');
const out = trial ? join(root, '.tmp/making-of/trial') : join(root, cameras.length ? 'making-of/moments' : 'making-of/checkpoints', `${stampOf((moment ?? wanted).time)}_${label.replace(/\s+/g, '-')}`);
if (trial) rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
const record = { label, wanted: wanted.time, moment: moment?.time ?? null, commit: moment?.commit ?? null, broken, taken: now(), pictures: [], missing: [], errors: [] };
const save = () => writeFileSync(join(out, 'checkpoint.json'), JSON.stringify(record, null, 1) + '\n');
if (!moment) { save(); say('no snapshot can be built. Recorded that; nothing to photograph.'); process.exit(1); }

// ---------- what to photograph ----------

const spec = JSON.parse(readFileSync(join(root, 'tools/making-of/views.json'), 'utf8'));
const ground = groundReader(dir);
const r2 = (n) => Math.round(n * 100) / 100;
const where = (v) => `?pos=${v.height === undefined ? `${v.x},${v.z}` : `${v.x},${r2(ground(v.x, v.z) + v.height)},${v.z}`}&look=${v.yaw},${v.pitch}&time=${spec.time}`;
const frame = (v, pass, file) => ({
  name: `${v.id}: ${pass}`, title: pass === 'final' ? v.title : `${v.title}, ${pass}`, file, view: v.query ?? where(v),
  eval: `(async () => { await import('/making-of.js'); return window.__passes.show('${pass}'); })()`,
});
const byId = new Map([...spec.views, ...spec.sameSpot].map((v) => [v.id, v]));
const list = cameras.length ? cameras.map(({ name, query }) => frame({ id: name, title: name, query: /[?&]time=/.test(query) ? query : `${query}&time=${spec.time}` }, 'final', `${name}.png`)) : [
  ...spec.views.map((v) => frame(v, 'final', `views/${v.id}.png`)),
  ...spec.passes.flatMap((id) => PASSES.map((p) => frame(byId.get(id), p, `passes/${id}/${p}.png`))),
  ...spec.sameSpot.flatMap((v) => [frame(v, 'final', `same-spot/${v.id}.png`), frame(v, 'footprint', `same-spot/${v.id}_footprint.png`)]),
];

// ---------- the pictures ----------

const site = await serve(root, dir);
say(`${moment.time} (${moment.commit.slice(0, 10)}) runs; ${list.length} pictures to take`);
const until = Date.now() + minutes * 60_000;
const scratch = join(root, '.tmp/making-of/shots');
mkdirSync(scratch, { recursive: true });

/** One GPU turn. Splits the list and tries again if it takes longer than a minute. */
async function take(part, name) {
  const listFile = join(scratch, `${name}.json`), report = join(scratch, `${name}.out.json`);
  writeFileSync(listFile, JSON.stringify({ shots: part }));
  rmSync(report, { force: true });
  for (;;) {
    const { status, stdout, stderr } = await run([join(root, 'tools/qa/shots.mjs'), listFile, '--base', site.url, '--out', out, '--json', report, '--quality', spec.quality, '--size', '1920x1080', '--allow-errors', '--timeout', '55000']);
    if (status === 75) {
      if (Date.now() > until) { record.missing.push(...part.map((s) => s.file)); record.errors.push(`the GPU was busy for ${minutes} minutes`); return; }
      await sleep(15_000);
      continue;
    }
    if (status === 124 && part.length > 1) {
      const half = Math.ceil(part.length / 2);
      await take(part.slice(0, half), `${name}a`);
      await take(part.slice(half), `${name}b`);
      return;
    }
    if (!existsSync(report)) {
      record.missing.push(...part.map((s) => s.file));
      record.errors.push(`shots.mjs ended with ${status}: ${(stderr || stdout).trim().split('\n').slice(-2).join(' | ')}`);
      return;
    }
    const { results, heldMs } = JSON.parse(readFileSync(report, 'utf8'));
    record.gpuSeconds = r2((record.gpuSeconds ?? 0) + heldMs / 1000);
    for (const [i, r] of results.entries()) {
      const file = part[i].file;
      if (!existsSync(join(out, file))) record.missing.push(file);
      else record.pictures.push({ file, title: part[i].title, view: part[i].view, moved: r.moved || undefined, layer: r.eval?.[0], calls: r.stats?.calls, triangles: r.stats?.triangles, geometries: r.stats?.geometries, textures: r.stats?.textures });
      for (const e of r.errors) record.errors.push(`${file}: ${e}`);
    }
    return;
  }
}

function run(argv) {
  return new Promise((done) => {
    const child = spawn(process.execPath, argv, { env: { ...process.env, LOCK_WAIT_MIN: '0.2' }, windowsHide: true });
    let stdout = '', stderr = '';
    child.stdout.on('data', (d) => { stdout += d; });
    child.stderr.on('data', (d) => { stderr += d; });
    child.on('close', (status) => done({ status, stdout, stderr }));
  });
}

const clean = (s) => s.replaceAll(site.url, '/').replaceAll(root, '').replaceAll(root.replace(/\\/g, '/'), '');
try {
  await take(list, 'checkpoint');
} finally {
  await site.close();
}
record.errors = [...new Set(record.errors.map(clean))];
save();

// ---------- a sheet to look at, and the strips ----------

const { contactSheet } = await import('../qa/shots.mjs');
await contactSheet(list.map((s) => ({ file: join(out, s.file), label: s.title })), join(out, '_sheet.jpg'), { columns: 4, width: 480, title: `${label}  ${moment.time}` });

const [slot, only] = (slotArg ?? (SLOTS.includes(label) ? label : '')).split(':');
if (slot && !SLOTS.includes(slot)) say(`"${slot}" is not a column of the strips (${SLOTS.join(', ')}); strips left as they are`);
else if (slot && !trial && !cameras.length) {
  for (const v of spec.sameSpot) {
    if (only && !only.split(',').includes(v.id)) continue;
    const to = join(root, 'making-of/same-spot', v.id), n = SLOTS.indexOf(slot) + 3;
    mkdirSync(to, { recursive: true });
    for (const [from, name] of [[`${v.id}_footprint.png`, '2_footprint.png'], [`${v.id}.png`, `${n}_${slot}.png`]]) {
      if (name.startsWith('2_') && existsSync(join(to, name)) && slot !== 'gray-boxes') continue;
      if (existsSync(join(out, 'same-spot', from))) copyFileSync(join(out, 'same-spot', from), join(to, name));
    }
  }
}
const bytes = record.pictures.reduce((a, p) => a + statSync(join(out, p.file)).size, 0);
say(`${record.pictures.length} pictures, ${(bytes / 2 ** 20).toFixed(0)} MB, GPU held ${record.gpuSeconds ?? 0} s${record.missing.length ? `; MISSING ${record.missing.length}: ${record.missing.slice(0, 4).join(', ')}` : ''}`);
for (const e of record.errors.slice(0, 6)) say(`error: ${e}`);
say(out.replace(root, '.').replace(/\\/g, '/'));
process.exit(record.missing.length ? 1 : 0);
