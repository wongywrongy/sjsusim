/**
 * Loading the tree files that blender/nature/trees/build.py writes: the list of models, the pictures (KTX2, which stay
 * compressed on the graphics card) and the models (GLB).
 *
 * All pictures of one kind live in one texture array, so that every species can be drawn with the same material. The
 * arrays are filled layer by layer as files arrive.
 */
import {
  type BufferGeometry, CompressedArrayTexture, type CompressedPixelFormat, type CompressedTexture, LinearFilter, LinearMipmapLinearFilter, type Mesh, NoColorSpace, RepeatWrapping,
  SRGBColorSpace, type TextureDataType, type WebGLRenderer,
} from 'three';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import type { Assets } from '../../app/assets';
import type { VariantSize } from './placement';

export const MODELS = 'models/nature/trees/';
export const TEXTURES = 'textures/nature/trees/';

/** A palm's crown keeps its size while the trunk takes the height, so its pictures are stretched in two parts. Meters. */
export interface PalmView {
  /** Height of the top of the trunk. */
  neck: number;
  /** Where crown and trunk part in the pictures: seen level, seen from above. */
  cut: [number, number];
  /** Width of the trunk's part as a share of the crown's. */
  strip: number;
}

/** One built tree, as listed in trees.json. */
export interface TreeVariant extends VariantSize {
  name: string;
  /** Layer of its leaves, and of its bark (counted after all leaf layers). */
  leaf: number;
  bark: number;
  /** The other bark of a palm: old leaf bases. Same as `bark` for all others. */
  bark2: number;
  /** Trunk thickness at breast height, meters. */
  dbh: number;
  /** Close model (<name>.glb), near (<name>_near.glb) and middle (<name>_lod1.glb). */
  triangles: [number, number, number];
  /** For each of the three heights a picture was taken from: half width, lowest and highest point in meters. */
  far: [number, number, number][];
  /** Trees of the new kind (SPECIES in blender/nature/trees/pack_new.mjs) only: */
  /** Layer of the leaves of the middle model, which shows whole boughs; the near one shows twigs. */
  leaf2?: number;
  /** How fast the limit between leaf and gap falls per halved picture, twigs and boughs: keeps crowns full far away. */
  limits?: [number, number];
  /** Its shadow pictures: page (counted over all channels) and row, eight to a page. */
  shadeAt?: [page: number, row: number];
  /** Color of its leaves next to their pictures; brightness of the near model and of the distant pictures against the middle model; mean green of the latter. */
  look?: { tone: [number, number, number]; gain: [near: number, far: number]; green: number; blooms?: boolean };
  /** Distant pictures from all sides: layer, half width in meters, window (half width, low, high) level and raised. */
  view?: { layer: number; half: number; windows: [number[], number[]]; mid: number; palm?: PalmView };
  /** Where its pictures are: page, x, y in pixels of a 1024 page. See `pictureCorners` for where that is in the files. */
  at: { level: [number, number, number]; raised: [number, number, number] };
}

export interface TreeManifest {
  /** The two leaf sheets whose gaps are the pattern of light under any crown, and how often they repeat (1 = as in the first build, 0.5 = half as often). */
  flecks?: [first: number, second: number, scale?: number];
  leaf: { sheets: string[] };
  bark: { sheets: string[] };
  /** width: pixels of one level picture. folder: where the pages are. shades: files with shadow pictures, if not only of these pages. */
  far: { pages: number; levelPages: number; width: number; folder?: string; shades?: number };
  /** Pictures of trees of the new kind, one file per model: `level` sides at eye level, `raised` from 45 degrees up. */
  views?: { files: string[]; level: number; raised: number };
  variants: TreeVariant[];
}

/** Files with pictures of distant trees: four level pages to a file at half their size, then the raised pages. */
export const pictureFiles = ({ pages, levelPages }: TreeManifest['far']): number => Math.ceil(levelPages / 4) + pages - levelPages;
/** Files with their coverage, for the shadows: four of the above in the channels of each. */
export const shadeFiles = (far: TreeManifest['far']): number => far.shades ?? Math.ceil(pictureFiles(far) / 4);
/** File number and corner (0..1) of a tree's pictures, the way pack_new.mjs lays them out. */
export function pictureCorners(v: Pick<TreeVariant, 'at' | 'shadeAt'>, { far }: Pick<TreeManifest, 'far'>): { level: [number, number, number]; raised: [number, number, number] } {
  if (v.shadeAt) return { level: [v.shadeAt[0], 0, v.shadeAt[1] / 8], raised: [v.shadeAt[0], 0.5, v.shadeAt[1] / 8] }; // shadows only
  const [p, x, y] = v.at.level;
  const [q, s, t] = v.at.raised;
  return {
    level: [p >> 2, (p & 1) / 2 + x / 2048, ((p >> 1) & 1) / 2 + y / 2048],
    raised: [Math.ceil(far.levelPages / 4) + q - far.levelPages, s / 1024, t / 1024],
  };
}

/** File of a sheet: 'plane' is leaf_plane, 'new/planetwig' is new/leaf_planetwig. */
export function sheetFile(what: 'leaf' | 'bark' | 'shade' | 'far', name: string, end = ''): string {
  const cut = name.lastIndexOf('/') + 1;
  return `${name.slice(0, cut)}${what}_${name.slice(cut)}${end}`;
}

