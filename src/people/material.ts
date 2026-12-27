/**
 * How people are drawn: built-in standard material (so sun, shade and lamps work), with the bones read from a texture.
 * One shader for a single body (uniforms) and for the crowd (BatchedMesh, everything per person in a texture).
 *
 * Pose texture: 2 texels per bone, a turn and a shift (rig.ts, `write`). Two rows are mixed, so motion is smooth between
 * stored pictures and from one motion to the next. The spare number of bones 0, 1, 2 is where the head joint is now.
 */
import { DoubleSide, type IUniform, type Material, MeshDepthMaterial, MeshStandardMaterial, type Texture, Vector4, type WebGLProgramParametersWithUniforms } from 'three';
import { type RoomLight, lightRooms } from './room-light';

/** `_part` in the model files. */
export const PART = { skin: 0, top: 1, bottom: 2, shoes: 3, hair: 4, plain: 5, eyes: 6, under: 7 } as const;
/** Meters that a full `_blink` stands for: how far a point of the eyelid goes when the eye shuts. */
export const BLINK = 0.03;
/** Bones in the model files, and which two carry the head. */
export const FILE_BONES = 53;

/** What one person looks like and does, as the shader wants it: four times four numbers. See `writePerson`. */
export const PERSON_TEXELS = 4;

const PARS = /* glsl */ `
attribute vec4 _bones;
attribute vec4 _weights;
attribute vec4 _part;
attribute vec4 _blink;
uniform highp sampler2D pePoses;
uniform int peRows;
#ifdef USE_BATCHING
  uniform highp sampler2D pePeople;
  vec4 peInfo( int k ) { int i = int( getIndirectIndex( gl_DrawID ) ); return texelFetch( pePeople, ivec2( k, i ), 0 ); }
#else
  uniform vec4 peSolo[ 4 ];
  vec4 peInfo( int k ) { return peSolo[ k ]; }
#endif
vec3 peTurn( vec4 q, vec3 v ) { vec3 t = 2.0 * cross( q.xyz, v ); return v + q.w * t + cross( q.xyz, t ); }
vec4 peTexel( int row, int bone, int k ) {
  return texelFetch( pePoses, ivec2( ( ( row / peRows ) * ${FILE_BONES} + bone ) * 2 + k, row % peRows ), 0 );
}
vec3 peColor( float c ) {
  vec3 s = vec3( floor( c / 65536.0 ), mod( floor( c / 256.0 ), 256.0 ), mod( c, 256.0 ) ) / 255.0;
  return s * s * ( 0.7 * s + 0.3 );
}
vec4 pePose, peLook;
vec3 peAt, peNormal;
float peHead;
void peSkin( vec3 at, vec3 n ) {
  pePose = peInfo( 0 );
  peLook = peInfo( 1 );
  int a = int( pePose.x ), b = int( pePose.y );
  // A shade of 4 and more: the backpack is off, all of it goes to one point.
  if ( peLook.w >= 4.0 ) {
    peLook.w -= 4.0;
    if ( _part.y > 0.5 ) { peAt = vec3( 0.0, 1.0, 0.0 ); peNormal = vec3( 0.0, 1.0, 0.0 ); peHead = 0.0; return; }
  }
  // Straps lie on the shirt, not in it: a little outward from the middle of the body, over the shoulders upward.
  if ( _part.y > 0.5 ) at += 0.007 * normalize( vec3( at.x * 0.4, max( 0.0, at.y - 1.3 ), at.z + 1e-4 ) );
  float shut = peInfo( 3 ).z;
  if ( shut > 0.0 ) at += _blink.xyz * ( shut * ${BLINK.toFixed(3)} );
  peAt = vec3( 0.0 );
  peNormal = vec3( 0.0 );
  peHead = 0.0;
  for ( int k = 0; k < 4; k ++ ) {
    float w = _weights[ k ];
    if ( w <= 0.0 ) continue;
    int bone = int( _bones[ k ] + 0.5 );
    vec4 q = peTexel( a, bone, 0 ), t = peTexel( a, bone, 1 );
    if ( pePose.z > 0.0 ) {
      vec4 q2 = peTexel( b, bone, 0 );
      vec4 t2 = peTexel( b, bone, 1 );
      float same = dot( q, q2 );
      vec4 q3 = normalize( mix( q, same < 0.0 ? - q2 : q2, pePose.z ) );
      #ifdef USE_BATCHING
      if ( abs( same ) < 0.995 ) {
        // Two very different turns: mix where the joint is, or a hand flies off its arm on the way. Row = body: joints at rest.
        vec3 j = peTexel( int( pePose.w ), bone, 1 ).xyz;
        t.xyz = mix( peTurn( q, j ) + t.xyz, peTurn( q2, j ) + t2.xyz, pePose.z ) - peTurn( q3, j );
      } else
      #endif
      t = mix( t, t2, pePose.z );
      q = q3;
    }
    peAt += w * ( peTurn( q, at ) + t.xyz );
    peNormal += w * peTurn( q, n );
    peHead += w * ( bone == PE_HEAD ? 1.0 : bone == PE_NECK ? 0.45 : 0.0 );
  }
  if ( peHead > 0.0 && ( peLook.x != 0.0 || peLook.y != 0.0 ) ) {
    // Eyes and chin go where the person looks, the neck comes along part of the way.
    vec3 joint = vec3( peTexel( a, 0, 1 ).w, peTexel( a, 1, 1 ).w, peTexel( a, 2, 1 ).w );
    float yaw = peLook.x * peHead, pitch = peLook.y * peHead;
    float cy = cos( yaw ), sy = sin( yaw ), cp = cos( pitch ), sp = sin( pitch );
    mat3 look = mat3( cy, 0.0, - sy, 0.0, 1.0, 0.0, sy, 0.0, cy ) * mat3( 1.0, 0.0, 0.0, 0.0, cp, sp, 0.0, - sp, cp );
    peAt = joint + look * ( peAt - joint );
    peNormal = look * peNormal;
  }
}
`;

