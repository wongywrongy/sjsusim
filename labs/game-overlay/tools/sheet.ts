/** Contact sheets of candidate views, drawn in Node: gray shading, pen lines on top, and a plan of where they are. */
import sharp, { type OverlayOptions } from 'sharp';
import { PLATE } from '../core/pose';
import type { Picture, Stroke } from '../core/trace';
import type { World } from '../../../src/app/world';

export interface Cell {
  title: string;
  pic: Picture;
  strokes: Stroke[];
  /** Plate polygon in tangents, for shards. */
  clip?: number[][];
}

function shade(pic: Picture): Buffer {
  const out = Buffer.alloc(pic.width * pic.height * 3);
  for (let i = 0; i < pic.width * pic.height; i++) {
    const k = pic.kind[i]!;
    const nx = pic.data[i * 4]!;
    const ny = pic.data[i * 4 + 1]!;
    const nz = pic.data[i * 4 + 2]!;
    const fog = Math.exp(-pic.data[i * 4 + 3]! / 700);
    const l = k === 0 ? 0 : k === 1 ? 88 : 96 + 60 * Math.max(0, nx * 0.6 + ny * 0.5 + nz * 0.5);
    out[i * 3] = k === 0 ? 150 : l * fog + 150 * (1 - fog);
    out[i * 3 + 1] = k === 0 ? 178 : l * fog + 178 * (1 - fog);
    out[i * 3 + 2] = k === 0 ? 205 : l * 0.96 * fog + 205 * (1 - fog);
  }
  return out;
}

export async function sheet(file: string, cells: Cell[], cols = 3, w = 620): Promise<void> {
  const h = Math.round(w / 1.4);
  const rows = Math.ceil(cells.length / cols);
  const layers: OverlayOptions[] = [];
  const svg: string[] = [];
  for (let k = 0; k < cells.length; k++) {
    const c = cells[k]!;
    const x = (k % cols) * (w + 8);
    const y = Math.floor(k / cols) * (h + 26);
    layers.push({ input: await sharp(shade(c.pic), { raw: { width: c.pic.width, height: c.pic.height, channels: 3 } }).resize(w, h).png().toBuffer(), left: x, top: y });
    const P = (a: number, b: number) => `${(x + ((a / PLATE.tanX + 1) / 2) * w).toFixed(1)},${(y + ((1 - b / PLATE.tanY) / 2) * h).toFixed(1)}`;
    for (const s of c.strokes) {
      const pts: string[] = [];
      for (let i = 0; i < s.uv.length; i += 2) pts.push(P(s.uv[i]!, s.uv[i + 1]!));
      svg.push(`<polyline points="${pts.join(' ')}" fill="none" stroke="${s.kind === 'sky' ? '#fff3c4' : s.kind === 'outline' ? '#ffffff' : '#dfeaf5'}" stroke-width="${s.kind === 'sky' ? 2.4 : 1.5}"/>`);
    }
    if (c.clip) svg.push(`<polygon points="${c.clip.map(([a, b]) => P(a!, b!)).join(' ')}" fill="none" stroke="#f55" stroke-width="1.5"/>`);
    svg.push(`<text x="${x + 6}" y="${y + h + 18}" fill="#fff" font-family="sans-serif" font-size="14">${c.title.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</text>`);
  }
  const W = cols * (w + 8);
  const H = rows * (h + 26);
  layers.push({ input: Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">${svg.join('')}</svg>`), left: 0, top: 0 });
  await sharp({ create: { width: W, height: H, channels: 3, background: '#101418' } }).composite(layers).png().toFile(file);
}

export interface Mark {
  x: number;
  z: number;
  yaw?: number;
  label: string;
  color?: string;
}

export async function plan(file: string, world: World, marks: Mark[], box = { x0: -260, x1: 560, z0: -330, z1: 400 }, scale = 2, trails: { pts: [number, number][]; color: string }[] = []): Promise<void> {
  const W = Math.round((box.x1 - box.x0) * scale);
  const H = Math.round((box.z1 - box.z0) * scale);
  const X = (x: number) => ((x - box.x0) * scale).toFixed(1);
  const Z = (z: number) => ((z - box.z0) * scale).toFixed(1);
  const s: string[] = [`<rect width="${W}" height="${H}" fill="#17202a"/>`];
  for (const e of world.manifest.buildings) {
    for (const p of e.footprint) s.push(`<polygon points="${p.outer.map(([x, z]) => `${X(x)},${Z(z)}`).join(' ')}" fill="${e.campus ? '#5a7086' : '#33424f'}" stroke="#8aa" stroke-width="0.6"/>`);
    if (e.name && e.campus) s.push(`<text x="${X(e.anchor[0])}" y="${Z(e.anchor[2])}" fill="#dfe8f0" font-family="sans-serif" font-size="11" text-anchor="middle">${e.name.slice(0, 26).replace(/&/g, '&amp;')}</text>`);
  }
  for (const t of trails) s.push(`<polyline points="${t.pts.map(([x, z]) => `${X(x)},${Z(z)}`).join(' ')}" fill="none" stroke="${t.color}" stroke-width="1.6" opacity="0.8"/>`);
  for (const m of marks) {
    const c = m.color ?? '#ffcf5a';
    if (m.yaw !== undefined) {
      const l = 26;
      const a = (d: number) => `${X(m.x + l * Math.sin(m.yaw! + d))},${Z(m.z - l * Math.cos(m.yaw! + d))}`;
      s.push(`<polygon points="${X(m.x)},${Z(m.z)} ${a(-0.47)} ${a(0.47)}" fill="${c}" opacity="0.35"/>`);
    }
    s.push(`<circle cx="${X(m.x)}" cy="${Z(m.z)}" r="4" fill="${c}"/><text x="${X(m.x + 3)}" y="${Z(m.z - 3)}" fill="${c}" font-family="sans-serif" font-size="13" font-weight="bold">${m.label}</text>`);
  }
  await sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}">${s.join('')}</svg>`)).png().toFile(file);
}
