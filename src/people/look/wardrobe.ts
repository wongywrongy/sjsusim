/**
 * Bodies, faces, hair, outfits and bags as separate pieces on one skeleton (public/models/people/next/pieces.*), and the
 * sheets they share. A person is a list of piece names: `dress` puts them together into one mesh per version.
 */
import { BufferAttribute, BufferGeometry, Sphere, type Texture, Vector3 } from 'three';
import type { AppContext } from '../../app/context';
import { stack } from '../assets';
import { type JointFile, Rig } from '../rig';
import type { NewModel } from './crowd';
import type { Recipe } from './recipe';

interface Piece { at: number; count: number; sheet: number; kind: number; slot: number; lods: [number, number][] }
interface PieceFile { unit: number; blink: number; stride: number; joints: JointFile[]; pieces: Record<string, Piece> }

export interface Dressed {
  /** Finest first. All versions share their vertices. */
  lods: BufferGeometry[];
  /** What throws the shadow, for near and for far: closed hair instead of single strands. */
  casters: [BufferGeometry, BufferGeometry];
}

const MODELS = 'models/people/next/', PICTURES = 'textures/people/next/';
const SHEETS = 4;

export class Wardrobe {
  private constructor(
    private readonly file: PieceFile,
    private readonly bytes: ArrayBuffer,
    readonly colors: Texture,
    readonly reliefs: Texture,
    readonly weaves: Texture,
    /** What all pictures take on the graphics card, bytes. */
    readonly textureBytes: number,
  ) {}

  static async load(ctx: AppContext, { skip = 0, anisotropy = 4 } = {}): Promise<Wardrobe> {
    const { parsePicture } = await import('../../app/gltf');
    const names = ['_color', '_nra'].flatMap((n) => Array.from({ length: SHEETS }, (_, k) => `sheet${k}${n}`)).concat(Array.from({ length: SHEETS }, (_, k) => `weave${k}`));
    const [file, bytes, ...pictures] = await Promise.all([
      ctx.assets.json<PieceFile>(`${MODELS}pieces.json`),
      ctx.assets.buffer(`${MODELS}pieces.bin`),
      ...names.map(async (n) => parsePicture(await ctx.assets.buffer(`${PICTURES}${n}.ktx2`), ctx.renderer)),
    ]);
    const [colors, reliefs, weaves] = [0, 1, 2].map((k) => stack(pictures.slice(k * SHEETS, (k + 1) * SHEETS), k < 2 ? skip : 0, anisotropy)) as [Texture, Texture, Texture];
    weaves.wrapS = weaves.wrapT = 1000; // RepeatWrapping
    const size = (t: Texture) => ((t as unknown as { mipmaps?: { data: Uint8Array }[] }).mipmaps ?? []).reduce((n, m) => n + m.data.byteLength, 0);
    return new Wardrobe(file, bytes, colors, reliefs, weaves, size(colors) + size(reliefs) + size(weaves));
  }

  get blink(): number {
    return this.file.blink;
  }
  rig(): Rig {
    return new Rig(this.file.joints);
  }
  has(piece: string): boolean {
    return piece in this.file.pieces;
  }

  /** Somebody for the crowd. */
  model(r: Recipe): NewModel {
    const next = this.dress(r.pieces), at = (n: string) => this.file.joints.findIndex((j) => j.name === n);
    return { id: r.id, lods: next.lods, next, rig: this.rig(), bones: { head: at('head'), neck: at('neck_01') }, pack: r.pieces.includes('bag'), skin: r.skin };
  }

  dress(names: readonly string[]): Dressed {
    const { file, bytes } = this;
    const list = names.map((n) => {
      const p = file.pieces[n];
      if (!p) throw new Error(`people: no piece "${n}"`);
      return p;
    });
    const count = list.reduce((n, p) => n + p.count, 0);
    const pos = new Float32Array(count * 3), nor = new Int8Array(count * 4), uv = new Uint16Array(count * 2), bones = new Uint8Array(count * 4), weights = new Uint8Array(count * 4), blink = new Int8Array(count * 4), part = new Uint8Array(count * 4);
    const view = new DataView(bytes);
    let v = 0;
    const base = list.map((p) => {
      const first = v;
      for (let i = 0; i < p.count; i++, v++) {
        const o = p.at + i * file.stride;
        for (let c = 0; c < 3; c++) {
          pos[v * 3 + c] = (view.getInt16(o + c * 2, true) / 32767) * file.unit;
          nor[v * 4 + c] = view.getInt8(o + 8 + c);
          blink[v * 4 + c] = view.getInt8(o + 24 + c);
        }
        uv[v * 2] = view.getUint16(o + 12, true);
        uv[v * 2 + 1] = view.getUint16(o + 14, true);
        for (let c = 0; c < 4; c++) {
          bones[v * 4 + c] = view.getUint8(o + 16 + c);
          weights[v * 4 + c] = view.getUint8(o + 20 + c);
        }
        part[v * 4] = p.sheet;
        part[v * 4 + 1] = p.kind;
        part[v * 4 + 2] = p.slot;
      }
      return first;
    });
    const shared: [string, BufferAttribute][] = [
      ['position', new BufferAttribute(pos, 3)], ['normal', new BufferAttribute(nor, 4, true)], ['uv', new BufferAttribute(uv, 2, true)], ['_bones', new BufferAttribute(bones, 4)],
      ['_weights', new BufferAttribute(weights, 4, true)], ['_blink', new BufferAttribute(blink, 4, true)], ['_part', new BufferAttribute(part, 4)],
    ];
    /** `level` says which version of each piece goes in. */
    const make = (level: (p: Piece) => number): BufferGeometry => {
      const lists = list.map((p) => p.lods[level(p)]!);
      const index = new (count > 65535 ? Uint32Array : Uint16Array)(lists.reduce((n, l) => n + l[1], 0));
      let k = 0;
      lists.forEach(([at, n], i) => {
        for (let j = 0; j < n; j++) index[k++] = base[i]! + view.getUint16(at + j * 2, true);
      });
      const g = new BufferGeometry();
      for (const [n, a] of shared) g.setAttribute(n, a);
      g.setIndex(new BufferAttribute(index, 1));
      // Arms reach out and people sit: the resting body is not all there is.
      g.boundingSphere = new Sphere(new Vector3(0, 0.95, 0), 1.35);
      return g;
    };
    return {
      lods: [0, 1, 2, 3].map((k) => make(() => k)),
      casters: [make((p) => (p.kind === 3 ? 2 : 1)), make(() => 3)],
    };
  }

  dispose(): void {
    for (const t of [this.colors, this.reliefs, this.weaves]) t.dispose();
  }
}
