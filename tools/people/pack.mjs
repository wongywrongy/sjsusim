#!/usr/bin/env node
// Packs what blender/people/build.py made (.tmp/people/raw) into the GLBs the game loads.
//
//   node tools/people/pack.mjs [id ...]        .tmp/people/raw/<id>.{json,bin,png} -> public/models/people/<id>.glb
//
// One GLB per body: four levels of detail as meshes lod0..lod3 over the same material, positions in 16 bits of 2.5 m,
// colour as ETC1S KTX2 and relief as UASTC. No glTF skin: the bones are in the scene's extras, because the game moves
// them itself (src/people/rig.ts). `_PART` says what a triangle belongs to, for tints and shine.
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Worker } from 'node:worker_threads';
import { Document, NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization, KHRTextureBasisu } from '@gltf-transform/extensions';
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';

const root = join(dirname(fileURLToPath(import.meta.url)), '../..');
const raw = join(root, '.tmp/people/raw');
const out = join(root, 'public/models/people');
const cache = join(root, '.tmp/people/ktx2');
export const UNIT = 2.5;
/** Meters that a full _BLINK stands for, as in src/people/material.ts. */
const BLINK = 0.03;
const [SKIN, TOP, BOTTOM, SHOES, HAIR, PLAIN, EYES, UNDER] = [0, 1, 2, 3, 4, 5, 6, 7];

/** Triangles per part and level. Faces and hands get the most, see `importance`. */
const TARGET = {
  [SKIN]: [6500, 2200, 600, 100],
  [TOP]: [2600, 1400, 500, 110],
  [BOTTOM]: [1800, 1000, 350, 90],
  [SHOES]: [1300, 500, 150, 36],
  [HAIR]: [3600, 1800, 500, 90],
  [PLAIN]: [6000, 2400, 700, 120],
  [EYES]: [200, 100, 0, 0],
  [UNDER]: [4000, 1500, 450, 60],
};

await Promise.all([MeshoptEncoder.ready, MeshoptSimplifier.ready]);

function read(id) {
  const info = JSON.parse(readFileSync(join(raw, `${id}.json`), 'utf8'));
  const bin = readFileSync(join(raw, `${id}.bin`));
  const types = { f4: Float32Array, u1: Uint8Array, u4: Uint32Array };
  const a = {};
  for (const [k, v] of Object.entries(info.arrays)) {
    const T = types[v.type];
    a[k] = new T(bin.buffer.slice(bin.byteOffset + v.at, bin.byteOffset + v.at + v.count * v.width * T.BYTES_PER_ELEMENT));
  }
  return { info, a };
}

/** Positions as the simplifier should see them: a head twice its size keeps twice the detail. */
function importance({ info, a }) {
  const n = a.position.length / 3;
  const p = new Float32Array(a.position);
  const j = Object.fromEntries(info.joints.map((b, i) => [b.name, { ...b, i }]));
  const grow = info.joints.map((b) => (b.name === 'head' ? [j.head.head, 2.6] : /^(index|middle|ring|pinky|thumb|hand)/.test(b.name) ? [j[b.name.endsWith('_l') ? 'hand_l' : 'hand_r'].head, 1.7] : null));
  for (let i = 0; i < n; i++)
    for (let k = 0; k < 4; k++) {
      const g = grow[a.bones[i * 4 + k]];
      const w = a.weights[i * 4 + k];
      if (g && w > 0) for (let c = 0; c < 3; c++) p[i * 3 + c] += (a.position[i * 3 + c] - g[0][c]) * (g[1] - 1) * w;
    }
  return p;
}

function levels(person) {
  const { a } = person;
  const p = importance(person);
  const n = p.length / 3;
  const attr = new Float32Array(n * 5);
  for (let i = 0; i < n; i++) {
    attr.set(a.normal.subarray(i * 3, i * 3 + 3), i * 5);
    attr.set(a.uv.subarray(i * 2, i * 2 + 2), i * 5 + 3);
  }
  const parts = [...new Set(a.part)].sort();
  const tris = new Map(parts.map((k) => [k, []]));
  for (let t = 0; t < a.index.length; t += 3) tris.get(a.part[a.index[t]]).push(a.index[t], a.index[t + 1], a.index[t + 2]);
  return [0, 1, 2, 3].map((level) => {
    const all = [];
    for (const part of parts) {
      const src = Uint32Array.from(tris.get(part));
      const want = TARGET[part][level] * 3;
      if (!want) continue;
      if (src.length <= want) {
        all.push(src);
        continue;
      }
      const w = level === 0 ? [0.4, 0.4, 0.4, 1.5, 1.5] : [0.15, 0.15, 0.15, 0.5, 0.5];
      let [got] = MeshoptSimplifier.simplifyWithAttributes(src, p, 3, attr, 5, w, null, want, 1, level > 1 ? ['Permissive', 'Prune'] : []);
      if (level > 1 && got.length > want * 1.5) [got] = MeshoptSimplifier.simplifySloppy(src, p, 3, null, want, 1);
      all.push(got);
    }
    const index = new Uint32Array(all.reduce((s, x) => s + x.length, 0));
    let at = 0;
    for (const x of all) {
      index.set(x, at);
      at += x.length;
    }
    return index;
  });
}

