#!/usr/bin/env node
// Thins out what blender/cars/build.py made (.tmp/cars/raw) into the files the game loads: public/models/cars/<name>.glb
// with the near model and <name>_far.glb with the four lighter levels. A type's own wheels go into the same two files;
// wheels.glb holds the coupe's and the after-market ones.
//
//   node blender/cars/pack.mjs coupe crossover wheels
//
// The simplifier only leaves out vertices, it never moves one, so every corner that stays lies exactly on the designed
// surface and keeps its exact normal (16 bits an axis). _SURF: material slot, sky, picture layer, panel.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { MeshoptSimplifier } from 'meshoptimizer';

const root = join(dirname(fileURLToPath(import.meta.url)), '../..');
await MeshoptSimplifier.ready;
MeshoptSimplifier.useExperimentalFeatures = true;
/** How much the turn of the paint's normals counts in the near model, beside its outline: its real normals come from the baked sheet. */
const NEAR_PAINT = Number(process.env.NEAR_PAINT ?? 0.7);
/** All near parts together stay under 30,000 triangles. */
const NEAR_SHARE = 0.945;
const TYPES = { f4: Float32Array, u1: Uint8Array, u4: Uint32Array };
/** Triangles of a wheel at each level. */
const WHEEL = { spin: [1600, 700, 220, 0], far: [0, 0, 0, 999, 28], still: [240, 0, 0, 0], stillR: [240, 0, 0, 0] };

function read(name) {
  const info = JSON.parse(readFileSync(join(root, `.tmp/cars/raw/${name}.json`), 'utf8'));
  const bin = readFileSync(join(root, `.tmp/cars/raw/${name}.bin`));
  const get = (v) => { const T = TYPES[v.type]; return new T(bin.buffer.slice(bin.byteOffset + v.at, bin.byteOffset + v.at + v.count * T.BYTES_PER_ELEMENT)); };
  for (const p of info.parts) for (const k of ['position', 'normal', 'uv', 'index', 'slot', 'layer', 'tag', 'sky']) p[k] = get(p[k]);
  return info;
}

/** Joins equal corners, drops what no triangle uses. */
function weld(p, index) {
  const n = p.position.length / 3;
  const to = new Int32Array(n).fill(-1);
  const seen = new Map();
  const order = [];
  const out = new Uint32Array(index.length);
  for (let i = 0; i < index.length; i++) {
    const v = index[i];
    if (to[v] < 0) {
      const q = (x, s) => Math.round(x * s);
      const key = `${q(p.position[v * 3], 2e4)},${q(p.position[v * 3 + 1], 2e4)},${q(p.position[v * 3 + 2], 2e4)},${q(p.normal[v * 3], 500)},${q(p.normal[v * 3 + 1], 500)},${q(p.normal[v * 3 + 2], 500)},${q(p.uv[v * 2], 2e3)},${q(p.uv[v * 2 + 1], 2e3)},${p.slot[v]},${p.layer[v]},${p.tag[v]}`;
      let k = seen.get(key);
      if (k === undefined) { k = order.length; order.push(v); seen.set(key, k); }
      to[v] = k;
    }
    out[i] = to[v];
  }
  const pick = (a, w) => { const r = new a.constructor(order.length * w); order.forEach((v, i) => { for (let k = 0; k < w; k++) r[i * w + k] = a[v * w + k]; }); return r; };
  const keep = [];
  for (let t = 0; t < out.length; t += 3) if (out[t] !== out[t + 1] && out[t + 1] !== out[t + 2] && out[t] !== out[t + 2]) keep.push(out[t], out[t + 1], out[t + 2]);
  return { ...p, position: pick(p.position, 3), normal: pick(p.normal, 3), uv: pick(p.uv, 2), slot: pick(p.slot, 1), layer: pick(p.layer, 1), tag: pick(p.tag, 1), sky: pick(p.sky, 1), index: Uint32Array.from(keep) };
}

const shiny = new Set([0, 7]);
/** Several thinned pieces as one mesh. */
function join_(list) {
  const cat = (k, T) => { const r = new T(list.reduce((n, p) => n + p[k].length, 0)); let at = 0; for (const p of list) { r.set(p[k], at); at += p[k].length; } return r; };
  const r = { position: cat('position', Float32Array), normal: cat('normal', Float32Array), uv: cat('uv', Float32Array), slot: cat('slot', Uint8Array), layer: cat('layer', Uint8Array), tag: cat('tag', Uint8Array), sky: cat('sky', Uint8Array), index: cat('index', Uint32Array) };
  let at = 0, first = 0;
  for (const p of list) { for (let i = 0; i < p.index.length; i++) r.index[at + i] += first; at += p.index.length; first += p.position.length / 3; }
  return r;
}

