/**
 * The Event Center from inside, in the real campus. Everything the game's URL understands works here, plus:
 *   ?at=<place>          start at a named place (views.ts): bowl, aisle, court, foyer, arm, ...
 *   ?light=stand-in      the app shell's plain light instead of the Light track's
 *   ?roof=open           sun through the one-sided roof, as in the game today
 *   ?with=nature,stream,trees,backdrop   run these tracks as well; without it the shell's plain stand-ins, which load fast
 */
import { DoubleSide, type Material, type Mesh } from 'three';
import type { GameSystem } from '../../shared/types';
import type { SystemEntry } from '../../src/app/compose';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { standIns } from '../../src/app/systems';
import { createInteriorSystem } from '../../src/interiors';
import type { View } from '../interiors/views';
import { VIEWS } from './views';

const ID = 'w25774723';
const q = new URLSearchParams(location.search);
const wanted = new Set((q.get('with') ?? '').split(',').filter(Boolean));
// An index with this building alone, so the page works whatever the other buildings are doing.
const interiors = createInteriorSystem({ always: true, index: 'data/interiors/event_center_index.json' });
const light: GameSystem = q.get('light') === 'stand-in' ? (await import('../../src/app/light')).createPlaceholderLight() : (await import('../../src/light')).createLight();
let camera: View | null = null;

/** Runs first: the exterior model, and the lab's camera before the light looks at it. */
const first: GameSystem = {
  id: 'light-placeholder',
  async init(ctx) {
    const e = ctx.manifest.buildings.find((b) => b.id === ID);
    if (e && !e.model) e.model = { path: 'models/landmarks/event_center.glb', lod1Path: 'models/landmarks/event_center_lod1.glb', lod1Distance: 250 };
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

const replace: Record<string, SystemEntry | null> = { 'light-placeholder': first };
const add: SystemEntry[] = [];
if (wanted.has('nature')) replace['terrain-placeholder'] = (await import('../../src/nature')).createNatureSystem();
if (wanted.has('trees')) add.push((await import('../../src/nature/trees')).createTreeSystem());
if (wanted.has('backdrop')) add.push((await import('../../src/backdrop')).createBackdropSystem());
if (wanted.has('stream')) {
  replace['buildings-placeholder'] = (await import('../../src/stream')).createStreamSystem();
  replace.models = null;
}
add.push(interiors);

const game = await startApp({ systems: standIns(), replace, add, view: 'pos=225,30&look=60,3&time=13' });
const app = game.ctx as AppContext;

/**
 * The exterior is one-sided, and one-sided walls cast shadows with their backs only: the sun would shine through the roof
 * onto the floors. Until the interiors system asks for both sides, the lab does. ?roof=open shows the game as it is.
 */
if (q.get('roof') !== 'open')
  app.scene.traverse((o) => {
    const m = o as Mesh;
    if (m.isMesh && /^event_center/.test(m.name)) for (const x of [m.material].flat() as Material[]) x.shadowSide = DoubleSide;
  });

async function show(v: View, time = 13): Promise<void> {
  const [x, , z] = v.eye;
  await interiors.hold(ID);
  // Views in the stands are given to about a step; the floor there says the rest.
  const y = v.free ? v.eye[1] : app.query.floorAt({ x, y: v.eye[1] - 1.65, z, radius: 0.35, height: 1.8, stepUp: 0.5 }) + 1.65;
  camera = null;
  await game.goto(`pos=225,30&look=${v.look.join()}&time=${time}`); // the street outside; then straight to the place
  Object.assign(game.controller.state, { x, y: y - 1.65, z, vx: 0, vy: 0, vz: 0, mode: 'walk', grounded: true });
  game.controller.setView((v.look[0] * Math.PI) / 180, (v.look[1] * Math.PI) / 180);
  camera = v.free ? v : null;
  await new Promise<void>((done) => {
    let n = 0;
    const wait = () => (!game.busy() && ++n > 14 ? done() : requestAnimationFrame(wait));
    wait();
  });
}

const report = () => Object.assign(window.__stats, { interiors: interiors.stats(), light: (light as { stats?: () => unknown }).stats?.() });
const shot = async (query: Record<string, string>): Promise<void> => {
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
Object.assign(window, { __interiors: interiors, __views: Object.keys(VIEWS), __shot: shot, __view: (text: string) => shot(Object.fromEntries(new URLSearchParams(text.replace(/^[^?]*\?/, '')))) });

/** What the arena alone costs in this view: the frame with it, less the frame without it. */
async function own(): Promise<Record<string, number>> {
  const frames = (n: number) => new Promise<void>((done) => { const f = () => (n-- > 0 ? requestAnimationFrame(f) : done()); f(); });
  const read = () => ({ calls: Number(window.__stats.calls), triangles: Number(window.__stats.triangles) });
  await frames(6);
  const whole = read();
  const mine: Mesh[] = [];
  app.scene.traverse((o) => {
    const m = o as Mesh;
    if (m.isMesh && [m.material].flat().some((x) => (x as Material).name.startsWith('interior ')) && m.layers.mask) mine.push(m);
  });
  const masks = mine.map((m) => m.layers.mask);
  for (const m of mine) m.layers.disableAll();
  await frames(6);
  const rest = read();
  mine.forEach((m, i) => (m.layers.mask = masks[i]!));
  return { calls: whole.calls - rest.calls, triangles: whole.triangles - rest.triangles };
}
Object.assign(window, { __own: own });

window.__ready = false;
const start = VIEWS[q.get('at') ?? ''];
if (start) await show(start, q.get('time') ? Number(q.get('time')) : 13);
report();
window.__ready = true;
