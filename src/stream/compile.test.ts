import { Group, Mesh, PerspectiveCamera, Scene, type WebGLRenderTarget, type WebGLRenderer } from 'three';
import { describe, expect, it } from 'vitest';
import { Compiler } from './compile';

/** Draws the scene into `into.target`, as src/light/picture.ts does, and notes the target every compile was made for. */
function fake(scene: Scene, into: { target: WebGLRenderTarget | null }, programs = new Map<string, { isReady(): boolean }>()) {
  let now: WebGLRenderTarget | null = null;
  const made: (WebGLRenderTarget | null)[] = [];
  const hidden: boolean[] = [];
  const camera = new PerspectiveCamera();
  const renderer = {
    properties: { get: () => ({ programs }) },
    getRenderTarget: () => now,
    setRenderTarget: (t: WebGLRenderTarget | null) => void (now = t),
    compileAsync: async () => void made.push(now),
    render(s: Scene, c: PerspectiveCamera) {
      hidden.push(!s.visible);
      (s.onBeforeRender as unknown as (...a: unknown[]) => void)(renderer, s, c, into.target);
    },
  };
  return { compiler: new Compiler(renderer as unknown as WebGLRenderer, scene, camera), renderer, camera, made, hidden, target: () => now };
}

describe('compiling ahead of time', () => {
  it('builds for the very target the game draws into, looked up once with nothing in the scene', async () => {
    const scene = new Scene();
    const hook = scene.onBeforeRender;
    const picture = {} as WebGLRenderTarget;
    const f = fake(scene, { target: picture });
    await f.compiler.ahead(new Group());
    await f.compiler.ahead(new Group());
    expect(f.made.map((t) => t === picture)).toEqual([true, true]);
    expect([f.target(), f.hidden, scene.visible]).toEqual([null, [true], true]);
    f.compiler.dispose();
    expect(scene.onBeforeRender).toBe(hook);
  });

  it('waits for both programs of glass that is seen from both sides', async () => {
    let polls = 0;
    const programs = new Map([['back', { isReady: () => ++polls > 3 }], ['front', { isReady: () => true }]]);
    await fake(new Scene(), { target: null }, programs).compiler.ahead(new Mesh());
    expect(polls).toBe(4);
  });

  it('follows when the game draws somewhere else, and ignores what other cameras do', async () => {
    const scene = new Scene();
    const into: { target: WebGLRenderTarget | null } = { target: null };
    const f = fake(scene, into);
    await f.compiler.ahead(new Group());
    const picture = (into.target = {} as WebGLRenderTarget);
    f.renderer.render(scene, new PerspectiveCamera());
    await f.compiler.ahead(new Group());
    f.renderer.render(scene, f.camera);
    await f.compiler.ahead(new Group());
    expect(f.made.map((t) => (t === picture ? 'picture' : t))).toEqual([null, null, 'picture']);
  });
});
