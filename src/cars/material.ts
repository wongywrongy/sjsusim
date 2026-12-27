/**
 * What cars are made of: one shader for everything solid, one for everything you see through, shared by all 15 types.
 * The model says which material a corner belongs to (_surf.x), how much sky it sees (y), which layer of the sheet it
 * shows (z) and which body panel it is on (w). Each car brings its colors and wear as instance data.
 * Reflections, shadows and haze are the Light track's: its shader chunks stay in place.
 */
import { DOOR, HOOD, OPEN_ONLY, ROLLS, STEERS } from './model';
import { CustomBlending, MeshPhysicalMaterial, MeshStandardMaterial, OneFactor, OneMinusSrcAlphaFactor, type Texture, Vector3 } from 'three';

/** The order of SLOTS in blender/cars/kit.py. Linear color, roughness, metalness, share of the usual shine. */
const SLOTS: [name: string, r: number, g: number, b: number, rough: number, metal: number, shine: number][] = [
  ['paint', 1, 1, 1, 0.4, 0, 1],
  ['gloss', 0.006, 0.0062, 0.0065, 0.1, 0, 1],
  ['trim', 0.018, 0.0182, 0.0185, 0.62, 0, 0.45],
  ['gap', 0.003, 0.003, 0.003, 0.9, 0, 0.3],
  ['rubber', 0.017, 0.0165, 0.016, 0.85, 0, 0.45],
  ['rim', 0.42, 0.43, 0.44, 0.28, 0.9, 1],
  ['chrome', 0.75, 0.76, 0.77, 0.1, 1, 1],
  ['glass', 0.05, 0.055, 0.058, 0.06, 0, 1],
  ['cover', 0, 0, 0, 0.03, 0, 1],
  ['red', 0, 0, 0, 0.04, 0, 1],
  ['bucket', 0.03, 0.03, 0.032, 0.32, 0.3, 1],
  ['amber', 0.3, 0.1, 0.012, 0.2, 0.1, 1],
  ['cloth', 0.05, 0.05, 0.053, 0.9, 0, 0.45],
  ['liner', 0.07, 0.068, 0.065, 0.95, 0, 0.45],
  ['plastic', 0.046, 0.046, 0.048, 0.55, 0, 0.45],
  ['decal', 1, 1, 1, 0.5, 0, 1],
  ['under', 0.006, 0.006, 0.006, 0.95, 0, 0.3],
  ['disc', 0.3, 0.3, 0.3, 0.34, 0.9, 1],
  ['caliper', 0.36, 0.36, 0.35, 0.42, 0.6, 1],
  ['led_white', 0.8, 0.82, 0.85, 0.25, 0, 1],
  ['led_red', 0.55, 0.012, 0.01, 0.25, 0, 1],
  ['mirror', 0.8, 0.8, 0.8, 0.03, 1, 1],
  ['carpet', 0.032, 0.032, 0.033, 0.98, 0, 0.3],
  ['exhaust', 0.5, 0.49, 0.47, 0.18, 1, 1],
];
export const SLOT = Object.fromEntries(SLOTS.map((s, i) => [s[0], i])) as Record<string, number>;
const at = (name: string): number => {
  const i = SLOT[name];
  if (i === undefined) throw new Error(`no car material "${name}"`);
  return i;
};
const is = (...names: string[]) => names.map((n) => `slot == ${at(n)}`).join(' || ');

/** How far a car sinks on a flat tire, meters. */
const FLAT = '0.04';
/** Its place among the layers of the sheet (LAYERS in pictures.ts). */
const ENGINE = 9;
/** The number on every sticker, in place of a panel's. */
const STICKER = 8;

