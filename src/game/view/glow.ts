/**
 * Everything that glows in Dusk Run is drawn like the light's own lamp glows (src/light/lamp-view.ts): laid over the
 * finished picture as a second exposure, thinned by the same air. No lights, no fog, no tone mapping of its own.
 */
import { CustomBlending, DoubleSide, type IUniform, OneFactor, OneMinusSrcAlphaFactor, OneMinusSrcColorFactor, ShaderMaterial } from 'three';
import { SHARED_GLSL, sharedUniforms } from '../../light/chunks';

/** Seconds of show. One clock for every effect, so a picture is a function of it. */
export const clock: IUniform<number> = { value: 0 };

export interface GlowOptions {
  name: string;
  /** GLSL before main(), then the body: it sets gl_Position. */
  vertexHead: string;
  vertex: string;
  /** GLSL before main(), then the body: it sets `glow`, the color as the screen should show it. */
  fragmentHead: string;
  fragment: string;
  uniforms?: Record<string, IUniform>;
  /** Hides what is behind it as far as it is bright, so that it keeps its color in front of a sunlit wall. */
  covers?: boolean;
}

export function glowMaterial(o: GlowOptions): ShaderMaterial {
  const head = /* glsl */ `
#include <common>
uniform float dClock;
${SHARED_GLSL}
float seen( vec3 p ) { return exp( - lcU[ LC_U_HAZE ].g * length( p - cameraPosition ) ); }
`;
  return new ShaderMaterial({
    name: o.name,
    uniforms: { ...sharedUniforms(), dClock: clock, ...o.uniforms },
    vertexShader: `${head}${o.vertexHead}\nvoid main() {\n${o.vertex}\n}`,
    fragmentShader: `${head}${o.fragmentHead}\nvoid main() {\nvec3 glow = vec3( 0.0 );\n${o.fragment}
	gl_FragColor = vec4( pow( max( glow, vec3( 0.0 ) ), vec3( 2.2 ) ), min( 1.0, max( glow.r, max( glow.g, glow.b ) ) ) );
	#ifndef TONE_MAPPING
		if ( lcU[ LC_U_NIGHT ].w > 0.0 ) gl_FragColor.rgb *= lcU[ LC_U_NIGHT ].w;
	#endif
	#include <colorspace_fragment>
}`,
    blending: CustomBlending, blendSrc: OneFactor, blendDst: o.covers ? OneMinusSrcAlphaFactor : OneMinusSrcColorFactor, transparent: true, depthWrite: false, toneMapped: false, side: DoubleSide,
  });
}

export const smooth = (t: number): number => {
  const c = Math.max(0, Math.min(1, t));
  return c * c * (3 - 2 * c);
};
