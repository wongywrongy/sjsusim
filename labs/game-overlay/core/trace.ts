/**
 * From a picture of depth and surface direction to pen strokes. Pure TypeScript: the picture comes from the GPU in the
 * game (view/capture.ts) and from a small software renderer in Node (tools/soft.ts).
 *
 * A stroke is not just a line on the plate: every point of it also remembers where in the world it was seen. That is
 * the whole trick of the game. At any moment a stroke can compare "where I am drawn" with "where my real edge is now".
 *
 *   1. mark pixels on an outline (sky behind it, something farther behind it) or on a corner between two surfaces
 *   2. thin the marks to one pixel, follow them into chains
 *   3. simplify the chains in (x, y, 1/depth) space, where a straight edge in the world is a straight line
 */
import { type Eye, basis } from './pose';

/** Row 0 is the TOP of the picture. Four floats per pixel: view-space normal x, y, z and distance along the view axis. */
export interface Picture {
  width: number;
  height: number;
  data: Float32Array;
  /** What each pixel is: 0 sky, 1 ground, 2 something built. */
  kind: Uint8Array;
  tanX: number;
  tanY: number;
  eye: Eye;
  yaw: number;
  pitch: number;
}

export type StrokeKind = 'sky' | 'outline' | 'corner';

export interface Stroke {
  /** Plate points: a0, b0, a1, b1, ... (tangents, right and up). */
  uv: number[];
  /** World points, three per plate point. */
  p: number[];
  kind: StrokeKind;
  /** Length on the plate, in tangent units. */
  length: number;
}

const SKY = 1;
const OUTLINE = 2;
const CORNER = 4;

export interface TraceOptions {
  /** Shortest chain kept, as a fraction of the picture width. */
  minLength?: number;
  /** Cap on the number of strokes; the longest stay. */
  maxStrokes?: number;
  /** Things farther than this are left out of the drawing. */
  maxDepth?: number;
}

