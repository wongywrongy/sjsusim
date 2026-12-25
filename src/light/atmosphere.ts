/**
 * The air over San José: how sunlight is filtered on its way down and what color it leaves in every part of the sky.
 * Pure math, no three.js. Kilometers inside this file.
 *
 * The method is Hillaire 2020, "A Scalable and Production Ready Sky and Atmosphere Rendering Technique": one table for
 * how much light survives a path (transmittance), one for light scattered more than once. This file is an independent
 * implementation of the paper. The same constants and steps are written out as GLSL at the end (SKY_GLSL), which draws
 * the visible sky; the TypeScript side gives the sun's color, the light from each part of the sky and the exposure.
 *
 * All radiance here is for a sun of irradiance 1 above the atmosphere, in linear sRGB.
 */
import type { Vec3 } from './solar';

export type RGB = [number, number, number];

export const PLANET_RADIUS = 6360;
export const TOP_RADIUS = 6460;

/**
 * Per kilometer at sea level. The aerosol (Mie) part is a clear September day in the South Bay: optical depth about
 * 0.08 at 550 nm, a little more in blue than in red. Rayleigh and ozone are measured values taken at wavelengths near
 * the middle of what sRGB red, green and blue cover. The usual shortcut (680, 550, 440 nm) misses the ozone band around
 * 600 nm in the red channel, and that band is what makes the blue hour blue: with it, twilight came out purple.
 */
export const AIR = {
  rayleigh: [6.9e-3, 13.6e-3, 30.8e-3] as RGB,
  rayleighHeight: 8,
  mieScattering: [0.0485, 0.0605, 0.077] as RGB,
  mieExtinction: [0.0525, 0.0655, 0.0835] as RGB,
  mieHeight: 1.2,
  mieG: 0.78,
  ozone: [2.05e-3, 1.8e-3, 0.165e-3] as RGB,
  ozoneCenter: 25,
  ozoneHalfWidth: 15,
  groundAlbedo: 0.2,
} as const;

/** Radius of the sun's disc in radians. */
export const SUN_RADIUS = 0.004654;

const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const smooth = (a: number, b: number, x: number) => {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};

// ---------- tables ----------

export const T_W = 128;
export const T_H = 32;
export const M_W = 24;
export const M_H = 16;

export interface AirTables {
  /** RGBA, T_W x T_H: share of light that survives from a height to space. */
  transmittance: Float32Array;
  /** RGBA, M_W x M_H: light arriving after two or more scatterings, per unit of scattering. */
  multiple: Float32Array;
}

const H_TOP = Math.sqrt(TOP_RADIUS * TOP_RADIUS - PLANET_RADIUS * PLANET_RADIUS);

/** Distance along a ray (height r, cosine mu from straight up) to a sphere of radius R; NaN if it misses. */
function toSphere(r: number, mu: number, R: number, far: boolean): number {
  const d = r * r * (mu * mu - 1) + R * R;
  if (d < 0) return Number.NaN;
  return -r * mu + (far ? Math.sqrt(d) : -Math.sqrt(d));
}

const hitsGround = (r: number, mu: number) => mu < 0 && r * r * (mu * mu - 1) + PLANET_RADIUS * PLANET_RADIUS >= 0;

/** Scattering (out[0..2] Rayleigh, out[3..5] Mie) and total extinction (out[6..8]) at a height above the ground. */
function mediumAt(h: number, out: Float64Array): void {
  const r = Math.exp(-h / AIR.rayleighHeight);
  const m = Math.exp(-h / AIR.mieHeight);
  const o = Math.max(0, 1 - Math.abs(h - AIR.ozoneCenter) / AIR.ozoneHalfWidth);
  for (let c = 0; c < 3; c++) {
    out[c] = AIR.rayleigh[c]! * r;
    out[3 + c] = AIR.mieScattering[c]! * m;
    out[6 + c] = out[c]! + AIR.mieExtinction[c]! * m + AIR.ozone[c]! * o;
  }
}

function lookup(table: Float32Array, w: number, h: number, u: number, v: number, out: Float64Array, at: number): void {
  const x = clamp01(u) * (w - 1);
  const y = clamp01(v) * (h - 1);
  const x0 = Math.min(w - 2, Math.floor(x));
  const y0 = Math.min(h - 2, Math.floor(y));
  const fx = x - x0;
  const fy = y - y0;
  const i = (y0 * w + x0) * 4;
  const j = i + w * 4;
  for (let c = 0; c < 3; c++) {
    out[at + c] = (table[i + c]! * (1 - fx) + table[i + 4 + c]! * fx) * (1 - fy) + (table[j + c]! * (1 - fx) + table[j + 4 + c]! * fx) * fy;
  }
}