/** The other half of the car. Paint keeps its place on the baked sheet, with a minus sign. */
function mirrored(p) {
  const r = { ...p, position: p.position.slice(), normal: p.normal.slice(), uv: p.uv.slice(), index: p.index.slice() };
  for (let i = 0; i < r.position.length; i += 3) { r.position[i] *= -1; r.normal[i] *= -1; }
  for (let i = 0; i < r.slot.length; i++) if (r.slot[i] === 0 && r.uv[i * 2] >= 1) r.uv[i * 2] *= -1;
  for (let i = 0; i < r.index.length; i += 3) [r.index[i], r.index[i + 1]] = [r.index[i + 1], r.index[i]];
  return r;
}

/** No triangle spans two materials: where paint meets something else, the other one gets the triangle and corners of its own. */
function parted(p) {
  const out = p.index.slice(), more = [], slots = [];
  const n = p.slot.length;
  for (let t = 0; t < out.length; t += 3) {
    const s = [p.slot[out[t]], p.slot[out[t + 1]], p.slot[out[t + 2]]];
    if (s[0] === s[1] && s[1] === s[2]) continue;
    const want = s.find((v) => v !== 0);
    for (let k = 0; k < 3; k++) if (s[k] !== want) { more.push(out[t + k]); slots.push(want); out[t + k] = n + more.length - 1; }
  }
  if (!more.length) return p;
  const grow = (a, w) => { const r = new a.constructor(a.length + more.length * w); r.set(a); more.forEach((v, i) => { for (let k = 0; k < w; k++) r[a.length + i * w + k] = a[v * w + k]; }); return r; };
  const r = { ...p, position: grow(p.position, 3), normal: grow(p.normal, 3), uv: grow(p.uv, 2), slot: grow(p.slot, 1), layer: grow(p.layer, 1), tag: grow(p.tag, 1), sky: grow(p.sky, 1), index: out };
  slots.forEach((s, i) => { r.slot[n + i] = s; });
  return r;
}

/** Corners that must stay: where a rolled edge crosses the middle of the car, and a ring around the two poles of the sheet. */
function kept(q) {
  const r = new Uint8Array(q.slot.length);
  for (let i = 0; i < r.length; i++) {
    if (q.slot[i] !== 0 || q.uv[i * 2] < 1) continue;
    const row = Math.min(q.uv[i * 2] - 1, 2 - q.uv[i * 2]) * 608;
    if (row < 0.5 || (row > 1.5 && row < 3.5 && Math.round(q.uv[i * 2 + 1] * 189) % 21 === 0)) r[i] = 1;
    if (row > 4 && q.layer[i] === 1 && Math.abs(q.position[i * 3]) < 1e-6) r[i] = 1;
  }
  for (let t = 0; t < q.index.length; t += 3) {
    const v = [q.index[t], q.index[t + 1], q.index[t + 2]];
    if (v.some((i) => q.slot[i] === 0 && q.layer[i] === 1)) for (const i of v) if (q.slot[i] === 0 && Math.abs(q.position[i * 3]) < 1e-6 && Math.min(q.uv[i * 2] - 1, 2 - q.uv[i * 2]) * 608 > 4) r[i] = 1;
  }
  return r;
}

/** Thinning can fold a corner over: the same triangle twice, once reversed. Both go. Counts what still faces the wrong way. */
function flat(p) {
  const key = (v) => `${p.position[v * 3].toFixed(5)},${p.position[v * 3 + 1].toFixed(5)},${p.position[v * 3 + 2].toFixed(5)}`;
  const facing = [], names = [], seen = new Map();
  for (let t = 0; t < p.index.length; t += 3) {
    const [a, b, c] = [0, 1, 2].map((k) => p.index[t + k] * 3), P = p.position, N = p.normal;
    const u = [P[b] - P[a], P[b + 1] - P[a + 1], P[b + 2] - P[a + 2]], v = [P[c] - P[a], P[c + 1] - P[a + 1], P[c + 2] - P[a + 2]];
    const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    facing.push([0, 1, 2].reduce((s, k) => s + n[k] * (N[a + k] + N[b + k] + N[c + k]), 0) / (3 * Math.hypot(...n) + 1e-12));
    names.push([0, 1, 2].map((k) => key(p.index[t + k])).sort().join(' '));
    seen.set(names.at(-1), Math.min(seen.get(names.at(-1)) ?? 1, facing.at(-1)));
  }
  const keep = [];
  let wrong = 0;
  names.forEach((k, t) => {
    const twin = names.filter((q) => q === k).length > 1;
    if (twin && seen.get(k) < -0.3) return;
    if (facing[t] < -0.3 && p.slot[p.index[t * 3]] === 0) wrong++;
    keep.push(p.index[t * 3], p.index[t * 3 + 1], p.index[t * 3 + 2]);
  });
  return { ...weld(p, Uint32Array.from(keep)), reversed: wrong };
}

