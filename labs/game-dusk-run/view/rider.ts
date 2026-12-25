/**
 * The rider (a stand-in figure on a longboard, holding a lantern), the light it carries, and the camera behind it.
 * The ride track and a real character replace the figure; the camera only needs the Run state.
 */
import { AdditiveBlending, BoxGeometry, BufferAttribute, type BufferGeometry, CapsuleGeometry, Color, CylinderGeometry, Group, InstancedBufferGeometry, type Material, Mesh, MeshStandardMaterial, type PerspectiveCamera, PlaneGeometry, PointLight, Quaternion, type Scene, ShaderMaterial, SphereGeometry, Vector3 } from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { CollisionWorld } from '../../../src/player/collision';
import { wrapAngle } from '../../../src/player/state';
import { segmentClear } from '../core/graph';
import { type Run, TUNE } from '../core/rules';
import { U, dress } from './look';

const UP = new Vector3(0, 1, 0);

function tinted(g: BufferGeometry, hex: string): BufferGeometry {
  const c = new Color(hex);
  const n = g.getAttribute('position').count;
  const a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) a.set([c.r, c.g, c.b], i * 3);
  g.setAttribute('color', new BufferAttribute(a, 3));
  g.deleteAttribute('uv');
  return g.index ? g.toNonIndexed() : g;
}
function limb(a: [number, number, number], b: [number, number, number], r: number, hex: string): BufferGeometry {
  const from = new Vector3(...a);
  const to = new Vector3(...b);
  const d = to.clone().sub(from);
  const g = new CapsuleGeometry(r, d.length(), 4, 9);
  g.applyQuaternion(new Quaternion().setFromUnitVectors(UP, d.clone().normalize()));
  g.translate((from.x + to.x) / 2, (from.y + to.y) / 2, (from.z + to.z) / 2);
  return tinted(g, hex);
}
const ball = (p: [number, number, number], r: number, hex: string, sx = 1, sy = 1, sz = 1) => tinted(new SphereGeometry(r, 14, 10).scale(sx, sy, sz).translate(...p), hex);

const HAND = new Vector3(0.02, 1.2, -0.72);
const GLOW = new Vector3(0.02, 0.99, -0.74);

export class Rider {
  readonly group = new Group();
  private readonly body = new Group();
  private readonly board = new Group();
  private readonly lamp: PointLight;
  private readonly flame: ShaderMaterial;
  private readonly glass: MeshStandardMaterial;
  private readonly wisps: ShaderMaterial;
  private lean = 0;
  private crouch = 0;
  private wispPower = 0;
  /** Where the lantern is, in the world. */
  readonly lantern = new Vector3();

