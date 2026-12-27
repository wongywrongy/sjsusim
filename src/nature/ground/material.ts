/**
 * The ground material: one MeshStandardMaterial for every surface class, so the whole ground is one
 * shader program and one draw call per chunk.
 *
 * How a pixel gets its look:
 *   - the vertex carries a surface id; uniform tables give that surface its texture layer, real-world
 *     tile size, target colour and flags (surfaces.ts LOOKS);
 *   - texture coordinates come from the world position, turned to the street grid, so paving joints
 *     and brick courses line up with the streets and no UV attribute is stored;
 *   - two texture arrays hold all layers: albedo (sRGB) and "nrm" (normal x, normal y, roughness);
 *   - the albedo is divided by the layer's mean colour and multiplied by the surface's target colour,
 *     so a photo only supplies the pattern and every surface keeps a chosen, physically plausible colour;
 *   - surfaces with no structure (grass, asphalt, mulch, soil) blend two samples whose offsets follow a
 *     slow noise, which removes the visible repeat; structured ones (brick, brushed concrete) tile as laid;
 *   - a small tiling noise texture drives slow brightness drift, dry patches in lawns and ripples on water;
 *   - concrete gets scored joints computed in the shader (anti-aliased), with a small tint per slab;
 *   - a lawn gets clumps, faint mowing stripes, dry and clover patches and worn spots, and in its 0.3 m
 *     edge band a dark edging cut with either grass up to it or, where worn, a ragged strip of bare earth;
 *   - asphalt gets repair patches, tar-sealed cracks and, where cars park, oil;
 *   - the context map baked with the ground (context.ts: meters to the nearest planting and the nearest wall,
 *     tree cover) puts earth on the paving along every bed and lawn, grime at the foot of walls, and takes
 *     sky light away at wall feet and under crowns. One texture read; nothing in the mesh.
 *
 * Until the textures arrive the ground shows the flat target colours, so the campus is never blank.
 * Lights, shadows (sun cascades included) and fog are three's own: this only patches where the
 * material's colour, roughness and normal come from.
 */
import { ClampToEdgeWrapping, DataArrayTexture, DataTexture, LinearFilter, LinearMipmapLinearFilter, MeshStandardMaterial, NoColorSpace, RepeatWrapping, RGBAFormat, SRGBColorSpace, UnsignedByteType } from 'three';
import type { GameContext, QualityLevel } from '../../../shared/types';
import { anisotropyOf, fetchBlob, fetchJson, hasFile } from '../data';
import { hash2i, unit } from '../util/hash';
import { CONTEXT_SKY_GLSL, sharedContext, type ContextIndex } from './context';
import { groundLayer, groundWear, type GroundLayer } from './layer';
import { LAWN_SOIL_COLOR, LOOKS, PASEO_7TH, SURF, SURF_COUNT, TEX_NAMES, type SurfId } from './surfaces';

/** Parts of the look that can be switched off one by one (lab: ?gm=<sum>), and that low quality drops. */
export const FEATURE = { textures: 1, normals: 2, stochastic: 4, joints: 8, lawn: 16, water: 32, macro: 64, context: 128 } as const;
export const ALL_FEATURES = 255;

const DEFINE: Record<keyof typeof FEATURE, string> = { textures: 'G_TEX', normals: 'G_NORMALS', stochastic: 'G_STOCH', joints: 'G_JOINTS', lawn: 'G_LAWN', water: 'G_WATER', macro: 'G_MACRO', context: 'G_CTX' };
const LAYERS = TEX_NAMES.length;
const DIR = 'textures/nature/ground/';
const NOISE_SIZE = 128;

/**
 * Which files each quality level reads and the edge, in pixels, of the texture arrays it makes of them.
 * Six RGBA layers with mipmaps take 2.1 MB at 256 px, 8.4 MB at 512 px and 33.6 MB at 1024 px, so the three
 * levels hold 10.5, 41.9 and 67.1 MB: inside the ground's share of 16, 65 and 130 MB (tools/assets/budgets.json).
 * Colour gets the pixels first; the normal and roughness array runs one size down on low and medium.
 */
const TEXTURE_PLAN: Record<QualityLevel, { albedo: { file: string; px: number }; nrm: { file: string; px: number } }> = {
  low: { albedo: { file: '512', px: 512 }, nrm: { file: '512', px: 256 } },
  medium: { albedo: { file: '1k', px: 1024 }, nrm: { file: '512', px: 512 } },
  high: { albedo: { file: '1k', px: 1024 }, nrm: { file: '1k', px: 1024 } },
};

interface TextureManifest {
  sizes: string[];
  layers: { name: string; tile: number; meanLinear: [number, number, number]; files: Record<string, { albedo: string; nrm: string; bytes: number }> }[];
}

export interface GroundMaterial {
  material: MeshStandardMaterial;
  /** Feature bits in use right now. */
  readonly features: number;
  setFeatures(mask: number): void;
  /** Bytes the textures take on the GPU, mipmaps included. */
  textureBytes(): number;
  /** Sky radiance reflected by water, linear. */
  setSky(r: number, g: number, b: number): void;
  setTime(seconds: number): void;
  /** The context map of the shipped ground (context.ts): RGBA pixels, row 0 at the smallest z. Alpha: how much a place is walked on, 0 where nothing is known. */
  setContext(pixels: Uint8Array, at: ContextIndex): void;
  /** True once the texture arrays are in use; false if they could not be loaded and the flat colours stay. */
  loaded: Promise<boolean>;
  dispose(): void;
}

/** The line of FRAG_SURFACE where the ground's colour is final; a layer's code (layer.ts) goes right before it. */
const HAND_OVER = 'diffuseColor.rgb = gAlbedo;';

const VERT_PARS = /* glsl */ `
attribute vec4 aSurf;
flat varying vec3 vGSurf;
varying float vGEdge;
varying vec3 vGPos;
`;

const VERT_MAIN = /* glsl */ `
vGSurf = vec3( aSurf.x, aSurf.z, 0.0 );
vGEdge = aSurf.y * ( 1.0 / 255.0 );
vGPos = ( modelMatrix * vec4( transformed, 1.0 ) ).xyz;
`;

