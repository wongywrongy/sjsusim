/**
 * Garages with their lamps on. The building itself is streamed by src/app/models.ts; this adds what is baked and hung in it
 * once the player is near, and takes it away again:
 *
 *   data       public/data/garage/<name>.json: floors, bays, lamps, signs, columns with ids (files.ts)
 *   light.ts   the light on the building, the cars and whoever else asks for it
 *   fittings.ts lamps, signs and column marks, one draw call
 *   levels.ts  floors nobody can see are not drawn
 *   traffic/   its cars: who comes and goes, and those that drive
 *
 * Another garage: a plan in blender/landmarks/parking_garages/plan.py, `node blender/landmarks/parking_garages/light.mjs <name>`,
 * and a line in GARAGES.
 */
import { type Material, type Mesh, type Object3D } from 'three';
import type { GameContext, GameSystem } from '../../shared/types';
import type { AppContext } from '../app/context';
import { Compiler } from '../stream/compile';
import { type GarageData, type GaragePictures, levelsSeen, loadPictures, seenBits, toGrid } from './files';
import { buildFittings, type Fittings } from './fittings';
import { Layers, levelsOf, swapColors, withoutShade } from './levels';
import { type GarageUniforms, garageUniforms, rehearsal, setGarage, setMoment, shared, takeGarageLight } from './light';
import { GarageTraffic } from './traffic';

export { shared as garageLight, takeGarageLight } from './light';

const GARAGES = [{ name: 'south', id: 'w25774762' }];

/** Meters from the building's sides: the light comes in, and goes again. */
const NEAR = 170;
const GONE = 240;
/** Farther than this only the lamps are drawn, not signs and marks. */
const SMALL = 90;

interface Part {
  mesh: Mesh;
  layers: Layers;
  /** Colours without the model's own guess of the shade, and the ones it came with. Swapped with the light. */
  bright: Float32Array | null;
  dark: Float32Array | null;
}

/** A material that borrows from another through its prototype (stream/fade.ts) stands for that one. */
function original(m: Material): Material {
  const p = Object.getPrototypeOf(m) as Material | null;
  return p && Object.hasOwn(p, 'uuid') ? original(p) : m;
}

class Garage {
  data: GarageData | null = null;
  private bits: Uint8Array | null = null;
  private pictures: GaragePictures | null = null;
  private fittings: Fittings | null = null;
  private readonly uniforms: GarageUniforms = garageUniforms();
  private readonly parts = new Map<Mesh, Part>();
  private holder: Object3D | null = null;
  private busy = false;
  private failed = false;
  on = false;

  constructor(private readonly app: AppContext, private readonly compiler: Compiler, private readonly def: { name: string; id: string }) {}

  /** Meters from the sides of the building, 0 inside. */
  distance(): number {
    const c = this.app.camera.position;
    const d = this.data;
    if (!d) {
      const e = this.app.manifest.buildings.find((b) => b.id === this.def.id);
      return e ? Math.max(0, Math.hypot(c.x - e.anchor[0], c.z - e.anchor[2]) - 80) : Infinity;
    }
    const [u, v] = toGrid(d, c.x, c.y, c.z);
    const [u0, u1, v0, v1] = d.bounds;
    return Math.hypot(Math.max(u0 - u, 0, u - u1), Math.max(v0 - v, 0, v - v1));
  }

  update(tick: number, flicker: number): void {
    const far = this.distance();
    if (far < NEAR && !this.pictures && !this.busy && !this.failed) void this.app.track(this.load());
    if (this.pictures && far > GONE && !this.busy) this.drop();
    if (!this.data || !this.bits) return;
    if (tick % 10 === 0) this.look();

    const c = this.app.camera.position;
    const seen = levelsSeen(this.data, this.bits, ...toGrid(this.data, c.x, c.y, c.z));
    for (const p of this.parts.values()) {
      p.layers.show(seen);
      // Others hang on to these for a moment while a model comes in (stream/objects.ts), so look every time.
      if (p.mesh.onBeforeRender !== p.layers.near && p.mesh.visible && p.mesh.frustumCulled) p.mesh.onBeforeRender = p.layers.near;
      p.mesh.onBeforeShadow = p.layers.all;
    }
    this.fittings?.show(seen, far > SMALL);
    if (this.fittings) {
      const { spill } = this.fittings;
      spill.visible = this.app.time.night > 0.02 && far <= SMALL;
      spill.material.color.setScalar(this.app.time.night);
    }
    setMoment(this.uniforms, flicker, this.app.time.night);
    if (this.on) setMoment(shared, flicker, this.app.time.night);
  }

  private async load(): Promise<void> {
    this.busy = true;
    try {
      if (!this.data) {
        this.data = await this.app.assets.json<GarageData>(`data/garage/${this.def.name}.json`);
        this.bits = seenBits(this.data);
      }
      const pictures = await loadPictures(this.app, this.data);
      setGarage(this.uniforms, this.data, pictures);
      const fittings = buildFittings(this.data, pictures.sign, (x, z) => this.app.world.groundAt(x, z));
      takeGarageLight(fittings.mesh.material, {}, this.uniforms);
      this.pictures = pictures;
      this.look();
      await this.compiler.ahead(fittings.mesh);
      await this.dress(true);
      this.fittings = fittings;
      this.app.scene.add(fittings.mesh, fittings.spill);
      setGarage(shared, this.data, pictures);
      this.on = true;
      for (const p of this.parts.values()) this.brighten(p);
    } catch (e) {
      this.failed = true;
      console.warn(`[garage] ${this.def.name} stays without its lamps:`, e);
    } finally {
      this.busy = false;
    }
  }

