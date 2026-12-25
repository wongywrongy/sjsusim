#!/usr/bin/env node
// Does the QA run catch what it should? Plants known faults in a copy of the finished build and runs the same command on it.
//   node tools/qa/selftest.mjs          about two minutes, plus waiting for the GPU
//   node tools/qa/selftest.mjs --quick  only the faulty copy, not the detector tests of the picture and player checks
// 1. The clean side is the last full run (.tmp/qa/run). It is made anew if there is none, or if a check changed since.
// 2. Its build is copied to .tmp/qa/fault/dist and gets the faults in `FAULTS`, and next to them things that are fine.
// 3. `node tools/qa/run.mjs --site <copy>` writes .tmp/qa/fault/report.md. Caught = a failure that the clean run did not
//    have and that names the planted thing. A warning is not enough, and neither is a report that is red anyway.
// 4. check-pictures.mjs --plant and player.mjs --plant test the detectors that need no copy.
// Result: .tmp/qa/selftest.json, quoted by the next report. Exit code 0 = all caught and no false alarm.
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { run } from './lib/build.mjs';
import { root } from './lib/gpu.mjs';
import { loadWorld, readJson } from './lib/world.mjs';

const quick = process.argv.includes('--quick');
const SCRATCH = join(root, '.tmp', 'qa');
const clean = join(SCRATCH, 'run');
const fault = join(SCRATCH, 'fault');
const site = join(fault, 'dist');
const tool = (f) => join(root, 'tools', 'qa', f);
const say = (t) => console.log(`[selftest] ${t}`);

// ---------- 1. the clean side ----------

const newest = (dir) => Math.max(...readdirSync(dir, { withFileTypes: true }).filter((e) => e.name !== '__pycache__' && !/\.md$|^selftest/.test(e.name)).map((e) => (e.isDirectory() ? newest(join(dir, e.name)) : statSync(join(dir, e.name)).mtimeMs)));
const summary = join(clean, 'summary.json');
const usable = () => {
  if (!existsSync(summary) || !existsSync(join(clean, 'dist', 'index.html'))) return 'there is no clean run yet';
  if (statSync(summary).mtimeMs < newest(join(root, 'tools', 'qa'))) return 'a check changed since the last clean run';
  const s = readJson(summary);
  if (s.site) return 'the last run was of another build';
  return ['source', 'models', 'pictures', 'player', 'player_browser', 'browsers'].every((id) => s.parts.some((p) => p.id === id && p.status !== 'notrun')) ? '' : 'the last run left parts out';
};
const why = usable();
if (why) {
  say(`${why}: running it first`);
  const r = await run(process.execPath, [tool('run.mjs')], { timeout: 60 * 60_000, onLine: (d) => process.stdout.write(d) });
  if (!existsSync(summary) || usable()) { console.error(`[selftest] no usable clean run: ${usable() || r.text.slice(-300)}`); process.exit(1); }
}
const before = readJson(summary);

// ---------- 2. the faulty copy ----------

rmSync(fault, { recursive: true, force: true });
mkdirSync(fault, { recursive: true });
cpSync(join(clean, 'dist'), site, { recursive: true });
const world = await loadWorld(site);
const manifest = readJson(join(site, 'data', 'manifest.json'));
const props = readJson(join(site, 'data', 'props.json'));
const byId = (id) => manifest.buildings.find((b) => b.id === id);
const ground = (x, z) => world.heightfield.heightAt(x, z);
const io = new NodeIO();
const planted3d = [];

/** A GLB with one mesh. `positions` and `normals` are flat arrays in meters around the origin of the file. */
async function writeGlb(path, { positions, normals, indices }, color, name, far = false) {
  const doc = new Document();
  const buffer = doc.createBuffer();
  const attr = (a) => doc.createAccessor().setType('VEC3').setArray(new Float32Array(a)).setBuffer(buffer);
  const material = doc.createMaterial(name).setBaseColorFactor([...color, 1]).setRoughnessFactor(0.9).setMetallicFactor(0);
  const prim = doc.createPrimitive().setAttribute('POSITION', attr(positions)).setAttribute('NORMAL', attr(normals)).setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint32Array(indices)).setBuffer(buffer)).setMaterial(material);
  doc.createScene().addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(prim)));
  mkdirSync(join(site, path, '..'), { recursive: true });
  const bytes = await io.writeBinary(doc);
  for (const p of far ? [path, path.replace('.glb', '_lod1.glb')] : [path]) { writeFileSync(join(site, p), bytes); planted3d.push(p); }
}
const { MeshBuilder, entryVolumes, extrudePolygon } = world.extrude;
const cube = (s) => {
  const b = new MeshBuilder();
  extrudePolygon(b, { outer: [[-s / 2, -s / 2], [-s / 2, s / 2], [s / 2, s / 2], [s / 2, -s / 2]] }, 0, s, [1, 1, 1], [1, 1, 1], true);
  return b;
};
/** The building the map describes, as a hand-made model would be delivered: around its anchor. `off` moves it. */
const ownShape = (e, [dx, dz] = [0, 0]) => {
  const b = new MeshBuilder();
  for (const v of entryVolumes(e)) extrudePolygon(b, v.polygon, v.y0, v.y1, [1, 1, 1], [1, 1, 1], v.floating);
  for (let i = 0; i < b.positions.length; i += 3) { b.positions[i] += dx - e.anchor[0]; b.positions[i + 1] -= e.anchor[1]; b.positions[i + 2] += dz - e.anchor[2]; }
  return b;
};

