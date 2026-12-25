#!/usr/bin/env node
// Draw the small campus plan of the opening screen and put it into src/ui/shell.html, between the plan markers.
//
//   node labs/ui/tools/plan.mjs            rewrite the plan in shell.html
//   node labs/ui/tools/plan.mjs out.svg    also write it as a standalone picture, to look at
//
// The plan is part of the page's first bytes, so it shows before any script or data file has arrived. It is a
// simplified drawing of public/data (buildings, lawns, outline) plus one real walk along the footways, from Campus
// Village to Tower Lawn. That walk is the progress line. Same input, same bytes.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '../../..');
const data = (f) => JSON.parse(readFileSync(join(root, 'public/data', f), 'utf8'));

// The streets around campus run 30.5 degrees off true north. Turning the plan by that much sets them upright.
const GRID = (30.5 * Math.PI) / 180;
const [c, s] = [Math.cos(GRID), Math.sin(GRID)];
const turn = ([x, z]) => [x * c - z * s, x * s + z * c];

const { buildings } = data('manifest.json');
const areas = data('areas.json');
const paths = data('paths.json');

const outline = areas.find((a) => a.kind === 'campus').polygon.outer.map(turn);
const box = (pts) => [Math.min(...pts.map((p) => p[0])), Math.min(...pts.map((p) => p[1])), Math.max(...pts.map((p) => p[0])), Math.max(...pts.map((p) => p[1]))];
const [x0, y0, x1, y1] = box(outline);
const [cx, cy] = [(x0 + x1) / 2, (y0 + y1) / 2];
const put = (p) => { const [x, y] = turn(p); return [x - cx, y - cy]; };

const area = (r) => Math.abs(r.reduce((a, [x, y], i) => { const [u, v] = r[(i + 1) % r.length]; return a + x * v - u * y; }, 0) / 2);
const inside = ([x, y], r) => { let k = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) if (r[i][1] > y !== r[j][1] > y && x < ((r[j][0] - r[i][0]) * (y - r[i][1])) / (r[j][1] - r[i][1]) + r[i][0]) k = !k; return k; };

/** Douglas-Peucker on an open line. */
function simplify(p, tol) {
  if (p.length < 3) return p;
  const [a, b] = [p[0], p.at(-1)];
  const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
  const len = Math.hypot(dx, dy) || 1e-9;
  let far = 0;
  let at = 0;
  for (let i = 1; i < p.length - 1; i++) {
    const d = len < 1e-6 ? Math.hypot(p[i][0] - a[0], p[i][1] - a[1]) : Math.abs((p[i][0] - a[0]) * dy - (p[i][1] - a[1]) * dx) / len;
    if (d > far) [far, at] = [d, i];
  }
  return far <= tol ? [a, b] : [...simplify(p.slice(0, at + 1), tol).slice(0, -1), ...simplify(p.slice(at), tol)];
}
/** A closed ring: split at the two points farthest apart, so no corner is favoured. */
function ring(r, tol) {
  let far = 0;
  let k = 0;
  r.forEach((p, i) => { const d = Math.hypot(p[0] - r[0][0], p[1] - r[0][1]); if (d > far) [far, k] = [d, i]; });
  return [...simplify(r.slice(0, k + 1), tol).slice(0, -1), ...simplify([...r.slice(k), r[0]], tol).slice(0, -1)];
}
const line = (pts, close) => {
  let [px, py] = pts[0].map(Math.round);
  let d = `M${px} ${py}`;
  for (const p of pts.slice(1)) {
    const [x, y] = p.map(Math.round);
    const [dx, dy] = [x - px, y - py];
    if (!dx && !dy) continue;
    d += !dy ? `h${dx}` : !dx ? `v${dy}` : `l${dx}${dy < 0 ? '' : ' '}${dy}`;
    [px, py] = [x, y];
  }
  return d + (close ? 'z' : '');
};

const lots = [];
for (const b of buildings) {
  if (!b.campus) continue;
  for (const poly of b.footprint) {
    if (area(poly.outer) < 150) continue;
    lots.push(line(ring(poly.outer.map(put), 3), true));
    for (const h of poly.holes ?? []) if (area(h) > 250) lots.push(line(ring(h.map(put), 2.2), true));
  }
}
const campusRing = outline.map(([x, y]) => [x - cx, y - cy]);
const lawns = areas
  .filter((a) => (a.kind === 'grass' || a.kind === 'garden') && !a.line && area(a.polygon.outer) > 350 && inside(put(a.polygon.outer[0]), campusRing))
  .map((a) => line(ring(a.polygon.outer.map(put), 2.2), true));

