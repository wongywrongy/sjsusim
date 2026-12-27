/**
 * How trees are drawn. Three programs, shared by every species:
 *
 *   models      near and middle models: leaves and bark in one draw, stretched to the real tree in the vertex shader
 *   pictures    distant trees: one camera-facing card per tree
 *   shadows     every tree's shadow: the same pictures, turned towards the sun
 *
 * Both visible programs are three's standard material with a few chunks replaced, so sun, sky, haze and lamps come from
 * whatever light the game uses. What is ours is how a leaf answers: it lets light through, glows against the sun, and
 * sits in a crown that takes light away. That last part is baked into the models as four numbers per vertex (how much
 * light gets through the crown, on average and towards which side), so it is right for the sun at any hour.
 */
import { type CompressedArrayTexture, type DataTexture, DoubleSide, MeshStandardMaterial, NoBlending, ShaderChunk, ShaderMaterial, Vector3, type WebGLProgramParametersWithUniforms } from 'three';
import { WIND_GLSL, windUniforms } from '../wind';

/** Values that change per frame or while loading. The objects are shared by all materials. */
export interface TreeUniforms {
  /** Four texels per tree, see `treeTexels` in batches.ts. */
  uTrees: { value: DataTexture | null };
  /** Eight texels per model. */
  uVariants: { value: DataTexture | null };
  uColor: { value: CompressedArrayTexture | null };
  uData: { value: CompressedArrayTexture | null };
  uFar: { value: CompressedArrayTexture | null };
  uFarVis: { value: CompressedArrayTexture | null };
  /** The coverage of those pictures once more, larger, one page per channel: this casts the shadows. */
  uShade: { value: CompressedArrayTexture | null };
  /** Distant pictures of the new kind: color and coverage; facing, depth and light. */
  uViews: { value: CompressedArrayTexture | null };
  uViewsData: { value: CompressedArrayTexture | null };
  /** Direction to the light that casts shadows. */
  uSun: { value: Vector3 };
}

/** Reading a tree and its model. Used by all three programs. */
const TREE_GLSL = /* glsl */ `
uniform highp sampler2D uTrees;
uniform highp sampler2D uVariants;
uniform vec3 uSun;
in uint aTree;
vec4 trTree( int i, int k ) { return texelFetch( uTrees, ivec2( ( i & 255 ) * 4 + k, i >> 8 ), 0 ); }
/** Lean of the crown (x, z), packed by batches.ts. */
vec2 trLean( float c ) { c = mod( c, 1048576.0 ); float a = floor( c / 1024.0 ); return vec2( a, c - a * 1024.0 ) / 64.0 - 8.0; }
/** Share of the lean at a height: a trunk bends from the foot up to the middle of the crown. */
float trBend( float y, float mid ) { return pow( clamp( y / mid, 0.0, 1.0 ), 1.5 ); }
vec4 trModel( float v, int k ) { return texelFetch( uVariants, ivec2( k, int( v + 0.5 ) ), 0 ); }
`;

/**
 * The card a picture is shown on. A picture was taken from one of three heights; the real view (or the sun) is a little
 * higher or lower, and the real tree has other proportions. The crown is treated as an upright ellipsoid, whose outline
 * is known from every height, and the trunk fills the rest.
 *   d    unit vector towards the viewer or the sun
 *   c    (-1 or 1, 0 foot / 1 crown bottom / 2 top)
 */
const CARD_GLSL = /* glsl */ `
struct TrCard { vec3 at; vec3 right; vec3 up; vec3 toward; vec2 uv0; vec2 uv1; float page; float blend; vec2 flip; };

int trRise( float sinE, float jitter ) {
	float e = asin( clamp( sinE, - 1.0, 1.0 ) ) * 57.29578 + jitter * 8.0;
	return e > 52.5 ? 2 : e > 17.5 ? 1 : 0;
}

TrCard trCard( vec3 d, vec2 c, vec4 A, vec4 B, vec4 C, vec4 D, bool upright ) {
	TrCard o;
	vec4 M = trModel( D.w, 0 );                       // model height, radius, lowest leaves
	int rise = trRise( d.y, D.z - 0.5 );
	vec4 W = trModel( D.w, 1 + rise );                // half width, lowest and highest point of the picture
	float er = rise == 0 ? 0.0 : rise == 1 ? 0.6108652 : 1.2217305;
	float H = C.z, R = C.w, base = M.z * B.y;
	float flatD = max( length( d.xz ), 1e-4 );
	float ce = flatD, se = d.y;
	bool plane = upright && rise == 0;                // seen level: a card that really stands on the ground
	if ( plane ) { ce = 1.0; se = 0.0; }
	// outline of the crown in the picture and in reality
	float d0 = 0.5 * ( M.x - M.z ), m0 = 0.5 * ( M.x + M.z ) * cos( er ), h0 = length( vec2( d0 * cos( er ), M.y * sin( er ) ) );
	float d1 = 0.5 * ( H - base ), m1 = 0.5 * ( H + base ) * ce, h1 = length( vec2( d1 * ce, R * se ) );
	float cut = clamp( m0 - h0, W.y, W.z );
	float y = c.y < 0.5 ? W.y : c.y < 1.5 ? cut : W.z;
	float yy = c.y < 0.5 ? ( cut > 0.01 ? W.y * max( 0.0, m1 - h1 ) / cut : m1 + ( W.y - m0 ) * h1 / h0 ) : m1 + ( y - m0 ) * h1 / h0;
	float x = c.x * W.x * R / M.y;
	o.toward = d;
	o.right = vec3( d.z, 0.0, - d.x ) / flatD;
	o.up = cross( d, o.right );
	o.at = plane ? A.xyz + o.right * x + vec3( 0.0, yy, 0.0 )
		: A.xyz + o.right * x + o.up * yy + d * ( 0.5 * ( H + base ) * se );
	o.at.xz += trLean( C.y ) * ( c.y < 0.5 ? 0.0 : c.y < 1.5 ? trBend( base, 0.5 * ( H + base ) ) : 1.0 );
	// which two of the eight sides: four pictures, and their mirror images
	float turn = ( atan( d.x, d.z ) - A.w ) / 0.7853981634;
	float s = floor( turn );
	o.blend = smoothstep( 0.42, 0.58, turn - s );
	int s0 = int( mod( s, 8.0 ) ), s1 = int( mod( s + 1.0, 8.0 ) );
	o.flip = vec2( s0 > 3 ? - 1.0 : 1.0, s1 > 3 ? - 1.0 : 1.0 );
	vec4 P = trModel( D.w, rise == 0 ? 4 : 5 );       // page, corner of this model's pictures, width of one
	vec2 cell = rise == 0 ? vec2( P.w, 0.125 ) : vec2( 0.0625, 0.125 );
	vec2 corner = P.yz + vec2( rise == 2 ? 0.25 : 0.0, 0.0 );
	float v = ( W.z - y ) / ( W.z - W.y );
	o.uv0 = corner + vec2( float( s0 & 3 ) + 0.5 + 0.5 * c.x * o.flip.x, v ) * cell;
	o.uv1 = corner + vec2( float( s1 & 3 ) + 0.5 + 0.5 * c.x * o.flip.y, v ) * cell;
	o.page = P.x;
	return o;
}
`;

