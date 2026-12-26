/**
 * Nothing is drawn before its shader program is ready.
 *
 * three.js links a program at the first draw that needs it, and the frame waits: 0.3 to 0.6 s each on a slow laptop. The
 * systems that start after the player can walk bring about thirty, often several in one frame. So while something loads,
 * this looks at what is about to be drawn, has new programs built on the side, one more per frame, and leaves out only
 * the meshes that wait for theirs. Materials that were built by somebody else (src/stream compiles its own) pass.
 */
import type { Material, Mesh, Object3D, Scene, WebGLRenderer } from 'three';

type Drawable = Mesh & { isPoints?: boolean; isLine?: boolean; isSprite?: boolean };

export interface GateOptions {
  /** Build the programs of everything in `what`; resolves when they are ready (src/stream/compile.ts). */
  build: (what: Object3D) => Promise<void>;
  /** `ctx.track`: a picture is not finished while something is left out of it. */
  track: (job: Promise<void>) => unknown;
  report?: (message: string, error: unknown) => void;
}

export class Gate {
  private readonly open = new WeakSet<Material>();
  private readonly waiting = new Set<Material>();
  private readonly shut: { mesh: Object3D; mask: number }[] = [];

  constructor(private readonly renderer: Pick<WebGLRenderer, 'properties'>, private readonly scene: Scene, private readonly options: GateOptions) {}

  /** Right before drawing: leave out what is not ready. */
  before(): void {
    let started = false;
    this.scene.traverseVisible((o) => {
      const mesh = o as Drawable;
      if (!mesh.material || !(mesh.isMesh || mesh.isPoints || mesh.isLine || mesh.isSprite)) return;
      let ready = true;
      for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
        if (this.open.has(m)) continue;
        if (!this.waiting.has(m)) {
          if ((this.renderer.properties.get(m) as { programs?: Map<string, unknown> }).programs?.size) {
            this.open.add(m);
            continue;
          }
          if (!started) this.start(mesh, m);
          started = true;
        }
        ready = false;
      }
      if (ready) return;
      this.shut.push({ mesh, mask: mesh.layers.mask });
      mesh.layers.mask = 0; // and not `visible`: that would take its children along
    });
  }

  /** Right after drawing. */
  after(): void {
    for (const { mesh, mask } of this.shut) mesh.layers.mask = mask;
    this.shut.length = 0;
  }

  private start(mesh: Drawable, material: Material): void {
    this.waiting.add(material);
    // Only this mesh, without its children.
    const only = { traverse: (f: (o: Object3D) => void) => f(mesh), traverseVisible: () => {} } as unknown as Object3D;
    const job = this.options
      .build(only)
      .catch((e: unknown) => (this.options.report ?? console.warn)('[app] could not build a program ahead of time:', e))
      .then(() => {
        this.waiting.delete(material);
        this.open.add(material);
      });
    this.options.track(job);
  }
}