/** Instance data. paint: rgb, flakes. second: rgb, where (0 none, 1..6 panel, 7 satin film, 8 stripe). state: dirt, tint, plate + 4 * lights, open sky. wear: dent, rim finish + 8 for red brakes + 16 * 0..7 for how faded the paint is, x and z of the door's hinge. wheels: z of both axles, radius of both. roll: rolled, steered, angle of the driver's door, x of the front wheels. Meshes without wheels don't have the last two: there they read 0, 0, 0, 1. */
const VERT_PARS = /* glsl */ `#include <common>
attribute vec4 _surf;
attribute vec4 carPaint;
attribute vec4 carSecond;
attribute vec4 carState;
attribute vec4 carWear;
attribute vec4 carWheels;
attribute vec4 carRoll;
attribute vec4 carHood; // how far it is open, radians; which tire is flat, 1..4; z and y of the hinge
// a wheel of a driving car: rolls about its axle, the front ones steer about their middle. Cars that stand never get here. The driver's door turns about its hinge
vec3 carTurned( vec3 p, float is ) {
	int w = int( _surf.w + 0.5 );
	if ( w >= ${OPEN_ONLY} && carHood.x == 0.0 ) return is * vec3( 0.0, 0.3, 0.0 );
	w &= ${OPEN_ONLY - 1};
	bool wheel = w >= ${ROLLS} && w < ${DOOR};
	int flatOne = int( carHood.y + 0.5 ) - 1;
	if ( is > 0.0 && flatOne >= 0 && ! wheel ) {
		// the body leans toward the flat tire
		float across = clamp( 0.5 + ( ( flatOne & 1 ) == 1 ? - 0.5 : 0.5 ) * p.x / carRoll.w, 0.0, 1.2 );
		float along = clamp( ( p.z - carWheels.y ) / ( carWheels.x - carWheels.y ), - 0.2, 1.2 );
		p.y -= ${FLAT} * across * ( flatOne < 2 ? along : 1.0 - along );
	}
	if ( w >= ${HOOD} ) {
		if ( carHood.x == 0.0 ) return p;
		vec3 h = is * vec3( 0.0, carHood.w, carHood.z );
		float s = sin( carHood.x ), c = cos( carHood.x );
		p -= h;
		return vec3( p.x, c * p.y + s * p.z, c * p.z - s * p.y ) + h;
	}
	if ( w >= ${DOOR} ) {
		if ( carRoll.z == 0.0 ) return p;
		vec3 h = is * vec3( carWear.z, 0.0, carWear.w );
		float s = sin( carRoll.z ), c = cos( carRoll.z );
		p -= h;
		return vec3( c * p.x - s * p.z, p.y, s * p.x + c * p.z ) + h;
	}
	if ( is > 0.0 && wheel && ( w & 3 ) == flatOne ) {
		// the wheel sinks, its tire spreads over the ground
		p.y -= ${FLAT};
		float low = clamp( 1.0 - p.y / 0.11, 0.0, 1.0 );
		p.x += ( abs( p.x ) > carRoll.w ? 0.016 : - 0.016 ) * ( p.x > 0.0 ? 1.0 : - 1.0 ) * low;
		p.y = max( p.y, 0.003 );
		return p;
	}
	if ( w < ${ROLLS} || ( carRoll.x == 0.0 && carRoll.y == 0.0 ) ) return p;
	bool front = ( w & 3 ) < 2;
	vec3 o = is * vec3( ( w & 1 ) == 1 ? - carRoll.w : carRoll.w, front ? carWheels.z : carWheels.w, front ? carWheels.x : carWheels.y );
	p -= o;
	if ( w < ${STEERS} ) { float s = sin( carRoll.x ), c = cos( carRoll.x ); p.yz = vec2( c * p.y - s * p.z, s * p.y + c * p.z ); }
	if ( front ) { float s = sin( carRoll.y ), c = cos( carRoll.y ); p.xz = vec2( c * p.x + s * p.z, c * p.z - s * p.x ); }
	return p + o;
}
// how much light the inside gets: measured with the doors shut, so an open one lets more in, most on its own side
float carInside( float sky ) {
	int slot = int( _surf.x + 0.5 );
	if ( carRoll.z < 0.02 || ! ( ${is('cloth', 'liner', 'plastic', 'carpet')} ) ) return sky;
	return max( sky, smoothstep( 0.0, 0.7, carRoll.z ) * mix( 0.25, 0.85, smoothstep( - 0.7, 0.75, position.x ) ) );
}
flat varying vec4 vCarSurf;
varying vec2 vCarMix; // sky, how much of the baked normal
varying vec2 vCarUv;
varying vec3 vCarAt;
varying vec3 vCarN;
flat varying vec4 vCarPaint;
flat varying vec4 vCarSecond;
flat varying vec4 vCarState;
flat varying vec2 vCarWear;
flat varying vec3 vCarX;
flat varying vec3 vCarY;
flat varying vec3 vCarZ;
`;
const VERT_NORMAL = /* glsl */ `#include <beginnormal_vertex>
objectNormal = carTurned( objectNormal, 0.0 );
`;
const VERT = /* glsl */ `#include <begin_vertex>
transformed = carTurned( transformed, 1.0 );
vCarSurf = vec4( _surf.xyz, mod( _surf.w, ${DOOR}.0 ) );
vCarUv = uv;
vCarMix = vec2( carInside( _surf.y / 255.0 ), _surf.x < 0.5 && abs( uv.x ) >= 1.0 ? 1.0 - _surf.z : 0.0 );
vCarAt = position;
vCarN = normal;
vCarPaint = carPaint;
vCarSecond = carSecond;
vCarState = carState;
vCarWear = carWear.xy;
{
	mat3 turn = mat3( modelViewMatrix );
	#ifdef USE_INSTANCING
		turn = turn * mat3( instanceMatrix );
	#endif
	int w = int( _surf.w + 0.5 ) & ${OPEN_ONLY - 1};
	bool door = w >= ${DOOR} && w < ${HOOD};
	vCarX = turn * ( door ? carTurned( vec3( 1.0, 0.0, 0.0 ), 0.0 ) : vec3( 1.0, 0.0, 0.0 ) );
	vCarY = turn * ( w >= ${HOOD} ? carTurned( vec3( 0.0, 1.0, 0.0 ), 0.0 ) : vec3( 0.0, 1.0, 0.0 ) );
	vCarZ = turn * ( w >= ${DOOR} ? carTurned( vec3( 0.0, 0.0, 1.0 ), 0.0 ) : vec3( 0.0, 0.0, 1.0 ) );
}
`;

