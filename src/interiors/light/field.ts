/**
 * The light in a building, worked out from its data when it loads: how much arrives at every point of a coarse grid,
 * and from which side. Nothing is baked into files, so a building generated from a short spec is lit like a hand-made one.
 * Pure: runs in a worker (worker.ts) and in Node.
 *
 * Two fields, because they change separately: lamps (always on indoors) and daylight (follows the sky). Each cell holds
 * the vector of light (which side it comes from) and its total. A surface reads the two and turns them into light on
 * its own side: runtime/material.ts. Each zone has its own box of cells; the boxes are stacked in one 3D texture.
 */
import type { InteriorData, KitData, LightData, UV } from '../types';

export interface LightVolume {
  zone: string;
  /** Lower corner and cell size in the building's grid: u, v, height. */
  min: [number, number, number];
  cell: [number, number, number];
  n: [number, number, number];
  /** First layer of this box in the stack. */
  layer: number;
}

export interface LightField {
  /** Cells of the whole stack along u, v and height. */
  size: [number, number, number];
  volumes: LightVolume[];
  /** Half floats, 4 per cell: vector u, v, h, total. Lamps in units of UNIT lux, daylight per unit of sky radiance. */
  lamps: Uint16Array;
  day: Uint16Array;
  /** For the report: cells that hold air, rays cast. */
  cells: number;
  rays: number;
}

/** This many lux on a surface make 1 unit of light in the renderer, where the noon sun has 4. Eyes adapt; the film doesn't. */
export const UNIT = 185;
const CELL = 1.0;
const CELL_H = 0.95;
const REACH = 13;
/** Share of the light that surfaces throw back, already summed over all bounces. */
const BOUNCE_LAMPS = 0.85;
const BOUNCE_DAY = 0.95;
const SPREAD = 0.88;

interface Emitter {
  u: number;
  v: number;
  h: number;
  /** Lumens for lamps; area times transmission for windows. */
  power: number;
  kind: LightData['kind'] | 'window';
  /** Facing (windows, panels). */
  nu: number;
  nv: number;
  nh: number;
}

// ---------- what stops light ----------

interface Plane {
  ring: UV[];
  holes: UV[][];
  box: [number, number, number, number];
  /** Height = a + b * u + c * v. */
  a: number;
  b: number;
  c: number;
  lo: number;
  hi: number;
}

const G = 2;

export class Occluders {
  private readonly walls: Float64Array;
  private readonly cells = new Map<number, number[]>();
  private readonly planes: Plane[] = [];
  private readonly seen: Int32Array;
  private stamp = 0;

  constructor(data: InteriorData, kit: KitData | null) {
    void kit;
    const rows: number[][] = [];
    for (const w of data.walls) if (w[6] !== 1) rows.push([w[0], w[1], w[2], w[3], w[4], w[5]]);
    for (const b of data.blocks) b.ring.forEach((p, i) => rows.push([p[0], p[1], ...b.ring[(i + 1) % b.ring.length]!.slice(0, 2), b.lo, b.hi]));
    for (const d of data.doors) if (d.kind === 'shut' && !d.outside) rows.push([d.a[0], d.a[1], d.b[0], d.b[1], d.h, d.h + d.height]);
    this.walls = new Float64Array(rows.flat());
    this.seen = new Int32Array(rows.length);
    rows.forEach((w, i) => {
      const u0 = Math.floor(Math.min(w[0]!, w[2]!) / G);
      const u1 = Math.floor(Math.max(w[0]!, w[2]!) / G);
      const v0 = Math.floor(Math.min(w[1]!, w[3]!) / G);
      const v1 = Math.floor(Math.max(w[1]!, w[3]!) / G);
      for (let a = u0; a <= u1; a++)
        for (let b = v0; b <= v1; b++) {
          const k = (a + 4096) * 8192 + b + 4096;
          const list = this.cells.get(k);
          if (list) list.push(i);
          else this.cells.set(k, [i]);
        }
    });
    for (const s of data.surfaces) {
      const box: Plane['box'] = [Infinity, Infinity, -Infinity, -Infinity];
      for (const [u, v] of s.ring) {
        box[0] = Math.min(box[0], u);
        box[1] = Math.min(box[1], v);
        box[2] = Math.max(box[2], u);
        box[3] = Math.max(box[3], v);
      }
      // A little below the walking surface, so that a lamp hanging right under a slab counts as under it.
      const sink = 0.12;
      if (s.slope) {
        const [u0, v0, h0, u1, v1, h1] = s.slope;
        const l2 = (u1 - u0) ** 2 + (v1 - v0) ** 2;
        const b = ((h1 - h0) * (u1 - u0)) / l2;
        const c = ((h1 - h0) * (v1 - v0)) / l2;
        this.planes.push({ ring: s.ring, holes: s.holes ?? [], box, a: h0 - b * u0 - c * v0 - sink, b, c, lo: Math.min(h0, h1) - sink, hi: Math.max(h0, h1) - sink });
      } else {
        const h = (s.h ?? 0) - sink;
        this.planes.push({ ring: s.ring, holes: s.holes ?? [], box, a: h, b: 0, c: 0, lo: h, hi: h });
      }
    }
  }