// The three faults of the brief.
const boxAt = [-30, 24]; // on Tower Lawn, in front of the first fixed viewpoint
await writeGlb('models/qa_floating_box.glb', cube(2), [0.8, 0.1, 0.1], 'qa floating box');
props.push({ id: 'qa_floating_box', name: 'QA floating box', path: 'models/qa_floating_box.glb', x: boxAt[0], z: boxAt[1], y: Math.round((ground(...boxAt) + 2.5) * 100) / 100 });
const moved = byId('w411542659'); // Robert D. Clark Hall
const [mx, mz] = [3, 4];
const shift = (ring) => ring.map(([x, z]) => [Math.round((x + mx) * 100) / 100, Math.round((z + mz) * 100) / 100]);
const shiftPolygon = (p) => ({ ...p, outer: shift(p.outer), ...(p.holes ? { holes: p.holes.map(shift) } : {}) });
moved.footprint = moved.footprint.map(shiftPolygon);
moved.anchor = [moved.anchor[0] + mx, moved.anchor[1], moved.anchor[2] + mz].map((v) => Math.round(v * 100) / 100);
if (moved.parts) moved.parts = moved.parts.map((p) => ({ ...p, footprint: shiftPolygon(p.footprint) }));
if (moved.collision.type === 'polygons') moved.collision.polygons = moved.collision.polygons.map(shift);
const html = join(site, 'index.html');
writeFileSync(html, readFileSync(html, 'utf8').replace('</head>', "<script>console.error('planted console error')</script></head>"));

// More that has to be caught: models are where most of the work of this project happens.
const wrong = byId('w25774647'); // Dwight Bentel Hall
await writeGlb('models/qa_shifted_model.glb', ownShape(wrong, [5, 0]), [0.7, 0.7, 0.6], 'qa shifted model');
wrong.model = { path: 'models/qa_shifted_model.glb' };
props.push({ id: 'qa_lost_prop', name: 'QA lost prop', path: 'models/qa_not_there.glb', x: -36, z: 12 });
// And what is fine must stay quiet.
const right = byId('w25774774'); // Administration Building
await writeGlb('models/qa_right_model.glb', ownShape(right), [0.7, 0.7, 0.6], 'qa right model', true);
right.model = { path: 'models/qa_right_model.glb', lod1Path: 'models/qa_right_model_lod1.glb' };
await writeGlb('models/qa_grounded_box.glb', cube(1), [0.1, 0.6, 0.1], 'qa grounded box', true);
props.push({ id: 'qa_grounded_box', name: 'QA grounded box', path: 'models/qa_grounded_box.glb', lod1Path: 'models/qa_grounded_box_lod1.glb', x: -36, z: 22 });

writeFileSync(join(site, 'data', 'manifest.json'), JSON.stringify(manifest));
writeFileSync(join(site, 'data', 'props.json'), JSON.stringify(props));
// Keep the list of files right, so that nothing is caught by accident.
const indexFile = join(site, 'asset-index.json');
const index = readJson(indexFile);
for (const p of ['data/manifest.json', 'data/props.json', ...planted3d]) index[p] = statSync(join(site, p)).size;
writeFileSync(indexFile, JSON.stringify(index));

const FAULTS = [
  { what: 'a box floating 2.5 m above Tower Lawn', how: 'a GLB and an entry in props.json', expect: /floating .*qa_floating_box|floating .*qa floating box/i, asked: true },
  { what: 'Clark Hall moved by 5 m (3 m east, 4 m south)', how: 'its outlines in manifest.json', expect: /Clark Hall: outline is .*moved 5\.00 m: \+3\.00 east, \+4\.00 south/, asked: true },
  { what: 'a console error', how: 'a script in index.html', expect: /planted console error/, asked: true },
  { what: 'a hand-made model 5 m off its footprint', how: 'Dwight Bentel Hall as a GLB', expect: /Dwight Bentel Hall.*stands 5\.0 m off its footprint: it fits best 5\.0 m west/ },
  { what: 'a prop whose file is missing', how: 'an entry in props.json', expect: /qa_lost_prop|qa_not_there/ },
];
const FINE = [
  { what: 'a hand-made model that sits right', name: /Administration Building|qa_right_model|w25774774/ },
  { what: 'a box standing on the lawn', name: /qa_grounded_box|qa grounded box/i },
];

