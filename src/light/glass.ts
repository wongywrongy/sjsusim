/**
 * Window glass, one way for every building: hand-made models (LC_ROOMS, see models.ts) and the facade kit (FK_GLASS).
 *
 *   mirror  the reflected ray walks through the height map: buildings, tree crowns, ground and sky, all of it in place and
 *           moving with the angle. Old panes are never quite flat, so the picture in them wavers a little.
 *   room    a box behind every window that the eye looks into: walls, ceiling lights, desks, sun on the floor, blinds.
 *           Lit by what comes in through the window by day, and by its own lamps after dark in some of the rooms.
 *
 * There is no second drawing of the scene, no texture of a room and no extra triangle; it costs only where there is glass.
 */

/** Goes into the fragment shader after the lookups of chunks.ts. `steps`: how far the mirror looks. */
export const GLASS_GLSL = (steps: number) => /* glsl */ `
#if defined( LC_ROOMS ) || defined( FK_GLASS )
#define LC_GLASS
#endif
#if defined( LC_GLASS ) || defined( LC_EVENING )
#define LC_MIRROR
uniform sampler2D lcHigh; // solid top, crown height, ground, crown cover

float lcPow5( float x ) {
	float y = x * x;
	return y * y * x;
}
float lcHash( vec2 p ) {
	vec3 q = fract( vec3( p.xyx ) * 0.1031 );
	q += dot( q, q.yzx + 33.33 );
	return fract( ( q.x + q.y ) * q.z );
}
float lcNoise( vec2 p ) {
	vec2 i = floor( p );
	vec2 f = p - i;
	f *= f * ( 3.0 - 2.0 * f );
	return mix( mix( lcHash( i ), lcHash( i + vec2( 1.0, 0.0 ) ), f.x ), mix( lcHash( i + vec2( 0.0, 1.0 ) ), lcHash( i + vec2( 1.0 ) ), f.x ), f.y );
}

/** Above 0 inside a tree crown: a rounded body with tufts. The map mixes crown and nothing at its rim; dividing by the cover undoes that. */
float lcCrown( vec4 h, vec3 q ) {
	float top = h.g / clamp( h.a * 1.3, 0.35, 1.0 );
	float u = ( q.y - h.b ) / max( top, 1.0 ) - 0.6;
	vec2 k = vec2( dot( q.xz, vec2( 0.8, 0.6 ) ), q.y + 0.5 * dot( q.xz, vec2( - 0.6, 0.8 ) ) );
	float tuft = 0.55 * lcNoise( k * 0.8 ) + 0.45 * lcNoise( k * 2.3 ) - 0.5;
	return top < 1.8 ? - 1.0 : smoothstep( 0.04, 0.5, h.a ) - 6.0 * u * u + 1.3 * tuft - 0.12;
}
/** What stands in direction \`r\` from \`p\`, a point on a wall. \`sun\`: the sun's light, \`shade\`: light in the shade. */
vec3 lcSurroundings( vec3 p, vec3 r, vec3 sun, vec3 shade ) {
	vec2 uv = ( p.xz - lcU[ LC_U_MAP ].xy ) * lcU[ LC_U_MAP ].zw;
	vec2 per = r.xz * lcU[ LC_U_MAP ].zw;
	float cell = lcU[ LC_U_MAP2 ].x;
	float t = 1.6 + cell * 0.4;
	float before = t;
	bool out2 = false; // the wall's own cells, and a roof over the window, come first
	int what = 0;
	vec4 h = vec4( 0.0 );
	for ( int i = 0; i < ${steps}; i ++ ) {
		vec3 q = p + r * t;
		h = textureLod( lcHigh, uv + per * t, clamp( log2( t * 0.03 / cell ), 0.0, 1.5 ) );
		if ( q.y < h.b ) { what = 1; break; }
		// Measured where the step began: a rising ray may meet the wall and be over the roof by its end.
		bool inside = h.r - h.b > 1.5 && min( q.y, p.y + r.y * before ) < h.r - 0.2;
		if ( inside && out2 ) { what = 2; break; }
		out2 = out2 || ! inside;
		if ( out2 && lcCrown( h, q ) > 0.0 ) { what = 3; break; }
		if ( q.y > h.b + 90.0 ) break;
		before = t;
		t *= ${((steps > 20 ? 125 : 88) ** (1 / steps)).toFixed(3)};
	}
	if ( what > 1 ) {
		// Where exactly the wall or the crown begins, so that corners and eaves are straight.
		float a = before;
		for ( int i = 0; i < 6; i ++ ) {
			float c = 0.5 * ( a + t );
			vec4 g = textureLod( lcHigh, uv + per * c, 0.0 );
			bool hit = what == 2 ? g.r - g.b > 1.5 : lcCrown( g, p + r * c ) > 0.0;
			if ( hit ) t = c; else a = c;
		}
		// The roof itself lies a cell or two further in than the wall.
		if ( what == 2 && p.y + r.y * t > max( h.r, textureLod( lcHigh, uv + per * ( t + 2.5 * cell ), 0.0 ).r ) - 0.2 ) what = 0;
	}
	vec3 seen;
	if ( what == 0 ) {
		if ( out2 ) seen = lcSkyAt( r, 1.0 ); else seen = shade * 0.09;
	} else if ( what == 1 ) {
		float g = clamp( ( h.b - p.y ) / min( r.y, - 1e-4 ), before, t );
		seen = textureLod( lcGround, uv + per * g, clamp( log2( g * 0.09 ), 0.0, 4.0 ) ).rgb * RECIPROCAL_PI;
	} else {
		vec3 q = p + r * t;
		vec2 d = r.xz / max( length( r.xz ), 1e-4 );
		if ( what == 3 ) {
			float lit = clamp( 0.45 - 0.75 * dot( d, lcU[ LC_U_SUN ].xz ), 0.04, 1.0 );
			vec2 k = vec2( dot( q.xz, vec2( 0.8, 0.6 ) ), q.y + 0.4 * dot( q.xz, vec2( - 0.6, 0.8 ) ) );
			float leaf = 0.6 * lcNoise( k * 1.1 ) + 0.4 * lcNoise( k * 3.1 );
			seen = vec3( 0.06, 0.082, 0.03 ) * RECIPROCAL_PI * ( sun * lit * leaf * 1.3 + shade * ( 0.35 + 0.7 * leaf ) );
		} else {
			// A facade: the light that comes back from walls over there, with rows of dark windows in it.
			vec4 w = vec4( max( vec2( dot( d, LC_A ), dot( d, LC_B ) ), vec2( 0.0 ) ), max( - vec2( dot( d, LC_A ), dot( d, LC_B ) ), vec2( 0.0 ) ) );
			w *= w;
			vec3 wall = ( lcU[ LC_U_BLOCKED ].rgb * w.x + lcU[ LC_U_BLOCKED + 1 ].rgb * w.y + lcU[ LC_U_BLOCKED + 2 ].rgb * w.z + lcU[ LC_U_BLOCKED + 3 ].rgb * w.w ) * RECIPROCAL_PI;
			float along = w.x + w.z > w.y + w.w ? dot( q.xz, LC_B ) : dot( q.xz, LC_A );
			vec2 bay = fract( vec2( along / 3.3, ( q.y - h.b ) / 3.9 ) );
			float pane = smoothstep( 0.24, 0.29, bay.x ) * smoothstep( 0.86, 0.81, bay.x ) * smoothstep( 0.24, 0.29, bay.y ) * smoothstep( 0.8, 0.75, bay.y );
			seen = wall * ( 1.15 - 0.72 * pane );
		}
	}
	return seen;
}

/** The mirror picture in a pane. \`n\`, \`v\` (from the eye) and \`p\` in world space, \`seed\` of the window. */
vec3 lcPaneMirror( vec3 p, vec3 n, vec3 v, float seed, vec3 sun, vec3 shade ) {
	vec2 at = vec2( dot( p.xz, vec2( n.z, - n.x ) ), p.y );
	vec2 bend = vec2( lcNoise( at * vec2( 1.1, 0.8 ) + seed ), lcNoise( at * vec2( 0.9, 0.7 ) - seed ) ) - 0.5;
	bend = bend * 0.014 + ( vec2( lcHash( vec2( seed, 3.0 ) ), lcHash( vec2( seed, 5.0 ) ) ) - 0.5 ) * 0.012;
	vec3 m = normalize( n + vec3( n.z, 0.0, - n.x ) * bend.x + vec3( 0.0, bend.y, 0.0 ) );
	return lcSurroundings( p, reflect( v, m ), sun, shade );
}
#endif

#ifdef LC_GLASS
float lcPane = 1.0;                  // how much of this pixel is glass
vec3 lcThroughGlass = vec3( 0.8 );   // what the glass lets through
float lcMirrorShare = 0.1;           // what it mirrors when looked at straight on
vec3 lcSunIn = vec3( 0.0 );          // sunlight on the pane, shadows included
vec3 lcSunTo = vec3( 0.0, 1.0, 0.0 );

struct LcWindow {
	vec2 at;      // place on the glass, measured in the room: from its left wall, from its floor
	vec2 size;    // of the room, along the wall and up
	vec2 opening; // height of the window's lower and upper edge above the floor
	vec2 id;      // of the window
	vec2 room;    // of the room: neighbors in one room have their lamps on together
	float home;   // 1 dwelling, 0 office, classroom or shop
	float open;   // 1 shop front: deep, no blinds
};

/**
 * Light that comes out through the pane. \`d\` runs into the room (x along the wall, y up, z inward), \`day\` is the
 * daylight on the pane, \`sun\` the sun on it from \`to\` (same axes, pointing out to the sun), \`grain\` the size of a pixel, m.
 */
vec3 lcRoomLight( LcWindow w, vec3 d, vec3 day, vec3 sun, vec3 to, float grain ) {
	d.xy += vec2( 1e-4 );
	d.z = max( d.z, 0.03 );
	vec3 r = vec3( lcHash( w.id ), lcHash( w.id + 17.3 ), lcHash( w.id + 41.9 ) );
	vec3 o = vec3( lcHash( w.room + 7.7 ), lcHash( w.room + 23.1 ), lcHash( w.room + 57.7 ) );
	float night = lcU[ LC_U_NIGHT ].x;
	float level = lcU[ LC_U_NIGHT ].y;
	float some = w.home > 0.5 ? 0.5 : 0.6;
	float lamps = step( 1.0 - some, o.x ) * smoothstep( 0.0, 0.35, level - 0.6 * o.y );
	// By day many offices have their lights on too; next to daylight they are faint.
	lamps = max( lamps, step( 0.45, o.y ) * ( 1.0 - w.home ) * 0.13 * ( 1.0 - night ) );
	vec3 warm = w.home > 0.5 ? mix( vec3( 1.0, 0.64, 0.33 ), vec3( 1.0, 0.8, 0.55 ), o.z ) : mix( vec3( 1.0, 0.74, 0.45 ), vec3( 0.93, 0.96, 0.94 ), smoothstep( 0.35, 0.95, o.z ) );
	vec3 daySoft = vec3( dot( day, vec3( 0.2126, 0.7152, 0.0722 ) ) ) * vec3( 1.0, 0.985, 0.95 );

	// ---- the room ----
	vec3 size = vec3( w.size, w.open > 0.5 ? 9.0 : 5.6 );
	vec3 f = vec3( w.at, 0.0 );
	vec3 t = ( step( vec3( 0.0 ), d ) * size - f ) / d;
	float s = min( min( t.x, t.y ), t.z );
	vec3 hit = f + d * s;
	vec3 paint = mix( vec3( 0.64, 0.6, 0.52 ), vec3( 0.55, 0.6, 0.6 ), o.z );
	vec3 surface;
	vec3 face; // the direction it looks to, for the sun
	float panel = 0.0;
	if ( s == t.z ) {
		surface = paint;
		face = vec3( 0.0, 0.0, - 1.0 );
		vec2 b = vec2( hit.x / size.x, hit.y );
		// A board or a picture, a door, shelves.
		if ( abs( b.x - 0.35 - 0.3 * o.x ) < 0.2 && abs( b.y - 1.65 ) < 0.5 ) surface = o.y > 0.5 ? vec3( 0.78 ) : vec3( 0.07, 0.1, 0.08 );
		if ( abs( b.x - 0.85 ) < 0.45 / size.x + 0.03 && b.y < 2.1 ) surface = vec3( 0.26, 0.17, 0.1 );
		if ( b.x < 0.3 * o.z && b.y < 1.2 + o.y ) surface = vec3( 0.12, 0.09, 0.07 ) * ( 0.6 + 0.8 * lcHash( floor( vec2( hit.x * 9.0, hit.y * 3.0 ) ) ) );
	} else if ( s == t.y ) {
		face = vec3( 0.0, d.y > 0.0 ? - 1.0 : 1.0, 0.0 );
		surface = d.y > 0.0 ? vec3( 0.7 ) : mix( vec3( 0.2, 0.15, 0.11 ), vec3( 0.27, 0.27, 0.26 ), step( 0.4, o.y ) );
		if ( d.y > 0.0 ) {
			vec2 k = fract( hit.xz / vec2( 2.3, 2.2 ) );
			panel = ( 1.0 - w.home ) * step( abs( k.x - 0.5 ), 0.13 ) * step( abs( k.y - 0.5 ), 0.27 );
		}
	} else {
		surface = paint * 0.9;
		face = vec3( - sign( d.x ), 0.0, 0.0 );
	}
	// Desks with screens on them (at home: a table, a plant, the back of a sofa) stand between the window and the far wall.
	float deep = 1.5 + 0.8 * o.y;
	float tz = deep / d.z;
	if ( tz < s && w.open < 0.5 ) {
		vec3 e = f + d * tz;
		float slot = floor( e.x / 1.25 );
		vec2 k = vec2( e.x - ( slot + 0.5 ) * 1.25, e.y );
		float have = lcHash( w.room + vec2( slot, 3.3 ) );
		bool body = have > 0.35 && ( ( k.y < 0.76 && k.y > 0.69 ) || ( abs( k.x ) < 0.5 && k.y < 0.69 && have > 0.6 ) || ( abs( k.x - 0.1 ) < 0.27 && k.y > 0.84 && k.y < 1.2 ) );
		if ( body ) {
			s = tz;
			hit = e;
			surface = mix( vec3( 0.05 ), vec3( 0.2, 0.15, 0.1 ), step( k.y, 0.77 ) );
			face = vec3( 0.0, 0.0, - 1.0 );
		}
	}
	// Daylight falls off quickly with the distance from the window.
	vec3 e = daySoft * 0.42 / ( 1.0 + 0.3 * hit.z * hit.z );
	// The sun reaches in as far as the window and the blind let it.
	float blind = r.y < 0.42 ? 0.0 : ( r.y < 0.86 ? 0.1 + 1.6 * ( r.y - 0.42 ) : 0.97 );
	blind *= 1.0 - w.open;
	float edge = mix( w.opening.y, w.opening.x, blind );
	if ( to.z < - 0.02 && sun.g > 0.0 ) {
		vec3 back = hit + to * ( hit.z / - to.z );
		float in2 = step( 0.15, back.x ) * step( back.x, size.x - 0.15 ) * step( w.opening.x, back.y ) * step( back.y, edge );
		e += sun * in2 * max( 0.0, dot( face, to ) ) * 0.62;
	}
	vec3 lamp = warm * lamps * ( 0.35 + 1.6 / ( 1.0 + 0.16 * dot( hit - size * vec3( 0.5, 0.92, 0.45 ), hit - size * vec3( 0.5, 0.92, 0.45 ) ) ) );
	// A dark room still gets a little light from the corridor.
	lamp += vec3( 1.0, 0.78, 0.5 ) * 0.07 * level;
	vec3 c = surface * ( e * RECIPROCAL_PI + lamp * 0.62 ) + panel * warm * lamps * mix( 0.45, 1.25, night );

	// ---- the blind, right behind the glass: it shows the sun and the sky themselves ----
	if ( w.at.y > edge && blind > 0.0 ) {
		float pitch = w.home > 0.5 ? w.at.x / 0.11 : w.at.y / 0.05;
		float fine = 1.0 - smoothstep( 0.25, 0.8, grain / ( w.home > 0.5 ? 0.11 : 0.05 ) );
		float slat = fract( pitch );
		vec3 cloth = w.home > 0.5 ? mix( vec3( 0.62, 0.57, 0.48 ), vec3( 0.5, 0.52, 0.54 ), r.x ) : mix( vec3( 0.6, 0.59, 0.55 ), vec3( 0.5, 0.47, 0.4 ), r.x );
		float shape = mix( 0.8, w.home > 0.5 ? 0.62 + 0.34 * abs( slat * 2.0 - 1.0 ) : 0.55 + 0.45 * slat, fine );
		// Its rail, and the shadow of the frame above it.
		shape *= 1.0 - 0.35 * step( w.at.y - edge, 0.035 );
		shape *= 0.72 + 0.28 * smoothstep( 0.0, 0.25, w.opening.y - w.at.y );
		vec3 b = cloth * shape * ( ( day * 0.72 + sun * max( 0.0, - to.z ) * 0.8 ) * RECIPROCAL_PI + warm * lamps * 0.34 );
		float gap = w.home > 0.5 ? 0.04 : mix( 0.1, 0.55 * step( slat, 0.24 ), fine );
		c = mix( b, c, gap );
	}
	return c;
}
#endif
`;

