/**
 * Takes the running game apart into the layers a picture is made of. Loaded INTO the game page, so it draws the actual
 * scene with the actual camera: nothing about the campus is rebuilt here, and nothing in src/ is changed.
 *
 *   const passes = await import('/labs/making-of/passes.ts');   // on a dev server, after window.__ready
 *   await passes.show('normals');                               // the current view, one layer
 *   await passes.show('final');                                 // the game again
 *
 * It uses `window.__game` (documented as stable in src/app/README.md), holds the game's frame loop, swaps every
 * material for a copy whose last shader line writes something else, draws once and puts the originals back.
 * 'final' is never drawn here: the game's own loop runs again and draws it, with whatever effects it has by then.
 *
 *   final      the picture as the game draws it
 *   light      every surface the same pale clay, so only light, shadow and haze are left
 *   color      the flat colors and textures with no light on them
 *   normals    which way each surface faces: red east, green up, blue south
 *   depth      distance from the camera: near is white, far is black, sky is black
 *   wireframe  the triangles, hidden ones removed
 *   footprint  only the map: building outlines on the ground, before anything is built
 */
import earcut from 'earcut';
import {
  AmbientLight, BufferAttribute, BufferGeometry, Color, DoubleSide, FloatType, Group, type Material, Mesh, MeshBasicMaterial,
  MeshStandardMaterial, type Object3D, Scene, WebGLRenderTarget, type WebGLRenderer,
} from 'three';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js';
import type { BuildingEntry, GameContext, XZ } from '../../shared/types';

export const PASSES = ['final', 'light', 'color', 'normals', 'depth', 'wireframe', 'footprint'] as const;
export type Pass = (typeof PASSES)[number];

export interface PassReport {
  pass: Pass;
  /** Things this pass can't draw because they use a hand-written shader. */
  hidden: string[];
  triangles: number;
  calls: number;
  /** Depth pass: the distances shown as white and as black, in meters. */
  range?: [number, number];
}

const BACKDROP = 0x06080c;
type Shader = Parameters<Material['onBeforeCompile']>[0];
type Patch = (shader: Shader) => void;

function context(): GameContext {
  const g = (window as unknown as { __game?: { ctx: GameContext } }).__game;
  if (!g?.ctx) throw new Error('window.__game is missing: open this inside the game page and wait for window.__ready');
  return g.ctx;
}

const frames = async (n: number): Promise<void> => {
  for (let i = 0; i < n; i++) await new Promise((r) => requestAnimationFrame(r));
};

// ---------- holding the game still ----------

let held: FrameRequestCallback[] | null = null;

/** Hold the game's frame loop: catch its next request for a frame and keep it. */
export async function freeze(): Promise<void> {
  if (held) return;
  const caught: FrameRequestCallback[] = (held = []);
  const native = window.requestAnimationFrame;
  window.requestAnimationFrame = (f) => { caught.push(f); return 0; };
  for (let i = 0; i < 3; i++) await new Promise((r) => native.call(window, r));
  window.requestAnimationFrame = native;
}

/** Let the game run again from where it was held. */
export function resume(): void {
  const waiting = held ?? [];
  held = null;
  for (const f of waiting) requestAnimationFrame(f);
}

// ---------- material copies ----------

const LAST = '#include <dithering_fragment>';
const atEnd = (glsl: string): Patch => (s) => {
  s.fragmentShader = s.fragmentShader.replace(LAST, `${LAST}\n${glsl}`);
};

const COPIES = new Map<string, Material | null>();

/** A copy of `source` with its own patches kept and ours added. Null if it can't be patched. */
function copy(source: Material, name: string, patch: Patch, tweak?: (m: MeshStandardMaterial) => void): Material | null {
  const key = `${source.uuid}|${name}`;
  if (COPIES.has(key)) return COPIES.get(key)!;
  const kind = source as unknown as Record<string, boolean | undefined>;
  let m: MeshStandardMaterial | null = null;
  if (kind.isMeshStandardMaterial || kind.isMeshLambertMaterial || kind.isMeshPhongMaterial || kind.isMeshToonMaterial) {
    const data = source.userData;
    source.userData = {}; // clone() copies it through JSON, which fails on live objects
    try { m = source.clone() as MeshStandardMaterial; } finally { source.userData = data; }
    const own = source.onBeforeCompile;
    const ownKey = source.customProgramCacheKey();
    m.onBeforeCompile = (shader, renderer) => { own.call(source, shader, renderer); patch(shader); };
    m.customProgramCacheKey = () => `${ownKey}|making-of:${name}`;
  } else if (kind.isMeshBasicMaterial) {
    const b = source as MeshBasicMaterial;
    m = new MeshStandardMaterial({ color: b.color, map: b.map, alphaMap: b.alphaMap, alphaTest: b.alphaTest, side: b.side, vertexColors: b.vertexColors });
    m.onBeforeCompile = patch;
    m.customProgramCacheKey = () => `making-of:${name}`;
  }
  if (m) tweak?.(m);
  COPIES.set(key, m);
  return m;
}

