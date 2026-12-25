/**
 * The hidden camera. Renders the live campus once from a plate's spot into "which way does this surface face and how
 * far is it", and reads that back for the tracer. Nothing is stored in files: when a building gets better, so do the
 * drawings of it.
 */
import { DoubleSide, FloatType, HalfFloatType, type Light, MathUtils, NearestFilter, type Object3D, PerspectiveCamera, type Scene, ShaderMaterial, Vector4, type WebGLRenderer, WebGLRenderTarget } from 'three';
import type { BuildingEntry } from '../../../shared/types';
import { EYE_HEIGHT, PLATE, type Pose, basis } from '../core/pose';
import type { Picture } from '../core/trace';

const MAX_HOLES = 6;

const material = new ShaderMaterial({
  side: DoubleSide,
  uniforms: {
    uHole: { value: Array.from({ length: MAX_HOLES }, () => new Vector4()) },
    uTurn: { value: Array.from({ length: MAX_HOLES }, () => new Vector4()) },
    uHoles: { value: 0 },
  },
  vertexShader: /* glsl */ `
    #include <common>
    #include <batching_pars_vertex>
    varying vec3 vView;
    varying vec3 vWorld;
    void main() {
      #include <batching_vertex>
      vec4 p = vec4(position, 1.0);
      #ifdef USE_BATCHING
        p = batchingMatrix * p;
      #endif
      #ifdef USE_INSTANCING
        p = instanceMatrix * p;
      #endif
      p = modelMatrix * p;
      vWorld = p.xyz;
      p = viewMatrix * p;
      vView = p.xyz;
      gl_Position = projectionMatrix * p;
    }`,
  fragmentShader: /* glsl */ `
    uniform vec4 uHole[${MAX_HOLES}]; // center x, z, half sizes
    uniform vec4 uTurn[${MAX_HOLES}]; // cos, sin
    uniform int uHoles;
    varying vec3 vView;
    varying vec3 vWorld;
    void main() {
      for (int i = 0; i < ${MAX_HOLES}; i++) {
        if (i >= uHoles) break;
        vec2 d = vWorld.xz - uHole[i].xy;
        vec2 q = abs(vec2(d.x * uTurn[i].x + d.y * uTurn[i].y, -d.x * uTurn[i].y + d.y * uTurn[i].x));
        if (q.x < uHole[i].z && q.y < uHole[i].w) discard;
      }
      vec3 n = normalize(cross(dFdx(vView), dFdy(vView)));
      if (dot(n, vView) > 0.0) n = -n;
      gl_FragColor = vec4(n, -vView.z);
    }`,
});
material.name = 'overlay:capture';

/** Things that are not architecture: they would only scribble over the drawing. Checked down to the level of whole models. */
const CLUTTER = /overlay|statue|sky|cloud|tree|leaf|leaves|foliage|grass|hedge|shrub|flower|bird|people|person|crowd|water|lamp|bench|furniture|vehicle|debug|particle|model:prop:/i;

/** Oriented box around a footprint, for leaving a building out of the picture. */
export function holeFor(e: BuildingEntry, margin = 1.5): { hole: Vector4; turn: Vector4 } {
  const pts = e.footprint.flatMap((p) => p.outer);
  let best = { area: Infinity, hole: new Vector4(), turn: new Vector4() };
  for (let k = 0; k < 90; k++) {
    const c = Math.cos(k * MathUtils.DEG2RAD);
    const s = Math.sin(k * MathUtils.DEG2RAD);
    let u0 = Infinity;
    let u1 = -Infinity;
    let v0 = Infinity;
    let v1 = -Infinity;
    for (const [x, z] of pts) {
      const u = x * c + z * s;
      const v = -x * s + z * c;
      u0 = Math.min(u0, u);
      u1 = Math.max(u1, u);
      v0 = Math.min(v0, v);
      v1 = Math.max(v1, v);
    }
    const area = (u1 - u0) * (v1 - v0);
    if (area < best.area) {
      const u = (u0 + u1) / 2;
      const v = (v0 + v1) / 2;
      best = { area, hole: new Vector4(u * c - v * s, u * s + v * c, (u1 - u0) / 2 + margin, (v1 - v0) / 2 + margin), turn: new Vector4(c, s, 0, 0) };
    }
  }
  return best;
}

export interface CaptureCost {
  calls: number;
  triangles: number;
  ms: number;
}

