// Read a GLB in Node the way the game would (meshopt, Draco, quantized, KTX2) and measure it.
import { readFileSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import { root } from './gpu.mjs';

let io = null;
async function reader() {
  if (io) return io;
  await MeshoptDecoder.ready;
  const deps = { 'meshopt.decoder': MeshoptDecoder };
  try {
    // three ships the decoder as a plain script; evaluate it as a CommonJS module.
    const file = join(root, 'node_modules/three/examples/jsm/libs/draco/gltf/draco_decoder.js');
    const module = { exports: {} };
    new Function('module', 'exports', 'require', '__dirname', '__filename', readFileSync(file, 'utf8'))(module, module.exports, createRequire(file), join(file, '..'), file);
    const make = typeof module.exports === 'function' ? module.exports : module.exports.default ?? module.exports.DracoDecoderModule;
    deps['draco3d.decoder'] = await make();
  } catch (e) {
    deps.dracoProblem = e.message;
  }
  io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies(deps);
  return io;
}

/**
 * { file, bytes, triangles, tri: Float32Array (9 numbers per triangle, in the file's own meters), min, max, meshes, draws,
 *   pieces: [{ name, start, count }] (which triangles belong to which mesh), materials,
 *   textures: [{ name, width, height, mime, bytes }], problems: [text] }
 * Throws if the file can't be read at all.
 */
export async function readGlb(file) {
  const doc = await (await reader()).read(file);
  const problems = [];
  const chunks = [];
  const pieces = [];
  let meshes = 0;
  let draws = 0; // what one copy costs in draw calls: its primitives
  const walk = (node) => {
    const mesh = node.getMesh();
    if (mesh) {
      meshes++;
      const m = node.getWorldMatrix();
      for (const prim of mesh.listPrimitives()) {
        const pos = prim.getAttribute('POSITION');
        draws++;
        if (prim.getMode() !== 4 || !pos) continue;
        const idx = prim.getIndices();
        const n = idx ? idx.getCount() : pos.getCount();
        const out = new Float32Array(Math.floor(n / 3) * 9);
        const v = [0, 0, 0];
        for (let i = 0; i < Math.floor(n / 3) * 3; i++) {
          pos.getElement(idx ? idx.getScalar(i) : i, v);
          out[i * 3] = m[0] * v[0] + m[4] * v[1] + m[8] * v[2] + m[12];
          out[i * 3 + 1] = m[1] * v[0] + m[5] * v[1] + m[9] * v[2] + m[13];
          out[i * 3 + 2] = m[2] * v[0] + m[6] * v[1] + m[10] * v[2] + m[14];
        }
        pieces.push({ name: node.getName() || mesh.getName() || 'unnamed', start: pieces.length ? pieces.at(-1).start + pieces.at(-1).count : 0, count: out.length / 9 });
        chunks.push(out);
        if (!prim.getMaterial()) problems.push(`mesh "${mesh.getName()}" has no material`);
      }
    }
    for (const c of node.listChildren()) walk(c);
  };
  const scene = doc.getRoot().getDefaultScene() ?? doc.getRoot().listScenes()[0];
  for (const n of scene?.listChildren() ?? []) walk(n);
  const tri = new Float32Array(chunks.reduce((a, c) => a + c.length, 0));
  let o = 0;
  for (const c of chunks) { tri.set(c, o); o += c.length; }
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  let broken = 0;
  for (let i = 0; i < tri.length; i++) {
    const q = tri[i];
    if (!Number.isFinite(q)) { broken++; continue; }
    if (q < min[i % 3]) min[i % 3] = q;
    if (q > max[i % 3]) max[i % 3] = q;
  }
  if (broken) problems.push(`${broken} vertex coordinates are not numbers`);
  if (!tri.length) problems.push('no triangles');
  const textures = doc.getRoot().listTextures().map((t) => {
    const size = t.getSize();
    const img = t.getImage();
    if (!img || !img.byteLength) problems.push(`texture "${t.getName() || t.getURI()}" has no picture in the file`);
    return { name: t.getName() || t.getURI(), width: size?.[0] ?? 0, height: size?.[1] ?? 0, mime: t.getMimeType(), bytes: img?.byteLength ?? 0 };
  });
  return { file, bytes: statSync(file).size, triangles: tri.length / 9, tri, pieces, min, max, meshes, draws, materials: doc.getRoot().listMaterials().length, textures, problems };
}

/** Turn and move model triangles into the world, as src/app/models.ts places them. */
export function placeTriangles(tri, { x = 0, y = 0, z = 0, rotationYDeg = 0, scale = 1 }) {
  const [c, s] = [Math.cos((rotationYDeg * Math.PI) / 180) * scale, Math.sin((rotationYDeg * Math.PI) / 180) * scale];
  const out = new Float32Array(tri.length);
  for (let i = 0; i < tri.length; i += 3) {
    out[i] = c * tri[i] + s * tri[i + 2] + x;
    out[i + 1] = tri[i + 1] * scale + y;
    out[i + 2] = -s * tri[i] + c * tri[i + 2] + z;
  }
  return out;
}

/** Highest triangle over each cell of a grid seen from above (NaN = none). Optionally only triangles between two heights. */
export function heightRaster(tri, { x0, z0, w, h, cell }, { below = Infinity, above = -Infinity } = {}) {
  const top = new Float32Array(w * h).fill(NaN);
  for (let t = 0; t < tri.length; t += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = tri.subarray(t, t + 9);
    if (Math.min(ay, by, cy) > below || Math.max(ay, by, cy) < above) continue;
    const i0 = Math.max(0, Math.ceil((Math.min(ax, bx, cx) - x0) / cell - 0.5 - 1e-6));
    const i1 = Math.min(w - 1, Math.floor((Math.max(ax, bx, cx) - x0) / cell + 0.5 + 1e-6));
    const j0 = Math.max(0, Math.ceil((Math.min(az, bz, cz) - z0) / cell - 0.5 - 1e-6));
    const j1 = Math.min(h - 1, Math.floor((Math.max(az, bz, cz) - z0) / cell + 0.5 + 1e-6));
    const d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const [px, pz] = [x0 + i * cell, z0 + j * cell];
      let y;
      if (Math.abs(d) > 1e-9) {
        const u = ((bz - cz) * (px - cx) + (cx - bx) * (pz - cz)) / d;
        const v = ((cz - az) * (px - cx) + (ax - cx) * (pz - cz)) / d;
        if (u < -1e-6 || v < -1e-6 || u + v > 1 + 1e-6) continue;
        y = u * ay + v * by + (1 - u - v) * cy;
      } else continue; // an upright wall has no area from above
      const k = j * w + i;
      if (!(top[k] >= y)) top[k] = y;
    }
  }
  return top;
}