/** Light from the sun that reaches a point at radius r: 0 when the planet is in the way, soft at the horizon. */
function sunReaching(t: Float32Array, r: number, muSun: number, out: Float64Array, at: number): void {
  const horizon = -Math.sqrt(Math.max(0, 1 - (PLANET_RADIUS / r) ** 2));
  const visible = smooth(-SUN_RADIUS, SUN_RADIUS, muSun - horizon);
  if (visible === 0) {
    out[at] = out[at + 1] = out[at + 2] = 0;
    return;
  }
  const mu = Math.max(muSun, horizon);
  const rho = Math.sqrt(Math.max(0, r * r - PLANET_RADIUS * PLANET_RADIUS));
  const d = Math.max(0, -r * mu + Math.sqrt(Math.max(0, r * r * (mu * mu - 1) + TOP_RADIUS * TOP_RADIUS)));
  const dMin = TOP_RADIUS - r;
  const dMax = rho + H_TOP;
  lookup(t, T_W, T_H, (d - dMin) / (dMax - dMin), rho / H_TOP, out, at);
  for (let c = 0; c < 3; c++) out[at + c]! *= visible;
}

function makeTransmittance(): Float32Array {
  const out = new Float32Array(T_W * T_H * 4);
  const m = new Float64Array(9);
  const steps = 40;
  for (let y = 0; y < T_H; y++) {
    const rho = (y / (T_H - 1)) * H_TOP;
    const r = Math.sqrt(rho * rho + PLANET_RADIUS * PLANET_RADIUS);
    const dMin = TOP_RADIUS - r;
    const dMax = rho + H_TOP;
    for (let x = 0; x < T_W; x++) {
      const d = dMin + (x / (T_W - 1)) * (dMax - dMin);
      const mu = d <= 0 ? 1 : Math.max(-1, Math.min(1, (H_TOP * H_TOP - rho * rho - d * d) / (2 * r * d)));
      let a = 0;
      let b = 0;
      let c = 0;
      let last = 0;
      for (let i = 0; i < steps; i++) {
        // Short steps near the start, where the air is thick.
        const next = d * ((i + 1) / steps) ** 2;
        const t = (last + next) / 2;
        const dt = next - last;
        last = next;
        mediumAt(Math.max(0, Math.sqrt(r * r + t * t + 2 * r * mu * t) - PLANET_RADIUS), m);
        a += m[6]! * dt;
        b += m[7]! * dt;
        c += m[8]! * dt;
      }
      const o = (y * T_W + x) * 4;
      out[o] = Math.exp(-a);
      out[o + 1] = Math.exp(-b);
      out[o + 2] = Math.exp(-c);
      out[o + 3] = 1;
    }
  }
  return out;
}