const FRAG_PARS = /* glsl */ `
uniform sampler2DArray uGAlbedo;
uniform sampler2DArray uGNrm;
uniform sampler2D uGNoise;
uniform vec4 uGSurf[ ${SURF_COUNT} ];   // layer, repeats per meter, flags, joint spacing (m)
uniform vec3 uGColor[ ${SURF_COUNT} ];  // target albedo, linear
uniform vec4 uGRough[ ${SURF_COUNT} ];  // roughness at map 0, at map 1, texture contrast kept
uniform vec3 uGGain[ ${LAYERS} ];       // 1 / mean albedo of the layer
uniform vec2 uGRot;                     // cos, sin of the street grid bearing
uniform vec3 uGSoil;
uniform vec3 uGSky;
uniform float uGTime;
uniform vec4 uGPaseoA;                  // 7th Street paseo: centre x, centre z, cos and sin of its bearing
uniform vec4 uGPaseoB;                  // its diamond field: half width, half length, width of the band round it, slab side (m)
uniform vec4 uGPaseoC;                  // where the joints lie (slab sides, both ways), half an inlaid tile (m), 1 = draw it
#ifdef G_CTX
uniform sampler2D uGCtx;                // the context map: r to planting, g to a wall, b tree cover, a walked on
uniform vec4 uGCtxBox;                  // its corner x, z (m) and 1 / its size in meters, both ways
uniform vec4 uGCtxScale;                // r and g to meters: meters = r * x - y, meters = g * z - w
#endif
flat varying vec3 vGSurf;
varying float vGEdge;
varying vec3 vGPos;

float gHash( vec2 p ) {
	return fract( sin( dot( p, vec2( 127.1, 311.7 ) ) ) * 43758.5453 );
}
// A tangent-space normal given along two ground axes (world x and z of each), turned to the street grid's frame.
vec2 gToGrid( vec2 n, vec2 e1, vec2 e2 ) {
	vec2 w = n.x * e1 - n.y * e2;
	return vec2( w.x * uGRot.x - w.y * uGRot.y, - w.x * uGRot.y - w.y * uGRot.x );
}
// A different place in the texture for each pattern index.
vec2 gOffset( float i ) {
	return fract( vec2( 0.7548777, 0.5698403 ) * ( i * 3.0 + 1.0 ) );
}
`;

