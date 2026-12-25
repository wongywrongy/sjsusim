/**
 * Compile programs before anything is drawn with them.
 *
 * three.js builds a program for the target it will draw into: film curve and color conversion are in it or not, depending
 * on that target. `compileAsync` builds for the target that is set when it is called. The light decides where the game
 * draws (src/light/picture.ts) and may change its mind with the quality level. Compiled for anything else, every program
 * is built a second time at its first draw, and the frame waits for it, up to seconds on a slow machine. So this watches
 * where the scene really goes and compiles for exactly that target.
 */
import type { Material, Mesh, Object3D, PerspectiveCamera, Scene, WebGLRenderTarget, WebGLRenderer } from 'three';

/** What three keeps per material: every program it was ever built with. */
interface Built {
  programs?: Map<string, { isReady(): boolean }>;
}

export class Compiler {
  private readonly renderer: WebGLRenderer;
  private readonly scene: Scene;
  private readonly camera: PerspectiveCamera;
  /** Where the scene was drawn last: null is the canvas, undefined not drawn yet. */
  private target: WebGLRenderTarget | null | undefined;
  private readonly unwatch: () => void;

  constructor(renderer: WebGLRenderer, scene: Scene, camera: PerspectiveCamera) {
    this.renderer = renderer;
    this.scene = scene;
    this.camera = camera;
    const before = scene.onBeforeRender;
    const watch: Scene['onBeforeRender'] = (...args) => {
      before.apply(scene, args);
      if ((args[2] as unknown) === camera) this.target = args[3] as unknown as WebGLRenderTarget | null;
    };
    scene.onBeforeRender = watch;
    this.unwatch = () => {
      if (scene.onBeforeRender === watch) scene.onBeforeRender = before;
    };
  }

  /** Resolves when everything in `what` can be drawn in the scene without waiting for a compiler. */
  async ahead(what: Object3D): Promise<void> {
    const { renderer } = this;
    if (this.target === undefined) this.find();
    const before = renderer.getRenderTarget();
    let job: Promise<unknown>;
    try {
      renderer.setRenderTarget(this.target ?? null);
      job = renderer.compileAsync(what, this.camera, this.scene); // reads the target before it returns
    } finally {
      renderer.setRenderTarget(before);
    }
    await job;
    // three waits for one program per material. Glass seen from both sides has two, and the other one can take a second.
    for (let i = 0; i < 1000 && !this.built(what); i++) await new Promise((done) => setTimeout(done, 10));
  }

  private built(what: Object3D): boolean {
    let all = true;
    what.traverse((o) => {
      for (const m of [(o as Mesh).material ?? []].flat()) for (const p of (this.renderer.properties.get(m) as Built).programs?.values() ?? []) all &&= p.isReady();
    });
    return all;
  }

  /** Draw the scene once with nothing in it, to see where that goes. */
  private find(): void {
    const { scene } = this;
    const { visible } = scene;
    scene.visible = false;
    try {
      this.renderer.render(scene, this.camera);
    } finally {
      scene.visible = visible;
    }
  }

  dispose(): void {
    this.unwatch();
  }
}
