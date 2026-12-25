/**
 * The glass plate in the player's hand, and the two sets of lines on it.
 *
 *   etched   where the picture was drawn. Fixed on the glass.
 *   light    the same lines, but they know where the real edge is. The closer a real edge comes to its drawing, the
 *            more its light leans over to it. The gap between the two is the compass: it says which way to turn and,
 *            because near and far edges disagree, which way to step.
 *
 * Everything is worked out per line end in the vertex shader from two directions, so nothing here depends on screen
 * size, and the processor only sends a few numbers per frame. Colors are display colors: these materials skip the
 * scene's tone mapping on purpose.
 */
import { BufferAttribute, BufferGeometry, CustomBlending, DoubleSide, Group, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, OneFactor, OneMinusSrcAlphaFactor, type PerspectiveCamera, ShaderMaterial, Vector2, Vector3, Vector4 } from 'three';
import type { Drawing } from '../core/align';
import { PLATE } from '../core/pose';

const MAX_CORNERS = 20;

const LINE_VERTEX = /* glsl */ `
  attribute vec4 aDrawn;   // a0, b0, a1, b1 on the glass
  attribute vec3 aReal0;   // where those two ends are in the world
  attribute vec3 aReal1;
  attribute vec4 aMeta;    // seed of the stroke, place along the stroke 0..1 at both ends, what the ends are
                           // (0 cut in a straight line, 1 corner, 2 free end; first + 3 * second)
  attribute float aSeen;   // can the real edge be seen from here, 0..1

  uniform mat4 uCarry;     // glass to view space
  uniform vec2 uScreen;    // pixels
  uniform float uWidth;    // pixels
  uniform float uPad;      // extra pixels around the line for its glow
  uniform float uMode;     // 0 etched, 1 light
  uniform float uUp;       // 1 when the glass is held up in front of the eye
  uniform float uFly;      // 1 lines lie on the real edges, 0 they have settled on the glass
  uniform float uSnap;     // 1 everything sits on the real edges and is gold
  uniform float uWarm;
  uniform float uTime;
  uniform float uBorn;     // 0..1 the lines draw themselves

  varying vec2 vAlong;     // pixels along and across the line
  varying float vLength;
  varying float vNear;     // 0..1 how close this end is to the truth
  varying float vPlace;    // 0..1 along the stroke
  varying float vSeen;
  varying float vSeed;
  varying vec2 vEnds;

  vec3 arc(vec3 a, vec3 b, float t) {
    float c = clamp(dot(a, b), -1.0, 1.0);
    if (c > 0.9995) return normalize(mix(a, b, t));
    float w = acos(c);
    return (sin((1.0 - t) * w) * a + sin(t * w) * b) / sin(w);
  }

  vec3 place(vec2 ab, vec3 real, out float near) {
    vec3 drawn = normalize((uCarry * vec4(ab, 0.0, 1.0)).xyz);
    vec3 truth = normalize((viewMatrix * vec4(real, 1.0)).xyz);
    float err = 2.0 * asin(min(1.0, 0.5 * length(drawn - truth)));
    near = 1.0 - smoothstep(0.0, 0.062, err);          // starts to feel it at 3.5 degrees
    near *= uUp;
    float lean = near * near * (0.25 + 0.75 * aSeen);
    float fly = clamp(uFly * 1.7 - aMeta.x * 0.7, 0.0, 1.0);
    fly = fly * fly * (3.0 - 2.0 * fly);
    lean = max(max(lean, uSnap), fly);
    if (uMode < 0.5) lean = max(uSnap, fly);
    // Far from the truth the light shivers. It calms down as things fall into place.
    vec3 p = arc(drawn, truth, lean);
    if (uMode > 0.5) {
      float shake = (1.0 - uWarm) * (1.0 - near) * (1.0 - uSnap) * (1.0 - fly) * 0.0022;
      p.xy += shake * vec2(sin(uTime * 7.3 + ab.x * 31.0 + aMeta.x * 40.0), cos(uTime * 6.1 + ab.y * 27.0 + aMeta.x * 23.0));
    }
    return p;
  }

  void main() {
    float n0, n1;
    vec3 d0 = place(aDrawn.xy, aReal0, n0);
    vec3 d1 = place(aDrawn.zw, aReal1, n1);
    vSeen = aSeen;
    vSeed = aMeta.x;
    vEnds = vec2(mod(aMeta.w, 3.0), floor(aMeta.w / 3.0));
    // An end that is still behind the head slides along the line until it is in front.
    const float FRONT = -0.12;
    bool gone = d0.z > FRONT && d1.z > FRONT;
    if (d0.z > FRONT) d0 = mix(d1, d0, (FRONT - d1.z) / (d0.z - d1.z));
    if (d1.z > FRONT) d1 = mix(d0, d1, (FRONT - d0.z) / (d1.z - d0.z));
    vec4 c0 = projectionMatrix * vec4(d0 * 10.0, 1.0);
    vec4 c1 = projectionMatrix * vec4(d1 * 10.0, 1.0);
    vec2 s0 = c0.xy / c0.w * 0.5 * uScreen;
    vec2 s1 = c1.xy / c1.w * 0.5 * uScreen;
    vec2 dir = s1 - s0;
    float len = length(dir);
    dir = len > 0.001 ? dir / len : vec2(1.0, 0.0);
    float r = uWidth * 0.5 + uPad;
    float end = position.x;              // 0 first end, 1 second end
    vec2 across = vec2(-dir.y, dir.x);
    vec2 s = mix(s0, s1, end) + dir * (end * 2.0 - 1.0) * r + across * position.y * r;
    vAlong = vec2(mix(-r, len + r, end), position.y * r);
    vLength = len;
    vNear = mix(n0, n1, end);
    vPlace = mix(aMeta.y, aMeta.z, end);
    gl_Position = gone ? vec4(2.0, 2.0, 2.0, 1.0) : vec4(s / (0.5 * uScreen), 0.0, 1.0);
  }`;

