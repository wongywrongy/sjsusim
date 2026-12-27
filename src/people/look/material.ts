/**
 * How the new people are drawn: three's own standard material, so that the game's sun, shade, sky and lamps work, with one
 * shader for skin, cloth, hair and eyes. Four sheets (layers) hold what was baked: colour, slope, roughness, open sky, and how
 * much light comes through skin. A small repeating weave adds pores, knit, denim and cordura.
 *
 * What it adds to the standard shader, per pixel: 3 picture reads (the old people: 2), the slope from screen derivatives,
 * and per light about 15 operations on skin (red edge of the shade, sun through ears and fingers) or a cheaper light than
 * the standard one on hair (one highlight along the strands instead of the full gloss).
 */
import { Color, DoubleSide, type IUniform, type Material, MeshDepthMaterial, MeshStandardMaterial, type Texture, Vector3, type WebGLProgramParametersWithUniforms } from 'three';
import { type RoomLight, lightRooms } from '../room-light';

/** `_part`.y in the model file. */
export const KIND = { skin: 0, cloth: 1, painted: 2, hair: 3, lash: 4, eye: 5 } as const;
/** `_part`.z: which colour of the outfit goes in. */
export const SLOTS = 5;

const VERTEX = /* glsl */ `
attribute vec4 _bones;
attribute vec4 _weights;
attribute vec4 _part;
attribute vec4 _blink;
uniform highp sampler2D liPoses;
uniform float liShut;
vec3 liTurn( vec4 q, vec3 v ) { vec3 t = 2.0 * cross( q.xyz, v ); return v + q.w * t + cross( q.xyz, t ); }
vec3 liAt, liNormal;
void liSkin( vec3 at, vec3 n ) {
  at += _blink.xyz * ( liShut * LI_BLINK );
  liAt = vec3( 0.0 );
  liNormal = vec3( 0.0 );
  for ( int k = 0; k < 4; k ++ ) {
    float w = _weights[ k ];
    if ( w <= 0.0 ) break; // heaviest first
    int bone = int( _bones[ k ] + 0.5 ) * 2;
    vec4 q = texelFetch( liPoses, ivec2( bone, 0 ), 0 );
    liAt += w * ( liTurn( q, at ) + texelFetch( liPoses, ivec2( bone + 1, 0 ), 0 ).xyz );
    liNormal += w * liTurn( q, n );
  }
}
`;
/**
 * Many at once: who it is comes with the instance, and everything about them from the crowd's own textures (../material.ts
 * says what is in them). The same as peSkin there, for models whose weights go from heavy to light.
 */
