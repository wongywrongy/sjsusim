/**
 * How shrubs, hedges and the bark below them are drawn. Four programs:
 *
 *   models     near and middle models of every shape
 *   pictures   distant shrubs: one upright card each
 *   shadows    a card through the middle of every plant, turned towards the sun; hedges: their middle and their top
 *   bark       the ragged layer of bark under the plants (mulch.ts)
 *
 * The way a leaf answers to light is the trees' (trees/material.ts): light from behind shines through, and every vertex
 * knows how much light the plant's own leaves leave over, on average and towards which side.
 */
import { type CompressedArrayTexture, type CompressedTexture, type DataTexture, DoubleSide, MeshStandardMaterial, NoBlending, ShaderChunk, ShaderMaterial, Vector3, Vector4, type WebGLProgramParametersWithUniforms } from 'three';
import { WIND_GLSL, windUniforms } from '../wind';
import { CLIMBER, FLOWERS, HEDGE, KINDS, LOOKS, type PlantFrame, type Shape } from './data';

export interface PlantManifest {
  matMeters: number;
  shapes: Record<Shape, { height: number; radius: number; triangles: [number, number] }>;
  /** Pictures of whole plants: place on the parts sheet; half width and height they show, in the shape's own meters. */
  far: Record<string, { at: [number, number, number, number]; half: number; height: number }>;
}

export interface PlantUniforms {
  /** Two texels per plant, see plantTexels() in data.ts. */
  uPlants: { value: DataTexture | null };
  uPlOrigin: { value: Vector3 };
  uPlStep: { value: Vector3 };
  /** Layers: twigs, parts, mat. */
  uPlColor: { value: CompressedArrayTexture | null };
  uPlData: { value: CompressedArrayTexture | null };
  uSun: { value: Vector3 };
  /** Per kind: 1 / natural height, 1 / natural width, place on the twig sheet, 1 = straw-colored blades. */
  uPlKind: { value: Vector4[] };
  uPlTone: { value: Vector3[] };
  uPlFlower: { value: Vector3[] };
  uPlFarAt: { value: Vector4[] };
  /** Per kind: half width and height of its picture. */
  uPlFarSize: { value: Vector4[] };
  /** Distance at which low cover ends and the green on the bark begins; distance at which the bark ends. */
  uPlEdge: { value: Vector3 };
}

export function plantUniforms(m: PlantManifest): PlantUniforms {
  const none = { at: [0, 0, 0, 0], half: 0, height: 0 };
  return {
    uPlants: { value: null }, uPlOrigin: { value: new Vector3() }, uPlStep: { value: new Vector3() }, uPlColor: { value: null }, uPlData: { value: null }, uSun: { value: new Vector3(0.3, 0.8, 0.5).normalize() },
    uPlKind: { value: KINDS.map((k) => {
      const s = m.shapes[LOOKS[k].shape];
      return new Vector4(LOOKS[k].shape === 'patch' ? 1 : 1 / s.height, k === 'hedge' ? 1 : 0.5 / s.radius, LOOKS[k].species, LOOKS[k].reed ? 1 : 0);
    }) },
    uPlTone: { value: KINDS.map((k) => new Vector3(...LOOKS[k].tone)) },
    uPlFlower: { value: FLOWERS.map((c) => new Vector3(...c)) },
    uPlFarAt: { value: KINDS.map((k) => new Vector4(...((m.far[k] ?? none).at as [number, number, number, number]))) },
    uPlFarSize: { value: KINDS.map((k) => new Vector4((m.far[k] ?? none).half, (m.far[k] ?? none).height, 0, 0)) },
    uPlEdge: { value: new Vector3(30, 60, 0) },
  };
}

export function setFrame(u: PlantUniforms, f: PlantFrame): void {
  u.uPlOrigin.value.set(...f.origin);
  u.uPlStep.value.set(...f.step);
}

