/**
 * CROSSFADES. For a third of a second both levels of detail are drawn, each on its own share of the pixels: a pixel
 * shows the old level until the fade passes that pixel's threshold, then the new one. Every pixel gets exactly one of
 * the two, so nothing turns transparent, nothing needs sorting, and walls that lie in the same plane don't flicker.
 *
 * Only what is fading uses the patched materials, because `discard` costs the GPU its early depth test.
 */
import { MathUtils, type Material } from 'three';

/** 0..1 = how much of the incoming level shows; 1..2 = how much of the outgoing one is gone. */
interface FadeUniform {
  value: number;
}

const PARS = 'uniform float streamFade;\n';
const MAIN = /* glsl */ `void main() {
	{
		float streamNoise = fract( 52.9829189 * fract( dot( gl_FragCoord.xy, vec2( 0.06711056, 0.00583715 ) ) ) );
		if ( streamFade <= 1.0 ? streamNoise >= streamFade : streamNoise < streamFade - 1.0 ) discard;
	}
`;

let nextId = 1_000_000; // far above three's own counter: the renderer tells materials apart by id

/**
 * The same material with the fade added. It inherits from `base` instead of copying it, so whatever the owner changes
 * later (textures, defines, night) holds here too. A `clone()` would copy textures and lose shared uniforms.
 */
function fadeVariant(base: Material, uniform: FadeUniform): Material {
  const m = Object.create(base) as Material;
  Object.defineProperties(m, { id: { value: nextId++ }, uuid: { value: MathUtils.generateUUID() } });
  // Its own event listeners: the renderer hangs its clean-up on them.
  (m as unknown as { _listeners?: unknown })._listeners = undefined;
  m.onBeforeCompile = (shader, renderer) => {
    base.onBeforeCompile(shader, renderer);
    shader.uniforms.streamFade = uniform;
    if (!/void\s+main\s*\(\s*\)\s*\{/.test(shader.fragmentShader)) throw new Error('no main() in the fragment shader');
    shader.fragmentShader = PARS + shader.fragmentShader.replace(/void\s+main\s*\(\s*\)\s*\{/, MAIN);
  };
  m.customProgramCacheKey = () => `${base.customProgramCacheKey()}|stream-fade`;
  return m;
}

export type FadeSide = 'in' | 'out';

export interface Swap {
  /** Called when the fade starts (put the fade materials on) and when it is over (take them off). */
  begin(lane: Lane): void;
  end(): void;
}

/** Fades that started in the same frame share a lane: one progress value, one set of materials. */
export class Lane {
  progress = 1;
  readonly swaps: Swap[] = [];
  readonly in: FadeUniform = { value: 0 };
  readonly out: FadeUniform = { value: 1 };
  private readonly variants = { in: new Map<Material, Material>(), out: new Map<Material, Material>() };

  material(base: Material, side: FadeSide): Material {
    let m = this.variants[side].get(base);
    if (!m) this.variants[side].set(base, (m = fadeVariant(base, this[side])));
    return m;
  }

  /** The owner is about to dispose `base`. */
  forget(base: Material): void {
    for (const map of [this.variants.in, this.variants.out]) {
      map.get(base)?.dispose();
      map.delete(base);
    }
  }

  dispose(): void {
    for (const map of [this.variants.in, this.variants.out]) {
      for (const m of map.values()) m.dispose();
      map.clear();
    }
  }
}

export class Fader {
  readonly lanes: Lane[];
  private readonly seconds: number;

  /** Three lanes: a new group of fades can start every ninth of a second or so. */
  constructor(seconds: number, lanes = 3) {
    this.seconds = Math.max(0.001, seconds);
    this.lanes = Array.from({ length: lanes }, () => new Lane());
  }

  /** False if every lane is in the middle of a fade: ask again next frame. */
  start(swap: Swap): boolean {
    const lane = this.lanes.find((l) => l.swaps.length > 0 && l.progress === 0) ?? this.lanes.find((l) => l.swaps.length === 0);
    if (!lane) return false;
    lane.progress = 0;
    lane.in.value = 0;
    lane.out.value = 1;
    lane.swaps.push(swap);
    swap.begin(lane);
    return true;
  }

  /** Once per frame, before new fades start. */
  update(dt: number): void {
    for (const lane of this.lanes) {
      if (lane.swaps.length === 0) continue;
      lane.progress = Math.min(1, lane.progress + Math.max(dt, 0.001) / this.seconds);
      lane.in.value = lane.progress;
      lane.out.value = 1 + lane.progress;
      if (lane.progress >= 1) for (const s of lane.swaps.splice(0)) s.end();
    }
  }

  get active(): number {
    return this.lanes.reduce((n, l) => n + l.swaps.length, 0);
  }

  forget(base: Material): void {
    for (const l of this.lanes) l.forget(base);
  }

  dispose(): void {
    for (const l of this.lanes) {
      l.swaps.length = 0;
      l.dispose();
    }
  }
}
