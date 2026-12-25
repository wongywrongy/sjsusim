#!/usr/bin/env node
// Read a GLB back and print what is really in it, as one JSON object.
//   node blender/lib/inspect_glb.mjs public/models/landmarks/tower_hall.glb [--pretty]
// Reports: world-space bounding box (game frame: +X east, +Y up, -Z north), triangles, vertices, draw calls
// (primitives), materials, textures with pixel sizes and bytes, extensions, file size, and both UV sets as they
// come out of the compressed file:
//   uv0  range, and per material the meters one texture repeat covers (real-world scale check)
//   uv1  range, share of the lightmap square that is used, and the share of used texels hit by more than one
//        triangle (overlap; must be about 0)
// Used by blender/lib/gltf.py to verify exports; landmark scripts and the lead can run it by hand.
import { readFileSync, statSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const args = process.argv.slice(2);
const pretty = args.includes('--pretty');
const file = args.find((a) => !a.startsWith('--'));
if (!file) { console.error('usage: node blender/lib/inspect_glb.mjs <file.glb> [--pretty]'); process.exit(2); }

await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });

const bytes = statSync(file).size;
// JSON chunk, for things gltf-transform normalizes away (asset, raw extension lists, buffer sizes).
const raw = readFileSync(file);
const jsonLen = raw.readUInt32LE(12);
const gltf = JSON.parse(raw.subarray(20, 20 + jsonLen).toString('utf8'));

let doc;
try {
  doc = await io.read(file);
} catch (e) {
  console.log(JSON.stringify({ file, bytes, error: String(e.message || e), extensionsUsed: gltf.extensionsUsed ?? [], extensionsRequired: gltf.extensionsRequired ?? [] }));
  process.exit(1);
}
const root = doc.getRoot();

const min = [Infinity, Infinity, Infinity];
const max = [-Infinity, -Infinity, -Infinity];
let triangles = 0;
let vertices = 0;
let primitives = 0;
const perMaterial = new Map();
const attrs = new Set();

function mulPoint(m, x, y, z) {
  return [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14]];
}

// ---- lightmap coverage: rasterize every UV1 triangle at pixel centers with a top-left fill rule
const RES = 1024;
const hits = new Uint8Array(RES * RES);
const owns = (dx, dy) => dy > 0 || (dy === 0 && dx > 0);
function raster(ax, ay, bx, by, cx, cy) {
  ax *= RES; ay *= RES; bx *= RES; by *= RES; cx *= RES; cy *= RES;
  let area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
  if (area === 0) return;
  if (area < 0) { let t = bx; bx = cx; cx = t; t = by; by = cy; cy = t; area = -area; }
  const x0 = Math.max(0, Math.floor(Math.min(ax, bx, cx))), x1 = Math.min(RES - 1, Math.ceil(Math.max(ax, bx, cx)));
  const y0 = Math.max(0, Math.floor(Math.min(ay, by, cy))), y1 = Math.min(RES - 1, Math.ceil(Math.max(ay, by, cy)));
  const o0 = owns(bx - ax, by - ay), o1 = owns(cx - bx, cy - by), o2 = owns(ax - cx, ay - cy);
  for (let y = y0; y <= y1; y++) {
    const py = y + 0.5;
    for (let x = x0; x <= x1; x++) {
      const px = x + 0.5;
      const w0 = (bx - ax) * (py - ay) - (by - ay) * (px - ax);
      const w1 = (cx - bx) * (py - by) - (cy - by) * (px - bx);
      const w2 = (ax - cx) * (py - cy) - (ay - cy) * (px - cx);
      if ((w0 > 0 || (w0 === 0 && o0)) && (w1 > 0 || (w1 === 0 && o1)) && (w2 > 0 || (w2 === 0 && o2))) {
        const k = y * RES + x;
        if (hits[k] < 255) hits[k]++;
      }
    }
  }
}
const uv0 = { min: [Infinity, Infinity], max: [-Infinity, -Infinity] };
const uv1 = { min: [Infinity, Infinity], max: [-Infinity, -Infinity] };
let hasUv0 = false;
let hasUv1 = false;
function read(acc, width) {
  const n = acc.getCount();
  const out = new Float64Array(n * width);
  const el = new Array(width).fill(0);
  for (let i = 0; i < n; i++) { acc.getElement(i, el); for (let k = 0; k < width; k++) out[i * width + k] = el[k]; }
  return out;
}

