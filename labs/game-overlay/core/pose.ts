/**
 * Where a picture is taken from, and the flat coordinates of a glass plate. Pure math: no three.js, no DOM.
 *
 * World frame as everywhere: +X east, +Y up, -Z north. Yaw is a compass bearing in radians (0 north, pi/2 east), pitch
 * is radians above the horizon. A plate point is (a, b): how far right and up a ray leaves the plate's axis, as a
 * tangent. That is what a flat sheet of glass in front of one eye measures, whatever the screen size or field of view.
 */
export type V3 = [number, number, number];

/** Standing place and view direction. The eye is always standing height above the ground, so it is not stored. */
export interface Pose {
  x: number;
  z: number;
  yaw: number;
  pitch: number;
}

export interface Eye {
  x: number;
  y: number;
  z: number;
}

/** Right, up and forward unit vectors of a view. */
export interface Basis {
  r: V3;
  u: V3;
  f: V3;
}

export const EYE_HEIGHT = 1.65;
export const DEG = Math.PI / 180;

/** Half height and half width of a plate, as tangents. 7 to 5 like the old half-plate glass; 40 degrees tall. */
export const PLATE = { tanY: Math.tan(20 * DEG), tanX: Math.tan(20 * DEG) * 1.4 } as const;

export function basis(yaw: number, pitch: number, out: Basis = { r: [0, 0, 0], u: [0, 0, 0], f: [0, 0, 0] }): Basis {
  const sy = Math.sin(yaw);
  const cy = Math.cos(yaw);
  const sp = Math.sin(pitch);
  const cp = Math.cos(pitch);
  out.r[0] = cy;
  out.r[1] = 0;
  out.r[2] = sy;
  out.u[0] = -sy * sp;
  out.u[1] = cp;
  out.u[2] = cy * sp;
  out.f[0] = sy * cp;
  out.f[1] = sp;
  out.f[2] = -cy * cp;
  return out;
}

export function wrapPi(a: number): number {
  const t = (a + Math.PI) % (2 * Math.PI);
  return (t < 0 ? t + 2 * Math.PI : t) - Math.PI;
}

export const clamp = (v: number, lo: number, hi: number): number => (v < lo ? lo : v > hi ? hi : v);
export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;
export const smooth = (a: number, b: number, x: number): number => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
