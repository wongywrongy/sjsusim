#!/usr/bin/env node
// Turn all checkpoints into one video per fixed camera: the campus growing, always from the same spot.
//
//   node tools/making-of/timelapse.mjs                 every camera that has pictures
//   node tools/making-of/timelapse.mjs tower-hall-lawn one or more cameras
//   --hold SECONDS     how long each checkpoint stays (default 1.6)      --fade SECONDS   cross-fade (default 0.6)
//
// Reads making-of/checkpoints/*/, writes making-of/timelapse/<camera>.mp4. The time and name of the checkpoint are at
// the top left, where no player covers them, and both credit lines are in every frame. A checkpoint without this view is skipped.
// The drawing is done by ffmpeg on the processor; no graphics card, no browser.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const args = process.argv.slice(2);
const value = (f, d) => { const i = args.indexOf(f); return i >= 0 ? Number(args.splice(i, 2)[1]) : d; };
const hold = value('--hold', 1.6), fade = value('--fade', 0.6);
const from = join(root, 'making-of/checkpoints'), out = join(root, 'making-of/timelapse'), scratch = join(root, '.tmp/making-of/timelapse');
const spec = JSON.parse(readFileSync(join(root, 'tools/making-of/views.json'), 'utf8'));
const cams = [...spec.views.map((v) => ({ ...v, file: `views/${v.id}.png` })), ...spec.sameSpot.map((v) => ({ ...v, file: `same-spot/${v.id}.png` }))]
  .filter((v) => !args.length || args.includes(v.id));
if (!cams.length) { console.error(`unknown camera; choose from ${[...spec.views, ...spec.sameSpot].map((v) => v.id).join(', ')}`); process.exit(2); }

const points = existsSync(from) ? readdirSync(from).sort().filter((d) => existsSync(join(from, d, 'checkpoint.json'))).map((d) => ({ dir: join(from, d), ...JSON.parse(readFileSync(join(from, d, 'checkpoint.json'), 'utf8')) })).filter((p) => p.pictures?.length) : [];
const xml = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const W = 1920, H = 1080;

mkdirSync(out, { recursive: true });
for (const cam of cams) {
  const shots = points.filter((p) => p.moment && existsSync(join(p.dir, cam.file)));
  if (!shots.length) { console.log(`${cam.id}: no pictures yet`); continue; }
  rmSync(scratch, { recursive: true, force: true });
  mkdirSync(scratch, { recursive: true });
  for (const [i, p] of shots.entries()) {
    const box = Math.round(Math.max(146 + p.label.length * 14.5, 34 + (cam.title.length + 12) * 10.2)); // letters are about this wide
    const text = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" font-family="Segoe UI, Arial, sans-serif">
      <defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#06080c" stop-opacity="0"/><stop offset="1" stop-color="#06080c" stop-opacity=".88"/></linearGradient></defs>
      <rect x="26" y="26" width="${box}" height="96" rx="10" fill="#06080c" fill-opacity=".78"/>
      <rect y="${H - 120}" width="${W}" height="120" fill="url(#g)"/>
      <text x="46" y="71" font-size="38" font-weight="600" fill="#fff">${xml(p.moment.slice(11, 16))}</text>
      <text x="160" y="71" font-size="28" fill="#e9edf2">${xml(p.label.replace(/-/g, ' '))}</text>
      <text x="46" y="104" font-size="20" fill="#c9d1db">${xml(cam.title)}, ${xml(p.moment.slice(0, 10))}</text>
      <text x="40" y="${H - 34}" font-size="19" fill="#aeb8c4">Unofficial student project</text>
      <text x="${W - 40}" y="${H - 34}" font-size="19" fill="#aeb8c4" text-anchor="end">© OpenStreetMap contributors. Lidar: USGS</text></svg>`;
    await sharp(join(p.dir, cam.file)).resize(W, H).composite([{ input: Buffer.from(text) }]).removeAlpha().png({ compressionLevel: 3 }).toFile(join(scratch, `${String(i).padStart(4, '0')}.png`));
  }
  const file = join(out, `${cam.id}.mp4`), each = hold + fade;
  const inputs = shots.flatMap((_, i) => ['-loop', '1', '-t', String(i === shots.length - 1 ? each + 1 : each + fade), '-i', join(scratch, `${String(i).padStart(4, '0')}.png`)]);
  let last = '[0:v]', graph = '';
  for (let i = 1; i < shots.length; i++) { graph += `${last}[${i}:v]xfade=transition=fade:duration=${fade}:offset=${(i * each).toFixed(3)}[v${i}];`; last = `[v${i}]`; }
  const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', ...inputs, '-filter_complex', `${graph}${last}fps=30,format=yuv420p[out]`, '-map', '[out]', '-c:v', 'libx264', '-preset', 'slow', '-crf', '19', '-movflags', '+faststart', file], { encoding: 'utf8', windowsHide: true });
  if (r.status !== 0) { console.error(`${cam.id}: ffmpeg failed: ${r.stderr.trim().split('\n').slice(-3).join(' | ')}`); process.exitCode = 1; continue; }
  console.log(`making-of/timelapse/${cam.id}.mp4  ${shots.length} checkpoint${shots.length > 1 ? 's' : ''}`);
}
rmSync(scratch, { recursive: true, force: true });