const PLANT_GLSL = /* glsl */ `
#define PL_HEDGE ${HEDGE}
#define PL_CLIMBER ${CLIMBER}
#define PL_COVER ${KINDS.indexOf('cover')}
#define PL_BOX ${KINDS.indexOf('box')}
#define PL_BALL ${KINDS.indexOf('ball')}
#define PL_ROUND( k ) ( k < PL_HEDGE || k == PL_BALL || k == PL_BOX )
uniform highp usampler2D uPlants;
uniform vec3 uPlOrigin;
uniform vec3 uPlStep;
uniform vec4 uPlKind[ ${KINDS.length} ];
uniform vec4 uPlFarAt[ ${KINDS.length} ];
uniform vec4 uPlFarSize[ ${KINDS.length} ];
uniform vec3 uSun;
in uint aTree;
struct Plant { vec3 at; float yaw; vec3 size; vec3 scale; int kind; int look; };
Plant plRead( uint word ) {
	int i = int( word & 0x3FFFFu );
	uvec4 a = texelFetch( uPlants, ivec2( ( i & 255 ) * 2, i >> 8 ), 0 );
	uvec4 b = texelFetch( uPlants, ivec2( ( i & 255 ) * 2 + 1, i >> 8 ), 0 );
	Plant p;
	p.at = uPlOrigin + vec3( a.xyz ) * uPlStep;
	p.yaw = float( a.w ) * 9.58737992e-5;
	p.kind = int( b.z & 15u );
	p.look = int( b.w );
	p.size = vec3( float( b.x ) * 0.01, float( b.y ) * 0.01, float( b.z >> 4 ) * 0.01 );   // width, height, thickness of a hedge
	vec4 k = uPlKind[ p.kind ];
	p.scale = vec3( p.size.x * k.y, p.kind >= PL_COVER ? 0.75 + 0.5 * p.size.x * k.y : p.size.y * k.x, p.size.x * k.y );
	if ( p.kind == PL_HEDGE ) p.scale.z = p.size.z * 1.25;
	return p;
}
// No two shrubs alike: soft swellings and dents that belong to this plant. q: natural size, foot at 0
vec3 plSwell( vec3 q, float seed, float much ) {
	vec3 s = seed * vec3( 17.0, 29.0, 41.0 );
	float a = sin( q.x * 4.1 + q.y * 1.3 + s.x ) + sin( q.z * 4.7 - q.y * 1.1 + s.y ) + sin( ( q.x + q.z ) * 2.9 + q.y * 3.3 + s.z );
	float b = sin( q.x * 2.7 + s.z ) + sin( q.z * 3.1 + s.x );
	return q * ( vec3( 1.0 ) + much * vec3( a * 0.42, b * 0.32, a * 0.42 ) );
}
// The round clipped shrub pulled out into a box with soft corners: boxy() in plantgen/shapes.py
vec3 plBox( vec3 q ) {
	float far_ = max( length( q.xz ), 1e-4 ), k = far_ / max( max( abs( q.x ), abs( q.z ) ), 1e-4 );
	float up = clamp( ( q.y - 0.5 ) / 0.47, 0.0, 1.0 );
	q.xz *= ( 1.0 + ( k - 1.0 ) * 0.85 ) * ( 1.0 + 0.3825 * up * up * up );
	return q;
}
`;

const VARYINGS = /* glsl */ `
flat varying uint vPlWord;
flat varying vec4 vPlLook;     // shade, warmth, phase, 1 = picture of a plant without its flowers
flat varying vec3 vPlTone;
flat varying vec3 vPlPetal;
varying vec4 vPlVis;           // light through the plant's own leaves: direction (world), average
varying vec4 vPlFoot;          // position from the foot, meters to step towards the sun to leave its own shadow
varying vec4 vPlUV;            // uv, layer, tint
#ifdef PL_FAR
flat varying vec3 vPlRight;
flat varying vec3 vPlToward;
#endif
`;

const VERTEX_PARS = /* glsl */ `
${PLANT_GLSL}
${WIND_GLSL}
${VARYINGS}
uniform vec3 uPlTone[ ${KINDS.length} ];
uniform vec3 uPlFlower[ ${FLOWERS.length} ];
#ifndef PL_FAR
attribute vec3 _pivot;
attribute vec4 _data;
attribute vec4 color;
#endif
`;

