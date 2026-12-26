/**
 * Material library for the facade kit: one physically based material per FAMILY (see core/palette.ts).
 *
 * Every material is a MeshStandardMaterial patched in onBeforeCompile, so it takes the scene's
 * sun, sky light, shadows, fog and tone mapping like everything else. The patch adds:
 *   - the per-vertex tint, roughness and metalness that the adapter packs into fkColor / fkAux,
 *     which is how forty wall colours share one draw call;
 *   - per-vertex ambient occlusion, applied to sky light and (partly) to direct light;
 *   - low-frequency tone variation and dirt in the occluded places, which hide texture repeats;
 *   - procedural lap siding, ribbed metal and roof gravel (no textures needed);
 *   - glass with a cheap fake interior (interior mapping on a 4 m room grid, blinds and curtains,
 *     lit rooms at night) and a sky reflection for scenes that have no environment map;
 *   - the dark inside of an open parking deck, with its lamps at night.
 *
 * `night` (0 day .. 1 night) is one shared uniform: FacadeMaterials.setNight().
 */
import {
  Color, type CompressedTexture, DataTexture, FileLoader, LinearMipmapLinearFilter, LinearFilter, type Material, MeshStandardMaterial, NoColorSpace, RepeatWrapping, SRGBColorSpace,
  type Texture, Vector3, type WebGLRenderer,
} from 'three';
import { exchange } from '../stream/exchange';
import type { Family } from './core/palette';
import { TEXTURE_SETS, type TextureSet } from './textures';

export type FacadeQuality = 'low' | 'medium' | 'high';

export interface FacadeMaterialOptions {
  quality?: FacadeQuality;
  /** False: flat tinted surfaces, nothing is downloaded. Default true. */
  textures?: boolean;
  /** Needed for textures: which compressed formats the graphics card takes. Without it walls stay flat. */
  renderer?: WebGLRenderer;
  /** Folder holding the texture files, with a trailing slash. Default: `<base>textures/facade/`. */
  basePath?: string;
  anisotropy?: number;
}

const VERT_PARS = /* glsl */ `
attribute vec4 fkColor;
attribute vec4 fkAux;
varying vec4 vFkColor;
varying vec4 vFkAux;
varying vec2 vFkUv;
varying vec3 vFkWorld;
varying vec3 vFkWorldNormal;
`;

const VERT_MAIN = /* glsl */ `
{
	vec3 fkC = fkColor.rgb;
	// sRGB bytes to linear
	vFkColor = vec4( mix( fkC / 12.92, pow( ( fkC + 0.055 ) / 1.055, vec3( 2.4 ) ), step( 0.04045, fkC ) ), fkColor.a );
	vFkAux = fkAux;
	vFkUv = uv;
	vFkWorld = ( modelMatrix * vec4( transformed, 1.0 ) ).xyz;
	vFkWorldNormal = normalize( mat3( modelMatrix ) * normal );
}
`;