/** Thinning may pull the corner of a flat triangle onto the wall of a gap, and the wall's normal then draws a dark wedge on the panel. Such a corner gets the panel's own normal and place on the sheet back. */
function mended(p) {
  const index = p.index.slice(), P = p.position, N = p.normal, more = [], normals = [], n = p.slot.length;
  const dot = (f, v) => f[0] * N[v * 3] + f[1] * N[v * 3 + 1] + f[2] * N[v * 3 + 2];
  for (let t = 0; t < index.length; t += 3) {
    const v = [index[t], index[t + 1], index[t + 2]];
    if (v.some((i) => p.slot[i] !== 0)) continue;
    const [a, b, c] = v.map((i) => i * 3);
    const u = [P[b] - P[a], P[b + 1] - P[a + 1], P[b + 2] - P[a + 2]], w = [P[c] - P[a], P[c + 1] - P[a + 1], P[c + 2] - P[a + 2]];
    const f = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], l = Math.hypot(...f) || 1;
    for (let k = 0; k < 3; k++) f[k] /= l;
    const good = v.filter((i) => dot(f, i) > 0.93);
    if (!good.length || good.length === 3) continue;
    for (let k = 0; k < 3; k++) if (dot(f, v[k]) < 0.6) { more.push(v[k]); normals.push(f); index[t + k] = n + more.length - 1; }
  }
  if (!more.length) return { ...p, mended: 0 };
  const grow = (a, w) => { const r = new a.constructor(a.length + more.length * w); r.set(a); more.forEach((v, i) => { for (let k = 0; k < w; k++) r[a.length + i * w + k] = a[v * w + k]; }); return r; };
  const r = { ...p, position: grow(p.position, 3), normal: grow(p.normal, 3), uv: grow(p.uv, 2), slot: grow(p.slot, 1), layer: grow(p.layer, 1), tag: grow(p.tag, 1), sky: grow(p.sky, 1), index };
  normals.forEach((f, i) => { r.normal.set(f, (n + i) * 3); if (r.uv[(n + i) * 2] >= 1) r.layer[n + i] = 0; });
  return { ...r, mended: more.length };
}

/** Half a car ends at its middle. Thinning may pull that edge aside; back it goes, or a crack shows between the halves. */
function closed(p) {
  const key = (v) => `${p.position[v * 3].toFixed(5)},${p.position[v * 3 + 1].toFixed(5)},${p.position[v * 3 + 2].toFixed(5)}`;
  const names = Array.from(p.slot, (_, v) => key(v)), used = new Map(), rim = new Set();
  for (let t = 0; t < p.index.length; t++) {
    const a = names[p.index[t]], b = names[p.index[t % 3 === 2 ? t - 2 : t + 1]], k = a < b ? `${a} ${b}` : `${b} ${a}`;
    used.set(k, [(used.get(k)?.[0] ?? 0) + 1, a, b]);
  }
  for (const [n, a, b] of used.values()) if (n === 1) rim.add(a), rim.add(b);
  names.forEach((k, v) => { if (rim.has(k) && Math.abs(p.position[v * 3]) < 0.12) p.position[v * 3] = 0; });
}

