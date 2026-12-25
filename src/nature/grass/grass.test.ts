import { describe, expect, it } from 'vitest';
import type { GroundTri } from '../ground/query';
import { SURF, type SurfId } from '../ground/surfaces';
import { countBelow, GrassField, keepAt, makeLayout, packBlade, PACK_MARGIN, PACK_SLACK, PRESETS, scatter, STRIDE, unpackBlade, viewPlanes, type GrassPreset, type LawnSource } from './field';
import { lawnNoiseData, NOISE_SIZE, sampleNoise } from './noise';

/** One corner: x, z and the lawn edge weight. */
type Corner = [number, number, number];
interface Tri {
  surf: SurfId;
  a: Corner;
  b: Corner;
  c: Corner;
}

/** A sloping plane every test ground lies on, so heights have something to disagree with. */
const plane = (x: number, z: number): number => 1 + 0.05 * x + 0.02 * z;

function source(tris: Tri[], height: (x: number, z: number) => number = plane): LawnSource {
  const t: GroundTri = { surf: 0, ax: 0, ay: 0, az: 0, wa: 1, bx: 0, by: 0, bz: 0, wb: 1, cx: 0, cy: 0, cz: 0, wc: 1 };
  return {
    forEachTriangle(minX, minZ, maxX, maxZ, visit) {
      for (const s of tris) {
        // as the real ground does: triangles near the box, whole, a few too many
        if (Math.max(s.a[0], s.b[0], s.c[0]) < minX - 2 || Math.min(s.a[0], s.b[0], s.c[0]) > maxX + 2 || Math.max(s.a[1], s.b[1], s.c[1]) < minZ - 2 || Math.min(s.a[1], s.b[1], s.c[1]) > maxZ + 2) continue;
        t.surf = s.surf;
        [t.ax, t.az, t.wa] = s.a;
        [t.bx, t.bz, t.wb] = s.b;
        [t.cx, t.cz, t.wc] = s.c;
        t.ay = height(t.ax, t.az);
        t.by = height(t.bx, t.bz);
        t.cy = height(t.cx, t.cz);
        visit(t);
      }
    },
    heightAt: height,
  };
}

const quad = (surf: SurfId, x0: number, z0: number, x1: number, z1: number, w0 = 1, w1 = 1): Tri[] => [
  { surf, a: [x0, z0, w0], b: [x1, z0, w0], c: [x1, z1, w1] },
  { surf, a: [x0, z0, w0], b: [x1, z1, w1], c: [x0, z1, w1] },
];

/** An endless flat lawn: the worst case for the blade budget. */
const endless = (): LawnSource => source(quad(SURF.lawn, -500, -500, 500, 500), () => 0);

/** Everything alive within 6 m, so tiles near the camera are complete. */
const DENSE: GrassPreset = { density: 400, near: 6, mid: 12, radius: 12, falloff: 2, far: 0, farStart: 6, maxBlades: 400_000, cellsPerFrame: 1000 };

/** Every blade stored within `reach` meters of (x, z): [x, y, z, packed]. */
function stored(field: GrassField, x: number, z: number, reach: number): number[][] {
  const out: number[][] = [];
  const { tile } = field.layout;
  for (let tz = Math.floor((z - reach) / tile); tz <= Math.floor((z + reach) / tile); tz++) {
    for (let tx = Math.floor((x - reach) / tile); tx <= Math.floor((x + reach) / tile); tx++) {
      const d = field.bladesAt((tx + 0.5) * tile, (tz + 0.5) * tile);
      for (let i = 0; i < d.length; i += STRIDE) out.push([d[i]!, d[i + 1]!, d[i + 2]!, d[i + 3]!]);
    }
  }
  return out;
}

