/**
 * The campus lamps during a run. The posts, their light on the ground and their glow belong to the light (src/light);
 * this turns single lamps down and up again, and puts everything back when the run is over.
 *
 * The light has no switch per lamp yet, so this reaches for the two places where a lamp's strength is kept: the lamp
 * table all materials read, and the tint of its glow. If either is not there or looks different, the campus simply stays
 * lit and the run is played by the stars on the dark lamps. A dark lamp also gets a hood over its glass, because the
 * heads shine by the hour alone.
 */
import {
  BufferAttribute, BufferGeometry, Color, type DataTexture, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, type Object3D, type Scene, type ShaderMaterial,
} from 'three';
import { U, lcU, samplers } from '../../light/uniforms';
import { pointInRing } from '../../player/collision';
import type { FieldData, FieldLamp } from '../field';
import { glowMaterial } from './glow';

/** Seconds a lamp takes to come up: it flares, then settles. */
const RISE = 0.9;
const flare = (t: number): number => (t <= 0 ? 0 : t >= RISE ? 1 : t < 0.12 ? (t / 0.12) * 2.1 : 1 + 1.1 * (1 - (t - 0.12) / (RISE - 0.12)) ** 2);

/** Not a lamp of the field: the city's, which burn anyway; and the floodlights on the goal, dark until the light is home. */
const CITY = -1;
const GOAL = -2;

/** The light's lamps, as far as the game needs them. */
class Switch {
  private readonly texture: DataTexture;
  private readonly tint: BufferAttribute;
  /** Where each lamp's strength is in the table, its own strength, and its own tint. */
  private readonly slot: Int32Array;
  private readonly strength: Float32Array;
  private readonly tints: Float32Array;
  /** The lamp of the field each one goes with, or CITY or GOAL. */
  readonly of: Int32Array;

  private constructor(glow: Mesh<BufferGeometry>, texture: DataTexture, field: FieldData) {
    this.texture = texture;
    const at = glow.geometry.getAttribute('lamp');
    this.tint = glow.geometry.getAttribute('tint') as BufferAttribute;
    this.tints = Float32Array.from(this.tint.array);
    const data = texture.image.data as Float32Array;
    const n = at.count;
    this.slot = Int32Array.from({ length: n }, (_, i) => (lcU[U.LAMPS2 * 4 + 1]! * texture.image.width + i * 2) * 4 + 3);
    this.strength = Float32Array.from(this.slot, (s) => data[s]!);
    this.of = new Int32Array(n).fill(CITY);
    for (let i = 0; i < n; i++) {
      const [x, z] = [at.getX(i), at.getZ(i)];
      if (Math.abs(data[this.slot[i]! - 3]! - x) > 0.01) throw new Error('the lamp table is laid out differently');
      // Lamps on walks and over doors: the tall ones over streets are the city's and keep burning.
      if (at.getW(i) > 1.7 || !pointInRing(field.outline, x, z)) continue;
      // A floodlight has no glow of its own.
      if (at.getW(i) === 0) {
        this.of[i] = GOAL;
        continue;
      }
      // One that nobody can get to, and one over a door, goes with the nearest that plays.
      let near = Infinity;
      field.lamps.forEach((l, k) => {
        const d = Math.hypot(l.x - x, l.z - z);
        if (d < near) [near, this.of[i]] = [d, k];
      });
    }
  }

  static find(scene: Scene, field: FieldData): Switch | null {
    const glow = scene.getObjectByName('light:lamp-glow') as Mesh<BufferGeometry> | undefined;
    const texture = samplers.lcLamp.value as DataTexture;
    if (!glow || texture.name !== 'light:lamps') return null;
    try {
      return new Switch(glow, texture, field);
    } catch (e) {
      console.warn(`[game] the campus lamps stay lit during a run: ${(e as Error).message}`);
      return null;
    }
  }

  /** `level`: of a lamp of the field, or of GOAL. */
  set(level: (field: number) => number): void {
    const data = this.texture.image.data as Float32Array;
    for (let i = 0; i < this.of.length; i++) {
      if (this.of[i] === CITY) continue;
      const v = level(this.of[i]!);
      data[this.slot[i]!] = this.strength[i]! * v;
      for (let k = 0; k < 3; k++) this.tint.array[i * 3 + k] = this.tints[i * 3 + k]! * v;
    }
    this.texture.needsUpdate = true;
    this.tint.needsUpdate = true;
  }
}

