/**
 * THE SHADER PART of the corner at final quality (shared/corner.ts). Runs only while the corner is on: it is loaded then, and it
 * adds text to three's chunks behind `#ifdef CD_ON`, in front of the surface layer's (src/surfaces/chunks.ts).
 *
 *   CD_CONCRETE  the Student Union's su_concrete: board-marked or cast concrete from the shared sheets, by half of its picture
 *   CD_PANEL     su_panel: one panel of the sheet per panel of the building
 *   CD_SCREEN    su_screen: the bent rim of each perforated panel
 *   CD_GLASS     su_glass: clear from inside and after dark, a dark mirror from outside by day
 *   CD_KIT       the new model: sheet by the kind of each piece (vertex alpha), and its own bake on the second UV set.
 *                Picture A is the glTF occlusion slot (light, read by src/light) with age in alpha, picture B `cdOwn`
 *
 * What each picture holds: blender/detail/sheets.py and blender/landmarks/student_union/corner.py.
 */
import { ShaderChunk } from 'three';

/** Order of the sheets in the array: two layers each, colour + wear, then normal + roughness + shade. */
export const SHEETS = ['board', 'precast', 'panel'] as const;

const PARS_VERTEX = /* glsl */ `
#ifdef CD_KIT
	varying vec2 vCdUv;
#endif
`;
const VERTEX = /* glsl */ `
#ifdef CD_KIT
	vCdUv = uv;
#endif
`;

const PARS = /* glsl */ `
#ifdef CD_ON
uniform mediump sampler2DArray cdMap;
uniform vec4 cdMean[ ${SHEETS.length} ]; // average colour of each sheet
uniform vec4 cdBox;  // min x, min z, max x, max z of the corner
uniform vec2 cdGo;   // 1 when the sheets are here, meters of blend at the border
#ifdef CD_KIT
	uniform sampler2D cdOwn;
	varying vec2 vCdUv;
#endif
// By sheet: how much of its wear, its relief and its colour changes is used. Metal panels are washed by the rain and lie flat.
const vec3 cdUse[ 3 ] = vec3[ 3 ]( vec3( 0.4, 0.2, 0.35 ), vec3( 0.5, 0.6, 0.8 ), vec3( 0.0, 0.08, 1.0 ) );
vec3 cdLinear( vec3 c ) { return mix( c / 12.92, pow( ( c + 0.055 ) / 1.055, vec3( 2.4 ) ), step( 0.04045, c ) ); }
/** The surface's own directions in which a set of UVs grows, as three does it but each of length 1. */
mat3 cdFrame( vec2 uv, vec3 n ) {
	vec3 q0 = dFdx( - vViewPosition ), q1 = dFdy( - vViewPosition );
	vec2 a = dFdx( uv ), b = dFdy( uv );
	vec3 p1 = cross( q1, n ), p0 = cross( n, q0 );
	vec3 t = p1 * a.x + p0 * b.x, s = p1 * a.y + p0 * b.y;
	return mat3( t * inversesqrt( max( dot( t, t ), 1e-20 ) ), s * inversesqrt( max( dot( s, s ), 1e-20 ) ), n );
}
/** How much of the corner's look this pixel gets. */
float cdHere() {
	vec3 p = cameraPosition - vViewPosition * mat3( viewMatrix );
	vec2 e = min( p.xz - cdBox.xy, cdBox.zw - p.xz );
	return cdGo.x * clamp( min( e.x, e.y ) / cdGo.y, 0.0, 1.0 );
}
#ifdef CD_GLASS
	float cdInside = 0.0; // 1: this pane is seen from inside the building
#endif
void cdAge( float age, inout vec3 c, inout float rough ) {
	float dirt = max( 0.0, 1.0 - 2.0 * age ), worn = max( 0.0, 2.0 * age - 1.0 );
	c *= mix( vec3( 1.0 ), vec3( 0.40, 0.36, 0.30 ), dirt );
	c = mix( c, min( c * 1.3 + 0.015, vec3( 0.9 ) ), worn );
	rough = mix( rough, 0.92, 0.5 * dirt );
}
#endif
`;

