/**
 * Can people get everywhere in the Student Union's rebuilt rooms (the lower level, the bookstore, the market)? Floods the floors from a place on the lower level (about ten seconds, no browser):
 *   npx tsx labs/interiors/reach.ts
 * Reports rooms and places for people nobody can reach, and holes in the floor.
 */
import { Explorer, openLibrary, reached } from '../interiors-king_library/walker';

const lib = await openLibrary('w25774831', 'data/interiors/index.json', { 'data/interiors/student_union.json': 'data/interiors/student_union_corner.json' });
const { space } = lib;
const e = new Explorer(lib, { u: 29.2, v: -24.5, y: -4.1 }, 0.2, undefined, { u0: -76, v0: -34, u1: 72, v1: 40 });
console.log(`${e.nodes.length} places to stand`);
let bad = 0;
const say = (what: string, list: string[]) => {
  bad += list.length;
  console.log(list.length ? `FAIL ${what}: ${list.length}  ${list.slice(0, 24).join('  ')}` : `ok   ${what}`);
};
/** Between a round table and the stair in the atrium lounge, as in the photo: people squeeze in, a body in this check doesn't. */
const TIGHT = 'chair_mesh.18.0';
/** Rooms above the lower level that were rebuilt after the tour video. */
const UP = ['bookstore', 'bookstore.stair', 'market'];
const lower = (y: number) => y < -3;
const mine = (x: number, y: number, z: number) => lower(y) || UP.includes(space.roomAt(x, y + 0.5, z)?.id ?? '');
// bowling.way.s is the thickness of a wall, 15 cm deep: the grid steps over it. Behind a counter only its staff stand.
const rooms = reached(lib, e);
say('rooms nobody can reach', space.data.rooms.filter((r) => (r.level === 'lower' || UP.includes(r.id)) && r.id !== 'bowling.way.s' && !rooms.get(r.id)).map((r) => r.id));
const spots = space.spots().filter((s) => mine(s.x, s.y, s.z) && s.kind !== 'serve' && !s.id.endsWith(TIGHT));
say(
  `places nobody can reach (of ${spots.length})`,
  spots.flatMap((s) => {
    const [u, v] = space.frame.grid(s.x, s.z);
    return e.near({ u, v, y: s.y }, s.kind === 'seat' ? 1.35 : 1.1) < 0 ? [`${s.id}:${s.kind}(${u.toFixed(1)},${v.toFixed(1)})`] : [];
  }),
);
say('holes in the floor', e.drops.filter((d) => {
  const [x, z] = space.frame.point(d.u, d.v);
  return mine(x, d.y, z);
}).map((d) => `(${d.u.toFixed(1)},${d.v.toFixed(1)}) ${d.y.toFixed(2)}->${d.to.toFixed(2)}`));
process.exitCode = bad ? 1 : 0;