/** Dark glass over the part that shines, by lamp: half its width, and from where to where around the light, m. */
const HEADS: Partial<Record<FieldLamp['head'], [half: number, from: number, to: number]>> = {
  post: [0.22, -0.3, 0.24], lamp_post: [0.215, -0.25, 0.37], globe_lamp: [0.215, -0.08, 0.17], plaza_lamp: [0.215, -0.17, 0.16],
  mall_lamp: [0.335, -0.05, 0.045], mall_lamp_blue: [0.335, -0.05, 0.045],
};

/** A closed drum, 1 wide to each side and 1 high. */
function hood(): BufferGeometry {
  const rings: [number, number][] = [[0, 0], [1, 0], [1, 1], [0, 1]];
  const p: number[] = [];
  const n: number[] = [];
  const S = 8;
  for (let k = 0; k + 1 < rings.length; k++)
    for (let i = 0; i < S; i++) {
      const v = (ring: number, side: number) => {
        const a = (side / S) * Math.PI * 2;
        const [r, y] = rings[ring]!;
        p.push(Math.cos(a) * r, y, Math.sin(a) * r);
        const up = k === 0 ? -1 : k === rings.length - 2 ? 1 : 0;
        n.push(up ? 0 : Math.cos(a), up, up ? 0 : Math.sin(a));
      };
      if (rings[k]![0]) v(k, i), v(k + 1, i + 1), v(k, i + 1);
      if (rings[k + 1]![0]) v(k, i), v(k + 1, i), v(k + 1, i + 1);
    }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3));
  g.setAttribute('normal', new BufferAttribute(new Float32Array(n), 3));
  return g;
}

/** Hoods are drawn this far, m. Beyond it a lantern is a pixel or two. */
const HOODS = 130;

export class Lamps {
  private switch: Switch | null = null;
  private readonly hoods: InstancedMesh;
  private readonly stars: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly look: InstancedBufferAttribute;
  /** Clock at which each lamp goes out and comes up. */
  private readonly off: Float64Array;
  private readonly on: Float64Array;
  private goalOn = Infinity;
  private playing = false;
  private busyUntil = -1;
  private eye = { x: Number.NaN, z: 0 };

  constructor(private readonly scene: Scene, private readonly field: FieldData) {
    const n = field.lamps.length;
    this.off = new Float64Array(n);
    this.on = new Float64Array(n).fill(Infinity);
    this.hoods = new InstancedMesh(hood(), new MeshStandardMaterial({ name: 'game:dark-glass', color: new Color(0.03, 0.036, 0.045), roughness: 0.22, metalness: 0 }), n);
    this.hoods.name = 'game:hoods';
    this.hoods.frustumCulled = false;
    this.hoods.count = 0;

    // A dark lamp waits with a small cold star, brighter where a quarter still needs it.
    const g = new InstancedBufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    g.setAttribute('at', new InstancedBufferAttribute(new Float32Array(field.lamps.flatMap((l) => [l.x, l.groundY + l.height, l.z])), 3));
    this.look = new InstancedBufferAttribute(new Float32Array(n), 1);
    g.setAttribute('look', this.look);
    g.instanceCount = n;
    this.stars = new Mesh(g, glowMaterial({
      name: 'game:stars',
      vertexHead: 'attribute vec3 at; attribute float look; varying vec2 vAt; varying float vPower;',
      vertex: /* glsl */ `
	vec4 p = viewMatrix * vec4( at, 1.0 );
	float d = max( 0.5, - p.z );
	float beat = 0.84 + 0.16 * sin( dClock * 2.6 - ( at.x + at.z ) * 0.045 );
	vAt = position.xy;
	vPower = look * beat * seen( at ) * mix( 0.7, 1.25, smoothstep( 6.0, 40.0, d ) );
	// In front of its hood, on the same line of sight.
	p.xyz *= 1.0 - min( 0.45, d * 0.3 ) / d;
	p.xy += position.xy * max( 0.7, d * 0.019 );
	gl_Position = look > 0.0 ? projectionMatrix * p : vec4( 2.0, 2.0, 2.0, 1.0 );`,
      fragmentHead: 'varying vec2 vAt; varying float vPower;',
      fragment: /* glsl */ `
	float r = length( vAt );
	if ( r > 1.0 ) discard;
	glow = vec3( 0.40, 0.64, 1.0 ) * ( exp( - r * r * 24.0 ) * 1.15 + pow( 1.0 - r, 2.2 ) * 0.42 ) * vPower;`,
    }));
    this.stars.name = 'game:stars';
    this.stars.frustumCulled = false;
    this.stars.renderOrder = 51;
    this.hoods.visible = this.stars.visible = false;
    scene.add(this.hoods, this.stars);
  }

