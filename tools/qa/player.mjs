#!/usr/bin/env node
// The scripted player at full speed: the game's own simulation (src/player/sim.ts) in Node, no browser.
//   1. walks the main routes end to end, planned over the footpath network
//   2. walks every campus footpath, both ways
//   3. runs into every wall of every campus building: head-on, along it, jumping, then away again
//   4. a seeded crowd of random walkers
//   5. floods the free ground, steps and terraces from the start point: which paths and courtyards can't be reached at all?
// After every step: not inside a building, not closer to a wall than the player's radius, not below the ground.
// "Inside a building" and "below the ground" are judged by the map's own outlines and heights, not by the collision code
// under test, so a building that lost its walls is noticed.
//   node tools/qa/player.mjs [--pub DIR] [--out DIR] [--walls dump.json] [--plant]
// --walls: use the collision world dumped from the running game by player-browser.mjs instead of the one built from files.
// --plant: break the world in three places (a building without walls, a patch of ground that is too low, a wall that is
//          on no map) and expect all three to be found.
import { join } from 'node:path';
import { bearing, distToLine, inFootprint, inPolygon, loadWorld, outlineJudge, pathLength, readJson, restoreCollision } from './lib/world.mjs';
import { drawMap } from './lib/map.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { reachable } from './lib/reach.mjs';

const o = partArgs({ walls: '', plant: false });
const part = startPart(o.plant ? 'player_planted' : o.walls ? 'player_game_world' : 'player', o.plant ? 'Scripted player with planted faults' : o.walls ? 'Scripted player in Node, on the world dumped from the running game' : 'Scripted player: whole campus, simulation in Node', o.out);
const data = await loadWorld(o.pub);
const { world, manifest, bodyAt, levelsAt } = data;
const { stepPlayer, placeOnGround } = data.sim;
const { PLAYER, createPlayerState } = data.state;
const { CollisionWorld, EPS } = data.collision;
if (o.walls) {
  world.collision = restoreCollision(CollisionWorld, readJson(o.walls));
}
const planted = [];
if (o.plant) {
  const ghost = manifest.buildings.find((b) => /Clark Hall/.test(b.name ?? '')) ?? manifest.buildings.find((b) => b.campus);
  const rest = data.structures.filter((s) => s.building !== ghost.id);
  const broken = data.app.buildWorld({ ...manifest, buildings: manifest.buildings.filter((b) => b !== ghost) }, data.heightfield, data.props, { structures: rest });
  world.collision = broken.collision;
  world.floors = broken.floors;
  const [px, pz] = [data.app.DEFAULT_SPAWN.x, data.app.DEFAULT_SPAWN.z];
  const solid = world.groundAt;
  world.groundAt = (x, z) => solid(x, z) - (Math.hypot(x - px, z - pz) < 12 ? 0.3 : 0);
  const walk = data.paths.filter((p) => p.name === 'Paseo de San Carlos').flatMap((p) => p.points.slice(1).map((q, i) => [p.points[i], q])).sort((a, b) => Math.hypot(b[1][0] - b[0][0], b[1][1] - b[0][1]) - Math.hypot(a[1][0] - a[0][0], a[1][1] - a[0][1]))[0];
  const [mx, mz] = [(walk[0][0] + walk[1][0]) / 2, (walk[0][1] + walk[1][1]) / 2];
  const l = Math.hypot(walk[1][0] - walk[0][0], walk[1][1] - walk[0][1]);
  const [nx, nz] = [-(walk[1][1] - walk[0][1]) / l, (walk[1][0] - walk[0][0]) / l];
  world.collision.addWall([mx - nx * 9, mz - nz * 9], [mx + nx * 9, mz + nz * 9]);
  planted.push(
    { what: `${ghost.name ?? ghost.id} has lost its walls`, expect: `^inside ${ghost.name ?? ghost.id}` },
    { what: 'the ground around the start point is 30 cm too low', expect: '^30\\.0 cm below the ground' },
    { what: `a wall that is on no map stands across the Paseo de San Carlos at (${mx.toFixed(0)}, ${mz.toFixed(0)})`, expect: 'Paseo de San Carlos.*a wall stands on it' },
  );
}
const col = world.collision;
const R = PLAYER.radius;
const names = new Map(manifest.buildings.map((b) => [b.id, b.name ?? b.id]));
const at = (x, z) => `(${x.toFixed(1)}, ${z.toFixed(1)})`;

