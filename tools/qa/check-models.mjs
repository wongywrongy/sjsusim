#!/usr/bin/env node
// Hand-made models against the map: does each GLB sit on its footprint, is it as tall as the lidar says, are the walls
// you see the walls you bump into, does any part of it hang in the air, does it stay inside its budget, are its textures
// there?
//   node tools/qa/check-models.mjs [--pub DIR] [--out DIR] [--only tower_hall]
// Checks every building with `model.path`, every prop, and every other GLB under models/. A landmark GLB that is not in
// the manifest yet is compared with the building it is meant for, so its author can use this before the lead adds the
// override: blender/landmarks/<name>/override.json counts if there is one, else the file name decides.
import { existsSync, readdirSync } from 'node:fs';
import { basename, join, matchesGlob, relative } from 'node:path';
import sharp from 'sharp';
import { bestShift, heightRaster, placeTriangles, readGlb } from './lib/glb.mjs';
import { lidar } from './lib/npy.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { root } from './lib/gpu.mjs';
import { scanTriangles } from './lib/scan.mjs';
import { distToLine, inFootprint, inRing, loadWorld, readJson } from './lib/world.mjs';

const o = partArgs({ only: '' });
const part = startPart('models', 'Hand-made models against footprints, lidar and budgets', o.out);
const data = await loadWorld(o.pub);
const survey = lidar();
const MB = 1024 * 1024;
const f1 = (v) => (Math.abs(v) < 0.05 ? '0.0' : v.toFixed(1));
const signed = (v) => `${v >= 0 ? '+' : ''}${f1(v)}`;

// Which building a landmark file is for, if neither the manifest nor its author says so.
const MEANT_FOR = [
  [/^tower_hall/, ['w25774628']], [/^king_library_canopy/, ['w973338176']], [/^king_library/, ['w25774796']], [/^student_union/, ['w25774831']], [/^event_center/, ['w25774723']], [/^clark_hall/, ['w411542659']],
  [/^campus_village_?a/, ['w25774741']], [/^campus_village_?b/, ['w25774742']], [/^campus_village_?c/, ['w25774740']], [/^campus_village_?2/, ['w594034896']],
];

// Limits per file: tools/assets/budgets.json, first match wins. Without it, the numbers for landmarks in CLAUDE.md.
const budgets = join(root, 'tools/assets/budgets.json');
const LIMITS = (existsSync(budgets) ? readJson(budgets).files?.models : null) ?? [{ match: 'models/landmarks/*_lod1.glb', triangles: 15_000, bytesMB: 2 }, { match: 'models/landmarks/*.glb', triangles: 200_000, bytesMB: 6 }];

const byId = new Map(data.manifest.buildings.map((b) => [b.id, b]));
const files = [];
const walk = (dir) => {
  if (existsSync(dir)) for (const e of readdirSync(dir, { withFileTypes: true })) e.isDirectory() ? walk(join(dir, e.name)) : /\.glb$/i.test(e.name) && files.push(join(dir, e.name));
};
walk(join(o.pub, 'models'));
const rel = (f) => relative(o.pub, f).replace(/\\/g, '/');