/** A camera's world matrix as three.js stores it: yaw to the left, pitch up, both in degrees. */
function pose(x: number, y: number, z: number, yawDeg: number, pitchDeg: number): number[] {
  const a = (yawDeg * Math.PI) / 180;
  const p = (pitchDeg * Math.PI) / 180;
  const sy = Math.sin(a);
  const cy = Math.cos(a);
  const sp = Math.sin(p);
  const cp = Math.cos(p);
  return [cy, 0, -sy, 0, sy * sp, cp, cy * sp, 0, sy * cp, -sp, cy * cp, 0, x, y, z, 1];
}

describe('the cell order', () => {
  it('is a permutation and the same for the same seed', () => {
    const a = makeLayout(900);
    const b = makeLayout(900);
    expect(a.order.length).toBe(a.n * a.n);
    expect([...a.order].sort((p, q) => p - q)).toEqual(Array.from({ length: a.n * a.n }, (_, i) => i));
    expect([...b.order]).toEqual([...a.order]);
    expect([...makeLayout(900, 5).order]).not.toEqual([...a.order]);
    expect(a.tile).toBeCloseTo(a.n * a.cell, 12);
    expect(Math.abs(a.tile - 1)).toBeLessThan(0.05);
  });

  it('packs a blade into a number a 32-bit float holds exactly', () => {
    for (const [rank, yaw, tall, tint] of [[0, 0, 0, 0], [255, 255, 31, 7], [17, 200, 9, 3], [128, 1, 15, 0]] as const) {
      const q = packBlade(rank, yaw, tall, tint);
      expect(Math.fround(q)).toBe(q);
      expect(unpackBlade(q)).toEqual({ rank, yaw, tall, tint });
    }
  });
});

describe('scatter', () => {
  const layout = makeLayout(400);
  const cells = layout.n * layout.n;
  // two lawn triangles covering the tile at (2, -3), as the field gathers them
  const x0 = 2 * layout.tile - 1;
  const z0 = -3 * layout.tile - 1;
  const tris = new Float32Array([x0, plane(x0, z0), z0, 1, x0 + 3, plane(x0 + 3, z0), z0, 1, x0 + 3, plane(x0 + 3, z0 + 3), z0 + 3, 1, x0, plane(x0, z0), z0, 1, x0 + 3, plane(x0 + 3, z0 + 3), z0 + 3, 1, x0, plane(x0, z0 + 3), z0 + 3, 1]);

  it('gives the same blades in one go, in two steps and on another day', () => {
    const whole = new Float32Array(cells * STRIDE);
    const n = scatter(layout, 2, -3, 5, 123, 0, cells, tris, 2, null, whole, 0);
    expect(n).toBe(cells); // a lawn that covers the tile: one blade per cell

    const parts = new Float32Array(cells * STRIDE);
    const k = Math.floor(cells * 0.37);
    const first = scatter(layout, 2, -3, 5, 123, 0, k, tris, 2, null, parts, 0);
    expect(first).toBe(k);
    expect(scatter(layout, 2, -3, 5, 123, k, cells, tris, 2, null, parts, first)).toBe(cells);
    expect([...parts]).toEqual([...whole]);

    const again = new Float32Array(cells * STRIDE);
    scatter(makeLayout(400), 2, -3, 5, 123, 0, cells, tris, 2, null, again, 0);
    expect([...again]).toEqual([...whole]);
  });

  it('puts one blade in each cell, on the triangle, in rank order', () => {
    const out = new Float32Array(cells * STRIDE);
    const n = scatter(layout, 2, -3, 5, 123, 0, cells, tris, 2, null, out, 0);
    const seen = new Set<number>();
    let lastRank = 0;
    for (let i = 0; i < n; i++) {
      const x = out[i * 4]!;
      const y = out[i * 4 + 1]!;
      const z = out[i * 4 + 2]!;
      // (the blade is stored as 32-bit floats: allow for a root that sits exactly on its cell's low side)
      const ci = Math.floor(x / layout.cell + 1e-4) - 2 * layout.n;
      const cj = Math.floor(z / layout.cell + 1e-4) + 3 * layout.n;
      expect(ci >= 0 && ci < layout.n && cj >= 0 && cj < layout.n).toBe(true);
      seen.add(cj * layout.n + ci);
      expect(Math.abs(y - plane(x, z))).toBeLessThan(1e-4);
      const { rank } = unpackBlade(out[i * 4 + 3]!);
      expect(rank).toBeGreaterThanOrEqual(lastRank);
      expect(rank).toBe(Math.floor((i * 256) / cells));
      lastRank = rank;
    }
    expect(seen.size).toBe(cells);
    for (const limit of [0, 1, 37, 128, 255, 256]) {
      let below = 0;
      for (let i = 0; i < n; i++) if (unpackBlade(out[i * 4 + 3]!).rank < limit) below++;
      expect(countBelow(out, n, limit)).toBe(below);
    }
  });

  it('visits the cells in another order for each mirror image and each slide', () => {
    const a = new Float32Array(cells * STRIDE);
    const b = new Float32Array(cells * STRIDE);
    const c = new Float32Array(cells * STRIDE);
    scatter(layout, 2, -3, 0, 0, 0, cells, tris, 2, null, a, 0);
    scatter(layout, 2, -3, 3, 0, 0, cells, tris, 2, null, b, 0);
    expect(scatter(layout, 2, -3, 0, 57, 0, cells, tris, 2, null, c, 0)).toBe(cells);
    expect([...a.subarray(0, 40)]).not.toEqual([...b.subarray(0, 40)]);
    expect([...a.subarray(0, 40)]).not.toEqual([...c.subarray(0, 40)]);
    // the same blades all the same, in another order: a cell's blade does not depend on when it is visited
    const key = (d: Float32Array): string[] => Array.from({ length: cells }, (_, i) => `${d[i * 4]},${d[i * 4 + 1]},${d[i * 4 + 2]},${Math.floor(d[i * 4 + 3]! / 256)}`).sort();
    expect(key(b)).toEqual(key(a));
    expect(key(c)).toEqual(key(a));
  });
});

