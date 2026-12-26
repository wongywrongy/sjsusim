/**
 * What hangs and is painted under the decks: lamps, their conduits, signs, the bands on the columns. One mesh, one draw call,
 * built from the garage's data, and one more at night for the light on the driveways. It carries no pictures except the letters (distances to their outline, sharp at any size).
 */
import {
  BufferAttribute, BufferGeometry, Color, CustomBlending, DoubleSide, DstColorFactor, Matrix4, Mesh, MeshBasicMaterial, MeshStandardMaterial, OneFactor, SRGBColorSpace, type Texture,
} from 'three';
import { deckHeights, type GarageData, type GarageLamp, toWorld } from './files';
import { LAMP } from './light';

/** Outline of a lamp across its length, x to the side and y up, from its top. The same shape lit the bake (light.py). */
const SECTION: [number, number][] = [[-0.045, 0], [0.045, 0], [0.062, -0.02], [0.095, -0.07], [0.05, -0.125], [-0.05, -0.125], [-0.095, -0.07], [-0.062, -0.02]];
const POWER = { on: 1, dim: 0.45, out: 0, flicker: 1 } as const;
/** How bright a lens is, in scene light: white in the picture, day and night, without drowning its edges. */
const LENS = 6;
/** Kinds, in the order they are given up with distance. */
const LAMPS = 0;
const REST = 1;

type P3 = [number, number, number];

class Pen {
  readonly at: number[] = [];
  readonly normal: number[] = [];
  readonly ground: number[] = [];
  readonly ink: number[] = [];
  readonly glow: number[] = [];
  readonly uv: number[] = [];
  readonly tris: { level: number; kind: number; v: [number, number, number] }[] = [];
  level = 0;
  kind = REST;
  color: [number, number, number] = [255, 255, 255];
  second: [number, number, number] = [255, 255, 255];
  /** Own light: of the sign, of the lens, 1 if it flickers. */
  light: [number, number, number] = [0, 0, 0];

  static rgb(hex: string): [number, number, number] {
    const c = new Color(hex).getRGB({ r: 0, g: 0, b: 0 }, SRGBColorSpace);
    return [Math.round(c.r * 255), Math.round(c.g * 255), Math.round(c.b * 255)];
  }

  /** Four corners, counterclockwise as seen from the front. */
  quad(q: [P3, P3, P3, P3], n: P3, uv: [number, number, number, number] | null = null): void {
    const i = this.at.length / 3;
    q.forEach((p, j) => {
      this.at.push(...p);
      this.normal.push(n[0] * 127, n[1] * 127, n[2] * 127, 0);
      this.ground.push(...this.color, uv ? 255 : 0);
      this.ink.push(...this.second, 255);
      this.glow.push(this.light[0] * 255, this.light[1] * 170, this.light[2] * 255, 255);
      this.uv.push(uv ? uv[j === 0 || j === 3 ? 0 : 2]! : 0, uv ? uv[j < 2 ? 1 : 3]! : 0);
    });
    this.tris.push({ level: this.level, kind: this.kind, v: [i, i + 1, i + 2] }, { level: this.level, kind: this.kind, v: [i, i + 2, i + 3] });
  }
}

const cross = (a: P3, b: P3): P3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const sub = (a: P3, b: P3): P3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const unit = (a: P3): P3 => {
  const l = Math.hypot(...a) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
};

const STEEL: [number, number, number] = [176, 178, 178];
const DEAD: [number, number, number] = [150, 150, 145];