/** Everything to look at: { file, entry | prop | null, placed, lod1 }. */
const jobs = [];
const known = new Set();
const push = (path, job) => { const file = join(o.pub, path); if (!known.has(file)) { known.add(file); jobs.push({ file, ...job }); } };
const placeOf = (b) => ({ x: b.anchor[0], y: b.anchor[1], z: b.anchor[2], rotationYDeg: b.model?.rotationYDeg ?? 0, scale: b.model?.scale ?? 1 });
const pushEntry = (b, placed) => {
  push(b.model.path, { entry: b, place: placeOf(b), placed });
  if (b.model.lod1Path) push(b.model.lod1Path, { entry: b, place: placeOf(b), placed, lod1: true });
};
for (const b of data.manifest.buildings) if (b.model?.path) pushEntry(b, true);
for (const p of data.props) {
  const place = { x: p.x, y: p.y ?? data.world.groundAt(p.x, p.z), z: p.z, rotationYDeg: p.rotationYDeg ?? 0, scale: 1 };
  push(p.path, { prop: p, place, placed: true });
  if (p.lod1Path) push(p.lod1Path, { prop: p, place, placed: true, lod1: true });
}
// Authors hand over an override.json next to their build.py, in the format of data/overrides/buildings.json. Until the lead
// takes it over, the model is judged as if he had: right building, right collision outline.
const merge = (a, b) => (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b) ? Object.fromEntries([...new Set([...Object.keys(a), ...Object.keys(b)])].map((k) => [k, k in b ? merge(a[k], b[k]) : a[k]])) : b);
const authors = join(root, 'blender', 'landmarks');
for (const e of existsSync(authors) ? readdirSync(authors, { withFileTypes: true }) : []) {
  const file = join(authors, e.name, 'override.json');
  if (!e.isDirectory() || !existsSync(file)) continue;
  try {
    for (const [id, change] of Object.entries(readJson(file))) {
      const b = byId.get(id);
      if (b && change?.model?.path && !b.model?.path && existsSync(join(o.pub, change.model.path))) pushEntry(merge(b, change), false);
    }
  } catch (err) {
    part.add('warn', `override:${e.name}`, `${relative(root, file).replace(/\\/g, '/')} can't be read: ${String(err.message).slice(0, 120)}`, { rank: 14 });
  }
}
for (const file of files) {
  if (known.has(file)) continue;
  const name = basename(file, '.glb').toLowerCase();
  const hit = /landmarks/.test(rel(file)) ? MEANT_FOR.find(([re]) => re.test(name)) : null;
  const b = byId.get(hit?.[1][0]) ?? null;
  jobs.push({ file, entry: b, place: b ? placeOf(b) : null, placed: false, lod1: /lod[1-9]/.test(name) });
}
for (const m of data.missing) part.add('fail', `missing:${m.slice(0, 60)}`, m.replace(/^\[models\] /, ''), { rank: 90 });

// A model nobody has placed yet is work in progress: it can't break the game, so it warns. Ask for it with --only and it
// is judged like the finished thing.
const add = part.add;
const report = (job, status, key, text, more = {}) => add(status === 'fail' && !job.placed && !o.only ? 'warn' : status, key, text, job.placed || o.only ? more : { ...more, rank: Math.min(15, (more.rank ?? 0) / 6) });

const wanted = o.only ? jobs.filter((j) => rel(j.file).toLowerCase().includes(o.only.toLowerCase())) : jobs;
let triangles = 0;
let bytes = 0;
const small = [];
const pictures = [];
const nearOf = new Map(); // file name without _lodN -> what the near model measured, so its far copy doesn't repeat it

