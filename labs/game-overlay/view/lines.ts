/** Pen lines standing in the world: thick, round-ended, hidden by what is in front, able to draw themselves in. */
import { AdditiveBlending, BufferAttribute, Color, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, NormalBlending, ShaderMaterial, type Vector2 } from 'three';
import type { V3 } from '../core/pose';

const VERTEX = /* glsl */ `
  attribute vec3 aP0;
  attribute vec3 aP1;
  attribute vec4 aT;      // starts drawing, done drawing, brightness, width factor
  attribute vec4 aMove;   // travel in x and z per unit of uDrive, starts to leave, done leaving
  uniform float uClock;
  uniform float uDrive;
  uniform float uWidth;
  uniform float uNear;    // lines keep full width up to this distance
  uniform vec2 uScreen;
  uniform float uLift;
  varying vec2 vAlong;
  varying float vLength;
  varying float vTone;
  varying float vWide;
  void main() {
    float grown = aT.y > aT.x ? clamp((uClock - aT.x) / (aT.y - aT.x), 0.0, 1.0) : step(aT.x, uClock);
    grown = grown * grown * (3.0 - 2.0 * grown);
    float left = aMove.w > aMove.z ? clamp((uClock - aMove.z) / (aMove.w - aMove.z), 0.0, 1.0) : 0.0;
    vec3 go = vec3(aMove.x, 0.0, aMove.y) * uDrive;
    vec3 a = aP0 + go;
    vec3 b = mix(aP0, aP1, grown) + go;
    vec4 v0 = modelViewMatrix * vec4(a, 1.0);
    vec4 v1 = modelViewMatrix * vec4(b, 1.0);
    const float N = -0.12;
    bool gone = (v0.z > N && v1.z > N) || grown <= 0.0 || left >= 1.0;
    if (v0.z > N) v0 = mix(v1, v0, (N - v1.z) / (v0.z - v1.z));
    if (v1.z > N) v1 = mix(v0, v1, (N - v0.z) / (v1.z - v0.z));
    vec4 c0 = projectionMatrix * v0;
    vec4 c1 = projectionMatrix * v1;
    vec2 s0 = c0.xy / c0.w * 0.5 * uScreen;
    vec2 s1 = c1.xy / c1.w * 0.5 * uScreen;
    vec2 dir = s1 - s0;
    float len = length(dir);
    dir = len > 0.001 ? dir / len : vec2(0.0, 1.0);
    float far = mix(-v0.z, -v1.z, position.x);
    float wide = uWidth * aT.w * clamp(uNear / far, 0.42, 1.6);
    float r = wide * 0.5 + 1.2;
    vec2 s = mix(s0, s1, position.x) + dir * (position.x * 2.0 - 1.0) * r + vec2(-dir.y, dir.x) * position.y * r;
    vAlong = vec2(mix(-r, len + r, position.x), position.y * r);
    vLength = len;
    vWide = wide;
    vTone = aT.z * (1.0 - left) * mix(1.0, 0.42, smoothstep(60.0, 420.0, far));
    float z = mix(c0.z / c0.w, c1.z / c1.w, position.x) - uLift;
    gl_Position = gone ? vec4(2.0, 2.0, 2.0, 1.0) : vec4(s / (0.5 * uScreen), z, 1.0);
  }`;

const FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  uniform float uAlpha;
  varying vec2 vAlong;
  varying float vLength, vTone, vWide;
  void main() {
    float d = length(vec2(vAlong.x - clamp(vAlong.x, 0.0, vLength), vAlong.y));
    float a = (1.0 - smoothstep(vWide * 0.5 - 0.6, vWide * 0.5 + 0.6, d)) * vTone * uAlpha;
    if (a < 0.01) discard;
    gl_FragColor = vec4(uColor, a);
  }`;

export interface LineStyle {
  screen: { value: Vector2 };
  color?: number;
  width?: number;
  /** See through walls and ground. */
  through?: boolean;
  glow?: boolean;
  near?: number;
}

export interface LineTiming {
  /** Seconds on the scene clock when the line starts and finishes drawing itself. */
  from?: number;
  to?: number;
  tone?: number;
  width?: number;
  /** Travel per unit of `drive`. */
  move?: [number, number];
  /** Seconds when it starts and finishes fading. */
  leave?: [number, number];
}

export class LineSet {
  private readonly p0: number[] = [];
  private readonly p1: number[] = [];
  private readonly t: number[] = [];
  private readonly m: number[] = [];

  get count(): number {
    return this.p0.length / 3;
  }

  line(a: V3, b: V3, o: LineTiming = {}): this {
    this.p0.push(...a);
    this.p1.push(...b);
    this.t.push(o.from ?? 0, o.to ?? o.from ?? 0, o.tone ?? 1, o.width ?? 1);
    this.m.push(o.move?.[0] ?? 0, o.move?.[1] ?? 0, o.leave?.[0] ?? 0, o.leave?.[1] ?? 0);
    return this;
  }

  /** A chain drawn from start to end as one movement of the pen. */
  chain(pts: V3[], o: LineTiming = {}, closed = false): this {
    const list = closed ? [...pts, pts[0]!] : pts;
    const lens = list.slice(1).map((p, i) => Math.hypot(p[0] - list[i]![0], p[1] - list[i]![1], p[2] - list[i]![2]));
    const total = lens.reduce((a, b) => a + b, 0) || 1;
    const from = o.from ?? 0;
    const span = (o.to ?? from) - from;
    let walked = 0;
    lens.forEach((l, i) => {
      this.line(list[i]!, list[i + 1]!, { ...o, from: from + (span * walked) / total, to: from + (span * (walked + l)) / total });
      walked += l;
    });
    return this;
  }

  /** Box standing on y0, turned by `yaw` (compass radians: length runs along the bearing). */
  box(cx: number, y0: number, cz: number, length: number, width: number, height: number, yaw: number, o: LineTiming = {}): this {
    const f: [number, number] = [Math.sin(yaw), -Math.cos(yaw)];
    const r: [number, number] = [Math.cos(yaw), Math.sin(yaw)];
    const at = (u: number, v: number, y: number): V3 => [cx + (f[0] * u * length + r[0] * v * width) / 2, y, cz + (f[1] * u * length + r[1] * v * width) / 2];
    const c: [number, number][] = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
    this.chain(c.map(([u, v]) => at(u, v, y0)), o, true);
    for (const [u, v] of c) this.line(at(u, v, y0), at(u, v, y0 + height), o);
    this.chain(c.map(([u, v]) => at(u, v, y0 + height)), o, true);
    return this;
  }

  mesh(style: LineStyle): Mesh<InstancedBufferGeometry, ShaderMaterial> {
    const g = new InstancedBufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    g.setAttribute('aP0', new InstancedBufferAttribute(new Float32Array(this.p0), 3));
    g.setAttribute('aP1', new InstancedBufferAttribute(new Float32Array(this.p1), 3));
    g.setAttribute('aT', new InstancedBufferAttribute(new Float32Array(this.t), 4));
    g.setAttribute('aMove', new InstancedBufferAttribute(new Float32Array(this.m), 4));
    g.instanceCount = this.count;
    const mat = new ShaderMaterial({
      name: 'overlay:line',
      uniforms: {
        uClock: { value: 1e6 },
        uDrive: { value: 0 },
        uWidth: { value: style.width ?? 2 },
        uNear: { value: style.near ?? 26 },
        uScreen: style.screen,
        uColor: { value: new Color(style.color ?? 0xdcebff).convertLinearToSRGB() },
        uAlpha: { value: 1 },
        uLift: { value: 0.00002 },
      },
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      transparent: true,
      depthTest: !style.through,
      depthWrite: false,
      toneMapped: false,
      blending: style.glow ? AdditiveBlending : NormalBlending,
    });
    const m = new Mesh(g, mat);
    m.frustumCulled = false;
    m.renderOrder = style.through ? 30 : 20;
    m.name = 'overlay:lines';
    return m;
  }
}
