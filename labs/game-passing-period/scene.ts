/**
 * Everything the game adds to the 3D campus: names on the walls, doors, coffee stands, the class-change crowd and the
 * ghost of your best run. Rough on purpose; the facade, landmark and interior tracks replace most of it.
 *
 * The walls say the NAME ("SWEENEY HALL"), the schedule says the CODE ("SH"). Turning one into the other is the game.
 * Every building with classes is dressed the same way, so nothing in the world points at the right one.
 */
import {
  BoxGeometry,
  BufferAttribute,
  BufferGeometry,
  type Camera,
  CanvasTexture,
  CapsuleGeometry,
  Color,
  ConeGeometry,
  CylinderGeometry,
  DynamicDrawUsage,
  Float32BufferAttribute,
  Group,
  InstancedMesh,
  type Material,
  Matrix4,
  Mesh,
  MeshLambertMaterial,
  Quaternion,
  SRGBColorSpace,
  type Scene,
  SphereGeometry,
  Vector3,
} from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { XZ } from '../../shared/types';
import type { CollisionWorld } from '../../src/player/collision';
import { type Campus, STANDS, signsOf } from './campus';
import type { Crowd, Walker } from './crowd';
import { TRAIL_STEP } from './round';

const UP = new Vector3(0, 1, 0);
/** Atlas pixels per meter of sign. */
const PPM = 52;
const FACE = '"Arial Narrow", "Roboto Condensed", "Helvetica Neue", Arial, sans-serif';

interface Cell {
  /** Pixels on the atlas. */
  x: number;
  y: number;
  px: number;
  py: number;
  /** Size on the wall in meters. */
  w: number;
  h: number;
}

/** All lettering on one canvas, so every sign on campus is one draw call. */
class Lettering {
  readonly canvas = document.createElement('canvas');
  private readonly c: CanvasRenderingContext2D;
  private x = 0;
  private y = 0;
  private row = 0;

  constructor(readonly size = 2048) {
    this.canvas.width = this.canvas.height = size;
    this.c = this.canvas.getContext('2d')!;
  }

  private cell(w: number, h: number): Cell {
    if (this.x + w + 4 > this.size) {
      this.x = 0;
      this.y += this.row + 4;
      this.row = 0;
    }
    const at = { x: this.x, y: this.y };
    this.x += w + 4;
    this.row = Math.max(this.row, h);
    if (this.y + this.row > this.size) console.warn('[pp] the sign atlas is full');
    return { ...at, px: w, py: h, w: w / PPM, h: h / PPM };
  }

  /** Pixel rows in use. */
  get height(): number {
    return this.y + this.row;
  }

  /** The name as it stands on a wall, in one or two lines. */
  name(text: string): Cell {
    const lines = twoLines(text.toUpperCase());
    const c = this.c;
    c.font = `700 62px ${FACE}`;
    c.letterSpacing = '3px';
    const w = Math.ceil(Math.max(...lines.map((l) => c.measureText(l).width))) + 44;
    const h = lines.length * 70 + 30;
    const cell = this.cell(w, h);
    c.fillStyle = '#1b2f4b';
    c.fillRect(cell.x, cell.y, w, h);
    c.fillStyle = '#f7f1e1';
    c.textBaseline = 'middle';
    c.textAlign = 'center';
    lines.forEach((l, i) => c.fillText(l, cell.x + w / 2 + 1, cell.y + 15 + 70 * i + 37));
    return cell;
  }

  /** The plate over a door: the code, and the name again in small letters. */
  plate(code: string, name: string): Cell {
    const c = this.c;
    const w = 176;
    const h = 62;
    const cell = this.cell(w, h);
    c.fillStyle = '#f7f1e1';
    c.fillRect(cell.x, cell.y, w, h);
    c.fillStyle = '#1b2f4b';
    c.letterSpacing = '1px';
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.font = `800 40px ${FACE}`;
    c.fillText(code, cell.x + w / 2, cell.y + 24);
    c.letterSpacing = '0px';
    c.font = `600 11px ${FACE}`;
    c.fillText(name.toUpperCase(), cell.x + w / 2, cell.y + 52, w - 12);
    return cell;
  }

