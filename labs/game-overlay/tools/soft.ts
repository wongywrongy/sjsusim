/**
 * The hidden camera without a GPU: draws the gray-box campus into the same kind of picture the game reads back from
 * the graphics card. Lets plates be chosen, scanned and played by bots in Node. It knows only the manifest's boxes, so
 * once hand-made models replace them the game's own drawings are richer than these.
 */
import { existsSync, readFileSync } from 'node:fs';
import { Heightfield } from '../../../src/app/heightfield';
import { MeshBuilder, entryVolumes, extrudePolygon } from '../../../src/app/extrude';
import { checkProps } from '../../../src/app/placements';
import { type World, buildWorld, checkManifest } from '../../../src/app/world';
import type { TerrainMeta } from '../../../shared/types';
import { EYE_HEIGHT, PLATE, type Pose, basis } from '../core/pose';
import type { Picture } from '../core/trace';

export function loadWorld(dir = 'public/data'): World {
  const { manifest } = checkManifest(JSON.parse(readFileSync(`${dir}/manifest.json`, 'utf8')));
  const meta = JSON.parse(readFileSync(`${dir}/terrain.json`, 'utf8')) as TerrainMeta;
  const bin = readFileSync(`${dir}/terrain.bin`);
  const props = existsSync(`${dir}/props.json`) ? checkProps(JSON.parse(readFileSync(`${dir}/props.json`, 'utf8'))).props : [];
  return buildWorld(manifest, Heightfield.fromFiles(meta, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer), props);
}

export interface Soup {
  pos: Float32Array;
  nor: Float32Array;
  idx: Uint32Array;
}

export function campusSoup(world: World, skip: (id: string) => boolean = () => false): Soup {
  const b = new MeshBuilder();
  for (const e of world.manifest.buildings) {
    if (skip(e.id)) continue;
    for (const v of entryVolumes(e)) extrudePolygon(b, v.polygon, v.y0, v.y1, [1, 1, 1], [1, 1, 1], v.floating);
  }
  return { pos: new Float32Array(b.positions), nor: new Float32Array(b.normals), idx: new Uint32Array(b.indices) };
}

