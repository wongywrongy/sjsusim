/**
 * One wind for everything that sways: grass blades now, tree crowns when the tree track wants it.
 * No three.js import: the uniforms are plain `{ value }` objects, which three accepts as they are
 * (a vec2 may be a two-number array).
 *
 * Use in a material:
 *   shader.uniforms.uWindDir = windUniforms.uWindDir;        (same objects, so every material moves together)
 *   shader.uniforms.uWindStrength = windUniforms.uWindStrength;
 *   shader.uniforms.uWindTime = windUniforms.uWindTime;
 *   vertexShader = WIND_GLSL + vertexShader;                 then: vec2 push = windAt(worldPos.xz) * bendiness;
 *
 * Call advanceWind(dt, this) once per frame from update(). Several systems may call it; only the
 * first caller's clock counts, so the wind never runs at double speed.
 */

export const wind = {
  /** Unit vector the air moves toward, in (x, z). San José's afternoon breeze comes off the bay from the north-west. */
  dirX: 0.77,
  dirZ: 0.64,
  /** 0 still air, 1 a windy day. */
  strength: 0.4,
  /** Seconds of wind time. Frozen when `paused` is set (repeatable screenshots). */
  time: 0,
  paused: false,
};

export const windUniforms = {
  uWindDir: { value: [wind.dirX, wind.dirZ] as [number, number] },
  uWindStrength: { value: wind.strength },
  uWindTime: { value: 0 },
};

let owner: unknown = null;

/** Advance the wind clock. `key` identifies the caller (pass the system object). */
export function advanceWind(dt: number, key: unknown): void {
  if (owner === null) owner = key;
  if (owner !== key) return;
  if (!wind.paused) wind.time += dt;
  windUniforms.uWindDir.value[0] = wind.dirX;
  windUniforms.uWindDir.value[1] = wind.dirZ;
  windUniforms.uWindStrength.value = wind.strength;
  windUniforms.uWindTime.value = wind.time;
}

/** A system that stops must give the clock up so another one can drive it. */
export function releaseWind(key: unknown): void {
  if (owner === key) owner = null;
}

/**
 * windAt(p): horizontal push at world position p (meters, xz), in units of "meters of sway for a
 * part that bends fully". Gusts are bands that travel downwind at about 4 m/s with a slower, wider
 * swell on top, so neighbours move together and the lawn shows waves, not noise.
 */
export const WIND_GLSL = /* glsl */ `
uniform vec2 uWindDir;
uniform float uWindStrength;
uniform float uWindTime;
vec2 windAt(vec2 p) {
  float along = dot(p, uWindDir);
  float across = dot(p, vec2(-uWindDir.y, uWindDir.x));
  float t = uWindTime;
  float gust = sin(along * 0.35 - t * 1.4 + sin(across * 0.21 + t * 0.3) * 1.3);
  float swell = sin(along * 0.07 - t * 0.45 + across * 0.05);
  float flutter = sin(along * 2.3 + across * 1.7 - t * 4.1);
  float push = 0.55 + 0.3 * gust + 0.25 * swell;
  return uWindDir * (push * uWindStrength) + vec2(-uWindDir.y, uWindDir.x) * (flutter * 0.12 * uWindStrength);
}
`;