const VARYINGS = /* glsl */ `
flat varying uint vTrWord;
varying vec4 vTrVis;           // light through the crown: direction (world), average
varying vec4 vTrFoot;          // position relative to the trunk's foot, distance of the tree's own shadow card
flat varying vec4 vTrLook;     // shade, warmth, roughness, 1 = palm
#ifdef TR_FAR
#ifdef TR_VIEWS
varying vec2 vTrAt;           // place in the picture, -1..1 and 0..1
flat varying vec4 vTrSides;    // the two nearest sides (cells), share of the second, layer
flat varying vec3 vTrTone;     // color of the leaves next to their pictures
flat varying vec2 vTrGain;     // brightness against the middle model, 1 / mean green, below 0 if the tree flowers
flat varying vec4 vTrShift;    // sine of the angle to each side, width of the tree in its cell, 1 = trunk of a palm
flat varying float vTrBare;    // where the lowest leaves are in the picture, 0..1 from the top
#endif
varying vec4 vTrUV;
flat varying vec4 vTrPage;     // page, blend, mirror signs
flat varying vec3 vTrRight;
flat varying vec3 vTrToward;
#else
varying vec4 vTrUV;            // uv, layer, tint
flat varying float vTrLeaf;
#ifdef TR_NEW
flat varying float vTrLimit;   // how fast the edge between leaf and gap moves with the size of the picture, -1 = old kind
flat varying vec3 vTrTone;
#endif
#endif
`;

const VERTEX_PARS = /* glsl */ `
${TREE_GLSL}
${WIND_GLSL}
${VARYINGS}
#ifdef TR_FAR
${CARD_GLSL}
#else
attribute vec3 _pivot;
attribute vec4 _data;
attribute vec4 color;
#endif
`;

