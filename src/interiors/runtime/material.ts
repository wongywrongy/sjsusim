/**
 * The one material of all interiors. A vertex carries a colour and the number of a surface; the surface table (kit.json)
 * says which picture lies over the colour, how large it is, how glossy, how rough to the touch, and whether it glows.
 * So a zone draws in two calls, one for what is solid and one for glass, and all furniture in two more.
 *
 * Light: the sun and its shadows come from whoever lights the campus. Everything else indoors comes from the light field
 * (light/field.ts) instead of the sky: two 3D textures, lamps and daylight, read half a step off the surface. The floor
 * can also mirror the room (mirror.ts). Works with three's own shaders and with the Light track's changed ones.
 */
import {
  type Color, CustomBlending, Data3DTexture, DataArrayTexture, DataTexture, DoubleSide, FloatType, HalfFloatType, LinearFilter, Matrix4, MeshStandardMaterial, NearestFilter, OneFactor,
  OneMinusSrcAlphaFactor, RGBAFormat, RepeatWrapping, SRGBColorSpace, type Texture, UnsignedByteType, Vector2, Vector3, Vector4, type WebGLProgramParametersWithUniforms,
} from 'three';
import type { LightField } from '../light/field';
import type { SurfaceTable } from '../types';

export const MAX_ZONES = 18;

export interface InteriorLook {
  /** Fine relief and slow tone changes. Off on phones. */
  detail: boolean;
  /** The floor mirrors the room. */
  mirror: boolean;
  /** The building's kit has pictures of its own: decals, small things that fade out, baked light. */
  own?: boolean;
}

/** Baked light of one zone, on the second UV set: maps.ts. */
export interface ZoneMaps {
  /** Lamps, sRGB-free square root of colour over `scale`. */
  lamps: Texture;
  /** r: daylight, the same way; g: how open the place is, 0 to 1. */
  day: Texture;
  scale: [lamps: number, day: number];
}

/** With `own`, a piece's colour carries its zone and the distance from which it is gone: zone + HIDE * metres. */
export const HIDE = 32;

/** Shared by every material of one building. Change the values, never the objects. */
export function interiorUniforms(surfaces: SurfaceTable, pictures: Texture) {
  return {
    iSurf: { value: surfaceTexture(surfaces) },
    iTex: { value: pictures },
    iLampT: { value: emptyVolume() as Data3DTexture },
    iDayT: { value: emptyVolume() as Data3DTexture },
    iAtlas: { value: new Vector3(1, 1, 1) },
    iVol: { value: Array.from({ length: MAX_ZONES * 3 }, () => new Vector4(0, 0, 0, 1)) },
    /** Colour times strength of the lamps, and of the sky seen through the windows. */
    iLampC: { value: new Vector3(1, 0.93, 0.82) },
    iDayC: { value: new Vector3() },
    /** How bright glowing things look: lamps and screens, skylight wells. */
    iGlow: { value: new Vector2(1, 1) },
    /** World to the building's axes: X = u, Y = height, Z = -v. */
    iGrid: { value: new Matrix4() },
    iMirror: { value: null as Texture | null },
    /** Height of the mirrored floor, how strong, 1 / drawing buffer size. */
    iMirrorA: { value: new Vector4(0, 0, 1, 1) },
    /** How open the floor is, and whether there is one: touch.ts. One layer per floor height. */
    iTouch: { value: emptyLayers() as DataArrayTexture },
    /** Lower corner u, v; one over the size in metres. */
    iTouchA: { value: new Vector4(0, 0, 1, 1) },
    /** Floor heights of the levels, lowest first; unused ones are very high. */
    iLevels: { value: new Vector4(1e4, 1e4, 1e4, 1e4) },
  };
}
export type InteriorUniforms = ReturnType<typeof interiorUniforms>;

function surfaceTexture(t: SurfaceTable): DataTexture {
  const n = t.rows.length;
  const a = new Float32Array(128 * 2 * 4);
  t.rows.forEach((r, i) => {
    if (i >= 128 || r.length < 8) throw new Error(`surface ${t.names[i] ?? i}: the table holds 128 rows of 8 numbers`);
    for (let k = 0; k < 4; k++) {
      a[i * 4 + k] = r[k]!;
      a[(128 + i) * 4 + k] = r[k + 4]!;
    }
  });
  if (!n) throw new Error('kit.json has no surfaces');
  const tex = new DataTexture(a, 128, 2, RGBAFormat, FloatType);
  tex.minFilter = tex.magFilter = NearestFilter;
  tex.needsUpdate = true;
  return tex;
}

