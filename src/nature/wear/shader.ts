/**
 * What years of use do to the ground, added to the ground material inside the corner (shared/corner.ts) only.
 *
 * Two mask pictures (pipeline/wear/masks.py) say where; four tiling square meters of relief (pipeline/wear/detail.py) say how it
 * looks up close; everything between a hand and a few meters comes from the noise the ground has already read. The code runs right
 * before the ground hands over its colour (ground/layer.ts) and may change gAlbedo, gRough, gN and gAo.
 *
 * Cost per pixel inside the corner: two masks and one small noise always; one relief sample while a pixel is under 24 mm, a second
 * one where something lies on the surface. Two reads of the mirror picture and one of the sky in open water. Outside the corner: one
 * comparison.
 */
import { CORNER } from '../../../shared/corner';
import { SURF } from '../ground/surfaces';

/** Puddles with a mirror picture of their own (masks.py: SETTLED). */
export const POOLS = 4;

export const WEAR_DEFINE = 'G_WEAR';

/** The masks' first corner and their size in meters (masks.py: BOX, PX). */
export const MASK_BOX = { x: 165, z: -155.04, width: 90, depth: 90 } as const;

const f = (n: number): string => (Number.isInteger(n) ? `${n}.0` : String(n));

export const WEAR_PARS = /* glsl */ `
uniform highp sampler2DArray uWearA;    // layer 0: r litter, g dirt, b water (25 mm at 1), a over 0.5 grass creeping in, under 0.45 walked on
                                        // layer 1: what stands round each puddle, seen from its water, by day, then by lamplight (labs/wear/mirror.ts)
uniform sampler2D uWearB;               // r meters to a drop (0.5 = at it, more = upper side), g exposed aggregate, b damp, a cracked
uniform highp sampler2DArray uWearD;    // relief: rg normal, b height, a tone; 0 aggregate, 1 concrete, 2 litter, 3 grass
uniform float uWearOn;                  // 0 until the pictures are there, then up to 1
uniform vec4 uWearP[ ${POOLS} ];               // x, z of the puddles; z: 1 / exposure by day and by night in the first two; w: ground light by day
vec4 wearDetail( vec2 at, vec2 dx, vec2 dy, float layer ) {
	vec4 d = textureGrad( uWearD, vec3( at, layer ), dx, dy );
	d.rg = d.rg * 2.0 - 1.0;
	return d;
}
`;

