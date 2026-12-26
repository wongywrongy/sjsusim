/**
 * The sun's shadow map: four squares in one 2 x 2 atlas, each about three times coarser and three times wider than the
 * one before.
 *
 * Buildings, trees, lamps and parked cars stand still, so they are drawn once and kept, in a second texture nobody looks at
 * (`still`). Every frame that layer is copied into the atlas the materials read, and only what moves (people, the player,
 * the bike: MOVERS) is drawn on top. A square of the still layer is drawn again when the player has used up most of its
 * margin, when the sun has moved, when a model has come or gone, and every two seconds in case something else has changed.
 * One square at a time, about UNIT triangles per frame, into a spare square that takes the old one's place when complete.
 *
 * Each square covers a ball around the player's view and moves in whole texels, so edges do not crawl. The shader uses only
 * the part of it that lies around where the ball is right now (`U.WINDOWS`), so a square may stay behind without a jump in
 * the picture when it catches up.
 *
 * three's shadow renderer does the drawing. It asks for one view after another, and this class answers with a batch for the
 * still layer or with a square of the atlas, sets the target for it and puts only what belongs there into the scene's list
 * of children until the last view is drawn. The picture itself has made its own list by then.
 */
import {
  DepthFormat, DepthTexture, DoubleSide, FrontSide, type Frustum, LessEqualCompare, LightShadow, LinearFilter, type Material, type Matrix4, type Mesh, NearestFilter, type Object3D, OrthographicCamera, type PerspectiveCamera,
  RedFormat, type Scene, UnsignedShortType, Vector3, Vector4, type WebGLRenderer, WebGLRenderTarget, Frustum as FrustumClass, Matrix4 as Matrix4Class,
} from 'three';
import { casters } from '../stream/shadow';
import { MAX_CASCADES, U, lcU, setU } from './uniforms';

export interface ShadowOptions {
  /** Pixels per tile side. The atlas is twice that. */
  tile: number;
  /** Meters from the camera that each cascade has to cover, near to far. */
  reach: number[];
  /** The near cascades, a bit tighter than the others: people's shadows are drawn into them every frame. */
  live: number;
  /** Frames between refreshes of the still layer while nothing has changed. */
  refresh: number;
}

/** The tallest thing that can throw a shadow, above the ground, m. */
const TALLEST = 92;
/** Scene children whose shadows are drawn every frame. Everything else is taken to stand still. */
const MOVERS = /^(people|ride)\b/;
/** Share of its reach that a cascade is wider than it needs to be: how far the player can go before it is drawn again. */
const MARGIN = 0.12;
/** It is asked for when this much of the margin is used up, so that it is ready in time. */
const EARLY = 0.45;
/** Triangles and draw calls of the still layer that one frame takes on, give or take a batch. */
const UNIT = 70_000;
const UNIT_DRAWS = 40;
/**
 * After a fast turn, a square that no longer covers what it should is drawn in one go, the most urgent first, up to this
 * many triangles and draw calls in all: with the picture itself that stays inside the budget of a frame.
 */
const HURRY = 550_000;
const HURRY_DRAWS = 170;
/** A new square lies ahead by as far as the view moves in this many frames, but not beyond this share of its margin. */
const LEAD = 10;
const LEAD_MOST = 0.4;
/** The budget is looked at after so many meshes. */
const BATCH = 6;
/** Most batches in a frame: views that turn out not to be needed cost next to nothing. */
const BATCHES = 16;
/** The sun has moved when it stands this far from where it stood, radians. */
const SUN_STEP = 0.0012;
/** People further away than this throw no shadow anyone could see; every second frame is enough beyond the near cascades. */
const PEOPLE_UP_TO = 120;

const right = new Vector3();
const upAxis = new Vector3();
const center = new Vector3();
const forward = new Vector3();
const eye = new Vector3();

/** One view from the sun: where a square lay when its still layer was drawn. */
interface Place {
  camera: OrthographicCamera;
  frustum: Frustum;
  toAtlas: Matrix4;
  /** Unit vector to the light at that time, and the axes that go with it. */
  light: Vector3;
  right: Vector3;
  up: Vector3;
  /** Middle of the ball. */
  x: number;
  y: number;
  z: number;
  radius: number;
  texel: number;
}