describe('blades stand on lawn and nowhere else', () => {
  // a lawn 6 by 4 m, paving east of it, a planting bed south of it and a lawn triangle with a slanted side
  const lawn = { x0: 0.013, z0: 0.021, x1: 6.013, z1: 4.021 };
  const wedge: Tri = { surf: SURF.lawn, a: [-5, -4, 1], b: [-1, -4, 1], c: [-5, 2, 1] };
  const ground = source([...quad(SURF.lawn, lawn.x0, lawn.z0, lawn.x1, lawn.z1), ...quad(SURF.concrete, lawn.x1, lawn.z0, 10, lawn.z1), ...quad(SURF.base, lawn.x0, lawn.z1, lawn.x1, 8), wedge]);
  const inLawn = (x: number, z: number): boolean => x >= lawn.x0 - 1e-5 && x <= lawn.x1 + 1e-5 && z >= lawn.z0 - 1e-5 && z <= lawn.z1 + 1e-5;
  // inside the wedge: x >= -5, z >= -4 and below its slanted side from (-1, -4) to (-5, 2)
  const inWedge = (x: number, z: number): boolean => x >= -5 - 1e-5 && z >= -4 - 1e-5 && (x + 5) / 4 + (z + 4) / 6 <= 1 + 1e-5;
  const eye = { x: 1, z: 0.5 };
  const field = new GrassField(DENSE, ground);
  field.manage(eye.x, plane(eye.x, eye.z) + 1.65, eye.z);
  field.work(eye.x, eye.z, Infinity);
  const all = stored(field, eye.x, eye.z, 14);

  it('each one on a lawn triangle, at its height', () => {
    expect(all.length).toBeGreaterThan(5000);
    let onLawn = 0;
    let onWedge = 0;
    for (const [x, y, z] of all as [number, number, number][]) {
      const a = inLawn(x, z);
      const b = inWedge(x, z);
      expect(a || b).toBe(true);
      expect(Math.abs(y - plane(x, z))).toBeLessThan(1e-4);
      if (a) onLawn++;
      else onWedge++;
    }
    // one blade per cell: density times area, give or take the cells the outline cuts
    expect(Math.abs(onLawn - DENSE.density * 24)).toBeLessThan(DENSE.density * 24 * 0.02);
    expect(Math.abs(onWedge - DENSE.density * 12)).toBeLessThan(DENSE.density * 12 * 0.04);
    expect(field.backlog).toBe(false);
  });

  it('a tile is the same however the camera reached it', () => {
    const walked = new GrassField(DENSE, ground);
    for (let x = 31; x > eye.x; x -= 0.7) {
      walked.manage(x, plane(x, eye.z) + 1.65, eye.z);
      walked.work(x, eye.z, 700);
    }
    walked.manage(eye.x, plane(eye.x, eye.z) + 1.65, eye.z);
    while (walked.backlog) walked.work(eye.x, eye.z, 700);
    const { tile } = field.layout;
    let compared = 0;
    for (let tz = -5; tz <= 5; tz++) {
      for (let tx = -6; tx <= 7; tx++) {
        const a = field.bladesAt((tx + 0.5) * tile, (tz + 0.5) * tile);
        const b = walked.bladesAt((tx + 0.5) * tile, (tz + 0.5) * tile);
        const n = Math.min(a.length, b.length);
        expect([...b.subarray(0, n)]).toEqual([...a.subarray(0, n)]);
        compared += n / STRIDE;
      }
    }
    expect(compared).toBeGreaterThan(5000);
  });

  it('only inside the clip circle when there is one', () => {
    const clipped = new GrassField(DENSE, ground);
    clipped.clip = { x: 3, z: 2, radius: 1.5 };
    clipped.manage(eye.x, plane(eye.x, eye.z) + 1.65, eye.z);
    clipped.work(eye.x, eye.z, Infinity);
    const inside = stored(clipped, eye.x, eye.z, 14);
    expect(inside.length).toBeGreaterThan(1000);
    expect(inside.length).toBeLessThan(all.length / 3);
    // whole tiles are kept or dropped by their middle
    for (const [x, , z] of inside as [number, number, number][]) expect(Math.hypot(x - 3, z - 2)).toBeLessThan(1.5 + clipped.layout.tile);
  });

  it('none when the camera is high above', () => {
    const high = new GrassField(DENSE, ground);
    high.manage(eye.x, plane(eye.x, eye.z) + 40, eye.z);
    high.work(eye.x, eye.z, Infinity);
    expect(high.stored.blades).toBe(0);
    expect(high.pack({ x: eye.x, y: plane(eye.x, eye.z) + 40, z: eye.z, planes: null }, new Float32Array(4000), PACK_SLACK)).toBe(0);
  });
});

