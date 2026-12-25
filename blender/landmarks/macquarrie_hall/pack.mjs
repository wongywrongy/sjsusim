#!/usr/bin/env node
// Packs an uncompressed GLB from Blender for the web:
//   node pack.mjs <in.glb> <out.glb> [generator]
// Blender's own meshopt export rounds positions to about 3 cm on a mesh this size, too coarse for 5 cm mullions.
// Here positions keep 16 bits (1.4 mm), normals and colours 8 bits, and texture coordinates about 2 mm.
// Nodes named door_* keep their hinge transform: the mesh moves to a child node before positions are rescaled.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, prune, quantize, reorder } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const [src, dst, generator] = process.argv.slice(2);
if (!src || !dst) { console.error('usage: node pack.mjs <in.glb> <out.glb> [generator]'); process.exit(2); }
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(src);
const root = doc.getRoot();
root.getAsset().generator = generator || 'build.py';

for (const node of root.listNodes()) {
  const mesh = node.getMesh();
  if (!mesh || !node.getName().startsWith('door_')) continue;
  node.addChild(doc.createNode(`${node.getName()}_leaf`).setMesh(mesh));
  node.setMesh(null);
}

const STEP = 4096;
for (const mesh of root.listMeshes()) {
  for (const prim of mesh.listPrimitives()) {
    const uv = prim.getAttribute('TEXCOORD_0');
    if (uv) uv.setArray(Float32Array.from(uv.getArray(), (x) => Math.round(x * STEP) / STEP));
    const col = prim.getAttribute('COLOR_0');
    if (col && col.getElementSize() === 4) { // alpha is always 1: drop it
      const a = [0, 0, 0, 0];
      const out = new Float32Array(col.getCount() * 3);
      for (let i = 0; i < col.getCount(); i++) { col.getElement(i, a); out.set(a.slice(0, 3), i * 3); }
      prim.setAttribute('COLOR_0', doc.createAccessor().setType('VEC3').setArray(out).setBuffer(col.getBuffer()));
    }
  }
}
await doc.transform(
  dedup(),
  prune({ keepAttributes: true, keepSolidTextures: true }),
  quantize({ quantizePosition: 16, quantizeNormal: 8, quantizeTexcoord: 14, quantizeColor: 8 }),
  reorder({ encoder: MeshoptEncoder, target: 'size' }),
);
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
await io.write(dst, doc);
