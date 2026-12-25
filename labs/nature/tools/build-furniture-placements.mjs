/**
 * Copies the surveyed furniture spots of the campus props track into a file the game can load:
 *
 *   blender/landmarks/campus_props/furniture_placements.json   where each thing stands
 *   blender/landmarks/campus_props/furniture.json              light position and sizes per kind
 *   public/models/landmarks/campus_props/<kind>[_lod1].glb     the foot of each model (vertices below 0.25 m)
 *     -> public/models/nature/furniture/campus_props.json
 *
 * Same input, same bytes: sorted keys, sorted items, fixed rounding, no dates.
 *   node labs/nature/tools/build-furniture-placements.mjs [--check]
 * This belongs in the data pipeline (`npm run data`); it is here until the lead moves it.
 */
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const SRC = join(ROOT, 'blender/landmarks/campus_props');
const MODELS = 'models/landmarks/campus_props/';
const OUT = join(ROOT, 'public/models/nature/furniture/campus_props.json');
const FOOT_BELOW = 0.25;

const r3 = (v) => Math.round(v * 1000) / 1000 || 0;
const read = (f) => JSON.parse(readFileSync(f, 'utf8'));

/** Bounds of the whole model, and of the part of it that stands on the ground. */
function boundsOf(file) {
  const b = readFileSync(file);
  const jsonLength = b.readUInt32LE(12);
  const gltf = JSON.parse(b.subarray(20, 20 + jsonLength).toString('utf8'));
  const bin = b.subarray(20 + jsonLength + 8);
  const all = { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] };
  const foot = { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] };
  for (const mesh of gltf.meshes ?? []) {
    for (const prim of mesh.primitives) {
      const acc = gltf.accessors[prim.attributes.POSITION];
      const view = gltf.bufferViews[acc.bufferView];
      if (acc.componentType !== 5126 || view.extensions) throw new Error(`${file}: positions are not plain floats`);
      const stride = view.byteStride ?? 12;
      const start = (view.byteOffset ?? 0) + (acc.byteOffset ?? 0);
      for (let i = 0; i < acc.count; i++) {
        const p = [0, 1, 2].map((k) => bin.readFloatLE(start + i * stride + k * 4));
        for (const box of p[1] <= FOOT_BELOW ? [all, foot] : [all]) {
          for (let k = 0; k < 3; k++) {
            box.min[k] = Math.min(box.min[k], p[k]);
            box.max[k] = Math.max(box.max[k], p[k]);
          }
        }
      }
    }
  }
  return { bbox: { max: all.max.map(r3), min: all.min.map(r3) }, foot: { max: [r3(foot.max[0]), r3(foot.max[2])], min: [r3(foot.min[0]), r3(foot.min[2])] } };
}

const kinds = read(join(SRC, 'furniture.json'));
const models = {};
for (const kind of Object.keys(kinds).sort()) {
  const files = { lod0: `${kind}.glb`, lod1: `${kind}_lod1.glb` };
  for (const f of Object.values(files)) if (!existsSync(join(ROOT, 'public', MODELS, f))) throw new Error(`${MODELS}${f} is missing`);
  const model = { ...boundsOf(join(ROOT, 'public', MODELS, files.lod0)), files };
  if (Array.isArray(kinds[kind].light)) model.light = kinds[kind].light.map(r3);
  model.triangles = { lod0: kinds[kind].lod0.triangles, lod1: kinds[kind].lod1.triangles };
  models[kind] = model;
}

const items = read(join(SRC, 'furniture_placements.json'))
  .map((p) => ({ bearing: Math.round(p.bearing * 100) / 100 || 0, id: String(p.id), kind: String(p.kind), x: r3(p.x), z: r3(p.z) }))
  .sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
for (const it of items) {
  if (!models[it.kind]) throw new Error(`${it.id}: no model for kind "${it.kind}"`);
  if (![it.x, it.z, it.bearing].every(Number.isFinite)) throw new Error(`${it.id}: no position`);
  if (it.id.includes(':')) throw new Error(`${it.id}: ids may not contain ":"`);
}
if (new Set(items.map((i) => i.id)).size !== items.length) throw new Error('two items share an id');

const text = `${JSON.stringify({ dir: MODELS, format: 1, from: 'blender/landmarks/campus_props (furniture_placements.json, furniture.json, model bounds)', items, models }, null, 1)}\n`;
if (process.argv.includes('--check')) {
  if (!existsSync(OUT) || readFileSync(OUT, 'utf8') !== text) {
    console.error('public/models/nature/furniture/campus_props.json is out of date: run node labs/nature/tools/build-furniture-placements.mjs');
    process.exit(1);
  }
  console.log('campus_props.json is up to date');
} else {
  writeFileSync(OUT, text);
  const by = {};
  for (const it of items) by[it.kind] = (by[it.kind] ?? 0) + 1;
  console.log(`${items.length} items, ${Object.keys(models).length} kinds -> ${OUT} (${text.length} bytes)`, by);
}