const MAIN = /* glsl */ `
#ifdef CD_ON
float cdW = cdGo.x;
{
	vec3 cdN = nonPerturbedNormal;
	#ifdef CD_KIT
	{
		cdW = 1.0;
		int cdKind = int( vColor.a * 255.0 + 0.5 );
		// paint, precast, board, panel, trim, metal, rubber, fabric, doors, light
		const float cdM[ 10 ] = float[ 10 ]( 0.05, 0.0, 0.0, 0.10, 0.30, 0.60, 0.0, 0.0, 0.20, 0.0 );
		const float cdR[ 10 ] = float[ 10 ]( 0.42, 0.85, 0.85, 0.42, 0.40, 0.33, 0.72, 0.90, 0.40, 0.25 );
		const float cdL[ 10 ] = float[ 10 ]( - 1.0, 1.0, 0.0, 2.0, - 1.0, - 1.0, - 1.0, - 1.0, - 1.0, - 1.0 );
		float cdRough = cdR[ cdKind ], cdMetal = cdM[ cdKind ], cdSheet = cdL[ cdKind ];
		vec3 cdC = diffuseColor.rgb;
		vec3 cdBump = vec3( 0.0 );
		if ( cdSheet >= 0.0 ) {
			vec2 cdUv = vec2( vCdUv.x, 1.0 - vCdUv.y );
			vec4 cdA = textureGrad( cdMap, vec3( cdUv, cdSheet * 2.0 ), dFdx( cdUv ), dFdy( cdUv ) );
			vec4 cdB = textureGrad( cdMap, vec3( cdUv, cdSheet * 2.0 + 1.0 ), dFdx( cdUv ), dFdy( cdUv ) );
			vec3 cdS = cdLinear( cdA.rgb );
			vec3 cdS2 = cdUse[ int( cdSheet ) ];
			cdC *= mix( vec3( 1.0 ), cdS / cdMean[ int( cdSheet ) ].rgb, cdS2.z );
			cdRough = cdB.z;
			cdAge( mix( 0.5, cdA.a, cdS2.x ), cdC, cdRough );
			cdC *= mix( 1.0, cdB.w, 0.8 * cdS2.z );
			mat3 cdF = cdFrame( vCdUv, cdN );
			cdBump += cdS2.y * ( cdF[ 0 ] * ( cdB.x * 2.0 - 1.0 ) + cdF[ 1 ] * ( cdB.y * 2.0 - 1.0 ) );
		}
		#ifdef USE_AOMAP
		{
			float cdOld = texture2D( aoMap, vAoMapUv ).a;
			vec4 cdO = texture2D( cdOwn, vAoMapUv );
			bool cdStone = cdKind == 1 || cdKind == 2;
			cdC = mix( cdC, cdStone ? cdC * 1.22 : vec3( 0.42 ), cdO.a * ( cdStone ? 1.0 : 0.7 ) );
			cdRough = clamp( cdRough + cdO.b * 2.0 - 1.0, 0.06, 1.0 );
			cdAge( cdOld, cdC, cdRough );
			cdMetal *= 1.0 - 0.7 * max( 0.0, 1.0 - 2.0 * cdOld );
			mat3 cdF = cdFrame( vAoMapUv, cdN );
			cdBump += cdF[ 0 ] * ( cdO.x * 2.0 - 1.0 ) + cdF[ 1 ] * ( cdO.y * 2.0 - 1.0 );
		}
		#endif
		diffuseColor.rgb = cdC;
		roughnessFactor = cdRough;
		metalnessFactor = cdMetal;
		normal = normalize( cdN + cdBump );
		#if NUM_DIR_LIGHTS > 0
			// Sun through the cloth of the parasols, seen from below.
			if ( cdKind == 7 ) totalEmissiveRadiance += cdC * directionalLights[ 0 ].color * ( 0.3 * RECIPROCAL_PI * max( 0.0, - dot( normal, directionalLights[ 0 ].direction ) ) );
		#endif
	}
	#else
	{
		cdW = cdHere();
		if ( cdW > 0.0 ) {
		#ifdef CD_GLASS
			// Done already: GLASS below.
		#elif defined( CD_SCREEN )
			vec2 cdCell = fract( vMapUv * 4.0 );
			vec2 cdE = ( 1.0 - smoothstep( 0.004, 0.012, cdCell ) ) - smoothstep( 0.988, 0.996, cdCell );
			mat3 cdF = cdFrame( vMapUv, normal );
			normal = normalize( normal - cdW * 0.8 * ( cdF[ 0 ] * cdE.x + cdF[ 1 ] * cdE.y ) );
			diffuseColor.rgb *= 1.0 - 0.3 * cdW * max( abs( cdE.x ), abs( cdE.y ) );
		#else
			vec2 cdUv = vec2( vMapUv.x, 1.0 - vMapUv.y );
			#ifdef CD_CONCRETE
				bool cdBoard = cdUv.y > 0.5;
				float cdSheet = cdBoard ? 0.0 : 1.0;
				vec3 cdOld = cdBoard ? vec3( 0.352, 0.327, 0.283 ) : vec3( 0.479, 0.462, 0.418 );
				cdUv.y *= 2.0;
			#else
				float cdSheet = 2.0;
				vec3 cdOld = vec3( 0.716, 0.730, 0.738 );
			#endif
			vec2 cdT = vec2( cdUv.x, - cdUv.y );
			vec4 cdA = textureGrad( cdMap, vec3( cdT, cdSheet * 2.0 ), dFdx( cdT ), dFdy( cdT ) );
			vec4 cdB = textureGrad( cdMap, vec3( cdT, cdSheet * 2.0 + 1.0 ), dFdx( cdT ), dFdy( cdT ) );
			vec3 cdS2 = cdUse[ int( cdSheet ) ];
			vec3 cdC = cdOld * mix( vec3( 1.0 ), cdLinear( cdA.rgb ) / cdMean[ int( cdSheet ) ].rgb, cdS2.z ) * mix( 1.0, cdB.w, 0.8 * cdS2.z );
			float cdRough = cdB.z;
			cdAge( mix( 0.5, cdA.a, cdS2.x ), cdC, cdRough );
			#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
				cdC *= vColor.rgb;
			#endif
			mat3 cdF = cdFrame( cdUv, cdN );
			vec3 cdNew = normalize( cdN + cdS2.y * ( cdF[ 0 ] * ( cdB.x * 2.0 - 1.0 ) + cdF[ 1 ] * ( cdB.y * 2.0 - 1.0 ) ) );
			diffuseColor.rgb = mix( diffuseColor.rgb, cdC, cdW );
			roughnessFactor = mix( roughnessFactor, cdRough, cdW );
			normal = normalize( mix( normal, cdNew, cdW ) );
		#endif
		}
	}
	#endif
}
#endif
`;