  /** Cut off below the last row; `scale` 0.5 for phones. */
  texture(anisotropy: number, scale: number): CanvasTexture {
    const cut = document.createElement('canvas');
    cut.width = this.size * scale;
    cut.height = Math.ceil(this.height * scale);
    cut.getContext('2d')!.drawImage(this.canvas, 0, 0, this.size, this.height, 0, 0, cut.width, cut.height);
    const t = new CanvasTexture(cut);
    t.colorSpace = SRGBColorSpace;
    t.anisotropy = anisotropy;
    return t;
  }
}

function twoLines(text: string): string[] {
  if (text.length <= 19) return [text];
  let cut = -1;
  for (let i = 0; i < text.length; i++) if (text[i] === ' ' && Math.abs(i - text.length / 2) < Math.abs(cut - text.length / 2)) cut = i;
  return cut < 0 ? [text] : [text.slice(0, cut), text.slice(cut + 1)];
}

/** Flat panels facing any way, collected into one geometry. */
class Panels {
  private pos: number[] = [];
  private nor: number[] = [];
  private uv: number[] = [];
  private idx: number[] = [];

  add(x: number, y: number, z: number, nx: number, nz: number, cell: Cell, scale = 1): void {
    const hw = (cell.w * scale) / 2;
    const hh = (cell.h * scale) / 2;
    // To the reader's right, looking at the wall.
    const rx = nz;
    const rz = -nx;
    const n = this.pos.length / 3;
    for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]] as const) {
      this.pos.push(x + rx * hw * sx, y + hh * sy, z + rz * hw * sx);
      this.nor.push(nx, 0, nz);
      this.uv.push(cell.x + (sx > 0 ? cell.px : 0), cell.y + (sy > 0 ? 0 : cell.py));
    }
    this.idx.push(n, n + 1, n + 2, n, n + 2, n + 3);
  }

  build(atlas: { size: number; height: number }): BufferGeometry {
    const g = new BufferGeometry();
    g.setAttribute('position', new Float32BufferAttribute(this.pos, 3));
    g.setAttribute('normal', new Float32BufferAttribute(this.nor, 3));
    g.setAttribute('uv', new Float32BufferAttribute(this.uv.map((v, i) => (i % 2 ? 1 - v / atlas.height : v / atlas.size)), 2));
    g.setIndex(this.idx);
    return g;
  }
}

/** A box without the faces nobody gets to see. `keep`: left, right, top, bottom, front, back (k); front faces away from the wall. */
function box(w: number, h: number, d: number, x: number, y: number, z: number, keep = 'lrtbfk'): BufferGeometry {
  const g = new BoxGeometry(w, h, d).translate(x, y, z);
  const all = Array.from(g.index!.array);
  g.setIndex([...'rltbfk'].flatMap((face, i) => (keep.includes(face) ? all.slice(i * 6, i * 6 + 6) : [])));
  return g;
}

/**
 * Everything that stands still, merged: one draw call per material however many doors and signs there are. Each piece says
 * from how far away it is worth drawing; near() leaves out the rest.
 */
class Solids {
  private readonly shapes: BufferGeometry[] = [];
  private readonly spots: { x: number; z: number; within: number; count: number }[] = [];
  private index!: BufferAttribute;
  private geometry!: BufferGeometry;

  add(shape: BufferGeometry, color: number, places: Matrix4[], within: number): this {
    const c = new Color(color);
    const g = shape.index ? shape.toNonIndexed() : shape;
    g.deleteAttribute('uv');
    const count = g.getAttribute('position').count;
    g.setAttribute('color', new Float32BufferAttribute(new Float32Array(count * 3).map((_, i) => [c.r, c.g, c.b][i % 3]!), 3));
    for (const m of places) {
      this.shapes.push(g.clone().applyMatrix4(m));
      this.spots.push({ x: m.elements[12]!, z: m.elements[14]!, within, count });
    }
    return this;
  }

