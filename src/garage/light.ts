/**
 * Light under the decks, for any standard material. A point finds its level in a small table of deck heights. Floors and
 * ceilings then read their own flat picture of light, everything else (walls, beams, columns, cars, people) a grid of points
 * in the air of that level, so nothing leaks through a slab.
 *
 *   irradiance = lamps (always on) + daylight from four sides, each times what the sky on that side gives right now
 *
 * That takes the place of the campus' sky light and reflections wherever there is a deck overhead. On the roof and in the open
 * stairs it is added to them. The sun and its shadows, haze and film stay the Light track's.
 *
 * FOR OTHER TRACKS: `takeGarageLight(material)` once, before or after the first draw, and the material is lit right in every
 * garage. It costs next to nothing outside.
 */
import { Data3DTexture, DataTexture, type Material, type MeshStandardMaterial, RGBAFormat, type Texture, UnsignedByteType, Vector4, type WebGLProgramParametersWithUniforms } from 'three';
import type { GarageData, GaragePictures } from './files';

/** Colour of all lamps: neutral white tubes. White paint under them reads white; the street lamps outside are the warm ones. */
export const LAMP: [number, number, number] = [1.0, 0.985, 0.95];
/** Irradiance of a map value of 1. The bake counts in units of the brightest lens. */
const LAMP_LEVEL = 118;
/** The film is darker by day than by night. This keeps the inside readable at noon without letting the lamps beat the openings. */
const LAMP_BY_DAY = 1.1;
/**
 * The open side by day is the brightest thing in a garage. The bake gives how much of it arrives; this is how bright it is
 * against the lamps, set by eye with the game's film: the strip along an opening beats the pool under a lamp,
 * and two bays in the lamps take over.
 */
const DAY_LEVEL = 11;
/** Light that has been around the walls more often than the bake follows it: keeps ceilings and corners readable. Floors and walls, ceilings. */
const LIFT: [number, number] = [0.26, 0.52];
/** How bright a lens looks in a mirror, in scene light. */
const LENS = 7;

export interface GarageUniforms {
  gMap: { value: Texture };
  gAir: { value: Data3DTexture };
  gDecks: { value: Texture };
  gU: { value: Vector4[] };
}

const blank = new DataTexture(new Uint8Array(4), 1, 1, RGBAFormat, UnsignedByteType);
blank.needsUpdate = true;
const blankAir = new Data3DTexture(new Uint8Array(4), 1, 1, 1);
blankAir.needsUpdate = true;

export function garageUniforms(): GarageUniforms {
  return { gMap: { value: blank }, gAir: { value: blankAir }, gDecks: { value: blank }, gU: { value: Array.from({ length: 11 }, () => new Vector4()) } };
}

/** Points the uniforms at one garage; null switches it off. */
export function setGarage(g: GarageUniforms, d: GarageData | null, p: GaragePictures | null): void {
  const U = g.gU.value;
  if (!d || !p) {
    g.gMap.value = g.gDecks.value = blank;
    g.gAir.value = blankAir;
    U[0]!.w = 0;
    return;
  }
  g.gMap.value = p.map;
  g.gAir.value = p.air;
  g.gDecks.value = p.decks;
  const { map, air } = d.light;
  const [W, H] = map.size;
  const [b, x] = [d.bounds, air.box];
  const pad = map.gutter * 2;
  U[0]!.set(d.anchor[0], d.anchor[1], d.anchor[2], 1);
  U[1]!.set(Math.sin(d.turn), Math.cos(d.turn), air.size[2], air.size[3]);
  U[2]!.set(b[0], b[2], b[1], b[3]);
  U[3]!.set(x[0], x[2], 1 / (x[1] - x[0]), 1 / (x[3] - x[2]));
  U[4]!.set(map.lamps.tile[0] / W, map.lamps.tile[1] / H, (map.lamps.tile[0] + pad) / W, (map.lamps.tile[1] + pad) / H);
  U[5]!.set(map.gutter / W, map.gutter / H, map.lamps.cols, map.day.cols);
  U[6]!.set(map.day.tile[0] / W, map.day.tile[1] / H, (map.day.tile[0] + pad) / W, (map.day.tile[1] + pad) / H);
  U[7]!.set(map.day.top / H, map.lamps.lens * LENS, map.lamps.tile[0] / (b[1] - b[0]), 0);
  // daylight is drawn out a little: value^0.8, so it reaches the second bay (0.16: the brightest dot of a floor)
  const day = (max: number) => 2 * DAY_LEVEL * 0.16 * (max / 0.16) ** 0.8;
  U[8]!.set(map.lamps.max * LAMP_LEVEL, day(map.day.max), air.lampMax * LAMP_LEVEL, day(air.dayMax));
  U[9]!.set(LAMP[0], LAMP[1], LAMP[2], 1);
  U[10]!.set(0, LIFT[0], LIFT[1], 1);
}