/** In the lighter levels a border between two colors may move or a triangle may span it. Each triangle then takes the color that lies under most of it in the dense model, all three corners. */
function colored(p, dense) {
  const CELL = 0.03, cells = new Map(), D = dense.position, id = (x, y, z) => (Math.round(x / CELL) + 512) * 4194304 + (Math.round(y / CELL) + 512) * 2048 + Math.round(z / CELL) + 512;
  const face = (P, a, b, c) => { const u = [P[b] - P[a], P[b + 1] - P[a + 1], P[b + 2] - P[a + 2]], v = [P[c] - P[a], P[c + 1] - P[a + 1], P[c + 2] - P[a + 2]], n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...n); return [n.map((k) => k / (l || 1)), l / 2]; };
  for (let t = 0; t < dense.index.length; t += 3) {
    const [a, b, c] = [0, 1, 2].map((k) => dense.index[t + k] * 3), [n, area] = face(D, a, b, c);
    if (area < 1e-9) continue;
    const m = [0, 1, 2].map((k) => (D[a + k] + D[b + k] + D[c + k]) / 3), i = id(...m), v = dense.index[t];
    if (!cells.has(i)) cells.set(i, []);
    cells.get(i).push([m, n, dense.slot[v] * 65536 + dense.layer[v] * 256 + dense.tag[v]]);
  }
  const index = p.index.slice(), P = p.position, more = [], looks = [], n0 = p.slot.length;
  let changed = 0;
  for (let t = 0; t < index.length; t += 3) {
    const v = [index[t], index[t + 1], index[t + 2]], [a, b, c] = v.map((k) => k * 3), [n, area] = face(P, a, b, c);
    const own = v.map((k) => p.slot[k] * 65536 + p.layer[k] * 256 + p.tag[k]), votes = new Map();
    const N = Math.min(12, Math.max(3, Math.ceil(Math.sqrt(area) / 0.02)));
    for (let i = 0; i < N; i++) for (let j = 0; j < N - i; j++) {
      const s = (i + 1 / 3) / N, r = (j + 1 / 3) / N, q = [0, 1, 2].map((k) => P[a + k] * (1 - s - r) + P[b + k] * s + P[c + k] * r);
      let best = 0.09, look = -1;
      for (let x = -2; x < 3; x++) for (let y = -2; y < 3; y++) for (let z = -2; z < 3; z++) for (const [m, dn, l] of cells.get(id(q[0] + x * CELL, q[1] + y * CELL, q[2] + z * CELL)) ?? []) {
        const e = Math.hypot(m[0] - q[0], m[1] - q[1], m[2] - q[2]) + (dn[0] * n[0] + dn[1] * n[1] + dn[2] * n[2] < 0.4 ? 0.05 : 0);
        if (e < best) { best = e; look = l; }
      }
      if (look >= 0) votes.set(look, (votes.get(look) ?? 0) + 1);
    }
    const most = votes.size ? [...votes].sort((x, y) => y[1] - x[1])[0][0] : own[0];
    if (own.every((k) => k === most)) continue;
    changed++;
    v.forEach((k, i) => { if (own[i] !== most) { more.push(k); looks.push(most); index[t + i] = n0 + more.length - 1; } });
  }
  if (!more.length) return p;
  const grow = (a, w) => { const r = new a.constructor(a.length + more.length * w); r.set(a); more.forEach((v, i) => { for (let k = 0; k < w; k++) r[a.length + i * w + k] = a[v * w + k]; }); return r; };
  const r = { ...p, position: grow(p.position, 3), normal: grow(p.normal, 3), uv: grow(p.uv, 2), slot: grow(p.slot, 1), layer: grow(p.layer, 1), tag: grow(p.tag, 1), sky: grow(p.sky, 1), index };
  looks.forEach((l, i) => { r.slot[n0 + i] = l >> 16; r.layer[n0 + i] = (l >> 8) & 255; r.tag[n0 + i] = l & 255; });
  return { ...weld(r, index), reversed: p.reversed, recolored: changed };
}

