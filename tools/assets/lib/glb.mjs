// What a GLB or a picture weighs, from its headers alone: quick, and no decoder needed.
import { readFileSync } from 'node:fs';

/** Width, height and format of a PNG, JPEG, WebP or KTX2 file. Null for anything else. */
export function pictureSize(b) {
  const u32 = (o) => b.readUInt32LE(o);
  if (b.length < 30) return null;
  if (b.readUInt32BE(0) === 0x89504e47) return { format: 'png', width: b.readUInt32BE(16), height: b.readUInt32BE(20) };
  if (b.toString('latin1', 0, 4) === 'RIFF' && b.toString('latin1', 8, 12) === 'WEBP') {
    const kind = b.toString('latin1', 12, 16);
    if (kind === 'VP8X') return { format: 'webp', width: 1 + b.readUIntLE(24, 3), height: 1 + b.readUIntLE(27, 3) };
    if (kind === 'VP8L') return { format: 'webp', width: 1 + (u32(21) & 0x3fff), height: 1 + ((u32(21) >>> 14) & 0x3fff) };
    return { format: 'webp', width: b.readUInt16LE(26) & 0x3fff, height: b.readUInt16LE(28) & 0x3fff };
  }
  if (b.toString('latin1', 1, 7) === 'KTX 20') return { format: 'ktx2', width: u32(20), height: u32(24), levels: u32(40) };
  if (b.readUInt16BE(0) === 0xffd8) {
    for (let o = 2; o + 9 < b.length; ) {
      if (b[o] !== 0xff) return null;
      const m = b[o + 1];
      if (m >= 0xc0 && m <= 0xcf && m !== 0xc4 && m !== 0xc8 && m !== 0xcc) return { format: 'jpg', width: b.readUInt16BE(o + 7), height: b.readUInt16BE(o + 5) };
      o += 2 + b.readUInt16BE(o + 2);
    }
  }
  return null;
}

/** Bytes on the GPU. KTX2 becomes a block format of at most one byte per pixel; only there can mipmaps be left out. */
export const gpuBytes = ({ format, width, height, levels }) => width * height * (format === 'ktx2' ? 1 : 4) * (format === 'ktx2' && levels === 1 ? 1 : 4 / 3);

/**
 * { bytes, triangles, draws, materials, textures: [{ name, format, width, height, bytes }], compressed, junk: [text] }
 * `draws` counts primitives as often as they are placed. `junk` is what the game never uses.
 */
export function weighGlb(file, b = readFileSync(file)) {
  if (b.length < 20 || b.readUInt32LE(0) !== 0x46546c67) throw new Error('not a GLB file');
  const jsonLength = b.readUInt32LE(12);
  const g = JSON.parse(b.toString('utf8', 20, 20 + jsonLength));
  const bin = 20 + jsonLength + 8;
  const list = (k) => g[k] ?? [];
  const junk = [];

  let triangles = 0;
  let draws = 0;
  const usedMeshes = new Set();
  const usedNodes = new Set();
  const walk = (i) => {
    if (usedNodes.has(i)) return;
    usedNodes.add(i);
    const n = g.nodes[i];
    if (n.mesh !== undefined) {
      usedMeshes.add(n.mesh);
      const inst = n.extensions?.EXT_mesh_gpu_instancing?.attributes;
      const copies = inst ? g.accessors[Object.values(inst)[0]].count : 1;
      for (const p of g.meshes[n.mesh].primitives) {
        draws++;
        const count = g.accessors[p.indices ?? p.attributes.POSITION].count;
        const mode = p.mode ?? 4;
        triangles += (mode === 4 ? count / 3 : mode > 4 ? count - 2 : 0) * copies;
        if (mode < 4) junk.push('lines or points');
      }
    }
    for (const c of n.children ?? []) walk(c);
  };
  const scenes = list('scenes');
  for (const r of scenes[g.scene ?? 0]?.nodes ?? list('nodes').map((_, i) => i)) walk(r);

  const textures = list('images').map((im, i) => {
    if (im.bufferView === undefined) {
      junk.push(`picture "${im.uri?.slice(0, 40)}" is not inside the file`);
      return null;
    }
    const v = g.bufferViews[im.bufferView];
    const data = b.subarray(bin + (v.byteOffset ?? 0), bin + (v.byteOffset ?? 0) + v.byteLength);
    const size = pictureSize(data);
    if (!size) junk.push(`picture ${im.name ?? i} is in an unknown format`);
    return size && { name: im.name ?? `picture ${i}`, bytes: v.byteLength, ...size };
  }).filter(Boolean);

  // ---------- junk ----------
  if (list('cameras').length) junk.push(`${g.cameras.length} cameras`);
  const lights = g.extensions?.KHR_lights_punctual?.lights?.length ?? 0;
  if (lights) junk.push(`${lights} lights`);
  if (scenes.length > 1) junk.push(`${scenes.length} scenes, only one is shown`);
  const spare = (what, total, used) => total > used && junk.push(`${total - used} unused ${what}`);
  spare('meshes', list('meshes').length, usedMeshes.size);
  const usedMaterials = new Set(list('meshes').flatMap((m) => m.primitives.map((p) => p.material)).filter((m) => m !== undefined));
  spare('materials', list('materials').length, usedMaterials.size);
  const inMaterials = JSON.stringify(list('materials').filter((_, i) => usedMaterials.has(i)));
  const usedImages = new Set(list('textures').filter((_, i) => new RegExp(`"index":${i}[,}]`).test(inMaterials)).flatMap((t) => [t.source, ...Object.values(t.extensions ?? {}).map((e) => e.source)]).filter((s) => s !== undefined));
  spare('pictures', list('images').length, usedImages.size);
  const extras = JSON.stringify([...list('nodes'), ...list('meshes'), ...list('materials')].map((x) => x.extras).filter(Boolean)).length;
  if (extras > 20_000) junk.push(`${Math.round(extras / 1024)} KB of custom properties`);
  const nothing = list('meshes').some((m) => m.primitives.some((p) => p.material === undefined));
  if (nothing) junk.push('a mesh without a material');

  const extensions = list('extensionsUsed');
  return {
    bytes: b.length,
    triangles: Math.round(triangles),
    draws,
    materials: list('materials').length,
    textures,
    compressed: extensions.includes('EXT_meshopt_compression') || extensions.includes('KHR_meshopt_compression') || extensions.includes('KHR_draco_mesh_compression'),
    animations: list('animations').length,
    junk: [...new Set(junk)],
  };
}