interface Cascade {
  /** What the materials read. */
  shown: Place;
  /** Being drawn. */
  next: Place;
  /** Which square of the still layer holds it. */
  slot: number;
  age: number;
  /** Something that throws a shadow has changed since `next` was begun. */
  stale: boolean;
  /** What its still layer cost the last time. */
  triangles: number;
  draws: number;
  /** Where the middle of its ball was in the last frame, and how far it has moved since the one before. */
  was: Vector3;
  moved: Vector3;
}

/** A square of the still layer on its way. */
interface Job {
  cascade: number;
  items: Object3D[];
  /** Where the camera was when the list was made. */
  eye: { x: number; y: number; z: number };
  drawn: Set<Object3D>;
  /** Everything has to be there at the end of this frame. */
  all: boolean;
  started: boolean;
  /** Something came or went since the list was made. */
  stale: boolean;
}

/** One view of this frame. */
interface Face {
  cascade: number;
  camera: OrthographicCamera;
  frustum: Frustum;
  /** In squares. */
  rect: Vector4;
  /** For the still layer. */
  job: Job | null;
}

const place = (): Place => ({
  camera: new OrthographicCamera(-1, 1, 1, -1, 0, 1000), frustum: new FrustumClass(), toAtlas: new Matrix4Class(), light: new Vector3(), right: new Vector3(), up: new Vector3(), x: Number.NaN, y: 0, z: 0, radius: 1, texel: 1,
});

export class SunShadow extends LightShadow<OrthographicCamera> {
  /** three's shadow renderer treats it like any other shadow without this flag; kept for debugging tools. */
  readonly isSunShadow = true;
  /** The still layer. */
  private readonly still: WebGLRenderTarget;
  private readonly cascades: Cascade[] = [];
  private readonly tiles: Vector4[] = [];
  /** Squares of the still layer: one per cascade and one to draw into. */
  private readonly slots: Vector4[] = [];
  private spare = MAX_CASCADES;
  private job: Job | null = null;
  private faces: Face[] = [];
  private forceAll = true;
  private frame = 0;
  /** The scene's own list while another one is in its place. */
  private children: Object3D[] | null = null;
  private movers: Object3D[] = [];
  /** What the renderer had counted when this frame's shadows began. */
  private before = { triangles: 0, calls: 0 };
  private counting: { cascade: Cascade; triangles: number; draws: number } | null = null;
  /** Unit vector to the light. */
  readonly toLight = new Vector3(0, 1, 0);
  /** Squares drawn in the last frame, and batches of the still layer. */
  drawn = 0;
  drawnStill = 0;

  constructor(readonly options: ShadowOptions, private readonly renderer: WebGLRenderer, private readonly scene: Scene) {
    super(new OrthographicCamera(-1, 1, 1, -1, 0, 1000));
    const { tile } = options;
    this.mapSize.set(tile, tile);
    (this as unknown as { _frameExtents: { set(x: number, y: number): void } })._frameExtents.set(2, 2);
    for (let i = 0; i < MAX_CASCADES; i++) {
      this.cascades.push({ shown: place(), next: place(), slot: i, age: 0, stale: true, triangles: 0, draws: 0, was: new Vector3(), moved: new Vector3() });
      this.tiles.push(new Vector4(i % 2, i >> 1, 1, 1));
    }
    for (let i = 0; i <= MAX_CASCADES; i++) this.slots.push(new Vector4(i % 3, Math.floor(i / 3), 1, 1));
    this.autoUpdate = false; // drawn once after each prepare(), not once per render() call
    this.map = this.target('atlas', 2, true) as unknown as LightShadow['map'];
    this.still = this.target('still', 3, false);
    // three sets this to false right after the last view: the only sign that it is done.
    let wanted = false;
    Object.defineProperty(this, 'needsUpdate', {
      get: () => wanted,
      set: (v: boolean) => {
        wanted = v;
        if (!v) this.finish();
      },
    });
  }

