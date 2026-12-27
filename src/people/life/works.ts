/**
 * Roadworks: cones, barriers, plates, a hole, and signs of our own. All of it is one mesh with one drawn picture, so a site
 * costs one draw (and one more in the shadows). What stands where is in public/data/people/street.json; who works there, and
 * who watches, is a scene in characters.json at the same site.
 */
import { BufferGeometry, CanvasTexture, Float32BufferAttribute, Mesh, MeshStandardMaterial, SRGBColorSpace } from 'three';
import type { XZ } from '../../../shared/types';
import { type Site, markAt } from './cast';

export interface WorksItem {
  kind: 'cone' | 'barrier' | 'plate' | 'hole' | 'pile' | 'sign';
  at: [right: number, out: number];
  turn?: number;
  text?: string[];
  small?: string;
  /** Points to the right or to the left of who reads it. */
  arrow?: 1 | -1;
}
export interface WorksFile {
  site: Omit<Site, 'stuck'>;
  items: WorksItem[];
}

const SIZE = 1024, CELL = 256, FAR = 150;
/** The plain colours, in the last row of the picture. */
const PLAIN = ['#d9571e', '#ecebe4', '#3b3d40', '#6d6a63', '#8a8780', '#2a2622', '#7b6a55', '#c9b36a'] as const;
const [ORANGE, WHITE, RUBBER, STEEL, , DARK, EARTH] = [0, 1, 2, 3, 4, 5, 6];
const WIDE = { barrier: [0.95, 0.24], sign: [0.42, 0.32], pile: [0.85, 0.7], hole: [1.0, 1.3] } as const;

/** What one cannot walk through. Cones can be stepped between, plates can be walked on. */
export function worksRings(f: WorksFile): { id: string; ring: XZ[] }[] {
  return f.items.flatMap((i, n) => {
    const w = WIDE[i.kind as 'sign'];
    if (!w) return [];
    const [x, z, bearing] = markAt(f.site as Site, [i.at[0], i.at[1], i.turn ?? 0]);
    return [{ id: `works:${n}`, ring: ([[-1, -1], [1, -1], [1, 1], [-1, 1]] as const).map(([a, b]): XZ => markAt({ ...f.site, x, z, bearing } as Site, [a * w[0], b * w[1]]).slice(0, 2) as XZ) }];
  });
}

type P = readonly [right: number, up: number, out: number];

export class Roadworks {
  readonly mesh: Mesh<BufferGeometry, MeshStandardMaterial>;

