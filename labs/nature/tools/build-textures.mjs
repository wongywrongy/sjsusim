#!/usr/bin/env node
// Ground textures: download the CC0 sources once, then pack them for the game.
//
//   node labs/nature/tools/build-textures.mjs            # uses the cached downloads in .tmp/nature/dl/src
//   node labs/nature/tools/build-textures.mjs --force    # download again
//
// Output, per material and per size (1k, 512), in public/textures/nature/ground/:
//   <name>_albedo_<size>.webp   sRGB colour with 60 % of the ambient occlusion multiplied in
//   <name>_nrm_<size>.webp      R = normal x, G = normal y (OpenGL convention, +Y up), B = roughness
//   ground.json                 layer order, real size of one repeat in meters, mean colours, sources
//
// Every source is CC0. Credits are in credits/nature.md; this file is where the list of sources lives.
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { inflateRawSync } from 'node:zlib';
import sharp from 'sharp';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const cache = join(root, '.tmp', 'nature', 'dl', 'src');
const outDir = join(root, 'public', 'textures', 'nature', 'ground');
const force = process.argv.includes('--force');
const UA = 'texture-fetch/1.0';

/** Order = texture array layer (src/nature/ground/surfaces.ts TEX). `tile` is meters per repeat, from the source's stated size. */
const SOURCES = [
  { name: 'grass', provider: 'ambientcg', id: 'Grass001', tile: 1.4, author: 'Lennart Demes (ambientCG)' },
  { name: 'concrete', provider: 'polyhaven', id: 'brushed_concrete_03', tile: 2.0, author: 'Amal Kumar' },
  { name: 'pavers', provider: 'polyhaven', id: 'herringbone_brick_03', tile: 1.98, author: 'Charlotte Baglioni' },
  { name: 'asphalt', provider: 'polyhaven', id: 'asphalt_04', tile: 4.04, author: 'Jenelle van Heerden, Sergej Majboroda' },
  { name: 'mulch', provider: 'polyhaven', id: 'wood_chips', tile: 2.0, author: 'eye-candy.xyz' },
  { name: 'soil', provider: 'polyhaven', id: 'dirt', tile: 2.0, author: 'Charlotte Baglioni' },
];
const SIZES = [
  { label: '1k', px: 1024 },
  { label: '512', px: 512 },
];
const AO_STRENGTH = 0.6;

async function download(url, file) {
  if (!force && existsSync(file) && statSync(file).size > 0) return;
  const res = await fetch(url, { headers: { 'User-Agent': UA } });
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  writeFileSync(file, Buffer.from(await res.arrayBuffer()));
  console.log(`  downloaded ${url} (${(statSync(file).size / 1048576).toFixed(1)} MB)`);
}

/** Minimal zip reader (stored and deflated entries), so the tool needs nothing but Node. */
function unzip(buffer) {
  const out = new Map();
  let eocd = buffer.length - 22;
  while (eocd >= 0 && buffer.readUInt32LE(eocd) !== 0x06054b50) eocd--;
  if (eocd < 0) throw new Error('not a zip file');
  const count = buffer.readUInt16LE(eocd + 10);
  let p = buffer.readUInt32LE(eocd + 16);
  for (let i = 0; i < count; i++) {
    if (buffer.readUInt32LE(p) !== 0x02014b50) throw new Error('bad zip directory');
    const method = buffer.readUInt16LE(p + 10);
    const size = buffer.readUInt32LE(p + 20);
    const nameLen = buffer.readUInt16LE(p + 28);
    const extraLen = buffer.readUInt16LE(p + 30);
    const commentLen = buffer.readUInt16LE(p + 32);
    const local = buffer.readUInt32LE(p + 42);
    const name = buffer.toString('utf8', p + 46, p + 46 + nameLen);
    const dataStart = local + 30 + buffer.readUInt16LE(local + 26) + buffer.readUInt16LE(local + 28);
    const raw = buffer.subarray(dataStart, dataStart + size);
    if (method === 0) out.set(name, raw);
    else if (method === 8) out.set(name, inflateRawSync(raw));
    p += 46 + nameLen + extraLen + commentLen;
  }
  return out;
}