const LINE_FRAGMENT = /* glsl */ `
  uniform float uMode, uWidth, uPad, uWarm, uSnap, uFly, uAlpha, uBorn, uUp, uTime, uSolemn;
  varying vec2 vAlong;
  varying float vLength, vNear, vPlace, vSeen, vSeed;
  varying vec2 vEnds;

  void main() {
    // Distance to the segment in pixels: round ends, soft edge.
    vec2 q = vec2(vAlong.x - clamp(vAlong.x, 0.0, vLength), vAlong.y);
    float d = length(q);
    // Pieces of one line must not light each other up where they meet.
    float kind = vAlong.x < 0.0 ? vEnds.x : vEnds.y;
    float beyond = abs(q.x);
    if (kind < 0.5 && beyond > 0.35) discard;
    float cap = kind < 1.5 ? 1.0 - smoothstep(0.0, 1.0, beyond) : 1.0;
    float half_ = uWidth * 0.5;
    float core = 1.0 - smoothstep(half_ - 0.6, half_ + 0.6, d);
    float born = smoothstep(vPlace - 0.04, vPlace, uBorn * 1.3 - vSeed * 0.26);
    vec3 gold = mix(vec3(1.0, 0.80, 0.36), vec3(0.93, 0.95, 1.0), uSolemn);
    vec4 c;
    if (uMode < 0.5) {
      // Engraved: a pale cut with a dark lower lip. Warms from ice to candle light as the place comes nearer.
      vec3 ink = mix(vec3(0.80, 0.90, 1.0), mix(vec3(1.0, 0.90, 0.70), vec3(0.92, 0.95, 1.0), uSolemn), uWarm);
      float lip = 1.0 - smoothstep(half_, half_ + 1.6, length(q + vec2(0.0, 1.1)));
      float a = core * mix(0.80, 0.92, uWarm);
      c = vec4(ink * a, a);
      c = c + vec4(vec3(0.02, 0.04, 0.07), 1.0) * lip * 0.42 * (1.0 - c.a);
      c *= (1.0 - uSnap);
    } else {
      float strength = max(vNear * vNear * (0.35 + 0.65 * vSeen), max(uSnap, uFly * 0.85));
      float glow = cap * exp(-d * d / (uPad * uPad * 0.16));
      float a = core * strength;
      c = vec4(gold * a, a * 0.9);
      c.rgb += gold * glow * strength * strength * mix(0.34, 0.6, uSnap) * (1.0 - 0.6 * uSolemn);
      c.rgb += vec3(1.0, 0.97, 0.9) * core * strength * uSnap * 0.35;
    }
    c *= born * uAlpha;
    if (c.a + c.r < 0.004) discard;
    gl_FragColor = c;
  }`;