  /** Made here instead of by the renderer: one byte of color per pixel (nothing reads it) and 16-bit depth. Over the
   * 600 m or so that a tile spans, that is a step of 1 cm. */
  private target(name: string, across: number, compare: boolean): WebGLRenderTarget {
    const { tile } = this.options;
    const map = new WebGLRenderTarget(tile * across, tile * 2, { format: RedFormat, minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false });
    map.texture.name = 'light:shadow-color-unused';
    const depth = new DepthTexture(tile * across, tile * 2, UnsignedShortType);
    depth.name = `light:shadow-${name}`;
    depth.format = DepthFormat;
    if (compare) depth.compareFunction = LessEqualCompare;
    depth.minFilter = depth.magFilter = compare ? LinearFilter : NearestFilter;
    map.depthTexture = depth;
    map.scissorTest = true; // clears and copies only the part that is about to be drawn
    map.scissor.set(0, 0, 0, 0);
    // On the graphics card now: another system may draw a warm-up frame before the first shadow has been drawn.
    this.renderer.initRenderTarget(map);
    return map;
  }

  get bytes(): number {
    return this.options.tile ** 2 * 3 * (4 + 6);
  }

  /** The player jumped, or the hour did: draw everything at once, in the next frame. */
  invalidate(): void {
    this.forceAll = true;
  }

  /** Something that throws a shadow came, went or changed. The still layer is drawn again, a piece per frame. */
  changed(): void {
    for (const c of this.cascades) c.stale = true;
    if (this.job) this.job.stale = true;
  }

  // ---------- what three's shadow renderer asks for, in this order, for each view ----------

  override getViewportCount(): number {
    return this.faces.length;
  }
  override getCamera(face = 0): OrthographicCamera {
    return this.faces[face]?.camera ?? this.camera;
  }
  override getViewport(face: number): Vector4 {
    const f = this.faces[face]!;
    this.begin(f);
    return f.rect;
  }
  override getFrustum(face = 0): Frustum {
    return this.faces[face]?.frustum ?? this.cascades[0]!.shown.frustum;
  }
  /** Everything is set in prepare(): the renderer asks for the number of views before it calls this. */
  override updateMatrices(): void {}

  /** Set the target, clear or copy, and put what belongs in this view into the scene. */
  private begin(f: Face): void {
    const { renderer, scene } = this;
    const { tile } = this.options;
    if (!this.children) {
      this.children = scene.children;
      const { triangles, calls } = renderer.info.render;
      this.before = { triangles, calls };
    }
    this.count();
    casters.texel = (f.camera.right - f.camera.left) / tile;
    const [x, y] = [f.rect.x * tile, f.rect.y * tile];
    if (f.job) {
      casters.eye = f.job.eye;
      scene.children = this.batch(f.job);
      if (scene.children.length === 0 && f.job.started) return;
      this.still.scissor.set(x, y, tile, tile);
      renderer.setRenderTarget(this.still);
      const c = this.cascades[f.cascade]!;
      if (!f.job.started) {
        renderer.clear();
        c.triangles = c.draws = 0;
      }
      const { triangles, calls } = renderer.info.render;
      this.counting = { cascade: c, triangles, draws: calls };
      f.job.started = true;
      this.drawnStill++;
      return;
    }
    const map = this.map as unknown as WebGLRenderTarget;
    map.scissor.set(x, y, tile, tile);
    renderer.setRenderTarget(map);
    const gl = renderer.getContext() as WebGL2RenderingContext;
    const from = (renderer.properties.get(this.still) as { __webglFramebuffer?: WebGLFramebuffer }).__webglFramebuffer;
    if (from) {
      const slot = this.slots[this.cascades[f.cascade]!.slot]!;
      const [sx, sy] = [slot.x * tile, slot.y * tile];
      renderer.state.bindFramebuffer(gl.READ_FRAMEBUFFER, from);
      gl.blitFramebuffer(sx, sy, sx + tile, sy + tile, x, y, x + tile, y + tile, gl.DEPTH_BUFFER_BIT, gl.NEAREST);
    }
    scene.children = this.movers;
    this.drawn++;
  }