const FRAG_PARS = /* glsl */ `#include <common>
uniform vec3 carColors[ ${SLOTS.length} ];
uniform vec3 carSurfs[ ${SLOTS.length} ];
uniform mediump sampler2DArray carColor;
uniform mediump sampler2DArray carRelief;
uniform highp sampler2D carShape;
flat varying vec4 vCarSurf;
varying vec2 vCarMix;
varying vec2 vCarUv;
varying vec3 vCarAt;
varying vec3 vCarN;
flat varying vec4 vCarPaint;
flat varying vec4 vCarSecond;
flat varying vec4 vCarState;
flat varying vec2 vCarWear;
flat varying vec3 vCarX;
flat varying vec3 vCarY;
flat varying vec3 vCarZ;
float carRough;
float carMetal;
float carShine;
float carCoat;
float carFlake;
vec3 carGlow;
vec2 carSlope;
float carHash( vec2 p ) {
	vec3 q = fract( vec3( p.xyx ) * 0.1031 );
	q += dot( q, q.yzx + 33.33 );
	return fract( ( q.x + q.y ) * q.z );
}
float carNoise( vec2 p ) {
	vec2 i = floor( p );
	vec2 f = p - i;
	f *= f * ( 3.0 - 2.0 * f );
	return mix( mix( carHash( i ), carHash( i + vec2( 1.0, 0.0 ) ), f.x ), mix( carHash( i + vec2( 0.0, 1.0 ) ), carHash( i + vec2( 1.0 ) ), f.x ), f.y );
}
`;