const PANE_VERTEX = /* glsl */ `
  uniform mat4 uCarry;
  uniform vec2 uHalf;
  varying vec2 vP;
  void main() {
    vP = position.xy * 1.1;
    vec4 v = uCarry * vec4(vP * uHalf, 0.0, 1.0);
    gl_Position = projectionMatrix * v;
  }`;

const PANE_FRAGMENT = /* glsl */ `
  uniform vec2 uHalf;
  uniform vec2 uCorners[${MAX_CORNERS}];
  uniform int uCount;         // 0 = the whole plate
  uniform float uVignette;    // 1 = whole plate, but only a round part of it carries the picture
  uniform vec2 uLook;         // yaw, pitch: slides the reflections
  uniform float uWarm, uAlpha, uSnap, uTime, uFog, uSolemn;
  uniform vec4 uGlint;        // direction x, y on the glass, strength
  uniform float uPixel;       // plate units per pixel
  varying vec2 vP;

  float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
  }
  float plate(vec2 p) {
    vec2 q = abs(p * uHalf) - uHalf + 0.012;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 0.012;
  }
  float shard(vec2 p) {
    float d = -1e3;
    for (int i = 0; i < ${MAX_CORNERS}; i++) {
      if (i >= uCount) break;
      vec2 a = uCorners[i] * uHalf;
      vec2 b = (i + 1 < uCount ? uCorners[i + 1] : uCorners[0]) * uHalf;
      vec2 e = b - a;
      d = max(d, dot(p * uHalf - a, normalize(vec2(e.y, -e.x))));
    }
    return d;
  }

  void main() {
    vec2 p = vP;
    float whole = plate(p);
    float piece = uCount > 0 ? shard(p) : whole;
    float d = uVignette > 0.5 ? whole : piece;
    if (uCount > 0 && uVignette < 0.5) d = max(d, whole) + 0.004 * (noise(p * 9.0) - 0.5);
    float px = uPixel;
    float inside = 1.0 - smoothstep(-px, px, d);
    if (inside < 0.003) discard;

    // Smoked glass: dark enough for pale lines on a bright sky, clearer as the place comes nearer.
    vec3 smoke = mix(vec3(0.035, 0.075, 0.115), vec3(0.06, 0.055, 0.05), uWarm * (1.0 - uSolemn));
    float a = mix(0.50, 0.30, uWarm);
    if (uVignette > 0.5) a *= mix(0.42, 1.0, 1.0 - smoothstep(-0.02, 0.015, piece));
    vec3 c = smoke * a;

    // Breath on the glass, wiped away by getting warmer.
    float cloud = noise(p * 2.3 + 3.0) * 0.6 + noise(p * 6.0 - 1.7) * 0.3 + noise(p * 17.0) * 0.1;
    float edge = smoothstep(0.45, 1.25, length(p * vec2(0.92, 1.0)));
    float fog = uFog * smoothstep(0.28, 0.9, cloud + edge * 0.55) * 0.34;
    c = mix(c, vec3(0.80, 0.87, 0.92), fog);
    a = mix(a, 1.0, fog);

    // Two soft reflections that slide as you turn.
    float s = p.x * 0.8 + p.y * 0.55 + uLook.x * 2.4 - uLook.y * 1.5;
    float sheen = pow(0.5 + 0.5 * sin(s * 2.1), 18.0) * 0.10 + pow(0.5 + 0.5 * sin(s * 2.1 + 0.55), 60.0) * 0.08;
    c += vec3(0.85, 0.95, 1.0) * sheen * (1.0 - uSnap);

    // The ground edge of thick old glass: bottle green in the depth, catching the sky unevenly on the lip.
    vec2 nrm = vec2(dFdx(d), dFdy(d));
    nrm /= max(1e-6, length(nrm));
    float lit = 0.5 + 0.5 * dot(nrm, normalize(vec2(-0.45, 0.9)));
    float grit = 0.65 + 0.7 * noise(p * vec2(23.0, 17.0)) * noise(p * 61.0 + 9.0);
    float rim = 1.0 - smoothstep(0.004, 0.0135, -d);
    c = mix(c, mix(vec3(0.045, 0.115, 0.100), vec3(0.22, 0.40, 0.36), lit * grit), rim * 0.80);
    a = mix(a, 1.0, rim * 0.80);
    float lip = 1.0 - smoothstep(0.0, 0.0016 + px, abs(d + 0.0020));
    float inner = 1.0 - smoothstep(0.0, 0.0012 + px, abs(d + 0.0125));
    c += vec3(0.80, 0.93, 0.90) * (lip * mix(0.10, 0.62, lit * lit) + inner * mix(0.22, 0.05, lit)) * grit;
    if (uVignette > 0.5) c += vec3(0.8, 0.9, 1.0) * (1.0 - smoothstep(0.0, 0.0016 + px, abs(piece))) * 0.22;

    // Help, when the search has gone cold: light caught in the edge on the side to turn to.
    if (uGlint.z > 0.001) {
      vec2 g = normalize(p * uHalf + 1e-5);
      float side = max(0.0, dot(g, normalize(uGlint.xy)));
      float beam = pow(side, 26.0) * (1.0 - smoothstep(0.0, 0.05, -d));
      c += mix(vec3(1.0, 0.82, 0.42), vec3(0.9, 0.95, 1.0), uSolemn) * beam * uGlint.z * (0.75 + 0.25 * sin(uTime * 2.6));
    }
    gl_FragColor = vec4(c * inside, a * inside) * uAlpha;
  }`;

