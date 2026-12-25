/**
 * The sun's shadow map: four squares in one 2 x 2 atlas, each about three times coarser and three times wider than the
 * one before. The two near ones are drawn every frame; the two far ones only when the player has moved on, the sun has
 * moved, or a moment has passed, because buildings and trees stand still.
 *
 * Each square covers a ball around the player's view that does not change when the camera turns, and moves in whole
 * texels, so edges do not crawl. three's shadow renderer does the drawing; this class only tells it which tiles to
 * draw and with which cameras. The lookup is in chunks.ts.
 */
import {
  DepthFormat, DepthTexture, DoubleSide, FrontSide, type Frustum, LessEqualCompare, LightShadow, LinearFilter, type Material, type Matrix4, type Mesh, NearestFilter, type Object3D, OrthographicCamera, type PerspectiveCamera,
  RedFormat, UnsignedShortType, Vector3, Vector4, WebGLRenderTarget, Frustum as FrustumClass, Matrix4 as Matrix4Class,
} from 'three';
import { MAX_CASCADES, U, lcU, setU } from './uniforms';

export interface ShadowOptions {
  /** Pixels per tile side. The atlas is twice that. */
  tile: number;
  /** Meters from the camera that each cascade has to cover, near to far. */
  reach: number[];
  /** Cascades drawn every frame; the rest are cached. */
  live: number;
  /** Frames between refreshes of the cached cascades while nothing has changed. */
  refresh: number;
}

/** The tallest thing that can throw a shadow, above the ground, m. */
const TALLEST = 92;

const right = new Vector3();
const upAxis = new Vector3();
const center = new Vector3();
const forward = new Vector3();
const eye = new Vector3();

export class SunShadow extends LightShadow<OrthographicCamera> {
  /** three's shadow renderer treats it like any other shadow without this flag; kept for debugging tools. */
  readonly isSunShadow = true;
  private readonly cameras: OrthographicCamera[] = [];
  private readonly frusta: Frustum[] = [];
  private readonly toAtlas: Matrix4[] = [];
  private readonly tiles: Vector4[] = [];
  private readonly held: { x: number; y: number; z: number; age: number }[] = [];
  private active: number[] = [];
  private forceAll = true;
  /** Unit vector to the light. */
  readonly toLight = new Vector3(0, 1, 0);
  private readonly drawnLight: Vector3[] = [];
  /** Tiles drawn in the last frame. */
  drawn = 0;

  constructor(readonly options: ShadowOptions) {
    super(new OrthographicCamera(-1, 1, 1, -1, 0, 1000));
    const { tile } = options;
    this.mapSize.set(tile, tile);
    (this as unknown as { _frameExtents: { set(x: number, y: number): void } })._frameExtents.set(2, 2);
    for (let i = 0; i < MAX_CASCADES; i++) {
      this.cameras.push(new OrthographicCamera(-1, 1, 1, -1, 0, 1000));
      this.frusta.push(new FrustumClass());
      this.toAtlas.push(new Matrix4Class());
      this.tiles.push(new Vector4(i % 2, i >> 1, 1, 1));
      this.held.push({ x: Number.NaN, y: 0, z: 0, age: 0 });
      this.drawnLight.push(new Vector3());
    }
    // Made here instead of by the renderer: one byte of color per pixel (nothing reads it) and 16-bit depth. Over the
    // 600 m or so that a tile spans, that is a step of 1 cm.
    const map = new WebGLRenderTarget(tile * 2, tile * 2, { format: RedFormat, minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false });
    map.texture.name = 'light:shadow-color-unused';
    const depth = new DepthTexture(tile * 2, tile * 2, UnsignedShortType);
    depth.name = 'light:shadow-atlas';
    depth.format = DepthFormat;
    depth.compareFunction = LessEqualCompare;
    depth.minFilter = depth.magFilter = LinearFilter;
    map.depthTexture = depth;
    map.scissorTest = true; // clears only the tiles that are about to be drawn
    this.autoUpdate = false; // drawn once after each prepare(), not once per render() call
    this.map = map as unknown as LightShadow['map'];
  }

  get bytes(): number {
    return (this.options.tile * 2) ** 2 * 3;
  }

  /** Redraw everything next frame: the scene changed, or the player jumped. */
  invalidate(): void {
    this.forceAll = true;
  }

  // ---------- what three's shadow renderer asks for ----------

  override getViewportCount(): number {
    return this.active.length;
  }
  override getViewport(face: number): Vector4 {
    return this.tiles[this.active[face] ?? 0]!;
  }
  override getCamera(face = 0): OrthographicCamera {
    return this.cameras[this.active[face] ?? 0]!;
  }
  override getFrustum(face = 0): Frustum {
    return this.frusta[this.active[face] ?? 0]!;
  }

