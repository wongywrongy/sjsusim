// Which parts of the outside model stand inside the rooms? node blender/interiors/kit/intrude.mjs <name>
// Prints one line per connected piece and room, with the full size of its triangles, in the building's grid: a cut box has to
// hold them whole. What `B.cuts` already takes out is left out. Common finds: footings that end below the
// ceiling of a cellar, lift houses on the roof, inner sides of walls. Hide whole objects with `hideExterior`; box in the rest.
import { existsSync, readFileSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';

const D = JSON.parse(readFileSync(`public/data/interiors/${process.argv[2]}.json`, 'utf8'));
const manifest = JSON.parse(readFileSync('public/data/manifest.json', 'utf8'));
const e = (manifest.buildings ?? manifest).find((b) => b.id === D.id);
const file = `public/${e?.model?.path}`;
if (!existsSync(file)) throw new Error(`no outside model for ${D.id}`);
await MeshoptDecoder.ready;
const doc = await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).read(file);
const [c, s] = [Math.cos((D.frame.yawDeg * Math.PI) / 180), Math.sin((D.frame.yawDeg * Math.PI) / 180)];
const [dx, dz] = [e.anchor[0] - D.frame.x, e.anchor[2] - D.frame.z];
const base = (e.baseY ?? 0) - (D.heights === 'local-y' ? 0 : (e.baseY ?? 0));
const hidden = new Set(D.hideExterior ?? []);
const inRing = (ring, u, v) => {
  let odd = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [[a, b], [p, q]] = [ring[i], ring[j]];
    if (b > v !== q > v && u < ((p - a) * (v - b)) / (q - b) + a) odd = !odd;
  }
  return odd;
};
const found = new Map();
for (const node of doc.getRoot().listNodes()) {
  const mesh = node.getMesh();
  let off = !mesh;
  for (let n = node; n; n = n.getParentNode()) off ||= hidden.has(n.getName());
  if (off) continue;
  const M = node.getWorldMatrix();
  for (const prim of mesh.listPrimitives()) {
    const P = prim.getAttribute('POSITION');
    const I = prim.getIndices();
    const at = (t) => (I ? I.getScalar(t) : t);
    const q = [];
    for (let i = 0, v = []; i < P.getCount(); i++) {
      P.getElement(i, v);
      const [x, y, z] = [0, 1, 2].map((k) => M[k] * v[0] + M[4 + k] * v[1] + M[8 + k] * v[2] + M[12 + k]);
      q.push([(x + dx) * c - (z + dz) * s, -(x + dx) * s - (z + dz) * c, y + base]);
    }
    const up = new Map(); // pieces: triangles that share a corner
    const root = (k) => {
      while (up.get(k) !== k) up.set(k, up.get(up.get(k))), (k = up.get(k));
      return k;
    };
    const key = (i) => q[i].map((x) => x.toFixed(2)).join();
    const n = I ? I.getCount() : P.getCount();
    for (let t = 0; t < n; t += 3) {
      const k = [0, 1, 2].map((d) => key(at(t + d)));
      for (const x of k) if (!up.has(x)) up.set(x, x);
      up.set(root(k[0]), root(k[1]));
      up.set(root(k[1]), root(k[2]));
    }
    for (let t = 0; t < n; t += 3) {
      const T = [0, 1, 2].map((d) => q[at(t + d)]);
      if ((D.cutExterior ?? []).some((b) => T.every((p) => p[0] > b[0] && p[1] > b[1] && p[2] > b[2] && p[0] < b[3] && p[1] < b[4] && p[2] < b[5]))) continue;
      const long = Math.max(...[0, 1, 2].map((d) => Math.hypot(...[0, 1, 2].map((k) => T[d][k] - T[(d + 1) % 3][k]))));
      const m = Math.max(2, Math.min(24, Math.ceil(long / 0.6)));
      for (let i = 0; i <= m; i++)
        for (let j = 0; j <= m - i; j++) {
          const p = [0, 1, 2].map((k) => (T[0][k] * i + T[1][k] * j + T[2][k] * (m - i - j)) / m);
          for (const r of D.rooms) {
            if (p[2] < r.lo + 0.05 || p[2] > r.hi - 0.05 || !inRing(r.ring, p[0], p[1])) continue;
            const id = [r.id, node.getName(), prim.getMaterial()?.getName(), root(key(at(t)))].join('|');
            let f = found.get(id);
            if (!f) found.set(id, (f = { lo: [...p], hi: [...p] }));
            for (const c of T) for (let k = 0; k < 3; k++) (f.lo[k] = Math.min(f.lo[k], c[k])), (f.hi[k] = Math.max(f.hi[k], c[k]));
          }
        }
    }
  }
}
for (const [id, f] of [...found].sort(([a], [b]) => (a < b ? -1 : 1))) {
  const [room, node, material] = id.split('|');
  console.log(room.padEnd(14), `${node} ${material}`.padEnd(36), ...['u', 'v', 'h'].map((a, k) => `${a} ${f.lo[k].toFixed(2)}..${f.hi[k].toFixed(2)}`));
}