const FRAG = /* glsl */ `
{
	int slot = int( vCarSurf.x + 0.5 );
	int layer = int( vCarSurf.z + 0.5 );
	vec3 c = carColors[ slot ];
	vec3 s = carSurfs[ slot ];
	int lights = int( vCarState.z * 0.25 ) & 63;
	carGlow = vec3( 0.0 );
	carCoat = 0.0;
	carFlake = 0.0;
	carSlope = vec2( 0.0 );
	if ( slot == ${at('paint')} ) {
		c = vCarPaint.rgb;
		// under the clear coat the color itself hardly shines: a second white shine would make every paint milky
		s = vec3( 0.42 - 0.06 * vCarPaint.w, 0.6 * vCarPaint.w, CAR_BASE );
		carCoat = 1.0;
		carFlake = vCarPaint.w;
		int on = int( vCarSecond.w + 0.5 );
		// a door or a fender from another car is on the left side only
		bool here = on > 0 && on < 7 && int( vCarSurf.w + 0.5 ) == on && ( ( on != 2 && on != 6 ) || vCarAt.x > 0.0 );
		if ( here || on == 7 || ( on == 8 && abs( abs( vCarAt.x ) - 0.17 ) < 0.10 && vCarN.y > 0.25 ) ) {
			c = vCarSecond.rgb;
			carFlake = 0.0;
			s = on == 7 ? vec3( 0.36, 0.25, 1.0 ) : vec3( 0.42, 0.0, CAR_BASE );
			carCoat = on == 7 ? 0.0 : 1.0;
		}
		float old = floor( ( vCarWear.y + 0.5 ) / 16.0 ) / 7.0;
		if ( old > 0.0 && ! here ) {
			// twenty summers: dull all over, the clear coat gone in chalky patches on what looks up, rust where water stands
			vec2 q = vCarAt.xz * 1.5 + vCarPaint.rg * 57.0;
			float n = 0.55 * carNoise( q ) + 0.3 * carNoise( q * 3.3 + 7.0 ) + 0.15 * carNoise( q * 13.0 );
			float bare = smoothstep( 0.0, 0.05, n - 0.70 + 0.22 * old ) * smoothstep( 0.45, 0.85, vCarN.y );
			c = mix( c, c * 0.6 + 0.2, 0.75 * bare );
			s = mix( s, vec3( 0.75, 0.0, 0.8 ), bare );
			carCoat *= ( 1.0 - 0.55 * old ) * ( 1.0 - bare );
			vec2 w = vec2( vCarAt.z * 5.0, vCarAt.y * 9.0 ) + vCarPaint.gb * 41.0;
			float rust = smoothstep( 0.64 - 0.08 * old, 0.72, 0.65 * carNoise( w ) + 0.35 * carNoise( w * 4.3 ) ) * smoothstep( 0.52, 0.34, vCarAt.y );
			c = mix( c, vec3( 0.13, 0.045, 0.018 ), rust );
			s = mix( s, vec3( 0.9, 0.0, 0.5 ), rust );
			carCoat *= 1.0 - rust;
		}
	} else if ( slot == ${at('rim')} ) {
		int finish = int( mod( vCarWear.y + 0.5, 8.0 ) );
		if ( finish == 1 ) { c = vec3( 0.012 ); s.xy = vec2( 0.25, 0.0 ); }
		else if ( finish == 2 ) { c = vec3( 0.30, 0.185, 0.085 ); s.xy = vec2( 0.34, 0.8 ); }
		else if ( finish == 3 ) { c = vec3( 0.72 ); s.xy = vec2( 0.3, 0.0 ); }
	} else if ( slot == ${at('caliper')} && mod( vCarWear.y + 0.5, 16.0 ) > 8.0 ) {
		c = vec3( 0.45, 0.02, 0.02 );
		s.xy = vec2( 0.35, 0.0 );
	}
	else if ( slot == ${at('glass')} ) c *= 1.0 - 0.8 * vCarState.y;          // the lighter levels have no see-through glass
	vec2 p = vCarUv;
	if ( slot != ${at('paint')} && layer > 0 ) {
		// four plates share the corner of the page of signs
		if ( int( vCarSurf.w + 0.5 ) == 7 ) p += 0.25 * vec2( mod( vCarState.z, 2.0 ), 0.0 ) + 0.125 * vec2( 0.0, floor( mod( vCarState.z, 4.0 ) * 0.5 ) );
		// and there are four sheets of stickers
		if ( int( vCarSurf.w + 0.5 ) == ${STICKER} ) p += vec4[ 4 ]( vec4( 0.0 ), vec4( 0.0, 0.3125, 0.0, 0.0 ), vec4( - 0.5, 0.5, 0.0, 0.0 ), vec4( 0.0, 0.5, 0.0, 0.0 ) )[ int( vCarState.z / 256.0 ) & 3 ].xy;
		vec4 t = texture( carColor, vec3( p, float( layer ) ) );
		vec3 r = texture( carRelief, vec3( p, float( layer ) ) ).xyz;
		c *= slot == ${at('decal')} ? t.rgb : 2.0 * t.rgb;
		carSlope = r.xy * 2.0 - 1.0;
		// an engine seen from afar is a flat picture: it goes dark toward the rim, so it reads as a hole
		if ( CAR_FAR && layer == ${ENGINE} ) c *= vCarMix.x;
		s.x = clamp( s.x * ( 0.5 + r.z ), 0.03, 1.0 );
	}
	if ( slot == ${at('led_white')} ) carGlow = vec3( 1.0, 0.98, 0.94 ) * ( ( lights & 1 ) != 0 ? 5.0 : 0.0 );
	if ( slot == ${at('mirror')} && vCarAt.z > 1.2 ) carGlow = vec3( 1.0, 0.97, 0.9 ) * ( ( lights & 1 ) != 0 ? 7.0 : 0.0 );
	if ( slot == ${at('led_red')} ) carGlow = vec3( 1.0, 0.03, 0.015 ) * ( ( lights & 4 ) != 0 ? 6.0 : ( lights & 2 ) != 0 ? 2.0 : 0.0 );
	if ( lights > 7 ) {
		// blinkers: the amber lamp of that side; the white strip in front turns amber, and so does the red one of the lighter levels, which have no amber lamp
		bool blinks = ( lights & ( vCarAt.x > 0.0 ? 8 : 16 ) ) != 0;
		if ( blinks && ( slot == ${at('amber')} || slot == ${at('led_white')} || ( CAR_FAR && slot == ${at('led_red')} ) ) ) carGlow = vec3( 1.0, 0.24, 0.005 ) * 3.0;
		// backing up: white pieces in the red strips
		else if ( ( lights & 32 ) != 0 && slot == ${at('led_red')} && fract( abs( vCarAt.x ) * 7.0 ) < 0.45 ) carGlow = vec3( 1.0, 0.97, 0.92 ) * 5.0;
	}
	bool inside = ${is('gap', 'cloth', 'liner', 'plastic', 'under', 'carpet', 'bucket')};
	if ( ! inside ) {
		// dust lies on what looks up, road film climbs from the sills and the wheels
		vec2 q = vCarAt.xz * 2.6 + vCarAt.y * vec2( 1.7, 2.3 ) + vCarPaint.rg * 57.0;
		float n = 0.6 * carNoise( q ) + 0.4 * carNoise( q * 4.7 );
		float streak = carNoise( vec2( vCarAt.z * 23.0, vCarAt.y * 1.6 ) + vCarPaint.gb * 31.0 );
		float lying = smoothstep( 0.45, 0.98, vCarN.y ) * ( 0.35 + 0.75 * n );
		float film = smoothstep( 0.78, 0.18, vCarAt.y ) * ( 0.35 + 0.5 * n + 0.35 * streak );
		float d = clamp( vCarState.x * ( 0.42 * lying + 0.8 * film + 0.05 * n ), 0.0, 0.8 );
		if ( slot == ${at('rubber')} ) d *= 0.35;
		c = mix( c, vec3( 0.235, 0.205, 0.17 ), d );
		s = mix( s, vec3( 0.8, 0.0, 0.6 ), d );
		carCoat *= 1.0 - 0.9 * d;
		carFlake *= 1.0 - d;
		carGlow *= 1.0 - 0.5 * d;
	}
	diffuseColor.rgb = c;
	carRough = s.x;
	carMetal = s.y;
	carShine = s.z;
}
`;

