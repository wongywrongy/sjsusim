/**
 * Light indoors for things that move: people, trays, cups. The rooms have their light in a grid of small volumes
 * (src/interiors); this reads the same grid, for whoever is inside. Outside nothing changes.
 */
import { Data3DTexture, HalfFloatType, type IUniform, Matrix4, RGBAFormat, Vector3, Vector4, type WebGLProgramParametersWithUniforms } from 'three';

const VOLUMES = 18 * 3;

export interface RoomLight {
  rlLamps: IUniform<Data3DTexture>;
  rlDay: IUniform<Data3DTexture>;
  rlAtlas: IUniform<Vector3>;
  rlVol: IUniform<Vector4[]>;
  rlLampC: IUniform<Vector3>;
  rlDayC: IUniform<Vector3>;
  rlGrid: IUniform<Matrix4>;
}
/** What the rooms offer: `uniforms` of an InteriorVisual. */
export interface RoomLightSource {
  iLampT: { value: Data3DTexture };
  iDayT: { value: Data3DTexture };
  iAtlas: { value: Vector3 };
  iVol: { value: Vector4[] };
  iLampC: { value: Vector3 };
  iDayC: { value: Vector3 };
  iGrid: { value: Matrix4 };
}

export function roomLight(): RoomLight {
  const none = new Data3DTexture(new Uint16Array(4), 1, 1, 1);
  none.format = RGBAFormat;
  none.type = HalfFloatType;
  none.needsUpdate = true;
  return {
    rlLamps: { value: none },
    rlDay: { value: none },
    rlAtlas: { value: new Vector3(1, 1, 1) },
    rlVol: { value: Array.from({ length: VOLUMES }, () => new Vector4(0, 0, 0, 1)) },
    rlLampC: { value: new Vector3() },
    rlDayC: { value: new Vector3() },
    rlGrid: { value: new Matrix4() },
  };
}
export function follow(to: RoomLight, from: RoomLightSource): void {
  to.rlLamps.value = from.iLampT.value;
  to.rlDay.value = from.iDayT.value;
  to.rlAtlas.value = from.iAtlas.value;
  to.rlVol.value = from.iVol.value;
  to.rlLampC.value = from.iLampC.value;
  to.rlDayC.value = from.iDayC.value;
  to.rlGrid.value = from.iGrid.value;
}

const VARY = /* glsl */ `
flat varying float vRlZone;
varying vec3 vRlAt;
`;
const PARS = /* glsl */ `
${VARY}
uniform highp sampler3D rlLamps;
uniform highp sampler3D rlDay;
uniform vec3 rlAtlas;
uniform vec4 rlVol[ ${VOLUMES} ];
uniform vec3 rlLampC;
uniform vec3 rlDayC;
uniform highp mat4 rlGrid;
float rlOn( vec4 s, vec3 n ) {
  float len = length( s.xyz );
  float k = min( len / max( s.w, 1e-5 ), 0.98 );
  float q = 0.5 + 0.5 * dot( n, s.xyz ) / max( len, 1e-5 );
  float a = ( 1.0 - k ) / ( 1.0 + k );
  return 0.25 * s.w * ( a + ( 1.0 - a ) * ( 2.0 + 2.0 * k ) * pow( max( q, 1e-4 ), 1.0 + 2.0 * k ) );
}
`;
const LIGHT = /* glsl */ `
if ( vRlZone > 0.5 ) {
  int z = int( vRlZone - 0.5 ) * 3;
  vec3 w = mat3( rlGrid ) * ( geometryNormal * mat3( viewMatrix ) );
  vec3 n = vec3( w.x, - w.z, w.y );
  vec3 g = clamp( ( vec3( vRlAt.x, - vRlAt.z, vRlAt.y ) - rlVol[ z ].xyz ) * rlVol[ z + 1 ].xyz, vec3( 0.5 ), vec3( rlVol[ z + 2 ].xy, rlVol[ z + 1 ].w ) - 0.5 );
  vec3 t = vec3( g.xy, g.z + rlVol[ z ].w ) * rlAtlas;
  vec4 lamps = texture( rlLamps, t ), day = texture( rlDay, t );
  irradiance = rlLampC * rlOn( lamps, n ) + rlDayC * rlOn( day, n );
  radiance = 0.3 * ( rlLampC * lamps.w + rlDayC * day.w ) * 0.25;
}
`;

/** `zone`: GLSL for one more than the number of the room's volume, 0 outside. The vertex shader must know `transformed`. */
export function lightRooms(shader: WebGLProgramParametersWithUniforms, light: RoomLight, zone: string): void {
  Object.assign(shader.uniforms, light);
  const put = (kind: 'vertexShader' | 'fragmentShader', find: string, code: string) => {
    if (!shader[kind].includes(find)) throw new Error(`people: three's shader has no ${find}`);
    shader[kind] = shader[kind].replace(find, () => code);
  };
  put('vertexShader', 'void main() {', `${VARY}\nuniform highp mat4 rlGrid;\nvoid main() {`);
  put(
    'vertexShader',
    '#include <project_vertex>',
    /* glsl */ `
#include <project_vertex>
vRlZone = ${zone};
{
  vec4 p = vec4( transformed, 1.0 );
  #ifdef USE_BATCHING
    p = batchingMatrix * p;
  #endif
  #ifdef USE_INSTANCING
    p = instanceMatrix * p;
  #endif
  vRlAt = ( rlGrid * ( modelMatrix * p ) ).xyz;
}
`,
  );
  put('fragmentShader', 'void main() {', `${PARS}\nvoid main() {`);
  put('fragmentShader', '#include <lights_fragment_maps>', `#include <lights_fragment_maps>\n${LIGHT}`);
}