describe('the edge of a lawn', () => {
  // weight 0 along z = 0 rising to 1 at z = 0.3, as the ground mesh marks a lawn's edge band; the paving lies at z < 0
  const lawnAt = (x: number): LawnSource => source([...quad(SURF.lawn, x - 6, 0, x + 6, 0.3, 0, 1), ...quad(SURF.lawn, x - 6, 0.3, x + 6, 4)], () => 0);
  const blades = (x: number, noise: { data: Uint8Array; cos: number; sin: number } | null): number[][] => {
    const field = new GrassField(DENSE, lawnAt(x), noise);
    field.manage(x, 1.65, 1);
    field.work(x, 1, Infinity);
    return stored(field, x, 1, 5).filter(([bx]) => Math.abs(bx! - x) < 4);
  };
  const perM2 = (list: number[][], area: number): number => list.length / area;
  const tall = (list: number[][]): number => list.reduce((s, b) => s + unpackBlade(b[3]!).tall, 0) / list.length;

  it('where it is not worn: grass up to the edging cut, and tufts there that are taller and lean out of the lawn', () => {
    const all = blades(0, null);
    const band = all.filter(([, , z]) => z! < 0.3);
    const inner = all.filter(([, , z]) => z! >= 1 && z! < 3);
    expect(inner.length).toBeGreaterThan(5000);
    // none in the cut itself
    for (const [, , z] of band) expect(z!).toBeGreaterThan(0.012 - 1e-6);
    const fringe = band.filter(([, , z]) => z! >= 0.05 && z! < 0.15);
    const full = perM2(inner, 8 * 2);
    expect(full).toBeGreaterThan(DENSE.density * 0.97);
    expect(perM2(fringe, 8 * 0.1)).toBeGreaterThan(full * 0.8);
    expect(tall(fringe)).toBeGreaterThan(tall(inner) * 1.3);
    // out of the lawn is toward -z: nearly all tufts lean within an eighth of a turn of that
    const out = fringe.filter((b) => Math.sin((unpackBlade(b[3]!).yaw / 256) * 2 * Math.PI) < -0.7);
    expect(out.length).toBeGreaterThan(fringe.length * 0.8);
    // and nothing inside the lawn is taller than the mower leaves it
    for (const b of inner) expect(unpackBlade(b[3]!).tall).toBeLessThanOrEqual(15);
  });

  it('where it is worn: bare earth along the edge, then thin short grass', () => {
    // a stretch of edge where the lawn material's wear noise is at its highest for 8 m (ground/material.ts, G_LAWN)
    const noise = { data: lawnNoiseData(), cos: 1, sin: 0 };
    const wearAt = (x: number): number => sampleNoise(noise.data, x * 0.0031 + 0.61, 0.15 * 0.0031 + 0.23, 2) * 0.5 + sampleNoise(noise.data, x * 0.0137, 0.15 * 0.0137, 0) * 0.5;
    let at = NaN;
    for (let x = -2000; x < 2000 && Number.isNaN(at); x += 1) {
      let low = 1;
      for (let dx = -4; dx <= 4; dx += 0.5) low = Math.min(low, wearAt(x + dx));
      if (low > 0.8) at = x;
    }
    expect(Number.isNaN(at)).toBe(false);
    const all = blades(at, noise);
    const inner = all.filter(([, , z]) => z! >= 1 && z! < 3);
    const strip = all.filter(([, , z]) => z! < 0.1);
    const behind = all.filter(([, , z]) => z! >= 0.2 && z! < 0.3);
    expect(perM2(strip, 8 * 0.1)).toBeLessThan(perM2(inner, 8 * 2) * 0.15);
    expect(behind.length).toBeGreaterThan(100);
    expect(tall(behind)).toBeLessThan(tall(inner) * 0.95);
    for (const b of all) expect(unpackBlade(b[3]!).tall).toBeLessThanOrEqual(15);
  });
});

