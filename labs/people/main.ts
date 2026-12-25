/**
 * The real game with the people system in the place it has in the game: right after the ride, before the light.
 *   /labs/people/?pos=-22,56&look=20,2        any view of the game works here, and besides:
 *   &body=1                                   the view from behind
 *   &walk=0,1&run=1&for=2.5                   hold the stick (strafe, forward) for so many seconds, then take the picture
 *   &bike=1                                   on the bike
 *   &jump=1.5                                 with walk: hold jump after so many seconds
 *   &from=right,up,ahead                      with body=1: a camera of its own, meters from the feet, looking at the player
 * `window.__people` is the running system.
 */
import { startApp } from '../../src/app/start';
import { systems as defaults } from '../../src/app/systems';
import type { InteriorSystem } from '../../src/interiors';
import { createInteriorSystem } from '../../src/interiors';
import { createPeopleSystem } from '../../src/people';
import { type RideSystem, createRideSystem } from '../../src/ride';
import { settings } from '../../src/ui/settings';

const ride: RideSystem = createRideSystem({});
const interiors: InteriorSystem = createInteriorSystem();
const people = createPeopleSystem({ ride: () => ride, interiors: () => interiors });
const own: Record<string, unknown> = { ride, people, interiors };
const list = defaults.map((s) => own[(s as { id?: string }).id ?? ''] ?? s);
if (!list.includes(people)) list.splice(list.indexOf(ride) + 1, 0, people);

const game = await startApp({ systems: list as never });
Object.assign(window, { __people: people });

const frame = () => new Promise((r) => requestAnimationFrame(r));
const seconds = async (s: number) => {
  const end = performance.now() + s * 1000;
  while (performance.now() < end) await frame();
};
type Look = Record<string, string>;

async function show(q: Look): Promise<void> {
  const { input } = game.controller;
  const poll = Object.getPrototypeOf(input).poll as typeof input.poll;
  input.poll = poll.bind(input);
  settings.set('thirdPerson', q.body === '1');
  const plain = Object.entries(q).filter(([k]) => !['body', 'walk', 'run', 'for', 'bike', 'from', 'jump'].includes(k));
  await game.goto(plain.map(([k, v]) => `${k}=${v}`).join('&'));
  if (people.player) people.player.lens = q.from ? (q.from.split(',').map(Number) as [number, number, number]) : null;
  const riding = () => ride.riding;
  if ((q.bike === '1') !== riding()) ride.toggle();
  if (q.walk || q.bike) {
    const [x = 0, z = 0] = (q.walk ?? '0,0').split(',').map(Number);
    const t0 = performance.now();
    input.poll = (dt) => ({ ...poll.call(input, dt), moveX: x, moveZ: z, run: q.run === '1', jump: q.jump !== undefined && performance.now() - t0 > Number(q.jump) * 1000 });
    await seconds(Number(q.for ?? 2));
  } else await seconds(0.7);
}
// The screenshot tool asks for the game's own hook first, so the lab takes its place.
Object.assign(window, { __shot: show, __view: (text: string) => show(Object.fromEntries(new URLSearchParams(text.replace(/^[^?]*\?/, '')))) });
const first = Object.fromEntries(new URLSearchParams(location.search)) as Look;
if (first.body || first.walk || first.bike) await show(first);
