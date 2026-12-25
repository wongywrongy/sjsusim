// A finished bake as one small file, and putting it onto a GLB.
//
// blender/bake/results/<name>.bake:  "BAKE" | u32 length of head | head (JSON) | triangles (brotli) | picture (lossless WebP)
//   triangles: per triangle 9 x int32 corner positions in 1/2048 m, then per triangle 6 x uint16 places in the picture.
// Triangles are found again by where they are, within a few millimeters. So the bake survives another vertex order, other
// materials or textures, quantized positions, and the odd small change of shape.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { brotliCompressSync, brotliDecompressSync, constants } from 'node:zlib';
import { EXTMeshoptCompression, EXTTextureWebP } from '@gltf-transform/extensions';
import { reorder, weldPrimitive } from '@gltf-transform/functions';
import { MeshoptEncoder } from 'meshoptimizer';
import { corners, indices, makeIO, placed } from './model.mjs';

const UNIT = 2048;
const NEAR = 0.006; // meters a corner may have moved and still be the same corner
export const VERSION = 2;

const bytes = (a) => Buffer.from(a.buffer, a.byteOffset, a.byteLength);
/** Column by column, difference by difference: positions repeat, so this halves the packed size. */
function weave(a, width) {
  const n = a.length / width;
  const out = new a.constructor(a.length);
  for (let k = 0, o = 0; k < width; k++) for (let i = 0; i < n; i++) out[o++] = a[i * width + k] - (i ? a[(i - 1) * width + k] : 0);
  return out;
}
function unweave(a, width) {
  const n = a.length / width;
  const out = new a.constructor(a.length);
  for (let k = 0, o = 0; k < width; k++) for (let i = 0; i < n; i++) out[i * width + k] = a[o++] + (i ? out[(i - 1) * width + k] : 0);
  return out;
}

/** `pos` 9 and `uv` 6 floats per triangle; triangles without a place in the picture (NaN) are left out. */
export function writeResult(file, { pos, uv, picture, head }) {
  const keep = [];
  for (let t = 0; t < pos.length / 9; t++) if (!Number.isNaN(uv[t * 6])) keep.push(t);
  const P = new Int32Array(keep.length * 9);
  const T = new Uint16Array(keep.length * 6);
  keep.forEach((t, i) => {
    for (let k = 0; k < 9; k++) P[i * 9 + k] = Math.round(pos[t * 9 + k] * UNIT);
    for (let k = 0; k < 6; k++) T[i * 6 + k] = Math.round(Math.min(1, Math.max(0, uv[t * 6 + k])) * 65535);
  });
  const key = createHash('sha256').update(bytes(P)).update(bytes(T)).update(picture).digest('hex').slice(0, 16);
  const pack = (b) => brotliCompressSync(b, { params: { [constants.BROTLI_PARAM_QUALITY]: 9, [constants.BROTLI_PARAM_LGWIN]: 24 } });
  const a = pack(bytes(weave(P, 9)));
  const b = pack(bytes(weave(T, 6)));
  const full = { ...head, version: VERSION, key, triangles: keep.length, parts: [a.length, b.length, picture.length] };
  const text = Buffer.from(JSON.stringify(full));
  const size = Buffer.alloc(8);
  size.write('BAKE', 0, 'latin1');
  size.writeUInt32LE(text.length, 4);
  writeFileSync(`${file}.new`, Buffer.concat([size, text, a, b, picture]));
  renameSync(`${file}.new`, file);
  return full;
}

export function readResult(file) {
  if (!existsSync(file)) return null;
  const b = readFileSync(file);
  if (b.toString('latin1', 0, 4) !== 'BAKE') throw new Error(`${file} is not a bake`);
  let o = 8 + b.readUInt32LE(4);
  const head = JSON.parse(b.toString('utf8', 8, o));
  if (head.version !== VERSION) return null;
  const part = (n) => b.subarray(o, (o += n));
  const plain = (d, Type) => { const x = brotliDecompressSync(d); return new Type(x.buffer.slice(x.byteOffset, x.byteOffset + x.length)); };
  const P = Float64Array.from(unweave(plain(part(head.parts[0]), Int32Array), 9), (v) => v / UNIT);
  const uv = unweave(plain(part(head.parts[1]), Uint16Array), 6);
  return { head, pos: P, uv, picture: Buffer.from(part(head.parts[2])) };
}

