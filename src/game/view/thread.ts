/**
 * The line of light a run leaves on the ground, drawn from the trails in the game's state: one ribbon, one draw call.
 * What hangs behind the last lamp trembles; a lamp ties it down; if the light dies first it falls to embers.
 */
import { BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, Mesh, type Scene, type ShaderMaterial } from 'three';
import type { Trail } from '../game';
import { clock, glowMaterial } from './glow';

/** The color of each line: the first is gold, every line after a loss another one. */
export const LINES = ['#ffbe5c', '#ff6f80', '#b48cff', '#5fc4ff', '#7ff0b6', '#ffe08a', '#ff9ad5'];
/** As the screen shows them, not linear. */
const RGB = LINES.map((c) => new Color(c).convertLinearToSRGB());
const NEVER = 1e9;
/** Points in the buffer: over 9 km of riding. */
const MOST = 6000;

export class Thread {
  readonly mesh: Mesh<BufferGeometry, ShaderMaterial>;
  private n = 0;
  private fixed = 0;
  private dist = 0;
  /** Points of the newest trail drawn so far. */
  private taken = 0;
  private readonly pos = new BufferAttribute(new Float32Array(MOST * 6), 3).setUsage(DynamicDrawUsage);
  /** Side, direction of travel, distance. */
  private readonly info = new BufferAttribute(new Float32Array(MOST * 8), 4).setUsage(DynamicDrawUsage);
  /** Line, clock when tied down, clock when it died, 1 where the ribbon is joined. */
  private readonly life = new BufferAttribute(new Float32Array(MOST * 8), 4).setUsage(DynamicDrawUsage);
  private readonly u = { reveal: { value: NEVER }, lift: { value: 0 }, knot: { value: 0 }, lines: { value: RGB } };

