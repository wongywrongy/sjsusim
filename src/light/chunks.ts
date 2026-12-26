/**
 * One light for every material: the shader side.
 *
 * three.js builds each material's shader from named chunks. This file replaces a few of them, once, before the first
 * shader is compiled, so every standard, physical, Lambert, Phong and toon material in the game (whoever made it) gets
 *   - sun shadows from the cascades near the player and from the height map beyond them,
 *   - sky light in four directions, cut off by the buildings around the point, with the light the ground and the
 *     opposite walls throw back,
 *   - reflections of the sky above the local skyline and of walls and ground below it,
 *   - lamp light at night, without any three.js lights,
 *   - haze, the film curve and dithering.
 * Basic, point, line and sprite materials get the last line only.
 *
 * Materials keep working with onBeforeCompile patches as long as those leave `lights_fragment_begin`,
 * `lights_fragment_maps` and `tonemapping_fragment` in place. ShaderMaterials are not changed; the ones that include
 * three's own tone mapping and fog chunks get the same film curve and a plain fog of a matching color.
 */
import { ShaderChunk, ShaderLib } from 'three';
import { FILM_GLSL } from './film';
import { GLASS_BLEND, GLASS_F0, GLASS_GLSL, GLASS_LIGHT, GLASS_MATERIAL, GLASS_SUN, PANE_FRAGMENT_PARS, PANE_VERTEX, PANE_VERTEX_PARS } from './glass';
import { U, lcU, samplers } from './uniforms';

export interface ChunkOptions {
  /** Shadow filter: 4 or 9 filtered taps for near things, twice as many for far ones. */
  taps: 4 | 9;
  /** Lamps that can light one point. */
  lamps: 4 | 6 | 8;
  /** Look up how far each lamp reaches in every direction, so that light stops at walls. */
  lampReach: boolean;
  /** Steps of the mirror picture in window glass through the height map. */
  mirror: number;
  /** Read screen-space occlusion made from the last frame. */
  screenAO: boolean;
}

/** For any shader of ours that reads the shared uniforms: the array, the sky lookup and the haze. */
export const SHARED_GLSL = /* glsl */ `
#define LC_U_MAP ${U.MAP}
#define LC_U_MAP2 ${U.MAP2}
#define LC_U_SUN ${U.SUN}
#define LC_U_SUN2 ${U.SUN2}
#define LC_U_UP ${U.UP}
#define LC_U_WALL ${U.WALL}
#define LC_U_BLOCKED ${U.BLOCKED}
#define LC_U_GROUND ${U.GROUND}
#define LC_U_HAZE ${U.HAZE}
#define LC_U_VIEW ${U.VIEW}
#define LC_U_NIGHT ${U.NIGHT}
#define LC_U_LAMPS ${U.LAMPS}
#define LC_U_LAMPS2 ${U.LAMPS2}
#define LC_U_BAKED ${U.BAKED}
#define LC_U_DEBUG ${U.DEBUG}
#define LC_U_CASCADES ${U.CASCADES}
#define LC_U_PREV ${U.PREV}
#define LC_U_WINDOWS ${U.WINDOWS}
uniform highp vec4 lcU[ ${U.COUNT} ];
uniform sampler2D lcSky;

// The four sectors look along and across the street grid (bearings 59, 149, 239 and 329 degrees), as (x, z).
const vec2 LC_A = vec2( 0.857167, - 0.515038 );
const vec2 LC_B = vec2( 0.515038, 0.857167 );

/** Row of the sky panorama for the sine of an elevation: fine near the horizon. */
float lcRow( float y ) {
	float e = asin( clamp( y, - 1.0, 1.0 ) ) * 0.63661977;
	return 0.5 + 0.5 * sign( e ) * sqrt( abs( e ) );
}
vec3 lcSkyAt( vec3 d, float lod ) {
	return textureLod( lcSky, vec2( atan( d.z, d.x ) * 0.15915494, lcRow( d.y ) ), lod ).rgb;
}
/**
 * Color of a lot of air in this direction. The last degree above the horizon is all one color. Air in front of something
 * near is mostly in that thing's own shade, so the glare around the sun only builds up over kilometers.
 */
vec3 lcAir( vec3 d, float dist ) {
	return lcSkyAt( vec3( d.x, max( d.y, 0.014 ), d.z ), mix( 5.0, 1.5, smoothstep( 100.0, 2500.0, dist ) ) );
}
/** The city's own haze lies low and close: the first few hundred meters count more, so that rows of trees and buildings part. */
vec3 lcThrough( float d, float height ) {
	return exp( - lcU[ LC_U_HAZE ].rgb * ( d * exp( - max( 0.0, height ) * 0.0008 ) + 620.0 * ( 1.0 - exp( - d * 0.0035 ) ) * exp( - max( 0.0, height ) * 0.012 ) ) );
}
/** What lies past the modelled world: a flat city floor below the horizon (with its lights at night), sky above it. */
vec3 lcBeyond( vec3 d, float camY, vec3 tint ) {
	vec3 c = lcSkyAt( vec3( d.x, max( d.y, 0.014 ), d.z ), 0.0 );
	if ( d.y < - 0.0005 ) {
		float far = ( camY + 2.0 ) / - d.y;
		vec3 floor2 = lcU[ LC_U_GROUND ].rgb * 0.31830989 + vec3( 0.03, 0.02, 0.0105 ) * lcU[ LC_U_NIGHT ].y;
		c = mix( lcAir( d, far ), floor2 * tint, lcThrough( far, 0.5 * camY ) );
	}
	return c;
}
/** Air between the eye and a point: \`w\` is the world vector from the camera to it. */
vec3 lcHaze( vec3 c, vec3 w, float camY ) {
	float d = length( w );
	if ( d < 4.0 ) return c;
	vec3 dir = w / d;
	c = mix( lcAir( dir, d ), c, lcThrough( d, camY + 0.5 * w.y ) );
	// Before the far plane cuts it off, everything fades into what is behind it.
	float end = smoothstep( 0.62, 0.97, d / lcU[ LC_U_HAZE ].w );
	return end > 0.0 ? mix( c, lcBeyond( dir, camY, vec3( 1.0 ) ), end ) : c;
}
/** Exposed light squeezed into 0..1 so that averaging samples at an edge gives a smooth step. Undone by the post chain. */
vec3 lcPack( vec3 c ) {
	c = max( c, vec3( 0.0 ) ) * lcU[ LC_U_NIGHT ].w;
	return c / ( 1.0 + max( max( c.r, c.g ), c.b ) );
}
`;