const solid = (m: MeshStandardMaterial) => {
  m.transparent = false;
  m.opacity = 1;
  m.depthWrite = true;
  if ('transmission' in m) (m as unknown as { transmission: number }).transmission = 0;
};

/** Draw `scene` with every material swapped by `swap`, then put everything back. Returns the names of what it left out. */
function drawSwapped(renderer: WebGLRenderer, scene: Scene, ctx: GameContext, swap: (m: Material) => Material | null, keepShaders = false): string[] {
  const undo: (() => void)[] = [];
  const hidden = new Set<string>();
  const hide = (o: Object3D) => {
    if (!o.visible) return;
    o.visible = false;
    undo.push(() => { o.visible = true; });
    hidden.add(o.name || o.type);
  };
  scene.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) {
      if (((o as unknown as Record<string, boolean>).isPoints || (o as unknown as Record<string, boolean>).isLine || (o as unknown as Record<string, boolean>).isSprite) && !keepShaders) hide(o);
      return;
    }
    const before = mesh.material;
    const list = Array.isArray(before) ? before : [before];
    const after = list.map(swap);
    if (after.some((m) => m === null)) {
      if (!keepShaders) hide(o);
      return;
    }
    mesh.material = Array.isArray(before) ? (after as Material[]) : after[0]!;
    undo.push(() => { mesh.material = before; });
  });
  try {
    renderer.render(scene, ctx.camera);
  } finally {
    for (const f of undo) f();
  }
  return [...hidden];
}

// ---------- the map alone ----------

function mapScene(ctx: GameContext): Scene {
  const scene = new Scene();
  const lift = 0.15;
  const group = (list: BuildingEntry[], line: number, fill: number, width: number, order: number): Group => {
    const g = new Group();
    const seg: number[] = [], pos: number[] = [], idx: number[] = [];
    const at = (p: XZ): [number, number, number] => [p[0], ctx.groundAt(p[0], p[1]) + lift, p[1]];
    for (const b of list) {
      for (const poly of b.footprint) {
        const rings = [poly.outer, ...(poly.holes ?? [])];
        for (const r of rings) for (let i = 0; i < r.length; i++) seg.push(...at(r[i]!), ...at(r[(i + 1) % r.length]!));
        const flat = rings.flat(), starts: number[] = [];
        for (let i = 1, n = 0; i < rings.length; i++) starts.push((n += rings[i - 1]!.length));
        const base = pos.length / 3;
        for (const p of flat) pos.push(...at(p));
        for (const t of earcut(flat.flat(), starts.length ? starts : undefined, 2)) idx.push(base + t);
      }
    }
    const geo = new BufferGeometry();
    geo.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
    geo.setIndex(idx);
    const area = new Mesh(geo, new MeshBasicMaterial({ color: fill, side: DoubleSide, toneMapped: false, depthTest: false }));
    area.renderOrder = order;
    const lines = new LineSegments2(new LineSegmentsGeometry().setPositions(seg), new LineMaterial({ color: line, linewidth: width, toneMapped: false, depthTest: false }));
    lines.renderOrder = order + 1;
    g.add(area, lines);
    return g;
  };
  scene.background = new Color(BACKDROP);
  scene.add(new AmbientLight(0xffffff, 1));
  scene.add(group(ctx.manifest.buildings.filter((b) => !b.campus), 0x2f4152, 0x0b1017, 1.2, 0));
  scene.add(group(ctx.manifest.buildings.filter((b) => b.campus), 0x7fd6e8, 0x12303b, 2.4, 2));
  return scene;
}

// ---------- passes ----------

/** Nearest and farthest distance in view, from a small rendering, ignoring the most extreme 1%. */
function depthRange(renderer: WebGLRenderer, scene: Scene, ctx: GameContext): [number, number] {
  const w = 480, h = 270;
  const rt = new WebGLRenderTarget(w, h, { type: FloatType });
  renderer.setRenderTarget(rt);
  renderer.setClearColor(0x000000, 0);
  drawSwapped(renderer, scene, ctx, (m) => copy(m, 'meters', atEnd('gl_FragColor = vec4( vViewPosition.z, 0.0, 0.0, 1.0 );'), solid));
  const px = new Float32Array(w * h * 4);
  renderer.readRenderTargetPixels(rt, 0, 0, w, h, px);
  renderer.setRenderTarget(null);
  rt.dispose();
  const d: number[] = [];
  for (let i = 0; i < px.length; i += 4) if (px[i]! > 0.01) d.push(px[i]!);
  if (d.length < 100) return [1, 1000];
  d.sort((a, b) => a - b);
  const near = d[Math.floor(d.length * 0.01)]!, far = d[Math.floor(d.length * 0.99)]!;
  return [near, Math.max(far, near * 1.05)];
}