  mesh(material: Material, castShadow = false): Mesh {
    this.geometry = mergeGeometries(this.shapes);
    this.index = new BufferAttribute(new Uint16Array(this.geometry.getAttribute('position').count), 1);
    this.geometry.setIndex(this.index);
    this.shapes.length = 0;
    const m = new Mesh(this.geometry, material);
    m.castShadow = castShadow;
    m.receiveShadow = true;
    return m;
  }

  near(x: number, z: number): void {
    let from = 0;
    let n = 0;
    for (const s of this.spots) {
      if (Math.hypot(s.x - x, s.z - z) < s.within) for (let i = 0; i < s.count; i++) this.index.array[n++] = from + i;
      from += s.count;
    }
    this.geometry.setDrawRange(0, n);
    this.index.needsUpdate = true;
  }
}

const facing = (x: number, y: number, z: number, nx: number, nz: number) => new Matrix4().compose(new Vector3(x, y, z), new Quaternion().setFromAxisAngle(UP, Math.atan2(nx, nz)), new Vector3(1, 1, 1));

export interface Dressing {
  group: Group;
  /** Call it every frame with the camera's place: it draws what is close enough to matter. */
  near(x: number, z: number): void;
}

/** How far away (meters) a sign board, a door and a coffee stand are still drawn. The lettering always is. */
const REACH = { full: { board: 230, door: 125, stand: 210 }, low: { board: 130, door: 75, stand: 130 } };

