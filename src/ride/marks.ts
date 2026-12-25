/**
 * What the bike does to the ground around it: a soft dark spot under the tires, so it never seems to float in the shade,
 * and at night the light of its lamp on the path ahead. Both are small sheets laid over the ground point by point.
 * The lamp is drawn, not a light source: a new three.js light would rebuild every shader in the game, and the light
 * track owns those. It does not reach walls.
 */
import { AdditiveBlending, BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, Group, Mesh, MeshBasicMaterial, Sphere, Vector3 } from 'three';
import type { BikePose } from './pose';
import { RIDE, type SurfaceId } from './tuning';

export interface GroundSample {
  y: number;
  surface: SurfaceId;
}
/** The ground as it is drawn. */
export type GroundLook = (x: number, z: number, out: GroundSample) => void;

/** Rough linear colors: how much of the lamp's light comes back. */
const COLOR: Record<SurfaceId, readonly [number, number, number]> = {
  concrete: [0.36, 0.35, 0.32],
  plates: [0.35, 0.34, 0.31],
  brick: [0.3, 0.18, 0.13],
  asphalt: [0.12, 0.12, 0.12],
  court: [0.2, 0.26, 0.2],
  steps: [0.36, 0.35, 0.32],
  soil: [0.2, 0.15, 0.1],
  grass: [0.08, 0.13, 0.04],
  mulch: [0.13, 0.09, 0.06],
  water: [0.03, 0.04, 0.05],
};

/** Lamp: height, tint, and light on the ground in the units of src/light (a path lamp gives 2.5 right under it). */
const LAMP = { up: 0.92, ahead: 0.95, tint: [1, 0.95, 0.86] as const, hot: 820, flood: 46 };
const DEG = Math.PI / 180;
const bell = (x: number, width: number) => Math.exp(-0.5 * (x / width) ** 2);

/** Light on flat ground `d` meters ahead of the lamp and `a` radians to the side. A flat beam with a clear upper edge. */
export function beam(d: number, a: number): number {
  const down = Math.atan2(LAMP.up, d) / DEG;
  const side = Math.abs(a) / DEG;
  const candela = LAMP.hot * bell(side, 10) * bell(down - 5.2, 2.6) + LAMP.flood * bell(side, 24) * bell(Math.max(0, down - 9), 13);
  return (candela * LAMP.up) / Math.hypot(LAMP.up, d) ** 3;
}

/** A sheet of rows x columns points that is laid over the ground anew every frame. */
class Sheet {
  readonly mesh: Mesh<BufferGeometry, MeshBasicMaterial>;
  private readonly position: BufferAttribute;
  readonly color: BufferAttribute;

  /** `points`: ahead and side of every point in meters, row by row. */
  constructor(
    private readonly points: readonly (readonly [number, number])[],
    columns: number,
    material: MeshBasicMaterial,
    name: string,
  ) {
    const geometry = new BufferGeometry();
    this.position = new BufferAttribute(new Float32Array(points.length * 3), 3).setUsage(DynamicDrawUsage);
    this.color = new BufferAttribute(new Float32Array(points.length * 4), 4).setUsage(DynamicDrawUsage);
    geometry.setAttribute('position', this.position);
    geometry.setAttribute('color', this.color);
    const index: number[] = [];
    for (let i = 0; i + columns < points.length; i++) if ((i + 1) % columns !== 0) index.push(i, i + columns + 1, i + columns, i, i + 1, i + columns + 1);
    geometry.setIndex(index);
    this.mesh = new Mesh(geometry, material);
    this.mesh.name = name;
    this.mesh.visible = false;
    const reach = Math.max(...points.map(([a, s]) => Math.hypot(a, s)));
    geometry.boundingSphere = new Sphere(new Vector3(), reach + 1);
  }

  /** Every point on the ground, seen from (x, y, z) along a heading. `each` may set its color. */
  lay(x: number, y: number, z: number, heading: number, lift: number, look: GroundLook, each?: (i: number, s: GroundSample) => void): void {
    const sin = Math.sin(heading);
    const cos = -Math.cos(heading);
    this.mesh.position.set(x, y, z);
    this.points.forEach(([ahead, side], i) => {
      const dx = sin * ahead - cos * side;
      const dz = cos * ahead + sin * side;
      look(x + dx, z + dz, sample);
      this.position.setXYZ(i, dx, sample.y - y + lift, dz);
      each?.(i, sample);
    });
    this.position.needsUpdate = true;
    if (each) this.color.needsUpdate = true;
  }
}