// ---------- the walk: shortest way along footways, from Campus Village to where the player starts ----------
const walkable = new Set(['footway', 'pedestrian', 'path', 'cycleway']);
const graph = new Map();
const key = (p) => p.join();
for (const w of paths) {
  if (!walkable.has(w.kind)) continue;
  w.points.forEach((p, i) => {
    if (!graph.has(key(p))) graph.set(key(p), { p, next: [] });
    if (i) {
      const [a, b] = [graph.get(key(w.points[i - 1])), graph.get(key(p))];
      const d = Math.hypot(a.p[0] - p[0], a.p[1] - p[1]);
      a.next.push([b, d]);
      b.next.push([a, d]);
    }
  });
}
// Only the connected network counts: some mapped paths are islands.
const island = (start) => { const seen = new Set([start]); const todo = [start]; for (let n; (n = todo.pop()); ) for (const [m] of n.next) if (!seen.has(m)) { seen.add(m); todo.push(m); } return seen; };
let net = new Set();
const met = new Set();
for (const n of graph.values()) {
  if (met.has(n)) continue;
  const part = island(n);
  for (const m of part) met.add(m);
  if (part.size > net.size) net = part;
}
const nearest = (q) => [...net].reduce((m, n) => (Math.hypot(n.p[0] - q[0], n.p[1] - q[1]) < Math.hypot(m.p[0] - q[0], m.p[1] - q[1]) ? n : m));
const from = nearest([476, 50]); // the plaza between the Campus Village buildings
const to = nearest([-13, 45]); // Tower Lawn
const cost = new Map([[from, 0]]);
const prev = new Map();
const open = new Set([from]);
const done = new Set();
while (open.size) {
  const n = [...open].reduce((a, b) => (cost.get(b) < cost.get(a) ? b : a));
  if (n === to) break;
  open.delete(n);
  done.add(n);
  for (const [m, d] of n.next) {
    if (done.has(m)) continue;
    const g = cost.get(n) + d;
    if (g < (cost.get(m) ?? Infinity)) { cost.set(m, g); prev.set(m, n); open.add(m); }
  }
}
const walk = [];
for (let n = to; n; n = prev.get(n)) walk.unshift(n.p);
if (walk.length < 2) throw new Error('plan: no way from Campus Village to Tower Lawn');
const corners = simplify(walk.map(put), 5);
// It begins where it leaves the plaza for good; the steps around the first corner would look like a hook.
const leaves = corners.findLastIndex(([x, y]) => Math.hypot(x - corners[0][0], y - corners[0][1]) < 24);
const route = line(corners.slice(leaves), false);

const svg = `<svg class="plan" viewBox="-340 -290 680 580" aria-hidden="true"><path class="p-ground" d="${line(ring(campusRing, 3), true)}"/><path class="p-lawn" d="${lawns.join('')}"/><path class="p-lot" d="${lots.join('')}"/><path class="p-way" d="${route}"/><path class="p-done" pathLength="1" d="${route}"/><path class="p-you" pathLength="1" d="${route}"/></svg>`;

console.log(`plan: ${lots.length} rings, ${lawns.length} lawns, walk ${Math.round(cost.get(to))} m, ${svg.length} bytes`);
if (process.argv[2]) {
  const css = '<style>.p-ground{fill:#123b32}.p-lawn{fill:#1a4b3b}.p-lot{fill:#2a6153}.p-way,.p-done,.p-you{fill:none;stroke-linejoin:round;stroke-linecap:round}.p-way{stroke:#8fb3a5;stroke-width:3;stroke-dasharray:.1 8}.p-done{stroke:#ffa45c;stroke-width:6;stroke-dasharray:.62 1}.p-you{stroke:#ffa45c;stroke-width:20;stroke-dasharray:0 2;stroke-dashoffset:-.62}</style>';
  writeFileSync(process.argv[2], svg.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" width="1360" height="1160" style="background:#0c2a23" ').replace('><path', `>${css}<path`));
}
const shell = join(root, 'src/ui/shell.html');
try {
  const html = readFileSync(shell, 'utf8');
  const next = html.replace(/(<!-- plan:start -->)[^]*?(<!-- plan:end -->)/, (_, a, b) => a + svg + b);
  if (next === html && !html.includes(svg)) throw new Error('markers <!-- plan:start --> and <!-- plan:end --> not found');
  writeFileSync(shell, next);
} catch (e) {
  if (e.code !== 'ENOENT') throw e;
  console.log('plan: src/ui/shell.html does not exist yet');
}