function emptyVolume(): Data3DTexture {
  const t = new Data3DTexture(new Uint16Array(4), 1, 1, 1);
  t.format = RGBAFormat;
  t.type = HalfFloatType;
  t.needsUpdate = true;
  return t;
}

function emptyLayers(): DataArrayTexture {
  const t = new DataArrayTexture(new Uint8Array([255, 0, 255, 255]), 1, 1, 1);
  t.needsUpdate = true;
  return t;
}

/** Stands in until the pictures have arrived: every layer an even middle tone. */
export function plainPictures(layers: number): DataArrayTexture {
  const px = new Uint8Array(4 * layers);
  for (let i = 0; i < layers; i++) px.set([188, 188, 188, 128], i * 4);
  const t = new DataArrayTexture(px, 1, 1, layers);
  t.format = RGBAFormat;
  t.type = UnsignedByteType;
  t.colorSpace = SRGBColorSpace;
  t.wrapS = t.wrapT = RepeatWrapping;
  t.needsUpdate = true;
  return t;
}

export function applyField(u: InteriorUniforms, f: LightField, zones: string[]): void {
  const make = (data: Uint16Array) => {
    const t = new Data3DTexture(data as unknown as Uint16Array<ArrayBuffer>, ...f.size);
    t.format = RGBAFormat;
    t.type = HalfFloatType;
    t.minFilter = t.magFilter = LinearFilter;
    t.needsUpdate = true;
    return t;
  };
  u.iLampT.value.dispose();
  u.iDayT.value.dispose();
  u.iLampT.value = make(f.lamps);
  u.iDayT.value = make(f.day);
  u.iAtlas.value.set(1 / f.size[0], 1 / f.size[1], 1 / f.size[2]);
  zones.forEach((id, i) => {
    const v = f.volumes.find((o) => o.zone === id);
    if (!v || i >= MAX_ZONES) return;
    u.iVol.value[i * 3]!.set(v.min[0], v.min[1], v.min[2], v.layer);
    u.iVol.value[i * 3 + 1]!.set(1 / v.cell[0], 1 / v.cell[1], 1 / v.cell[2], v.n[2]);
    u.iVol.value[i * 3 + 2]!.set(v.n[0], v.n[1], Math.min(v.cell[0], v.cell[1]) * 0.5, 0);
  });
}

const VERTEX_PARS = /* glsl */ `
attribute vec4 iTint;
attribute vec2 iUv;
uniform highp sampler2D iSurf;
uniform highp mat4 iGrid;
uniform float iZone;
varying vec3 vI;
varying vec3 vItint;
varying vec2 vIuv;
flat varying vec4 vIs0;
flat varying vec4 vIs1;
flat varying float vIzone;
#ifdef I_MAP
attribute vec2 iUv1;
varying vec2 vIuv1;
#endif
`;

const VERTEX = /* glsl */ `
#include <begin_vertex>
{
	int s = int( iTint.a * 255.0 + 0.5 );
	bool paint = s > 127;
	s = s & 127;
	vIs0 = texelFetch( iSurf, ivec2( s, 0 ), 0 );
	vIs1 = texelFetch( iSurf, ivec2( s, 1 ), 0 );
	vItint = iTint.rgb * iTint.rgb;
	vIzone = iZone;
	vec4 p = vec4( transformed, 1.0 );
	#ifdef USE_BATCHING_COLOR
		vec4 c = getBatchingColor( getIndirectIndex( gl_DrawID ) );
		if ( paint ) vItint *= c.rgb;
		vIzone = c.a;
		#ifdef I_FADE
			// Small things shrink to nothing over the last fifth of the distance they are drawn at: no pop, no dots.
			float hide = floor( c.a / 32.0 );
			vIzone = c.a - 32.0 * hide;
			#ifdef USE_BATCHING
				if ( hide > 0.0 ) {
					vec4 o = modelViewMatrix * batchingMatrix * vec4( 0.0, 0.0, 0.0, 1.0 );
					transformed *= smoothstep( 0.0, 1.0, ( hide - length( o.xyz ) ) / ( 0.2 * hide ) );
					p = vec4( transformed, 1.0 );
				}
			#endif
		#endif
	#endif
	#ifdef I_MAP
		vIuv1 = iUv1;
	#endif
	#ifdef USE_BATCHING
		p = batchingMatrix * p;
	#endif
	vIuv = iUv / ( 512.0 * vIs0.y );
	vI = ( iGrid * ( modelMatrix * p ) ).xyz;
}
`;

