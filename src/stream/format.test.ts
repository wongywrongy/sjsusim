import { deflateRawSync, inflateRawSync } from 'node:zlib';
import { deflateSync } from 'three/addons/libs/fflate.module.js';
import { describe, expect, it } from 'vitest';
import type { MeshPart } from '../../shared/types';
import { FAMILIES, FAMILY_ROUGHNESS } from '../facade/three/adapter';
import { BYTES_PER_VERTEX, ByteReader, ByteWriter, FORMAT_VERSION, type GpuChunk, type GpuPart, MAX_VERTICES, STEPS, decodeTile, encodeTile, gpuBytes, openFile, sealFile, transferList } from './format';
import { shadowRanges } from './mesh';
import { FAMILY_ORDER, GLASS_GROUP, type PackBuilding, ROUGHNESS, packTile } from './pack';

/** A strip of upright panels, 1 x 3 m each, four vertices apiece. */
function wall(material: string, panels: number, x = 0): MeshPart {
  const positions = new Float32Array(panels * 12);
  const normals = new Float32Array(panels * 12);
  const uvs = new Float32Array(panels * 8);
  const ao = new Float32Array(panels * 4);
  const indices = new Uint32Array(panels * 6);
  for (let i = 0; i < panels; i++) {
    const u = (i % 50) + 0.123;
    const v = 3.5 * Math.floor(i / 50);
    positions.set([x + u, v, 0.77, x + u + 1, v, 0.77, x + u + 1, v + 3, 0.77, x + u, v + 3, 0.77], i * 12);
    for (let k = 0; k < 4; k++) normals.set([0, 0, 1], i * 12 + k * 3);
    uvs.set([u, v, u + 1, v, u + 1, v + 3, u, v + 3], i * 8);
    ao.set([0.5, 0.5, 1, 1], i * 4);
    indices.set([0, 1, 2, 0, 2, 3].map((k) => k + i * 4), i * 6);
  }
  return { material, positions, normals, uvs, ao, indices };
}
const house = (id: string, parts: MeshPart[], x = 0): PackBuilding => ({ id, anchor: [x, 2, -5], parts });

