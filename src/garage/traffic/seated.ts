/**
 * Whoever sits at the wheel of a car that drives, or sits in it on the phone: head, shoulders, arms and hands, as much as
 * one sees through the glass. One mesh for all of them, one draw. Only draws; the cars are ParkedCar and `Sitter` is plain.
 * Car space as in src/cars: +x to its left, +y up, +z ahead.
 */
import { BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshStandardMaterial, Vector3 } from 'three';
import { STANCES, TYPES } from '../../cars/catalog';
import { standing } from '../../cars/index';
import type { ParkedCar } from '../../streets';
import { takeGarageLight } from '../light';

/** Colors, as hex numbers. */
export interface Look { skin: number; hair: number; top: number }
export interface Sitter {
  car: ParkedCar;
  look: Look;
  /** Where the head is turned: radians to the left. */
  turn: number;
  /** 0 both hands on the wheel, 1 the right one at the ear. */
  phone: number;
}
/** Seats in the mesh, and how far away one still sees somebody inside. */
const ROOM = 24, FAR = 60;
const PART = { skin: 0, hair: 1, top: 2, dark: 3 } as const;
/** Neck, about which the head turns. */
const NECK = [0, 0.63, -0.12] as const;

type P3 = readonly [number, number, number];
/** Everything from the seat, twice: at the wheel, and with the phone. Same corners in the same order. */
function body(phone: boolean): { at: number[]; part: number[]; index: number[] } {
  const at: number[] = [], part: number[] = [], index: number[] = [];
  /** Rings of `sides` corners around a line of points, each with its half width and half depth. */
  const tube = (points: P3[], r: [number, number][], kind: number, sides = 8): void => {
    const first = at.length / 3;
    points.forEach((p, i) => {
      const a = points[Math.max(0, i - 1)]!, b = points[Math.min(points.length - 1, i + 1)]!;
      const d = new Vector3(b[0] - a[0], b[1] - a[1], b[2] - a[2]).normalize();
      const x = new Vector3(1, 0, 0).addScaledVector(d, -d.x);
      if (x.lengthSq() < 0.05) x.set(0, 1, 0).addScaledVector(d, -d.y);
      x.normalize();
      const y = new Vector3().crossVectors(d, x);
      for (let k = 0; k < sides; k++) {
        const t = (2 * Math.PI * k) / sides, [w, h] = r[i]!;
        at.push(p[0] + x.x * Math.cos(t) * w + y.x * Math.sin(t) * h, p[1] + x.y * Math.cos(t) * w + y.y * Math.sin(t) * h, p[2] + x.z * Math.cos(t) * w + y.z * Math.sin(t) * h);
        part.push(kind);
      }
      if (i) for (let k = 0; k < sides; k++) {
        const q = first + (i - 1) * sides, n = (k + 1) % sides;
        index.push(q + k, q + n, q + sides + k, q + n, q + sides + n, q + sides + k);
      }
    });
    for (const [ring, flip] of [[first, true], [first + (points.length - 1) * sides, false]] as const) for (let k = 1; k + 1 < sides; k++) index.push(ring, flip ? ring + k + 1 : ring + k, flip ? ring + k : ring + k + 1);
  };
  const ball = (c: P3, r: P3, kind: number, rows = 6, sides = 10): void => {
    const pts: P3[] = [], rs: [number, number][] = [];
    for (let i = 0; i <= rows; i++) {
      const t = Math.PI * (0.06 + (0.88 * i) / rows);
      pts.push([c[0], c[1] - r[1] * Math.cos(t), c[2]]);
      rs.push([r[0] * Math.sin(t), r[2] * Math.sin(t)]);
    }
    tube(pts, rs, kind, sides);
  };
  // hips to shoulders, leaning back a little
  tube([[0, 0.02, -0.03], [0, 0.2, -0.05], [0, 0.4, -0.09], [0, 0.52, -0.115], [0, 0.59, -0.12]], [[0.17, 0.12], [0.16, 0.115], [0.19, 0.12], [0.185, 0.095], [0.075, 0.06]], PART.top, 10);
  tube([[0, 0.57, -0.12], [0, 0.68, -0.105]], [[0.05, 0.052], [0.05, 0.052]], PART.skin);
  ball([0, 0.765, -0.085], [0.074, 0.118, 0.094], PART.skin);
  ball([0, 0.742, 0.006], [0.011, 0.02, 0.014], PART.skin, 3, 6);
  for (const side of [1, -1]) ball([0.074 * side, 0.762, -0.09], [0.008, 0.026, 0.017], PART.skin, 3, 6);
  // a cap of hair over the back and the top, down to the hairline
  ball([0, 0.815, -0.1], [0.081, 0.088, 0.1], PART.hair);
  ball([0, 0.77, -0.12], [0.078, 0.095, 0.078], PART.hair);
  for (const side of [1, -1]) {
    tube([[0.1 * side, 0.06, 0.02], [0.13 * side, 0.13, 0.22], [0.15 * side, 0.15, 0.42]], [[0.085, 0.08], [0.075, 0.07], [0.06, 0.06]], PART.dark);
    const up = phone && side < 0;
    const shoulder: P3 = [0.175 * side, 0.52, -0.11], elbow: P3 = up ? [-0.3, 0.36, 0.08] : [0.25 * side, 0.32, 0.09], hand: P3 = up ? [-0.115, 0.735, -0.03] : [0.165 * side, 0.43, 0.345];
    const wrist = hand.map((x, i) => x + (elbow[i]! - x) * 0.24) as unknown as P3;
    tube([shoulder, elbow, wrist], [[0.058, 0.058], [0.046, 0.046], [0.032, 0.032]], PART.top, 6);
    tube([wrist, hand, hand.map((x, i) => x + (x - wrist[i]!) * 0.5) as unknown as P3], [[0.024, 0.028], [0.036, 0.044], [0.022, 0.03]], PART.skin, 6);
  }
  // the phone lies on the seat until somebody calls
  const p: P3 = phone ? [-0.092, 0.75, -0.05] : [-0.25, 0.03, 0.05];
  tube([[p[0], p[1] - 0.07, p[2] + 0.03], [p[0], p[1] + 0.07, p[2] - 0.02]], [[0.006, 0.036], [0.006, 0.036]], PART.dark, 4);
  return { at, part, index };
}

