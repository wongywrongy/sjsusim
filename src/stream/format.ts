/**
 * THE TILE FILE FORMAT. Pure TypeScript: the builder writes it in Node, the decode worker reads it in the browser.
 *
 *   file    = "SJT" + version byte, u32 length of the payload, the payload as a raw deflate stream (little endian)
 *   payload = header, then chunks. A chunk is one set of vertex buffers with at most 65535 vertices.
 *
 * Coordinates are integers (1/512 m at lod 0, 1/256 m at lod 1, 1/64 m far away). Each component is stored on its own,
 * as the difference from the previous vertex, in as few bytes as it needs. Facades repeat window by window, so after
 * that step a general-purpose deflate finds the repeats: measured on this campus it is about a third smaller than
 * meshopt followed by deflate (1.5 against 2.1 bytes per vertex at lod 0), and browsers inflate natively.
 *
 * What is constant over one building and material (tint, roughness, ...) is stored once per PART, not per vertex.
 */

export const FORMAT_VERSION = 1;
/** Index 65535 is WebGL 2's primitive restart, so the last usable vertex is 65534. */
export const MAX_VERTICES = 65535;
/** Units per meter for positions and UVs, by level of detail. Powers of two, so decoding is exact. */
export const STEPS = [512, 256, 64] as const;
/** GPU bytes per vertex: position 12, normal 4, uv 8, colour 4, aux 4. Every stride is a multiple of 4 (Metal needs that). */
export const BYTES_PER_VERTEX = 32;

/** One building's surfaces in one material. */
export interface Part {
  /** Index into Tile.buildings. */
  building: number;
  /** What is drawn together: the material family in a tile, the tile number in the far file. Parts are sorted by it. */
  group: number;
  /** sRGB bytes. */
  tint: readonly [number, number, number];
  /** Bytes, as fkAux wants them (see facade/three/adapter.ts). */
  roughness: number;
  metalness: number;
  kind: number;
  /** The shader for this surface no longer darkens the dirty corners itself, so the decoder does it in the tint. */
  grime: boolean;
  vertexCount: number;
  indexCount: number;
}

export interface Chunk {
  parts: Part[];
  /** x, y, z per vertex, in steps from the tile origin. */
  positions: Int32Array;
  /** x, y, z per vertex, 127 = 1. */
  normals: Int8Array;
  /** u, v per vertex, in steps. */
  uvs: Int32Array;
  /** 0 dark .. 255 open. */
  ao: Uint8Array;
  indices: Uint16Array;
}

export interface TileBuilding {
  id: string;
  /** 0..255, constant over the building: varies lit windows and blinds. */
  random: number;
}

export interface Tile {
  /** Units per meter. */
  step: number;
  /** World position of (0, 0, 0), whole meters. */
  origin: readonly [number, number, number];
  buildings: TileBuilding[];
  chunks: Chunk[];
}

// ---------- bytes ----------

export class ByteWriter {
  private buf = new Uint8Array(1 << 16);
  length = 0;

  private room(n: number): void {
    if (this.length + n <= this.buf.length) return;
    let size = this.buf.length * 2;
    while (size < this.length + n) size *= 2;
    const next = new Uint8Array(size);
    next.set(this.buf.subarray(0, this.length));
    this.buf = next;
  }

  u8(v: number): void {
    this.room(1);
    this.buf[this.length++] = v;
  }

  /** Unsigned, 7 bits per byte. */
  uv(v: number): void {
    this.room(5);
    v >>>= 0;
    while (v > 127) {
      this.buf[this.length++] = (v & 127) | 128;
      v >>>= 7;
    }
    this.buf[this.length++] = v;
  }

  /** Signed: small magnitudes of either sign take one byte. */
  sv(v: number): void {
    this.uv(((v << 1) ^ (v >> 31)) >>> 0);
  }

  bytes(a: Uint8Array | Int8Array): void {
    this.room(a.length);
    this.buf.set(a, this.length);
    this.length += a.length;
  }