  /** Is there something between the two points? */
  blocked(u0: number, v0: number, h0: number, u1: number, v1: number, h1: number): boolean {
    const du = u1 - u0;
    const dv = v1 - v0;
    const dh = h1 - h0;
    for (const p of this.planes) {
      if (Math.max(h0, h1) < p.lo || Math.min(h0, h1) > p.hi) continue;
      const e0 = h0 - (p.a + p.b * u0 + p.c * v0);
      const e1 = h1 - (p.a + p.b * u1 + p.c * v1);
      if (e0 > 0 === e1 > 0) continue;
      const t = e0 / (e0 - e1);
      const u = u0 + du * t;
      const v = v0 + dv * t;
      if (u < p.box[0] || u > p.box[2] || v < p.box[1] || v > p.box[3]) continue;
      if (inside(p.ring, u, v) && !p.holes.some((r) => inside(r, u, v))) return true;
    }
    // walk the wall cells along the ray
    const stamp = ++this.stamp;
    let a = Math.floor(u0 / G);
    let b = Math.floor(v0 / G);
    const a1 = Math.floor(u1 / G);
    const b1 = Math.floor(v1 / G);
    const su = du > 0 ? 1 : -1;
    const sv = dv > 0 ? 1 : -1;
    let tu = du === 0 ? Infinity : ((du > 0 ? a + 1 : a) * G - u0) / du;
    let tv = dv === 0 ? Infinity : ((dv > 0 ? b + 1 : b) * G - v0) / dv;
    const eu = du === 0 ? Infinity : G / Math.abs(du);
    const ev = dv === 0 ? Infinity : G / Math.abs(dv);
    const w = this.walls;
    for (let guard = 0; guard < 400; guard++) {
      const list = this.cells.get((a + 4096) * 8192 + b + 4096);
      if (list) {
        for (const i of list) {
          if (this.seen[i] === stamp) continue;
          this.seen[i] = stamp;
          const k = i * 6;
          const pu = w[k]!;
          const pv = w[k + 1]!;
          const qu = w[k + 2]! - pu;
          const qv = w[k + 3]! - pv;
          const den = du * qv - dv * qu;
          if (Math.abs(den) < 1e-9) continue;
          const t = ((pu - u0) * qv - (pv - v0) * qu) / den;
          if (t <= 0.001 || t >= 0.999) continue;
          const s = ((pu - u0) * dv - (pv - v0) * du) / den;
          if (s < 0 || s > 1) continue;
          const h = h0 + dh * t;
          if (h > w[k + 4]! && h < w[k + 5]!) return true;
        }
      }
      if (a === a1 && b === b1) return false;
      if (tu < tv) {
        a += su;
        tu += eu;
      } else {
        b += sv;
        tv += ev;
      }
    }
    return false;
  }
}

