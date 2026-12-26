/** Small things people carry and put down: trays, cups, bags, laptops, phones. One simple shape each, drawn once per kind. */
import {
  BoxGeometry, type BufferGeometry, CanvasTexture, CircleGeometry, Color, CylinderGeometry, DynamicDrawUsage, Float32BufferAttribute, Group, InstancedBufferAttribute, InstancedMesh, type Matrix4, MeshBasicMaterial, MeshStandardMaterial,
} from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { type RoomLight, lightRooms } from '../room-light';

/** White takes the colour of the one thing; everything else stays as it is. */
function part(g: BufferGeometry, color: number, x: number, y: number, z: number, tilt = 0, turn = 0): BufferGeometry {
  g = g.index ? g.toNonIndexed() : g;
  g.deleteAttribute('uv');
  if (tilt) g.rotateX(tilt);
  if (turn) g.rotateY(turn);
  g.translate(x, y, z);
  const c = new Color(color), n = g.getAttribute('position').count;
  const a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) a.set([c.r, c.g, c.b], i * 3);
  g.setAttribute('color', new Float32BufferAttribute(a, 3));
  return g;
}
const box = (w: number, h: number, d: number) => new BoxGeometry(w, h, d);

/** Origin: on what it stands on, in the middle; for things in a hand: where the hand holds them. */
const SHAPES: Record<string, () => BufferGeometry[]> = {
  tray: () => [
    part(box(0.42, 0.008, 0.3), 0x3a3230, 0, 0.004, 0),
    part(box(0.42, 0.014, 0.012), 0x463c39, 0, 0.011, 0.15), part(box(0.42, 0.014, 0.012), 0x463c39, 0, 0.011, -0.15),
    part(box(0.012, 0.014, 0.3), 0x463c39, 0.21, 0.011, 0), part(box(0.012, 0.014, 0.3), 0x463c39, -0.21, 0.011, 0),
    part(box(0.24, 0.002, 0.2), 0xd8cfb8, -0.04, 0.01, 0, 0, 0.12),
    part(new CylinderGeometry(0.078, 0.055, 0.05, 10), 0xffffff, -0.06, 0.034, 0.01),
    part(new CylinderGeometry(0.07, 0.07, 0.012, 10), 0xb06a2c, -0.06, 0.057, 0.01),
    part(box(0.05, 0.018, 0.04), 0x5c7f33, -0.075, 0.066, 0.02, 0.2, 0.5),
    part(new CylinderGeometry(0.041, 0.032, 0.125, 9), 0xffffff, 0.13, 0.07, 0.07),
    part(new CylinderGeometry(0.043, 0.043, 0.008, 9), 0xe8e6e0, 0.13, 0.136, 0.07),
  ],
  cup: () => [part(new CylinderGeometry(0.043, 0.032, 0.13, 9), 0xffffff, 0, 0.065, 0), part(new CylinderGeometry(0.045, 0.045, 0.012, 9), 0x2c2826, 0, 0.134, 0), part(new CylinderGeometry(0.0435, 0.039, 0.045, 9), 0x8a6b49, 0, 0.07, 0)],
  bag: () => [part(box(0.17, 0.21, 0.1), 0xffffff, 0, 0.125, 0), part(box(0.171, 0.02, 0.101), 0xcfc6b8, 0, 0.222, 0), part(box(0.05, 0.05, 0.006), 0xa8977c, 0, 0.255, 0.035), part(box(0.05, 0.05, 0.006), 0xa8977c, 0, 0.255, -0.035)],
  laptop: () => [part(box(0.31, 0.014, 0.215), 0xffffff, 0, 0.007, 0), part(box(0.27, 0.002, 0.1), 0x23262a, 0, 0.0155, 0.025), part(box(0.31, 0.205, 0.008), 0xffffff, 0, 0.108, 0.142, 0.32), part(box(0.29, 0.18, 0.002), 0x6f8fb0, 0, 0.11, 0.1365, 0.32)],
  laptop_shut: () => [part(box(0.018, 0.215, 0.31), 0xffffff, 0, 0, 0)],
  phone: () => [part(box(0.15, 0.009, 0.072), 0x17191c, 0, 0, 0), part(box(0.14, 0.002, 0.064), 0x9fb6cc, 0, 0.0055, 0)],
  // Set down on its bottom, straps to the back (-z).
  pack: () => [
    part(new RoundedBoxGeometry(0.29, 0.42, 0.15, 1, 0.045), 0xffffff, 0, 0.21, 0), part(box(0.21, 0.17, 0.045), 0xe2e2e2, 0, 0.13, 0.085),
    part(box(0.24, 0.006, 0.012), 0x3a3a3a, 0, 0.335, 0.076), part(box(0.05, 0.32, 0.014), 0x5a5a5a, 0.085, 0.21, -0.08), part(box(0.05, 0.32, 0.014), 0x5a5a5a, -0.085, 0.21, -0.08), part(box(0.07, 0.035, 0.01), 0x5a5a5a, 0, 0.43, -0.03),
  ],
  bite: () => [part(new CylinderGeometry(0.03, 0.026, 0.1, 7), 0xcfa267, 0, 0, 0, Math.PI / 2), part(new CylinderGeometry(0.031, 0.03, 0.045, 7), 0xe9e6dc, 0, 0, -0.03, Math.PI / 2)],
};
const COLORS: Record<string, number[]> = {
  tray: [0xf1ede2, 0xd8c4a0, 0xe9e9e4, 0xc9d4cc, 0xe0b49c], cup: [0xf4f1ea, 0xf4f1ea, 0xd98f78, 0xa9c0b8], bag: [0x94744f, 0x94744f, 0xc9c0b0],
  laptop: [0xc9cbcc, 0x5b6064, 0xd9c3ae, 0x9aa0a5], laptop_shut: [0xc9cbcc, 0x5b6064, 0xd9c3ae, 0x9aa0a5],
};