  private drop(): void {
    this.on = false;
    this.fittings?.dispose();
    this.fittings = null;
    setGarage(this.uniforms, null, null);
    setGarage(shared, null, null);
    this.pictures?.dispose();
    this.pictures = null;
    for (const p of this.parts.values()) {
      if (p.dark) p.bright = swapColors(p.mesh, p.dark);
      p.dark = null;
    }
  }

  private brighten(p: Part): void {
    if (!p.bright || p.dark) return;
    p.dark = swapColors(p.mesh, p.bright);
    p.bright = null;
  }

  /** Meshes of the building that came in since the last time. */
  private look(): void {
    const d = this.data!;
    if (!this.holder) this.holder = this.app.scene.getObjectByName(`model:${this.def.id}`) ?? null;
    if (!this.holder) return;
    const here = new Set<Mesh>();
    let fresh = false;
    this.holder.traverse((o) => {
      const mesh = o as Mesh;
      if (!mesh.isMesh || !mesh.geometry.index || Array.isArray(mesh.material)) return;
      const { name } = original(mesh.material);
      if (!name.startsWith('garage_')) return;
      here.add(mesh);
      if (this.parts.has(mesh)) return;
      mesh.updateWorldMatrix(true, false);
      const layers = new Layers(mesh.geometry, levelsOf(d, mesh, name === 'garage_lamp'), d.levels.length);
      const bright = withoutShade(d, mesh, name.endsWith('_far'), name.startsWith('garage_concrete'));
      this.parts.set(mesh, { mesh, layers, bright, dark: null });
      fresh = true;
    });
    for (const mesh of this.parts.keys()) if (!here.has(mesh)) this.parts.delete(mesh);
    if (fresh && this.on) void this.dress(false).then(() => {
      if (this.on) for (const p of this.parts.values()) this.brighten(p);
    });
  }

  /** The building's materials get the light. Their programs are compiled on stand-ins first, so nothing waits when they change. */
  private async dress(all: boolean): Promise<void> {
    const jobs = [...this.parts.values()].map((p) => ({ mesh: p.mesh, material: original(p.mesh.material as Material) }));
    await change(this.compiler, all ? jobs : jobs.filter((j) => !worn.has(j.material)), this.uniforms);
  }

  dispose(): void {
    if (this.pictures) this.drop();
  }
}

const worn = new WeakSet<Material>();

/** Light on these materials, with their programs built first. */
export async function change(compiler: Compiler, jobs: { mesh: Mesh; material: Material }[], u: GarageUniforms): Promise<void> {
  const stand: Material[] = [];
  const mine = jobs.filter((j) => !worn.has(j.material));
  for (const { mesh, material } of mine) {
    const m = rehearsal(material, u);
    stand.push(m);
    const o = Object.create(mesh) as Mesh;
    Object.defineProperties(o, { material: { value: m }, children: { value: [] }, visible: { value: true } });
    try {
      await compiler.ahead(o);
    } catch (e) {
      console.warn(`[garage] ${material.name}: could not compile ahead of time:`, e);
    }
  }
  for (const { material } of mine) {
    worn.add(material);
    takeGarageLight(material, {}, u);
  }
  // Kept until the real ones have been drawn: the program is theirs together.
  if (stand.length) setTimeout(() => stand.forEach((m) => m.dispose()), 5000);
}

export function createGarageSystem(): GameSystem {
  let garages: Garage[] = [];
  let compiler: Compiler | null = null;
  let tick = 0;
  let clock = 0;
  let cars = false;
  let app: AppContext;
  let traffic: GarageTraffic | null = null;

  /** Parked cars, once they are there: any mesh with a material of theirs. */
  const findCars = (): void => {
    const group = app.scene.getObjectByName('streets:cars');
    if (!group) return;
    cars = true;
    const jobs: { mesh: Mesh; material: Material }[] = [];
    group.traverse((o) => {
      const mesh = o as Mesh;
      if (mesh.isMesh && !Array.isArray(mesh.material) && /^streets:cars(:glass)?$/.test(mesh.material.name)) jobs.push({ mesh, material: mesh.material });
    });
    void app.track(change(compiler!, jobs, shared));
  };

  return {
    id: 'garage',
    init(ctx: GameContext) {
      app = ctx as AppContext;
      compiler = new Compiler(app.renderer, app.scene, app.camera);
      garages = GARAGES.map((g) => new Garage(app, compiler!, g));
      traffic = new GarageTraffic(app, GARAGES[0]!);
      if (window.__stats) Object.defineProperty(window.__stats, 'traffic', { value: traffic, configurable: true });
    },
    step(dt: number) {
      traffic?.step(dt);
    },
    update(dt: number) {
      tick++;
      clock += dt;
      traffic?.update(app.clock.alpha);
      // A tube on its way out: mostly on, now and then a stutter.
      const slow = Math.sin(clock * 0.9) + Math.sin(clock * 2.3 + 1.7) + Math.sin(clock * 0.37);
      const flicker = slow > 1.35 ? (Math.sin(clock * 47) + Math.sin(clock * 31) > 0.1 ? 0.95 : 0.12) : 1;
      for (const g of garages) g.update(tick, flicker);
      if (!cars && tick % 30 === 0 && garages.some((g) => g.on)) findCars();
    },
    dispose() {
      for (const g of garages) g.dispose();
      garages = [];
      traffic?.dispose();
      traffic = null;
      compiler?.dispose();
    },
  };
}