/** Replaces <map_fragment>. Leaves gAlbedo, gRough, gN (tangent-space normal xy) and gSky for later chunks. */
const FRAG_SURFACE = /* glsl */ `
int gId = int( vGSurf.x + 0.5 );
vec4 gS = uGSurf[ gId ];
vec4 gR = uGRough[ gId ];
vec3 gAlbedo = uGColor[ gId ];
float gRough = mix( gR.x, gR.y, 0.7 );
vec2 gN = vec2( 0.0 );
float gSky = 0.0;
int gFlags = int( gS.z + 0.5 );
bool gWall = vGSurf.y > 0.5;
vec3 gNw = inverseTransformDirection( normalize( vNormal ), viewMatrix );
// Meters along the street grid: x toward grid east, y toward grid south. Walls: along the wall, down.
vec2 gGrid = gWall
	? vec2( vGPos.x * gNw.z - vGPos.z * gNw.x, - vGPos.y )
	: vec2( vGPos.x * uGRot.x - vGPos.z * uGRot.y, vGPos.x * uGRot.y + vGPos.z * uGRot.x );
vec2 gDx = dFdx( gGrid );
vec2 gDy = dFdy( gGrid );
vec2 gFw = abs( gDx ) + abs( gDy ) + 1e-6;
#if defined( G_MACRO ) || defined( G_STOCH ) || defined( G_LAWN )
	vec4 gNa = texture( uGNoise, gGrid * 0.0137 );
	vec4 gNb = texture( uGNoise, gGrid * 0.0885 + vec2( 0.37, 0.11 ) );
#else
	vec4 gNa = vec4( 0.5 );
	vec4 gNb = vec4( 0.5 );
#endif

// Paving layout: which slab this pixel lies on. pvE1 and pvE2 are the slab's two axes on the ground (world x, z),
// pvM the meters along them, pvSp the slab's size. Plain paving is squares on the street grid. On the 7th Street
// paseo (the plates surface inside the box of uGPaseo*): zone 1 is the field of slabs set on their corners with a
// small tile let in at every second crossing, zone 2 the band round it.
vec2 gWx = dFdx( vGPos.xz );
vec2 gWy = dFdy( vGPos.xz );
bool gPave = false;
vec2 pvE1 = vec2( uGRot.x, - uGRot.y );
vec2 pvE2 = vec2( uGRot.y, uGRot.x );
vec2 pvM = gGrid;
vec2 pvSp = vec2( gS.w );
vec2 pvCell = vec2( 0.0 );
vec2 pvFq = vec2( 0.5 );
float pvZone = 0.0;
float pvInlay = 0.0;
float pvInlayRim = 0.0;
bool pvSwap = false;
float pvPx = max( abs( gWx.x ) + abs( gWy.x ), abs( gWx.y ) + abs( gWy.y ) ) + 1e-6;   // a pixel on the ground, meters
vec2 pvAt = vec2( 0.0 );                // on the paseo: meters across and along it, from its middle
float gAo = 1.0;                        // share of the sky's light that reaches this place
float gLane = 0.0;                      // how much people walk here (the wear layer uses it)
#ifdef G_JOINTS
gPave = ( gFlags & 2 ) != 0 && ! gWall;
if ( gPave ) {
	if ( gId == ${SURF.plates} && uGPaseoC.w > 0.5 ) {
		vec2 pd = vGPos.xz - uGPaseoA.xy;
		vec2 across = vec2( uGPaseoA.z, uGPaseoA.w );
		vec2 along = vec2( uGPaseoA.w, - uGPaseoA.z );
		vec2 uvp = vec2( dot( pd, across ), dot( pd, along ) );
		vec2 au = abs( uvp );
		pvAt = uvp;
		vec2 hs = uGPaseoB.xy;
		float bw = uGPaseoB.z;
		float side = uGPaseoB.w;
		float k2 = 1.41421356 / side;                       // crossings per meter along or across the paseo
		if ( au.x < hs.x && au.y < hs.y ) {
			pvZone = 1.0;
			pvE1 = ( across + along ) * 0.70710678;
			pvE2 = ( across - along ) * 0.70710678;
			pvSp = vec2( side );
			pvM = vec2( uvp.x + uvp.y, uvp.x - uvp.y ) * 0.70710678 + uGPaseoC.xy * side;
			// the tile at a crossing: square to the paseo, so the joints run into its corners
			vec2 qn = pvM / side;
			vec2 nd = floor( qn + 0.5 );
			vec2 off = ( qn - nd ) * side;
			vec2 ou = vec2( off.x + off.y, off.x - off.y ) * 0.70710678;
			float inside = uGPaseoC.z - max( abs( ou.x ), abs( ou.y ) );
			vec2 odd = abs( mod( nd, 2.0 ) );
			float big = step( odd.x + odd.y, 0.5 ) * min( 1.0, 2.0 * uGPaseoC.z / pvPx );
			pvInlay = big * clamp( inside / pvPx + 0.5, 0.0, 1.0 );
			pvInlayRim = big * clamp( ( 0.006 - abs( inside ) ) / pvPx + 0.5, 0.0, 1.0 ) * min( 1.0, 0.012 / pvPx );
		} else if ( au.x < hs.x + bw && au.y < hs.y + bw ) {
			// The band: one slab wide, cut across at every crossing on the field's edge.
			pvZone = 2.0;
			pvE1 = across;
			pvE2 = along;
			if ( au.x >= hs.x ) {
				float sg = uvp.x < 0.0 ? - 1.0 : 1.0;
				float nn = floor( sg * hs.x * k2 + uGPaseoC.x + uGPaseoC.y + 0.5 );
				float tt = ( k2 * uvp.y + uGPaseoC.x - uGPaseoC.y - mod( nn, 2.0 ) ) * 0.5;
				pvSp = vec2( bw, 2.0 / k2 );
				pvM = vec2( uvp.x - sg * hs.x, tt * pvSp.y );
			} else {
				float sg = uvp.y < 0.0 ? - 1.0 : 1.0;
				float nn = floor( sg * hs.y * k2 + uGPaseoC.x - uGPaseoC.y + 0.5 );
				float tt = ( k2 * uvp.x + uGPaseoC.x + uGPaseoC.y - mod( nn, 2.0 ) ) * 0.5;
				pvSp = vec2( 2.0 / k2, bw );
				pvM = vec2( tt * pvSp.x, uvp.y - sg * hs.y );
			}
		}
	}
	vec2 pq = pvM / pvSp;
	pvCell = floor( pq );
	pvFq = pq - pvCell;
	pvCell += pvZone * 41.0;
	pvSwap = pvZone > 0.5 && pvZone < 1.5 && gHash( pvCell + 5.5 ) > 0.5;   // on the field every slab is brushed its own way
}
#endif

#ifdef G_TEX
{
	float layer = gS.x;
	vec2 uv = gGrid * gS.y;
	vec2 dx = gDx * gS.y;
	vec2 dy = gDy * gS.y;
	vec2 tE1 = pvSwap ? pvE2 : pvE1;
	vec2 tE2 = pvSwap ? pvE1 : pvE2;
	if ( gPave ) {
		// each slab starts somewhere else in the texture, so no pattern runs on across a joint
		uv = ( pvSwap ? pvM.yx : pvM ) * gS.y + vec2( gHash( pvCell + 3.1 ), gHash( pvCell + 7.7 ) );
		dx = vec2( dot( gWx, tE1 ), dot( gWx, tE2 ) ) * gS.y;
		dy = vec2( dot( gWy, tE1 ), dot( gWy, tE2 ) ) * gS.y;
	}
	vec4 ta;
	vec4 tn;
	#ifdef G_STOCH
	if ( ( gFlags & 1 ) != 0 ) {
		// The slow noise picks a pattern index per place; neighbours in index are cross-faded.
		float l = gNa.r * 8.0;
		float i = floor( l );
		float f = l - i;
		vec2 ua = uv + gOffset( i );
		vec2 ub = uv + gOffset( i + 1.0 );
		vec4 a = textureGrad( uGAlbedo, vec3( ua, layer ), dx, dy );
		vec4 b = textureGrad( uGAlbedo, vec3( ub, layer ), dx, dy );
		float w = smoothstep( 0.2, 0.8, f - 0.1 * dot( a.rgb - b.rgb, vec3( 1.0 ) ) );
		ta = mix( a, b, w );
		tn = mix( textureGrad( uGNrm, vec3( ua, layer ), dx, dy ), textureGrad( uGNrm, vec3( ub, layer ), dx, dy ), w );
	} else
	#endif
	{
		ta = textureGrad( uGAlbedo, vec3( uv, layer ), dx, dy );
		tn = textureGrad( uGNrm, vec3( uv, layer ), dx, dy );
	}
	vec3 tc = ta.rgb * uGGain[ int( layer + 0.5 ) ];
	if ( gPave ) {
		// Laid as small as a broom finish, the photo's own blotches would repeat every 0.6 m: divide them out (the
		// same place, seen 24 times blurrier) and keep the brush lines. Stains come from the noise further down.
		vec3 wide = textureGrad( uGAlbedo, vec3( uv, layer ), dx * 24.0, dy * 24.0 ).rgb * uGGain[ int( layer + 0.5 ) ];
		tc /= max( wide, vec3( 0.25 ) );
	}
	gAlbedo *= mix( vec3( 1.0 ), tc, gR.z );
	gRough = mix( gR.x, gR.y, tn.b );
	#ifdef G_NORMALS
		gN = tn.rg * 2.0 - 1.0;
		if ( gPave ) gN = gToGrid( gN * 0.6, tE1, tE2 );
	#endif
}
#endif

#ifdef G_MACRO
	// paving drifts only slowly and a little: blotches a meter or two wide read as wet patches
	gAlbedo *= gPave ? mix( 0.955, 1.045, gNa.g ) : mix( 0.87, 1.13, gNa.g * 0.6 + gNb.g * 0.4 );
#endif

#ifdef G_JOINTS
if ( gPave ) {
	// the pixel's size along the slab's two axes, and meters to the nearest joint each way
	vec2 fwv = abs( vec2( dot( gWx, pvE1 ), dot( gWx, pvE2 ) ) ) + abs( vec2( dot( gWy, pvE1 ), dot( gWy, pvE2 ) ) ) + 1e-6;
	vec2 d = min( pvFq, 1.0 - pvFq ) * pvSp;
	// A joint with its dirt: thin, crisp and medium grey, the same on the paseo and on a walk. Thinner than a
	// pixel it is drawn one pixel wide and fainter, but never under half strength, so joints can be followed into
	// the distance as in any photo of paving; they go only where a slab gets smaller than a few pixels.
	const float W = 0.010;
	const float jointDark = 0.55;
	vec2 thin = max( min( vec2( 1.0 ), W / fwv ), vec2( 0.5 ) ) * clamp( pvSp / ( fwv * 5.0 ) - 0.2, 0.0, 1.0 );
	vec2 cov = clamp( ( W * 0.5 - d ) / fwv + 0.5, 0.0, 1.0 ) * thin;
	float joint = max( max( cov.x, cov.y ) * ( 1.0 - pvInlay ), pvInlayRim );
	float seen = clamp( min( pvSp.x, pvSp.y ) / ( pvPx * 3.0 ), 0.0, 1.0 );   // slabs smaller than 3 pixels: no tint
	// every slab its own tone, poured and worn on its own; one in six is newer and paler
	float h = gHash( pvCell );
	float h2 = gHash( pvCell + 17.3 );
	gAlbedo *= 1.0 + ( ( h - 0.5 ) * 0.11 + step( 0.84, h2 ) * 0.045 ) * seen;   // a small step from slab to slab
	gAlbedo.r *= 1.0 + ( h2 - 0.5 ) * 0.04 * seen;
	gAlbedo.b *= 1.0 - ( h2 - 0.5 ) * 0.04 * seen;
	// the paseo: a warm field, a paler and greyer band round it, dark blue-grey tiles let in
	if ( pvZone > 1.5 ) gAlbedo *= vec3( 1.1, 1.1, 1.11 );
	else if ( pvZone > 0.5 ) gAlbedo *= vec3( 0.97, 0.95, 0.905 );
	if ( pvZone > 0.5 ) {
		// Where everybody walks: two darker, dirtier tracks along the middle, wandering a little, broken up by
		// the slabs they cross (some hold the dirt, some were replaced).
		float wander = ( gNa.r - 0.5 ) * 5.0;
		float track = 1.0 - smoothstep( 1.2, 4.6, abs( abs( pvAt.x + wander ) - 2.6 ) );
		float core = 1.0 - smoothstep( 0.3, 1.6, abs( abs( pvAt.x + wander ) - 2.6 ) );
		float held = 0.85 + 0.15 * gHash( pvCell + 29.1 );
		gAlbedo *= 1.0 - ( 0.1 * track + 0.05 * core ) * held * ( 1.0 - pvInlay );
		gRough = mix( gRough, gRough * 0.9, core * held * 0.6 );
	}
	gAlbedo *= mix( vec3( 1.0 ), vec3( 0.58, 0.63, 0.72 ), pvInlay );
	gRough = mix( gRough, gRough * 0.85, pvInlay );
	#ifdef G_MACRO
		// grey stains half a meter and a few meters across; the noise's own mipmaps fade them with distance
		gAlbedo *= 1.0 - 0.05 * smoothstep( 0.55, 0.85, gNb.r * 0.6 + gNa.a * 0.4 );
		gAlbedo *= 1.0 - 0.04 * smoothstep( 0.68, 0.9, gNb.b * 0.5 + gNb.a * 0.5 );
	#endif
	// dirt gathers along the joints: a hand's width of darker concrete beside each
	float grime = ( 1.0 - smoothstep( 0.0, 0.12, min( d.x, d.y ) ) ) * ( 0.35 + 0.65 * gNb.g );
	gAlbedo *= 1.0 - 0.04 * grime * seen * ( 1.0 - pvInlay );
	// old chewing gum: dark spots two to five centimeters across, one to every other square meter or so
	vec2 gumAt = vGPos.xz * 2.0;
	vec2 gumCell = floor( gumAt );
	vec2 gumOff = gumAt - gumCell - 0.5 - ( vec2( gHash( gumCell + 1.1 ), gHash( gumCell + 8.3 ) ) - 0.5 ) * 0.8;
	float gumR = 0.012 + 0.014 * gHash( gumCell + 4.2 );                      // its radius, meters
	float gum = step( gHash( gumCell + 13.7 ), 0.14 ) * clamp( ( gumR - length( gumOff ) * 0.5 ) / pvPx + 0.5, 0.0, 1.0 ) * min( 1.0, 2.0 * gumR / pvPx );
	gAlbedo *= 1.0 - 0.45 * gum * ( 1.0 - pvInlay );
	gAlbedo *= 1.0 - jointDark * joint;
	gRough = mix( gRough, 0.97, joint );
	#ifdef G_NORMALS
		// the two walls of the groove lean toward its middle
		vec2 lean = step( 0.5, pvFq ) * 2.0 - 1.0;
		gN += gToGrid( vec2( lean.x * cov.x, - lean.y * cov.y ) * ( 0.5 * ( 1.0 - pvInlay ) ), pvE1, pvE2 );
	#endif
}
#endif

#ifdef G_LAWN
if ( ( gFlags & 4 ) != 0 ) {
	// THE BLADES REPEAT THIS BLOCK: grass/system.ts VERT_BLADE has the colour line for line, grass/field.ts
	// scatter() the edge band number for number. Change all three together.
	// The lawn's slow weather, features 10 to 20 m across: r how well the mower's stripes show, g thirst, b wear.
	vec4 gNc = textureLod( uGNoise, gGrid * 0.0031 + vec2( 0.61, 0.23 ), 0.0 );
	// clumps half a meter across
	gAlbedo *= mix( 0.89, 1.11, gNb.a * 0.6 + gNb.r * 0.4 );
	// Mowing: neighbouring passes of a 1.4 m deck lean opposite ways and catch the light differently. Faint,
	// a little off the straight line, and gone where the lawn has grown out since.
	float tri = abs( fract( gGrid.y / 2.8 + ( gNa.a - 0.5 ) * 0.1 ) - 0.5 ) * 4.0 - 1.0;
	float seen = clamp( 1.4 / ( gFw.y * 3.0 ), 0.0, 1.0 );
	gAlbedo *= 1.0 + 0.04 * clamp( tri * 2.5, - 1.0, 1.0 ) * smoothstep( 0.3, 0.75, gNc.r ) * seen;
	// thirsty patches, broad and gone to straw
	float dry = smoothstep( 0.52, 0.86, gNa.b * 0.55 + gNc.g * 0.3 + gNb.b * 0.15 );
	gAlbedo = mix( gAlbedo, gAlbedo * vec3( 1.42, 1.16, 0.74 ), dry * 0.6 );
	// clover: darker and bluer, a meter or so across
	float clover = smoothstep( 0.6, 0.78, gNa.a * 0.45 + gNb.g * 0.55 ) * ( 1.0 - dry );
	gAlbedo = mix( gAlbedo, gAlbedo * vec3( 0.6, 0.84, 0.7 ), clover * 0.75 );
	// Wear, where feet cut across: inside the lawn thin grass with earth showing through; in the edge band it
	// decides between grass up to the edging cut and a ragged strip of bare earth with thin grass behind it.
	float worn = gNc.b * 0.5 + gNa.r * 0.5;
	float soil = smoothstep( 0.7, 0.9, worn ) * ( 0.25 + 0.45 * gNb.g );
	float cut = 0.0;
	if ( vGEdge < 0.999 ) {
		float wear = smoothstep( 0.5, 0.78, worn );
		float ragged = vGEdge * 0.3 + ( gNb.r - 0.5 ) * 0.10 + ( gNb.a - 0.5 ) * 0.05;
		float bare = 1.0 - smoothstep( 0.03, 0.09, ragged - mix( - 0.06, 0.13, wear ) );
		float thin = ( 1.0 - smoothstep( 0.05, 0.3, ragged ) ) * 0.45 * mix( 0.35, 1.0, wear ) * ( 1.0 - smoothstep( 0.8, 1.0, vGEdge ) );
		soil = max( soil, max( bare, thin ) );
		gRough = mix( gRough, 1.0, bare );
		// the edging cut: a dark line of earth, a finger wide, along every lawn edge
		cut = 1.0 - smoothstep( 0.012, 0.04, vGEdge * 0.3 + ( gNb.r - 0.5 ) * 0.02 );
	}
	gAlbedo = mix( gAlbedo, uGSoil * ( 0.75 + 0.5 * gNb.g ), soil );
	gAlbedo = mix( gAlbedo, uGSoil * 0.45, cut );
}
#endif

#ifdef G_WATER
if ( ( gFlags & 8 ) != 0 && ! gWall ) {
	vec2 px = dFdx( vGPos.xz );
	vec2 py = dFdy( vGPos.xz );
	vec2 r1 = textureGrad( uGNoise, vGPos.xz * 0.11 + vec2( 0.013, 0.007 ) * uGTime, px * 0.11, py * 0.11 ).rg - 0.5;
	vec2 r2 = textureGrad( uGNoise, vGPos.xz * 0.27 - vec2( 0.011, - 0.017 ) * uGTime, px * 0.27, py * 0.27 ).ba - 0.5;
	gN = ( r1 + r2 ) * 0.16;
	gRough = 0.07;
	gSky = 1.0;
}
#endif

#ifdef G_MACRO
if ( ( gId == ${SURF.asphalt} || gId == ${SURF.road} || gId == ${SURF.parking} ) && ! gWall ) {
	// Asphalt as a city keeps it: laid at different times, cut open and patched, its cracks sealed with tar.
	gAlbedo *= mix( 0.88, 1.1, gNa.a * 0.6 + gNb.r * 0.4 );
	// repair patches: at most one to a plot of 11 by 17 m, square to the street, newer and darker, tar round the edge
	vec2 plot = vec2( 11.0, 17.0 );
	vec2 pi = floor( gGrid / plot );
	vec2 pf = gGrid - pi * plot;
	float has = step( gHash( pi + 2.3 ), 0.34 );
	vec2 psz = vec2( 1.2 + 2.8 * gHash( pi + 9.1 ), 1.6 + 5.4 * gHash( pi + 4.7 ) );
	vec2 pctr = plot * 0.5 + ( vec2( gHash( pi + 1.7 ), gHash( pi + 6.3 ) ) - 0.5 ) * ( plot - psz - 0.8 );
	vec2 pq2 = abs( pf - pctr ) - psz * 0.5;
	float pin = max( pq2.x, pq2.y );                         // meters outside the patch, negative inside
	float patchIn = has * clamp( 0.5 - pin / pvPx, 0.0, 1.0 );
	float tar = has * clamp( ( 0.03 - abs( pin ) ) / pvPx + 0.5, 0.0, 1.0 ) * min( 1.0, 0.06 / pvPx );
	gAlbedo *= mix( 1.0, mix( 0.7, 0.88, gHash( pi + 3.3 ) ), patchIn );
	gRough = mix( gRough, gRough * 0.93, patchIn );
	// sealed cracks: wandering lines of tar, here and there
	float cv = gNa.r - 0.5;                                  // the slow noise alone: long lines, no small rings
	float cm = abs( cv ) * pvPx / max( fwidth( cv ), 1e-6 );  // meters to the line
	tar = max( tar, clamp( ( 0.022 - cm ) / pvPx + 0.5, 0.0, 1.0 ) * min( 1.0, 0.044 / pvPx ) * smoothstep( 0.6, 0.72, gNa.g ) );
	gAlbedo *= 1.0 - 0.5 * tar;
	gRough = mix( gRough, 0.62, tar * 0.7 );
	if ( gId == ${SURF.parking} ) {
		// oil and tyre dirt where cars stand
		float oil = smoothstep( 0.66, 0.86, gNb.g * 0.55 + gNb.b * 0.45 );
		gAlbedo *= 1.0 - 0.3 * oil;
		gRough = mix( gRough, 0.55, oil * 0.5 );
	}
}
#endif

#ifdef G_CTX
{
	vec4 cx = texture( uGCtx, ( vGPos.xz - uGCtxBox.xy ) * uGCtxBox.zw );
	float toPlant = cx.r * uGCtxScale.x - uGCtxScale.y;      // meters to planted ground, negative inside it
	float toWall = cx.g * uGCtxScale.z - uGCtxScale.w;       // meters to a building's wall, negative under the building
	float crown = cx.b;
	gLane = cx.a;
	// curbs stay clean and light: they are what draws the street's edge
	bool hard = ( gId >= ${SURF.concrete} && gId <= ${SURF.parking} ) || gId == ${SURF.court} || gId == ${SURF.steps} || gId == ${SURF.urban};
	if ( hard && ! gWall ) {
		// earth and leaves washed and kicked out of the beds: a ragged line, a finger to a hand wide, and faint
		float reach = mix( 0.03, 0.14, gNb.r * 0.6 + gNb.a * 0.4 );
		float dirt = ( 1.0 - smoothstep( 0.0, reach + pvPx, toPlant ) ) * reach / ( reach + pvPx );
		gAlbedo = mix( gAlbedo, uGSoil * ( 0.8 + 0.5 * gNb.g ), dirt * ( 0.16 + 0.22 * gNb.b ) );
		gRough = mix( gRough, 1.0, dirt * 0.4 );
		// under a crown: fallen leaves and sap stain the paving
		gAlbedo *= 1.0 - 0.07 * crown * ( 0.4 + 0.6 * gNa.b );
		// the foot of a building: splashed and seldom swept
		float foot = 1.0 - smoothstep( 0.0, 0.7, max( toWall, 0.0 ) );
		gAlbedo *= 1.0 - 0.14 * foot * ( 0.5 + 0.5 * gNb.g );
	}
	// How much of the sky is left (the grass blades take the same: grass/system.ts).
	gAo = ${CONTEXT_SKY_GLSL('toWall', 'crown')};
}
#endif

if ( gWall ) gAlbedo *= mix( 0.72, 1.0, vGEdge );   // grime at the foot of a curb or riser
diffuseColor.rgb = gAlbedo;
`;

