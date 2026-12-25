/**
 * The campus-wide light maps, made on the GPU from the height map.
 *
 *   sky volume    once at start    how high the skyline stands in four directions, at every place and 10 to 12 heights
 *   far map       when the sun moves   for every place, the height below which the sun is blocked, and by how far away
 *   ground light  when the sun moves   light leaving lawns, pavements and roofs, blurred by mip level for walls above
 *
 * Buildings that load later do not change these maps: they come from the manifest, the lidar trees and the map data.
 */
import {
  ClampToEdgeWrapping, type Data3DTexture, DataTexture, DataUtils, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, NoColorSpace, RGBAFormat, RGFormat, type Texture,
  UnsignedByteType, Vector2, Vector3, WebGL3DRenderTarget, WebGLRenderTarget, type WebGLRenderer,
} from 'three';
import type { RGB } from './atmosphere';
import { GRID_BEARING } from './daylight';
import type { GridSpec, HeightMap } from './heightmap';
import { Pass } from './pass';
import { SHARED_GLSL, sharedUniforms } from './chunks';
import { U, lcU, samplers, setU, shared } from './uniforms';

export interface MapOptions {
  /** Meters per texel of the sky volume. */
  volumeCell: number;
  layers: number;
  /** Directions per sector when measuring the skyline. */
  rays: number;
}

/** Height of the volume's top layer above the ground, m. Heights go with the square of the layer number. */
const TOP = 48;

const HEADER = /* glsl */ `
precision highp sampler3D;
varying vec2 vUv;
uniform sampler2D heights; // solid top, crown height, ground, crown cover
uniform vec2 size;         // meters
`;

const VOLUME = /* glsl */ `${HEADER}
uniform float above;
uniform float cell;
/**
 * Where to stand for this texel, in meters from its middle: always clear of the walls by the same distance. Otherwise a
 * wall that runs askew to the grid reads texels at every distance from itself, some of them inside the building, and
 * gets stripes. What is closer to the wall than this is up to the corner shade.
 */
vec2 stand( float y ) {
	const float CLEAR = 1.7;
	bool solid = textureLod( heights, vUv, 0.0 ).r > y + 0.4;
	float best = 100.0;
	vec2 way = vec2( 0.0 );
	for ( int a = 0; a < 24; a ++ ) {
		vec2 dir = vec2( cos( float( a ) * 0.26179939 ), sin( float( a ) * 0.26179939 ) );
		for ( int j = 1; j <= 12; j ++ ) {
			float r = float( j ) * 0.45;
			if ( r >= best || ( ! solid && r > CLEAR ) ) break;
			if ( ( textureLod( heights, vUv + dir * r / size, 0.0 ).r > y + 0.4 ) != solid ) {
				best = r;
				way = dir;
			}
		}
	}
	if ( best > 99.0 ) return vec2( 0.0 );
	return solid ? way * ( best + CLEAR ) : - way * ( CLEAR - best );
}
void main() {
	vec4 here = textureLod( heights, vUv, 0.0 );
	float y = here.b + above + 0.15;
	vec2 from = vUv + stand( y ) / size;
	here = textureLod( heights, from, 0.0 );
	vec4 open = vec4( 0.0 );
	for ( int s = 0; s < 4; s ++ ) {
		for ( int a = 0; a < RAYS; a ++ ) {
			float turn = radians( ${GRID_BEARING}.0 + 90.0 * float( s ) - 45.0 + 90.0 * ( float( a ) + 0.5 ) / float( RAYS ) );
			vec2 dir = vec2( sin( turn ), - cos( turn ) );
			// Texels inside a building stand for its walls: step out of the solid first, if the way out is short.
			bool inside = here.r > y + 0.4;
			float steep = 0.0;
			float r = 1.2;
			for ( int j = 0; j < 14; j ++ ) {
				float h = textureLod( heights, from + dir * r / size, max( 0.0, log2( r * 0.2 / cell ) ) ).r;
				if ( inside && h > y + 0.4 && r < 5.0 ) {
					r += 1.1;
					continue;
				}
				inside = false;
				steep = max( steep, ( h - y ) / r );
				r = r * 1.38 + 0.6;
			}
			open[ s ] += 1.0 / ( 1.0 + steep * steep );
		}
	}
	// The skyline that would leave the same share of sky light on level ground.
	gl_FragColor = sqrt( max( vec4( 0.0 ), 1.0 - open / float( RAYS ) ) );
}`;

