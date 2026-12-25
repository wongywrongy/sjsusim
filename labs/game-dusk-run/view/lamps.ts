/**
 * What glows: lamp posts with their halos, the thread of light the rider leaves, and the sparks that carry a woken
 * quarter to Tower Hall. All of it is instanced quads and one ribbon: eight draw calls however much of campus burns.
 */
import { AdditiveBlending, BufferAttribute, BufferGeometry, Color, CylinderGeometry, DoubleSide, DynamicDrawUsage, Group, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, PlaneGeometry, type Scene, ShaderMaterial, SphereGeometry, type Texture } from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { DUSK_GLSL, U, dress } from './look';

/** The colour of each line of light: the first is gold, every line after a loss is another colour. */
export const LINES = ['#ffbe5c', '#ff6f80', '#b48cff', '#5fc4ff', '#7ff0b6', '#ffe08a', '#ff9ad5'];
/** As the screen shows them: glow is added to the finished picture. */
const LINE_RGB = LINES.map((c) => new Color(c).convertLinearToSRGB());

const POST = 3.9;
const CLEAR = /* glsl */ `
float seeThrough(vec3 p) {
  float d = length(p - cameraPosition);
  return exp(-pow(d * 0.0011, 1.3)) ;
}`;

/** `foot` = height each post stands on. */
export function createLamps(scene: Scene, lamps: { x: number; z: number }[], foot: (i: number) => number, state: Texture): void {
  const group = new Group();
  group.name = 'dusk:lamps';
  // ---------- posts ----------
  const parts = [
    new CylinderGeometry(0.13, 0.2, 0.55, 6, 1, true).translate(0, 0.27, 0),
    new CylinderGeometry(0.045, 0.075, POST - 0.7, 5, 1, true).translate(0, POST / 2 + 0.1, 0),
    new CylinderGeometry(0.13, 0.06, 0.16, 6, 1, true).translate(0, POST - 0.12, 0),
    new CylinderGeometry(0.05, 0.2, 0.17, 6).translate(0, POST + 0.55, 0),
  ];
  const post = new InstancedMesh(mergeGeometries(parts)!, dress(new MeshStandardMaterial({ color: 0x20262a, roughness: 0.7 }), { climb: 3 }), lamps.length);
  const m = new Matrix4();
  const at = new Float32Array(lamps.length * 3);
  lamps.forEach((l, i) => {
    const y = foot(i);
    post.setMatrixAt(i, m.makeTranslation(l.x, y, l.z));
    at.set([l.x, y + POST + 0.2, l.z], i * 3);
  });
  post.computeBoundingSphere();
  group.add(post);

  const shared = { ...U, state: { value: state } };
  const instanced = (base: BufferGeometry): InstancedBufferGeometry => {
    const g = new InstancedBufferGeometry();
    g.index = base.index;
    g.setAttribute('position', base.getAttribute('position')!);
    g.setAttribute('normal', base.getAttribute('normal')!);
    g.setAttribute('at', new InstancedBufferAttribute(at, 3));
    g.instanceCount = lamps.length;
    return g;
  };
  const add = (g: InstancedBufferGeometry, mat: ShaderMaterial, order: number) => {
    const mesh = new Mesh(g, mat);
    mesh.frustumCulled = false;
    mesh.renderOrder = order;
    group.add(mesh);
  };
  // ---------- glass ----------
  add(
    instanced(new SphereGeometry(0.21, 8, 5).scale(1, 1.25, 1).translate(0, 0.08, 0)),
    new ShaderMaterial({
      uniforms: shared,
      vertexShader: /* glsl */ `
        attribute vec3 at; uniform sampler2D state; varying float vI; varying vec3 vP; varying vec3 vN;
        void main() { vI = texelFetch(state, ivec2(gl_InstanceID, 0), 0).r; vP = position + at; vN = normal; gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0); }`,
      fragmentShader: /* glsl */ `
        varying float vI; varying vec3 vP; varying vec3 vN;
        ${DUSK_GLSL}
        void main() {
          vec3 off = duskSky(normalize(reflect(normalize(vP - cameraPosition), normalize(vN)))) * 0.38 + vec3(0.012, 0.015, 0.020);
          float heart = pow(max(0.0, dot(normalize(vN), normalize(cameraPosition - vP))), 2.5);
          vec3 c = mix(off, mix(vec3(1.10, 0.48, 0.12), vec3(2.3, 1.42, 0.60), heart) * (0.7 + 0.3 * vI), min(1.0, vI));
          gl_FragColor = vec4(duskHaze(c, vP), 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }),
    0,
  );
  // ---------- halos: burning lamps bloom, dark ones wait with a small cold star ----------
  add(
    instanced(new PlaneGeometry(2, 2)),
    new ShaderMaterial({
      uniforms: shared,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      vertexShader: /* glsl */ `
        attribute vec3 at; uniform sampler2D state; uniform float dClock; varying vec2 vQ; varying float vI; varying float vFar; varying float vNear;
        ${CLEAR}
        void main() {
          vI = texelFetch(state, ivec2(gl_InstanceID, 0), 0).r;
          vQ = position.xy;
          float d = length(at - cameraPosition);
          vFar = seeThrough(at);
          // Up close the glass itself is the bright part.
          vNear = mix(0.12, 0.85, smoothstep(10.0, 45.0, d));
          float beat = 0.80 + 0.20 * sin(dClock * 2.6 - (at.x + at.z) * 0.045);
          float size = mix(max(0.42, d * 0.0085) * beat, max(2.3, d * 0.0195) * (0.8 + 0.2 * vI), min(1.0, vI));
          vec4 mv = viewMatrix * vec4(at + vec3(0.0, 0.08, 0.0), 1.0);
          mv.xy += position.xy * size;
          mv.z += 0.35;
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        uniform float dPool; varying vec2 vQ; varying float vI; varying float vFar; varying float vNear;
        void main() {
          float r = length(vQ);
          if (r > 1.0) discard;
          float core = exp(-r * r * 30.0);
          float wide = pow(1.0 - r, 2.2);
          // Blended on the finished picture, so these are display values and need no conversion.
          // A dead lamp is a pale star from afar and plain dark glass up close, or it would pass for a burning one.
          vec3 cold = vec3(0.42, 0.64, 1.0) * (core * 0.95 + wide * 0.34) * mix(0.10, 1.0, clamp((vNear - 0.12) / 0.73, 0.0, 1.0));
          vec3 warm = vec3(1.0, 0.52, 0.16) * wide * 0.42 + vec3(1.0, 0.72, 0.36) * core * vNear;
          gl_FragColor = vec4(mix(cold, warm * (0.55 + 0.45 * vI) * (0.4 + 0.6 * dPool), min(1.0, vI)) * vFar, 1.0);
        }`,
    }),
    20,
  );
  // ---------- the lit air under a lamp ----------
  add(
    instanced(new CylinderGeometry(0.24, 3.4, POST + 0.1, 12, 1, true).translate(0, -(POST + 0.1) / 2 - 0.05, 0)),
    new ShaderMaterial({
      uniforms: shared,
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
      blending: AdditiveBlending,
      vertexShader: /* glsl */ `
        attribute vec3 at; uniform sampler2D state; varying float vI; varying float vEdge; varying float vH; varying float vFar;
        ${CLEAR}
        void main() {
          vI = texelFetch(state, ivec2(gl_InstanceID, 0), 0).r;
          vec3 p = position + at;
          vec3 v = normalize(cameraPosition - p);
          vEdge = abs(dot(normalize(vec3(normal.x, 0.0, normal.z)), normalize(vec3(v.x, 0.0001, v.z))));
          vH = clamp(-position.y / ${POST.toFixed(1)}, 0.0, 1.0);
          vFar = seeThrough(at);
          gl_Position = vI > 0.0 ? projectionMatrix * viewMatrix * vec4(p, 1.0) : vec4(2.0, 2.0, 2.0, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform float dPool; varying float vI; varying float vEdge; varying float vH; varying float vFar;
        void main() {
          // Pixels on the rim read a little past the ends of the cone, hence the max().
          float a = pow(max(0.0, vEdge), 2.0) * pow(max(0.0, 1.0 - vH), 1.4) * 0.11;
          gl_FragColor = vec4(vec3(1.0, 0.62, 0.27) * a * (0.6 + 0.4 * vI) * vFar * dPool, 1.0);
        }`,
    }),
    19,
  );
  scene.add(group);
}

/**
 * The city's own street lights, burning from the start: they make campus the dark place. Only far from the lamps of the
 * game, so nobody takes one for a goal. Two draw calls: a glow each, and a pool on the street.
 */
export function createStreetLights(scene: Scene, roads: { kind: string; width: number; points: [number, number][] }[], lamps: { x: number; z: number }[], groundAt: (x: number, z: number) => number): number {
  const at: number[] = [];
  for (const r of roads) {
    if (!/^(primary|secondary|tertiary|residential)$/.test(r.kind)) continue;
    let left = 16;
    let side = 1;
    for (let i = 1; i < r.points.length; i++) {
      const [ax, az] = r.points[i - 1]!;
      const [bx, bz] = r.points[i]!;
      const len = Math.hypot(bx - ax, bz - az);
      for (; left < len; left += 34) {
        side = -side;
        const x = ax + ((bx - ax) * left) / len + ((bz - az) / len) * side * (r.width / 2 + 0.6);
        const z = az + ((bz - az) * left) / len - ((bx - ax) / len) * side * (r.width / 2 + 0.6);
        if (lamps.some((l) => Math.hypot(l.x - x, l.z - z) < 62)) continue;
        at.push(x, groundAt(x, z), z);
      }
      left -= len;
    }
  }
  const quad = new PlaneGeometry(2, 2);
  const g = new InstancedBufferGeometry();
  g.index = quad.index;
  g.setAttribute('position', quad.getAttribute('position')!);
  g.setAttribute('at', new InstancedBufferAttribute(new Float32Array(at), 3));
  g.instanceCount = at.length / 3;
  const layer = (flat: boolean) => {
    const mesh = new Mesh(
      g,
      new ShaderMaterial({
        uniforms: U,
        transparent: true,
        depthWrite: false,
        side: DoubleSide,
        blending: AdditiveBlending,
        vertexShader: /* glsl */ `
          attribute vec3 at; varying vec2 vQ; varying float vFar; varying float vTone;
          ${CLEAR}
          void main() {
            vQ = position.xy;
            vTone = fract(sin(dot(at.xz, vec2(12.98, 78.23))) * 43758.5);
            vFar = seeThrough(at) * (1.0 - smoothstep(520.0, 820.0, length(at.xz - vec2(130.0, -20.0))));
            ${
              flat
                ? 'gl_Position = projectionMatrix * viewMatrix * vec4(at + vec3(position.x * 13.0, 0.35, position.y * 13.0), 1.0);'
                : 'vec4 mv = viewMatrix * vec4(at + vec3(0.0, 7.5, 0.0), 1.0); mv.xy += position.xy * max(0.9, -mv.z * 0.0075); gl_Position = projectionMatrix * mv;'
            }
          }`,
        fragmentShader: /* glsl */ `
          uniform float dNight; varying vec2 vQ; varying float vFar; varying float vTone;
          void main() {
            float r = length(vQ);
            if (r > 1.0) discard;
            vec3 tint = mix(vec3(1.0, 0.56, 0.22), vec3(1.0, 0.82, 0.60), step(0.72, vTone));
            ${flat ? 'float a = pow(1.0 - r, 1.8) * 0.26;' : 'float a = pow(1.0 - r, 2.0) * 0.5 + exp(-r * r * 26.0) * 0.6;'}
            gl_FragColor = vec4(tint * a * vFar * (0.7 + 0.3 * dNight), 1.0);
          }`,
      }),
    );
    mesh.frustumCulled = false;
    mesh.renderOrder = flat ? 16 : 20;
    mesh.name = flat ? 'dusk:street-pools' : 'dusk:street-lights';
    scene.add(mesh);
  };
  layer(true);
  layer(false);
  return at.length / 3;
}

// ---------- the thread ----------

const LIVE = 1e9;

/** The ribbon of light behind the rider: live until the next lamp ties it down, embers if the light dies first. */
export class Thread {
  readonly mesh: Mesh;
  private readonly max: number;
  private n = 0;
  private fixed = 0;
  private dist = 0;
  private last: [number, number] | null = null;
  private open = false;
  private readonly pos: BufferAttribute;
  private readonly info: BufferAttribute;
  private readonly life: BufferAttribute;
  private readonly u = { reveal: { value: LIVE }, lift: { value: 0 }, show: { value: 1 }, knot: { value: 0 }, lines: { value: LINE_RGB } };
  /** Meters of light laid so far, along the whole ride. */
  get length(): number {
    return this.dist;
  }

  constructor(
    scene: Scene,
    private readonly groundAt: (x: number, z: number) => number,
    max = 9000,
  ) {
    this.max = max;
    const g = new BufferGeometry();
    // Two vertices per point: position, then the direction of travel; the shader widens it.
    this.pos = new BufferAttribute(new Float32Array(max * 2 * 3), 3).setUsage(DynamicDrawUsage);
    // side, travel x, travel z, distance
    this.info = new BufferAttribute(new Float32Array(max * 2 * 4), 4).setUsage(DynamicDrawUsage);
    // line colour, time tied down, time it died, solid (0 at the ends of a piece)
    this.life = new BufferAttribute(new Float32Array(max * 2 * 4), 4).setUsage(DynamicDrawUsage);
    g.setAttribute('position', this.pos);
    g.setAttribute('info', this.info);
    g.setAttribute('life', this.life);
    const idx = new Uint32Array((max - 1) * 6);
    for (let i = 0; i < max - 1; i++) idx.set([i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2], i * 6);
    g.setIndex(new BufferAttribute(idx, 1));
    g.setDrawRange(0, 0);
    this.mesh = new Mesh(
      g,
      new ShaderMaterial({
        uniforms: { ...U, ...this.u },
        transparent: true,
        depthWrite: false,
        side: DoubleSide,
        blending: AdditiveBlending,
        vertexShader: /* glsl */ `
          attribute vec4 info; attribute vec4 life; uniform float dClock; uniform float lift;
          varying vec4 vInfo; varying vec4 vLife; varying float vHalf; varying float vFar;
          ${CLEAR}
          void main() {
            float d = length(position - cameraPosition);
            vHalf = max(0.75, d * mix(0.011, 0.015, lift));
            vec3 p = position + vec3(-info.z, 0.0, info.y) * info.x * vHalf;
            float dead = clamp((dClock - life.z) / 1.5, 0.0, 1.0);
            // Seen from above, the ride leaves the ground and hangs over the roofs.
            p.y += dead * dead * 0.5 + lift * (17.0 + 1.2 * sin(info.w * 0.02 + dClock * 0.8));
            vInfo = info; vLife = life;
            // Not a glare under the camera: it fades in a few meters ahead of the lens.
            vFar = mix(seeThrough(position) * smoothstep(1.0, 9.0, d), 1.0, lift);
            gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
          }`,
        fragmentShader: /* glsl */ `
          uniform float dClock; uniform float reveal; uniform float lift; uniform float show; uniform float knot; uniform vec3 lines[${LINES.length}];
          varying vec4 vInfo; varying vec4 vLife; varying float vHalf; varying float vFar;
          float h1(float n) { return fract(sin(n * 91.3458) * 47453.5453); }
          float flow1(float x) { float i = floor(x); float f = x - i; return mix(h1(i), h1(i + 1.0), f * f * (3.0 - 2.0 * f)); }
          void main() {
            if (vInfo.w > reveal || vLife.w < 0.98) discard;
            float s = min(1.0, abs(vInfo.x)) * vHalf;
            float thick = max(0.05, vHalf * mix(0.075, 0.17, lift));
            float core = exp(-s * s / (thick * thick));
            float wide = pow(max(0.0, 1.0 - s / vHalf), 2.2);
            vec3 tint = lines[int(mod(vLife.x + 0.5, ${LINES.length}.0))];
            float tied = clamp((dClock - vLife.y) * 3.0, 0.0, 1.0);
            // The loose end takes its light from the last knot and thins out from there.
            if (vInfo.w >= knot) tied = max(tied, 1.0 - smoothstep(0.0, 9.0, vInfo.w - knot));
            // Not tied down yet: thin, and it trembles.
            float live = 0.30 + 0.30 * flow1(vInfo.w * 0.9 - dClock * 7.0);
            float flash = vLife.y < 5e8 ? exp(-max(0.0, dClock - vLife.y) * 3.2) : 0.0;
            // Light runs along it toward the newest lamp.
            float run = pow(0.5 + 0.5 * sin(vInfo.w * 0.22 - dClock * 5.0), 8.0) * 0.4;
            float power = mix(live, 0.85 + run + flash * 0.7, tied);
            float dead = clamp((dClock - vLife.z) / 1.5, 0.0, 1.0);
            if (dead > 0.0) power = (1.0 - dead) * step(dead * 1.05, h1(floor(vInfo.w * 2.6))) * 1.2;
            // The finale draws it again: a bright head, and the line behind it stays.
            float head = reveal < 5e8 ? exp(-(reveal - vInfo.w) * 0.045) : 0.0;
            power = mix(power, 0.95 + 1.6 * head, lift);
            // Display values, like the halos.
            vec3 c = tint * (wide * mix(0.17, 0.42, lift) + core * 0.62) + vec3(1.0, 0.94, 0.82) * core * mix(0.22, 0.45, lift) * tied;
            gl_FragColor = vec4(c * power * vFar * show, 1.0);
          }`,
      }),
    );
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 18;
    this.mesh.name = 'dusk:thread';
    scene.add(this.mesh);
  }

  /** The rider moved. Adds a point about every 0.7 m. */
  move(x: number, z: number, line: number): void {
    if (this.last && this.open) {
      const d = Math.hypot(x - this.last[0], z - this.last[1]);
      if (d < 0.7) return;
      this.point(x, z, (x - this.last[0]) / d, (z - this.last[1]) / d, line, d);
    } else {
      this.last = [x, z];
      this.open = true;
      this.point(x, z, 0, 0, line, 0);
    }
  }

  /** Reached a lamp: what was live is there for good. */
  tie(clock: number): void {
    this.mark(1, clock);
    this.u.knot.value = this.dist;
  }

  /** The light died: what was live falls apart. */
  die(clock: number): void {
    this.mark(2, clock);
    this.open = false;
  }

  /** Start a separate piece (after a loss). */
  cut(): void {
    this.open = false;
    this.u.knot.value = this.dist;
    this.fixed = this.n;
  }

  /** Show only the first meters of the whole ride; null = all of it. `lift` 0..1 raises it over the roofs. */
  reveal(meters: number | null, lift = 0, show = 1): void {
    this.u.reveal.value = meters ?? LIVE;
    this.u.lift.value = lift;
    this.u.show.value = show;
  }

  clear(): void {
    this.n = this.fixed = this.dist = this.u.knot.value = 0;
    this.last = null;
    this.open = false;
    this.reveal(null);
    this.mesh.geometry.setDrawRange(0, 0);
  }

  private point(x: number, z: number, dx: number, dz: number, line: number, step: number): void {
    if (this.n >= this.max) return;
    this.dist += step;
    const y = this.groundAt(x, z) + 0.1;
    const i = this.n * 2;
    // The first point of a piece takes its direction from the second.
    if (step > 0 && this.info.getY(i - 2) === 0 && this.info.getZ(i - 2) === 0) for (const k of [i - 2, i - 1]) this.info.setXYZW(k, k % 2 ? 1 : -1, dx, dz, this.dist - step);
    for (const [k, side] of [[i, -1], [i + 1, 1]] as const) {
      this.pos.setXYZ(k, x, y, z);
      this.info.setXYZW(k, side, dx, dz, this.dist);
      this.life.setXYZW(k, line, LIVE, LIVE, step > 0 ? 1 : 0.985);
    }
    // A new piece must not be joined to the last one: its first point is only solid toward the next.
    if (step === 0 && this.n > 0) for (const k of [i, i + 1]) this.life.setW(k, 0);
    this.n++;
    this.last = [x, z];
    const from = Math.max(0, i - 2);
    this.touch(from, i + 2 - from);
    this.mesh.geometry.setDrawRange(0, Math.max(0, this.n - 1) * 6);
  }

  private mark(slot: 1 | 2, clock: number): void {
    for (let i = this.fixed * 2; i < this.n * 2; i++) {
      if (slot === 1) this.life.setY(i, clock);
      else this.life.setZ(i, clock);
    }
    this.touch(this.fixed * 2, (this.n - this.fixed) * 2);
    this.fixed = Math.max(0, slot === 1 ? this.n - 1 : this.n);
  }

  private touch(from: number, count: number): void {
    for (const a of [this.pos, this.info, this.life]) {
      a.addUpdateRange(from * a.itemSize, count * a.itemSize);
      a.needsUpdate = true;
    }
  }
}

// ---------- sparks: a woken quarter answers Tower Hall ----------

const TAIL = 26;

export class Sparks {
  private readonly from: InstancedBufferAttribute;
  private readonly over: InstancedBufferAttribute;
  private readonly count: number;
  static readonly FLIGHT = 2.7;

  constructor(scene: Scene, count: number, private readonly to: [number, number, number]) {
    this.count = count;
    const g = new InstancedBufferGeometry();
    const quad = new PlaneGeometry(2, 2);
    g.index = quad.index;
    g.setAttribute('position', quad.getAttribute('position')!);
    // start x, y, z and start time, one per tail bead
    this.from = new InstancedBufferAttribute(new Float32Array(count * TAIL * 4).fill(-1e3), 4).setUsage(DynamicDrawUsage);
    g.setAttribute('from', this.from);
    // the point it leaps toward first
    this.over = new InstancedBufferAttribute(new Float32Array(count * TAIL * 3), 3).setUsage(DynamicDrawUsage);
    g.setAttribute('over', this.over);
    g.instanceCount = count * TAIL;
    const mesh = new Mesh(
      g,
      new ShaderMaterial({
        uniforms: { ...U, to: { value: to } },
        transparent: true,
        depthWrite: false,
        blending: AdditiveBlending,
        vertexShader: /* glsl */ `
          attribute vec4 from; attribute vec3 over; uniform vec3 to; uniform float dClock; varying vec2 vQ; varying float vA;
          void main() {
            float bead = float(gl_InstanceID % ${TAIL}) / ${TAIL}.0;
            float t = (dClock - from.w) / ${Sparks.FLIGHT.toFixed(2)} - bead * 0.11;
            vA = (t > 0.0 && t < 1.0) ? pow(1.0 - bead, 1.8) * smoothstep(0.0, 0.10, t) * (bead > 0.0 ? 0.45 : 1.0) : 0.0;
            // Up and ahead first, where the rider sees it, then over to Tower Hall.
            float e = mix(t, t * t, 0.55);
            float k = 1.0 - e;
            vec3 high = to + vec3(0.0, 46.0, 0.0);
            vec3 p = k * k * k * from.xyz + 3.0 * k * k * e * over + 3.0 * k * e * e * high + e * e * e * to;
            vQ = position.xy;
            vec4 mv = viewMatrix * vec4(p, 1.0);
            mv.xy += position.xy * max(0.9, -mv.z * 0.014) * (1.25 - bead);
            gl_Position = vA > 0.0 ? projectionMatrix * mv : vec4(2.0, 2.0, 2.0, 1.0);
          }`,
        fragmentShader: /* glsl */ `
          varying vec2 vQ; varying float vA;
          void main() {
            float r = length(vQ);
            if (r > 1.0) discard;
            vec3 c = vec3(1.0, 0.60, 0.24) * pow(1.0 - r, 2.2) * 0.5 + vec3(1.0, 0.90, 0.70) * exp(-r * r * 22.0) * 0.9;
            gl_FragColor = vec4(c * vA, 1.0);
          }`,
      }),
    );
    mesh.frustumCulled = false;
    mesh.renderOrder = 21;
    mesh.name = 'dusk:sparks';
    scene.add(mesh);
  }

  /** From a lamp, by way of `over`, to Tower Hall. */
  fly(slot: number, from: [number, number, number], over: [number, number, number], clock: number): void {
    for (let k = 0; k < TAIL; k++) {
      this.from.setXYZW((slot % this.count) * TAIL + k, ...from, clock);
      this.over.setXYZ((slot % this.count) * TAIL + k, ...over);
    }
    this.from.needsUpdate = this.over.needsUpdate = true;
  }

  clear(): void {
    (this.from.array as Float32Array).fill(-1e3);
    this.from.needsUpdate = true;
  }
}