const sample: GroundSample = { y: 0, surface: 'concrete' };

const grid = (rows: readonly number[], columns: readonly number[]) => rows.flatMap((a) => columns.map((s): readonly [number, number] => [a, s]));

export class GroundMarks {
  readonly group = new Group();
  private readonly shade: Sheet;
  private readonly pool: Sheet;
  private readonly light: Float32Array;
  private readonly tint = new Color();

  constructor() {
    this.group.name = 'ride:marks';
    const L = RIDE.wheelbase;
    const flat = { vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 };

    // Shade: dark where the tires touch, faint under the frame, nothing at the rim.
    const rows = [-0.38, -0.24, -0.12, 0, 0.12, 0.24, L / 2, L - 0.24, L - 0.12, L, L + 0.12, L + 0.24, L + 0.38];
    const columns = [-0.28, -0.13, -0.05, 0, 0.05, 0.13, 0.28];
    const under = grid(rows, columns);
    this.shade = new Sheet(under, columns.length, new MeshBasicMaterial({ ...flat }), 'ride:shade');
    under.forEach(([a, s], i) => {
      const tires = Math.max(bell(a, 0.1), bell(a - L, 0.1)) * bell(s, 0.045) * 0.5;
      const frame = a > -0.3 && a < L + 0.3 && Math.abs(s) < 0.2 ? 0.13 * bell(s, 0.09) : 0;
      this.shade.color.setXYZW(i, 0, 0, 0, Math.min(0.55, tires + frame));
    });

    // Lamp: a fan, finer near the lamp where the light changes fastest.
    const reach = [0.7, 1.3, 2, 2.9, 4, 5.4, 7, 9, 11.5, 15, 20];
    const angles = [-38, -26, -17, -10, -4.5, 0, 4.5, 10, 17, 26, 38].map((a) => a * DEG);
    const fan = reach.flatMap((d) => angles.map((a): readonly [number, number] => [LAMP.ahead + d * Math.cos(a), d * Math.sin(a)]));
    this.pool = new Sheet(fan, angles.length, new MeshBasicMaterial({ ...flat, blending: AdditiveBlending, fog: false }), 'ride:lamp-light');
    const edge = (d: number, a: number) => (d === reach[reach.length - 1] || Math.abs(a) === angles[angles.length - 1] ? 0 : 1);
    this.light = new Float32Array(reach.flatMap((d) => angles.map((a) => (beam(d, a) * edge(d, a)) / Math.PI)));
    this.group.add(this.shade.mesh, this.pool.mesh);
  }

  /** `lamp`: 0 off .. 1 on. */
  draw(p: BikePose, lamp: number, look: GroundLook): void {
    const { x, z } = p;
    this.shade.mesh.visible = true;
    // Off the ground the spot fades: it is what the tires keep the sky from reaching.
    look(x, z, sample);
    this.shade.mesh.material.opacity = Math.max(0, 1 - (p.rearY - sample.y) / 0.25);
    this.shade.lay(x, p.rearY, z, p.heading, 0.006, look);

    this.pool.mesh.visible = lamp > 0.01;
    if (!this.pool.mesh.visible) return;
    const [r, g, b] = LAMP.tint;
    this.tint.setRGB(r * lamp, g * lamp, b * lamp);
    this.pool.lay(x, p.rearY, z, p.heading + p.steer * 0.8, 0.02, look, (i, s) => {
      const c = COLOR[s.surface];
      const k = this.light[i]!;
      this.pool.color.setXYZW(i, c[0] * k * this.tint.r, c[1] * k * this.tint.g, c[2] * k * this.tint.b, 1);
    });
  }

  hide(): void {
    this.shade.mesh.visible = this.pool.mesh.visible = false;
  }

  dispose(): void {
    this.group.removeFromParent();
    for (const s of [this.shade, this.pool]) {
      s.mesh.geometry.dispose();
      s.mesh.material.dispose();
    }
  }
}
