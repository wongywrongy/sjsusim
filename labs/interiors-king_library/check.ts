/**
 * The long check of the King Library's inside (about half a minute, no browser):
 *   npx tsx labs/interiors-king_library/check.ts [--route]
 * Floods every floor from the street with the player's body and reports rooms and seats nobody can reach, holes in floors,
 * outdoor ground that is missing under the upper floors, and furniture that stands in walls or in other furniture.
 * --route also writes route.json, the tour walk.test.ts walks on every test run.
 */
import { writeFileSync } from 'node:fs';
import { inRing } from '../../src/interiors/floors';
import { place } from '../../src/interiors/frame';
import { Explorer, type Place, openLibrary, reached } from './walker';

type P = [number, number];
const lib = await openLibrary();
const { space, query } = lib;
const F = space.frame;
const body = { radius: 0.35, height: 1.8, stepUp: 0.4 };
const H = Object.fromEntries(space.data.levels.map((l) => [l.id, l.h])) as Record<string, number>;
let bad = 0;
const say = (what: string, list: string[]) => {
  bad += list.length;
  console.log(list.length ? `FAIL ${what}: ${list.length}  ${list.slice(0, 14).join('  ')}` : `ok   ${what}`);
};
const ground = (u: number, v: number): Place => {
  const [x, z] = F.point(u, v);
  return { u, v, y: query.floorAt({ x, y: 1, z, ...body }) };
};

const e = new Explorer(lib, ground(-56, -8));
console.log(`${e.nodes.length} places to stand, 0.3 m apart`);
const NO_FLOOR = new Set(['atrium_top', 'stair.8']); // the air of the atrium, and the head of the stair
say('rooms nobody can reach', [...reached(lib, e)].filter(([id, n]) => n === 0 && !NO_FLOOR.has(id)).map(([id]) => id));
const spots = space.spots();
say(
  `places for people nobody can reach (of ${spots.length})`,
  spots.flatMap((s) => {
    const [u, v] = F.grid(s.x, s.z);
    return e.near({ u, v, y: s.y }, 1.1) < 0 ? [`${s.id}(${u.toFixed(1)},${v.toFixed(1)})`] : [];
  }),
);
say('places for people outside every room', spots.filter((s) => !s.room).map((s) => `${s.id}(${F.grid(s.x, s.z).map((n) => n.toFixed(1)).join()})`));
say('holes in floors', e.drops.filter((d) => d.y > 1 || d.y - d.to > 1).map((d) => `(${d.u.toFixed(1)},${d.v.toFixed(1)}) ${d.y.toFixed(2)}->${d.to.toFixed(2)}`));

// ---------- outdoors under the upper floors ----------
const high: string[] = [];
for (let u = -62; u < 72; u += 0.5)
  for (let v = -46; v < 48; v += 0.5) {
    if (inRing(space.data.outline as P[], u, v)) continue;
    const p = ground(u, v);
    if (p.y > 1.2) high.push(`(${u},${v}) ${p.y.toFixed(2)}`);
  }
say('outdoor ground missing under upper floors', high);

// ---------- furniture in walls, blocks and other furniture ----------
type Box = { name: string; ring: P[]; lo: number; hi: number; cu: number; cv: number; r: number };
const boxes: Box[] = [];
const SHRINK = 0.06;
for (const [item, rows] of Object.entries(space.data.props))
  for (const [i, [u, v, h, yaw]] of rows.entries())
    for (const [x0, y0, x1, y1, lo, hi] of space.kit?.items[item]?.solid ?? []) {
      const s = Math.min(SHRINK, (x1 - x0) / 3, (y1 - y0) / 3);
      const ring = ([[x0 + s, y0 + s], [x1 - s, y0 + s], [x1 - s, y1 - s], [x0 + s, y1 - s]] as P[]).map(([x, y]) => place(u, v, yaw, x, y) as P);
      const [cu, cv] = place(u, v, yaw, (x0 + x1) / 2, (y0 + y1) / 2);
      boxes.push({ name: `${item}.${i}(${u},${v},${h})`, ring, lo: h + lo + 0.05, hi: h + hi - 0.05, cu, cv, r: Math.hypot(x1 - x0, y1 - y0) / 2 });
    }
