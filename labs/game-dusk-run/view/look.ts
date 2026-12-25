/**
 * How dusk looks: one set of uniforms and one GLSL block that every surface shares.
 *
 *   dress(material)    teaches a three.js material about lamp light and haze. Works on any Standard or Lambert material,
 *                      so terrain, buildings, trees and later the real GLB landmarks are lit the same way.
 *   duskSky(dir)       the sky in GLSL. The dome draws it, the haze fades into it, dark windows reflect it.
 *
 * Lamp light costs one texture read per pixel however many lamps burn (see lamplight.ts).
 */
import { BackSide, Color, DataTexture, DataUtils, DirectionalLight, HalfFloatType, HemisphereLight, LinearFilter, type Material, Mesh, type Object3D, RedFormat, type Scene, ShaderMaterial, SphereGeometry, type Texture, Vector3, Vector4 } from 'three';
import { sunPosition } from '../../../src/app/sun';

/** The part of the world the lamp light covers: min x, min z, width, depth in meters. */
export const BOX = { x: -260, z: -400, w: 880, d: 820 };

export const U = {
  dSun: { value: new Vector3(-1, 0, 0) },
  /** 0 when the sun touches the horizon, 1 once it is night. */
  dNight: { value: 0 },
  dClock: { value: 0 },
  dLight: { value: null as Texture | null },
  dGround: { value: null as Texture | null },
  dBox: { value: new Vector4(BOX.x, BOX.z, 1 / BOX.w, 1 / BOX.d) },
  dLamp: { value: new Color(1, 0.6, 0.25) },
  /** Tower Hall's floodlight: x, z, radius, strength. */
  dTower: { value: new Vector4(-23, -6, 9, 0) },
  /** 0 = the rider's light is fine, 1 = it is out: the world loses its colour. */
  dFear: { value: 0 },
  /** 1 = lamps at full strength. Drops when the finale draws the ride over them. */
  dPool: { value: 1 },
  /** A wave of light rolling out over ground and walls: x, z, radius, strength. */
  dRing: { value: new Vector4(0, 0, 0, 0) },
  /** The ground there is: center x, center z, half width, half depth. */
  dMap: { value: new Vector4(197, -62, 637, 535) },
};

