/**
 * From the sun's and moon's positions to the numbers the shaders use. Pure TypeScript, no three.js.
 *
 * Units ("scene light"): the noon sun gives a surface that faces it an irradiance of 4. Everything natural (sun, sky,
 * moon, city glow, bounce) keeps its true proportions to each other at any one moment. Between moments the eye is
 * allowed to adapt: noon is about 1,000,000 times brighter than a moonlit night, far too much for a screen, so the
 * overall level follows (true level)^ADAPT. That keeps lamps and lit windows, which have fixed values, weak by day and
 * strong by night without switching them.
 */
import { type RGB, type SkyLight, luminance, skyLight, sunColorAt } from './atmosphere';
import { type SkyState, type Vec3, nightFactor } from './solar';

/** Compass bearing of the downtown street grid. Sky light is split in four parts that look along and across it. */
export const GRID_BEARING = 59;

export const NOON_SUN = 4;
/** Share of the true brightness change (in stops) that is left after adaptation. */
const ADAPT = 0.29;
const EXPOSURE_DAY = 0.65;
const EXPOSURE_NIGHT = 1.05;

/** A full moon gives 1/400,000 of the sun's light. */
const MOON_LIGHT = 2.5e-6;
/** Night light between the lamps on level ground: haze lit by the city, and lamplight that has bounced about. Same scale. */
const CITY_GLOW: RGB = [9.2e-7, 8.3e-7, 7.8e-7];
/** Thin high cloud and city haze: the sky is brighter, and sheds more light, than perfectly clean air. */
const CIRRUS_FILL = 1.22;
/**
 * Open shade by day. Lit by nothing but blue sky it would come out navy, as it does on slide film. The eye and every
 * phone take a good part of that color out; photographs of the campus show dark concrete with a touch of blue there, five
 * to ten times darker than in the sun. Only what falls on surfaces is changed: the sky itself keeps its color, and after sunset the blue comes back.
 */
const SHADE_NEUTRAL = 0.68;
const SHADE_LIFT = 0.94;
/**
 * Golden hour. True as the sun's color is, a screen shows it as nearly white, because a film curve bleaches what is
 * bright. So the low sun is a little weaker and deeper in color here, the shade opposite keeps more of its blue and is
 * lifted less, and the whole picture leans warm, as a camera set to daylight shows it.
 */
const GOLDEN_SUN: RGB = [1.06, 0.94, 0.62];
const GOLDEN_ALL: RGB = [1.05, 1, 0.9];

/**
 * Late twilight on level ground. The sky model gives out near -9 degrees, but the light does not: measured values are
 * about 3.4 lux at -6 degrees and 0.008 at -12 (the full sun is about 100,000).
 */
function twilightTail(el: number): RGB {
  if (el > -3 || el < -20) return [0, 0, 0];
  const e = 2.4e-5 * 10 ** (0.44 * (el + 6)) * smooth(-3, -8, el);
  return [e * 0.72, e * 0.96, e * 1.75];
}

/** Average of what stands around: stucco, concrete, brick, glass. */
const WALL_ALBEDO: RGB = [0.4, 0.355, 0.3];
const GROUND_ALBEDO: RGB = [0.215, 0.2, 0.17];
/** What lit windows add to a facade's average glow at night, in scene light. */
const WINDOW_GLOW: RGB = [0.05, 0.036, 0.021];

/** What a camera set for warm-white street light does to daylight: less red, more blue. */
const LAMP_BALANCE: RGB = [0.74, 1, 1.1];
/** The same once the twilight, which is blue enough by itself, is gone. */
const NIGHT_BALANCE: RGB = [0.86, 0.97, 1.3];

const smooth = (a: number, b: number, x: number) => {
  const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
const mul = (a: RGB, b: RGB): RGB => [a[0] * b[0], a[1] * b[1], a[2] * b[2]];
const scale = (a: RGB, k: number): RGB => [a[0] * k, a[1] * k, a[2] * k];
const add = (a: RGB, b: RGB): RGB => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];

export interface Daylight {
  sun: Vec3;
  moon: Vec3;
  /** Degrees above the horizon, without refraction. */
  sunElevation: number;
  /** 0 by day, 1 at night: the same curve as the app shell's `ctx.time.night`. */
  night: number;
  /** 0..1: how far the lamps are up. They switch on around sunset. */
  lamps: number;

