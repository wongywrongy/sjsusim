/**
 * The visible sky, and the panorama of it that haze and reflections are taken from.
 *
 * The air is computed (atmosphere.ts, GLSL twin) into a small panorama, redrawn only when the sun has moved. The dome
 * is one triangle behind everything: the panorama, then what is too fine for it: the sun's and the moon's disc, thin
 * high clouds, and a plain city floor below the horizon so that the world does not end at the edge of the data.
 */
import {
  AdditiveBlending, BufferAttribute, BufferGeometry, ClampToEdgeWrapping, DataTexture, DataUtils, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, Mesh, NoBlending, NoColorSpace,
  Points, RGBAFormat, RepeatWrapping, ShaderMaterial, type Texture, UnsignedByteType, Vector3, WebGLRenderTarget, type WebGLRenderer,
} from 'three';
import { M_H, M_W, SKY_GLSL, T_H, T_W, airTables } from './atmosphere';
import { SHARED_GLSL, sharedUniforms } from './chunks';
import type { Daylight } from './daylight';
import { Pass, fullScreenTriangle } from './pass';
import { SITE } from './solar';
import { samplers, shared } from './uniforms';

// ---------- cloud noise ----------

/** Tileable noise, 256 x 256: R broad patches, G finer, B finest. Made here so that nothing has to be downloaded. */
function cloudNoise(): DataTexture {
  const n = 256;
  const out = new Uint8Array(n * n * 4);
  const lattice = (period: number, seed: number) => {
    const v = new Float32Array(period * period);
    let s = seed;
    for (let i = 0; i < v.length; i++) {
      s = (s + 0x6d2b79f5) | 0;
      let t = Math.imul(s ^ (s >>> 15), s | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      v[i] = ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }
    return v;
  };
  for (let ch = 0; ch < 3; ch++) {
    const octaves = 5;
    const base = [4, 7, 13][ch]!;
    const grids = Array.from({ length: octaves }, (_, o) => ({ p: base << o, v: lattice(base << o, 101 + ch * 31 + o * 7) }));
    let min = Infinity;
    let max = -Infinity;
    const f = new Float32Array(n * n);
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        let sum = 0;
        let amp = 1;
        for (const { p, v } of grids) {
          const fx = (x / n) * p;
          const fy = (y / n) * p;
          const ix = Math.floor(fx);
          const iy = Math.floor(fy);
          const tx = fx - ix;
          const ty = fy - iy;
          const ux = tx * tx * tx * (tx * (tx * 6 - 15) + 10);
          const uy = ty * ty * ty * (ty * (ty * 6 - 15) + 10);
          const x1 = (ix + 1) % p;
          const y1 = (iy + 1) % p;
          const a = v[iy * p + ix]!;
          const b = v[iy * p + x1]!;
          const c = v[y1 * p + ix]!;
          const d = v[y1 * p + x1]!;
          sum += amp * (a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy);
          amp *= 0.52;
        }
        f[y * n + x] = sum;
        if (sum < min) min = sum;
        if (sum > max) max = sum;
      }
    }
    for (let i = 0; i < n * n; i++) out[i * 4 + ch] = Math.round((255 * (f[i]! - min)) / (max - min));
  }
  for (let i = 0; i < n * n; i++) out[i * 4 + 3] = 255;
  const t = new DataTexture(out, n, n, RGBAFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.generateMipmaps = true;
  t.minFilter = LinearMipmapLinearFilter;
  t.magFilter = LinearFilter;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}