/** A decal lies a hair above what it marks: pulled towards the eye instead of lifted, so it neither flickers nor floats. */
const DECAL = /* glsl */ `
#include <project_vertex>
if ( vIs1.z < 0.0 ) gl_Position = projectionMatrix * vec4( mvPosition.xyz * 0.9975, 1.0 );
`;

const FRAGMENT_PARS = /* glsl */ `
#ifdef I_MAP
varying vec2 vIuv1;
uniform sampler2D iMapA;
uniform sampler2D iMapB;
uniform vec2 iMapS;
#endif
uniform mediump sampler2DArray iTex;
uniform highp sampler3D iLampT;
uniform highp sampler3D iDayT;
uniform vec3 iAtlas;
uniform vec4 iVol[ ${MAX_ZONES * 3} ];
uniform vec3 iLampC;
uniform vec3 iDayC;
uniform vec2 iGlow;
uniform highp mat4 iGrid;
uniform mediump sampler2DArray iTouch;
uniform vec4 iTouchA;
uniform vec4 iLevels;
#ifdef I_MIRROR
uniform sampler2D iMirror;
uniform vec4 iMirrorA;
#endif
varying vec3 vI;
varying vec3 vItint;
varying vec2 vIuv;
flat varying vec4 vIs0;
flat varying vec4 vIs1;
flat varying float vIzone;
vec4 iPic;
vec3 iN;      // surface normal in grid axes u, v, height
vec4 iLampS;
vec4 iDayS;

/** Light on a surface that faces n, from a vector of light and its total (Geomerics' non-linear reconstruction). */
float iOn( vec4 s, vec3 n ) {
	float len = length( s.xyz );
	float k = min( len / max( s.w, 1e-5 ), 0.98 );
	float q = 0.5 + 0.5 * dot( n, s.xyz ) / max( len, 1e-5 );
	float a = ( 1.0 - k ) / ( 1.0 + k );
	return 0.25 * s.w * ( a + ( 1.0 - a ) * ( 2.0 + 2.0 * k ) * pow( max( q, 1e-4 ), 1.0 + 2.0 * k ) );
}
/** Light coming from a direction, blurred as a surface of this roughness blurs it. */
float iFrom( vec4 s, vec3 r, float rough ) {
	float len = length( s.xyz );
	float k = min( len / max( s.w, 1e-5 ), 0.98 );
	float q = 0.5 + 0.5 * dot( r, s.xyz ) / max( len, 1e-5 );
	float p = 1.0 + 2.0 * k + 14.0 * k * k * ( 1.0 - rough ) * ( 1.0 - rough );
	float a = ( 1.0 - k ) / ( 1.0 + k );
	return 0.0796 * s.w * ( a + ( 1.0 - a ) * ( p + 1.0 ) * pow( max( q, 1e-4 ), p ) );
}
void iRead( vec3 p, vec3 n ) {
	int z = int( vIzone + 0.5 ) * 3;
	vec4 a = iVol[ z ];
	vec4 b = iVol[ z + 1 ];
	vec4 c = iVol[ z + 2 ];
	vec3 g = clamp( ( p + n * c.z - a.xyz ) * b.xyz, vec3( 0.5 ), vec3( c.xy, b.w ) - 0.5 );
	vec3 t = vec3( g.xy, g.z + a.w ) * iAtlas;
	iLampS = texture( iLampT, t );
	iDayS = texture( iDayT, t );
}
/** Corners and the undersides of furniture: how much light gets in there. */
float iCorner( vec3 p, vec3 n ) {
	int l = p.z > iLevels.w - 0.3 ? 3 : p.z > iLevels.z - 0.3 ? 2 : p.z > iLevels.y - 0.3 ? 1 : 0;
	float up = p.z - iLevels[ l ];
	vec2 uv = ( p.xy + n.xy * 0.10 - iTouchA.xy ) * iTouchA.zw;
	vec2 t = texture( iTouch, vec3( uv, float( l ) ) ).rg;
	float low = exp( - max( up, 0.0 ) * 5.0 );
	float floorPart = mix( 1.0, t.r, low * step( 0.3, n.z ) );
	float wallPart = 1.0 - 0.42 * t.g * exp( - max( up, 0.0 ) * 7.0 ) * ( 1.0 - abs( n.z ) );
	return floorPart * wallPart;
}
`;

const ALBEDO = /* glsl */ `
iPic = texture( iTex, vec3( vIuv, vIs0.x ) );
diffuseColor.rgb = vItint * iPic.rgb * 2.0;
#ifdef I_DETAIL
if ( vIs1.w > 0.0 ) {
	vec2 q = vI.xz * 0.13 + vI.y * vec2( 0.09, 0.17 );
	float d = texture( iTex, vec3( q, 0.0 ) ).a + texture( iTex, vec3( q * 3.7 + 0.31, 0.0 ) ).a - 1.0;
	diffuseColor.rgb *= 1.0 + d * vIs1.w * 2.2;
}
#endif
`;