// ---------- one walker, checked on every step ----------

const stats = { steps: 0, minWall: Infinity, minAbove: Infinity, maxFall: 0 };
const illegal = new Map(); // kind and place -> count, so one bad spot is one finding
const marks = [];

const insideOf = outlineJudge(manifest, data.props, data.structures);
/** Room for a person here, on the ground or on a terrace or step? */
const isFree = (x, z) => levelsAt(x, z).some((y) => col.isFree(x, z, R, bodyAt(x, z, y)));
const place = (s, x, z) => placeOnGround(s, x, z, world, levelsAt(x, z).find((y) => col.isFree(x, z, R, bodyAt(x, z, y))));
const trueGround = data.heightfield.heightAt;

function check(s, what) {
  stats.steps++;
  const body = bodyAt(s.x, s.z, s.y);
  const d = col.distanceToWalls(s.x, s.z, R + 0.5, body);
  const floor = world.floors.near(s.x, s.z) ? world.floors.floorAt(s.x, s.z, s.y + PLAYER.stepUp) : null;
  const ground = trueGround(s.x, s.z);
  const above = s.y - (floor === null ? ground : Math.min(floor, ground)); // beside a low terrace the ground counts until the next step is taken
  const inside = insideOf(s.x, s.z, body);
  if (d < stats.minWall) stats.minWall = d;
  if (above < stats.minAbove) stats.minAbove = above;
  let why = '';
  if (!Number.isFinite(s.x + s.y + s.z + s.vx + s.vy + s.vz)) why = 'position is not a number';
  else if (inside) why = `inside ${names.get(inside) ?? inside}`;
  else if (d < R - EPS) why = `${(d * 100).toFixed(1)} cm from a wall, less than the player's radius`;
  else if (above < -1e-6) why = `${(-above * 100).toFixed(1)} cm below the ground`;
  if (why) {
    const key = `${why.replace(/[\d.]+/g, '#')}@${Math.round(s.x / 5)},${Math.round(s.z / 5)}`;
    const e = illegal.get(key);
    if (e) e.count++;
    else illegal.set(key, { why, what, x: s.x, z: s.z, count: 1 });
  }
  return !why;
}

const command = { moveX: 0, moveZ: 1, moveY: 0, run: true, jump: false, yaw: 0, pitch: 0 };
const step = (s, yaw, what, { run = true, jump = false, forward = 1 } = {}) => {
  command.yaw = yaw;
  command.run = run;
  command.jump = jump;
  command.moveZ = forward;
  stepPlayer(s, command, world);
  return check(s, what);
};
const rad = (deg) => (deg * Math.PI) / 180;
const yawTo = (s, x, z) => rad(bearing(x - s.x, z - s.z));

/**
 * Follow a polyline by aiming a little ahead on it. Bumping along a wall is fine; no progress for 1.5 s is "blocked".
 * A blocked walker tries to step around (up to 4 m to either side), then is set down past the obstacle and goes on.
 */