  ascii(s: string): void {
    this.uv(s.length);
    for (let i = 0; i < s.length; i++) {
      const c = s.charCodeAt(i);
      if (c > 127) throw new Error(`not ASCII: "${s}"`);
      this.u8(c);
    }
  }

  finish(): Uint8Array {
    return this.buf.slice(0, this.length);
  }
}

export class ByteReader {
  at = 0;
  private readonly buf: Uint8Array;

  constructor(buf: Uint8Array) {
    this.buf = buf;
  }

  u8(): number {
    if (this.at >= this.buf.length) throw new Error('tile data ends too early');
    return this.buf[this.at++]!;
  }

  uv(): number {
    const { buf } = this;
    let v = 0;
    let shift = 0;
    for (;;) {
      if (this.at >= buf.length) throw new Error('tile data ends too early');
      const b = buf[this.at++]!;
      v |= (b & 127) << shift;
      if (b < 128) return v >>> 0;
      shift += 7;
    }
  }

  sv(): number {
    const z = this.uv();
    return (z >>> 1) ^ -(z & 1);
  }

  bytes(n: number): Uint8Array {
    if (this.at + n > this.buf.length) throw new Error('tile data ends too early');
    const out = this.buf.subarray(this.at, this.at + n);
    this.at += n;
    return out;
  }

  ascii(): string {
    const n = this.uv();
    let s = '';
    for (let i = 0; i < n; i++) s += String.fromCharCode(this.u8());
    return s;
  }
}

// ---------- encode ----------

export function encodeTile(tile: Tile): Uint8Array {
  const w = new ByteWriter();
  w.uv(tile.step);
  for (const o of tile.origin) w.sv(o);
  w.uv(tile.buildings.length);
  for (const b of tile.buildings) {
    w.ascii(b.id);
    w.u8(b.random);
  }
  w.uv(tile.chunks.length);
  for (const c of tile.chunks) {
    const n = c.ao.length;
    if (n > MAX_VERTICES) throw new Error(`a chunk has ${n} vertices, the limit is ${MAX_VERTICES}`);
    w.uv(n);
    w.uv(c.indices.length);
    w.uv(c.parts.length);
    for (const p of c.parts) {
      w.uv(p.building);
      w.uv(p.group);
      w.u8(p.tint[0]);
      w.u8(p.tint[1]);
      w.u8(p.tint[2]);
      w.u8(p.roughness);
      w.u8(p.metalness);
      w.u8(p.kind);
      w.u8(p.grime ? 1 : 0);
      w.uv(p.vertexCount);
      w.uv(p.indexCount);
    }
    const deltas = (src: Int32Array, size: number): void => {
      for (let a = 0; a < size; a++) {
        let last = 0;
        for (let i = 0; i < n; i++) {
          const v = src[i * size + a]!;
          w.sv(v - last);
          last = v;
        }
      }
    };
    deltas(c.positions, 3);
    deltas(c.uvs, 2);
    for (let a = 0; a < 3; a++) for (let i = 0; i < n; i++) w.u8(c.normals[i * 3 + a]! & 255);
    w.bytes(c.ao);
    let last = 0;
    for (let i = 0; i < c.indices.length; i++) {
      const v = c.indices[i]!;
      w.sv(v - last);
      last = v;
    }
  }
  return w.finish();
}

/** Payload to file. The builder passes fflate's deflate, which gives the same bytes on every machine. */
export function sealFile(payload: Uint8Array, deflateRaw: (data: Uint8Array) => Uint8Array): Uint8Array {
  const packed = deflateRaw(payload);
  const out = new Uint8Array(8 + packed.length);
  out[0] = 0x53; // S
  out[1] = 0x4a; // J
  out[2] = 0x54; // T
  out[3] = FORMAT_VERSION;
  new DataView(out.buffer).setUint32(4, payload.length, true);
  out.set(packed, 8);
  return out;
}