function lamp(pen: Pen, q: GarageLamp): void {
  const power = POWER[q.state] * q.power;
  pen.level = q.level;
  pen.kind = LAMPS;
  const lit = () => {
    pen.color = power > 0 ? [235, 235, 230] : DEAD;
    pen.light = [0, Math.min(1.5, power), q.state === 'flicker' ? 1 : 0];
  };
  const metal = () => {
    pen.color = STEEL;
    pen.light = [0, 0, 0];
  };
  if (q.kind === 'round') {
    const [r, n] = [q.length / 2, 12];
    const ring = Array.from({ length: n + 1 }, (_, i): [number, number] => [q.u + r * Math.cos((2 * Math.PI * i) / n), q.v + r * Math.sin((2 * Math.PI * i) / n)]);
    for (let i = 0; i < n; i++) {
      const [a, b] = [ring[i]!, ring[i + 1]!];
      const out: P3 = unit([(a[0] + b[0]) / 2 - q.u, (a[1] + b[1]) / 2 - q.v, 0]);
      const side = (hi: number, lo: number) => pen.quad([[...a, lo], [...b, lo], [...b, hi], [...a, hi]], out);
      metal();
      side(q.z, q.z - 0.03);
      lit();
      side(q.z - 0.03, q.z - 0.09);
      if (i % 2 === 0) {
        const c = ring[i + 2]!;
        pen.quad([[q.u, q.v, q.z - 0.09], [...c, q.z - 0.09], [...b, q.z - 0.09], [...a, q.z - 0.09]], [0, 0, -1]);
      }
    }
    return;
  }
  const place = (s: number, x: number, y: number): P3 => (q.along === 'v' ? [q.u + x, q.v + s, q.z + y] : [q.u + s, q.v - x, q.z + y]);
  const flat = (x: number, y: number): P3 => (q.along === 'v' ? [x, 0, y] : [0, -x, y]);
  const h = q.length / 2;
  const n = SECTION.length;
  for (let i = 1; i < n; i++) {
    const [a, b] = [SECTION[i]!, SECTION[(i + 1) % n]!];
    const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
    const l = Math.hypot(dx, dy);
    if (i === 1 || i === n - 1) metal();
    else lit();
    pen.quad([place(-h, ...a), place(h, ...a), place(h, ...b), place(-h, ...b)], flat(-dy / l, dx / l));
  }
  metal();
  for (const s of [-1, 1]) {
    const e = h + 0.012;
    const face: P3 = q.along === 'v' ? [0, s, 0] : [s, 0, 0];
    // the eight corners as three quads
    for (const [a, b, c, d] of [[0, 1, 2, 7], [7, 2, 3, 6], [6, 3, 4, 5]] as const) {
      const k = [a, b, c, d].map((i) => place(s * e, SECTION[i]![0] * 1.06, SECTION[i]![1] * 1.04)) as [P3, P3, P3, P3];
      const way = cross(sub(k[1], k[0]), sub(k[2], k[0]));
      pen.quad(way[0] * face[0] + way[1] * face[1] < 0 ? [k[3], k[2], k[1], k[0]] : k, face);
    }
  }
}

/** The steel pipe that feeds a row of lamps, up against the slab. It runs into the beams at both ends. */
function conduits(pen: Pen, d: GarageData): void {
  const rows = new Map<string, GarageLamp[]>();
  for (const q of d.lamps) {
    if (q.kind !== 'strip' || q.along !== 'v') continue;
    const key = `${q.level}:${q.v}`;
    rows.set(key, [...(rows.get(key) ?? []), q]);
  }
  pen.kind = REST;
  pen.color = [150, 150, 147];
  pen.light = [0, 0, 0];
  for (const row of rows.values()) {
    if (row.length < 3) continue;
    row.sort((a, b) => a.u - b.u);
    const half = Math.min(...row.slice(1).map((q, i) => q.u - row[i]!.u)) / 2;
    for (const q of row) {
      const under = (u: number) => (deckHeights(d, u, q.v)[q.level + 1] ?? q.z + 0.22) - 0.22;
      const [a, b] = [q.u - half, q.u + half];
      const [za, zb] = [under(a), under(b)];
      const [w, t] = [0.017, 0.036];
      pen.level = q.level;
      pen.quad([[a, q.v - w, za - t], [b, q.v - w, zb - t], [b, q.v - w, zb], [a, q.v - w, za]], [0, -1, 0]);
      pen.quad([[b, q.v + w, zb - t], [a, q.v + w, za - t], [a, q.v + w, za], [b, q.v + w, zb]], [0, 1, 0]);
      pen.quad([[a, q.v + w, za - t], [b, q.v + w, zb - t], [b, q.v - w, zb - t], [a, q.v - w, za - t]], [0, 0, -1]);
    }
  }
}