/** Replaces <normal_fragment_maps>: tangent frame from the street grid (or the wall), no UV derivatives. */
const FRAG_NORMAL = /* glsl */ `
{
	vec3 t = gWall ? vec3( gNw.z, 0.0, - gNw.x ) : vec3( uGRot.x, 0.0, - uGRot.y );
	t = normalize( t - gNw * dot( gNw, t ) );
	vec3 b = cross( gNw, t );
	vec2 nxy = clamp( gN, - 0.95, 0.95 );
	vec3 nw = normalize( t * nxy.x + b * nxy.y + gNw * sqrt( max( 0.05, 1.0 - dot( nxy, nxy ) ) ) );
	normal = normalize( ( viewMatrix * vec4( nw, 0.0 ) ).xyz );
}
`;

const FRAG_EMISSIVE = /* glsl */ `
#ifdef G_WATER
if ( gSky > 0.0 ) {
	float ndv = saturate( dot( normal, normalize( vViewPosition ) ) );
	float fres = 0.02 + 0.98 * pow( 1.0 - ndv, 5.0 );
	totalEmissiveRadiance += uGSky * fres;
	diffuseColor.rgb *= 1.0 - fres;
}
#endif
`;

/** The ground's fragment code with layers (layer.ts) laid over it, the first one undermost. Without any it is the code above, unchanged. */
export function withLayers(layers: GroundLayer[]): { pars: string; surface: string; late: string } {
  let pars = FRAG_PARS;
  let surface = FRAG_SURFACE;
  let late = '';
  for (const l of layers) {
    pars = `${pars}\n#ifdef ${l.define}\n${l.pars}\n#endif\n`;
    surface = surface.replace(HAND_OVER, () => `#ifdef ${l.define}\n${l.main}\n#endif\n${HAND_OVER}`);
    if (l.late) late += `\n#ifdef ${l.define}\n${l.late}\n#endif\n`;
  }
  return { pars, surface, late };
}