function follow(points, what, { run = true } = {}) {
  const cum = [0];
  for (let i = 1; i < points.length; i++) cum.push(cum[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
  const total = cum.at(-1);
  const pointAt = (d) => {
    let i = 1;
    while (i < points.length - 1 && cum[i] < d) i++;
    const len = cum[i] - cum[i - 1] || 1;
    const t = Math.max(0, Math.min(1, (d - cum[i - 1]) / len));
    return [points[i - 1][0] + (points[i][0] - points[i - 1][0]) * t, points[i - 1][1] + (points[i][1] - points[i - 1][1]) * t];
  };
  const progress = (s, from) => { // furthest point of the next few meters that is closest to the walker
    let best = from;
    let bestD = Infinity;
    for (let d = Math.max(0, from - 0.5); d <= Math.min(total, from + 3); d += 0.1) {
      const [x, z] = pointAt(d);
      const e = Math.hypot(x - s.x, z - s.z);
      if (e < bestD - 1e-6) { bestD = e; best = d; }
    }
    return Math.max(from, best);
  };
  const s = createPlayerState();
  const out = { length: total, walked: 0, blocks: [], ticks: 0, airborne: 0 };
  if (!place(s, points[0][0], points[0][1])) return { ...out, blocks: [{ d: 0, x: points[0][0], z: points[0][1], length: total, clear: false }] };
  let d = 0;
  let bestD = 0;
  let since = 0;
  let air = 0;
  const speed = run ? PLAYER.runSpeed : PLAYER.walkSpeed;
  const limit = Math.ceil((total / speed) * PLAYER.hz * 4 + 60 * 60);
  while (d < total - 0.5 && out.ticks < limit) {
    const [tx, tz] = pointAt(Math.min(total, d + 1.3));
    step(s, yawTo(s, tx, tz), what, { run });
    out.ticks++;
    air = s.grounded ? 0 : air + 1;
    if (air > out.airborne) out.airborne = air;
    d = progress(s, d);
    if (d > bestD + 0.1) { bestD = d; since = 0; } else since++;
    if (since < 90) continue;

    // Blocked. Would a person just step around it?
    const [bx, bz] = pointAt(d);
    const [ax, az] = pointAt(Math.min(total, d + 0.5));
    const along = bearing(ax - bx || 1e-9, az - bz);
    let passed = false;
    for (const off of [1.5, -1.5, 3, -3, 4, -4]) {
      const t = createPlayerState({ ...s });
      const side = rad(along + 90);
      const [gx, gz] = pointAt(Math.min(total, d + 3));
      const via = [[bx + Math.sin(side) * off, bz - Math.cos(side) * off], [gx + Math.sin(side) * off, gz - Math.cos(side) * off], [gx, gz]];
      let ok = true;
      for (const [vx, vz] of via) {
        let k = 0;
        for (; k < 150 && Math.hypot(vx - t.x, vz - t.z) > 0.5; k++) step(t, yawTo(t, vx, vz), what, { run });
        out.ticks += k;
        if (k === 150) { ok = false; break; }
      }
      if (ok) { Object.assign(s, t); passed = true; break; }
    }
    // Where does the path become free again, and what is in between?
    let end = d;
    let solid = null;
    while (end < total) {
      const [x, z] = pointAt(end);
      if (end > d + 0.6 && isFree(x, z)) break;
      solid ??= col.solidAt(x, z, bodyAt(x, z));
      end += 0.25;
    }
    let clear = true; // is there really something, or did the walker get stuck on open ground?
    for (let e = d, y = s.y; e <= Math.min(total, d + 1.5); e += 0.1) {
      const [x, z] = pointAt(e);
      const body = bodyAt(x, z, y); // step by step from where the walker stands, so an edge higher than a step counts
      if (!col.isFree(x, z, R, body)) { clear = false; solid ??= col.solidAt(x, z, body); break; }
      y = body.y;
    }
    out.blocks.push({ d, x: s.x, z: s.z, px: bx, pz: bz, length: end - d, solid, passed, clear });
    if (!passed) {
      const [x, z] = pointAt(Math.min(total, end));
      if (end >= total || !place(s, x, z)) break;
    }
    d = bestD = passed ? progress(s, d + 2.5) : end;
    since = 0;
  }
  out.walked = Math.min(total, d);
  out.done = d >= total - 0.5 && !out.blocks.some((b) => !b.passed);
  return out;
}

// ---------- the footpath network ----------

const campus = data.areas.find((a) => a.kind === 'campus');
const onCampus = (x, z) => !!campus && inPolygon(campus.polygon, x, z);
const WALK = new Set(['footway', 'pedestrian', 'path', 'cycleway', 'steps', 'service', 'residential', 'living_street']);
const FOOT = new Set(['footway', 'pedestrian', 'path', 'cycleway', 'steps']);
const elsewhere = (p) => { // drawn on the map, but not on open ground at street level
  const t = p.tags;
  if (t.tunnel && t.tunnel !== 'no') return `tunnel=${t.tunnel}`;
  if (t.indoor && t.indoor !== 'no') return `indoor=${t.indoor}`;
  if (t.level && !/^0?$/.test(t.level)) return `level=${t.level}`;
  if (t.layer && t.layer !== '0') return `layer=${t.layer}`;
  if (t.bridge && t.bridge !== 'no') return `bridge=${t.bridge}`;
  return null;
};
const share = (p) => p.points.filter((q) => onCampus(q[0], q[1])).length / p.points.length;
const footpaths = data.paths.filter((p) => FOOT.has(p.kind) && p.points.length > 1 && pathLength(p.points) > 1 && (campus ? share(p) >= 0.5 : true));
const label = (p) => `${p.name ? `"${p.name}" ` : ''}${p.kind} ${p.id}`;

const nodes = new Map();
const key = (q) => `${q[0].toFixed(2)},${q[1].toFixed(2)}`;
const clearSegment = (a, b) => { // a trunk or a post on the line is walked around; a building or a wall is not
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const n = Math.max(1, Math.ceil(len / 0.25));
  let run = 0;
  for (let i = 0; i <= n; i++) {
    run = isFree(a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n) ? 0 : run + len / n;
    if (run > 2.2) return false;
  }
  return true;
};
for (const p of data.paths) {
  if (!WALK.has(p.kind) || elsewhere(p)) continue;
  for (let i = 1; i < p.points.length; i++) {
    const a = p.points[i - 1];
    const b = p.points[i];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len < 1e-6 || !clearSegment(a, b)) continue;
    const cost = len * (FOOT.has(p.kind) ? 1 : 3); // prefer footpaths to roads
    for (const [m, n] of [[a, b], [b, a]]) {
      if (!nodes.has(key(m))) nodes.set(key(m), { p: m, to: [] });
      nodes.get(key(m)).to.push([key(n), cost]);
    }
  }
}
// Paths that almost touch: ends less than a meter apart, as some hand-corrected ones are, belong together.
const squares = new Map();
for (const [k, n] of nodes) { const q = `${Math.floor(n.p[0])},${Math.floor(n.p[1])}`; squares.set(q, [...(squares.get(q) ?? []), k]); }
for (const [k, n] of nodes) for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const m of squares.get(`${Math.floor(n.p[0]) + i},${Math.floor(n.p[1]) + j}`) ?? []) {
  const d = Math.hypot(nodes.get(m).p[0] - n.p[0], nodes.get(m).p[1] - n.p[1]);
  if (m !== k && d < 1 && clearSegment(n.p, nodes.get(m).p)) n.to.push([m, d]);
}
const nearestNode = (x, z) => [...nodes].reduce((best, [k, n]) => { const d = Math.hypot(n.p[0] - x, n.p[1] - z); return d < best.d ? { k, d } : best; }, { k: null, d: Infinity }).k;
function route(from, to) {
  const goal = nearestNode(...to);
  const start = nearestNode(...from);
  const dist = new Map([[start, 0]]);
  const prev = new Map();
  const open = new Set([start]);
  while (open.size) {
    let k = null;
    for (const c of open) if (k === null || dist.get(c) < dist.get(k)) k = c;
    open.delete(k);
    if (k === goal) break;
    for (const [n, c] of nodes.get(k).to) {
      const d = dist.get(k) + c;
      if (d < (dist.get(n) ?? Infinity)) { dist.set(n, d); prev.set(n, k); open.add(n); }
    }
  }
  if (!dist.has(goal)) return null;
  const path = [goal];
  while (path[0] !== start) path.unshift(prev.get(path[0]));
  return path.map((k) => nodes.get(k).p);
}

