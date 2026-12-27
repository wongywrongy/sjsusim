/** Reads a car's file and puts its parts together: body, wheels and swapped parts become one solid and one see-through shape. */
import { BufferAttribute, BufferGeometry, Matrix4, type Mesh, type Object3D, Vector3 } from 'three';
import { AFTERMARKET, type CarMods, STANCES } from './catalog';

/** x: middle of the wheel from the middle of the car; radius and width of its tire. */
export interface Axle { z: number; x: number; radius: number; width: number }
export interface CarModel {
  /** Named parts of the file, each solid and see-through, in the car's own space. */
  parts: Map<string, { solid: BufferGeometry | null; pane: BufferGeometry | null; at: Vector3 }>;
  wheels: Map<string, BufferGeometry>;
  axles: Axle[];
  /** Where the hood turns: height and place of its hinge, and how far it opens, radians; below 0 for a cover that is hinged at its front. */
  hood: [y: number, z: number, angle: number] | null;
  /** Is the near model here, or only the lighter levels? */
  near: boolean;
}
/** What a car's file says about itself. */
export interface CarFacts { axles: [z: number, x: number, radius: number, width?: number][]; radius: number; tire: number; hood?: [y: number, z: number, angle: number] }

/** Nodes the player can move. Their names stay. */
export const MOVING = ['door_L', 'door_R', 'seat_L', 'seat_R', 'steering'] as const;
const ALWAYS = ['body', 'cabin', ...MOVING];
export const LEVELS = 5;
/** The last level whose wheels are seen turning. */
export const WHEELS_TURN = 2;

const NAMES = ['position', 'normal', 'uv', '_surf'] as const;
const KEEP = { position: [Float32Array, 3, false], normal: [Int16Array, 4, true], uv: [Float32Array, 2, false], _surf: [Uint8Array, 4, false] } as const;

/** What a wheel's corners carry instead of a panel number, plus 0..3 for which wheel: what rolls, and what only steers. */
export const ROLLS = 16, STEERS = 20;
/** Added to the panel number of everything on the driver's door of a whole near car. */
export const DOOR = 32;
/** Added to everything on the hood. */
export const HOOD = 64;
/** Added to what is only there while the hood is open: its prop, and in the lighter levels the lid and the opening under it. */
export const OPEN_ONLY = 128;