describe('packing for a view', () => {
  const eye = { x: 0.37, y: 1.65, z: 0.71 };
  const pitches = [10, 3, 0, -5, -10, -15, -20, -30, -45, -60, -75, -89];
  const out = new Float32Array(160_000 * STRIDE);
  const planes = new Float64Array(12);

  for (const level of ['medium', 'high'] as const) {
    it(`${level}: the worst view on an endless lawn fits the triangle budget with nothing thinned`, () => {
      const preset = PRESETS[level];
      const field = new GrassField(preset, endless());
      field.manage(eye.x, eye.y, eye.z);
      field.work(eye.x, eye.z, Infinity);
      let worst = 0;
      for (const pitch of pitches) {
        for (let yaw = 0; yaw < 360; yaw += 7.5) {
          viewPlanes(pose(eye.x, eye.y, eye.z, yaw, pitch), 65, 16 / 9, PACK_MARGIN, planes);
          const n = field.pack({ ...eye, planes }, out, PACK_SLACK);
          expect(field.keepScale).toBe(1);
          worst = Math.max(worst, n);
        }
      }
      expect(worst).toBeLessThanOrEqual(preset.maxBlades);
      // and the budget is used: a density far below what fits would be a waste
      expect(worst).toBeGreaterThan(preset.maxBlades * 0.85);
    });
  }

  it('thins every tile evenly when a view holds more than the budget', () => {
    const preset: GrassPreset = { ...PRESETS.medium, density: PRESETS.medium.density * 3 };
    const field = new GrassField(preset, endless());
    field.manage(eye.x, eye.y, eye.z);
    field.work(eye.x, eye.z, Infinity);
    viewPlanes(pose(eye.x, eye.y, eye.z, 30, -40), 65, 16 / 9, PACK_MARGIN, planes);
    const n = field.pack({ ...eye, planes }, out, PACK_SLACK);
    expect(n).toBeLessThanOrEqual(preset.maxBlades);
    expect(n).toBeGreaterThan(preset.maxBlades * 0.9);
    expect(field.keepScale).toBeLessThan(0.6);
    expect(field.keepScale).toBeGreaterThan(0.2);
    // looking every way at once is over the budget too, and is cut the same way
    expect(field.pack({ ...eye, planes: null }, out, PACK_SLACK)).toBeLessThanOrEqual(preset.maxBlades);
  });

  it('holds every blade that can show until the camera has moved 0.2 m or turned 5 degrees', () => {
    const preset = PRESETS.medium;
    const field = new GrassField(preset, endless());
    field.manage(eye.x, eye.y, eye.z);
    field.work(eye.x, eye.z, Infinity);
    const all = stored(field, eye.x, eye.z, preset.radius + 3);
    const exact = new Float64Array(12);
    for (const [yaw, pitch] of [[40, -12], [200, -50], [311, 4], [90, -89]] as const) {
      viewPlanes(pose(eye.x, eye.y, eye.z, yaw, pitch), 65, 16 / 9, PACK_MARGIN, planes);
      const n = field.pack({ ...eye, planes }, out, PACK_SLACK);
      expect(field.keepScale).toBe(1);
      const packed = new Set<string>();
      for (let i = 0; i < n; i++) packed.add(`${out[i * 4]},${out[i * 4 + 2]}`);
      // the camera drifts and turns, within the limits, without a new pack
      for (const [dx, dy, dz, dyaw, dpitch] of [[0, 0, 0, 0, 0], [0.13, 0.05, -0.13, 3.4, 3.4], [-0.19, 0, 0, -4.9, 0], [0, -0.1, 0.17, 0, -4.9]] as const) {
        const cx = eye.x + dx;
        const cy = eye.y + dy;
        const cz = eye.z + dz;
        viewPlanes(pose(cx, cy, cz, yaw + dyaw, Math.max(-89.9, pitch + dpitch)), 65, 16 / 9, 0, exact);
        let showing = 0;
        for (const [x, y, z, q] of all as [number, number, number, number][]) {
          const px = x - cx;
          const py = y - cy;
          const pz = z - cz;
          if (keepAt(preset, Math.hypot(px, py, pz)) * 256 <= unpackBlade(q).rank + 0.5) continue; // not alive: the shader gives it no height
          let inside = true;
          for (let k = 0; k < 12; k += 3) if (exact[k]! * px + exact[k + 1]! * py + exact[k + 2]! * pz < 0) inside = false;
          if (!inside) continue;
          showing++;
          expect(packed.has(`${x},${z}`)).toBe(true);
        }
        expect(showing).toBeGreaterThan(pitch > 0 ? 1000 : 4000);
      }
    }
  });
});