  /** Everything is set in prepare(): the renderer asks for the number of tiles before it calls this. */
  override updateMatrices(): void {}

  /** Before each frame: decide which tiles to redraw and aim their cameras. The renderer draws them once. */
  prepare(camera: PerspectiveCamera): void {
    this.active = this.plan(camera);
    this.drawn = this.active.length;
    const { tile } = this.options;
    const top = this.active.some((i) => i > 1);
    (this.map as unknown as WebGLRenderTarget).scissor.set(0, 0, tile * 2, tile * (top ? 2 : 1));
    for (const i of this.active) this.fit(i, camera);
    this.needsUpdate = this.active.length > 0;
  }

  private plan(camera: PerspectiveCamera): number[] {
    const { reach, live, refresh } = this.options;
    const list: number[] = [];
    const count = Math.min(reach.length, MAX_CASCADES);
    let far = this.forceAll;
    for (let i = live; i < count; i++) {
      const h = this.held[i]!;
      h.age++;
      this.centerOf(i, camera);
      // A cached tile is drawn a bit wider than needed; it stays good until the player has used up that margin.
      const moved = Math.hypot(center.x - h.x, center.y - h.y, center.z - h.z);
      if (!(moved < reach[i]! * 0.12) || h.age > refresh || this.drawnLight[i]!.angleTo(this.toLight) > 0.0012) far = true;
    }
    for (let i = 0; i < count; i++) if (i < live || far) list.push(i);
    this.forceAll = false;
    return list;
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
    return radius;
  }

  private fit(i: number, camera: PerspectiveCamera): void {
    const { tile, live } = this.options;
    const cached = i >= live;
    const radius = this.centerOf(i, camera) * (cached ? 1.0 : 0.93);
    const held = this.held[i]!;
    held.x = center.x;
    held.y = center.y;
    held.z = center.z;
    held.age = 0;
    this.drawnLight[i]!.copy(this.toLight);

    // Axes of the light's view, tied to the world so they do not turn with the camera.
    const l = this.toLight;
    upAxis.set(0, 1, 0);
    if (Math.abs(l.y) > 0.98) upAxis.set(0, 0, -1);
    right.crossVectors(upAxis, l).normalize();
    upAxis.crossVectors(l, right);

    // Move in whole texels.
    const texel = (2 * radius) / tile;
    const a = Math.round(center.dot(right) / texel) * texel;
    const b = Math.round(center.dot(upAxis) / texel) * texel;
    const c = center.dot(l);
    center.set(0, 0, 0).addScaledVector(right, a).addScaledVector(upAxis, b).addScaledVector(l, c);

    // Back far enough to catch the tallest tower whose shadow reaches this ball.
    const back = radius + Math.min(TALLEST / Math.max(0.12, l.y), 420);
    const cam = this.cameras[i]!;
    cam.left = cam.bottom = -radius;
    cam.right = cam.top = radius;
    cam.near = 0;
    cam.far = back + radius + 6;
    cam.updateProjectionMatrix();
    eye.copy(center).addScaledVector(l, back);
    cam.position.copy(eye);
    cam.up.copy(upAxis);
    cam.lookAt(center);
    cam.updateMatrixWorld();

    const tileRect = this.tiles[i]!;
    (this as unknown as { _updateMatrix(c: OrthographicCamera, m: Matrix4, f: Frustum, v: Vector4): void })._updateMatrix(cam, this.toAtlas[i]!, this.frusta[i]!, tileRect);

    const e = this.toAtlas[i]!.elements;
    const slot = U.CASCADES + i * 4;
    // A small push toward the light on top of the push along the surface, in meters.
    const bias = (0.012 + 0.3 * texel) / cam.far;
    setU(slot, e[0]!, e[4]!, e[8]!, e[12]!);
    setU(slot + 1, e[1]!, e[5]!, e[9]!, e[13]!);
    setU(slot + 2, e[2]!, e[6]!, e[10]!, e[14]! - bias);
    // Smallest filter radius in texels: tight where a texel is 2 cm, wide enough to hide the grid where it is 60.
    setU(slot + 3, texel, tileRect.x / 2, tileRect.y / 2, texel < 0.1 ? 0.8 : 1.3);
  }

  /** Meters per texel of each cascade, for the tests and the cost table. */
  texels(): number[] {
    return this.options.reach.map((_, i) => lcU[(U.CASCADES + i * 4 + 3) * 4]!);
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
