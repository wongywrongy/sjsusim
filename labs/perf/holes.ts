/**
 * IS ANY BUILDING MISSING? A check that does not trust the streaming code: it compares the depth of what was drawn with
 * the manifest.
 *
 * Rays go through a grid of pixels. Where a ray passes through a building's footprint, below its roof, something solid
 * must have been drawn no farther away than the back of that footprint. If the picture shows something farther away
 * (or sky) there, the ray went through a hole. A building is missing when most of its rays do.
 */
import { DepthTexture, FloatType, Mesh, NearestFilter, OrthographicCamera, type PerspectiveCamera, PlaneGeometry, Scene, ShaderMaterial, Vector3, WebGLRenderTarget, type WebGLRenderer } from 'three';
import type { BuildingEntry, XZ } from '../../shared/types';

/** One pixel of this size is one ray. */
const W = 192;
const H = 108;

interface Solid {
  id: string;
  rings: XZ[][];
  /** World Y. */
  bottom: number;
  top: number;
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

export interface HoleReport {
  /** Rays that had to hit a building within the radius. */
  rays: number;
  /** Of those, how many went through. */
  through: number;
  /** Buildings with at least MIN_RAYS rays. */
  buildings: number;
  missing: { id: string; distance: number; rays: number; through: number }[];
}

const MIN_RAYS = 6;
/** Meters of building a ray must cross before it counts: grazing a corner or an eave proves nothing. */
const MIN_CROSSING = 1;
/** Meters past the back wall that still count as a hit: walls are not exactly on the footprint. */
const SLACK = 1.5;

function solids(entries: readonly BuildingEntry[]): Solid[] {
  const out: Solid[] = [];
  for (const e of entries) {
    if (e.kind === 'roof' || e.material.style === 'canopy') continue; // open underneath: seeing through it is right
    // With parts, those are the volumes; the low half of a volume is solid whatever its roof does.
    const volumes = e.parts?.length ? e.parts.map((p) => ({ poly: p.footprint, from: p.minHeight, to: p.height })) : e.footprint.map((poly) => ({ poly, from: 0, to: e.height }));
    for (const v of volumes) {
      const xs = v.poly.outer.map((p) => p[0]);
      const zs = v.poly.outer.map((p) => p[1]);
      const lift = Math.min(1, (v.to - v.from) * 0.2);
      out.push({
        id: e.id,
        rings: [v.poly.outer, ...(v.poly.holes ?? [])],
        bottom: e.baseY + v.from + lift,
        top: e.baseY + v.from + (v.to - v.from) * 0.7,
        minX: Math.min(...xs),
        maxX: Math.max(...xs),
        minZ: Math.min(...zs),
        maxZ: Math.max(...zs),
      });
    }
  }
  return out;
}

/** Where a ray is inside a footprint: sorted distances along the ray at which it crosses the outline. */
function crossings(rings: XZ[][], ox: number, oz: number, dx: number, dz: number, out: number[]): void {
  out.length = 0;
  for (const ring of rings) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const ax = ring[j]![0] - ox;
      const az = ring[j]![1] - oz;
      const ex = ring[i]![0] - ring[j]![0];
      const ez = ring[i]![1] - ring[j]![1];
      const det = dx * ez - dz * ex;
      if (Math.abs(det) < 1e-12) continue;
      const t = (ax * ez - az * ex) / det;
      const u = (ax * dz - az * dx) / det;
      if (u >= 0 && u < 1) out.push(t);
    }
  }
  out.sort((a, b) => a - b);
}

export class HoleCheck {
  private readonly solids: Solid[];
  private readonly target = new WebGLRenderTarget(W, H, { minFilter: NearestFilter, magFilter: NearestFilter });
  private readonly out = new WebGLRenderTarget(W, H, { type: FloatType, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false });
  private readonly pixels = new Float32Array(W * H * 4);
  private readonly quad = new Scene();
  private readonly flat = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
  private readonly material: ShaderMaterial;

