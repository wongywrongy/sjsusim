/** Puts the car on the street or into an empty bay of South Garage and holds the camera. */
import { Group, InstancedMesh, type Material, Mesh, MeshBasicMaterial, Object3D } from 'three';
import type { AppContext } from '../../src/app/context';
import { type CarHabit, type CarMods, type CarState, type CarType, HABITS, TYPES, dealCar, stock } from '../../src/cars/catalog';
import { type CarField, type Cars, loadCars } from '../../src/cars/index';
import { takeGarageLight } from '../../src/garage/index';
import { type Cars as OldCars, createCars } from '../../src/streets/cars/draw';
import type { ParkedCar } from '../../src/streets/cars/layout';
import spots from '../../src/streets/garage-spots.json';
import { currentCars } from '../../src/streets/index';

export interface Shown {
  who: 'old' | 'new' | 'row' | 'meet'; place: 'street' | 'garage';
  dist: number; at: number; fov: number; around: number; up: number; fore: number; side: number; yaw: number; lod: number; black: boolean; free: boolean;
  look: Record<string, string>;
}
interface Place { x: number; y: number; z: number; yaw: number; slope: [number, number]; garage?: ParkedCar['garage'] }
const DEG = Math.PI / 180;
/** The old shape next to each new type. */
const OLD: Partial<Record<CarType, ParkedCar['shape']>> = { rear_drive_coupe: 'hatch', compact_crossover: 'crossover', compact_sedan: 'sedan', electric_sedan: 'sedan', pickup: 'pickup', midsize_sedan: 'sedan', sport_sedan: 'sedan', electric_crossover: 'crossover', first_car: 'sedan', muscle_coupe: 'hatch', tuner_coupe: 'hatch', mid_engine: 'hatch', hot_hatch: 'hatch', boxy_suv: 'suv', minivan: 'minivan' };
const ALL = Object.keys(TYPES) as CarType[];
/** The right-hand lane of East San Fernando Street beside the Engineering Building, driving away from 7th Street. */
const STREET = { x: -10.4, z: -206.7, yaw: Math.atan2(-70.66, 40.95) };

