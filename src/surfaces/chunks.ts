/**
 * THE SHADER PART of the shared detail layer. It is added to three's own shader chunks, behind `#ifdef SF_ON`, so any
 * standard material takes it by getting that define (enrol.ts) whatever else has patched it. Light's chunks stay as
 * they are: this text goes in front of `lights_physical_fragment` (colour, roughness, normal) and in front of
 * `aomap_fragment` (the foot of the wall, which needs the ground height that Light has worked out by then).
 *
 * Per pixel at medium: two texture reads. (1) the class's layer: normal x, y, height, roughness, at real scale, laid
 * in world space along the street grid. (2) the wear layer, 16 m across: blotches, streaks, grime, mottling.
 * Joints, painted-over patches and the dirt at the foot are arithmetic. High adds the colour layer and a second,
 * larger look at the grain that gives the wall its waves.
 *
 * The material's own colour is multiplied by something that averages 1, and glass or metal inside a material (smooth
 * or metallic pixels) is left alone, so each building keeps its colour and its lettering.
 */
import { ShaderChunk, ShaderLib } from 'three';

const PARS_VERTEX = /* glsl */ `
#ifdef SF_EDGE
	attribute vec2 sfEdge;
	varying vec2 vSfEdge;
#endif
`;

const VERTEX = /* glsl */ `
#ifdef SF_EDGE
	vSfEdge = sfEdge;
#endif
`;

const PARS = /* glsl */ `
#ifdef SF_ON
uniform mediump sampler2DArray sfMap;
uniform vec4 sfA; // layer of the grain, repeats per meter, relief, roughness swing
uniform vec4 sfB; // hollows, blotches, streaks under edges, dirt at the foot
uniform vec4 sfC; // joints: meters apart along the wall, up the wall, how dark; painted-over patches
uniform vec4 sfD; // colour layer (-1: none), how much of it, unused, streaks on open wall
uniform vec4 sfG; // street grid direction (cos, sin), strength of it all, meters at which the grain is gone
uniform vec4 sfH; // repeats of the wear layer per meter, unused, unused, unused
#ifdef SF_EDGE
	varying vec2 vSfEdge; // meters below the top of this piece of wall, and 1 where that is known
#endif
vec4 sfWear = vec4( 0.5 );
vec2 sfUv = vec2( 0.0 );  // meters along the surface
float sfPlane = 0.0;      // the same number all over one flat wall
float sfWallness = 0.0;   // 1 on walls, 0 on roofs and floors
float sfGate = 0.0;       // 0 where the material is glass or metal
float sfStreak = 0.0;     // how much darker the rain streaks make this pixel, if rain gets here
float sfHash( vec2 p ) {
	vec3 p3 = fract( vec3( p.xyx ) * 0.1031 );
	p3 += dot( p3, p3.yzx + 33.33 );
	return fract( ( p3.x + p3.y ) * p3.z );
}
#endif
`;

