/**
 * The new cars in the game's own street and garage, next to the old ones, from fixed cameras.
 *   /labs/cars/?who=new&view=front34&time=13      view: side, front34, rear34, 1m, 5m, 20m, wheel, plate, inside, turn
 *   &who=old|new|row|meet   row: seven dealt cars one after the other, meet: ten side by side with six hoods open      &place=street|garage
 *   &paint=8a1019&metal=1&seed=3&tuned=0.8&second=satin:3d4a44&lights=1&dirt=0.2   and any part of CarMods: &rim=fan&stance=low&wing=1
 *   &yaw=45  turns the car      &door=0..1  opens the driver's door      &around, dist, at, fov  move the camera      &lod=0..4  one level      &black=1  outline
 */
import { startApp } from '../../src/app/start';
import type { AppContext } from '../../src/app/context';
import { createStage, type Shown } from './stage';
import type { GameSystem } from '../../shared/types';

/** dist, height looked at, field of view, degrees round the car (0: from the front), then where on the car: meters forward, to its left, and how much higher the eye is. */
const VIEWS: Record<string, [number, number, number, number, number?, number?, number?]> = {
  side: [7, 0.62, 40, 90], front34: [6, 0.62, 42, 38], rear34: [6, 0.62, 42, 145], '1m': [2.4, 0.7, 50, 50, 1.0, 0.5, 0.9], '5m': [6.5, 0.7, 42, 35], '20m': [21, 0.8, 30, 40],
  wheel: [1.7, 0.36, 34, 70, 1.25, 0.85, 0.15], plate: [1.7, 0.72, 40, 172, -2.1, 0, 0.3], head: [1.5, 0.62, 36, 30, 1.9, 0.6, 0.25], mirror: [1.1, 0.95, 36, 25, 0.3, 0.9, 0.12], inside: [1.5, 0.95, 50, 75, 0.1, 0.5, 0.35],
  turn: [7.2, 0.6, 38, 0], front: [6.5, 0.6, 32, 0], rear: [6.5, 0.6, 32, 180],
};
const q = new URLSearchParams(location.search);
const stage = createStage();
const system: GameSystem = { id: 'cars-lab', init: (c) => stage.init(c as AppContext), update: () => stage.update() };
type Look = Record<string, string>;

function plan(o: Look): Shown {
  const v = VIEWS[o.view ?? 'front34'] ?? VIEWS.front34!;
  const n = (k: string, d: number) => (o[k] !== undefined ? Number(o[k]) : d);
  return {
    who: (o.who ?? 'new') as Shown['who'], place: (o.place ?? 'street') as Shown['place'], dist: n('dist', v[0]), at: n('at', v[1]), fov: n('fov', v[2]), around: n('around', v[3]), up: n('up', v[6] ?? 0.85), fore: n('fore', v[4] ?? 0), side: n('side', v[5] ?? 0),
    yaw: n('yaw', 0), lod: n('lod', -1), black: o.black === '1', look: o, free: o.free === '1',
  };
}
const at = (o: Look) => (o.place === 'garage' ? 'pos=196.73,10.18,274.39&look=57.3,-1.3' : 'pos=-16,-198&look=60,-2');
const game = await startApp({ replace: { people: system, ride: null, game: null, interiors: null, audio: null, backdrop: null }, view: `${at(Object.fromEntries(q))}&time=${q.get('time') ?? 13}` });
async function show(o: Look): Promise<void> {
  await game.goto(`${at(o)}&time=${o.time ?? '13'}`);
  await stage.set(plan(o));
  for (let i = 0; i < 40; i++) await new Promise((r) => requestAnimationFrame(r));
  if (o.who === 'meet') console.warn('MEET', JSON.stringify(stage.numbers));
}
Object.assign(window, { __shot: show, __view: (t: string) => show(Object.fromEntries(new URLSearchParams(t.replace(/^[^?]*\?/, '')))), __stage: stage });
await show(Object.fromEntries(q));
