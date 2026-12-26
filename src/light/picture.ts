/**
 * The picture chain. Low quality needs none of this: every material applies haze and film curve itself and draws straight
 * to the canvas. At medium the scene goes into a target of its own, finished picture and all, so that its depth can be
 * read: that gives shade in corners and where things touch (passes: scene, occlusion, blur, copy). At high the target has
 * a high dynamic range, which buys two more things: a small lens glow around lamps and sun glints, and edges that are
 * averaged before the film curve is undone, so thin bright window frames do not crawl.
 *
 *   const picture = new Picture(renderer, scene, { samples: 4, corners: 6, glow: 0.035, hdr: true });
 *   picture.install();          // from now on renderer.render(scene, camera) to the canvas goes through the chain
 *   picture.dispose();          // back to normal
 *
 * createLight() does this when the quality level asks for it. Passes at high: scene, occlusion, blur, glow (down and up), film.
 */
import {
  type Camera, ClampToEdgeWrapping, DepthTexture, HalfFloatType, LinearFilter, Matrix4, NearestFilter, NoColorSpace, SRGBColorSpace, UnsignedByteType, type Object3D, type PerspectiveCamera, RGBAFormat, RGFormat, type Texture,
  UnsignedIntType, Vector2, Vector4, WebGLRenderTarget, type WebGLRenderer,
} from 'three';
import { Pass } from './pass';
import { U, lcU, samplers, setU, shared } from './uniforms';

export interface PictureOptions {
  /** Samples per pixel for edges. */
  samples: number;
  /** Screen-space occlusion in corners and where things touch: directions per pixel, 0 = off. */
  corners: number;
  /** Share of the light that the lens spreads around. 0 = off. */
  glow: number;
  /** Light with its full range in the target, film at the end. Without: the finished 8-bit picture. */
  hdr: boolean;
}

const OCCLUSION = /* glsl */ `
varying vec2 vUv;
uniform highp sampler2D depth;
uniform vec4 lens;   // tan of half the view angles, near, far
uniform vec2 pixel;  // of the full picture
uniform vec2 area;   // pixels of it that are drawn
/**
 * The point behind one pixel of the full picture. By whole pixels, not by \`vUv\`: the middle of a half-size pixel lies
 * exactly between four full-size ones, and a lookup there takes now one, now the other, which drew bands on flat ground.
 */
vec3 at( ivec2 t ) {
	t = clamp( t, ivec2( 0 ), ivec2( area ) - 1 );
	float d = texelFetch( depth, t, 0 ).r;
	float z = lens.z * lens.w / ( lens.w - d * ( lens.w - lens.z ) );
	return vec3( ( ( vec2( t ) + 0.5 ) * pixel * 2.0 - 1.0 ) * lens.xy * z, - z );
}
void main() {
	ivec2 here = ivec2( gl_FragCoord.xy ) * 2;
	vec3 p = at( here );
	float z = - p.z;
	if ( z > 220.0 ) {
		gl_FragColor = vec4( 1.0, z, 0.0, 1.0 );
		return;
	}
	// The surface's direction from its neighbours, on the side without an edge.
	vec3 r = at( here + ivec2( 1, 0 ) ) - p, l = p - at( here - ivec2( 1, 0 ) );
	vec3 t = at( here + ivec2( 0, 1 ) ) - p, b = p - at( here - ivec2( 0, 1 ) );
	vec3 n = normalize( cross( abs( r.z ) < abs( l.z ) ? r : l, abs( t.z ) < abs( b.z ) ? t : b ) );
	// Reach: a good meter near the player, growing with distance so that eaves and doorways still show 60 m away.
	float reach = 1.15 + 0.022 * z;
	vec2 span = min( reach / z / lens.xy * 0.5, vec2( 0.11, 0.11 * lens.x / lens.y ) ) / pixel;
	// Sixteen different patterns in every 4 x 4 pixels: the blur averages exactly that many, so no weave is left.
	ivec2 tile = ivec2( gl_FragCoord.xy ) & 3;
	float noise = ( float( ( ( tile.x ^ tile.y ) & 1 ) * 8 + ( tile.y & 1 ) * 4 + ( ( tile.x ^ tile.y ) >> 1 ) * 2 + ( tile.y >> 1 ) ) + 0.5 ) / 16.0;
	float turn = noise * TURN;
	float start = ( float( ( tile.x + 2 * tile.y ) & 3 ) + 0.5 ) * 0.25;
	float sum = 0.0;
	for ( int i = 0; i < DIRECTIONS; i ++ ) {
		float a = turn + float( i ) * TURN;
		vec2 dir = vec2( cos( a ), sin( a ) ) * span;
		float top = 0.0;
		for ( int k = 0; k < STEPS; k ++ ) {
			float s = ( float( k ) + start + 0.15 ) / float( STEPS );
			vec3 v = at( here + ivec2( floor( dir * s * s + 0.5 ) ) ) - p;
			float d2 = dot( v, v );
			float rise = dot( v, n ) / sqrt( d2 + 1e-6 );
			top = max( top, ( rise - 0.09 ) * clamp( 1.0 - d2 / ( reach * reach ), 0.0, 1.0 ) );
		}
		sum += top;
	}
	gl_FragColor = vec4( 1.0 - clamp( sum / float( DIRECTIONS ) * 1.5, 0.0, 0.85 ), z, 0.0, 1.0 );
}
`;