const RELIEF = /* glsl */ `
#include <normal_fragment_maps>
#ifdef I_DETAIL
if ( vIs1.x > 0.0 ) {
	float hx = texture( iTex, vec3( vIuv + dFdx( vIuv ), vIs0.x ) ).a - iPic.a;
	float hy = texture( iTex, vec3( vIuv + dFdy( vIuv ), vIs0.x ) ).a - iPic.a;
	vec3 sx = dFdx( - vViewPosition );
	vec3 sy = dFdy( - vViewPosition );
	vec3 r1 = cross( sy, normal );
	vec3 r2 = cross( normal, sx );
	float det = dot( sx, r1 );
	float m = vIs1.x * 0.012;
	normal = normalize( abs( det ) * normal - sign( det ) * m * ( hx * r1 + hy * r2 ) );
}
#endif
`;

const LIGHT = /* glsl */ `
#define lcLampLight( a, b ) false
#include <lights_fragment_begin>
#undef lcLampLight
vec3 iP = vec3( vI.x, - vI.z, vI.y );
vec3 iW = mat3( iGrid ) * ( nonPerturbedNormal * mat3( viewMatrix ) );
vec3 iNg = vec3( iW.x, - iW.z, iW.y );
iW = mat3( iGrid ) * ( geometryNormal * mat3( viewMatrix ) );
iN = vec3( iW.x, - iW.z, iW.y );
iRead( iP, iNg );
float iOpen = iCorner( iP, iNg );
irradiance = ( iLampC * iOn( iLampS, iN ) + iDayC * iOn( iDayS, iN ) ) * iOpen;
#ifdef I_MAP
if ( vIuv1.x > 0.0005 ) { // baked: the relief still turns the light a little
	vec3 la = texture( iMapA, vIuv1 ).rgb;
	vec2 lb = texture( iMapB, vIuv1 ).rg;
	float ra = clamp( iOn( iLampS, iN ) / max( iOn( iLampS, iNg ), 1e-4 ), 0.4, 1.8 );
	float rb = clamp( iOn( iDayS, iN ) / max( iOn( iDayS, iNg ), 1e-4 ), 0.4, 1.8 );
	irradiance = iLampC * la * la * ( iMapS.x * ra ) + iDayC * ( lb.r * lb.r * iMapS.y * rb );
	iOpen = lb.g;
}
#endif
#ifdef LC_LIT
irradiance *= lcOcc;
#endif
`;

const REFLECT = /* glsl */ `
vec3 iRw = reflect( - geometryViewDir, geometryNormal );
iRw = normalize( mix( iRw, geometryNormal, pow4( material.roughness ) ) );
iW = mat3( iGrid ) * ( iRw * mat3( viewMatrix ) );
vec3 iR = vec3( iW.x, - iW.z, iW.y );
radiance = ( iLampC * iFrom( iLampS, iR, material.roughness ) + iDayC * iFrom( iDayS, iR, material.roughness ) ) * iOpen;
#ifdef I_GLASS
radiance = min( radiance, 0.5 * iDayC + 0.4 * iLampC ); // a pane right beside a window mirrors it no brighter than it is
#endif
#ifdef I_MIRROR
{
	float on = iMirrorA.y * smoothstep( 0.03, 0.01, abs( vI.y - iMirrorA.x ) ) * smoothstep( 0.55, 0.3, material.roughness );
	if ( on > 0.0 ) {
		vec2 s = gl_FragCoord.xy * iMirrorA.zw + geometryNormal.xy * 0.0;
		vec2 bump = ( geometryNormal - nonPerturbedNormal ).xy * 0.05;
		vec3 m = textureLod( iMirror, s + bump, 1.0 + 5.0 * material.roughness ).rgb;
		radiance = mix( radiance, m, on );
	}
}
#endif
`;

const GLOW = /* glsl */ `
totalEmissiveRadiance = diffuseColor.rgb * ( vIs1.y > 0.0 ? vIs1.y * iGlow.x : 0.0 );
if ( vIs1.y < 0.0 ) totalEmissiveRadiance = diffuseColor.rgb * iDayC * ( - vIs1.y * iGlow.y );
`;

