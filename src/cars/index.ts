/**
 * The new cars (part D1). `loadCars` reads the files once; `field` draws any number of parked cars, one draw call per
 * shape and level; `driveable` gives one car as separate named parts, for the player to open, sit in and drive.
 */
import { Color, DataTexture, DynamicDrawUsage, Group, InstancedBufferAttribute, InstancedMesh, type BufferGeometry, type Material, Matrix4, PlaneGeometry, Quaternion, Vector3 } from 'three';
import type { AppContext } from '../app/context';
import type { QualityLevel } from '../../shared/types';
import { type CarState, type CarType, FINISHES, PANELS, STANCES, TYPES } from './catalog';
import { createCarMaterial, createPaneMaterial } from './material';
import { type CarFacts, type CarModel, LEVELS, MOVING, WHEELS_TURN, assemble, join, keyOf, partsOf, readModel, readWheels, triangles, weight, wheelAt, wheelParts } from './model';
import { loadShape, loadSheet } from './pictures';
import { createContactMaterial } from '../streets/cars/material';

type Each = [number, number, number, number, number];
/** The lightest level: also what throws every car's shadow. */
const LAST = LEVELS - 1;
/** Meters up to which each level is drawn, how many cars get it at most, and how many get a patch of shade. */
export const SHARE: Record<QualityLevel, { reach: Each; most: Each; shade: number }> = {
  low: { reach: [3, 8, 22, 50, 100], most: [1, 2, 6, 12, 40], shade: 20 },
  medium: { reach: [6, 16, 42, 90, 220], most: [1, 3, 10, 26, 120], shade: 40 },
  high: { reach: [10, 30, 80, 200, 480], most: [3, 8, 30, 90, 320], shade: 120 },
};
const ATTRIBUTES = { carPaint: 4, carSecond: 4, carState: 4, carWear: 4 } as const;
/** Only for the levels whose wheels turn, and the near glass, for the door and the hood. */
const WHEELS = { carWheels: 4, carRoll: 4, carHood: 4 } as const;
const WHERE = { ...PANELS, satin: 7, stripe: 8 } as const;

/** How far a door opens, radians, and up to where one may be seen open, meters. */
const DOOR_OPEN = 1.1, DOOR_SEEN = 12;
/** Up to where the nearest open hood shows a real engine under it, meters. */
const BAY_SEEN = 9;
const fail = (why: string): never => { throw new Error(why); };
const color = new Color();
/** What one car tells the shader, in the order of ATTRIBUTES. */
export function look(s: CarState): number[][] {
  const { head, tail, brake, left, right, reverse } = s.lights;
  const lights = (head ? 1 : 0) + (tail ? 2 : 0) + (brake ? 4 : 0) + (left ? 8 : 0) + (right ? 16 : 0) + (reverse ? 32 : 0);
  const a = color.setHex(s.paint).toArray();
  const b = s.second ? color.setHex(s.second.color).toArray() : [0, 0, 0];
  return [[...a, s.metallic ? 1 : 0], [...b, s.second ? WHERE[s.second.on] : 0], [s.dirt, s.tint, s.plate + 4 * lights + 256 * (s.mods.words ?? 0), s.open], [s.dent, FINISHES.indexOf(s.mods.finish) + (s.mods.redBrakes ? 8 : 0) + 16 * Math.round(7 * (s.faded ?? 0))]];
}

const UP = new Vector3(0, 1, 0);
export function standing(s: CarState, out = new Matrix4()): Matrix4 {
  const turn = new Quaternion().setFromUnitVectors(UP, new Vector3(-s.slope[0], 1, -s.slope[1]).normalize()).multiply(new Quaternion().setFromAxisAngle(UP, s.yaw));
  return out.compose(new Vector3(s.x, s.y, s.z), turn, new Vector3(1, 1, 1));
}

