/**
 * What cars are made of. The model says which material a corner belongs to (aSurf.x, the order of SLOTS in
 * blender/streets/build_cars.py) and how much sky it sees (aSurf.y); the instance brings paint color, flakes and dirt.
 * Reflections, shadows and haze are the Light track's: its shader chunks stay in place.
 */
import { CustomBlending, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial, OneFactor, OneMinusSrcAlphaFactor, Vector2, Vector3 } from 'three';

/** Linear color, roughness, metalness. */
const SLOTS: [name: string, r: number, g: number, b: number, rough: number, metal: number][] = [
  ['paint', 1, 1, 1, 0.3, 0],
  ['trim', 0.014, 0.0145, 0.015, 0.62, 0],
  ['gloss', 0.006, 0.0062, 0.0065, 0.12, 0],
  ['gap', 0.0035, 0.0035, 0.0035, 0.9, 0],
  ['rubber', 0.0145, 0.014, 0.0135, 0.88, 0],
  ['rim', 0.42, 0.43, 0.44, 0.3, 0.85],
  ['chrome', 0.74, 0.75, 0.76, 0.12, 1],
  ['glass', 0.008, 0.0105, 0.011, 0.03, 0],
  ['lens', 0.26, 0.275, 0.29, 0.06, 0.45],
  ['tail', 0.24, 0.006, 0.008, 0.07, 0],
  ['amber', 0.4, 0.12, 0.01, 0.15, 0],
  ['bucket', 0.24, 0.25, 0.26, 0.28, 0.75],
  ['cloth', 0.03, 0.03, 0.031, 0.92, 0],
  ['liner', 0.26, 0.25, 0.23, 0.95, 0],
  ['plate', 0.6, 0.61, 0.63, 0.45, 0],
  ['under', 0.005, 0.005, 0.005, 0.95, 0],
  ['disc', 0.22, 0.22, 0.23, 0.38, 0.9],
  ['led', 0.5, 0.05, 0.04, 0.12, 0],
];

const VERT_PARS = /* glsl */ `#include <common>
attribute vec4 aSurf;
flat varying float vCarSlot;
varying float vCarSky;
varying vec3 vCarAt;
varying float vCarUp;
`;
const VERT = /* glsl */ `#include <begin_vertex>
vCarSlot = aSurf.x;
vCarSky = aSurf.y / 255.0;
vCarAt = position;
vCarUp = normal.y;
`;

const FRAG_PARS = /* glsl */ `#include <common>
uniform vec3 uCarColor[ ${SLOTS.length} ];
uniform vec2 uCarSurf[ ${SLOTS.length} ];
flat varying float vCarSlot;
varying float vCarSky;
varying vec3 vCarAt;
varying float vCarUp;
float carRough;
float carMetal;
float carCoat;
float carOpen;
float carHash( vec2 p ) {
	vec3 q = fract( vec3( p.xyx ) * 0.1031 );
	q += dot( q, q.yzx + 33.33 );
	return fract( ( q.x + q.y ) * q.z );
}
float carNoise( vec2 p ) {
	vec2 i = floor( p );
	vec2 f = p - i;
	f *= f * ( 3.0 - 2.0 * f );
	return mix( mix( carHash( i ), carHash( i + vec2( 1.0, 0.0 ) ), f.x ), mix( carHash( i + vec2( 0.0, 1.0 ) ), carHash( i + vec2( 1.0 ) ), f.x ), f.y );
}
`;

const FRAG = /* glsl */ `
{
	int slot = int( vCarSlot + 0.5 );
	vec3 c = uCarColor[ slot ];
	vec2 s = uCarSurf[ slot ];
	// the instance's fourth number: eighths of the sky a deck overhead takes away, times two, plus one for flakes, plus dirt
	float roof = floor( vColor.a * 0.5 );
	float rest = vColor.a - 2.0 * roof;
	carOpen = 1.0 - roof / 8.0;
	bool flakes = rest > 0.98;
	float dirt = flakes ? rest - 1.0 : rest;
	carCoat = 0.0;
	if ( slot == 0 ) {
		c = vColor.rgb;
		s = flakes ? vec2( 0.38, 0.45 ) : vec2( 0.42, 0.0 );
		carCoat = 1.0;
	}
	if ( slot != 12 && slot != 13 && slot != 3 && slot != 15 && slot != 16 ) {
		// dust lies on what looks up, road film climbs from the sills and the wheels
		vec2 p = vCarAt.xz * 2.6 + vCarAt.y * vec2( 1.7, 2.3 ) + vColor.rg * 57.0;
		float n = 0.6 * carNoise( p ) + 0.4 * carNoise( p * 4.7 );
		float streak = carNoise( vec2( vCarAt.z * 23.0, vCarAt.y * 1.6 ) + vColor.gb * 31.0 );
		float lying = smoothstep( 0.45, 0.98, vCarUp ) * ( 0.35 + 0.75 * n );
		float film = smoothstep( 0.78, 0.18, vCarAt.y ) * ( 0.35 + 0.5 * n + 0.35 * streak );
		float d = clamp( dirt * ( 0.42 * lying + 0.8 * film + 0.05 * n ), 0.0, 0.8 );
		if ( slot == 7 ) d *= 0.6;
		if ( slot == 4 ) d *= 0.35;
		c = mix( c, vec3( 0.235, 0.205, 0.17 ), d );
		s = mix( s, vec2( 0.8, 0.0 ), d );
		carCoat *= 1.0 - 0.9 * d;
	}
	diffuseColor.rgb = c;
	carRough = s.x;
	carMetal = s.y;
}
`;

