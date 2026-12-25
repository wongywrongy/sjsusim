/**
 * Where the sun is over San José for a given local solar time. Pure math, no three.js.
 * World frame: +X east, +Y up, -Z north.
 */

export const SJSU_LATITUDE_DEG = 37.3352;
/** Default day: the September equinox, mid fall semester. Noon sun 52.7 degrees up, due south. */
export const DEFAULT_DAY_OF_YEAR = 265;

export interface SunPosition {
  /** Unit vector from the ground toward the sun. */
  x: number;
  y: number;
  z: number;
  /** Radians above the horizon (negative at night). */
  elevation: number;
  /** Compass bearing of the sun in radians: 0 north, pi/2 east. */
  azimuth: number;
}

/** `hours` is local solar time: 12 is when the sun is highest and due south. */
export function sunPosition(hours: number, dayOfYear = DEFAULT_DAY_OF_YEAR, latitudeDeg = SJSU_LATITUDE_DEG): SunPosition {
  const rad = Math.PI / 180;
  const lat = latitudeDeg * rad;
  const decl = 23.44 * rad * Math.sin((2 * Math.PI * (284 + dayOfYear)) / 365);
  const hourAngle = (hours - 12) * 15 * rad;
  const east = -Math.cos(decl) * Math.sin(hourAngle);
  const north = Math.cos(lat) * Math.sin(decl) - Math.sin(lat) * Math.cos(decl) * Math.cos(hourAngle);
  const up = Math.sin(lat) * Math.sin(decl) + Math.cos(lat) * Math.cos(decl) * Math.cos(hourAngle);
  let azimuth = Math.atan2(east, north);
  if (azimuth < 0) azimuth += 2 * Math.PI;
  return { x: east, y: up, z: -north, elevation: Math.asin(Math.max(-1, Math.min(1, up))), azimuth };
}

/** 0 in daylight, 1 at night, easing through twilight (sun from 4 degrees above to 8 degrees below the horizon). */
export function nightFactor(elevation: number): number {
  const deg = (elevation * 180) / Math.PI;
  const t = Math.max(0, Math.min(1, (4 - deg) / 12));
  return t * t * (3 - 2 * t);
}

export function wrapHours(h: number): number {
  const t = h % 24;
  return t < 0 ? t + 24 : t;
}
