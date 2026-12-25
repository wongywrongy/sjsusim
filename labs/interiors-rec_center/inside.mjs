// Which exterior triangles stand inside a box of the interior grid? node inside.mjs u0 v0 h0 u1 v1 h1
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import { readFileSync } from 'node:fs';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const [u0, v0, h0, u1, v1, h1] = process.argv.slice(2).map(Number);
const e = JSON.parse(readFileSync('public/data/manifest.json', 'utf8')).buildings.find((b) => b.id === 'w1078136775');
const doc = await io.read('public/models/landmarks/rec_center.glb');
const c = Math.cos((30.67 * Math.PI) / 180), s = Math.sin((30.67 * Math.PI) / 180);
for (const node of doc.getRoot().listNodes()) {
  const mesh = node.getMesh(); if (!mesh) continue;
  const M = node.getWorldMatrix();
  for (const p of mesh.listPrimitives()) {
    const pos = p.getAttribute('POSITION'), idx = p.getIndices(); const t = [0, 0, 0];
    const g = (i) => { pos.getElement(i, t); const x = M[0]*t[0]+M[4]*t[1]+M[8]*t[2]+M[12]+e.anchor[0], y = M[1]*t[0]+M[5]*t[1]+M[9]*t[2]+M[13]+(e.anchor[1]??0), z = M[2]*t[0]+M[6]*t[1]+M[10]*t[2]+M[14]+e.anchor[2];
      return [(x-301.4)*c+(87.75-z)*s, (87.75-z)*c-(x-301.4)*s, y]; };
    let n = 0; const b = [1e9,1e9,1e9,-1e9,-1e9,-1e9]; let first = null;
    for (let i = 0; i < idx.getCount(); i += 3) {
      const q = [0,1,2].map((k) => g(idx.getScalar(i+k)));
      const m = [0,1,2].map((k) => (q[0][k]+q[1][k]+q[2][k])/3);
      if (m[0]>u0&&m[0]<u1&&m[1]>v0&&m[1]<v1&&m[2]>h0&&m[2]<h1) { n++; first ??= q; for (const r of q) for (let k=0;k<3;k++){b[k]=Math.min(b[k],r[k]);b[k+3]=Math.max(b[k+3],r[k]);} }
    }
    if (n) console.log(node.getName(), p.getMaterial()?.getName(), n, 'triangles', b.map((x)=>x.toFixed(2)).join(' '), 'e.g.', JSON.stringify(first.map((r)=>r.map((x)=>+x.toFixed(2)))));
  }
}
