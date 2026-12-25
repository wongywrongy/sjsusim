// Compress the plain GLB that Blender wrote, without moving anything visibly:
//   node blender/landmarks/event_center/pack.mjs in.glb out.glb
// Blender's own meshopt export would round this 160 m long building to centimetres. Here positions stay float32, snapped to
// 1/1024 m (node origins, and so door hinges, stay where they are); normals, tints and lightmap UVs are quantized; then
// everything goes through EXT_meshopt_compression.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, prune, quantize, reorder, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const [src, dst] = process.argv.slice(2);
if (!src || !dst) { console.error('usage: pack.mjs in.glb out.glb'); process.exit(2); }
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(src);
doc.setLogger({ debug() {}, info() {}, warn: console.warn, error: console.error });
doc.getRoot().getAsset().generator = 'event_center/build.py';

const seen = new Set();
const snap = (acc, step) => {
  if (!acc || seen.has(acc)) return;
  seen.add(acc);
  const a = acc.getArray();
  for (let i = 0; i < a.length; i++) a[i] = Math.round(a[i] / step) * step;
  acc.setArray(a);
};
for (const mesh of doc.getRoot().listMeshes()) {
  for (const prim of mesh.listPrimitives()) {
    snap(prim.getAttribute('POSITION'), 1 / 1024);
    const uv0 = prim.getAttribute('TEXCOORD_0');
    if (!uv0) continue;
    // the far model has no textures, but glTF counts UV sets from 0, so an empty first set keeps the lightmap on set 1
    if (prim.getMaterial()?.getBaseColorTexture()) snap(uv0, 1 / 8192);
    else uv0.setArray(new Float32Array(uv0.getCount() * 2));
  }
}
await doc.transform(
  dedup(),
  weld(),
  quantize({ pattern: /^(NORMAL|COLOR_0|TEXCOORD_1)$/, quantizeNormal: 8, quantizeColor: 8, quantizeTexcoord: 16 }),
  reorder({ encoder: MeshoptEncoder, target: 'size' }),
  prune({ keepAttributes: true, keepLeaves: true }),
);
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
await io.write(dst, doc);