describe('the tile format', () => {
  it('counts the same families as the facade kit', () => {
    expect(FAMILY_ORDER).toEqual(FAMILIES);
    expect(ROUGHNESS).toEqual(FAMILY_ROUGHNESS);
  });

  it('stores numbers of any size', () => {
    const w = new ByteWriter();
    const values = [0, 1, -1, 63, -64, 64, 127, 128, -8192, 8191, 1 << 20, -(1 << 28), 2 ** 31 - 1, -(2 ** 31)];
    for (const v of values) w.sv(v);
    w.uv(2 ** 32 - 1);
    w.ascii('w25774628');
    const r = new ByteReader(w.finish());
    expect(values.map(() => r.sv())).toEqual(values);
    expect(r.uv()).toBe(2 ** 32 - 1);
    expect(r.ascii()).toBe('w25774628');
    expect(() => r.u8()).toThrow(/too early/);
  });

  it('gives back every vertex to within half a step, and every triangle', () => {
    for (const lod of [0, 1, 2] as const) {
      const part = wall('brick', 7);
      const origin = [48, 0, 48] as const;
      const t = decodeTile(encodeTile(packTile([house('a', [part], 40.4)], lod, origin)));
      expect(t.buildings).toEqual(['a']);
      expect(t.origin).toEqual([48, 0, 48]);
      expect(t.chunks.length).toBe(1);
      const c = t.chunks[0]!;
      expect(c.index).toEqual(Uint16Array.from(part.indices));
      const at = [40.4, 2, -5];
      for (let i = 0; i < part.positions.length; i++) expect(Math.abs(c.position[i]! + origin[i % 3]! - (part.positions[i]! + at[i % 3]!))).toBeLessThanOrEqual(0.5 / STEPS[lod] + 1e-6);
      for (let i = 0; i < part.uvs.length; i++) expect(Math.abs(c.uv[i]! - part.uvs[i]!)).toBeLessThanOrEqual(0.5 / STEPS[lod] + 1e-6);
      expect([...c.normal.slice(0, 4)]).toEqual([0, 0, 127, 0]);
      expect([c.color[3], c.color[11]]).toEqual([128, 255]);
      expect([c.min[0], c.max[1]]).toEqual([Math.min(...c.position.filter((_, i) => i % 3 === 0)), Math.max(...c.position.filter((_, i) => i % 3 === 1))]);
    }
  });

  it('uses only strides that Metal takes, 32 bytes in all', () => {
    const c = decodeTile(encodeTile(packTile([house('a', [wall('brick', 3)])], 0, [0, 0, 0]))).chunks[0]!;
    const strides = [c.position, c.normal, c.uv, c.color, c.aux].map((a) => a.byteLength / c.vertexCount);
    expect(strides.every((s) => s % 4 === 0)).toBe(true);
    expect(strides.reduce((a, b) => a + b)).toBe(BYTES_PER_VERTEX);
    expect(gpuBytes(c)).toBe(c.vertexCount * 32 + c.index.byteLength);
    expect(new Set(transferList({ origin: [0, 0, 0], buildings: [], chunks: [c] })).size).toBe(6);
  });

  it('draws a tile in few pieces: one per family in full, plain paint and glass from afar', () => {
    const two = [house('a', [wall('brick', 2), wall('glass', 1), wall('stucco', 1)]), house('b', [wall('glass', 1), wall('brick', 2)], 60)];
    const groups = (lod: 0 | 1 | 2): (string | number)[] => decodeTile(encodeTile(packTile(two.map((b, i) => ({ ...b, tile: i })), lod, [0, 0, 0]))).chunks.flatMap((c) => c.groups.map((g) => (lod === 2 ? g.group : FAMILY_ORDER[g.group]!)));
    expect(groups(0)).toEqual(['brick', 'stucco', 'glass']);
    expect(groups(1)).toEqual(['paint', 'glass']);
    expect(groups(2)).toEqual([0, 1]); // one per tile, whatever it is made of
  });

  it('can leave the glass of one building out of the shadow', () => {
    const file = (parts: MeshPart[], lod: 0 | 1 = 0): GpuChunk => decodeTile(encodeTile(packTile(['a', 'b', 'c'].map((id, i) => house(id, parts, i * 60)), lod, [0, 0, 0]))).chunks[0]!;
    const clear = (...ids: string[]) => (p: GpuPart): boolean => p.group === GLASS_GROUP && ids.includes(p.building);
    for (const lod of [0, 1] as const) {
      const c = file([wall('glass', 4), wall('garage_void', 1), wall('brick', 2)], lod);
      expect(c.groups.map((g) => FAMILY_ORDER[g.group])).toEqual([lod === 0 ? 'brick' : 'paint', 'void', 'glass']);
      const solid = 3 * 6 * (1 + 2);
      const all = solid + 3 * 6 * 4;
      expect(shadowRanges(c.parts, clear())).toEqual([{ start: 0, count: all }]); // the usual case is one draw
      expect(shadowRanges(c.parts, clear('a'))).toEqual([{ start: 0, count: solid }, { start: solid + 24, count: 48 }]);
      expect(shadowRanges(c.parts, clear('b'))).toEqual([{ start: 0, count: solid + 24 }, { start: solid + 48, count: 24 }]);
      expect(shadowRanges(c.parts, clear('c'))).toEqual([{ start: 0, count: solid + 48 }]);
      expect(shadowRanges(c.parts, clear('a', 'b', 'c'))).toEqual([{ start: 0, count: solid }]);
    }
    expect(shadowRanges(file([wall('glass', 2)]).parts, clear('a', 'b', 'c'))).toEqual([]);
  });

  it('splits what does not fit into one chunk, and loses nothing', () => {
    const part = wall('brick', 20_000); // 80,000 vertices
    const tile = packTile([house('a', [part]), house('b', [wall('brick', 3)], 80)], 0, [0, 0, 0]);
    expect(tile.chunks.length).toBe(2);
    expect(tile.chunks.every((c) => c.ao.length <= MAX_VERTICES)).toBe(true);
    expect(tile.chunks.reduce((n, c) => n + c.indices.length, 0)).toBe(part.indices.length + 18);
    for (const c of tile.chunks) expect(Math.max(...[...new Set(c.indices)])).toBe(c.ao.length - 1);
  });

  it('leaves buildings out on request, down to nothing', () => {
    const file = encodeTile(packTile([house('a', [wall('brick', 2)]), house('b', [wall('brick', 5)], 60)], 0, [0, 0, 0]));
    const only = decodeTile(file, (id) => id === 'b');
    expect(only.buildings).toEqual(['b']);
    expect(only.chunks[0]!.index.length).toBe(30);
    expect(only.chunks[0]!.min[0]).toBeGreaterThan(59);
    expect(decodeTile(file, () => false)).toEqual({ origin: [0, 0, 0], buildings: [], chunks: [] });
  });

  it('opens what fflate packed with any inflate, and refuses anything else', async () => {
    const payload = encodeTile(packTile([house('a', [wall('brick', 30)])], 0, [0, 0, 0]));
    const inflate = (b: Uint8Array): Uint8Array => new Uint8Array(inflateRawSync(b));
    const file = sealFile(payload, (d) => deflateSync(d, { level: 9 }));
    expect(await openFile(file, inflate)).toEqual(payload);
    expect(await openFile(sealFile(payload, (d) => new Uint8Array(deflateRawSync(d))), inflate)).toEqual(payload);
    await expect(openFile(new TextEncoder().encode('<!doctype html>'), inflate)).rejects.toThrow(/not a tile file/);
    const other = file.slice();
    other[3] = FORMAT_VERSION + 1;
    await expect(openFile(other, inflate)).rejects.toThrow(/rebuild the tiles/);
    const short = file.slice();
    new DataView(short.buffer).setUint32(4, payload.length + 1, true);
    await expect(openFile(short, inflate)).rejects.toThrow(/expected/);
    expect(() => decodeTile(payload.subarray(0, payload.length - 9))).toThrow(/too early/);
  });
});
