/**
 * The one material of all backdrop buildings. Windows are drawn by the shader, not modelled: bands and bays per
 * building style, filtered so that they melt into an average colour with distance instead of flickering.
 *
 * Geometry attributes (city.ts): aInfo = anchor x, anchor z, ground height, wall height (decimeters);
 * aWall = wall colour + style; aRoof = roof colour + seed.
 */
import { DoubleSide, FrontSide, MeshStandardMaterial, Vector4 } from 'three';
import { DEPTH_CLAMP, HASH, addHaze, hook } from './shader';

/** Order of the styles in tools/backdrop/bd_city.py. */
export const STYLE = { plain: 0, house: 1, apartment: 2, shop: 3, office: 4, ribbon: 5, glass: 6, tower: 7, garage: 8, hall: 9, deck: 10 } as const;

// bay width m, storey height m, window share of the bay, window share of the storey
const A: [number, number, number, number][] = [
  [4.0, 3.0, 0.0, 0.0], // plain
  [3.5, 2.9, 0.34, 0.42], // house
  [3.7, 3.0, 0.48, 0.46], // apartment
  [5.2, 4.3, 0.42, 0.34], // shop
  [3.1, 3.8, 0.54, 0.5], // office
  [6.2, 3.9, 0.97, 0.45], // ribbon
  [1.7, 3.9, 0.93, 0.84], // glass
  [4.1, 3.05, 0.76, 0.7], // tower
  [8.6, 3.1, 0.92, 0.42], // garage
  [7.5, 7.5, 0.1, 0.42], // hall
  [40.0, 9.0, 0.0, 0.0], // deck
];
// sill share, share of bays without a window, glass takes the wall tint 0..1, share of windows lit at night
const B: [number, number, number, number][] = [
  [0.0, 1.0, 0.0, 0.0],
  [0.32, 0.38, 0.0, 0.3],
  [0.3, 0.12, 0.0, 0.34],
  [0.34, 0.45, 0.0, 0.1],
  [0.26, 0.02, 0.05, 0.22],
  [0.32, 0.0, 0.12, 0.3],
  [0.1, 0.0, 0.75, 0.32],
  [0.14, 0.06, 0.35, 0.36],
  [0.4, 0.0, 0.0, 0.8],
  [0.4, 0.3, 0.0, 0.05],
  [0.0, 1.0, 0.0, 0.0],
];

export interface FacadeUniforms {
  /** 0 by day, 1 at night. */
  uNight: { value: number };
  /** Colour glass reflects when the scene has no environment map (linear, already times its light). */
  uSky: { value: { r: number; g: number; b: number } };
}