const FRAG_PARS = /* glsl */ `
varying vec4 vFkColor;
varying vec4 vFkAux;
varying vec2 vFkUv;
varying vec3 vFkWorld;
varying vec3 vFkWorldNormal;
uniform float fkNight;
uniform vec3 fkSkyZenith;
uniform vec3 fkSkyHorizon;
uniform vec3 fkGroundColor;
uniform float fkSkyGain;
#ifdef FK_TEXTURED
	uniform vec3 fkTexNorm;
	#ifdef FK_NRMAP
		uniform sampler2D fkNrMap;
	#endif
#endif

float fkHash( vec2 p ) {
	vec3 p3 = fract( vec3( p.xyx ) * 0.1031 );
	p3 += dot( p3, p3.yzx + 33.33 );
	return fract( ( p3.x + p3.y ) * p3.z );
}
float fkNoise( vec2 p ) {
	vec2 i = floor( p );
	vec2 f = fract( p );
	f = f * f * ( 3.0 - 2.0 * f );
	return mix( mix( fkHash( i ), fkHash( i + vec2( 1.0, 0.0 ) ), f.x ), mix( fkHash( i + vec2( 0.0, 1.0 ) ), fkHash( i + vec2( 1.0, 1.0 ) ), f.x ), f.y );
}
// Tangent frame from screen-space derivatives (u along x, v along y), as three.js does for normal maps.
mat3 fkFrame( vec3 eyePos, vec3 n, vec2 uvIn ) {
	vec3 q0 = dFdx( eyePos );
	vec3 q1 = dFdy( eyePos );
	vec2 st0 = dFdx( uvIn );
	vec2 st1 = dFdy( uvIn );
	vec3 q1perp = cross( q1, n );
	vec3 q0perp = cross( n, q0 );
	vec3 T = q1perp * st0.x + q0perp * st1.x;
	vec3 B = q1perp * st0.y + q0perp * st1.y;
	float det = max( dot( T, T ), dot( B, B ) );
	float sc = ( det == 0.0 ) ? 0.0 : inversesqrt( det );
	return mat3( T * sc, B * sc, n );
}
vec3 fkSky( vec3 dir ) {
	float up = clamp( dir.y, 0.0, 1.0 );
	vec3 sky = mix( fkSkyHorizon, fkSkyZenith, pow( up, 0.45 ) );
	return mix( fkGroundColor, sky, smoothstep( -0.08, 0.04, dir.y ) );
}
// Shared between the steps below.
vec3 fkBump = vec3( 0.0, 0.0, 1.0 );
float fkF0 = 0.04;
`;

/** Replaces <map_fragment>: sets diffuseColor from the tint, the texture or the procedural pattern. */
const FRAG_ALBEDO = /* glsl */ `
{
	vec3 fkAlb = vFkColor.rgb;
	float fkAoIn = vFkColor.a;
	// tone variation: blotches a few meters across, and finer mottling
	#ifdef SF_ON
		// the shared detail layer (src/surfaces) brings its own blotches, streaks and dirt at the foot
		float fkMacro = 0.5;
	#else
		float fkMacro = fkNoise( vFkUv * 0.13 + 17.0 ) * 0.6 + fkNoise( vFkUv * 0.61 ) * 0.4;
	#endif

	#if defined( FK_TEXTURED )
		vec3 fkTex = texture2D( map, vMapUv ).rgb;
		#ifdef FK_STOCHASTIC
			// a second look at the same texture, transposed and at an unrelated scale and offset, mixed in by
			// noise: the two repeats never line up, so the eye finds no period
			vec3 fkTex2 = texture2D( map, vMapUv.yx * 0.77 + vec2( 0.31, 0.73 ) ).rgb;
			float fkMix = smoothstep( 0.35, 0.65, fkNoise( vFkUv * 0.23 + 5.0 ) );
			fkTex = mix( fkTex, fkTex2, fkMix );
		#endif
		fkAlb = min( fkAlb * fkTex * fkTexNorm, vec3( 0.95 ) );
		fkAlb *= 0.86 + 0.28 * fkMacro;
	#elif defined( FK_SIDING )
		// lap siding: boards 11.5 cm to the weather, each one tilted out at the bottom, with the shadow of the next butt edge
		float fkB = vFkUv.y / 0.115;
		float fkFw = fwidth( fkB );
		float fkVis = 1.0 - smoothstep( 0.3, 0.9, fkFw );
		float fkFy = fract( fkB );
		float fkButt = smoothstep( 1.0 - max( 0.1, fkFw * 1.5 ), 1.0, fkFy );
		float fkBoard = fkHash( vec2( floor( fkB ), floor( vFkUv.x / 3.7 + fkHash( vec2( floor( fkB ), 3.0 ) ) * 3.7 ) ) );
		fkAlb *= mix( 0.93, ( 1.0 - 0.5 * fkButt ) * ( 0.95 + 0.07 * fkBoard ), fkVis );
		fkAlb *= 0.95 + 0.1 * fkMacro;
		fkBump = normalize( vec3( 0.0, mix( 0.0, 0.1 - 1.3 * fkButt, fkVis ), 1.0 ) );
	#elif defined( FK_METAL )
		// ribbed sheet: a seam every 40 cm of u
		float fkR = vFkUv.x * 2.5;
		float fkFw = fwidth( fkR );
		float fkVis = 1.0 - smoothstep( 0.25, 0.8, fkFw );
		float fkPh = fract( fkR );
		float fkTri = abs( fkPh - 0.5 ) * 2.0;
		float fkSeam = smoothstep( 0.88 - fkFw, 0.97, fkTri );
		fkAlb *= mix( 0.96, 1.0 - 0.22 * smoothstep( 0.78, 0.88, fkTri ) * ( 1.0 - fkSeam ), fkVis );
		fkAlb *= 0.96 + 0.08 * fkMacro;
		fkBump = normalize( vec3( ( fkPh < 0.5 ? 1.0 : -1.0 ) * fkSeam * 0.9 * fkVis, 0.0, 1.0 ) );
	#elif defined( FK_GRAVEL )
		// ballast: fine grain close up, blotches from a distance
		float fkG = fkNoise( vFkUv * 37.0 );
		float fkVis = 1.0 - smoothstep( 0.2, 0.9, fwidth( vFkUv.x * 37.0 ) );
		fkAlb *= mix( 1.0, 0.72 + 0.56 * fkG, fkVis ) * ( 0.86 + 0.28 * fkMacro );
	#elif defined( FK_GLASS ) || defined( FK_VOID )
		// set in the emissive step
	#else
		// untextured stand-ins for the textured families, and painted surfaces
		#if defined( FK_PAINT )
			fkAlb *= 0.97 + 0.06 * fkMacro;
		#else
			fkAlb *= 0.88 + 0.24 * fkMacro;
			fkAlb *= 0.94 + 0.12 * fkNoise( vFkUv * 9.0 );
		#endif
	#endif

	#if !defined( FK_GLASS ) && !defined( FK_VOID ) && !defined( FK_PAINT )
		// grime gathers where the occlusion is: wall bases, under eaves and sills, inside corners
		float fkStreak = fkNoise( vec2( vFkUv.x * 2.3, vFkUv.y * 0.2 ) );
		#ifdef SF_ON
			fkAlb *= 1.0 - ( 1.0 - fkAoIn ) * ( 0.08 + 0.3 * fkStreak );
		#else
			fkAlb *= 1.0 - ( 1.0 - fkAoIn ) * ( 0.25 + 0.3 * fkStreak );
		#endif
	#endif
	diffuseColor.rgb = fkAlb;
}
`;

