#!/usr/bin/env node
// The Student Union's south entrance and dining terrace up close -> public/models/landmarks/student_union_corner.glb
// and student_union_corner_{a,b}.ktx2 beside it. Seen only where shared/corner.ts says so (src/corner/exterior/).
//
//   node blender/landmarks/student_union/corner.mjs [--samples 256] [--cpu] [--refit]
//        --refit: keep the light traced last (after changing the age in corner.py)
//
// Needs the arrays of the light model and what stands around it in .tmp/bake/student_union (left there by
// tools/bake/bake.mjs student_union --force --to .tmp/bake/out, which leaves public/ alone).
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { quantize, reorder } from '@gltf-transform/functions';
import { encodeToKTX2 } from 'ktx2-encoder';
import { MeshoptEncoder } from 'meshoptimizer';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const work = join(root, '.tmp/bake/su_corner');
const out = join(root, 'public/models/landmarks/student_union_corner');
const args = process.argv.slice(2);
const python = [join(root, '.venv/Scripts/python.exe'), join(root, '.venv/bin/python')].find(existsSync) ?? 'python';
const run = (cmd, a) => {
  const r = spawnSync(cmd, a, { cwd: root, encoding: 'utf8', env: { ...process.env, PYTHONUTF8: '1' }, maxBuffer: 1e8 });
  const text = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  for (const l of text.split(/\r?\n/)) if (/^\[(corner|trace|gpu|atlas\] done)/.test(l)) console.log(l);
  if (r.status !== 0) throw new Error(text.slice(-3000));
};
const step = (what) => run(python, ['blender/landmarks/student_union/corner.py', what]);

if (!args.includes('--refit')) {
  step('prepare');
  const cpu = args.includes('--cpu');
  run(process.execPath, ['tools/blender.mjs', ...(cpu ? [] : ['--gpu']), 'blender/bake/trace.py', '--', '.tmp/bake/su_corner', '--samples', args.includes('--samples') ? args[args.indexOf('--samples') + 1] : '256', ...(cpu ? ['--cpu'] : [])]);
}
step('finish');

const info = JSON.parse(readFileSync(join(work, 'glb.json'), 'utf8'));
const bin = readFileSync(join(work, 'glb.bin'));
const doc = new Document();
doc.createBuffer();
const mat = doc.createMaterial('su_corner');
const scene = doc.createScene();
const top = doc.createNode('su_corner').setExtras({ cuts: info.cuts, places: info.places });
scene.addChild(top);
for (const p of info.parts) {
  const take = (key, T) => { const [at, n] = p[key]; return new T(bin.buffer.slice(bin.byteOffset + at, bin.byteOffset + at + n * T.BYTES_PER_ELEMENT)); };
  const acc = (key, T, type, norm = false) => doc.createAccessor().setArray(take(key, T)).setType(type).setNormalized(norm);
  const prim = doc.createPrimitive().setMaterial(mat).setIndices(acc('tri', Uint32Array, 'SCALAR'))
    .setAttribute('POSITION', acc('p', Float32Array, 'VEC3')).setAttribute('NORMAL', acc('n', Float32Array, 'VEC3'))
    .setAttribute('TEXCOORD_0', acc('uv', Float32Array, 'VEC2')).setAttribute('TEXCOORD_1', acc('uv1', Float32Array, 'VEC2')).setAttribute('COLOR_0', acc('col', Uint8Array, 'VEC4', true));
  top.addChild(doc.createNode(p.name).setMesh(doc.createMesh(p.name).addPrimitive(prim)));
  console.log(`[corner] ${p.name}: ${p.triangles} triangles, ${p.vertices} vertices`);
}
await MeshoptEncoder.ready;
await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }), quantize({ pattern: /^(POSITION|NORMAL|TEXCOORD_1)$/, quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 16 }));
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
const glb = await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder }).writeBinary(doc);
writeFileSync(`${out}.glb`, glb);
console.log(`[corner] ${out}.glb ${(glb.length / 1e6).toFixed(2)} MB`);

const log = console.log;
for (const side of ['a', 'b']) {
  const data = new Uint8Array(readFileSync(join(work, `${side}.rgba`)));
  console.log = () => {};
  const k = await encodeToKTX2(data, { isUASTC: true, uastcLDRQualityLevel: 2, enableRDO: true, rdoQualityLevel: 0.8, needSupercompression: true, generateMipmap: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false, enableDebug: false, imageDecoder: async () => ({ data, width: info.size, height: info.size }) }).finally(() => { console.log = log; });
  writeFileSync(`${out}_${side}.ktx2`, k);
  console.log(`[corner] ${out}_${side}.ktx2 ${(k.length / 1e6).toFixed(2)} MB`);
}
