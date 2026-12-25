/**
 * The film: exposed scene light in, picture out. One curve for the whole game, as TypeScript (for the tests and the
 * exposure meter) and as GLSL (for every material and for the post chain).
 *
 *   y = x^c / (x^c + s^c)
 *
 * Contrast c sets how hard the middle is, s is the exposed light that lands on half. Chosen so that sunlit concrete
 * sits just under white and its shade keeps detail. Most of the curve works per channel, which bleaches very bright
 * colors toward white like film does; a part of it follows the brightest channel, which keeps a sunset orange and
 * a sky blue instead of sliding to yellow and cyan. Dark tones lose some color, as they do on film and to the eye:
 * without that, shade turns navy blue and a lawn at night turns green paint.
 */
import type { RGB } from './atmosphere';

export const FILM = { contrast: 1.42, half: 0.235, hue: 0.32, saturation: 1.14, darkSaturation: 0.62, darkEnd: 0.16 } as const;

const luma = (c: RGB) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

/** Exposed linear light to linear display light, 0..1. */
export function film(c: RGB): RGB {
  const k = FILM.half ** FILM.contrast;
  const curve = (x: number) => {
    const p = Math.max(0, x) ** FILM.contrast;
    return p / (p + k);
  };
  const top = Math.max(c[0], c[1], c[2], 1e-6);
  const topOut = curve(top);
  const out = c.map((x) => curve(x) * (1 - FILM.hue) + (Math.max(0, x) / top) * topOut * FILM.hue) as RGB;
  const l = luma(out);
  const t = Math.min(1, l / FILM.darkEnd);
  const s = FILM.darkSaturation + (FILM.saturation - FILM.darkSaturation) * t * (2 - t);
  return out.map((x) => Math.max(0, Math.min(1, l + (x - l) * s))) as RGB;
}

/** Linear 0..1 to an 8-bit sRGB value (not rounded). */
export const toSrgb8 = (x: number) => 255 * (x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055);

const f = (x: number) => (Number.isInteger(x) ? `${x}.0` : String(x));

/** `vec3 lcFilm( vec3 exposed )` and `vec3 lcDither( vec2 pixel )` (add the latter after the sRGB step). */
export const FILM_GLSL = /* glsl */ `
vec3 lcFilm( vec3 c ) {
	c = max( c, vec3( 0.0 ) );
	float top = max( max( c.r, c.g ), max( c.b, 1e-6 ) );
	vec4 p = pow( vec4( c, top ), vec4( ${f(FILM.contrast)} ) );
	p = p / ( p + ${f(FILM.half ** FILM.contrast)} );
	vec3 o = mix( p.rgb, c / top * p.a, ${f(FILM.hue)} );
	float l = dot( o, vec3( 0.2126, 0.7152, 0.0722 ) );
	float t = min( 1.0, l * ${f(1 / FILM.darkEnd)} );
	return clamp( l + ( o - l ) * mix( ${f(FILM.darkSaturation)}, ${f(FILM.saturation)}, t * ( 2.0 - t ) ), 0.0, 1.0 );
}
vec3 lcDither( vec2 p ) {
	// Triangular noise, one 8-bit step wide, different per channel and fixed on screen: hides bands in the sky.
	vec3 a = fract( vec3( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ), 0.0, 0.0 ) + vec3( 0.0, 0.31, 0.67 ) );
	vec3 q = fract( vec3( p.xyx ) * vec3( 0.1031, 0.1030, 0.0973 ) );
	q += dot( q, q.yzx + 33.33 );
	vec3 b = fract( ( q.xxy + q.yzz ) * q.zyx );
	return ( a + b - 1.0 ) / 255.0;
}
`;
