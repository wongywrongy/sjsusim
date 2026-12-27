/**
 * Club tables outdoors: a folding table with a printed cloth, flyers and a jar of sweets. All of them are one mesh with one
 * drawn picture for the cloths, so the whole row costs one draw (and one more in the shadows). Which clubs, where and when
 * is in public/data/people/characters.json. Our own clubs, every one of them.
 */
import { BufferGeometry, CanvasTexture, Float32BufferAttribute, Mesh, MeshStandardMaterial, SRGBColorSpace } from 'three';
import type { XZ } from '../../../shared/types';
import { type CharacterFile, markAt } from './cast';

export interface ClubFile {
  hours: [number, number];
  tables: { site: string; name: string; line: string; cloth: string; ink: string }[];
}

const SIZE = 1024, CELL = [512, 200] as const, SWATCH = 64, ROW = 832;
/** Metres: length, depth, height of a table, and how far away it is still drawn. */
const LONG = 1.84, DEEP = 0.78, HIGH = 0.74, FAR = 130;
const PLAIN = ['#ece8df', '#d8c14a', '#7fb0c9', '#d98a6a', '#8fb27a', '#b9a0cf', '#4a4d52', '#c7cbd0'];

/** Outlines on the ground, for collision. */
export function clubRings(f: CharacterFile, clubs: ClubFile): { id: string; ring: XZ[] }[] {
  return clubs.tables.map((t) => ({
    id: `club:${t.site}`,
    ring: ([[-1, -1], [1, -1], [1, 1], [-1, 1]] as const).map(([a, b]): XZ => markAt(f.sites[t.site]!, [(a * LONG) / 2, (b * DEEP) / 2]).slice(0, 2) as XZ),
  }));
}

export class ClubTables {
  readonly mesh: Mesh<BufferGeometry, MeshStandardMaterial>;
  private readonly middle = [0, 0];
  /** Set up just now. */
  open = true;
  readonly ids: string[];