  constructor(scene: Scene) {
    const cloth = dress(new MeshStandardMaterial({ vertexColors: true, roughness: 0.85 }), { climb: 5 });
    const jeans = '#232a3a';
    const jacket = '#35586b';
    const skin = '#9a6b4f';
    const figure = mergeGeometries([
      // legs, knees bent toward the chest side
      limb([0.0, 0.2, -0.27], [0.15, 0.5, -0.2], 0.062, jeans),
      limb([0.15, 0.5, -0.2], [0.0, 0.8, -0.02], 0.078, jeans),
      limb([0.0, 0.2, 0.3], [0.17, 0.48, 0.24], 0.062, jeans),
      limb([0.17, 0.48, 0.24], [0.0, 0.8, 0.09], 0.08, jeans),
      ball([0.03, 0.17, -0.28], 0.075, '#e8e2d4', 1.5, 0.62, 0.85),
      ball([0.03, 0.17, 0.31], 0.075, '#e8e2d4', 1.5, 0.62, 0.85),
      // trunk
      limb([0.0, 0.86, 0.03], [0.08, 1.2, -0.05], 0.135, jacket),
      limb([0.06, 1.24, -0.2], [0.08, 1.24, 0.1], 0.085, jacket),
      tinted(new BoxGeometry(0.17, 0.4, 0.28).rotateZ(-0.2).translate(-0.15, 1.07, 0.0), '#b8862e'),
      tinted(new BoxGeometry(0.06, 0.2, 0.2).rotateZ(-0.2).translate(-0.26, 0.98, 0.0), '#96691f'),
      // the arm with the light, and the one that keeps the balance
      limb([0.06, 1.24, -0.2], [0.07, 1.1, -0.47], 0.052, jacket),
      limb([0.07, 1.1, -0.47], [HAND.x, HAND.y, HAND.z + 0.06], 0.045, jacket),
      ball([HAND.x, HAND.y, HAND.z], 0.048, skin),
      limb([0.08, 1.24, 0.12], [0.12, 1.02, 0.36], 0.052, jacket),
      limb([0.12, 1.02, 0.36], [0.06, 1.06, 0.6], 0.045, jacket),
      ball([0.06, 1.06, 0.64], 0.048, skin),
      // head, turned the way it goes
      limb([0.08, 1.27, -0.05], [0.08, 1.36, -0.07], 0.055, skin),
      ball([0.05, 1.3, -0.04], 0.1, jacket, 1.1, 0.62, 1.25),
      ball([0.08, 1.475, -0.1], 0.1, skin, 0.92, 1.18, 1),
      ball([0.075, 1.525, -0.085], 0.112, '#6f2f2c', 0.98, 0.82, 1.06),
    ])!;
    this.body.add(new Mesh(figure, cloth as Material));

    const deck = mergeGeometries([
      tinted(new BoxGeometry(0.23, 0.022, 0.86).translate(0, 0.125, 0), '#5b3c22'),
      tinted(new CylinderGeometry(0.115, 0.115, 0.022, 14, 1, false, 0, Math.PI * 2).translate(0, 0.125, -0.43), '#5b3c22'),
      tinted(new CylinderGeometry(0.115, 0.115, 0.022, 14).translate(0, 0.125, 0.43), '#5b3c22'),
      ...[-0.33, 0.33].flatMap((z) => [-0.1, 0.1].map((x) => tinted(new CylinderGeometry(0.036, 0.036, 0.05, 10).rotateZ(Math.PI / 2).translate(x, 0.037, z), '#d9cfae'))),
    ])!;
    this.board.add(new Mesh(deck, cloth as Material));

    // The lantern.
    const cage = mergeGeometries([
      tinted(new CylinderGeometry(0.03, 0.055, 0.04, 8).translate(GLOW.x, GLOW.y + 0.11, GLOW.z), '#171513'),
      tinted(new CylinderGeometry(0.06, 0.06, 0.025, 8).translate(GLOW.x, GLOW.y - 0.1, GLOW.z), '#171513'),
      limb([GLOW.x, GLOW.y + 0.13, GLOW.z], [HAND.x, HAND.y - 0.03, HAND.z], 0.006, '#171513'),
    ])!;
    this.body.add(new Mesh(cage, cloth as Material));
    this.glass = new MeshStandardMaterial({ color: 0x3a3128, emissive: new Color(1, 0.7, 0.36), emissiveIntensity: 4, roughness: 0.3 });
    const glass = new Mesh(new SphereGeometry(0.068, 12, 10).scale(1, 1.35, 1), this.glass);
    glass.position.copy(GLOW);
    this.body.add(glass);
    this.lamp = new PointLight(new Color(1, 0.62, 0.3), 6, 17, 1.15);
    this.lamp.position.copy(GLOW).add(new Vector3(0.05, 0.25, -0.35));
    this.body.add(this.lamp);

    this.flame = new ShaderMaterial({
      uniforms: { power: { value: 1 }, dClock: U.dClock },
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      vertexShader: /* glsl */ `
        uniform float power; varying vec2 vQ;
        void main() { vQ = position.xy; vec4 mv = modelViewMatrix * vec4(0.0, 0.0, 0.0, 1.0); mv.xy += position.xy * (0.22 + 0.72 * power); mv.z += 0.2; gl_Position = projectionMatrix * mv; }`,
      fragmentShader: /* glsl */ `
        uniform float power; varying vec2 vQ;
        void main() {
          float r = length(vQ); if (r > 1.0) discard;
          vec3 c = vec3(1.0, 0.52, 0.16) * pow(1.0 - r, 2.2) * 0.42 + vec3(1.0, 0.80, 0.50) * exp(-r * r * 34.0) * 0.8;
          gl_FragColor = vec4(c * (0.12 + 0.88 * power), 1.0);
        }`,
    });
    const halo = new Mesh(new PlaneGeometry(2, 2), this.flame);
    halo.position.copy(GLOW);
    halo.renderOrder = 22;
    halo.frustumCulled = false;
    this.body.add(halo);
    this.group.add(this.board, this.body);
    this.group.name = 'dusk:rider';
    scene.add(this.group);

    // Wisps lean out of the lantern toward the next dark lamp (or, once it is out, toward the nearest burning one).
    const quad = new PlaneGeometry(2, 2);
    const g = new InstancedBufferGeometry();
    g.index = quad.index;
    g.setAttribute('position', quad.getAttribute('position')!);
    g.instanceCount = 16;
    this.wisps = new ShaderMaterial({
      uniforms: { dClock: U.dClock, from: { value: new Vector3() }, way: { value: new Vector3(0, 0, -1) }, power: { value: 0 }, tint: { value: new Color(1, 0.8, 0.5) } },
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      vertexShader: /* glsl */ `
        uniform float dClock; uniform vec3 from; uniform vec3 way; uniform float power; varying vec2 vQ; varying float vA;
        void main() {
          float i = float(gl_InstanceID);
          float t = fract(dClock * 0.75 + i / 16.0 + fract(sin(i * 12.9) * 43.7) * 0.05);
          vec3 side = vec3(-way.z, 0.0, way.x);
          vec3 p = from + way * (0.3 + t * 5.6) + side * sin(t * 7.0 + i * 2.4) * 0.22 * t + vec3(0.0, sin(t * 5.0 + i) * 0.16 + t * 0.25, 0.0);
          vA = power * smoothstep(0.0, 0.12, t) * pow(1.0 - t, 1.2);
          vQ = position.xy;
          vec4 mv = viewMatrix * vec4(p, 1.0);
          mv.xy += position.xy * (0.05 + 0.06 * (1.0 - t));
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        uniform vec3 tint; varying vec2 vQ; varying float vA;
        void main() {
          float r = length(vQ); if (r > 1.0) discard;
          gl_FragColor = vec4(tint * pow(1.0 - r, 1.6) * 1.25 * vA, 1.0);
        }`,
    });
    const wisps = new Mesh(g, this.wisps);
    wisps.frustumCulled = false;
    wisps.renderOrder = 23;
    scene.add(wisps);
  }