/** Replaces beginnormal_vertex and begin_vertex: everything about the vertex, in world space. */
const VERTEX_MAIN = /* glsl */ `
	int trI = int( aTree & 0x3FFFFu );
	vec4 trA = trTree( trI, 0 ), trB = trTree( trI, 1 ), trC = trTree( trI, 2 ), trD = trTree( trI, 3 );
	vec4 trS = trModel( trD.w, 6 );                  // leaf layer, bark layer, leaf roughness, palm
	vTrWord = aTree;
	vTrLook = vec4( trD.x, trD.y, trS.z, trS.w );
	vec3 objectNormal;
	vec3 trW;                                         // world position
	float trH = trC.z, trBase = trModel( trD.w, 0 ).z;
	vec2 trOff = trLean( trC.y );
#ifdef TR_FAR
	vec3 trMid = trA.xyz + vec3( trOff.x, 0.5 * ( trH + trBase * trB.y ), trOff.y );
	#ifdef TR_VIEWS
	{
		vec3 d = normalize( cameraPosition - trMid );
		bool raised = d.y > 0.40;
		vec4 W = trModel( trD.w, raised ? 9 : 8 );         // half width, low, high
		float steps = raised ? float( TR_RAISED ) : float( TR_LEVEL );
		float turn = mod( ( atan( d.x, d.z ) - trA.w ) / 6.2831853 * steps + steps, steps );
		float s = floor( turn ), f = turn - s, step_ = 6.2831853 / steps;
		vTrSides = vec4( s, mod( s + 1.0, steps ), smoothstep( 0.12, 0.88, f ), trModel( trD.w, 8 ).w );
		if ( raised ) vTrSides.xy += float( TR_LEVEL );
		vTrTone = trModel( trD.w, 10 ).yzw;
		vec4 trG = trModel( trD.w, 11 );
		vTrGain = vec2( trG.y, 1.0 / trG.z );
		vTrShift = vec4( sin( f * step_ ), sin( ( f - 1.0 ) * step_ ), trModel( trD.w, 9 ).w, trG.w > 0.0 ? position.z : 0.0 );
		float flatD = max( length( d.xz ), 1e-4 );
		vTrRight = vec3( d.z, 0.0, - d.x ) / flatD;
		vTrToward = raised ? d : vec3( d.x, 0.0, d.z ) / flatD;
		vec3 up = cross( vTrToward, vTrRight );
		float modelBase = trModel( trD.w, 0 ).z, cut = raised ? W.y : 0.72 * modelBase;
		float y = position.y < 0.5 ? W.y : position.y < 1.5 ? cut : W.z;
		float neck = trG.w;                                 // height of a palm's trunk, 0 for other trees
		if ( neck > 0.0 ) {
			cut = raised ? trModel( trD.w, 5 ).w : trModel( trD.w, 10 ).x;
			y = position.y < 0.5 ? ( raised ? - 0.3 : W.y ) : position.y < 1.5 ? cut : W.z;
		}
		float x = position.x * ( position.z > 0.5 ? trModel( trD.w, 0 ).w : 1.0 );
		vTrAt = vec2( x, ( W.z - y ) / ( W.z - W.y ) );
		vTrBare = raised || neck > 0.0 ? 9.0 : ( W.z - modelBase ) / ( W.z - W.y );
		// stretched like the models: the trunk up to the lowest leaves, and the crown
		float yy = raised ? y * trH / trModel( trD.w, 0 ).x : min( y, modelBase ) * trB.y + max( 0.0, y - modelBase ) * trB.z;
		float wide = trB.x;
		if ( neck > 0.0 ) {
			// the crown keeps its shape and sits on top of a longer or shorter trunk
			wide = position.z > 0.5 ? trC.x : trB.w;
			yy = position.y < 0.5 ? y : neck * trB.y * ( raised ? flatD : 1.0 ) + ( y - neck * ( raised ? 0.70711 : 1.0 ) ) * trB.w;
		}
		trW = trA.xyz + vTrRight * ( x * W.x * wide ) + up * yy;
		trW.xz += trOff * trBend( max( 0.0, trW.y - trA.y ), 0.5 * ( trH + trBase * trB.y ) );
		objectNormal = vTrToward;
		vTrUV = vec4( 0.0 );
		vTrPage = vec4( 0.0 );
	}
	#else
	TrCard k = trCard( normalize( cameraPosition - trMid ), position.xy, trA, trB, trC, trD, true );
	trW = k.at;
	objectNormal = k.toward;
	vTrUV = vec4( k.uv0, k.uv1 );
	vTrPage = vec4( k.page, k.blend, k.flip );
	vTrRight = k.right;
	vTrToward = k.toward;
	#endif
	vTrVis = vec4( 0.0, 0.0, 0.0, 1.0 );
	{
		float top = saturate( ( trW.y - trA.y ) / trH );
		trW.xz += windAt( trA.xz ) * ( 0.016 * trH * top * top );
	}
#else
	vec3 trQ = _pivot * 32.0;
	vec3 trO = ( position * 32.0 - trQ ) * ( _data.x > 0.5 ? trB.w : trC.x );
	trQ.y -= step( trQ.y, - 0.1 ) * 0.5;               // the foot reaches well into the ground, also on a slope
	float cs = cos( trA.w ), sn = sin( trA.w );
	vec3 trP = vec3( trQ.x * trB.x, min( trQ.y, trBase ) * trB.y + max( 0.0, trQ.y - trBase ) * trB.z, trQ.z * trB.x );
	float trCut = floor( trC.y / 1048576.0 ) * 0.25;
	if ( trCut > 0.0 && trP.y < trCut + 0.45 * _data.x && ( _data.x > 0.5 || dot( trQ.xz, trQ.xz ) > 0.16 ) ) { trO = vec3( 0.0 ); trP.xz = vec2( 0.0 ); }  // sawn off
	#define TR_TURN( v ) vec3( ( v ).x * cs + ( v ).z * sn, ( v ).y, ( v ).z * cs - ( v ).x * sn )
	vec3 trL = TR_TURN( trP + trO );
	trL.xz += trOff * trBend( trP.y, 0.5 * ( trH + trBase * trB.y ) );
	objectNormal = TR_TURN( normal );
	{
		// Wind: the trunk leans, limbs swing with their own rhythm, leaves flutter around their stems.
		float top = saturate( trL.y / trH );
		vec2 push = windAt( trA.xz + trL.xz * 0.6 );
		float beat = uWindTime * ( 1.1 + 0.7 * _data.z ) + _data.z * 41.0 + trD.z * 17.0;
		float limb = _data.y * uWindStrength;
		trL.xz += push * ( 0.016 * trH * top * top + 0.24 * _data.y );
		trL += vec3( 0.10 * sin( beat ), 0.075 * sin( beat * 1.31 + 1.7 ), 0.10 * cos( beat * 0.83 ) ) * limb;
		float tip = step( 0.5, _data.x ) * min( length( trO ), 1.0 );
		trL += objectNormal * ( sin( uWindTime * 5.3 + dot( trL, vec3( 3.1, 4.7, 2.3 ) ) ) * 0.028 * tip * uWindStrength );
	}
	trW = trA.xyz + trL;
	vec4 trV = vec4( color.xyz * 2.0 - 1.0, color.w );
	vTrVis = vec4( TR_TURN( trV.xyz ), trV.w );
	vTrLeaf = _data.x > 0.5 ? 1.0 : 0.0;
	#ifdef TR_NEW
		vec4 trN = trModel( trD.w, 7 );
		vTrLimit = _data.x > 0.9 ? trN.z : trN.w;
		if ( vTrLimit >= 0.0 && _data.x > 0.5 ) vTrLeaf = _data.x > 0.9 ? trModel( trD.w, 11 ).x : 1.0;  // measured: the two models are equally bright
		vTrTone = vTrLimit >= 0.0 ? trModel( trD.w, 10 ).yzw : vec3( 1.0 );
		if ( _data.x < 0.9 ) trS.x = trN.y;               // the middle model shows whole boughs, from another sheet
	#endif
	vTrUV = _data.x > 0.5 ? vec4( uv, trS.x, _data.w ) : vec4( uv.x * 32.0, - uv.y * 32.0, _data.x > 0.15 ? trModel( trD.w, 7 ).x : trS.y, _data.w );
#endif
	vTrFoot = vec4( trW - trA.xyz, dot( vec3( trOff.x, 0.5 * ( trH + trBase * trB.y ), trOff.y ), uSun ) );
`;

