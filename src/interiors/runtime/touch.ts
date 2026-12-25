/**
 * Where light gets in badly: a small map per floor height, seen from above. Red: how open the floor is there (darker
 * under furniture). Green: is there a floor of this height here at all, so that a tall room's walls get no dark line at
 * the height of a floor next door. Made from the building's data when it is loaded; some milliseconds, 1 to 2 MB.
 */
import { DataArrayTexture, LinearFilter, RGFormat, UnsignedByteType, type Vector4 } from 'three';
import { place } from '../frame';
import type { Space } from '../space';
import type { SurfaceData } from '../types';

const CELL = 0.2;
const REACH = 0.22;
const DARK = 0.5;

/** Up to four floor heights, by how much floor lies there; lowest first. */
function heightsOf(surfaces: SurfaceData[]): number[] {
  const list: { h: number; area: number }[] = [];
  for (const s of surfaces) {
    if (s.h === undefined || s.slope) continue;
    let area = 0;
    s.ring.forEach(([x, y], i) => {
      const [p, q] = s.ring[(i + 1) % s.ring.length]!;
      area += (x * q - p * y) / 2;
    });
    const same = list.find((o) => Math.abs(o.h - s.h!) < 0.3);
    if (same) same.area += Math.abs(area);
    else list.push({ h: s.h, area: Math.abs(area) });
  }
  return list.sort((a, b) => b.area - a.area).slice(0, 4).map((o) => o.h).sort((a, b) => a - b);
}

export function touchMap(space: Space, levels: Vector4, area: Vector4): DataArrayTexture {
  const { data, kit } = space;
  const heights = heightsOf(data.surfaces);
  levels.fromArray([0, 1, 2, 3].map((i) => heights[i] ?? 1e4));
  let u0 = Infinity;
  let v0 = Infinity;
  let u1 = -Infinity;
  let v1 = -Infinity;
  for (const s of data.surfaces) for (const [u, v] of s.ring) [u0, v0, u1, v1] = [Math.min(u0, u), Math.min(v0, v), Math.max(u1, u), Math.max(v1, v)];
  const w = Math.max(1, Math.min(2048, Math.ceil((u1 - u0) / CELL) + 2));
  const h = Math.max(1, Math.min(2048, Math.ceil((v1 - v0) / CELL) + 2));
  area.set(u0 - CELL, v0 - CELL, 1 / (w * CELL), 1 / (h * CELL));
  const layers = Math.max(1, heights.length);
  const px = new Uint8Array(w * h * layers * 2);
  for (let i = 0; i < px.length; i += 2) px[i] = 255;
  const layerOf = (y: number, slack: number) => heights.findIndex((o) => Math.abs(o - y) < slack);
  const cu = (i: number) => u0 - CELL + (i + 0.5) * CELL;
  const cv = (k: number) => v0 - CELL + (k + 0.5) * CELL;

  for (const s of data.surfaces) {
    const l = s.h === undefined ? -1 : layerOf(s.h, 0.3);
    if (l < 0) continue;
    // One scan line per row of cells; holes simply add crossings.
    for (let k = 0; k < h; k++) {
      const v = cv(k);
      const cross: number[] = [];
      for (const ring of [s.ring, ...(s.holes ?? [])])
        ring.forEach((a, i) => {
          const b = ring[(i + 1) % ring.length]!;
          if (a[1] > v !== b[1] > v) cross.push(((b[0] - a[0]) * (v - a[1])) / (b[1] - a[1]) + a[0]);
        });
      cross.sort((a, b) => a - b);
      for (let c = 0; c + 1 < cross.length; c += 2) {
        const from = Math.max(0, Math.ceil((cross[c]! - u0) / CELL + 0.5));
        const to = Math.min(w - 1, Math.floor((cross[c + 1]! - u0) / CELL + 0.5));
        for (let i = from; i <= to; i++) px[(l * h * w + k * w + i) * 2 + 1] = 255;
      }
    }
  }
  for (const [item, rows] of Object.entries(data.props)) {
    const solid = kit?.items[item]?.solid;
    if (!solid) continue;
    for (const [u, v, y, yaw] of rows) {
      const l = layerOf(y, 0.12);
      if (l < 0) continue;
      const a = (yaw * Math.PI) / 180;
      for (const [x0, y0, x1, y1] of solid) {
        const [mu, mv] = place(u, v, yaw, (x0 + x1) / 2, (y0 + y1) / 2);
        const [hx, hy] = [(x1 - x0) / 2, (y1 - y0) / 2];
        const r = Math.hypot(hx, hy) + REACH;
        for (let k = Math.max(0, Math.floor((mv - r - v0) / CELL)); k <= Math.min(h - 1, Math.ceil((mv + r - v0) / CELL) + 1); k++)
          for (let i = Math.max(0, Math.floor((mu - r - u0) / CELL)); i <= Math.min(w - 1, Math.ceil((mu + r - u0) / CELL) + 1); i++) {
            const [du, dv] = [cu(i) - mu, cv(k) - mv];
            const px_ = Math.abs(du * Math.cos(a) + dv * Math.sin(a)) - hx;
            const py = Math.abs(dv * Math.cos(a) - du * Math.sin(a)) - hy;
            const d = Math.hypot(Math.max(0, px_), Math.max(0, py));
            const open = 1 - DARK * Math.max(0, 1 - d / REACH);
            const at = (l * h * w + k * w + i) * 2;
            px[at] = Math.min(px[at]!, Math.round(open * 255));
          }
      }
    }
  }
  const t = new DataArrayTexture(px, w, h, layers);
  t.format = RGFormat;
  t.type = UnsignedByteType;
  t.minFilter = t.magFilter = LinearFilter;
  t.generateMipmaps = false;
  t.unpackAlignment = 1;
  t.needsUpdate = true;
  return t;
}
