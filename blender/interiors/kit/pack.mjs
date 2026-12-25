// Compresses GLB files written by mesh.py: orders triangles and vertices, then EXT_meshopt_compression. Nothing moves.
//   node blender/interiors/kit/pack.mjs <in dir> <out dir> <file>...
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { reorder, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import path from 'node:path';

const [src, dst, ...names] = process.argv.slice(2);
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
for (const name of names) {
  const doc = await io.read(path.join(src, name));
  doc.setLogger({ debug() {}, info() {}, warn: console.warn, error: console.error });
  await doc.transform(weld(), reorder({ encoder: MeshoptEncoder, target: 'size' }));
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  await io.write(path.join(dst, name), doc);
}
