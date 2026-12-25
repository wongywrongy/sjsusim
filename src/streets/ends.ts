/**
 * The end of the world: where a street leaves the map it is closed for roadworks, and between the closed streets a line
 * of fences runs from building to building, all the way around. Pure: data in, plain items and solid outlines out.
 */
import type { PathFeature, XZ } from '../../shared/types';
import type { Item, ItemKind } from './furniture';
import { STREET_KINDS } from './surface';
import { nearestOn } from './paint';

export interface Exit {
  name: string;
  side: string;
  width: number;
  x: number;
  z: number;
}

export interface EndsInput {
  exits: Exit[];
  paths: PathFeature[];
  /** On the street? */
  inside: (x: number, z: number) => boolean;
  /** In something nobody walks through? */
  solid: (x: number, z: number) => boolean;
}

export interface Ends {
  items: Item[];
  walls: { id: string; ring: XZ[] }[];
  /** The line around the world. */
  lines: XZ[][];
}

/** Meters inside the edge of the map. */
const INSET = 34;
const WIDE: Partial<Record<ItemKind, number>> = { panel: 3, board: 2.4, rail: 3 };

export function closedEnds({ exits, paths, inside, solid }: EndsInput): Ends {
  const items: Item[] = [];
  const walls: Ends['walls'] = [];
  const lines: XZ[][] = [];
  const edge = (side: string, k: 'x' | 'z', f: (...n: number[]) => number): number => f(...exits.filter((e) => e.side === side).map((e) => e[k]));
  const [x0, x1, z0, z1] = [edge('west', 'x', Math.min), edge('east', 'x', Math.max), edge('north', 'z', Math.min), edge('south', 'z', Math.max)];
  const [mx, mz] = [(x0 + x1) / 2, (z0 + z1) / 2];
  const within = (p: XZ, by: number): boolean => p[0] > x0 + by && p[0] < x1 - by && p[1] > z0 + by && p[1] < z1 - by;
  const turn = (p: XZ): number => Math.atan2((p[1] - mz) / (z1 - z0), (p[0] - mx) / (x1 - x0));

  /** The street of that name at a place: the nearest point on it and which way it runs. */
  const street = (name: string, x: number, z: number): { p: XZ; d: XZ } | null => {
    let best = 14;
    let out: { p: XZ; d: XZ } | null = null;
    for (const f of paths) {
      if (!STREET_KINDS.has(f.kind) || (f.name ?? f.tags['name']) !== name) continue;
      for (let i = 1; i < f.points.length; i++) {
        const [a, b] = [f.points[i - 1]!, f.points[i]!];
        const n = Math.hypot(b[0] - a[0], b[1] - a[1]);
        const q = nearestOn([a, b], x, z);
        const s = Math.hypot(q[0] - x, q[1] - z);
        if (n < 0.5 || s >= best) continue;
        best = s;
        out = { p: q, d: [(b[0] - a[0]) / n, (b[1] - a[1]) / n] };
      }
    }
    return out;
  };

  interface Gate {
    id: string;
    name: string;
    p: XZ;
    /** Into the world. */
    d: XZ;
    left: number;
    right: number;
    a: XZ;
    b: XZ;
  }
  const gates: Gate[] = [];
  exits.forEach((e, k) => {
    const n: XZ = e.side === 'west' ? [1, 0] : e.side === 'east' ? [-1, 0] : e.side === 'north' ? [0, 1] : [0, -1];
    const s = street(e.name, e.x, e.z);
    if (!s) return;
    const flip = s.d[0] * n[0] + s.d[1] * n[1] < 0 ? -1 : 1;
    const d0: XZ = [s.d[0] * flip, s.d[1] * flip];
    const way = INSET / Math.max(0.3, d0[0] * n[0] + d0[1] * n[1]);
    let best: Gate | null = null;
    let least = Infinity;
    // a little further in or out, so that the fence does not stand in the middle of a crossing
    for (const more of [0, 4, -4, 8, -8, 12, 16, 20, 24, 28]) {
      const t = street(e.name, e.x + d0[0] * (way + more), e.z + d0[1] * (way + more));
      if (!t || !within(t.p, 20)) continue;
      const f = t.d[0] * d0[0] + t.d[1] * d0[1] < 0 ? -1 : 1;
      const d: XZ = [t.d[0] * f, t.d[1] * f];
      const reach = (s1: number, fore: number): number => {
        for (let r = 0; r < 24; r += 0.2) if (!inside(t.p[0] - d[1] * s1 * r + d[0] * fore, t.p[1] + d[0] * s1 * r + d[1] * fore)) return r;
        return 24;
      };
      const [right, left] = [reach(1, 0), reach(-1, 0)];
      const mouth = Math.max(reach(1, 6) + reach(-1, 6), right + left);
      const cost = mouth + Math.abs(more) * 0.1;
      if (right < 2 || left < 2 || cost >= least) continue;
      least = cost;
      const end = (s1: number, r: number): XZ => [t.p[0] - d[1] * s1 * r, t.p[1] + d[0] * s1 * r];
      best = { id: `${k}`, name: e.name, p: t.p, d, left, right, a: end(1, right + 4.2), b: end(-1, left + 4.2) };
    }
    if (best && least < 30 && !gates.some((g) => Math.hypot(g.p[0] - best!.p[0], g.p[1] - best!.p[1]) < (g.name === best!.name ? 60 : 12))) gates.push(best);
  });
  gates.sort((g, h) => turn(g.p) - turn(h.p));
  for (const g of gates) {
    const back = turn(g.b) - turn(g.a);
    if (back < 0 !== Math.abs(back) > Math.PI) [g.a, g.b] = [g.b, g.a];
  }

  const put = (id: string, kind: ItemKind, x: number, z: number, yaw: number, up = 0, long?: number): void => void items.push({ id, kind, x, z, up, foot: [x, z], yaw, ...(long ? { long } : {}) });
  /** A row of one kind from a to b, stretched a little to fill it. */
  const row = (id: string, kind: ItemKind, a: XZ, b: XZ, up: number): void => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len < 0.4) return;
    const [ux, uz] = [(b[0] - a[0]) / len, (b[1] - a[1]) / len];
    const n = Math.max(1, Math.round(len / WIDE[kind]!));
    for (let i = 0; i < n; i++) put(`${id}.${i}`, kind, a[0] + (ux * len * (i + 0.5)) / n, a[1] + (uz * len * (i + 0.5)) / n, Math.atan2(-uz, ux), up, len / n / WIDE[kind]!);
  };
  const wall = (id: string, a: XZ, b: XZ, thick: number): void => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len < 0.2) return;
    const [ux, uz] = [(b[0] - a[0]) / len, (b[1] - a[1]) / len];
    const c = (s: number, t: number): XZ => [a[0] - ux * 0.3 + ux * (len + 0.6) * s - uz * t, a[1] - uz * 0.3 + uz * (len + 0.6) * s + ux * t];
    walls.push({ id, ring: [c(0, -thick), c(1, -thick), c(1, thick), c(0, thick)] });
  };
  const nearStreet = (x: number, z: number): boolean => Array.from({ length: 8 }, (_, k) => (k * Math.PI) / 4).some((a) => inside(x + 5.5 * Math.cos(a), z + 5.5 * Math.sin(a)));

  /** Fences along a line, wherever nothing solid closes it already. */
  const close = (id: string, a: XZ, b: XZ): void => {
    lines.push([a, b]);
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const n = Math.max(1, Math.round(len / 0.5));
    const point = (i: number): XZ => [a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n];
    const kinds = Array.from({ length: n }, (_, i) => {
      const [x, z] = point(i + 0.5);
      return solid(x, z) ? 'solid' : inside(x, z) ? 'street' : nearStreet(x, z) ? 'panel' : 'board';
    });
    // what is thinner than a wall one can trust does not count
    for (let i = 0; i < n; ) {
      let j = i;
      while (j < n && kinds[j] === kinds[i]) j++;
      if (kinds[i] === 'solid' && j - i < 4) kinds.fill(kinds[i - 1] ?? kinds[j] ?? 'board', i, j);
      i = j;
    }
    for (let i = 0, k = 0; i < n; k++) {
      let j = i;
      while (j < n && kinds[j] === kinds[i]) j++;
      const kind = kinds[i]!;
      if (kind !== 'solid') {
        const [p, q] = [point(Math.max(0, i - (kinds[i - 1] === 'solid' ? 0.6 : 0))), point(Math.min(n, j + (kinds[j] === 'solid' ? 0.6 : 0)))];
        row(`${id}.${k}`, kind === 'board' ? 'board' : 'panel', p, q, -0.04);
        if (kind === 'street') row(`${id}.${k}r`, 'rail', p, q, 0);
        wall(`${id}.${k}`, p, q, kind === 'street' ? 0.4 : 0.12);
      }
      i = j;
    }
  };

  gates.forEach((g, i) => {
    const next = gates[(i + 1) % gates.length]!;
    close(`end:${g.id}`, g.a, g.b);
    close(`end:${g.id}-${next.id}`, g.b, next.a);
    const at = (side: number, fore: number): XZ => [g.p[0] - g.d[1] * side + g.d[0] * fore, g.p[1] + g.d[0] * side + g.d[1] * fore];
    const yaw = Math.atan2(g.d[0], g.d[1]);
    // from the fence toward whoever comes: concrete rails, drums, barricades with the sign
    row(`end:${g.id}.rail`, 'rail', at(-g.left + 0.15, 0.95), at(g.right - 0.15, 0.95), 0);
    wall(`end:${g.id}.rail`, at(-g.left + 0.15, 0.95), at(g.right - 0.15, 0.95), 0.3);
    const wide = g.left + g.right;
    const n = Math.max(1, Math.floor((wide - 1) / 3.4));
    for (let k = 0; k < n; k++) {
      const s = -g.left + (wide * (k + 0.5)) / n;
      const p = at(s, 4.6 + 0.35 * ((k * 7) % 3));
      put(`end:${g.id}.barricade.${k}`, 'barricade', p[0], p[1], yaw + 0.06 * (((k * 5) % 3) - 1));
      const [cx, cz] = [Math.cos(yaw) * 0.92, -Math.sin(yaw) * 0.92];
      wall(`end:${g.id}.barricade.${k}`, [p[0] - cx * 0.7, p[1] - cz * 0.7], [p[0] + cx * 0.7, p[1] + cz * 0.7], 0.3);
      if (k === Math.floor(n / 2)) items.push({ id: `end:${g.id}.closed`, kind: 'closed', x: p[0] + g.d[0] * 0.1, z: p[1] + g.d[1] * 0.1, up: 1.42, foot: p, yaw: yaw + 0.06 * (((k * 5) % 3) - 1) });
    }
    for (let k = 0; k <= n; k++) {
      const s = Math.max(-g.left + 0.6, Math.min(g.right - 0.6, -g.left + (wide * k) / n));
      const p = at(s, 3.3 + 0.5 * ((k * 5) % 3));
      put(`end:${g.id}.drum.${k}`, 'drum', p[0], p[1], k);
      walls.push({ id: `end:${g.id}.drum.${k}`, ring: Array.from({ length: 6 }, (_, q): XZ => [p[0] + 0.3 * Math.cos((q * Math.PI) / 3), p[1] + 0.3 * Math.sin((q * Math.PI) / 3)]) });
    }
  });
  return { items, walls, lines };
}