/** Every frame: the flickering tubes (0 to 1), and the hour (0 day, 1 night). */
export function setMoment(g: GarageUniforms, flicker: number, night: number): void {
  g.gU.value[9]!.w = flicker;
  g.gU.value[10]!.x = night; // the lamps on the roof are off by day
  g.gU.value[10]!.w = LAMP_BY_DAY + (1 - LAMP_BY_DAY) * night;
}

/** What the materials that are in several garages (cars, people) read: whichever garage is close. */
export const shared: GarageUniforms = garageUniforms();

const PARS = /* glsl */ `
#include <common>
uniform sampler2D gMap;
uniform highp sampler3D gAir;
uniform highp sampler2D gDecks;
uniform highp vec4 gU[ 11 ];
float gLevel;
float gFloor;
float gCeil;     // underside of the slab above
float gCover = 0.0;  // 1 under a deck: the light here replaces the sky's
float gDirt = 0.0;
float gDim = 1.0;    // lamplight on the way out to the street
vec3 gWas;
vec3 gWasS;
#ifdef USE_CLEARCOAT
vec3 gWasC;
#endif
vec3 gGrid( vec3 d ) { return vec3( d.x * gU[ 1 ].x - d.z * gU[ 1 ].y, - d.x * gU[ 1 ].y - d.z * gU[ 1 ].x, d.y ); }

/** Finds the level of a point (in the grid). 0 outside, 1 under a deck, 2 on the roof, 3 in an open stair. */
int gFind( vec3 q ) {
	vec2 t = ( q.xy - gU[ 3 ].xy ) * gU[ 3 ].zw;
	if ( gU[ 0 ].w < 0.5 || min( t.x, t.y ) < 0.0 || max( t.x, t.y ) > 1.0 ) return 0;
	vec4 a = textureLod( gDecks, vec2( t.x, t.y * 0.5 ), 0.0 );
	vec4 b = textureLod( gDecks, vec2( t.x, t.y * 0.5 + 0.5 ), 0.0 );
	if ( b.w < 0.25 ) return 0;
	bool deck = b.w > 0.75;
	if ( deck && ( any( lessThan( q.xy, gU[ 2 ].xy ) ) || any( greaterThan( q.xy, gU[ 2 ].zw ) ) ) ) return 0;
	float z = q.z + 0.2;
	gLevel = - 1.0;
	gFloor = - 1000.0;
	gCeil = 1000.0;
	for ( int i = 0; i < 7; i ++ ) {
		float h = i < 4 ? a[ i ] : b[ i - 4 ];
		if ( h <= z ) { gLevel += 1.0; gFloor = h; }
		else gCeil = min( gCeil, h );
	}
	if ( gLevel < - 0.5 ) return 0;
	bool open = gCeil > 900.0;
	gCeil = open ? gFloor + 3.0 : gCeil - 0.22;
	return ! deck ? 3 : open ? 2 : 1;
}

/** What comes in from the four sides, for how much of each arrives: sky, and the paving and walls out there with the sun on them. */
#define G_SIDE( i ) ( lcU[ LC_U_WALL + i ].rgb + 0.7 * lcU[ LC_U_BLOCKED + i ].rgb + 0.5 * lcU[ LC_U_GROUND ].rgb )
vec3 gSky( vec4 s ) {
	#ifdef LC_LIT
		return ( G_SIDE( 0 ) * s.x + G_SIDE( 1 ) * s.y + G_SIDE( 2 ) * s.z + G_SIDE( 3 ) * s.w ) * vec3( 0.88, 1.0, 1.16 );
	#else
		return vec3( 0.25 * dot( s, vec4( 1.0 ) ) );
	#endif
}

/** By night the street lamps count for less out there than the bake of an even sky says. */
#define G_OPEN mix( 1.0, 0.3, gU[ 10 ].x )

/** Lamplight from the maps, with the last bounces the bake left out. */
vec3 gLamps( float l, float lift ) { return gU[ 9 ].rgb * ( ( l + lift * l / ( l + 0.08 ) ) * gU[ 10 ].w * gDim ); }
/** 0 to 1 as stored, a root: back to light, drawn out a little (value^0.8). */
vec4 gDay( vec4 s ) { return pow( s, vec4( 1.6 ) ); }

vec2 gTile( float n, float cols, vec2 at, vec4 t ) { return vec2( mod( n, cols ), floor( n / cols ) ) * t.zw + gU[ 5 ].xy + clamp( at, 0.0, 1.0 ) * t.xy; }

/** Light on a floor (n = level) or ceiling (n = levels + level) at a place in the bounds, 0 to 1. */
vec3 gFlat( float n, vec2 at, vec2 dx, vec2 dy, float lift, out vec4 raw ) {
	raw = textureGrad( gMap, gTile( n, gU[ 5 ].z, at, gU[ 4 ] ), dx * gU[ 4 ].xy, dy * gU[ 4 ].xy );
	vec4 s = textureGrad( gMap, gTile( n, gU[ 5 ].w, at, gU[ 6 ] ) + vec2( 0.0, gU[ 7 ].x ), dx * gU[ 6 ].xy, dy * gU[ 6 ].xy );
	return gLamps( ( raw.r * raw.r + raw.g * raw.g * gU[ 9 ].w ) * gU[ 8 ].x, lift ) + gSky( gDay( s ) ) * ( gU[ 8 ].y * G_OPEN );
}

/** Light in the air at a point, on a surface that faces n. */
vec3 gAround( vec3 q, vec3 n, float lamps, float day ) {
	float L = gU[ 1 ].z;
	float all = 3.0 * L * gU[ 1 ].w;
	float f = clamp( ( q.z - gFloor ) / max( gCeil - gFloor, 0.5 ), 0.0, 1.0 );
	vec3 t = vec3( ( q.xy - gU[ 3 ].xy ) * gU[ 3 ].zw, ( gLevel * L + clamp( f * L, 0.5, L - 0.5 ) ) / all );
	vec4 a = textureLod( gAir, t, 0.0 );
	vec4 b = textureLod( gAir, t + vec3( 0.0, 0.0, 1.0 / 3.0 ), 0.0 );
	a *= a;
	b *= b;
	vec3 k = n * n;
	float l = k.x * ( n.x > 0.0 ? a.x : a.y ) + k.y * ( n.y > 0.0 ? a.z : a.w ) + k.z * ( n.z > 0.0 ? b.x : b.y ) + b.z * gU[ 9 ].w;
	vec3 e = gLamps( l * gU[ 8 ].z, gU[ 10 ].y ) * lamps;
	if ( day > 0.0 ) {
		vec4 s = textureLod( gAir, t + vec3( 0.0, 0.0, 2.0 / 3.0 ), 0.0 );
		vec4 d = vec4( n.x, - n.y, - n.x, n.y );
		e += gSky( gDay( s ) * clamp( 0.42 + 0.58 * d, 0.1, 1.0 ) ) * ( gU[ 8 ].w * day * G_OPEN );
	}
	return e;
}
`;