export class Things {
  readonly group = new Group();
  readonly drawn = { calls: 0, triangles: 0 };
  private readonly kinds = new Map<string, { mesh: InstancedMesh; zone: InstancedBufferAttribute; colors: Color[]; n: number }>();
  private readonly floor: InstancedMesh;
  private readonly spots = { n: 0 };

  constructor(rooms: RoomLight, private readonly most: number) {
    const material = new MeshStandardMaterial({ vertexColors: true, roughness: 0.6, color: new Color(0.62, 0.62, 0.62) });
    material.name = 'people:things';
    material.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace('void main() {', 'attribute float zone;\nvoid main() {');
      lightRooms(s, rooms, 'zone');
    };
    material.customProgramCacheKey = () => 'people-things';
    for (const [kind, make] of Object.entries(SHAPES)) {
      const g = mergeGeometries(make())!;
      const zone = new InstancedBufferAttribute(new Float32Array(most), 1).setUsage(DynamicDrawUsage);
      g.setAttribute('zone', zone);
      const mesh = new InstancedMesh(g, material, most);
      mesh.name = `people:${kind}`;
      mesh.instanceMatrix.setUsage(DynamicDrawUsage);
      mesh.setColorAt(0, new Color(1, 1, 1));
      mesh.instanceColor!.setUsage(DynamicDrawUsage);
      mesh.frustumCulled = false;
      mesh.count = 0;
      mesh.visible = false;
      this.group.add(mesh);
      this.kinds.set(kind, { mesh, zone, colors: (COLORS[kind] ?? [0xffffff]).map((c) => new Color(c)), n: 0 });
    }
    // A soft dark spot where somebody meets the floor.
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const x = c.getContext('2d')!;
    const r = x.createRadialGradient(32, 32, 2, 32, 32, 31);
    r.addColorStop(0, 'rgba(0,0,0,0.92)');
    r.addColorStop(0.35, 'rgba(0,0,0,0.62)');
    r.addColorStop(0.65, 'rgba(0,0,0,0.2)');
    r.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = r;
    x.fillRect(0, 0, 64, 64);
    const g = new CircleGeometry(0.42, 12).rotateX(-Math.PI / 2);
    this.floor = new InstancedMesh(g, new MeshBasicMaterial({ map: new CanvasTexture(c), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8, toneMapped: false, fog: false }), most);
    this.floor.name = 'people:floor-shade';
    this.floor.frustumCulled = false;
    this.floor.instanceMatrix.setUsage(DynamicDrawUsage);
    this.floor.renderOrder = 1;
    this.group.add(this.floor);
    this.group.name = 'people:things';
  }

  begin(): void {
    for (const k of this.kinds.values()) k.n = 0;
    this.spots.n = 0;
  }
  /** `color`: its own, not one of the usual ones. */
  add(kind: string, m: Matrix4, zone: number, who: number, color?: Color): void {
    const k = this.kinds.get(kind);
    if (!k || k.n >= this.most) return;
    k.mesh.setMatrixAt(k.n, m);
    k.mesh.setColorAt(k.n, color ?? k.colors[who % k.colors.length]!);
    k.zone.array[k.n++] = zone;
  }
  shade(m: Matrix4): void {
    if (this.spots.n < this.most) this.floor.setMatrixAt(this.spots.n++, m);
  }
  end(): void {
    const { drawn } = this;
    drawn.calls = drawn.triangles = 0;
    const show = (mesh: InstancedMesh, n: number) => {
      mesh.count = n;
      mesh.visible = n > 0;
      if (!n) return;
      mesh.instanceMatrix.clearUpdateRanges();
      mesh.instanceMatrix.addUpdateRange(0, n * 16);
      mesh.instanceMatrix.needsUpdate = true;
      drawn.calls++;
      drawn.triangles += (n * (mesh.geometry.index?.count ?? mesh.geometry.getAttribute('position').count)) / 3;
    };
    for (const k of this.kinds.values()) {
      show(k.mesh, k.n);
      if (!k.n) continue;
      k.zone.needsUpdate = true;
      k.mesh.instanceColor!.needsUpdate = true;
    }
    show(this.floor, this.spots.n);
  }

  dispose(): void {
    this.group.removeFromParent();
    for (const { mesh } of this.kinds.values()) {
      mesh.geometry.dispose();
      (mesh.material as MeshStandardMaterial).dispose();
      mesh.dispose();
    }
    this.floor.geometry.dispose();
    const m = this.floor.material as MeshBasicMaterial;
    m.map!.dispose();
    m.dispose();
    this.floor.dispose();
  }
}