export async function capture(renderer: WebGLRenderer, scene: Scene, pose: Pose, groundAt: (x: number, z: number) => number, without: BuildingEntry[] = [], width = 1000, cost?: CaptureCost): Promise<Picture> {
  const height = Math.round((width * PLATE.tanY) / PLATE.tanX);
  const float = renderer.extensions.has('EXT_color_buffer_float');
  const target = new WebGLRenderTarget(width, height, { type: float ? FloatType : HalfFloatType, minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false, stencilBuffer: false });
  const camera = new PerspectiveCamera((2 * Math.atan(PLATE.tanY) * 180) / Math.PI, PLATE.tanX / PLATE.tanY, 0.1, 1600);
  const eye = { x: pose.x, y: groundAt(pose.x, pose.z) + EYE_HEIGHT, z: pose.z };
  camera.position.set(eye.x, eye.y, eye.z);
  camera.rotation.order = 'YXZ';
  camera.rotation.set(pose.pitch, -pose.yaw, 0);
  camera.updateMatrixWorld();

  const hidden: Object3D[] = [];
  const sort = (o: Object3D): void => {
    if (!o.visible || (o as Light).isLight) return;
    if (CLUTTER.test(o.name) || (o as { isPoints?: boolean }).isPoints || (o as { isLine?: boolean }).isLine || (o as { isSprite?: boolean }).isSprite || o.name.startsWith('placeholder:light')) hidden.push(o);
    else if (!o.name.startsWith('model:')) for (const c of o.children) sort(c); // parts of a building may be called anything
  };
  sort(scene);
  const u = material.uniforms as { uHole: { value: Vector4[] }; uTurn: { value: Vector4[] }; uHoles: { value: number } };
  u.uHoles.value = Math.min(MAX_HOLES, without.length);
  without.slice(0, MAX_HOLES).forEach((e, i) => {
    const h = holeFor(e);
    u.uHole.value[i]!.copy(h.hole);
    u.uTurn.value[i]!.copy(h.turn);
  });

  const t0 = performance.now();
  const before = { calls: renderer.info.render.calls, tris: renderer.info.render.triangles };
  const saved = { target: renderer.getRenderTarget(), override: scene.overrideMaterial, background: scene.background, shadows: renderer.shadowMap.autoUpdate, alpha: renderer.getClearAlpha(), autoClear: renderer.autoClear };
  try {
    for (const o of hidden) o.visible = false;
    scene.overrideMaterial = material;
    scene.background = null;
    renderer.shadowMap.autoUpdate = false;
    renderer.autoClear = true;
    renderer.setClearAlpha(0);
    renderer.setRenderTarget(target);
    renderer.clear();
    renderer.render(scene, camera);
  } finally {
    for (const o of hidden) o.visible = true;
    scene.overrideMaterial = saved.override;
    scene.background = saved.background;
    renderer.shadowMap.autoUpdate = saved.shadows;
    renderer.autoClear = saved.autoClear;
    renderer.setClearAlpha(saved.alpha);
    renderer.setRenderTarget(saved.target);
  }
  if (cost) {
    cost.calls = renderer.info.render.calls - before.calls;
    cost.triangles = renderer.info.render.triangles - before.tris;
  }

  const raw = new Float32Array(width * height * 4);
  if (float) {
    await renderer.readRenderTargetPixelsAsync(target, 0, 0, width, height, raw);
  } else {
    const half = new Uint16Array(raw.length);
    await renderer.readRenderTargetPixelsAsync(target, 0, 0, width, height, half);
    const { DataUtils } = await import('three');
    for (let i = 0; i < raw.length; i++) raw[i] = DataUtils.fromHalfFloat(half[i]!);
  }
  target.dispose();

  // Rows come bottom up. Ground is whatever lies on the height field, so no mesh needs a special name.
  const data = new Float32Array(raw.length);
  const kind = new Uint8Array(width * height);
  const { r, u: up, f } = basis(pose.yaw, pose.pitch);
  for (let y = 0; y < height; y++) {
    const b = PLATE.tanY - ((y + 0.5) / height) * 2 * PLATE.tanY;
    data.set(raw.subarray((height - 1 - y) * width * 4, (height - y) * width * 4), y * width * 4);
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const d = data[i * 4 + 3]!;
      if (!(d > 0)) continue;
      const a = ((x + 0.5) / width) * 2 * PLATE.tanX - PLATE.tanX;
      const wy = eye.y + d * (f[1] + a * r[1] + b * up[1]);
      const flat = data[i * 4]! * r[1] + data[i * 4 + 1]! * up[1] - data[i * 4 + 2]! * f[1];
      kind[i] = 2;
      if (flat > 0.6 && Math.abs(wy - groundAt(eye.x + d * (f[0] + a * r[0] + b * up[0]), eye.z + d * (f[2] + a * r[2] + b * up[2]))) < 0.5 + 0.004 * d) kind[i] = 1;
    }
  }
  if (cost) cost.ms = performance.now() - t0;
  return { width, height, data, kind, tanX: PLATE.tanX, tanY: PLATE.tanY, eye, yaw: pose.yaw, pitch: pose.pitch };
}