const VERTEX_MAIN = /* glsl */ `
	Plant pl = plRead( aTree );
	vPlWord = aTree;
	int plFlower = pl.look & 7;
	vPlLook = vec4( float( ( pl.look >> 3 ) & 31 ) / 15.5 - 1.0, float( ( pl.look >> 8 ) & 15 ) / 7.5 - 1.0, float( ( pl.look >> 12 ) & 15 ) / 16.0, 0.0 );
	vPlTone = uPlTone[ pl.kind ];
	vPlPetal = uPlFlower[ plFlower ];
#ifdef PL_FAR
	vPlLook.w = plFlower == 0 ? 1.0 : 0.0;
#endif
	vec3 objectNormal;
	vec3 plL;                                          // from the foot, world axes
#ifdef PL_FAR
	{
		vec4 at = uPlFarAt[ pl.kind ], size = uPlFarSize[ pl.kind ];
		vec3 d = cameraPosition - pl.at;
		d.y = 0.0;
		d = normalize( d + vec3( 1e-4, 0.0, 0.0 ) );
		vPlToward = d;
		vPlRight = vec3( d.z, 0.0, - d.x );
		float flip = ( pl.look & 4096 ) != 0 ? - 1.0 : 1.0;
		plL = vPlRight * ( position.x * size.x * pl.scale.x ) + vec3( 0.0, position.y * size.y * pl.scale.y, 0.0 );
		vPlUV = vec4( at.x + ( 0.5 + 0.5 * position.x * flip ) * at.z, at.y + ( 1.0 - position.y ) * at.w, 1.0, 0.5 );
		vPlRight *= flip;
		vPlVis = vec4( 0.0, 0.0, 0.0, 1.0 );
		objectNormal = d;
		plL.xz += windAt( pl.at.xz ) * ( 0.05 * position.y * pl.size.y );
	}
#else
	{
		float part = _data.x;
		vec3 q = _pivot * 32.0, p = position * 32.0;
		bool twig = part > 0.9;
		if ( PL_ROUND( pl.kind ) ) {
			// a twig moves as a whole with its foot; the closed inside follows point by point
			vec3 to = twig ? q : p;
			if ( pl.kind == PL_BOX ) to = plBox( to );
			to = plSwell( to, vPlLook.z + vPlLook.x, pl.kind == PL_BALL || pl.kind == PL_BOX ? 0.07 : 0.21 );
			p += to - ( twig ? q : p );
			q = to;
		}
		// A bigger shrub has more room between its twigs, not much bigger leaves
		vec3 P = twig ? q * pl.scale + ( p - q ) * ( pl.kind == PL_HEDGE ? 1.0 : pow( 0.5 * ( pl.scale.x + pl.scale.y ), 0.55 ) ) : p * pl.scale;
		if ( abs( part - 0.62 ) < 0.04 && plFlower == 0 ) P = vec3( 0.0 );
		float cs = cos( pl.yaw ), sn = sin( pl.yaw );
		mat3 turn = mat3( cs, 0.0, - sn, 0.0, 1.0, 0.0, sn, 0.0, cs );
		if ( pl.kind == PL_CLIMBER ) {
			// the patch stands upright, its top away from the wall
			float r = vPlLook.z * 6.2831853, cr = cos( r ), sr = sin( r );
			turn = mat3( vec3( 0.0, 1.0, 0.0 ), vec3( sn, 0.0, cs ), vec3( cs, 0.0, - sn ) ) * mat3( cr, 0.0, - sr, 0.0, 1.0, 0.0, sr, 0.0, cr );
		}
		plL = turn * P;
		if ( pl.kind == PL_HEDGE ) {
			vec2 along = ( pl.at.xz + plL.xz ) * 1.9;
			plL *= vec3( 1.0 ) + vec3( 0.045, 0.030, 0.045 ) * vec3( abs( sn ), 1.0, abs( cs ) ) * ( sin( along.x + 1.7 * sin( along.y ) ) + 0.6 * sin( along.y * 2.3 + along.x * 1.4 ) );
		}
		objectNormal = turn * normal;
		vPlVis = vec4( turn * ( color.xyz * 2.0 - 1.0 ), color.w );
		vec2 push = windAt( pl.at.xz + plL.xz );
		float flex = _data.y * ( pl.kind == PL_HEDGE || pl.kind == PL_CLIMBER ? 0.25 : 1.0 );
		float beat = uWindTime * ( 1.4 + 0.8 * _data.z ) + ( _data.z + vPlLook.z ) * 31.0;
		plL.xz += push * ( 0.16 * flex * pl.size.y );
		plL += vec3( 0.022 * sin( beat ), 0.012 * sin( beat * 1.31 + 1.7 ), 0.022 * cos( beat * 0.83 ) ) * ( flex * uWindStrength );
		if ( twig ) plL += objectNormal * ( sin( uWindTime * 5.7 + dot( plL, vec3( 13.0, 9.0, 11.0 ) ) ) * 0.006 * uWindStrength );
		vec4 k = uPlKind[ pl.kind ];
		if ( twig ) vPlUV = vec4( uv + vec2( mod( k.z, 2.0 ), floor( k.z * 0.5 ) ) * 0.5, 0.0, _data.w );
		else if ( part > 0.5 ) vPlUV = vec4( uv + vec2( k.w * step( abs( part - 0.75 ), 0.04 ) * 0.125, 0.0 ), 1.0, _data.w );
		else vPlUV = vec4( uv * 32.0 + vPlLook.z * vec2( 3.0, 0.0 ), 2.0, _data.w );
	}
#endif
	vec3 plW = pl.at + plL;
	float plPast = 0.0;
	if ( pl.kind == PL_HEDGE ) {
		// out of the hedge towards the sun: through its side or its top. It has no ends: the next piece goes on.
		vec2 across = vec2( sin( pl.yaw ), cos( pl.yaw ) );
		float s = dot( uSun.xz, across ), z = dot( plL.xz, across );
		plPast = min( ( 0.5 * pl.size.z + 0.08 - z * sign( s ) ) / max( abs( s ), 1e-3 ), ( pl.size.y + 0.08 - plL.y ) / max( uSun.y, 1e-3 ) );
	} else if ( pl.kind < PL_COVER ) {
		plPast = 0.5 * pl.size.y * uSun.y + 0.12 - dot( plL, uSun );
	}
	vPlFoot = vec4( plL, clamp( plPast, 0.0, 4.0 ) );
`;

