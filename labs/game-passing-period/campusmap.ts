/**
 * The back of the schedule: a printed campus map with the building codes on it. Drawn from the same OpenStreetMap
 * footprints and paths as the world, turned so East San Fernando Street runs along the top, the way the campus prints
 * its own maps. It has no "you are here", and it never will.
 */
import type { AreaFeature, Manifest, PathFeature, Polygon, XZ } from '../../shared/types';
import { BUILDINGS, type Campus, GRID_TURN } from './campus';

const COS = Math.cos(GRID_TURN);
const SIN = Math.sin(GRID_TURN);
/** The four streets around campus with a little margin, in meters in the turned frame. */
const BOX = { minU: -212, minV: -214, maxU: 508, maxV: 402 };

const INK = '#23395b';
const PAPER = '#f3efe2';

export class CampusMap {
  readonly canvas = document.createElement('canvas');
  readonly width: number;
  readonly height: number;

  constructor(
    manifest: Manifest,
    campus: Campus,
    paths: PathFeature[],
    areas: AreaFeature[],
    /** Pixels per meter. */
    readonly scale = 2,
  ) {
    this.width = this.canvas.width = Math.round((BOX.maxU - BOX.minU) * scale);
    this.height = this.canvas.height = Math.round((BOX.maxV - BOX.minV) * scale);
    this.draw(manifest, campus, paths, areas);
  }

  /** World meters to map pixels. */
  to(x: number, z: number): [number, number] {
    return [(x * COS - z * SIN - BOX.minU) * this.scale, (x * SIN + z * COS - BOX.minV) * this.scale];
  }

  /** An SVG path for a route across the map. */
  path(line: XZ[]): string {
    return line.map(([x, z], i) => `${i ? 'L' : 'M'}${this.to(x, z).map((v) => v.toFixed(1)).join(' ')}`).join('');
  }

  private draw(manifest: Manifest, campus: Campus, paths: PathFeature[], areas: AreaFeature[]): void {
    const c = this.canvas.getContext('2d')!;
    const k = this.scale;
    c.fillStyle = PAPER;
    c.fillRect(0, 0, this.width, this.height);
    const trace = (poly: Polygon) => {
      c.beginPath();
      for (const ring of [poly.outer, ...(poly.holes ?? [])]) {
        ring.forEach(([x, z], i) => c[i ? 'lineTo' : 'moveTo'](...this.to(x, z)));
        c.closePath();
      }
    };
    const stroke = (line: XZ[], width: number, color: string) => {
      c.beginPath();
      line.forEach(([x, z], i) => c[i ? 'lineTo' : 'moveTo'](...this.to(x, z)));
      c.lineWidth = width * k;
      c.strokeStyle = color;
      c.stroke();
    };
    c.lineJoin = c.lineCap = 'round';

    for (const a of areas) {
      if (a.line || !['grass', 'garden', 'park'].includes(a.kind)) continue;
      trace(a.polygon);
      c.fillStyle = '#dbe5c9';
      c.fill('evenodd');
    }
    const road = new Set(['primary', 'secondary', 'tertiary', 'residential']);
    for (const p of paths) if (road.has(p.kind)) stroke(p.points, 11, '#d9d3c3');
    for (const p of paths) if (p.kind === 'pedestrian') stroke(p.points, 8, '#fffdf6');
    for (const p of paths) if (p.kind === 'footway' || p.kind === 'path') stroke(p.points, 2.2, '#fffdf6');

    const coded = new Set(BUILDINGS.map((b) => b.id));
    const classes = new Set(campus.buildings.filter((b) => b.doors.length).map((b) => b.id));
    for (const b of manifest.buildings) {
      if (!b.campus) continue;
      for (const poly of b.footprint) {
        trace(poly);
        c.fillStyle = classes.has(b.id) ? '#a9bdd3' : coded.has(b.id) ? '#ccd3da' : '#e2dfd4';
        c.fill('evenodd');
        c.lineWidth = (classes.has(b.id) ? 0.9 : 0.5) * k;
        c.strokeStyle = classes.has(b.id) ? INK : '#9aa3ad';
        c.stroke();
      }
    }

    c.textAlign = 'center';
    c.textBaseline = 'middle';
    for (const b of campus.buildings) {
      const [x, y] = this.to(b.x, b.z);
      const big = b.doors.length > 0;
      c.font = `${big ? 800 : 600} ${(big ? 17 : 12) * k}px "Arial Narrow", "Roboto Condensed", Arial, sans-serif`;
      c.lineWidth = 4 * k;
      c.strokeStyle = 'rgba(243, 239, 226, 0.85)';
      c.strokeText(b.code, x, y);
      c.fillStyle = big ? INK : '#6d7782';
      c.fillText(b.code, x, y);
    }

    // Street names, where they are on the ground: across for the streets along San Fernando, down for the numbered ones.
    c.fillStyle = '#837b69';
    c.font = `600 ${8.5 * k}px "Arial Narrow", "Roboto Condensed", Arial, sans-serif`;
    c.letterSpacing = `${1.6 * k}px`;
    const label = (text: string, u: number, v: number, down = false) => {
      c.save();
      c.translate((u - BOX.minU) * k, (v - BOX.minV) * k);
      if (down) c.rotate(-Math.PI / 2);
      c.fillText(text, 0, 0);
      c.restore();
    };
    label('E SAN FERNANDO ST', -60, -183);
    label('E SAN FERNANDO ST', 300, -183);
    label('E SAN SALVADOR ST', -60, 374);
    label('E SAN SALVADOR ST', 300, 374);
    label('S 4TH ST', -181, -60, true);
    label('S 4TH ST', -181, 250, true);
    label('S 10TH ST', 479, -60, true);
    label('S 10TH ST', 479, 250, true);
    label('PASEO DE SAN CARLOS', 10, 174);
    label('7TH ST PASEO', 157, 12, true);
    label('9TH ST PASEO', 372, 20, true);

    // Printed on office paper, folded in four.
    c.letterSpacing = '0px';
    const folds: [number, number, number, number][] = [
      [this.width / 2, 0, this.width / 2, this.height],
      [0, this.height / 2, this.width, this.height / 2],
    ];
    for (const [x0, y0, x1, y1] of folds) {
      const g = c.createLinearGradient(x0 - (x0 === x1 ? 9 : 0), y0 - (y0 === y1 ? 9 : 0), x0 + (x0 === x1 ? 9 : 0), y0 + (y0 === y1 ? 9 : 0));
      g.addColorStop(0, 'rgba(60, 50, 30, 0)');
      g.addColorStop(0.48, 'rgba(60, 50, 30, 0.13)');
      g.addColorStop(0.52, 'rgba(255, 255, 255, 0.35)');
      g.addColorStop(1, 'rgba(255, 255, 255, 0)');
      c.fillStyle = g;
      c.fillRect(x0 === x1 ? x0 - 9 : 0, y0 === y1 ? y0 - 9 : 0, x0 === x1 ? 18 : this.width, y0 === y1 ? 18 : this.height);
    }
  }
}