  constructor(entries: readonly BuildingEntry[]) {
    this.solids = solids(entries);
    this.target.depthTexture = new DepthTexture(W, H, FloatType);
    this.material = new ShaderMaterial({
      uniforms: { depth: { value: this.target.depthTexture } },
      vertexShader: 'void main() { gl_Position = vec4( position.xy, 0.0, 1.0 ); }',
      fragmentShader: 'uniform sampler2D depth; void main() { gl_FragColor = vec4( texelFetch( depth, ivec2( gl_FragCoord.xy ), 0 ).r ); }',
      depthTest: false,
      depthWrite: false,
      toneMapped: false,
    });
    const mesh = new Mesh(new PlaneGeometry(2, 2), this.material);
    mesh.frustumCulled = false;
    this.quad.add(mesh);
  }

  /** Draws the scene once more, small, with the real materials (fades included), and reads its depth back. */
  check(renderer: WebGLRenderer, scene: Scene, camera: PerspectiveCamera, radius: number): HoleReport {
    const { autoUpdate } = renderer.shadowMap;
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(this.target);
    renderer.render(scene, camera);
    renderer.setRenderTarget(this.out);
    renderer.render(this.quad, this.flat);
    renderer.readRenderTargetPixels(this.out, 0, 0, W, H, this.pixels);
    renderer.setRenderTarget(null);
    renderer.shadowMap.autoUpdate = autoUpdate;

    const eye = camera.position;
    const near: Solid[] = this.solids.filter((s) => Math.hypot(Math.max(s.minX - eye.x, 0, eye.x - s.maxX), Math.max(s.minZ - eye.z, 0, eye.z - s.maxZ)) < radius);
    const tally = new Map<string, { rays: number; through: number; distance: number }>();
    const dir = new Vector3();
    const point = new Vector3();
    const cuts: number[] = [];
    const seen = new Set<string>();
    for (let py = 0; py < H; py += 2) {
      for (let px = 0; px < W; px += 2) {
        const nx = ((px + 0.5) / W) * 2 - 1;
        const ny = ((py + 0.5) / H) * 2 - 1;
        dir.set(nx, ny, 0.5).unproject(camera).sub(eye).normalize();
        const depth = this.pixels[(py * W + px) * 4]!;
        const drawn = depth >= 1 ? Infinity : point.set(nx, ny, depth * 2 - 1).unproject(camera).distanceTo(eye);
        seen.clear();
        for (const s of near) {
          // Slab test on the box first.
          let t0 = 0;
          let t1 = radius * 1.5;
          for (const [o, d, a, b] of [[eye.x, dir.x, s.minX, s.maxX], [eye.y, dir.y, s.bottom, s.top], [eye.z, dir.z, s.minZ, s.maxZ]] as const) {
            if (Math.abs(d) < 1e-9) {
              if (o < a || o > b) t1 = -1;
            } else {
              const p = (a - o) / d;
              const q = (b - o) / d;
              t0 = Math.max(t0, Math.min(p, q));
              t1 = Math.min(t1, Math.max(p, q));
            }
          }
          if (t1 - t0 < MIN_CROSSING || seen.has(s.id)) continue;
          crossings(s.rings, eye.x, eye.z, dir.x, dir.z, cuts);
          for (let i = 0; i + 1 < cuts.length; i += 2) {
            const a = Math.max(cuts[i]!, t0);
            const b = Math.min(cuts[i + 1]!, t1);
            if (cuts[i]! < 0 || b - a < MIN_CROSSING) continue;
            seen.add(s.id);
            let e = tally.get(s.id);
            if (!e) tally.set(s.id, (e = { rays: 0, through: 0, distance: a }));
            e.rays++;
            e.distance = Math.min(e.distance, a);
            if (drawn > cuts[i + 1]! + SLACK) e.through++;
            break;
          }
        }
      }
    }
    const report: HoleReport = { rays: 0, through: 0, buildings: 0, missing: [] };
    for (const [id, e] of tally) {
      report.rays += e.rays;
      report.through += e.through;
      if (e.rays < MIN_RAYS) continue;
      report.buildings++;
      if (e.through > e.rays / 2) report.missing.push({ id, distance: Math.round(e.distance), rays: e.rays, through: e.through });
    }
    return report;
  }
}
