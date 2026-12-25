/**
 * Which window does a piece of glass belong to? Hand-made models come with bare panes: this finds each window in a glass
 * mesh and tells every vertex where in its window it is, so that rooms, blinds and lit windows line up with the frames.
 *
 *   lcPaneAt    meters from the window's left edge (seen from outside) and from its bottom, then the window's width and height
 *   lcPaneSeed  a number of its own for every window
 *
 * A width of 0 means "no window found here" (skylights, curved glass); the shader then falls back to an even grid.
 */
import { BufferAttribute, type BufferGeometry, Matrix3, Matrix4, Vector3 } from 'three';

/** Panes closer than this, in one plane, are one window: glazing bars are thinner, piers are wider. */
const BAR = 0.24;

interface Piece {
  /** Along the wall, u to the right as seen from outside. */
  u0: number;
  u1: number;
  y0: number;
  y1: number;
  nx: number;
  nz: number;
  /** Distance of the plane from the origin. */
  at: number;
  window: number;
}

function finder(n: number): { find(i: number): number; join(a: number, b: number): void } {
  const up = new Int32Array(n).map((_, i) => i);
  const find = (i: number): number => {
    while (up[i] !== i) {
      up[i] = up[up[i]!]!;
      i = up[i]!;
    }
    return i;
  };
  return { find, join: (a, b) => void (up[find(a)] = find(b)) };
}

/** `toWorld` turns the mesh into building space, where up is +Y. Returns how many windows were found. */
export function addPanes(geometry: BufferGeometry, toWorld: Matrix4): number {
  const pos = geometry.getAttribute('position');
  const nor = geometry.getAttribute('normal');
  if (!pos || !nor || geometry.getAttribute('lcPaneAt')) return 0;
  const n = pos.count;
  const p = new Float32Array(n * 3);
  const m = new Float32Array(n * 3);
  const v = new Vector3();
  const turn = new Matrix3().getNormalMatrix(toWorld);
  for (let i = 0; i < n; i++) {
    v.fromBufferAttribute(pos, i).applyMatrix4(toWorld).toArray(p, i * 3);
    v.fromBufferAttribute(nor, i).applyMatrix3(turn).normalize().toArray(m, i * 3);
  }

  // Triangles that share a corner are one pane. Without an index every corner is written out, so corners at one place count.
  const parts = finder(n);
  const index = geometry.index;
  if (index) for (let t = 0; t + 2 < index.count; t += 3) {
    parts.join(index.getX(t), index.getX(t + 1));
    parts.join(index.getX(t), index.getX(t + 2));
  } else {
    const same = new Map<string, number>();
    for (let i = 0; i < n; i++) {
      const k = [0, 1, 2].map((c) => Math.round(p[i * 3 + c]! * 200)).join() + [0, 1, 2].map((c) => Math.round(m[i * 3 + c]! * 8)).join();
      const j = same.get(k);
      if (j === undefined) same.set(k, i);
      else parts.join(i, j);
      if (i % 3 === 2) {
        parts.join(i, i - 1);
        parts.join(i, i - 2);
      }
    }
  }

  const pieces = new Map<number, Piece>();
  const bent = new Set<number>();
  for (let i = 0; i < n; i++) {
    const r = parts.find(i);
    const [nx, ny, nz] = [m[i * 3]!, m[i * 3 + 1]!, m[i * 3 + 2]!];
    const flat = Math.hypot(nx, nz);
    if (flat < 0.9 || Math.abs(ny) > 0.4) {
      bent.add(r);
      continue;
    }
    let q = pieces.get(r);
    if (!q) pieces.set(r, (q = { u0: Infinity, u1: -Infinity, y0: Infinity, y1: -Infinity, nx: nx / flat, nz: nz / flat, at: 0, window: -1 }));
    if ((nx * q.nx + nz * q.nz) / flat < 0.985) bent.add(r);
    const u = p[i * 3]! * q.nz - p[i * 3 + 2]! * q.nx;
    q.u0 = Math.min(q.u0, u);
    q.u1 = Math.max(q.u1, u);
    q.y0 = Math.min(q.y0, p[i * 3 + 1]!);
    q.y1 = Math.max(q.y1, p[i * 3 + 1]!);
    q.at = p[i * 3]! * q.nx + p[i * 3 + 2]! * q.nz;
  }
  for (const r of bent) pieces.delete(r);

  // Panes of one window: same plane, next to each other. Sorted by direction and plane first, then swept from left to right.
  const list = [...pieces.values()].filter((q) => q.u1 - q.u0 > 0.05 && q.y1 - q.y0 > 0.05);
  const windows = finder(list.length);
  const planes = new Map<string, number[]>();
  list.forEach((q, i) => {
    const k = `${Math.round(Math.atan2(q.nz, q.nx) * 30)},${Math.round(q.at / 0.3)}`;
    const l = planes.get(k);
    if (l) l.push(i);
    else planes.set(k, [i]);
  });
  for (const plane of planes.values()) {
    plane.sort((a, b) => list[a]!.u0 - list[b]!.u0);
    let open: number[] = [];
    for (const i of plane) {
      const q = list[i]!;
      open = open.filter((j) => list[j]!.u1 + BAR > q.u0);
      for (const j of open) if (list[j]!.y0 < q.y1 + BAR && list[j]!.y1 + BAR > q.y0) windows.join(i, j);
      open.push(i);
    }
  }
  const rects = new Map<number, Piece>();
  list.forEach((q, i) => {
    const r = windows.find(i);
    q.window = r;
    const w = rects.get(r);
    if (!w) rects.set(r, { ...q });
    else {
      w.u0 = Math.min(w.u0, q.u0);
      w.u1 = Math.max(w.u1, q.u1);
      w.y0 = Math.min(w.y0, q.y0);
      w.y1 = Math.max(w.y1, q.y1);
    }
  });

  const at = new Float32Array(n * 4);
  const seed = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const q = pieces.get(parts.find(i));
    const w = q && q.window >= 0 ? rects.get(q.window) : undefined;
    if (!q || !w) continue;
    at.set([p[i * 3]! * q.nz - p[i * 3 + 2]! * q.nx - w.u0, p[i * 3 + 1]! - w.y0, w.u1 - w.u0, w.y1 - w.y0], i * 4);
    // From the place, not from the order, so that the near and the far model agree.
    seed[i] = Math.abs(Math.round((w.u0 + w.u1) * 2) * 7 + Math.round((w.y0 + w.y1) * 1.5) * 131 + Math.round(w.at)) % 4096;
  }
  geometry.setAttribute('lcPaneAt', new BufferAttribute(at, 4));
  geometry.setAttribute('lcPaneSeed', new BufferAttribute(seed, 1));
  return rects.size;
}