const FRAG_ROUGH = /* glsl */ `
float roughnessFactor = vFkAux.x;
#if defined( FK_TEXTURED ) && defined( FK_NRMAP )
	vec4 fkNr = texture2D( fkNrMap, vMapUv );
	#ifdef FK_STOCHASTIC
		vec4 fkNr2 = texture2D( fkNrMap, vMapUv.yx * 0.77 + vec2( 0.31, 0.73 ) );
		// transposed sample: its x and y slopes swap
		fkNr = mix( fkNr, vec4( fkNr2.y, fkNr2.x, fkNr2.z, 1.0 ), smoothstep( 0.35, 0.65, fkNoise( vFkUv * 0.23 + 5.0 ) ) );
	#endif
	roughnessFactor = clamp( fkNr.b * 1.05, 0.25, 1.0 );
	fkBump = vec3( fkNr.xy * 2.0 - 1.0, 0.0 );
	fkBump.z = sqrt( max( 0.0, 1.0 - dot( fkBump.xy, fkBump.xy ) ) );
#endif
`;

/** Replaces <normal_fragment_maps>. */
const FRAG_NORMAL = /* glsl */ `
#if ( defined( FK_TEXTURED ) && defined( FK_NRMAP ) ) || defined( FK_SIDING ) || defined( FK_METAL )
	{
		mat3 fkTbn = fkFrame( - vViewPosition, normal, vFkUv );
		normal = normalize( fkTbn * fkBump );
	}
#endif
`;