const CROWD = /* glsl */ `
attribute vec4 _bones;
attribute vec4 _weights;
attribute vec4 _part;
attribute vec4 _blink;
attribute float _who;
uniform highp sampler2D pePoses;
uniform highp sampler2D pePeople;
uniform int peRows;
uniform vec3 liSkinTone;
vec4 liInfo( int k ) { return texelFetch( pePeople, ivec2( k, int( _who + 0.5 ) ), 0 ); }
vec3 liTurn( vec4 q, vec3 v ) { vec3 t = 2.0 * cross( q.xyz, v ); return v + q.w * t + cross( q.xyz, t ); }
vec4 liTexel( int row, int bone, int k ) { return texelFetch( pePoses, ivec2( ( ( row / peRows ) * LI_BONES + bone ) * 2 + k, row % peRows ), 0 ); }
vec3 liColor( float c ) {
  vec3 s = vec3( floor( c / 65536.0 ), mod( floor( c / 256.0 ), 256.0 ), mod( c, 256.0 ) ) / 255.0;
  return s * s * ( 0.7 * s + 0.3 );
}
vec3 liAt, liNormal;
vec4 liLook;
void liSkin( vec3 at, vec3 n ) {
  vec4 pose = liInfo( 0 );
  liLook = liInfo( 1 );
  liAt = vec3( 0.0, 1.0, 0.0 );
  liNormal = vec3( 0.0, 1.0, 0.0 );
  // A shade of 4 and more: the backpack is off, all of it goes to one point.
  if ( liLook.w >= 4.0 ) {
    liLook.w -= 4.0;
    if ( _part.z == LI_BAG ) return;
  }
  int a = int( pose.x ), b = int( pose.y );
  float shut = liInfo( 3 ).z;
  if ( shut > 0.0 ) at += _blink.xyz * ( shut * LI_BLINK );
  liAt = liNormal = vec3( 0.0 );
  float head = 0.0;
  for ( int k = 0; k < 4; k ++ ) {
    float w = _weights[ k ];
    if ( w <= 0.0 ) break;
    int bone = int( _bones[ k ] + 0.5 );
    vec4 q = liTexel( a, bone, 0 ), t = liTexel( a, bone, 1 );
    if ( pose.z > 0.0 ) {
      vec4 q2 = liTexel( b, bone, 0 ), t2 = liTexel( b, bone, 1 );
      float same = dot( q, q2 );
      vec4 q3 = normalize( mix( q, same < 0.0 ? - q2 : q2, pose.z ) );
      if ( abs( same ) < 0.995 ) {
        // Two very different turns: mix where the joint is, or a hand flies off its arm on the way.
        vec3 j = liTexel( int( pose.w ), bone, 1 ).xyz;
        t.xyz = mix( liTurn( q, j ) + t.xyz, liTurn( q2, j ) + t2.xyz, pose.z ) - liTurn( q3, j );
      } else t = mix( t, t2, pose.z );
      q = q3;
    }
    liAt += w * ( liTurn( q, at ) + t.xyz );
    liNormal += w * liTurn( q, n );
    head += w * ( bone == LI_HEAD ? 1.0 : bone == LI_NECK ? 0.45 : 0.0 );
  }
  if ( head > 0.0 && ( liLook.x != 0.0 || liLook.y != 0.0 ) ) {
    vec3 joint = vec3( liTexel( a, 0, 1 ).w, liTexel( a, 1, 1 ).w, liTexel( a, 2, 1 ).w );
    float yaw = liLook.x * head, pitch = liLook.y * head;
    float cy = cos( yaw ), sy = sin( yaw ), cp = cos( pitch ), sp = sin( pitch );
    mat3 look = mat3( cy, 0.0, - sy, 0.0, 1.0, 0.0, sy, 0.0, cy ) * mat3( 1.0, 0.0, 0.0, 0.0, cp, sp, 0.0, - sp, cp );
    liAt = joint + look * ( liAt - joint );
    liNormal = look * liNormal;
  }
}
`;
/** Colours of one of many: skin times how dark theirs is, clothes and hair, and the shoes over their picture. */
const CROWD_SET = /* glsl */ `
vLiUv = uv;
vLi = vec4( _part.xy, _part.x < 0.5 ? 28.0 : _part.x < 1.5 ? 70.0 : _part.x < 2.5 ? 78.0 : 65.0, liLook.z );
{
  vec4 c = liInfo( 2 );
  vLiTint = _part.y == 0.0 ? liSkinTone * liLook.w : _part.y == 2.0 ? liColor( c.z ) : _part.z == 1.0 ? liColor( c.x ) : _part.z == 2.0 ? liColor( c.y ) : _part.z == LI_BAG ? liColor( liInfo( 3 ).x ) : _part.z == 4.0 ? liColor( c.w ) : vec3( 1.0 );
}
`;
const FADE = /* glsl */ `
if ( vLi.w < 1.0 && fract( 52.9829189 * fract( dot( gl_FragCoord.xy, vec2( 0.06711056, 0.00583715 ) ) ) ) >= vLi.w ) discard;
`;
const VARYINGS = /* glsl */ `
varying vec2 vLiUv;
flat varying vec4 vLi; // sheet, kind, how often the weave repeats, how much of the person is there
flat varying vec3 vLiTint;
`;
const SET = /* glsl */ `
vLiUv = uv;
vLi = vec4( _part.xy, _part.x < 0.5 ? 28.0 : _part.x < 1.5 ? 70.0 : _part.x < 2.5 ? 78.0 : 65.0, 1.0 );
vLiTint = liTints[ int( _part.z + 0.5 ) ];
`;