/** An upright face with words on it: plain ground around one strip of letters, no overlaps. `mid`: middle of the face. */
function board(pen: Pen, d: GarageData, mid: P3, face: [number, number], w: number, h: number, text: string, size: number): void {
  const s = d.light.sign;
  const right: [number, number] = [-face[1], face[0]]; // as read from the front, so nothing is ever mirrored
  const n: P3 = [face[0], face[1], 0];
  const rect = (x0: number, x1: number, y0: number, y1: number, uv: [number, number, number, number] | null = null) => {
    if (x1 - x0 < 1e-4 || y1 - y0 < 1e-4) return;
    const p = (x: number, y: number): P3 => [mid[0] + right[0] * x, mid[1] + right[1] * x, mid[2] + y];
    pen.quad([p(x0, y0), p(x1, y0), p(x1, y1), p(x0, y1)], n, uv);
  };
  const [gap, space] = [0.13, 0.42];
  const wide = (c: string) => (s.glyphs[c] ? s.glyphs[c]![1] + gap : space);
  const total = [...text].reduce((a, c) => a + wide(c), 0);
  const cap = Math.min(size, (w * 0.94) / total, h * 0.74);
  const inner = s.cell - 2 * s.pad; // dots a capital is high
  const strip = (cap * s.cell) / inner / 2;
  rect(-w / 2, w / 2, strip, h / 2);
  rect(-w / 2, w / 2, -h / 2, -strip);
  let x = (-total * cap) / 2;
  rect(-w / 2, x, -strip, strip);
  let blank = x;
  for (const c of text) {
    const g = s.glyphs[c];
    const to = x + wide(c) * cap;
    if (g) {
      rect(blank, x, -strip, strip);
      blank = to;
      const [i, width] = g;
      const fit = Math.min(1, 1 / width);
      const [cx, cy] = [(i % s.across) * s.cell, Math.floor(i / s.across) * s.cell];
      const px = (e: number) => (cx + s.pad + e * inner * fit) / s.size[0];
      rect(x, to, -strip, strip, [px(-gap / 2), (cy + s.cell - 0.5) / s.size[1], px(width + gap / 2), (cy + 0.5) / s.size[1]]);
    }
    x = to;
  }
  rect(blank, w / 2, -strip, strip);
}

function signs(pen: Pen, d: GarageData): void {
  pen.kind = REST;
  for (const q of d.signs) {
    pen.level = q.level;
    pen.color = Pen.rgb(q.color);
    pen.second = Pen.rgb(q.ink);
    pen.light = [q.lit, 0, 0];
    const box = q.kind === 'box';
    const [thin, h, w] = [box ? 0.07 : 0.016, q.h, q.w];
    const f = q.face;
    const front = (k: number): P3 => [q.u + f[0] * k, q.v + f[1] * k, q.z];
    board(pen, d, front(thin), f, w, h, q.text, 0.6 * h);
    // the rim, and the back of a box that hangs free
    const right: [number, number] = [-f[1], f[0]];
    const p = (x: number, y: number, k: number): P3 => [q.u + right[0] * x + f[0] * k, q.v + right[1] * x + f[1] * k, q.z + y];
    pen.color = box ? [70, 74, 76] : [205, 206, 204];
    pen.light = [0, 0, 0];
    const [a, b] = [w / 2, h / 2];
    pen.quad([p(-a, b, thin), p(a, b, thin), p(a, b, -thin), p(-a, b, -thin)], [0, 0, 1]);
    pen.quad([p(-a, -b, -thin), p(a, -b, -thin), p(a, -b, thin), p(-a, -b, thin)], [0, 0, -1]);
    pen.quad([p(a, -b, thin), p(a, -b, -thin), p(a, b, -thin), p(a, b, thin)], [right[0], right[1], 0]);
    pen.quad([p(-a, -b, -thin), p(-a, -b, thin), p(-a, b, thin), p(-a, b, -thin)], [-right[0], -right[1], 0]);
    if (box) pen.quad([p(a, -b, -thin), p(-a, -b, -thin), p(-a, b, -thin), p(a, b, -thin)], [-f[0], -f[1], 0]);
  }
}