/** A shape drawn many times. Its geometry shares the arrays of `shape` and brings its own instance data. */
function many(shape: BufferGeometry, material: Material, count: number, name: string, wheels = false): InstancedMesh {
  const g = shape.clone();
  for (const k of Object.keys(shape.attributes)) g.setAttribute(k, shape.getAttribute(k));
  g.setIndex(shape.index);
  for (const [k, size] of Object.entries(wheels ? { ...ATTRIBUTES, ...WHEELS } : ATTRIBUTES)) g.setAttribute(k, new InstancedBufferAttribute(new Float32Array(count * size), size).setUsage(DynamicDrawUsage));
  const mesh = new InstancedMesh(g, material, count);
  mesh.name = name;
  mesh.receiveShadow = true;
  mesh.count = 0;
  return mesh;
}
const KEYS = [...Object.keys(ATTRIBUTES), ...Object.keys(WHEELS)];
function put(mesh: InstancedMesh, i: number, m: Matrix4, values: number[][]): void {
  mesh.setMatrixAt(i, m);
  KEYS.forEach((k, n) => {
    const a = mesh.geometry.getAttribute(k) as InstancedBufferAttribute | undefined;
    if (!a) return;
    a.set(values[n]!, i * a.itemSize);
    a.needsUpdate = true;
  });
  mesh.instanceMatrix.needsUpdate = true;
}

export interface CarNumbers { cars: number; shown: number[]; draws: number; triangles: number; textureMB: number; geometryMB: number }
/** Where a car stands as the player sees it now. */
export interface Place {
  /** Not farther than this, meters; 0: hidden. */
  reach: number;
  /** Under a deck: no sun to keep off the ground, so no shadow. */
  roofed: boolean;
}
export interface FieldOptions {
  /** Hides cars behind walls and decks. `i`: the place in the list of states. */
  place?: (i: number, eye: Vector3) => Place;
  /** How many cars there may be at most, if the list can change. */
  room?: number;
}
type Shape = ReturnType<typeof assemble>;
interface Type { model: CarModel; near: Promise<void> | null; solid: Material | null; shapes: Map<string, Shape> }
const OPEN: Place = { reach: Infinity, roofed: false };

/**
 * `types`: which files to read now (the lighter levels; a near model and its sheet follow when somebody comes close).
 * `prepare`: called with every material before its first draw.
 */