/** Extra flat-shaded boxes, e.g. a stand-in for something the campus does not have yet. */
export function render(world: World, soup: Soup, pose: Pose, W = 900, opts: { tanX?: number; tanY?: number } = {}): Picture {
  const tanX = opts.tanX ?? PLATE.tanX;
  const tanY = opts.tanY ?? PLATE.tanY;
  const H = Math.round((W * tanY) / tanX);
  const data = new Float32Array(W * H * 4);
  const kind = new Uint8Array(W * H);
  const depth = new Float32Array(W * H).fill(Infinity);
  const eye = { x: pose.x, y: world.groundAt(pose.x, pose.z) + EYE_HEIGHT, z: pose.z };
  const { r, u, f } = basis(pose.yaw, pose.pitch);
  const near = 0.1;

  // Ground: march each ray to the height field (exact on the flat world, two refinements elsewhere).
  for (let y = 0; y < H; y++) {
    const b = tanY - ((y + 0.5) / H) * 2 * tanY;
    for (let x = 0; x < W; x++) {
      const a = ((x + 0.5) / W) * 2 * tanX - tanX;
      const dx = f[0] + a * r[0] + b * u[0];
      const dy = f[1] + a * r[1] + b * u[1];
      const dz = f[2] + a * r[2] + b * u[2];
      if (dy > -1e-4) continue;
      let t = -EYE_HEIGHT / dy;
      for (let k = 0; k < 4; k++) t = Math.max(near, (world.groundAt(eye.x + dx * t, eye.z + dz * t) - eye.y) / dy);
      if (t > 1500) continue;
      const i = y * W + x;
      depth[i] = t;
      kind[i] = 1;
      data[i * 4] = r[1];
      data[i * 4 + 1] = u[1];
      data[i * 4 + 2] = -f[1];
      data[i * 4 + 3] = t;
    }
  }

  const { pos, nor, idx } = soup;
  const vx = new Float64Array(9);
  const poly: number[][] = [];
  for (let t = 0; t < idx.length; t += 3) {
    const i0 = idx[t]!;
    const nx = nor[i0 * 3]!;
    const ny = nor[i0 * 3 + 1]!;
    const nz = nor[i0 * 3 + 2]!;
    const ex = pos[i0 * 3]! - eye.x;
    const ey = pos[i0 * 3 + 1]! - eye.y;
    const ez = pos[i0 * 3 + 2]! - eye.z;
    if (nx * ex + ny * ey + nz * ez >= 0) continue; // faces away
    let behind = 0;
    for (let k = 0; k < 3; k++) {
      const v = idx[t + k]! * 3;
      const X = pos[v]! - eye.x;
      const Y = pos[v + 1]! - eye.y;
      const Z = pos[v + 2]! - eye.z;
      vx[k * 3] = X * r[0] + Y * r[1] + Z * r[2];
      vx[k * 3 + 1] = X * u[0] + Y * u[1] + Z * u[2];
      const d = X * f[0] + Y * f[1] + Z * f[2];
      vx[k * 3 + 2] = d;
      if (d < near) behind++;
    }
    if (behind === 3) continue;
    poly.length = 0;
    for (let k = 0; k < 3; k++) {
      const a = [vx[k * 3]!, vx[k * 3 + 1]!, vx[k * 3 + 2]!];
      const m = ((k + 1) % 3) * 3;
      const b = [vx[m]!, vx[m + 1]!, vx[m + 2]!];
      if (a[2]! >= near) poly.push(a);
      if (a[2]! >= near !== b[2]! >= near) {
        const s = (near - a[2]!) / (b[2]! - a[2]!);
        poly.push([a[0]! + (b[0]! - a[0]!) * s, a[1]! + (b[1]! - a[1]!) * s, near]);
      }
    }
    const nvx = nx * r[0] + ny * r[1] + nz * r[2];
    const nvy = nx * u[0] + ny * u[1] + nz * u[2];
    const nvz = -(nx * f[0] + ny * f[1] + nz * f[2]);
    for (let k = 1; k + 1 < poly.length; k++) fill(poly[0]!, poly[k]!, poly[k + 1]!, nvx, nvy, nvz);
  }
  function fill(A: number[], B: number[], C: number[], n0: number, n1: number, n2: number) {
    const sx = (v: number[]) => ((v[0]! / v[2]! + tanX) / (2 * tanX)) * W - 0.5;
    const sy = (v: number[]) => ((tanY - v[1]! / v[2]!) / (2 * tanY)) * H - 0.5;
    const ax = sx(A);
    const ay = sy(A);
    const bx = sx(B);
    const by = sy(B);
    const cx = sx(C);
    const cy = sy(C);
    const area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    if (Math.abs(area) < 1e-9) return;
    const x0 = Math.max(0, Math.ceil(Math.min(ax, bx, cx)));
    const x1 = Math.min(W - 1, Math.floor(Math.max(ax, bx, cx)));
    const y0 = Math.max(0, Math.ceil(Math.min(ay, by, cy)));
    const y1 = Math.min(H - 1, Math.floor(Math.max(ay, by, cy)));
    const wa = 1 / A[2]!;
    const wb = 1 / B[2]!;
    const wc = 1 / C[2]!;
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const l1 = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / area;
        const l2 = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / area;
        const l0 = 1 - l1 - l2;
        if (l0 < 0 || l1 < 0 || l2 < 0) continue;
        const d = 1 / (l0 * wa + l1 * wb + l2 * wc);
        const i = y * W + x;
        if (d >= depth[i]!) continue;
        depth[i] = d;
        kind[i] = 2;
        data[i * 4] = n0;
        data[i * 4 + 1] = n1;
        data[i * 4 + 2] = n2;
        data[i * 4 + 3] = d;
      }
    }
  }
  return { width: W, height: H, data, kind, tanX, tanY, eye, yaw: pose.yaw, pitch: pose.pitch };
}
