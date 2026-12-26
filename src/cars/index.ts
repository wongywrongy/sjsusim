/**
 * The new cars (part D1). `loadCars` reads the files once; `field` draws any number of parked cars, one draw call per
 * shape and level; `driveable` gives one car as separate named parts, for the player to open, sit in and drive.
 */
import { Color, DynamicDrawUsage, Group, InstancedBufferAttribute, InstancedMesh, type BufferGeometry, type Material, Matrix4, PlaneGeometry, Quaternion, Vector3 } from 'three';
import type { AppContext } from '../app/context';
import type { QualityLevel } from '../../shared/types';
import { type CarState, FINISHES, PANELS, STANCES, TYPES } from './catalog';
import { createCarMaterial, createPaneMaterial } from './material';
import { type CarModel, LEVELS, MOVING, assemble, join, keyOf, partsOf, readModel, triangles, weight, wheelAt, wheelParts } from './model';
import { loadShape, loadSheet } from './pictures';
import { createContactMaterial } from '../streets/cars/material';

/** Meters up to which each level is drawn. */
export const REACH: Record<QualityLevel, [number, number, number, number]> = { low: [4, 9, 22, 100], medium: [6, 16, 42, 220], high: [10, 30, 80, 480] };
const ATTRIBUTES = { carPaint: 4, carSecond: 4, carState: 4, carWear: 2 } as const;
const WHERE = { ...PANELS, satin: 7, stripe: 8 } as const;

const color = new Color();
/** What one car tells the shader, in the order of ATTRIBUTES. */
export function look(s: CarState): number[][] {
  const lights = (s.lights.head ? 1 : 0) + (s.lights.tail ? 2 : 0) + (s.lights.brake ? 4 : 0);
  const a = color.setHex(s.paint).toArray();
  const b = s.second ? color.setHex(s.second.color).toArray() : [0, 0, 0];
  return [[...a, s.metallic ? 1 : 0], [...b, s.second ? WHERE[s.second.on] : 0], [s.dirt, s.tint, s.plate + 4 * lights, s.open], [s.dent, FINISHES.indexOf(s.mods.finish)]];
}

const UP = new Vector3(0, 1, 0);
export function standing(s: CarState, out = new Matrix4()): Matrix4 {
  const turn = new Quaternion().setFromUnitVectors(UP, new Vector3(-s.slope[0], 1, -s.slope[1]).normalize()).multiply(new Quaternion().setFromAxisAngle(UP, s.yaw));
  return out.compose(new Vector3(s.x, s.y, s.z), turn, new Vector3(1, 1, 1));
}

/** A shape drawn many times. Its geometry shares the arrays of `shape` and brings its own instance data. */
function many(shape: BufferGeometry, material: Material, count: number, name: string): InstancedMesh {
  const g = shape.clone();
  for (const k of Object.keys(shape.attributes)) g.setAttribute(k, shape.getAttribute(k));
  g.setIndex(shape.index);
  for (const [k, size] of Object.entries(ATTRIBUTES)) g.setAttribute(k, new InstancedBufferAttribute(new Float32Array(count * size), size).setUsage(DynamicDrawUsage));
  const mesh = new InstancedMesh(g, material, count);
  mesh.name = name;
  mesh.receiveShadow = true;
  mesh.count = 0;
  return mesh;
}
function put(mesh: InstancedMesh, i: number, m: Matrix4, values: number[][]): void {
  mesh.setMatrixAt(i, m);
  Object.keys(ATTRIBUTES).forEach((k, n) => {
    const a = mesh.geometry.getAttribute(k) as InstancedBufferAttribute;
    a.set(values[n]!, i * a.itemSize);
    a.needsUpdate = true;
  });
  mesh.instanceMatrix.needsUpdate = true;
}

export interface CarNumbers { cars: number; shown: number[]; draws: number; triangles: number; textureMB: number; geometryMB: number }

