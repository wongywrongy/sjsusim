/**
 * The files tools/assets/gpu-models.mjs makes from the modelers' GLBs: the same model with pictures that stay compressed
 * on the graphics card. A model that was rebuilt since then is loaded from its own file, right but four times heavier.
 */
import type { Assets } from '../app/assets';

export const CONVERTED_INDEX = 'models/gpu/index.json';

interface Line {
  /** Size of the file it was made from. Another size now means another model. */
  source: number;
  /** Bytes on the graphics card. */
  textures: number;
  geometry: number;
}

export class Converted {
  private readonly files: Readonly<Record<string, Line>>;
  private readonly assets: Pick<Assets, 'has' | 'size'>;

  constructor(index: unknown, assets: Pick<Assets, 'has' | 'size'>) {
    const files = index && typeof index === 'object' ? (index as { files?: unknown }).files : null;
    this.files = files && typeof files === 'object' ? (files as Record<string, Line>) : {};
    this.assets = assets;
  }

  private line(path: string): Line | null {
    const l = Object.hasOwn(this.files, path) ? this.files[path]! : null;
    return l && l.source === this.assets.size(path) && this.assets.has(this.name(path)) ? l : null;
  }

  private name(path: string): string {
    return path.replace(/^models\//, 'models/gpu/');
  }

  /** The file to load for this model. */
  pick(path: string): string {
    return this.line(path) ? this.name(path) : path;
  }

  /** Bytes on the graphics card. A guess if the file has not been converted: WebP pictures and packed geometry grow about 25 times. */
  gpuBytes(path: string): number {
    const l = this.line(path);
    return l ? l.textures + l.geometry : this.assets.size(path) * 25;
  }
}