  constructor(file: CharacterFile, private readonly clubs: ClubFile, groundAt: (x: number, z: number) => number) {
    this.ids = clubs.tables.map((t) => `club:${t.site}`);
    const pos: number[] = [], uv: number[] = [];
    clubs.tables.forEach((t, i) => {
      const s = file.sites[t.site]!;
      const y = groundAt(s.x, s.z);
      this.middle[0]! += s.x / clubs.tables.length;
      this.middle[1]! += s.z / clubs.tables.length;
      type P = readonly [right: number, up: number, out: number];
      const put = ([a, b, c]: P) => {
        const [x, z] = markAt(s, [a, c]);
        pos.push(x, y + b, z);
      };
      // Corners as one sees them from the front: down left, down right, up right, up left.
      const quad = (q: readonly [P, P, P, P], [u0, v0, u1, v1]: readonly [number, number, number, number]) => {
        for (const k of [0, 1, 2, 0, 2, 3]) {
          put(q[k]!);
          uv.push((k === 0 || k === 3 ? u0 : u1) / SIZE, 1 - (k < 2 ? v1 : v0) / SIZE);
        }
      };
      const flat = (k: number): [number, number, number, number] => [k * SWATCH + 24, ROW + 24, k * SWATCH + 40, ROW + 40];
      const box = (r: number, u: number, o: number, w: number, h: number, d: number, color: number) => {
        const [a, b, c, e, f, g] = [r - w / 2, r + w / 2, u, u + h, o - d / 2, o + d / 2], k = flat(color);
        quad([[b, c, g], [a, c, g], [a, e, g], [b, e, g]], k);
        quad([[a, c, f], [b, c, f], [b, e, f], [a, e, f]], k);
        quad([[a, c, g], [a, c, f], [a, e, f], [a, e, g]], k);
        quad([[b, c, f], [b, c, g], [b, e, g], [b, e, f]], k);
        quad([[b, e, g], [a, e, g], [a, e, f], [b, e, f]], k);
      };
      const cloth = flat(PLAIN.length + (i % 8));
      const [w, d] = [LONG / 2, DEEP / 2], low = 0.05, side = 0.34, flare = 0.03;
      // Seen from the front, right and left change places.
      quad([[w, low, d + flare], [-w, low, d + flare], [-w, HIGH, d], [w, HIGH, d]], [(i % 2) * CELL[0], Math.floor(i / 2) * CELL[1], ((i % 2) + 1) * CELL[0], (Math.floor(i / 2) + 1) * CELL[1]]);
      quad([[w, HIGH, d], [-w, HIGH, d], [-w, HIGH, -d], [w, HIGH, -d]], cloth);
      quad([[-w, side, d + flare], [-w, side, -d], [-w, HIGH, -d], [-w, HIGH, d]], cloth);
      quad([[w, side, -d], [w, side, d + flare], [w, HIGH, d], [w, HIGH, -d]], cloth);
      quad([[-w, side, -d - flare], [w, side, -d - flare], [w, HIGH, -d], [-w, HIGH, -d]], cloth);
      for (const a of [-0.82, 0.82]) for (const c of [-0.3, 0.3]) box(a, 0, c, 0.03, side + 0.05, 0.03, 6);
      // Flyers in two piles, a clipboard, a jar, a box of something free.
      box(-0.5 + 0.1 * (i % 3), HIGH, 0.12, 0.15, 0.03, 0.21, i % 6);
      box(-0.28 + 0.1 * (i % 3), HIGH, 0.1, 0.15, 0.018, 0.21, (i + 2) % 6);
      box(0.15, HIGH, 0.14, 0.23, 0.012, 0.32, 6);
      box(0.15, HIGH + 0.012, 0.13, 0.2, 0.003, 0.27, 0);
      box(0.5, HIGH, 0.05, 0.12, 0.13, 0.12, 7);
      box(0.5, HIGH + 0.13, 0.05, 0.1, 0.025, 0.1, (i + 3) % 6);
      if (i % 2) box(0.72, HIGH, -0.1, 0.28, 0.16, 0.24, 3);
    });
    const g = new BufferGeometry();
    g.setAttribute('position', new Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
    g.computeVertexNormals();
    g.computeBoundingSphere();
    const map = new CanvasTexture(this.draw());
    map.colorSpace = SRGBColorSpace;
    map.anisotropy = 4;
    this.mesh = new Mesh(g, new MeshStandardMaterial({ map, roughness: 0.92, metalness: 0 }));
    this.mesh.name = 'people:clubs';
    this.mesh.castShadow = this.mesh.receiveShadow = true;
    this.mesh.matrixAutoUpdate = false;
  }

  private draw(): HTMLCanvasElement {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = SIZE;
    const c = canvas.getContext('2d')!;
    c.fillStyle = '#ece8df';
    c.fillRect(0, 0, SIZE, SIZE);
    c.textAlign = 'center';
    c.textBaseline = 'alphabetic';
    this.clubs.tables.forEach((t, i) => {
      const [x, y] = [(i % 2) * CELL[0], Math.floor(i / 2) * CELL[1]];
      c.fillStyle = t.cloth;
      c.fillRect(x, y, ...CELL);
      // Folds of a cloth that was in a bag all week.
      for (let k = 1; k < 4; k++) {
        c.fillStyle = k % 2 ? 'rgba(255,255,255,0.07)' : 'rgba(0,0,0,0.08)';
        c.fillRect(x + (CELL[0] * k) / 4, y, 3, CELL[1]);
      }
      c.fillStyle = 'rgba(0,0,0,0.1)';
      c.fillRect(x, y + CELL[1] - 18, CELL[0], 18);
      const fit = (text: string, weight: number, size: number, base: number) => {
        do c.font = `${weight} ${size}px Barlow, "Segoe UI", sans-serif`;
        while (c.measureText(text).width > CELL[0] - 60 && (size -= 2) > 14);
        c.fillText(text, x + CELL[0] / 2, y + base);
      };
      c.fillStyle = t.ink;
      fit(t.name, 800, 62, 92);
      c.fillRect(x + CELL[0] / 2 - 40, y + 108, 80, 4);
      fit(t.line, 600, 32, 150);
    });
    [...PLAIN, ...this.clubs.tables.map((t) => t.cloth)].forEach((color, k) => {
      c.fillStyle = color;
      c.fillRect(k * SWATCH, ROW, SWATCH, SWATCH);
    });
    return canvas;
  }

  /** `now`: seconds of the day. */
  update(now: number, eye: { x: number; z: number }): void {
    const { hours } = this.clubs;
    this.open = now > hours[0] * 3600 && now < hours[1] * 3600;
    this.mesh.visible = this.open && Math.hypot(this.middle[0]! - eye.x, this.middle[1]! - eye.z) < FAR;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.map!.dispose();
    this.mesh.material.dispose();
  }
}