function table(data: Float32Array, w: number, h: number): DataTexture {
  const half = new Uint16Array(data.length);
  for (let i = 0; i < data.length; i++) half[i] = DataUtils.toHalfFloat(data[i]!);
  const t = new DataTexture(half, w, h, RGBAFormat, HalfFloatType);
  t.minFilter = t.magFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

/**
 * Cirrus: ice streaks at 9 km, combed by the wind. Returns light added (rgb) and light let through (a). `sharp` picks
 * between the visible sky (texture filtering by screen footprint) and the panorama.
 */
const CLOUDS = /* glsl */ `
uniform sampler2D noise;
uniform vec3 cloudSun;   // sunlight up there
uniform vec3 cloudSky;   // sky light up there
uniform vec4 cloud;      // amount 0..1, drift east and south in km, unused
vec4 lcClouds( vec3 dir, vec3 sun, vec3 behind ) {
	if ( dir.y < 0.02 || cloud.x <= 0.0 ) return vec4( 0.0, 0.0, 0.0, 1.0 );
	const float R = 6360.0;
	const float H = 9.0;
	float t = - R * dir.y + sqrt( R * R * dir.y * dir.y + 2.0 * R * H + H * H );
	vec2 p = dir.xz * t + cloud.yz;
	// Along and across the wind (from the west-northwest at that height).
	vec2 q = vec2( dot( p, vec2( 0.94, 0.34 ) ), dot( p, vec2( - 0.34, 0.94 ) ) );
	// The wind turns slowly from place to place: only the blurred noise bends the streaks, or they would curl like smoke.
	vec2 bend = textureLod( noise, q * vec2( 0.0045, 0.0065 ), 4.6 ).rg - 0.5;
	q.y += bend.x * 26.0;
	q.x += bend.y * 18.0;
	float patches = texture2D( noise, q * vec2( 0.0061, 0.0098 ) ).r;
	// Falling ice drifts out of the wind's line, a little differently in every patch.
	vec2 hook = textureLod( noise, q * vec2( 0.017, 0.023 ) + 0.41, 3.2 ).gb - 0.5;
	q += hook * vec2( 2.2, 2.4 );
	float streaks = texture2D( noise, q * vec2( 0.011, 0.055 ) ).g;
	float fibers = texture2D( noise, q * vec2( 0.034, 0.19 ) + vec2( 0.0, 0.03 * patches ) ).b;
	float threads = texture2D( noise, q.yx * vec2( 0.62, 0.085 ) ).g;
	float tufts = texture2D( noise, q * vec2( 0.13, 0.21 ) ).r;
	float veil = smoothstep( 0.57, 0.99, patches + 0.26 * ( streaks - 0.5 ) + 0.1 * ( tufts - 0.5 ) );
	float comb = 0.4 * streaks + 0.27 * fibers + 0.15 * threads + 0.18 * tufts;
	float body = veil * ( 0.1 + 0.9 * smoothstep( 0.37, 0.7, comb ) );
	float tau = 0.55 * cloud.x * body * smoothstep( 0.02, 0.12, dir.y ) * min( 1.5, 0.45 + 0.5 / max( dir.y, 0.12 ) );
	float thru = exp( - tau );
	// Ice sends most light on forward: bright near the sun, still white away from it.
	float c = dot( dir, sun );
	float g = 0.72;
	float phase = 0.55 * ( 1.0 - g * g ) / pow( 1.0 + g * g - 2.0 * g * c, 1.5 ) + 0.62;
	vec3 lit = cloudSun * phase * 0.0796 * 1.9 + cloudSky * 0.3183 * 0.75;
	return vec4( lit * ( 1.0 - thru ), thru );
}
`;

const NIGHT_SKY = /* glsl */ `
uniform vec3 glow;
/** The city lights the haze: strongest and warmest low down. */
vec3 lcGlow( float y ) {
	float low = exp( - max( y, 0.0 ) * 5.5 );
	return glow * mix( vec3( 0.62, 0.78, 1.2 ), vec3( 2.9, 2.35, 1.85 ), low );
}
`;

const PANORAMA = /* glsl */ `
#include <common>
varying vec2 vUv;
uniform sampler2D airT;
uniform sampler2D airM;
uniform vec3 sunDir;
uniform vec3 moonDir;
uniform vec3 sunSky;
uniform vec3 moonSky;
uniform vec3 groundLight;
uniform vec3 hazeBeta;
${SKY_GLSL}
${NIGHT_SKY}
${CLOUDS}
vec3 sky( vec3 d ) {
	vec3 c = skyRadiance( d, sunDir ) * sunSky + lcGlow( d.y );
	if ( moonSky.g > 0.0 && moonDir.y > - 0.05 ) c += skyRadiance( d, moonDir ) * moonSky;
	return c;
}
void main() {
	float az = vUv.x * PI2;
	float v = vUv.y * 2.0 - 1.0;
	float e = sign( v ) * v * v * PI_HALF;
	vec3 d = vec3( cos( e ) * cos( az ), sin( e ), cos( e ) * sin( az ) );
	vec3 c;
	if ( e >= 0.0 ) {
		c = sky( d );
		vec4 k = lcClouds( d, sunDir.y > - 0.12 ? sunDir : moonDir, c );
		c = c * k.a + k.rgb;
	} else {
		// Below the horizon: average ground, seen through more air the closer to the horizon.
		vec3 h = normalize( vec3( d.x, 0.02, d.z ) );
		vec3 air = exp( - hazeBeta * 12.0 / max( - d.y, 0.002 ) );
		c = mix( sky( h ), groundLight * RECIPROCAL_PI, air );
	}
	gl_FragColor = vec4( c, 1.0 );
}
`;

const DOME = /* glsl */ `
#include <common>
varying vec3 vDir;
uniform vec3 sunDir;
uniform vec3 moonDir;
uniform vec3 sunDisc;
uniform vec3 moonDisc;
uniform vec3 groundLight;
uniform vec3 moonAxis;
${SHARED_GLSL}
${CLOUDS}
void main() {
	vec3 d = normalize( vDir );
	vec3 c;
	if ( d.y > - 0.0005 ) {
		c = lcBeyond( d, cameraPosition.y, vec3( 1.0 ) );
		vec3 light = sunDir.y > - 0.12 ? sunDir : moonDir;
		float cs = dot( d, sunDir );
		// Moon: a lit ball, shaded by where the sun is, with darker plains.
		float cm = dot( d, moonDir );
		vec3 disc = vec3( 0.0 );
		if ( cm > 0.9999 && moonDisc.g > 0.0 ) {
			const float R = 0.00475;
			vec3 u = normalize( cross( moonAxis, moonDir ) );
			vec3 w = cross( moonDir, u );
			vec2 q = vec2( dot( d, u ), dot( d, w ) ) / R;
			float r2 = dot( q, q );
			float px = fwidth( sqrt( r2 ) );
			if ( r2 < 1.4 ) {
				vec3 n = u * q.x + w * q.y - moonDir * sqrt( max( 0.0, 1.0 - r2 ) );
				float lit = smoothstep( - 0.02, 0.18, dot( n, sunDir ) );
				float plains = smoothstep( 0.45, 0.62, texture2D( noise, q * 0.16 + 0.37 ).r );
				disc = moonDisc * lit * ( 1.0 - 0.42 * plains ) * ( 1.0 - smoothstep( 1.0 - px, 1.0 + px, sqrt( r2 ) ) );
			}
		}
		vec3 glare = moonDisc * 0.006 * exp( - max( 0.0, 1.0 - cm ) * 2600.0 );
		// Sun: a disc half a degree wide, darker at its rim, and the glare a lens puts around it.
		float a = acos( clamp( cs, - 1.0, 1.0 ) );
		if ( sunDisc.r > 0.0 ) {
			float edge = fwidth( a ) + 1e-5;
			float in1 = 1.0 - smoothstep( 0.00465 - edge, 0.00465 + edge, a );
			disc += sunDisc * in1 * ( 0.55 + 0.45 * sqrt( max( 0.0, 1.0 - pow2( min( a / 0.00465, 1.0 ) ) ) ) );
			glare += sunDisc * ( 0.5 / pow( 1.0 + a * a * 3600.0, 1.65 ) + 0.0011 / ( 1.0 + a * a * 60.0 ) );
		}
		vec4 k = lcClouds( d, light, c );
		c = ( c + disc ) * k.a + k.rgb + glare;
	} else {
		// The rest of the valley as a flat city floor: roofs and trees too small to tell apart, going into the haze.
		float t = ( cameraPosition.y + 2.0 ) / - d.y;
		vec2 p = cameraPosition.xz + d.xz * t;
		vec2 g = vec2( dot( p, LC_A ), dot( p, LC_B ) );
		vec2 foot = fwidth( g );
		float seen = exp( - t / 2200.0 );
		float blocks = texture2D( noise, g / 2300.0 ).b;
		float lots = texture2D( noise, g / 610.0 ).g;
		float tone = 1.0 + seen * ( 0.9 * ( blocks - 0.5 ) + 0.9 * ( lots - 0.5 ) );
		vec3 tint = mix( vec3( 1.0 ), mix( vec3( 0.86, 1.06, 0.72 ), vec3( 1.1, 1.0, 0.94 ), smoothstep( 0.35, 0.65, blocks ) ), seen ) * tone;
		float night = lcU[ LC_U_NIGHT ].y;
		if ( night > 0.0 ) {
			// Street lamps as dots that keep their light when they get smaller than a pixel.
			vec2 q = g / vec2( 44.0, 92.0 );
			vec2 id = floor( q );
			vec2 h = fract( sin( vec2( dot( id, vec2( 127.1, 311.7 ) ), dot( id, vec2( 269.5, 183.3 ) ) ) ) * 43758.5453 );
			vec2 o = ( fract( q ) - 0.2 - 0.6 * vec2( h.x, 0.5 ) ) * vec2( 44.0, 92.0 );
			vec2 w = max( vec2( 3.0 ), foot );
			float dots = exp( - dot( o * o, 1.0 / ( w * w ) ) ) * 44.0 * 92.0 / ( 3.1416 * w.x * w.y ) * step( 0.25, h.y ) * 1.33;
			float even = smoothstep( 0.16, 0.4, max( w.x / 44.0, w.y / 92.0 ) );
			tint = mix( tint, tint * mix( dots, 1.0, even ), 0.75 * night );
		}
		c = lcBeyond( d, cameraPosition.y, tint );
	}
	gl_FragColor = vec4( c, 1.0 );
	#ifndef TONE_MAPPING
		if ( lcU[ LC_U_NIGHT ].w > 0.0 ) gl_FragColor.rgb = lcPack( gl_FragColor.rgb );
	#endif
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}
`;

export interface SkyOptions {
  /** Panorama width; its height is half of it. */
  size: number;
  /** 0 = clear, 1 = the usual thin cirrus. */
  clouds: number;
}

export class Sky {
  readonly dome: Mesh;
  readonly stars: Points | null = null;
  private readonly target: WebGLRenderTarget;
  private readonly pass: Pass;
  private readonly material: ShaderMaterial;
  private readonly noise = cloudNoise();
  private readonly tables: DataTexture[];
  private readonly u;

  constructor(options: SkyOptions, stars: Float32Array | null) {
    const air = airTables();
    this.tables = [table(air.transmittance, T_W, T_H), table(air.multiple, M_W, M_H)];
    this.target = new WebGLRenderTarget(options.size, options.size / 2, {
      type: HalfFloatType, format: RGBAFormat, colorSpace: NoColorSpace, depthBuffer: false, generateMipmaps: true,
      minFilter: LinearMipmapLinearFilter, magFilter: LinearFilter, wrapS: RepeatWrapping, wrapT: ClampToEdgeWrapping,
    });
    this.target.texture.name = 'light:sky-panorama';
    const v = () => ({ value: new Vector3() });
    this.u = {
      sunDir: v(), moonDir: v(), sunSky: v(), moonSky: v(), groundLight: v(), hazeBeta: v(), glow: v(), sunDisc: v(), moonDisc: v(),
      cloudSun: v(), cloudSky: v(), cloud: { value: [options.clouds, 0, 0, 0] }, noise: { value: this.noise as Texture }, moonAxis: { value: new Vector3(0, 1, 0) },
    };
    this.pass = new Pass('sky panorama', PANORAMA, { ...this.u, airT: { value: this.tables[0]! as Texture }, airM: { value: this.tables[1]! as Texture } });
    this.material = new ShaderMaterial({
      name: 'light:sky',
      uniforms: { ...sharedUniforms(), ...this.u },
      vertexShader: /* glsl */ `
varying vec3 vDir;
void main() {
	vDir = vec3( position.x / projectionMatrix[ 0 ][ 0 ], position.y / projectionMatrix[ 1 ][ 1 ], - 1.0 ) * mat3( viewMatrix );
	gl_Position = vec4( position.xy, 1.0, 1.0 );
}`,
      fragmentShader: DOME,
      depthWrite: false, blending: NoBlending,
    });
    this.dome = new Mesh(fullScreenTriangle(), this.material);
    this.dome.name = 'light:sky';
    this.dome.frustumCulled = false;
    this.dome.renderOrder = 1000; // after everything solid, so that only visible sky is shaded
    this.dome.matrixAutoUpdate = false;
    this.dome.raycast = () => {};
    if (stars && stars.length) this.stars = this.makeStars(stars);
  }

  /** Three's roughest reflection reads this mip level: about a 60 degree wide blur. */
  get roughLevel(): number {
    return Math.log2(this.target.width) - 3.2;
  }
  get bytes(): number {
    return this.target.width * this.target.height * 8 * 1.33 + 256 * 256 * 4 * 1.33;
  }

  share(): void {
    samplers.lcSky.value = shared(this.target.texture);
  }

  /** Redraw the panorama for a new hour. `drift` moves the clouds, km. */
  update(renderer: WebGLRenderer, d: Daylight, haze: readonly number[], drift: [number, number], sidereal: number): void {
    const u = this.u;
    u.sunDir.value.set(d.sun.x, d.sun.y, d.sun.z);
    u.moonDir.value.set(d.moon.x, d.moon.y, d.moon.z);
    u.sunSky.value.set(...d.sunSky);
    u.moonSky.value.set(...d.moonSky);
    u.groundLight.value.set(...d.ground);
    u.hazeBeta.value.set(haze[0]!, haze[1]!, haze[2]!);
    u.glow.value.set(...d.glow);
    u.cloudSun.value.set(...d.cloudSun);
    u.cloudSky.value.set(...d.cloudSky);
    u.cloud.value[1] = drift[0];
    u.cloud.value[2] = drift[1];
    // Far brighter than anything else, but not its true 40,000 times: the film only has to see white.
    const up = Math.max(0, Math.min(1, (d.sunElevation + 0.9) / 0.6));
    if (d.light.isMoon) u.sunDisc.value.set(0, 0, 0);
    else u.sunDisc.value.set(...d.light.color).multiplyScalar(22 * up);
    const m = d.moon.y > -0.01 ? 0.12 + 1.75 * d.night : 0;
    u.moonDisc.value.set(m, m * 0.96, m * 0.88);
    this.pass.render(renderer, this.target);
    if (this.stars) {
      const s = this.stars.material as ShaderMaterial;
      this.stars.visible = d.night > 0.55;
      s.uniforms.bright!.value = Math.max(0, (d.night - 0.55) / 0.45) ** 2;
      // The faint ones come out last, when the blue has gone (nautical twilight).
      s.uniforms.faint!.value = 0.75 * Math.max(0, Math.min(1, (d.sunElevation + 11) / 6));
      s.uniforms.sidereal!.value = sidereal;
    }
  }

  /** Drawing height: stars are about a pixel and a half wide on a 1080-line picture. */
  setPixels(height: number): void {
    if (this.stars) (this.stars.material as ShaderMaterial).uniforms.pixel!.value = Math.max(2, height / 540);
  }

  /** `data`: right ascension and declination in radians, brightness, color index, per star. */
  private makeStars(data: Float32Array): Points {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array((data.length / 4) * 3), 3));
    g.setAttribute('star', new BufferAttribute(data, 4));
    const m = new ShaderMaterial({
      name: 'light:stars',
      uniforms: { sidereal: { value: 0 }, bright: { value: 0 }, faint: { value: 0 }, pixel: { value: 1.6 } },
      vertexShader: /* glsl */ `
attribute vec4 star;
uniform float sidereal;
uniform float pixel;
uniform float faint;
varying vec3 vColor;
void main() {
	float h = sidereal - star.x;
	const float lat = ${((SITE.lat * Math.PI) / 180).toFixed(6)};
	vec3 q = vec3( - cos( star.y ) * sin( h ), sin( star.y ) * sin( lat ) + cos( star.y ) * cos( lat ) * cos( h ), 0.0 );
	q.z = - ( sin( star.y ) * cos( lat ) - cos( star.y ) * sin( lat ) * cos( h ) );
	vec4 p = projectionMatrix * vec4( mat3( viewMatrix ) * q, 1.0 );
	gl_Position = q.y > 0.03 ? p.xyww : vec4( 2.0, 2.0, 2.0, 1.0 );
	float z = max( 0.0, star.z - faint );
	gl_PointSize = pixel * ( 1.0 + 0.55 * min( z, 2.5 ) );
	// Air and city glow swallow the faint ones low in the sky.
	vColor = mix( vec3( 0.72, 0.82, 1.0 ), vec3( 1.0, 0.78, 0.55 ), clamp( star.w * 0.6 + 0.1, 0.0, 1.0 ) ) * min( 1.3 * z + 0.05 * step( 0.001, z ), 2.0 ) * smoothstep( 0.03, 0.5, q.y );
}`,
      fragmentShader: /* glsl */ `
uniform float bright;
varying vec3 vColor;
void main() {
	vec2 p = gl_PointCoord * 2.0 - 1.0;
	gl_FragColor = vec4( vColor * bright * max( 0.0, 1.0 - dot( p, p ) ), 1.0 );
	#include <colorspace_fragment>
}`,
      blending: AdditiveBlending, depthWrite: false, toneMapped: false, transparent: true,
    });
    const p = new Points(g, m);
    p.name = 'light:stars';
    p.frustumCulled = false;
    p.renderOrder = -1000; // first of the see-through things: right after the sky
    p.visible = false;
    p.raycast = () => {};
    return p;
  }

  dispose(): void {
    this.target.dispose();
    this.pass.dispose();
    this.material.dispose();
    this.dome.geometry.dispose();
    this.noise.dispose();
    for (const t of this.tables) t.dispose();
    this.stars?.geometry.dispose();
    (this.stars?.material as ShaderMaterial | undefined)?.dispose();
  }
}