export function buildDressing(campus: Campus, collision: CollisionWorld, groundAt: (x: number, z: number) => number, anisotropy: number, low: boolean): Dressing {
  const group = new Group();
  group.name = 'passing-period';
  const SEEN = low ? REACH.low : REACH.full;
  const letters = new Lettering();
  const panels = new Panels();
  const boards: Matrix4[] = [];

  // Names of the same height share a row of the atlas, so do the two-line ones first.
  const order = [...campus.buildings].sort((a, b) => twoLines(b.name).length - twoLines(a.name).length);
  const cells = new Map(order.map((b) => [b, letters.name(b.name)]));
  for (const b of campus.buildings) {
    const cell = cells.get(b)!;
    for (const s of signsOf(b, collision)) {
      const scale = Math.max(0.5, Math.min(1, s.width / cell.w));
      const y = b.baseY + Math.max(s.y, 2.9 + (cell.h * scale) / 2);
      panels.add(s.x + s.nx * 0.03, y, s.z + s.nz * 0.03, s.nx, s.nz, cell, scale);
      boards.push(facing(s.x - s.nx * 0.05, y, s.z - s.nz * 0.05, s.nx, s.nz).scale(new Vector3(cell.w * scale + 0.16, cell.h * scale + 0.16, 0.14)));
    }
    if (!b.doors.length) continue;
    const plate = letters.plate(b.code, b.name);
    for (const d of b.doors) panels.add(d.x + d.nx * 1.31, groundAt(d.outX, d.outZ) + 3.42, d.z + d.nz * 1.31, d.nx, d.nz, plate, 0.8);
  }

  const map = letters.texture(anisotropy, low ? 0.5 : 1);
  const lettering = new Mesh(panels.build(letters), new MeshLambertMaterial({ map, emissive: 0xffffff, emissiveMap: map, emissiveIntensity: 0.5 }));
  lettering.name = 'pp:lettering';
  group.add(lettering);

  // ---------- doors: a lit lobby behind glass, under a canopy you can see from down the path ----------
  const at = campus.doors.map((d) => facing(d.x, groundAt(d.outX, d.outZ), d.z, d.nx, d.nz));
  const FRAME = 0x3b4048;
  const HANDLE = 0xd8d2c0;
  const flat = new Solids()
    .add(box(1, 1, 1, 0, 0, 0, 'lrbf'), 0x14243a, boards, SEEN.board)
    .add(box(0.12, 2.6, 0.22, -1.25, 1.3, 0.08, 'lrf'), FRAME, at, SEEN.door)
    .add(box(0.12, 2.6, 0.22, 1.25, 1.3, 0.08, 'lrf'), FRAME, at, SEEN.door)
    .add(box(0.1, 2.6, 0.2, 0, 1.3, 0.08, 'lrf'), FRAME, at, SEEN.door)
    .add(box(2.62, 0.14, 0.22, 0, 2.6, 0.08, 'bf'), FRAME, at, SEEN.door)
    .add(box(2.62, 0.16, 0.2, 0, 0.08, 0.08, 'tf'), FRAME, at, SEEN.door)
    .add(box(0.05, 0.7, 0.07, -0.14, 1.15, 0.24, 'lrf'), HANDLE, at, SEEN.door)
    .add(box(0.05, 0.7, 0.07, 0.14, 1.15, 0.24, 'lrf'), HANDLE, at, SEEN.door)
    .add(box(2.9, 0.03, 1.5, 0, 0.02, 0.85, 't'), 0x4a3f38, at, SEEN.door);
  const glass = new Solids().add(box(2.38, 2.36, 0.04, 0, 1.34, 0.05, 'f'), 0xffffff, at, SEEN.door);
  // Only what stands away from a wall throws a shadow. Phones do without, and then it needs no mesh of its own.
  const solid = low ? flat : new Solids();
  solid.add(box(3.4, 0.2, 1.3, 0, 3.02, 0.62, 'lrbf'), FRAME, at, SEEN.door);

  // ---------- coffee: the cup on top of the umbrella is the sign ----------
  const spots = STANDS.map(({ at: [x, z] }, i) => new Matrix4().compose(new Vector3(x, groundAt(x, z), z), new Quaternion().setFromAxisAngle(UP, i * 1.3), new Vector3(1, 1, 1)));
  const umbrella = new ConeGeometry(1.5, 0.55, 10).translate(0, 2.55, 0).toNonIndexed();
  umbrella.computeVertexNormals();
  solid
    .add(box(1.5, 0.95, 0.8, 0, 0.5, 0, 'lrfk'), 0x7a4b2c, spots, SEEN.stand)
    .add(box(1.64, 0.07, 0.94, 0, 1, 0, 'lrtfk'), 0x9a6a44, spots, SEEN.stand)
    .add(new CylinderGeometry(0.035, 0.035, 2.4, 5, 1, true).translate(0, 1.2, 0), 0xc9c4b8, spots, SEEN.stand)
    .add(umbrella, 0xc8492f, spots, SEEN.stand)
    .add(new CylinderGeometry(0.42, 0.3, 0.95, 12, 1, true).translate(0, 3.35, 0), 0xfaf6ec, spots, SEEN.stand)
    .add(new CylinderGeometry(0.4, 0.345, 0.42, 12, 1, true).translate(0, 3.36, 0), 0x5b3a22, spots, SEEN.stand)
    .add(new CylinderGeometry(0.46, 0.46, 0.1, 12).translate(0, 3.87, 0), 0xfaf6ec, spots, SEEN.stand);

  const paint = () => new MeshLambertMaterial({ vertexColors: true });
  group.add(flat.mesh(paint()));
  if (solid !== flat) group.add(solid.mesh(paint(), true));
  group.add(glass.mesh(new MeshLambertMaterial({ color: 0x5b6d78, emissive: 0xffc98a, emissiveIntensity: 0.62 })));

  let x = Infinity;
  let z = Infinity;
  return {
    group,
    near(cx, cz) {
      if (Math.hypot(cx - x, cz - z) < 8) return;
      x = cx;
      z = cz;
      for (const s of new Set([flat, solid, glass])) s.near(cx, cz);
    },
  };
}

// ---------- people ----------

