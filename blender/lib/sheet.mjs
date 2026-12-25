#!/usr/bin/env node
// Tile pictures into one labeled contact sheet. Reads a JSON job from stdin (or a file given as the argument):
//   { "out": "sheet.jpg", "cols": 3, "cell": [800, 450], "title": "optional",
//     "items": [ { "file": "a.png", "label": "front" }, ... ] }
// Used by blender/lib/render.py (render.sheet); run by hand with:  node blender/lib/sheet.mjs job.json
// Put `ref` in the output name when a reference photo is among the pictures (CLAUDE.md).
import { readFileSync } from 'node:fs';
import sharp from 'sharp';

const src = process.argv[2] ? readFileSync(process.argv[2], 'utf8') : readFileSync(0, 'utf8');
const job = JSON.parse(src);
const cols = Math.max(1, Math.min(job.cols ?? 3, job.items.length));
const [cw, ch] = job.cell ?? [800, 450];
const rows = Math.ceil(job.items.length / cols);
const gap = 6;
const head = job.title ? 44 : 0;
const W = cols * cw + (cols + 1) * gap;
const H = head + rows * ch + (rows + 1) * gap;
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const layers = [];
let svg = '';
if (job.title) svg += `<text x="${gap + 4}" y="30" font-size="24" fill="#f2f2f2" font-weight="600">${esc(job.title)}</text>`;
for (let i = 0; i < job.items.length; i++) {
  const it = job.items[i];
  const x = gap + (i % cols) * (cw + gap);
  const y = head + gap + Math.floor(i / cols) * (ch + gap);
  const buf = await sharp(it.file).resize(cw, ch, { fit: 'contain', background: '#1b1b1b' }).toBuffer();
  layers.push({ input: buf, left: x, top: y });
  const label = esc(it.label ?? '');
  const tw = Math.min(cw - 8, 14 + label.length * 10.5);
  svg += `<rect x="${x}" y="${y}" width="${tw}" height="28" fill="#000" fill-opacity="0.62"/>`;
  svg += `<text x="${x + 8}" y="${y + 20}" font-size="18" fill="#fff">${label}</text>`;
}
layers.push({ input: Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" font-family="Segoe UI, Arial, sans-serif">${svg}</svg>`), left: 0, top: 0 });

let img = sharp({ create: { width: W, height: H, channels: 3, background: '#1b1b1b' } }).composite(layers);
img = /\.png$/i.test(job.out) ? img.png() : img.jpeg({ quality: 88 });
await img.toFile(job.out);
console.log(JSON.stringify({ out: job.out, width: W, height: H, pictures: job.items.length }));