const LEAF_LIGHT = /* glsl */ `
void RE_Direct_Plant( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	#ifdef LC_LIT
		lcP = plTrue;
	#endif
	IncidentLight light = directLight;
	light.color *= plLight( directLight.direction * mat3( viewMatrix ) );
	float c = dot( geometryNormal, light.direction );
	const float WRAP = 0.42;
	float front = saturate( ( c + WRAP ) / ( ( 1.0 + WRAP ) * ( 1.0 + WRAP ) ) );
	float back = saturate( ( WRAP - c ) / ( ( 1.0 + WRAP ) * ( 1.0 + WRAP ) ) );
	float against = pow3( saturate( - dot( geometryViewDir, light.direction ) ) );
	vec3 leaf = BRDF_Lambert( material.diffuseContribution );
	vec3 thin = leaf * mix( vec3( 0.75 ), vec3( 1.12, 1.06, 0.50 ), plGreen ) * plThrough;
	reflectedLight.directDiffuse += light.color * ( leaf * front + thin * back * ( 0.7 + 1.2 * against ) );
	reflectedLight.directDiffuse += directLight.color * leaf * vec3( 0.75, 0.95, 0.35 ) * ( 0.10 * plVis.w );
	vec3 facing = dot( geometryNormal, geometryViewDir ) < 0.0 ? - geometryNormal : geometryNormal;
	facing = normalize( facing + geometryViewDir * 0.6 );
	reflectedLight.directSpecular += light.color * ( 0.5 * saturate( dot( facing, light.direction ) ) ) * BRDF_GGX( light.direction, geometryViewDir, facing, material );
}
#undef RE_Direct
#define RE_Direct RE_Direct_Plant
`;

const FRAGMENT_PARS = /* glsl */ `
uniform vec3 uSun;
uniform mediump sampler2DArray uPlColor;
uniform mediump sampler2DArray uPlData;
${VARYINGS}
vec4 plVis;
float plThrough;
float plFleck;
float plGreen;
vec3 plTrue;
float plNoise( vec2 p ) { return fract( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ) ); }
float plLight( vec3 l ) {
	float t = saturate( plVis.w + dot( plVis.xyz, l ) );
	#ifdef PL_FAR
		return t;
	#else
		return saturate( ( t * 1.12 - 0.04 - plFleck ) * 2.2 + 0.5 );
	#endif
}
${LEAF_LIGHT}
`;