function inside(ring: UV[], u: number, v: number): boolean {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i]!;
    const b = ring[j]!;
    if (a[1] > v !== b[1] > v && u < ((b[0] - a[0]) * (v - a[1])) / (b[1] - a[1]) + a[0]) hit = !hit;
  }
  return hit;
}

// ---------- what gives light ----------

function emitters(data: InteriorData, kit: KitData | null): { lamps: Emitter[]; windows: Emitter[] } {
  const lamps: Emitter[] = [];
  const add = (kind: LightData['kind'], p: readonly number[], q: readonly number[] | undefined, lm: number) => {
    const e = { kind, nu: 0, nv: 0, nh: kind === 'up' ? 1 : -1 };
    if (!q) {
      lamps.push({ u: p[0]!, v: p[1]!, h: p[2]!, power: lm, ...e });
      return;
    }
    const len = Math.hypot(q[0]! - p[0]!, q[1]! - p[1]!, q[2]! - p[2]!);
    const k = Math.max(1, Math.round(len / 0.9));
    for (let i = 0; i < k; i++) {
      const t = (i + 0.5) / k;
      lamps.push({ u: p[0]! + (q[0]! - p[0]!) * t, v: p[1]! + (q[1]! - p[1]!) * t, h: p[2]! + (q[2]! - p[2]!) * t, power: lm / k, ...e });
    }
  };
  for (const l of data.lights) add(l.kind, l.p, l.q, l.lm);
  for (const [item, rows] of Object.entries(data.props)) {
    for (const l of kit?.items[item]?.lights ?? []) {
      for (const [u, v, h, yaw] of rows) {
        const c = Math.cos((yaw * Math.PI) / 180);
        const s = Math.sin((yaw * Math.PI) / 180);
        const at = (p: readonly number[]) => [u + p[0]! * c - p[1]! * s, v + p[0]! * s + p[1]! * c, h + p[2]!];
        add(l.kind, at(l.p), l.q ? at(l.q) : undefined, l.lm);
      }
    }
  }
  const windows: Emitter[] = [];
  for (const w of data.windows) {
    const [nu, nv, nh] = w.n;
    // across: level and at right angles to the normal; along: the other way
    const flat = Math.hypot(nu, nv);
    const au = flat < 0.05 ? 1 : -nv / flat;
    const av = flat < 0.05 ? 0 : nu / flat;
    const b = [av * nh, -au * nh, au * nv - av * nu] as const; // cross(a, n)
    const kw = Math.max(1, Math.round(w.w / 2.2));
    const kd = Math.max(1, Math.round(w.d / 2.2));
    for (let i = 0; i < kw; i++) {
      for (let j = 0; j < kd; j++) {
        const x = ((i + 0.5) / kw - 0.5) * w.w;
        const y = ((j + 0.5) / kd - 0.5) * w.d;
        windows.push({ u: w.p[0] + au * x + b[0] * y + nu * 0.08, v: w.p[1] + av * x + b[1] * y + nv * 0.08, h: w.p[2] + b[2] * y + nh * 0.08, power: ((w.w * w.d) / (kw * kd)) * w.t, kind: 'window', nu, nv, nh });
      }
    }
  }
  return { lamps, windows };
}

/** Candela towards a point, for a direction (du, dv, dh) from the lamp. */
function intensity(e: Emitter, dh: number): number {
  switch (e.kind) {
    case 'globe':
      return (e.power / 12.566) * (dh > 0.8 ? 0.6 : 1);
    case 'strip': // a tube with a metal back: all round below, little above
      return (e.power / 9.4) * Math.min(1, Math.max(0.12, 0.72 - dh * 0.75));
    case 'panel':
      return (e.power / 3.1416) * Math.max(0, -dh);
    case 'up':
      return (e.power / 3.1416) * Math.max(0, dh);
    default: // a downlight: narrower than a panel
      return (e.power / 2.0944) * Math.max(0, -dh) * Math.max(0, -dh);
  }
}

// ---------- the field ----------