  /** `hint` = unit direction on the ground, or null. */
  update(dt: number, r: Run, p: Vector3, heading: number, hint: [number, number] | null): void {
    const k = 1 - Math.exp(-9 * dt);
    const fast = Math.min(1, r.speed / (TUNE.cruise + TUNE.flowSpeed));
    const wantLean = Math.atan((r.turn * r.speed) / 9.81) * 0.8;
    this.lean += (Math.max(-0.62, Math.min(0.62, wantLean)) - this.lean) * (dt > 0 ? k : 1);
    this.crouch += (fast * 0.1 + r.slide * 0.07 - this.crouch) * (dt > 0 ? k : 1);
    this.group.position.copy(p);
    this.group.rotation.set(0, -heading, 0);
    this.board.rotation.set(0, -Math.sign(r.turn) * r.slide * 0.6, -this.lean * 0.35);
    this.body.rotation.set(-0.05 - fast * 0.09, 0, -this.lean);
    this.body.position.set(0, -this.crouch, 0);
    this.body.scale.set(1, 1 - this.crouch * 0.35, 1);

    const t = U.dClock.value;
    // Low light gutters.
    const low = r.light > 0 && r.light < 0.34 ? 1 - r.light / 0.34 : 0;
    // Wind on the flame: it burns down faster at speed (rules.ts), and it shows.
    const wind = Math.max(0, Math.min(1, (r.speed - TUNE.cruise) / TUNE.flowSpeed));
    const flicker = 1 - low * (0.32 + 0.32 * Math.sin(t * 31) * Math.sin(t * 17.3)) - 0.03 * Math.sin(t * 9) - wind * 0.09 * (0.5 + 0.5 * Math.sin(t * 23) * Math.sin(t * 13.7));
    const power = r.light > 0 ? (0.24 + 0.76 * Math.pow(r.light, 0.8)) * flicker : 0;
    this.lamp.intensity = 0.12 + 6.4 * power;
    this.glass.emissiveIntensity = 0.12 + 5 * power;
    this.flame.uniforms.power!.value = power;
    this.group.updateMatrixWorld();
    this.lantern.copy(GLOW).applyMatrix4(this.body.matrixWorld);

    const want = hint ? 1 : 0;
    this.wispPower += (want - this.wispPower) * (1 - Math.exp(-2.5 * dt));
    this.wisps.uniforms.power!.value = this.wispPower;
    (this.wisps.uniforms.from!.value as Vector3).copy(this.lantern);
    if (hint) (this.wisps.uniforms.way!.value as Vector3).set(hint[0], 0, hint[1]);
  }
}