/** Returns { color, normal, rough, ao } as file paths (ao may be null). */
async function fetchSource(s) {
  const dir = join(cache, s.name);
  mkdirSync(dir, { recursive: true });
  if (s.provider === 'polyhaven') {
    const listFile = join(dir, 'files.json');
    await download(`https://api.polyhaven.com/files/${s.id}`, listFile);
    const files = JSON.parse(readFileSync(listFile, 'utf8'));
    const get = async (key, as) => {
      const entry = files[key]?.['2k']?.jpg;
      if (!entry) return null;
      const file = join(dir, `${as}.jpg`);
      await download(entry.url, file);
      return file;
    };
    return { color: await get('Diffuse', 'color'), normal: await get('nor_gl', 'normal'), rough: await get('Rough', 'rough'), ao: await get('AO', 'ao') };
  }
  const zipFile = join(dir, `${s.id}_2K-JPG.zip`);
  await download(`https://ambientcg.com/get?file=${s.id}_2K-JPG.zip`, zipFile);
  const want = { color: `${s.id}_2K-JPG_Color.jpg`, normal: `${s.id}_2K-JPG_NormalGL.jpg`, rough: `${s.id}_2K-JPG_Roughness.jpg`, ao: `${s.id}_2K-JPG_AmbientOcclusion.jpg` };
  const out = {};
  let entries = null;
  for (const [key, name] of Object.entries(want)) {
    const file = join(dir, `${key}.jpg`);
    if (force || !existsSync(file)) {
      entries ??= unzip(readFileSync(zipFile));
      const data = entries.get(name);
      if (data) writeFileSync(file, data);
    }
    out[key] = existsSync(file) ? file : null;
  }
  return out;
}

const raw = async (file, px, channels) => {
  let img = sharp(file).resize(px, px, { kernel: 'lanczos3', fit: 'fill' });
  img = channels === 1 ? img.greyscale() : img.removeAlpha().toColourspace('srgb');
  const { data, info } = await img.raw().toBuffer({ resolveWithObject: true });
  if (info.channels !== channels) throw new Error(`${file}: expected ${channels} channels, got ${info.channels}`);
  return data;
};

const srgbToLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);

mkdirSync(outDir, { recursive: true });
const meta = { note: 'Written by labs/nature/tools/build-textures.mjs. Do not edit.', sizes: SIZES.map((s) => s.label), layers: [] };
let total = { '1k': 0, 512: 0 };
for (const s of SOURCES) {
  console.log(`${s.name}: ${s.provider} ${s.id}`);
  const src = await fetchSource(s);
  if (!src.color || !src.normal || !src.rough) throw new Error(`${s.name}: a map is missing (${JSON.stringify(src)})`);
  const layer = { name: s.name, tile: s.tile, source: `${s.provider}:${s.id}`, author: s.author, license: 'CC0-1.0', meanLinear: [0, 0, 0], meanRoughness: 0, files: {} };
  for (const size of SIZES) {
    const n = size.px * size.px;
    const color = await raw(src.color, size.px, 3);
    const ao = src.ao ? await raw(src.ao, size.px, 1) : null;
    const normal = await raw(src.normal, size.px, 3);
    const rough = await raw(src.rough, size.px, 1);
    const albedo = Buffer.alloc(n * 3);
    const nrm = Buffer.alloc(n * 3);
    const sum = [0, 0, 0];
    let roughSum = 0;
    for (let i = 0; i < n; i++) {
      const k = ao ? 1 - AO_STRENGTH * (1 - ao[i] / 255) : 1;
      for (let c = 0; c < 3; c++) {
        const v = Math.round(color[i * 3 + c] * k);
        albedo[i * 3 + c] = v;
        sum[c] += srgbToLinear(v / 255);
      }
      nrm[i * 3] = normal[i * 3];
      nrm[i * 3 + 1] = normal[i * 3 + 1];
      nrm[i * 3 + 2] = rough[i];
      roughSum += rough[i];
    }
    const albedoFile = `${s.name}_albedo_${size.label}.webp`;
    const nrmFile = `${s.name}_nrm_${size.label}.webp`;
    await sharp(albedo, { raw: { width: size.px, height: size.px, channels: 3 } }).webp({ quality: 82, effort: 6 }).toFile(join(outDir, albedoFile));
    await sharp(nrm, { raw: { width: size.px, height: size.px, channels: 3 } }).webp({ quality: 90, effort: 6, smartSubsample: true }).toFile(join(outDir, nrmFile));
    const bytes = statSync(join(outDir, albedoFile)).size + statSync(join(outDir, nrmFile)).size;
    total[size.label] += bytes;
    layer.files[size.label] = { albedo: albedoFile, nrm: nrmFile, bytes };
    if (size.label === '512') {
      layer.meanLinear = sum.map((v) => Math.round((v / n) * 10000) / 10000);
      layer.meanRoughness = Math.round((roughSum / n / 255) * 1000) / 1000;
    }
    console.log(`  ${size.label}: ${albedoFile} ${(statSync(join(outDir, albedoFile)).size / 1024).toFixed(0)} kB, ${nrmFile} ${(statSync(join(outDir, nrmFile)).size / 1024).toFixed(0)} kB`);
  }
  meta.layers.push(layer);
}
writeFileSync(join(outDir, 'ground.json'), JSON.stringify(meta, null, 1) + '\n');
console.log(`download size: 1k set ${(total['1k'] / 1048576).toFixed(2)} MB, 512 set ${(total[512] / 1048576).toFixed(2)} MB`);
console.log(`files in ${outDir}: ${readdirSync(outDir).length}`);