const SHADE = /* glsl */ `#include <aomap_fragment>
{
	float sky = clamp( vCarSky * 1.12, 0.0, 1.0 ) * carOpen;
	float mirror = clamp( vCarSky * 1.9 - 0.25, 0.02, 1.0 ) * carOpen;
	reflectedLight.indirectDiffuse *= sky;
	reflectedLight.indirectSpecular *= mirror;
	#ifdef USE_CLEARCOAT
		clearcoatSpecularIndirect *= mirror;
	#endif
}
`;

const uniforms = {
  uCarColor: { value: SLOTS.map((s) => new Vector3(s[1], s[2], s[3])) },
  uCarSurf: { value: SLOTS.map((s) => new Vector2(s[4], s[5])) },
};

/** Everything of a car you can't see through. `coat`: a second, clear layer over the paint, for strong graphics cards. */
export function createCarMaterial(coat: boolean): MeshStandardMaterial {
  const m = coat ? new MeshPhysicalMaterial({ clearcoat: 1, clearcoatRoughness: 0.035, roughness: 1, metalness: 1 }) : new MeshStandardMaterial({ roughness: 1, metalness: 1 });
  m.name = 'streets:cars';
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', VERT_PARS).replace('#include <begin_vertex>', VERT);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', FRAG_PARS)
      .replace('#include <color_fragment>', coat ? FRAG : FRAG.replace('s = flakes ? vec2( 0.38, 0.45 ) : vec2( 0.42, 0.0 );', 's = flakes ? vec2( 0.2, 0.3 ) : vec2( 0.14, 0.0 );'))
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = carRough;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = carMetal;')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n#ifdef USE_CLEARCOAT\n	material.clearcoat *= carCoat;\n#endif')
      .replace('#include <aomap_fragment>', SHADE);
  };
  m.customProgramCacheKey = () => `streets:cars:${coat ? 'coat' : 'plain'}`;
  return m;
}

/** Windows and headlight covers of the nearest cars: what is behind them shows, what they mirror stays as bright as on any glass. */
export function createPaneMaterial(): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ color: 0x000000, roughness: 0.03, metalness: 0, transparent: true, depthWrite: false, blending: CustomBlending, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor });
  m.name = 'streets:cars:glass';
  m.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader.replace('#include <common>', VERT_PARS).replace('#include <begin_vertex>', VERT);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', FRAG_PARS)
      .replace('#include <color_fragment>', /* glsl */ `
	bool cover = int( vCarSlot + 0.5 ) == 8;
	float dirt = fract( vColor.a );
	float carOpen = 1.0 - floor( vColor.a * 0.5 ) / 8.0;
	vec2 p = vCarAt.xz * 3.1 + vCarAt.y * vec2( 2.7, 1.3 ) + vColor.rg * 57.0;
	float d = dirt * ( 0.10 + 0.32 * carNoise( p * 1.6 ) * carNoise( p * 6.0 + 9.0 ) );
	diffuseColor.rgb = vec3( 0.235, 0.205, 0.17 ) * d;
	// the back half of the car has darker glass
	diffuseColor.a = cover ? 0.04 : mix( 0.16, 0.62, smoothstep( 0.15, - 0.1, vCarAt.z ) );
	diffuseColor.a += d * ( 1.0 - diffuseColor.a );`)
      .replace('#include <opaque_fragment>', /* glsl */ `
	float edge = pow( 1.0 - saturate( abs( dot( normal, normalize( vViewPosition ) ) ) ), 5.0 );
	float covers = clamp( diffuseColor.a + ( 0.04 + 0.96 * edge ) * ( 1.0 - diffuseColor.a ), 0.0, 1.0 );
	gl_FragColor = vec4( outgoingLight * carOpen, covers );`);
  };
  m.customProgramCacheKey = () => 'streets:cars:glass';
  return m;
}

/** The soft dark patch under a car: how little sky the ground sees there. One unit square per car, stretched to its size. */
export function createContactMaterial(): MeshBasicMaterial {
  const m = new MeshBasicMaterial({ color: 0x000000, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -10, toneMapped: false });
  m.name = 'streets:cars:contact';
  m.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vAt;\nvarying vec2 vSize;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvSize = vec2( length( instanceMatrix[ 0 ].xyz ), length( instanceMatrix[ 2 ].xyz ) );\nvAt = position.xz * vSize;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vAt;\nvarying vec2 vSize;')
      .replace('#include <color_fragment>', /* glsl */ `
	// the square reaches 0.7 m past the body on every side; under the middle it is darkest, and at the wheels sharper
	vec2 q = abs( vAt ) - ( 0.5 * vSize - 0.7 ) + 0.35;
	float far = length( max( q, 0.0 ) ) + min( max( q.x, q.y ), 0.0 ) - 0.35;
	float k = smoothstep( 0.6, - 0.75, far );
	diffuseColor.a = 0.86 * k * ( 0.55 + 0.45 * k );`)
      // haze belongs to what is seen, not to a shadow
      .replace('#include <opaque_fragment>', 'gl_FragColor = vec4( 0.0, 0.0, 0.0, diffuseColor.a );')
      .replace('#include <tonemapping_fragment>', '')
      .replace('#include <colorspace_fragment>', '')
      .replace('#include <fog_fragment>', '');
  };
  m.customProgramCacheKey = () => 'streets:cars:contact';
  return m;
}