  constructor(scene: Scene, private readonly groundAt: (x: number, z: number) => number) {
    const g = new BufferGeometry();
    g.setAttribute('position', this.pos);
    g.setAttribute('info', this.info);
    g.setAttribute('life', this.life);
    const idx = new Uint32Array((MOST - 1) * 6);
    for (let i = 0; i < MOST - 1; i++) idx.set([i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2], i * 6);
    g.setIndex(new BufferAttribute(idx, 1));
    g.setDrawRange(0, 0);
    this.mesh = new Mesh(g, glowMaterial({
      name: 'game:thread',
      uniforms: this.u,
      vertexHead: /* glsl */ `
attribute vec4 info; attribute vec4 life; uniform float lift;
varying vec4 vInfo; varying vec4 vLife; varying float vHalf; varying float vFar;`,
      vertex: /* glsl */ `
	float d = length( position - cameraPosition );
	vHalf = max( 0.75, d * mix( 0.010, 0.013, lift ) );
	vec3 p = position + vec3( - info.z, 0.0, info.y ) * info.x * vHalf;
	float dead = clamp( ( dClock - life.z ) / 1.5, 0.0, 1.0 );
	// Seen from above, the ride leaves the ground and hangs over the roofs.
	p.y += dead * dead * 0.5 + lift * ( 18.0 + 1.2 * sin( info.w * 0.02 + dClock * 0.8 ) );
	vInfo = info; vLife = life;
	// Not a glare underfoot: it fades in a few meters ahead of the eye.
	vFar = mix( seen( position ) * smoothstep( 1.5, 9.0, d ), 1.0, lift ) * smoothstep( 0.0, 0.6, lcU[ LC_U_NIGHT ].y );
	gl_Position = projectionMatrix * viewMatrix * vec4( p, 1.0 );`,
      fragmentHead: /* glsl */ `
uniform float reveal; uniform float lift; uniform float knot; uniform vec3 lines[ ${LINES.length} ];
varying vec4 vInfo; varying vec4 vLife; varying float vHalf; varying float vFar;
float h1( float n ) { return fract( sin( n * 91.3458 ) * 47453.5453 ); }
float flow1( float x ) { float i = floor( x ); float f = x - i; return mix( h1( i ), h1( i + 1.0 ), f * f * ( 3.0 - 2.0 * f ) ); }`,
      fragment: /* glsl */ `
	if ( vInfo.w > reveal || vLife.w < 0.98 ) discard;
	float s = min( 1.0, abs( vInfo.x ) ) * vHalf;
	float thick = max( 0.05, vHalf * mix( 0.075, 0.17, lift ) );
	float core = exp( - s * s / ( thick * thick ) );
	float wide = pow( max( 0.0, 1.0 - s / vHalf ), 2.2 );
	vec3 tint = lines[ int( mod( vLife.x + 0.5, ${LINES.length}.0 ) ) ];
	float tied = clamp( ( dClock - vLife.y ) * 3.0, 0.0, 1.0 );
	// The loose end takes its light from the last knot and thins out from there.
	if ( vInfo.w >= knot ) tied = max( tied, 1.0 - smoothstep( 0.0, 9.0, vInfo.w - knot ) );
	float live = 0.30 + 0.30 * flow1( vInfo.w * 0.9 - dClock * 7.0 );
	float flash = vLife.y < 5e8 ? exp( - max( 0.0, dClock - vLife.y ) * 3.2 ) : 0.0;
	// Light runs along it toward the newest lamp.
	float run = pow( 0.5 + 0.5 * sin( vInfo.w * 0.22 - dClock * 5.0 ), 8.0 ) * 0.4;
	float power = mix( live, 0.85 + run + flash * 0.7, tied );
	float dead = clamp( ( dClock - vLife.z ) / 1.5, 0.0, 1.0 );
	if ( dead > 0.0 ) power = ( 1.0 - dead ) * step( dead * 1.05, h1( floor( vInfo.w * 2.6 ) ) ) * 1.2;
	// In the end it is drawn again: a bright head, and the line behind it stays.
	float head = reveal < 5e8 ? exp( - ( reveal - vInfo.w ) * 0.045 ) : 0.0;
	power = mix( power, 0.95 + 1.6 * head, lift );
	glow = ( tint * ( wide * mix( 0.17, 0.42, lift ) + core * 0.62 ) + vec3( 1.0, 0.94, 0.82 ) * core * mix( 0.22, 0.45, lift ) * tied ) * power * vFar;`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 48;
    this.mesh.name = 'game:thread';
    this.mesh.visible = false;
    scene.add(this.mesh);
  }

  /** Meters of light laid so far. */
  get length(): number {
    return this.dist;
  }

  /** Whatever the newest trail has that is not drawn yet. */
  follow(t: Trail): void {
    for (; this.taken < t.points.length && this.n < MOST; this.taken++) {
      const [x, z] = t.points[this.taken]!;
      const p = this.taken > 0 ? t.points[this.taken - 1]! : null;
      const d = p ? Math.hypot(x - p[0], z - p[1]) || 1e-3 : 0;
      this.point(x, z, p ? (x - p[0]) / d : 0, p ? (z - p[1]) / d : 0, t.line, d);
    }
    this.mesh.visible = this.n > 1;
  }

  /** Reached a lamp: what was live is there for good. */
  tie(): void {
    this.mark(1);
    this.u.knot.value = this.dist;
  }
  /** The light died: what was live falls apart. */
  die(): void {
    this.mark(2);
    this.fixed = this.n;
  }
  /** A new line begins. */
  cut(): void {
    this.taken = 0;
    this.fixed = this.n;
    this.u.knot.value = this.dist;
  }

  /** Draw a state from scratch: everything tied down is there. */
  load(trails: Trail[]): void {
    this.clear();
    for (const t of trails) {
      this.cut();
      this.follow({ ...t, points: t.points.slice(0, t.knot) });
      this.mark(1, -9);
      this.u.knot.value = this.dist;
    }
  }

  /** Only the first meters of the whole ride, null = all of it. `lift` 0..1 raises it over the roofs. */
  reveal(meters: number | null, lift = 0): void {
    this.u.reveal.value = meters ?? NEVER;
    this.u.lift.value = lift;
  }

  clear(): void {
    this.n = this.fixed = this.dist = this.taken = this.u.knot.value = 0;
    this.reveal(null);
    this.mesh.geometry.setDrawRange(0, 0);
    this.mesh.visible = false;
  }

  private point(x: number, z: number, dx: number, dz: number, line: number, step: number): void {
    this.dist += step;
    const y = this.groundAt(x, z) + 0.1;
    const i = this.n * 2;
    // The first point of a line takes its direction from the second. It is only joined to what comes after it.
    if (step > 0 && this.info.getY(i - 2) === 0 && this.info.getZ(i - 2) === 0) for (const k of [i - 2, i - 1]) this.info.setXYZW(k, k % 2 ? 1 : -1, dx, dz, this.dist - step);
    for (const [k, side] of [[i, -1], [i + 1, 1]] as const) {
      this.pos.setXYZ(k, x, y, z);
      this.info.setXYZW(k, side, dx, dz, this.dist);
      this.life.setXYZW(k, line, NEVER, NEVER, step > 0 ? 1 : this.n > 0 ? 0 : 0.985);
    }
    this.n++;
    const from = Math.max(0, i - 2);
    this.touch(from, i + 2 - from);
    this.mesh.geometry.setDrawRange(0, Math.max(0, this.n - 1) * 6);
  }

  private mark(slot: 1 | 2, at = clock.value): void {
    for (let i = this.fixed * 2; i < this.n * 2; i++) {
      if (slot === 1) this.life.setY(i, at);
      else this.life.setZ(i, at);
    }
    this.touch(this.fixed * 2, (this.n - this.fixed) * 2);
    this.fixed = Math.max(0, slot === 1 ? this.n - 1 : this.n);
  }

  private touch(from: number, count: number): void {
    if (count <= 0) return;
    for (const a of [this.pos, this.info, this.life]) {
      a.addUpdateRange(from * a.itemSize, count * a.itemSize);
      a.needsUpdate = true;
    }
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.dispose();
  }
}