async function ktx2(file, kind, max) {
  const bytes = readFileSync(file);
  const key = createHash('sha256').update(bytes).update(`${kind}${max}v1`).digest('hex').slice(0, 20);
  const at = join(cache, `${key}.ktx2`);
  if (existsSync(at)) return readFileSync(at);
  const worker = new Worker(new URL('../assets/lib/ktx2-worker.mjs', import.meta.url));
  try {
    const { out: made, error } = await new Promise((resolve, reject) => {
      worker.once('message', resolve);
      worker.once('error', reject);
      worker.postMessage({ bytes: new Uint8Array(bytes), kind, max });
    });
    if (error) throw new Error(`${file}: ${error}`);
    mkdirSync(cache, { recursive: true });
    writeFileSync(at, made);
    return made;
  } finally {
    await worker.terminate();
  }
}

const clampInt = (v, m) => Math.max(-m, Math.min(m, Math.round(v * m)));

async function pack(id) {
  const person = read(id);
  const { a, info } = person;
  const doc = new Document();
  doc.createExtension(KHRMeshQuantization).setRequired(true);
  doc.createExtension(KHRTextureBasisu).setRequired(true);
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
  const buffer = doc.createBuffer();
  const color = doc.createTexture('color').setImage(await ktx2(join(raw, `${id}_color.png`), 'color', 2048)).setMimeType('image/ktx2');
  const normal = doc.createTexture('normal').setImage(await ktx2(join(raw, `${id}_normal.png`), 'normal', 1024)).setMimeType('image/ktx2');
  const material = doc.createMaterial('person').setBaseColorTexture(color).setNormalTexture(normal).setAlphaMode('MASK').setAlphaCutoff(0.4).setRoughnessFactor(0.85).setMetallicFactor(0).setDoubleSided(true);
  const scene = doc.createScene(id);
  const r = (v) => v.map((x) => Math.round(x * 1e5) / 1e5);
  scene.setExtras({ person: id, unit: UNIT, joints: info.joints.map((b) => ({ name: b.name, parent: b.parent, head: r(b.head), tail: r(b.tail) })) });
  const counts = [];
  levels(person).forEach((index, level) => {
    const map = new Map();
    const order = [];
    const local = new Uint16Array(index.length);
    index.forEach((v, i) => {
      if (!map.has(v)) {
        map.set(v, order.length);
        order.push(v);
      }
      local[i] = map.get(v);
    });
    const n = order.length;
    const pos = new Int16Array(n * 4), nor = new Int8Array(n * 4), uv = new Uint16Array(n * 2), bones = new Uint8Array(n * 4), weights = new Uint8Array(n * 4), part = new Uint8Array(n * 4), blink = new Int8Array(n * 4);
    order.forEach((v, i) => {
      for (let c = 0; c < 3; c++) {
        pos[i * 4 + c] = clampInt(a.position[v * 3 + c] / UNIT, 32767);
        nor[i * 4 + c] = clampInt(a.normal[v * 3 + c], 127);
      }
      for (let c = 0; c < 2; c++) uv[i * 2 + c] = Math.max(0, Math.min(65535, Math.round(a.uv[v * 2 + c] * 65535)));
      let left = 255;
      for (let c = 3; c > 0; c--) {
        const w = Math.round(a.weights[v * 4 + c] * 255);
        weights[i * 4 + c] = w;
        left -= w;
      }
      weights[i * 4] = left;
      for (let c = 0; c < 4; c++) bones[i * 4 + c] = a.weights[v * 4 + c] > 0 ? a.bones[v * 4 + c] : a.bones[v * 4];
      part[i * 4] = a.part[v];
      for (let c = 0; c < 3; c++) blink[i * 4 + c] = clampInt(Math.max(-1, Math.min(1, a.blink[v * 3 + c] / BLINK)), 127);
    });
    const three = (src, T, norm) => {
      const x = new T(n * 3);
      for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) x[i * 3 + c] = src[i * 4 + c];
      return doc.createAccessor().setType('VEC3').setArray(x).setNormalized(norm).setBuffer(buffer);
    };
    const prim = doc
      .createPrimitive()
      .setMaterial(material)
      .setIndices(doc.createAccessor().setType('SCALAR').setArray(local).setBuffer(buffer))
      .setAttribute('POSITION', three(pos, Int16Array, true))
      .setAttribute('NORMAL', three(nor, Int8Array, true))
      .setAttribute('TEXCOORD_0', doc.createAccessor().setType('VEC2').setArray(uv).setNormalized(true).setBuffer(buffer))
      .setAttribute('_BONES', doc.createAccessor().setType('VEC4').setArray(bones).setBuffer(buffer))
      .setAttribute('_WEIGHTS', doc.createAccessor().setType('VEC4').setArray(weights).setNormalized(true).setBuffer(buffer))
      .setAttribute('_BLINK', doc.createAccessor().setType('VEC4').setArray(blink).setNormalized(true).setBuffer(buffer))
      .setAttribute('_PART', doc.createAccessor().setType('VEC4').setArray(part).setBuffer(buffer));
    scene.addChild(doc.createNode(`lod${level}`).setMesh(doc.createMesh(`lod${level}`).addPrimitive(prim)).setScale([UNIT, UNIT, UNIT]));
    counts.push(index.length / 3);
  });
  mkdirSync(out, { recursive: true });
  const io = new NodeIO().registerExtensions([KHRMeshQuantization, KHRTextureBasisu, EXTMeshoptCompression]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
  const glb = await io.writeBinary(doc);
  writeFileSync(join(out, `${id}.glb`), glb);
  console.log(`${id}: ${counts.join(' / ')} triangles, ${(glb.length / 1e6).toFixed(2)} MB (colour ${(color.getImage().length / 1e6).toFixed(2)}, relief ${(normal.getImage().length / 1e6).toFixed(2)})`);
}

const ids = process.argv.slice(2).length ? process.argv.slice(2) : readdirSync(raw).filter((f) => f.endsWith('.json')).map((f) => f.slice(0, -5));
for (const id of ids) await pack(id);