const nodes = [];
for (const node of root.listNodes()) {
  const mesh = node.getMesh();
  nodes.push({ name: node.getName(), mesh: mesh?.getName() ?? null, translation: node.getTranslation(), rotation: node.getRotation(), scale: node.getScale() });
  if (!mesh) continue;
  const world = node.getWorldMatrix();
  for (const prim of mesh.listPrimitives()) {
    primitives++;
    const pos = prim.getAttribute('POSITION');
    const idx = prim.getIndices();
    const count = pos.getCount();
    const tris = (idx ? idx.getCount() : count) / 3;
    triangles += tris;
    vertices += count;
    for (const s of prim.listSemantics()) attrs.add(s);
    const mat = prim.getMaterial()?.getName() ?? '(none)';
    const m = perMaterial.get(mat) ?? { triangles: 0, vertices: 0, primitives: 0, area: 0, uvArea: 0 };
    m.triangles += tris; m.vertices += count; m.primitives += 1;
    perMaterial.set(mat, m);
    const P = read(pos, 3);
    for (let i = 0; i < count; i++) {
      const p = mulPoint(world, P[3 * i], P[3 * i + 1], P[3 * i + 2]);
      P[3 * i] = p[0]; P[3 * i + 1] = p[1]; P[3 * i + 2] = p[2];
      for (let k = 0; k < 3; k++) { if (p[k] < min[k]) min[k] = p[k]; if (p[k] > max[k]) max[k] = p[k]; }
    }
    const a0 = prim.getAttribute('TEXCOORD_0');
    const a1 = prim.getAttribute('TEXCOORD_1');
    const T0 = a0 ? read(a0, 2) : null;
    const T1 = a1 ? read(a1, 2) : null;
    for (const [T, box] of [[T0, uv0], [T1, uv1]]) {
      if (!T) continue;
      for (let i = 0; i < count; i++) {
        for (let k = 0; k < 2; k++) { const x = T[2 * i + k]; if (x < box.min[k]) box.min[k] = x; if (x > box.max[k]) box.max[k] = x; }
      }
    }
    hasUv0 ||= !!T0; hasUv1 ||= !!T1;
    const I = idx ? idx.getArray() : null;
    for (let t = 0; t < tris; t++) {
      const a = I ? I[3 * t] : 3 * t, b = I ? I[3 * t + 1] : 3 * t + 1, c = I ? I[3 * t + 2] : 3 * t + 2;
      const ux = P[3 * b] - P[3 * a], uy = P[3 * b + 1] - P[3 * a + 1], uz = P[3 * b + 2] - P[3 * a + 2];
      const vx = P[3 * c] - P[3 * a], vy = P[3 * c + 1] - P[3 * a + 1], vz = P[3 * c + 2] - P[3 * a + 2];
      const area = 0.5 * Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx);
      if (T0) {
        m.area += area;
        m.uvArea += 0.5 * Math.abs((T0[2 * b] - T0[2 * a]) * (T0[2 * c + 1] - T0[2 * a + 1]) - (T0[2 * b + 1] - T0[2 * a + 1]) * (T0[2 * c] - T0[2 * a]));
      }
      if (T1) raster(T1[2 * a], T1[2 * a + 1], T1[2 * b], T1[2 * b + 1], T1[2 * c], T1[2 * c + 1]);
    }
  }
}

const r3 = (a) => a.map((x) => Math.round(x * 1000) / 1000);
const textures = root.listTextures().map((t) => ({
  name: t.getName(), mime: t.getMimeType(), size: t.getSize(), bytes: t.getImage()?.byteLength ?? 0,
}));
const materials = root.listMaterials().map((m) => {
  const s = perMaterial.get(m.getName()) ?? { triangles: 0, vertices: 0, primitives: 0, area: 0, uvArea: 0 };
  return {
    name: m.getName(),
    baseColorFactor: r3(m.getBaseColorFactor()),
    metallic: m.getMetallicFactor(), roughness: Math.round(m.getRoughnessFactor() * 1000) / 1000,
    alphaMode: m.getAlphaMode(), doubleSided: m.getDoubleSided(),
    baseColorTexture: m.getBaseColorTexture()?.getName() ?? null,
    normalTexture: m.getNormalTexture()?.getName() ?? null,
    ormTexture: m.getMetallicRoughnessTexture()?.getName() ?? null,
    occlusionTexture: m.getOcclusionTexture()?.getName() ?? null,
    extensions: m.listExtensions().map((e) => e.extensionName),
    triangles: s.triangles, vertices: s.vertices, primitives: s.primitives,
    areaM2: Math.round(s.area * 10) / 10,
    // meters of surface per texture repeat (square root of surface area over UV area)
    metersPerRepeat: s.uvArea > 0 ? Math.round(Math.sqrt(s.area / s.uvArea) * 1000) / 1000 : null,
  };
});
// Uncompressed texture memory on the GPU: RGBA8 with a full mip chain.
const textureMemoryMB = textures.reduce((s, t) => s + (t.size ? t.size[0] * t.size[1] * 4 * 4 / 3 : 0), 0) / 1048576;

let used = 0;
let twice = 0;
for (let i = 0; i < hits.length; i++) { if (hits[i] > 0) used++; if (hits[i] > 1) twice++; }

const out = {
  file, bytes, mb: Math.round(bytes / 10485.76) / 100,
  generator: gltf.asset?.generator,
  extensionsUsed: gltf.extensionsUsed ?? [], extensionsRequired: gltf.extensionsRequired ?? [],
  bbox: { min: r3(min), max: r3(max), size: r3(max.map((x, i) => x - min[i])) },
  triangles, vertices, primitives, meshes: root.listMeshes().length, nodes: nodes.length,
  attributes: [...attrs].sort(),
  uv0: hasUv0 ? { min: r3(uv0.min), max: r3(uv0.max) } : null,
  uv1: hasUv1 ? { min: uv0 && r3(uv1.min), max: r3(uv1.max), coverage: Math.round(used / hits.length * 1000) / 1000,
    overlap: used ? Math.round(twice / used * 100000) / 100000 : 0, raster: RES } : null,
  materials, textures,
  textureBytes: textures.reduce((s, t) => s + t.bytes, 0),
  textureMemoryMB: Math.round(textureMemoryMB * 100) / 100,
  nodeTransforms: nodes.slice(0, 12),
};
console.log(pretty ? JSON.stringify(out, null, 1) : JSON.stringify(out));