const MAIN = /* glsl */ `
#ifdef SF_ON
{
	sfGate = sfG.z * smoothstep( 0.28, 0.5, roughnessFactor ) * ( 1.0 - metalnessFactor );
	vec3 sfP = cameraPosition - vViewPosition * mat3( viewMatrix );
	// The flat face itself, not the smoothed normal: one way of laying the texture per triangle.
	vec3 sfFace = normalize( cross( dFdx( vViewPosition ), dFdy( vViewPosition ) ) ) * mat3( viewMatrix );
	vec2 sfGz = vec2( - sfG.y, sfG.x );
	vec2 sfQ = vec2( dot( sfP.xz, sfG.xy ), dot( sfP.xz, sfGz ) );
	vec2 sfTurn = abs( vec2( dot( sfFace.xz, sfG.xy ), dot( sfFace.xz, sfGz ) ) );
	vec3 sfT;
	vec3 sfBt = vec3( 0.0, 1.0, 0.0 );
	if ( abs( sfFace.y ) > 0.62 ) {
		sfUv = sfQ; sfT = vec3( sfG.x, 0.0, sfG.y ); sfBt = vec3( sfGz.x, 0.0, sfGz.y ); sfPlane = sfP.y; sfWallness = 0.0;
	} else if ( sfTurn.x > sfTurn.y ) {
		sfUv = vec2( sfQ.y, sfP.y ); sfT = vec3( sfGz.x, 0.0, sfGz.y ); sfPlane = sfQ.x; sfWallness = 1.0;
	} else {
		sfUv = vec2( sfQ.x, sfP.y ); sfT = vec3( sfG.x, 0.0, sfG.y ); sfPlane = sfQ.y; sfWallness = 1.0;
	}
	float sfNear = 1.0 - smoothstep( 0.3 * sfG.w, sfG.w, length( vViewPosition ) );

	vec4 sfTex = texture( sfMap, vec3( sfUv * sfA.y, sfA.x ) );
	// Each wall plane gets its own part of the wear layer, so two walls of a building never show the same stains.
	sfWear = texture( sfMap, vec3( ( sfUv + vec2( 7.3, 3.1 ) * sin( sfPlane * vec2( 0.37, 0.53 ) ) ) * sfH.x, 0.0 ) );
	vec2 sfBump = ( sfTex.xy * 2.0 - 1.0 ) * sfA.z * sfNear;
	float sfTone = 1.0 + sfB.x * ( sfTex.b - 0.5 ) * sfNear;
	vec3 sfTint = vec3( 1.0 );

	#ifdef SF_HIGH
	{
		// The same grain four times larger and turned: waves in the wall that still read from across the street.
		vec4 sfBig = texture( sfMap, vec3( sfUv.yx * sfA.y * 0.23 + vec2( 0.31, 0.73 ), sfA.x ) );
		sfBump += vec2( sfBig.y, sfBig.x ) * 2.0 - 1.0;
		sfBump *= 0.7;
		sfTone += 0.5 * sfB.x * ( sfBig.b - 0.5 );
		if ( sfD.x >= 0.0 ) {
			vec4 sfCol = texture( sfMap, vec3( sfUv * sfA.y, sfD.x ) );
			sfTint = mix( vec3( 1.0 ), sfCol.rgb * 2.0, sfD.y * sfNear );
			sfTone += sfB.x * ( sfCol.a - 0.5 ) * sfNear;
		}
	}
	#endif

	// Blotches meters across and mottling, warmer where darker.
	float sfBlotch = ( sfWear.r - 0.5 ) * 1.3 + ( sfWear.a - 0.5 ) * 0.9;
	sfTone += sfB.y * sfBlotch;
	sfTint *= 1.0 + sfB.y * sfBlotch * vec3( 0.12, 0.0, - 0.2 );
	// Rain streaks on open wall, and the longer ones under copings, ledges and sills.
	sfTone -= sfD.w * sfWallness * smoothstep( 0.55, 0.95, sfWear.g );
	#ifdef SF_EDGE
	{
		// Streaks come in groups with clean wall between them, and no two run equally far.
		float sfHere = smoothstep( 0.25, 0.7, sfWear.r );
		float sfLen = 0.12 + 3.2 * sfWear.g * sfWear.g * sfWear.g * ( 0.3 + 1.4 * sfWear.a );
		float sfRun = 1.0 - smoothstep( 0.0, sfLen, vSfEdge.x );
		float sfLine = 1.0 - smoothstep( 0.0, 0.12, vSfEdge.x );
		sfStreak = sfB.z * vSfEdge.y * sfWallness * ( 0.8 * sfRun * sfRun * sfHere + 0.2 * sfLine * ( 0.4 + 0.6 * sfHere ) );
		#ifndef LC_LIT
			sfTone -= sfStreak;
		#endif
	}
	#endif
	// Joints: thin dark grooves, at their true width close up and fading (not thickening) from far away.
	if ( sfC.z > 0.0 && sfWallness > 0.5 ) {
		vec2 sfStep = max( sfC.xy, vec2( 1e-3 ) );
		vec2 sfOff = ( fract( sfUv / sfStep + 0.5 ) - 0.5 ) * sfStep;
		vec2 sfPix = max( fwidth( sfUv ), vec2( 1e-5 ) );
		vec2 sfHalf = vec2( 0.007 );
		vec2 sfSeen = ( 1.0 - smoothstep( sfHalf - sfPix, sfHalf + sfPix, abs( sfOff ) ) ) * min( vec2( 1.0 ), 2.0 * sfHalf / sfPix ) * step( vec2( 0.01 ), sfC.xy );
		sfTone *= 1.0 - sfC.z * max( sfSeen.x, sfSeen.y );
		sfBump -= sfC.z * 2.0 * sfSeen * clamp( sfOff / sfHalf, - 1.0, 1.0 );
	}

	diffuseColor.rgb *= mix( vec3( 1.0 ), max( sfTone, 0.0 ) * sfTint, sfGate );
	roughnessFactor = clamp( roughnessFactor + sfGate * sfA.w * ( sfTex.a - 0.5 ) * 2.0 * sfNear, 0.04, 1.0 );
	normal = normalize( normal + sfGate * ( mat3( viewMatrix ) * ( sfT * sfBump.x + sfBt * sfBump.y ) ) );
}
#endif
`;

