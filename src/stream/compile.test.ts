import { Group, PerspectiveCamera, Scene, type WebGLRenderTarget, type WebGLRenderer } from 'three';
import { describe, expect, it } from 'vitest';
import { Compiler } from './compile';

/** Draws the scene into `into`, as src/light/picture.ts does, and notes the target every compile was made for. */
function fake(scene: Scene, into: WebGLRenderTarget | null) {
  let now: WebGLRenderTarget | null = null;
  const made: (WebGLRenderTarget | null)[] = [];
  let drawn = 0;
  const renderer = {
    getRenderTarget: () => now,
    setRenderTarget: (t: WebGLRenderTarget | null) => void (now = t),
    compileAsync: async () => void made.push(now),
    render(s: Scene) {
      drawn++;
      expect(s.visible).toBe(false);
      (s.onBeforeRender as unknown as (...a: unknown[]) => void)(renderer, s, null, into);
    },
  };
  return { compiler: new Compiler(renderer as unknown as WebGLRenderer, scene, new PerspectiveCamera()), made, target: () => now, drawn: () => drawn };
}

describe('compiling ahead of time', () => {
  it('builds for a render target when the game draws into one, and leaves everything as it was', async () => {
    const scene = new Scene();
    const hook = scene.onBeforeRender;
    const f = fake(scene, {} as WebGLRenderTarget);
    await f.compiler.ahead(new Group());
    await f.compiler.ahead(new Group());
    expect(f.made.map((t) => t !== null)).toEqual([true, true]);
    expect([f.target(), f.drawn(), scene.visible, scene.onBeforeRender === hook]).toEqual([null, 1, true, true]);
  });

  it('builds for the canvas when the game draws straight to it', async () => {
    const f = fake(new Scene(), null);
    await f.compiler.ahead(new Group());
    await f.compiler.ahead(new Group());
    expect([f.made, f.drawn()]).toEqual([[null, null], 1]);
  });
});