/** The ends of a named promenade, from its own points. */
function ends(name) {
  const pts = data.paths.filter((p) => p.name === name && FOOT.has(p.kind)).flatMap((p) => p.points);
  let best = null;
  for (const a of pts) for (const b of pts) { const d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (!best || d > best[2]) best = [a, b, d]; }
  return best;
}
const near = (re, side) => { // a spot on the network outside a building, on the side that faces `side`
  const b = manifest.buildings.find((e) => re.test(e.name ?? ''));
  return b ? [b.anchor[0] + side[0], b.anchor[2] + side[1]] : null;
};
const spots = {
  '4th and San Fernando': [-233, -60], 'Tower Hall': near(/^Tower Hall$/, [-30, 30]), 'King Library': near(/King.*Library/, [70, 25]), 'Student Union': near(/Student Union/, [-50, 65]),
  'Clark Hall': near(/Clark Hall/, [5, 40]), 'Event Center': near(/^Event Center$/, [-75, 40]), 'Campus Village': near(/^Campus Village B$/, [-60, 30]), Engineering: near(/Engineering/, [-85, -25]),
  'Duncan Hall': near(/^Duncan Hall$/, [-10, -70]), 'Recreation Center': near(/Recreation and Aquatic/, [-55, 20]), 'South Garage': near(/^South Parking Garage$/, [-60, -30]), 'Art Building': near(/^Art Building$/, [-45, -40]),
};
const routes = [];
for (const name of ['Paseo de San Carlos', 'El Paseo de Cesar E. Chavez', '9th Street Mall', 'Paseo de San Antonio']) {
  const e = ends(name);
  if (e) routes.push({ name: `${name}, end to end`, from: e[0], to: e[1] });
}
for (const [a, b] of [['4th and San Fernando', 'King Library'], ['King Library', 'Tower Hall'], ['Tower Hall', 'Clark Hall'], ['Clark Hall', 'Student Union'], ['Student Union', 'Event Center'], ['Event Center', 'Campus Village'], ['Campus Village', 'Recreation Center'], ['Recreation Center', 'Duncan Hall'], ['Duncan Hall', 'South Garage'], ['South Garage', 'Tower Hall'], ['Engineering', 'Art Building'], ['Art Building', 'Campus Village'], ['Engineering', 'Duncan Hall'], ['4th and San Fernando', 'Campus Village']]) {
  if (spots[a] && spots[b]) routes.push({ name: `${a} to ${b}`, from: spots[a], to: spots[b] });
}