const FRAGMENT_PARS = /* glsl */ `
uniform vec3 uSun;
#ifdef TR_VIEWS
uniform mediump sampler2DArray uViews;
uniform mediump sampler2DArray uViewsData;
#endif
#ifdef TR_FAR
uniform mediump sampler2DArray uFar;
uniform mediump sampler2DArray uFarVis;
#else
uniform mediump sampler2DArray uColor;
uniform mediump sampler2DArray uData;
#endif
${VARYINGS}
vec4 trVis;       // light through the crown, as in vTrVis
float trLeaf;     // 1 leaf, 0 bark
float trThrough;  // how much light this spot of the leaf lets through
float trFleck;    // pattern of the leaves above, 0..1
float trGreen;    // 1 living leaf, 0 dead frond or a trunk in a picture
float trPetal;    // 1 a flower: more blue than green, as no leaf and no bark is
vec3 trTrue;      // where this point really is, while the shadow is looked up somewhere else

#ifdef TR_VIEWS
vec3 trFacing;    // which way this spot of the crown faces, world
/** Corner of a cell and the way through it: 8 x 2 cells, a hair inside so that neighbors do not show. */
vec3 trCell( float side, vec2 at ) {
	vec2 q = clamp( vec2( 0.5 + 0.5 * at.x, at.y ), vec2( 0.012, 0.006 ), vec2( 0.988, 0.994 ) );
	return vec3( ( vec2( mod( side, 8.0 ), floor( side / 8.0 ) ) + q ) * vec2( 0.125, 0.5 ), vTrSides.w );
}
#endif
float trNoise( vec2 p ) { return fract( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ) ); }

/** Share of this light that gets through the tree's own crown to this point. World direction. */
float trLight( vec3 l ) {
	float t = saturate( trVis.w + dot( trVis.xyz, l ) );
	#ifdef TR_VIEWS
		return saturate( ( t * 1.10 - 0.05 - trFleck ) * 1.7 + 0.5 );
	#elif defined( TR_FAR )
		return t;
	#else
		// Leaves are either in the sun or not: turn the average into patches the size of the gaps between leaves.
		return saturate( ( t * 1.16 - 0.08 - trFleck ) * 2.6 + 0.5 );
	#endif
}

void RE_Direct_Tree( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	#ifdef LC_LIT
		lcP = trTrue;
	#endif
	IncidentLight light = directLight;
	light.color *= trLight( directLight.direction * mat3( viewMatrix ) );
	if ( trLeaf < 0.5 ) {
		RE_Direct_Physical( light, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
		return;
	}
	float c = dot( geometryNormal, light.direction );
	// A leaf is thin and never quite flat: the lit side fades softly, and the other side lights up from behind.
	const float WRAP = 0.42;
	float front = saturate( ( c + WRAP ) / ( ( 1.0 + WRAP ) * ( 1.0 + WRAP ) ) );
	float back = saturate( ( WRAP - c ) / ( ( 1.0 + WRAP ) * ( 1.0 + WRAP ) ) );
	float against = pow3( saturate( - dot( geometryViewDir, light.direction ) ) );
	vec3 leaf = BRDF_Lambert( material.diffuseContribution );
	vec3 thin = leaf * mix( mix( vec3( 0.45 ), vec3( 1.02, 1.0, 0.46 ), trGreen ), vec3( 1.0, 0.80, 0.95 ), trPetal ) * trThrough;
	reflectedLight.directDiffuse += light.color * ( leaf * front + thin * back * ( 0.7 + 1.2 * against ) );
	// light handed on by the leaves around it
	reflectedLight.directDiffuse += directLight.color * leaf * mix( vec3( 0.80, 0.90, 0.45 ), vec3( 0.90, 0.72, 0.85 ), trPetal ) * ( TR_HANDED * trVis.w );
	// Gloss sits on the side we look at. The crown's normals point outwards, so turn them well towards the eye first:
	// seen edge-on, a mirror-like glint on every leaf would turn sunlit crowns white.
	vec3 facing = dot( geometryNormal, geometryViewDir ) < 0.0 ? - geometryNormal : geometryNormal;
	facing = normalize( facing + geometryViewDir * 0.6 );
	reflectedLight.directSpecular += light.color * ( 0.5 * saturate( dot( facing, light.direction ) ) ) * BRDF_GGX( light.direction, geometryViewDir, facing, material );
}
#undef RE_Direct
#define RE_Direct RE_Direct_Tree
`;

