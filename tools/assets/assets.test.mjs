import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';
import { afterAll, describe, expect, it } from 'vitest';
import budgets from './budgets.json';
import { checkModel, checkPicture, globToRegExp, lod1Of, ruleFor } from './check.mjs';
import { gpuBytes, pictureSize, weighGlb } from './lib/glb.mjs';
import { fastestSecond, slowServer } from './lib/slow-server.mjs';
import { openGlb, picturesOf, withPictures, withoutTop } from './gpu-models.mjs';
import { encodePicture, optimizeGlb } from './optimize.mjs';

const dir = mkdtempSync(join(tmpdir(), 'sjsu-assets-'));
afterAll(() => rmSync(dir, { recursive: true, force: true }));

/** A wall with a picture, a door that turns about its hinge, an empty marker, and things the game never uses. */
async function model() {
  const doc = new Document();
  const buffer = doc.createBuffer();
  const n = 24; // cells per side, so there is enough to compress
  const pos = [];
  const uv = [];
  const ix = [];
  for (let y = 0; y <= n; y++) for (let x = 0; x <= n; x++) (pos.push((x / n) * 8, (y / n) * 4, Math.sin(x) * 0.05), uv.push(x / n, y / n));
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) ((a) => ix.push(a, a + 1, a + n + 2, a, a + n + 2, a + n + 1))(y * (n + 1) + x);
  const accessor = (type, a) => doc.createAccessor().setType(type).setArray(a).setBuffer(buffer);
  const geometry = (material) =>
    doc.createMesh('grid').addPrimitive(
      doc.createPrimitive().setMaterial(material).setIndices(accessor('SCALAR', new Uint16Array(ix))).setAttribute('POSITION', accessor('VEC3', new Float32Array(pos)))
        .setAttribute('TEXCOORD_0', accessor('VEC2', new Float32Array(uv))).setAttribute('TEXCOORD_1', accessor('VEC2', new Float32Array(uv))),
    );
  const px = Buffer.from(Uint8Array.from({ length: 256 * 256 * 3 }, (_, i) => (i * 7919) % 251));
  const png = await sharp(px, { raw: { width: 256, height: 256, channels: 3 } }).png().toBuffer();
  const picture = (name) => doc.createTexture(name).setImage(new Uint8Array(png)).setMimeType('image/png');
  const brick = doc.createMaterial('brick').setBaseColorTexture(picture('color')).setNormalTexture(picture('normal'));
  const scene = doc.createScene();
  scene.addChild(doc.createNode('wall').setMesh(geometry(brick)).setExtras({ note: 'kept' }));
  scene.addChild(doc.createNode('door_1').setMesh(geometry(doc.createMaterial('steel'))).setTranslation([3, 0, 1]).setScale([0.1, 0.5, 1]));
  scene.addChild(doc.createNode('lamp_here').setTranslation([1, 2, 3]));
  scene.addChild(doc.createNode('view').setCamera(doc.createCamera('cam')));
  doc.createMaterial('spare').setBaseColorTexture(picture('spare'));
  const file = join(dir, 'model.glb');
  writeFileSync(file, await new NodeIO().writeBinary(doc));
  return file;
}