  private count(): void {
    const k = this.counting;
    if (!k) return;
    const { triangles, calls } = this.renderer.info.render;
    k.cascade.triangles += triangles - k.triangles;
    k.cascade.draws += calls - k.draws;
    this.counting = null;
  }

  /** The next few meshes of a square; none if this frame has done its share. */
  private batch(job: Job): Object3D[] {
    if (job.all) return job.items.splice(0);
    const { triangles, calls } = this.renderer.info.render;
    if (triangles - this.before.triangles >= UNIT || calls - this.before.calls >= UNIT_DRAWS) return [];
    const out: Object3D[] = [];
    while (out.length < BATCH && job.items.length > 0) {
      const o = job.items.shift()!;
      if (!this.inScene(o)) continue; // it has gone while it was waiting
      out.push(o);
      job.drawn.add(o);
    }
    return out;
  }

  private inScene(object: Object3D): boolean {
    let o: Object3D | null = object;
    while (o && o !== this.scene) {
      if (!o.visible) return false;
      o = o.parent;
    }
    return o !== null;
  }

  /** Everything that stands still and throws a shadow in this view. */
  private castersIn({ frustum, texel }: Place): Object3D[] {
    const out: Object3D[] = [];
    const visit = (o: Object3D): void => {
      if (!o.visible) return;
      if ((o as Mesh).isMesh && o.castShadow) {
        if (!o.frustumCulled || (o as unknown as { intersectsFrustum(f: Frustum): boolean }).intersectsFrustum(frustum)) {
          out.push(o); // and its children with it
          return;
        }
      }
      for (const c of o.children) visit(c);
    };
    casters.listing = true;
    casters.texel = texel;
    for (const c of this.scene.children) if (!MOVERS.test(c.name)) visit(c);
    casters.listing = false;
    return out;
  }

  private finish(): void {
    this.count();
    if (this.children) this.scene.children = this.children;
    this.children = null;
    (this.map as unknown as WebGLRenderTarget | null)?.scissor.set(0, 0, 0, 0); // three clears it before the first view
  }

  // ---------- once per frame ----------

  /** Before each frame: decide what to draw, and aim the cameras. The renderer draws it once. */
  prepare(camera: PerspectiveCamera): void {
    this.finish();
    this.frame++;
    this.drawn = this.drawnStill = 0;
    const count = Math.min(this.options.reach.length, MAX_CASCADES);
    this.faces = [];
    this.movers = this.scene.children.filter((o) => MOVERS.test(o.name));
    const urgent: { i: number; used: number }[] = [];
    for (let i = 0; i < count; i++) {
      const c = this.cascades[i]!;
      const used = this.used(i, camera);
      c.moved.subVectors(center, c.was);
      c.was.copy(center);
      if (this.forceAll) c.moved.set(0, 0, 0);
      if (this.forceAll || used > 1) urgent.push({ i, used });
    }
    const fresh = new Set<number>();
    let triangles = 0;
    let draws = 0;
    urgent.sort((a, b) => b.used - a.used);
    for (const { i } of urgent) {
      const c = this.cascades[i]!;
      triangles += c.triangles;
      draws += c.draws;
      if (!this.forceAll && fresh.size > 0 && (triangles > HURRY || draws > HURRY_DRAWS)) break;
      if (this.job?.cascade === i) this.job = null;
      this.work(this.start(i, camera, true), c.slot, 1);
      this.publish(i);
      fresh.add(i);
    }
    this.forceAll = false;
    if (fresh.size === 0) {
      const { job } = this;
      if (job && job.items.length === 0 && this.complete(job)) {
        const c = this.cascades[job.cascade]!;
        [c.slot, this.spare] = [this.spare, c.slot];
        this.publish(job.cascade);
        fresh.add(job.cascade);
        this.job = null;
      }
      this.job ??= this.nextJob(camera, count);
      if (this.job) this.work(this.job, this.spare, BATCHES);
    }
    for (let i = 0; i < count; i++) {
      const c = this.cascades[i]!;
      c.age++;
      const people = this.options.reach[i]! <= PEOPLE_UP_TO && (i < this.options.live || (this.frame + i) % 2 === 0);
      if (fresh.has(i) || people) this.faces.push({ cascade: i, camera: c.shown.camera, frustum: c.shown.frustum, rect: this.tiles[i]!, job: null });
      this.window(i, camera);
    }
    this.needsUpdate = this.faces.length > 0;
  }