export async function loadCars(ctx: AppContext, types: readonly CarType[] = Object.keys(TYPES) as CarType[], prepare: (m: Material) => void = () => {}) {
  const { parseGLB } = await import('../app/gltf');
  const read = async (file: string) => parseGLB(await ctx.assets.buffer(`models/cars/${file}.glb`), ctx.renderer, '');
  const [sheet, shared] = await Promise.all([loadSheet(ctx), read('wheels').then((g) => readWheels(g))]);
  // the far material never looks at a sheet of normals; it only needs something bound
  const none = new DataTexture(new Uint8Array(4), 1, 1);
  none.needsUpdate = true;
  const plain = createCarMaterial({ color: sheet.color, relief: sheet.relief, shape: none }, false), pane = createPaneMaterial({ color: sheet.color, relief: sheet.relief, shape: none });
  prepare(plain), prepare(pane);
  let textureBytes = sheet.bytes;
  const known = new Map<CarType, Type>();
  await Promise.all(types.map(async (type) => {
    const far = await read(`${TYPES[type].file}_far`);
    known.set(type, { model: readModel(far, far.userData as CarFacts, shared), near: null, solid: null, shapes: new Map() });
  }));
  const typeOf = (type: CarType): Type => known.get(type) ?? fail(`car type "${type}" was not loaded`);
  /** Reads the near model and its sheet, once. */
  const near = (type: CarType): Promise<void> => {
    const t = typeOf(type);
    return (t.near ??= Promise.all([read(TYPES[type].file), loadShape(ctx, TYPES[type].file)]).then(([file, shape]) => {
      textureBytes += shape.bytes;
      t.solid = createCarMaterial({ color: sheet.color, relief: sheet.relief, shape: shape.texture }, true);
      prepare(t.solid);
      readModel(file, file.userData as CarFacts, shared, t.model);
    }));
  };
  const shapeOf = (s: CarState, level: number): Shape => {
    const t = typeOf(s.type), k = `${keyOf(s.mods, level)}|${level}`;
    let g = t.shapes.get(k);
    if (!g) t.shapes.set(k, (g = assemble(t.model, s.mods, level)));
    return g;
  };
  return {
    near, shapeOf, plain, pane,
    model: (type: CarType) => typeOf(type).model,
    get textureMB() { return textureBytes / 1e6; },
    field: (states: CarState[], options: FieldOptions = {}) => createField(states, options),
    /** Needs `near(s.type)` first. */
    driveable: (s: CarState) => createDriveable(s),
  };

  function createField(states: CarState[], { place = () => OPEN, room = states.length }: FieldOptions) {
    const group = new Group();
    group.name = 'cars';
    const { reach, most, shade } = SHARE[ctx.quality];
    // the shade under each car, which no shadow of the sun gives in the open shade or at night
    const contact = new InstancedMesh(new PlaneGeometry(1, 1).rotateX(-Math.PI / 2), createContactMaterial(), Math.max(1, Math.min(room, shade)));
    contact.name = 'cars:contact';
    contact.renderOrder = 2;
    contact.count = 0;
    group.add(contact);
    interface Pool { solid: InstancedMesh; pane: InstancedMesh | null; size: number }
    const pools = new Map<string, Pool>();
    let levels = states.map(() => -1);
    let roofed = states.map(() => false);
    /** Behind the camera: only its shadow is drawn. */
    let hidden = states.map(() => false);
    const ahead = new Vector3(0, 0, 0), now = new Vector3();
    /** What the shader gets for each car, worked out when it is first drawn and after it changed. */
    let sent: ({ m: Matrix4; v: number[][] } | null)[] = states.map(() => null);
    const send = (i: number): { m: Matrix4; v: number[][] } => (sent[i] ??= { m: standing(states[i]!), v: tell(states[i]!) });
    const tell = (s: CarState): number[][] => {
      const { axles: [a, b], parts, hood } = typeOf(s.type).model, v = look(s), hinge = parts.get('door_L')?.at;
      if (hinge) v[3]!.push(hinge.x, hinge.z);
      return [...v, [a!.z, b!.z, a!.radius, b!.radius], [s.roll ?? 0, s.steer ?? 0, hinge ? (s.door ?? 0) * DOOR_OPEN : 0, a!.x], [hood ? (s.hood ?? 0) * hood[2] : 0, s.flat ?? 0, hood?.[1] ?? 0, (hood?.[0] ?? 0) - STANCES[s.mods.stance].drop]];
    };
    /** Where each drawn car lies in the meshes. */
    let slots = new Map<number, [InstancedMesh, number][]>();
    /** Frames until the cars that drive get their levels again. */
    let wait = 0;
    const seen = new Vector3(Infinity, 0, 0);
    let forced = -1, stale = true, gone = false;
    let numbers: CarNumbers = { cars: states.length, shown: [0, 0, 0, 0, 0], draws: 0, triangles: 0, textureMB: 0, geometryMB: 0 };

    /** The nearest cars get the fine levels, as many as the quality allows. A car keeps its level until another is clearly nearer, so nothing flickers. */
    function deal(eye: Vector3): void {
      const near_: { i: number; d: number }[] = [];
      states.forEach((s, i) => {
        const p = place(i, eye), d = Math.hypot(s.x - eye.x, s.z - eye.z, eye.y - s.y - 1.2);
        if (roofed[i] !== p.roofed) (roofed[i] = p.roofed), (stale = true);
        if (d < Math.min(p.reach, reach[LAST]!) * (levels[i]! >= 0 ? 1.05 : 1)) near_.push({ i, d: levels[i]! >= 0 && levels[i]! < LAST ? d * (0.96 - 0.02 * (LAST - levels[i]!)) : d });
        else if (levels[i] !== -1) (levels[i] = -1), (stale = true);
      });
      near_.sort((a, b) => a.d - b.d);
      // a car with its door open is drawn as the near model, one more than the quality allows: only that one has an inside. If there is none, the nearest with its hood open
      const open = (near_.find(({ i, d }) => d < DOOR_SEEN && (states[i]!.door ?? 0) > 0) ?? near_.find(({ i, d }) => d < BAY_SEEN && (states[i]!.hood ?? 0) > 0))?.i;
      let level = 0, count = 0;
      for (const { i, d } of near_) {
        while (level < LEVELS && (count >= most[level]! || d >= reach[level]!)) level++, (count = 0);
        let l = level < LEVELS ? level : -1;
        if (i === open) l = 0;
        else if (l >= 0) count++;
        if (l === 0 && !typeOf(states[i]!.type).model.near) (l = 1), void near(states[i]!.type).then(() => { if (!gone) sent.fill(null), (seen.x = Infinity); });
        if (l !== levels[i]) (levels[i] = l), (stale = true);
      }
    }
    /** An instanced mesh is drawn whole, so cars that no turn of a few degrees could bring into the picture are left out of it. */
    function turn(eye: Vector3, moved: boolean): void {
      const { camera } = ctx;
      camera.getWorldDirection(now);
      if (!moved && now.dot(ahead) > 0.9945) return; // 6 degrees
      ahead.copy(now);
      const half = Math.atan(Math.tan((camera.getEffectiveFOV() * Math.PI) / 360) * Math.hypot(1, camera.aspect)) + 0.12;
      states.forEach((s, i) => {
        if (levels[i]! < 0) return;
        const x = s.x - eye.x, y = s.y + 0.8 - eye.y, z = s.z - eye.z, d = Math.hypot(x, y, z);
        const off = d > 7 && Math.acos(Math.max(-1, Math.min(1, (x * now.x + y * now.y + z * now.z) / d))) > half + Math.atan(3.2 / d);
        if (off !== hidden[i]) (hidden[i] = off), (stale = true);
      });
    }
    function pool(s: CarState, level: number, roof: boolean, size: number): Pool {
      const k = `${s.type}|${keyOf(s.mods, level)}|${level}${level === LAST && roof ? '|roofed' : ''}`;
      let p = pools.get(k);
      if (p && p.size < size) {
        for (const m of [p.solid, p.pane]) if (m) group.remove(m), m.geometry.dispose(), m.dispose();
        p = undefined;
      }
      if (!p) {
        const g = shapeOf(s, level), n = Math.min(states.length, Math.max(4, Math.ceil(size * 1.5)));
        p = { solid: many(g.solid, level ? plain : typeOf(s.type).solid!, n, `cars:${k}`, level <= WHEELS_TURN), pane: g.pane ? many(g.pane, pane, n, `cars:${k}:pane`, true) : null, size: n };
        if (level === LAST && !roof) {
          // all cars throw the shadow of the lightest shape: the ones drawn finer stand at the end of its list, for the sun only
          const m = p.solid;
          m.castShadow = true;
          m.onBeforeShadow = () => { m.count = m.userData.all as number; };
          m.onAfterShadow = () => { m.count = m.userData.own as number; };
        }
        group.add(p.solid);
        if (p.pane) (p.pane.renderOrder = 3), group.add(p.pane);
        pools.set(k, p);
      }
      return p;
    }
    const under = new Matrix4(), size = new Vector3();
    function shadeUnder(i: number, at: number): void {
      const { width, length } = TYPES[states[i]!.type];
      under.copy(send(i).m).scale(size.set(width + 1.4, 1, length + 1.4));
      under.elements[13] += 0.012;
      contact.setMatrixAt(at, under);
    }
    function fill(): void {
      for (const p of pools.values()) (p.solid.count = 0), (p.solid.userData = { own: 0, all: 0 }), p.pane && (p.pane.count = 0);
      const shown = [0, 0, 0, 0, 0];
      contact.count = 0;
      slots = new Map();
      const lay = (mesh: InstancedMesh, at: number, i: number): void => {
        const { m, v } = send(i);
        put(mesh, at, m, v);
        (slots.get(i) ?? slots.set(i, []).get(i)!).push([mesh, at]);
      };
      const lists = new Map<string, number[]>();
      states.forEach((s, i) => {
        const level = levels[i]!;
        if (level < 0 || hidden[i]) return;
        shown[level]!++;
        const k = `${s.type}|${keyOf(s.mods, level)}|${level}|${level === LAST && roofed[i] ? 1 : 0}`;
        (lists.get(k) ?? lists.set(k, []).get(k)!).push(i);
        if (level < 3 && contact.count < contact.instanceMatrix.count) {
          shadeUnder(i, contact.count);
          (slots.get(i) ?? slots.set(i, []).get(i)!).push([contact, contact.count++]);
        }
      });
      for (const list of lists.values()) {
        const s = states[list[0]!]!, level = levels[list[0]!]!, p = pool(s, level, roofed[list[0]!]!, list.length);
        for (const i of list) {
          lay(p.solid, p.solid.count++, i);
          if (p.pane) lay(p.pane, p.pane.count++, i);
        }
        p.solid.userData = { own: list.length, all: list.length };
      }
      // the shadows of the finer ones and of those behind the camera
      const fine = new Map<CarType, number[]>();
      states.forEach((s, i) => { if (levels[i]! >= 0 && (levels[i]! < LAST || hidden[i]) && !roofed[i]) (fine.get(s.type) ?? fine.set(s.type, []).get(s.type)!).push(i); });
      for (const [type, list] of fine) {
        const own = pools.get(`${type}||${LAST}`)?.solid.userData.own as number | undefined ?? 0;
        const before = pools.get(`${type}||${LAST}`), p = pool(states[list[0]!]!, LAST, false, own + list.length);
        if (p !== before && own) states.forEach((s, i) => { if (s.type === type && levels[i] === LAST && !roofed[i] && !hidden[i]) lay(p.solid, p.solid.count++, i); });
        let n = own;
        for (const i of list) lay(p.solid, n++, i);
        p.solid.userData = { own, all: n };
      }
      numbers = { cars: states.length, shown, draws: 0, triangles: 0, textureMB: textureBytes / 1e6, geometryMB: 0 };
      for (const p of pools.values()) for (const mesh of [p.solid, p.pane]) {
        if (!mesh) continue;
        const own = mesh.count, all = Math.max(own, (mesh.userData.all as number | undefined) ?? 0);
        mesh.visible = all > 0;
        if (!all) continue;
        mesh.count = all;
        mesh.computeBoundingSphere();
        mesh.count = own;
        if (own) numbers.draws++;
        numbers.triangles += own * triangles(mesh.geometry);
      }
      contact.visible = contact.count > 0;
      contact.instanceMatrix.needsUpdate = true;
      if (contact.count) contact.computeBoundingSphere(), numbers.draws++, (numbers.triangles += contact.count * 2);
      for (const t of known.values()) for (const g of t.shapes.values()) numbers.geometryMB += (weight(g.solid) + weight(g.pane)) / 1e6;
    }
    return {
      group,
      get states() { return states; },
      get numbers() { return numbers; },
      /** Call after changing a state. */
      changed() {
        sent.fill(null);
        stale = true;
        seen.x = Infinity;
      },
      /** Other cars, or more or fewer. Those that stay keep their level. */
      list(next: CarState[]) {
        const was = new Map(states.map((s, i) => [s, i]));
        const keep = <T>(from: T[], none: T): T[] => next.map((s) => { const i = was.get(s); return i === undefined ? none : from[i]!; });
        [levels, roofed, hidden, states] = [keep(levels, -1), keep(roofed, false), keep(hidden, false), next];
        sent = next.map(() => null);
        slots.clear();
        stale = true;
        seen.x = Infinity;
      },
      /** These cars drove, or switched a light: only their own few numbers are sent again. */
      moved(which: readonly number[]) {
        if (!which.length) return;
        for (const i of which) {
          sent[i] = null;
          const mine = slots.get(i);
          if (!mine || stale) continue;
          const { m, v } = send(i), s = states[i]!;
          for (const [mesh, at] of mine) {
            if (mesh === contact) shadeUnder(i, at), (contact.instanceMatrix.needsUpdate = true);
            else put(mesh, at, m, v);
            const ball = mesh.boundingSphere;
            if (ball) ball.radius = Math.max(ball.radius, Math.hypot(ball.center.x - s.x, ball.center.y - s.y, ball.center.z - s.z) + 4);
          }
        }
        if (--wait < 0) (wait = 9), (seen.x = Infinity);
      },
      /** `force`: one level for all, for looking at it. */
      update(eye: Vector3, force = -1) {
        if (force >= 0) {
          if (force !== forced || stale) levels.fill(force), hidden.fill(false), (stale = true);
        } else {
          const moved = !(seen.distanceToSquared(eye) < 0.25);
          if (moved) seen.copy(eye), deal(eye);
          turn(eye, moved);
        }
        forced = force;
        if (stale) fill(), (stale = false);
      },
      dispose() {
        gone = true;
        for (const p of pools.values()) for (const mesh of [p.solid, p.pane]) mesh?.geometry.dispose(), mesh?.dispose();
        contact.geometry.dispose(), (contact.material as Material).dispose(), contact.dispose();
        group.removeFromParent();
      },
    };
  }

  /** Separate parts under one group: body, door_L, door_R, seat_L, seat_R, steering, hood (not every type), wheel_FL, wheel_FR, wheel_RL, wheel_RR. Doors turn about y, the hood about x, the steering wheel about its own axis, wheels about x. */
  function createDriveable(s: CarState): Group {
    const { model, solid } = typeOf(s.type);
    if (!solid) return fail(`the near model of "${s.type}" is not here yet`);
    const group = new Group();
    group.name = `car:${s.id}`;
    const v = look(s), one = new Matrix4();
    const down = -STANCES[s.mods.stance].drop;
    const add = (to: Group, g: BufferGeometry | null, material: Material) => {
      if (!g) return;
      const mesh = many(g, material, 1, `${to.name}:${material === pane ? 'pane' : 'solid'}`);
      mesh.count = 1;
      put(mesh, 0, one, v);
      if (material === pane) mesh.renderOrder = 3;
      else mesh.castShadow = true;
      to.add(mesh);
    };
    const node = (name: string, parent: Group = group) => {
      const g = new Group();
      g.name = name;
      parent.add(g);
      return g;
    };
    const moving = [...MOVING, 'hood'].filter((n) => model.parts.has(n));
    const fixed = partsOf(model, s.mods, 0).filter((n) => !moving.includes(n)).map((n) => model.parts.get(n)!);
    const body = node('body');
    body.position.y = down;
    const own = (kind: 'solid' | 'pane') => fixed.filter((p) => p[kind]).map((p) => ({ shape: p[kind]!, m: new Matrix4().makeTranslation(p.at) }));
    add(body, join(own('solid')), solid);
    add(body, join(own('pane')), pane);
    for (const name of moving) {
      const p = model.parts.get(name)!;
      const g = node(name, body);
      g.position.copy(p.at);
      add(g, p.solid, solid);
      add(g, p.pane, pane);
    }
    ['wheel_FL', 'wheel_FR', 'wheel_RL', 'wheel_RR'].forEach((name, i) => {
      const hub = node(`hub_${name.slice(6)}`), w = wheelParts(model, s.mods, 0, i);
      wheelAt(model, s.mods, i).decompose(hub.position, hub.quaternion, hub.scale);
      add(hub, w.still, solid);
      add(node(name, hub), w.spin, solid);
    });
    standing(s).decompose(group.position, group.quaternion, group.scale);
    return group;
  }
}
export type Cars = Awaited<ReturnType<typeof loadCars>>;
export type CarField = ReturnType<Cars['field']>;