const FRAGMENT_COLOR = /* glsl */ `
	{
		float f = float( ( vPlWord >> 18 ) & 63u ) / 63.0;
		if ( f < 0.99 ) {
			float n = plNoise( gl_FragCoord.xy );
			if ( ( vPlWord & ( 1u << 24 ) ) != 0u ? n < f : n >= f ) discard;
		}
	}
	vec4 plC = texture( uPlColor, vPlUV.xyz );
	vec4 plD = texture( uPlData, vPlUV.xyz );
	#ifdef ALPHA_TO_COVERAGE
		diffuseColor.a = saturate( ( plC.a - 0.5 ) / max( fwidth( plC.a ), 1e-3 ) + 0.5 );
		if ( diffuseColor.a < 0.03 ) discard;
	#else
		if ( plC.a < 0.45 ) discard;
		diffuseColor.a = 1.0;
	#endif
	vec2 plBump = ( plD.xy * 2.0 - 1.0 ) * vec2( 1.0, - 1.0 );
	plThrough = plD.w * 1.1;
	plFleck = 0.5;
	float plShade = mix( 0.35, 1.0, plD.z ) * ( 0.86 + 0.28 * vPlUV.w );
	#ifdef PL_FAR
		{
			vec3 n = vPlRight * ( plD.x * 2.0 - 1.0 ) + vec3( 0.0, plD.y * 2.0 - 1.0, 0.0 );
			n += vPlToward * sqrt( max( 0.05, 1.0 - dot( n, n ) ) );
			plVis = vec4( n * 0.34, 0.30 + 0.30 * plD.z );
		}
	#else
		plVis = vPlVis;
		{
			// gaps between the leaves, projected along the sun's rays
			vec3 ax = normalize( vec3( uSun.z + 1e-4, 0.0, - uSun.x ) );
			vec2 q = vec2( dot( vPlFoot.xyz, ax ), dot( vPlFoot.xyz, cross( uSun, ax ) ) );
			float a = textureLod( uPlColor, vec3( q * 0.9 + vPlLook.xy, 0.0 ), 5.0 ).a;
			plFleck = mix( 0.5, a, 0.8 * smoothstep( 0.0, 0.3, uSun.y ) ) +   // a light on the horizon would draw them out into bands
				 ( vPlUV.w - 0.5 ) * 0.2;
		}
	#endif
	float plPetal = smoothstep( 0.16, 0.38, min( plC.r, min( plC.g, plC.b ) ) );
	#ifdef PL_FAR
		if ( vPlLook.w * plPetal > 0.3 ) discard;
	#endif
	plGreen = saturate( ( plC.g - plC.r ) * 4.0 / max( plC.g, 1e-3 ) ) * ( 1.0 - plPetal );
	vec3 plLeaf = mix( vec3( dot( plC.rgb, vec3( 0.2126, 0.7152, 0.0722 ) ) ), plC.rgb, 0.86 ) * vec3( 0.95, 0.90, 0.95 ) * vPlTone;
	plLeaf *= vec3( 1.0 + 0.14 * vPlLook.y, 1.0 + 0.03 * vPlLook.y, 1.0 - 0.14 * vPlLook.y ) * ( 1.0 + 0.14 * vPlLook.x );
	diffuseColor.rgb = mix( plLeaf, plC.rgb * vPlPetal, plPetal ) * plShade;
`;

const FRAGMENT_NORMAL = /* glsl */ `
	float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;
#ifdef PL_FAR
	vec3 normal = normalize( mat3( viewMatrix ) * ( plVis.xyz + vec3( 0.0, 0.08, 0.0 ) ) );
	vec3 nonPerturbedNormal = normal;
#else
	vec3 normal = normalize( vNormal );
	vec3 nonPerturbedNormal = normal;
	{
		vec3 q0 = dFdx( - vViewPosition ), q1 = dFdy( - vViewPosition );
		vec2 s0 = dFdx( vPlUV.xy ), s1 = dFdy( vPlUV.xy );
		vec3 a = cross( q1, normal ), b = cross( normal, q0 );
		vec3 T = a * s0.x + b * s1.x, B = a * s0.y + b * s1.y;
		T *= inversesqrt( max( dot( T, T ), 1e-12 ) );
		B *= inversesqrt( max( dot( B, B ), 1e-12 ) );
		normal = normalize( normal + ( T * plBump.x + B * plBump.y ) * 0.85 );
	}
#endif
`;

const FRAGMENT_SKY = /* glsl */ `
	{
		float sky = saturate( plVis.w + 0.5 * dot( plVis.xyz, normal * mat3( viewMatrix ) ) );
		sky = mix( sky, 1.0, 0.16 );
		// the sky shines through a leaf as well: what makes a hedge in the shade green and not black
		irradiance *= mix( vec3( 0.80, 1.0, 0.62 ), vec3( 1.0 ), sky ) * sky * ( vec3( 1.0 ) + vec3( 0.85, 0.95, 0.40 ) * plThrough * plGreen ) * ( 0.80 + 0.55 * vPlUV.w );
		plVis.w = sky;
	}
`;