const COMMON = (o: ChunkOptions) => /* glsl */ `
#ifdef LC_ON
#define LC_TAPS ${o.taps}
#define LC_LAMPS ${o.lamps}
${o.lampReach ? '#define LC_LAMP_REACH' : ''}
${o.screenAO ? '#define LC_AO' : ''}
${SHARED_GLSL}

#if defined( STANDARD ) || defined( LAMBERT ) || defined( PHONG ) || defined( TOON )
#define LC_LIT

uniform sampler2D lcFar;
uniform sampler2D lcGround;
uniform highp sampler3D lcVis;
uniform highp sampler2D lcLamp;
#ifdef LC_AO
uniform sampler2D lcAO;
#endif

vec3 lcP;        // world position
vec3 lcG;        // world normal of the surface itself, before normal maps
vec4 lcF;        // far map: (height below which the sun is blocked, distance to what blocks it: see lcSunLine), ground height, crown height
vec4 lcS;        // sine of the skyline in each sector
vec3 lcBounce;   // light leaving the ground below
float lcCover;   // tree crowns overhead
float lcOcc;     // creases and contact, from the last frame
/** Sunlight that has bounced off paving and walls into the shade: added after the baked map, which knows skylight only. */
vec3 lcFill = vec3( 0.0 );
#if defined( DOUBLE_SIDED ) && ( defined( ALPHA_TO_COVERAGE ) || defined( USE_ALPHATEST ) || defined( USE_ALPHAHASH ) )
#define LC_FOLIAGE
#endif
/**
 * HOOK for lawns and leaves: a material may set this, 0..1, before lights_fragment_begin. Standing blades catch low sun
 * that a flat surface would miss, and shine less.
 */
float lcLeafy = 0.0;
#ifdef LC_BAKED
float lcBakedSky;
#endif

void lcBegin( vec3 viewPosition, vec3 n ) {
	lcP = cameraPosition + viewPosition * mat3( viewMatrix );
	lcG = n * mat3( viewMatrix );
	// Stand a step off the wall: the maps are coarse, and a point on a wall must read the air in front of it.
	vec2 uv = ( lcP.xz + lcG.xz * 1.3 - lcU[ LC_U_MAP ].xy ) * lcU[ LC_U_MAP ].zw;
	lcF = textureLod( lcFar, uv, 0.0 );
	float h = max( 0.0, lcP.y - lcF.b );
	float layers = lcU[ LC_U_MAP2 ].y;
	float w = sqrt( clamp( ( h + 0.25 * max( lcG.y, 0.0 ) ) / lcU[ LC_U_MAP2 ].z, 0.0, 1.0 ) );
	lcS = textureLod( lcVis, vec3( uv, ( w * ( layers - 1.0 ) + 0.5 ) / layers ), 0.0 );
	// The higher up, the wider and the further out the piece of ground that lights a wall.
	vec4 g = textureLod( lcGround, ( lcP.xz + lcG.xz * ( 1.6 + 0.7 * h ) - lcU[ LC_U_MAP ].xy ) * lcU[ LC_U_MAP ].zw, clamp( log2( 1.0 + 0.6 * h ), 0.0, 6.0 ) );
	vec2 out2 = smoothstep( 0.485, 0.5, abs( uv - 0.5 ) );
	float outside = max( max( out2.x, out2.y ), 1.0 - lcU[ LC_U_MAP2 ].w );
	lcS *= 1.0 - outside;
	lcBounce = mix( g.rgb, lcU[ LC_U_GROUND ].rgb, outside );
	lcCover = g.a * smoothstep( 0.95, 0.3, h / max( lcF.a, 1.0 ) ) * ( 1.0 - outside );
	lcOcc = 1.0;
	#ifdef LC_AO
	{
		vec4 q = vec4( lcP, 1.0 );
		vec3 c = vec3( dot( lcU[ LC_U_PREV ], q ), dot( lcU[ LC_U_PREV + 1 ], q ), dot( lcU[ LC_U_PREV + 2 ], q ) );
		if ( c.z > 0.0 ) {
			vec2 s = c.xy / c.z * 0.5 + 0.5;
			vec2 a = textureLod( lcAO, min( s * lcU[ LC_U_PREV + 3 ].xy, lcU[ LC_U_PREV + 3 ].zw ), 0.0 ).rg;
			float in2 = step( max( abs( s.x - 0.5 ), abs( s.y - 0.5 ) ), 0.5 );
			// Only where the last frame saw this same surface.
			float same = in2 * smoothstep( 0.06, 0.02, abs( a.g / c.z - 1.0 ) );
			#ifdef LC_BAKED
				same *= 0.4; // the baked map already has the creases; this adds doors, props and people
			#endif
			#ifdef LC_FOLIAGE
				same *= 0.3; // leaves know their crown's own shade
			#endif
			lcOcc = 1.0 - ( 1.0 - a.r ) * same * lcU[ LC_U_BAKED ].w;
		}
	}
	#endif
}

/** Light arriving from the sky, the walls around and the ground, on a surface with this world normal. */
vec3 lcAmbient( vec3 n ) {
	float up = max( n.y, 0.0 );
	float side = length( n.xz );
	vec2 h = n.xz / max( side, 1e-4 );
	vec4 d = vec4( dot( h, LC_A ), dot( h, LC_B ), 0.0, 0.0 );
	d.zw = - d.xy;
	vec4 turn = max( vec4( 0.0 ), 0.293 + d * ( 0.85 + 0.27 * d ) ) * side;
	vec4 seeUp = 1.0 - lcS * lcS;
	vec4 seeSide = 1.0 - lcS * ( 1.27 - 0.27 * lcS * lcS );
	#ifdef LC_BAKED
		// The map knows exactly how much sky there is; the volume still knows in which direction.
		float have = dot( seeUp, vec4( 0.25 ) ) * up + dot( seeSide, turn ) * 0.5;
		float fix = lcBakedSky * ( up + side ) / max( have, 0.03 );
		seeUp = min( seeUp * fix, vec4( 1.0 ) );
		seeSide = min( seeSide * fix, vec4( 1.0 ) );
	#endif
	// By day: 1. Sky light comes through and between leaves, more of it than the crown's outline says.
	float day = smoothstep( 0.05, 0.4, lcU[ LC_U_GROUND ].w );
	float open = 1.0 - mix( 0.62, 0.4, day ) * lcCover;
	float seen = dot( mix( seeSide, seeUp, up ), vec4( 0.25 ) );
	lcFill = lcU[ LC_U_GROUND ].rgb * ( day * ( 1.0 - 0.7 * seen ) * ( 0.36 - 0.22 * n.y ) );
	vec4 a = seeUp * up * open;
	vec4 b = seeSide * turn * 0.7071 * open;
	vec4 c = ( ( 1.0 - seeUp ) * up + ( 1.0 - seeSide ) * turn ) * 0.25;
	vec3 e = lcU[ LC_U_UP ].rgb * a.x + lcU[ LC_U_UP + 1 ].rgb * a.y + lcU[ LC_U_UP + 2 ].rgb * a.z + lcU[ LC_U_UP + 3 ].rgb * a.w;
	e += lcU[ LC_U_WALL ].rgb * b.x + lcU[ LC_U_WALL + 1 ].rgb * b.y + lcU[ LC_U_WALL + 2 ].rgb * b.z + lcU[ LC_U_WALL + 3 ].rgb * b.w;
	e += lcU[ LC_U_BLOCKED ].rgb * c.x + lcU[ LC_U_BLOCKED + 1 ].rgb * c.y + lcU[ LC_U_BLOCKED + 2 ].rgb * c.z + lcU[ LC_U_BLOCKED + 3 ].rgb * c.w;
	e += lcBounce * ( 0.5 - 0.5 * n.y );
	return e * lcOcc * lcU[ LC_U_DEBUG ].x;
}

/** What a surface mirrors. View-space vectors in, radiance out. */
vec3 lcReflect( vec3 viewDir, vec3 normal, float roughness ) {
	vec3 r = reflect( - viewDir, normal );
	r = normalize( mix( r, normal, pow4( roughness ) ) ) * mat3( viewMatrix );
	vec3 sky = lcSkyAt( r, lcU[ LC_U_NIGHT ].z * roughness * ( 2.0 - roughness ) );
	// Asphalt and concrete mirror a smear of the whole sky: that is shade light too, so it gets the same white balance.
	sky = mix( sky, vec3( dot( sky, vec3( 0.2126, 0.7152, 0.0722 ) ) ), lcU[ LC_U_GROUND ].w * smoothstep( 0.35, 0.8, roughness ) );
	vec2 h = r.xz / max( length( r.xz ), 1e-4 );
	vec2 q = vec2( dot( h, LC_A ), dot( h, LC_B ) );
	vec4 w = vec4( max( q, vec2( 0.0 ) ), max( - q, vec2( 0.0 ) ) );
	w *= w;
	float line = dot( w, lcS );
	float soft = 0.02 + 0.45 * roughness;
	vec3 walls = ( lcU[ LC_U_BLOCKED ].rgb * w.x + lcU[ LC_U_BLOCKED + 1 ].rgb * w.y + lcU[ LC_U_BLOCKED + 2 ].rgb * w.z + lcU[ LC_U_BLOCKED + 3 ].rgb * w.w ) * RECIPROCAL_PI;
	vec3 c = mix( walls, sky, smoothstep( line - soft, line + soft, r.y ) );
	c = mix( c, lcBounce * RECIPROCAL_PI, smoothstep( soft, - soft, r.y ) );
	return c * ( 1.0 - 0.5 * lcCover ) * ( 1.0 - 0.75 * lcLeafy ) * lcOcc * lcU[ LC_U_DEBUG ].y;
}

/**
 * Sun shadow from the height map, good from about 100 m on. Tested two cells up the ray to the sun rather than at the
 * point itself: whatever shades that place shades the point too, and a wall cannot shade itself through a coarse cell.
 * Returns height above the shadow's edge and distance to what casts it, both in meters.
 */
vec2 lcSunLine() {
	vec4 l = lcU[ LC_U_SUN ];
	float step2 = 2.2 * lcU[ LC_U_MAP2 ].x;
	vec2 at = lcP.xz + l.xz / max( length( l.xz ), 1e-3 ) * step2;
	vec2 uv = ( at - lcU[ LC_U_MAP ].xy ) * lcU[ LC_U_MAP ].zw;
	vec2 out2 = step( 0.5, abs( uv - 0.5 ) );
	if ( max( out2.x, out2.y ) + 1.0 - lcU[ LC_U_MAP2 ].w > 0.5 ) return vec2( 1000.0, 0.0 );
	vec2 f = textureLod( lcFar, uv, 0.0 ).rg;
	return vec2( lcP.y + step2 * l.w - f.r, f.g + step2 );
}
float lcFarShadow( vec2 line ) {
	float w = 0.15 + ( line.y * lcU[ LC_U_SUN2 ].x ) / lcU[ LC_U_SUN2 ].y + 0.4 * lcU[ LC_U_MAP2 ].x * lcU[ LC_U_SUN ].w;
	return smoothstep( - w, w, line.x + 0.3 );
}

/** How much more a stand of leaves sends to the eye than a flat matte surface (Lommel-Seeliger over Lambert). */
float lcLeaves( float toLight, float toEye ) {
	return mix( 1.0, clamp( 1.3 / ( toLight + toEye + 0.1 ), 0.75, 3.2 ), lcLeafy );
}

/** One lamp's light on this point; false when it does not reach. */
bool lcLampLight( int id, out IncidentLight l ) {
	int width = textureSize( lcLamp, 0 ).x;
	int first = int( lcU[ LC_U_LAMPS2 ].y );
	int at = id * 2;
	vec4 a = texelFetch( lcLamp, ivec2( at % width, first + at / width ), 0 );
	vec4 b = texelFetch( lcLamp, ivec2( at % width + 1, first + at / width ), 0 );
	vec3 v = a.xyz - lcP;
	float d2 = dot( v, v );
	l.color = vec3( 0.0 );
	l.direction = vec3( 0.0, 1.0, 0.0 );
	l.visible = false;
	if ( d2 >= b.w * b.w ) return false;
	int row = int( lcU[ LC_U_LAMPS2 ].z );
	int t = id * 16;
	float d = sqrt( d2 );
	vec3 dir = v / d;
	float end = 1.0 - pow2( d2 / ( b.w * b.w ) );
	// The optics throw less straight down and more to the side, and next to nothing above the head.
	float shape = ( 0.62 + 0.9 * ( 1.0 - dir.y * dir.y ) ) * smoothstep( - 0.35, 0.12, dir.y );
	if ( b.w < 0.0 ) {
		// A floodlight: a beam with a soft edge instead of a lantern.
		vec4 aim = texelFetch( lcLamp, ivec2( t % width, row + t / width ), 0 );
		shape = smoothstep( aim.w, 1.0, dot( - dir, aim.xyz ) );
	}
	#ifdef LC_LAMP_REACH
	else {
		// Clear distance around the lamp in 64 directions.
		float turn = fract( atan( - v.z, - v.x ) * 0.15915494 ) * 64.0 - 0.5;
		int i0 = int( floor( turn ) );
		int i1 = ( i0 + 1 ) & 63;
		i0 = i0 & 63;
		int k0 = t + i0 / 4;
		int k1 = t + i1 / 4;
		float r0 = texelFetch( lcLamp, ivec2( k0 % width, row + k0 / width ), 0 )[ i0 & 3 ];
		float r1 = texelFetch( lcLamp, ivec2( k1 % width, row + k1 / width ), 0 )[ i1 & 3 ];
		float reach = mix( r0, r1, fract( turn ) );
		end *= smoothstep( 1.2, - 0.6, length( v.xz ) - reach );
	}
	#endif
	// A lantern is not a point: leaves that hang against it would burn out if it were. Street lights keep off what is close even more.
	l.color = b.rgb * ( a.w * lcU[ LC_U_NIGHT ].y * end * end * shape / ( d2 + ( b.w > 0.0 ? max( 3.5, 0.16 * a.w - 4.0 ) : 3.5 ) ) );
	l.direction = mat3( viewMatrix ) * dir;
	l.visible = true;
	return true;
}
/**
 * Lamplight as it leaves a surface. Under a warm lamp a leaf sends back almost no blue, which a screen shows as neon
 * lime; a photograph shows a quiet olive. What is green and has no blue loses part of its color, and the brightest is held back.
 */
vec3 lcLampTone( vec3 c ) {
	float w = smoothstep( 0.74, 0.96, c.g / max( c.r, 1e-5 ) ) * smoothstep( 0.45, 0.25, c.b / max( c.g, 1e-5 ) );
	float l = dot( c, vec3( 0.2126, 0.7152, 0.0722 ) );
	return mix( c, mix( vec3( l ) * vec3( 1.06, 1.0, 0.86 ), c, 0.5 ) / ( 1.25 + 3.2 * l ), w );
}
${GLASS_GLSL(o.mirror)}
#endif
#endif
`;

