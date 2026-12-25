// Runs inside the game: a walker that finds its own way and drives the real controller, a few steps per frame, with every
// system running, so doors open and rooms load as they do for a visitor. Used by player-browser.mjs.
//   way(door, streets)   the shortest way on foot from the nearest street to a door, or null
//   go(points, options)  walk it; checks every step. { ok, x, y, z, meters, stuckAt, illegal: [...] }
//   inside(door, ring, far)   a way from here to the farthest spot inside the building that can be reached
//   solids(prefixes)     what stands in the collision world, by kind
const game = window.__game;
const c = game.controller;
const w = game.ctx.world;
const proto = Object.getPrototypeOf(c);
const GRID = 0.4;
const FINE = 0.2; // for ramps and gates that are hardly wider than the player

let P = null; // radius, height, stepUp
const floorAt = (x, z, y) => w.floors?.floorAt(x, z, y + P.stepUp) ?? w.groundAt(x, z);
const body = (y) => ({ y, height: P.height, stepUp: P.stepUp });
const free = (x, z, y, r = P.radius) => w.collision.isFree(x, z, r, body(y));
const inRing = (ring, x, z) => { let inside = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [xi, zi] = ring[i]; const [xj, zj] = ring[j]; if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside; } return inside; };

/** Shortest ways from a spot, over a grid, up and down steps. Ends at the first place `goal` likes, or when nothing is left. */
function flood(x0, y0, z0, { goal = null, within = 250, only = null, margin = 0.05, limit = 600_000, STEP = GRID }) {
  const key = (i, j, y) => `${i},${j},${Math.round(y / 1.2)}`;
  const start = { i: 0, j: 0, x: x0, y: floorAt(x0, z0, y0), z: z0, d: 0, from: null };
  const buckets = [[start]]; // by distance, STEP/2 wide
  const best = new Map([[key(0, 0, start.y), 0]]);
  const all = [];
  for (let b = 0; b < buckets.length && all.length < limit; b++) {
    for (const n of buckets[b] ?? []) {
      if (n.d > best.get(key(n.i, n.j, n.y))) continue;
      all.push(n);
      if (goal?.(n)) return { end: n, all };
      for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
        if (!di && !dj) continue;
        const [i, j] = [n.i + di, n.j + dj];
        const [x, z] = [x0 + i * STEP, z0 + j * STEP];
        const long = Math.hypot(di, dj) * STEP;
        const d = n.d + long;
        if (d > within || (only && !only(x, z))) continue;
        const y = floorAt(x, z, n.y);
        if (Math.abs(y - n.y) > P.stepUp + 0.05) continue;
        const k = key(i, j, y);
        if (d >= (best.get(k) ?? Infinity) - 1e-9) continue;
        if ((w.floors?.riserAt?.(x, z, n.y + P.stepUp) ?? 0) > P.stepUp || !free(x, z, y, P.radius + margin)) continue;
        if (di && dj && !free(n.x + (di * STEP) / 2, n.z + (dj * STEP) / 2, y)) continue;
        best.set(k, d);
        (buckets[Math.floor(d / (STEP / 2))] ??= []).push({ i, j, x, y, z, d, from: n });
      }
    }
    buckets[b] = null;
    for (let q = b + 1; q < buckets.length && !buckets[q]; q++) buckets[q] = [];
  }
  return { end: null, all };
}
const trail = (n) => { const out = []; for (let k = n; k; k = k.from) out.push([k.x, k.z, k.y]); return out; }; // from the end back to the start

/** Straight lines across a door, side by side: free or not every 10 cm, from outside (t < 0) to inside. */
function lines(door) {
  const a = (door.bearingDeg * Math.PI) / 180;
  const [ox, oz] = [Math.sin(a), -Math.cos(a)];
  const out = [];
  for (let side = -1.2; side <= 1.21; side += 0.15) {
    const line = [];
    let y = door.y;
    for (let t = -0.7; t <= 0.91; t += 0.1) {
      const [x, z] = [door.x - ox * t - oz * side, door.z - oz * t + ox * side];
      const next = floorAt(x, z, y);
      const ok = Math.abs(next - y) <= P.stepUp + 0.05 && free(x, z, next);
      if (ok) y = next;
      line.push({ t: Math.round(t * 10) / 10, x, z, y: next, free: ok });
    }
    out.push(line);
  }
  return out;
}

const down = new Set();
function press(keys) {
  for (const k of [...down]) if (!keys.includes(k)) { window.dispatchEvent(new KeyboardEvent('keyup', { code: k })); down.delete(k); }
  for (const k of keys) if (!down.has(k)) { window.dispatchEvent(new KeyboardEvent('keydown', { code: k })); down.add(k); }
}