/** Reads a file, and asks again if the network hiccups: one lost picture must not cost the campus its trees. */
export async function readFile(assets: Pick<Assets, 'buffer'>, path: string, pauses: readonly number[] = [400, 1500, 4000]): Promise<ArrayBuffer> {
  for (const pause of pauses) {
    try {
      return await assets.buffer(path);
    } catch {
      await new Promise((r) => setTimeout(r, pause));
    }
  }
  return assets.buffer(path);
}

/** Runs a few loads at a time, the most urgent first. */
export class LoadQueue {
  private readonly waiting: { urgency: number; run: () => Promise<void> }[] = [];
  private active = 0;
  private closed = false;

  constructor(private readonly width: number) {}

  /** Smaller numbers go first. */
  add<T>(urgency: number, load: () => Promise<T>): Promise<T> {
    return new Promise<T>((resolve, reject) => {
      this.waiting.push({ urgency, run: () => load().then(resolve, reject) });
      this.next();
    });
  }
  close(): void {
    this.closed = true;
    this.waiting.length = 0;
  }
  private next(): void {
    if (this.closed || this.active >= this.width || this.waiting.length === 0) return;
    let best = 0;
    for (let i = 1; i < this.waiting.length; i++) if (this.waiting[i]!.urgency < this.waiting[best]!.urgency) best = i;
    const [job] = this.waiting.splice(best, 1);
    this.active++;
    void job!.run().finally(() => {
      this.active--;
      this.next();
    });
  }
}

/** Decodes KTX2 files for this graphics card. Close it when everything is loaded: it holds workers and memory. */
export class PictureLoader {
  private readonly loader: KTX2Loader;
  bytes = 0;

  constructor(private readonly assets: Assets, renderer: WebGLRenderer) {
    this.loader = new KTX2Loader().detectSupport(renderer);
  }
  async load(path: string): Promise<CompressedTexture> {
    const file = await readFile(this.assets, path);
    this.bytes += file.byteLength;
    return new Promise((resolve, reject) => this.loader.parse(file, (t) => resolve(t as CompressedTexture), (e) => reject(e instanceof Error ? e : new Error(`${path}: ${String(e)}`))));
  }
  close(): void {
    this.loader.dispose();
  }
}

/** A texture array filled one layer at a time. The first picture decides size and format. */
export class PictureStack {
  texture: CompressedArrayTexture | null = null;
  /** On the graphics card, with all smaller sizes. */
  bytes = 0;

  constructor(
    private readonly layers: number,
    private readonly options: { color: boolean; repeat: boolean; anisotropy: number; name: string },
  ) {}

  put(layer: number, picture: CompressedTexture): void {
    const mips = picture.mipmaps!;
    const top = mips[0]!;
    if (!this.texture) {
      const data = mips.map((m) => ({ data: new Uint8Array(m.data.byteLength * this.layers), width: m.width, height: m.height }));
      const t = new CompressedArrayTexture(data as never, top.width, top.height, this.layers, picture.format as CompressedPixelFormat, picture.type as TextureDataType);
      t.name = `trees:${this.options.name}`;
      t.minFilter = LinearMipmapLinearFilter;
      t.magFilter = LinearFilter;
      if (this.options.repeat) t.wrapS = t.wrapT = RepeatWrapping;
      t.colorSpace = this.options.color ? SRGBColorSpace : NoColorSpace;
      t.anisotropy = this.options.anisotropy;
      this.texture = t;
      this.bytes = data.reduce((n, m) => n + m.data.byteLength, 0);
    }
    const t = this.texture;
    if (picture.format !== t.format || top.width !== t.image.width) throw new Error(`${this.options.name} ${layer}: pictures of one array must have the same size and format`);
    mips.forEach((m, i) => {
      const to = t.mipmaps![i]!.data as unknown as Uint8Array;
      to.set(new Uint8Array(m.data.buffer, m.data.byteOffset, m.data.byteLength), layer * m.data.byteLength);
    });
    t.addLayerUpdate(layer);
    t.needsUpdate = true;
  }
  dispose(): void {
    this.texture?.dispose();
    this.texture = null;
  }
}

/** The one mesh in a tree GLB. */
export async function loadModel(assets: Assets, renderer: WebGLRenderer, path: string): Promise<{ geometry: BufferGeometry; bytes: number; download: number }> {
  const file = await readFile(assets, path);
  const { parseGLB } = await import('../../app/gltf');
  const root = await parseGLB(file, renderer, assets.url(MODELS));
  let geometry: BufferGeometry | null = null;
  root.traverse((o) => {
    if ((o as Mesh).isMesh) {
      geometry = (o as Mesh).geometry;
      const m = (o as Mesh).material;
      for (const one of Array.isArray(m) ? m : [m]) one.dispose();
    }
  });
  if (!geometry) throw new Error(`${path}: no mesh inside`);
  return { geometry, bytes: geometryBytes(geometry), download: file.byteLength };
}

function geometryBytes(g: BufferGeometry): number {
  const buffers = new Map<ArrayBufferLike, number>();
  const count = (a: ArrayBufferView) => buffers.set(a.buffer, Math.max(buffers.get(a.buffer) ?? 0, a.byteLength));
  for (const a of Object.values(g.attributes)) count(('data' in a ? a.data.array : a.array) as unknown as ArrayBufferView);
  if (g.index) count(g.index.array as unknown as ArrayBufferView);
  return [...buffers.values()].reduce((n, b) => n + b, 0);
}