/** Joins shapes, each moved by its matrix: turns and even scaling. `panel` replaces the panel number of a shape, `plus` is added to it. */
export function join(list: { shape: BufferGeometry; m?: Matrix4; panel?: number; plus?: number }[]): BufferGeometry {
  const count = list.reduce((n, l) => n + l.shape.getAttribute('position').count, 0);
  const out = new BufferGeometry();
  const v = new Vector3();
  for (const name of NAMES) {
    const [Kind, size, unit] = KEEP[name];
    const data = new Kind(count * size);
    let i = 0;
    for (const { shape, m, panel, plus = 0 } of list) {
      const a = shape.getAttribute(name);
      for (let k = 0; k < a.count; k++, i += size) {
        if (name === 'position') v.fromBufferAttribute(a as BufferAttribute, k), m && v.applyMatrix4(m), data.set([v.x, v.y, v.z], i);
        else if (name === 'normal') v.fromBufferAttribute(a as BufferAttribute, k), m && v.transformDirection(m), data.set([Math.round(v.x * 32767), Math.round(v.y * 32767), Math.round(v.z * 32767)], i);
        else for (let c = 0; c < size; c++) data[i + c] = c === 3 ? (panel ?? a.getComponent(k, c)) + plus : a.getComponent(k, c);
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

/** Wheel shapes by node name. */
export function readWheels(root: Object3D, out: CarModel['wheels'] = new Map()): CarModel['wheels'] {
  for (const o of root.children) if (/_(spin|still|stillR|far)_\d$/.test(o.name)) out.set(o.name, join([{ shape: (o as Mesh).geometry }]));
  return out;
}

/** Adds what a file holds to the car: the lighter levels first, the near model when somebody comes close. */
export function readModel(file: Object3D, info: CarFacts, shared: CarModel['wheels'], model?: CarModel): CarModel {
  const into: CarModel = model ?? { parts: new Map(), wheels: new Map(shared), near: false, hood: info.hood ?? null, axles: info.axles.map(([z, x, radius, width]) => ({ z, x, radius, width: width ?? info.tire })) };
  for (const o of file.children) {
    if (/_(spin|still|stillR|far)_\d$/.test(o.name)) continue;
    const got = { solid: [] as { shape: BufferGeometry }[], pane: [] as { shape: BufferGeometry }[] };
    o.traverse((c) => {
      const mesh = c as Mesh;
      if (mesh.isMesh) got[(mesh.material as { name: string }).name === 'pane' ? 'pane' : 'solid'].push({ shape: mesh.geometry });
    });
    into.parts.set(o.name, { solid: got.solid.length ? join(got.solid) : null, pane: got.pane.length ? join(got.pane) : null, at: o.position.clone() });
    if (o.name === 'body') into.near = true;
  }
  readWheels(file, into.wheels);
  return into;
}

/** Radius and width the after-market wheel was drawn at; a type's own ones are drawn at the size of its front tire. */
const SHARED = { radius: 0.325, width: 0.235 };

/** Where a wheel stands: 0 front left, 1 front right, 2 rear left, 3 rear right. The right side is the same wheel turned round. */
export function wheelAt(model: CarModel, mods: CarMods, i: number): Matrix4 {
  const { camber, inset } = STANCES[mods.stance];
  const { z, x, radius, width } = model.axles[i >> 1]!;
  const drawn = AFTERMARKET.includes(mods.rim) ? SHARED : model.axles[0]!;
  const k = radius / drawn.radius, s = i & 1 ? -1 : 1;
  const m = new Matrix4().makeRotationY(s > 0 ? 0 : Math.PI).multiply(new Matrix4().makeRotationZ((camber * Math.PI) / 180)).multiply(new Matrix4().makeScale(k, k, k));
  return m.setPosition(s * (x + (width - drawn.width * k) / 2 - inset), radius, z);      // its outside stays flush with the fender
}

const wingOf = (m: CarMods) => (m.wing === 'duck' ? 'spoiler_duck' : m.wing ? 'spoiler_wing' : '');
const stickersOf = (m: CarMods) => (m.stickers === 'one' ? 'sticker_one' : m.stickers ? 'stickers' : '');
const rims = (m: CarMods) => (m.odd ? `${m.rim}+${m.odd.rim}${m.odd.at}` : m.rim);
/** Cars with the same key share one shape. */
export const keyOf = (m: CarMods, level = 0) =>
  level >= 3 ? '' : (level ? [rims(m), m.stance, wingOf(m)] : [rims(m), m.stance, m.lip, m.exhaust, wingOf(m), m.tape ? 'tape' : '', stickersOf(m)]).join('|');

/** Names of the parts a car shows at a level, without its wheels. Not every type has every part. */
export function partsOf(model: CarModel, m: CarMods, level: number): string[] {
  const extra = level ? (level < 3 ? [wingOf(m)] : []) : [`lip_${m.lip}`, `exhaust_${m.exhaust}`, 'hood', 'bay', wingOf(m), stickersOf(m), ...(m.tape ? ['tape'] : [])];
  return [...(level ? [`far${level}`] : ALWAYS), ...extra.filter((n) => model.parts.has(n))];
}

/** Nodes of wheel `i` at a level: what turns, and what stays still behind it. */
export function wheelParts(model: CarModel, m: CarMods, level: number, i: number): { spin: BufferGeometry; still: BufferGeometry | null } {
  const rim = m.odd?.at === i ? m.odd.rim : m.rim;
  const spin = model.wheels.get(`${rim}_spin_${level}`) ?? model.wheels.get(`${rim}_far_${level}`);
  if (!spin) throw new Error(`no wheel ${rim} at level ${level}`);
  return { spin, still: model.wheels.get(`${rim}_still${i & 1 ? 'R' : ''}_${level}`) ?? null };
}

/** A whole parked car. */
export function assemble(model: CarModel, own: CarMods, level: number): { solid: BufferGeometry; pane: BufferGeometry | null } {
  // far away all cars of a type share one shape: its first wheels, its height as sold
  const first = [...model.wheels.keys()].find((k) => k.endsWith('_far_3') && !AFTERMARKET.some((a) => k.startsWith(`${a}_`)))!.split('_')[0]!;
  const mods: CarMods = level >= 3 ? { ...own, rim: first, stance: 'stock', wing: false, odd: undefined } : own;
  const down = -STANCES[mods.stance].drop;
  const solid: Parameters<typeof join>[0] = [], pane: Parameters<typeof join>[0] = [];
  for (const name of partsOf(model, mods, level)) {
    const p = model.parts.get(name);
    if (!p) throw new Error(`the car has no part "${name}"`);
    const m = new Matrix4().makeTranslation(p.at.x, p.at.y + down, p.at.z);
    const plus = name === 'door_L' ? DOOR : name === 'hood' ? HOOD : 0;
    if (p.solid) solid.push({ shape: p.solid, m, plus });
    if (p.pane) pane.push({ shape: p.pane, m, plus });
  }
  for (let i = 0; i < 4; i++) {
    const m = wheelAt(model, mods, i);
    const w = wheelParts(model, mods, level, i);
    const turns = level <= WHEELS_TURN;
    solid.push({ shape: w.spin, m, ...(turns ? { panel: ROLLS + i } : {}) });
    if (w.still) solid.push({ shape: w.still, m, ...(turns ? { panel: STEERS + i } : {}) });
  }
  return { solid: join(solid), pane: pane.length ? join(pane) : null };
}
