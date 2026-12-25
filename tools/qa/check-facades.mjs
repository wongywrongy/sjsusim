#!/usr/bin/env node
// Every generated building of the map, built by the facade kit in Node in full detail, without the GPU. The pictures see
// only what stands near 12 viewpoints; this looks at all of them for
//   - storeys, roofs and rails that touch neither the ground nor the rest of the building
//   - walls that end in the air where the ground falls away
//   - buildings the kit can't build at all
//   node tools/qa/check-facades.mjs [--pub DIR] [--out DIR] [--only "clark hall"]
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { root } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { scanTriangles } from './lib/scan.mjs';
import { loadWorld } from './lib/world.mjs';

const o = partArgs({ only: '' });
const part = startPart('facades', 'Generated buildings: loose storeys and walls in the air', o.out);
const data = await loadWorld(o.pub);
const { buildFacade } = await import(pathToFileURL(join(root, 'src/facade/core/build.ts')).href);
// As long as the game doesn't draw these buildings, nothing here can break it: warnings only.
const inGame = /^(?!\s*\/\/).*['"]\.\.\/(stream|facade)[/'"]/m.test(['systems.ts', 'start.ts', 'main.ts'].map((f) => readFileSync(join(root, 'src/app', f), 'utf8')).join('\n'));
const bad = inGame ? 'fail' : 'warn';
const nameOf = (b) => b.name ?? b.id;
const wanted = data.manifest.buildings.filter((b) => !b.model?.path && (!o.only || `${b.id} ${b.name ?? ''}`.toLowerCase().includes(o.only.toLowerCase())));

const chunks = [];
const pieces = [];
let n = 0;
let empty = 0;
for (const b of wanted) {
  let parts = [];
  try {
    parts = buildFacade(b, { lod: 0 }).parts;
  } catch (e) {
    part.add(bad, `build:${b.id}`, `${nameOf(b)} can't be built: ${String(e.message).slice(0, 160)}`, { rank: 80, x: b.anchor[0], z: b.anchor[2] });
    continue;
  }
  if (!parts.length) { empty++; continue; }
  const start = n; // the whole building is one piece: brick that stands on a concrete base does not end in the air
  for (const p of parts) {
    const tri = new Float32Array(p.indices.length * 3);
    for (let i = 0; i < p.indices.length; i++) for (let k = 0; k < 3; k++) tri[i * 3 + k] = p.positions[p.indices[i] * 3 + k] + b.anchor[k];
    n += p.indices.length / 3;
    chunks.push(tri);
  }
  pieces.push({ name: b.id, start, count: n - start });
}
const all = new Float32Array(n * 9);
{ let k = 0; for (const c of chunks) { all.set(c, k); k += c.length; } chunks.length = 0; }
const scene = await scanTriangles(all, pieces, data.world.groundAt);

const byId = new Map(data.manifest.buildings.map((b) => [b.id, b]));
const byBuilding = (list) => { const m = new Map(); for (const f of list) { m.set(f.name, [...(m.get(f.name) ?? []), f]); } return [...m].map(([id, l]) => ({ b: byId.get(id), l })); };
const size = (f) => f.size.join(' x ');
const at = (f) => `(${f.x.toFixed(1)}, ${f.z.toFixed(1)})`;
const campusFirst = (g) => (g.b.campus ? 10 : 0);

const loose = byBuilding(scene.floats).map((g) => { const f = g.l.find((x) => [...x.size].sort((p, q) => p - q)[1] >= 0.05) ?? g.l[0]; return { ...g, f, gap: f.above ?? f.lift, small: [...f.size].sort((p, q) => p - q)[1] < 0.05 }; });
loose.sort((p, q) => Number(p.small) - Number(q.small) || campusFirst(q) - campusFirst(p) || q.f.size[0] * q.f.size[2] - p.f.size[0] * p.f.size[2]);
loose.slice(0, 12).forEach((g, i) => part.add(g.small ? 'warn' : bad, `loose:${g.b.id}`, `${nameOf(g.b)}: ${g.small ? 'rails hang' : 'part of the building hangs'} ${g.gap.toFixed(2)} m above what is under it at ${at(g.f)}, ${size(g.f)} m${g.l.length > 1 ? `, and ${g.l.length - 1} more` : ''}`, { rank: (g.small ? 8 : 40) - i * 0.1, x: g.f.x, z: g.f.z }));
if (loose.length > 12) part.add(bad, 'loose:more', `${loose.length - 12} more buildings with a loose part: ${loose.slice(12, 30).map((g) => nameOf(g.b)).join(', ')}${loose.length > 30 ? ' ...' : ''}`, { rank: 38 });
const open = byBuilding(scene.gaps).map((g) => ({ ...g, f: g.l.sort((p, q) => q.gap - p.gap)[0] })).filter((g) => g.f.gap > 0.3).sort((p, q) => campusFirst(q) - campusFirst(p) || q.f.gap - p.f.gap);
open.slice(0, 8).forEach((g) => part.add(g.f.gap > 1 ? bad : 'warn', `gap:${g.b.id}`, `${nameOf(g.b)}: a wall ends ${g.f.gap.toFixed(2)} m above the ground at ${at(g.f)}`, { rank: 28 + Math.min(9, g.f.gap), x: g.f.x, z: g.f.z }));
if (open.length > 8) part.add('warn', 'gap:more', `${open.length - 8} more buildings with a wall that ends 0.3 m or more above the ground, e.g. ${open.slice(8, 14).map((g) => `${nameOf(g.b)} ${g.f.gap.toFixed(1)} m`).join(', ')}`, { rank: 27 });
if (empty) part.add('warn', 'empty', `${empty} buildings came out with nothing to draw`, { rank: 20 });
if (scene.truncated) part.add('warn', 'truncated', 'more triangles than the search can hold; some buildings were not looked at', { rank: 21 });
if (!loose.length && !open.length) part.add('pass', 'whole', `${wanted.length} buildings hold together and stand on the ground`);
if (!inGame) part.notTested.push('Generated buildings are built by the facade kit but not drawn by the game yet, so what is wrong with them only warns.');
Object.assign(part.numbers, { buildings: wanted.length, triangles: n, pieces: scene.things, loose: loose.length, wallsInTheAir: open.length, inGame, scanMs: scene.ms, peakMB: Math.round(process.resourceUsage().maxRSS / 1024) });
process.exitCode = part.finish({ checked: wanted.length, summary: `${wanted.length} buildings, ${(n / 1e6).toFixed(1)} million triangles. Loose parts at ${loose.length} buildings, walls that end in the air at ${open.length}.` });
