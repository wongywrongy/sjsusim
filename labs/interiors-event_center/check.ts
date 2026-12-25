/**
 * The long check of the Event Center's inside (no browser):  npx tsx labs/interiors-event_center/check.ts [--route]
 * The interiors track's audit, then a flood from the street: rooms and places nobody can reach, holes, floors that do not meet,
 * how much of each stand can be walked. --route also writes route.json, the tour walk.test.ts takes on every test run.
 */
import { writeFileSync } from 'node:fs';
import { audit } from '../../src/interiors/audit';
import { Explorer, type Place, openArena } from './walker';

const lib = await openArena();
const { space, query } = lib;
const F = space.frame;
const body = { radius: 0.35, height: 1.8, stepUp: 0.4 };
let bad = 0;
const say = (what: string, list: string[]) => {
  bad += list.length;
  console.log(list.length ? `FAIL ${what}: ${list.length}  ${list.slice(0, 16).join('  ')}` : `ok   ${what}`);
};
const f = (n: number) => n.toFixed(1);
const ground = (u: number, v: number, y = 1): Place => {
  const [x, z] = F.point(u, v);
  return { u, v, y: query.floorAt({ x, y, z, ...body }) };
};

// The file's outline is the footprint on the ground, which also cuts the terrain; upstairs the arms of the concourse stand out over it.
const west = space.data.outline.filter(([u, v]) => u < -23 && v > -28 && v < 29.5);
const turn = west.findIndex(([, v], i) => i > 0 && v > 20 && west[i - 1]![1] < 0);
west.splice(turn, 0, [-23.7, -28.9], [-19, -34.9], [60.4, -34.9], [60.4, 36.6], [-19, 36.6], [-23.7, 29.7]);
const wide = Object.assign(Object.create(space), { data: { ...space.data, outline: west } }) as typeof space;
const a = audit(wide, query);
const seat = (id: string) => id.includes(':ec_seat');
console.log('audit: rooms', JSON.stringify(Object.fromEntries(Object.entries(a.area).filter(([id]) => !/west\.|long/.test(id)))));
const open = space.data.doors.filter((d) => d.outside && d.kind !== 'shut').map((d) => d.id);
say('audit: outside doors that let nobody in', open.filter((d) => !a.entered.includes(d)));
say('audit: drops', a.drops.map(([u, v, y, to]) => `(${f(u)},${f(v)}) ${y.toFixed(2)}->${to.toFixed(2)}`));
say('audit: outdoor ground inside', a.bare.map(([u, v, y]) => `(${f(u)},${f(v)}) ${y.toFixed(2)}`));
say('audit: lost places other than seats', a.lostSpots.filter((s) => !seat(s)));
say(`audit: lost seats of ${space.spots().filter((s) => seat(s.id)).length}`, a.lostSpots.filter(seat));

const e = new Explorer(lib, ground(-86, -5));
console.log(`${e.nodes.length} places to stand, 0.3 m apart`);
const rooms = new Map(space.rooms.map((r) => [r.id, 0]));
for (const n of e.nodes) {
  const [x, z] = F.point(n.u, n.v);
  const r = space.roomAt(x, n.y + 0.9, z);
  if (r) rooms.set(r.id, rooms.get(r.id)! + 1);
}
say('rooms nobody can reach', [...rooms].filter(([id, n]) => n === 0 && !id.endsWith('.stand')).map(([id]) => id));
const inside = (p: Place) => p.u > -48 && p.u < 58 && p.v > -34 && p.v < 35.7;
say('holes in floors', e.drops.filter((d) => inside(d) && d.y - d.to > 0.45).map((d) => `(${f(d.u)},${f(d.v)}) ${d.y.toFixed(2)}->${d.to.toFixed(2)}`));
// Nobody may stand at a height that is no floor of ours.
say(
  'standing in the air or in a wall inside',
  e.nodes.filter((n) => n.u > -22 && n.u < 48.5 && n.v > -27 && n.v < 28.7 && !space.roomAt(...(([x, z]) => [x, n.y + 0.9, z] as const)(F.point(n.u, n.v)))).map((n) => `(${f(n.u)},${f(n.v)}) ${n.y.toFixed(2)}`),
);

if (process.argv.includes('--route')) {
  const up = (u: number, v: number): Place => ({ u, v, y: 6.25 });
  const floor = (u: number, v: number): Place => ({ u, v, y: 0.05 });
  const stops: [string, Place][] = [
    ['the street', ground(-86, -5)],
    ['south terrace', up(-45, -24)],
    ['south-west entrance', up(-27, -18.6)],
    ['west foyer', up(-24, -3)],
    ['north-west entrance', up(-27, 20.3)],
    ['south-west entrance again', up(-20, -26)],
    ['south arm', up(17, -30.5)],
    ['east end of the south arm', up(54, -24.5)],
    ['head of an aisle', up(21.39, -27.8)],
    ['the floor, down the aisle', floor(21.39, -9.9)],
    ['centre of the court', { u: 22.6, v: 0.8, y: 0.05 }],
    ['up the north side', up(30.24, 29.6)],
    ['north arm', up(4, 32)],
    ['down the corner stair', floor(0.2, 10.4)],
    ['north corner entrance', floor(-6, 11.9)],
    ['hall', floor(-14, 20)],
    ['passage', floor(-28, 14)],
    ['lobby', { u: -44, v: 12, y: 0.17 }],
    ['the entrance court', ground(-55, 9.5)],
    ['lobby again', { u: -44, v: 12, y: 0.17 }],
    ['the floor again', floor(-1, 0.8)],
    ['up the west stand', up(-23.8, -3.6)],
    ['out by the south-west doors', up(-37, -20)],
    ['the street again', ground(-86, -5)],
  ];
  const legs: { name: string; path: [number, number, number][] }[] = [];
  let from = e.near(stops[0]![1]);
  const lost: string[] = [];
  const detours: string[] = [];
  for (const [name, p] of stops.slice(1)) {
    const to = e.near(p);
    const path = to < 0 ? null : e.route(from, to);
    if (!path) {
      lost.push(`${name}${to < 0 ? ' (not reached)' : ''}`);
      continue;
    }
    const keep = path.filter((q, i) => {
      const [b, c] = [path[i - 1], path[i + 1]];
      return !b || !c || Math.abs((q.u - b.u) * (c.v - q.v) - (q.v - b.v) * (c.u - q.u)) > 1e-6 || Math.abs(c.y - q.y - (q.y - b.y)) > 0.03;
    });
    const long = path.length * 0.3;
    const direct = Math.hypot(p.u - e.nodes[from]!.u, p.v - e.nodes[from]!.v);
    if (long > 2.2 * direct + 25) detours.push(`${name}: ${long.toFixed(0)} m for ${direct.toFixed(0)}`);
    legs.push({ name, path: keep.map((q) => [Number(q.u.toFixed(2)), Number(q.v.toFixed(2)), Number(q.y.toFixed(3))]) });
    from = to;
  }
  say('tour stops without a way', lost);
  say('detours (a way is shut)', detours);
  writeFileSync(new URL('./route.json', import.meta.url), `{"legs":[\n${legs.map((l) => JSON.stringify(l)).join(',\n')}\n]}\n`);
  console.log(`route.json: ${legs.length} legs, ${legs.reduce((n, l) => n + l.path.length, 0)} corners`);
}
process.exitCode = bad ? 1 : 0;