/**
 * Where would a model fit best on its footprint? `cells` are w x h: 1 = the model stands here, 2 = the building should,
 * 3 = both. Slides the model up to 8 m each way; of near ties, the shortest move. Returns meters, { x: 0, z: 0 } = it is fine.
 */
export function bestShift(cells, w, h, cell) {
  const model = [];
  let foot = 0;
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const c = cells[j * w + i]; if (c & 1) model.push(i, j); if (c & 2) foot++; }
  const fit = (u, v) => {
    let both = 0;
    for (let k = 0; k < model.length; k += 2) { const i = model[k] + u; const j = model[k + 1] + v; if (i >= 0 && j >= 0 && i < w && j < h && cells[j * w + i] & 2) both++; }
    return both / (model.length / 2 + foot - both || 1);
  };
  const best = { u: 0, v: 0, fit: fit(0, 0) };
  const here = best.fit;
  const look = (u0, v0, n, step) => { for (let v = v0 - n; v <= v0 + n; v += step) for (let u = u0 - n; u <= u0 + n; u += step) { const f = fit(u, v); if (f > best.fit + 0.003 || (f > best.fit - 0.003 && Math.hypot(u, v) < Math.hypot(best.u, best.v) - 0.1)) Object.assign(best, { u, v, fit: f }); } };
  look(0, 0, Math.round(8 / cell), 2);
  look(best.u, best.v, 1, 1);
  return best.fit > here + 0.02 ? { x: best.u * cell, z: best.v * cell } : { x: 0, z: 0 };
}
