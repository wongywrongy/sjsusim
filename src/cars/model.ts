/** Reads a car's file and puts its parts together: body, wheels and swapped parts become one solid and one see-through shape. */
import { BufferAttribute, BufferGeometry, Matrix4, type Mesh, type Object3D, Vector3 } from 'three';
import { type CarMods, STANCES } from './catalog';

export interface Axle { z: number; x: number }
export interface CarModel {
  /** Named parts of the file, each solid and see-through, in the car's own space. */
  parts: Map<string, { solid: BufferGeometry | null; pane: BufferGeometry | null; at: Vector3 }>;
  wheels: Map<string, BufferGeometry>;
  axles: Axle[];
  radius: number;
}

/** Nodes the player can move. Their names stay. */
export const MOVING = ['door_L', 'door_R', 'seat_L', 'seat_R', 'steering'] as const;
const ALWAYS = ['body', 'cabin', ...MOVING];
export const LEVELS = 4;

const NAMES = ['position', 'normal', 'uv', '_surf'] as const;
const KEEP = { position: [Float32Array, 3, false], normal: [Int16Array, 4, true], uv: [Float32Array, 2, false], _surf: [Uint8Array, 4, false] } as const;

/** Joins shapes, each moved by its matrix. Turns only, no scaling. */
export function join(list: { shape: BufferGeometry; m?: Matrix4 }[]): BufferGeometry {
  const count = list.reduce((n, l) => n + l.shape.getAttribute('position').count, 0);
  const out = new BufferGeometry();
  const v = new Vector3();
  for (const name of NAMES) {
    const [Kind, size, unit] = KEEP[name];
    const data = new Kind(count * size);
    let i = 0;
    for (const { shape, m } of list) {
      const a = shape.getAttribute(name);
      for (let k = 0; k < a.count; k++, i += size) {
        if (name === 'position') v.fromBufferAttribute(a as BufferAttribute, k), m && v.applyMatrix4(m), data.set([v.x, v.y, v.z], i);
        else if (name === 'normal') v.fromBufferAttribute(a as BufferAttribute, k), m && v.transformDirection(m), data.set([Math.round(v.x * 32767), Math.round(v.y * 32767), Math.round(v.z * 32767)], i);
        else for (let c = 0; c < size; c++) data[i + c] = a.getComponent(k, c);
      }
    }
    out.setAttribute(name, new BufferAttribute(data, size, unit));
  }
  const index = new (count > 65535 ? Uint32Array : Uint16Array)(list.reduce((n, l) => n + l.shape.index!.count, 0));
  let i = 0, first = 0;
  for (const { shape } of list) {
    for (let k = 0; k < shape.index!.count; k++) index[i++] = first + shape.index!.getX(k);
    first += shape.getAttribute('position').count;
  }
  out.setIndex(new BufferAttribute(index, 1));
  out.computeBoundingBox();
  out.computeBoundingSphere();
  return out;
}

export const triangles = (g: BufferGeometry | null) => (g ? g.index!.count / 3 : 0);
export const weight = (g: BufferGeometry | null) => (g ? [...Object.values(g.attributes), g.index!].reduce((n, a) => n + (a as BufferAttribute).array.byteLength, 0) : 0);

export function readModel(car: Object3D, wheels: Object3D, info: { axles: [number, number][]; radius: number }): CarModel {
  const parts: CarModel['parts'] = new Map();
  for (const o of car.children) {
    const got = { solid: [] as { shape: BufferGeometry }[], pane: [] as { shape: BufferGeometry }[] };
    o.traverse((c) => {
      const mesh = c as Mesh;
      if (mesh.isMesh) got[(mesh.material as { name: string }).name === 'pane' ? 'pane' : 'solid'].push({ shape: mesh.geometry });
    });
    parts.set(o.name, { solid: got.solid.length ? join(got.solid) : null, pane: got.pane.length ? join(got.pane) : null, at: o.position.clone() });
  }
  const rims: CarModel['wheels'] = new Map();
  for (const o of wheels.children) rims.set(o.name, join([{ shape: (o as Mesh).geometry }]));
  return { parts, wheels: rims, axles: info.axles.map(([z, x]) => ({ z, x })), radius: info.radius };
}

/** Where a wheel stands: 0 front left, 1 front right, 2 rear left, 3 rear right. The right side is the same wheel turned round. */
export function wheelAt(model: CarModel, mods: CarMods, i: number): Matrix4 {
  const { camber, inset } = STANCES[mods.stance];
  const { z, x } = model.axles[i >> 1]!;
  const s = i & 1 ? -1 : 1;
  const m = new Matrix4().makeRotationY(s > 0 ? 0 : Math.PI).multiply(new Matrix4().makeRotationZ((camber * Math.PI) / 180));
  return m.setPosition(s * (x - inset), model.radius, z);
}

/** Cars with the same key share one shape. */
export const keyOf = (m: CarMods) => [m.rim, m.stance, m.lip, m.exhaust, m.wing ? 'wing' : '', m.tape ? 'tape' : '', m.stickers ? 'stickers' : ''].join('|');

/** Names of the parts a car shows at a level, without its wheels. */
export function partsOf(m: CarMods, level: number): string[] {
  if (level) return [`far${level}`, ...(m.wing && level < 3 ? ['spoiler_wing'] : [])];
  return [...ALWAYS, `lip_${m.lip}`, `exhaust_${m.exhaust}`, ...(m.wing ? ['spoiler_wing'] : []), ...(m.tape ? ['tape'] : []), ...(m.stickers ? ['stickers'] : [])];
}

/** Nodes of one wheel at a level: what turns, and what stays still behind it. */
export function wheelParts(model: CarModel, m: CarMods, level: number, right: boolean): { spin: BufferGeometry; still: BufferGeometry | null } {
  const spin = model.wheels.get(`${m.rim}_spin_${level}`) ?? model.wheels.get(`${m.rim}_far_${level}`);
  if (!spin) throw new Error(`no wheel ${m.rim} at level ${level}`);
  return { spin, still: model.wheels.get(`${m.rim}_still${right ? 'R' : ''}_${level}`) ?? null };
}

/** A whole parked car. */
export function assemble(model: CarModel, mods: CarMods, level: number): { solid: BufferGeometry; pane: BufferGeometry | null } {
  const down = -STANCES[mods.stance].drop;
  const solid: Parameters<typeof join>[0] = [], pane: Parameters<typeof join>[0] = [];
  for (const name of partsOf(mods, level)) {
    const p = model.parts.get(name);
    if (!p) throw new Error(`the car has no part "${name}"`);
    const m = new Matrix4().makeTranslation(p.at.x, p.at.y + down, p.at.z);
    if (p.solid) solid.push({ shape: p.solid, m });
    if (p.pane) pane.push({ shape: p.pane, m });
  }
  for (let i = 0; i < 4; i++) {
    const m = wheelAt(model, mods, i);
    const w = wheelParts(model, mods, level, (i & 1) === 1);
    for (const shape of [w.spin, w.still]) if (shape) solid.push({ shape, m });
  }
  return { solid: join(solid), pane: pane.length ? join(pane) : null };
}