/** Vertex side: where in its window a vertex is (panes.ts). */
export const PANE_VERTEX_PARS = /* glsl */ `
#ifdef LC_PANES
attribute vec4 lcPaneAt;
attribute float lcPaneSeed;
varying vec2 vLcPane;      // place in the window
flat varying vec3 vLcWin;  // its width, height and seed: the same number in every pixel
#endif
`;
export const PANE_VERTEX = /* glsl */ `
#ifdef LC_PANES
	vLcPane = lcPaneAt.xy;
	vLcWin = vec3( lcPaneAt.zw, lcPaneSeed );
#endif
`;
export const PANE_FRAGMENT_PARS = /* glsl */ `
#ifdef LC_PANES
varying vec2 vLcPane;
flat varying vec3 vLcWin;
#endif
#ifdef LC_ROOMS
uniform float lcOpen;   // 0 while the real rooms behind this glass are loaded (models.ts)
uniform vec2 lcStorey;  // ground floor level, height of a storey
#endif
`;

/** In place of the material's own idea of glass (often "dark metal"), before the light is worked out. */
export const GLASS_MATERIAL = /* glsl */ `
#if defined( LC_ROOMS ) && defined( LC_LIT )
	{
		// Glass is what is dark and smooth: far models and atlases keep their windows in one material with frames and walls.
		#ifdef USE_ROUGHNESSMAP
			lcPane = smoothstep( 0.55, 0.3, max( diffuseColor.r, max( diffuseColor.g, diffuseColor.b ) ) ) * smoothstep( 0.29, 0.17, roughnessFactor );
		#endif
		// Sun shades, canopies and skylights have no room behind them: they stay as they were made.
		lcPane *= step( abs( dot( nonPerturbedNormal, viewMatrix[ 1 ].xyz ) ), 0.25 );
		float lcTop = max( max( diffuseColor.r, diffuseColor.g ), max( diffuseColor.b, 0.004 ) );
		vec3 lcHue = diffuseColor.rgb / lcTop;
		lcMirrorShare = 0.085 + 0.1 * metalnessFactor;
		lcThroughGlass = mix( vec3( 1.0 ), lcHue, 0.55 ) * mix( 0.86, 0.62, metalnessFactor );
		diffuseColor.rgb *= 1.0 - lcPane;
		metalnessFactor *= 1.0 - lcPane;
		roughnessFactor = mix( roughnessFactor, 0.04, lcPane );
	}
#endif
`;
export const GLASS_F0 = /* glsl */ `
#if defined( LC_ROOMS ) && defined( LC_LIT )
	material.specularColor = mix( material.specularColor, vec3( lcMirrorShare ), lcPane );
	material.specularColorBlended = mix( material.specularColorBlended, vec3( lcMirrorShare ), lcPane );
#endif
`;