const NORMAL = /* glsl */ `#include <normal_fragment_maps>
{
	mat3 turn = mat3( normalize( vCarX ), normalize( vCarY ), normalize( vCarZ ) );
	if ( vCarMix.y > 0.0 ) {
		// the designed surface's own normal, so reflections run straight over the light model's triangles
		vec2 q = texture( carShape, vec2( abs( vCarUv.x ) - 1.0, vCarUv.y ) ).xy;
		float l = dot( q, q );
		vec3 d = vec3( vCarUv.x < 0.0 ? l - 1.0 : 1.0 - l, 2.0 * q ) / ( 1.0 + l );
		if ( vCarWear.x > 0.0 && vCarAt.x > 0.3 ) {
			// a dent in the left rear quarter: a shallow bowl with a crease
			vec2 at = ( vCarAt.zy - vec2( - 0.72, 0.52 ) ) / vec2( 0.17, 0.11 );
			float k = exp( - dot( at, at ) * 1.4 );
			d.zy += vCarWear.x * k * vec2( 0.34, 0.42 ) * ( at + 0.35 * vec2( sin( 5.0 * at.y ), sin( 4.0 * at.x ) ) );
		}
		normal = normalize( mix( normal, turn * d, vCarMix.y ) );
		nonPerturbedNormal = normal;
	}
	if ( carSlope != vec2( 0.0 ) ) {
		// the relief of the sheet, along its own axes on the surface
		vec3 px = dFdx( - vViewPosition ), py = dFdy( - vViewPosition );
		vec2 ux = dFdx( vCarUv ), uy = dFdy( vCarUv );
		vec3 a = cross( py, normal ), b = cross( normal, px );
		vec3 tu = a * ux.x + b * uy.x, tv = - ( a * ux.y + b * uy.y );
		float k = inversesqrt( max( max( dot( tu, tu ), dot( tv, tv ) ), 1e-20 ) );
		normal = normalize( normal + ( tu * carSlope.x + tv * carSlope.y ) * k * faceDirection );
	}
	if ( carFlake > 0.0 ) {
		// flakes a millimeter wide under the clear coat, each tilted its own way; gone before they get smaller than a pixel
		vec3 g = vCarAt * 900.0;
		vec3 w = abs( vCarN );
		vec2 q = w.y > max( w.x, w.z ) ? g.xz : w.x > w.z ? g.zy : g.xy;
		vec2 f = fwidth( q );
		float near = 1.0 - smoothstep( 0.35, 1.3, max( f.x, f.y ) );
		if ( near > 0.0 ) {
			vec2 i = floor( q );
			vec3 r = vec3( carHash( i ), carHash( i + 17.3 ), carHash( i + 41.7 ) ) - 0.5;
			normal = normalize( normal + r * 0.42 * near * carFlake );
		}
	}
}
`;

