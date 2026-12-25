#!/usr/bin/env node
// Reads a packed GLB and writes its triangles for check.py:  node dump.mjs <in.glb> <out.f32>
// out.f32: float32 x, y, z of every corner, model space; stdout: one JSON line with nodes, counts and textures.
import { writeFileSync, statSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';

const [src, dst] = process.argv.slice(2);
await MeshoptDecoder.ready;
const doc = await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).read(src);
const root = doc.getRoot();
const out = [];
const nodes = [];
let draws = 0;
let uv1 = true;
for (const node of root.listNodes()) {
  nodes.push({ name: node.getName(), at: node.getWorldTranslation(), mesh: !!node.getMesh() });
  const mesh = node.getMesh();
  if (!mesh) continue;
  const m = node.getWorldMatrix();
  for (const prim of mesh.listPrimitives()) {
    draws++;
    uv1 &&= !!prim.getAttribute('TEXCOORD_1');
    const pos = prim.getAttribute('POSITION');
    const idx = prim.getIndices();
    const p = [0, 0, 0];
    for (let i = 0; i < idx.getCount(); i++) {
      pos.getElement(idx.getScalar(i), p);
      for (let r = 0; r < 3; r++) out.push(m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r]);
    }
  }
}
writeFileSync(dst, Buffer.from(Float32Array.from(out).buffer));
const textures = root.listTextures().map((t) => ({ name: t.getName(), size: t.getSize(), bytes: t.getImage().byteLength }));
console.log(JSON.stringify({ bytes: statSync(src).size, triangles: out.length / 9, draws, uv1, materials: root.listMaterials().length, textures, nodes }));