const rounded = (x: number) => x.toFixed(4);
/** Even spread of `n` points over a disc, as GLSL lines that add up `term(x, y, k)`. */
const disc = (n: number, term: (x: string, y: string, k: number) => string) =>
  Array.from({ length: n }, (_, k) => {
    const r = Math.sqrt((k + 0.5) / n);
    const a = k * 2.399963 + 0.6;
    return `\ts += ${term(rounded(r * Math.cos(a)), rounded(r * Math.sin(a)), k)};`;
  }).join('\n');
/**
 * What is nearer than these distances (m, toward the sun) counts as near and gets a crisp shadow; what is farther gets the
 * wide half-shadow of the sun's disc. Four limits instead of one, so that nothing jumps where a wall passes from one to the other.
 */
const NEAR = [2, 3.4, 5.8, 10];

const SHADOWS = (o: ChunkOptions) => /* glsl */ `
#if defined( LC_ON ) && defined( LC_LIT ) && defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0 && defined( SHADOWMAP_TYPE_PCF )
#define LC_CASCADED
const vec4 LC_NEAR = vec4( ${NEAR.map((x) => x.toFixed(1)).join(', ')} );

/**
 * Where this point lies in cascade \`i\`: place in the atlas and depth. It is moved toward the sun, just far enough that
 * a filter \`r\` texels wide does not meet the surface itself. Moving it that way instead of along the surface keeps every
 * shadow edge in place, so that the cascades agree where they meet.
 */
vec3 lcPlace( int i, float ndl, float r ) {
	int a = LC_U_CASCADES + i * 4;
	vec4 info = lcU[ a + 3 ];
	// As far as a tap reaches: the filter and one texel's diagonal. Where the sun only grazes a surface, off the surface too.
	float m = ( ${o.taps === 4 ? '1.1' : '1.42'} * r + 1.5 ) * info.x;
	float tan2 = sqrt( max( 0.0, 1.0 - ndl * ndl ) ) / max( ndl, 0.04 );
	vec4 w = vec4( lcP + lcU[ LC_U_SUN ].xyz * m * min( tan2, 1.6 ) + lcG * m * ( 0.1 + 1.1 * smoothstep( 1.2, 3.0, tan2 ) ), 1.0 );
	return vec3( dot( lcU[ a ], w ), dot( lcU[ a + 1 ], w ), dot( lcU[ a + 2 ], w ) );
}
/** Share of the sun that gets past what lies around \`c\`, within \`r\` (atlas units), as seen from the depths \`z\`. */
#define LC_TAP( x, y, d ) textureLod( map, vec3( c + r * vec2( x, y ), d ), 0.0 )
float lcCrisp( sampler2DShadow map, vec2 c, vec4 z, float r ) {
${o.taps === 4 ? `	return 0.25 * ( LC_TAP( - 1.0, - 0.4, z.x ) + LC_TAP( 0.4, - 1.0, z.y ) + LC_TAP( 1.0, 0.4, z.z ) + LC_TAP( - 0.4, 1.0, z.w ) );` : `	return 0.25 * LC_TAP( 0.0, 0.0, z.y )
		+ 0.125 * ( LC_TAP( 1.0, 0.0, z.x ) + LC_TAP( - 1.0, 0.0, z.y ) + LC_TAP( 0.0, 1.0, z.z ) + LC_TAP( 0.0, - 1.0, z.w ) )
		+ 0.0625 * ( LC_TAP( 1.0, 1.0, z.x ) + LC_TAP( - 1.0, - 1.0, z.z ) + LC_TAP( 1.0, - 1.0, z.w ) + LC_TAP( - 1.0, 1.0, z.w ) );`}
}
/** The same in a wide disc. */
float lcWide( sampler2DShadow map, vec2 c, vec4 z, float r ) {
	float s = 0.0;
${disc(o.taps === 4 ? 8 : 16, (x, y, k) => `LC_TAP( ${x}, ${y}, z.${'xyzw'[(k * (o.taps === 4 ? 3 : 7)) % 4]} )`)}
	return s * ${o.taps === 4 ? '0.125' : '0.0625'};
}

/** Sun on this point according to cascade \`i\`. \`blur\`: half-shadow of a building's edge here, m. */
float lcCascade( sampler2DShadow map, int i, float ndl, float blur ) {
	float unit = lcU[ LC_U_SUN2 ].w;
	int a = LC_U_CASCADES + i * 4;
	vec4 info = lcU[ a + 3 ];
	float r = i > 1 ? clamp( blur / info.x, info.w, 3.0 ) : info.w;
	vec3 c = lcPlace( i, ndl, r );
	float lit = lcCrisp( map, c.xy, vec4( c.z ), r * unit );
	if ( i < 2 ) {
		// Near things as they are, minus what is far; the far part always from the second cascade: its texels are about as
		// wide as the half-shadow of a tree.
		vec3 l = lcU[ LC_U_SUN ].xyz;
		if ( lit < 1.0 ) lit -= lcCrisp( map, c.xy, c.z + LC_NEAR * dot( lcU[ a + 2 ].xyz, l ), r * unit );
		else lit = 0.0;
		int b = LC_U_CASCADES + 4;
		float wide = clamp( max( 0.11, blur ) / lcU[ b + 3 ].x, 1.0, ${o.taps === 4 ? '3.4' : '5.0'} );
		vec3 q = lcPlace( 1, ndl, wide );
		lit = clamp( lit + lcWide( map, q.xy, q.z + LC_NEAR * dot( lcU[ b + 2 ].xyz, l ), wide * unit ), 0.0, 1.0 );
		// Where a near thing and a far one overlap, each part alone lets a sliver of sun through; both together do not.
		if ( lit > 0.0 && lit < 1.0 ) lit = min( lit, 3.0 * lcCrisp( map, q.xy, vec4( q.z ), 0.8 * wide * unit ) );
	}
	return lit;
}

float lcSunShadow( sampler2DShadow map, float ndl ) {
	vec2 line = lcSunLine();
	float far = mix( 1.0, lcFarShadow( line ), lcU[ LC_U_DEBUG ].z );
	// The height map knows how far away the edge is that throws a building's shadow: the farther, the softer.
	float soft = line.y * lcU[ LC_U_SUN2 ].x;
	float blur = soft * ( 1.0 - smoothstep( 1.0, 2.0, abs( line.x ) * lcU[ LC_U_SUN2 ].y / ( 2.0 * soft + 0.9 ) ) );
	// The finest cascade that has this place. No lookups in this loop: Windows would unroll them all and compile for minutes.
	int at = 4;
	float edge = 0.0;
	for ( int i = 3; i >= 0; i -- ) {
		vec4 info = lcU[ LC_U_CASCADES + i * 4 + 3 ];
		vec3 c = lcPlace( i, ndl, 1.0 );
		vec2 t = ( c.xy - info.yz ) * 4.0 - 1.0;
		vec4 used = lcU[ LC_U_WINDOWS + i ];
		vec2 e = abs( ( t - used.xy ) * used.z );
		// The part in use normally lies inside the square; after a fast turn it may stick out until the next one is drawn.
		float d = max( max( e.x, e.y ), max( step( 0.985, max( abs( t.x ), abs( t.y ) ) ), step( 1.0, c.z ) ) * 2.0 );
		if ( info.x > 0.0 && d < 0.985 ) {
			at = i;
			edge = d;
		}
	}
	float s = far;
	if ( at < 4 ) {
		s = lcCascade( map, at, ndl, blur );
		float f = smoothstep( 0.8, 0.98, edge );
		if ( f > 0.0 ) {
			float behind = far;
			if ( at < 3 && lcU[ LC_U_CASCADES + min( at, 2 ) * 4 + 7 ].x > 0.0 ) behind = lcCascade( map, at + 1, ndl, blur );
			s = mix( s, behind, f );
		}
		s = mix( 1.0, s, lcU[ LC_U_DEBUG ].w );
	}
	return s;
}
#endif
`;