  /** The one directional light: the sun, or the moon once the sun is gone. Irradiance on a surface that faces it. */
  light: { dir: Vec3; color: RGB; isMoon: boolean };
  /** Per sector (centered on GRID_BEARING + 90 i degrees): sky light on open level ground. */
  up: RGB[];
  /** Per sector: sky light on a wall that faces it. */
  wall: RGB[];
  /** Per sector: light leaving the walls that stand in that direction, toward here (irradiance if they filled the view). */
  blocked: RGB[];
  /** Sky light on open level ground, all sectors. */
  level: RGB;
  /** Light leaving average open ground. */
  ground: RGB;
  /** 0..1: how much of the sky's own color is taken out of what it sheds on things. For rough reflections. */
  neutral: number;

  /** Multiplies the radiance of the sun-lit sky (SKY_GLSL) into scene light. */
  sunSky: RGB;
  /** The same for the moon-lit sky. */
  moonSky: RGB;
  /** Radiance of the city glow at the horizon. */
  glow: RGB;
  /** Sunlight at 9 km, where the thin clouds are: still on after sunset on the ground. */
  cloudSun: RGB;
  /** Sky light on the clouds. */
  cloudSky: RGB;

  exposure: number;
}

const RAD = Math.PI / 180;

/** Raw light for one source above the air of strength 1: direct on a surface facing it, and the sky it makes. */
interface Raw {
  direct: RGB;
  sky: SkyLight;
}
function raw(dir: Vec3): Raw {
  const sky = skyLight(dir, GRID_BEARING);
  const fill = (c: RGB) => scale(c, CIRRUS_FILL);
  return { direct: sunColorAt(0.05, dir.y), sky: { sun: sky.sun, up: sky.up.map(fill), wall: sky.wall.map(fill), level: fill(sky.level) } };
}

/** What a light meter reads that looks at sunlit ground and, a bit less, at sunlit walls. */
function meter(direct: RGB, level: RGB, sinE: number): number {
  const cosE = Math.sqrt(Math.max(0, 1 - sinE * sinE));
  const d = luminance(direct);
  const s = luminance(level);
  const ground = d * Math.max(0, sinE) + s;
  const wall = d * cosE + 0.5 * s + 0.1 * ground;
  return 0.64 * ground + 0.36 * wall;
}

const REF_SIN = Math.sin(52.7 * RAD); // San José at noon on the equinox
let reference: { meter: number; scale: number } | null = null;
function noon(): { meter: number; scale: number } {
  if (!reference) {
    const r = raw({ x: 0, y: REF_SIN, z: Math.sqrt(1 - REF_SIN * REF_SIN) });
    reference = { meter: meter(r.direct, r.sky.level, REF_SIN), scale: NOON_SUN / luminance(r.direct) };
  }
  return reference;
}