export const DUSK_GLSL = /* glsl */ `
uniform vec3 dSun;
uniform float dNight;
uniform float dClock;
uniform sampler2D dLight;
uniform sampler2D dGround;
uniform vec4 dBox;
uniform vec3 dLamp;
uniform vec4 dTower;
uniform float dFear;
uniform float dPool;
uniform vec4 dRing;
uniform vec4 dMap;

float dHash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * 0.1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}
float dNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(dHash(i), dHash(i + vec2(1, 0)), f.x), mix(dHash(i + vec2(0, 1)), dHash(i + vec2(1, 1)), f.x), f.y);
}

/** The sky without stars, clouds or hills. */
vec3 duskSky(vec3 d) {
  float h = max(d.y, 0.0);
  float toSun = max(0.0, dot(normalize(d.xz + 1e-5), normalize(dSun.xz)) * 0.5 + 0.5);
  vec3 zenith = mix(vec3(0.050, 0.095, 0.230), vec3(0.0045, 0.008, 0.024), dNight);
  vec3 middle = mix(vec3(0.200, 0.200, 0.370), vec3(0.012, 0.018, 0.046), dNight);
  vec3 low = mix(vec3(0.400, 0.255, 0.330), vec3(0.030, 0.030, 0.052), dNight);
  vec3 c = mix(low, middle, smoothstep(0.0, 0.20, h));
  c = mix(c, zenith, smoothstep(0.10, 0.65, h));
  // The afterglow sinks and reddens.
  vec3 glow = mix(vec3(1.55, 0.62, 0.20), vec3(0.42, 0.10, 0.045), smoothstep(0.0, 0.75, dNight)) * (1.0 - 0.86 * smoothstep(0.55, 1.0, dNight));
  c += glow * pow(toSun, 3.5) * exp(-h * mix(5.0, 11.0, dNight));
  // San José's own light on the haze.
  c += vec3(0.050, 0.030, 0.014) * dNight * exp(-h * 9.0);
  return c;
}

/** What everything far away fades into: haze along the horizon, dark land when looked down on. */
vec3 duskAway(vec3 v) {
  vec3 d = normalize(v);
  vec3 land = mix(vec3(0.085, 0.070, 0.105), vec3(0.010, 0.010, 0.018), dNight);
  return mix(land, duskSky(normalize(vec3(v.x, abs(v.y) * 0.15, v.z))) * 0.8, exp(-max(0.0, -d.y) * 7.0));
}

/** From high up: how much of the far city's light reaches the eye, and what it adds up to where single lamps blur. */
float duskFarCity(float away) {
  return exp(-away * 0.00022) * smoothstep(40.0, 140.0, cameraPosition.y) * mix(0.30, 0.9, dNight);
}
const vec3 duskFarGlow = vec3(0.075, 0.043, 0.020);

vec3 duskHaze(vec3 color, vec3 p) {
  vec3 v = p - cameraPosition;
  float d = length(v);
  float f = 1.0 - exp(-pow(d * 0.00115, 1.35));
  // From above the ground is seen through less of it.
  f *= mix(1.0, 0.35, smoothstep(40.0, 160.0, cameraPosition.y));
  // The map ends; the haze does not let anybody see where.
  vec2 out2 = abs(p.xz - dMap.xy) / dMap.zw;
  f = max(f, smoothstep(0.66, 0.97, max(out2.x, out2.y)) * smoothstep(160.0, 460.0, d));
  return mix(color, duskAway(v) + duskFarGlow * duskFarCity(length(v.xz)), f);
}

/** Light of every burning lamp at a point with normal n. The field holds direction and strength (lamplight.ts). */
vec3 duskLamps(vec3 p, vec3 n, float climb) {
  vec2 uv = (p.xz + n.xz * 0.9 - dBox.xy) * dBox.zw;
  if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return vec3(0.0);
  vec4 f = texture2D(dLight, uv);
  if (f.z < 0.0005) return vec3(0.0);
  float h = p.y - texture2D(dGround, uv).r;
  float high = 1.0 - smoothstep(2.6, 2.6 + climb, h);
  float side = max(0.0, dot(n.xz, f.xy));
  float down = sqrt(max(0.0, f.z * f.z - dot(f.xy, f.xy)));
  float e = side * high + max(0.0, n.y) * down * (1.0 - smoothstep(3.0, 4.4, h)) + (max(0.0, -n.y) * 0.5 + 0.07) * f.z * high;
  // Eyes adapt: wide pools, but never white in the middle. From high up whole streets glow.
  e *= 1.0 + 1.2 * smoothstep(60.0, 220.0, cameraPosition.y);
  e = e / (1.0 + 0.85 * e);
  return mix(dLamp, vec3(1.0, 0.50, 0.17), 0.55 / (1.0 + 5.0 * e)) * e * dPool;
}

/** The wave: a bright front, and a glow behind it that dies away. */
float duskRing(vec3 p) {
  if (dRing.w <= 0.001) return 0.0;
  float w = 1.6 + dRing.z * 0.07;
  float d = length(p.xz - dRing.xy) - dRing.z;
  return dRing.w * (exp(-d * d / (w * w)) + (d < 0.0 ? 0.22 * exp(d / (w * 5.0)) : 0.0));
}

/** Tower Hall's walls, lit from their feet. */
vec3 duskTower(vec3 p, vec3 n) {
  if (dTower.w <= 0.0) return vec3(0.0);
  float near = 1.0 - smoothstep(dTower.z, dTower.z + 3.0, length(p.xz - dTower.xy));
  float h = max(0.0, p.y);
  float front = clamp(dTower.w * 34.0 - h, 0.0, 6.0) / 6.0;
  float wall = 1.0 - max(0.0, n.y);
  return vec3(1.0, 0.64, 0.30) * near * front * wall * (0.07 + 0.78 * exp(-h * 0.10)) * min(1.0, dTower.w * 2.0);
}

vec3 duskFear(vec3 c, float amount) {
  float g = dot(c, vec3(0.25, 0.6, 0.15));
  return mix(c, vec3(g) * vec3(0.62, 0.74, 1.0) * 0.72, dFear * amount);
}
`;

export interface Dress {
  /** Meters above head height that lamp light climbs up a surface. */
  climb?: number;
  /** Extra GLSL: declarations, vertex code after the position, fragment code that may change diffuseColor and glow. */
  vertexHead?: string;
  vertexBody?: string;
  fragmentHead?: string;
  fragmentBody?: string;
  uniforms?: Record<string, { value: unknown }>;
  key?: string;
}

const dressed = new WeakSet<Material>();