/** Replaces map_fragment: level change, color, coverage. */
const FRAGMENT_COLOR = /* glsl */ `
	{
		float f = float( ( vTrWord >> 18 ) & 63u ) / 63.0;
		if ( f < 0.99 ) {
			float n = trNoise( gl_FragCoord.xy );
			if ( ( vTrWord & ( 1u << 24 ) ) != 0u ? n < f : n >= f ) discard;
		}
	}
	trLeaf = 1.0;
	trThrough = 0.8;
	trFleck = 0.5;
	float trGloss = vTrLook.z;
	float trShade = 1.0;
	vec2 trBump = vec2( 0.0 );
#ifdef TR_VIEWS
	{
		// Two neighboring sides. Each spot is moved to where its depth puts it from this angle, so both show the same crown.
		vec4 d0 = texture( uViewsData, trCell( vTrSides.x, vTrAt ), 1.0 );
		vec4 d1 = texture( uViewsData, trCell( vTrSides.y, vTrAt ), 1.0 );
		// A bare trunk stands on the axis and stays put; the soft depth of the crown must not reach down into it.
		vec2 deep = ( vec2( d0.z, d1.z ) * 2.0 - 1.0 ) * vTrShift.z * ( 1.0 - smoothstep( vTrBare - 0.03, vTrBare + 0.05, vTrAt.y ) );
		vec2 cs = sqrt( 1.0 - vTrShift.xy * vTrShift.xy );
		vec2 gx = dFdx( vTrAt ) * vec2( 0.0625, 0.5 ) * 0.6, gy = dFdy( vTrAt ) * vec2( 0.0625, 0.5 ) * 0.6;  // as sharp as if nothing were moved
		float x0 = ( vTrAt.x + deep.x * vTrShift.x ) / cs.x;
		float x1 = ( vTrAt.x + deep.y * vTrShift.y ) / cs.y;
		vec4 c0 = textureGrad( uViews, trCell( vTrSides.x, vec2( x0, vTrAt.y ) ), gx, gy );
		vec4 c1 = textureGrad( uViews, trCell( vTrSides.y, vec2( x1, vTrAt.y ) ), gx, gy );
		// The change from one side to the next runs through the crown in patches, so leaves stay sharp at every angle.
		float w = 0.5 + 0.25 * ( sin( vTrAt.x * 31.0 + 2.0 * sin( vTrAt.y * 47.0 ) ) + sin( vTrAt.y * 83.0 + 2.0 * sin( vTrAt.x * 19.0 ) ) );
		w = vTrShift.w > 0.5 ? vTrSides.z : smoothstep( w - 0.14, w + 0.14, mix( - 0.14, 1.14, vTrSides.z ) );  // a palm's trunk looks the same from all sides
		float a0 = c0.a * ( 1.0 - w ), a1 = c1.a * w;
		diffuseColor.a = a0 + a1;
		#ifdef ALPHA_TO_COVERAGE
			diffuseColor.a = saturate( ( diffuseColor.a - 0.22 ) * 1.85 );
			if ( diffuseColor.a < 0.03 ) discard;
		#else
			if ( diffuseColor.a < 0.22 + 0.4 * trNoise( gl_FragCoord.xy + 17.0 ) ) discard;
		#endif
		diffuseColor.rgb = ( c0.rgb * a0 + c1.rgb * a1 ) / max( a0 + a1, 1e-3 );
		vec3 up = cross( vTrToward, vTrRight );
		vec2 n0 = d0.xy * 2.0 - 1.0, n1 = d1.xy * 2.0 - 1.0;
		vec3 r0 = vTrRight * cs.x + vTrToward * vTrShift.x, t0 = vTrToward * cs.x - vTrRight * vTrShift.x;
		vec3 r1 = vTrRight * cs.y + vTrToward * vTrShift.y, t1 = vTrToward * cs.y - vTrRight * vTrShift.y;
		vec3 m0 = r0 * n0.x + up * n0.y + t0 * sqrt( saturate( 1.0 - dot( n0, n0 ) ) );
		vec3 m1 = r1 * n1.x + up * n1.y + t1 * sqrt( saturate( 1.0 - dot( n1, n1 ) ) );
		trFacing = normalize( mix( m0, m1, w ) + vec3( 0.0, 1e-3, 0.0 ) );
		float open = mix( d0.w, d1.w, w );
		trVis = vec4( trFacing * open * TR_SIDED, open );
		trShade = vTrGain.x;                                   // measured against the middle model where the two change over
	}
#elif defined( TR_FAR )
	vec4 trC0 = texture( uFar, vec3( vTrUV.xy, vTrPage.x ) );
	vec4 trC1 = texture( uFar, vec3( vTrUV.zw, vTrPage.x ) );
	float trW1 = vTrPage.y;
	float trA0 = trC0.a * ( 1.0 - trW1 ), trA1 = trC1.a * trW1;
	diffuseColor.a = trA0 + trA1;
	#ifdef ALPHA_TO_COVERAGE
		diffuseColor.a = saturate( ( diffuseColor.a - 0.06 ) * 1.22 );
		if ( diffuseColor.a < 0.03 ) discard;
	#else
		if ( diffuseColor.a < 0.22 + 0.5 * trNoise( gl_FragCoord.xy + 17.0 ) ) discard;
	#endif
	diffuseColor.rgb = ( trC0.rgb * trA0 + trC1.rgb * trA1 ) / max( trA0 + trA1, 1e-3 );
	vec4 trV0 = texture( uFarVis, vec3( vTrUV.xy, vTrPage.x ) );
	vec4 trV1 = texture( uFarVis, vec3( vTrUV.zw, vTrPage.x ) );
	trV0.xyz = trV0.xyz * 2.0 - 1.0;
	trV1.xyz = trV1.xyz * 2.0 - 1.0;
	trV0.x *= vTrPage.z;
	trV1.x *= vTrPage.w;
	vec4 trV = mix( trV0, trV1, trW1 );
	vec3 trUp = cross( vTrToward, vTrRight );
	trVis = vec4( vTrRight * trV.x + trUp * trV.y + vTrToward * trV.z, trV.w );
#else
	trLeaf = min( vTrLeaf * 2.0, 1.0 );
	trVis = vTrVis;
	#ifdef TR_NEW
		vec4 trC = texture( uColor, vec3( vTrUV.xy, vTrUV.z ), vTrLimit < 0.0 ? 0.0 : - 0.6 * trLeaf );  // keeps the lobes of small leaves
	#else
	vec4 trC = texture( uColor, vec3( vTrUV.xy, vTrUV.z ) );
	#endif
	if ( trLeaf > 0.5 ) {
		#ifdef ALPHA_TO_COVERAGE
			#ifdef TR_NEW
				float cut = 0.5;
				if ( vTrLimit >= 0.0 ) {
					// smaller copies of the picture cover less above one half: lower the limit by as much
					vec2 dx = dFdx( vTrUV.xy ), dy = dFdy( vTrUV.xy );
					float a = dot( dx, dx ), b = dot( dy, dy );
					float size = 0.5 * log2( max( min( a, b ), max( a, b ) * TR_FINE ) * 4194304.0 );
					cut -= vTrLimit * clamp( size - 0.6, 0.0, 7.0 );
				}
				diffuseColor.a = saturate( ( trC.a - cut ) / max( fwidth( trC.a ), 1e-3 ) + 0.5 );
				if ( vTrLimit >= 0.0 ) {
					// a card seen from its edge would be a dark stroke
					vec3 flat_ = cross( dFdx( vViewPosition ), dFdy( vViewPosition ) );
					float seen = dot( flat_, vViewPosition );
					diffuseColor.a *= smoothstep( 0.018, 0.085, seen * seen / max( dot( flat_, flat_ ) * dot( vViewPosition, vViewPosition ), 1e-20 ) );
				}
			#else
			diffuseColor.a = saturate( ( trC.a - 0.5 ) / max( fwidth( trC.a ), 1e-3 ) + 0.5 );
			#endif
			if ( diffuseColor.a < 0.03 ) discard;
		#else
			if ( trC.a < 0.45 ) discard;
			diffuseColor.a = 1.0;
		#endif
	}
	vec4 trD = texture( uData, vec3( vTrUV.xy, vTrUV.z ) );  // only where there is a leaf
	if ( trLeaf > 0.5 ) {
		trThrough = trD.w * 1.15;
		trShade = mix( TR_DEEP, 1.0, trD.z ) * ( 0.84 + 0.32 * vTrUV.w ) * vTrLeaf;
	} else {
		trGloss = 0.45 + 0.55 * trD.z;
		trShade = mix( 0.45, 1.0, trD.w ) * ( 0.5 + vTrUV.w );
		// splashed soil, damp and shade at the foot, uneven all around
		float damp = vTrFoot.y - 0.16 * trC.g - 0.10 * sin( vTrFoot.x * 9.0 + vTrFoot.z * 13.0 );
		trShade *= mix( 0.5, 1.0, smoothstep( -0.12, 0.42, damp ) );
	}
	trBump = ( trD.xy * 2.0 - 1.0 ) * vec2( 1.0, - 1.0 );
	diffuseColor.rgb = trC.rgb;
	#ifdef TR_NEW
		diffuseColor.rgb *= mix( vec3( 1.0 ), mix( vec3( 1.05, 1.0, 0.86 ), vec3( 0.93, 1.0, 1.10 ), vTrUV.w ), vTrLimit < 0.0 ? 0.0 : trLeaf );  // no two boughs the same green
		// soil on the roots, higher in the hollows between them: the trunk grows out of the ground instead of standing on it
		if ( trLeaf < 0.5 && vTrLimit >= 0.0 ) diffuseColor.rgb = mix( vec3( 0.150, 0.132, 0.086 ), diffuseColor.rgb, 0.25 + 0.75 * smoothstep( 0.0, 0.12, vTrFoot.y - 0.10 * ( trD.w - 0.6 ) - 0.03 * sin( vTrFoot.x * 23.0 + vTrFoot.z * 17.0 ) ) );
	#endif
	{
		// The gaps between the leaves above, projected along the sun's rays, so the patches wander as the sun does.
		vec3 ax = normalize( vec3( uSun.z + 1e-4, 0.0, - uSun.x ) );
		vec2 q = vec2( dot( vTrFoot.xyz, ax ), dot( vTrFoot.xyz, cross( uSun, ax ) ) );
		float size = float( textureSize( uColor, 0 ).x );
		float lod = log2( size / 512.0 ) + max( 3.4, log2( max( length( vViewPosition ) * 0.27, 1.0 ) ) ) + log2( TR_FLECKS.z );
		float a = textureLod( uColor, vec3( q * 0.47 * TR_FLECKS.z + vTrLook.xy, TR_FLECKS.x ), lod ).a;
		float b = textureLod( uColor, vec3( q.yx * 0.171 * TR_FLECKS.z + 0.37, TR_FLECKS.y ), lod - 0.6 ).a;
		trFleck = mix( 0.5, a * 0.62 + b * 0.38, 0.92 ) + ( vTrUV.w - 0.5 ) * 0.22 * trLeaf;
	}
#endif
	trGreen = saturate( ( diffuseColor.g - diffuseColor.r ) * 4.0 / max( diffuseColor.g, 1e-3 ) );
	trPetal = saturate( ( diffuseColor.b - diffuseColor.g ) * 8.0 / max( diffuseColor.r, 1e-3 ) ) * trLeaf;
	#ifdef TR_VIEWS
		// Pink and green in one pixel make the brown of bark: in the crown of a flowering tree that is still flowers and leaves.
		if ( vTrGain.y < 0.0 ) trPetal = max( trPetal, ( 1.0 - trGreen ) * ( 1.0 - smoothstep( vTrBare - 0.05, vTrBare + 0.02, vTrAt.y ) ) );
		float trRich = diffuseColor.g * abs( vTrGain.y );
		trShade = mix( mix( 0.95, trShade, trPetal ), trShade * mix( 1.0, trRich, 0.35 ), trGreen );  // bark was right already; leaves get back the contrast small pictures lose
		trFleck = mix( mix( 0.5, 0.12, trPetal ), clamp( 0.95 - 0.45 * trRich, 0.1, 0.9 ), trGreen );  // the sun reaches what sticks out
	#endif
	// The leaf photographs are greener than a San José summer: a little less color, a little darker.
	diffuseColor.rgb = mix( diffuseColor.rgb, mix( vec3( dot( diffuseColor.rgb, vec3( 0.2126, 0.7152, 0.0722 ) ) ), diffuseColor.rgb, 0.84 ) * vec3( 0.95, 0.88, 0.95 ), trLeaf );
	#if defined( TR_NEW ) || defined( TR_VIEWS )
		diffuseColor.rgb *= mix( vec3( 1.0 ), vTrTone, trLeaf * trGreen );  // yellow leaves and wood keep their color
	#endif
	diffuseColor.rgb *= 1.0 + 0.13 * vTrLook.x;
	diffuseColor.rgb *= mix( vec3( 1.0 ), vec3( 1.0 + 0.16 * vTrLook.y, 1.0 + 0.03 * vTrLook.y, 1.0 - 0.16 * vTrLook.y ), trLeaf );
	diffuseColor.rgb *= trShade;
`;