/** After the campus has worked out its sky light and reflections: ours instead. */
const LIGHT = /* glsl */ `
#include <lights_fragment_maps>
#ifdef LC_LIT
{
	vec3 gP = gGrid( lcP - gU[ 0 ].xyz );
	vec3 gNg = gGrid( lcG );
	vec3 gN = gGrid( geometryNormal * mat3( viewMatrix ) );
	vec2 gAt = ( gP.xy - gU[ 2 ].xy ) / ( gU[ 2 ].zw - gU[ 2 ].xy );
	vec2 gDx = dFdx( gAt );
	vec2 gDy = dFdy( gAt );
	vec3 gQ = gP + gNg * 0.27;
	int gKind = gFind( gQ );
	if ( gKind > 0 ) {
		vec3 e;
		float occ = lcOcc;
		vec4 raw = vec4( 0.0 );
		bool ground = gNg.z > 0.8 && abs( gP.z - gFloor ) < 0.12;
		if ( gKind == 1 ) {
			gCover = 1.0;
			vec2 gRim = min( gP.xy - gU[ 2 ].xy, gU[ 2 ].zw - gP.xy );
			float gSide = min( gRim.x, gRim.y );
			if ( ground ) {
				// The driveways outside don't get our lamps, so on the lowest floor they fade toward the street instead of ending at a line.
				if ( gLevel < 0.5 ) gDim = mix( 0.2, 1.0, smoothstep( - 0.5, 7.0, gSide ) );
				e = gFlat( gLevel, gAt, gDx, gDy, gU[ 10 ].y, raw );
				gDirt = raw.b;
				gDim = 1.0;
			}
			else if ( gNg.z < - 0.8 && gCeil - gP.z < 0.62 && gCeil - gP.z > - 0.12 ) { e = gFlat( gU[ 1 ].w + gLevel, gAt, gDx, gDy, gU[ 10 ].z, raw ); gDirt = 0.3 * raw.b; }
			else {
				// The outermost bit of a wall, seen from the street, is no lamp of its own.
				gDim = mix( 0.4, 1.0, smoothstep( 0.0, 0.6, gSide ) );
				e = gAround( gQ, gN, 1.0, 1.0 );
				gDim = 1.0;
			}
			#if defined( USE_NORMALMAP )
				e *= clamp( 1.0 + 1.6 * dot( gN - gNg, vec3( 0.3, 0.5, 0.0 ) ), 0.7, 1.3 );
			#endif
			lcFill = vec3( 0.0 );
			irradiance = e * occ;
			#ifdef RE_IndirectSpecular
			{
				vec3 r = gGrid( normalize( mix( reflect( - geometryViewDir, geometryNormal ), geometryNormal, pow4( material.roughness ) ) ) * mat3( viewMatrix ) );
				vec3 soft = gAround( gQ, r, 1.0, 1.0 ) * ( 0.36 * RECIPROCAL_PI );
				vec3 m = soft;
				#ifdef G_MIRROR
				if ( material.roughness < 0.5 && abs( r.z ) > 0.02 ) {
					// The slab above and the deck below as two mirrors' worth of picture: lamps show as bars in paint and glass.
					bool up = r.z > 0.0;
					float far = ( ( up ? gCeil : gFloor ) - gQ.z ) / r.z;
					vec2 at = ( gQ.xy + r.xy * far - gU[ 2 ].xy ) / ( gU[ 2 ].zw - gU[ 2 ].xy );
					vec2 out2 = smoothstep( 0.5, 0.503, abs( at - 0.5 ) );
					float gone = max( out2.x, out2.y );
					vec2 spread = vec2( far * ( 0.012 + material.roughness * 0.6 ) ) / ( gU[ 2 ].zw - gU[ 2 ].xy );
					vec4 px;
					vec3 l = gFlat( up ? gU[ 1 ].w + gLevel : gLevel, at, vec2( spread.x, 0.0 ), vec2( 0.0, spread.y ), 0.2, px );
					l = l * ( up ? 0.4 : 0.24 ) * RECIPROCAL_PI + ( up ? px.a * px.a * gU[ 7 ].y * gU[ 9 ].rgb : vec3( 0.0 ) );
					l = mix( l, soft, smoothstep( 24.0, 60.0, far ) );
					m = mix( mix( l, radiance, gone ), soft, smoothstep( 0.3, 0.5, material.roughness ) );
				}
				#endif
				radiance = m * occ;
				#ifdef USE_CLEARCOAT
					clearcoatRadiance = m * occ;
				#endif
			}
			#endif
		} else {
			float on = gKind == 2 ? gU[ 10 ].x : 1.0;
			if ( on > 0.0 ) irradiance += occ * ( gKind == 2 && ground ? gU[ 9 ].rgb * ( pow2( textureGrad( gMap, gTile( gLevel, gU[ 5 ].z, gAt, gU[ 4 ] ), gDx * gU[ 4 ].xy, gDy * gU[ 4 ].xy ).r ) * gU[ 8 ].x * on ) : gAround( gQ, gN, on, 0.0 ) );
		}
	}
}
#endif
`;

