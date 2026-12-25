/**
 * The horizon: valley floor and hills between 1.7 and 39 km, as a sparse mesh of the real terrain.
 *
 * The mesh lies far beyond the camera's far plane, and it has to fit the sky and the haze of whoever draws them:
 *
 * With the light track's sky panorama (`panorama`), the hills are drawn first of all, from far to near, onto one depth
 * just in front of the sky's. Everything else draws over them, and the sky, which comes last, fills what they leave.
 *
 * With any other sky (which has to be drawn before renderOrder -900), they are blended over it. The share of sky that
 * shows through is the haze, so the hills fade into exactly the sky that is there. They bring their own depth range,
 * and clear the depth buffer when they are done. Haze follows `scene.fog` up to SEAM and thins out beyond, because at
 * a scene's usual density nothing past 8 km would be left, and hills 20 km away are in plain view in San Jose.
 */
import {
  AddEquation,
  AlwaysDepth,
  BufferAttribute,
  BufferGeometry,
  CustomBlending,
  Fog,
  FogExp2,
  Mesh,
  MeshLambertMaterial,
  OneMinusSrcAlphaFactor,
  type Scene,
  SrcAlphaFactor,
  type Texture,
  Vector4,
} from 'three';
import type { BackdropMeta, HillMesh } from './data';
import { CANOPY, CLEAR_DAY, HASH, HILL_DEPTH, SEAM, addHaze, hook } from './shader';

/** Density of the stand-in light's fog. CLEAR_DAY belongs to it; other densities scale it. */
const REFERENCE_DENSITY = 0.00022;
const NEAR = 400;
const FAR = 90_000;

export interface Hills {
  mesh: Mesh<BufferGeometry, MeshLambertMaterial>;
  /** Call every frame: takes over whatever haze the scene has now. */
  follow(scene: Scene): void;
}

export interface HillTextures {
  /** Aerial colour and surface direction by bearing and log distance. */
  color: Texture;
  slope: Texture;
  /** The city's ground map: a stretch of ordinary blocks in it lends its detail to the valley floor. */
  city: Texture;
}

/** Those blocks in the ground map, u v width height, and their size on the ground in meters. */
const BLOCKS = [0.0945, 0.0113, 0.108, 0.209, 767, 1480] as const;