/** Replaces normal_fragment_begin: normals are never flipped, a leaf faces the open side of its crown. */
const FRAGMENT_NORMAL = /* glsl */ `
	float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;
#ifdef TR_VIEWS
	vec3 normal = normalize( mat3( viewMatrix ) * trFacing );
	vec3 nonPerturbedNormal = normal;
#elif defined( TR_FAR )
	vec3 normal = normalize( mat3( viewMatrix ) * ( trVis.xyz + vTrToward * 0.12 + vec3( 0.0, 0.05, 0.0 ) ) );
	vec3 nonPerturbedNormal = normal;
#else
	vec3 normal = normalize( vNormal );
	vec3 nonPerturbedNormal = normal;
	{
		vec3 q0 = dFdx( - vViewPosition ), q1 = dFdy( - vViewPosition );
		vec2 s0 = dFdx( vTrUV.xy ), s1 = dFdy( vTrUV.xy );
		vec3 a = cross( q1, normal ), b = cross( normal, q0 );
		vec3 T = a * s0.x + b * s1.x, B = a * s0.y + b * s1.y;
		// each on its own length: a bark picture covers twice as much height as width
		T *= inversesqrt( max( dot( T, T ), 1e-12 ) );
		B *= inversesqrt( max( dot( B, B ), 1e-12 ) );
		normal = normalize( normal + ( T * trBump.x + B * trBump.y ) * mix( 1.0, 0.8, trLeaf ) );
	}
#endif
`;