/** @param bothSides from the air, the inside of a front wall then stands in for the back wall that city.ts leaves out */
export function createFacadeMaterial(uniforms: FacadeUniforms, panorama: boolean, bothSides: boolean): MeshStandardMaterial {
  const material = new MeshStandardMaterial({ color: 0xffffff, roughness: 0.92, metalness: 0, flatShading: true, side: bothSides ? DoubleSide : FrontSide, fog: !panorama });
  material.name = 'backdrop:facade';
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms, {
      uA: { value: A.map((v) => new Vector4(...v)) },
      uB: { value: B.map((v) => new Vector4(...v)) },
    });
    shader.vertexShader = hook(
      shader.vertexShader,
      'common',
      /* glsl */ `
      attribute vec4 aInfo;
      attribute vec4 aWall;
      attribute vec4 aRoof;
      uniform vec4 uA[11];
      uniform vec4 uB[11];
      varying vec3 vLocal;
      flat varying vec4 vStyleA;
      flat varying vec4 vStyleB;
      flat varying vec4 vWallC;
      flat varying vec4 vRoofC;
      flat varying float vTop;
      `,
    );
    shader.vertexShader = hook(
      shader.vertexShader,
      'project_vertex',
      /* glsl */ `
      ${DEPTH_CLAMP}
      {
        int style = int(aWall.a * 255.0 + 0.5);
        vStyleA = uA[style];
        vStyleB = uB[style];
        vWallC = vec4(pow(aWall.rgb, vec3(2.2)), float(style));
        vRoofC = vec4(pow(aRoof.rgb, vec3(2.2)), aRoof.a * 255.0);
        vTop = aInfo.w * 0.1;
        vec3 world = (modelMatrix * vec4(position, 1.0)).xyz;
        vLocal = world - vec3(aInfo.x, aInfo.z, aInfo.y) * 0.1;
      }
      `,
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'common',
      /* glsl */ `
      uniform float uNight;
      uniform vec3 uSky;
      varying vec3 vLocal;
      flat varying vec4 vStyleA;
      flat varying vec4 vStyleB;
      flat varying vec4 vWallC;
      flat varying vec4 vRoofC;
      flat varying float vTop;
      float bdRough;
      vec3 bdGlow;
      ${HASH}
      // Share of the pixel (width w, in periods) that falls into the pulses [k, k + duty].
      float bdPulse(float x, float duty, float w) {
        w = max(w, 1e-4);
        float a = x - 0.5 * w, b = x + 0.5 * w;
        return clamp((floor(b) * duty + min(fract(b), duty) - floor(a) * duty - min(fract(a), duty)) / w, 0.0, 1.0);
      }
      `,
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'color_fragment',
      /* glsl */ `
      {
        bdRough = 0.92;
        bdGlow = vec3(0.0);
        vec3 n = normalize(cross(dFdx(vLocal), dFdy(vLocal)));
        float seed = vRoofC.a;
        int style = int(vWallC.a + 0.5);
        vec3 col;
        if (abs(n.y) > 0.3) {
          // Roof. Flat ones carry vents and plant, pitched ones a little weathering.
          col = vRoofC.rgb;
          vec2 p = vLocal.xz;
          float w = max(fwidth(p.x), fwidth(p.y));
          col *= 0.9 + 0.2 * mix(bdNoise(p * 0.35 + seed), 0.5, clamp(w * 0.5, 0.0, 1.0));
          if (n.y > 0.985 && style != 1 && style != 0 && style != 10) {
            vec2 c = p / 7.0 + seed * 0.37;
            vec2 id = floor(c);
            float h = bdHash(id + seed);
            vec2 f = abs(fract(c) - 0.5);
            vec2 half_ = 0.1 + 0.18 * vec2(bdHash(id + 3.1), bdHash(id + 7.7));
            float box = (1.0 - smoothstep(half_.x - w / 7.0, half_.x + w / 7.0, f.x)) * (1.0 - smoothstep(half_.y - w / 7.0, half_.y + w / 7.0, f.y));
            box *= step(0.62, h) * clamp(1.5 - w * 0.4, 0.0, 1.0);
            col = mix(col, vec3(0.42, 0.42, 0.40) * (0.5 + h * 0.5), box * 0.75);
          }
          if (style == 10) col = mix(vec3(0.16, 0.16, 0.157), vec3(0.2), bdNoise(p * 0.2));
        } else {
          vec2 t = normalize(vec2(-n.z, n.x));
          float u = dot(vLocal.xz, t);
          float v = vLocal.y;
          float bay = vStyleA.x, storey = vStyleA.y;
          float fu = fwidth(u) / bay, fv = fwidth(v) / storey;
          float su = u / bay + seed * 0.113 + 64.0;
          float sv = v / storey;
          vec2 cell = vec2(floor(su), floor(sv));
          float h1 = bdHash(cell + seed);
          float big = clamp(max(fu, fv) * 1.6 - 0.5, 0.0, 1.0); // windows smaller than a pixel: use averages
          float has = mix(step(vStyleB.y, h1), 1.0 - vStyleB.y, big);
          float winW = vStyleA.z, winH = vStyleA.w, sill = vStyleB.x;
          bool shopfront = style == 3 && v < 4.2;
          if (shopfront) { winW = 0.82; winH = 0.6; sill = 0.08; has = mix(step(0.14, h1), 0.86, big); }
          float inBay = bdPulse(su - (1.0 - winW) * 0.5, winW, fu);
          float inRow = bdPulse(sv - sill, winH, fv);
          // No windows in gables, above the last full storey or below ground.
          float body = clamp((vTop - 0.25 - v) / max(fwidth(v), 0.02) + 0.5, 0.0, 1.0) * step(0.0, v);
          float win = inBay * inRow * has * body;
          col = vWallC.rgb;
          // Trim around windows, slab edges on towers, a base course: small things that give scale from close by.
          float near_ = 1.0 - big;
          if (style == 1 || style == 2) {
            float trim = bdPulse(su - (1.0 - winW - 0.07) * 0.5, winW + 0.07, fu) * bdPulse(sv - sill + 0.035, winH + 0.07, fv) * has * body;
            col = mix(col, vec3(0.72, 0.71, 0.67), clamp(trim - win, 0.0, 1.0) * 0.75);
          }
          if (style == 2) {
            // Every third bay is a balcony: a deep, shaded opening with a rail.
            float balcony = mix(step(mod(cell.x + floor(seed), 3.0), 0.5), 0.33, big) * body;
            float open_ = balcony * bdPulse(su - 0.06, 0.88, fu) * bdPulse(sv - 0.34, 0.56, fv);
            col = mix(col, col * 0.24, open_);
            win *= 1.0 - open_;
          }
          if (style == 7) col = mix(col, vec3(0.62, 0.63, 0.62), bdPulse(sv - 0.9, 0.12, fv) * 0.7 * body);
          if (style == 5 || style == 6) win *= 1.0 - 0.35 * bdPulse(u / 1.55, 0.09, fwidth(u) / 1.55) * near_;
          col *= mix(0.94, 1.05, bdNoise(vec2(u * 0.35, v * 0.12) + seed));
          if (style != 10) {
            col *= mix(0.7, 1.0, smoothstep(-0.2, 2.6, v));                                           // contact shade at the ground
            if (style <= 2) col *= mix(1.0, 0.68, smoothstep(vTop - 0.75, vTop - 0.1, v) * step(v, vTop + 0.02)); // under the eaves
          }
          vec3 view = normalize(vViewPosition);
          vec3 glass = mix(vec3(0.045, 0.055, 0.065), vWallC.rgb * 0.42, vStyleB.z);
          if (style == 8) glass = vec3(0.035);
          float gloss = style == 8 ? 0.0 : 1.0;
          float fres = 0.08 + 0.72 * pow(1.0 - clamp(abs(dot(normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition))), view)), 0.0, 1.0), 4.0);
          col = mix(col, glass, win);
          bdRough = mix(0.92, 0.16, win * gloss);
          bdGlow += uSky * win * gloss * (fres + 0.22 * vStyleB.z) * (0.75 + 0.5 * h1 * near_);
          // Night: some windows are lit, each with its own warmth.
          if (uNight > 0.02) {
            float share = vStyleB.w * smoothstep(0.1, 0.8, uNight);
            // Offices go floor by floor: cleaners on one, nobody on the next.
            if (style >= 4 && style <= 6) share *= bdHash(vec2(cell.y * 3.7 + 1.0, seed)) < 0.36 ? 2.2 : 0.34;
            if (shopfront) share = 0.75 * smoothstep(0.1, 0.8, uNight);
            float h2 = bdHash(cell * 1.7 + seed * 2.3);
            float lit = mix(step(h2, share), share, big);
            vec3 warm = mix(vec3(1.0, 0.62, 0.3), vec3(0.85, 0.92, 1.0), (style >= 4 && style != 7) ? 0.35 + 0.6 * h1 : 0.45 * h1 * h1);
            bdGlow += warm * lit * win * (style == 8 ? 0.35 : 0.55 + 0.6 * h1) * 0.85;
          }
        }
        diffuseColor.rgb = col;
      }
      `,
    );
    shader.fragmentShader = hook(shader.fragmentShader, 'roughnessmap_fragment', 'roughnessFactor = bdRough;');
    shader.fragmentShader = hook(shader.fragmentShader, 'emissivemap_fragment', 'totalEmissiveRadiance += bdGlow;');
    addHaze(shader, panorama);
  };
  material.customProgramCacheKey = () => `backdrop:facade:${panorama}`;
  return material;
}
