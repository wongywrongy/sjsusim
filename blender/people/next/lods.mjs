// Stage 5: fewer triangles. node blender/people/next/lods.mjs   (called by bake.py, plain files in and out)
// Every vertex that stays is a vertex of the fine mesh, so place, picture and bones never change between the versions.
import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier } from 'meshoptimizer';

await MeshoptSimplifier.ready;
const dir = process.argv[2];
for (const job of JSON.parse(readFileSync(`${dir}/jobs.json`, 'utf8'))) {
  const f32 = (n) => { const b = readFileSync(`${dir}/${job.name}.${n}`); return new Float32Array(b.buffer, b.byteOffset, b.byteLength / 4); };
  const pos = f32('pos'), att = f32('att');
  const b = readFileSync(`${dir}/${job.name}.tri`);
  let index = new Uint32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
  const lock = new Uint8Array(readFileSync(`${dir}/${job.name}.lock`));
  const got = [];
  job.targets.forEach((target, k) => {
    const flags = job.prune && k >= job.prune ? ['Prune'] : [];
    let [out, error] = MeshoptSimplifier.simplifyWithAttributes(index, pos, 3, att, 6, job.weights, k < 1 ? lock : null, target * 3, 1, flags);
    // Seams keep it from going low enough: then without regard for them.
    if (out.length > target * 3 * 1.15) [out, error] = MeshoptSimplifier.simplifySloppy(index, pos, 3, null, target * 3, 1);
    writeFileSync(`${dir}/${job.name}.lod${k}`, new Uint8Array(out.buffer, out.byteOffset, out.byteLength));
    got.push(`${out.length / 3}/${target}~${(error * 1000).toFixed(1)}`);
    if (k === 0) index = out.slice();
  });
  console.log(job.name, got.join('  '));
}