const SHADE = /* glsl */ `#include <aomap_fragment>
{
	float sky = clamp( vCarMix.x * 1.12, 0.0, 1.0 ) * vCarState.w;
	float mirror = clamp( vCarMix.x * 1.9 - 0.25, 0.02, 1.0 ) * vCarState.w;
	reflectedLight.indirectDiffuse *= sky;
	reflectedLight.indirectSpecular *= mirror;
	#ifdef USE_CLEARCOAT
		clearcoatSpecularIndirect *= mirror;
	#endif
}
`;

export interface CarPictures { color: Texture; relief: Texture; shape: Texture }

function uniforms(p: CarPictures) {
  return {
    carColors: { value: SLOTS.map((s) => new Vector3(s[1], s[2], s[3])) },
    carSurfs: { value: SLOTS.map((s) => new Vector3(s[4], s[5], s[6])) },
    carColor: { value: p.color },
    carRelief: { value: p.relief },
    carShape: { value: p.shape },
  };
}

/** Everything solid. `coat`: a real second layer of clear coat, for the near models; without it the paint itself shines. */
export function createCarMaterial(pictures: CarPictures, coat: boolean): MeshStandardMaterial {
  const m = coat ? new MeshPhysicalMaterial({ clearcoat: 1, clearcoatRoughness: 0.03, roughness: 1, metalness: 1 }) : new MeshStandardMaterial({ roughness: 1, metalness: 1 });
  m.name = coat ? 'cars:solid' : 'cars:solid:far';
  const own = uniforms(pictures);
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, own);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', VERT_PARS).replace('#include <beginnormal_vertex>', VERT_NORMAL).replace('#include <begin_vertex>', VERT);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `${FRAG_PARS}\n#define CAR_BASE ${coat ? '0.3' : '1.0'}\n#define CAR_FAR ${coat ? 'false' : 'true'}`)
      .replace('#include <color_fragment>', coat ? FRAG : `${FRAG}\nif ( carCoat > 0.0 ) carRough = mix( carRough, vCarState.x == 0.0 ? 0.05 : 0.16, carCoat );
if ( carCoat > 0.5 && vCarState.x == 0.0 ) carShine *= 2.4;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = carRough;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = carMetal;')
      .replace('#include <normal_fragment_maps>', NORMAL)
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += carGlow;')
      .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
material.specularColor *= mix( carShine, 1.0, carMetal );
#ifdef USE_CLEARCOAT
	material.clearcoat *= carCoat;
	if ( vCarState.x == 0.0 ) material.clearcoatF0 *= 2.4;                  // waxed
#endif`)
      .replace('#include <aomap_fragment>', SHADE);
  };
  m.customProgramCacheKey = () => m.name;
  return m;
}