export function dress<T extends Material>(material: T, o: Dress = {}): T {
  if (dressed.has(material)) return material;
  dressed.add(material);
  const before = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    before.call(material, shader, renderer);
    Object.assign(shader.uniforms, U, o.uniforms ?? {});
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vDusk;\n${o.vertexHead ?? ''}`)
      .replace(
        '#include <project_vertex>',
        `#include <project_vertex>
        vec4 duskAt = vec4(transformed, 1.0);
        #ifdef USE_INSTANCING
          duskAt = instanceMatrix * duskAt;
        #endif
        vDusk = (modelMatrix * duskAt).xyz;
        ${o.vertexBody ?? ''}`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vDusk;\n${DUSK_GLSL}\n${o.fragmentHead ?? ''}`)
      .replace(
        '#include <emissivemap_fragment>',
        `#include <emissivemap_fragment>
        vec3 duskN = transformNormalByInverseViewMatrix(normal, viewMatrix);
        ${o.fragmentBody ?? ''}
        totalEmissiveRadiance += (diffuseColor.rgb * 1.5 + 0.02) * vec3(1.0, 0.60, 0.26) * duskRing(vDusk);`,
      )
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\nreflectedLight.directDiffuse += diffuseColor.rgb * (duskLamps(vDusk, duskN, ${(o.climb ?? 6).toFixed(1)}) + duskTower(vDusk, duskN));`)
      .replace('#include <opaque_fragment>', `outgoingLight = duskFear(duskHaze(outgoingLight, vDusk), 0.8);\n#include <opaque_fragment>`);
  };
  const id = `dusk:${o.key ?? ''}:${o.climb ?? 6}`;
  material.customProgramCacheKey = () => id;
  material.needsUpdate = true;
  return material;
}

/** Dress every lit material under an object: landmarks and props that load later get dusk light too. */
export function dressAll(root: Object3D): void {
  root.traverse((o) => {
    const m = (o as Mesh).material as Material | Material[] | undefined;
    if (!m) return;
    for (const one of Array.isArray(m) ? m : [m]) if ('roughness' in one || (one as { isMeshLambertMaterial?: boolean }).isMeshLambertMaterial) dress(one);
  });
}

