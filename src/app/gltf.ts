/**
 * GLB loading with every compression the art tracks may export: meshopt, Draco and KTX2 textures.
 * This module is imported lazily (only when the manifest names a model), so the loaders are not in the first download.
 * The Draco and Basis decoder files are three's own, found through the URLs built into its loaders: Vite serves them
 * in dev and copies them into the build, so nothing here (or in any other track's loader) has to set a decoder path.
 */
import type { CompressedTexture, Group, Mesh, MeshStandardMaterial, Texture, WebGLRenderer } from 'three';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { DRACO_GLTF_CONFIG, DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { modelTextures } from './textures';

let loader: GLTFLoader | null = null;
let draco: DRACOLoader | null = null;
let ktx2: KTX2Loader | null = null;

function getLoader(renderer: WebGLRenderer): GLTFLoader {
  if (loader) return loader;
  draco = new DRACOLoader().setDecoderPath(DRACO_GLTF_CONFIG); // the smaller decoder build, enough for glTF
  ktx2 = new KTX2Loader().detectSupport(renderer);
  loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).setDRACOLoader(draco).setKTX2Loader(ktx2);
  return loader;
}

/** Parse GLB bytes into a scene graph. Rejects on anything that is not a loadable binary glTF. */
export async function parseGLB(bytes: ArrayBuffer, renderer: WebGLRenderer, resourcePath: string): Promise<Group> {
  if (bytes.byteLength < 20 || new DataView(bytes).getUint32(0, true) !== 0x46546c67) throw new Error('not a GLB file (bad magic number)');
  const gltf = await getLoader(renderer).parseAsync(bytes, resourcePath);
  // Which picture of the file each texture shows, for whoever has a better version of it (src/stream/sharp.ts).
  const { textures = [] } = gltf.parser.json as { textures?: { source?: number; extensions?: Record<string, { source?: number }> }[] };
  const images = new Map<Texture['source'], number>();
  for (const [o, at] of gltf.parser.associations) {
    const def = (o as Texture).isTexture && at.textures !== undefined ? textures[at.textures] : undefined;
    const image = def?.extensions?.['KHR_texture_basisu']?.source ?? def?.extensions?.['EXT_texture_webp']?.source ?? def?.source;
    if (image !== undefined) images.set((o as Texture).source, image);
  }
  // Color textures seen at a flat angle (paving, long walls) stay sharp. Nothing is uploaded yet, so this costs no re-upload.
  const anisotropy = Math.min(modelTextures.anisotropy, renderer.capabilities.getMaxAnisotropy());
  gltf.scene.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    for (const mat of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as MeshStandardMaterial[]) {
      for (const v of Object.values(mat)) if ((v as Texture | null)?.isTexture && images.has((v as Texture).source)) (v as Texture).userData.image = images.get((v as Texture).source);
      if (mat.map) mat.map.anisotropy = anisotropy;
      if (mat.emissiveMap) mat.emissiveMap.anisotropy = anisotropy;
    }
  });
  return gltf.scene;
}

/** One KTX2 file. Nothing is uploaded yet. */
export function parsePicture(bytes: ArrayBuffer, renderer: WebGLRenderer): Promise<CompressedTexture> {
  getLoader(renderer);
  return new Promise((resolve, reject) => ktx2!.parse(bytes, (t) => resolve(t as CompressedTexture), reject));
}

export function disposeLoaders(): void {
  draco?.dispose();
  ktx2?.dispose();
  loader = draco = ktx2 = null;
}