const FAR_FIRST = /* glsl */ `${HEADER}
uniform vec2 toSun;  // one cell toward the sun, in uv
uniform float drop;  // how much the ray to the sun has risen after one cell
uniform float cell;
void main() {
	vec4 h = textureLod( heights, vUv + toSun, 0.0 );
	gl_FragColor = vec4( max( h.r, h.b + h.g * step( 0.35, h.a ) ) - drop, cell, 0.0, 1.0 );
}`;

// Each step looks twice as far as the one before: after n steps every texel has seen 2^n cells toward the sun.
const FAR_DOUBLE = /* glsl */ `${HEADER}
uniform sampler2D from;
uniform vec2 step2;
uniform float drop;
uniform float far;
void main() {
	vec2 a = textureLod( from, vUv, 0.0 ).rg;
	vec2 b = textureLod( from, vUv + step2, 0.0 ).rg;
	if ( b.r - drop > a.r ) a = vec2( b.r - drop, b.g + far );
	#ifdef LAST
		vec4 h = textureLod( heights, vUv, 0.0 );
		gl_FragColor = vec4( a, h.b, h.g );
	#else
		gl_FragColor = vec4( a, 0.0, 1.0 );
	#endif
}`;

const GROUND = /* glsl */ `${HEADER}
#include <common>
${SHARED_GLSL}
uniform sampler2D lcFar;
uniform sampler3D lcVis;
uniform highp sampler2D lcLamp;
uniform sampler2D paint;
uniform vec3 sunColor;
void main() {
	// Walls read this map a step in front of themselves, askew to its grid. So the outer texels of a building repeat the
	// ground beside it: a sunlit roof would throw stripes on the wall below.
	vec2 from = vUv;
	vec4 h = textureLod( heights, from, 1.0 );
	if ( h.r - h.b > 0.7 ) {
		float best = 100.0;
		for ( int a = 0; a < 16; a ++ ) {
			vec2 dir = vec2( cos( float( a ) * 0.39269908 ), sin( float( a ) * 0.39269908 ) );
			for ( int j = 1; j <= 6; j ++ ) {
				float r = float( j ) * 1.2;
				if ( r >= best ) break;
				vec4 g = textureLod( heights, vUv + dir * r / size, 0.0 );
				if ( g.r - g.b < 0.5 ) {
					best = r;
					from = vUv + dir * ( r + 1.0 ) / size;
				}
			}
		}
		h = textureLod( heights, from, 0.0 );
	}
	float roof = smoothstep( 1.5, 3.0, h.r - h.b );
	float y = mix( h.b, h.r, roof );
	vec4 f = textureLod( lcFar, from, 0.0 );
	float w = 0.6 + 0.5 * lcU[ LC_U_MAP2 ].x * lcU[ LC_U_SUN ].w;
	float sun = smoothstep( - w, w, y + 0.3 + w - f.r );
	float layers = lcU[ LC_U_MAP2 ].y;
	float z = sqrt( clamp( ( y - h.b ) / lcU[ LC_U_MAP2 ].z, 0.0, 1.0 ) );
	vec4 s = textureLod( lcVis, vec3( from, ( z * ( layers - 1.0 ) + 0.5 ) / layers ), 0.0 );
	vec4 see = ( 1.0 - s * s ) * ( 1.0 - 0.6 * h.a * ( 1.0 - roof ) );
	vec3 e = sunColor * max( 0.0, lcU[ LC_U_SUN ].y ) * sun;
	for ( int i = 0; i < 4; i ++ ) e += lcU[ LC_U_UP + i ].rgb * see[ i ] + lcU[ LC_U_BLOCKED + i ].rgb * ( 1.0 - see[ i ] ) * 0.25;
	// Lamps on the pavement below them, so that lamplight bounces too.
	if ( lcU[ LC_U_NIGHT ].y > 0.0 ) {
		vec2 at = from * size + lcU[ LC_U_MAP ].xy;
		ivec2 c = ivec2( floor( ( at - lcU[ LC_U_LAMPS ].xy ) * lcU[ LC_U_LAMPS ].z ) );
		int width = textureSize( lcLamp, 0 ).x;
		if ( c.x >= 0 && c.y >= 0 && c.x < int( lcU[ LC_U_LAMPS ].w ) && c.y < int( lcU[ LC_U_LAMPS2 ].x ) ) {
			for ( int k = 0; k < 4; k ++ ) {
				float id = texelFetch( lcLamp, ivec2( c.x * 2, c.y ), 0 )[ k ];
				if ( id < 0.5 ) break;
				int t = ( int( id ) - 1 ) * 2;
				vec4 a = texelFetch( lcLamp, ivec2( t % width, int( lcU[ LC_U_LAMPS2 ].y ) + t / width ), 0 );
				vec4 b = texelFetch( lcLamp, ivec2( t % width + 1, int( lcU[ LC_U_LAMPS2 ].y ) + t / width ), 0 );
				if ( b.w < 0.0 ) continue; // floodlights point up
				vec3 v = a.xyz - vec3( at.x, y, at.y );
				float d2 = dot( v, v );
				float end = max( 0.0, 1.0 - d2 * d2 / ( b.w * b.w * b.w * b.w ) );
				float up = max( 0.0, v.y ) / sqrt( d2 + 0.01 );
				e += b.rgb * a.w * lcU[ LC_U_NIGHT ].y * end * end * up * ( 0.62 + 0.9 * ( 1.0 - up * up ) ) / ( d2 + 3.5 );
			}
		}
	}
	vec3 albedo = mix( textureLod( paint, from, 0.0 ).rgb, vec3( 0.3, 0.285, 0.26 ), roof );
	// Walls beside a lawn are hardly green in photographs: the eye, like a camera, takes most of a tint in the shade out.
	albedo = mix( vec3( dot( albedo, vec3( 0.2126, 0.7152, 0.0722 ) ) ), albedo, 0.38 );
	gl_FragColor = vec4( e * albedo, h.a * ( 1.0 - roof ) );
}`;