/** Let the game move to wherever it was told to look, hold it there, and draw one layer of what it sees. */
export async function show(pass: Pass): Promise<PassReport> {
  if (!PASSES.includes(pass)) throw new Error(`unknown pass "${pass}": ${PASSES.join(', ')}`);
  const ctx = context();
  const { renderer, scene } = ctx;
  const report: PassReport = { pass, hidden: [], triangles: 0, calls: 0 };
  resume();
  await frames(4);
  if (pass === 'final') {
    report.calls = renderer.info.render.calls;
    report.triangles = renderer.info.render.triangles;
    return report;
  }
  await freeze();
  const saved = { fog: scene.fog, background: scene.background, clear: renderer.getClearColor(new Color()), alpha: renderer.getClearAlpha(), autoClear: renderer.autoClear };
  renderer.info.reset();
  try {
    if (pass === 'light') {
      const clay: Patch = (s) => {
        s.fragmentShader = s.fragmentShader
          .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = vec3( 0.62, 0.61, 0.59 );')
          .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = 0.95;')
          .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor = 0.0;');
      };
      report.hidden = drawSwapped(renderer, scene, ctx, (m) => copy(m, 'clay', clay, solid), true);
    } else if (pass === 'footprint') {
      renderer.render(mapScene(ctx), ctx.camera);
    } else {
      scene.fog = null;
      scene.background = null;
      if (pass === 'color') {
        renderer.setClearColor(BACKDROP, 1);
        report.hidden = drawSwapped(renderer, scene, ctx, (m) => copy(m, 'color', atEnd('gl_FragColor = linearToOutputTexel( vec4( diffuseColor.rgb, 1.0 ) );'), solid));
      } else if (pass === 'normals') {
        renderer.setClearColor(BACKDROP, 1);
        const world = 'gl_FragColor = vec4( normalize( ( vec4( normal, 0.0 ) * viewMatrix ).xyz ) * 0.5 + 0.5, 1.0 );';
        report.hidden = drawSwapped(renderer, scene, ctx, (m) => copy(m, 'normals', atEnd(world), solid));
      } else if (pass === 'depth') {
        const [near, far] = depthRange(renderer, scene, ctx);
        report.range = [Math.round(near * 10) / 10, Math.round(far * 10) / 10];
        renderer.setClearColor(0x000000, 1);
        // Equal steps of gray for equal ratios of distance, or the far half of the campus would be one shade.
        const gray = `float t = clamp( log( vViewPosition.z / ${near.toFixed(3)} ) / log( ${(far / near).toFixed(5)} ), 0.0, 1.0 );\ngl_FragColor = vec4( vec3( mix( 1.0, 0.045, t ) ), 1.0 );`;
        report.hidden = drawSwapped(renderer, scene, ctx, (m) => copy(m, `depth:${near.toFixed(2)}:${far.toFixed(2)}`, atEnd(gray), solid));
      } else {
        // First the scene in black, pushed back a hair, to hide the lines behind it. Then the triangles as lines.
        renderer.setClearColor(BACKDROP, 1);
        const black = `gl_FragColor = vec4( ${new Color(BACKDROP).convertLinearToSRGB().toArray().map((v) => v.toFixed(4)).join(', ')}, 1.0 );`;
        report.hidden = drawSwapped(renderer, scene, ctx, (m) => copy(m, 'black', atEnd(black), (c) => { solid(c); c.polygonOffset = true; c.polygonOffsetFactor = 1; c.polygonOffsetUnits = 1; }));
        renderer.autoClear = false;
        const line = 'float fade = 1.0 / ( 1.0 + vViewPosition.z * 0.0035 );\ngl_FragColor = linearToOutputTexel( vec4( mix( vec3( 0.16, 0.62, 0.78 ), diffuseColor.rgb, 0.45 ) * ( 0.25 + 1.1 * fade ), 1.0 ) );';
        renderer.info.reset();
        drawSwapped(renderer, scene, ctx, (m) => copy(m, 'wire', atEnd(line), (c) => { solid(c); c.wireframe = true; }));
      }
    }
    report.calls = renderer.info.render.calls;
    report.triangles = renderer.info.render.triangles;
  } finally {
    scene.fog = saved.fog;
    scene.background = saved.background;
    renderer.setClearColor(saved.clear, saved.alpha);
    renderer.autoClear = saved.autoClear;
  }
  await frames(2);
  return report;
}

// A built page can't import a module by its source path, so it is on the window too.
(window as unknown as { __passes: unknown }).__passes = { PASSES, show, freeze, resume };