function thin(p, goal, { hard = false, normal = 0.35, paint = 1, limit = 0 } = {}) {
  p = parted(p);
  const q = weld(p, p.index);
  if (q.index.length / 3 <= goal) return { ...q, error: 0 };
  const n = q.position.length / 3;
  const a = new Float32Array(n * 7);
  for (let i = 0; i < n; i++) {
    // glass and paint mirror everything, so their normals count most; near paint has the baked correction and may spend on the outline
    const k = q.slot[i] === 0 ? paint : shiny.has(q.slot[i]) ? 1 : 0.45;
    for (let c = 0; c < 3; c++) a[i * 7 + c] = q.normal[i * 3 + c] * k;
    a.set(q.uv.subarray(i * 2, i * 2 + 2), i * 7 + 3);
    a[i * 7 + 5] = q.sky[i] / 255;
    // in the lighter levels: paint, glass and black trim keep to their own areas, so the pillars stay between the windows
    a[i * 7 + 6] = q.level ? (q.slot[i] === 0 ? 0 : shiny.has(q.slot[i]) ? 2 : 1.2) : q.slot[i] === 0 ? q.layer[i] : 0;        // faces and the walls of their edges stay apart
  }
  const w = [normal, normal, normal, 0.02, 0.02, 0.12, 1];
  const flags = ['Prune'], far = limit ? limit / MeshoptSimplifier.getScale(q.position, 3) : 1;                // limit: meters it may move at most, whatever the goal
  if (hard) flags.push('Permissive');
  let [index, error] = MeshoptSimplifier.simplifyWithAttributes(q.index, q.position, 3, a, 7, w, q.half && !q.level ? kept(q) : null, goal * 3, far, flags);
  if (index.length / 3 > goal * 1.25 && !hard) return thin(p, goal, { hard: true, normal: normal * 0.6, paint, limit });
  // pruning must never drop a whole part (a mirror, a wheel well): then it stays, a little heavier
  if (!index.length || error * MeshoptSimplifier.getScale(q.position, 3) > 0.12) [index, error] = MeshoptSimplifier.simplifyWithAttributes(q.index, q.position, 3, a, 7, w, null, goal * 3, far, flags.filter((f) => f !== 'Prune'));
  const thinned = flat(weld(q, index));
  const done = mended(q.level && q.half ? colored(thinned, q) : thinned);
  if (q.half && q.level) closed(done);
  return { ...done, error: error * MeshoptSimplifier.getScale(q.position, 3) };
}

class Glb {
  constructor() { this.json = { asset: { version: '2.0', generator: 'blender/cars/pack.mjs' }, extensionsUsed: ['KHR_mesh_quantization'], extensionsRequired: ['KHR_mesh_quantization'], scene: 0, scenes: [{ nodes: [] }], nodes: [], meshes: [], materials: [{ name: 'solid' }, { name: 'pane', alphaMode: 'BLEND' }], accessors: [], bufferViews: [] }; this.parts = []; this.at = 0; }
  view(a, target, stride) {
    const b = Buffer.from(a.buffer, a.byteOffset, a.byteLength);
    const pad = (4 - (b.length % 4)) % 4;
    this.json.bufferViews.push({ buffer: 0, byteOffset: this.at, byteLength: b.length, target, ...(stride ? { byteStride: stride } : {}) });
    this.parts.push(b, Buffer.alloc(pad));
    this.at += b.length + pad;
    return this.json.bufferViews.length - 1;
  }
  accessor(a, type, componentType, count, more = {}, stride) { this.json.accessors.push({ bufferView: this.view(a, more.index ? 34963 : 34962, stride), componentType, count, type, ...(more.normalized ? { normalized: true } : {}), ...(more.min ? { min: more.min, max: more.max } : {}) }); return this.json.accessors.length - 1; }
  primitive(p, material) {
    const n = p.position.length / 3;
    const min = [1e9, 1e9, 1e9], max = [-1e9, -1e9, -1e9];
    for (let i = 0; i < n * 3; i++) { min[i % 3] = Math.min(min[i % 3], p.position[i]); max[i % 3] = Math.max(max[i % 3], p.position[i]); }
    const nor = new Int16Array(n * 4), surf = new Uint8Array(n * 4);
    for (let i = 0; i < n; i++) {
      for (let k = 0; k < 3; k++) nor[i * 4 + k] = Math.round(Math.max(-1, Math.min(1, p.normal[i * 3 + k])) * 32767);
      surf.set([p.slot[i], p.sky[i], p.layer[i], p.tag[i]], i * 4);
    }
    const idx = n > 65535 ? p.index : Uint16Array.from(p.index);
    return { attributes: { POSITION: this.accessor(p.position, 'VEC3', 5126, n, { min, max }), NORMAL: this.accessor(nor, 'VEC3', 5122, n, { normalized: true }, 8), TEXCOORD_0: this.accessor(p.uv, 'VEC2', 5126, n), _SURF: this.accessor(surf, 'VEC4', 5121, n) }, indices: this.accessor(idx, 'SCALAR', n > 65535 ? 5125 : 5123, idx.length, { index: true }), material };
  }
  node(name, primitives, origin, extras) {
    this.json.meshes.push({ name, primitives });
    this.json.nodes.push({ name, mesh: this.json.meshes.length - 1, ...(origin.some((v) => v) ? { translation: origin } : {}), ...(extras ? { extras } : {}) });
    this.json.scenes[0].nodes.push(this.json.nodes.length - 1);
  }
  write(path) {
    this.json.buffers = [{ byteLength: this.at }];
    let j = Buffer.from(JSON.stringify(this.json));
    j = Buffer.concat([j, Buffer.alloc((4 - (j.length % 4)) % 4, 32)]);
    const head = Buffer.alloc(20), mid = Buffer.alloc(8);
    head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(28 + j.length + this.at, 8); head.writeUInt32LE(j.length, 12); head.writeUInt32LE(0x4e4f534a, 16);
    mid.writeUInt32LE(this.at, 0); mid.writeUInt32LE(0x004e4942, 4);
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, Buffer.concat([head, j, mid, ...this.parts]));
    return 28 + j.length + this.at;
  }
}

