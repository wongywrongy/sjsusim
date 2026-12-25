#!/usr/bin/env node
// Packs an uncompressed GLB from Blender for the web:  node pack.mjs <in.glb> <out.glb>
// Blender's own meshopt export rounds positions to about 3 cm on a building this long, wider than the panel joints and
// window frames here. This keeps 16 bits over the mesh (about 2 mm), lightmap coordinates to 14 bits, repeating texture
// coordinates to 1/4096 of a repeat, normals and colours to 8 bits.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { prune, quantize, reorder } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const [src, dst] = process.argv.slice(2);
if (!src || !dst) { console.error('usage: node pack.mjs <in.glb> <out.glb>'); process.exit(2); }
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(src);
doc.getRoot().getAsset().generator = 'blender/landmarks/campus_village/build.py';
const STEP = 4096;
for (const mesh of doc.getRoot().listMeshes()) {
  for (const prim of mesh.listPrimitives()) {
    const uv = prim.getAttribute('TEXCOORD_0');
    if (uv) uv.setArray(Float32Array.from(uv.getArray(), (x) => Math.round(x * STEP) / STEP));
  }
}
await doc.transform(
  prune({ keepAttributes: true, keepSolidTextures: true }),
  quantize({ quantizePosition: 16, quantizeNormal: 8, quantizeTexcoord: 14, quantizeColor: 8 }),
  reorder({ encoder: MeshoptEncoder, target: 'size' }),
);
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
await io.write(dst, doc);
