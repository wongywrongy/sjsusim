/**
 * Compile programs before anything is drawn with them.
 *
 * three.js leaves the film curve and the color conversion out of a program that draws into a render target, and
 * `compileAsync` builds for the target that is set when it is called. The game draws into one from medium up
 * (src/light/picture.ts) and straight to the canvas at low. Compiled for the wrong one, every program is built a second
 * time at its first draw, and the frame waits for it.
 */
import { type Object3D, type PerspectiveCamera, type Scene, WebGLRenderTarget, type WebGLRenderer } from 'three';

export class Compiler {
  private readonly renderer: WebGLRenderer;
  private readonly scene: Scene;
  private readonly camera: PerspectiveCamera;
  /** What to compile for: null is the canvas, undefined not looked up yet. */
  private target: WebGLRenderTarget | null | undefined;

  constructor(renderer: WebGLRenderer, scene: Scene, camera: PerspectiveCamera) {
    this.renderer = renderer;
    this.scene = scene;
    this.camera = camera;
  }

  /** Resolves when everything in `what` can be drawn in the scene without waiting for a compiler. */
  async ahead(what: Object3D): Promise<void> {
    const { renderer } = this;
    if (this.target === undefined) this.target = this.find();
    const before = renderer.getRenderTarget();
    let job: Promise<unknown>;
    try {
      renderer.setRenderTarget(this.target);
      job = renderer.compileAsync(what, this.camera, this.scene); // reads the target before it returns
    } finally {
      renderer.setRenderTarget(before);
    }
    await job;
  }

  /** Draw the scene once with nothing in it and see where that goes. Only the kind of target matters, not its size. */
  private find(): WebGLRenderTarget | null {
    const { scene } = this;
    const { visible, onBeforeRender } = scene;
    let through = false;
    scene.onBeforeRender = (...args) => {
      through ||= (args[3] as unknown) !== null;
    };
    scene.visible = false;
    try {
      this.renderer.render(scene, this.camera);
    } finally {
      scene.visible = visible;
      scene.onBeforeRender = onBeforeRender;
    }
    return through ? new WebGLRenderTarget(1, 1, { depthBuffer: false }) : null;
  }

  dispose(): void {
    this.target?.dispose();
  }
}