const COATS = [0x5b6c7d, 0x8a5a44, 0x3f5d4a, 0x9a8f7c, 0x6d4f6b, 0x2f3b4c, 0xb0793b, 0x77838c, 0x4c6a86, 0x96484a, 0xc9bfa9, 0x55604a];
const SKINS = [0xf0c9a4, 0xd9a577, 0xb57e52, 0x8a5a3a, 0x5f3d28, 0xe6b98e];
const PANTS = [0x2c3340, 0x3f4a5c, 0x1f2329, 0x6b6152, 0x4a5a72];
const HAIR = [0x1c1512, 0x3a2618, 0x0f0f12, 0x6a4a2a, 0x2a1d16];

/** Which part of a person a mesh is: it decides the color and whether it throws a shadow. The legs come last, two at a time. */
const PARTS: { shape: () => BufferGeometry; color: (id: number) => number; shadow: boolean }[] = [
  { shape: () => new CapsuleGeometry(0.215, 0.36, 2, 6).scale(1, 1, 0.72).translate(0, 1.15, 0), color: (id) => pick(COATS, id, 7), shadow: true },
  { shape: () => new SphereGeometry(0.125, 7, 4).translate(0, 1.62, 0), color: (id) => pick(SKINS, id, 5), shadow: false },
  { shape: () => new SphereGeometry(0.139, 7, 2, 0, Math.PI * 2, 0, Math.PI * 0.55).translate(0, 1.645, 0.012), color: (id) => pick(HAIR, id, 3), shadow: false },
  { shape: () => box(0.3, 0.42, 0.17, 0, 1.2, 0.2, 'lrtbf'), color: (id) => pick(COATS, id + 5, 11), shadow: false },
  { shape: () => box(0.15, 0.82, 0.18, 0, -0.41, 0, 'lrfk'), color: (id) => pick(PANTS, id, 3), shadow: true },
];
const pick = (list: number[], i: number, k: number) => list[(i * k + (i >> 2)) % list.length]!;

/** Draws up to `max` people in five draw calls, or a ghost in two. About 150 triangles a person. */
export class People {
  /** Body parts, one instance a person; the last one is the legs, two instances a person. */
  readonly parts: InstancedMesh[];
  count = 0;
  private readonly upper: number;
  private readonly m = new Matrix4();
  private readonly q = new Quaternion();
  private readonly tilt = new Quaternion();
  private readonly p = new Vector3();
  private readonly one = new Vector3(1, 1, 1);
  private readonly c = new Color();

  constructor(
    scene: Scene | Group,
    readonly max: number,
    private readonly groundAt: (x: number, z: number) => number,
    private readonly look: 'plain' | 'shadows' | 'ghost',
  ) {
    const ghost = look === 'ghost';
    const shapes = PARTS.map((p) => p.shape());
    const list = ghost ? [mergeGeometries(shapes.slice(0, -1)), shapes.at(-1)!] : shapes;
    this.upper = list.length - 1;
    this.parts = list.map((g, k) => {
      const mat = new MeshLambertMaterial(ghost ? { color: 0x7fc4ff, emissive: 0x2f86d6, emissiveIntensity: 0.9, transparent: true, opacity: 0.42, depthWrite: false } : { color: 0xffffff });
      const slots = k === this.upper ? max * 2 : max;
      const im = new InstancedMesh(g, mat, slots);
      im.instanceMatrix.setUsage(DynamicDrawUsage);
      // Colors go with the person, not with the slot, so nobody changes coat when somebody else walks off.
      if (!ghost) for (let i = 0; i < slots; i++) im.setColorAt(i, this.c.setHex(0xffffff));
      im.castShadow = look === 'shadows' && PARTS[k]!.shadow;
      im.frustumCulled = false;
      im.count = 0;
      im.visible = false;
      scene.add(im);
      return im;
    });
  }

  begin(): void {
    this.count = 0;
  }

  /** One person under the floor: the shaders get compiled behind the start screen, not when the first bell rings. */
  warmUp(x: number, z: number): void {
    this.begin();
    this.put(0, x, z, 0, 0, 0, 0, this.groundAt(x, z) - 4);
    this.end();
  }

