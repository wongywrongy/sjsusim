/**
 * The long check of the recreation center's inside (no browser):
 *   npx tsx labs/interiors-rec_center/check.ts [--route] [--map <level height>]
 * Floods every floor from the street with the player's body: rooms and places nobody can reach, holes in floors, ground that is missing
 * under the upper floors, furniture in walls or in other furniture. --route also writes route.json, the tour walk.test.ts walks.
 */
import { writeFileSync } from 'node:fs';
import { inRing } from '../../src/interiors/floors';
import { place } from '../../src/interiors/frame';
import { BOX, Explorer, type Place, openCenter, reached } from './walker';

type P = [number, number];
const lib = await openCenter();
const { space, query } = lib;
const F = space.frame;
const body = { radius: 0.35 as const, height: 1.8, stepUp: 0.4 };
const [G, S] = [0.17, 5.65];
let bad = 0;
const say = (what: string, list: string[]) => {
  bad += list.length;
  console.log(list.length ? `FAIL ${what}: ${list.length}  ${list.slice(0, 24).join('  ')}` : `ok   ${what}`);
};
const ground = (u: number, v: number): Place => {
  const [x, z] = F.point(u, v);
  return { u, v, y: query.floorAt({ x, y: 1, z, ...body }) };
};
const START = ground(-27, 47);
const e = new Explorer(lib, START, 0.25, body, BOX);
console.log(`${e.nodes.length} places to stand, 0.25 m apart`);
const rooms = reached(lib, e);
console.log([...rooms].map(([id, n]) => `${id} ${n}`).join(', '));
say('rooms nobody can reach', [...rooms].filter(([id, n]) => n === 0 && !id.endsWith('.air')).map(([id]) => id));
const spots = space.spots();
say(`places for people nobody can reach (of ${spots.length})`, spots.flatMap((s) => {
  const [u, v] = F.grid(s.x, s.z);
  return e.near({ u, v, y: s.y }, 1.1) < 0 ? [`${s.id}(${u.toFixed(1)},${v.toFixed(1)},${s.y.toFixed(1)})`] : [];
}));
say('places for people outside every room', spots.filter((s) => !s.room).map((s) => `${s.id}(${F.grid(s.x, s.z).map((n) => n.toFixed(1)).join()})`));
const out = space.data.outline as P[];
const pool = e.drops.filter((d) => d.y - d.to > 0.6 && !inRing(out, d.u, d.v) && d.y < 0.2);
if (pool.length) console.log(`note ${pool.length} steps down outdoors at the pool deck's edge: look at the deck in data/structures.json`);
say('holes in floors', e.drops.filter((d) => d.y - d.to > 0.6 && !pool.includes(d)).map((d) => `(${d.u.toFixed(1)},${d.v.toFixed(1)}) ${d.y.toFixed(2)}->${d.to.toFixed(2)}`));
// inside the walls, but reached only through one: nobody may stand between the storeys or on a roof
const HEIGHTS = [G, S];
say('odd heights inside', e.nodes.filter((n) => inRing(out, n.u, n.v) && !HEIGHTS.some((h) => Math.abs(n.y - h) < 0.05) && !(n.u > -25.5 && n.u < -13 && n.v > 14 && n.v < 21) && !(n.u > -1.7 && n.u < 2 && n.v > 4.7 && n.v < 29.4)).map((n) => `(${n.u.toFixed(1)},${n.v.toFixed(1)}) ${n.y.toFixed(2)}`));
const high: string[] = [];
for (let u = BOX.u0; u < BOX.u1; u += 0.5)
  for (let v = BOX.v0; v < BOX.v1; v += 0.5) {
    if (inRing(out, u, v)) continue;
    const p = ground(u, v);
    const [x, z] = F.point(u, v);
    // raised by the interior, not by an outdoor structure such as the pool's bleachers
    if (p.y > 1.2 && lib.indoors.near(x, z) && lib.indoors.floorAt(x, z, 1.4) === p.y) high.push(`(${u},${v}) ${p.y.toFixed(2)}`);
  }
say('outdoor ground missing under upper floors', high);

// ---------- furniture in walls, blocks and other furniture ----------
type Box = { name: string; ring: P[]; lo: number; hi: number; cu: number; cv: number; r: number };
const boxes: Box[] = [];
for (const [item, rows] of Object.entries(space.data.props))
  for (const [i, [u, v, h, yaw]] of rows.entries())
    for (const [x0, y0, x1, y1, lo, hi] of space.kit?.items[item]?.solid ?? []) {
      const s = Math.min(0.05, (x1 - x0) / 3, (y1 - y0) / 3);
      const ring = ([[x0 + s, y0 + s], [x1 - s, y0 + s], [x1 - s, y1 - s], [x0 + s, y1 - s]] as P[]).map(([x, y]) => place(u, v, yaw, x, y) as P);
      const [cu, cv] = place(u, v, yaw, (x0 + x1) / 2, (y0 + y1) / 2);
      boxes.push({ name: `${item}.${i}(${u},${v},${h})`, ring, lo: h + lo + 0.05, hi: h + hi - 0.05, cu, cv, r: Math.hypot(x1 - x0, y1 - y0) / 2 });
    }