function shape(P, t) {
  const o = t * 9;
  const c = [0, 1, 2].map((k) => (P[o + k] + P[o + 3 + k] + P[o + 6 + k]) / 3);
  const u = [0, 1, 2].map((k) => P[o + 3 + k] - P[o + k]);
  const v = [0, 1, 2].map((k) => P[o + 6 + k] - P[o + k]);
  const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
  const l = Math.hypot(...n);
  return { c, n: n.map((x) => x / (l || 1)), area: l / 2 };
}

/** Look a triangle up by its middle, in cells of 2 cm (exact) or 1.5 m (what is closest). */
class Finder {
  constructor(P, cell) {
    this.cell = cell;
    this.map = new Map();
    this.s = Array.from({ length: P.length / 9 }, (_, t) => shape(P, t));
    this.s.forEach((s, t) => {
      const k = this.key(...s.c.map((x) => Math.floor(x / cell)));
      const l = this.map.get(k);
      if (l) l.push(t);
      else this.map.set(k, [t]);
    });
  }
  key(x, y, z) { return ((x + 131072) * 262144 + (y + 131072)) * 262144 + (z + 131072); }
  *around(c, reach) {
    const [a, b] = [-1, 1].map((s) => c.map((x) => Math.floor((x + s * reach) / this.cell)));
    for (let x = a[0]; x <= b[0]; x++) for (let y = a[1]; y <= b[1]; y++) for (let z = a[2]; z <= b[2]; z++) yield* this.map.get(this.key(x, y, z)) ?? [];
  }
}

const TURNS = [[0, 1, 2], [1, 2, 0], [2, 0, 1]];

/** Place in the picture for every corner of `P`. { uv, lost, changed }: triangles not found, and the share of the area that differs. */
export function match(P, wanted, r) {
  const n = P.length / 9;
  const fine = new Finder(r.pos, 0.02);
  const uv = new Uint16Array(n * 6);
  const used = new Uint8Array(r.pos.length / 9);
  const lost = [];
  let area = 0;
  let lostArea = 0;
  for (let t = 0; t < n; t++) {
    if (!wanted[t]) continue;
    const s = shape(P, t);
    area += s.area;
    let best = null;
    for (const q of fine.around(s.c, NEAR)) {
      const o = fine.s[q];
      if (o.area > 1e-7 && s.area > 1e-7 && o.n[0] * s.n[0] + o.n[1] * s.n[1] + o.n[2] * s.n[2] < 0.5) continue;
      for (const turn of TURNS) {
        let d = 0;
        for (let c = 0; c < 3; c++) for (let k = 0; k < 3; k++) d = Math.max(d, Math.abs(P[t * 9 + c * 3 + k] - r.pos[q * 9 + turn[c] * 3 + k]));
        if (d < NEAR && (!best || d + used[q] * 1e-4 < best.d)) best = { q, turn, d: d + used[q] * 1e-4 };
      }
    }
    if (!best) {
      if (s.area > 1e-7) { lost.push(t); lostArea += s.area; }
      continue;
    }
    used[best.q] = 1;
    for (let c = 0; c < 3; c++) for (let k = 0; k < 2; k++) uv[t * 6 + c * 2 + k] = r.uv[best.q * 6 + best.turn[c] * 2 + k];
  }
  let gone = 0;
  used.forEach((u, q) => { if (!u) gone += fine.s[q].area; });
  if (lost.length) {
    // New triangles borrow the shade of the closest old one that faces the same way.
    const wide = new Finder(r.pos, 1.5);
    for (const t of lost) {
      const s = shape(P, t);
      let best = -1;
      let least = Infinity;
      for (const reach of [1.5, 6]) {
        for (const q of wide.around(s.c, reach)) {
          const o = wide.s[q];
          const facing = o.n[0] * s.n[0] + o.n[1] * s.n[1] + o.n[2] * s.n[2];
          const d = Math.hypot(o.c[0] - s.c[0], o.c[1] - s.c[1], o.c[2] - s.c[2]) + 4 * (1 - facing);
          if (d < least) { least = d; best = q; }
        }
        if (best >= 0) break;
      }
      if (best < 0) best = 0;
      for (let c = 0; c < 3; c++) for (let k = 0; k < 2; k++) uv[t * 6 + c * 2 + k] = Math.round((r.uv[best * 6 + k] + r.uv[best * 6 + 2 + k] + r.uv[best * 6 + 4 + k]) / 3);
    }
  }
  return { uv, lost: lost.length, changed: Math.max(lostArea, gone) / Math.max(area, 1e-9) };
}

