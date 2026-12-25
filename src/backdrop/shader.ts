/** Shader pieces shared by the backdrop's materials. */
import { ShaderChunk, ShaderLib } from 'three';

/**
 * Keep everything in front of the far plane. Low quality ends the view at 1500 m, which would cut off most of downtown.
 * So the last tenth of the view distance has to hold everything from there to infinity, still in the right order. That
 * leaves one step of depth for some 20 m, so whatever shares a step is drawn from far to near (`farFirst` in index.ts).
 * The hills lie a hair behind (HILL_DEPTH), the sky at 1.
 */
export const DEPTH_CLAMP = /* glsl */ `
  if (projectionMatrix[2][3] < 0.0) {
    float start = 0.9 * projectionMatrix[3][2] / (projectionMatrix[2][2] + 1.0);
    if (gl_Position.w > start) {
      float before = projectionMatrix[3][2] / start - projectionMatrix[2][2];
      gl_Position.z = 0.999998 * gl_Position.w - max(0.0, 0.999998 - before) * start;
    }
  }
`;
export const HILL_DEPTH = '0.999999';

export const HASH = /* glsl */ `
  float bdHash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
  }
  float bdNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(bdHash(i), bdHash(i + vec2(1, 0)), f.x), mix(bdHash(i + vec2(0, 1)), bdHash(i + vec2(1, 1)), f.x), f.y);
  }
`;

/**
 * Haze changes its pace on the way out. Up to here it is the scene's own, so that campus and city match; at that pace
 * nothing would be left of the hills, which in San Jose are in plain view 20 km away. SEAM: where the modelled city
 * ends, for `scene.fog`, which three.js applies to all of it. NEAR_AIR: past the furthest campus building.
 */
export const SEAM = 2300;
export const NEAR_AIR = 1100;
/** Beyond that, the distance over which haze thickens by a factor e. */
export const CLEAR_DAY = 32_000;

/**
 * Is the light track's shader library installed? It draws the sky after everything solid and takes haze from a sky
 * panorama. If its names ever change this says no, and the backdrop falls back to `scene.fog`.
 */
export function hasSkyPanorama(): boolean {
  const c = ShaderChunk.common;
  return ShaderLib.lambert.fragmentShader.includes('#define LC_ON') && ['uniform sampler2D lcSky', '#define LC_U_HAZE', 'float lcRow('].every((s) => c.includes(s));
}

/**
 * Haze for the light track's system: the same air as its `lcHaze`, but without the fade to sky before the camera's far
 * plane (that would wipe out the skyline on low quality), and thinner and less blue past NEAR_AIR.
 */
const PANORAMA_HAZE = /* glsl */ `
  vec3 bdHaze(vec3 c, vec3 w) {
    float d = length(w);
    float thin = exp(-max(0.0, cameraPosition.y + 0.5 * w.y) * 0.0008);
    vec3 beta = lcU[LC_U_HAZE].rgb;
    vec3 far = mix(beta, vec3(beta.g), 0.55) * min(1.0, ${(1 / CLEAR_DAY).toExponential(4)} / max(beta.g, 1e-8));
    vec3 t = exp(-thin * (beta * min(d, ${NEAR_AIR.toFixed(1)}) + far * max(0.0, d - ${NEAR_AIR.toFixed(1)})));
    float lod = mix(5.0, 1.5, smoothstep(100.0, 2500.0, d));
    vec3 air = textureLod(lcSky, vec2(atan(w.z, w.x) * 0.15915494, lcRow(max(w.y / d, 0.014))), lod).rgb;
    return c * t + air * (1.0 - t);
  }
`;

interface Source {
  vertexShader: string;
  fragmentShader: string;
}

/** Give a lit material the haze of whatever sky system runs. The material needs `fog: !panorama`. */
export function addHaze(shader: Source, panorama: boolean): void {
  if (!panorama) return;
  shader.fragmentShader = hook(shader.fragmentShader, 'common', PANORAMA_HAZE);
  shader.fragmentShader = hook(shader.fragmentShader, 'tonemapping_fragment', 'gl_FragColor.rgb = bdHaze(gl_FragColor.rgb, -vViewPosition * mat3(viewMatrix));', 'before');
}

/**
 * Ground seen at a low angle is not seen at all here: trees hide it, with roofs in between. This paints that, as rows of
 * crowns around Tower Hall, and at night the lamps between them. Used past the drawn trees, out to the foot of the hills.
 */