const AFTER_LIGHT = /* glsl */ `
#if defined( SF_ON ) && defined( LC_LIT )
{
	// Meters above the ground in front of the wall (Light's far map). Dirt is a darker surface, so it is taken from the
	// light that came off the wall; that is the same as having darkened the wall's colour before.
	float sfUp = lcP.y - lcF.b;
	float sfRag = 0.15 + 0.6 * sfWear.b * sfWear.b;
	float sfSplash = 1.0 - smoothstep( 0.0, sfRag, sfUp );
	float sfLow = 1.0 - smoothstep( 0.0, 2.4, sfUp );
	vec3 sfSoil = mix( vec3( 1.0 ), vec3( 0.52, 0.46, 0.38 ), sfB.w * sfSplash ) * ( 1.0 - 0.25 * sfB.w * sfLow );
	if ( sfC.w > 0.0 ) {
		// Painted-over patches: one may sit in each 5.3 m of wall, between knee and head height.
		vec2 sfCell = vec2( floor( sfUv.x / 5.3 ), floor( sfPlane * 0.5 + 0.5 ) );
		float sfR0 = sfHash( sfCell );
		float sfR1 = sfHash( sfCell + 17.3 );
		float sfR2 = sfHash( sfCell + 41.7 );
		float sfR3 = sfHash( sfCell + 73.1 );
		float sfMid = ( sfCell.x + 0.3 + 0.4 * sfR1 ) * 5.3;
		float sfWide = 0.4 + 1.1 * sfR2;
		float sfFrom = 0.25 + 0.6 * sfR3;
		float sfTall = 0.5 + 1.4 * sfR1 * sfR2;
		float sfIn = ( 1.0 - smoothstep( sfWide - 0.02, sfWide + 0.02, abs( sfUv.x - sfMid ) ) ) * smoothstep( sfFrom - 0.02, sfFrom + 0.02, sfUp ) * ( 1.0 - smoothstep( sfFrom + sfTall - 0.02, sfFrom + sfTall + 0.02, sfUp ) );
		sfSoil = mix( sfSoil, vec3( 1.0 + ( sfR3 - 0.45 ) * 0.1 ), sfIn * step( sfR0, sfC.w * 0.35 ) );
	}
	sfSoil = mix( vec3( 1.0 ), sfSoil, sfWallness * sfGate * step( - 1.5, sfUp ) );
	// No rain, no streaks: under a roof or deep between walls little sky is seen (Light's skyline, or the baked share).
	float sfSky = dot( 1.0 - lcS * lcS, vec4( 0.25 ) );
	#if defined( LC_BAKED ) && defined( USE_AOMAP )
		sfSky = min( sfSky, lcBakedSky * 1.6 );
	#endif
	sfSoil *= 1.0 - sfStreak * sfGate * smoothstep( 0.06, 0.24, sfSky );
	diffuseColor.rgb *= sfSoil;
	reflectedLight.directDiffuse *= sfSoil;
	reflectedLight.indirectDiffuse *= sfSoil;
}
#endif
`;

let installed = false;

/** Add the layer to three's chunks. Safe to call any number of times, before or after Light installs its own. */
export function installSurfaceChunks(): void {
  if (installed) return;
  installed = true;
  const chunks = ShaderChunk as Record<string, string>;
  const frag = ShaderLib.standard.fragmentShader;
  const vert = ShaderLib.standard.vertexShader;
  for (const [text, name] of [[frag, 'lights_physical_pars_fragment'], [frag, 'lights_physical_fragment'], [frag, 'aomap_fragment'], [vert, 'uv_pars_vertex'], [vert, 'uv_vertex']] as const) {
    if (!text.includes(`#include <${name}>`)) throw new Error(`surfaces: three's standard shader no longer includes <${name}>`);
  }
  const order = ['roughnessmap_fragment', 'metalnessmap_fragment', 'normal_fragment_maps', 'lights_physical_fragment', 'lights_fragment_begin', 'aomap_fragment'].map((n) => frag.indexOf(`#include <${n}>`));
  if (order.some((at, i) => at < 0 || (i > 0 && at < (order[i - 1] as number)))) throw new Error("surfaces: the order of three's standard fragment shader has changed");
  chunks.lights_physical_pars_fragment = `${PARS}\n${chunks.lights_physical_pars_fragment}`;
  chunks.lights_physical_fragment = `${MAIN}\n${chunks.lights_physical_fragment}`;
  chunks.aomap_fragment = `${AFTER_LIGHT}\n${chunks.aomap_fragment}`;
  chunks.uv_pars_vertex = `${chunks.uv_pars_vertex}\n${PARS_VERTEX}`;
  chunks.uv_vertex = `${chunks.uv_vertex}\n${VERTEX}`;
}