const cross = (a: P, b: P, c: P, d: P) => {
  const o = (p: P, q: P, r: P) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
  return o(a, b, c) * o(a, b, d) < 0 && o(c, d, a) * o(c, d, b) < 0;
};
const meet = (a: P[], b: P[]) => a.some((p, i) => b.some((q, j) => cross(p, a[(i + 1) % a.length]!, q, b[(j + 1) % b.length]!))) || a.some((p) => inRing(b, ...p)) || b.some((p) => inRing(a, ...p));
const walls = space.data.walls.map(([u0, v0, u1, v1, lo, hi]) => ({ ring: [[u0, v0], [u1, v1]] as P[], lo, hi }));
const solids = [...walls, ...space.data.blocks.map((b) => ({ ring: b.ring as P[], lo: b.lo, hi: b.hi }))];
const stuck = boxes.filter((b) => solids.some((w) => w.lo < b.hi && w.hi > b.lo && (w.ring.length === 2 ? cross(b.ring[0]!, b.ring[2]!, w.ring[0]!, w.ring[1]!) || cross(b.ring[1]!, b.ring[3]!, w.ring[0]!, w.ring[1]!) : meet(b.ring, w.ring))));
say('furniture in walls or columns', stuck.map((b) => b.name));
const cells = new Map<string, Box[]>();
for (const b of boxes) {
  const k = `${Math.floor(b.cu / 3)},${Math.floor(b.cv / 3)},${Math.round(b.lo / 4)}`;
  cells.set(k, [...(cells.get(k) ?? []), b]);
}
const kind = (b: Box) => b.name.split('.')[0]!;
const tucked = new Set(['kl_chair', 'kl_table', 'kl_pc_table', 'kl_read_desk', 'kl_roll_table']);
const pairs: string[] = [];
for (const [k, list] of cells) {
  const [a, b, c] = k.split(',').map(Number) as [number, number, number];
  const near = [0, 1, -1].flatMap((i) => [0, 1, -1].flatMap((j) => cells.get(`${a + i},${b + j},${c}`) ?? []));
  for (const p of list)
    for (const q of near) {
      if (p.name >= q.name || Math.hypot(p.cu - q.cu, p.cv - q.cv) > p.r + q.r || p.lo > q.hi || q.lo > p.hi) continue;
      if (tucked.has(kind(p)) && tucked.has(kind(q)) && kind(p) !== kind(q)) continue;
      if (kind(p).startsWith('kl_stack') && kind(q).startsWith('kl_stack') && kind(p) !== kind(q)) continue;
      if (meet(p.ring, q.ring)) pairs.push(`${p.name}+${q.name}`);
    }
}
say('furniture in furniture', pairs);

// ---------- the tour ----------
if (process.argv.includes('--route')) {
  const W = (u: number, v: number, level: string): Place => ({ u, v, y: H[level]! });
  const stops: [string, Place, 'straight'?][] = [
    ['the street corner', ground(-56, -8)],
    ['street lobby', { ...ground(-43, 5) }],
    ['cafe', W(-27, -16.6, '1')],
    ['new books', W(-28, 9, '1')],
    ["children's room", W(-24, 25, '1')],
    ['atrium', W(3, 0, '1')],
    ['services', W(10, -7.8, '1')],
    ['periodicals', W(8, -25.6, '1')],
    ['computer commons', W(40, -16, '1')],
    ['campus lobby', ground(43, -2)],
    ['campus side', ground(60, 4)],
    ['browsing library', ground(38, 13)],
    ['foot of the first escalator', { ...W(2.9, F1(), '1') }],
    ['floor 2', W(16.3, F1(), '2'), 'straight'],
    ['atrium edge, floor 2', W(-6, 0, '2')],
    ['foot of the second escalator', W(5.6, F1(), '2')],
    ['floor 3', W(16.3, F1(), '3'), 'straight'],
    ['foot of the third escalator', W(5.6, F1(), '3')],
    ['floor 4', W(16.3, F1(), '4'), 'straight'],
    ['study tables by the slot windows', W(12, -13, '4')],
    ['stair, floor 5', W(-9, 10.9, '5')],
    ['special collections', W(-20, -0.2, '5')],
    ['stacks, floor 6', W(-20, -12, '6')],
    ['bridge, floor 7', W(33.5, -1, '7')],
    ['reading room, floor 8', W(-24, 3.4, '8')],
    ['floor 4 again', W(16.3, F2(), '4')],
    ['down the third escalator', W(5.6, F2(), '3'), 'straight'],
    ['floor 1 again', W(-5, 8.6, '1')],
    ['the street', ground(-56, -8)],
  ];
  const legs: { name: string; path: [number, number, number][] }[] = [];
  let from = e.near(stops[0]![1]);
  let last = e.nodes[from]!;
  const lost: string[] = [];
  for (const [name, p, how] of stops.slice(1)) {
    const to = e.near(p);
    const path = to < 0 ? null : how ? [last, e.nodes[to]!] : e.route(from, to);
    if (!path) {
      lost.push(name);
      continue;
    }
    // corners only
    const keep = path.filter((q, i) => {
      const [a, b] = [path[i - 1], path[i + 1]];
      return !a || !b || Math.abs((q.u - a.u) * (b.v - q.v) - (q.v - a.v) * (b.u - q.u)) > 1e-6 || Math.abs(b.y - q.y - (q.y - a.y)) > 0.02;
    });
    legs.push({ name, path: keep.map((q) => [Number(q.u.toFixed(2)), Number(q.v.toFixed(2)), Number(q.y.toFixed(3))]) });
    from = to;
    last = e.nodes[to]!;
  }
  say('tour stops without a way', lost);
  writeFileSync(new URL('./route.json', import.meta.url), `{"legs":[\n${legs.map((l) => JSON.stringify(l)).join(',\n')}\n]}\n`);
  console.log(`route.json: ${legs.length} legs, ${legs.reduce((n, l) => n + l.path.length, 0)} corners`);
}
// The middle of the two escalator lanes.
function F1(): number {
  return 4.98;
}
function F2(): number {
  return 6.56;
}
process.exitCode = bad ? 1 : 0;