export const CANOPY = /* glsl */ `
  // How far the bearing of p changes from one pixel to the next. (fwidth of the angle itself jumps due south.)
  float bdTurn(vec2 p, float r) {
    vec2 x = dFdx(p), y = dFdy(p);
    return (abs(p.y * x.x - p.x * x.y) + abs(p.y * y.x - p.x * y.y)) / (r * r);
  }

  // p: place (x, z). broad: average colour of the ground around it. eye: unit vector to the camera. dist: meters to it.
  // rgb = colour, a = how much of the ground it covers.
  vec4 bdCanopy(vec2 p, vec3 broad, vec3 eye, float dist) {
    float low = 1.0 - smoothstep(0.05, 0.20, abs(eye.y));
    float lum = dot(broad, vec3(0.2126, 0.7152, 0.0722));
    float green = 1.0 - smoothstep(0.125, 0.25, lum);        // few trees over industry, freeways and big lots
    float cover = low * mix(0.45, 0.94, green) * smoothstep(260.0, 620.0, dist);
    float r = max(length(p), 1.0);
    float a = atan(p.x, -p.y);
    float l = log(r) / 0.135;
    float j = floor(l), v = l - j;
    float ring = exp((j + 0.5) * 0.135) / 9.5;               // crowns about 9.5 m apart
    float u = a * ring + j * 17.31;
    float fu = bdTurn(p, r) * ring, fv = fwidth(l);
    float k = floor(u), f = fract(u) - 0.5;
    float h = bdHash(vec2(k, j));
    float top = (0.30 + 0.62 * h) * sqrt(max(0.0, 1.0 - 3.0 * f * f));
    float crown = smoothstep(top + fv, top - fv, v);
    vec3 leaf = mix(vec3(0.034, 0.054, 0.020), vec3(0.098, 0.108, 0.042), bdHash(vec2(k * 1.7, j + 3.1)));
    leaf *= 0.62 + 0.62 * clamp(v / max(top, 0.2), 0.0, 1.0);
    float wide = mix(0.16, 0.62, bdHash(vec2(j, 4.7)));      // houses in one row, long sheds in the next
    float r1 = bdHash(vec2(floor(u * wide), j + 0.5));
    float roof = step(0.66 - 0.25 * (1.0 - green), r1);
    vec3 behind = mix(vec3(0.028, 0.038, 0.018), vec3(0.33, 0.31, 0.27) * (0.45 + 0.85 * fract(r1 * 37.0)), roof * step(v, 0.45 + 0.4 * fract(r1 * 91.0)));
    vec3 mean = mix(vec3(0.062, 0.076, 0.032), vec3(0.20, 0.19, 0.165), 0.17 + 0.3 * (1.0 - green));
    mean *= 0.85 + 0.3 * bdNoise(vec2(a * 160.0, l * 1.7));
    float tall = r * 0.135 * abs(eye.y) / 9.5;                // rows are drawn for low eyes; from the air they stretch
    float detail = clamp(1.55 - 1.25 * max(fu, fv), 0.0, 1.0) * (1.0 - smoothstep(1.5, 4.0, tall));
    return vec4(mix(mean, mix(behind, leaf, crown), detail), cover);
  }

  // One layer of lights in rows around Tower Hall. n: how often the rows have been doubled in height.
  vec3 bdLightRows(float a, float l, vec2 px, float n) {
    float row = 0.036 * exp2(n);
    float j = floor(l / row), v = l / row - j;
    float r = exp((j + 0.5) * row);
    // Whole steps of cell width, so that lights keep their place while the camera moves.
    float ring = r / 30.0 / exp2(floor(log2(clamp(r / 2600.0, 1.0, 8.0))));
    float u = a * ring + j * 7.77 + n * 3.1;
    vec2 id = vec2(floor(u), j + n * 61.0);
    float h = bdHash(id);
    vec2 size = max(vec2(px.x * ring, px.y / row), 1e-4);
    vec2 q = (vec2(fract(u), v) - 0.3 - 0.4 * vec2(bdHash(id + 5.3), bdHash(id + 9.1))) / max(size * 0.7, vec2(0.02));
    float light = mix(exp(-dot(q, q)), 0.3, clamp(size.x * 1.8 - 0.6, 0.0, 1.0)) * step(h, 0.55);
    return mix(vec3(1.0, 0.56, 0.22), vec3(1.0, 0.88, 0.72), bdHash(id + 1.7)) * light * (0.2 + 1.5 * h * h / 0.3);
  }

  // Lamps and lit windows of the valley, as points about a pixel wide that never get smaller.
  vec3 bdValleyLights(vec2 p) {
    float r = max(length(p), 1.0);
    float l = log(r);
    vec2 px = vec2(bdTurn(p, r), fwidth(l));
    float n = log2(max(px.y * 2.6 / 0.036, 1.0));
    float a = atan(p.x, -p.y);
    return mix(bdLightRows(a, l, px, floor(n)), bdLightRows(a, l, px, floor(n) + 1.0), fract(n));
  }
`;

/** Insert code before or after a three.js shader chunk; fails loudly if a three.js update renames it. */
export function hook(source: string, chunk: string, code: string, where: 'before' | 'after' = 'after'): string {
  const tag = `#include <${chunk}>`;
  if (!source.includes(tag)) throw new Error(`backdrop: three.js shader has no ${tag}`);
  return source.replace(tag, () => (where === 'after' ? `${tag}\n${code}` : `${code}\n${tag}`));
}