for (const job of wanted) {
  const name = rel(job.file);
  let g;
  try {
    g = await readGlb(job.file);
  } catch (e) {
    report(job, 'fail', `read:${name}`, `${name} can't be read: ${String(e.message).split('\n')[0].slice(0, 140)}`, { rank: 85 });
    continue;
  }
  triangles += g.triangles;
  bytes += g.bytes;
  for (const p of new Set(g.problems)) report(job, 'fail', `file:${name}:${p.slice(0, 40)}`, `${name}: ${p}`, { rank: 75 });
  if (!g.triangles) continue;
  const size = g.max.map((v, i) => v - g.min[i]);
  const budget = `${(g.triangles / 1000).toFixed(g.triangles < 1e4 ? 1 : 0)}k triangles, ${(g.bytes / MB).toFixed(2)} MB, ${g.materials} materials, ${g.textures.length} textures`;
  const limit = LIMITS.find((l) => matchesGlob(name, l.match));
  if (limit) {
    const side = Math.max(0, ...g.textures.map((t) => Math.max(t.width, t.height)));
    const over = [
      g.triangles > limit.triangles * 1.05 && `${Math.round(g.triangles / 100) / 10}k triangles (limit ${limit.triangles / 1000}k)`,
      g.bytes > limit.bytesMB * 1e6 * 1.05 && `${(g.bytes / 1e6).toFixed(2)} MB (limit ${limit.bytesMB})`,
      limit.draws && g.draws > limit.draws && `${g.draws} draw calls (limit ${limit.draws})`,
      limit.texturePx && side > limit.texturePx && `a texture ${side} px wide (limit ${limit.texturePx})`,
    ].filter(Boolean);
    if (limit.needsLod1 && !job.lod1 && !files.some((f) => rel(f) === name.replace(/(_lod0)?\.glb$/i, '_lod1.glb'))) report(job, 'warn', `lod1:${name}`, `${name} has no _lod1.glb next to it: the full model would be drawn at every distance`, { rank: 18 });
    if (over.length) report(job, 'warn', `budget:${name}`, `${name} is over its budget: ${over.join(', ')}`, { rank: 20 });
  }

  if (!job.entry) { // a prop or a library piece: it should stand on its own origin and have a sane size
    const what = job.prop ? `prop ${job.prop.name}` : name;
    if (Math.abs(g.min[1]) > 0.35 && size[1] > 0.3) report(job, 'warn', `origin:${name}`, `${what}: its lowest point is ${signed(g.min[1])} m from its origin, so it would ${g.min[1] > 0 ? 'float' : 'sink'} when set on the ground`, { rank: 30 });
    if (Math.max(...size) > 80 || Math.max(...size) < 0.03) report(job, 'warn', `size:${name}`, `${what} is ${size.map(f1).join(' x ')} m: check its scale`, { rank: 28 });
    if (job.prop?.collision) {
      const w = placeTriangles(g.tri, job.place);
      let out = 0;
      for (let i = 0; i < w.length; i += 3) if (w[i + 1] - job.place.y < 2 && w[i + 1] - job.place.y > 0.3 && !inRing(job.prop.collision, w[i], w[i + 2])) out = Math.max(out, distToLine([...job.prop.collision, job.prop.collision[0]], w[i], w[i + 2]));
      if (out > 0.4) report(job, 'warn', `outline:${name}`, `${what} sticks ${f1(out)} m out of its collision outline: players can walk into it`, { rank: 32 });
    }
    small.push(name);
    continue;
  }

  // ---------- a building ----------
  const b = job.entry;
  const who = `${b.name ?? b.id}${job.lod1 ? ' (far model)' : ''}${job.placed ? '' : ' (not placed yet)'}`;
  const world = placeTriangles(g.tri, job.place);
  const box = [Infinity, Infinity, -Infinity, -Infinity];
  for (let i = 0; i < world.length; i += 3) { box[0] = Math.min(box[0], world[i]); box[1] = Math.min(box[1], world[i + 2]); box[2] = Math.max(box[2], world[i]); box[3] = Math.max(box[3], world[i + 2]); }
  const foot = [Infinity, Infinity, -Infinity, -Infinity];
  for (const p of b.footprint) for (const [x, z] of p.outer) { foot[0] = Math.min(foot[0], x); foot[1] = Math.min(foot[1], z); foot[2] = Math.max(foot[2], x); foot[3] = Math.max(foot[3], z); }

  // The solid part of the model from above, half a meter at a time, against the footprint and the measured surface.
  const cell = survey?.cell ?? 0.5;
  const grid = { cell, x0: Math.floor(Math.min(box[0], foot[0]) - 3), z0: Math.floor(Math.min(box[1], foot[1]) - 3) };
  grid.w = Math.ceil((Math.max(box[2], foot[2]) + 3 - grid.x0) / cell);
  grid.h = Math.ceil((Math.max(box[3], foot[3]) + 3 - grid.z0) / cell);
  if (grid.w * grid.h > 4e6) {
    report(job, 'fail', `box:${b.id}`, `${who}: the model spans ${f1(box[2] - box[0])} x ${f1(box[3] - box[1])} m, its footprint ${f1(foot[2] - foot[0])} x ${f1(foot[3] - foot[1])} m`, { rank: 80, x: b.anchor[0], z: b.anchor[2] });
    continue;
  }
  // Under a taller building the survey can't see a canopy: compare only what is near the level most of it has.
  let level = null;
  if (b.kind === 'roof' && survey) {
    const count = new Map();
    for (let x = foot[0]; x < foot[2]; x += cell) for (let z = foot[1]; z < foot[3]; z += cell) if (inFootprint(b, x, z)) { const m = survey.sample(x, z); if (m?.kind === 6) count.set(Math.round(m.y), (count.get(Math.round(m.y)) ?? 0) + 1); }
    level = [...count].sort((p, q) => q[1] - p[1])[0]?.[0] ?? null;
  }
  const compare = (tri) => {
    const top = heightRaster(tri, grid);
    const cells = new Uint8Array(grid.w * grid.h); // 1 = the model stands here, 2 = the building should, 3 = both
    const count = [0, 0, 0, 0];
    const err = [];
    const tops = [];
    const measured = [];
    for (let j = 0; j < grid.h; j++) for (let i = 0; i < grid.w; i++) {
      const [x, z] = [grid.x0 + i * cell, grid.z0 + j * cell];
      const y = top[j * grid.w + i];
      const solid = y > b.baseY + 1.8;
      const should = inFootprint(b, x, z);
      count[(cells[j * grid.w + i] = (solid ? 1 : 0) + (should ? 2 : 0))]++;
      if (!should || !survey) continue;
      const s = survey.sample(x, z);
      if (s?.kind !== 6 || (level !== null && Math.abs(s.y - level) > 1.5)) continue;
      measured.push(s.y);
      if (solid) { err.push(y - s.y); tops.push(y); }
    }
    const pct = (a, q) => (a.length ? a.sort((p, r) => p - r)[Math.min(a.length - 1, Math.floor(a.length * q))] : NaN);
    return { cells, covers: count[3] / Math.max(1, count[3] + count[2]), extra: count[1] / Math.max(1, count[3] + count[1]), err, top: pct(tops, 0.99), surveyTop: pct(measured, 0.99), raster: top };
  };
  const r = compare(world);
  const sides = { west: foot[0] - box[0], east: box[2] - foot[2], north: foot[1] - box[1], south: box[3] - foot[3] }; // + = model sticks out
  const worst = Math.max(...Object.values(sides).map(Math.abs));
  const beyond = Object.entries(sides).filter(([, v]) => v > 1).map(([k, v]) => `${f1(v)} m in the ${k}`).join(', ');
  const short = Object.entries(sides).filter(([, v]) => v < -1).map(([k, v]) => `${f1(-v)} m in the ${k}`).join(', ');
  const pair = name.replace(/(_lod\d)?\.glb$/i, '');
  const near = job.lod1 ? nearOf.get(pair) : null;
  if (!job.lod1) nearOf.set(pair, { covers: r.covers, extra: r.extra, worst, top: r.top });
  const sameBox = near && Math.abs(near.covers - r.covers) < 0.05 && Math.abs(near.extra - r.extra) < 0.05 && Math.abs(near.worst - worst) < 1;
  const sameTop = near && Math.abs(near.top - r.top) < 0.5;
  const where = { x: b.anchor[0], z: b.anchor[2] };
  const key = `box:${b.id}${job.lod1 ? ':lod1' : ''}`;
  const line = `covers ${Math.round(r.covers * 100)}% of its footprint`;
  if (sameBox && sameTop) report(job, 'pass', `far:${b.id}`, `${who}: same outline and height as the near one. ${budget}`);
  if (!sameBox) {
    const move = bestShift(r.cells, grid.w, grid.h, cell);
    const d = Math.hypot(move.x, move.z);
    if (d >= 1) {
      const way = [move.x && `${f1(Math.abs(move.x))} m ${move.x > 0 ? 'east' : 'west'}`, move.z && `${f1(Math.abs(move.z))} m ${move.z > 0 ? 'south' : 'north'}`].filter(Boolean).join(' and ');
      report(job, d >= 2 ? 'fail' : 'warn', key, `${who} stands ${f1(d)} m off its footprint: it fits best ${way} of where it is`, { rank: (d >= 2 ? 80 : 40) + d, ...where });
    } else if (r.covers < 0.75 || r.extra > 0.5) {
      // Would it fit if it were turned? Models made in Blender like to arrive a quarter turn off.
      const turned = [90, 180, 270].map((t) => ({ t, c: compare(placeTriangles(g.tri, { ...job.place, rotationYDeg: (job.place.rotationYDeg ?? 0) + t })) })).sort((p, q) => q.c.covers - p.c.covers)[0];
      report(job, 'fail', key, `${who} ${r.covers < 0.75 ? `covers only ${Math.round(r.covers * 100)}% of its footprint${short ? `, it ends ${short} too early` : ''}` : `is much bigger than its footprint: ${Math.round(r.extra * 100)}% of it stands outside`}${turned.c.covers > r.covers + 0.15 ? `; turned by ${turned.t} degrees it would cover ${Math.round(turned.c.covers * 100)}%` : ''}`, { rank: 80 + Math.min(9, worst / 10), ...where });
    } else if (r.covers < 0.92 || r.extra > 0.08 || short || beyond) {
      report(job, 'warn', key, `${who} ${line}${short ? `, ends ${short} too early` : ''}${beyond ? `, reaches beyond it by ${beyond} (stairs, terraces, canopies?)` : ''}`, { rank: (r.covers < 0.92 || short ? 40 : 22) + Math.min(9, worst / 4), ...where });
    } else report(job, 'pass', key, `${who} ${line}, all sides within 1 m. ${budget}`);
  }

  if (r.err.length > 40 && !sameTop) {
    const abs = r.err.map(Math.abs).sort((p, q) => p - q);
    const median = abs[Math.floor(abs.length / 2)];
    const off = abs.filter((e) => e > 2).length / abs.length;
    const dTop = r.top - r.surveyTop;
    const text = `highest part ${f1(r.top - b.baseY)} m, lidar ${f1(r.surveyTop - b.baseY)} m; roof typically ${median.toFixed(2)} m off, ${Math.round(off * 100)}% of it more than 2 m`;
    const s = (Math.abs(dTop) > 4 && (off > 0.2 || dTop > 0)) || median > 2 ? 'fail' : Math.abs(dTop) > 1 || median > 0.75 || off > 0.15 ? 'warn' : 'pass';
    report(job, s, `top:${b.id}${job.lod1 ? ':lod1' : ''}`, `${who}: ${text}`, { rank: 45 + Math.abs(dTop) + median, x: b.anchor[0], z: b.anchor[2] });
  }

  // Walls between knee and head height, against the outline that stops the player.
  if (!job.lod1 && b.collision.type !== 'none') {
    const rings = b.collision.type === 'polygons' ? b.collision.polygons.map((q) => [q]) : b.footprint.map((p) => [p.outer, ...(p.holes ?? [])]);
    const inside = (x, z) => rings.some(([q, ...holes]) => inRing(q, x, z) && !holes.some((h) => inRing(h, x, z)));
    const dist = (x, z) => Math.min(...rings.flat().map((q) => distToLine([...q, q[0]], x, z)));
    const base = b.baseY;
    let outside = 0;
    let n = 0;
    let far = { d: 0 };
    const every = Math.max(1, Math.floor(world.length / 9 / 60_000));
    for (let t = 0; t < world.length; t += 9 * every) {
      const [ax, ay, az, bx, by, bz, cx, cy, cz] = world.subarray(t, t + 9);
      if (Math.max(ay, by, cy) < base + 0.5 || Math.min(ay, by, cy) > base + 1.8) continue;
      const [x, z] = [(ax + bx + cx) / 3, (az + bz + cz) / 3];
      n++;
      if (inside(x, z)) continue;
      const d = dist(x, z);
      if (d > 0.4) outside++;
      if (d > far.d) far = { d, x, z };
    }
    if (far.d > 0.5 && outside > 4) report(job, far.d > 1.5 ? 'warn' : 'pass', `walk:${b.id}`, `${who}: parts of the model at body height stand up to ${f1(far.d)} m outside the collision outline, at (${f1(far.x)}, ${f1(far.z)}): the player can walk into them`, { rank: 25 + far.d, x: far.x, z: far.z });
  }
  if (g.min[1] > 0.2 && b.kind !== 'roof' && !sameBox) report(job, 'fail', `foot:${b.id}`, `${who}: the model starts ${f1(g.min[1])} m above its base: it would float`, { rank: 78 });

  // Parts of the model that touch neither the ground nor the rest of it. The far model may leave out what they stand on.
  // A canopy may rest on the building next to it, which is another file: the pictures check that in the whole scene.
  if (!job.lod1 && b.kind !== 'roof') {
    const { floats } = await scanTriangles(world, g.pieces, (x, z) => Math.max(b.baseY, data.world.groundAt(x, z)));
    const loose = floats.filter((f) => [...f.size].sort((p, q) => p - q)[1] >= 0.05 && Math.max(...f.size) >= 0.3); // not a hair or a crumb
    if (loose.length) {
      const f = loose.find((q) => !/interior/i.test(q.name)) ?? loose[0]; // what stands behind glass is hard to see
      const gap = f.above ?? f.lift;
      report(job, gap >= 0.3 && Math.max(...f.size) >= 1 ? 'fail' : 'warn', `loose:${b.id}`, `${who}: ${loose.length === 1 ? 'a part of the model hangs' : `${loose.length} parts of the model hang`} in the air, ${loose.length === 1 ? '' : 'the largest '}${f.name}, ${f.size.map(f1).join(' x ')} m at (${f1(f.x)}, ${f1(f.z)}), ${gap.toFixed(2)} m above what is under it and ${f1(f.lift)} m above the ground`, { rank: 60 + Math.min(9, Math.max(...f.size) / 4), x: f.x, z: f.z, loose: loose.slice(0, 40).map((q) => ({ name: q.name, x: q.x, y: q.y, z: q.z, size: q.size, above: q.above })) });
    } else report(job, 'pass', `loose:${b.id}`, `${who}: every part touches the ground or something that does`);
  }

  // Seen from above: model grey, footprint red. One small picture per model.
  if (!job.lod1) {
    const k = Math.max(1, Math.min(4, Math.floor(1000 / Math.max(grid.w, grid.h))));
    const px = Buffer.alloc(grid.w * grid.h * 3, 247);
    for (let i = 0; i < grid.w * grid.h; i++) { const y = r.raster[i]; if (Number.isNaN(y)) continue; const v = Math.round(70 + 150 * Math.max(0, Math.min(1, (y - b.baseY) / Math.max(5, r.top - b.baseY)))); px.fill(v, i * 3, i * 3 + 3); }
    const ring = (q) => `M${q.map(([x, z]) => `${(((x - grid.x0) / cell + 0.5) * k).toFixed(1)},${(((z - grid.z0) / cell + 0.5) * k).toFixed(1)}`).join('L')}Z`;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${grid.w * k}" height="${grid.h * k}"><path d="${b.footprint.map((p) => [p.outer, ...(p.holes ?? [])].map(ring).join('')).join('')}" fill="none" stroke="#e01010" stroke-width="2"/><text x="8" y="18" font-family="Segoe UI" font-size="14">${(b.name ?? b.id).replace(/&/g, '&amp;')}: model from above, footprint in red</text></svg>`;
    const pic = join(o.out, `models_${basename(job.file, '.glb')}.png`);
    await sharp(px, { raw: { width: grid.w, height: grid.h, channels: 3 } }).resize(grid.w * k, grid.h * k, { kernel: 'nearest' }).composite([{ input: Buffer.from(svg) }]).png().toFile(pic);
    pictures.push(pic);
  }
}
if (small.length) part.add('pass', 'library', `${small.length} props and library pieces open, stand on their origin and have their textures (unless listed above)`);
Object.assign(part.numbers, { files: files.length, buildingsWithModel: data.manifest.buildings.filter((b) => b.model?.path).length, props: data.props.length, triangles: Math.round(triangles), megabytes: Math.round((bytes / MB) * 100) / 100, notPlaced: jobs.filter((j) => !j.placed && /landmarks\//.test(rel(j.file))).map((j) => rel(j.file)) });
if (!wanted.length) part.add('warn', 'none', 'there are no hand-made models yet: nothing to compare', { rank: 1 });
process.exitCode = part.finish({
  checked: Math.max(wanted.length, o.only ? 0 : 1), pictures,
  summary: `${wanted.length} GLB files, ${part.numbers.buildingsWithModel} buildings and ${data.props.length} props placed by the data, ${(triangles / 1000).toFixed(0)}k triangles, ${part.numbers.megabytes} MB.`,
});
