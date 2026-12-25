#!/usr/bin/env node
// Write a GLB as plain arrays for Blender's numpy:  node tools/bake/dump.mjs <in.glb> <out folder>
//   pos.f32 nrm.f32   3 corners x 3 per triangle, model space (+X east, +Y up, -Z north)
//   uv0.f32           2 per corner (zero where the file has none)
//   col.f32           3 per triangle: its vertex colour (white where the file has none)
//   model.json        primitives in order: { node, material, first, count, alpha, doubleSided, emissive, ... }
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { corners, indices, makeIO, placed, read } from './lib/model.mjs';

/** Share of a cut-out picture that is left standing. */
async function coverage(material) {
  if (material?.getAlphaMode() !== 'MASK') return 1;
  const t = material.getBaseColorTexture();
  if (!t) return 1;
  const { data, info } = await sharp(t.getImage()).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  let n = 0;
  for (let i = 3; i < data.length; i += 4) if (data[i] / 255 >= material.getAlphaCutoff()) n++;
  return Math.round((n / (info.width * info.height)) * 1000) / 1000;
}

export async function dump(file, out) {
  const io = await makeIO();
  const doc = await io.read(file);
  mkdirSync(out, { recursive: true });
  const parts = placed(doc);
  const all = parts.map((p) => ({ p, ...corners(p) }));
  const total = all.reduce((n, a) => n + a.triangles, 0);
  const pos = new Float32Array(total * 9);
  const nrm = new Float32Array(total * 9);
  const uv0 = new Float32Array(total * 6);
  const col = new Float32Array(total * 3).fill(1);
  const pictures = new Map();
  const prims = [];
  let first = 0;
  for (const { p, pos: P, nrm: N, triangles } of all) {
    pos.set(P, first * 9);
    nrm.set(N, first * 9);
    const t = p.prim.getAttribute('TEXCOORD_0');
    if (t) {
      const T = read(t);
      const I = indices(p.prim);
      for (let c = 0; c < I.length; c++) for (let k = 0; k < 2; k++) uv0[(first * 3 + c) * 2 + k] = T[I[c] * 2 + k];
    }
    const c = p.prim.getAttribute('COLOR_0');
    if (c) {
      const C = read(c);
      const w = c.getElementSize();
      const I = indices(p.prim);
      for (let i = 0; i < triangles; i++) for (let k = 0; k < 3; k++) col[(first + i) * 3 + k] = (C[I[i * 3] * w + k] + C[I[i * 3 + 1] * w + k] + C[I[i * 3 + 2] * w + k]) / 3;
    }
    const m = p.material;
    const e = m?.getEmissiveTexture();
    if (e && !pictures.has(e)) {
      const name = `emissive_${pictures.size}.${(e.getMimeType().split('/')[1] ?? 'bin').replace('jpeg', 'jpg')}`;
      writeFileSync(join(out, name), e.getImage());
      pictures.set(e, name);
    }
    prims.push({
      node: p.node.getName(), material: m?.getName() ?? '', first, count: triangles,
      alpha: m?.getAlphaMode() ?? 'OPAQUE', doubleSided: m?.getDoubleSided() ?? false,
      emissive: m?.getEmissiveFactor() ?? [0, 0, 0], emissiveTexture: e ? pictures.get(e) : null,
      emissiveStrength: m?.getExtension('KHR_materials_emissive_strength')?.getEmissiveStrength() ?? 1,
      extras: m?.getExtras() ?? {}, coverage: await coverage(m),
      glows: m?.getAlphaMode() === 'BLEND' && /glass/i.test(m.getName()) && m.getExtras().rooms !== false, // as src/light/models.ts decides it
    });
    first += triangles;
  }
  const bytes = (a) => Buffer.from(a.buffer, a.byteOffset, a.byteLength);
  writeFileSync(join(out, 'pos.f32'), bytes(pos));
  writeFileSync(join(out, 'nrm.f32'), bytes(nrm));
  writeFileSync(join(out, 'uv0.f32'), bytes(uv0));
  writeFileSync(join(out, 'col.f32'), bytes(col));
  writeFileSync(join(out, 'model.json'), JSON.stringify({ file, triangles: total, prims }, null, 1));
  return { triangles: total, prims };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [src, dst] = process.argv.slice(2);
  if (!src || !dst) { console.error('usage: node tools/bake/dump.mjs <in.glb> <out folder>'); process.exit(2); }
  const r = await dump(src, dst);
  console.log(`${r.triangles} triangles in ${r.prims.length} primitives -> ${dst}`);
}