/** Four channels of tiling value noise, two octaves each. */
function makeNoise(): DataTexture {
  const size = NOISE_SIZE;
  const data = new Uint8Array(size * size * 4);
  const lattice = (x: number, y: number, period: number, seed: number): number => {
    const xi = Math.floor(x);
    const yi = Math.floor(y);
    const fx = x - xi;
    const fy = y - yi;
    const sx = fx * fx * (3 - 2 * fx);
    const sy = fy * fy * (3 - 2 * fy);
    const at = (i: number, j: number): number => unit(hash2i(((i % period) + period) % period, ((j % period) + period) % period, seed));
    const a = at(xi, yi);
    const b = at(xi + 1, yi);
    const c = at(xi, yi + 1);
    const d = at(xi + 1, yi + 1);
    return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
  };
  for (let c = 0; c < 4; c++) {
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const v = y / size;
        const n = 0.68 * lattice(u * 16, v * 16, 16, 101 + c * 7) + 0.32 * lattice(u * 32, v * 32, 32, 211 + c * 7);
        // value noise bunches around 0.5: stretch it so the full range is used
        data[(y * size + x) * 4 + c] = Math.max(0, Math.min(255, Math.round(255 * (0.5 + (n - 0.5) * 1.7))));
      }
    }
  }
  const t = new DataTexture(data, size, size, RGBAFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.minFilter = LinearMipmapLinearFilter;
  t.magFilter = LinearFilter;
  t.generateMipmaps = true;
  t.colorSpace = NoColorSpace;
  t.needsUpdate = true;
  return t;
}