/** Windows, headlight covers and red lenses: what lies behind shows, what they mirror stays as bright as on any glass. */
export function createPaneMaterial(pictures: CarPictures): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ color: 0x000000, roughness: 0.03, metalness: 0, transparent: true, depthWrite: false, blending: CustomBlending, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor });
  m.name = 'cars:pane';
  const own = uniforms(pictures);
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, own);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', VERT_PARS).replace('#include <beginnormal_vertex>', VERT_NORMAL).replace('#include <begin_vertex>', VERT);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', FRAG_PARS)
      .replace('#include <color_fragment>', /* glsl */ `
	int slot = int( vCarSurf.x + 0.5 );
	int lights = int( vCarState.z * 0.25 ) & 63;
	vec2 q = vCarAt.xz * 3.1 + vCarAt.y * vec2( 2.7, 1.3 ) + vCarPaint.rg * 57.0;
	float d = vCarState.x * ( 0.10 + 0.32 * carNoise( q * 1.6 ) * carNoise( q * 6.0 + 9.0 ) );
	diffuseColor.rgb = vec3( 0.235, 0.205, 0.17 ) * d;
	// the windshield stays clear, film goes on the rest
	float film = slot != ${at('glass')} ? 0.0 : 0.30 + 0.62 * vCarState.y * ( vCarN.z > 0.45 ? 0.15 : 1.0 );
	diffuseColor.a = slot == ${at('red')} ? 0.42 : slot == ${at('cover')} ? 0.04 : film;
	if ( slot == ${at('red')} ) diffuseColor.rgb += vec3( 0.10, 0.002, 0.002 );
	diffuseColor.a += d * ( 1.0 - diffuseColor.a );
	carGlow = slot == ${at('red')} ? vec3( 0.5, 0.012, 0.006 ) * ( ( lights & 4 ) != 0 ? 1.0 : ( lights & 2 ) != 0 ? 0.3 : 0.0 ) : vec3( 0.0 );`)
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += carGlow;')
      .replace('#include <opaque_fragment>', /* glsl */ `
	float edge = pow( 1.0 - saturate( abs( dot( normal, normalize( vViewPosition ) ) ) ), 5.0 );
	float covers = clamp( diffuseColor.a + ( 0.04 + 0.96 * edge ) * ( 1.0 - diffuseColor.a ), 0.0, 1.0 );
	gl_FragColor = vec4( outgoingLight * vCarState.w, covers );`);
  };
  m.customProgramCacheKey = () => m.name;
  return m;
}