const SHADOW_CALL = /* glsl */ `#if defined( LC_CASCADED ) && UNROLLED_LOOP_INDEX == 0
		if ( receiveShadow ) {
			#ifndef DOUBLE_SIDED
			if ( dot( geometryNormal, directLight.direction ) > 0.0 )
			#endif
			{
				// A surface that only just faces the sun shades itself with its own grain.
				float lcGraze = saturate( dot( lcG, lcU[ LC_U_SUN ].xyz ) );
				directLight.color *= lcSunShadow( directionalShadowMap[ i ], lcGraze ) * mix( smoothstep( 0.0, 0.1, lcGraze ), 1.0, lcLeafy );
			}
		}
		#elif defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_DIR_LIGHT_SHADOWS )`;

const FAR_ONLY = /* glsl */ `#if defined( LC_LIT ) && UNROLLED_LOOP_INDEX == 0
		directLight.color *= lcLeaves( saturate( dot( geometryNormal, directLight.direction ) ), saturate( dot( geometryNormal, geometryViewDir ) ) );
		#ifndef LC_CASCADED
		directLight.color *= mix( 1.0, lcFarShadow( lcSunLine() ), lcU[ LC_U_DEBUG ].z );
		#endif
		#endif

		`;

const LAMPS = /* glsl */ `${GLASS_SUN}
#if defined( LC_LIT ) && defined( RE_Direct )

	if ( lcU[ LC_U_NIGHT ].y > 0.0 ) {

		ivec2 lcCell = ivec2( floor( ( lcP.xz - lcU[ LC_U_LAMPS ].xy ) * lcU[ LC_U_LAMPS ].z ) );

		vec3 lcOther = reflectedLight.directDiffuse;

		if ( lcCell.x >= 0 && lcCell.y >= 0 && lcCell.x < int( lcU[ LC_U_LAMPS ].w ) && lcCell.y < int( lcU[ LC_U_LAMPS2 ].x ) ) {

			for ( int lcK = 0; lcK < LC_LAMPS; lcK ++ ) {

				float lcId = texelFetch( lcLamp, ivec2( lcCell.x * 2 + lcK / 4, lcCell.y ), 0 )[ lcK & 3 ];
				if ( lcId < 0.5 ) break;
				if ( lcLampLight( int( lcId ) - 1, directLight ) ) {

					RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );

				}

			}

		}

		reflectedLight.directDiffuse = lcOther + lcLampTone( reflectedLight.directDiffuse - lcOther );

	}

#endif

`;