function bands(pen: Pen, d: GarageData): void {
  pen.kind = REST;
  pen.light = [0, 0, 0];
  pen.second = [245, 245, 240];
  for (const q of d.columns) {
    pen.level = q.level;
    pen.color = Pen.rgb(q.color);
    const off = 0.004; // paint: in front of the concrete, thinner than you can see
    const z = q.z + q.h / 2;
    const size = 0.32;
    // A column in the joint between the halves has a band on each side of it, at two heights.
    const [v0, v1] = q.side === 1 ? [q.v, q.v + q.b / 2] : q.side === -1 ? [q.v - q.b / 2, q.v] : [q.v - q.b / 2, q.v + q.b / 2];
    const vm = (v0 + v1) / 2;
    const text = q.side === 0 ? q.text : '';
    board(pen, d, [q.u + q.a / 2 + off, vm, z], [1, 0], v1 - v0, q.h, text, size);
    board(pen, d, [q.u - q.a / 2 - off, vm, z], [-1, 0], v1 - v0, q.h, text, size);
    if (q.side >= 0) board(pen, d, [q.u, v1 + off, z], [0, 1], q.a, q.h, q.text, size);
    if (q.side <= 0) board(pen, d, [q.u, v0 - off, z], [0, -1], q.a, q.h, q.text, size);
  }
}

/** Deck and street are at one height here. If not, a drive of its own leads up to the opening. */
function level(d: GarageData, q: GarageData['gates'][number], ground: (x: number, z: number) => number): boolean {
  const [a, b] = q.out;
  return Math.abs(ground(...toWorld(d, q.u + a, q.v + b)) - d.anchor[1] - deckHeights(d, q.u - a * 0.05, q.v - b * 0.05)[0]!) < 0.4;
}

/** Meters from the edge of the deck, outward: where the concrete lip at a car opening starts, meets the street and ends. */
const LIP = [-1.5, -0.7, 0, 0.55, 1];

/** The deck and the driveway were made apart and meet a few centimeters off. A thin concrete lip lies over the joint. */
function lips(pen: Pen, d: GarageData, ground: (x: number, z: number) => number): void {
  pen.kind = REST;
  pen.level = 0;
  pen.light = [0, 0, 0];
  pen.color = [128, 126, 120];
  const across = 8;
  for (const q of d.gates) {
    const [a, b] = q.out;
    if (!level(d, q, ground)) continue;
    const point = (i: number, j: number): P3 => {
      const k = LIP[j]!;
      const s = (i / across - 0.5) * (q.width - 0.04);
      const at = (o: number): [number, number] => [q.u + a * o - b * s, q.v + b * o + a * s];
      const deck = deckHeights(d, ...at(-0.05))[0]!;
      const street = (o: number) => ground(...toWorld(d, ...at(o))) - d.anchor[1];
      const [u, v] = at(k);
      if (j === 0) return [u, v, deckHeights(d, u, v)[0]! + 0.004];
      if (j < 3) return [u, v, Math.max(deck, street(0.1), street(0.3)) + 0.02];
      return [u, v, street(k) + (j === 3 ? 0.02 : 0.004)];
    };
    for (let i = 0; i < across; i++) {
      for (let j = 0; j + 1 < LIP.length; j++) {
        const c: [P3, P3, P3, P3] = [point(i, j), point(i, j + 1), point(i + 1, j + 1), point(i + 1, j)];
        const n = unit(cross(sub(c[2], c[0]), sub(c[1], c[0])));
        pen.quad(c, n[2] < 0 ? [-n[0], -n[1], -n[2]] : n);
      }
    }
  }
}

/** Meters the lamplight reaches out over a driveway at night. */
const REACH = 6;

