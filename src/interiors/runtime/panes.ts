/**
 * The glass in a building's outer doors, drawn with the very material of the windows around it (the landmark's `su_glass`, or
 * whatever has "glass" in its name there). So a door is as clear from inside, as dark a mirror from outside and as bright at
 * night as the pane next to it, whoever changes that. All doors in one draw; the few corners are moved when a door moves.
 */
import { BufferAttribute, BufferGeometry, type Box3, type Material, type Matrix4, Mesh, type Object3D, Vector3 } from 'three';

/** A material that borrows everything from another through its prototype (stream/fade.ts) stands for that one. */
const original = (m: Material): Material => {
  const p = Object.getPrototypeOf(m) as Material | null;
  return p && Object.hasOwn(p, 'uuid') ? original(p) : m;
};

const P = new Vector3();
const Q = new Vector3();

export class DoorPanes {
  readonly mesh = new Mesh(new BufferGeometry());
  private readonly panes: { box: Box3; out: Vector3; flip: boolean }[] = [];
  private position: BufferAttribute | null = null;
  private normal: BufferAttribute | null = null;
  private source: Mesh | null = null;
  private wait = 0;

  constructor(private readonly holder: string) {
    this.mesh.name = 'interior door panes';
    this.mesh.visible = false;
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 1;
  }

  /** `box`: the pane in its leaf; `out`: the way out of the building; both in the interior's own axes. */
  add(box: Box3, at: Matrix4, out: Vector3): number {
    P.set(0, 0, 1).transformDirection(at);
    this.panes.push({ box, out, flip: P.dot(out) < 0 });
    return this.panes.length - 1;
  }

  /** After the last add(). */
  build(at: (i: number) => Matrix4): void {
    const n = this.panes.length;
    const g = this.mesh.geometry;
    this.position = new BufferAttribute(new Float32Array(n * 12), 3);
    this.normal = new BufferAttribute(new Float32Array(n * 12), 3);
    g.setAttribute('position', this.position);
    g.setAttribute('normal', this.normal);
    g.setAttribute('uv', new BufferAttribute(new Float32Array(n * 8), 2));
    g.setIndex(this.panes.flatMap((_, i) => [0, 1, 2, 0, 2, 3].map((k) => i * 4 + k)));
    for (let i = 0; i < n; i++) this.set(i, at(i));
  }

  set(i: number, at: Matrix4): void {
    if (!this.position || !this.normal) return;
    const { box, flip } = this.panes[i]!;
    const z = (box.min.z + box.max.z) / 2;
    const [a, b] = flip ? [box.max.x, box.min.x] : [box.min.x, box.max.x]; // counter-clockwise seen from outdoors
    Q.set(0, 0, flip ? -1 : 1).transformDirection(at);
    [[a, box.min.y], [b, box.min.y], [b, box.max.y], [a, box.max.y]].forEach(([x, y], k) => {
      P.set(x!, y!, z).applyMatrix4(at);
      this.position!.setXYZ(i * 4 + k, P.x, P.y, P.z);
      this.normal!.setXYZ(i * 4 + k, Q.x, Q.y, Q.z);
    });
    this.position.needsUpdate = this.normal.needsUpdate = true;
  }

  /** Every frame. The building's model comes and goes on its own: true while its glass is there to be used. */
  look(scene: Object3D): boolean {
    if (this.wait-- > 0) return this.mesh.visible;
    this.wait = 20;
    let top: Object3D | null = this.source;
    while (top?.parent) top = top.parent;
    if (top !== scene) this.borrow(scene);
    else if (this.source) this.mesh.material = original([this.source.material].flat()[0]!);
    this.mesh.visible = this.source !== null && this.panes.length > 0;
    return this.mesh.visible;
  }

  private borrow(scene: Object3D): void {
    this.source = null;
    scene.getObjectByName(this.holder)?.traverse((o) => {
      const m = o as Mesh;
      if (this.source || !m.isMesh || !m.geometry.getAttribute('uv') || !/^su_glass$|^glass$/.test(original([m.material].flat()[0]!).name) || /door/i.test(m.name + (m.parent?.name ?? ''))) return;
      this.source = m;
    });
    if (!this.source || !this.position) return;
    const from: Mesh = this.source;
    this.mesh.material = original([from.material].flat()[0]!);
    // Its colours are places on a small picture: take the place of the window nearest to each door.
    from.updateWorldMatrix(true, false);
    this.mesh.updateWorldMatrix(true, false);
    const [p, t] = [from.geometry.getAttribute('position'), from.geometry.getAttribute('uv')];
    const uv = this.mesh.geometry.getAttribute('uv') as BufferAttribute;
    const best = this.panes.map(() => [Infinity, 0]);
    const at = this.panes.map((_, i) => new Vector3().fromBufferAttribute(this.position!, i * 4).applyMatrix4(this.mesh.matrixWorld));
    for (let i = 0; i < p.count; i++) {
      P.fromBufferAttribute(p, i).applyMatrix4(from.matrixWorld);
      at.forEach((q, k) => {
        const d = P.distanceToSquared(q);
        if (d < best[k]![0]!) best[k] = [d, i];
      });
    }
    best.forEach(([, i], k) => {
      for (let c = 0; c < 4; c++) uv.setXY(k * 4 + c, t.getX(i!), t.getY(i!));
    });
    uv.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.removeFromParent(); // the material is the building's
    this.mesh.geometry.dispose();
  }
}