/** After the sun, before the ambient light is used: less sky inside a crown, and it comes through green. */
const FRAGMENT_SKY = /* glsl */ `
	{
		float sky = saturate( trVis.w + 0.5 * dot( trVis.xyz, normal * mat3( viewMatrix ) ) );
		float ground = smoothstep( 0.0, 0.35, vTrFoot.y );
		sky = mix( sky, 1.0, TR_FLOOR ) * mix( 0.6, 1.0, ground );
		irradiance *= mix( mix( vec3( 0.80, 1.0, 0.62 ), vec3( 1.0, 0.82, 0.80 ), trPetal ), vec3( 1.0 ), sky ) * sky;
		trVis.w = sky;
	}
`;

/** The light's own chunk, with the shadow looked up on the sunny side of the tree's own shadow card. */
function lightsBegin(): string {
  const text = ShaderChunk.lights_fragment_begin;
  const call = 'lcBegin( - vViewPosition, nonPerturbedNormal );';
  if (!text.includes(call)) return `#include <lights_fragment_begin>\n${FRAGMENT_SKY}`;
  return `${text.replace(call, () => `${call}
	{
		// Shade by the tree's own leaves is already in trVis. Step past this tree's shadow card and ask what else is there.
		trTrue = lcP;
		float past = max( 0.0, vTrFoot.w + 0.4 - dot( vTrFoot.xyz, uSun ) );
		lcP += uSun * past;
		lcF.r += uSun.y * past;
		lcCover *= 0.3;
	}`)}\n${FRAGMENT_SKY}`;
}

function patch(shader: WebGLProgramParametersWithUniforms, uniforms: TreeUniforms): void {
  Object.assign(shader.uniforms, uniforms, windUniforms);
  shader.vertexShader = shader.vertexShader
    .replace('#include <clipping_planes_pars_vertex>', `#include <clipping_planes_pars_vertex>\n${VERTEX_PARS}`)
    .replace('#include <beginnormal_vertex>', VERTEX_MAIN)
    .replace('#include <begin_vertex>', 'vec3 transformed = trW;');
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <clipping_planes_pars_fragment>', `#include <clipping_planes_pars_fragment>\n${FRAGMENT_PARS}`)
    .replace('#include <map_fragment>', FRAGMENT_COLOR)
    .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = trGloss;')
    .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n\tmaterial.specularF90 = mix( 1.0, 0.22, trLeaf );')
    .replace('#include <normal_fragment_begin>', FRAGMENT_NORMAL)
    .replace('#include <lights_fragment_begin>', lightsBegin())
    .replace('#include <lights_fragment_maps>', '#include <lights_fragment_maps>\n\t#if defined( RE_IndirectSpecular )\n\tradiance *= trVis.w * mix( 1.0, 0.4, trLeaf );\n\t#endif');
}

/** Settings for trees of the new kind: how many pictures there are around a tree. */
export interface ViewSettings {
  level: number;
  raised: number;
  anisotropy: number;
}

type Flecks = readonly [first: number, second: number, scale?: number];
/** The first build: its elm and oak leaves. */
export const FIRST_FLECKS: Flecks = [1, 3];