/** Lamplight that falls out of the openings onto the street. It brightens what is there by its own colour, so it costs no lamp. */
function spill(d: GarageData, ground: (x: number, z: number) => number): Mesh<BufferGeometry, MeshBasicMaterial> {
  const [at, color, index]: [number[], number[], number[]] = [[], [], []];
  const [n, m] = [10, 12];
  for (const q of d.gates) {
    if (!level(d, q, ground)) continue;
    const first = at.length / 3;
    for (let j = 0; j <= m; j++) {
      const k = (REACH * j) / m;
      for (let i = 0; i <= n; i++) {
        const t = (i / n) * 2 - 1;
        const s = t * (q.width / 2 + 0.25 * k);
        const [x, z] = toWorld(d, q.u + q.out[0] * k - q.out[1] * s, q.v + q.out[1] * k + q.out[0] * s);
        at.push(x, ground(x, z) + 0.05, z);
        const side = Math.min(1, (1 - Math.abs(t)) * 4);
        const e = (1 - j / m) ** 1.6 * (j === 0 ? 1 : side * side * (3 - 2 * side));
        color.push(e * LAMP[0], e * LAMP[1], e * LAMP[2]);
        if (i < n && j < m) {
          const a = first + j * (n + 1) + i;
          index.push(a, a + 1, a + n + 1, a + 1, a + n + 2, a + n + 1);
        }
      }
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(Float32Array.from(at), 3));
  g.setAttribute('color', new BufferAttribute(Float32Array.from(color), 3));
  g.setIndex(index);
  const mesh = new Mesh(g, new MeshBasicMaterial({
    vertexColors: true, blending: CustomBlending, blendSrc: DstColorFactor, blendDst: OneFactor, transparent: true, depthWrite: false, toneMapped: false, fog: false, side: DoubleSide,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8,
  }));
  mesh.name = `garage:${d.name}:spill`;
  mesh.visible = false;
  return mesh;
}

export interface Fittings {
  /** Light on the driveways. */
  spill: Mesh<BufferGeometry, MeshBasicMaterial>;
  mesh: Mesh<BufferGeometry, MeshStandardMaterial>;
  /** `seen`: levels, one bit each. `far`: only what shines. */
  show(seen: number, far: boolean): void;
  dispose(): void;
}

/** `ground`: height of the campus outside, world meters. */
export function buildFittings(d: GarageData, letters: Texture, ground: (x: number, z: number) => number): Fittings {
  const pen = new Pen();
  for (const q of d.lamps) lamp(pen, q);
  conduits(pen, d);
  signs(pen, d);
  bands(pen, d);
  lips(pen, d, ground);

  // A triangle whose corners run the wrong way would vanish: turn it by its normal.
  const corner = (i: number): P3 => [pen.at[3 * i]!, pen.at[3 * i + 1]!, pen.at[3 * i + 2]!];
  for (const t of pen.tris) {
    const n = cross(sub(corner(t.v[1]), corner(t.v[0])), sub(corner(t.v[2]), corner(t.v[0])));
    const i = t.v[0] * 4;
    if (n[0] * pen.normal[i]! + n[1] * pen.normal[i + 1]! + n[2] * pen.normal[i + 2]! < 0) t.v = [t.v[0], t.v[2], t.v[1]];
  }

  // Grid (u, v, up) to a frame with up in the middle: x = u, y = up, z = -v.
  const [at, normal] = [new Float32Array(pen.at.length), new Int8Array(pen.normal.length)];
  for (let i = 0; i < pen.at.length / 3; i++) {
    at.set([pen.at[3 * i]!, pen.at[3 * i + 2]!, -pen.at[3 * i + 1]!], 3 * i);
    normal.set([pen.normal[4 * i]!, pen.normal[4 * i + 2]!, -pen.normal[4 * i + 1]!].map(Math.round), 4 * i);
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(at, 3));
  g.setAttribute('normal', new BufferAttribute(normal, 4, true));
  g.setAttribute('gGround', new BufferAttribute(Uint8Array.from(pen.ground), 4, true));
  g.setAttribute('gInk', new BufferAttribute(Uint8Array.from(pen.ink), 4, true));
  g.setAttribute('gGlow', new BufferAttribute(Uint8Array.from(pen.glow, Math.round), 4, true));
  g.setAttribute('gUv', new BufferAttribute(Float32Array.from(pen.uv), 2));
  const n = d.levels.length;
  const lists = Array.from({ length: n * 2 }, (_, i) => Uint32Array.from(pen.tris.filter((t) => t.level === Math.floor(i / 2) && t.kind === i % 2).flatMap((t) => t.v)));
  const index = new BufferAttribute(new Uint32Array(pen.tris.length * 3), 1);
  g.setIndex(index);
  g.computeBoundingSphere();
  g.computeBoundingBox();

  const m = new MeshStandardMaterial({ roughness: 0.55, metalness: 0 });
  m.name = 'garage:fittings';
  m.onBeforeCompile = (shader) => {
    shader.uniforms.gLetters = { value: letters };
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 gGround;\nattribute vec4 gInk;\nattribute vec4 gGlow;\nattribute vec2 gUv;\nvarying vec4 vGround;\nvarying vec3 vInk;\nvarying vec3 vGlow;\nvarying vec2 vLetter;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvGround = vec4( pow( gGround.rgb, vec3( 2.2 ) ), gGround.a );\nvInk = pow( gInk.rgb, vec3( 2.2 ) );\nvGlow = gGlow.rgb;\nvLetter = gUv;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform sampler2D gLetters;\nvarying vec4 vGround;\nvarying vec3 vInk;\nvarying vec3 vGlow;\nvarying vec2 vLetter;')
      .replace(
        '#include <color_fragment>',
        /* glsl */ `#include <color_fragment>
	float gInside = texture2D( gLetters, vLetter ).r;
	float gSoft = clamp( fwidth( gInside ), 0.01, 0.5 );
	gInside = vGround.a > 0.5 ? smoothstep( 0.5 - gSoft, 0.5 + gSoft, gInside ) : 0.0;
	diffuseColor.rgb = mix( vGround.rgb, vInk, gInside );`,
      )
      // A lit sign: its own light over what falls on it, letters brighter than their ground.
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `#include <emissivemap_fragment>
	totalEmissiveRadiance += vGlow.x * mix( vGround.rgb * 1.1, vInk * 0.95, gInside )
		+ vec3( ${LAMP.map((x) => x.toFixed(3)).join(', ')} ) * ( vGlow.y * 1.5 * ${LENS.toFixed(1)} * ( vGlow.z > 0.5 ? gU[ 9 ].w : 1.0 ) );`,
      );
  };
  m.customProgramCacheKey = () => 'garage:fittings';

  const mesh = new Mesh(g, m);
  mesh.name = `garage:${d.name}:fittings`;
  mesh.castShadow = false;
  mesh.receiveShadow = true;
  mesh.matrixAutoUpdate = false;
  mesh.matrix.copy(new Matrix4().makeRotationY(Math.PI / 2 - d.turn)).setPosition(...d.anchor);
  mesh.updateMatrixWorld(true);

  let now = '';
  const show = (seen: number, far: boolean) => {
    const key = `${seen}:${far}`;
    if (key === now) return;
    now = key;
    let to = 0;
    for (const kind of far ? [LAMPS] : [LAMPS, REST]) {
      for (let k = 0; k < n; k++) {
        if (!((seen >> k) & 1)) continue;
        const l = lists[2 * k + kind]!;
        (index.array as Uint32Array).set(l, to);
        to += l.length;
      }
    }
    index.clearUpdateRanges();
    index.addUpdateRange(0, Math.max(1, to));
    index.needsUpdate = true;
    g.setDrawRange(0, to);
  };
  show((1 << n) - 1, false);
  const pool = spill(d, ground);
  return {
    mesh,
    spill: pool,
    show,
    dispose: () => {
      mesh.removeFromParent();
      pool.removeFromParent();
      pool.geometry.dispose();
      pool.material.dispose();
      g.dispose();
      m.dispose();
    },
  };
}
