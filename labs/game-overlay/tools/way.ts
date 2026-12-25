/** Shortest ways around the buildings on a 2 m grid, for the bots and the scripted browser player. */
import type { World } from '../../../src/app/world';
import { clamp } from '../core/pose';

const CELL = 2;
const G = { x0: -230, z0: -300, w: 385, h: 330 };

export function walker(world: World): (from: [number, number], to: [number, number]) => [number, number][] {
  const open = new Uint8Array(G.w * G.h);
  for (let j = 0; j < G.h; j++) for (let i = 0; i < G.w; i++) open[j * G.w + i] = world.collision.isFree(G.x0 + i * CELL, G.z0 + j * CELL, 0.7) ? 1 : 0;
  const cellOf = (x: number, z: number) => clamp(Math.round((z - G.z0) / CELL), 0, G.h - 1) * G.w + clamp(Math.round((x - G.x0) / CELL), 0, G.w - 1);
  const placeOf = (c: number): [number, number] => [G.x0 + (c % G.w) * CELL, G.z0 + Math.floor(c / G.w) * CELL];
  const openNear = (c: number): number => {
    for (let r = 0; r < 40; r++) {
      for (let dj = -r; dj <= r; dj++) {
        for (let di = -r; di <= r; di++) {
          if (Math.max(Math.abs(di), Math.abs(dj)) !== r) continue;
          const i = (c % G.w) + di;
          const j = Math.floor(c / G.w) + dj;
          if (i >= 0 && j >= 0 && i < G.w && j < G.h && open[j * G.w + i]) return j * G.w + i;
        }
      }
    }
    return c;
  };
  return (from, to) => {
    const a = openNear(cellOf(...from));
    const b = openNear(cellOf(...to));
    const prev = new Int32Array(open.length).fill(-1);
    prev[b] = b;
    let ring = [b];
    while (ring.length && prev[a] === -1) {
      const next: number[] = [];
      for (const c of ring) {
        for (const d of [1, -1, G.w, -G.w, G.w + 1, G.w - 1, -G.w + 1, -G.w - 1]) {
          const n = c + d;
          if (n < 0 || n >= open.length || !open[n] || prev[n] !== -1 || Math.abs((n % G.w) - (c % G.w)) > 1) continue;
          prev[n] = c;
          next.push(n);
        }
      }
      ring = next;
    }
    if (prev[a] === -1) return [];
    const cells = [a];
    while (cells[cells.length - 1] !== b) cells.push(prev[cells[cells.length - 1]!]!);
    // Keep only the points where the way really turns.
    const pts = cells.map(placeOf);
    const clear = (p: [number, number], q: [number, number]) => {
      const n = Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]));
      for (let k = 1; k < n; k++) if (!world.collision.isFree(p[0] + ((q[0] - p[0]) * k) / n, p[1] + ((q[1] - p[1]) * k) / n, 0.5)) return false;
      return true;
    };
    const keep: [number, number][] = [];
    let i = 0;
    while (i < pts.length - 1) {
      let j = Math.min(pts.length - 1, i + 40);
      while (j > i + 1 && !clear(pts[i]!, pts[j]!)) j--;
      keep.push(pts[j]!);
      i = j;
    }
    return keep;
  };
}
