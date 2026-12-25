/**
 * The light itself: waiting (a warm glow in the head of its lamp), carried (a flame that floats ahead of whoever has it,
 * and the ground it falls on), sent (sparks that leave a woken quarter for Tower Hall) and calling (the shaft over Tower
 * Hall once the campus is joined).
 * How much light is left is read off the flame: big, gold and steady, or small, red and shaking.
 */
import { BufferAttribute, BufferGeometry, CylinderGeometry, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, PlaneGeometry, type Scene, type ShaderMaterial, Vector3 } from 'three';
import { clock, glowMaterial } from './glow';

export class Flame {
  readonly at = new Vector3();
  private readonly flame: Mesh<PlaneGeometry, ShaderMaterial>;
  private readonly pool: Mesh<BufferGeometry, ShaderMaterial>;
  private readonly u = { at: { value: this.at }, power: { value: 1 }, size: { value: 1 }, least: { value: 0.012 }, waits: { value: 0 } };
  private shown = 0;
  private set = false;

  constructor(scene: Scene, private readonly groundAt: (x: number, z: number) => number) {
    this.flame = new Mesh(new PlaneGeometry(2, 2), glowMaterial({
      name: 'game:flame',
      uniforms: this.u,
      covers: true,
      vertexHead: 'uniform vec3 at; uniform float size; uniform float least; uniform float waits; varying vec2 vAt;',
      vertex: /* glsl */ `
	vec4 p = viewMatrix * vec4( at, 1.0 );
	vAt = position.xy;
	// A light that waits is inside its lamp: drawn just in front of the glass, on the same line of sight.
	if ( waits > 0.5 ) p.xyz *= 1.0 - min( 0.45, - p.z * 0.3 ) / max( 0.5, - p.z );
	p.xy += vAt * max( size, - p.z * least );
	gl_Position = projectionMatrix * p;`,
      fragmentHead: 'uniform float power; uniform float waits; varying vec2 vAt;',
      fragment: /* glsl */ `
	float r = min( 1.0, length( vAt ) );
	if ( r >= 1.0 ) discard;
	float low = 1.0 - smoothstep( 0.12, 0.45, power );
	float shake = 1.0 - low * 0.55 * ( 0.5 + 0.5 * sin( dClock * 31.0 + sin( dClock * 13.0 ) * 3.0 ) );
	vec2 q = vAt * vec2( 1.15, vAt.y > 0.0 ? 0.8 : 1.25 );
	float f = dot( q, q );
	vec3 heart = mix( vec3( 1.0, 0.93, 0.74 ), vec3( 1.0, 0.55, 0.30 ), low );
	vec3 skirt = mix( vec3( 1.0, 0.62, 0.24 ), vec3( 1.0, 0.22, 0.12 ), low );
	glow = ( heart * exp( - f * 60.0 ) + skirt * ( exp( - f * 14.0 ) * 0.5 + pow( 1.0 - r, 2.5 ) * 0.2 ) ) * shake * smoothstep( 0.0, 0.06, power );
	// Waiting: a calm, round glow, faint by day and full from dusk on.
	if ( waits > 0.5 ) {
		float dusk = smoothstep( 0.0, 0.5, lcU[ LC_U_NIGHT ].y );
		glow = ( mix( vec3( 1.0, 0.86, 0.58 ), vec3( 1.0, 0.95, 0.84 ), dusk ) * exp( - r * r * 26.0 ) + vec3( 1.0, 0.66, 0.30 ) * pow( 1.0 - r, 2.6 ) * 0.42 ) * mix( 0.62, 0.84, dusk );
	}`,
    }));
    this.flame.name = 'game:flame';
    this.flame.renderOrder = 53;

    // Rings of points that lie on the ground, whatever its shape.
    const RINGS = [0.35, 0.7, 1];
    const AROUND = 14;
    const idx: number[] = [];
    const uv = [0, 0];
    for (const r of RINGS) for (let i = 0; i < AROUND; i++) uv.push(Math.cos((i / AROUND) * Math.PI * 2) * r, Math.sin((i / AROUND) * Math.PI * 2) * r);
    for (let i = 0; i < AROUND; i++) {
      const j = (i + 1) % AROUND;
      idx.push(0, 1 + i, 1 + j);
      for (let k = 0; k + 1 < RINGS.length; k++) idx.push(1 + k * AROUND + i, 1 + (k + 1) * AROUND + i, 1 + (k + 1) * AROUND + j, 1 + k * AROUND + i, 1 + (k + 1) * AROUND + j, 1 + k * AROUND + j);
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array((uv.length / 2) * 3), 3).setUsage(DynamicDrawUsage));
    g.setAttribute('spot', new BufferAttribute(new Float32Array(uv), 2));
    g.setIndex(idx);
    this.pool = new Mesh(g, glowMaterial({
      name: 'game:pool',
      uniforms: this.u,
      vertexHead: 'attribute vec2 spot; varying vec2 vAt;',
      vertex: 'vAt = spot; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 );',
      fragmentHead: 'uniform float power; varying vec2 vAt;',
      fragment: /* glsl */ `
	float r = min( 1.0, length( vAt ) );
	float low = 1.0 - smoothstep( 0.12, 0.45, power );
	float shake = 1.0 - low * 0.4 * ( 0.5 + 0.5 * sin( dClock * 31.0 + sin( dClock * 13.0 ) * 3.0 ) );
	glow = mix( vec3( 1.0, 0.66, 0.32 ), vec3( 0.95, 0.32, 0.18 ), low ) * pow( 1.0 - r, 1.7 ) * 0.34 * shake * smoothstep( 0.0, 0.1, power ) * smoothstep( 0.0, 0.5, lcU[ LC_U_NIGHT ].y );`,
    }));
    this.pool.name = 'game:pool';
    this.pool.renderOrder = 47;
    this.pool.material.polygonOffset = true;
    this.pool.material.polygonOffsetFactor = -2;
    this.pool.material.polygonOffsetUnits = -8;
    for (const m of [this.flame, this.pool]) {
      m.frustumCulled = false;
      m.visible = false;
      scene.add(m);
    }
  }

  /** `power` 0..1. `waiting`: it burns calmly in its lamp until somebody takes it. */
  update(dt: number, x: number, y: number, z: number, power: number, waiting = false): void {
    this.shown += (power - this.shown) * Math.min(1, dt * 9);
    if (waiting || !this.set || Math.hypot(x - this.at.x, z - this.at.z) > 30) {
      this.at.set(x, y, z);
      if (waiting || !this.set) this.shown = power;
      this.set = true;
    } else this.at.lerp(new Vector3(x, y, z), Math.min(1, dt * 9));
    if (!waiting) this.at.y += Math.sin(clock.value * 2.3) * 0.05 * dt * 9;
    const on = this.shown > 0.004;
    this.flame.visible = this.pool.visible = on;
    if (!on) return;
    this.u.power.value = this.shown;
    this.u.waits.value = waiting ? 1 : 0;
    this.u.size.value = waiting ? 0.8 + 0.03 * Math.sin(clock.value * 1.1) : 0.26 + 0.3 * Math.sqrt(this.shown);
    this.u.least.value = waiting ? 0.024 : 0.012;
    const pos = this.pool.geometry.getAttribute('position') as BufferAttribute;
    const spot = this.pool.geometry.getAttribute('spot');
    const reach = 2.4 + 4.2 * Math.sqrt(this.shown);
    for (let i = 0; i < pos.count; i++) {
      const px = this.at.x + spot.getX(i) * reach;
      const pz = this.at.z + spot.getY(i) * reach;
      pos.setXYZ(i, px, this.groundAt(px, pz) + 0.05, pz);
    }
    pos.needsUpdate = true;
  }

  hide(): void {
    this.flame.visible = this.pool.visible = false;
  }

  dispose(): void {
    for (const m of [this.flame, this.pool]) {
      m.removeFromParent();
      m.geometry.dispose();
      m.material.dispose();
    }
  }
}