/** Replaces <emissivemap_fragment>: the room behind the glass, and the inside of a parking deck. */
const FRAG_EMISSIVE = /* glsl */ `
#if defined( FK_GLASS )
{
	vec3 fkN = normalize( vFkWorldNormal );
	vec3 fkV = normalize( vFkWorld - cameraPosition );
	float fkKind = floor( vFkAux.z * 255.0 + 0.5 );
	vec3 fkTint = vFkColor.rgb;
	vec3 fkRoomLight = vec3( 0.0 );
	float fkCos = clamp( - dot( fkV, fkN ), 0.0, 1.0 );
	if ( abs( fkN.y ) < 0.9 ) {
		vec3 fkT = normalize( cross( vec3( 0.0, 1.0, 0.0 ), fkN ) );
		vec2 fkCell = vFkUv / 4.0;
		vec2 fkId = floor( fkCell ) + vFkAux.w * 61.0;
		vec2 fkP = fract( fkCell ) * 4.0;
		// ray into the room: x across, y up, z inward. The cell is 4 m wide; its top edge is the ceiling.
		vec3 fkRd = vec3( dot( fkV, fkT ), fkV.y, max( - dot( fkV, fkN ), 0.02 ) );
		float fkDepth = fkKind == 1.0 ? 9.0 : 4.6;
		float fkTx = fkRd.x > 0.0 ? ( 4.0 - fkP.x ) / fkRd.x : ( fkRd.x < 0.0 ? - fkP.x / fkRd.x : 1e6 );
		float fkTy = fkRd.y > 0.0 ? ( 4.0 - fkP.y ) / fkRd.y : ( fkRd.y < 0.0 ? - fkP.y / fkRd.y : 1e6 );
		float fkTz = fkDepth / fkRd.z;
		float fkTt = min( fkTx, min( fkTy, fkTz ) );
		vec3 fkHit = vec3( fkP, 0.0 ) + fkRd * fkTt;
		float fkR1 = fkHash( fkId );
		float fkR2 = fkHash( fkId + 19.7 );
		float fkR3 = fkHash( fkId + 43.1 );
		// surfaces
		vec3 fkWall = mix( vec3( 0.62, 0.6, 0.55 ), vec3( 0.7, 0.62, 0.5 ), fkR2 );
		if ( fkKind == 2.0 ) fkWall = mix( vec3( 0.66, 0.6, 0.5 ), vec3( 0.5, 0.56, 0.6 ), fkR2 );
		vec3 fkSurf;
		float fkLamp = 0.0;
		if ( fkTt == fkTz ) {
			// back wall, with something dark standing against its lower part
			float fkFurn = step( fkHit.y, 0.9 + 1.1 * fkR3 ) * step( fract( fkHit.x * 0.5 + fkR1 ), 0.55 );
			fkSurf = fkWall * mix( 1.0, 0.35, fkFurn );
		} else if ( fkTt == fkTy ) {
			if ( fkRd.y > 0.0 ) {
				// ceiling with rows of fittings
				fkSurf = vec3( 0.78 );
				vec2 fkL = fract( vec2( fkHit.x * 0.5, fkHit.z / 1.6 ) );
				fkLamp = step( abs( fkL.x - 0.5 ), 0.3 ) * step( abs( fkL.y - 0.5 ), 0.09 );
			} else {
				fkSurf = mix( vec3( 0.3, 0.27, 0.23 ), vec3( 0.42, 0.4, 0.38 ), fkR3 );
			}
		} else {
			fkSurf = fkWall * 0.82;
		}
		float fkFall = exp( - fkTt * ( fkKind == 1.0 ? 0.12 : 0.2 ) );
		// who has the light on tonight
		float fkLitShare = fkKind == 2.0 ? 0.42 : ( fkKind == 1.0 ? 0.75 : 0.3 );
		float fkLit = step( 1.0 - fkLitShare, fkR1 ) * smoothstep( 0.25, 0.85, fkNight + ( fkR3 - 0.5 ) * 0.5 );
		vec3 fkWarm = fkKind == 2.0 ? mix( vec3( 1.0, 0.72, 0.42 ), vec3( 1.0, 0.86, 0.66 ), fkR2 ) : mix( vec3( 1.0, 0.93, 0.8 ), vec3( 0.86, 0.94, 1.0 ), fkR2 );
		float fkDay = 1.0 - fkNight;
		vec3 fkRoom = fkSurf * ( fkDay * ( 0.05 + 0.2 * fkFall ) + fkLit * ( 0.25 + 0.9 * fkFall ) * 1.3 ) ;
		fkRoom *= mix( vec3( 1.0 ), fkWarm, fkLit );
		if ( fkKind != 2.0 ) fkRoom += fkLamp * fkLit * fkWarm * 3.0 * fkFall;
		// blinds and curtains, drawn on the glass plane
		float fkBelow = 4.0 - fkP.y;
		float fkDrop = fkKind == 1.0 ? 0.0 : ( fkKind == 2.0 ? step( 0.45, fkR3 ) * ( 0.5 + 2.6 * fkR2 ) : step( 0.5, fkR3 ) * ( 0.4 + 1.5 * fkR2 ) );
		if ( fkBelow < fkDrop ) {
			vec3 fkCloth = fkKind == 2.0 ? mix( vec3( 0.78, 0.74, 0.66 ), vec3( 0.6, 0.62, 0.66 ), fkR1 ) : vec3( 0.74, 0.74, 0.72 );
			float fkSlat = fkKind == 2.0 ? 0.92 + 0.08 * sin( fkP.x * 21.0 ) : 0.82 + 0.18 * step( 0.5, fract( fkBelow * 14.0 ) );
			fkRoom = fkCloth * fkSlat * ( fkDay * 0.32 + fkLit * 0.5 ) * mix( vec3( 1.0 ), fkWarm, fkLit );
		}
		fkRoomLight = fkRoom;
	}
	// what the pane itself does: a dark, tinted, smooth surface; the lighting model adds the highlights
	fkF0 = mix( 0.05, 0.45, vFkAux.y );
	float fkFres = fkF0 + ( 1.0 - fkF0 ) * pow( 1.0 - fkCos, 5.0 );
	diffuseColor.rgb = fkTint * 0.08;
	totalEmissiveRadiance += fkRoomLight * ( 1.0 - fkFres ) * mix( vec3( 1.0 ), fkTint * 2.2, 0.6 );
	#ifndef USE_ENVMAP
		// no environment map in the scene: reflect an analytic sky so the glass still reads as glass
		vec3 fkRefl = reflect( fkV, fkN );
		totalEmissiveRadiance += fkSky( fkRefl ) * fkFres * fkSkyGain * mix( vec3( 1.0 ), fkTint * 2.0, vFkAux.y );
	#endif
}
#elif defined( FK_VOID )
{
	// One cell per bay (u) and per level (v, 0 at the deck, 1 at the next deck).
	vec2 fkF = fract( vFkUv );
	vec2 fkId = floor( vFkUv );
	float fkDay = 1.0 - fkNight;
	// the far side of the deck: a band of daylight between the far spandrels, broken by columns and parked cars
	float fkBand = smoothstep( 0.4, 0.47, fkF.y ) * ( 1.0 - smoothstep( 0.66, 0.74, fkF.y ) );
	float fkCols = step( 0.12, abs( fract( fkF.x * 2.0 + 0.25 ) - 0.5 ) );
	float fkCar = step( fkF.y, 0.5 + 0.06 * fkHash( fkId + floor( fkF.x * 3.0 ) ) ) * step( 0.25, fkHash( fkId * 3.1 + floor( fkF.x * 3.0 ) ) );
	vec3 fkCol = vec3( 0.018, 0.018, 0.02 ) * fkDay;
	fkCol += fkSkyHorizon * 0.16 * fkBand * fkCols * ( 1.0 - 0.8 * fkCar ) * fkDay;
	// at night the decks are lit: tubes under the beams, and the wash they throw on the back of the bay
	float fkTube = step( abs( fkF.y - 0.79 ), 0.012 ) * step( fract( fkF.x * 2.0 + 0.2 ), 0.55 );
	fkCol += fkNight * ( vec3( 0.2, 0.19, 0.16 ) * ( 0.35 + 0.65 * smoothstep( 0.2, 0.8, fkF.y ) ) * ( 1.0 - 0.6 * fkCar ) + fkTube * vec3( 2.6, 2.5, 2.2 ) );
	diffuseColor.rgb = vec3( 0.01 );
	totalEmissiveRadiance += fkCol;
}
#endif
`;

