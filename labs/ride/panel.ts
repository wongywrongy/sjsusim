/** Numbers and a few scripted rides for people who open the lab page. Hidden with ?ui=0 and in screenshots. */
import type { Game } from '../../src/app/start';
import { type RideSystem, SURFACES, isRiding, rideSpeed, surfaceAt } from '../../src/ride';

const RIDES: [string, string][] = [
  ['7th Street paseo', 'route=seventh'],
  ['Paseo de San Carlos, sprinting', 'route=carlos&pace=sprint'],
  ['Around the Tower Hall lawn', 'route=lawn'],
  ['7th Street from behind', 'route=seventh&cam=chase'],
  ['On foot, running', 'route=seventh&pace=run'],
];

export function createPanel(o: { game: Game; ride: RideSystem; play(query: string): void; stop(): void }): void {
  const q = new URLSearchParams(location.search);
  if (navigator.webdriver ? q.get('ui') !== '1' : q.get('ui') === '0') return;
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;left:12px;top:12px;z-index:6;padding:10px 12px;border-radius:8px;background:rgba(14,18,24,.72);color:#f2f0ea;font:13px/1.5 system-ui,sans-serif;pointer-events:auto';
  const numbers = document.createElement('div');
  numbers.style.cssText = 'font-variant-numeric:tabular-nums;white-space:pre';
  const button = (label: string, act: () => void) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.style.cssText = 'display:block;width:100%;margin:4px 0 0;padding:4px 8px;border:0;border-radius:5px;background:rgba(255,255,255,.14);color:inherit;font:inherit;text-align:left;cursor:pointer';
    b.addEventListener('click', act);
    return b;
  };
  box.append(numbers, ...RIDES.map(([label, query]) => button(`Watch: ${label}`, () => o.play(query))), button('Take the keys', o.stop));
  document.body.append(box);
  setInterval(() => {
    const s = o.game.controller.state;
    const on = isRiding(s);
    const speed = on ? rideSpeed(s) : Math.hypot(s.vx, s.vz);
    const surface = on ? s.ride!.surface : surfaceAt(o.game.controller.world, s.x, s.z);
    const stats = window.__stats as { calls?: number; triangles?: number };
    numbers.textContent = `${s.mode}  ${speed.toFixed(1)} m/s  ${(speed * 2.237).toFixed(0)} mph\n${surface}, rolling ${SURFACES[surface].roll}\nlean ${on ? ((s.ride!.lean * 180) / Math.PI).toFixed(0) : 0} degrees\n${stats.calls ?? 0} draw calls, ${((stats.triangles ?? 0) / 1000).toFixed(0)}k triangles`;
  }, 150);
}