export const WEAR_MAIN = /* glsl */ `
float wWet = 0.0;                                                  // open water, for WEAR_LATE
vec2 wIn = min( vGPos.xz - vec2( ${f(CORNER.minX)}, ${f(CORNER.minZ)} ), vec2( ${f(CORNER.maxX)}, ${f(CORNER.maxZ)} ) - vGPos.xz );
float wK = clamp( min( wIn.x, wIn.y ) / ${f(CORNER.blend)}, 0.0, 1.0 ) * uWearOn;
if ( wK > 0.0 ) {
	vec3 wAlbedo = gAlbedo;
	float wRough = gRough;
	vec2 wN = gN;
	float wAo = 1.0;
	const vec2 WS = vec2( ${f(1 / MASK_BOX.width)}, ${(1 / MASK_BOX.depth).toFixed(8)} );
	vec2 wAt = ( vGPos.xz - vec2( ${f(MASK_BOX.x)}, ${f(MASK_BOX.z)} ) ) * WS;
	vec4 wa = textureGrad( uWearA, vec3( wAt, 0.0 ), gWx * WS, gWy * WS );
	vec4 wb = textureGrad( uWearB, wAt, gWx * WS, gWy * WS );
	vec4 wf = textureGrad( uGNoise, gGrid * 0.63 + vec2( 0.17, 0.71 ), gDx * 0.63, gDy * 0.63 );   // hand-sized noise
	float wPx = min( length( gDx ), length( gDy ) );                 // a pixel across, meters
	float wNear = 1.0 - smoothstep( 0.009, 0.024, wPx );
	bool wHard = ( gId >= ${SURF.concrete} && gId <= ${SURF.asphalt} ) || gId == ${SURF.curb} || gId == ${SURF.steps} || gId == ${SURF.slab};
	bool wBed = gId == ${SURF.base} || gId == ${SURF.garden} || gId == ${SURF.treeWell};
	if ( gWall ) {
		// Curbs and risers: rubber from tires and shoes along the top, splashed dirt below, chips out of the edge.
		float rub = textureGrad( uGNoise, gGrid * vec2( 0.11, 1.9 ), gDx * vec2( 0.11, 1.9 ), gDy * vec2( 0.11, 1.9 ) ).g;
		wAlbedo *= 1.0 - 0.42 * smoothstep( 0.55, 0.8, rub ) * smoothstep( 0.35, 0.8, vGEdge );
		wAlbedo = mix( wAlbedo, uGSoil * 1.3, ( 1.0 - smoothstep( 0.0, 0.55, vGEdge + ( wf.r - 0.5 ) * 0.5 ) ) * 0.5 );
		float chip = smoothstep( 0.68, 0.76, wf.b * 0.6 + wf.g * 0.4 ) * smoothstep( 0.7, 0.98, vGEdge );
		wAlbedo = mix( wAlbedo, vec3( 0.4, 0.37, 0.32 ), chip * 0.6 );
		wRough = mix( wRough, 1.0, chip );
	} else {
		float wH = 0.5;                                              // relief of the bare surface, 0 to 1
		if ( wHard ) {
			bool wPave = gPave;
			if ( gId == ${SURF.slab} ) {
				// under the canopy the campus ground has plain concrete: the walk's slabs run on below it
				wPave = true;
				pvSp = vec2( 1.5 );
				pvCell = floor( gGrid / 1.5 );
				pvFq = gGrid / 1.5 - pvCell;
				vec2 dj = min( pvFq, 1.0 - pvFq ) * 1.5;
				wAlbedo *= 1.12 * ( 1.0 - 0.55 * clamp( ( 0.005 - min( dj.x, dj.y ) ) / pvPx + 0.5, 0.0, 1.0 ) * max( min( 1.0, 0.01 / pvPx ), 0.5 ) );
			}
			vec2 wjv = min( pvFq, 1.0 - pvFq ) * pvSp;
			float wJoint = wPave ? min( wjv.x, wjv.y ) : 1.0;        // meters to the nearest joint
			float h1 = gHash( pvCell + 41.7 );
			float h2 = gHash( pvCell + 63.1 );
			float slabs = wPave ? clamp( pvSp.x / ( pvPx * 3.0 ), 0.0, 1.0 ) : 0.0;
			// Slabs aged apart; one in fourteen was poured again, a little paler, and one in nine has gone dark.
			// Wear lies where people are: in the lanes, round planters, steps and tables, and in a few old patches. The rest stays clean.
			float feet = min( wa.a / 0.45, 1.0 ) * step( wa.a, 0.47 );
			float used = clamp( smoothstep( 0.08, 0.6, feet ) + 0.8 * wa.g + 0.8 * wb.b + 0.55 * smoothstep( 0.62, 0.75, gNb.g * 0.6 + gNb.a * 0.4 ), 0.12, 1.0 );
			float fresh = step( 0.93, h1 ) * slabs;
			float old = step( h1, 0.11 ) * slabs;
			wAlbedo *= 1.0 + ( ( h2 - 0.5 ) * 0.1 - 0.1 * old ) * slabs;
			wAlbedo = mix( wAlbedo, wAlbedo * vec3( 1.05, 1.055, 1.07 ), fresh );
			float aged = ( 1.0 - 0.3 * fresh ) * used;
			// Weather: broad grey drifts, blotches with a tide line round them, a darker frame along the joints.
			wAlbedo *= 1.0 - 0.17 * aged * smoothstep( 0.4, 0.78, gNa.b * 0.55 + gNb.g * 0.45 );
			float blot = gNb.r * 0.6 + gNa.a * 0.25 + wf.g * 0.15;
			float inside = smoothstep( 0.6, 0.65, blot );
			wAlbedo *= 1.0 - aged * ( 0.12 * inside + 0.1 * inside * ( 1.0 - smoothstep( 0.65, 0.7, blot ) ) );
			wAlbedo *= 1.0 - 0.17 * aged * ( 1.0 - smoothstep( 0.0, 0.2 + 0.25 * gNb.b, wJoint ) ) * ( 0.3 + 0.7 * wf.r ) * slabs;
			wAlbedo *= 1.0 + ( wf.a - 0.5 ) * 0.11 * ( 0.4 + 0.6 * aged );
			// Where everybody walks, from the openings of the plaza to the doors: darker, greyer and rubbed smooth.
			feet = smoothstep( 0.12, 0.75, feet * ( 0.75 + 0.5 * gNb.b ) );
			wAlbedo *= mix( vec3( 1.0 ), vec3( 0.7, 0.685, 0.67 ), feet * ( 1.0 - 0.4 * fresh ) );
			wRough = mix( wRough, wRough * 0.82, feet );
			// Exposed aggregate on the dining terrace, with the darker and lighter bands that run out from the building.
			float peb = wb.g;
			if ( peb > 0.02 ) {
				float u = ( vGPos.x - 225.69 ) * 0.86030 - ( vGPos.z + 139.98 ) * 0.50979;
				float du = mod( u + 59.4 + 4.8, 9.6 ) - 4.8;
				float lu = mod( u + 57.0 + 4.8, 9.6 ) - 4.8;
				float band = clamp( ( 0.225 - abs( du ) ) / pvPx + 0.5, 0.0, 1.0 );
				float pale = clamp( ( 0.85 - abs( lu ) ) / pvPx + 0.5, 0.0, 1.0 );
				wAlbedo *= mix( 1.0, mix( mix( 0.84, 0.6, band ), 1.05, pale ), peb );
			}
			if ( wNear > 0.0 ) {
				// each slab takes its own piece of the picture
				vec2 dat = gGrid * ( peb > 0.5 ? 1.0 : 0.83 ) + ( wPave ? vec2( h1, h2 ) * 7.0 : vec2( 0.0 ) );
				float ds = peb > 0.5 ? 1.0 : 0.83;
				vec4 wd = wearDetail( dat, gDx * ds, gDy * ds, peb > 0.5 ? 0.0 : 1.0 );
				wH = mix( 0.5, wd.b, wNear );
				vec3 ton = peb > 0.5 ? mix( vec3( 0.45, 0.42, 0.4 ), vec3( 1.6, 1.52, 1.4 ), wd.a ) : vec3( 0.72 + 0.56 * wd.a );
				wAlbedo *= mix( vec3( 1.0 ), ton, wNear );
				wN = mix( wN, wN * 0.5 + wd.rg * ( peb > 0.5 ? 0.9 : 1.0 ), wNear );
				wAo *= mix( 1.0, 0.62 + 0.38 * smoothstep( 0.0, 0.45, wd.b ), wNear );
				wRough = mix( wRough, peb > 0.5 ? mix( 0.98, 0.62, wd.b ) : clamp( wRough + ( 0.5 - wd.a ) * 0.3, 0.45, 1.0 ), wNear );
			}
			if ( wPave ) {
				// Cracks: a line or two across a slab, more of them over roots and where the ground has settled.
				vec2 q = pvFq - 0.5;
				float turn = step( 0.5, fract( h1 * 17.0 ) );
				q = mix( q, q.yx, turn );
				float wob = ( wf.r - 0.5 ) * 0.07 + ( gNb.b - 0.5 ) * 0.24;
				float line = abs( q.x + q.y * ( h2 - 0.5 ) * 1.3 + ( h2 - 0.5 ) * 0.4 + wob ) * pvSp.x;
				float fork = max( abs( q.y - q.x * 0.8 + 0.1 + wob * 1.3 ) * pvSp.x, step( q.x, - 0.02 ) );
				float has = step( fract( h2 * 13.7 ), 0.13 + 0.6 * wb.a ) * ( 1.0 - fresh );
				line = min( line, mix( 1.0, fork, step( fract( h1 * 5.3 ), 0.4 ) ) );
				float wide = 0.0022 + 0.004 * wf.b;
				float crack = has * clamp( ( wide - line ) / pvPx + 0.5, 0.0, 1.0 ) * max( min( 1.0, 2.0 * wide / pvPx ), 0.5 ) * slabs;
				wAlbedo *= 1.0 - 0.62 * crack;
				wAlbedo *= 1.0 - 0.1 * has * ( 1.0 - smoothstep( 0.0, 0.05, line ) ) * slabs;
				wAo *= 1.0 - 0.6 * crack;
				// Joints fill with earth, and here and there with moss.
				float fill = ( 1.0 - smoothstep( 0.004, 0.012 + 0.03 * max( wa.g, wf.r - 0.45 ) + pvPx, wJoint ) ) * smoothstep( 0.35, 0.65, gNb.a * 0.5 + wa.g * 0.8 );
				wAlbedo = mix( wAlbedo, mix( uGSoil * 0.9, vec3( 0.05, 0.075, 0.025 ), smoothstep( 0.6, 0.75, gNa.g * 0.5 + wf.g * 0.5 ) ), fill * 0.6 * slabs );
			}
			// Edges over a drop: worn round and pale, bitten here and there; dirt collects at the foot.
			float e = ( wb.r - 0.5 ) * 0.8;
			if ( e > 0.0 && e < 0.09 ) {
				float bite = smoothstep( 0.0, 0.012, 0.05 * smoothstep( 0.52, 0.85, wf.b * 0.55 + wf.r * 0.45 ) - e + 0.004 );
				wAlbedo *= 1.0 + 0.16 * ( 1.0 - smoothstep( 0.02, 0.07, e ) );
				wAlbedo = mix( wAlbedo, vec3( 0.27, 0.235, 0.19 ) * ( 0.65 + 0.7 * wf.a ), bite * 0.75 );
				wRough = mix( wRough, 1.0, bite );
			}
		} else if ( wBed && wNear > 0.0 ) {
			// Beds: loose bark and leaves with depth between them.
			vec2 r = vec2( gGrid.x * 0.83 - gGrid.y * 0.56, gGrid.x * 0.56 + gGrid.y * 0.83 );
			vec4 wd = wearDetail( r, vec2( gDx.x * 0.83 - gDx.y * 0.56, gDx.x * 0.56 + gDx.y * 0.83 ), vec2( gDy.x * 0.83 - gDy.y * 0.56, gDy.x * 0.56 + gDy.y * 0.83 ), 2.0 );
			float lies = smoothstep( 0.25, 0.6, wd.b ) * wNear * ( 0.35 + 0.65 * smoothstep( 0.35, 0.65, gNb.r ) );
			wAlbedo = mix( wAlbedo, mix( vec3( 0.045, 0.028, 0.016 ), vec3( 0.27, 0.18, 0.1 ), wd.a ), lies * 0.75 );
			wN = mix( wN, vec2( wd.r * 0.83 - wd.g * 0.56, wd.r * 0.56 + wd.g * 0.83 ), lies );
			wAo *= mix( 1.0, 0.5 + 0.5 * smoothstep( 0.05, 0.5, wd.b ), wNear );
			wH = mix( 0.5, wd.b, wNear );
		}

		// Earth: dust and footprints on paving, a trodden, paler path where people cut across a bed or lawn.
		float earth = wHard
			? smoothstep( 0.2, 1.0, wa.g * 1.1 + ( wf.r - 0.5 ) * 0.2 + ( gNb.g - 0.5 ) * 0.35 + ( 0.5 - wH ) * 0.3 ) * smoothstep( 0.02, 0.15, wa.g ) * 0.55
			: smoothstep( 0.25, 0.62, wa.g + ( wf.g - 0.5 ) * 0.4 );
		vec3 soil = uGSoil * ( wHard ? 1.25 : 1.75 ) * ( 0.72 + 0.56 * wf.b );
		wAlbedo = mix( wAlbedo, soil, earth );
		wRough = mix( wRough, 1.0, earth );
		wN *= 1.0 - 0.6 * earth;

		// Things lying on the surface come in by their height: first the tallest chips and blades, then the rest.
		float lit = wa.r * step( 0.03, wa.r );
		float cre = wHard ? max( 0.0, wa.a * 2.0 - 1.0 ) : 0.0;
		if ( ! wBed && max( lit, cre ) > 0.0 ) {
			bool blade = cre > lit;
			float amt = max( lit, cre );
			vec2 r = blade ? gGrid * 1.6 : vec2( gGrid.x * 0.83 - gGrid.y * 0.56, gGrid.x * 0.56 + gGrid.y * 0.83 );
			vec2 rx = blade ? gDx * 1.6 : vec2( gDx.x * 0.83 - gDx.y * 0.56, gDx.x * 0.56 + gDx.y * 0.83 );
			vec2 ry = blade ? gDy * 1.6 : vec2( gDy.x * 0.83 - gDy.y * 0.56, gDy.x * 0.56 + gDy.y * 0.83 );
			vec4 wd = wearDetail( r, rx, ry, blade ? 3.0 : 2.0 );
			float soft = mix( 0.3, 0.07, wNear );
			float t = 1.0 - amt * ( blade ? 1.0 : 0.85 );
			float on = smoothstep( t - soft, t + soft, wd.b ) * smoothstep( 0.02, 0.12, amt );
			vec3 what = blade ? uGColor[ ${SURF.lawn} ] * mix( 0.55, 1.75, wd.a ) : mix( vec3( 0.05, 0.03, 0.018 ), vec3( 0.31, 0.21, 0.115 ), wd.a );
			wAlbedo *= 1.0 - 0.28 * smoothstep( t - soft - 0.25, t, wd.b ) * ( 1.0 - on );    // its shade on the paving
			wAlbedo = mix( wAlbedo, what, on );
			wRough = mix( wRough, 0.92, on );
			wN = mix( wN, blade ? wd.rg : vec2( wd.r * 0.83 - wd.g * 0.56, wd.r * 0.56 + wd.g * 0.83 ), on * wNear );
		}

		// Water from the sprinklers: damp paving, darker and smoother, and a film with the sky in it where it cannot run off.
		float damp = smoothstep( 0.25, 0.75, wb.b + ( wf.g - 0.5 ) * 0.35 + ( 0.5 - wH ) * 0.2 ) * ( wHard ? 1.0 : 0.6 );
		wAlbedo *= mix( vec3( 1.0 ), vec3( 0.5, 0.485, 0.465 ), damp );
		wRough = mix( wRough, wRough * 0.62, damp );
		if ( wHard && wa.b > 0.004 ) {
			float film = wa.b * 25.0 - ( wH - 0.4 ) * 0.9 - ( wf.r - 0.5 ) * 0.7;     // millimeters over the relief
			float wet = smoothstep( 0.35, 0.8, film );                    // water ends at a line, not in a haze
			wAlbedo *= mix( 1.0, 0.62, wet );
			wRough = mix( wRough, 0.045, wet );
			wN *= 1.0 - wet;
			wAo = mix( wAo, 1.0, wet );
			wWet = wet * wK;
		}
	}
	gAlbedo = mix( gAlbedo, wAlbedo, wK );
	gRough = mix( gRough, wRough, wK );
	gN = mix( gN, wN, wK );
	gAo *= mix( 1.0, wAo, wK );
}
`;