/** Goes after <lights_physical_fragment>: glass reflects more than the 4% of a plain dielectric (coated panes). */
const FRAG_GLASS_F0 = /* glsl */ `
#ifdef FK_GLASS
	material.specularColor = vec3( fkF0 );
	material.specularColorBlended = vec3( fkF0 );
#endif
`;

/** Goes in front of <aomap_fragment>: the per-vertex occlusion. */
const FRAG_AO = /* glsl */ `
{
	// Stronger than the byte says, so that wall feet, eaves and inside corners read from eye height. Open wall is 1 and stays 1.
	float fkAo = pow( vFkColor.a, 1.5 );
	reflectedLight.indirectDiffuse *= fkAo;
	reflectedLight.indirectSpecular *= fkAo;
	// a little of it survives in direct light too, which reads as contact shadow
	reflectedLight.directDiffuse *= mix( 1.0, fkAo, 0.35 );
	reflectedLight.directSpecular *= mix( 1.0, fkAo, 0.5 );
}
`;

const FAMILY_DEFINE: Readonly<Record<Family, string>> = {
  brick: 'FK_BRICK', concrete: 'FK_CONCRETE', stucco: 'FK_STUCCO', siding: 'FK_SIDING', shingle: 'FK_SHINGLE', tile: 'FK_TILE',
  gravel: 'FK_GRAVEL', metal: 'FK_METAL', paint: 'FK_PAINT', glass: 'FK_GLASS', void: 'FK_VOID',
};