/** Behind and a little above, wider with speed, leaning into turns, never inside a wall. */
export class Chase {
  private yaw = 0;
  private dist = 5.6;
  private fov = 64;
  private roll = 0;
  private kick = 0;
  private shake = 0;
  readonly position = new Vector3();
  readonly quaternion = new Quaternion();

  constructor(
    private readonly walls: CollisionWorld,
    private readonly groundAt: (x: number, z: number) => number,
  ) {}

  pulse(v: number): void {
    this.kick = Math.min(1, this.kick + v);
  }
  hit(v: number): void {
    this.shake = Math.min(1, v);
  }

  update(dt: number, r: Run, p: Vector3, lookPitch: number, snap: boolean): void {
    const k = (rate: number) => (snap ? 1 : 1 - Math.exp(-rate * dt));
    this.yaw = wrapAngle(this.yaw + wrapAngle(r.aim - this.yaw) * k(10));
    const fast = Math.min(1.15, r.speed / (TUNE.cruise + TUNE.flowSpeed));
    this.kick *= Math.exp(-3.2 * dt);
    this.shake *= Math.exp(-7 * dt);
    this.fov += (63 + 15 * Math.pow(fast, 1.6) + this.kick * 5 - this.fov) * k(5);
    this.roll += (-r.turn * Math.min(1, r.speed / 9) * 0.026 - this.roll) * k(6);
    const tilt = Math.max(-0.18, Math.min(1.1, 0.2 - lookPitch));
    const want = 5.3 + fast * 0.7;
    const sx = Math.sin(this.yaw);
    const sz = -Math.cos(this.yaw);
    // Pull in when a wall is behind the rider.
    let clear = want;
    const reach = want * Math.cos(tilt);
    for (let f = 1; f > 0.15; f -= 0.12) {
      clear = want * f;
      if (segmentClear(this.walls, [p.x, p.z], [p.x - sx * reach * f, p.z - sz * reach * f], 0.28)) break;
    }
    this.dist += (clear - this.dist) * (clear < this.dist ? k(22) : k(3));
    const flat = this.dist * Math.cos(tilt);
    const x = p.x - sx * flat;
    const z = p.z - sz * flat;
    const y = Math.max(this.groundAt(x, z) + 0.45, p.y + 1.42 + this.dist * Math.sin(tilt));
    const t = U.dClock.value;
    this.position.set(x, y + Math.sin(t * 57) * 0.09 * this.shake, z);
    this.quaternion.setFromAxisAngle(UP, -this.yaw);
    const pitch = -(tilt - 0.085) + Math.sin(t * 71) * 0.012 * this.shake;
    this.quaternion.multiply(new Quaternion().setFromAxisAngle(new Vector3(1, 0, 0), pitch));
    this.quaternion.multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), this.roll));
  }

  apply(camera: PerspectiveCamera): void {
    camera.position.copy(this.position);
    camera.quaternion.copy(this.quaternion);
    this.lens(camera, this.fov);
  }
  lens(camera: PerspectiveCamera, fov: number): void {
    // Portrait phones need a taller lens to see the same width.
    const v = camera.aspect < 1 ? Math.min(96, fov * 1.25) : fov;
    if (Math.abs(camera.fov - v) > 0.01) {
      camera.fov = v;
      camera.updateProjectionMatrix();
    }
  }
}