const VARYINGS = /* glsl */ `
varying vec2 vPeUv;
flat varying vec4 vPe; // layer, part, fade, shade of the skin
flat varying vec3 vPeTint;
varying float vPeHead;
`;

const SET = /* glsl */ `
vPeUv = uv;
vPeHead = peHead;
#ifdef USE_BATCHING
  vPe = vec4( _part.z, _part.x, peLook.z, peLook.w ); // which pictures: written into the shapes (crowd/view.ts)
#else
  vPe = vec4( pePose.w, _part.x, peLook.z, peLook.w );
#endif
{
  vec4 c = peInfo( 2 );
  float p = _part.x;
  vPeTint = p == 1.0 ? peColor( c.x ) : p == 2.0 ? peColor( c.y ) : p == 3.0 ? peColor( c.z ) : p == 4.0 ? peColor( c.w ) : p == 5.0 ? peColor( peInfo( 3 ).x ) : p == 7.0 ? peColor( peInfo( 3 ).y ) : vec3( 1.0 );
}
`;

const FRAGMENT = /* glsl */ `
uniform highp sampler2DArray peColors;
uniform highp sampler2DArray peReliefs;
uniform float peHeadless;
float peNoise( vec2 p ) { return fract( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ) ); }
`;

const COLOR = /* glsl */ `
{
  // Seen through the body's own eyes: no head and no neck, and nothing right in front of the lens.
  if ( peHeadless > 0.5 && ( vPeHead > 0.12 || dot( vViewPosition, vViewPosition ) < 0.035 ) ) discard;
  vec3 at = vec3( vPeUv, vPe.x );
  vec4 texel = texture( peColors, at );
  if ( vPe.z < 1.0 && peNoise( gl_FragCoord.xy ) >= vPe.z ) discard;
  if ( vPe.y == 4.0 ) {
    // Strands get thinner in the smaller copies of the picture: make up for it, or hair falls out with distance.
    vec2 px = vPeUv * vec2( textureSize( peColors, 0 ).xy );
    float lod = max( 0.0, 0.5 * log2( max( dot( dFdx( px ), dFdx( px ) ), dot( dFdy( px ), dFdy( px ) ) ) ) );
    if ( texel.a * ( 1.0 + 0.3 * lod ) < 0.42 ) discard;
  }
  diffuseColor.rgb *= texel.rgb * vPeTint;
  if ( vPe.y == 0.0 ) diffuseColor.rgb *= vPe.w;
}
`;
const ROUGH = /* glsl */ `
float roughnessFactor = vPe.y == 0.0 ? 0.56 : vPe.y == 6.0 ? 0.12 : vPe.y == 4.0 ? 0.5 : vPe.y == 3.0 ? 0.7 : vPe.y == 5.0 ? 0.72 : 0.9;
`;
const RELIEF = /* glsl */ `
if ( vPe.y != 6.0 ) {
  vec3 m = texture( peReliefs, vec3( vPeUv, vPe.x ) ).xyz * 2.0 - 1.0;
  vec3 q0 = dFdx( - vViewPosition ), q1 = dFdy( - vViewPosition );
  vec2 s0 = dFdx( vPeUv ), s1 = dFdy( vPeUv );
  vec3 a = cross( q1, normal ), b = cross( normal, q0 );
  vec3 T = a * s0.x + b * s1.x, B = a * s0.y + b * s1.y;
  float d = max( dot( T, T ), dot( B, B ) );
  if ( d > 0.0 ) normal = normalize( mat3( T, B, normal ) * vec3( m.xy * inversesqrt( d ), max( m.z, 0.2 ) ) );
}
`;