/** Decode one image file to RGBA bytes, top row first, with no colour management. */
async function decode(ctx: GameContext, path: string, px: number): Promise<Uint8ClampedArray> {
  const blob = await fetchBlob(ctx, path);
  const bitmap = await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  const canvas: OffscreenCanvas | HTMLCanvasElement = typeof OffscreenCanvas !== 'undefined' ? new OffscreenCanvas(px, px) : Object.assign(document.createElement('canvas'), { width: px, height: px });
  const c2d = canvas.getContext('2d', { willReadFrequently: true }) as OffscreenCanvasRenderingContext2D | CanvasRenderingContext2D | null;
  if (!c2d) throw new Error('no 2D canvas to decode textures with');
  c2d.drawImage(bitmap, 0, 0, px, px);
  bitmap.close();
  return c2d.getImageData(0, 0, px, px).data;
}

function arrayTexture(data: Uint8Array, px: number, srgb: boolean, anisotropy: number): DataArrayTexture {
  const t = new DataArrayTexture(data, px, px, LAYERS);
  t.format = RGBAFormat;
  t.type = UnsignedByteType;
  t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace;
  t.wrapS = t.wrapT = RepeatWrapping;
  t.minFilter = LinearMipmapLinearFilter;
  t.magFilter = LinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = anisotropy;
  // The pixels are only needed for the upload: let the 2 to 25 MB go afterwards.
  t.onUpdate = () => {
    (t.image as { data: Uint8Array | null }).data = null;
  };
  t.needsUpdate = true;
  return t;
}

