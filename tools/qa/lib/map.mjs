// Top-down map pictures of the shipped data, with overlays. Used to place viewpoints and to show where a check failed.
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import sharp from 'sharp';

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const AREA = { grass: '#cfe6bd', garden: '#c2e0ae', pitch: '#b5dcb0', pool: '#a9d8f2', fountain: '#7cc4ee', parking: '#e3e3e8', pedestrian: '#f4ead2', outdoor_seating: '#f4ead2' };

/**
 * box: [minX, minZ, maxX, maxZ] in meters. overlays: SVG strings built with the helpers on the returned `m`:
 *   drawMap(world, box, out, (m) => [m.dot(x, z, 'red', 'label'), m.line([[x, z], ...], 'blue'), m.cone(x, z, yaw, fov, r)])
 */
export async function drawMap(data, box, out, overlays = () => [], { width = 1600, labels = true } = {}) {
  const [x0, z0, x1, z1] = box;
  const k = width / (x1 - x0);
  const height = Math.round((z1 - z0) * k);
  const X = (x) => ((x - x0) * k).toFixed(1);
  const Z = (z) => ((z - z0) * k).toFixed(1);
  const ring = (r) => `M${r.map((p) => `${X(p[0])},${Z(p[1])}`).join('L')}Z`;
  const poly = (p, style) => `<path d="${ring(p.outer)}${(p.holes ?? []).map(ring).join('')}" fill-rule="evenodd" ${style}/>`;
  const line = (pts, color, w = 1.5, extra = '') => `<polyline points="${pts.map((p) => `${X(p[0])},${Z(p[1])}`).join(' ')}" fill="none" stroke="${color}" stroke-width="${w}" ${extra}/>`;
  const text = (x, z, s, color = '#222', size = 13, anchor = 'middle') => `<text x="${X(x)}" y="${Z(z)}" font-size="${size}" fill="${color}" text-anchor="${anchor}" stroke="#fff" stroke-width="3" paint-order="stroke">${esc(s)}</text>`;
  const m = {
    k, line, text,
    poly: (p, color, fill = 'none', w = 2) => poly(p, `fill="${fill}" stroke="${color}" stroke-width="${w}"`),
    dot: (x, z, color = 'red', label = '', r = 5) => `<circle cx="${X(x)}" cy="${Z(z)}" r="${r}" fill="${color}" stroke="#fff"/>${label ? text(x, z - (r + 5) / k, label, color, 14) : ''}`,
    cone: (x, z, yaw, fov, r, color = '#d11') => {
      const a = ((yaw - fov / 2) * Math.PI) / 180;
      const b = ((yaw + fov / 2) * Math.PI) / 180;
      return `<path d="M${X(x)},${Z(z)}L${X(x + Math.sin(a) * r)},${Z(z - Math.cos(a) * r)}A${r * k},${r * k} 0 0 1 ${X(x + Math.sin(b) * r)},${Z(z - Math.cos(b) * r)}Z" fill="${color}" fill-opacity="0.18" stroke="${color}"/>`;
    },
  };
  const hit = (pts) => pts.some((p) => p[0] > x0 && p[0] < x1 && p[1] > z0 && p[1] < z1);
  const svg = [];
  for (const a of data.areas) if (AREA[a.kind] && !a.line && hit(a.polygon.outer)) svg.push(poly(a.polygon, `fill="${AREA[a.kind]}"`));
  for (const p of data.paths) if (hit(p.points)) svg.push(line(p.points, /footway|pedestrian|path|cycleway|steps/.test(p.kind) ? '#d9c9a3' : '#c9ccd2', Math.max(1, p.width * k), 'stroke-linejoin="round" stroke-opacity="0.8"'));
  for (const a of data.areas) if (a.line && hit(a.polygon.outer)) svg.push(line(a.polygon.outer, '#a0522d', 1));
  for (const b of data.manifest.buildings) if (b.footprint.some((p) => hit(p.outer))) for (const p of b.footprint) svg.push(poly(p, `fill="${b.collision.type === 'none' ? '#f0e0ff' : b.tier === 'landmark' ? '#e2b36b' : b.campus ? '#b9bfc9' : '#d8dade'}" stroke="#555" stroke-width="1"`));
  if (labels) for (const b of data.manifest.buildings) if (b.name && b.anchor[0] > x0 && b.anchor[0] < x1 && b.anchor[2] > z0 && b.anchor[2] < z1) svg.push(text(b.anchor[0], b.anchor[2], b.name, '#222', 12));
  svg.push(...overlays(m));
  const step = [5, 10, 20, 50, 100, 200].find((s) => s * k > 70) ?? 500;
  for (let x = Math.ceil(x0 / step) * step; x < x1; x += step) svg.push(`<line x1="${X(x)}" x2="${X(x)}" y1="0" y2="${height}" stroke="#000" stroke-opacity="0.08"/>${text(x, z0 + 14 / k, x, '#888', 11)}`);
  for (let z = Math.ceil(z0 / step) * step; z < z1; z += step) svg.push(`<line y1="${Z(z)}" y2="${Z(z)}" x1="0" x2="${width}" stroke="#000" stroke-opacity="0.08"/>${text(x0 + 4 / k, z, z, '#888', 11, 'start')}`);
  mkdirSync(dirname(out), { recursive: true });
  const img = sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" font-family="Segoe UI, Arial, sans-serif"><rect width="100%" height="100%" fill="#f7f7f5"/>${svg.join('')}</svg>`), { limitInputPixels: false });
  await (/\.png$/i.test(out) ? img.png() : img.flatten().jpeg({ quality: 88 })).toFile(out);
  return out;
}
