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
const VARYINGS = /* glsl */ `
varying vec2 vLiUv;
flat varying vec4 vLi; // sheet, kind, how often the weave repeats, -
flat varying vec3 vLiTint;
`;
const SET = /* glsl */ `
vLiUv = uv;
vLi = vec4( _part.xy, _part.x < 0.5 ? 28.0 : _part.x < 1.5 ? 70.0 : _part.x < 2.5 ? 78.0 : 65.0, 0.0 );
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
  if ( d > 0.0 ) normal = normalize( normal * sqrt( max( 0.04, 1.0 - dot( liSlope, liSlope ) ) ) + ( T * liSlope.x + B * liSlope.y ) * inversesqrt( d ) );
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
function patchVertex(shader: WebGLProgramParametersWithUniforms, visible: boolean): void {
  let v = swap(shader.vertexShader, 'void main() {', `${VERTEX}\n${visible ? `${VARYINGS}\nuniform vec3 liTints[ ${SLOTS} ];` : ''}\nvoid main() {`);
  if (visible) {
    v = swap(v, '#include <beginnormal_vertex>', 'liSkin( position, normal );\nvec3 objectNormal = liNormal;');
    v = swap(v, '#include <begin_vertex>', `vec3 transformed = liAt;\n${SET}`);
  } else v = swap(v, '#include <begin_vertex>', 'liSkin( position, vec3( 0.0, 1.0, 0.0 ) );\nvec3 transformed = liAt;');
  shader.vertexShader = v;
}

export interface LookMaterials {
  look: MeshStandardMaterial;
  /** For shadow maps (`customDepthMaterial`). */
  shadow: Material;
}

/** `smooth`: the picture has several samples per pixel, so strands may be partly there. */
export function lookMaterials(uniforms: LookUniforms, blink: number, smooth: boolean): LookMaterials {
  const look = new MeshStandardMaterial({ roughness: 0.8, metalness: 0, side: DoubleSide });
  look.name = 'person:next';
  look.alphaToCoverage = smooth;
  look.defines = { ...look.defines, LI_BLINK: blink.toFixed(4), ...(smooth ? { LI_SMOOTH: '' } : {}) };
  look.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    patchVertex(shader, true);
    // The light takes double sided materials with soft edges for leaves. People are not.
    let f = `#undef ALPHA_TO_COVERAGE\n${shader.fragmentShader}`;
    f = swap(f, 'void main() {', `${VARYINGS}\nvoid main() {`);
    f = swap(f, '#include <lights_physical_pars_fragment>', `#include <lights_physical_pars_fragment>\n${FRAGMENT}\n${LIGHT}`);
    f = swap(f, '#include <map_fragment>', COLOR);
    f = swap(f, '#include <roughnessmap_fragment>', 'float roughnessFactor = liRelief.z;');
    f = swap(f, '#include <normal_fragment_maps>', RELIEF);
    f = swap(f, '#include <aomap_fragment>', `#include <aomap_fragment>\n${OPEN}`);
    shader.fragmentShader = f;
  };
  look.customProgramCacheKey = () => `person-next${smooth ? '-smooth' : ''}`;
  const shadow = new MeshDepthMaterial({ side: DoubleSide });
  shadow.name = 'person:next-shadow';
  shadow.defines = { LI_BLINK: blink.toFixed(4) };
  shadow.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    patchVertex(shader, false);
  };
  shadow.customProgramCacheKey = () => 'person-next-shadow';
  return { look, shadow };
}