const tris = (p) => p.index.length / 3;
function pack(name) {
  const raw = read(name);
  const near = new Glb(), far = new Glb();
  const report = [];
  for (const p of raw.parts.filter((q) => q.wheel)) {
    const kind = p.name.split('_')[1];
    WHEEL[kind].forEach((goal, level) => {
      if (!goal) return;
      const q = thin(p, goal, { hard: level > 1 });
      const glb = level && name !== 'wheels' ? far : near;
      glb.node(`${p.name}_${level}`, [glb.primitive(q, 0)], [0, 0, 0]);
      report.push([`${p.name}_${level}`, tris(q), q.error]);
    });
  }
  const body = raw.parts.filter((p) => !p.wheel);
  // the lightest level comes from the same dense model as the one before: hull, lamps, mirrors
  body.push(...body.filter((p) => p.level === 3).map((p, i) => ({ ...p, name: 'far4', level: 4, goal: i ? p.goal : Math.round(p.goal * 0.49) })));
  const names = [...new Set(body.map((p) => p.name))];
  for (const n of names) {
    const mine = body.filter((p) => p.name === n);
    const glb = mine[0].level ? far : near;
    const done = mine.map((p) => {
      const q = thin(p, p.level ? p.goal : Math.round(p.goal * NEAR_SHARE), { hard: (p.level ?? 0) >= 2, paint: p.level ? 1 : NEAR_PAINT, limit: p.name === 'hood' ? 0.03 : 0 });
      return [p.half ? { ...join_([q, mirrored(q)]), error: q.error, reversed: q.reversed, recolored: q.recolored } : q, p.pane ? 1 : 0];
    });
    const groups = [0, 1].map((m) => done.filter((d) => d[1] === m).map((d) => d[0])).filter((g) => g.length);
    // the wing stands out against the sky, so the lighter levels wear it too
    for (const file of n === 'spoiler_wing' || n === 'spoiler_duck' ? [near, far] : [glb]) file.node(n, groups.map((g) => file.primitive(join_(g), done.find((d) => d[0] === g[0])[1])), mine[0].origin);
    if (n.endsWith('_L') && !names.includes(n.replace('_L', '_R'))) glb.node(n.replace('_L', '_R'), groups.map((g) => glb.primitive(mirrored(join_(g)), done.find((d) => d[0] === g[0])[1])), [-mine[0].origin[0], mine[0].origin[1], mine[0].origin[2]]);
    done.forEach(([q, m], i) => report.push([n + (m ? ' pane' : ''), tris(q), q.error, mine[i].wrong, q.reversed, q.recolored]));
  }
  if (names.length) for (const glb of [near, far]) glb.json.scenes[0].extras = { axles: raw.axles, radius: raw.radius, length: raw.length, tire: raw.tire, ...(raw.hood ? { hood: raw.hood, edge: raw.edge } : {}), slots: raw.slots, layers: raw.layers };
  const save = (glb, file) => console.log(`${file}.glb ${(glb.write(join(root, process.env.CARS_OUT ?? 'public/models/cars', `${file}.glb`)) / 1048576).toFixed(2)} MB`);
  save(near, name);
  if (far.parts.length) save(far, `${name}_far`);
  for (const [n, t, e, wrong, back, colors] of report) console.log(`  ${n.padEnd(20)} ${String(t).padStart(6)} triangles, off by ${(1000 * e).toFixed(2)} mm${wrong > 0.01 ? `, ${(100 * wrong).toFixed(1)}% of faces against their normal` : ''}${back ? `, ${back} reversed` : ''}${colors ? `, ${colors} recolored` : ''}`);
}
for (const n of process.argv.slice(2)) pack(n);