// ---------- 1. main routes ----------

/** The first `d` meters of a line. */
const upTo = (points, d) => {
  const out = [points[0]];
  for (let i = 1; i < points.length; i++) {
    const [a, b] = [points[i - 1], points[i]];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len >= d) return [...out, [a[0] + ((b[0] - a[0]) * d) / len, a[1] + ((b[1] - a[1]) * d) / len]];
    d -= len;
    out.push(b);
  }
  return out;
};
let routeMeters = 0;
const walkedRoutes = [];
for (const r of routes) {
  let pts = route(r.from, r.to);
  if (!pts || pts.length < 2) {
    part.add('fail', `route:${r.name}`, `${r.name}: no open way between ${at(...r.from)} and ${at(...r.to)}: every path is cut by a building`, { rank: 100 });
    marks.push({ x: r.from[0], z: r.from[1], label: r.name, color: '#d11' });
    continue;
  }
  let w = follow(pts, `route ${r.name}`, { run: false });
  // A path may run on past the closed edge of the world (src/streets/ends.ts), where nobody is meant to get: walk up to it.
  const edge = !w.done && w.blocks.find((b) => !b.passed);
  let cut = 0;
  if (edge && /^streets:end:/.test(edge.solid ?? '') && edge.d > 0.8 * w.length) {
    cut = w.length - edge.d;
    pts = upTo(pts, edge.d - 1);
    w = follow(pts, `route ${r.name}`, { run: false });
  }
  const back = follow([...pts].reverse(), `route ${r.name}, back`);
  routeMeters += w.walked + back.walked;
  walkedRoutes.push(pts);
  const bad = [...w.blocks, ...back.blocks].filter((b) => !b.passed);
  if (w.done && back.done) part.add('pass', `route:${r.name}`, `${r.name}: ${w.length.toFixed(0)} m, walked there and ran back${cut ? `; the last ${cut.toFixed(0)} m of the path lie behind the closed edge of the world at ${at(edge.x, edge.z)}` : ''}`);
  else {
    const b = bad[0] ?? { x: pts[0][0], z: pts[0][1] };
    part.add('fail', `route:${r.name}`, `${r.name}: stuck at ${at(b.x, b.z)} after ${(b.d ?? 0).toFixed(0)} of ${w.length.toFixed(0)} m${b.solid ? `, at ${names.get(b.solid) ?? b.solid}` : ''}`, { rank: 90, x: b.x, z: b.z });
    marks.push({ x: b.x, z: b.z, label: 'stuck', color: '#d11' });
  }
  if (Math.max(w.airborne, back.airborne) > 30) part.add('warn', `air:${r.name}`, `${r.name}: the player was in the air for ${(Math.max(w.airborne, back.airborne) / PLAYER.hz).toFixed(1)} s without jumping`, { rank: 5 });
}

// ---------- 2. every campus footpath ----------