  constructor(private readonly file: WorksFile, groundAt: (x: number, z: number) => number) {
    const pos: number[] = [], uv: number[] = [];
    const signs = file.items.filter((i) => i.kind === 'sign');
    for (const item of file.items) {
      const [x0, z0, bearing] = markAt(file.site as Site, [item.at[0], item.at[1], item.turn ?? 0]);
      const own = { ...file.site, x: x0, z: z0, bearing } as Site;
      const put = ([a, b, c]: P) => {
        const [x, z] = markAt(own, [a, c]);
        pos.push(x, groundAt(x, z) + b, z);
      };
      // Corners as seen from where it faces: down left, down right, up right, up left.
      const quad = (q: readonly [P, P, P, P], [u0, v0, u1, v1]: readonly [number, number, number, number]) => {
        for (const k of [0, 1, 2, 0, 2, 3]) {
          put(q[k]!);
          uv.push((k === 0 || k === 3 ? u0 : u1) / SIZE, 1 - (k < 2 ? v1 : v0) / SIZE);
        }
      };
      const flat = (k: number): [number, number, number, number] => [k * 64 + 24, SIZE - 40, k * 64 + 40, SIZE - 24];
      const box = (r: number, u: number, o: number, w: number, h: number, d: number, face: [number, number, number, number], rest = face) => {
        const [a, b, c, e, f, g] = [r - w / 2, r + w / 2, u, u + h, o - d / 2, o + d / 2];
        quad([[b, c, g], [a, c, g], [a, e, g], [b, e, g]], face);
        quad([[a, c, f], [b, c, f], [b, e, f], [a, e, f]], face);
        quad([[a, c, g], [a, c, f], [a, e, f], [a, e, g]], rest);
        quad([[b, c, f], [b, c, g], [b, e, g], [b, e, f]], rest);
        quad([[b, e, g], [a, e, g], [a, e, f], [b, e, f]], rest);
      };
      /** A ring of a cone: from one radius to another. */
      const round = (r0: number, r1: number, y0: number, y1: number, k: number, n = 10) => {
        for (let i = 0; i < n; i++) {
          const [a, b] = [(i / n) * Math.PI * 2, ((i + 1) / n) * Math.PI * 2];
          quad([[Math.cos(b) * r0, y0, Math.sin(b) * r0], [Math.cos(a) * r0, y0, Math.sin(a) * r0], [Math.cos(a) * r1, y1, Math.sin(a) * r1], [Math.cos(b) * r1, y1, Math.sin(b) * r1]], flat(k));
        }
      };
      const stripes: [number, number, number, number] = [CELL * 3 + 4, 4, CELL * 4 - 4, 60];
      if (item.kind === 'cone') {
        box(0, 0, 0, 0.36, 0.035, 0.36, flat(RUBBER!));
        round(0.135, 0.105, 0.035, 0.2, ORANGE!);
        round(0.105, 0.08, 0.2, 0.33, WHITE!);
        round(0.08, 0.062, 0.33, 0.43, ORANGE!);
        round(0.062, 0.046, 0.43, 0.52, WHITE!);
        round(0.046, 0.026, 0.52, 0.7, ORANGE!);
        round(0.026, 0.001, 0.7, 0.702, RUBBER!);
      } else if (item.kind === 'barrier') {
        for (const s of [-0.78, 0.78]) {
          box(s, 0, 0, 0.06, 0.05, 0.62, flat(STEEL!));
          box(s, 0.05, 0, 0.05, 1.05, 0.05, flat(WHITE!));
        }
        for (const u of [0.32, 0.6, 0.88]) box(0, u, 0, 1.9, 0.2, 0.035, stripes, flat(WHITE!));
      } else if (item.kind === 'plate') box(0, 0.004, 0, 2.1, 0.022, 1.7, flat(STEEL!));
      else if (item.kind === 'hole') {
        // Not deep: painted. A rim of broken asphalt round it.
        quad([[0.95, 0.012, 1.25], [-0.95, 0.012, 1.25], [-0.95, 0.012, -1.25], [0.95, 0.012, -1.25]], [CELL * 3 + 4, 68, CELL * 4 - 4, CELL * 1 + 60]);
      } else if (item.kind === 'pile') {
        const n = 9, high = 0.62;
        for (let i = 0; i < n; i++) {
          const at = (k: number, r: number, u: number): P => [Math.cos((k / n) * 6.2832) * r * (1.1 + 0.16 * Math.sin(k * 5.1)), u * (1 + 0.2 * Math.sin(k * 3.7)), Math.sin((k / n) * 6.2832) * r * 0.85];
          const j = (i + 1) % n;
          quad([at(j, 0.85, 0), at(i, 0.85, 0), at(i, 0.4, high * 0.7), at(j, 0.4, high * 0.7)], flat(EARTH!));
          quad([at(j, 0.4, high * 0.7), at(i, 0.4, high * 0.7), [0.04, high, 0], [0.04, high, 0]], flat(EARTH!));
        }
      } else {
        const n = signs.indexOf(item), [u, v] = [(n % 3) * CELL, Math.floor(n / 3) * CELL];
        // A folding stand, and the board on it. Its back is grey.
        const [w, low, high] = [0.6, 0.42, 1.62];
        for (const s of [-0.45, 0.45]) {
          box(s, 0, 0.16, 0.045, 0.045, 0.5, flat(STEEL!));
          box(s, 0.03, 0, 0.04, 0.6, 0.04, flat(STEEL!));
        }
        quad([[w, low, 0.03], [-w, low, 0.03], [-w, high, -0.02], [w, high, -0.02]], [u + 2, v + 2, u + CELL - 2, v + CELL - 2]);
        quad([[-w, low, 0.02], [w, low, 0.02], [w, high, -0.03], [-w, high, -0.03]], flat(4));
        box(0, low - 0.04, 0.02, 1.2, 0.04, 0.05, flat(DARK!));
      }
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
    g.computeVertexNormals();
    g.computeBoundingSphere();
    const map = new CanvasTexture(this.draw(signs));
    map.colorSpace = SRGBColorSpace;
    map.anisotropy = 4;
    this.mesh = new Mesh(g, new MeshStandardMaterial({ map, roughness: 0.86, metalness: 0 }));
    this.mesh.name = 'people:works';
    this.mesh.castShadow = this.mesh.receiveShadow = true;
    this.mesh.matrixAutoUpdate = false;
  }

  private draw(signs: readonly WorksItem[]): HTMLCanvasElement {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = SIZE;
    const c = canvas.getContext('2d')!;
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    signs.forEach((s, i) => {
      const [x, y] = [(i % 3) * CELL, Math.floor(i / 3) * CELL];
      c.fillStyle = '#e8741d';
      c.fillRect(x, y, CELL, CELL);
      c.strokeStyle = c.fillStyle = '#17150f';
      c.lineWidth = 5;
      c.strokeRect(x + 11, y + 11, CELL - 22, CELL - 22);
      const lines = s.text ?? [];
      const fit = (text: string, weight: number, size: number, at: number) => {
        do c.font = `${weight} ${size}px Barlow, "Segoe UI", sans-serif`;
        while (c.measureText(text).width > CELL - 44 && (size -= 1) > 11);
        c.fillText(text, x + CELL / 2, y + at);
      };
      const top = s.arrow ? 74 : 128 - (lines.length - 1) * 26 - (s.small ? 20 : 0);
      lines.forEach((t, k) => fit(t, 800, 54, top + k * 52));
      if (s.small) fit(s.small, 600, 25, top + lines.length * 52 + 4);
      if (s.arrow) {
        c.save();
        c.translate(x + CELL / 2, y + 166);
        c.scale(s.arrow, 1);
        c.beginPath();
        for (const [a, b] of [[-80, -14], [18, -14], [18, -44], [84, 0], [18, 44], [18, 14], [-80, 14]] as const) c.lineTo(a, b);
        c.fill();
        c.restore();
      }
    });
    // Slanted stripes.
    c.save();
    c.beginPath();
    c.rect(CELL * 3, 0, CELL, 64);
    c.clip();
    c.fillStyle = '#ecebe4';
    c.fillRect(CELL * 3, 0, CELL, 64);
    c.fillStyle = '#d9571e';
    for (let k = -2; k < 8; k++) {
      c.beginPath();
      for (const [a, b] of [[0, 64], [28, 64], [60, 0], [32, 0]] as const) c.lineTo(CELL * 3 + k * 56 + a, b);
      c.fill();
    }
    c.restore();
    // The hole, from above: dark, with a ragged edge and a pipe nobody has seen before.
    const [hx, hy] = [CELL * 3, 64];
    c.fillStyle = '#4b4843';
    c.fillRect(hx, hy, CELL, CELL);
    c.fillStyle = '#17130f';
    c.beginPath();
    for (let k = 0; k < 40; k++) {
      const a = (k / 40) * Math.PI * 2, wob = 1 + 0.05 * Math.sin(k * 7.3) + 0.04 * Math.cos(k * 3.1);
      const sq = 1 / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a)));
      c.lineTo(hx + CELL / 2 + Math.cos(a) * 104 * wob * Math.min(sq, 1.18), hy + CELL / 2 + Math.sin(a) * 104 * wob * Math.min(sq, 1.18));
    }
    c.fill();
    c.strokeStyle = '#5b4632';
    c.lineWidth = 9;
    c.stroke();
    c.strokeStyle = '#46586a';
    c.lineWidth = 20;
    c.beginPath();
    c.moveTo(hx + 40, hy + 96);
    c.lineTo(hx + 216, hy + 158);
    c.stroke();
    PLAIN.forEach((color, k) => {
      c.fillStyle = color;
      c.fillRect(k * 64, SIZE - 64, 64, 64);
    });
    return canvas;
  }

  update(eye: { x: number; z: number }): void {
    this.mesh.visible = Math.hypot(this.file.site.x - eye.x, this.file.site.z - eye.z) < FAR;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.map!.dispose();
    this.mesh.material.dispose();
  }
}