export function lightField(data: InteriorData, kit: KitData | null, cell = CELL): LightField {
  const occ = new Occluders(data, kit);
  const { lamps, windows } = emitters(data, kit);
  const rooms = data.rooms.map((r) => {
    const us = r.ring.map((p) => p[0]);
    const vs = r.ring.map((p) => p[1]);
    return { ...r, u0: Math.min(...us), u1: Math.max(...us), v0: Math.min(...vs), v1: Math.max(...vs) };
  });
  const air = (u: number, v: number, h: number) => rooms.some((r) => h >= r.lo && h < r.hi && u >= r.u0 && u <= r.u1 && v >= r.v0 && v <= r.v1 && inside(r.ring, u, v));

  const volumes: LightVolume[] = [];
  let layers = 0;
  for (const z of data.zones) {
    const mine = rooms.filter((r) => r.zone === z.id);
    if (!mine.length) continue;
    const pad = 0.5;
    const lo = [Math.min(...mine.map((r) => r.u0)) - pad, Math.min(...mine.map((r) => r.v0)) - pad, Math.min(...mine.map((r) => r.lo)) - 0.1] as const;
    const hi = [Math.max(...mine.map((r) => r.u1)) + pad, Math.max(...mine.map((r) => r.v1)) + pad, Math.max(...mine.map((r) => r.hi)) + 0.1] as const;
    const n = [Math.max(2, Math.ceil((hi[0] - lo[0]) / cell)), Math.max(2, Math.ceil((hi[1] - lo[1]) / cell)), Math.max(2, Math.ceil((hi[2] - lo[2]) / (CELL_H * cell)))] as [number, number, number];
    volumes.push({ zone: z.id, min: [...lo], cell: [(hi[0] - lo[0]) / n[0], (hi[1] - lo[1]) / n[1], (hi[2] - lo[2]) / n[2]], n, layer: layers });
    layers += n[2];
  }
  const W = Math.max(2, ...volumes.map((v) => v.n[0]));
  const D = Math.max(2, ...volumes.map((v) => v.n[1]));
  layers = Math.max(2, layers);
  const outLamps = new Uint16Array(W * D * layers * 4);
  const outDay = new Uint16Array(W * D * layers * 4);
  let cells = 0;
  let rays = 0;

  // lamps by neighbourhood
  const near = new Map<number, Emitter[]>();
  const H = 8;
  const hk = (a: number, b: number) => (a + 512) * 1024 + b + 512;
  for (const e of lamps) {
    const k = hk(Math.floor(e.u / H), Math.floor(e.v / H));
    const list = near.get(k);
    if (list) list.push(e);
    else near.set(k, [e]);
  }

  for (const vol of volumes) {
    const [nu, nv, nh] = vol.n;
    const total = nu * nv * nh;
    const valid = new Uint8Array(total);
    const L = new Float32Array(total * 4);
    const S = new Float32Array(total * 4);
    const at = (i: number, j: number, k: number) => i + nu * (j + nv * k);
    const pos = (i: number, a: 0 | 1 | 2) => vol.min[a] + (i + 0.5) * vol.cell[a];
    for (let k = 0; k < nh; k++) {
      const h = pos(k, 2);
      for (let j = 0; j < nv; j++) {
        const v = pos(j, 1);
        for (let i = 0; i < nu; i++) {
          const u = pos(i, 0);
          if (!air(u, v, h)) continue;
          const c = at(i, j, k);
          valid[c] = 1;
          cells++;
          const a0 = Math.floor((u - REACH) / H);
          const a1 = Math.floor((u + REACH) / H);
          const b0 = Math.floor((v - REACH) / H);
          const b1 = Math.floor((v + REACH) / H);
          let x = 0;
          let y = 0;
          let z = 0;
          let w = 0;
          for (let a = a0; a <= a1; a++) {
            for (let b = b0; b <= b1; b++) {
              const list = near.get(hk(a, b));
              if (!list) continue;
              for (const e of list) {
                const du = e.u - u;
                const dv = e.v - v;
                const dh = e.h - h;
                const d2 = du * du + dv * dv + dh * dh;
                if (d2 > REACH * REACH) continue;
                const d = Math.sqrt(d2) || 1e-3;
                const lux = intensity(e, -dh / d) / (d2 + 0.12);
                if (lux < 0.6) continue;
                rays++;
                if (occ.blocked(u, v, h, e.u, e.v, e.h)) continue;
                x += (lux * du) / d;
                y += (lux * dv) / d;
                z += (lux * dh) / d;
                w += lux;
              }
            }
          }
          L[c * 4] = x / UNIT;
          L[c * 4 + 1] = y / UNIT;
          L[c * 4 + 2] = z / UNIT;
          L[c * 4 + 3] = w / UNIT;
          x = y = z = w = 0;
          for (const e of windows) {
            const du = e.u - u;
            const dv = e.v - v;
            const dh = e.h - h;
            const d2 = du * du + dv * dv + dh * dh;
            if (d2 > 1600) continue;
            const d = Math.sqrt(d2) || 1e-3;
            const cos = -(du * e.nu + dv * e.nv + dh * e.nh) / d;
            if (cos <= 0) continue;
            // through a wall one sees sky above the horizon and paving below it
            const sky = dh / d > 0 ? 0.55 + 0.45 * Math.min(1, (dh / d) * 3) : 0.3;
            const f = (e.power * cos * sky) / (d2 + 0.5);
            if (f < 0.002) continue;
            rays++;
            if (occ.blocked(u, v, h, e.u, e.v, e.h)) continue;
            x += (f * du) / d;
            y += (f * dv) / d;
            z += (f * dh) / d;
            w += f;
          }
          S[c * 4] = x;
          S[c * 4 + 1] = y;
          S[c * 4 + 2] = z;
          S[c * 4 + 3] = w;
        }
      }
    }
    // light that has bounced: spreads through the air of a room, not through its walls
    const link = new Uint8Array(total);
    for (let k = 0; k < nh; k++)
      for (let j = 0; j < nv; j++)
        for (let i = 0; i < nu; i++) {
          const c = at(i, j, k);
          if (!valid[c]) continue;
          const u = pos(i, 0);
          const v = pos(j, 1);
          const h = pos(k, 2);
          if (i + 1 < nu && valid[c + 1] && !occ.blocked(u, v, h, pos(i + 1, 0), v, h)) link[c]! |= 1;
          if (j + 1 < nv && valid[c + nu] && !occ.blocked(u, v, h, u, pos(j + 1, 1), h)) link[c]! |= 2;
          if (k + 1 < nh && valid[c + nu * nv] && !occ.blocked(u, v, h, u, v, pos(k + 1, 2))) link[c]! |= 4;
        }
    const step = [1, nu, nu * nv] as const;
    for (const [field, share] of [[L, BOUNCE_LAMPS], [S, BOUNCE_DAY]] as const) {
      const X = new Float32Array(total);
      for (let c = 0; c < total; c++) X[c] = field[c * 4 + 3]! * share;
      for (let pass = 0; pass < 14; pass++) {
        const back = pass & 1;
        for (let q = 0; q < total; q++) {
          const c = back ? total - 1 - q : q;
          if (!valid[c]) continue;
          let sum = 0;
          let k = 0;
          for (let a = 0; a < 3; a++) {
            const s = step[a]!;
            if (link[c]! & (1 << a)) (sum += X[c + s]!), k++;
            if (c - s >= 0 && link[c - s]! & (1 << a)) (sum += X[c - s]!), k++;
          }
          if (k) X[c] = SPREAD * (sum / k) + (1 - SPREAD) * field[c * 4 + 3]! * share;
        }
      }
      for (let c = 0; c < total; c++) {
        if (!valid[c]) continue;
        for (let a = 0; a < 3; a++) {
          const s = step[a]!;
          const up = link[c]! & (1 << a) ? X[c + s]! : X[c]!;
          const down = c - s >= 0 && link[c - s]! & (1 << a) ? X[c - s]! : X[c]!;
          field[c * 4 + a]! += ((up - down) * 0.6) / vol.cell[a]!;
        }
        field[c * 4 + 3]! += X[c]!;
      }
      // cells in walls and slabs take what their neighbours have, so nothing dark bleeds through
      const known = valid.slice();
      for (let pass = 0; pass < 3; pass++) {
        const add: number[] = [];
        for (let k = 0; k < nh; k++)
          for (let j = 0; j < nv; j++)
            for (let i = 0; i < nu; i++) {
              const c = at(i, j, k);
              if (known[c]) continue;
              const m = [0, 0, 0, 0];
              let g = 0;
              const look = (ok: boolean, o: number) => {
                if (!ok || !known[o]) return;
                g++;
                for (let q = 0; q < 4; q++) m[q]! += field[o * 4 + q]!;
              };
              look(i > 0, c - 1);
              look(i + 1 < nu, c + 1);
              look(j > 0, c - nu);
              look(j + 1 < nv, c + nu);
              if (!g) {
                look(k > 0, c - nu * nv);
                look(k + 1 < nh, c + nu * nv);
              }
              if (!g) continue;
              for (let q = 0; q < 4; q++) field[c * 4 + q] = m[q]! / g;
              add.push(c);
            }
        for (const c of add) known[c] = 1;
      }
    }
    for (let k = 0; k < nh; k++)
      for (let j = 0; j < nv; j++)
        for (let i = 0; i < nu; i++) {
          const c = at(i, j, k) * 4;
          const o = (i + W * (j + D * (k + vol.layer))) * 4;
          for (let q = 0; q < 4; q++) {
            outLamps[o + q] = half(L[c + q]!);
            outDay[o + q] = half(S[c + q]!);
          }
        }
  }
  return { size: [W, D, layers], volumes, lamps: outLamps, day: outDay, cells, rays };
}

