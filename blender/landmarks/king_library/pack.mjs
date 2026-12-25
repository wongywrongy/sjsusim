#!/usr/bin/env node
// Packs an uncompressed GLB from Blender for the web:  node pack.mjs <in.glb> <out.glb>
// Blender's own meshopt export rounds positions to 31 mm at 32 m and more from the origin, which is wider than the
// panel joints and window frames here. This keeps 16 bits over the mesh (under 2 mm), swatch texture coordinates to
// 14 bits, panel texture coordinates to 1/4096 of a repeat (2 mm), normals to 8 bits.
// door_* objects turn about their own origin (the hinge). Position scaling sits on a node, so their mesh first moves to
// a child node; the named node keeps the clean hinge transform.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, prune, quantize, reorder } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const [src, dst] = process.argv.slice(2);
if (!src || !dst) { console.error('usage: node pack.mjs <in.glb> <out.glb>'); process.exit(2); }
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(src);
const root = doc.getRoot();
root.getAsset().generator = 'blender/landmarks/king_library/build.py';

for (const node of root.listNodes()) {
  const mesh = node.getMesh();
  if (!mesh || !node.getName().startsWith('door_')) continue;
  node.addChild(doc.createNode(`${node.getName()}_mesh`).setMesh(mesh));
  node.setMesh(null);
}
const STEP = 4096;
for (const mesh of root.listMeshes()) {
  for (const prim of mesh.listPrimitives()) {
    const uv = prim.getAttribute('TEXCOORD_0');
    if (uv) uv.setArray(Float32Array.from(uv.getArray(), (x) => Math.round(x * STEP) / STEP));
  }
}
await doc.transform(
  dedup(),
  prune({ keepAttributes: true, keepSolidTextures: true }),
  quantize({ quantizePosition: 16, quantizeNormal: 8, quantizeTexcoord: 14 }),
  reorder({ encoder: MeshoptEncoder, target: 'size' }),
);
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
await io.write(dst, doc);
