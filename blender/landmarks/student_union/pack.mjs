// Compress a plain GLB from Blender for the web, without moving anything visibly.
//   node blender/landmarks/student_union/pack.mjs in.glb out.glb
// Positions stay float32 but are snapped to 1/1024 m, so they keep their node origins (door hinges) and compress well.
// Normals, tints and the lightmap UVs are quantized, then everything goes through EXT_meshopt_compression.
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
    snap(prim.getAttribute('TEXCOORD_0'), 1 / 8192);
    // the tint is only read by the panel and concrete materials
    const name = prim.getMaterial()?.getName() ?? '';
    if (!/^su_(panel|concrete)/.test(name)) for (const s of prim.listSemantics()) if (s.startsWith('COLOR')) prim.setAttribute(s, null);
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