function halfTarget(w: number, h: number, mips = false, two = false): WebGLRenderTarget {
  const t = new WebGLRenderTarget(w, h, {
    type: HalfFloatType, format: two ? RGFormat : RGBAFormat, colorSpace: NoColorSpace, depthBuffer: false, generateMipmaps: mips,
    minFilter: mips ? LinearMipmapLinearFilter : LinearFilter, magFilter: LinearFilter, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping,
  });
  return t;
}

export class LightMaps {
  private readonly heights: DataTexture;
  private readonly paint: DataTexture;
  private readonly volume: WebGL3DRenderTarget;
  private readonly far: [WebGLRenderTarget, WebGLRenderTarget];
  private readonly farResult: WebGLRenderTarget;
  private readonly ground: WebGLRenderTarget;
  private readonly first: Pass;
  private readonly double: Pass;
  private readonly last: Pass;
  private readonly groundPass: Pass;
  /** Passes drawn by the last update, for the cost table. */
  passes = 0;

  /** `paint`: ground reflectance on its own, coarser grid over the same ground. */
  constructor(private readonly map: HeightMap, paint: GridSpec & { rgba: Uint8Array }, private readonly options: MapOptions) {
    const { width, depth, cell } = map;
    const n = width * depth;
    const half = new Uint16Array(n * 4);
    for (let i = 0; i < n; i++) {
      half[i * 4] = DataUtils.toHalfFloat(map.solid[i]!);
      half[i * 4 + 1] = DataUtils.toHalfFloat(map.crown[i]!);
      half[i * 4 + 2] = DataUtils.toHalfFloat(map.ground[i]!);
      half[i * 4 + 3] = DataUtils.toHalfFloat(map.cover[i]!);
    }
    this.heights = new DataTexture(half, width, depth, RGBAFormat, HalfFloatType);
    this.heights.generateMipmaps = true;
    this.heights.minFilter = LinearMipmapLinearFilter;
    this.heights.magFilter = LinearFilter;
    this.heights.needsUpdate = true;
    this.paint = new DataTexture(paint.rgba, paint.width, paint.depth, RGBAFormat, UnsignedByteType);
    this.paint.generateMipmaps = true;
    this.paint.minFilter = LinearMipmapLinearFilter;
    this.paint.magFilter = LinearFilter;
    this.paint.needsUpdate = true;

    const meters = new Vector2(width * cell, depth * cell);
    const vw = Math.round(meters.x / options.volumeCell);
    const vd = Math.round(meters.y / options.volumeCell);
    this.volume = new WebGL3DRenderTarget(vw, vd, options.layers, { type: UnsignedByteType, format: RGBAFormat, colorSpace: NoColorSpace, depthBuffer: false, minFilter: LinearFilter, magFilter: LinearFilter });
    this.volume.texture.name = 'light:sky-volume';
    this.far = [halfTarget(width, depth, false, true), halfTarget(width, depth, false, true)];
    this.farResult = halfTarget(width, depth);
    this.farResult.texture.name = 'light:far-shadow';
    this.ground = halfTarget(paint.width, paint.depth, true);
    this.ground.texture.name = 'light:ground-light';

    const heights = { value: this.heights as Texture };
    const size = { value: meters };
    this.first = new Pass('far shadow, first step', FAR_FIRST, { heights, size, toSun: { value: new Vector2() }, drop: { value: 0 }, cell: { value: cell } });
    const doubling = () => ({ heights, from: { value: null as Texture | null }, step2: { value: new Vector2() }, drop: { value: 0 }, far: { value: 0 } });
    this.double = new Pass('far shadow, doubling', FAR_DOUBLE, doubling());
    this.last = new Pass('far shadow, last step', FAR_DOUBLE, doubling(), { LAST: 1 });
    this.groundPass = new Pass('ground light', GROUND, {
      ...sharedUniforms(), heights, size, lcFar: samplers.lcFar, lcVis: samplers.lcVis, lcLamp: samplers.lcLamp, paint: { value: this.paint as Texture }, sunColor: { value: new Vector3() },
    });
  }

