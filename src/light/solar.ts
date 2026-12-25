/**
 * Where the sun, the moon and the stars are over San José for a date and a clock time. Pure math, no three.js.
 *
 * `hours` is what a clock on campus shows (Pacific time, daylight saving included), not solar time.
 * World frame: +X east, +Y up, -Z north. Angles in the results are degrees.
 *
 * Sun: the NOAA/Meeus low-precision series. Moon: the largest terms of Meeus chapter 47 plus parallax.
 * solar.test.ts compares both with JPL Horizons; the errors are listed in README.md.
 */

const RAD = Math.PI / 180;

/** The campus, for astronomy only. Game code never converts lat/lon to meters (CLAUDE.md). */
export const SITE = { lat: 37.3352, lon: -121.8832 } as const;
export interface Site {
  lat: number;
  lon: number;
}

export interface LocalDate {
  year: number;
  /** 1 to 12. */
  month: number;
  day: number;
}

/**
 * The day the campus shows unless `?date=` says otherwise: the first week of autumn, when classes are on, the noon sun
 * stands 53 degrees up and (in 2026) a bright moon is in the south at ten in the evening.
 */
export const DEFAULT_DATE: LocalDate = { year: 2026, month: 9, day: 22 };

export type Vec3 = { x: number; y: number; z: number };

export interface BodyPosition {
  /** Unit vector from the ground toward the body, as seen (refraction included). */
  dir: Vec3;
  /** Compass bearing: 0 north, 90 east. */
  azimuth: number;
  /** Above the horizon as seen, refraction included. */
  elevation: number;
  /** Without refraction: what the light high in the air follows. Twilight depends on this one. */
  trueElevation: number;
}

export interface MoonPosition extends BodyPosition {
  /** Share of the disc that is lit, 0 new to 1 full. */
  illuminated: number;
  /** Apparent radius of the disc in degrees. */
  radius: number;
}

export interface SkyState {
  utcMs: number;
  sun: BodyPosition;
  moon: MoonPosition;
  /** Local sidereal time in degrees; turns the star map. */
  sidereal: number;
}

// ---------- clock time ----------

const HOUR_MS = 3_600_000;

/** Day of the month of the nth Sunday (1 = first). */
function nthSunday(year: number, month: number, n: number): number {
  const firstWeekday = new Date(Date.UTC(year, month - 1, 1)).getUTCDay();
  return 1 + ((7 - firstWeekday) % 7) + 7 * (n - 1);
}

/** US rule since 2007: from the second Sunday of March to the first Sunday of November, changing at 2:00. */
export function isDaylightTime(date: LocalDate, hours: number): boolean {
  const { year, month, day } = date;
  if (month < 3 || month > 11) return false;
  if (month > 3 && month < 11) return true;
  if (month === 3) {
    const start = nthSunday(year, 3, 2);
    return day > start || (day === start && hours >= 2);
  }
  const end = nthSunday(year, 11, 1);
  return day < end || (day === end && hours < 2);
}

/** Milliseconds since 1970 (UTC) for a Pacific clock time. */
export function utcFromClock(date: LocalDate, hours: number): number {
  const offset = isDaylightTime(date, hours) ? -7 : -8;
  return Date.UTC(date.year, date.month - 1, date.day) + (hours - offset) * HOUR_MS;
}

/** Reads "2026-09-22". Returns null for anything that is not a real day. */
export function parseDate(text: string | null | undefined): LocalDate | null {
  const m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(text?.trim() ?? '');
  if (!m) return null;
  const date = { year: Number(m[1]), month: Number(m[2]), day: Number(m[3]) };
  const d = new Date(Date.UTC(date.year, date.month - 1, date.day));
  return d.getUTCMonth() === date.month - 1 && d.getUTCDate() === date.day ? date : null;
}