function makeMultiple(t: Float32Array): Float32Array {
  const out = new Float32Array(M_W * M_H * 4);
  const m = new Float64Array(9);
  const s = new Float64Array(3);
  const steps = 18;
  const dirs: [number, number][] = []; // cosine from straight up, azimuth from the sun
  for (let i = 0; i < 8; i++) for (let j = 0; j < 6; j++) dirs.push([1 - (2 * (i + 0.5)) / 8, (Math.PI * (j + 0.5)) / 6]);
  for (let y = 0; y < M_H; y++) {
    const h = 0.01 + (TOP_RADIUS - PLANET_RADIUS - 0.02) * (y / (M_H - 1)) ** 2;
    const r = PLANET_RADIUS + h;
    for (let x = 0; x < M_W; x++) {
      const muSun = multipleCosine(x / (M_W - 1));
      const sinSun = Math.sqrt(Math.max(0, 1 - muSun * muSun));
      const L = [0, 0, 0];
      const F = [0, 0, 0];
      for (const [mu, az] of dirs) {
        const ground = hitsGround(r, mu);
        const dist = ground ? toSphere(r, mu, PLANET_RADIUS, false) : toSphere(r, mu, TOP_RADIUS, true);
        const cosSunRay = mu * muSun + Math.sqrt(1 - mu * mu) * sinSun * Math.cos(az);
        const T = [1, 1, 1];
        let last = 0;
        for (let i = 0; i < steps; i++) {
          const next = dist * ((i + 1) / steps) ** 1.6;
          const d = (last + next) / 2;
          const dt = next - last;
          last = next;
          const rr = Math.sqrt(r * r + d * d + 2 * r * mu * d);
          mediumAt(Math.max(0, rr - PLANET_RADIUS), m);
          sunReaching(t, Math.max(rr, PLANET_RADIUS + 0.001), (r * muSun + d * cosSunRay) / rr, s, 0);
          for (let c = 0; c < 3; c++) {
            const scatter = m[c]! + m[3 + c]!;
            const ext = m[6 + c]!;
            const step = Math.exp(-ext * dt);
            const share = ext > 1e-9 ? (1 - step) / ext : dt;
            L[c]! += T[c]! * ((s[c]! * scatter) / (4 * Math.PI)) * share;
            F[c]! += T[c]! * scatter * share;
            T[c]! *= step;
          }
        }
        if (ground) {
          const cosGround = (r * muSun + dist * cosSunRay) / PLANET_RADIUS;
          if (cosGround > 0) {
            sunReaching(t, PLANET_RADIUS + 0.001, cosGround, s, 0);
            for (let c = 0; c < 3; c++) L[c]! += T[c]! * s[c]! * cosGround * (AIR.groundAlbedo / Math.PI);
          }
        }
      }
      const o = (y * M_W + x) * 4;
      for (let c = 0; c < 3; c++) out[o + c] = L[c]! / dirs.length / (1 - Math.min(0.98, F[c]! / dirs.length));
      out[o + 3] = 1;
    }
  }
  return out;
}

/** The table's sun axis: fine around the horizon, where twilight changes fast. */
const multipleCosine = (u: number) => {
  const s = 2 * u - 1;
  return Math.sign(s) * Math.abs(s) ** 2;
};
const multipleCoord = (mu: number) => 0.5 + 0.5 * Math.sign(mu) * Math.sqrt(Math.abs(mu));

let cached: AirTables | null = null;
/** Both tables; computed once, on first use. */
export function airTables(): AirTables {
  if (!cached) {
    const transmittance = makeTransmittance();
    cached = { transmittance, multiple: makeMultiple(transmittance) };
  }
  return cached;
}

// ---------- looking up at the sky ----------

const rayleighPhase = (c: number) => (3 / (16 * Math.PI)) * (1 + c * c);
/** Cornette-Shanks: the glow around the sun. */
export function miePhase(c: number, g: number = AIR.mieG): number {
  const k = ((3 / (8 * Math.PI)) * (1 - g * g)) / (2 + g * g);
  return (k * (1 + c * c)) / (1 + g * g - 2 * g * c) ** 1.5;
}

const scratchM = new Float64Array(9);
const scratchS = new Float64Array(6);

/** Radiance of the clear sky toward `dir` (y up), seen from the ground. `steps` trades speed for accuracy. */
export function skyRadiance(dir: Vec3, sun: Vec3, steps = 20): RGB {
  const { transmittance, multiple } = airTables();
  const r = PLANET_RADIUS + 0.05;
  const mu = Math.max(0.0005, dir.y);
  const dist = toSphere(r, mu, TOP_RADIUS, true);
  const cosSun = Math.max(-1, Math.min(1, dir.x * sun.x + dir.y * sun.y + dir.z * sun.z));
  const pr = rayleighPhase(cosSun);
  const pm = miePhase(cosSun);
  const m = scratchM;
  const s = scratchS;
  let l0 = 0;
  let l1 = 0;
  let l2 = 0;
  let t0 = 1;
  let t1 = 1;
  let t2 = 1;
  let last = 0;
  for (let i = 0; i < steps; i++) {
    const next = dist * ((i + 1) / steps) ** 2;
    const d = last + (next - last) * 0.5;
    const dt = next - last;
    last = next;
    const rr = Math.sqrt(r * r + d * d + 2 * r * mu * d);
    const h = Math.max(0, rr - PLANET_RADIUS);
    const muSun = (r * sun.y + d * cosSun) / rr;
    mediumAt(h, m);
    sunReaching(transmittance, rr, muSun, s, 0);
    lookup(multiple, M_W, M_H, multipleCoord(muSun), Math.sqrt(h / (TOP_RADIUS - PLANET_RADIUS)), s, 3);
    const e0 = Math.exp(-m[6]! * dt);
    const e1 = Math.exp(-m[7]! * dt);
    const e2 = Math.exp(-m[8]! * dt);
    l0 += t0 * (s[0]! * (m[0]! * pr + m[3]! * pm) + s[3]! * (m[0]! + m[3]!)) * (m[6]! > 1e-9 ? (1 - e0) / m[6]! : dt);
    l1 += t1 * (s[1]! * (m[1]! * pr + m[4]! * pm) + s[4]! * (m[1]! + m[4]!)) * (m[7]! > 1e-9 ? (1 - e1) / m[7]! : dt);
    l2 += t2 * (s[2]! * (m[2]! * pr + m[5]! * pm) + s[5]! * (m[2]! + m[5]!)) * (m[8]! > 1e-9 ? (1 - e2) / m[8]! : dt);
    t0 *= e0;
    t1 *= e1;
    t2 *= e2;
  }
  return [l0, l1, l2];
}