export function traceStrokes(pic: Picture, opts: TraceOptions = {}): Stroke[] {
  const { width: W, height: H, data, kind, tanX, tanY } = pic;
  const minLen = (opts.minLength ?? 0.016) * W;
  const maxDepth = opts.maxDepth ?? 700;
  const focal = W / (2 * tanX);
  const mask = new Uint8Array(W * H);
  const X = (x: number) => ((x + 0.5) / W) * 2 * tanX - tanX;
  const Y = (y: number) => tanY - ((y + 0.5) / H) * 2 * tanY;

  // ---------- 1. marks ----------
  const test = (i: number, xi: number, yi: number, j: number, xj: number, yj: number) => {
    const ki = kind[i]!;
    const kj = kind[j]!;
    if (ki < 2 && kj < 2) return; // sky and ground make no lines between themselves
    if (ki === 0 || kj === 0) {
      mask[ki === 0 ? j : i]! |= SKY;
      return;
    }
    const di = data[i * 4 + 3]!;
    const dj = data[j * 4 + 3]!;
    const vx = X(xj) * dj - X(xi) * di;
    const vy = Y(yj) * dj - Y(yi) * di;
    const vz = -(dj - di);
    const a = Math.abs(data[i * 4]! * vx + data[i * 4 + 1]! * vy + data[i * 4 + 2]! * vz);
    const b = Math.abs(data[j * 4]! * vx + data[j * 4 + 1]! * vy + data[j * 4 + 2]! * vz);
    const near = di < dj ? i : j;
    if (ki !== kj && kind[near] === 1) {
      // Ground in front of a wall: the line where they meet. Seen from afar the last ground pixel is metres nearer.
      mask[ki === 2 ? i : j]! |= CORNER;
      return;
    }
    if (Math.max(a, b) > 0.3 + 0.0025 * Math.min(di, dj)) {
      mask[near]! |= OUTLINE;
      return;
    }
    const dot = data[i * 4]! * data[j * 4]! + data[i * 4 + 1]! * data[j * 4 + 1]! + data[i * 4 + 2]! * data[j * 4 + 2]!;
    if (dot < 0.9) mask[ki === 2 ? i : j]! |= CORNER;
  };
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const i = y * W + x;
      if (x + 1 < W) test(i, x, y, i + 1, x + 1, y);
      if (y + 1 < H) test(i, x, y, i + W, x, y + 1);
    }
  }
  for (let i = 0; i < mask.length; i++) if (mask[i] && data[i * 4 + 3]! > maxDepth) mask[i] = 0;
  thin(mask, W, H);

  // ---------- 2. chains ----------
  const seen = new Uint8Array(W * H);
  const chains: number[][] = [];
  const neighbours = (i: number, out: number[]) => {
    out.length = 0;
    const x = i % W;
    const y = (i - x) / W;
    for (let dy = -1; dy <= 1; dy++) {
      for (let dx = -1; dx <= 1; dx++) {
        if ((dx || dy) && x + dx >= 0 && x + dx < W && y + dy >= 0 && y + dy < H && mask[i + dy * W + dx]) out.push(i + dy * W + dx);
      }
    }
    return out;
  };
  const tmp: number[] = [];
  const follow = (start: number, dirX: number, dirY: number): number[] => {
    // Walk on, always choosing the unvisited neighbour that bends least, so a line runs straight through a crossing.
    const chain: number[] = [];
    let cur = start;
    let dx = dirX;
    let dy = dirY;
    for (;;) {
      let best = -1;
      let bestScore = -0.2;
      const x = cur % W;
      const y = (cur - x) / W;
      for (const n of neighbours(cur, tmp)) {
        if (seen[n]) continue;
        const nx = (n % W) - x;
        const ny = Math.floor(n / W) - y;
        const l = Math.hypot(nx, ny);
        const score = dx || dy ? (nx * dx + ny * dy) / l : 1 - l * 0.1;
        if (score > bestScore) {
          bestScore = score;
          best = n;
        }
      }
      if (best < 0) return chain;
      seen[best] = 1;
      chain.push(best);
      const bx = (best % W) - x;
      const by = Math.floor(best / W) - y;
      dx = dx * 0.8 + bx * 0.2;
      dy = dy * 0.8 + by * 0.2;
      const l = Math.hypot(dx, dy) || 1;
      dx /= l;
      dy /= l;
      cur = best;
    }
  };
  const start = (i: number) => {
    if (!mask[i] || seen[i]) return;
    seen[i] = 1;
    const fwd = follow(i, 0, 0);
    let bx = 0;
    let by = 0;
    if (fwd.length) {
      const f = fwd[Math.min(3, fwd.length - 1)]!;
      bx = (i % W) - (f % W);
      by = Math.floor(i / W) - Math.floor(f / W);
      const l = Math.hypot(bx, by) || 1;
      bx /= l;
      by /= l;
    }
    const back = fwd.length ? follow(i, bx, by) : [];
    chains.push([...back.reverse(), i, ...fwd]);
  };
  for (let i = 0; i < mask.length; i++) if (mask[i] && neighbours(i, tmp).length === 1) start(i);
  for (let i = 0; i < mask.length; i++) start(i);

  // ---------- 3. strokes ----------
  const { r, u, f } = basis(pic.yaw, pic.pitch);
  const strokes: Stroke[] = [];
  for (const chain of chains) {
    if (chain.length < minLen) continue;
    // Split where the depth jumps: a roof line that carries on along another building behind it is two strokes.
    let from = 0;
    for (let k = 1; k <= chain.length; k++) {
      const cut = k === chain.length || Math.abs(focal / data[chain[k]! * 4 + 3]! - focal / data[chain[k - 1]! * 4 + 3]!) > 0.35 + 0.03 * (focal / data[chain[k - 1]! * 4 + 3]!);
      if (!cut) continue;
      if (k - from >= minLen) bySky(chain.slice(from, k));
      from = k;
    }
  }
  /** One roof line can have sky behind one half and a tower behind the other: those are two strokes, or a skyline would lose it. */
  function bySky(chain: number[]) {
    const cuts = [0];
    let sky = mask[chain[0]!]! & SKY;
    for (let k = 1; k < chain.length; k++) {
      const now = mask[chain[k]!]! & SKY;
      if (now === sky || k - cuts[cuts.length - 1]! < minLen || chain.length - k < minLen) continue;
      let agree = 0;
      for (let j = k; j < k + minLen; j++) if ((mask[chain[Math.min(j, chain.length - 1)]!]! & SKY) === now) agree++;
      if (agree < minLen * 0.8) continue;
      cuts.push(k);
      sky = now;
    }
    cuts.push(chain.length);
    // Neighbours share a pixel, so the pen does not lift.
    for (let c = 0; c + 1 < cuts.length; c++) emit(chain.slice(cuts[c]!, Math.min(chain.length, cuts[c + 1]! + 1)));
  }
  function emit(chain: number[]) {
    // The third axis is how many pixels the point shifts when the eye moves one metre. 1.7 px is under 0.1 degrees.
    const pts = chain.map((i): [number, number, number] => [i % W, Math.floor(i / W), (0.5 * focal) / data[i * 4 + 3]!]);
    const keep = simplify(pts, 1.7);
    const uv: number[] = [];
    const p: number[] = [];
    let length = 0;
    for (const k of keep) {
      const i = chain[k]!;
      const d = data[i * 4 + 3]!;
      const a = X(i % W);
      const b = Y(Math.floor(i / W));
      if (uv.length) length += Math.hypot(a - uv[uv.length - 2]!, b - uv[uv.length - 1]!);
      uv.push(a, b);
      p.push(pic.eye.x + d * (f[0] + a * r[0] + b * u[0]), pic.eye.y + d * (f[1] + a * r[1] + b * u[1]), pic.eye.z + d * (f[2] + a * r[2] + b * u[2]));
    }
    let sky = 0;
    let out = 0;
    for (const i of chain) {
      if (mask[i]! & SKY) sky++;
      else if (mask[i]! & OUTLINE) out++;
    }
    strokes.push({ uv, p, kind: sky > chain.length / 2 ? 'sky' : out + sky > chain.length / 2 ? 'outline' : 'corner', length });
  }
  strokes.sort((s, t) => t.length - s.length || s.uv[0]! - t.uv[0]!);
  return strokes.slice(0, opts.maxStrokes ?? 260);
}