const TAIL = 22;

export class Sparks {
  static readonly FLIGHT = 2.7;
  private readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly from: InstancedBufferAttribute;
  private readonly over: InstancedBufferAttribute;
  private next = 0;
  private until = -1;

  constructor(scene: Scene, to: Vector3, private readonly slots = 4) {
    const g = new InstancedBufferGeometry();
    const quad = new PlaneGeometry(2, 2);
    g.index = quad.index;
    g.setAttribute('position', quad.getAttribute('position')!);
    // Start point and start time, then the point it leaps toward first; one per bead of the tail.
    this.from = new InstancedBufferAttribute(new Float32Array(slots * TAIL * 4).fill(-1e3), 4).setUsage(DynamicDrawUsage);
    this.over = new InstancedBufferAttribute(new Float32Array(slots * TAIL * 3), 3).setUsage(DynamicDrawUsage);
    g.setAttribute('from', this.from);
    g.setAttribute('over', this.over);
    g.instanceCount = slots * TAIL;
    this.mesh = new Mesh(g, glowMaterial({
      name: 'game:sparks',
      uniforms: { to: { value: to } },
      vertexHead: 'attribute vec4 from; attribute vec3 over; uniform vec3 to; varying vec2 vAt; varying float vA;',
      vertex: /* glsl */ `
	float bead = float( gl_InstanceID % ${TAIL} ) / ${TAIL}.0;
	float t = ( dClock - from.w ) / ${Sparks.FLIGHT.toFixed(2)} - bead * 0.11;
	vA = ( t > 0.0 && t < 1.0 ) ? pow( 1.0 - bead, 1.8 ) * smoothstep( 0.0, 0.10, t ) * ( bead > 0.0 ? 0.45 : 1.0 ) : 0.0;
	// Up and ahead first, where the one who sent it sees it, then over to Tower Hall.
	float e = mix( t, t * t, 0.55 );
	float k = 1.0 - e;
	vec3 p = k * k * k * from.xyz + 3.0 * k * k * e * over + 3.0 * k * e * e * ( to + vec3( 0.0, 46.0, 0.0 ) ) + e * e * e * to;
	vAt = position.xy;
	vec4 mv = viewMatrix * vec4( p, 1.0 );
	mv.xy += position.xy * max( 0.9, - mv.z * 0.014 ) * ( 1.25 - bead );
	gl_Position = vA > 0.0 ? projectionMatrix * mv : vec4( 2.0, 2.0, 2.0, 1.0 );`,
      fragmentHead: 'varying vec2 vAt; varying float vA;',
      fragment: /* glsl */ `
	float r = length( vAt );
	if ( r > 1.0 ) discard;
	glow = ( vec3( 1.0, 0.60, 0.24 ) * pow( 1.0 - r, 2.2 ) * 0.5 + vec3( 1.0, 0.90, 0.70 ) * exp( - r * r * 22.0 ) * 0.9 ) * vA;`,
    }));
    this.mesh.name = 'game:sparks';
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 52;
    this.mesh.visible = false;
    scene.add(this.mesh);
  }