describe('the asset checker', () => {
  it('finds the rule for a path', () => {
    expect(globToRegExp('models/**/*_lod1.glb').test('models/a/b/c_lod1.glb')).toBe(true);
    expect(globToRegExp('models/**/*_lod1.glb').test('models/c_lod1.glb')).toBe(true);
    expect(globToRegExp('models/landmarks/*.glb').test('models/landmarks/campus_props/arch.glb')).toBe(false);
    expect(ruleFor(budgets.files.models, 'models/landmarks/king_library.glb').triangles).toBe(200_000);
    expect(ruleFor(budgets.files.models, 'models/landmarks/king_library_lod1.glb').triangles).toBe(15_000);
    expect([lod1Of('a/b.glb'), lod1Of('a/b_lod0.glb')]).toEqual(['a/b_lod1.glb', 'a/b_lod1.glb']);
  });

  it('weighs a GLB from its header and names what is wrong', async () => {
    const file = await model();
    const w = weighGlb(file);
    expect([w.triangles, w.draws, w.materials, w.textures.length, w.compressed]).toEqual([24 * 24 * 2 * 2, 2, 3, 3, false]);
    expect(w.textures[0]).toMatchObject({ format: 'png', width: 256, height: 256 });
    expect(w.junk).toEqual(['1 cameras', '1 unused materials', '1 unused pictures']);
    const rule = { triangles: 1000, draws: 1, texturePx: 128, textureMB: 0.5, needsLod1: true };
    const { over } = checkModel('models/x.glb', w, rule, () => false);
    expect(over.map((o) => o.split(/ \d| is /)[0])).toEqual(['triangles', 'draws', 'texture memory', '"color"', '"normal"', '"spare"', 'no light version (x_lod1.glb)']);
    expect(checkModel('models/x.glb', w, { ...rule, triangles: 1e4, draws: 9, texturePx: 256, textureMB: 9 }, (p) => p === 'models/x_lod1.glb').over).toEqual([]);
  });

  it('reads the size of every picture format', async () => {
    const image = sharp({ create: { width: 60, height: 36, channels: 4, background: '#8a4' } });
    for (const bytes of [await image.clone().png().toBuffer(), await image.clone().jpeg().toBuffer(), await image.clone().webp().toBuffer(), await image.clone().webp({ lossless: true }).toBuffer(), await image.clone().removeAlpha().webp().toBuffer()]) {
      expect(pictureSize(bytes)).toMatchObject({ width: 60, height: 36 });
    }
    expect(pictureSize(await encodePicture(await image.png().toBuffer(), { format: 'ktx2', kind: 'color' }))).toMatchObject({ format: 'ktx2', width: 60, height: 36 });
    expect(checkPicture(null, 10, null).over).toEqual(['unknown picture format']);
    expect(checkPicture({ format: 'webp', width: 2048, height: 10 }, 10, { px: 1024 }).over).toHaveLength(1);
  });
});

