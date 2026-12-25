/**
 * The past that opens around the player: the same campus as a cyanotype, white lines on Prussian blue, in the exact
 * place of the real one. Buildings that had not been built yet sink into the ground. It is drawn into its own picture
 * and grows out of the glass over the real view, so the gold lines on the plate become the lines of the whole campus.
 */
import { BackSide, BufferAttribute, BufferGeometry, CustomBlending, DoubleSide, Group, LinearFilter, Matrix3, Matrix4, Mesh, OneFactor, OneMinusSrcAlphaFactor, type PerspectiveCamera, Scene, ShaderMaterial, SphereGeometry, Vector2, type WebGLRenderer, WebGLRenderTarget } from 'three';
import type { XZ } from '../../../shared/types';
import type { AppContext } from '../../../src/app/context';
import { MeshBuilder, entryVolumes, extrudePolygon } from '../../../src/app/extrude';
import { PLATE, type Pose, type V3, smooth } from '../core/pose';
import { BUILT, notYet } from '../core/years';
import { LineSet } from './lines';

const HAZE = /* glsl */ `
  vec3 paper(float up) { return mix(vec3(0.115, 0.275, 0.435), vec3(0.018, 0.062, 0.150), smoothstep(-0.02, 0.62, up)); }`;

const solidMaterial = (kind: number) =>
  new ShaderMaterial({
    name: 'overlay:solid',
    side: DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: 1.5,
    polygonOffsetUnits: 4,
    toneMapped: false,
    uniforms: { uKind: { value: kind } },
    vertexShader: /* glsl */ `
      varying vec3 vView; varying vec3 vWorld;
      void main() { vec4 w = modelMatrix * vec4(position, 1.0); vWorld = w.xyz; vec4 v = viewMatrix * w; vView = v.xyz; gl_Position = projectionMatrix * v; }`,
    fragmentShader: /* glsl */ `
      uniform float uKind; varying vec3 vView; varying vec3 vWorld; ${HAZE}
      void main() {
        vec3 n = normalize(cross(dFdx(vWorld), dFdy(vWorld)));
        float d = length(vView);
        vec3 c;
        if (uKind < 0.5) c = mix(vec3(0.030, 0.098, 0.205), vec3(0.055, 0.150, 0.285), 0.5 + 0.5 * dot(abs(n), vec3(0.75, 0.35, 0.15)));
        else {
          vec2 g = abs(fract(vWorld.xz / 10.0 - 0.5) - 0.5) / fwidth(vWorld.xz / 10.0);
          float line = (1.0 - min(min(g.x, g.y), 1.0)) * exp(-d / 60.0);
          c = vec3(0.030, 0.092, 0.190) + vec3(0.10, 0.16, 0.22) * line;
        }
        gl_FragColor = vec4(mix(c, paper(0.0), 1.0 - exp(-d * d / 160000.0)), 1.0);
      }`,
  });

const angleAt = (a: XZ, b: XZ, c: XZ): number => {
  const u = Math.atan2(b[1] - a[1], b[0] - a[0]);
  const v = Math.atan2(c[1] - b[1], c[0] - b[0]);
  return Math.abs(Math.atan2(Math.sin(v - u), Math.cos(v - u)));
};

export class Past {
  readonly scene = new Scene();
  /** The picture laid over the real view. Lives in the game's own scene. */
  readonly sheet: Mesh<BufferGeometry, ShaderMaterial>;
  readonly screen = { value: new Vector2(1, 1) };
  /** -0.4 closed, 0 as big as the glass, PI everything. */
  grow = -0.4;
  private target: WebGLRenderTarget | null = null;
  private readonly dated = new Map<string, Group>();
  private readonly solid = solidMaterial(0);
  private built = false;
  /** What drawing the past costs, for the notes. */
  cost = { calls: 0, triangles: 0 };