/** What a path does inside a building, in words that say what to fix. */
function conflict(p, id) {
  const b = manifest.buildings.find((e) => e.id === id);
  if (!b) return null;
  const rings = b.footprint.flatMap((q) => [q.outer, ...(q.holes ?? [])]).map((r) => [...r, r[0]]);
  let deep = 0;
  for (let i = 1; i < p.points.length; i++) {
    const [[ax, az], [bx, bz]] = [p.points[i - 1], p.points[i]];
    const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az) / 0.5));
    for (let k = 0; k <= n; k++) {
      const [x, z] = [ax + ((bx - ax) * k) / n, az + ((bz - az) * k) / n];
      if (inFootprint(b, x, z)) deep = Math.max(deep, Math.min(...rings.map((r) => distToLine(r, x, z))));
    }
  }
  const ends = [p.points[0], p.points.at(-1)].some(([x, z]) => inFootprint(b, x, z) && Math.min(...rings.map((r) => distToLine(r, x, z))) > 0.3);
  return { deep, kind: ends ? 'entrance' : deep > 3 || p.tags?.covered === 'yes' || p.tags?.tunnel ? 'passage' : 'arcade' };
}

let pathMeters = 0;
let clearPaths = 0;
const blockedPaths = [];
for (const p of footpaths) {
  const there = follow(p.points, `footpath ${p.id}`);
  const back = follow([...p.points].reverse(), `footpath ${p.id}, back`);
  pathMeters += there.walked + back.walked;
  const hard = there.blocks.filter((b) => !b.passed);
  const stuck = [...there.blocks, ...back.blocks].filter((b) => b.clear && !b.passed);
  for (const b of stuck) {
    part.add('fail', `stuck:${p.id}`, `${label(p)}: the player got stuck at ${at(b.x, b.z)} although the path is open there`, { rank: 80, x: b.x, z: b.z });
    marks.push({ x: b.x, z: b.z, label: 'stuck', color: '#d11' });
  }
  if (!hard.length && !back.blocks.some((b) => !b.passed)) { clearPaths++; continue; }
  const longest = hard.sort((a, b) => b.length - a.length)[0] ?? back.blocks[0];
  if (longest.clear) continue;
  blockedPaths.push({ id: p.id, label: label(p), why: elsewhere(p), length: longest.length, x: longest.px, z: longest.pz, solid: longest.solid, promenade: !!p.name, inside: longest.solid ? conflict(p, longest.solid) : null });
}
for (const b of blockedPaths.sort((x, y) => y.length - x.length)) {
  const who = b.solid ? names.get(b.solid) ?? b.solid : 'a wall';
  const advice = b.why ? ` (the map says ${b.why}, so that is expected)` : !b.inside ? '' : {
    entrance: `: it ends ${b.inside.deep.toFixed(1)} m inside, so there should be an entrance`,
    arcade: `, at most ${b.inside.deep.toFixed(1)} m deep: probably an arcade, so the walls have to stand back there`,
    passage: `, up to ${b.inside.deep.toFixed(1)} m deep: a passage through the building is missing`,
  }[b.inside.kind];
  part.add(b.why ? 'pass' : 'warn', `path:${b.id}`, `${b.label}: ${who} stands on it for ${b.length.toFixed(1)} m from ${at(b.x, b.z)}${advice}`, { rank: b.why ? 0 : b.inside?.kind === 'entrance' ? 4 : Math.min(45, b.length) + (b.promenade ? 20 : 0), x: b.x, z: b.z, solid: b.solid });
  if (!b.why) marks.push({ x: b.x, z: b.z, label: '', color: '#e80' });
}

// ---------- 3. every wall of every campus building ----------