export interface GlassState {
  up: number;
  fly: number;
  snap: number;
  warm: number;
  born: number;
  alpha: number;
  paneAlpha: number;
  fog: number;
  solemn: number;
  glint: { x: number; y: number; strength: number };
}

export class Glass {
  readonly group = new Group();
  readonly state: GlassState = { up: 0, fly: 0, snap: 0, warm: 0, born: 1, alpha: 0, paneAlpha: 0, fog: 1, solemn: 0, glint: { x: 0, y: 0, strength: 0 } };
  /** One value per stroke, set by the game from the line-of-sight test. */
  seen: Float32Array = new Float32Array(0);
  private strokeOf: Uint16Array = new Uint16Array(0);
  private readonly carry = new Matrix4();
  private readonly shared;
  private readonly etched: ShaderMaterial;
  private readonly light: ShaderMaterial;
  private readonly pane: ShaderMaterial;
  private lines: InstancedBufferGeometry | null = null;
  private readonly etchedMesh: Mesh;
  private readonly lightMesh: Mesh;
  private readonly swing = { x: 0, y: 0, vx: 0, vy: 0, yaw: 0, pitch: 0, step: 0 };

  constructor() {
    this.shared = {
      uCarry: { value: this.carry },
      uScreen: { value: new Vector2(1, 1) },
      uUp: { value: 0 },
      uFly: { value: 0 },
      uSnap: { value: 0 },
      uWarm: { value: 0 },
      uTime: { value: 0 },
      uBorn: { value: 1 },
      uAlpha: { value: 0 },
      uSolemn: { value: 0 },
    };
    const line = (mode: number) =>
      new ShaderMaterial({
        name: mode ? 'overlay:light' : 'overlay:etched',
        uniforms: { ...this.shared, uMode: { value: mode }, uWidth: { value: 2 }, uPad: { value: mode ? 9 : 2 } },
        vertexShader: LINE_VERTEX,
        fragmentShader: LINE_FRAGMENT,
        transparent: true,
        depthTest: false,
        depthWrite: false,
        blending: CustomBlending,
        blendSrc: OneFactor,
        blendDst: OneMinusSrcAlphaFactor,
        toneMapped: false,
        side: DoubleSide,
      });
    this.etched = line(0);
    this.light = line(1);
    this.pane = new ShaderMaterial({
      name: 'overlay:pane',
      uniforms: {
        uCarry: this.shared.uCarry,
        uWarm: this.shared.uWarm,
        uSnap: this.shared.uSnap,
        uTime: this.shared.uTime,
        uSolemn: this.shared.uSolemn,
        uAlpha: { value: 0 },
        uHalf: { value: new Vector2(PLATE.tanX, PLATE.tanY) },
        uCorners: { value: Array.from({ length: MAX_CORNERS }, () => new Vector2()) },
        uCount: { value: 0 },
        uVignette: { value: 0 },
        uLook: { value: new Vector2() },
        uFog: { value: 1 },
        uGlint: { value: new Vector4() },
        uPixel: { value: 0.001 },
      },
      vertexShader: PANE_VERTEX,
      fragmentShader: PANE_FRAGMENT,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      blending: CustomBlending,
      blendSrc: OneFactor,
      blendDst: OneMinusSrcAlphaFactor,
      toneMapped: false,
      side: DoubleSide,
    });
    const quad = new BufferGeometry();
    quad.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    quad.setIndex([0, 1, 2, 0, 2, 3]);
    const pane = new Mesh(quad, this.pane);
    this.etchedMesh = new Mesh(new BufferGeometry(), this.etched);
    this.lightMesh = new Mesh(new BufferGeometry(), this.light);
    [pane, this.etchedMesh, this.lightMesh].forEach((m, i) => {
      m.name = `overlay:${['pane', 'etched', 'light'][i]}`;
      m.frustumCulled = false;
      m.renderOrder = 9000 + i;
      m.matrixAutoUpdate = false;
      this.group.add(m);
    });
    this.etchedMesh.visible = this.lightMesh.visible = false;
    this.group.name = 'overlay:glass';
  }