export function sitterShape(): BufferGeometry {
  const wheel = body(false), call = body(true), g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(wheel.at), 3));
  g.setAttribute('aCall', new BufferAttribute(new Float32Array(call.at), 3));
  g.setAttribute('aPart', new BufferAttribute(new Uint8Array(wheel.part), 1));
  g.setIndex(wheel.index);
  g.computeVertexNormals();
  return g;
}

export class Seated {
  readonly mesh: InstancedMesh;
  private readonly own: Record<'iSkin' | 'iHair' | 'iTop' | 'iPose', InstancedBufferAttribute>;
  private readonly m = new Matrix4();
  private readonly color = new Color();

  constructor() {
    const g = sitterShape(), add = (n: string, size: number) => {
      const a = new InstancedBufferAttribute(new Float32Array(ROOM * size), size).setUsage(DynamicDrawUsage);
      g.setAttribute(n, a);
      return a;
    };
    this.own = { iSkin: add('iSkin', 3), iHair: add('iHair', 3), iTop: add('iTop', 3), iPose: add('iPose', 2) };
    const m = new MeshStandardMaterial({ roughness: 0.85 });
    m.name = 'garage:drivers';
    m.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>
attribute vec3 aCall; attribute float aPart; attribute vec3 iSkin; attribute vec3 iHair; attribute vec3 iTop; attribute vec2 iPose;
varying vec3 vSitter; varying vec4 vFace;`)
        .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
	float turnBy = position.y > 0.655 && aPart < 1.5 ? iPose.x : 0.0;
	float turnC = cos( turnBy ), turnS = sin( turnBy );
	objectNormal.xz = vec2( objectNormal.x * turnC + objectNormal.z * turnS, objectNormal.z * turnC - objectNormal.x * turnS );`)
        .replace('#include <begin_vertex>', `vec3 transformed = mix( position, aCall, iPose.y );
	vec2 fromNeck = transformed.xz - vec2( ${NECK[0].toFixed(2)}, ${NECK[2].toFixed(2)} );
	transformed.xz += vec2( fromNeck.x * turnC + fromNeck.y * turnS, fromNeck.y * turnC - fromNeck.x * turnS ) - fromNeck;
	vSitter = aPart < 0.5 ? iSkin : aPart < 1.5 ? iHair : aPart < 2.5 ? iTop : vec3( 0.018, 0.02, 0.026 );
	vFace = vec4( position, aPart < 0.5 && position.y > 0.65 && position.z > -0.06 ? 1.0 : 0.0 );`);
      shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vSitter; varying vec4 vFace;').replace('#include <color_fragment>', `diffuseColor.rgb = mix( vSitter, vec3( dot( vSitter, vec3( 0.3, 0.59, 0.11 ) ) ), 0.25 );
	if ( vFace.w > 0.99 ) {
		vec2 f = vec2( abs( vFace.x ), vFace.y );
		float eye = length( ( f - vec2( 0.029, 0.776 ) ) / vec2( 0.0135, 0.0065 ) ), brow = length( ( f - vec2( 0.03, 0.795 ) ) / vec2( 0.019, 0.004 ) ), mouth = length( ( f - vec2( 0.0, 0.703 ) ) / vec2( 0.024, 0.0055 ) );
		diffuseColor.rgb *= mix( 0.72, 1.0, smoothstep( 1.0, 2.2, eye ) );
		diffuseColor.rgb = mix( mix( vec3( 0.55 ), vec3( 0.02 ), 1.0 - smoothstep( 0.0045, 0.0065, abs( f.x - 0.029 ) ) ), diffuseColor.rgb, smoothstep( 0.8, 1.1, eye ) );
		diffuseColor.rgb = mix( vec3( 0.03, 0.022, 0.018 ), diffuseColor.rgb, 0.25 + 0.75 * smoothstep( 0.8, 1.2, brow ) );
		diffuseColor.rgb *= mix( vec3( 0.62, 0.42, 0.42 ), vec3( 1.0 ), smoothstep( 0.7, 1.2, mouth ) );
	}`);
    };
    takeGarageLight(m);
    this.mesh = new InstancedMesh(g, m, ROOM);
    this.mesh.name = 'garage:drivers';
    this.mesh.count = 0;
    this.mesh.frustumCulled = false;
    this.mesh.receiveShadow = true;
    this.mesh.instanceMatrix.setUsage(DynamicDrawUsage);
  }

  /** From a car to somebody on its driver's seat. */
  static seat(car: ParkedCar, m: Matrix4): Matrix4 {
    const s = TYPES[car.car!.type].seat;
    standing(car.car!, m);
    m.multiply(shift.makeTranslation(s[0], s[1] - STANCES[car.car!.mods.stance].drop, s[2]));
    // small people drive low cars, or they lean back: nobody's head comes through the roof
    return m.scale(size.setScalar(Math.min(1, (TYPES[car.car!.type].height - 0.07 - s[1]) / 0.9)));
  }

  /** `not`: those who are drawn as people of the campus. */
  update(sitters: Iterable<Sitter>, eye: { x: number; y: number; z: number }, not: ReadonlySet<Sitter>): void {
    let n = 0;
    const { mesh, own, m, color } = this, put = (a: InstancedBufferAttribute, hex: number) => color.setHex(hex).toArray(a.array, n * 3);
    for (const sitter of sitters) {
      const { car, look, turn, phone } = sitter;
      if (n >= ROOM) break;
      if (not.has(sitter)) continue;
      if (Math.hypot(car.x - eye.x, car.y - eye.y, car.z - eye.z) > FAR) continue;
      Seated.seat(car, m);
      mesh.setMatrixAt(n, m);
      put(own.iSkin, look.skin), put(own.iHair, look.hair), put(own.iTop, look.top);
      own.iPose.setXY(n++, turn, phone);
    }
    mesh.count = n;
    mesh.visible = n > 0;
    if (!n) return;
    mesh.instanceMatrix.needsUpdate = true;
    for (const a of Object.values(own)) a.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    (this.mesh.material as MeshStandardMaterial).dispose();
    this.mesh.dispose();
  }
}
const shift = new Matrix4(), size = new Vector3();