/** The light's own chunk, with the shadow looked up outside the plant's own shadow card. */
function lightsBegin(): string {
  const text = ShaderChunk.lights_fragment_begin;
  const call = 'lcBegin( - vViewPosition, nonPerturbedNormal );';
  if (!text.includes(call)) return `#include <lights_fragment_begin>\n${FRAGMENT_SKY}`;
  return `${text.replace(call, () => `${call}
	plTrue = lcP;
	lcP += uSun * vPlFoot.w;
	lcF.r += uSun.y * vPlFoot.w;`)}\n${FRAGMENT_SKY}`;
}

function leafy(uniforms: PlantUniforms, smooth: boolean, far: boolean): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ roughness: 0.62, metalness: 0, side: DoubleSide });
  m.name = far ? 'plants:pictures' : 'plants:models';
  m.alphaToCoverage = smooth;
  m.forceSinglePass = true;
  if (far) m.defines = { ...m.defines, PL_FAR: '' };
  m.onBeforeCompile = (shader: WebGLProgramParametersWithUniforms) => {
    Object.assign(shader.uniforms, uniforms, windUniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <clipping_planes_pars_vertex>', `#include <clipping_planes_pars_vertex>\n${VERTEX_PARS}`)
      .replace('#include <beginnormal_vertex>', VERTEX_MAIN)
      .replace('#include <begin_vertex>', 'vec3 transformed = plW;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <clipping_planes_pars_fragment>', `#include <clipping_planes_pars_fragment>\n${FRAGMENT_PARS}`)
      .replace('#include <map_fragment>', FRAGMENT_COLOR)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = roughness;')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n\tmaterial.specularF90 = 0.22;')
      .replace('#include <normal_fragment_begin>', FRAGMENT_NORMAL)
      .replace('#include <lights_fragment_begin>', lightsBegin())
      .replace('#include <lights_fragment_maps>', '#include <lights_fragment_maps>\n\t#if defined( RE_IndirectSpecular )\n\tradiance *= plVis.w * 0.4;\n\t#endif');
  };
  m.customProgramCacheKey = () => `plants-${far ? 'far' : 'near'}`;
  return m;
}

function shadowCards(uniforms: PlantUniforms): ShaderMaterial {
  return new ShaderMaterial({
    name: 'plants:shadows',
    side: DoubleSide,
    blending: NoBlending,
    uniforms: uniforms as unknown as Record<string, { value: unknown }>,
    vertexShader: /* glsl */ `
#include <common>
${PLANT_GLSL}
varying vec3 vCard;            // uv, 1 = a picture
void main() {
	Plant pl = plRead( aTree );
	vec3 l = normalize( vec3( viewMatrix[ 0 ][ 2 ], viewMatrix[ 1 ][ 2 ], viewMatrix[ 2 ][ 2 ] ) );
	vec3 p;
	if ( pl.kind == PL_HEDGE ) {
		vec3 along = vec3( cos( pl.yaw ), 0.0, - sin( pl.yaw ) ), across = vec3( - along.z, 0.0, along.x );
		p = along * ( position.x * 0.5 * pl.size.x ) + ( position.z < 0.5 ? vec3( 0.0, position.y * pl.size.y, 0.0 ) : vec3( 0.0, pl.size.y - 0.04, 0.0 ) + across * ( ( position.y - 0.5 ) * pl.size.z * 0.94 ) );
		vCard = vec3( 0.0 );
	} else {
		vec4 at = uPlFarAt[ pl.kind ], size = uPlFarSize[ pl.kind ];
		float flatL = max( length( l.xz ), 1e-3 );
		vec3 right = vec3( l.z, 0.0, - l.x ) / flatL, up = cross( l, right );
		// the plant as an upright egg: how high its outline is, seen from the sun
		float tall = 0.5 * pl.size.y, half_ = length( vec2( tall * flatL, 0.5 * pl.size.x * l.y ) );
		float w = size.x * pl.scale.x, h = half_ * size.y * uPlKind[ pl.kind ].x;
		p = vec3( 0.0, tall, 0.0 ) + right * ( position.x * w ) + up * ( position.y * 2.0 * h - half_ );
		if ( position.z > 0.5 ) p = vec3( 0.0 );
		vCard = vec3( at.x + ( 0.5 + 0.5 * position.x ) * at.z, at.y + ( 1.0 - position.y ) * at.w, 1.0 );
	}
	gl_Position = projectionMatrix * viewMatrix * vec4( pl.at + p, 1.0 );
}`,
    fragmentShader: /* glsl */ `
uniform mediump sampler2DArray uPlColor;
varying vec3 vCard;
void main() {
	if ( vCard.z > 0.5 && texture( uPlColor, vec3( vCard.xy, 1.0 ) ).a < 0.5 ) discard;
	gl_FragColor = vec4( 1.0 );
}`,
  });
}