/** Ground height over BOX, so shaders know how high above the ground a wall point is. */
export function groundTexture(groundAt: (x: number, z: number) => number, size = 256): DataTexture {
  const data = new Uint16Array(size * size);
  for (let j = 0; j < size; j++)
    for (let i = 0; i < size; i++) data[j * size + i] = DataUtils.toHalfFloat(groundAt(BOX.x + ((i + 0.5) / size) * BOX.w, BOX.z + ((j + 0.5) / size) * BOX.d));
  const t = new DataTexture(data, size, size, RedFormat, HalfFloatType);
  t.minFilter = t.magFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

/** Sky dome, the last sun, the first moonlight. `set(hours)` moves them all. */
export function createSky(scene: Scene): { set(hours: number): void; follow(p: Vector3): void } {
  const dome = new Mesh(
    new SphereGeometry(1, 48, 24),
    new ShaderMaterial({
      side: BackSide,
      depthWrite: false,
      depthTest: false,
      uniforms: U,
      vertexShader: /* glsl */ `varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position * 100.0, 1.0); }`,
      fragmentShader: /* glsl */ `
        varying vec3 vDir;
        ${DUSK_GLSL}
        void main() {
          vec3 d = normalize(vDir);
          vec3 c = duskSky(d);
          float az = atan(d.x, -d.z);
          // Thin evening clouds that catch the glow.
          vec2 q = d.xz / (d.y + 0.16) * vec2(0.9, 0.9);
          float cl = dNoise(q * vec2(1.2, 3.4) + 7.0) * 0.6 + dNoise(q * vec2(3.1, 9.0)) * 0.3 + dNoise(q * vec2(7.0, 19.0)) * 0.1;
          float toSun = max(0.0, dot(normalize(d.xz), normalize(dSun.xz)) * 0.5 + 0.5);
          float band = smoothstep(0.02, 0.12, d.y) * (1.0 - smoothstep(0.35, 0.8, d.y));
          vec3 lit = mix(vec3(1.10, 0.42, 0.30), vec3(0.055, 0.040, 0.060), smoothstep(0.0, 0.7, dNight));
          c = mix(c, lit * (0.22 + 0.78 * pow(toSun, 2.0)), smoothstep(0.50, 0.78, cl) * band * 0.62);
          // Stars.
          vec2 sp = vec2(az * 60.0 * sqrt(max(0.05, 1.0 - d.y * d.y)), asin(clamp(d.y, -1.0, 1.0)) * 60.0);
          vec2 cell = floor(sp);
          float s = dHash(cell + 3.7);
          vec2 at = vec2(dHash(cell + 11.0), dHash(cell + 23.0)) * 0.8 + 0.1;
          float big = dHash(cell + 5.0);
          float star = smoothstep(0.035 + 0.05 * big * big, 0.0, length(fract(sp) - at)) * step(0.86, s) * (0.15 + 0.85 * big * big);
          c += star * smoothstep(0.35, 0.95, dNight) * smoothstep(0.05, 0.35, d.y) * (1.0 - smoothstep(0.50, 0.78, cl) * band) * 0.9;
          // Hills: the Diablo Range to the east, the Santa Cruz Mountains to the south-west.
          float east = pow(max(0.0, sin(az) * 0.5 + 0.5), 1.5);
          float ridge = 0.016 + 0.030 * east + 0.022 * pow(max(0.0, cos(az - 3.9)), 2.0);
          float hill = ridge * (0.65 + 0.5 * dNoise(vec2(az * 6.0, 1.0)) + 0.2 * dNoise(vec2(az * 21.0, 5.0)));
          float below = 1.0 - smoothstep(hill - 0.0015, hill + 0.0015, d.y);
          c = mix(c, duskSky(vec3(d.x, 0.12, d.z)) * mix(0.42, 0.30, dNight) , below);
          // The haze at their feet, and past the end of the map the same haze goes on.
          c = mix(c, duskAway(d), smoothstep(0.012, -0.03, d.y));
          // From high up, the rest of San José: a carpet of lights as far as the hills, on the same street grid.
          if (d.y < -0.004 && cameraPosition.y > 40.0) {
            vec2 g = cameraPosition.xz + d.xz / -d.y * cameraPosition.y;
            vec2 street = mat2(0.5075, 0.8616, -0.8616, 0.5075) * g;
            vec3 seen = duskFarGlow * (0.55 + 0.9 * dNoise(street * 0.0021)) ;
            // Three sizes of block, so single lights still sparkle where the near ones have melted together.
            for (float k = 1.0; k < 20.0; k *= 4.0) {
              vec2 grid = street / (vec2(46.0, 19.0) * k);
              vec2 px = max(fwidth(grid), vec2(1e-4));
              vec2 cell = floor(grid) + k * 31.0;
              float kind = step(0.45, dHash(cell + 6.6));
              vec2 seat = vec2(mix(0.5, 0.15 + 0.7 * dHash(cell + 1.7), kind), 0.15 + 0.7 * dHash(cell + 8.3));
              vec2 off = (fract(grid) - seat) / px;
              float size = 0.7 + 0.9 * dHash(cell + 3.1);
              float dots = exp(-dot(off, off) * 1.6 / (size * size)) * step(0.30, dHash(cell + 4.1)) * (1.0 - smoothstep(0.10, 0.30, max(px.x, px.y)));
              seen += mix(vec3(1.0, 0.55, 0.22), vec3(1.0, 0.84, 0.64), kind * dHash(cell + 2.2)) * dots * (k > 1.0 ? 0.6 : 1.0);
            }
            c += seen * duskFarCity(length(g - cameraPosition.xz));
          }
          gl_FragColor = vec4(duskFear(c, 0.55), 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }),
  );
  dome.name = 'dusk:sky';
  dome.frustumCulled = false;
  dome.renderOrder = -1000;
  scene.add(dome);

  const sun = new DirectionalLight(0xffffff, 1);
  sun.name = 'dusk:sun';
  const air = new HemisphereLight(0xffffff, 0x222222, 1);
  air.name = 'dusk:air';
  scene.add(sun, sun.target, air);
  const smooth = (a: number, b: number, x: number) => {
    const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
    return t * t * (3 - 2 * t);
  };
  const skyDusk = new Color(0.52, 0.5, 0.86);
  const skyNight = new Color(0.2, 0.28, 0.6);
  return {
    set(hours) {
      const s = sunPosition(hours);
      const deg = (s.elevation * 180) / Math.PI;
      const night = 1 - smooth(-11, 1.5, deg);
      U.dNight.value = night;
      U.dSun.value.set(s.x, s.y, s.z);
      const last = smooth(-3.4, 1.5, deg);
      if (last > 0.001) {
        // The last sun rakes in from the west a little longer than it really would.
        sun.position.set(s.x, 0.09, s.z).normalize();
        sun.color.setRGB(1, 0.46, 0.2);
        sun.intensity = 2.3 * last;
      } else {
        sun.position.set(0.55, 0.75, -0.35).normalize();
        sun.color.setRGB(0.5, 0.62, 1);
        sun.intensity = 0.24 * smooth(0.45, 0.8, night);
      }
      sun.target.position.set(0, 0, 0);
      air.color.copy(skyDusk).lerp(skyNight, night);
      air.groundColor.setRGB(0.2, 0.17, 0.2).lerp(new Color(0.05, 0.055, 0.09), night);
      air.intensity = 0.98 - 0.56 * night;
    },
    follow(p) {
      dome.position.copy(p);
    },
  };
}