describe('a walk', () => {
  // no blade budget in the way: every blade that is alive is packed
  const preset: GrassPreset = { ...PRESETS.medium, maxBlades: 400_000 };
  const out = new Float32Array(preset.maxBlades * STRIDE);
  /** Walk in a straight line in steps of PACK_SLACK, making every tile asked for on the way. */
  const walk = (field: GrassField, x0: number, z0: number, x1: number, z1: number): void => {
    const steps = Math.max(1, Math.ceil(Math.hypot(x1 - x0, z1 - z0) / PACK_SLACK));
    for (let s = 0; s <= steps; s++) {
      const x = x0 + ((x1 - x0) * s) / steps;
      const z = z0 + ((z1 - z0) * s) / steps;
      field.manage(x, 1.65, z);
      while (field.backlog) field.work(x, z, preset.cellsPerFrame);
    }
  };
  /** Every blade alive around a point, in a fixed order. */
  const alive = (field: GrassField, x: number, z: number): string[] => {
    const n = field.pack({ x, y: 1.65, z, planes: null }, out, 0);
    const keys: string[] = [];
    for (let i = 0; i < n; i++) keys.push(`${out[i * STRIDE]} ${out[i * STRIDE + 1]} ${out[i * STRIDE + 2]} ${out[i * STRIDE + 3]}`);
    return keys.sort();
  };

  it('hands its buffers from tile to tile and cuts the lawn behind it back', () => {
    const field = new GrassField(preset, endless());
    walk(field, 0.3, 0.1, 24.3, 18.1);
    const early = field.allocated;
    const blades = field.stored.blades;
    walk(field, 24.3, 18.1, 48.3, 36.1);
    // the second 30 m: next to nothing new, and no more kept than after the first
    expect(field.allocated - early).toBeLessThan(early * 0.03);
    expect(field.stored.blades).toBeLessThan(blades * 1.05);
    // what a walker has around them is not much more than what one who just arrived there has
    const arrived = new GrassField(preset, endless());
    walk(arrived, 48.3, 36.1, 48.3, 36.1);
    expect(field.stored.blades).toBeLessThan(arrived.stored.blades * 1.25);
    expect(field.stored.bytes).toBeLessThan(arrived.stored.bytes * 1.6);
  });

  it('finds the same lawn on the way back', () => {
    const field = new GrassField(preset, endless());
    walk(field, 0.3, 0.1, 0.3, 0.1);
    const before = alive(field, 0.3, 0.1);
    expect(before.length).toBeGreaterThan(50_000);
    walk(field, 0.3, 0.1, 17.3, -9.9);
    walk(field, 17.3, -9.9, 3.3, 2.1);
    walk(field, 3.3, 2.1, 0.3, 0.1);
    expect(alive(field, 0.3, 0.1)).toEqual(before);
    // and so does a camera that was lifted off the lawn and put back
    field.manage(0.3, 60, 0.1);
    expect(field.stored.bytes).toBe(0);
    walk(field, 0.3, 0.1, 0.3, 0.1);
    expect(alive(field, 0.3, 0.1)).toEqual(before);
  });
});