  fly(from: Vector3, over: Vector3): void {
    const slot = this.next++ % this.slots;
    for (let b = 0; b < TAIL; b++) {
      this.from.setXYZW(slot * TAIL + b, from.x, from.y, from.z, clock.value);
      this.over.setXYZ(slot * TAIL + b, over.x, over.y, over.z);
    }
    this.from.needsUpdate = this.over.needsUpdate = true;
    this.until = clock.value + Sparks.FLIGHT * 1.15;
  }

  update(): void {
    this.mesh.visible = clock.value < this.until;
  }
  clear(): void {
    this.until = -1;
  }
  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.dispose();
  }
}

/** A shaft of light over the tower. `power` 0..1 is set by the caller. */
export class Shaft {
  readonly mesh: Mesh<CylinderGeometry, ShaderMaterial>;
  private readonly u = { power: { value: 0 }, at: { value: new Vector3() } };

  constructor(scene: Scene, foot: Vector3) {
    this.u.at.value.copy(foot);
    this.mesh = new Mesh(new CylinderGeometry(5.5, 2.6, 150, 20, 1, true).translate(0, 75, 0), glowMaterial({
      name: 'game:shaft',
      uniforms: this.u,
      vertexHead: 'uniform vec3 at; varying vec3 vN; varying vec3 vP; varying float vH;',
      vertex: /* glsl */ `
	vN = normal; vP = position + at; vH = position.y / 150.0;
	gl_Position = projectionMatrix * viewMatrix * vec4( vP, 1.0 );`,
      fragmentHead: 'uniform float power; varying vec3 vN; varying vec3 vP; varying float vH;',
      fragment: /* glsl */ `
	vec3 v = cameraPosition - vP;
	float edge = abs( dot( normalize( vN.xz ), normalize( v.xz + 1e-4 ) ) );
	float pulse = 0.82 + 0.18 * sin( dClock * 3.0 - vH * 14.0 );
	glow = vec3( 1.0, 0.80, 0.50 ) * pow( edge, 1.6 ) * pow( max( 0.0, 1.0 - vH ), 1.5 ) * 0.36 * pulse * power;`,
    }));
    this.mesh.name = 'game:shaft';
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 49;
    this.mesh.visible = false;
    scene.add(this.mesh);
  }

  set power(v: number) {
    this.u.power.value = v;
    this.mesh.visible = v > 0.004;
  }
  get power(): number {
    return this.u.power.value;
  }
  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.dispose();
  }
}