  /** Put a drawing on the glass, or clear it. */
  setDrawing(d: Drawing | null, piece?: [number, number][], vignette = false): void {
    this.lines?.dispose();
    this.lines = null;
    this.etchedMesh.visible = this.lightMesh.visible = d !== null;
    const u = this.pane.uniforms as { uCorners: { value: Vector2[] }; uCount: { value: number }; uVignette: { value: number } };
    u.uCount.value = piece ? Math.min(MAX_CORNERS, piece.length) : 0;
    u.uVignette.value = vignette ? 1 : 0;
    if (piece) {
      let area = 0;
      piece.forEach(([x, y], i) => {
        const [bx, by] = piece[(i + 1) % piece.length]!;
        area += x * by - bx * y;
      });
      const ring = area < 0 ? [...piece].reverse() : piece;
      ring.slice(0, MAX_CORNERS).forEach(([x, y], i) => u.uCorners.value[i]!.set(x, y));
    }
    if (!d) return;
    const drawn: number[] = [];
    const r0: number[] = [];
    const r1: number[] = [];
    const meta: number[] = [];
    const owner: number[] = [];
    d.strokes.forEach((s, i) => {
      const seed = (Math.sin(i * 78.233 + 4.1) * 43758.5453) % 1;
      const n = s.uv.length / 2;
      let walked = 0;
      for (let k = 0; k + 1 < n; k++) {
        const len = Math.hypot(s.uv[k * 2 + 2]! - s.uv[k * 2]!, s.uv[k * 2 + 3]! - s.uv[k * 2 + 1]!);
        // Long lines are cut in a few pieces so they can bend toward the truth instead of only pivoting.
        const cuts = Math.max(1, Math.min(6, Math.ceil(len / 0.09)));
        for (let c = 0; c < cuts; c++) {
          const t0 = c / cuts;
          const t1 = (c + 1) / cuts;
          const at = (t: number) => [s.uv[k * 2]! + (s.uv[k * 2 + 2]! - s.uv[k * 2]!) * t, s.uv[k * 2 + 1]! + (s.uv[k * 2 + 3]! - s.uv[k * 2 + 1]!) * t];
          drawn.push(...at(t0), ...at(t1));
          r0.push(...worldAt(d, i, k, t0));
          r1.push(...worldAt(d, i, k, t1));
          const e0 = c > 0 ? 0 : k > 0 ? 1 : 2;
          const e1 = c + 1 < cuts ? 0 : k + 2 < n ? 1 : 2;
          meta.push(Math.abs(seed), (walked + len * t0) / s.length, (walked + len * t1) / s.length, e0 + 3 * e1);
          owner.push(i);
        }
        walked += len;
      }
    });
    const g = new InstancedBufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    g.setAttribute('aDrawn', new InstancedBufferAttribute(new Float32Array(drawn), 4));
    g.setAttribute('aReal0', new InstancedBufferAttribute(new Float32Array(r0), 3));
    g.setAttribute('aReal1', new InstancedBufferAttribute(new Float32Array(r1), 3));
    g.setAttribute('aMeta', new InstancedBufferAttribute(new Float32Array(meta), 4));
    g.setAttribute('aSeen', new InstancedBufferAttribute(new Float32Array(owner.length).fill(1), 1));
    g.instanceCount = owner.length;
    this.lines = g;
    this.strokeOf = new Uint16Array(owner);
    this.seen = new Float32Array(d.strokes.length).fill(1);
    this.etchedMesh.geometry = g;
    this.lightMesh.geometry = g;
  }