describe('the optimizer', () => {
  it('makes a model small and leaves it the same model', async () => {
    const file = await model();
    const out = await optimizeGlb(file, { max: 128 });
    expect(await optimizeGlb(file, { max: 128 }).then((b) => b.equals(out))).toBe(true);
    const w = weighGlb('', out);
    expect([w.triangles, w.draws, w.compressed, w.junk]).toEqual([24 * 24 * 2 * 2, 2, true, []]);
    expect(w.textures.map((t) => [t.format, t.width])).toEqual([['ktx2', 128], ['ktx2', 128]]);
    expect(out.length).toBeLessThan(weighGlb(file).bytes / 3);

    await MeshoptDecoder.ready;
    const doc = await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).readBinary(new Uint8Array(out));
    const node = (name) => doc.getRoot().listNodes().find((x) => x.getName() === name);
    expect(node('wall').getExtras()).toEqual({ note: 'kept' });
    expect(node('lamp_here').getTranslation()).toEqual([1, 2, 3]);
    // The door still turns about its hinge.
    expect([node('door_1').getMesh(), node('door_1').getTranslation(), node('door_1').getScale()[0]]).toEqual([null, [3, 0, 1], expect.closeTo(0.1)]);
    const carriers = doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives());
    expect(carriers.every((p) => p.getAttribute('TEXCOORD_1'))).toBe(true);
  }, 30_000);

  it('leaves a baked occlusion picture and its mark alone', async () => {
    const file = await model();
    const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
    const doc = await io.read(file);
    const ktx2 = await encodePicture(await sharp({ create: { width: 64, height: 64, channels: 3, background: '#888' } }).png().toBuffer(), { format: 'ktx2', kind: 'data', uastc: true, mipmaps: false });
    const bake = (name) => doc.createTexture(name).setImage(new Uint8Array(ktx2)).setMimeType('image/ktx2');
    const steel = doc.getRoot().listMaterials().find((m) => m.getName() === 'steel');
    steel.setOcclusionTexture(bake('bake')).getOcclusionTextureInfo().setTexCoord(1).setMinFilter(9729);
    // The same steel without the bake: two materials that differ in one slot only.
    const wall = doc.getRoot().listNodes().find((n) => n.getName() === 'wall').getMesh().listPrimitives()[0];
    wall.setMaterial(steel.clone().setOcclusionTexture(null));
    doc.getRoot().getAsset().extras = { bake: { key: 'abc', version: 1 } };
    const { KHRTextureBasisu } = await import('@gltf-transform/extensions');
    doc.createExtension(KHRTextureBasisu).setRequired(true);
    const baked = join(dir, 'baked.glb');
    writeFileSync(baked, await io.writeBinary(doc));

    const out = await optimizeGlb(baked);
    await MeshoptDecoder.ready;
    const after = await io.registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).readBinary(new Uint8Array(out));
    expect(after.getRoot().getAsset().extras).toEqual({ bake: { key: 'abc', version: 1 } });
    expect(after.getRoot().listMaterials().filter((m) => m.getName() === 'steel')).toHaveLength(2);
    const lit = after.getRoot().listMaterials().find((m) => m.getOcclusionTexture());
    expect(Buffer.from(lit.getOcclusionTexture().getImage()).equals(ktx2)).toBe(true);
    expect([lit.getOcclusionTextureInfo().getTexCoord(), lit.getOcclusionTextureInfo().getMinFilter()]).toEqual([1, 9729]);
    const size = pictureSize(ktx2);
    expect([size.levels, gpuBytes(size), gpuBytes({ ...size, levels: 7 })]).toEqual([1, 4096, expect.closeTo(4096 * (4 / 3))]);
  }, 30_000);

  it('writes WebP on request, and can work on its own output', async () => {
    const file = await model();
    const once = await optimizeGlb(file, { format: 'webp', quality: 70 });
    expect(weighGlb('', once).textures.map((t) => [t.format, t.width])).toEqual([['webp', 256], ['webp', 256]]);
    const again = join(dir, 'again.glb');
    writeFileSync(again, once);
    const twice = weighGlb('', await optimizeGlb(again, { format: 'webp' }));
    expect([twice.triangles, twice.textures.map((t) => t.bytes)]).toEqual([24 * 24 * 2 * 2, weighGlb('', once).textures.map((t) => t.bytes)]);
  }, 30_000);
});