const GLASS_OUT = /* glsl */ `
float iFacing = 1.0 - saturate( abs( dot( geometryNormal, geometryViewDir ) ) );
float iEdge = iFacing * iFacing * iFacing * iFacing * iFacing;
float iA = mix( vIs1.z, 1.0, 0.55 * iEdge );
#ifdef I_OWN
if ( vIs1.z < 0.0 ) {
	iA = iPic.a;
	iEdge = 0.0;
	totalSpecular *= iA * step( roughnessFactor, 0.3 );
}
#endif
gl_FragColor = vec4( ( totalDiffuse + totalEmissiveRadiance ) * iA + totalSpecular * ( 1.0 + 6.0 * iEdge ), iA );
`;

/** One material per zone, all with the same program. `zone`: index into the volumes; the furniture reads its own. */
export function interiorMaterial(shared: InteriorUniforms, zone: number, glass: boolean, look: InteriorLook, more: { fade?: boolean; maps?: ZoneMaps | undefined } = {}): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ roughness: 1, metalness: 0 });
  m.name = `interior ${glass ? 'glass' : 'solid'} ${zone}`;
  m.fog = false;
  if (glass) {
    m.transparent = true;
    m.depthWrite = false;
    m.premultipliedAlpha = true;
    m.side = DoubleSide;
    m.forceSinglePass = true;
    m.blending = CustomBlending;
    m.blendSrc = OneFactor;
    m.blendDst = OneMinusSrcAlphaFactor;
  }
  const defines: Record<string, string> = {};
  if (look.detail) defines.I_DETAIL = '';
  if (look.mirror && !glass) defines.I_MIRROR = '';
  if (glass) defines.I_GLASS = '';
  if (look.own) defines.I_OWN = '';
  if (look.own && more.fade) defines.I_FADE = '';
  if (more.maps) defines.I_MAP = '';
  m.defines = { ...m.defines, ...defines };
  m.customProgramCacheKey = () => `interior:${glass ? 'g' : 's'}:${Object.keys(defines).join()}`;
  const own: Record<string, { value: unknown }> = { iZone: { value: zone } };
  if (more.maps) Object.assign(own, { iMapA: { value: more.maps.lamps }, iMapB: { value: more.maps.day }, iMapS: { value: new Vector2(...more.maps.scale) } });
  m.onBeforeCompile = (shader: WebGLProgramParametersWithUniforms) => {
    Object.assign(shader.uniforms, shared, own);
    const put = (kind: 'vertexShader' | 'fragmentShader', chunk: string, code: string) => {
      const at = `#include <${chunk}>`;
      if (!shader[kind].includes(at)) throw new Error(`interior material: three.js no longer has ${chunk}`);
      shader[kind] = shader[kind].replace(at, code);
    };
    put('vertexShader', 'common', `#include <common>\n${VERTEX_PARS}`);
    put('vertexShader', 'color_vertex', '');
    put('vertexShader', 'begin_vertex', VERTEX);
    if (look.own && glass) put('vertexShader', 'project_vertex', DECAL);
    put('fragmentShader', 'common', `#include <common>\n${FRAGMENT_PARS}`);
    put('fragmentShader', 'color_fragment', ALBEDO);
    put('fragmentShader', 'roughnessmap_fragment', 'float roughnessFactor = vIs0.z;');
    put('fragmentShader', 'metalnessmap_fragment', 'float metalnessFactor = vIs0.w;');
    put('fragmentShader', 'normal_fragment_maps', RELIEF);
    put('fragmentShader', 'emissivemap_fragment', GLOW);
    put('fragmentShader', 'lights_fragment_begin', LIGHT);
    put('fragmentShader', 'lights_fragment_maps', REFLECT);
    if (glass) {
      put('fragmentShader', 'opaque_fragment', GLASS_OUT);
      put('fragmentShader', 'premultiplied_alpha_fragment', '');
    }
  };
  return m;
}

/** Lamps and sky for the time of day. `sunUp`: sine of the sun's elevation; `night`: 0 day, 1 night. */
export function setHour(u: InteriorUniforms, sunUp: number, night: number, dusk: Color): void {
  const day = Math.max(0, Math.min(1, (sunUp + 0.06) / 0.5)) ** 0.7 * (1 - night);
  u.iDayC.value.set(0.94, 0.98, 1.06).multiplyScalar(day * 2.2);
  if (day > 0 && sunUp < 0.2) u.iDayC.value.multiply(new Vector3(dusk.r, dusk.g, dusk.b));
  // By day the lamps are on as well, but the eye has adapted to more light.
  const lamp = 1.08 - 0.1 * night;
  u.iLampC.value.set(1.02, 0.935, 0.81).multiplyScalar(lamp);
  u.iGlow.value.set(1.0 - 0.15 * night, 0.62);
}
