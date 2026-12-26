/**
 * What the corner's puddles mirror: the game drawn once from the water level of each pool, all round, by day and by lamplight.
 * Run by labs/nature/tools/wear-mirror.mjs in the game (dev server, corner on). Rows run from the horizon (bottom) up to TOP degrees,
 * the ground itself is left out, and with it the city's aerial photos that may lie on it. Columns run round the compass; alpha is 0 where there is only sky, which the shader takes from the live sky instead.
 */
import { Color, FloatType, PerspectiveCamera, RGBAFormat, WebGLRenderTarget, type Object3D } from 'three';
import { lcU, U } from '../../src/light/uniforms';

export const TOP = 70;
const FACE = 1024;
const WIDTH = 2048;
const HEIGHT = 256;

export async function shoot(pools: [number, number][], time: number): Promise<{ png: string; exposure: number; ground: number }> {
  const w = window as any;
  w.__stream.levels = false;
  const { ctx } = w.__game;
  const { renderer, scene } = ctx;
  const canvas = document.createElement('canvas');
  canvas.width = WIDTH;
  canvas.height = HEIGHT * pools.length;
  const g2 = canvas.getContext('2d')!;
  const target = new WebGLRenderTarget(FACE, FACE, { type: FloatType, format: RGBAFormat, samples: 4 });
  const exposure = renderer.toneMappingExposure as number;
  let ground = 0;
  for (const [n, [x, z]] of pools.entries()) {
    await w.__view(`pos=${x},${z}&look=350,4&time=${time}`);
    await new Promise((r) => setTimeout(r, 4000));
    ground = lcU[U.GROUND * 4]! * 0.2126 + lcU[U.GROUND * 4 + 1]! * 0.7152 + lcU[U.GROUND * 4 + 2]! * 0.0722;
    const hidden: Object3D[] = [];
    scene.traverse((o: Object3D) => {
      if (o.visible && /^light:(sky|stars|lamp-glow)|^people|crowd|player|cloud|ground|grass|wear/i.test(o.name)) hidden.push(o);
    });
    hidden.forEach((o) => (o.visible = false));
    const back = [scene.background, renderer.getClearAlpha(), renderer.getClearColor(new Color())] as const;
    scene.background = null;
    renderer.setClearColor(0x000000, 0);
    const y = (ctx.groundAt(x, z) as number) + 0.03;
    const faces: Float32Array[] = [];
    // five views of 90 degrees: north, east, south, west, up
    for (const [dx, dy, dz, uz] of [[0, 0, -1, 0], [1, 0, 0, 0], [0, 0, 1, 0], [-1, 0, 0, 0], [0, 1, 0, 1]] as const) {
      const cam = new PerspectiveCamera(90, 1, 0.05, 4000);
      cam.layers.mask = ctx.camera.layers.mask;
      cam.position.set(x, y, z);
      if (uz) cam.up.set(0, 0, 1);
      cam.lookAt(x + dx, y + dy, z + dz);
      cam.updateMatrixWorld();
      renderer.setRenderTarget(target);
      renderer.clear();
      renderer.render(scene, cam);
      const px = new Float32Array(FACE * FACE * 4);
      renderer.readRenderTargetPixels(target, 0, 0, FACE, FACE, px);
      faces.push(px);
      renderer.setRenderTarget(null);
    }
    [scene.background] = back;
    renderer.setClearColor(back[2], back[1]);
    hidden.forEach((o) => (o.visible = true));
    const img = new ImageData(WIDTH, HEIGHT);
    for (let j = 0; j < HEIGHT; j++) {
      const e = (((1 - (j + 0.5) / HEIGHT) ** 1.5 * TOP) * Math.PI) / 180;
      for (let i = 0; i < WIDTH; i++) {
        const a = ((i + 0.5) / WIDTH - 0.5) * 2 * Math.PI; // atan(z, x)
        const d = [Math.cos(e) * Math.cos(a), Math.sin(e), Math.cos(e) * Math.sin(a)] as const;
        const m = Math.max(Math.abs(d[0]), Math.abs(d[2]), d[1]);
        // across to the right and up in the face's picture
        const [f, s, t] = m === d[1] ? [4, d[0], d[2]] : m === -d[2] ? [0, d[0], d[1]] : m === d[0] ? [1, d[2], d[1]] : m === d[2] ? [2, -d[0], d[1]] : [3, -d[2], d[1]];
        const u = Math.min(FACE - 1, Math.max(0, Math.floor((s / m + 1) * 0.5 * FACE)));
        const v = Math.min(FACE - 1, Math.max(0, Math.floor((t / m + 1) * 0.5 * FACE)));
        const k = (v * FACE + u) * 4;
        const c = [0, 1, 2].map((q) => Math.max(0, faces[f]![k + q]!) * exposure);
        const most = 1 + Math.max(...c);
        const o = (j * WIDTH + i) * 4;
        for (let q = 0; q < 3; q++) img.data[o + q] = Math.round(255 * Math.sqrt(Math.min(0.97, c[q]! / most)));
        // the canvas would lose the colour under alpha 0, so alpha travels in the second picture below
        img.data[o + 3] = 255;
        alpha.push(Math.min(1, Math.max(0, faces[f]![k + 3]!)));
      }
    }
    g2.putImageData(img, 0, n * HEIGHT);
  }
  target.dispose();
  const cover = document.createElement('canvas');
  cover.width = WIDTH;
  cover.height = canvas.height;
  const ci = new ImageData(WIDTH, canvas.height);
  alpha.forEach((a, i) => ci.data.set([a * 255, a * 255, a * 255, 255], i * 4));
  cover.getContext('2d')!.putImageData(ci, 0, 0);
  alpha.length = 0;
  return { png: `${canvas.toDataURL('image/png')}|${cover.toDataURL('image/png')}`, exposure, ground };
}
const alpha: number[] = [];