export function createStage() {
  let ctx: AppContext;
  let cars: Cars;
  let field: CarField | null = null;
  let old: OldCars | null = null;
  let shown: Shown | null = null;
  let place: Place = { ...STREET, y: 0, slope: [0, 0] };
  const black = new MeshBasicMaterial({ color: 0x000000, toneMapped: false });
  const holder = new Group();
  holder.name = 'cars:lab';

  const street = (): Place => {
    const h = (x: number, z: number) => ctx.groundAt(x, z);
    const { x, z, yaw } = STREET;
    return { x, y: h(x, z), z, yaw, slope: [(h(x + 1, z) - h(x - 1, z)) / 2, (h(x, z + 1) - h(x, z - 1)) / 2] };
  };
  const bay = (): Place => {
    const id = 'w25774762', taken = new Set(currentCars().map((c) => c.spot));
    const all = (spots as unknown as Record<string, number[][]>)[id]!.map((s, n) => ({ s, n })).filter(({ s, n }) => s[0] === 2 && !taken.has(`${id}.2.${n}`));
    const [, x, y, z, bearing, ex, ez, edge] = all.sort((a, b) => Math.hypot(a.s[1]! - 196.7, a.s[3]! - 274.4) - Math.hypot(b.s[1]! - 196.7, b.s[3]! - 274.4))[0]!.s as [number, number, number, number, number, number, number, number];
    // nose out, so the front shows
    return { x, y, z, yaw: Math.PI - bearing * DEG + Math.PI, slope: [ex, ez], garage: { id, level: 2, roof: false, edge } };
  };
  /** &type=crossover: a file name, or a type's own name. */
  const typeOf = (o: Record<string, string>): CarType => (Object.keys(TYPES) as CarType[]).find((k) => k === o.type || TYPES[k].file === (o.type ?? 'coupe'))!;
  function state(o: Record<string, string>, p: Place): CarState {
    const type = typeOf(o);
    // the first car is never clean: it stands here as the game deals it
    const seed = o.seed ?? (o.habit ? '1' : type === 'first_car' ? '1589' : undefined);
    const s = seed !== undefined ? dealCar('lab', Number(seed), type, o.tuned === undefined ? undefined : Number(o.tuned), o.habit as CarHabit | undefined) : { ...dealCar('lab', 1, type, 0), paint: 0x8a1019, metallic: true, second: null, dirt: 0.08, tint: 0.1, dent: 0, mods: stock(type) };
    const mods = { ...s.mods } as Record<string, unknown>;
    if (o.words) mods.words = Number(o.words);
    for (const k of Object.keys(s.mods)) if (o[k] !== undefined) mods[k] = typeof s.mods[k as keyof CarMods] === 'boolean' ? (o[k] === '1' ? true : o[k] === '0' ? false : o[k]) : o[k];
    const lit = Number(o.lights ?? 0);
    const second = o.second?.split(':');
    return {
      ...s, x: p.x, y: p.y, z: p.z, yaw: p.yaw, slope: p.slope, mods: mods as unknown as CarMods, open: p.garage ? 0.42 : 1,
      paint: o.paint ? parseInt(o.paint, 16) : s.paint, metallic: o.metal ? o.metal === '1' : s.metallic, dirt: Number(o.dirt ?? s.dirt), tint: Number(o.tint ?? s.tint), dent: Number(o.dent ?? s.dent),
      plate: Number(o.plate ?? s.plate) as CarState['plate'], second: second ? { on: second[0] as 'satin', color: parseInt(second[1]!, 16) } : s.second,
      ...(o.door ? { door: Number(o.door) } : {}), ...(o.hood ? { hood: Number(o.hood) } : {}), ...(o.flat ? { flat: Number(o.flat) as 1 } : {}),
      lights: { head: (lit & 1) > 0, tail: (lit & 2) > 0, brake: (lit & 4) > 0 },
    };
  }
  function row(o: Record<string, string>, p: Place): CarState[] {
    const [fx, fz] = [Math.sin(p.yaw), Math.cos(p.yaw)];
    return Array.from({ length: 7 }, (_, i) => {
      const d = (i - 3) * 5.6, x = p.x + fx * d, z = p.z + fz * d;
      const s = dealCar(`lab${i}`, Number(o.seed ?? 20) + i, o.type === 'all' ? ALL[i % ALL.length]! : typeOf(o), o.tuned === undefined ? undefined : Number(o.tuned));
      return { ...s, x, z, y: ctx.groundAt(x, z), yaw: p.yaw, slope: p.slope };
    });
  }
  /** Ten cars next to each other, six hoods open, one car per habit: what a car meet costs. */
  function meet(o: Record<string, string>, p: Place): CarState[] {
    const kinds = ALL.filter((t) => TYPES[t].hood), [fx, fz] = [Math.sin(p.yaw), Math.cos(p.yaw)];
    return Array.from({ length: 10 }, (_, i) => {
      const d = (i - 4.5) * 2.75, x = p.x + fx * d, z = p.z + fz * d, slope = p.slope;
      return { ...dealCar(`lab${i}`, Number(o.seed ?? 40) + i, kinds[i % kinds.length], 0.9, i % 2 ? HABITS[i >> 1] : undefined), x, z, y: ctx.groundAt(x, z), yaw: p.yaw + Math.PI / 2, slope, hood: i % 5 === 1 || i % 5 === 4 ? 0 : 1 };
    });
  }
  const strip = (g: Object3D) => g.traverse((c) => { const m = c as Mesh | InstancedMesh; if (m.isMesh && !m.name.endsWith(':contact')) m.material = black; });

  return {
    get shown() { return shown; },
    get numbers() { return field?.numbers; },
    async init(c: AppContext) {
      ctx = c;
      ctx.scene.add(holder);
      await ctx.track((async () => {
        cars = await loadCars(ctx, ALL, (m: Material) => void takeGarageLight(m));
      })());
    },
    async set(s: Shown) {
      shown = s;
      place = s.place === 'garage' ? bay() : street();
      place.yaw += s.yaw * DEG;
      field?.dispose();
      old?.dispose();
      field = old = null;
      holder.clear();
      if (s.who === 'old') {
        const car: ParkedCar = { id: 'lab', spot: 'lab', shape: (s.look.shape ?? OLD[typeOf(s.look)] ?? 'sedan') as ParkedCar['shape'], color: s.look.paint ? parseInt(s.look.paint, 16) : 0x8a1019, metallic: true, dirt: 0.08, x: place.x, y: place.y, z: place.z, yaw: place.yaw, slope: place.slope, ...(place.garage ? { garage: place.garage } : {}) };
        old = await createCars(ctx, [car]);
        if (s.black) strip(old.group);
        holder.add(old.group);
      } else {
        const states = s.who === 'row' ? row(s.look, place) : s.who === 'meet' ? meet(s.look, place) : [state(s.look, place)];
        await Promise.all([...new Set(states.map((c) => c.type))].map((t) => cars.near(t)));
        field = cars.field(states);
        holder.add(field.group);
        this.update();
        if (s.black) strip(field.group);
      }
    },
    update() {
      if (!shown) return;
      const { camera } = ctx;
      if (!shown.free) {
        const a = place.yaw - shown.yaw * DEG + shown.around * DEG;
        const [f, l] = [place.yaw, place.yaw + Math.PI / 2];
        const [tx, tz] = [place.x + Math.sin(f) * shown.fore + Math.sin(l) * shown.side, place.z + Math.cos(f) * shown.fore + Math.cos(l) * shown.side];
        const [x, z] = [tx + Math.sin(a) * shown.dist, tz + Math.cos(a) * shown.dist];
        camera.position.set(x, place.y + shown.at + shown.up, z);
        camera.up.set(0, 1, 0);
        camera.lookAt(tx, place.y + shown.at, tz);
        if (camera.fov !== shown.fov) (camera.fov = shown.fov), camera.updateProjectionMatrix();
        camera.updateMatrixWorld();
      }
      field?.update(camera.position, shown.lod);
      old?.update(camera.position);
    },
  };
}
