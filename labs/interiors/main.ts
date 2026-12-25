/**
 * The interiors in the real campus: the exterior model of the Student Union, its inside, and a player with storeys.
 * Everything the game's URL understands works here, plus:
 *   ?at=<place>          start at a named place (views.ts): atrium, stairs, info, square, ...
 *   ?light=stand-in      the app shell's plain light instead of the Light track's
 *   ?with=nature,backdrop,trees,stream   run these tracks as well; without it the shell's plain stand-ins, which load fast
 *   ?photo=07|vertical   the camera of a reference photo (see views.ts)
 */
import { Vector3 } from 'three';
import type { GameSystem } from '../../shared/types';
import type { SystemEntry } from '../../src/app/compose';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { standIns } from '../../src/app/systems';
import { createInteriorSystem } from '../../src/interiors';
import { cutGround } from './ground-hole';
import { VIEWS, type View } from './views';

// The page is ready when the lab has moved to its view, not when the app has drawn its first picture somewhere else.
let ready = false;
Object.defineProperty(window, '__ready', { get: () => ready, set: () => {}, configurable: true });

const q = new URLSearchParams(location.search);
const wanted = new Set((q.get('with') ?? '').split(',').filter(Boolean));
const SU = 'w25774831';

const interiors = createInteriorSystem({ always: true });
const light: GameSystem = q.get('light') === 'stand-in' ? (await import('../../src/app/light')).createPlaceholderLight() : (await import('../../src/light')).createLight();

/** A camera of our own on top of the player's: for photos, whose lens and eye height differ from the game's. */
let camera: View | null = null;

/** Runs first: gives the building its exterior model, and places the lab's camera before the light looks at it. */
const first: GameSystem = {
  id: 'light-placeholder',
  async init(ctx) {
    const e = ctx.manifest.buildings.find((b) => b.id === SU);
    if (e && !e.model) {
      e.model = { path: 'models/landmarks/student_union.glb', lod1Path: 'models/landmarks/student_union_lod1.glb', lod1Distance: 200 };
      e.anchor = [e.anchor[0], 0, e.anchor[2]];
      e.baseY = 0;
    }
    await light.init(ctx);
  },
  ...(light.step ? { step: (dt: number, ctx: Parameters<NonNullable<GameSystem['step']>>[1]) => light.step!(dt, ctx) } : {}),
  update(dt, ctx) {
    const c = ctx.camera;
    if (camera) {
      c.position.set(...camera.eye);
      c.rotation.set((camera.look[1] * Math.PI) / 180, (-camera.look[0] * Math.PI) / 180, 0, 'YXZ');
      const l = camera.lens;
      if (l) {
        // The photo's frame sits in the middle of the canvas, whatever shape the canvas has.
        const s = Math.min(innerWidth / l.w, innerHeight / l.h);
        const vw = innerWidth / s;
        const vh = innerHeight / s;
        const cx = l.cx + (vw - l.w) / 2;
        const cy = l.cy + (vh - l.h) / 2;
        const w = 2 * Math.max(cx, vw - cx);
        const h = 2 * Math.max(cy, vh - cy);
        c.fov = (2 * Math.atan(h / 2 / l.f) * 180) / Math.PI;
        c.aspect = w / h;
        c.setViewOffset(w, h, w / 2 - cx, h / 2 - cy, vw, vh);
      }
      c.updateProjectionMatrix();
      c.updateMatrixWorld();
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

const game = await startApp({ systems: standIns(), replace, add, view: 'pos=233.2,-116&look=149,0&time=13' });
const app = game.ctx as AppContext;
cutGround(app.scene, interiors.indoors?.index.buildings ?? []);

/** Put the player on the floor at that height, and turn it. */
function stand(x: number, y: number, z: number, yaw: number, pitch: number): void {
  const s = game.controller.state as { x: number; y: number; z: number; vx: number; vy: number; vz: number; mode: string; grounded: boolean };
  Object.assign(s, { x, y, z, vx: 0, vy: 0, vz: 0, mode: 'walk', grounded: true });
  game.controller.setView((yaw * Math.PI) / 180, (pitch * Math.PI) / 180);
}

async function show(v: View, time?: number): Promise<void> {
  const [x, y, z] = v.eye;
  await interiors.hold(SU);
  camera = null;
  app.camera.clearViewOffset();
  app.camera.fov = 65;
  app.camera.updateProjectionMatrix();
  await game.goto(`pos=${x},${z}&look=${v.look.join()}&time=${time ?? 13}`);
  stand(x, y - 1.7, z, v.look[0], v.look[1]);
  camera = v.free || v.lens ? v : null;
  await new Promise<void>((done) => {
    let n = 0;
    const wait = () => (!game.busy() && ++n > 12 ? done() : requestAnimationFrame(wait));
    wait();
  });
}

const report = () => Object.assign(window.__stats, { interiors: interiors.stats(), light: (light as { stats?: () => unknown }).stats?.() });

Object.assign(window, {
  __interiors: interiors,
  __stand: stand,
  __Vector3: Vector3,
  /** { at: 'atrium' } or { photo: '07' } or { pos: 'x,y,z', look: 'yaw,pitch' }, each with time. y is the eye's height. */
  __shot: async (query: Record<string, string>) => {
    const time = query.time ? Number(query.time) : undefined;
    const name = query.at ?? (query.photo ? `photo-${query.photo}` : '');
    if (name) {
      const v = VIEWS[name];
      if (!v) throw new Error(`no view "${name}": ${Object.keys(VIEWS).join(', ')}`);
      await show(v, time);
    } else if (query.pos?.split(',').length === 3) {
      const [x, y, z] = query.pos.split(',').map(Number) as [number, number, number];
      const [yaw = 0, pitch = 0] = (query.look ?? '0,0').split(',').map(Number);
      await show({ eye: [x, y, z], look: [yaw, pitch], free: query.free !== '0' }, time);
    } else {
      camera = null;
      await game.goto(new URLSearchParams(query).toString());
    }
    report();
  },
});

// The app shell answers --view as well; ours knows the named places.
const shot = (window as unknown as { __shot: (q: Record<string, string>) => Promise<void> }).__shot;
Object.assign(window, { __view: (text: string) => shot(Object.fromEntries(new URLSearchParams(text.replace(/^[^?]*\?/, '')))) });

const start = q.get('at') ?? (q.get('photo') ? `photo-${q.get('photo')}` : '');
if (start && VIEWS[start]) await show(VIEWS[start]!, q.get('time') ? Number(q.get('time')) : 13);
report();
ready = true;