export async function loadCars(ctx: AppContext) {
  const { parseGLB } = await import('../app/gltf');
  const read = async (file: string) => parseGLB(await ctx.assets.buffer(`models/cars/${file}.glb`), ctx.renderer, '');
  const [car, wheels, sheet, shape] = await Promise.all([read(TYPES.rear_drive_coupe.file), read('wheels'), loadSheet(ctx), loadShape(ctx, TYPES.rear_drive_coupe.file)]);
  const model = readModel(car, wheels, car.userData as { axles: [number, number][]; radius: number });
  const pictures = { color: sheet.color, relief: sheet.relief, shape: shape.texture };
  const solid = createCarMaterial(pictures, true), plain = createCarMaterial(pictures, false), pane = createPaneMaterial(pictures);
  const shapes = new Map<string, ReturnType<typeof assemble>>();
  const shapeOf = (s: CarState, level: number) => {
    const k = `${s.type}|${keyOf(s.mods)}|${level}`;
    let g = shapes.get(k);
    if (!g) shapes.set(k, (g = assemble(model, s.mods, level)));
    return g;
  };
  const textureMB = (sheet.bytes + shape.bytes) / 1e6;
  return { model, textureMB, shapeOf, materials: { solid, plain, pane }, field: (states: CarState[]) => createField(states), driveable: (s: CarState) => createDriveable(s) };

  function createField(states: CarState[]) {
    const group = new Group();
    group.name = 'cars';
    // the shade under each car, which no shadow of the sun gives in the open shade or at night
    const contact = new InstancedMesh(new PlaneGeometry(1, 1).rotateX(-Math.PI / 2), createContactMaterial(), Math.max(1, states.length));
    contact.name = 'cars:contact';
    contact.renderOrder = 2;
    contact.count = 0;
    group.add(contact);
    const pools = new Map<string, { solid: InstancedMesh; pane: InstancedMesh | null }>();
    const levels = states.map(() => -1);
    const reach = REACH[ctx.quality];
    let numbers: CarNumbers = { cars: states.length, shown: [0, 0, 0, 0], draws: 0, triangles: 0, textureMB, geometryMB: 0 };
    let stale = true;
    /** The level of a car at a distance; it changes back only 8% later, so a car on the line doesn't flicker. */
    const levelAt = (d: number, now: number) => {
      for (let l = 0; l < LEVELS; l++) if (d < reach[l]! * (now >= 0 && now <= l ? 1.08 : 1)) return l;
      return -1;
    };
    function fill(): void {
      for (const p of pools.values()) p.solid.count = p.pane ? (p.pane.count = 0) : 0;
      const shown = [0, 0, 0, 0];
      const m = new Matrix4(), under = new Matrix4(), size = new Vector3();
      contact.count = 0;
      states.forEach((s, i) => {
        const level = levels[i]!;
        if (level < 0) return;
        shown[level]!++;
        const k = `${s.type}|${keyOf(s.mods)}|${level}`;
        let p = pools.get(k);
        if (!p) {
          const g = shapeOf(s, level);
          const most = states.filter((o) => o.type === s.type && keyOf(o.mods) === keyOf(s.mods)).length;
          p = { solid: many(g.solid, level < 2 ? solid : plain, most, `cars:${k}`), pane: g.pane ? many(g.pane, pane, most, `cars:${k}:pane`) : null };
          p.solid.castShadow = true;
          group.add(p.solid);
          if (p.pane) (p.pane.renderOrder = 3), group.add(p.pane);
          pools.set(k, p);
        }
        standing(s, m);
        const v = look(s);
        if (level < 3) {
          const { width, length } = TYPES[s.type];
          under.copy(m).scale(size.set(width + 1.4, 1, length + 1.4));
          under.elements[13] += 0.012;
          contact.setMatrixAt(contact.count++, under);
        }
        put(p.solid, p.solid.count++, m, v);
        if (p.pane) put(p.pane, p.pane.count++, m, v);
      });
      numbers = { ...numbers, shown, draws: 0, triangles: 0, geometryMB: 0 };
      for (const p of pools.values()) for (const mesh of [p.solid, p.pane]) {
        if (!mesh) continue;
        mesh.visible = mesh.count > 0;
        if (!mesh.count) continue;
        mesh.computeBoundingSphere();
        numbers.draws++;
        numbers.triangles += mesh.count * triangles(mesh.geometry);
      }
      contact.visible = contact.count > 0;
      contact.instanceMatrix.needsUpdate = true;
      if (contact.count) contact.computeBoundingSphere(), numbers.draws++, (numbers.triangles += contact.count * 2);
      numbers.geometryMB = [...shapes.values()].reduce((n, g) => n + weight(g.solid) + weight(g.pane), 0) / 1e6;
    }
    return {
      group,
      states,
      get numbers() { return numbers; },
      /** Call after changing a state. */
      changed() { stale = true; },
      /** `force`: one level for all, for looking at it. */
      update(eye: Vector3, force = -1) {
        states.forEach((s, i) => {
          const l = force >= 0 ? force : levelAt(Math.hypot(s.x - eye.x, s.y - eye.y, s.z - eye.z), levels[i]!);
          if (l !== levels[i]) (levels[i] = l), (stale = true);
        });
        if (stale) fill(), (stale = false);
      },
      dispose() {
        for (const p of pools.values()) for (const mesh of [p.solid, p.pane]) mesh?.geometry.dispose(), mesh?.dispose();
        contact.geometry.dispose(), (contact.material as Material).dispose(), contact.dispose();
        group.removeFromParent();
      },
    };
  }

  /** Separate parts under one group: body, door_L, door_R, seat_L, seat_R, steering, wheel_FL, wheel_FR, wheel_RL, wheel_RR. Doors turn about y, the steering wheel about its own axis, wheels about x. */
  function createDriveable(s: CarState): Group {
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
    const fixed = partsOf(s.mods, 0).filter((n) => !(MOVING as readonly string[]).includes(n)).map((n) => model.parts.get(n)!);
    const body = node('body');
    body.position.y = down;
    const own = (kind: 'solid' | 'pane') => fixed.filter((p) => p[kind]).map((p) => ({ shape: p[kind]!, m: new Matrix4().makeTranslation(p.at) }));
    add(body, join(own('solid')), solid);
    add(body, join(own('pane')), pane);
    for (const name of MOVING) {
      const p = model.parts.get(name)!;
      const g = node(name, body);
      g.position.copy(p.at);
      add(g, p.solid, solid);
      add(g, p.pane, pane);
    }
    ['wheel_FL', 'wheel_FR', 'wheel_RL', 'wheel_RR'].forEach((name, i) => {
      const hub = node(`hub_${name.slice(6)}`), w = wheelParts(model, s.mods, 0, (i & 1) === 1);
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