/** The picture may fill only a part of its target, from the corner. `part`: that share, and the last pixel's middle. */
const PART = /* glsl */ `
uniform vec4 part;
vec2 inPart( vec2 uv ) {
	return min( uv * part.xy, part.zw );
}
`;

const BLUR = /* glsl */ `
varying vec2 vUv;
uniform sampler2D source;
uniform vec2 pixel;
${PART}
void main() {
	vec2 c = textureLod( source, inPart( vUv ), 0.0 ).rg;
	vec2 sum = vec2( c.r, 1.0 ) * 0.5;
	for ( int y = 0; y < 4; y ++ ) for ( int x = 0; x < 4; x ++ ) {
		vec2 s = textureLod( source, inPart( vUv + ( vec2( x, y ) - 1.5 ) * pixel ), 0.0 ).rg;
		float w = smoothstep( 0.035, 0.008, abs( s.g / c.g - 1.0 ) );
		sum += vec2( s.r, 1.0 ) * w;
	}
	gl_FragColor = vec4( sum.x / sum.y, c.g, 0.0, 1.0 );
}
`;

const UNPACK = /* glsl */ `
vec3 unpack( vec3 c ) {
	return c / max( 1.0 - max( max( c.r, c.g ), c.b ), 0.012 );
}
`;

const DOWN = /* glsl */ `
varying vec2 vUv;
uniform sampler2D source;
uniform vec2 pixel;
uniform float first;
${UNPACK}
${PART}
vec3 get( vec2 o ) {
	vec3 c = textureLod( source, first > 0.5 ? min( vUv * part.xy + o * pixel, part.zw ) : vUv + o * pixel, 0.0 ).rgb;
	return first > 0.5 ? unpack( c ) : c;
}
void main() {
	vec3 a = get( vec2( - 1.0, - 1.0 ) ), b = get( vec2( 1.0, - 1.0 ) ), c = get( vec2( - 1.0, 1.0 ) ), d = get( vec2( 1.0, 1.0 ) );
	// First step: very bright single pixels count less, or they would flicker as big blobs.
	vec4 w = first > 0.5 ? 1.0 / ( 1.0 + vec4( dot( a, vec3( 0.33 ) ), dot( b, vec3( 0.33 ) ), dot( c, vec3( 0.33 ) ), dot( d, vec3( 0.33 ) ) ) ) : vec4( 1.0 );
	gl_FragColor = vec4( ( a * w.x + b * w.y + c * w.z + d * w.w ) / dot( w, vec4( 1.0 ) ), 1.0 );
}
`;