/** The campus' baked shade knows the building without its lamps: what it did under the decks is taken back. */
const KEEP = /* glsl */ `
gWas = reflectedLight.indirectDiffuse;
gWasS = reflectedLight.indirectSpecular;
#ifdef USE_CLEARCOAT
gWasC = clearcoatSpecularIndirect;
#endif
#include <aomap_fragment>`;

const TOTAL = 'vec3 totalDiffuse = ';
const TAKE = (own: string, after: string) => /* glsl */ `
if ( gCover > 0.5 ) {
	float own = ${own};
	reflectedLight.indirectDiffuse = gWas * own;
	reflectedLight.indirectSpecular = gWasS * own;
	#ifdef USE_CLEARCOAT
		clearcoatSpecularIndirect = gWasC * own;
	#endif
	float worn = 1.0 - 0.4 * gDirt;
	reflectedLight.indirectDiffuse *= worn;
	reflectedLight.directDiffuse *= worn;
	${after}
}
${TOTAL}`;

/**
 * The concrete picture repeats every 4 m, and its pores sit in a few patches: on a long beam that shows. Under the decks it is
 * mixed with itself at another size and turned, and what is left of the patches is faded.
 */
const CONCRETE = /* glsl */ `
#include <map_fragment>
#ifdef USE_MAP
{
	vec2 at = vMapUv;
	vec4 a = texture2D( map, at );
	vec4 b = texture2D( map, mat2( 0.545, 0.42, - 0.42, 0.545 ) * at + 0.37 );
	vec4 even = textureLod( map, at, 6.0 );
	diffuseColor.rgb *= ( mix( mix( a, b, 0.5 ), even, 0.35 ) / max( a, vec4( 0.02 ) ) ).rgb;
}
#endif`;

