/**
 * How many leaf cards lie behind each other: draws the trees alone into a picture where every layer adds one.
 *   drawn   layers the graphics card has to shade per covered pixel, empty parts of the cards included
 *   kept    layers left after the empty parts are thrown away
 * No depth test, so this is the worst case; what is hidden behind the first leaf is partly skipped in the game.
 */
import { AddEquation, CustomBlending, Mesh, type MeshStandardMaterial, type Object3D, OneFactor, type PerspectiveCamera, type Scene, WebGLRenderTarget, type WebGLRenderer } from 'three';

export interface Layers {
  /** Pixels with at least one visible leaf or bark, share of the picture. */
  covered: number;
  drawn: number;
  kept: number;
  most: number;
}

export function countLayers(renderer: WebGLRenderer, scene: Scene, camera: PerspectiveCamera, root: Object3D, size: [number, number] = [1600, 1000]): Layers {
  const target = new WebGLRenderTarget(size[0], size[1], { samples: 0 });
  const seen = new Map<Object3D, boolean>();
  for (const o of scene.children) {
    seen.set(o, o.visible);
    if (o !== root) o.visible = false;
  }
  const background = scene.background;
  const environment = scene.environment;
  scene.background = null;
  const shadows = renderer.shadowMap.autoUpdate;
  renderer.shadowMap.autoUpdate = false;
  const pass = (kept: boolean): Uint8Array => {
    const old: [Mesh, MeshStandardMaterial][] = [];
    root.traverse((o) => {
      if (!(o instanceof Mesh) || !(o.material as MeshStandardMaterial).isMeshStandardMaterial) return;
      const m = o.material as MeshStandardMaterial;
      const c = m.clone();
      c.alphaToCoverage = false;
      c.blending = CustomBlending;
      c.blendEquation = AddEquation;
      c.blendSrc = c.blendDst = c.blendSrcAlpha = c.blendDstAlpha = OneFactor;
      c.transparent = true;
      c.depthTest = c.depthWrite = false;
      c.fog = false;
      c.defines = { ...m.defines };
      const one = 'gl_FragColor = vec4( 1.0 / 255.0 );';
      c.onBeforeCompile = (s, r) => {
        m.onBeforeCompile(s, r);
        s.fragmentShader = kept ? s.fragmentShader.replace('#include <dithering_fragment>', `#include <dithering_fragment>\n${one}`) : s.fragmentShader.replace('void main() {', `void main() {\n${one}\nif ( gl_FragCoord.x > - 1.0 ) return;`);
      };
      c.customProgramCacheKey = () => `${m.customProgramCacheKey()}-layers-${kept}`;
      old.push([o, m]);
      o.material = c;
    });
    renderer.setRenderTarget(target);
    renderer.setClearColor(0, 0);
    renderer.clear();
    renderer.render(scene, camera);
    const px = new Uint8Array(size[0] * size[1] * 4);
    renderer.readRenderTargetPixels(target, 0, 0, size[0], size[1], px);
    for (const [o, m] of old) {
      (o.material as MeshStandardMaterial).dispose();
      o.material = m;
    }
    return px;
  };
  const drawn = pass(false);
  const kept = pass(true);
  renderer.setRenderTarget(null);
  renderer.shadowMap.autoUpdate = shadows;
  scene.background = background;
  scene.environment = environment;
  for (const [o, v] of seen) o.visible = v;
  target.dispose();
  let n = 0;
  let a = 0;
  let b = 0;
  let most = 0;
  for (let i = 0; i < drawn.length; i += 4) {
    a += drawn[i]!;
    b += kept[i]!;
    most = Math.max(most, drawn[i]!);
    if (kept[i]! > 0) n++;
  }
  const r = (v: number) => Math.round(v * 100) / 100;
  return { covered: Math.round((n / (size[0] * size[1])) * 1e4) / 1e4, drawn: r(a / Math.max(1, n)), kept: r(b / Math.max(1, n)), most };
}