const UP = /* glsl */ `
varying vec2 vUv;
uniform sampler2D source;  // the smaller picture
uniform sampler2D same;    // the picture of this size
uniform vec2 pixel;
uniform float spread;
vec3 get( float x, float y ) {
	return textureLod( source, vUv + vec2( x, y ) * pixel, 0.0 ).rgb;
}
void main() {
	vec3 c = get( 0.0, 0.0 ) * 4.0 + ( get( 1.0, 0.0 ) + get( - 1.0, 0.0 ) + get( 0.0, 1.0 ) + get( 0.0, - 1.0 ) ) * 2.0
		+ get( 1.0, 1.0 ) + get( - 1.0, 1.0 ) + get( 1.0, - 1.0 ) + get( - 1.0, - 1.0 );
	gl_FragColor = vec4( mix( textureLod( same, vUv, 0.0 ).rgb, c / 16.0, spread ), 1.0 );
}
`;

const FILM = /* glsl */ `
#include <common>
varying vec2 vUv;
uniform sampler2D source;
uniform sampler2D halo;
uniform float glow;
uniform float exposure;
${UNPACK}
${PART}
void main() {
	vec3 c = unpack( textureLod( source, inPart( vUv ), 0.0 ).rgb );
	if ( glow > 0.0 ) c = mix( c, textureLod( halo, vUv, 0.0 ).rgb, glow );
	gl_FragColor = vec4( c / exposure, 1.0 );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}
`;

/** The finished picture, as it is. */
const COPY = /* glsl */ `
varying vec2 vUv;
uniform sampler2D source;
${PART}
void main() {
	gl_FragColor = vec4( textureLod( source, inPart( vUv ), 0.0 ).rgb, 1.0 );
}
`;

const plain = (w: number, h: number, format: typeof RGBAFormat | typeof RGFormat = RGBAFormat) =>
  new WebGLRenderTarget(w, h, {
    type: HalfFloatType, format, colorSpace: NoColorSpace, depthBuffer: false, generateMipmaps: false, minFilter: LinearFilter, magFilter: LinearFilter, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping,
  });
const uniform = <T>(value: T) => ({ value });

export class Picture {
  private readonly target: WebGLRenderTarget;
  private readonly rough = plain(1, 1, RGFormat);
  private readonly smooth = plain(1, 1, RGFormat);
  private readonly down: WebGLRenderTarget[] = [];
  private readonly up: WebGLRenderTarget[] = [];
  private readonly lens = uniform([1, 1, 0.1, 1000]);
  private readonly pixel = uniform(new Vector2());
  private readonly area = uniform(new Vector2());
  /** Drawn share of the target and of the half-size occlusion maps. */
  private readonly part = uniform(new Vector4(1, 1, 1, 1));
  private readonly half = uniform(new Vector4(1, 1, 1, 1));
  private readonly occlusion: Pass;
  private readonly blur: Pass;
  private readonly shrink: Pass;
  private readonly grow: Pass;
  private readonly film: Pass;
  private readonly copy: Pass;
  private readonly size = new Vector2();
  private readonly last = new Matrix4();
  private original: WebGLRenderer['render'] | null = null;
  private busy = false;
  private wanted = 1;
  private applied = 0;
  /** Frames since the occlusion map was last unusable (start, new size, cut). */
  private fresh = 0;