export async function openFile(file: Uint8Array, inflateRaw: (data: Uint8Array, size: number) => Promise<Uint8Array> | Uint8Array): Promise<Uint8Array> {
  if (file.length < 8 || file[0] !== 0x53 || file[1] !== 0x4a || file[2] !== 0x54) throw new Error('not a tile file');
  if (file[3] !== FORMAT_VERSION) throw new Error(`tile format ${file[3]} is not supported (expected ${FORMAT_VERSION}): rebuild the tiles`);
  const size = new DataView(file.buffer, file.byteOffset, file.byteLength).getUint32(4, true);
  const payload = await inflateRaw(file.subarray(8), size);
  if (payload.length !== size) throw new Error(`tile data is ${payload.length} bytes, expected ${size}`);
  return payload;
}

// ---------- decode ----------

export interface GpuGroup {
  /** Part.group of these triangles. */
  group: number;
  start: number;
  count: number;
}

/** One building's triangles in one group. */
export interface GpuPart extends GpuGroup {
  building: string;
}

/** A chunk as the GPU takes it. Attribute layout: see facade/three/adapter.ts, with normals padded to 4 bytes. */
export interface GpuChunk {
  vertexCount: number;
  position: Float32Array;
  /** x, y, z, unused. */
  normal: Int8Array;
  uv: Float32Array;
  /** fkColor: tint in sRGB, ambient occlusion. */
  color: Uint8Array;
  /** fkAux: roughness, metalness, kind, per-building random. */
  aux: Uint8Array;
  index: Uint16Array;
  groups: GpuGroup[];
  /** The same triangles by building, in the same order. */
  parts: GpuPart[];
  /** Bounds relative to the tile origin, of what is drawn. */
  min: [number, number, number];
  max: [number, number, number];
}

export interface GpuTile {
  origin: [number, number, number];
  /** Ids drawn from this file. */
  buildings: string[];
  chunks: GpuChunk[];
}

const LINEAR = /* @__PURE__ */ Float64Array.from({ length: 256 }, (_, i) => {
  const c = i / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
});
export const srgbToLinear = (byte: number): number => LINEAR[byte]!;
export function linearToSrgb(v: number): number {
  const c = v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055;
  return Math.max(0, Math.min(255, Math.round(c * 255)));
}

/** The mean of what `materials.ts` takes off a surface where it is occluded (its "grime" step, 0.25 to 0.55). */
export const GRIME = 0.4;

/**
 * Payload to GPU arrays. `keep` leaves buildings out: ones that got a hand-made model, or changed, since the tiles
 * were built. Their vertices stay in the buffers, unused; no triangle points at them.
 */