  update(dt: number, camera: PerspectiveCamera, screen: { width: number; height: number }, look: { yaw: number; pitch: number }, speed: number, time: number): void {
    const s = this.state;
    const u = this.shared;
    // The glass has weight: it trails a turn a little and bobs with the steps, and is dead still when you are.
    const w = this.swing;
    const turn = Math.atan2(Math.sin(look.yaw - w.yaw), Math.cos(look.yaw - w.yaw));
    const nod = look.pitch - w.pitch;
    w.yaw = look.yaw;
    w.pitch = look.pitch;
    if (Math.abs(turn) < 0.5 && dt > 0) {
      w.vx += -turn * 5.5;
      w.vy += -nod * 5.5;
    }
    const steps = Math.max(1, Math.ceil(dt / 0.008));
    for (let i = 0; i < steps; i++) {
      const h = dt / steps;
      w.vx += (-260 * w.x - 27 * w.vx) * h;
      w.vy += (-260 * w.y - 27 * w.vy) * h;
      w.x += w.vx * h;
      w.y += w.vy * h;
    }
    w.step += speed * dt * 2.6;
    const still = 1 - s.snap;
    const bob = Math.min(1, speed / 5) * still * (1 - s.up * 0.75);
    const lim = (v: number, m: number) => Math.max(-m, Math.min(m, v));
    const down = 1 - ease(s.up);
    this.carry
      .makeTranslation(lim(w.x, 0.05) * still - 0.3 * down + Math.sin(w.step) * 0.006 * bob, lim(w.y, 0.05) * still - 0.62 * down + Math.abs(Math.cos(w.step)) * 0.012 * bob, -1 - 0.12 * down)
      .multiply(tmpA.makeRotationX(-0.95 * down))
      .multiply(tmpA.makeRotationZ(0.16 * down + lim(w.x, 0.05) * 0.5 * still));
    u.uScreen.value.set(screen.width, screen.height);
    u.uUp.value = smoothUp(s.up);
    u.uFly.value = s.fly;
    u.uSnap.value = s.snap;
    u.uWarm.value = s.warm;
    u.uTime.value = time;
    u.uBorn.value = s.born;
    u.uAlpha.value = s.alpha;
    u.uSolemn.value = s.solemn;
    const scale = screen.height / 1080;
    this.etched.uniforms.uWidth!.value = Math.max(1.3, 2.0 * scale);
    this.light.uniforms.uWidth!.value = Math.max(1.6, 2.6 * scale);
    this.light.uniforms.uPad!.value = Math.max(5, 11 * scale);
    const p = this.pane.uniforms as Record<string, { value: unknown }>;
    p.uAlpha!.value = s.paneAlpha;
    (p.uLook!.value as Vector2).set(look.yaw, look.pitch);
    p.uFog!.value = s.fog * (1 - s.warm);
    (p.uGlint!.value as Vector4).set(s.glint.x, s.glint.y, s.glint.strength, 0);
    p.uPixel!.value = (2 * Math.tan((camera.fov * Math.PI) / 360)) / screen.height;
    this.group.visible = s.paneAlpha > 0.002 || s.alpha > 0.002;
    if (this.lines) {
      const a = this.lines.getAttribute('aSeen') as InstancedBufferAttribute;
      const arr = a.array as Float32Array;
      let moved = false;
      const k = 1 - Math.exp(-8 * dt);
      for (let i = 0; i < arr.length; i++) {
        const want = this.seen[this.strokeOf[i]!]!;
        const diff = want - arr[i]!;
        if (Math.abs(diff) < 0.004) continue;
        arr[i]! += diff * k;
        moved = true;
      }
      if (moved) a.needsUpdate = true;
    }
  }