export function daylightFrom(sky: SkyState): Daylight {
  const sun = sky.sun.dir;
  const moon = sky.moon.dir;
  const el = sky.sun.trueElevation;
  const night = nightFactor(sky.sun.elevation);

  const s = raw(sun);
  // The moon's light falls faster than its lit share: the half moon gives about a tenth of the full moon.
  const moonShare = MOON_LIGHT * sky.moon.illuminated ** 2.6;
  const m = moon.y > -0.02 ? raw(moon) : null;
  const moonDirect: RGB = m ? scale(m.direct, moonShare) : [0, 0, 0];
  const moonLevel: RGB = m ? scale(m.sky.level, moonShare) : [0, 0, 0];

  // Light without a direction: haze over the city, bounced lamplight, the last of the twilight.
  const soft = add(CITY_GLOW, twilightTail(el));
  const level = add(add(s.sky.level, moonLevel), soft);
  // The last sliver of sun fades out before the moon takes over the one directional light.
  const sunDirect = scale(s.direct, smooth(0, 0.012, sun.y));
  const sunUp = sun.y > 0;
  const direct = sunUp ? sunDirect : moonDirect;
  const dir = sunUp ? sun : moon;
  const sinE = Math.max(0.0001, dir.y);

  const ref = noon();
  const read = meter(direct, level, sinE);
  const gain = ref.scale * (read / ref.meter) ** (ADAPT - 1);

  // White balance: by day the camera meets the color of the light most of the way, at golden hour hardly at all. After
  // sunset it balances for the lamps instead, which is what makes the evening sky so blue in photographs.
  const total = add(scale(direct, sinE + 0.35), level);
  const lum = luminance(total);
  const meet = 0.05 + 0.1 * smooth(-4, 3, el) + 0.51 * smooth(8, 30, el);
  const lampLit = smooth(2, -5, el);
  const late = smooth(-6, -13, el);
  const wb = total.map((c, i) => (c / lum) ** -meet * (LAMP_BALANCE[i]! * (1 - late) + NIGHT_BALANCE[i]! * late) ** lampLit) as RGB;
  const wbLum = luminance(wb);
  const golden = sunUp ? smooth(30, 12, el) * (0.3 + 0.7 * smooth(1, 8, el)) : 0;
  const lean = (c: RGB): RGB => [1 + (c[0] - 1) * golden, 1 + (c[1] - 1) * golden, 1 + (c[2] - 1) * golden];
  const k = mul(scale(wb, gain / wbLum), lean(GOLDEN_ALL));

  const byDay = smooth(-3.5, 5, el);
  const neutral = SHADE_NEUTRAL * byDay * (1 - 0.3 * golden);
  const lift = 1 + (SHADE_LIFT - 1) * byDay * (1 - 0.45 * golden);
  const shade = (c: RGB): RGB => {
    const l = luminance(c) * neutral;
    return [(c[0] * (1 - neutral) + l) * lift, (c[1] * (1 - neutral) + l) * lift, (c[2] * (1 - neutral) + l) * lift];
  };
  const up = s.sky.up.map((u, i) => shade(mul(add(add(u, m ? scale(m.sky.up[i]!, moonShare) : [0, 0, 0]), scale(soft, 0.25)), k)));
  const wall = s.sky.wall.map((w, i) => shade(mul(add(add(w, m ? scale(m.sky.wall[i]!, moonShare) : [0, 0, 0]), scale(soft, 0.42)), k)));
  const color = scale(mul(mul(direct, k), lean(GOLDEN_SUN)), 1 - 0.08 * golden);
  const levelLit = shade(mul(level, k));

  const open = add(scale(color, sinE), levelLit);
  const ground = mul(open, GROUND_ALBEDO);
  const cosE = Math.sqrt(Math.max(0, 1 - sinE * sinE));
  const blocked: RGB[] = [];
  for (let i = 0; i < 4; i++) {
    const a = (GRID_BEARING + 90 * i) * RAD;
    // The wall over there looks back at us: its normal is the opposite of the sector's direction.
    const facing = cosE > 1e-4 ? Math.max(0, -(Math.sin(a) * dir.x - Math.cos(a) * dir.z)) : 0;
    const light = add(add(scale(color, facing * 0.55), scale(levelLit, 0.3)), scale(ground, 0.4));
    blocked.push(add(mul(light, WALL_ALBEDO), scale(WINDOW_GLOW, night)));
  }

  // Around sunset the high clouds are lit many times brighter than the ground. A photographer gives in halfway: a little
  // less exposure for the whole picture, and clouds that keep their color instead of burning out.
  const cloudSun = mul(add(sunColorAt(9, sun.y), scale(sunColorAt(9, moon.y), moonShare)), mul(k, lean(GOLDEN_SUN)));
  const tame = (1 + (luminance(cloudSun) / 9) ** 3) ** (-1 / 3);
  const sunset = smooth(-4, 0.5, el) * smooth(9, 1.5, el);

  return {
    sun, moon, sunElevation: el, night,
    lamps: smooth(1.2, -2.4, el),
    light: { dir, color, isMoon: !sunUp },
    up, wall, blocked, level: levelLit, ground, neutral,
    sunSky: scale(k, CIRRUS_FILL),
    moonSky: scale(k, moonShare * CIRRUS_FILL),
    glow: scale(mul(CITY_GLOW, k), 0.34),
    cloudSun: scale(cloudSun, tame),
    cloudSky: mul(level, k),
    exposure: (EXPOSURE_DAY + (EXPOSURE_NIGHT - EXPOSURE_DAY) * smooth(-3, -13, el)) * (1 - 0.17 * sunset),
  };
}