  constructor(private readonly renderer: WebGLRenderer, private readonly scene: Object3D, private readonly options: PictureOptions) {
    const depth = new DepthTexture(1, 1, UnsignedIntType);
    depth.minFilter = depth.magFilter = NearestFilter;
    this.target = new WebGLRenderTarget(1, 1, {
      type: options.hdr ? HalfFloatType : UnsignedByteType, format: RGBAFormat, colorSpace: options.hdr ? NoColorSpace : SRGBColorSpace, samples: options.samples, generateMipmaps: false,
      minFilter: LinearFilter, magFilter: LinearFilter, depthTexture: depth, storeMultisampledDepthBuffer: options.corners > 0, resolveDepthBuffer: options.corners > 0,
    });
    if (!options.hdr) {
      // Materials are to write the same finished pixels as to the canvas. three does that for the targets of a headset;
      // stored as they come, without a second conversion.
      (this.target as unknown as { isXRRenderTarget: boolean }).isXRRenderTarget = true;
      this.target.texture.internalFormat = 'RGBA8';
    }
    this.target.texture.name = 'light:picture';
    const tex = () => uniform<Texture | null>(null);
    this.occlusion = new Pass('occlusion', OCCLUSION, { depth: uniform(depth as Texture), lens: this.lens, pixel: this.pixel, area: this.area }, { DIRECTIONS: Math.max(1, options.corners), STEPS: options.corners > 4 ? 4 : 3, TURN: ((2 * Math.PI) / Math.max(1, options.corners)).toFixed(8) });
    this.blur = new Pass('occlusion blur', BLUR, { source: uniform(this.rough.texture as Texture), pixel: uniform(new Vector2()), part: this.half });
    this.shrink = new Pass('glow down', DOWN, { source: tex(), pixel: uniform(new Vector2()), first: uniform(0), part: this.part });
    this.grow = new Pass('glow up', UP, { source: tex(), same: tex(), pixel: uniform(new Vector2()), spread: uniform(0.6) });
    this.copy = new Pass('copy', COPY, { source: uniform(this.target.texture as Texture), part: this.part });
    this.film = new Pass('film', FILM, { source: uniform(this.target.texture as Texture), halo: tex(), glow: uniform(options.glow), exposure: uniform(1), part: this.part }, {}, true);
  }

  /** Point the materials at the occlusion map. Before the first material is built. */
  share(): void {
    if (this.options.corners > 0) samplers.lcAO.value = shared(this.smooth.texture);
  }

  /** Megabytes of screen buffers at the current size. */
  get megabytes(): number {
    const p = this.size.x * this.size.y;
    return ((p * (this.options.hdr ? 12 : 8) * (Math.max(1, this.options.samples) + 1) + (p / 4) * 4 * 2 + (this.options.glow > 0 ? (p / 4) * 8 * 1.33 * 2 : 0)) / 1e6);
  }

  /** Take over `renderer.render` for this scene. Every other call (other scenes, render targets) stays as it is. */
  install(): void {
    if (this.original) return;
    const { renderer } = this;
    const original = renderer.render;
    this.original = original;
    renderer.render = (s: Object3D, c: Camera) => {
      if (this.busy || s !== this.scene || renderer.getRenderTarget() !== null || !(c as PerspectiveCamera).isPerspectiveCamera) original.call(renderer, s, c);
      else this.render(c as PerspectiveCamera);
    };
  }

  /** The view jumped: last frame's occlusion is of no use. */
  cut(): void {
    this.fresh = 0;
  }

  /**
   * Draw this share of the width and height and enlarge it at the end. The targets keep their size and only a part of
   * them is used, so a change costs nothing and the occlusion map stays good across it.
   */
  set scale(v: number) {
    this.wanted = v;
  }

  /** Pixels that the scene is drawn with, as gl_FragCoord sees them. Right before and after the first frame. */
  drawnSize(out: Vector2): Vector2 {
    this.renderer.getDrawingBufferSize(out);
    return this.wanted >= 1 ? out : out.set(Math.max(2, 2 * Math.round((out.x * this.wanted) / 2)), Math.max(2, 2 * Math.round((out.y * this.wanted) / 2)));
  }

  private usePart(): void {
    this.applied = this.wanted;
    const { width: W, height: H } = this.target;
    const { x: w, y: h } = this.drawnSize(this.area.value);
    this.target.viewport.set(0, 0, w, h);
    this.pixel.value.set(1 / w, 1 / h);
    this.part.value.set(w / W, h / H, (w - 0.5) / W, (h - 0.5) / H);
    const [hw, hh] = [Math.max(1, w >> 1), Math.max(1, h >> 1)];
    const { width: HW, height: HH } = this.rough;
    for (const t of [this.rough, this.smooth]) t.viewport.set(0, 0, hw, hh);
    (this.blur.uniforms.pixel!.value as Vector2).set(1 / hw, 1 / hh);
    this.half.value.set(hw / HW, hh / HH, (hw - 0.5) / HW, (hh - 0.5) / HH);
  }

