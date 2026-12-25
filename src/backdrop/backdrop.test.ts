/** Checks the shipped files in public/data/backdrop/ and the geometry made from them. No GPU needed. */
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Frustum, Matrix4, PerspectiveCamera, Texture, Vector2 } from 'three';
import { describe, expect, it } from 'vitest';
import type { Manifest, QualityLevel, TerrainMeta } from '../../shared/types';
import { Heightfield } from '../app/heightfield';
import { type CityChunk, awayFrom, buildCity, seen } from './city';
import { type BackdropData, type BackdropMeta, type Box, type Rect, decodeBackdrop } from './data';
import { bends, buildGround, outside } from './ground';
import { LEVELS, inView } from './index';
import { HeightGrid, Surface } from './surface';
import { buildTrees, createTreeMaterial } from './trees';

const root = join(dirname(fileURLToPath(import.meta.url)), '../..');
const file = (name: string): string => join(root, 'public/data', name);
const FILES = ['backdrop.json', 'backdrop.bin', 'ground.webp', 'trees.webp', 'hills.webp', 'hills_slope.png'].map((f) => file(`backdrop/${f}`));
const QUALITIES: QualityLevel[] = ['low', 'medium', 'high'];

const read = <T>(name: string): T => JSON.parse(readFileSync(file(name), 'utf8')) as T;
const bytes = (name: string): ArrayBuffer => {
  const b = readFileSync(file(name));
  return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer;
};

function world(quality: QualityLevel): { meta: BackdropMeta; data: BackdropData; surface: Surface; open: Rect; field: Heightfield } {
  const meta = read<BackdropMeta>('backdrop/backdrop.json');
  const data = decodeBackdrop(meta, bytes('backdrop/backdrop.bin'), quality);
  const field = Heightfield.fromFiles(read<TerrainMeta>('terrain.json'), bytes('terrain.bin'));
  const open = { minX: field.meta.minX, minZ: field.meta.minZ, maxX: field.maxX, maxZ: field.maxZ };
  const surface = new Surface(new HeightGrid(meta.heightGrid, data.heights), {
    open,
    city: { minX: meta.city[0], minZ: meta.city[1], maxX: meta.city[2], maxZ: meta.city[3] },
    breaksX: meta.map.x[0].slice(1, -1),
    breaksZ: meta.map.z[0].slice(1, -1),
    step: LEVELS[quality].step,
    groundAt: field.heightAt,
  });
  return { meta, data, surface, open, field };
}

const corners = (b: Box, grow = 0): [number, number][] => {
  const c = Math.cos(b.angle);
  const s = Math.sin(b.angle);
  return ([[-1, 1], [1, 1], [1, -1], [-1, -1]] as const).map(([i, j]) => {
    const u = i * (b.halfL + grow);
    const v = j * (b.halfW + grow);
    return [b.x + c * u - s * v, b.z + s * u + c * v];
  });
};

const within = (ring: readonly (readonly [number, number])[], x: number, z: number): boolean => {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, az] = ring[i]!;
    const [bx, bz] = ring[j]!;
    if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) inside = !inside;
  }
  return inside;
};