/** By name: what a material knows about its own shade, and what it does to its light later on. */
const OWN: Record<string, GarageLightOptions> = {
  garage_concrete: { grain: true },
  garage_concrete_far: { grain: true },
  'streets:cars': { shade: 'clamp( vCarSky * 1.12, 0.0, 1.0 )', mirror: true },
  'streets:cars:glass': { shade: '1.0', after: 'carOpen = 1.0;', mirror: true },
};

const has = new WeakSet<Material>();

export interface GarageLightOptions {
  /** Paint, glass, chrome: lamps show in it. */
  mirror?: boolean;
  /** GLSL, 0 to 1: how open this point is to its surroundings, for a model that brings its own shade. */
  shade?: string;
  /** Break up the repeat of its colour picture. */
  grain?: boolean;
  /** GLSL that runs once the light is in, under a deck. */
  after?: string;
}

/** Same words, same program: part of the material's cache key. */
const keyOf = (o: Required<GarageLightOptions>) => `|garage:${o.mirror ? 'm' : ''}${o.grain ? 'g' : ''}:${o.shade}:${o.after}`;

function options(m: Material, o: GarageLightOptions): Required<GarageLightOptions> {
  const own = OWN[m.name];
  return { mirror: o.mirror ?? own?.mirror ?? false, shade: o.shade ?? own?.shade ?? '1.0', after: o.after ?? own?.after ?? '', grain: o.grain ?? own?.grain ?? false };
}

/** The shader change itself, on what the material and its other owners have already made of it. */
function change(shader: WebGLProgramParametersWithUniforms, u: GarageUniforms, o: Required<GarageLightOptions>): void {
  let f = shader.fragmentShader;
  for (const at of ['#include <common>', '#include <lights_fragment_maps>', '#include <aomap_fragment>', TOTAL]) {
    if (!f.includes(at)) throw new Error(`garage light: "${at}" is not in the shader`);
  }
  f = f.replace('#include <common>', () => (o.mirror ? '#define G_MIRROR\n' : '') + PARS).replace('#include <lights_fragment_maps>', () => LIGHT).replace('#include <aomap_fragment>', () => KEEP).replace(TOTAL, () => TAKE(o.shade, o.after));
  if (o.grain) f = f.replace('#include <map_fragment>', () => CONCRETE);
  shader.fragmentShader = f;
  Object.assign(shader.uniforms, u);
}

/** A stand-in that borrows everything from `m` and has the garage's light: to compile the program before `m` itself needs it. */
export function rehearsal(m: Material, u: GarageUniforms, o: GarageLightOptions = {}): Material {
  const full = options(m, o);
  const s = Object.create(m) as Material;
  Object.defineProperties(s, { id: { value: nextId++ }, uuid: { value: `garage-${nextId}` } });
  (s as unknown as { _listeners?: unknown })._listeners = undefined;
  s.onBeforeCompile = (shader, renderer) => {
    m.onBeforeCompile(shader, renderer);
    change(shader, u, full);
  };
  s.customProgramCacheKey = () => m.customProgramCacheKey() + keyOf(full);
  return s;
}
let nextId = 2_000_000; // far above three's own counter, and above the stream's stand-ins

/** Light this material as the garages are lit. False if it already is, or is not a standard material. */
export function takeGarageLight(material: Material, o: GarageLightOptions = {}, u: GarageUniforms = shared): boolean {
  const m = material as MeshStandardMaterial;
  if (!m.isMeshStandardMaterial || has.has(m)) return false;
  has.add(m);
  const full = options(m, o);
  const before = m.onBeforeCompile;
  const key = m.customProgramCacheKey;
  m.onBeforeCompile = (shader, renderer) => {
    before.call(m, shader, renderer);
    change(shader, u, full);
  };
  // The default key is the text of onBeforeCompile, which is the same for everybody here: ask with the old one in place.
  m.customProgramCacheKey = () => {
    const now = m.onBeforeCompile;
    m.onBeforeCompile = before;
    try {
      return key.call(m) + keyOf(full);
    } finally {
      m.onBeforeCompile = now;
    }
  };
  m.needsUpdate = true;
  return true;
}