  dispose(): void {
    this.lines?.dispose();
    for (const m of [this.etched, this.light, this.pane]) m.dispose();
  }
}

const tmpA = new Matrix4();
const ease = (t: number) => t * t * (3 - 2 * t);
/** The light only answers when the glass is really up. */
const smoothUp = (t: number) => ease(Math.max(0, Math.min(1, (t - 0.55) / 0.45)));

const v0 = new Vector3();
const v1 = new Vector3();
function worldAt(d: Drawing, stroke: number, k: number, t: number): [number, number, number] {
  const s = d.strokes[stroke]!;
  v0.fromArray(s.p, k * 3);
  v1.fromArray(s.p, k * 3 + 3);
  if (t <= 0) return [v0.x, v0.y, v0.z];
  if (t >= 1) return [v1.x, v1.y, v1.z];
  const sy = Math.sin(d.pose.yaw);
  const cy = Math.cos(d.pose.yaw);
  const cp = Math.cos(d.pose.pitch);
  const f = [sy * cp, Math.sin(d.pose.pitch), -cy * cp];
  const dist = (v: Vector3) => (v.x - d.eye.x) * f[0]! + (v.y - d.eye.y) * f[1]! + (v.z - d.eye.z) * f[2]!;
  const w1 = t / dist(v1);
  const w = w1 / ((1 - t) / dist(v0) + w1);
  return [v0.x + (v1.x - v0.x) * w, v0.y + (v1.y - v0.y) * w, v0.z + (v1.z - v0.z) * w];
}
