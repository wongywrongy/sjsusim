/**
 * One person on the real campus, in the game's own light: the old body or the new student, from the same camera.
 *   /labs/people-next/?who=new&view=1m&time=13        view: 1m, 5m, 20m, hand, ear, shoe, back, turn
 *   &who=old|new|both      both: side by side, for walking around by hand (keys o, n, b change it)
 *   &yaw=30                turns the person, degrees   &spin=1 lets them turn
 *   &clip=walk&t=0.4       a motion of clips.json held at 0..1 of its length; without `t` it runs
 *   &head=20,5             where the head looks, degrees   &lod=0..3   &clay=1 no pictures   &black=1 outline only
 *   &dist=2&at=1.5&fov=40  a camera of its own
 */
import { startApp } from '../../src/app/start';
import type { AppContext } from '../../src/app/context';
import type { GameSystem } from '../../shared/types';
import { type Shown, createStage } from './stage';

const VIEWS: Record<string, Partial<Shown>> = {
  '1m': { dist: 1, at: 1.62, fov: 32 },
  '5m': { dist: 5, at: 0.95, fov: 26 },
  '20m': { dist: 20, at: 0.95, fov: 26 },
  hand: { dist: 0.7, at: 0.86, fov: 26, side: 0.27 },
  ear: { dist: 0.6, at: 1.63, fov: 22, yaw: 90 },
  shoe: { dist: 1.3, at: 0.16, fov: 26 },
  back: { dist: 3.4, at: 1.15, fov: 26, yaw: 200 },
  turn: { dist: 4.2, at: 0.93, fov: 30 },
};
const q = new URLSearchParams(location.search);
const stage = createStage();
const system: GameSystem = { id: 'people', init: (c) => stage.init(c as AppContext), step: (dt) => stage.step(dt), update: (dt) => stage.update(dt) };

type Look = Record<string, string>;
const SPOT = 'pos=-26,61&look=20,2';
function plan(o: Look): Shown {
  const v = VIEWS[o.view ?? '5m'] ?? {};
  const n = (k: string, d: number) => (o[k] !== undefined ? Number(o[k]) : d);
  const [hy = 0, hp = 0] = (o.head ?? '0,0').split(',').map(Number);
  return {
    who: (o.who ?? 'new') as Shown['who'], dist: n('dist', v.dist ?? 5), at: n('at', v.at ?? 1), fov: n('fov', v.fov ?? 28), side: n('side', v.side ?? 0), up: n('up', 0), yaw: n('yaw', v.yaw ?? 0) + (o.yaw !== undefined ? v.yaw ?? 0 : 0),
    around: n('around', o.view === '20m' ? 25 : 0), clip: o.clip ?? 'idle', t: o.t === undefined ? null : Number(o.t), head: [hy, hp], lod: n('lod', -1), clay: o.clay === '1', black: o.black === '1', spin: o.spin === '1', wear: o.wear ?? '', blink: n('blink', 0), free: o.free === '1',
  };
}
const replace = { people: system, ride: null, game: null, interiors: null, audio: null, backdrop: null, streets: null };
const game = await startApp({ replace, view: `${SPOT}&time=${q.get('time') ?? 13}` });
async function show(o: Look): Promise<void> {
  await game.goto(`${SPOT}&time=${o.time ?? '13'}`);
  stage.set(plan(o));
  for (let i = 0; i < 40; i++) await new Promise((r) => requestAnimationFrame(r));
}
Object.assign(window, { __shot: show, __view: (t: string) => show(Object.fromEntries(new URLSearchParams(t.replace(/^[^?]*\?/, '')))), __stage: stage });
await show(Object.fromEntries(q));
addEventListener('keydown', (e) => {
  const who = ({ o: 'old', n: 'new', b: 'both' } as const)[e.key as 'o'];
  if (who) stage.set({ ...stage.shown, who });
});