const FRAGMENT = /* glsl */ `
uniform highp sampler2DArray liColors;
uniform highp sampler2DArray liReliefs;
uniform highp sampler2DArray liWeaves;
float liKind, liThin, liOpen;
vec2 liSlope;
vec3 liStrand;
#define LI_IS( k ) ( liKind == float( k ) )
`;

const COLOR = /* glsl */ `
vec4 liRelief;
{
  liKind = vLi.y;
  vec3 at = vec3( vLiUv, vLi.x );
  vec4 c = texture( liColors, at );
  liRelief = texture( liReliefs, at );
  liSlope = liRelief.xy * 2.0 - 1.0;
  liOpen = liRelief.w;
  liThin = 0.0;
  if ( LI_IS( ${KIND.hair} ) || LI_IS( ${KIND.lash} ) ) {
    // Strands get thinner in the smaller copies of the picture: make up for it, or hair falls out with distance.
    vec2 px = vLiUv * vec2( textureSize( liColors, 0 ).xy );
    float lod = max( 0.0, 0.5 * log2( max( dot( dFdx( px ), dFdx( px ) ), dot( dFdy( px ), dFdy( px ) ) ) ) );
    bool lash = LI_IS( ${KIND.lash} );
    float a = c.a * ( 1.0 + ( lash ? 0.0 : 0.26 ) * lod );
    #ifdef LI_SMOOTH
      a = lash ? 0.8 * a : clamp( ( a - 0.46 ) / max( fwidth( a ), 0.34 ) + 0.5, 0.0, 1.0 );
      if ( a < 0.06 ) discard;
      diffuseColor.a = a;
    #else
      if ( a < 0.42 ) discard;
    #endif
    // More between bright and dark strands than eight bits of the sheet keep.
    diffuseColor.rgb *= ( lash ? c.rgb : 1.35 * c.rgb * sqrt( c.rgb ) ) * vLiTint;
  } else {
    if ( LI_IS( ${KIND.skin} ) || LI_IS( ${KIND.cloth} ) ) {
      vec3 w = texture( liWeaves, vec3( vLiUv * vLi.z, vLi.x ) ).xyz;
      float much = LI_IS( ${KIND.skin} ) ? 0.5 : 1.0;
      liSlope += ( w.xy * 2.0 - 1.0 ) * much;
      c.rgb *= mix( 1.0, 0.45 + 1.1 * w.z, much );
    }
    if ( LI_IS( ${KIND.skin} ) ) liThin = c.a;
    // On cloth the picture says how much of the outfit's colour goes in: thread, dirt and zips keep theirs.
    diffuseColor.rgb *= c.rgb * ( LI_IS( ${KIND.cloth} ) ? mix( vec3( 1.0 ), vLiTint, c.a ) : vLiTint );
  }
}
`;
const RELIEF = /* glsl */ `
{
  if ( LI_IS( ${KIND.hair} ) ) {
    // The normals of the cards belong to the whole head of hair: the back of a card is lit like its front.
    normal *= faceDirection;
    nonPerturbedNormal *= faceDirection;
  }
  vec3 q0 = dFdx( - vViewPosition ), q1 = dFdy( - vViewPosition );
  vec2 s0 = dFdx( vLiUv ), s1 = dFdy( vLiUv );
  vec3 a = cross( q1, normal ), b = cross( normal, q0 );
  vec3 T = a * s0.x + b * s1.x, B = a * s0.y + b * s1.y;
  float d = max( dot( T, T ), dot( B, B ) );
  // The versions for far away take one point of the sheet for a whole limb: no direction there, only rounding noise.
  if ( d > 0.0 && dot( s0, s0 ) + dot( s1, s1 ) > 1e-12 ) normal = normalize( normal * sqrt( max( 0.04, 1.0 - dot( liSlope, liSlope ) ) ) + ( T * liSlope.x + B * liSlope.y ) * inversesqrt( d ) );
  // Along the strand: the way the picture's second coordinate goes.
  vec3 along = q1 * s0.x - q0 * s1.x;
  float l2 = dot( along, along );
  liStrand = l2 > 0.0 ? along * inversesqrt( l2 ) : vec3( 0.0, 1.0, 0.0 );
  #ifdef LC_LIT
    lcLeafy = LI_IS( ${KIND.hair} ) ? 0.35 : 0.6 * liThin;
  #endif
}
`;
/** In place of RE_Direct_Physical. */
const LIGHT = /* glsl */ `
void liDirect( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
  float ndl = dot( geometryNormal, directLight.direction );
  if ( LI_IS( ${KIND.hair} ) || LI_IS( ${KIND.lash} ) ) {
    float lit = saturate( ( ndl + 0.3 ) / 1.3 ) * mix( 0.45, 1.0, liOpen );
    vec3 h = normalize( directLight.direction + geometryViewDir );
    float t = dot( liStrand, h );
    float s = pow( max( 0.0, 1.0 - t * t ), 28.0 );
    reflectedLight.directDiffuse += directLight.color * lit * BRDF_Lambert( material.diffuseContribution );
    reflectedLight.directSpecular += directLight.color * lit * s * ( 0.010 + 0.10 * material.diffuseContribution );
    return;
  }
  RE_Direct_Physical( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
  if ( LI_IS( ${KIND.skin} ) ) {
    // Light that went in beside this point: the edge of the shade is wide and red.
    const vec3 w = vec3( 0.26, 0.09, 0.05 );
    vec3 more = saturate( ( ndl + w ) / ( 1.0 + w ) ) - saturate( ndl );
    // Through ears and fingers, only against the light and only faint.
    float back = saturate( - ndl ) * saturate( 0.3 - 0.7 * dot( directLight.direction, geometryViewDir ) );
    reflectedLight.directDiffuse += directLight.color * BRDF_Lambert( material.diffuseContribution ) * ( 0.55 * more + liThin * back * vec3( 0.50, 0.11, 0.05 ) );
  }
}
#undef RE_Direct
#define RE_Direct liDirect
`;
const OPEN = /* glsl */ `
reflectedLight.indirectDiffuse *= liOpen;
reflectedLight.indirectSpecular *= liOpen * ( LI_IS( ${KIND.hair} ) ? 0.35 : 1.0 );
`;