interface SharedUniforms {
  fkNight: { value: number };
  fkSkyZenith: { value: Color };
  fkSkyHorizon: { value: Color };
  fkGroundColor: { value: Color };
  fkSkyGain: { value: number };
}

export class FacadeMaterials {
  readonly quality: FacadeQuality;
  readonly textured: boolean;
  private readonly basePath: string;
  private readonly anisotropy: number;
  private readonly mats = new Map<Family, MeshStandardMaterial>();
  private readonly renderer: WebGLRenderer | null;
  private readonly textures = new Set<Texture>();
  private readonly sizes = new Map<Texture, number>();
  /** Per textured family: its pictures, and at which size they are in (0: what it started with). */
  private walls: { set: TextureSet; color: CompressedTexture; nr: { value: Texture } | null; size: number }[] = [];
  private sharp = false;
  private loading: Promise<void> | null = null;
  private refining: Promise<void> = Promise.resolve();
  /** Counts dispose() calls, so a download that ends after one is thrown away. */
  private generation = 0;
  private downloadBytesLoaded = 0;
  private readonly shared: SharedUniforms = {
    fkNight: { value: 0 },
    fkSkyZenith: { value: new Color(0.16, 0.34, 0.75) },
    fkSkyHorizon: { value: new Color(0.62, 0.74, 0.9) },
    fkGroundColor: { value: new Color(0.2, 0.19, 0.17) },
    fkSkyGain: { value: 1 },
  };

  constructor(opts: FacadeMaterialOptions = {}) {
    this.quality = opts.quality ?? 'medium';
    this.renderer = opts.renderer ?? null;
    this.textured = (opts.textures ?? true) && this.renderer !== null;
    this.basePath = opts.basePath ?? `${import.meta.env?.BASE_URL ?? '/'}textures/facade/`;
    this.anisotropy = opts.anisotropy ?? (this.quality === 'low' ? 2 : this.quality === 'medium' ? 4 : 8);
  }

  /** The material of a family. Arrow function on purpose: pass it straight to FacadeBatch.toGroup. */
  readonly get = (family: Family): Material => {
    let m = this.mats.get(family);
    if (!m) {
      m = this.make(family);
      this.mats.set(family, m);
    }
    return m;
  };

