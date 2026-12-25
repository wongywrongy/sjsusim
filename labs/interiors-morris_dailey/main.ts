/**
 * Morris Dailey Auditorium in the real campus. Everything the game's URL understands works here, plus:
 *   ?at=<place>    start at a named place (views.ts): outside, portal, lobby, hall, balcony, stage, windows, ...
 *   ?time=21       house lights
 */
import type { GameSystem } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { createInteriorSystem } from '../../src/interiors';
import { createLight } from '../../src/light';
import { cutGround } from '../interiors/ground-hole';
import type { View } from '../interiors/views';
import { VIEWS } from './views';

const ID = 'w25774628';
const q = new URLSearchParams(location.search);
const interiors = createInteriorSystem({ always: true });
const light: GameSystem = createLight();
let camera: View | null = null;

/** Runs first: the exterior model for the building, and the lab's camera before the light looks at it. */
const first: GameSystem = {
  id: 'light-placeholder',
  async init(ctx) {
    const e = ctx.manifest.buildings.find((b) => b.id === ID);
    if (e && !e.model) e.model = { path: 'models/landmarks/tower_hall.glb', lod1Path: 'models/landmarks/tower_hall_lod1.glb', lod1Distance: 250 };
    await light.init(ctx);
  },
  ...(light.step ? { step: (dt: number, ctx: Parameters<NonNullable<GameSystem['step']>>[1]) => light.step!(dt, ctx) } : {}),
  update(dt, ctx) {
    if (camera) {
      ctx.camera.position.set(...camera.eye);
      ctx.camera.rotation.set((camera.look[1] * Math.PI) / 180, (-camera.look[0] * Math.PI) / 180, 0, 'YXZ');
      ctx.camera.updateMatrixWorld();
    }
    light.update?.(dt, ctx);
  },
};

const game = await startApp({ replace: { 'light-placeholder': first }, add: [interiors], view: 'pos=-28,17&look=59,2&time=13' });
const app = game.ctx as AppContext;
cutGround(app.scene, interiors.indoors?.index.buildings ?? []);

/** Exterior glass keeps the sun out of the room until models can mark parts that cast no shadow. ?glass=solid shows it as it is. */
if (q.get('glass') !== 'solid')
  app.scene.traverse((o) => {
    const m = o as { isMesh?: boolean; castShadow: boolean; material?: { name?: string } } & typeof o;
    if (m.isMesh && /glass/i.test(`${m.name} ${m.material?.name ?? ''}`)) m.castShadow = false;
  });

async function show(v: View, time?: number): Promise<void> {
  const [x, y, z] = v.eye;
  await interiors.hold(ID);
  camera = null;
  await game.goto(`pos=${x},${z}&look=${v.look.join()}&time=${time ?? 13}`);
  const s = game.controller.state as unknown as Record<string, unknown>;
  Object.assign(s, { x, y: y - 1.65, z, vx: 0, vy: 0, vz: 0, mode: 'walk', grounded: true });
  game.controller.setView((v.look[0] * Math.PI) / 180, (v.look[1] * Math.PI) / 180);
  camera = v.free ? v : null;
  await new Promise<void>((done) => {
    let n = 0;
    const wait = () => (!game.busy() && ++n > 14 ? done() : requestAnimationFrame(wait));
    wait();
  });
}

const report = () => Object.assign((window as unknown as { __stats: object }).__stats, { interiors: interiors.stats() });
const shot = async (query: Record<string, string>) => {
  const time = query.time ? Number(query.time) : undefined;
  if (query.at) {
    const v = VIEWS[query.at];
    if (!v) throw new Error(`no view "${query.at}": ${Object.keys(VIEWS).join(', ')}`);
    await show(v, time);
  } else {
    camera = null;
    await game.goto(new URLSearchParams(query).toString());
  }
  report();
};
Object.assign(window, { __interiors: interiors, __game: game, __shot: shot, __view: (text: string) => shot(Object.fromEntries(new URLSearchParams(text.replace(/^[^?]*\?/, '')))) });

(window as unknown as { __ready: boolean }).__ready = false;
const start = VIEWS[q.get('at') ?? ''];
if (start) await show(start, q.get('time') ? Number(q.get('time')) : 13);
report();
(window as unknown as { __ready: boolean }).__ready = true;