const f32 = new Float32Array(1);
const u32 = new Uint32Array(f32.buffer);

/** 32 bit float to 16 bit. Small values go to zero, nothing here is large. */
export function half(x: number): number {
  f32[0] = x;
  const b = u32[0]!;
  const sign = (b >>> 16) & 0x8000;
  const e = ((b >>> 23) & 0xff) - 112;
  if (e <= 0) return sign;
  if (e >= 31) return sign | 0x7bff;
  return sign | (e << 10) | ((b >>> 13) & 0x3ff);
}

export function unhalf(x: number): number {
  const e = (x >>> 10) & 31;
  const m = x & 0x3ff;
  if (e === 0) return 0;
  return (x & 0x8000 ? -1 : 1) * 2 ** (e - 15) * (1 + m / 1024);
}

/** What the shader does, for tests and tools: light on a surface at a point facing n (grid axes). */
export function lightAt(field: LightField, which: 'lamps' | 'day', zone: string, p: readonly [number, number, number], n: readonly [number, number, number]): number {
  const vol = field.volumes.find((v) => v.zone === zone);
  if (!vol) return 0;
  const [W, D] = field.size;
  const g = [0, 1, 2].map((a) => Math.min(vol.n[a]! - 1, Math.max(0, Math.floor((p[a]! - vol.min[a]!) / vol.cell[a]!))));
  const o = (g[0]! + W * (g[1]! + D * (g[2]! + vol.layer))) * 4;
  const s = [0, 1, 2, 3].map((q) => unhalf(field[which][o + q]!));
  return irradiance(s, n);
}

export function irradiance(s: readonly number[], n: readonly [number, number, number]): number {
  const len = Math.hypot(s[0]!, s[1]!, s[2]!);
  const k = Math.min(0.98, len / Math.max(s[3]!, 1e-6));
  const q = 0.5 + (0.5 * (n[0] * s[0]! + n[1] * s[1]! + n[2] * s[2]!)) / Math.max(len, 1e-6);
  const e = 1 + 2 * k;
  const a = (1 - k) / (1 + k);
  return 0.25 * s[3]! * (a + (1 - a) * (e + 1) * q ** e);
}