  /** The most urgent square: the one the player is about to leave; after that whatever has been out of date the longest. */
  private nextJob(camera: PerspectiveCamera, count: number): Job | null {
    let best = -1;
    let most = 0;
    for (let i = 0; i < count; i++) {
      const c = this.cascades[i]!;
      const used = this.used(i, camera);
      const asked = c.stale || c.age > this.options.refresh || c.shown.light.angleTo(this.toLight) > SUN_STEP;
      const urgency = used > EARLY ? 1e6 * used : asked ? c.age : 0;
      if (urgency > most) [best, most] = [i, urgency];
    }
    return best < 0 ? null : this.start(best, camera, false);
  }

  private start(i: number, camera: PerspectiveCamera, all: boolean): Job {
    const c = this.cascades[i]!;
    c.stale = false;
    this.aim(i, camera, c.next);
    const { x, y, z } = camera.position;
    casters.eye = { x, y, z };
    return { cascade: i, eye: casters.eye, items: this.castersIn(c.next), drawn: new Set(), all, started: false, stale: false };
  }

  /** While a square was being drawn, a building may have changed its level of detail: what is new is drawn as well. */
  private complete(job: Job): boolean {
    if (!job.started) return false;
    if (!job.stale) return true;
    job.stale = false;
    casters.eye = job.eye;
    job.items = this.castersIn(this.cascades[job.cascade]!.next).filter((o) => !job.drawn.has(o));
    return job.items.length === 0;
  }

  private work(job: Job, slot: number, batches: number): void {
    const { camera, frustum } = this.cascades[job.cascade]!.next;
    for (let k = 0; k < batches; k++) this.faces.push({ cascade: job.cascade, camera, frustum, rect: this.slots[slot]!, job });
  }

  /** Share of a cascade's margin that the player has used up. */
  private used(i: number, camera: PerspectiveCamera): number {
    const { shown } = this.cascades[i]!;
    this.centerOf(i, camera);
    return Math.hypot(center.x - shown.x, center.y - shown.y, center.z - shown.z) / (this.options.reach[i]! * MARGIN);
  }

  /** Middle of the ball a cascade covers. For a wide view the slice up to `f` fits in a ball around the point at f. */
  private centerOf(i: number, camera: PerspectiveCamera): number {
    const f = this.options.reach[i]!;
    const v = Math.tan((camera.fov * Math.PI) / 360);
    const k = v * v * (1 + camera.aspect * camera.aspect);
    // Smallest ball through the camera and the far corners.
    const along = k >= 1 ? f : (f * (1 + k)) / 2;
    const radius = k >= 1 ? f * Math.sqrt(k) : along;
    camera.getWorldDirection(forward);
    center.setFromMatrixPosition(camera.matrixWorld).addScaledVector(forward, along * 0.72);
    return radius * (i < this.options.live ? 0.93 : 1);
  }