describe('the lawn noise copy', () => {
  const data = lawnNoiseData();

  it('is the size the material uses and repeats', () => {
    expect(data.length).toBe(NOISE_SIZE * NOISE_SIZE * 4);
    expect([...lawnNoiseData().subarray(0, 64)]).toEqual([...data.subarray(0, 64)]);
    // texel centres read the texel; a whole turn further reads the same one
    const u = (5 + 0.5) / NOISE_SIZE;
    const v = (9 + 0.5) / NOISE_SIZE;
    for (let c = 0; c < 4; c++) {
      expect(sampleNoise(data, u, v, c)).toBeCloseTo(data[(9 * NOISE_SIZE + 5) * 4 + c]! / 255, 6);
      expect(sampleNoise(data, u + 3, v - 2, c)).toBeCloseTo(data[(9 * NOISE_SIZE + 5) * 4 + c]! / 255, 6);
    }
    // halfway between two texels: their mean
    expect(sampleNoise(data, 6 / NOISE_SIZE, v, 1)).toBeCloseTo((data[(9 * NOISE_SIZE + 5) * 4 + 1]! + data[(9 * NOISE_SIZE + 6) * 4 + 1]!) / 510, 6);
    // uses its range: neither flat nor clipped everywhere
    let min = 255;
    let max = 0;
    for (let i = 0; i < data.length; i++) {
      min = Math.min(min, data[i]!);
      max = Math.max(max, data[i]!);
    }
    expect(min).toBeLessThan(40);
    expect(max).toBeGreaterThan(215);
  });
});