  /** `run` 0..1 leans the body and lengthens the stride. */
  put(id: number, x: number, z: number, yaw: number, stride: number, run: number, jolt = 0, floor = this.groundAt(x, z)): void {
    if (this.count >= this.max) return;
    const i = this.count++;
    const phase = (stride / (1.35 + run * 0.9)) * Math.PI * 2;
    const y = floor + Math.abs(Math.sin(phase)) * (0.03 + 0.05 * run) + jolt * 0.12;
    this.q.setFromAxisAngle(UP, -yaw);
    this.tilt.setFromAxisAngle(X, -0.05 - run * 0.2 + jolt * 0.3);
    this.q.multiply(this.tilt);
    this.m.compose(this.p.set(x, y, z), this.q, this.one);
    for (let k = 0; k < this.upper; k++) this.parts[k]!.setMatrixAt(i, this.m);
    const legs = this.parts[this.upper]!;
    for (const side of [0, 1]) {
      const out = side ? 0.1 : -0.1;
      this.q.setFromAxisAngle(UP, -yaw);
      this.tilt.setFromAxisAngle(X, Math.sin(phase + side * Math.PI) * (0.42 + 0.35 * run));
      this.q.multiply(this.tilt);
      this.p.set(x + Math.cos(yaw) * out, y + 0.84, z + Math.sin(yaw) * out);
      this.m.compose(this.p, this.q, this.one);
      legs.setMatrixAt(i * 2 + side, this.m);
    }
    if (this.look === 'ghost') return;
    this.parts.forEach((part, k) => {
      this.c.setHex(PARTS[k]!.color(id));
      if (part !== legs) part.setColorAt(i, this.c);
      else for (const side of [0, 1]) part.setColorAt(i * 2 + side, this.c);
    });
  }

  end(): void {
    for (const [k, part] of this.parts.entries()) {
      part.count = k === this.upper ? this.count * 2 : this.count;
      part.visible = this.count > 0;
      part.instanceMatrix.needsUpdate = true;
      if (part.instanceColor) part.instanceColor.needsUpdate = true;
    }
  }
}
const X = new Vector3(1, 0, 0);

/** Only the people you could see, or whose shadow you could: ahead of the camera, or close by. The nearest come first. */
export function drawCrowd(people: People, crowd: Crowd, camera: Camera, alpha: number): void {
  const { x, z } = camera.position;
  const ahead = camera.getWorldDirection(new Vector3());
  const seen: { w: Walker; d: number }[] = [];
  for (const w of crowd.walkers) {
    if (!w.visible) continue;
    const dx = w.x - x;
    const dz = w.z - z;
    const d = Math.hypot(dx, dz);
    if (d < 150 && (d < 14 || dx * ahead.x + dz * ahead.z > d * 0.3)) seen.push({ w, d });
  }
  if (seen.length > people.max) seen.sort((a, b) => a.d - b.d);
  people.begin();
  for (const { w } of seen) people.put(w.id, w.fromX + (w.x - w.fromX) * alpha, w.fromZ + (w.z - w.fromZ) * alpha, w.yaw, w.stride, w.speed > 3.5 ? 1 : 0, w.jolt, w.y);
  people.end();
}

/** Your best earlier run of this leg, at the same moment. */
export function drawGhost(ghost: People, trail: XZ[] | null, seconds: number): void {
  ghost.begin();
  if (trail && trail.length > 1) {
    const t = seconds / TRAIL_STEP;
    const i = Math.floor(t);
    const a = trail[i];
    const b = trail[i + 1];
    if (a && b) {
      const f = t - i;
      const c = trail[Math.min(trail.length - 1, i + 2)]!;
      const speed = Math.hypot(b[0] - a[0], b[1] - a[1]) / TRAIL_STEP;
      ghost.put(0, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, Math.atan2(c[0] - a[0], -(c[1] - a[1])), seconds * Math.max(speed, 0.01), speed > 3.5 ? 1 : 0);
    }
  }
  ghost.end();
}