/**
 * After the lights: open water mirrors what stands round it, and the sky between. The picture was taken from the middle of the
 * puddle; a cylinder of 9 m round it puts right what the eye sees from the side. By day it follows the light on the ground, at
 * night the lamps.
 */
export const WEAR_LATE = /* glsl */ `
#ifdef LC_LIT
if ( wWet > 0.002 ) {
	int near = 0;
	for ( int i = 1; i < ${POOLS}; i++ ) if ( distance( vGPos.xz, uWearP[ i ].xy ) < distance( vGPos.xz, uWearP[ near ].xy ) ) near = i;
	vec3 eye = normalize( cameraPosition - vGPos );
	vec2 stir = ( textureLod( uGNoise, vGPos.xz * 0.35, 1.0 ).rg - 0.5 ) * 0.005;      // hardly a breath of wind
	vec3 ray = reflect( - eye, normalize( vec3( stir.x, 1.0, stir.y ) ) );
	ray.y = max( ray.y, 0.001 );
	float flat2 = max( length( ray.xz ), 0.001 );
	vec2 go = ray.xz / flat2;
	vec2 from = vGPos.xz - uWearP[ near ].xy;
	float b = dot( from, go );
	float far = - b + sqrt( max( b * b + 81.0 - dot( from, from ), 0.0 ) );
	vec2 hit = from + go * far;
	float up = atan( ray.y / flat2 * far, 9.0 ) / ${((70 * Math.PI) / 180).toFixed(5)};
	vec2 at = vec2( atan( hit.y, hit.x ) * 0.15915494 + 0.5, ( float( near ) + clamp( 1.0 - pow( up, 0.6666667 ), 0.004, 0.996 ) ) / ${f(POOLS * 2)} );
	vec4 day = textureLod( uWearA, vec3( at, 1.0 ), 0.0 );
	vec4 lamp = textureLod( uWearA, vec3( at.x, at.y + 0.5, 1.0 ), 0.0 );
	day.rgb *= day.rgb;
	lamp.rgb *= lamp.rgb;
	vec3 seen = day.rgb / ( 1.0 - max( day.r, max( day.g, day.b ) ) ) * uWearP[ 0 ].z * dot( lcU[ LC_U_GROUND ].rgb, vec3( 0.2126, 0.7152, 0.0722 ) ) / uWearP[ 0 ].w
		+ lamp.rgb / ( 1.0 - max( lamp.r, max( lamp.g, lamp.b ) ) ) * uWearP[ 1 ].z * lcU[ LC_U_NIGHT ].y;
	seen += lcSkyAt( ray, 0.0 ) * ( 1.0 - day.a * step( up, 1.0 ) );
	// Fresnel, lifted: a picture on a screen shows less of a faint reflection than the eye does.
	float k = min( 0.08 + 1.9 * pow( 1.0 - max( eye.y, 0.0 ), 5.0 ), 0.94 ) * wWet;
	reflectedLight.directDiffuse *= 1.0 - k;
	reflectedLight.indirectDiffuse *= 1.0 - k;
	reflectedLight.indirectSpecular = mix( reflectedLight.indirectSpecular, seen * k, wWet );
}
#endif
`;