/** What the ground makes of its bark (LOOKS in ground/surfaces.ts), and the mean of the picture itself, linear. */
const BARK = '0.09, 0.063, 0.041';
const BARK_MEAN = '0.0725, 0.0353, 0.0090';

/** Bark under the plants: a sheet just above the ground, its edge broken up by the chips themselves. */
function bark(uniforms: PlantUniforms, picture: { value: CompressedTexture | null }): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ roughness: 0.95, metalness: 0, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 });
  m.name = 'plants:bark';
  m.onBeforeCompile = (shader: WebGLProgramParametersWithUniforms) => {
    Object.assign(shader.uniforms, { uPlBark: picture, uPlColor: uniforms.uPlColor, uPlEdge: uniforms.uPlEdge });
    shader.vertexShader = shader.vertexShader
      .replace('#include <clipping_planes_pars_vertex>', '#include <clipping_planes_pars_vertex>\nattribute vec4 aBark;\nvarying vec4 vBark;\nvarying vec2 vBarkUV;')
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = vec3( 0.0, 1.0, 0.0 );\nvBark = aBark;\nvBarkUV = position.xz;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>\nuniform mediump sampler2D uPlBark;\nuniform mediump sampler2DArray uPlColor;\nuniform vec3 uPlEdge;\nvarying vec4 vBark;        // share, green, shade\nvarying vec2 vBarkUV;')
      .replace('#include <map_fragment>', /* glsl */ `
	{
		vec4 chips = texture( uPlBark, vBarkUV * 0.5 );
		float rough_ = texture( uPlBark, vBarkUV.yx * 0.171 + 0.3 ).a;
		float away = length( vViewPosition );
		diffuseColor.a = smoothstep( 0.44, 0.60, vBark.x + ( chips.a - 0.218 ) * 1.5 + ( rough_ - 0.218 ) * 1.5 ) * ( 1.0 - smoothstep( 0.8, 1.0, away / uPlEdge.y ) );
		if ( diffuseColor.a < 0.01 ) discard;
		vec3 c = vec3( ${BARK} ) * mix( vec3( dot( chips.rgb, vec3( 0.2126, 0.7152, 0.0722 ) ) / 0.0413 ), chips.rgb / vec3( ${BARK_MEAN} ), 0.6 ) * ( 0.72 + 0.28 * rough_ / 0.218 );
		// low cover too far away to be drawn: its color, with its own light and dark
		float green = vBark.y * smoothstep( uPlEdge.x * 0.9, uPlEdge.x * 1.2, away );
		if ( green > 0.0 ) {
			vec3 leaves = texture( uPlColor, vec3( vBarkUV * 0.83, 2.0 ) ).rgb * vec3( 0.95, 0.90, 0.90 );
			c = mix( c, leaves * ( 0.5 + 0.3 * rough_ / 0.218 ), smoothstep( 0.35, 0.6, green + ( rough_ - 0.218 ) * 2.0 ) );
		}
		diffuseColor.rgb = c * ( 1.0 - 0.55 * vBark.z );
	}`);
  };
  m.customProgramCacheKey = () => 'plants-bark';
  return m;
}

export interface PlantMaterials {
  models: MeshStandardMaterial;
  pictures: MeshStandardMaterial;
  shadows: ShaderMaterial;
  bark: MeshStandardMaterial;
  dispose(): void;
}

export function createPlantMaterials(uniforms: PlantUniforms, barkPicture: { value: CompressedTexture | null }, smooth: boolean): PlantMaterials {
  const all = { models: leafy(uniforms, smooth, false), pictures: leafy(uniforms, smooth, true), shadows: shadowCards(uniforms), bark: bark(uniforms, barkPicture) };
  return { ...all, dispose: () => Object.values(all).forEach((m) => m.dispose()) };
}