const BAKED_LAMPS = /* glsl */ `
#ifdef LC_LIT
	{
		float lcCorner = lcOcc;
		#ifdef USE_AOMAP
			lcCorner *= sqrt( ambientOcclusion );
		#endif
		#ifdef STANDARD
			vec3 lcSkin = material.diffuseContribution;
		#else
			vec3 lcSkin = diffuseColor.rgb;
		#endif
		#ifdef LC_FOLIAGE
			// A leaf passes light on from both sides, and most of what it gets comes from other leaves. Bark does not.
			lcFill *= mix( vec3( 1.0 ), vec3( 2.5, 2.9, 1.7 ), saturate( ( lcSkin.g - lcSkin.r ) * 5.0 / max( lcSkin.g, 1e-3 ) ) );
		#endif
		reflectedLight.indirectDiffuse += BRDF_Lambert( lcSkin ) * lcFill * lcCorner;
	}
#endif
#if defined( LC_BAKED ) && defined( USE_AOMAP ) && defined( LC_LIT )
	// The night layer: lamps and lit rooms whose light on this building was baked. Fades in with the lamps.
	reflectedLight.indirectDiffuse += BRDF_Lambert( diffuseColor.rgb ) * texture2D( aoMap, vAoMapUv ).b * lcU[ LC_U_BAKED ].rgb * lcU[ LC_U_NIGHT ].y;
#endif
`;