  private resize(): void {
    this.renderer.getDrawingBufferSize(this.size);
    const { x: w, y: h } = this.size;
    if (this.target.width === w && this.target.height === h) {
      if (this.applied !== this.wanted) this.usePart();
      return;
    }
    this.fresh = 0;
    this.target.setSize(w, h);
    const hw = Math.max(1, w >> 1);
    const hh = Math.max(1, h >> 1);
    this.rough.setSize(hw, hh);
    this.smooth.setSize(hw, hh);
    this.usePart();
    for (const t of [...this.down, ...this.up]) t.dispose();
    this.down.length = this.up.length = 0;
    if (this.options.glow > 0) {
      for (let i = 1; i <= 6; i++) {
        const a = Math.max(2, w >> i);
        const b = Math.max(2, h >> i);
        this.down.push(plain(a, b));
        if (i < 6) this.up.push(plain(a, b));
      }
    }
  }

  /** Draw the scene through the chain, to the canvas. */
  render(camera: PerspectiveCamera): void {
    const { renderer } = this;
    this.busy = true;
    this.resize();
    const exposure = renderer.toneMappingExposure;
    const night = U.NIGHT * 4 + 3;
    const strength = U.BAKED * 4 + 3;
    if (this.options.hdr) lcU[night] = exposure;
    lcU[strength] = this.options.corners > 0 && this.fresh > 0 ? 1 : 0;
    try {
      renderer.setRenderTarget(this.target);
      this.original ? this.original.call(renderer, this.scene, camera) : renderer.render(this.scene, camera);
      lcU[night] = 0;
      if (this.options.corners > 0) this.occlude(camera);
      if (this.options.glow > 0) this.spread();
      renderer.setRenderTarget(null);
      if (this.options.hdr) {
        this.film.uniforms.exposure!.value = exposure;
        this.film.render(renderer, null);
      } else this.copy.render(renderer, null);
    } finally {
      lcU[night] = 0;
      renderer.setRenderTarget(null);
      this.busy = false;
    }
    this.fresh++;
  }

  private occlude(camera: PerspectiveCamera): void {
    const e = camera.projectionMatrix.elements;
    this.lens.value = [1 / e[0]!, 1 / e[5]!, camera.near, camera.far];
    this.occlusion.render(this.renderer, this.rough);
    this.blur.render(this.renderer, this.smooth);
    // The next frame finds its points in this picture through this matrix.
    const m = this.last.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).elements;
    setU(U.PREV, m[0]!, m[4]!, m[8]!, m[12]!);
    setU(U.PREV + 1, m[1]!, m[5]!, m[9]!, m[13]!);
    setU(U.PREV + 2, m[3]!, m[7]!, m[11]!, m[15]!);
    const p = this.half.value;
    setU(U.PREV + 3, p.x, p.y, p.z, p.w);
  }

  private spread(): void {
    const { shrink, grow } = this;
    let from: WebGLRenderTarget = this.target;
    this.down.forEach((t, i) => {
      shrink.uniforms.source!.value = from.texture;
      (shrink.uniforms.pixel!.value as Vector2).set(1 / from.width, 1 / from.height);
      shrink.uniforms.first!.value = i === 0 ? 1 : 0;
      shrink.render(this.renderer, t);
      from = t;
    });
    for (let i = this.up.length - 1; i >= 0; i--) {
      grow.uniforms.source!.value = from.texture;
      grow.uniforms.same!.value = this.down[i]!.texture;
      (grow.uniforms.pixel!.value as Vector2).set(1 / from.width, 1 / from.height);
      grow.render(this.renderer, this.up[i]!);
      from = this.up[i]!;
    }
    this.film.uniforms.halo!.value = from.texture;
  }

  dispose(): void {
    if (this.original) this.renderer.render = this.original;
    this.original = null;
    lcU[U.BAKED * 4 + 3] = 0;
    for (const t of [this.target, this.rough, this.smooth, ...this.down, ...this.up]) t.dispose();
    this.target.depthTexture?.dispose();
    for (const p of [this.occlusion, this.blur, this.shrink, this.grow, this.film, this.copy]) p.dispose();
  }
}