window.__tour = {
  init(player) { P = player; },
  player: () => ({ ...c.state }),
  put(x, z, y) { return { moved: c.teleport(x, z, y), ...c.state }; },

  way(door, streets, within) {
    const cells = new Set(streets);
    const out = [Math.sin((door.bearingDeg * Math.PI) / 180), -Math.cos((door.bearingDeg * Math.PI) / 180)];
    // Right outside the door: the first free spot straight out of it.
    for (let r = 0.5; r <= 3.5; r += 0.25) {
      const [x, z] = [door.x + out[0] * r, door.z + out[1] * r];
      const y = floorAt(x, z, door.y);
      if (Math.abs(y - door.y) > 1 || !free(x, z, y, P.radius + 0.05)) continue;
      const goal = (n) => cells.has(`${Math.round(n.x)},${Math.round(n.z)}`) && Math.abs(n.y - w.groundAt(n.x, n.z)) < 0.3;
      let { end, all } = flood(x, y, z, { within, goal });
      let cell = GRID;
      if (!end) ({ end, all } = flood(x, y, z, { within, goal, margin: 0.01, limit: 2_000_000, STEP: (cell = FINE) }));
      return { outside: [x, z, y], points: end ? trail(end) : null, reached: all.length * cell * cell };
    }
    return { outside: null, points: null, reached: 0 };
  },

  /** Is the way through the door open now? Some straight line across the threshold, 0.7 m outside to 0.9 m inside, has to be free. */
  open(door) { return lines(door).some((l) => l.every((q) => q.free)); },

  /** What is in the way at a door, for the report: the best line across it, and what stands there. */
  why(door) {
    const best = lines(door).sort((a, b) => b.filter((q) => q.free).length - a.filter((q) => q.free).length)[0];
    const bad = best.find((q) => !q.free);
    if (!bad) return { free: true, floor: best.map((q) => Math.round((q.y - door.y) * 100) / 100) };
    return { at: bad.t, x: bad.x, z: bad.z, step: Math.round((bad.y - door.y) * 100) / 100, near: near({ x: bad.x, z: bad.z, y: bad.y }) };
  },

  inside(ring, far, deep) {
    const s = c.state;
    const only = (x, z) => inRing(ring, x, z) || Math.hypot(x - s.x, z - s.z) < 5;
    let cell = GRID;
    let rooms = [];
    for (const STEP of [GRID, FINE]) {
      cell = STEP;
      rooms = flood(s.x, s.y, s.z, { within: far + 6, only, STEP, margin: STEP === GRID ? 0.05 : 0.01 }).all.filter((n) => inRing(ring, n.x, n.z));
      if (rooms.length * cell * cell > 4) break;
    }
    const at = rooms.filter((n) => n.d <= (deep ?? far)).pop(); // `all` is sorted by distance
    return { points: at ? trail(at).reverse() : null, deepest: at?.d ?? 0, square: Math.round(rooms.length * cell * cell) };
  },

  /** `speed`: simulation steps per drawn frame. */
  go(points, { run = false, speed = 4, patience = 4 } = {}) {
    return new Promise((done) => {
      let k = 0;
      let since = 0;
      let meters = 0;
      let air = 0;
      let last = { ...c.state };
      const illegal = [];
      let maxAir = 0;
      const finish = (ok) => { delete c.update; press([]); c.state.vx = c.state.vz = 0; done({ ok, ...c.state, meters, left: points.length - k, airborne: maxAir, stuckAt: ok ? null : { x: c.state.x, y: c.state.y, z: c.state.z, near: near(c.state) }, illegal }); };
      press(run ? ['KeyW', 'ShiftLeft'] : ['KeyW']);
      c.update = () => {
        for (let n = 0; n < speed; n++) {
          const s = c.state;
          const reach = run ? 0.9 : 0.5;
          while (k < points.length && Math.hypot(points[k][0] - s.x, points[k][1] - s.z) < reach) { k++; since = 0; }
          if (k >= points.length) return finish(true);
          if (since++ > patience * 60) return finish(false);
          c.setView(Math.atan2(points[k][0] - s.x, -(points[k][1] - s.z)), 0);
          proto.update.call(c, 1 / 60);
          const t = c.state;
          meters += Math.hypot(t.x - last.x, t.z - last.z);
          air = t.grounded ? 0 : air + 1;
          maxAir = Math.max(maxAir, air);
          const floor = floorAt(t.x, t.z, t.y);
          const why = !Number.isFinite(t.x + t.y + t.z) ? 'nowhere' : !free(t.x, t.z, floor, P.radius - 0.003) ? 'in a wall' : t.y < floor - 0.02 && t.grounded ? 'below the floor' : last.y - t.y > 0.45 ? 'falling' : '';
          if (why && illegal.length < 20) illegal.push({ why, x: t.x, y: t.y, z: t.z, near: near(t) });
          last = { ...t };
        }
      };
    });
  },

  solids() {
    const kinds = {};
    const add = (s, group) => {
      const xs = s.rings[0].map((p) => p[0]);
      const zs = s.rings[0].map((p) => p[1]);
      const kind = /^(streets:)?[a-z_]+(?=[:.-])/i.exec(s.id)?.[0] ?? 'building';
      (kinds[group ? `${kind} (${group})` : kind] ??= []).push({ id: s.id, x: (Math.min(...xs) + Math.max(...xs)) / 2, z: (Math.min(...zs) + Math.max(...zs)) / 2, r: Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs)) / 2 });
    };
    for (const s of w.collision.solids) add(s, '');
    for (const [name, g] of w.collision.groups) for (const s of g.solids) add(s, name);
    return kinds;
  },
};

/** What stands around a spot: ids of solids whose outline is within a meter. */
function near(p) {
  const out = new Set();
  const look = (col) => { for (const s of col.solids) if (!s.open && p.x > s.minX - 1 && p.x < s.maxX + 1 && p.z > s.minZ - 1 && p.z < s.maxZ + 1 && (!s.range || (s.range.lo < p.y + 1.8 && s.range.hi > p.y + 0.4))) out.add(s.id); };
  look(w.collision);
  for (const g of w.collision.groups.values()) look(g);
  return [...out].slice(0, 4);
}