const campusBuildings = manifest.buildings.filter((b) => b.collision.type !== 'none' && (b.campus || b.tier !== 'backdrop'));
let pushes = 0;
let unreachable = 0;
const trapped = [];
for (const b of campusBuildings) {
  const blocks = data.structures.filter((s) => s.building === b.id).flatMap((s) => s.blocks);
  const rings = blocks.length ? blocks.map((k) => [k.ring]) : b.collision.type === 'polygons' ? b.collision.polygons.map((r) => [r]) : b.footprint.map((p) => [p.outer, ...(p.holes ?? [])]);
  for (const [r, ring] of rings.flat().entries()) {
    for (let i = 0; i < ring.length; i++) {
      const [ax, az] = ring[i];
      const [bx, bz] = ring[(i + 1) % ring.length];
      const len = Math.hypot(bx - ax, bz - az);
      if (len < 0.8) continue;
      let nx = -(bz - az) / len;
      let nz = (bx - ax) / len;
      const mx = (ax + bx) / 2;
      const mz = (az + bz) / 2;
      if (inPolygon({ outer: ring }, mx + nx * 0.05, mz + nz * 0.05) !== inPolygon({ outer: ring }, mx - nx * 0.05, mz - nz * 0.05) ? inPolygon({ outer: ring }, mx + nx * 0.05, mz + nz * 0.05) : col.solidAt(mx + nx * 0.05, mz + nz * 0.05)) { nx = -nx; nz = -nz; }
      const dist = [2.5, 1.2, 0.6].find((d) => isFree(mx + nx * d, mz + nz * d));
      if (!dist) { unreachable++; continue; } // another building leans on this wall
      const s = createPlayerState();
      place(s, mx + nx * dist, mz + nz * dist);
      const into = rad(bearing(-nx, -nz));
      const what = `running into ${b.name ?? b.id}`;
      pushes++;
      for (let k = 0; k < 60; k++) step(s, into, what);
      const rest = col.distanceToWalls(s.x, s.z, 5, bodyAt(s.x, s.z, s.y));
      for (let k = 0; k < 50; k++) step(s, into + rad(35), what);
      for (let k = 0; k < 50; k++) step(s, into - rad(35), what, { jump: k % 30 === 0 });
      // Then turn round and leave. Someone who can't is stuck, unless the place is a niche with no way out.
      const [x0, z0] = [s.x, s.z];
      let far = 0;
      for (const turn of [180, 135, 225, 90, 270]) {
        const t = createPlayerState({ ...s });
        for (let k = 0; k < 60 && far < 1.5; k++) { step(t, into + rad(turn), what); far = Math.max(far, Math.hypot(t.x - x0, t.z - z0)); }
        if (far >= 1.5) break;
      }
      if (far < 0.75) trapped.push({ id: b.id, x: x0, z: z0, far });
      if (!(rest >= R - EPS)) part.add('fail', `wall:${b.id}:${r ? `${r}.` : ''}${i}`, `${b.name ?? b.id}: the player ended ${(rest * 100).toFixed(1)} cm from the wall at ${at(s.x, s.z)}`, { rank: 85 });
    }
  }
}
for (const t of trapped) {
  part.add('warn', `trap:${t.id}:${Math.round(t.x)},${Math.round(t.z)}`, `${names.get(t.id)}: a player pressed into the corner at ${at(t.x, t.z)} can hardly get out again (${(t.far * 100).toFixed(0)} cm in any direction)`, { rank: 10, x: t.x, z: t.z });
  marks.push({ x: t.x, z: t.z, label: 'trap', color: '#a0a' });
}

// ---------- 4. a crowd ----------

let seed = 20261224;
const rnd = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
const WALKERS = 150;
for (let w = 0; w < WALKERS; w++) {
  const near = campusBuildings[Math.floor(rnd() * campusBuildings.length)]?.anchor ?? [0, 0, 0];
  const s = createPlayerState();
  if (!placeOnGround(s, near[0] + (rnd() - 0.5) * 120, near[2] + (rnd() - 0.5) * 120, world)) continue;
  let hold = 0;
  let yaw = 0;
  let jump = false;
  for (let i = 0; i < 1800; i++) {
    if (hold-- <= 0) { hold = 20 + Math.floor(rnd() * 120); yaw = rnd() * 2 * Math.PI; jump = rnd() < 0.15; }
    step(s, yaw, `random walker ${w}`, { jump });
  }
}

// ---------- 5. what can be reached on foot ----------