/**
 * A pen does not draw every window bar of a far facade. Lines against the sky always stay; then, longest first, a line
 * stays only when most of it keeps `gap` away from what is already drawn, and when it is not a scribble. A box keeps all
 * its edges, a detailed model keeps the ones that tell you which building it is.
 */
export function spread(strokes: Stroke[], gap: number): Stroke[] {
  const cells = new Map<number, number[]>(); // a, b, direction a, direction b, ...
  const cell = (a: number, b: number) => (Math.floor(a / gap) + 4096) * 8192 + Math.floor(b / gap) + 4096;
  const walk = (s: Stroke, visit: (a: number, b: number, da: number, db: number) => void) => {
    for (let k = 0; k + 3 < s.uv.length; k += 2) {
      const a = s.uv[k]!;
      const b = s.uv[k + 1]!;
      const da = s.uv[k + 2]! - a;
      const db = s.uv[k + 3]! - b;
      const l = Math.hypot(da, db);
      const n = Math.max(1, Math.round((l / gap) * 2));
      if (l > 0) for (let i = 0; i < n; i++) visit(a + (da * (i + 0.5)) / n, b + (db * (i + 0.5)) / n, da / l, db / l);
    }
  };
  const bends = (s: Stroke) => {
    let sum = 0;
    for (let k = 0; k + 5 < s.uv.length; k += 2) {
      const a = Math.atan2(s.uv[k + 3]! - s.uv[k + 1]!, s.uv[k + 2]! - s.uv[k]!);
      const b = Math.atan2(s.uv[k + 5]! - s.uv[k + 3]!, s.uv[k + 4]! - s.uv[k + 2]!);
      sum += Math.abs(Math.atan2(Math.sin(b - a), Math.cos(b - a)));
    }
    return sum;
  };
  const kept: Stroke[] = [];
  for (const s of [...strokes].sort((x, y) => Number(y.kind === 'sky') - Number(x.kind === 'sky') || y.length - x.length)) {
    if (s.kind !== 'sky') {
      if (bends(s) > 1.5 + s.length * 22) continue;
      let all = 0;
      let close = 0;
      const short = s.length < gap * 4;
      walk(s, (a, b, da, db) => {
        all++;
        for (let i = -1; i <= 1; i++) {
          for (let j = -1; j <= 1; j++) {
            const c = cells.get(cell(a + i * gap, b + j * gap));
            for (let q = 0; c && q < c.length; q += 4) {
              if (Math.hypot(c[q]! - a, c[q + 1]! - b) < gap && (short || Math.abs(c[q + 2]! * da + c[q + 3]! * db) > 0.75)) {
                close++;
                return;
              }
            }
          }
        }
      });
      if (close > all * 0.5) continue;
    }
    kept.push(s);
    walk(s, (a, b, da, db) => {
      const k = cell(a, b);
      const c = cells.get(k);
      if (c) c.push(a, b, da, db);
      else cells.set(k, [a, b, da, db]);
    });
  }
  return kept.sort((x, y) => y.length - x.length || x.uv[0]! - y.uv[0]!);
}