/** Right after the sun, while \`directLight\` still is the sun with its shadow. */
export const GLASS_SUN = /* glsl */ `
#if defined( LC_GLASS ) && defined( LC_LIT ) && NUM_DIR_LIGHTS > 0
	lcSunIn = directLight.color;
	lcSunTo = directLight.direction * mat3( viewMatrix );
#endif
`;

/** The mirror picture goes into \`lcMirror\`, the room into the emission. Runs after the shade on this point is known. */
export const GLASS_LIGHT = /* glsl */ `
#if defined( LC_MIRROR ) && defined( LC_LIT ) && defined( RE_IndirectSpecular )
{
	vec3 lcN = nonPerturbedNormal * mat3( viewMatrix );
	vec3 lcV = - geometryViewDir * mat3( viewMatrix );
	float lcGrain = length( fwidth( lcP ) ) * 0.7;
	vec3 lcSunFull = vec3( 0.0 );
	#if NUM_DIR_LIGHTS > 0
		lcSunFull = directionalLights[ 0 ].color;
	#endif
	vec3 lcShade = lcU[ LC_U_UP ].rgb + lcU[ LC_U_UP + 1 ].rgb + lcU[ LC_U_UP + 2 ].rgb + lcU[ LC_U_UP + 3 ].rgb;
	float lcSeed = 0.0;
	#ifdef LC_PANES
		lcSeed = vLcWin.z;
	#endif
	#if defined( FK_GLASS )
		lcSeed = floor( vFkUv.x * 0.25 ) + 57.0 * floor( vFkUv.y * 0.25 );
	#endif
	#ifdef LC_GLASS
		float lcShare = max( lcPane, smoothstep( 0.3, 0.12, material.roughness ) );
	#else
		float lcShare = smoothstep( 0.3, 0.12, material.roughness );
	#endif
	if ( lcShare > 0.0 && abs( lcN.y ) < 0.6 ) lcMirror = mix( lcMirror, lcPaneMirror( lcP, lcN, lcV, lcSeed, lcSunFull, lcShade ) * lcOcc, lcShare );

	#ifdef LC_GLASS
		#ifdef LC_ROOMS
			float lcSee = lcPane * lcOpen;
		#else
			float lcSee = 1.0;
			totalEmissiveRadiance = vec3( 0.0 );
			lcMirrorShare = fkF0;
			lcThroughGlass = mix( vec3( 1.0 ), vFkColor.rgb / max( 0.01, max( vFkColor.r, max( vFkColor.g, vFkColor.b ) ) ), 0.55 ) * mix( 0.86, 0.6, vFkAux.y );
		#endif
		if ( lcSee > 0.0 && abs( lcN.y ) < 0.25 ) {
			vec3 lcT = normalize( vec3( lcN.z, 0.0, - lcN.x ) );
			vec3 lcInto = normalize( cross( lcT, vec3( 0.0, 1.0, 0.0 ) ) ); // out of the wall
			LcWindow w;
			w.home = 0.0;
			w.open = 0.0;
			#ifdef FK_GLASS
				float lcKind = floor( vFkAux.z * 255.0 + 0.5 );
				w.home = lcKind == 2.0 ? 1.0 : 0.0;
				w.open = lcKind == 1.0 ? 1.0 : 0.0;
				w.id = floor( vFkUv * 0.25 );
				w.at = vFkUv - w.id * 4.0;
				w.id += floor( vFkAux.w * 255.0 + 0.5 ) * 3.0;
				w.room = w.id;
				w.size = vec2( 4.0 );
				w.opening = vec2( 1.0, 3.5 );
			#else
				float lcAlong = dot( lcP, lcT );
				vec2 lcCell = vec2( 0.0 );
				bool lcFound = false;
				#ifdef LC_PANES
					lcFound = vLcWin.x > 0.0;
					if ( lcFound ) {
						// Glass walls are divided into rooms, single windows sit in a room of their own.
						vec2 n2 = vec2( vLcWin.x > 5.2 ? floor( vLcWin.x / 3.6 + 0.5 ) : 1.0, vLcWin.y > 4.7 ? max( 1.0, floor( vLcWin.y / lcStorey.y + 0.5 ) ) : 1.0 );
						vec2 one = vLcWin.xy / n2;
						lcCell = clamp( floor( vLcPane / one ), vec2( 0.0 ), n2 - 1.0 );
						w.at = vLcPane - lcCell * one;
						float sill = n2.y > 1.0 || vLcWin.y > 2.4 ? 0.06 : ( vLcWin.y < 1.0 ? 1.5 : 0.85 );
						float side = max( 0.0, 0.5 * ( 3.6 - one.x ) );
						w.at += vec2( side, sill );
						w.size = vec2( one.x + 2.0 * side, one.y + ( n2.y > 1.0 ? sill : sill + 0.3 ) );
						w.opening = vec2( sill, sill + one.y - ( n2.y > 1.0 ? 0.35 : 0.0 ) );
						w.id = lcCell + vec2( vLcWin.z, floor( vLcWin.z * 0.37 ) );
						// Neighbors share a room: counted from the middle of the window, so that a room never changes inside one pane.
						vec2 lcMid = vec2( lcAlong, lcP.y - lcStorey.x ) + ( lcCell + 0.5 ) * one - vLcPane;
						w.room = floor( lcMid / vec2( 7.4, lcStorey.y ) + 0.013 ) + floor( lcN.xz * 4.0 + 0.5 ) * 31.0;
					}
				#endif
				if ( ! lcFound ) {
					vec2 q = vec2( lcAlong / 3.7, ( lcP.y - lcStorey.x ) / lcStorey.y );
					w.id = floor( q );
					w.size = vec2( 3.7, lcStorey.y );
					w.at = ( q - w.id ) * w.size;
					w.opening = vec2( 0.9, lcStorey.y - 0.6 );
					w.id += floor( vec2( lcN.xz ) * 4.0 + 0.5 ) * 31.0;
					w.room = floor( w.id * vec2( 0.5, 1.0 ) );
				}
			#endif
			vec3 lcD = vec3( dot( lcV, lcT ), lcV.y, - dot( lcV, lcInto ) );
			vec3 lcS2 = vec3( dot( lcSunTo, lcT ), lcSunTo.y, - dot( lcSunTo, lcInto ) );
			float lcF = lcMirrorShare + ( 1.0 - lcMirrorShare ) * lcPow5( 1.0 - saturate( dot( geometryNormal, geometryViewDir ) ) );
			totalEmissiveRadiance += lcSee * ( 1.0 - lcF ) * lcThroughGlass * lcRoomLight( w, lcD, irradiance, lcSunIn, lcS2, lcGrain );
		}
	#endif
}
#endif
`;

/** See-through glass: blended by how much it lets through, but what it mirrors is not thinned out by that. */
export const GLASS_BLEND = /* glsl */ `
#if defined( LC_ROOMS ) && defined( LC_LIT )
	if ( diffuseColor.a < 1.0 && lcPane > 0.0 ) {
		float lcF = lcMirrorShare + ( 1.0 - lcMirrorShare ) * lcPow5( 1.0 - saturate( dot( geometryNormal, geometryViewDir ) ) );
		float a = mix( diffuseColor.a, 1.0, lcPane * mix( lcF, 1.0, lcOpen ) );
		reflectedLight.directSpecular /= a;
		reflectedLight.indirectSpecular /= a;
		diffuseColor.a = a;
	}
#endif
`;