export interface LookUniforms {
  liPoses: IUniform<Texture | null>;
  liColors: IUniform<Texture | null>;
  liReliefs: IUniform<Texture | null>;
  liWeaves: IUniform<Texture | null>;
  /** 0 nothing (skin), 1 top, 2 bottom, 3 bag, 4 hair. */
  liTints: IUniform<Vector3[]>;
  /** 0 open .. 1 shut. */
  liShut: IUniform<number>;
}
export const lookUniforms = (): LookUniforms => ({
  liPoses: { value: null },
  liColors: { value: null },
  liReliefs: { value: null },
  liWeaves: { value: null },
  liTints: { value: Array.from({ length: SLOTS }, () => new Vector3(1, 1, 1)) },
  liShut: { value: 0 },
});
/** 0xrrggbb as on a screen to what the shader multiplies with. */
export function tint(out: Vector3, hex: number): Vector3 {
  const c = new Color(hex);
  return out.set(c.r, c.g, c.b);
}

function swap(text: string, find: string, put: string): string {
  if (!text.includes(find)) throw new Error(`people: three's shader has no ${find}`);
  return text.replace(find, () => put);
}
function patchVertex(shader: WebGLProgramParametersWithUniforms, visible: boolean, crowd: boolean): void {
  let v = swap(shader.vertexShader, 'void main() {', `${crowd ? CROWD : VERTEX}\n${visible ? `${VARYINGS}\n${crowd ? '' : `uniform vec3 liTints[ ${SLOTS} ];`}` : ''}\nvoid main() {`);
  if (visible) {
    v = swap(v, '#include <beginnormal_vertex>', 'liSkin( position, normal );\nvec3 objectNormal = liNormal;');
    v = swap(v, '#include <begin_vertex>', `vec3 transformed = liAt;\n${crowd ? CROWD_SET : SET}`);
  } else v = swap(v, '#include <begin_vertex>', 'liSkin( position, vec3( 0.0, 1.0, 0.0 ) );\nvec3 transformed = liAt;');
  shader.vertexShader = v;
}