describe('converting the pictures of a finished model', () => {
  const rest = ({ json, bin }) => {
    const pictures = new Set(json.images.map((i) => i.bufferView));
    return json.bufferViews.flatMap((v, i) => {
      const r = v.extensions?.EXT_meshopt_compression ?? v;
      return pictures.has(i) || r.buffer !== 0 ? [] : [bin.subarray(r.byteOffset ?? 0, (r.byteOffset ?? 0) + r.byteLength).toString('base64')];
    });
  };

  it('changes the pictures and not one byte of anything else', async () => {
    const source = openGlb(await optimizeGlb(await model(), { format: 'webp' })); // as the modelers deliver: meshopt and WebP
    const pictures = picturesOf(source, 128);
    expect(pictures.map((p) => [p.kind, p.max])).toEqual([['color', 128], ['normal', 128]]);
    const made = new Map(await Promise.all(pictures.map(async (p) => [p.image, await encodePicture(p.bytes, { format: 'ktx2', kind: p.kind, max: p.max })])));
    const file = withPictures(source, made);
    const out = openGlb(file);
    for (const k of ['nodes', 'meshes', 'accessors', 'materials', 'samplers', 'scenes']) expect(out.json[k]).toEqual(source.json[k]);
    expect(rest(out)).toEqual(rest(source));
    expect(rest(out).length).toBeGreaterThan(2);
    expect([out.json.extensionsRequired.includes('KHR_texture_basisu'), out.json.extensionsUsed.includes('EXT_texture_webp')]).toEqual([true, false]);
    await MeshoptDecoder.ready;
    const doc = await new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }).readBinary(new Uint8Array(file));
    expect(doc.getRoot().listTextures().map((t) => [t.getMimeType(), ...t.getSize()])).toEqual([['image/ktx2', 128, 128], ['image/ktx2', 128, 128]]);
    expect(weighGlb('', file).triangles).toBe(24 * 24 * 2 * 2);
  }, 30_000);

  it('leaves out the largest size of a picture and keeps the others byte for byte', async () => {
    const [p] = picturesOf(openGlb(await optimizeGlb(await model(), { format: 'webp' })), 128);
    const whole = await encodePicture(p.bytes, { format: 'ktx2', kind: 'color', max: 128, exact: true });
    const less = withoutTop(whole);
    const sizes = (b) => Array.from({ length: b.readUInt32LE(40) }, (_, i) => [0, 8].map((k) => Number(b.readBigUInt64LE(80 + i * 24 + k)))).map(([at, n]) => b.subarray(at, at + n).toString('base64'));
    expect(pictureSize(less)).toEqual({ ...pictureSize(whole), width: 64, height: 64, levels: pictureSize(whole).levels - 1 });
    expect(sizes(less)).toEqual(sizes(whole).slice(1));
    const about = (b, at) => b.subarray(b.readUInt32LE(at), b.readUInt32LE(at) + b.readUInt32LE(at + 4)).toString('base64');
    expect([about(less, 48), about(less, 56)]).toEqual([about(whole, 48), about(whole, 56)]);
  }, 30_000);

  it('knows baked shade, which may not be resized', async () => {
    const source = openGlb(await optimizeGlb(await model(), { format: 'webp' }));
    source.json.materials[0].occlusionTexture = { ...source.json.materials[0].pbrMetallicRoughness.baseColorTexture, texCoord: 1 };
    expect(picturesOf(source, 128).map((p) => p.kind)).toEqual(['color', 'normal']);
    source.json.asset.extras = { bake: {} };
    expect(picturesOf(source, 128).map((p) => [p.kind, p.max])).toEqual([['baked', 4096], ['normal', 128]]);
  }, 30_000);
});

describe('the slow server', () => {
  it('sends everything over one line of the given speed', async () => {
    writeFileSync(join(dir, 'a.bin'), Buffer.alloc(1_500_000, 7));
    writeFileSync(join(dir, 'text.json'), JSON.stringify(Array(5000).fill('campus')));
    const line = { mbps: 40, latency: 20 };
    const server = await slowServer(dir, line);
    const get = async (path) => (await fetch(server.url + path)).arrayBuffer().then((b) => b.byteLength);
    const t0 = performance.now();
    expect(await Promise.all(['a.bin', 'a.bin?v=2'].map(get))).toEqual([1_500_000, 1_500_000]);
    const s = (performance.now() - t0) / 1000;
    expect(s).toBeGreaterThan(0.58); // 3 MB at 5 MB/s, less the 30 ms it may catch up
    expect(s).toBeLessThan(2); // 0.6 s on a quiet PC
    expect(fastestSecond(server.pieces)).toBeLessThan(40 * 1.05);
    line.mbps = 0;
    expect(await get('text.json')).toBe(45_001);
    expect(server.log.at(-1)).toMatchObject({ path: 'text.json', status: 200, raw: 45_001 });
    expect(server.log.at(-1).sent).toBeLessThan(1000); // gzip
    expect((await fetch(`${server.url}../package.json`)).status).toBe(404);
    expect((await fetch(`${server.url}%2e%2e%2f%2e%2e%2fsecret`)).status).toBe(404);
    await server.close();
  });
});
