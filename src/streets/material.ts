/**
 * One material for everything that lies flat on the street: paint, green lanes, concrete gutters, iron covers, tire marks.
 * What a pixel is comes from the vertex (paint.ts INK); wear comes from a small noise texture laid over the world, so no
 * two arrows are worn alike and nothing repeats at a scale anyone sees.
 *
 * Lights, shadows, haze and film are the Light track's: its shader chunks stay in place.
 */
import { DataTexture, LinearFilter, LinearMipmapLinearFilter, MeshStandardMaterial, NoColorSpace, RGBAFormat, RepeatWrapping, UnsignedByteType } from 'three';
import { INK } from './paint';

const SIZE = 256;

/** Four channels of tiling noise: soft, medium, fine, and grain. */
function noise(): DataTexture {
  const data = new Uint8Array(SIZE * SIZE * 4);
  const rnd = (x: number, y: number, seed: number): number => {
    let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(seed, 1274126177);
    h = Math.imul(h ^ (h >>> 13), 1103515245);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  };
  const value = (u: number, v: number, period: number, seed: number): number => {
    const x = u * period;
    const y = v * period;
    const i = Math.floor(x);
    const j = Math.floor(y);
    const f = (t: number): number => t * t * (3 - 2 * t);
    const sx = f(x - i);
    const sy = f(y - j);
    const g = (a: number, b: number): number => rnd(a % period, b % period, seed);
    return (g(i, j) * (1 - sx) + g(i + 1, j) * sx) * (1 - sy) + (g(i, j + 1) * (1 - sx) + g(i + 1, j + 1) * sx) * sy;
  };
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const u = x / SIZE;
      const v = y / SIZE;
      const o = (y * SIZE + x) * 4;
      const sum = (base: number, seed: number): number => 0.55 * value(u, v, base, seed) + 0.3 * value(u, v, base * 2, seed + 1) + 0.15 * value(u, v, base * 4, seed + 2);
      const wide = (n: number): number => Math.max(0, Math.min(255, Math.round(255 * (0.5 + (n - 0.5) * 1.9))));
      data[o] = wide(sum(8, 1));
      data[o + 1] = wide(sum(16, 11));
      data[o + 2] = wide(sum(32, 21));
      data[o + 3] = Math.round(255 * rnd(x, y, 31));
    }
  }
  const t = new DataTexture(data, SIZE, SIZE, RGBAFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.magFilter = LinearFilter;
  t.minFilter = LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.colorSpace = NoColorSpace;
  t.needsUpdate = true;
  return t;
}

const FRAG_PARS = /* glsl */ `
uniform sampler2D uStNoise;
flat varying float vStInk;
varying vec2 vStEdge;
varying vec3 vStPos;
float stRough = 0.8;
float stMetal = 0.0;
`;

const FRAG = /* glsl */ `
{
	int ink = int( vStInk + 0.5 );
	vec2 p = vStPos.xz + vStPos.y * vec2( 1.1, 0.7 );   // height too, or the face of a painted curb wears in stripes
	vec4 big = texture2D( uStNoise, p * 0.021 );
	vec4 mid = texture2D( uStNoise, p * 0.17 + 0.31 );
	vec4 fine = texture2D( uStNoise, p * 1.3 + 0.77 );
	vec3 c;
	float a;
	if ( ink == ${INK.wear} ) {
		// oil and rubber: soft across, patchy along
		float soft = 1.0 - abs( vStEdge.x * 2.0 - 1.0 );
		a = 0.34 * smoothstep( 0.0, 0.8, soft ) * vStEdge.y * ( 0.45 + 0.9 * mid.r * big.g );
		c = vec3( 0.022, 0.021, 0.02 );
		stRough = 0.72;
	} else if ( ink == ${INK.gutter} ) {
		c = vec3( 0.235, 0.228, 0.21 ) * ( 0.62 + 0.42 * mid.g + 0.3 * fine.b );
		c *= mix( 0.62, 1.0, smoothstep( 0.2, 0.62, big.r + 0.35 * ( mid.r - 0.5 ) ) );   // stains
		a = 0.97;
		stRough = 0.88;
	} else if ( ink == ${INK.patch} ) {
		c = vec3( 0.03 );
		a = 0.6;
	} else if ( ink == ${INK.metal} ) {
		// a cast cover: raised studs on a dark plate, polished by tires
		vec2 g = abs( fract( p * 12.0 ) - 0.5 );
		float seen = clamp( 1.0 - fwidth( p.x * 12.0 ) - fwidth( p.y * 12.0 ), 0.0, 1.0 );
		float stud = mix( 0.35, step( max( g.x, g.y ), 0.3 ), seen );
		c = mix( vec3( 0.03, 0.027, 0.024 ), vec3( 0.115, 0.105, 0.095 ), stud ) * ( 0.8 + 0.4 * fine.r );
		a = 1.0;
		stRough = 0.5;
		stMetal = 0.5;
	} else {
		if ( ink == ${INK.green} ) c = vec3( 0.062, 0.265, 0.128 );
		else if ( ink == ${INK.yellow} ) c = vec3( 0.62, 0.36, 0.045 );
		else if ( ink == ${INK.red} ) c = vec3( 0.4, 0.045, 0.035 );
		else if ( ink == ${INK.blue} ) c = vec3( 0.03, 0.13, 0.4 );
		else c = vec3( 0.6, 0.59, 0.55 );
		// worn paint: chips the size of a hand, more of them in some stretches than others, and the stones showing through
		float age = smoothstep( 0.25, 0.85, big.b * 0.6 + big.r * 0.4 );
		float n = mid.b * 0.45 + fine.g * 0.35 + fine.a * 0.2;
		float t = mix( 0.06, 0.31, age );
		float cover = smoothstep( t, t + 0.27, n );
		c *= 0.74 + 0.22 * mid.g + 0.12 * fine.r;
		c = mix( c, vec3( 0.09, 0.088, 0.085 ), 0.16 + 0.14 * big.g );   // road film
		a = mix( 0.2, 0.94, cover );
		stRough = 0.62;
	}
	diffuseColor = vec4( c, a );
}
`;

export function createStreetMaterial(): MeshStandardMaterial {
  const tex = noise();
  const m = new MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 1, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -6 });
  m.name = 'streets:flat';
  m.onBeforeCompile = (shader) => {
    shader.uniforms['uStNoise'] = { value: tex };
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 aInk;\nflat varying float vStInk;\nvarying vec2 vStEdge;\nvarying vec3 vStPos;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvStInk = aInk.x;\nvStEdge = aInk.yz / 255.0;\nvStPos = ( modelMatrix * vec4( transformed, 1.0 ) ).xyz;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${FRAG_PARS}`)
      .replace('#include <map_fragment>', FRAG)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = stRough;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = stMetal;');
  };
  m.addEventListener('dispose', () => tex.dispose());
  return m;
}
