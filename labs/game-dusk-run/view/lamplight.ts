/**
 * All lamp light in one small texture. Seen from above, every lamp is a fan of triangles that stops at the walls around
 * it (so buildings throw shadows), drawn additively into a half-float map of the campus. Red and green hold the
 * direction the light comes from, blue its strength. Surfaces read it once per pixel (look.ts), so a hundred burning
 * lamps cost the same as one. The map is redrawn, in one draw call, only on frames where some lamp is changing.
 */
import { AddEquation, BufferAttribute, BufferGeometry, Camera, CustomBlending, DataTexture, FloatType, HalfFloatType, LinearFilter, Mesh, NoToneMapping, OneFactor, RGBAFormat, RedFormat, Scene, ShaderMaterial, type WebGLRenderer, WebGLRenderTarget } from 'three';
import type { CollisionWorld } from '../../../src/player/collision';
import { BOX, U } from './look';

const RAYS = 80;
const REACH = 25;

export interface LampLight {
  /** Current strength per lamp. Write it, then call draw(). */
  state: Float32Array;
  stateTexture: DataTexture;
  draw(renderer: WebGLRenderer): void;
  bytes: number;
  triangles: number;
}

/** `extra` lamps have a state (they glow) but throw no light on the ground: the ones on garage roofs. */
export function createLampLight(lamps: { x: number; z: number }[], walls: CollisionWorld, size: number, extra = 0): LampLight {
  const n = lamps.length;
  const state = new Float32Array(n + extra);
  const stateTexture = new DataTexture(state, n + extra, 1, RedFormat, FloatType);
  stateTexture.needsUpdate = true;

  const pos = new Float32Array(n * (RAYS + 1) * 3);
  const off = new Float32Array(n * (RAYS + 1) * 2);
  const idx = new Uint32Array(n * RAYS * 3);
  lamps.forEach((l, i) => {
    const base = i * (RAYS + 1);
    pos.set([l.x, l.z, i], base * 3);
    for (let k = 0; k < RAYS; k++) {
      const a = (k / RAYS) * 2 * Math.PI;
      const dx = Math.cos(a);
      const dz = Math.sin(a);
      let t = 0.3;
      while (t < REACH) {
        const d = Math.min(6, walls.distanceToWalls(l.x + dx * t, l.z + dz * t, 6));
        if (d < 0.1) break;
        t += Math.max(0.1, d * 0.96);
      }
      t = Math.min(REACH, t);
      pos.set([l.x + dx * t, l.z + dz * t, i], (base + 1 + k) * 3);
      off.set([dx * t, dz * t], (base + 1 + k) * 2);
      idx.set([base, base + 1 + k, base + 1 + ((k + 1) % RAYS)], (i * RAYS + k) * 3);
    }
  });
  const geo = new BufferGeometry();
  geo.setAttribute('position', new BufferAttribute(pos, 3));
  geo.setAttribute('off', new BufferAttribute(off, 2));
  geo.setIndex(new BufferAttribute(idx, 1));
  const material = new ShaderMaterial({
    uniforms: { state: { value: stateTexture }, dBox: U.dBox },
    depthTest: false,
    depthWrite: false,
    side: 2,
    blending: CustomBlending,
    blendEquation: AddEquation,
    blendSrc: OneFactor,
    blendDst: OneFactor,
    vertexShader: /* glsl */ `
      attribute vec2 off;
      uniform sampler2D state;
      uniform vec4 dBox;
      varying vec2 vOff;
      varying float vI;
      void main() {
        vOff = off;
        vI = texelFetch(state, ivec2(int(position.z + 0.5), 0), 0).r;
        vec2 uv = (position.xy - dBox.xy) * dBox.zw;
        gl_Position = vI > 0.0 ? vec4(uv * 2.0 - 1.0, 0.0, 1.0) : vec4(2.0, 2.0, 2.0, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      varying vec2 vOff;
      varying float vI;
      void main() {
        float r = length(vOff);
        float w = max(0.0, 1.0 - r / ${REACH.toFixed(1)});
        float e = vI * w * w * 4.6 / (1.0 + r * r / 22.0);
        vec2 to = -vOff / max(r, 0.001) * (r / sqrt(r * r + 15.0));
        gl_FragColor = vec4(to * e, e, 1.0);
      }`,
  });
  const mesh = new Mesh(geo, material);
  mesh.frustumCulled = false;
  const scene = new Scene();
  scene.add(mesh);
  const camera = new Camera();
  const h = Math.round((size * BOX.d) / BOX.w);
  const target = new WebGLRenderTarget(size, h, { type: HalfFloatType, format: RGBAFormat, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false, generateMipmaps: false });
  U.dLight.value = target.texture;

  return {
    state,
    stateTexture,
    bytes: size * h * 8,
    triangles: n * RAYS,
    draw(renderer) {
      stateTexture.needsUpdate = true;
      const old = renderer.getRenderTarget();
      const tone = renderer.toneMapping;
      renderer.toneMapping = NoToneMapping;
      renderer.setRenderTarget(target);
      renderer.clear();
      renderer.render(scene, camera);
      renderer.setRenderTarget(old);
      renderer.toneMapping = tone;
    },
  };
}