  /** GPU memory of the maps that stay, in bytes. */
  get bytes(): number {
    const n = this.map.width * this.map.depth;
    const v = this.volume;
    const g = this.ground;
    // Heights with mips, two scratch maps, the far map, the volume, ground light with mips, ground paint with mips.
    return n * (8 * 1.33 + 2 * 4 + 8) + v.width * v.height * v.depth * 4 + g.width * g.height * (8 + 4) * 1.33;
  }

  /** Hand the maps to the materials. Has to happen before the first material is built. */
  share(): void {
    samplers.lcVis.value = shared(this.volume.texture as unknown as Data3DTexture) as unknown as Texture;
    samplers.lcFar.value = shared(this.farResult.texture);
    samplers.lcGround.value = shared(this.ground.texture);
    samplers.lcHigh.value = shared(this.heights);
    const { minX, minZ, width, depth, cell } = this.map;
    setU(U.MAP, minX, minZ, 1 / (width * cell), 1 / (depth * cell));
    setU(U.MAP2, cell, this.options.layers, TOP, 1);
  }

  /** Measure the skyline everywhere. Once; a quarter to a full second of GPU time on a laptop, so it runs while loading. */
  buildVolume(renderer: WebGLRenderer): void {
    const { width, depth, cell } = this.map;
    const pass = new Pass('sky volume', VOLUME, {
      heights: { value: this.heights as Texture }, size: { value: new Vector2(width * cell, depth * cell) }, above: { value: 0 }, cell: { value: cell },
    }, { RAYS: this.options.rays });
    for (let k = 0; k < this.options.layers; k++) {
      pass.uniforms.above!.value = TOP * (k / (this.options.layers - 1)) ** 2;
      pass.render(renderer, this.volume, k);
      renderer.getContext().flush(); // let other work in between the layers
    }
    pass.dispose();
  }

  /** New sun (or moon) position: redo the far shadows. `dir` points to it. */
  updateFar(renderer: WebGLRenderer, dir: { x: number; y: number; z: number }): void {
    const { width, depth, cell } = this.map;
    const flat = Math.hypot(dir.x, dir.z);
    const steep = flat > 1e-4 ? Math.max(0.02, dir.y) / flat : 1000;
    const ux = flat > 1e-4 ? dir.x / flat : 0;
    const uz = flat > 1e-4 ? dir.z / flat : 0;
    const uv = (m: number) => [(ux * m) / (width * cell), (uz * m) / (depth * cell)] as const;
    // How far the longest shadow can reach: 90 m towers, but never beyond the map.
    const reach = Math.min(90 / steep, 0.8 * Math.max(width, depth) * cell);
    const steps = Math.max(1, Math.ceil(Math.log2(Math.max(2, reach / cell))));
    this.first.uniforms.toSun!.value.set(...uv(cell));
    this.first.uniforms.drop!.value = steep * cell;
    let from = 0;
    this.first.render(renderer, this.far[0]);
    for (let k = 0; k < steps; k++) {
      const m = cell * 2 ** k;
      const last = k === steps - 1;
      const pass = last ? this.last : this.double;
      pass.uniforms.from!.value = this.far[from]!.texture;
      pass.uniforms.step2!.value.set(...uv(m));
      pass.uniforms.drop!.value = steep * m;
      pass.uniforms.far!.value = m;
      pass.render(renderer, last ? this.farResult : this.far[1 - from]!);
      from = 1 - from;
    }
    this.passes = steps + 1;
  }

  updateGround(renderer: WebGLRenderer, sun: RGB): void {
    this.groundPass.uniforms.sunColor!.value.set(...sun);
    this.groundPass.render(renderer, this.ground);
    this.passes++;
  }

  dispose(): void {
    lcU[U.MAP2 * 4 + 3] = 0;
    for (const t of [this.volume, ...this.far, this.farResult, this.ground]) t.dispose();
    for (const t of [this.heights, this.paint]) t.dispose();
    for (const p of [this.first, this.double, this.last, this.groundPass]) p.dispose();
  }
}