export function buildHills(h: HillMesh, meta: BackdropMeta, maps: HillTextures, uNight: { value: number }, panorama: boolean): Hills {
  const n = h.vertices.length / 3;
  const pos = new Float32Array(n * 3);
  const up = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    pos[i * 3] = h.vertices[i * 3]! * 2;
    pos[i * 3 + 1] = h.vertices[i * 3 + 1]! / 10;
    pos[i * 3 + 2] = h.vertices[i * 3 + 2]! * 2;
    up[i * 3 + 1] = 1;
  }
  let indices = h.indices; // far triangles first
  if (!panorama) {
    // Near ones first: with a depth test, every pixel is then blended over the sky only once.
    indices = new Uint16Array(indices.length);
    for (let i = 0; i < indices.length; i += 3) for (let k = 0; k < 3; k++) indices[i + k] = h.indices[indices.length - 3 - i + k]!;
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(pos, 3));
  geometry.setAttribute('normal', new BufferAttribute(up, 3));
  geometry.setIndex(new BufferAttribute(indices, 1));

  /** x = unused, y = 1 / haze length, z = fog density, w = fog type (0 none, 1 exp2, 2 linear). */
  const haze = { value: new Vector4(1, 1 / CLEAR_DAY, 0, 0) };
  const range = { value: new Vector4(1, 1000, SEAM, 0) };
  const material = new MeshLambertMaterial({
    fog: false,
    ...(panorama ? { depthFunc: AlwaysDepth } : { blending: CustomBlending, blendEquation: AddEquation, blendSrc: SrcAlphaFactor, blendDst: OneMinusSrcAlphaFactor }),
  });
  material.name = 'backdrop:hills';
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, {
      uHaze: haze,
      uRange: range,
      uNight,
      uColor: { value: maps.color },
      uSlope: { value: maps.slope },
      uCity: { value: maps.city },
      uPolar: { value: new Vector4(meta.hills.d0, 1 / Math.log(meta.hills.d1 / meta.hills.d0), 0, 0) },
    });
    shader.vertexShader = hook(shader.vertexShader, 'common', 'varying vec3 vHill;');
    shader.vertexShader = hook(
      shader.vertexShader,
      'project_vertex',
      panorama
        ? `vHill = position;\ngl_Position.z = gl_Position.w * ${HILL_DEPTH};`
        : `vHill = position;\ngl_Position.z = (${(FAR + NEAR).toFixed(1)} * gl_Position.w - ${(2 * FAR * NEAR).toFixed(1)}) / ${(FAR - NEAR).toFixed(1)};`,
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'common',
      `varying vec3 vHill;\nuniform vec4 uHaze;\nuniform vec4 uRange;\nuniform vec4 uPolar;\nuniform float uNight;\nuniform sampler2D uColor;\nuniform sampler2D uSlope;\nuniform sampler2D uCity;\nvec2 bdPolar;\nvec3 bdEye;\nfloat bdCover;\nvec3 bdLamp;\nvec2 bdTilt;\n${HASH}\n${CANOPY}`,
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'map_fragment',
      /* glsl */ `
      {
        vec2 p = vHill.xz;
        float r2 = max(dot(p, p), 1.0);
        // The pictures are laid out by bearing and log distance from Tower Hall. The bearing jumps where the circle
        // closes, so the filter footprint is worked out here instead of by the hardware.
        bdPolar = vec2(fract(atan(p.x, -p.y) / 6.28318531), clamp(0.5 * log(r2 / (uPolar.x * uPolar.x)) * uPolar.y, 0.002, 0.998));
        vec2 px = dFdx(p), py = dFdy(p);
        vec2 scale = vec2(0.15915494, uPolar.y) / r2;
        vec2 gx = vec2(p.x * px.y - p.y * px.x, dot(p, px)) * scale;
        vec2 gy = vec2(p.x * py.y - p.y * py.x, dot(p, py)) * scale;
        diffuseColor.rgb = textureGrad(uColor, bdPolar, gx, gy).rgb;
        bdTilt = vec2(textureLod(uSlope, vec2(bdPolar.x, bdPolar.y * 0.5), 0.0).r, textureLod(uSlope, vec2(bdPolar.x, 0.5 + bdPolar.y * 0.5), 0.0).r) * 2.0 - 1.0;

        bdEye = cameraPosition - vHill;
        float d = length(bdEye);
        bdEye /= d;
        // The valley floor: flat, low, and hidden under its trees when seen from down here.
        float valley = (1.0 - smoothstep(0.03, 0.09, length(bdTilt))) * (1.0 - smoothstep(70.0, 170.0, vHill.y + r2 / 1.49e7));
        // Streets and houses, which the picture is too coarse for: ordinary blocks of the city, mirrored to and fro.
        vec2 block = abs(mod(p / vec2(${BLOCKS[4].toFixed(1)}, ${BLOCKS[5].toFixed(1)}), 2.0) - 1.0);
        vec2 there = vec2(${BLOCKS[0]}, ${BLOCKS[1]}) + block * vec2(${BLOCKS[2]}, ${BLOCKS[3]});
        vec3 detail = texture2D(uCity, there).rgb / max(textureLod(uCity, there, 6.0).rgb, vec3(0.03));
        diffuseColor.rgb *= mix(vec3(1.0), clamp(detail, 0.2, 2.6), valley);
        vec4 canopy = bdCanopy(p, textureLod(uColor, bdPolar, 3.0).rgb, bdEye, d);
        bdCover = canopy.a * valley;
        diffuseColor.rgb = mix(diffuseColor.rgb, canopy.rgb, bdCover);
        bdLamp = uNight > 0.02 ? bdValleyLights(p) * uNight * valley : vec3(0.0);
        ${
          panorama
            ? ''
            : /* glsl */ `
        float seam = min(d, uRange.z);
        float left = uHaze.w < 0.5 ? 1.0 : uHaze.w < 1.5 ? exp(-uHaze.z * uHaze.z * seam * seam) : 1.0 - smoothstep(uRange.x, uRange.y, seam);
        diffuseColor.a = left * exp(-max(0.0, d - uRange.z) * uHaze.y);`
        }
      }
      `,
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'normal_fragment_begin',
      /* glsl */ `
      {
        vec3 world = normalize(vec3(bdTilt.x * 1.25, sqrt(max(0.05, 1.0 - dot(bdTilt, bdTilt))), bdTilt.y * 1.25));
        world = normalize(mix(world, bdEye, 0.5 * bdCover));
        normal = normalize((viewMatrix * vec4(world, 0.0)).xyz);
      }
      `,
    );
    shader.fragmentShader = hook(shader.fragmentShader, 'emissivemap_fragment', 'totalEmissiveRadiance += bdLamp;');
    addHaze(shader, panorama);
  };
  material.customProgramCacheKey = () => `backdrop:hills:${panorama}`;
  const mesh = new Mesh(geometry, material);
  mesh.name = 'backdrop:hills';
  mesh.renderOrder = -900;
  mesh.frustumCulled = false;
  if (!panorama) mesh.onAfterRender = (renderer) => renderer.clearDepth();

  return {
    mesh,
    follow(scene) {
      const fog = scene.fog;
      let density = REFERENCE_DENSITY;
      if (fog instanceof FogExp2) {
        density = fog.density;
        haze.value.z = density;
        haze.value.w = 1;
      } else if (fog instanceof Fog) {
        range.value.x = fog.near;
        range.value.y = Math.max(fog.near + 1, fog.far);
        // The exp2 density that is just as thick halfway.
        density = 0.83 / Math.max(1, (fog.near + fog.far) / 2);
        haze.value.w = 2;
      } else {
        haze.value.w = 0;
      }
      haze.value.y = 1 / Math.min(60_000, Math.max(3000, (CLEAR_DAY * REFERENCE_DENSITY) / Math.max(1e-7, density)));
    },
  };
}
