// Reading and writing landmark GLBs for the bake: triangles in model space, corner by corner, whatever the file's
// compression, quantization or vertex order is.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

export async function makeIO() {
  await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
  return new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
}

/** Every element of an accessor as plain numbers (dequantized). */
export function read(acc) {
  const n = acc.getCount();
  const w = acc.getElementSize();
  const out = new Float64Array(n * w);
  const el = new Array(w).fill(0);
  for (let i = 0; i < n; i++) {
    acc.getElement(i, el);
    for (let k = 0; k < w; k++) out[i * w + k] = el[k];
  }
  return out;
}

/** Primitives placed in the default scene, in a fixed order: [{ node, prim, material, matrix }]. */
export function placed(doc) {
  const root = doc.getRoot();
  const scene = root.getDefaultScene() ?? root.listScenes()[0];
  const list = [];
  scene.traverse((node) => {
    const mesh = node.getMesh();
    if (!mesh) return;
    for (const prim of mesh.listPrimitives()) {
      if (prim.getMode() !== 4) continue;
      list.push({ node, prim, material: prim.getMaterial(), matrix: node.getWorldMatrix() });
    }
  });
  const shared = new Set();
  for (const p of list) {
    if (shared.has(p.prim)) throw new Error(`mesh "${p.node.getName()}" is placed twice: two places cannot share one baked picture`);
    shared.add(p.prim);
  }
  return list;
}

/** Index list of a primitive, made up when it has none. */
export function indices(prim) {
  const idx = prim.getIndices();
  if (idx) return Uint32Array.from(idx.getArray());
  return Uint32Array.from({ length: prim.getAttribute('POSITION').getCount() }, (_, i) => i);
}

/** Corners in model space: { pos, nrm } as Float32Array of 9 per triangle, and the triangle count. */
export function corners({ prim, matrix: m }) {
  const P = read(prim.getAttribute('POSITION'));
  const N = read(prim.getAttribute('NORMAL'));
  const I = indices(prim);
  const pos = new Float32Array(I.length * 3);
  const nrm = new Float32Array(I.length * 3);
  // Normal matrix = rotation here: landmark nodes are only moved, turned and scaled evenly.
  for (let c = 0; c < I.length; c++) {
    const v = I[c] * 3;
    const [x, y, z] = [P[v], P[v + 1], P[v + 2]];
    const [a, b, d] = [N[v], N[v + 1], N[v + 2]];
    const nx = m[0] * a + m[4] * b + m[8] * d;
    const ny = m[1] * a + m[5] * b + m[9] * d;
    const nz = m[2] * a + m[6] * b + m[10] * d;
    const l = Math.hypot(nx, ny, nz) || 1;
    pos[c * 3] = m[0] * x + m[4] * y + m[8] * z + m[12];
    pos[c * 3 + 1] = m[1] * x + m[5] * y + m[9] * z + m[13];
    pos[c * 3 + 2] = m[2] * x + m[6] * y + m[10] * z + m[14];
    nrm[c * 3] = nx / l;
    nrm[c * 3 + 1] = ny / l;
    nrm[c * 3 + 2] = nz / l;
  }
  return { pos, nrm, triangles: I.length / 3 };
}