const sees = (m) => m && m.getAlphaMode() !== 'BLEND';

/** Read a GLB and compare it with a result. */
export async function compare(file, r) {
  const io = await makeIO();
  const doc = await io.read(file);
  const parts = placed(doc);
  const pos = parts.map((p) => corners(p).pos);
  const P = new Float64Array(pos.reduce((n, a) => n + a.length, 0));
  const wanted = new Uint8Array(P.length / 9);
  let o = 0;
  parts.forEach((p, i) => { P.set(pos[i], o); if (sees(p.material)) wanted.fill(1, o / 9, (o + pos[i].length) / 9); o += pos[i].length; });
  return { io, doc, parts, P, wanted, marked: doc.getRoot().getAsset().extras?.bake ?? null, ...(r ? match(P, wanted, r) : {}) };
}

/** Put the picture and its coordinates into the document that compare() read, and return the bytes of the new GLB. */
export async function apply({ io, doc, parts, uv }, r) {
  const buffer = doc.getRoot().listBuffers()[0] ?? doc.createBuffer();
  const texture = doc.createTexture('baked_light').setImage(new Uint8Array(r.picture)).setMimeType('image/webp').setURI('baked_light.webp');
  for (const t of doc.getRoot().listTextures()) if (t !== texture && t.getName() === 'baked_light') t.dispose();
  doc.createExtension(EXTTextureWebP).setRequired(true);
  // Bakes used to be KTX2 themselves; now tools/assets/gpu-models.mjs converts them with everything else.
  if (!doc.getRoot().listTextures().some((t) => t.getMimeType() === 'image/ktx2')) doc.getRoot().listExtensionsUsed().find((e) => e.extensionName === 'KHR_texture_basisu')?.dispose();
  let first = 0;
  for (const { prim, material } of parts) {
    const count = indices(prim).length;
    if (sees(material)) {
      const old = indices(prim);
      const seen = new Map();
      const from = [];
      const T = [];
      const I = new Uint32Array(count);
      for (let c = 0; c < count; c++) {
        const a = uv[(first + c) * 2];
        const b = uv[(first + c) * 2 + 1];
        const k = old[c] * 4294967296 + a * 65536 + b;
        let v = seen.get(k);
        if (v === undefined) { v = from.length; seen.set(k, v); from.push(old[c]); T.push(a, b); }
        I[c] = v;
      }
      prim.setAttribute('TEXCOORD_1', null);
      for (const name of prim.listSemantics()) {
        const src = prim.getAttribute(name);
        const w = src.getElementSize();
        const A = src.getArray();
        const B = new A.constructor(from.length * w);
        from.forEach((v, i) => { for (let k = 0; k < w; k++) B[i * w + k] = A[v * w + k]; });
        prim.setAttribute(name, doc.createAccessor().setType(src.getType()).setNormalized(src.getNormalized()).setArray(B).setBuffer(buffer));
      }
      prim.setAttribute('TEXCOORD_1', doc.createAccessor().setType('VEC2').setNormalized(true).setArray(Uint16Array.from(T)).setBuffer(buffer));
      prim.setIndices(doc.createAccessor().setType('SCALAR').setArray(from.length < 65535 ? Uint16Array.from(I) : I).setBuffer(buffer));
      weldPrimitive(prim);
      material.setOcclusionTexture(texture).setOcclusionStrength(1);
      material.getOcclusionTextureInfo().setTexCoord(1).setMinFilter(9729).setMagFilter(9729).setWrapS(33071).setWrapT(33071);
    } else prim.setAttribute('TEXCOORD_1', null); // see-through glass is not baked
    first += count;
  }
  for (const a of doc.getRoot().listAccessors()) if (a.listParents().every((p) => p.propertyType === 'Root')) a.dispose();
  const asset = doc.getRoot().getAsset();
  asset.extras = { ...asset.extras, bake: { key: r.head.key, version: r.head.version } };
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  return Buffer.from(await io.writeBinary(doc));
}