export function decodeTile(payload: Uint8Array, keep: (id: string) => boolean = () => true): GpuTile {
  const r = new ByteReader(payload);
  const step = r.uv();
  if (step === 0) throw new Error('bad tile header');
  const scale = 1 / step;
  const origin: [number, number, number] = [r.sv(), r.sv(), r.sv()];
  const all: { id: string; random: number; keep: boolean }[] = [];
  const count = r.uv();
  for (let i = 0; i < count; i++) {
    const id = r.ascii();
    all.push({ id, random: r.u8(), keep: keep(id) });
  }
  const chunks: GpuChunk[] = [];
  const chunkCount = r.uv();
  for (let k = 0; k < chunkCount; k++) {
    const n = r.uv();
    const indexCount = r.uv();
    const partCount = r.uv();
    if (n > MAX_VERTICES) throw new Error('bad tile chunk');
    const parts: Part[] = [];
    for (let i = 0; i < partCount; i++) {
      parts.push({
        building: r.uv(),
        group: r.uv(),
        tint: [r.u8(), r.u8(), r.u8()],
        roughness: r.u8(),
        metalness: r.u8(),
        kind: r.u8(),
        grime: r.u8() === 1,
        vertexCount: r.uv(),
        indexCount: r.uv(),
      });
    }
    const position = new Float32Array(n * 3);
    const normal = new Int8Array(n * 4);
    const uv = new Float32Array(n * 2);
    const color = new Uint8Array(n * 4);
    const aux = new Uint8Array(n * 4);
    for (let a = 0; a < 3; a++) {
      let v = 0;
      for (let i = 0; i < n; i++) position[i * 3 + a] = (v += r.sv()) * scale;
    }
    for (let a = 0; a < 2; a++) {
      let v = 0;
      for (let i = 0; i < n; i++) uv[i * 2 + a] = (v += r.sv()) * scale;
    }
    for (let a = 0; a < 3; a++) {
      const src = r.bytes(n);
      for (let i = 0; i < n; i++) normal[i * 4 + a] = src[i]!;
    }
    const ao = r.bytes(n);

    // Indices: read them all, keep the ranges of the buildings that stay.
    let kept = 0;
    for (const p of parts) if (all[p.building]!.keep) kept += p.indexCount;
    const index = new Uint16Array(kept);
    const groups: GpuGroup[] = [];
    const ranges: GpuPart[] = [];
    const min: [number, number, number] = [Infinity, Infinity, Infinity];
    const max: [number, number, number] = [-Infinity, -Infinity, -Infinity];
    let last = 0;
    let out = 0;
    let vertex = 0;
    let seen = 0;
    for (const p of parts) {
      const b = all[p.building]!;
      for (let i = 0; i < p.indexCount; i++) {
        last += r.sv();
        if (b.keep) index[out + i] = last;
      }
      if (b.keep && p.indexCount > 0) {
        const g = groups[groups.length - 1];
        if (g && g.group === p.group) g.count += p.indexCount;
        else groups.push({ group: p.group, start: out, count: p.indexCount });
        const own = ranges[ranges.length - 1];
        if (own && own.group === p.group && own.building === b.id) own.count += p.indexCount;
        else ranges.push({ building: b.id, group: p.group, start: out, count: p.indexCount });
        out += p.indexCount;
      }
      const [r8, g8, b8] = p.tint;
      let lastAo = -1;
      let cr = r8;
      let cg = g8;
      let cb = b8;
      for (let i = vertex; i < vertex + p.vertexCount; i++) {
        const o = ao[i]!;
        if (p.grime && o !== lastAo) {
          const f = 1 - (1 - o / 255) * GRIME;
          cr = linearToSrgb(LINEAR[r8]! * f);
          cg = linearToSrgb(LINEAR[g8]! * f);
          cb = linearToSrgb(LINEAR[b8]! * f);
          lastAo = o;
        }
        color[i * 4] = cr;
        color[i * 4 + 1] = cg;
        color[i * 4 + 2] = cb;
        color[i * 4 + 3] = o;
        aux[i * 4] = p.roughness;
        aux[i * 4 + 1] = p.metalness;
        aux[i * 4 + 2] = p.kind;
        aux[i * 4 + 3] = b.random;
        if (b.keep) {
          for (let a = 0; a < 3; a++) {
            const v = position[i * 3 + a]!;
            if (v < min[a]!) min[a] = v;
            if (v > max[a]!) max[a] = v;
          }
        }
      }
      vertex += p.vertexCount;
      seen += p.indexCount;
    }
    if (vertex !== n || seen !== indexCount) throw new Error('tile parts do not add up');
    if (kept > 0) chunks.push({ vertexCount: n, position, normal, uv, color, aux, index, groups, parts: ranges, min, max });
  }
  return { origin, buildings: all.filter((b) => b.keep).map((b) => b.id), chunks };
}

/** Buffers to move (not copy) when a decoded tile leaves a worker. */
export function transferList(tile: GpuTile): ArrayBuffer[] {
  return tile.chunks.flatMap((c) => [c.position, c.normal, c.uv, c.color, c.aux, c.index].map((a) => a.buffer as ArrayBuffer));
}

export const gpuBytes = (c: { vertexCount: number; index: { length: number } }): number => c.vertexCount * BYTES_PER_VERTEX + c.index.length * 2;