const EVENING = /* glsl */ `
#ifdef LC_EVENING
	totalEmissiveRadiance *= lcU[ LC_U_NIGHT ].y;
#endif
${GLASS_MATERIAL}`;

const TONE = /* glsl */ `
#ifdef LC_ON
	#ifdef USE_FOG
		#if defined( LC_LIT ) || defined( MATCAP )
			gl_FragColor.rgb = lcHaze( gl_FragColor.rgb, - vViewPosition * mat3( viewMatrix ), cameraPosition.y );
		#else
			gl_FragColor.rgb = lcHaze( gl_FragColor.rgb, vec3( ( gl_FragCoord.xy * lcU[ LC_U_VIEW ].xy * 2.0 - 1.0 ) * lcU[ LC_U_VIEW ].zw * vFogDepth, - vFogDepth ) * mat3( viewMatrix ), cameraPosition.y );
		#endif
	#endif
	#if defined( TONE_MAPPING )
		gl_FragColor.rgb = toneMapping( gl_FragColor.rgb );
	#else
		if ( lcU[ LC_U_NIGHT ].w > 0.0 ) gl_FragColor.rgb = lcPack( gl_FragColor.rgb );
	#endif
#elif defined( TONE_MAPPING )
	gl_FragColor.rgb = toneMapping( gl_FragColor.rgb );
#endif
`;