const start = data.app.DEFAULT_SPAWN;
const reach = (() => {
  if (!campus) return null;
  const xs = campus.polygon.outer.map((p) => p[0]);
  const zs = campus.polygon.outer.map((p) => p[1]);
  const map = reachable(data, { minX: Math.floor(Math.min(...xs)) - 25, minZ: Math.floor(Math.min(...zs)) - 25, maxX: Math.ceil(Math.max(...xs)) + 25, maxZ: Math.ceil(Math.max(...zs)) + 25 });
  const main = map.flood(start.x, start.z);
  return { map, area: map.area(main), pockets: map.rest().filter((p) => onCampus(p.x, p.z)) };
})();
if (reach) {
  for (const p of reach.pockets) {
    const inside = manifest.buildings.find((b) => b.footprint.some((f) => (f.holes ?? []).some((h) => inPolygon({ outer: h }, p.x, p.z))));
    const place = data.areas.find((a) => a.name && !a.line && a.kind !== 'campus' && inPolygon(a.polygon, p.x, p.z))?.name;
    const walk = footpaths.filter((f) => !elsewhere(f) && f.points.some((q) => reach.map.touches(p.id, q[0], q[1]))).length;
    part.add(p.area >= 40 && (walk || place || p.area > 150) ? 'warn' : 'pass', `pocket:${Math.round(p.x / 3)},${Math.round(p.z / 3)}`, `${p.area} m2 of open ground around ${at(p.x, p.z)}${place ? ` ("${place}")` : ''} can't be reached on foot${inside ? `: courtyard of ${inside.name ?? inside.id}` : ''}${walk ? `, ${walk} mapped footpath(s) lead there` : ''}`, { rank: Math.min(19, p.area / 60), x: p.x, z: p.z });
    if (p.area >= 40) marks.push({ x: p.x, z: p.z, label: `${p.area} m2`, color: '#06c' });
  }
}

// ---------- results ----------

for (const e of illegal.values()) {
  part.add('fail', `illegal:${Math.round(e.x)},${Math.round(e.z)}`, `${e.why} at ${at(e.x, e.z)} while ${e.what} (${e.count} steps)`, { rank: 95, x: e.x, z: e.z });
  marks.push({ x: e.x, z: e.z, label: 'illegal', color: '#d11' });
}
Object.assign(part.numbers, {
  steps: stats.steps, simulatedMinutes: Math.round(stats.steps / PLAYER.hz / 60), illegalSteps: [...illegal.values()].reduce((a, e) => a + e.count, 0), closestToWallCm: Math.round(stats.minWall * 1000) / 10, lowestAboveGroundCm: Math.round(stats.minAbove * 1000) / 10,
  routes: routes.length, routeKm: Math.round(routeMeters / 100) / 10, footpaths: footpaths.length, footpathsClear: clearPaths, footpathsBlocked: blockedPaths.filter((b) => !b.why).length, footpathKm: Math.round(pathMeters / 100) / 10,
  wallPushes: pushes, wallsBetweenBuildings: unreachable, crowd: WALKERS, reachableM2: reach?.area ?? null, terrain: data.heightfield.meta.source, walls: col.wallCount,
});
const pic = await drawMap(data, [-260, -400, 620, 420], join(o.out, `${part.id}_map.png`), (m) => [
  ...footpaths.map((p) => m.line(p.points, '#2a8f4a', 1.2)), ...walkedRoutes.map((p) => m.line(p, '#1666c0', 3, 'stroke-opacity="0.7"')), ...marks.map((k) => m.dot(k.x, k.z, k.color, k.label, 5)),
], { width: 2000, labels: false });
const summary = `${(stats.steps / 1e6).toFixed(1)} million steps (${part.numbers.simulatedMinutes} min of play). ${routes.length} routes, ${clearPaths} of ${footpaths.length} footpaths clear, ${pushes} wall pushes, ${part.numbers.illegalSteps} illegal steps. Terrain: ${data.heightfield.meta.source}.`;
const checked = routes.length + footpaths.length + pushes;
if (o.plant) {
  let caught = 0;
  for (const p of planted) {
    const hit = part.items.find((i) => i.status !== 'pass' && new RegExp(p.expect).test(i.text));
    console.log(`  ${hit ? 'caught' : 'MISSED'}  ${p.what}${hit ? `  ->  ${hit.text.slice(0, 150)}` : ''}`);
    if (hit) caught++;
  }
  part.numbers.selfTest = { caught, planted: planted.length };
  part.finish({ checked, pictures: [pic], summary, quiet: true });
  console.log(`[${part.id}] ${caught === planted.length ? 'PASS' : 'FAIL'}  ${caught} of ${planted.length} planted faults caught.`);
  process.exitCode = caught === planted.length ? 0 : 1;
} else {
  process.exitCode = part.finish({ checked, pictures: [pic], summary });
}