/** Color and strength of direct sunlight at a height (km) for the sine of the sun's true elevation. */
export function sunColorAt(height: number, sinElevation: number): RGB {
  const out = new Float64Array(3);
  sunReaching(airTables().transmittance, PLANET_RADIUS + Math.max(0.001, height), sinElevation, out, 0);
  return [out[0]!, out[1]!, out[2]!];
}

// ---------- the light the sky sheds on the campus ----------

/** The horizon is split in four sectors of 90 degrees; sector i is centered on `axis` + 90 i degrees (compass). */
export const SECTORS = 4;

export interface SkyLight {
  /** Direct sun on a surface facing it. */
  sun: RGB;
  /** Per sector: light from that part of the sky on level ground. */
  up: RGB[];
  /** Per sector: light from that part of the sky on a wall that faces it. */
  wall: RGB[];
  /** Sky light on open, level ground: the sum of `up`. */
  level: RGB;
}

/**
 * Integrates the clear sky over four sectors. `sun` is the true direction (no refraction). The half degree right
 * around the sun is part of the sunlight, not of the sky; the sample directions stay clear of it.
 */
export function skyLight(sun: Vec3, axisDeg: number, azimuths = 4, elevations = 6, steps = 12): SkyLight {
  const up: RGB[] = [];
  const wall: RGB[] = [];
  const level: RGB = [0, 0, 0];
  const quarter = Math.PI / 2;
  for (let s = 0; s < SECTORS; s++) {
    const u: RGB = [0, 0, 0];
    const w: RGB = [0, 0, 0];
    const center = (axisDeg * Math.PI) / 180 + s * quarter;
    for (let j = 0; j < elevations; j++) {
      // Equal steps in sin^2 of the elevation: each ring sheds the same light on level ground.
      const s2 = (j + 0.5) / elevations;
      const sinE = Math.sqrt(s2);
      const cosE = Math.sqrt(1 - s2);
      for (let i = 0; i < azimuths; i++) {
        const off = ((i + 0.5) / azimuths - 0.5) * quarter;
        const az = center + off;
        const L = skyRadiance({ x: cosE * Math.sin(az), y: sinE, z: -cosE * Math.cos(az) }, sun, steps);
        // On the ground: cos(tilt) dOmega = d(sin^2 e)/2 dAz. On the wall: cosE cos(off) dOmega = the same times cotE cos(off).
        const du = (0.5 / elevations) * (quarter / azimuths);
        const dw = du * (cosE / sinE) * Math.cos(off);
        for (let c = 0; c < 3; c++) {
          u[c]! += L[c]! * du;
          w[c]! += L[c]! * dw;
        }
      }
    }
    up.push(u);
    wall.push(w);
    for (let c = 0; c < 3; c++) level[c]! += u[c]!;
  }
  return { sun: sunColorAt(0.05, sun.y), up, wall, level };
}

export const luminance = (c: ArrayLike<number>) => 0.2126 * c[0]! + 0.7152 * c[1]! + 0.0722 * c[2]!;

// ---------- the same in GLSL ----------

const f = (x: number) => {
  const s = String(x);
  return /[.e]/.test(s) ? s : `${s}.0`;
};
const v3 = (c: readonly number[]) => `vec3( ${c.map(f).join(', ')} )`;

