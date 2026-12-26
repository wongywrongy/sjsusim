// Takes the old coffee nook out of square.glb without touching the rest: what lies in it is drawn by market.py in a zone of its own now,
// and a new light bake isn't needed for that. A second run changes nothing. Not needed after a full build_corner.py --light.
//   node blender/interiors/student_union/corner/trim.mjs
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { reorder } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const file = 'public/models/interiors/student_union_corner/square.glb';
const [U1, V0] = [-65.66, 12.44]; // the nook in the building's grid: u below, v above
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(file);
doc.setLogger({ debug() {}, info() {}, warn: console.warn, error: console.error });
for (const node of doc.getRoot().listNodes()) {
  const [t, s] = [node.getTranslation(), node.getScale()];
  for (const p of node.getMesh()?.listPrimitives() ?? []) {
    const index = p.getIndices();
    const at = p.getAttribute('POSITION').getArray();
    const old = index.getArray();
    const inside = (i) => at[i * 3] * s[0] + t[0] < U1 && -(at[i * 3 + 2] * s[2] + t[2]) > V0;
    const keep = [];
    for (let k = 0; k < old.length; k += 3) if (!(inside(old[k]) && inside(old[k + 1]) && inside(old[k + 2]))) keep.push(old[k], old[k + 1], old[k + 2]);
    if (keep.length === old.length) continue;
    console.log(`${old.length / 3} -> ${keep.length / 3} triangles`);
    index.setArray(new old.constructor(keep));
  }
}
await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' })); // drops the corners nobody uses any more
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
await io.write(file, doc);