  private make(family: Family): MeshStandardMaterial {
    const m = new MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 0 });
    m.name = `facade:${family}`;
    m.defines = { ...(m.defines ?? {}), [FAMILY_DEFINE[family]]: '' };
    if (family === 'glass') {
      m.envMapIntensity = 1;
      // The heaviest buildings lay their panes over an uncut wall (detail -2): a constant offset
      // lets the glass win the depth test at any distance. No slope term, so frames in front of a
      // pane stay in front of it at grazing angles.
      m.polygonOffset = true;
      m.polygonOffsetFactor = 0;
      m.polygonOffsetUnits = -4;
    }
    const shared = this.shared;
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, shared);
      const extra = m.userData.fkUniforms as Record<string, { value: unknown }> | undefined;
      if (extra) Object.assign(shader.uniforms, extra);
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>\n${VERT_PARS}`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>\n${VERT_MAIN}`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\n${FRAG_PARS}`)
        .replace('#include <map_fragment>', FRAG_ALBEDO)
        .replace('#include <roughnessmap_fragment>', FRAG_ROUGH)
        .replace('#include <metalnessmap_fragment>', '#ifdef FK_GLASS\n\tfloat metalnessFactor = 0.0;\n#else\n\tfloat metalnessFactor = vFkAux.y;\n#endif')
        .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>\n${FRAG_GLASS_F0}`)
        .replace('#include <normal_fragment_maps>', FRAG_NORMAL)
        .replace('#include <emissivemap_fragment>', FRAG_EMISSIVE)
        .replace('#include <aomap_fragment>', `${FRAG_AO}\n#include <aomap_fragment>`);
    };
    m.customProgramCacheKey = () => 'facade-kit-1';
    return m;
  }

  /** 0 = day, 1 = night: lit windows and parking decks fade in. */
  setNight(night: number): void {
    this.shared.fkNight.value = Math.min(1, Math.max(0, night));
  }

  /**
   * Colours of the analytic sky that glass reflects when the scene has no environment map
   * (linear RGB, in the scene's light units). `gain` scales the whole reflection.
   */
  setSky(zenith: Color, horizon: Color, ground: Color, gain = 1): void {
    this.shared.fkSkyZenith.value.copy(zenith);
    this.shared.fkSkyHorizon.value.copy(horizon);
    this.shared.fkGroundColor.value.copy(ground);
    this.shared.fkSkyGain.value = gain;
  }

  /** A plain day-to-night sky for setSky, from the sun direction and the night factor. */
  setSkyFromTime(sunDir: Vector3, night: number): void {
    const day = 1 - night;
    const low = 1 - Math.min(1, Math.max(0, sunDir.y / 0.35));
    const dusk = low * day;
    const z = this.shared.fkSkyZenith.value.setRGB(0.16, 0.34, 0.75).multiplyScalar(0.03 + 0.97 * day);
    z.lerp(SCRATCH.setRGB(0.2, 0.22, 0.45), dusk * 0.6);
    const h = this.shared.fkSkyHorizon.value.setRGB(0.62, 0.74, 0.9).multiplyScalar(0.03 + 0.97 * day);
    h.lerp(SCRATCH.setRGB(0.9, 0.55, 0.35), dusk * 0.7);
    this.shared.fkGroundColor.value.setRGB(0.2, 0.19, 0.17).multiplyScalar(0.05 + 0.95 * day);
  }

  /**
   * Download what the walls start with (once) and attach it: small files, colour only. Resolves when every family has
   * its colour, or immediately when textures are off. A failed download leaves that family flat and warns.
   *
   * The normal + roughness maps and the colour at full quality come with `refine()`, once the player can walk. Programs
   * are built for them from the start: one pixel, level and evenly rough, stands in.
   */
  load(): Promise<void> {
    if (this.loading) return this.loading;
    if (!this.textured) return (this.loading = Promise.resolve());
    const low = this.quality === 'low';
    const jobs = (Object.entries(TEXTURE_SETS) as [Family, TextureSet][]).map(async ([family, set]) => {
      const mat = this.get(family) as MeshStandardMaterial;
      try {
        const color = await this.picture(set, `first_${low ? 512 : 1024}`, true);
        if (!color) return;
        const uniforms: Record<string, { value: unknown }> = { fkTexNorm: { value: new Vector3(1 / set.mean[0], 1 / set.mean[1], 1 / set.mean[2]) } };
        const defines: Record<string, string> = { ...(mat.defines ?? {}), FK_TEXTURED: '' };
        if (set.stochastic) defines.FK_STOCHASTIC = '';
        let nr: { value: Texture } | null = null;
        if (!low && set.nr) {
          const level = new DataTexture(new Uint8Array([128, 128, Math.round(set.rough * 255), 255]), 1, 1);
          level.needsUpdate = true;
          this.textures.add(level);
          uniforms.fkNrMap = nr = { value: level };
          defines.FK_NRMAP = '';
        }
        mat.userData.fkUniforms = uniforms;
        mat.defines = defines;
        mat.map = color;
        mat.needsUpdate = true;
        this.walls.push({ set, color, nr, size: 0 });
      } catch (err) {
        console.warn(`[facade] texture set "${set.file}" not loaded, ${family} stays flat:`, err instanceof Error ? err.message : err);
      }
    });
    this.loading = Promise.all(jobs).then(() => undefined);
    return this.loading;
  }

  /**
   * The full quality pictures, one family after the other, at 1024 px. With `sharp` the sets that gain by it come at
   * 2048 px. Call it again when there is more or less room on the graphics card. Resolves when they are in.
   */
  refine(sharp = false): Promise<void> {
    this.sharp = sharp;
    if (this.quality === 'low') return this.load();
    return (this.refining = Promise.all([this.load(), this.refining]).then(async () => {
      // In the order of the table: walls, then roofs.
      const order = Object.values(TEXTURE_SETS);
      this.walls.sort((a, b) => order.indexOf(a.set) - order.indexOf(b.set));
      for (const wall of this.walls) {
        const size = this.sharp && wall.set.sharp ? 2048 : 1024;
        if (wall.size === size) continue;
        try {
          const [color, nr] = await Promise.all([this.picture(wall.set, `color_${size}`, true), wall.nr ? this.picture(wall.set, `nr_${size}`, false) : null]);
          if (!color) return;
          const { renderer } = this;
          this.textures.delete(color); // only its content is used
          this.weigh(wall.color, color);
          if (renderer) exchange([wall.color], color, renderer);
          if (wall.nr && nr) {
            await new Promise((done) => setTimeout(done, 30)); // one picture per frame
            renderer?.initTexture(nr);
            const old = wall.nr.value;
            wall.nr.value = nr;
            this.textures.delete(old);
            this.sizes.delete(old);
            old.dispose();
          }
          wall.size = size;
        } catch (err) {
          console.warn(`[facade] the ${size} px pictures of "${wall.set.file}" were not loaded, the others stay:`, err instanceof Error ? err.message : err);
        }
      }
    }));
  }

  /** One file. Null if this library has been disposed meanwhile. */
  private async picture(set: TextureSet, name: string, srgb: boolean): Promise<CompressedTexture | null> {
    const { renderer, generation } = this;
    if (!renderer) throw new Error('no renderer was given, and compressed pictures need one');
    const [bytes, { parsePicture }] = await Promise.all([new FileLoader().setResponseType('arraybuffer').loadAsync(`${this.basePath}${set.file}_${name}.ktx2`) as Promise<ArrayBuffer>, import('../app/gltf')]);
    this.downloadBytesLoaded += bytes.byteLength;
    const t = await parsePicture(bytes, renderer);
    if (this.generation !== generation) {
      t.dispose();
      return null;
    }
    t.wrapS = t.wrapT = RepeatWrapping;
    t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace;
    t.anisotropy = this.anisotropy;
    t.minFilter = LinearMipmapLinearFilter;
    t.magFilter = LinearFilter;
    t.repeat.set(1 / set.meters, 1 / set.meters);
    this.textures.add(t);
    this.weigh(t, t);
    return t;
  }

  private weigh(as: Texture, t: CompressedTexture): void {
    this.sizes.set(as, t.mipmaps.reduce((n, m) => n + (m as { data: { byteLength: number } }).data.byteLength, 0));
  }

  /** GPU memory of the loaded textures in bytes. */
  get textureBytes(): number {
    let sum = 0;
    for (const t of this.textures) sum += this.sizes.get(t) ?? 4;
    return sum;
  }

  /** Bytes downloaded for textures so far. */
  get downloadBytes(): number {
    return this.downloadBytesLoaded;
  }

  dispose(): void {
    for (const m of this.mats.values()) m.dispose();
    for (const t of this.textures) t.dispose();
    this.mats.clear();
    this.textures.clear();
    this.sizes.clear();
    this.walls = [];
    this.downloadBytesLoaded = 0;
    this.loading = null;
    this.refining = Promise.resolve();
    this.generation++;
  }
}

const SCRATCH = new Color();