/** The sheet replaces the surface layer's grain here; its blotches, runs and dirt at the foot stay. */
const LESS: [string, string][] = [
  ['vec2 sfBump = ( sfTex.xy * 2.0 - 1.0 ) * sfA.z * sfNear;', 'sfBump *= 1.0 - cdW;'],
  ['float sfTone = 1.0 + sfB.x * ( sfTex.b - 0.5 ) * sfNear;', 'sfTone = mix( sfTone, 1.0, cdW );'],
  // Metal panels have no blotches either.
  ['sfTint *= 1.0 + sfB.y * sfBlotch * vec3( 0.12, 0.0, - 0.2 );', '#ifdef CD_PANEL\n\tsfTone = mix( sfTone, 1.0, 0.85 * cdW ); sfTint = mix( sfTint, vec3( 1.0 ), 0.85 * cdW );\n\t#endif'],
];

/** Light's glass (src/light/glass.ts) for CD_GLASS. The mirror picture is made for outside, so from inside little of it is left. */
const GLASS: [string, string][] = [
  ['lcMirrorShare = 0.085 + 0.1 * metalnessFactor;', `// The panes are one layer thick and their normals point out of the building.
		vec3 cdOut = normalize( vNormal );
		#ifdef FLIP_SIDED
			cdOut = - cdOut;
		#endif
		float cdPart = cdHere();
		float cdBehind = step( dot( cdOut, vViewPosition ), 0.0 );
		cdInside = cdPart * cdBehind;
		// Clear shop glass: by day a little less gets through than at night, and the mirror picture lies over the lit room.
		float cdDay = ( 1.0 - cdBehind ) * ( 1.0 - lcU[ LC_U_NIGHT ].x );
		// Two sheets of glass mirror more than one, and most of all along the front.
		float cdFlat = 1.0 - saturate( dot( cdOut, normalize( vViewPosition ) ) );
		lcMirrorShare = mix( lcMirrorShare, mix( lcMirrorShare, 0.12 + 0.4 * cdFlat * cdFlat * cdFlat, cdDay ), cdPart );
		lcMirrorShare = mix( lcMirrorShare, 0.03, cdInside );
		diffuseColor.a = mix( diffuseColor.a, min( diffuseColor.a, 0.12 + 0.06 * cdDay ), cdPart );`],
  ['if ( lcShare > 0.0 && abs( lcN.y ) < 0.6 ) lcMirror = mix( lcMirror, lcPaneMirror( lcP, lcN, lcV, lcSeed, lcSunFull, lcShade ) * lcOcc, lcShare );', `{
			// By day the mirrored tree tops stand out like cut paper: most of their contrast goes into a soft rise from dark to sky.
			float cdSoft = ( cdHere() - cdInside ) * ( 1.0 - lcU[ LC_U_NIGHT ].x ) * lcShare;
			vec3 cdTo = reflect( lcV, lcN );
			if ( cdSoft > 0.0 && cdTo.y > 0.0 ) {
				vec3 cdSky = lcSkyAt( cdTo, 1.0 ) * lcOcc;
				lcMirror = mix( lcMirror, cdSky * mix( 0.35, 1.0, smoothstep( 0.0, 0.45, cdTo.y ) ), 0.6 * cdSoft * smoothstep( 0.0, 0.08, cdTo.y ) );
			}
		}`],
  ['float a = mix( diffuseColor.a, 1.0, lcPane * mix( lcF, 1.0, lcOpen ) );', `a = mix( a, min( a, 0.2 ), cdInside * ( 1.0 - lcOpen ) );
		reflectedLight.directSpecular *= 1.0 - 0.8 * cdInside;
		reflectedLight.indirectSpecular *= 1.0 - 0.8 * cdInside;`],
];

let installed = false;

/** After installSurfaceChunks(). */
export function installExteriorChunks(): void {
  if (installed) return;
  installed = true;
  const c = ShaderChunk as Record<string, string>;
  let main = c.lights_physical_fragment as string;
  for (const [line, more] of LESS) {
    if (!main.includes(line)) throw new Error('corner: the surface layer has changed, see LESS in src/corner/exterior/shader.ts');
    main = main.replace(line, `${line}\n#ifdef CD_ON\n\t${more}\n#endif`);
  }
  c.lights_physical_fragment = `${MAIN}\n${main}`;
  c.lights_physical_pars_fragment = `${PARS}\n${c.lights_physical_pars_fragment}`;
  for (const [line, more] of GLASS) {
    const name = Object.keys(c).find((k) => c[k]!.includes(line));
    if (name) c[name] = c[name]!.replace(line, `${line}\n#ifdef CD_GLASS\n\t\t${more}\n#endif`);
    else console.warn('corner: glass keeps its ordinary look, src/light/glass.ts has changed or is not in use');
  }
  c.uv_pars_vertex = `${c.uv_pars_vertex}\n${PARS_VERTEX}`;
  c.uv_vertex = `${c.uv_vertex}\n${VERTEX}`;
}