  /** The lamps go out, from `x, z` outward. */
  darken(x: number, z: number, now: number, quick = false): void {
    this.switch ??= Switch.find(this.scene, this.field);
    this.field.lamps.forEach((l, i) => {
      this.off[i] = quick ? -1 : now + Math.hypot(l.x - x, l.z - z) / 170;
      this.on[i] = Infinity;
    });
    this.goalOn = Infinity;
    this.playing = true;
    this.touch(now, quick ? 0 : 6);
  }

  light(i: number, at: number, now: number): void {
    if (this.on[i]! <= at) return;
    this.on[i] = at;
    this.touch(now, at - now + RISE);
  }

  /** Every lamp still dark comes up, in a wave from `x, z`. Returns seconds until the last one burns. */
  wave(x: number, z: number, from: number, speed: number, now: number): number {
    this.goalOn = from - 0.4;
    let last = 0;
    this.field.lamps.forEach((l, i) => {
      const at = from + Math.hypot(l.x - x, l.z - z) / speed;
      this.light(i, at, now);
      last = Math.max(last, at - now + RISE);
    });
    return last;
  }

  /** Back to how the light has them. */
  restore(): void {
    if (!this.playing) return;
    this.playing = false;
    this.switch?.set(() => 1);
    this.hoods.visible = this.stars.visible = false;
  }

  /** `wanted`: does a quarter still need this lamp? */
  update(now: number, x: number, z: number, wanted: (i: number) => boolean): void {
    if (!this.playing) return;
    const changing = now <= this.busyUntil;
    const moved = !(Math.hypot(x - this.eye.x, z - this.eye.z) < 10);
    if (!changing && !moved) return;
    if (changing) this.switch?.set((i) => this.level(i, now));
    const m = new Matrix4();
    this.hoods.count = 0;
    const up = lcU[U.NIGHT * 4 + 1]!;
    this.field.lamps.forEach((l, i) => {
      const dark = this.level(i, now) < 0.05;
      this.look.array[i] = dark ? (wanted(i) ? 1 : 0.3) * up : 0;
      if (dark && Math.hypot(l.x - x, l.z - z) < HOODS) {
        const [half, from, to] = HEADS[l.head] ?? HEADS.post!;
        this.hoods.setMatrixAt(this.hoods.count++, m.makeScale(half, to - from, half).setPosition(l.x, l.groundY + l.height + from, l.z));
      }
    });
    this.look.needsUpdate = true;
    this.hoods.instanceMatrix.needsUpdate = true;
    this.hoods.visible = this.hoods.count > 0;
    this.stars.visible = true;
    this.eye = { x, z };
  }

  get switchable(): boolean {
    return this.switch !== null;
  }

  private level(i: number, now: number): number {
    if (i === GOAL) return now >= this.goalOn ? flare(now - this.goalOn) : 0;
    return now >= this.on[i]! ? flare(now - this.on[i]!) : now < this.off[i]! ? 1 : 0;
  }
  private touch(now: number, seconds: number): void {
    this.busyUntil = Math.max(this.busyUntil, now + seconds + 0.1);
  }

  dispose(): void {
    this.restore();
    for (const o of [this.hoods, this.stars] as Object3D[]) o.removeFromParent();
    this.hoods.geometry.dispose();
    (this.hoods.material as MeshStandardMaterial).dispose();
    this.stars.geometry.dispose();
    this.stars.material.dispose();
  }
}