  /** Aim a view from the sun at where the player is now. */
  private aim(i: number, camera: PerspectiveCamera, p: Place): void {
    const { tile } = this.options;
    const radius = (p.radius = this.centerOf(i, camera));
    const { moved } = this.cascades[i]!;
    const step = moved.length();
    if (step > 1e-6) center.addScaledVector(moved, Math.min(LEAD, (this.options.reach[i]! * MARGIN * LEAD_MOST) / step));
    p.x = center.x;
    p.y = center.y;
    p.z = center.z;

    // Axes of the light's view, tied to the world so they do not turn with the camera.
    const l = p.light.copy(this.toLight);
    upAxis.set(0, 1, 0);
    if (Math.abs(l.y) > 0.98) upAxis.set(0, 0, -1);
    right.crossVectors(upAxis, l).normalize();
    upAxis.crossVectors(l, right);
    p.right.copy(right);
    p.up.copy(upAxis);

    // Move in whole texels.
    const texel = (p.texel = (2 * radius) / tile);
    const a = Math.round(center.dot(right) / texel) * texel;
    const b = Math.round(center.dot(upAxis) / texel) * texel;
    const c = center.dot(l);
    center.set(0, 0, 0).addScaledVector(right, a).addScaledVector(upAxis, b).addScaledVector(l, c);

    // Back far enough to catch the tallest tower whose shadow reaches this ball.
    const back = radius + Math.min(TALLEST / Math.max(0.12, l.y), 420);
    const cam = p.camera;
    cam.left = cam.bottom = -radius;
    cam.right = cam.top = radius;
    cam.near = 0;
    cam.far = back + radius * (1 + MARGIN) + 6;
    cam.updateProjectionMatrix();
    eye.copy(center).addScaledVector(l, back);
    cam.position.copy(eye);
    cam.up.copy(upAxis);
    cam.lookAt(center);
    cam.updateMatrixWorld();
    (this as unknown as { _updateMatrix(c: OrthographicCamera, m: Matrix4, f: Frustum, v: Vector4): void })._updateMatrix(cam, p.toAtlas, p.frustum, this.tiles[i]!);
  }

  /** The still layer is complete: from this frame on the materials read this square. */
  private publish(i: number): void {
    const c = this.cascades[i]!;
    [c.shown, c.next] = [c.next, c.shown];
    c.age = 0;
    const { toAtlas, texel, camera } = c.shown;
    const e = toAtlas.elements;
    const slot = U.CASCADES + i * 4;
    const tileRect = this.tiles[i]!;
    // A small push toward the light on top of the push along the surface, in meters.
    const bias = (0.012 + 0.3 * texel) / camera.far;
    setU(slot, e[0]!, e[4]!, e[8]!, e[12]!);
    setU(slot + 1, e[1]!, e[5]!, e[9]!, e[13]!);
    setU(slot + 2, e[2]!, e[6]!, e[10]!, e[14]! - bias);
    // Smallest filter radius in texels: tight where a texel is 2 cm, wide enough to hide the grid where it is 60.
    setU(slot + 3, texel, tileRect.x / 2, tileRect.y / 2, texel < 0.1 ? 0.8 : 1.3);
  }

  /** The part of a square that is in use: around where the ball is now, not where it was when the square was drawn. */
  private window(i: number, camera: PerspectiveCamera): void {
    const { shown } = this.cascades[i]!;
    const radius = this.centerOf(i, camera);
    const [dx, dy, dz] = [center.x - shown.x, center.y - shown.y, center.z - shown.z];
    const r = shown.radius;
    setU(U.WINDOWS + i, (dx * shown.right.x + dy * shown.right.y + dz * shown.right.z) / r, (dx * shown.up.x + dy * shown.up.y + dz * shown.up.z) / r, r / (radius - this.options.reach[i]! * MARGIN), 0);
  }

  /** Meters per texel of each cascade, for the tests and the cost table. */
  texels(): number[] {
    return this.options.reach.map((_, i) => lcU[(U.CASCADES + i * 4 + 3) * 4]!);
  }

  override dispose(): void {
    this.finish();
    super.dispose();
    this.still.depthTexture?.dispose();
    this.still.dispose();
  }
}

/**
 * three draws only the back of things into a shadow map. A wall then starts to throw its shadow at its far face, and a
 * thin line of sun creeps in along its foot. With both sides in the map there is no gap; the push toward the sun in
 * chunks.ts keeps surfaces from shading themselves. Only the shadow draw changes, and no triangle is added.
 */
export function closeShadows(root: Object3D): void {
  const fix = (m: Material) => {
    if (m.shadowSide === null && m.side === FrontSide) m.shadowSide = DoubleSide;
  };
  root.traverse((o) => {
    const m = (o as Mesh).castShadow ? (o as Mesh).material : undefined;
    if (Array.isArray(m)) m.forEach(fix);
    else if (m) fix(m);
  });
}