export interface LookMaterials {
  look: MeshStandardMaterial;
  /** For shadow maps (`customDepthMaterial`). */
  shadow: Material;
}

/** For many at once. The first three are the crowd's own (../material.ts). */
export interface CrowdUniforms {
  pePoses: IUniform<Texture | null>;
  peRows: IUniform<number>;
  pePeople: IUniform<Texture | null>;
  liColors: IUniform<Texture | null>;
  liReliefs: IUniform<Texture | null>;
  liWeaves: IUniform<Texture | null>;
  /** Multiplies the skin picture before how dark somebody is. */
  liSkinTone: IUniform<Vector3>;
}
export interface CrowdPlan {
  bones: { count: number; head: number; neck: number };
  /** The light indoors, for those who are there. */
  rooms: RoomLight;
}

/** `smooth`: the picture has several samples per pixel, so strands may be partly there. `crowd`: for instances, see CROWD. */
export function lookMaterials(uniforms: LookUniforms | CrowdUniforms, blink: number, smooth: boolean, crowd: CrowdPlan | null = null): LookMaterials {
  const defines: Record<string, string> = { LI_BLINK: blink.toFixed(4) };
  if (crowd) Object.assign(defines, { LI_BONES: String(crowd.bones.count), LI_HEAD: String(crowd.bones.head), LI_NECK: String(crowd.bones.neck), LI_BAG: '3.0' });
  const look = new MeshStandardMaterial({ roughness: 0.8, metalness: 0, side: DoubleSide });
  look.name = 'person:next';
  look.alphaToCoverage = smooth;
  look.defines = { ...look.defines, ...defines, ...(smooth ? { LI_SMOOTH: '' } : {}) };
  look.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    patchVertex(shader, true, !!crowd);
    // The light takes double sided materials with soft edges for leaves. People are not.
    let f = `#undef ALPHA_TO_COVERAGE\n${shader.fragmentShader}`;
    f = swap(f, 'void main() {', `${VARYINGS}\nvoid main() {`);
    f = swap(f, '#include <lights_physical_pars_fragment>', `#include <lights_physical_pars_fragment>\n${FRAGMENT}\n${LIGHT}`);
    f = swap(f, '#include <map_fragment>', crowd ? FADE + COLOR : COLOR);
    f = swap(f, '#include <roughnessmap_fragment>', 'float roughnessFactor = liRelief.z;');
    f = swap(f, '#include <normal_fragment_maps>', RELIEF);
    f = swap(f, '#include <aomap_fragment>', `#include <aomap_fragment>\n${OPEN}`);
    shader.fragmentShader = f;
    if (crowd) lightRooms(shader, crowd.rooms, 'liInfo( 3 ).w');
  };
  const key = `person-next${crowd ? '-crowd' : ''}`;
  look.customProgramCacheKey = () => `${key}${smooth ? '-smooth' : ''}`;
  const shadow = new MeshDepthMaterial({ side: DoubleSide });
  shadow.name = 'person:next-shadow';
  shadow.defines = { ...defines };
  shadow.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    patchVertex(shader, false, !!crowd);
  };
  shadow.customProgramCacheKey = () => `${key}-shadow`;
  return { look, shadow };
}