// ---------- 3. the same command on the faulty copy ----------

say(`planted ${FAULTS.length} faults and ${FINE.length} things that are fine in ${site}`);
const r = await run(process.execPath, [tool('run.mjs'), '--site', site, '--out', join(fault, 'run'), '--report', join(fault, 'report.md'), '--skip', 'code'], { timeout: 60 * 60_000, onLine: (d) => process.stdout.write(d) });
const after = existsSync(join(fault, 'run', 'summary.json')) ? readJson(join(fault, 'run', 'summary.json')) : null;
if (!after) { console.error(`[selftest] the run on the faulty copy left no result: ${r.text.slice(-400)}`); process.exit(1); }

const seen = new Set(before.findings.map((f) => `${f.part}/${f.key}/${f.status}`));
const fresh = after.findings.filter((f) => !seen.has(`${f.part}/${f.key}/${f.status}`));
const rows = [];
for (const f of FAULTS) {
  const hits = fresh.filter((x) => x.status === 'fail' && f.expect.test(x.text));
  const clearBefore = !before.findings.some((x) => f.expect.test(x.text));
  rows.push({ what: f.what, how: f.how, asked: Boolean(f.asked), caught: hits.length > 0 && clearBefore, by: [...new Set(hits.map((x) => x.part))], says: hits[0]?.text ?? null });
}
const alarms = FINE.map((f) => ({ what: f.what, said: after.findings.filter((x) => f.name.test(x.text) && !before.findings.some((y) => y.part === x.part && y.key === x.key)).map((x) => `${x.part}: ${x.text}`) }));

// ---------- 4. the detectors that are tested in the running page and in the simulation ----------

const extra = [];
if (!quick) {
  const out = join(fault, 'plants');
  for (const [id, file, args] of [['player_planted', 'player.mjs', ['--plant']], ['pictures_planted', 'check-pictures.mjs', ['--plant', '--site', join(clean, 'dist')]]]) {
    const p = await run(process.execPath, [tool(file), ...args, '--out', out], { timeout: 60 * 60_000 });
    const res = existsSync(join(out, `${id}.json`)) ? readJson(join(out, `${id}.json`)) : null;
    const s = res?.numbers.selfTest ?? { caught: 0, planted: 0 };
    const lines = p.text.split('\n').map((l) => l.trim());
    extra.push({ id, ok: p.code === 0 && s.planted > 0 && s.caught === s.planted && !s.falseAlarms, caught: s.caught, planted: s.planted, falseAlarms: s.falseAlarms ?? 0, caughtThese: lines.filter((l) => l.startsWith('caught')).map((l) => l.replace(/^caught\s+/, '')), trouble: s.planted ? lines.filter((l) => /^(MISSED|FALSE ALARM)/.test(l)) : [p.text.trim().slice(-300)] });
  }
}

// ---------- the verdict ----------

const total = (key) => extra.reduce((a, e) => a + e[key], 0);
const planted = rows.length + total('planted');
const caught = rows.filter((x) => x.caught).length + total('caught');
const falseAlarms = alarms.filter((x) => x.said.length).length + total('falseAlarms');
const t = new Date();
const time = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')} ${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}`;
const explained = (x) => FAULTS.some((f) => f.expect.test(x.text)) || /qa_|qa |planted|Clark Hall|w411542659|clark_hall|Dwight Bentel|w25774647/i.test(x.text);
const others = fresh.filter((x) => !explained(x)).map((x) => `${x.status} ${x.part}: ${x.text}`);
writeFileSync(join(SCRATCH, 'selftest.json'), JSON.stringify({ time, planted, caught, falseAlarms, faults: rows, fine: alarms, detectors: extra, alsoNew: others, clean: before.time, report: join(fault, 'report.md') }, null, 1));

console.log('');
for (const x of rows) say(`${x.caught ? 'caught ' : 'MISSED '} ${x.what} (${x.how})${x.caught ? `, by ${x.by.join(', ')}: "${x.says.slice(0, 170)}"` : ''}`);
for (const x of alarms) say(`${x.said.length ? 'FALSE ALARM' : 'quiet  '} ${x.what}${x.said.length ? `: ${x.said.join(' | ').slice(0, 300)}` : ''}`);
for (const e of extra) say(`${e.ok ? 'caught ' : 'PROBLEM'} ${e.id}: ${e.caught} of ${e.planted} faults, ${e.falseAlarms} false alarms. ${(e.ok ? e.caughtThese.map((l) => l.split('  ->')[0]) : e.trouble).join('; ').slice(0, 500)}`);
if (others.length) say(`also new in the faulty copy, look whether they follow from the faults: ${others.slice(0, 6).join(' | ').slice(0, 700)}`);
say(`${caught} of ${planted} planted faults caught, ${falseAlarms} false alarms. Report of the faulty copy: ${join(fault, 'report.md')}`);
process.exitCode = caught === planted && !falseAlarms && extra.every((e) => e.ok) ? 0 : 1;