const cross = (a: P, b: P, c: P, d: P) => {
  const o = (p: P, q: P, r: P) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
  return o(a, b, c) * o(a, b, d) < 0 && o(c, d, a) * o(c, d, b) < 0;
};
const meet = (a: P[], b: P[]) => a.some((p, i) => b.some((q, j) => cross(p, a[(i + 1) % a.length]!, q, b[(j + 1) % b.length]!))) || a.some((p) => inRing(b, ...p)) || b.some((p) => inRing(a, ...p));
const solids = [...space.data.walls.map(([u0, v0, u1, v1, lo, hi]) => ({ ring: [[u0, v0], [u1, v1]] as P[], lo, hi })), ...space.data.blocks.map((b) => ({ ring: b.ring as P[], lo: b.lo, hi: b.hi }))];
say('furniture in walls or columns', boxes.filter((b) => solids.some((w) => w.lo < b.hi && w.hi > b.lo && (w.ring.length === 2 ? cross(b.ring[0]!, b.ring[2]!, w.ring[0]!, w.ring[1]!) || cross(b.ring[1]!, b.ring[3]!, w.ring[0]!, w.ring[1]!) : meet(b.ring, w.ring)))).map((b) => b.name));
const pairs: string[] = [];
for (const [i, p] of boxes.entries())
  for (const q of boxes.slice(i + 1)) {
    if (Math.hypot(p.cu - q.cu, p.cv - q.cv) > p.r + q.r || p.lo > q.hi || q.lo > p.hi || p.name === q.name) continue;
    if (/^chair|^table/.test(p.name) && /^chair|^table/.test(q.name)) continue;
    if (meet(p.ring, q.ring)) pairs.push(`${p.name}+${q.name}`);
  }
say('furniture in furniture', pairs);

const mapAt = process.argv.indexOf('--map');
if (mapAt > 0) {
  const h = Number(process.argv[mapAt + 1]);
  const on = new Set(e.nodes.filter((n) => Math.abs(n.y - h) < 0.3).map((n) => `${Math.round(n.u / 0.9)},${Math.round(n.v / 0.9)}`));
  for (let j = Math.round(BOX.v1 / 0.9); j >= Math.round(BOX.v0 / 0.9); j--) {
    let row = `${(j * 0.9).toFixed(0).padStart(4)} `;
    for (let i = Math.round(BOX.u0 / 0.9); i <= Math.round(BOX.u1 / 0.9); i++) row += on.has(`${i},${j}`) ? '.' : inRing(out, i * 0.9, j * 0.9) ? '#' : ' ';
    console.log(row);
  }
}

// ---------- the tour ----------
if (process.argv.includes('--route')) {
  const at = (u: number, v: number, y: number): Place => ({ u, v, y });
  const stops: [string, Place][] = [
    ['the paseo', START],
    ['lobby', at(-27.6, 26, G)],
    ['past the gates', at(-24.0, 25, G)],
    ['climbing hall', at(-46, 16, G)],
    ['lounge', at(-36, 14, G)],
    ['fitness floor', at(-14, 8, G)],
    ['machine floor', at(-20, -14, G)],
    ['pool deck', at(6, -21.6, G)],
    ['activity court', at(-39, -14, G)],
    ['corridor', at(20, -1.0, G)],
    ['multipurpose room', at(47, -8, G)],
    ['gym, first court', at(10.6, 16, G)],
    ['gym, third court', at(46, 16, G)],
    ['top of the stair', at(-12, 17.6, S)],
    ['track, north side', at(20, 31.5, S)],
    ['track, east side', at(52.5, 16, S)],
    ['track, south side', at(20, 1.0, S)],
        ['upper cardio', at(20, -8, S)],
    ['studio', at(-20, -14, S)],
    ['south bay', at(-30, -38, S)],
    ['south terrace', at(-16.8, -38, S)],
    ['north terrace', at(-43, 18, S)],
    ['climbing balcony', at(-38, 8, S)],
    ['lobby again', at(-27.6, 26, G)],
    ['the paseo again', START],
  ];
  // the visit for the browser: street, door, lobby, gym, weights, pool deck, climbing hall and out again by the main doors
  const visit: [string, Place][] = [['the paseo', START], ['lobby', at(-27.6, 26, G)], ['gym', at(10.6, 16, G)], ['weights', at(-14, 8, G)], ['pool deck', at(6, -27, G)], ['climbing hall', at(-46, 16, G)], ['out again', START]];
  const lost: string[] = [];
  type Leg = { name: string; path: [number, number, number][] };
  const walkTo = (stops: [string, Place][]): Leg[] => {
  const legs: Leg[] = [];
  let from = e.near(stops[0]![1]);
  for (const [name, p] of stops.slice(1)) {
    const to = e.near(p, 2.5);
    const path = to < 0 ? null : e.route(from, to);
    if (!path) {
      lost.push(`${name}${to < 0 ? '(not reached)' : ''}`);
      continue;
    }
    const keep = path.filter((q, i) => {
      const [a, b] = [path[i - 1], path[i + 1]];
      return !a || !b || Math.abs((q.u - a.u) * (b.v - q.v) - (q.v - a.v) * (b.u - q.u)) > 1e-6 || Math.abs(b.y - q.y - (q.y - a.y)) > 0.02;
    });
    legs.push({ name, path: keep.map((q) => [Number(q.u.toFixed(2)), Number(q.v.toFixed(2)), Number(q.y.toFixed(3))]) });
    from = to;
  }
  return legs;
  };
  const legs = walkTo(stops);
  say('tour stops without a way', lost);
  writeFileSync(new URL('./route.json', import.meta.url), `{"legs":[\n${legs.map((l) => JSON.stringify(l)).join(',\n')}\n],"visit":[\n${walkTo(visit).map((l) => JSON.stringify(l)).join(',\n')}\n]}\n`);
  console.log(`route.json: ${legs.length} legs, ${legs.reduce((n, l) => n + l.path.length, 0)} corners`);
}
process.exitCode = bad ? 1 : 0;
