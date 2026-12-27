/** The shared sheet (ten layers of color and relief) and each car type's sheet of paint normals, joined for the graphics card. */
import { ClampToEdgeWrapping, CompressedArrayTexture, type CompressedPixelFormat, type CompressedTexture, LinearFilter, LinearMipmapLinearFilter, NoColorSpace, RepeatWrapping, SRGBColorSpace, type Texture, UnsignedByteType } from 'three';
import type { AppContext } from '../app/context';

/** The order of LAYERS in blender/cars/kit.py. */
export const LAYERS = ['plain', 'sidewall', 'tread', 'mesh', 'facets', 'cloth', 'grain', 'rotor', 'signs', 'engine'] as const;

interface Level { data: Uint8Array; width: number; height: number }
export interface Pictures { color: Texture; relief: Texture; bytes: number }

const weigh = (t: CompressedTexture) => (t.mipmaps as unknown as Level[]).reduce((n, m) => n + m.data.length, 0);

/** Only `high` and up keep the largest copy. */
export async function loadSheet(app: AppContext): Promise<Pictures> {
  const { parsePicture } = await import('../app/gltf');
  const drop = app.settings.level === 'high' ? 0 : 1;
  const join = async (kind: 'color' | 'relief'): Promise<CompressedArrayTexture> => {
    const parts = await Promise.all(LAYERS.map(async (l) => parsePicture(await app.assets.buffer(`textures/cars/${kind}_${l}.ktx2`), app.renderer)));
    const mips = (parts[0]!.mipmaps as unknown as Level[]).slice(drop).map((m, i) => {
      const data = new Uint8Array(m.data.length * parts.length);
      parts.forEach((p, k) => {
        const level = (p.mipmaps as unknown as Level[])[i + drop]!;
        if (level.data.length !== m.data.length) throw new Error(`car picture ${LAYERS[k]} differs in size or format`);
        data.set(level.data, k * m.data.length);
      });
      return { data, width: m.width, height: m.height };
    });
    const t = new CompressedArrayTexture(mips as never, mips[0]!.width, mips[0]!.height, parts.length, parts[0]!.format as CompressedPixelFormat, UnsignedByteType);
    t.colorSpace = kind === 'color' ? SRGBColorSpace : NoColorSpace;
    t.wrapS = t.wrapT = RepeatWrapping;
    t.magFilter = LinearFilter;
    t.minFilter = LinearMipmapLinearFilter;
    t.anisotropy = Math.min(app.settings.anisotropy, app.renderer.capabilities.getMaxAnisotropy());
    t.generateMipmaps = false;
    t.needsUpdate = true;
    for (const p of parts) p.dispose();
    return t;
  };
  const [color, relief] = await Promise.all([join('color'), join('relief')]);
  return { color, relief, bytes: weigh(color) + weigh(relief) };
}

/** The normals of the designed surface for the light near model (blender/cars/shape.py): one sheet a car type. */
export async function loadShape(app: AppContext, file: string): Promise<{ texture: Texture; bytes: number }> {
  const { parsePicture } = await import('../app/gltf');
  const t = await parsePicture(await app.assets.buffer(`textures/cars/${file}_shape.ktx2`), app.renderer);
  t.colorSpace = NoColorSpace;
  t.wrapS = t.wrapT = ClampToEdgeWrapping;
  t.magFilter = LinearFilter;
  t.minFilter = LinearMipmapLinearFilter;
  t.needsUpdate = true;
  const bytes = (t.mipmaps as unknown as { data: { byteLength: number } }[]).reduce((n, m) => n + m.data.byteLength, 0);
  return { texture: t, bytes };
}