type ChunkName = keyof typeof ShaderChunk;

function edit(name: ChunkName, find: string, replace: string): void {
  const text = ShaderChunk[name];
  if (!text.includes(find)) throw new Error(`light: three's shader chunk "${name}" has changed; "${find.slice(0, 60)}" is not in it`);
  (ShaderChunk as Record<string, string>)[name] = text.replace(find, () => replace);
}
function set(name: ChunkName, text: string): void {
  (ShaderChunk as Record<string, string>)[name] = text;
}

/** Built-in shaders that take part. Shadow and depth shaders do not. */
const SHADERS = ['basic', 'lambert', 'phong', 'standard', 'toon', 'matcap', 'points', 'dashed', 'sprite', 'physical'] as const;

let installed = false;

/** Replace the chunks. Has to run before the renderer builds its first material. Later calls change nothing. */
export function installChunks(o: ChunkOptions): void {
  if (installed) return;
  installed = true;

  set('common', `${ShaderChunk.common}\n${COMMON(o)}`);
  set('shadowmap_pars_fragment', `${ShaderChunk.shadowmap_pars_fragment}\n${SHADOWS(o)}`);

  edit('lights_fragment_begin', 'IncidentLight directLight;', `IncidentLight directLight;

#ifdef LC_LIT
	lcBegin( - vViewPosition, nonPerturbedNormal );
	#if defined( LC_BAKED ) && defined( USE_AOMAP )
		lcBakedSky = texture2D( aoMap, vAoMapUv ).g;
	#endif
#endif`);
  // Sun: our cascades in place of the single shadow map, then lamps after the sun.
  const shadowIf = '#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_DIR_LIGHT_SHADOWS )';
  edit('lights_fragment_begin', shadowIf, `${FAR_ONLY}${SHADOW_CALL}`);
  edit('lights_fragment_begin', '#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )', `${LAMPS}#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )`);
  edit('lights_fragment_begin', 'vec3 irradiance = getAmbientLightIrradiance( ambientLightColor );', `vec3 irradiance = getAmbientLightIrradiance( ambientLightColor );

	#ifdef LC_LIT
		irradiance += lcAmbient( geometryNormal * mat3( viewMatrix ) );
		#ifdef lcLampLight
			lcFill = vec3( 0.0 ); // rooms (src/interiors/runtime/material.ts) switch our lamps off by this name and bring their own light
		#endif
	#endif`);

  // Reflections: the sky panorama with the local skyline, in place of three's environment map.
  set('lights_fragment_maps', `
#ifdef LC_LIT

	#if defined( RE_IndirectDiffuse ) && defined( USE_LIGHTMAP )
		irradiance += texture2D( lightMap, vLightMapUv ).rgb * lightMapIntensity;
	#endif

	#if defined( RE_IndirectSpecular )
		#ifdef USE_ANISOTROPY
			vec3 lcMirror = lcReflect( geometryViewDir, getAnisotropyBentNormal( geometryViewDir, geometryNormal, material.roughness, material.anisotropyB, material.anisotropy ), material.roughness );
		#else
			vec3 lcMirror = lcReflect( geometryViewDir, geometryNormal, material.roughness );
		#endif
		#ifdef USE_ENVMAP
			lcMirror *= envMapIntensity;
		#endif
		${GLASS_LIGHT}
		radiance += lcMirror;
		#ifdef USE_CLEARCOAT
			clearcoatRadiance += lcReflect( geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness );
		#endif
	#endif

#else
${ShaderChunk.lights_fragment_maps}
#endif
`);

  set('aomap_fragment', `${ShaderChunk.aomap_fragment}\n${BAKED_LAMPS}\n#ifdef LC_ON\n${GLASS_BLEND}\n#endif\n`);
  set('lights_physical_fragment', `${ShaderChunk.lights_physical_fragment}\n#ifdef LC_ON\n${GLASS_F0}\n#endif\n`);
  set('uv_pars_vertex', `${ShaderChunk.uv_pars_vertex}\n${PANE_VERTEX_PARS}`);
  set('uv_vertex', `${ShaderChunk.uv_vertex}\n${PANE_VERTEX}`);
  set('uv_pars_fragment', `${ShaderChunk.uv_pars_fragment}\n${PANE_FRAGMENT_PARS}`);
  set('emissivemap_fragment', `${ShaderChunk.emissivemap_fragment}\n#ifdef LC_ON\n${EVENING}\n#endif\n`);

  // Film, haze, dither.
  edit('tonemapping_pars_fragment', 'vec3 CustomToneMapping( vec3 color ) { return color; }', `${FILM_GLSL}\nvec3 CustomToneMapping( vec3 color ) { return lcFilm( color * toneMappingExposure ); }`);
  set('tonemapping_fragment', TONE);
  set('colorspace_fragment', `${ShaderChunk.colorspace_fragment}\n#ifdef TONE_MAPPING\n\tgl_FragColor.rgb += lcDither( gl_FragCoord.xy );\n#endif\n`);
  set('fog_fragment', `#ifndef LC_ON\n${ShaderChunk.fog_fragment}\n#endif\n`);

  for (const key of SHADERS) {
    const lib = ShaderLib[key];
    lib.fragmentShader = `#define LC_ON\n${lib.fragmentShader}`;
    Object.assign(lib.uniforms, { lcU: { value: lcU } }, samplers);
  }
}

/** Uniforms for a ShaderMaterial of ours that includes SHARED_GLSL. */
export const sharedUniforms = () => ({ lcU: { value: lcU }, lcSky: samplers.lcSky });