/** The calendar day in San José right now, whatever the visitor's own time zone. For `?date=today`. */
export function today(at: Date = new Date()): LocalDate {
  const p: Record<string, number> = {};
  for (const { type, value } of new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', year: 'numeric', month: 'numeric', day: 'numeric' }).formatToParts(at)) p[type] = Number(value);
  return { year: p.year!, month: p.month!, day: p.day! };
}

// ---------- the sky ----------

/** What the air adds to an elevation, in degrees (NOAA's fit; it fades out below the horizon). */
export function refraction(trueElevation: number): number {
  const h = trueElevation;
  if (h > 85) return 0;
  const t = Math.tan(h * RAD);
  let seconds: number;
  if (h > 5) seconds = 58.1 / t - 0.07 / t ** 3 + 0.000086 / t ** 5;
  else if (h > -0.575) seconds = 1735 + h * (-518.2 + h * (103.4 + h * (-12.79 + h * 0.711)));
  else seconds = -20.774 / t;
  return seconds / 3600;
}

const wrap360 = (deg: number) => ((deg % 360) + 360) % 360;
const sind = (deg: number) => Math.sin(deg * RAD);
const cosd = (deg: number) => Math.cos(deg * RAD);

/** Julian centuries since J2000, dynamical time (UT + 69 s). */
const centuries = (utcMs: number) => (utcMs / 86_400_000 + 2440587.5 + 69 / 86_400 - 2451545) / 36525;

function siderealDeg(utcMs: number, lon: number): number {
  const d = utcMs / 86_400_000 + 2440587.5 - 2451545;
  const t = d / 36525;
  return wrap360(280.46061837 + 360.98564736629 * d + 0.000387933 * t * t + lon);
}

function obliquity(t: number): number {
  const mean = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60;
  return mean + 0.00256 * cosd(125.04 - 1934.136 * t);
}

/** Ecliptic longitude and latitude to a unit vector east, up, north at the site. */
function eclipticToLocal(lon: number, lat: number, eps: number, sidereal: number, siteLat: number): { e: number; u: number; n: number } {
  const x = cosd(lat) * cosd(lon);
  const y = cosd(eps) * cosd(lat) * sind(lon) - sind(eps) * sind(lat);
  const z = sind(eps) * cosd(lat) * sind(lon) + cosd(eps) * sind(lat);
  return equatorialToLocal(x, y, z, sidereal, siteLat);
}

/** Equatorial unit vector (x to the equinox, z to the pole) to east, up, north. The star shader uses the same turn. */
export function equatorialToLocal(x: number, y: number, z: number, sidereal: number, siteLat: number = SITE.lat): { e: number; u: number; n: number } {
  const c = cosd(sidereal);
  const s = sind(sidereal);
  const meridian = x * c + y * s; // toward the point of the equator that is due south
  const west = x * s - y * c;
  return {
    e: -west,
    u: z * sind(siteLat) + meridian * cosd(siteLat),
    n: z * cosd(siteLat) - meridian * sind(siteLat),
  };
}

function position(v: { e: number; u: number; n: number }): BodyPosition {
  const horizontal = Math.hypot(v.e, v.n);
  const trueElevation = Math.atan2(v.u, horizontal) / RAD;
  const elevation = trueElevation + refraction(trueElevation);
  const azimuth = wrap360(Math.atan2(v.e, v.n) / RAD);
  const c = cosd(elevation);
  return { dir: { x: c * sind(azimuth), y: sind(elevation), z: -c * cosd(azimuth) }, azimuth, elevation, trueElevation };
}

/** Apparent ecliptic longitude of the sun in degrees. */
function sunLongitude(t: number): number {
  const mean = 280.46646 + t * (36000.76983 + t * 0.0003032);
  const m = 357.52911 + t * (35999.05029 - t * 0.0001537);
  const center = (1.914602 - t * (0.004817 + t * 0.000014)) * sind(m) + (0.019993 - 0.000101 * t) * sind(2 * m) + 0.000289 * sind(3 * m);
  return mean + center - 0.00569 - 0.00478 * sind(125.04 - 1934.136 * t);
}

/** Longitude and latitude in degrees, distance in kilometers, seen from the center of the Earth. */
function moonEcliptic(t: number): { lon: number; lat: number; km: number } {
  const L = 218.3164477 + t * (481267.88123421 - t * 0.0015786);
  const D = 297.8501921 + t * (445267.1114034 - t * 0.0018819);
  const M = 357.5291092 + t * 35999.0502909;
  const A = 134.9633964 + t * (477198.8675055 + t * 0.0087414);
  const F = 93.272095 + t * (483202.0175233 - t * 0.0036539);
  const lon =
    L + 6.288774 * sind(A) + 1.274027 * sind(2 * D - A) + 0.658314 * sind(2 * D) + 0.213618 * sind(2 * A) - 0.185116 * sind(M) -
    0.114332 * sind(2 * F) + 0.058793 * sind(2 * D - 2 * A) + 0.057066 * sind(2 * D - M - A) + 0.053322 * sind(2 * D + A) +
    0.045758 * sind(2 * D - M) - 0.040923 * sind(M - A) - 0.03472 * sind(D) - 0.030383 * sind(M + A) + 0.015327 * sind(2 * D - 2 * F) -
    0.012528 * sind(A + 2 * F) + 0.01098 * sind(A - 2 * F);
  const lat =
    5.128122 * sind(F) + 0.280602 * sind(A + F) + 0.277693 * sind(A - F) + 0.173237 * sind(2 * D - F) + 0.055413 * sind(2 * D - A + F) +
    0.046271 * sind(2 * D - A - F) + 0.032573 * sind(2 * D + F) + 0.017198 * sind(2 * A + F) + 0.009266 * sind(2 * D + A - F);
  const km = 385000.56 - 20905.355 * cosd(A) - 3699.111 * cosd(2 * D - A) - 2955.968 * cosd(2 * D) - 569.925 * cosd(2 * A);
  return { lon, lat, km };
}

/** Sun, moon and star rotation at an instant. */
export function skyAt(utcMs: number, site: Site = SITE): SkyState {
  const t = centuries(utcMs);
  const eps = obliquity(t);
  const sidereal = siderealDeg(utcMs, site.lon);

  const sunLon = sunLongitude(t);
  const sun = position(eclipticToLocal(sunLon, 0, eps, sidereal, site.lat));

  const m = moonEcliptic(t);
  const v = eclipticToLocal(m.lon, m.lat, eps, sidereal, site.lat);
  // The moon is close: standing on the surface instead of at the center shifts it by up to a degree.
  const up = v.u * m.km - 6371;
  const topocentricKm = Math.hypot(v.e * m.km, up, v.n * m.km);
  const seen = position({ e: v.e * m.km, u: up, n: v.n * m.km });
  const elongation = Math.acos(Math.max(-1, Math.min(1, cosd(m.lat) * cosd(m.lon - sunLon))));
  const moon: MoonPosition = {
    ...seen,
    illuminated: (1 - Math.cos(elongation)) / 2,
    radius: Math.asin(1737.4 / topocentricKm) / RAD,
  };
  return { utcMs, sun, moon, sidereal };
}

/** The same for a clock on campus. */
export function skyAtClock(date: LocalDate, hours: number, site: Site = SITE): SkyState {
  return skyAt(utcFromClock(date, hours), site);
}

export interface SunTimes {
  /** Clock hours. */
  sunrise: number;
  noon: number;
  sunset: number;
}

/** Clock hours at which the sun's upper edge touches a flat horizon, and when the sun is highest. */
export function sunTimes(date: LocalDate, site: Site = SITE): SunTimes {
  const height = (h: number) => skyAt(utcFromClock(date, h), site).sun.trueElevation;
  let lo = 10;
  let hi = 15;
  for (let i = 0; i < 50; i++) {
    const a = lo + (hi - lo) / 3;
    const b = hi - (hi - lo) / 3;
    if (height(a) < height(b)) lo = a;
    else hi = b;
  }
  const noon = (lo + hi) / 2;
  const crossing = (below: number, above: number) => {
    for (let i = 0; i < 50; i++) {
      const mid = (below + above) / 2;
      if (height(mid) > -0.833) above = mid;
      else below = mid;
    }
    return (below + above) / 2;
  };
  return { sunrise: crossing(noon - 11, noon), noon, sunset: crossing(noon + 11, noon) };
}

/**
 * GameContext.time.night: 0 in daylight, 1 at night, easing while the sun goes from 4 degrees above the horizon to
 * 8 below. The same curve as the app shell's (src/app/sun.ts), because the facade kit times its lit windows by it.
 */
export function nightFactor(sunElevation: number): number {
  const t = Math.max(0, Math.min(1, (4 - sunElevation) / 12));
  return t * t * (3 - 2 * t);
}