/** Is the point more than `depth` meters inside the outline? */
const deep = (ring: readonly (readonly [number, number])[], x: number, z: number, depth: number): boolean =>
  within(ring, x, z) &&
  ring.every(([ax, az], i) => {
    const [bx, bz] = ring[(i + 1) % ring.length]!;
    const [dx, dz] = [bx - ax, bz - az];
    const t = Math.min(1, Math.max(0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
    return Math.hypot(x - ax - t * dx, z - az - t * dz) > depth;
  });

describe('helpers', () => {
  const r = { minX: 0, minZ: 0, maxX: 10, maxZ: 10 };
  it('keeps the parts of a line outside a rectangle', () => {
    expect(outside(r, -10, 5, 20, 5)).toEqual([[0, 1 / 3], [2 / 3, 1]]);
    expect(outside(r, 2, 2, 8, 8)).toEqual([]);
    expect(outside(r, -5, -5, -1, 20)).toEqual([[0, 1]]);
    expect(outside(r, 5, 5, 5, 15)).toEqual([[0.5, 1]]);
  });
  it('leaves out only walls that face away from the whole campus', () => {
    const c = { minX: -100, minZ: -100, maxX: 100, maxZ: 100 };
    // A house to the east, corners counter-clockwise from above: south, east, north, west wall.
    const q = [[500, 10], [510, 10], [510, 0], [500, 0]] as const;
    const walls = q.map(([ax, az], i) => seen(c, ax, az, q[(i + 1) % 4]![0], q[(i + 1) % 4]![1]));
    expect(walls).toEqual([true, false, true, true]);
  });
  it('cuts a line where the ground bends', () => {
    expect(bends((t) => t, 0, 1, 2, 0.01)).toEqual([0, 1]);
    const cut = bends((t) => Math.abs(t - 0.5) * 10, 0, 1, 2, 0.01);
    expect(cut).toEqual([0, 0.5, 1]);
  });
});

describe.skipIf(!FILES.every(existsSync))('shipped backdrop', () => {
  const high = world('high');
  const { meta, open } = high;

  it('downloads less than 3 MB', () => {
    expect(FILES.reduce((s, f) => s + statSync(f).size, 0)).toBeLessThan(3e6);
  });

  it('stays clear of the detailed area and of every building in the manifest', () => {
    const inner: Rect = { minX: meta.inner[0], minZ: meta.inner[1], maxX: meta.inner[2], maxZ: meta.inner[3] };
    const inInner = (x: number, z: number) => x > inner.minX + 0.2 && x < inner.maxX - 0.2 && z > inner.minZ + 0.2 && z < inner.maxZ - 0.2;
    const rings = high.data.outlines.map((o) => Array.from({ length: o.ring.length / 2 }, (_, i) => [o.ring[i * 2]!, o.ring[i * 2 + 1]!] as [number, number]));
    rings.push(...high.data.boxes.map((b) => corners(b, -0.3)));
    for (const ring of rings) for (const [x, z] of ring) expect(inInner(x, z)).toBe(false);

    const near = rings.filter((ring) => ring.some(([x, z]) => awayFrom(inner, x, z) < 200));
    const campus = read<Manifest>('manifest.json').buildings.flatMap((b) => b.footprint.map((p) => ({ id: b.id, ring: p.outer as [number, number][] })));
    const clashes: string[] = [];
    for (const { id, ring } of campus) {
      if (!ring.some(([x, z]) => awayFrom(inner, x, z) > -1 && !inInner(x, z))) continue;
      // Neighbours share walls, and positions are rounded to a decimeter.
      for (const other of near) if (other.some(([x, z]) => deep(ring, x, z, 0.25)) || ring.some(([x, z]) => deep(other, x, z, 0.25))) clashes.push(id);
    }
    expect(clashes).toEqual([]);
    const t = high.data.trees;
    for (let i = 0; i < t.count; i++) expect(inInner(t.view.getInt16(i * 8, true) / 10, t.view.getInt16(i * 8 + 2, true) / 10)).toBe(false);
  });

  it('has the known peaks where they belong', () => {
    const { vertices, indices } = high.data.hills;
    const eye = 1.7;
    const names = meta.report.peaks.map((p) => p.name).join();
    for (const n of ['Mount Hamilton', 'Mount Umunhum', 'Loma Prieta']) expect(names).toContain(n);
    for (const p of meta.report.peaks) {
      // Highest angle at which a ray in the peak's direction still meets the mesh.
      const a = (p.bearingDeg * Math.PI) / 180;
      const [dx, dz] = [Math.sin(a), -Math.cos(a)];
      let best = -90;
      for (let i = 0; i < indices.length; i += 3) {
        for (let e = 0; e < 3; e++) {
          const [i0, i1] = [indices[i + e]! * 3, indices[i + ((e + 1) % 3)]! * 3];
          const [ax, az, bx, bz] = [vertices[i0]! * 2, vertices[i0 + 2]! * 2, vertices[i1]! * 2, vertices[i1 + 2]! * 2];
          const [sa, sb] = [ax * dz - az * dx, bx * dz - bz * dx];
          if (sa * sb > 0 || sa === sb) continue;
          const t = sa / (sa - sb);
          const d = (ax + (bx - ax) * t) * dx + (az + (bz - az) * t) * dz;
          if (d < 1000) continue;
          const h = (vertices[i0 + 1]! + (vertices[i1 + 1]! - vertices[i0 + 1]!) * t) / 10;
          best = Math.max(best, (Math.atan2(h - eye, d) * 180) / Math.PI);
        }
      }
      expect(Math.abs(best - p.angleDeg), `${p.name}: ${best.toFixed(2)} against ${p.angleDeg}`).toBeLessThan(0.2);
    }
  });

  it('joins the campus terrain without a step', () => {
    for (const q of QUALITIES) {
      const { surface, field } = q === 'high' ? high : world(q);
      for (let k = 0; k <= 200; k++) {
        const x = open.minX + ((open.maxX - open.minX) * k) / 200;
        const z = open.minZ + ((open.maxZ - open.minZ) * k) / 200;
        for (const [px, pz, ox, oz] of [[x, open.minZ, 0, -1], [x, open.maxZ, 0, 1], [open.minX, z, -1, 0], [open.maxX, z, 1, 0]] as const) {
          expect(Math.abs(surface.at(px + ox * 0.01, pz + oz * 0.01) - field.heightAt(px, pz))).toBeLessThan(0.01);
          // Steeper than one in four would show as a bank or a ditch across the street.
          for (let d = 0; d < 320; d += 4) expect(Math.abs(surface.at(px + ox * (d + 4), pz + oz * (d + 4)) - surface.at(px + ox * d, pz + oz * d))).toBeLessThan(1);
        }
      }
    }
  });

  it('stands on the ground', () => {
    // Lowest wall vertices sink half a meter into the surface that is drawn.
    const boxes = high.data.boxes.slice(0, 2000);
    for (const b of boxes) for (const [x, z] of corners(b)) expect(Number.isFinite(high.surface.at(x, z))).toBe(true);
    const chunks = buildCity({ ...high.data, boxes, outlines: [], decks: [] }, high.surface, { sectors: 1, farFirst: false, deckReach: 0 });
    const c = chunks[0] as CityChunk;
    let floating = 0;
    for (let v = 0; v < c.positions.length / 4; v++) {
      const [x, y, z] = [c.positions[v * 4]! / 10, c.positions[v * 4 + 1]! / 10, c.positions[v * 4 + 2]! / 10];
      const above = y - high.surface.at(x, z);
      if (above > -0.3 && above < 1.5) floating++;
    }
    expect(floating).toBe(0);
  });

  it('stays inside its budget', () => {
    const limits = JSON.parse(readFileSync(join(root, 'tools/assets/budgets.json'), 'utf8')) as { limits: Record<string, { share: Record<QualityLevel, { backdrop: number }> }> };
    const share = (kind: string, q: QualityLevel) => limits.limits[kind]!.share[q].backdrop;
    for (const q of QUALITIES) {
      const { data, surface, field } = q === 'high' ? high : world(q);
      const level = LEVELS[q];
      const picture = (width: number, height: number) => new Texture({ width, height } as never);
      const ground = buildGround(data, surface, picture(level.map, level.map), { cell: level.cell, reach: level.reach, edge: level.edge, anisotropy: 1, lineReach: level.lines, shadows: false, panorama: true, uNight: { value: 0 }, viewport: { value: new Vector2(1920, 1080) } });
      const lines = ground.lines ? ground.lines.geometry.index!.count / 3 : 0;
      const city = buildCity(data, surface, { sectors: level.city, farFirst: false, deckReach: level.decks }).map((c) => ({ hull: c.hull, triangles: c.indices.length / 3 }));
      const trees = buildTrees(data.trees, surface, createTreeMaterial(picture(1024, 512), false, true), { sectors: level.trees, farFirst: false, rim: true }).map((t) => ({ hull: t.hull, triangles: t.count * 2 }));
      const hills = data.hills.indices.length / 3;
      const fixed = hills + ground.triangles + lines;
      const sum = (l: { triangles: number }[]) => l.reduce((s, c) => s + c.triangles, 0);
      const always = 2 + (lines ? 1 : 0) + 1; // hills, ground, lane lines, and the lamps at night

      // Everywhere a player can stand, on the ground and on a roof, looking all around.
      const camera = new PerspectiveCamera(65, 16 / 9, 0.1, 3000);
      const frustum = new Frustum();
      const worst = { triangles: 0, draws: 0, mean: 0 };
      let views = 0;
      for (let ix = 0; ix <= 4; ix++) {
        for (let iz = 0; iz <= 4; iz++) {
          const x = open.minX + 2 + ((open.maxX - open.minX - 4) * ix) / 4;
          const z = open.minZ + 2 + ((open.maxZ - open.minZ - 4) * iz) / 4;
          for (const up of [1.7, 46]) {
            for (let yaw = 0; yaw < 360; yaw += 15) {
              camera.position.set(x, field.heightAt(x, z) + up, z);
              camera.rotation.set(-0.05, (-yaw * Math.PI) / 180, 0, 'YXZ');
              camera.updateMatrixWorld();
              frustum.setFromProjectionMatrix(new Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
              const shown = [...city, ...trees].filter((c) => inView(c.hull, frustum));
              const triangles = fixed + sum(shown);
              worst.triangles = Math.max(worst.triangles, triangles);
              worst.draws = Math.max(worst.draws, always + shown.length);
              worst.mean += triangles;
              views++;
            }
          }
        }
      }
      worst.mean = Math.round(worst.mean / views);
      console.log(q, { hills, ground: ground.triangles, lines, city: sum(city), trees: sum(trees) }, 'all', fixed + sum(city) + sum(trees), 'in view', worst, 'share', share('triangles', q), share('drawCalls', q));
      expect(worst.triangles).toBeLessThanOrEqual(share('triangles', q));
      expect(worst.draws).toBeLessThanOrEqual(share('drawCalls', q));
      expect(fixed + sum(city) + sum(trees)).toBeLessThan(400_000);
      expect(always + city.length + trees.length).toBeLessThanOrEqual(25);
    }
  });
});
