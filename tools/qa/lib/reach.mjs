// What can be reached on foot: a flood over a grid, with the game's own rule for changing height (src/player/storeys.ts).
// Steps, ramps and terraces count as ways; a railing or an edge higher than a step does not. Dropping down is allowed.

/** `data` from loadWorld(). The box is in world meters. flood(x, z) gives the number of the area that contains a point. */
export function reachable(data, { minX, minZ, maxX, maxZ, step = 0.5 }) {
  const { world, storeys, bodyAt, levelsAt } = data;
  const { radius: R, stepUp } = data.state.PLAYER;
  const col = world.collision;
  const [w, h] = [Math.floor((maxX - minX) / step) + 1, Math.floor((maxZ - minZ) / step) + 1];
  const X = (c) => minX + (c % w) * step;
  const Z = (c) => minZ + Math.floor(c / w) * step;
  const free = (x, z, y) => col.isFree(x, z, R, bodyAt(x, z, y));
  // Flat ground: the distance to the nearest wall is enough. Near a structure (NaN) every question needs a height.
  const wall = new Float32Array(w * h);
  for (let c = 0; c < w * h; c++) {
    const [x, z] = [X(c), Z(c)];
    if (world.floors.near(x, z)) { wall[c] = Number.NaN; continue; }
    const d = Math.min(2, col.distanceToWalls(x, z, 2));
    wall[c] = d < R || col.solidAt(x, z) ? -1 : d;
  }
  const far = step / 2 + R + 0.01; // both ends this far from any wall: the way between them is free
  const flat = new Int32Array(w * h); // area number, 0 = not reached
  const high = new Map(); // the same near structures: cell -> [[height, area number, distance to the nearest wall]]
  const sizes = [0];
  const hit = {};
  const seen = (c, y) => (Number.isNaN(wall[c]) ? high.get(c)?.some((l) => Math.abs(l[0] - y) < 0.1) ?? false : flat[c] !== 0);
  const mark = (c, y, id) => {
    if (!Number.isNaN(wall[c])) flat[c] = id;
    else {
      const l = [y, id, Math.min(2, col.distanceToWalls(X(c), Z(c), far + 0.01, bodyAt(X(c), Z(c), y)))];
      if (high.has(c)) high.get(c).push(l);
      else high.set(c, [l]);
    }
  };
  const room = (c, y) => (Number.isNaN(wall[c]) ? high.get(c).find((l) => Math.abs(l[0] - y) < 0.1)[2] : wall[c]);
  /** The height at which a body arrives at cell b, coming from cell a at height y. Null: it doesn't, or has been there. */
  const arrive = (a, y, b) => {
    if (wall[b] === -1) return null;
    const [ax, az, bx, bz] = [X(a), Z(a), X(b), Z(b)];
    const low = !Number.isNaN(wall[a]) && !Number.isNaN(wall[b]);
    if (low && wall[a] > far && wall[b] > far) return world.groundAt(bx, bz);
    if (low) {
      col.move(ax, az, bx - ax, bz - az, R, hit);
      return Math.hypot(hit.x - bx, hit.z - bz) < 0.25 ? world.groundAt(bx, bz) : null;
    }
    // One step away, at most a step up, and no wall near either end: nothing can be in between.
    const next = bodyAt(bx, bz, y);
    if (seen(b, next.y)) return null;
    if (next.y >= y - stepUp && room(a, y) > far && col.distanceToWalls(bx, bz, far + 0.01, next) > far && col.solidAt(bx, bz, next) === null) return next.y;
    let [px, pz, feet] = [ax, az, y];
    const n = Math.ceil(step / 0.13); // less than one tread at a time
    for (let k = 0; k < n; k++) {
      storeys.moveOnStorey(world, px, pz, (bx - ax) / n, (bz - az) / n, R, bodyAt(px, pz, feet), feet, hit);
      [px, pz] = [hit.x, hit.z];
      feet = storeys.floorUnder(world, px, pz, feet, stepUp);
    }
    return Math.hypot(px - bx, pz - bz) < 0.25 && free(bx, bz, feet) ? bodyAt(bx, bz, feet).y : null;
  };
  const from = (c, y) => {
    const id = sizes.length;
    const queue = [[c, y]];
    mark(c, y, id);
    for (let head = 0; head < queue.length; head++) {
      const [a, ya] = queue[head];
      const i = a % w;
      for (const b of [i > 0 ? a - 1 : -1, i < w - 1 ? a + 1 : -1, a - w, a + w]) {
        if (b < 0 || b >= w * h || (flat[b] && !Number.isNaN(wall[b]))) continue;
        const yb = arrive(a, ya, b);
        if (yb === null || seen(b, yb)) continue;
        mark(b, yb, id);
        queue.push([b, yb]);
      }
    }
    sizes.push(queue.length * step * step);
    return id;
  };
  const cell = (x, z) => Math.round((z - minZ) / step) * w + Math.round((x - minX) / step);
  const areasAt = (x, z) => { const c = cell(x, z); return Number.isNaN(wall[c]) ? high.get(c) ?? [] : flat[c] ? [[world.groundAt(x, z), flat[c]]] : []; };
  return {
    /** Everything that can be reached from here. */
    flood: (x, z) => { const c = cell(x, z); const y = levelsAt(X(c), Z(c)).find((l) => free(X(c), Z(c), l)); return y === undefined ? 0 : from(c, y); },
    /** What is left, as areas of their own: [{ id, area, x, z }], x and z in the middle. */
    rest(min = 12) {
      const out = [];
      for (let c = 0; c < w * h; c++) {
        if (wall[c] === -1) continue;
        for (const y of Number.isNaN(wall[c]) ? levelsAt(X(c), Z(c)) : [0]) {
          if (seen(c, y) || (Number.isNaN(wall[c]) && !free(X(c), Z(c), y))) continue;
          const id = from(c, y);
          if (sizes[id] >= min) out.push({ id, area: Math.round(sizes[id]), x: 0, z: 0, n: 0 });
        }
      }
      const byId = new Map(out.map((p) => [p.id, p]));
      const add = (c, id) => { const p = byId.get(id); if (p) { p.x += X(c); p.z += Z(c); p.n++; } };
      for (let c = 0; c < w * h; c++) if (flat[c]) add(c, flat[c]);
      for (const [c, l] of high) for (const [, id] of l) add(c, id);
      return out.map(({ n, x, z, ...p }) => ({ ...p, x: x / n, z: z / n })).sort((a, b) => b.area - a.area);
    },
    area: (id) => Math.round(sizes[id]),
    /** Does area `id` come within `near` meters of a point, not lower than `above`? */
    touches(id, x, z, near = step, above = -Infinity) {
      for (let dx = -near; dx <= near; dx += step / 2) for (let dz = -near; dz <= near; dz += step / 2) if (Math.hypot(dx, dz) <= near && areasAt(x + dx, z + dz).some(([y, a]) => a === id && y >= above)) return true;
      return false;
    },
  };
}