function standard(uniforms: TreeUniforms, smooth: boolean, far: boolean, flecks: Flecks, views?: ViewSettings, sides = false): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ roughness: 0.7, metalness: 0, side: DoubleSide });
  m.name = far ? 'trees:pictures' : 'trees:models';
  m.alphaToCoverage = smooth;
  m.forceSinglePass = true;
  // light that finds its way between the leaves: the crowns of the new kind are open
  const kind = (old: string, fresh: string): string => (!views || (far && !sides) ? old : sides ? fresh : `( vTrLimit < 0.0 ? ${old} : ${fresh} )`);
  m.defines = { ...m.defines, TR_FLOOR: kind('0.07', '0.30'), TR_DEEP: kind('0.35', '0.55'), TR_HANDED: kind('0.10', '0.20') };
  m.defines.TR_FLECKS = `vec3( ${[flecks[0], flecks[1], flecks[2] ?? 1].map((v) => v.toFixed(3)).join(', ')} )`;
  if (far) m.defines = { ...m.defines, TR_FAR: '' };
  if (views && !far) m.defines = { ...m.defines, TR_NEW: '', TR_FINE: (1 / (views.anisotropy * views.anisotropy)).toFixed(5) };
  if (views && sides) {
    m.name = 'trees:views';
    m.defines = { ...m.defines, TR_VIEWS: '', TR_LEVEL: views.level, TR_RAISED: views.raised, TR_SIDED: '0.62' };
  }
  m.onBeforeCompile = (shader) => patch(shader, uniforms);
  m.customProgramCacheKey = () => `trees-${far ? 'far' : 'near'}${views ? '-new' : ''}${sides ? '-views' : ''}`;
  return m;
}

export interface TreeMaterials {
  models: MeshStandardMaterial;
  pictures: MeshStandardMaterial;
  /** Distant trees of the new kind, if there are any. */
  views: MeshStandardMaterial | null;
  shadows: ShaderMaterial;
  dispose(): void;
}

/** smooth: the picture is anti-aliased (several samples per pixel), so leaf edges can be partly covered. */
export function createTreeMaterials(uniforms: TreeUniforms, smooth: boolean, settings?: ViewSettings, flecks: Flecks = FIRST_FLECKS): TreeMaterials {
  const models = standard(uniforms, smooth, false, flecks, settings);
  const pictures = standard(uniforms, smooth, true, flecks);
  const views = settings ? standard(uniforms, smooth, true, flecks, settings, true) : null;
  const shadows = new ShaderMaterial({
    name: 'trees:shadows',
    side: DoubleSide,
    blending: NoBlending,
    uniforms: uniforms as unknown as Record<string, { value: unknown }>,
    vertexShader: /* glsl */ `
#include <common>
${TREE_GLSL}
${CARD_GLSL}
varying vec4 vUV2;
varying vec2 vAt;              // meters on the card
flat varying vec3 vPage;       // page, which of two sides, 1 = palm
void main() {
	int i = int( aTree & 0x3FFFFu );
	vec3 l = normalize( vec3( viewMatrix[ 0 ][ 2 ], viewMatrix[ 1 ][ 2 ], viewMatrix[ 2 ][ 2 ] ) );
	vec4 A = trTree( i, 0 ), D = trTree( i, 3 );
	TrCard k = trCard( l, position.xy, A, trTree( i, 1 ), trTree( i, 2 ), D, false );
	vUV2 = vec4( k.uv0, k.uv1 );
	vAt = vec2( dot( k.at - A.xyz, k.right ) + D.z * 90.0, dot( k.at - A.xyz, k.up ) + D.z * 37.0 );
	vPage = vec3( k.page, k.blend, trModel( D.w, 6 ).w );
	gl_Position = projectionMatrix * viewMatrix * vec4( k.at, 1.0 );
}`,
    fragmentShader: /* glsl */ `
uniform mediump sampler2DArray uShade;
varying vec4 vUV2;
varying vec2 vAt;
flat varying vec3 vPage;
vec3 hash3( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * vec3( 0.1031, 0.1030, 0.0973 ) ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.xxy + q.yzz ) * q.zyx ); }
/** Round spots of sun, one per cell at most: every small gap in a crown throws a picture of the sun on the ground. */
float flecks( vec2 p, float cell, float share ) {
	vec2 q = p / cell, c = floor( q ), f = q - c;
	float open = 0.0;
	for ( int y = - 1; y <= 1; y ++ ) for ( int x = - 1; x <= 1; x ++ ) {
		vec2 o = vec2( x, y );
		vec3 h = hash3( c + o );
		float size = 0.10 + 0.30 * fract( h.z * 7.31 );
		if ( h.z < share ) open = max( open, 1.0 - length( f - o - h.xy ) / size );
	}
	return open;
}
void main() {
	// The gaps are those of the real crown, seen from the sun. One side only: a mix of two would blur them.
	vec2 uv = vPage.y < 0.5 ? vUV2.xy : vUV2.zw;
	int page = int( vPage.x + 0.5 );
	float a = texture( uShade, vec3( uv, float( page >> 2 ) ), - 1.0 )[ page & 3 ];
	if ( a < 0.6 ) discard;
	// The gaps too small for the picture. Only where the shadow map is fine enough to hold them.
	float texel = max( length( dFdx( vAt ) ), length( dFdy( vAt ) ) );
	if ( vPage.z < 0.5 && texel < 0.09 ) {
		// they come in groups, where the crown is thin
		vec2 g = vAt * 0.55;
		float thin = 0.5 + 0.25 * ( sin( g.x * 2.1 + 1.7 * sin( g.y * 1.3 ) ) + sin( g.y * 2.7 + 1.3 * sin( g.x * 1.9 + 2.0 ) ) );
		vec2 q = vAt + 0.045 * sin( vAt.yx * vec2( 11.0, 13.0 ) ) + 0.022 * sin( vAt.yx * vec2( 31.0, 27.0 ) );  // no perfect circles
		if ( flecks( q, 0.26, 0.25 + 0.55 * thin ) > 0.0 || flecks( q + 13.7, 0.62, 0.10 + 0.42 * thin ) > 0.0 ) discard;
	}
	gl_FragColor = vec4( 1.0 );
}`,
  });
  return {
    models, pictures, views, shadows,
    dispose() {
      models.dispose();
      pictures.dispose();
      views?.dispose();
      shadows.dispose();
    },
  };
}