/** Zhang-Suen thinning, in place. Keeps the flags of the pixels that stay. */
function thin(mask: Uint8Array, W: number, H: number): void {
  const drop: number[] = [];
  let live: number[] = [];
  for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) if (mask[y * W + x]) live.push(y * W + x);
  for (let round = 0; round < 12; round++) {
    let changed = false;
    for (let pass = 0; pass < 2; pass++) {
      drop.length = 0;
      for (const i of live) {
        const n = mask[i - W] ? 1 : 0;
        const ne = mask[i - W + 1] ? 1 : 0;
        const e = mask[i + 1] ? 1 : 0;
        const se = mask[i + W + 1] ? 1 : 0;
        const s = mask[i + W] ? 1 : 0;
        const sw = mask[i + W - 1] ? 1 : 0;
        const w = mask[i - 1] ? 1 : 0;
        const nw = mask[i - W - 1] ? 1 : 0;
        const sum = n + ne + e + se + s + sw + w + nw;
        if (sum < 2 || sum > 6) continue;
        const turns = (n < ne ? 1 : 0) + (ne < e ? 1 : 0) + (e < se ? 1 : 0) + (se < s ? 1 : 0) + (s < sw ? 1 : 0) + (sw < w ? 1 : 0) + (w < nw ? 1 : 0) + (nw < n ? 1 : 0);
        if (turns !== 1) continue;
        if (pass === 0 ? n * e * s || e * s * w : n * e * w || n * s * w) continue;
        drop.push(i);
      }
      if (drop.length) changed = true;
      for (const i of drop) mask[i] = 0;
      if (drop.length) live = live.filter((i) => mask[i]);
    }
    if (!changed) break;
  }
}

/** Douglas-Peucker over 3D points. Returns the indices to keep. */
function simplify(pts: [number, number, number][], tolerance: number): number[] {
  const keep = new Uint8Array(pts.length);
  keep[0] = keep[pts.length - 1] = 1;
  const stack: [number, number][] = [[0, pts.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop()!;
    const A = pts[a]!;
    const B = pts[b]!;
    const dx = B[0] - A[0];
    const dy = B[1] - A[1];
    const dz = B[2] - A[2];
    const l2 = dx * dx + dy * dy + dz * dz;
    let worst = -1;
    let worstD = tolerance * tolerance;
    for (let i = a + 1; i < b; i++) {
      const P = pts[i]!;
      let t = l2 > 0 ? ((P[0] - A[0]) * dx + (P[1] - A[1]) * dy + (P[2] - A[2]) * dz) / l2 : 0;
      t = t < 0 ? 0 : t > 1 ? 1 : t;
      const ex = A[0] + t * dx - P[0];
      const ey = A[1] + t * dy - P[1];
      const ez = A[2] + t * dz - P[2];
      const d = ex * ex + ey * ey + ez * ez;
      if (d > worstD) {
        worstD = d;
        worst = i;
      }
    }
    if (worst > 0) {
      keep[worst] = 1;
      stack.push([a, worst], [worst, b]);
    }
  }
  const out: number[] = [];
  for (let i = 0; i < keep.length; i++) if (keep[i]) out.push(i);
  return out;
}