export interface PersonUniforms {
  pePoses: IUniform<Texture | null>;
  peRows: IUniform<number>;
  peColors: IUniform<Texture | null>;
  peReliefs: IUniform<Texture | null>;
  pePeople: IUniform<Texture | null>;
  peSolo: IUniform<Vector4[]>;
  /** 1 leaves out the head and the neck: for whoever looks out of them. */
  peHeadless: IUniform<number>;
}
export const personUniforms = (): PersonUniforms => ({
  pePoses: { value: null },
  peRows: { value: 1 },
  peColors: { value: null },
  peReliefs: { value: null },
  pePeople: { value: null },
  peSolo: { value: [new Vector4(), new Vector4(0, 0, 1, 1), new Vector4(), new Vector4()] },
  peHeadless: { value: 0 },
});

function swap(text: string, find: string, put: string): string {
  if (!text.includes(find)) throw new Error(`people: three's shader has no ${find}`);
  return text.replace(find, put);
}

function patchVertex(shader: WebGLProgramParametersWithUniforms, visible: boolean): void {
  let v = swap(shader.vertexShader, 'void main() {', `${visible ? VARYINGS : ''}\nPE_PARS\nvoid main() {`);
  // getIndirectIndex is declared by the batching chunk, which comes before main as well.
  v = v.replace('PE_PARS', () => PARS);
  if (v.includes('#include <beginnormal_vertex>') && visible) {
    v = swap(v, '#include <beginnormal_vertex>', 'peSkin( position, normal );\nvec3 objectNormal = peNormal;');
    v = swap(v, '#include <begin_vertex>', `vec3 transformed = peAt;\n${SET}`);
  } else v = swap(v, '#include <begin_vertex>', 'peSkin( position, vec3( 0.0, 1.0, 0.0 ) );\nvec3 transformed = peAt;');
  shader.vertexShader = v;
}

export interface PersonMaterials {
  /** For the picture. */
  look: MeshStandardMaterial;
  /** For shadow maps (`customDepthMaterial`). */
  shadow: Material;
}

/** `rooms`: for people who go indoors (only in a batch, where every person has a number for the room they are in). */
export function personMaterials(uniforms: PersonUniforms, bones: { head: number; neck: number }, rooms: RoomLight | null = null): PersonMaterials {
  const defines = { PE_HEAD: bones.head, PE_NECK: bones.neck };
  const look = new MeshStandardMaterial({ roughness: 0.85, metalness: 0, side: DoubleSide });
  look.name = 'person';
  look.defines = { ...look.defines, ...defines };
  look.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    patchVertex(shader, true);
    let f = swap(shader.fragmentShader, 'void main() {', `${VARYINGS}\n${FRAGMENT}\nvoid main() {`);
    f = swap(f, '#include <map_fragment>', COLOR);
    f = swap(f, '#include <roughnessmap_fragment>', ROUGH);
    f = swap(f, '#include <normal_fragment_maps>', RELIEF);
    shader.fragmentShader = f;
    if (rooms) lightRooms(shader, rooms, 'peInfo( 3 ).w');
  };
  look.customProgramCacheKey = () => `person-${bones.head}-${bones.neck}${rooms ? '-rooms' : ''}`;
  const shadow = new MeshDepthMaterial({ side: DoubleSide });
  shadow.name = 'person-shadow';
  shadow.defines = { ...defines };
  shadow.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    patchVertex(shader, false);
  };
  shadow.customProgramCacheKey = () => `person-shadow-${bones.head}-${bones.neck}`;
  return { look, shadow };
}

/** Colours of one person, 0xrrggbb as on a screen. */
export interface Tints {
  top: number;
  bottom: number;
  shoes: number;
  hair: number;
  plain: number;
  under: number;
  /** Multiplies the skin picture a little: 0.85 to 1.1. */
  skin: number;
}

/** Fill the 16 numbers of a person that do not change from frame to frame. */
export function writeTints(out: Float32Array, at: number, layer: number, t: Tints): void {
  out[at + 3] = layer;
  out[at + 6] = 1;
  out[at + 7] = t.skin;
  out[at + 8] = t.top;
  out[at + 9] = t.bottom;
  out[at + 10] = t.shoes;
  out[at + 11] = t.hair;
  out[at + 12] = t.plain;
  out[at + 13] = t.under;
}