/**
 * Needs `uniform sampler2D airT, airM;` (the two tables). Defines `vec3 skyRadiance( vec3 dir, vec3 sun )`, the twin of
 * the function above with 32 steps, and `vec3 airSunReaching( float r, float muSun )`.
 */
export const SKY_GLSL = /* glsl */ `
#define AIR_PLANET ${f(PLANET_RADIUS)}
#define AIR_TOP ${f(TOP_RADIUS)}
#define AIR_HTOP ${f(H_TOP)}
vec2 airTexel( vec2 uv, vec2 size ) { return ( clamp( uv, 0.0, 1.0 ) * ( size - 1.0 ) + 0.5 ) / size; }
vec3 airSunReaching( float r, float muSun ) {
	float horizon = - sqrt( max( 0.0, 1.0 - ( AIR_PLANET / r ) * ( AIR_PLANET / r ) ) );
	float vis = smoothstep( - ${f(SUN_RADIUS)}, ${f(SUN_RADIUS)}, muSun - horizon );
	float mu = max( muSun, horizon );
	float rho = sqrt( max( 0.0, r * r - AIR_PLANET * AIR_PLANET ) );
	float d = max( 0.0, - r * mu + sqrt( max( 0.0, r * r * ( mu * mu - 1.0 ) + AIR_TOP * AIR_TOP ) ) );
	float dMin = AIR_TOP - r;
	vec2 uv = vec2( ( d - dMin ) / ( rho + AIR_HTOP - dMin ), rho / AIR_HTOP );
	return textureLod( airT, airTexel( uv, vec2( ${f(T_W)}, ${f(T_H)} ) ), 0.0 ).rgb * vis;
}
float airMiePhase( float c, float g ) {
	float k = 3.0 / ( 8.0 * 3.14159265 ) * ( 1.0 - g * g ) / ( 2.0 + g * g );
	return k * ( 1.0 + c * c ) / pow( 1.0 + g * g - 2.0 * g * c, 1.5 );
}
vec3 skyRadiance( vec3 dir, vec3 sun ) {
	const int STEPS = 32;
	float r = AIR_PLANET + 0.05;
	float mu = max( 0.0005, dir.y );
	float dist = - r * mu + sqrt( r * r * ( mu * mu - 1.0 ) + AIR_TOP * AIR_TOP );
	float cosSun = clamp( dot( dir, sun ), - 1.0, 1.0 );
	float pr = 3.0 / ( 16.0 * 3.14159265 ) * ( 1.0 + cosSun * cosSun );
	float pm = airMiePhase( cosSun, ${f(AIR.mieG)} );
	vec3 L = vec3( 0.0 );
	vec3 T = vec3( 1.0 );
	float last = 0.0;
	for ( int i = 0; i < STEPS; i ++ ) {
		float q = float( i + 1 ) / float( STEPS );
		float next = dist * q * q;
		float d = ( last + next ) * 0.5;
		float dt = next - last;
		last = next;
		float rr = sqrt( r * r + d * d + 2.0 * r * mu * d );
		float h = max( 0.0, rr - AIR_PLANET );
		float muSun = ( r * sun.y + d * cosSun ) / rr;
		vec3 ray = ${v3(AIR.rayleigh)} * exp( - h / ${f(AIR.rayleighHeight)} );
		float dm = exp( - h / ${f(AIR.mieHeight)} );
		vec3 mie = ${v3(AIR.mieScattering)} * dm;
		vec3 ext = ray + ${v3(AIR.mieExtinction)} * dm + ${v3(AIR.ozone)} * max( 0.0, 1.0 - abs( h - ${f(AIR.ozoneCenter)} ) / ${f(AIR.ozoneHalfWidth)} );
		vec3 lit = airSunReaching( rr, muSun );
		vec2 muv = vec2( 0.5 + 0.5 * sign( muSun ) * sqrt( abs( muSun ) ), sqrt( h / ( AIR_TOP - AIR_PLANET ) ) );
		vec3 multi = textureLod( airM, airTexel( muv, vec2( ${f(M_W)}, ${f(M_H)} ) ), 0.0 ).rgb;
		vec3 through = exp( - ext * dt );
		L += T * ( lit * ( ray * pr + mie * pm ) + multi * ( ray + mie ) ) * ( 1.0 - through ) / max( ext, vec3( 1e-9 ) );
		T *= through;
	}
	return L;
}
`;