/** A context map of one pixel: open ground, far from everything. */
function openGround(): DataTexture {
  const t = new DataTexture(new Uint8Array([255, 255, 0, 0]), 1, 1, RGBAFormat, UnsignedByteType);
  t.colorSpace = NoColorSpace;
  t.needsUpdate = true;
  return t;
}

export function createGroundMaterial(ctx: GameContext, gridAngle: number, wanted: number = ALL_FEATURES): GroundMaterial {
  const quality = ctx.quality;
  // Low: one sample per surface instead of two, and no ripples.
  const allowed = quality === 'low' ? ALL_FEATURES & ~(FEATURE.stochastic | FEATURE.context) : ALL_FEATURES;
  const plan = TEXTURE_PLAN[quality];

  const surf = new Float32Array(SURF_COUNT * 4);
  const color = new Float32Array(SURF_COUNT * 3);
  const rough = new Float32Array(SURF_COUNT * 4);
  for (let s = 0; s < SURF_COUNT; s++) {
    const l = LOOKS[s as SurfId];
    surf.set([l.layer, 1 / l.tile, l.flags, l.joint || 1], s * 4);
    color.set(l.color, s * 3);
    rough.set([l.rough[0], l.rough[1], l.contrast, 0], s * 4);
  }
  const gain = new Float32Array(LAYERS * 3).fill(1);
  const noise = makeNoise();
  const blank = (srgb: boolean): DataArrayTexture => {
    const t = new DataArrayTexture(new Uint8Array(4 * LAYERS).fill(128), 1, 1, LAYERS);
    t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace;
    t.needsUpdate = true;
    return t;
  };
  const uniforms = {
    uGAlbedo: { value: blank(true) },
    uGNrm: { value: blank(false) },
    uGNoise: { value: noise },
    uGSurf: { value: surf },
    uGColor: { value: color },
    uGRough: { value: rough },
    uGGain: { value: gain },
    uGRot: { value: [Math.cos(gridAngle), Math.sin(gridAngle)] },
    uGSoil: { value: [...LAWN_SOIL_COLOR] },
    uGSky: { value: [0.33, 0.42, 0.6] },
    uGTime: { value: 0 },
    uGPaseoA: { value: [PASEO_7TH.center[0], PASEO_7TH.center[1], Math.cos((PASEO_7TH.bearing * Math.PI) / 180), Math.sin((PASEO_7TH.bearing * Math.PI) / 180)] },
    uGPaseoB: { value: [PASEO_7TH.halfWidth, PASEO_7TH.halfLength, PASEO_7TH.border, PASEO_7TH.pitch] },
    uGPaseoC: { value: [PASEO_7TH.phase[0], PASEO_7TH.phase[1], PASEO_7TH.inlay / 2, 1] },
    uGCtx: { value: null as DataTexture | null },
    uGCtxBox: { value: [0, 0, 1, 1] },
    uGCtxScale: { value: [2, 0, 5, 0] }, // of `openGround()`: 2 m to planting, 5 m to a wall, no crown
  };
  const share = (): void => {
    Object.assign(sharedContext, { texture: uniforms.uGCtx.value, box: uniforms.uGCtxBox.value, scale: uniforms.uGCtxScale.value });
    sharedContext.version++;
  };
  // The map comes after the player can walk. Until then one pixel stands in for it: the programs of the ground and the
  // grass are built with a map from the start, because building them again would stop the picture for a second.
  if (allowed & FEATURE.context) {
    uniforms.uGCtx.value = openGround();
    share();
  }

  const material = new MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 0 });
  material.name = 'nature:ground';
  material.customProgramCacheKey = () => (groundLayer.layer ? `${groundLayer.layer.define}:${groundLayer.version}` : '') + (groundWear.layer ? `+${groundWear.layer.define}` : '');
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    const layers = [groundLayer.layer, groundWear.layer].filter((l) => l !== null);
    for (const l of layers) Object.assign(shader.uniforms, l.uniforms);
    const { pars, surface, late } = withLayers(layers);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>\n${VERT_PARS}`).replace('#include <begin_vertex>', `#include <begin_vertex>\n${VERT_MAIN}`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${pars}`)
      .replace('#include <map_fragment>', surface)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = gRough;')
      .replace('#include <normal_fragment_maps>', FRAG_NORMAL)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\n${FRAG_EMISSIVE}`)
      // the context map's sky share: light from the sky and the surroundings only, never the sun
      .replace('#include <aomap_fragment>', '#include <aomap_fragment>\nreflectedLight.indirectDiffuse *= gAo;\nreflectedLight.indirectSpecular *= gAo;' + late);
  };

  let texturesOn = false;
  let contextOn = false; // the real map is in
  let features = 0;
  let textureBytes = Math.round((NOISE_SIZE * NOISE_SIZE * 4 * 4) / 3);
  const baseDefines = { ...material.defines };
  const apply = (mask: number, force = false): void => {
    let m = mask & allowed;
    if (!texturesOn) m &= ~(FEATURE.textures | FEATURE.normals | FEATURE.stochastic);
    if (!(m & FEATURE.textures)) m &= ~(FEATURE.normals | FEATURE.stochastic);
    if (m === features && material.version > 0 && !force) return;
    features = m;
    const defines: Record<string, unknown> = { ...baseDefines };
    for (const key of Object.keys(FEATURE) as (keyof typeof FEATURE)[]) if (m & FEATURE[key]) defines[DEFINE[key]] = '';
    if (groundLayer.layer) defines[groundLayer.layer.define] = '';
    if (groundWear.layer) defines[groundWear.layer.define] = '';
    material.defines = defines;
    material.needsUpdate = true;
  };
  let wantedNow = wanted;
  let disposed = false;
  apply(wanted);
  const recompile = (): void => apply(wantedNow, true);
  groundLayer.materials.add(recompile);

  const loaded = (async (): Promise<boolean> => {
    try {
      if (!hasFile(ctx, `${DIR}ground.json`)) throw new Error('ground.json is not there (run labs/nature/tools/build-textures.mjs)');
      const manifest = await fetchJson<TextureManifest>(ctx, `${DIR}ground.json`);
      const byName = new Map(manifest.layers.map((l) => [l.name, l]));
      const pa = plan.albedo.px;
      const pn = plan.nrm.px;
      const albedo = new Uint8Array(pa * pa * 4 * LAYERS);
      const nrm = new Uint8Array(pn * pn * 4 * LAYERS);
      await Promise.all(
        TEX_NAMES.map(async (name, i) => {
          const layer = byName.get(name);
          const fa = layer?.files[plan.albedo.file]?.albedo;
          const fn = layer?.files[plan.nrm.file]?.nrm;
          if (!layer || !fa || !fn) throw new Error(`layer "${name}" has no ${plan.albedo.file} or ${plan.nrm.file} files`);
          const [a, n] = await Promise.all([decode(ctx, DIR + fa, pa), decode(ctx, DIR + fn, pn)]);
          albedo.set(a, i * pa * pa * 4);
          nrm.set(n, i * pn * pn * 4);
          for (let c = 0; c < 3; c++) gain[i * 3 + c] = 1 / Math.max(0.004, layer.meanLinear[c]!);
        }),
      );
      if (disposed) return false;
      const anisotropy = anisotropyOf(ctx);
      const old = [uniforms.uGAlbedo.value, uniforms.uGNrm.value];
      uniforms.uGAlbedo.value = arrayTexture(albedo, pa, true, anisotropy);
      uniforms.uGNrm.value = arrayTexture(nrm, pn, false, anisotropy);
      for (const t of old) t.dispose();
      textureBytes += Math.round((pa * pa * 4 * LAYERS * 4) / 3) + Math.round((pn * pn * 4 * LAYERS * 4) / 3);
      texturesOn = true;
      apply(wantedNow);
      return true;
    } catch (e) {
      console.warn(`[nature] ground textures not loaded, flat colours stay: ${(e as Error).message}`);
      return false;
    }
  })();

  return {
    material,
    get features() {
      return features;
    },
    setFeatures(mask) {
      wantedNow = mask;
      apply(mask);
    },
    textureBytes: () => textureBytes,
    setSky(r, g, b) {
      uniforms.uGSky.value[0] = r;
      uniforms.uGSky.value[1] = g;
      uniforms.uGSky.value[2] = b;
    },
    setTime(seconds) {
      uniforms.uGTime.value = seconds;
    },
    setContext(pixels, at) {
      if (disposed || quality === 'low') return;
      const planted = at.planes[0];
      const walls = at.planes[1];
      if (!planted || !walls) return;
      const t = new DataTexture(pixels, at.width, at.height, RGBAFormat, UnsignedByteType);
      t.wrapS = t.wrapT = ClampToEdgeWrapping;
      t.minFilter = t.magFilter = LinearFilter;
      t.generateMipmaps = false;
      t.colorSpace = NoColorSpace;
      // the pixels are only needed for the upload: let the 22 MB go afterwards
      t.onUpdate = () => {
        (t.image as { data: Uint8Array | null }).data = null;
      };
      t.needsUpdate = true;
      uniforms.uGCtx.value?.dispose();
      uniforms.uGCtx.value = t;
      uniforms.uGCtxBox.value = [at.x0, at.z0, 1 / (at.width * at.step), 1 / (at.height * at.step)];
      uniforms.uGCtxScale.value = [255 * planted.unit, planted.zero * planted.unit, 255 * walls.unit, walls.zero * walls.unit];
      if (!contextOn) textureBytes += at.width * at.height * 4;
      contextOn = true;
      share();
    },
    loaded,
    dispose() {
      disposed = true;
      if (sharedContext.texture === uniforms.uGCtx.value && sharedContext.texture) {
        sharedContext.texture = null;
        sharedContext.version++;
      }
      uniforms.uGCtx.value?.dispose();
      groundLayer.materials.delete(recompile);
      uniforms.uGAlbedo.value.dispose();
      uniforms.uGNrm.value.dispose();
      noise.dispose();
      material.dispose();
    },
  };
}