  constructor(private readonly app: AppContext) {
    const quad = new BufferGeometry();
    quad.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.sheet = new Mesh(
      quad,
      new ShaderMaterial({
        name: 'overlay:sheet',
        transparent: true,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
        blending: CustomBlending,
        blendSrc: OneFactor,
        blendDst: OneMinusSrcAlphaFactor,
        uniforms: {
          uPast: { value: null },
          uToPlate: { value: new Matrix3() },
          uTan: { value: new Vector2(1, 1) },
          uHalf: { value: new Vector2(PLATE.tanX, PLATE.tanY) },
          uGrow: { value: -0.4 },
          uSolemn: { value: 0 },
          uTime: { value: 0 },
        },
        vertexShader: /* glsl */ `varying vec2 vN; void main() { vN = position.xy; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
        fragmentShader: /* glsl */ `
          uniform sampler2D uPast; uniform mat3 uToPlate; uniform vec2 uTan, uHalf; uniform float uGrow, uSolemn, uTime; varying vec2 vN;
          float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
          float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
          void main() {
            vec3 q = normalize(uToPlate * vec3(vN * uTan, -1.0));
            float f;
            if (q.z < -0.02) {
              vec2 e = abs(q.xy / -q.z) - uHalf;
              f = atan(length(max(e, 0.0)) + min(max(e.x, e.y), 0.0));
            } else f = 1.55 + asin(clamp(q.z, 0.0, 1.0));
            // A ragged front, like light creeping into paper.
            vec2 w = vec2(atan(q.x, -q.z), q.y) * 7.0;
            float rag = (noise(w) - 0.5) * 0.10 + (noise(w * 3.7) - 0.5) * 0.045;
            float reach = uGrow - f + rag * smoothstep(0.0, 0.5, uGrow);
            float m = smoothstep(-0.004, 0.012, reach);
            if (m < 0.002) discard;
            vec3 c = texture2D(uPast, vN * 0.5 + 0.5).rgb;
            float front = exp(-max(reach, 0.0) * 26.0) * step(uGrow, 3.0) * smoothstep(0.0, 0.08, uGrow);
            c += mix(vec3(1.0, 0.80, 0.40), vec3(0.55, 0.65, 0.78), uSolemn) * front * mix(1.0, 0.35, uSolemn);
            c *= 1.0 + 0.05 * (hash(gl_FragCoord.xy + fract(uTime) * 91.0) - 0.5);
            gl_FragColor = vec4(c * m, m);
          }`,
      }),
    );
    this.sheet.name = 'overlay:past';
    this.sheet.frustumCulled = false;
    this.sheet.renderOrder = 8900;
    this.sheet.visible = false;
  }

  /** About 60 ms of work, done once before the first plate opens. */
  build(): void {
    if (this.built) return;
    this.built = true;
    const { manifest, groundAt } = this.app;
    const rest = new MeshBuilder();
    const restLines = new LineSet();
    for (const e of manifest.buildings) {
      const own = BUILT[e.id] !== undefined;
      const b = own ? new MeshBuilder() : rest;
      const lines = own ? new LineSet() : restLines;
      const tone = own ? 0.95 : e.campus ? 0.8 : 0.42;
      for (const v of entryVolumes(e)) {
        extrudePolygon(b, v.polygon, v.y0, v.y1, [1, 1, 1], [1, 1, 1], v.floating);
        for (const ring of [v.polygon.outer, ...(v.polygon.holes ?? [])]) {
          const n = ring.length;
          const top = ring.map(([x, z]): V3 => [x, v.y1, z]);
          lines.chain(top, { tone }, true);
          for (let i = 0; i < n; i++) {
            const p = ring[i]!;
            const q = ring[(i + 1) % n]!;
            const foot = (r: XZ) => (v.floating ? v.y0 : groundAt(r[0], r[1]) + 0.08);
            if (angleAt(ring[(i + n - 1) % n]!, p, q) > 0.3) lines.line([p[0], foot(p), p[1]], [p[0], v.y1, p[1]], { tone: tone * 0.9 });
            lines.line([p[0], foot(p), p[1]], [q[0], foot(q), q[1]], { tone: tone * 0.7 });
          }
        }
      }
      if (own) {
        const g = new Group();
        g.add(this.mesh(b), lines.mesh({ screen: this.screen, width: 2.1 }));
        this.dated.set(e.id, g);
        this.scene.add(g);
      }
    }
    this.scene.add(this.mesh(rest), restLines.mesh({ screen: this.screen, width: 1.7 }));

    // Ground: the real height field, sampled every 5 m.
    const box = { x0: -330, x1: 640, z0: -440, z1: 500, cell: 5 };
    const nx = Math.round((box.x1 - box.x0) / box.cell) + 1;
    const nz = Math.round((box.z1 - box.z0) / box.cell) + 1;
    const pos = new Float32Array(nx * nz * 3);
    for (let j = 0; j < nz; j++) {
      for (let i = 0; i < nx; i++) {
        const x = box.x0 + i * box.cell;
        const z = box.z0 + j * box.cell;
        pos.set([x, groundAt(x, z), z], (j * nx + i) * 3);
      }
    }
    const idx = new Uint32Array((nx - 1) * (nz - 1) * 6);
    let k = 0;
    for (let j = 0; j + 1 < nz; j++) {
      for (let i = 0; i + 1 < nx; i++) {
        const a = j * nx + i;
        idx.set([a, a + nx, a + 1, a + 1, a + nx, a + nx + 1], k);
        k += 6;
      }
    }
    const ground = new BufferGeometry();
    ground.setAttribute('position', new BufferAttribute(pos, 3));
    ground.setIndex(new BufferAttribute(idx, 1));
    const g = new Mesh(ground, solidMaterial(1));
    g.frustumCulled = false;
    this.scene.add(g);

    const sky = new Mesh(
      new SphereGeometry(1400, 24, 16),
      new ShaderMaterial({
        side: BackSide,
        depthWrite: false,
        toneMapped: false,
        vertexShader: 'varying vec3 vD; void main() { vD = position; vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0); gl_Position = p.xyww; }',
        fragmentShader: `varying vec3 vD; ${HAZE} void main() { gl_FragColor = vec4(paper(normalize(vD).y), 1.0); }`,
      }),
    );
    sky.frustumCulled = false;
    sky.renderOrder = -10;
    this.scene.add(sky);
  }

  private mesh(b: MeshBuilder): Mesh {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(b.positions), 3));
    g.setIndex(b.indices);
    const m = new Mesh(g, this.solid);
    m.frustumCulled = false;
    return m;
  }

  /** Something solid for a story, in the paper of this world: it hides the lines behind it. */
  block(outer: XZ[], y0: number, y1: number): Mesh {
    const b = new MeshBuilder();
    extrudePolygon(b, { outer }, y0, y1, [1, 1, 1], [1, 1, 1]);
    const m = this.mesh(b);
    m.material = this.solid.clone();
    return m;
  }

  /** The parts of a dated building, so a story can move it. */
  building(id: string): Group | undefined {
    return this.dated.get(id);
  }

  /** Sink what had not been built in `year`. `t` runs 0..1. */
  setYear(year: number, t: number): void {
    let i = 0;
    for (const [id, g] of this.dated) {
      const late = notYet(id, year);
      const lag = (i++ % 5) * 0.07;
      const s = late ? smooth(lag, 0.72 + lag, t) : 0;
      g.position.y = -s * 95;
      g.visible = s < 1;
      g.updateMatrixWorld();
    }
  }

  /** Draw the past from the player's eye. Only called while some of it shows. */
  render(renderer: WebGLRenderer, camera: PerspectiveCamera, locked: Pose, solemn: number, time: number): void {
    this.sheet.visible = this.grow > -0.36;
    if (!this.sheet.visible) return;
    const w = renderer.domElement.width;
    const h = renderer.domElement.height;
    if (!this.target || this.target.width !== w || this.target.height !== h) {
      this.target?.dispose();
      this.target = new WebGLRenderTarget(w, h, { samples: this.app.quality === 'low' ? 0 : 4, minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false });
    }
    this.screen.value.set(w, h);
    const u = this.sheet.material.uniforms as { uPast: { value: unknown }; uToPlate: { value: Matrix3 }; uTan: { value: Vector2 }; uGrow: { value: number }; uSolemn: { value: number }; uTime: { value: number } };
    u.uPast.value = this.target.texture;
    const tan = Math.tan((camera.fov * Math.PI) / 360);
    u.uTan.value.set(tan * camera.aspect, tan);
    u.uGrow.value = this.grow;
    u.uSolemn.value = solemn;
    u.uTime.value = time;
    // View direction now -> world -> the view the plate was locked in, so the opening stays put while you look around.
    lock.makeRotationFromEuler(camera.rotation.clone().set(locked.pitch, -locked.yaw, 0, 'YXZ')).invert();
    u.uToPlate.value.setFromMatrix4(lock.multiply(tmp.extractRotation(camera.matrixWorld)));

    const before = { c: renderer.info.render.calls, t: renderer.info.render.triangles };
    const saved = { target: renderer.getRenderTarget(), shadows: renderer.shadowMap.autoUpdate };
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.render(this.scene, camera);
    renderer.setRenderTarget(saved.target);
    renderer.shadowMap.autoUpdate = saved.shadows;
    this.cost = { calls: renderer.info.render.calls - before.c, triangles: renderer.info.render.triangles - before.t };
  }

  /** Memory comes back as soon as the past has closed. */
  rest(): void {
    this.sheet.visible = false;
    this.target?.dispose();
    this.target = null;
  }
}

const lock = new Matrix4();
const tmp = new Matrix4();
