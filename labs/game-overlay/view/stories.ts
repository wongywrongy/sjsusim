/**
 * What the opened past draws. One pen for everything: buildings, cars and a door are lines, and a person is one
 * standing line. That keeps the stories about people without ever drawing a caricature of anybody.
 */
import { AdditiveBlending, BufferAttribute, BufferGeometry, DoubleSide, Group, Mesh, ShaderMaterial } from 'three';
import type { XZ } from '../../../shared/types';
import type { AppContext } from '../../../src/app/context';
import { entryVolumes } from '../../../src/app/extrude';
import { DEG, type V3, clamp, smooth } from '../core/pose';
import { ID, type PlateSpec } from '../core/plates';
import { rng } from '../core/rng';
import { nearestOn, pointOn, routes } from '../core/routes';
import { LineSet, type LineTiming } from './lines';
import type { Past } from './past';

export type Cue = 'sink' | 'rise' | 'thud' | 'traffic' | 'quiet' | 'pen' | 'knock' | 'open' | 'earth' | 'grass' | 'step';

export interface Told {
  text: string;
  from: number;
  to: number;
}

export interface Story {
  group: Group;
  told: Told[];
  /** Seconds from the opening until the past closes by itself. Infinity: it waits for the player to walk away. */
  length: number;
  cues: { at: number; cue: Cue }[];
  update(t: number, player: { x: number; z: number }): void;
  /** Where the story is, for "walk away" and for stepping up. */
  center: { x: number; z: number };
  /** How much higher the eye is at a point: the empty step can be stood on. */
  lift?(x: number, z: number): number;
  /** Keeps feet out of what the story built. Returns where they may stand. */
  keepOut?(x: number, z: number): [number, number];
  /** Is the player where the story wanted them? */
  arrived?(x: number, z: number): boolean;
}

const GOLD = 0xffd27a;
const GREEN = 0xa9e6a4;

/** Reading time: calm readers get through 15 letters a second. */
function timing(lines: string[], start = 1.7): Told[] {
  let t = start;
  return lines.map((text) => {
    const from = t;
    t += 1.6 + text.length / 15;
    return { text, from, to: t - 0.35 };
  });
}

const dir = (yaw: number): [number, number] => [Math.sin(yaw), -Math.cos(yaw)];

function glow(points: V3[], index: number[], color: [number, number, number], fade: number[]): Mesh<BufferGeometry, ShaderMaterial> {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(points.flat()), 3));
  g.setAttribute('aFade', new BufferAttribute(new Float32Array(fade), 1));
  g.setIndex(index);
  const m = new Mesh(
    g,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      toneMapped: false,
      blending: AdditiveBlending,
      side: DoubleSide,
      uniforms: { uAlpha: { value: 0 } },
      vertexShader: 'attribute float aFade; varying float vF; void main() { vF = aFade; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `varying float vF; uniform float uAlpha; void main() { gl_FragColor = vec4(vec3(${color.map((c) => c.toFixed(3)).join(', ')}) * vF * vF * uAlpha, 1.0); }`,
    }),
  );
  m.frustumCulled = false;
  m.renderOrder = 15;
  return m;
}

/** Side view of a car as (along, up) in meters from its front bumper, plus how far in the cabin leans. */
interface CarShape {
  body: [number, number][];
  cabin: [number, number][];
  wheels: [number, number];
  half: number;
  roofHalf: number;
}
const COUPE: CarShape = {
  body: [[0.02, 0.42], [0, 0.66], [0.18, 0.8], [1.62, 0.93], [3.95, 0.98], [4.42, 0.9], [4.52, 0.72], [4.5, 0.42], [3.9, 0.3], [0.5, 0.3]],
  cabin: [[1.62, 0.93], [2.3, 1.33], [2.92, 1.34], [3.95, 0.98]],
  wheels: [0.86, 3.42],
  half: 0.88,
  roofHalf: 0.6,
};
const SEDAN: CarShape = {
  body: [[0, 0.4], [0, 0.7], [1.25, 0.9], [3.75, 0.98], [4.55, 0.94], [4.6, 0.4], [4.0, 0.28], [0.5, 0.28]],
  cabin: [[1.25, 0.9], [1.95, 1.38], [3.1, 1.4], [3.75, 0.98]],
  wheels: [0.85, 3.65],
  half: 0.86,
  roofHalf: 0.6,
};
const VAN: CarShape = {
  body: [[0, 0.4], [0.02, 0.8], [0.9, 1.05], [4.6, 1.05], [4.62, 0.4], [4.0, 0.3], [0.5, 0.3]],
  cabin: [[0.9, 1.05], [1.55, 1.72], [4.35, 1.78], [4.6, 1.05]],
  wheels: [0.85, 3.7],
  half: 0.9,
  roofHalf: 0.76,
};

function car(set: LineSet, shape: CarShape, x: number, y: number, z: number, yaw: number, o: LineTiming = {}): void {
  const f = dir(yaw);
  const r: [number, number] = [-f[1], f[0]];
  const len = shape.body.reduce((m, [a]) => Math.max(m, a), 0);
  const at = (a: number, up: number, side: number): V3 => {
    const u = len / 2 - a;
    return [x + f[0] * u + r[0] * side, y + up, z + f[1] * u + r[1] * side];
  };
  for (const s of [-1, 1]) {
    set.chain(shape.body.map(([a, up]) => at(a, up, s * shape.half)), o, true);
    set.chain(shape.cabin.map(([a, up], i) => at(a, up, s * (i === 0 || i === shape.cabin.length - 1 ? shape.half * 0.94 : shape.roofHalf))), o);
    for (const w of shape.wheels) set.chain(Array.from({ length: 12 }, (_, i): V3 => at(w + 0.31 * Math.cos((i / 12) * 2 * Math.PI), 0.31 + 0.31 * Math.sin((i / 12) * 2 * Math.PI), s * shape.half)), { ...o, width: 0.9 }, true);
  }
  for (const [a, up] of shape.body.slice(0, 7)) set.line(at(a, up, -shape.half), at(a, up, shape.half), { ...o, tone: 0.75 });
  for (const [a, up] of shape.cabin.slice(1, -1)) set.line(at(a, up, -shape.roofHalf), at(a, up, shape.roofHalf), o);
}

export function tell(spec: PlateSpec, past: Past, app: AppContext): Story {
  const group = new Group();
  group.name = `overlay:story:${spec.id}`;
  const told = timing(spec.story);
  const T = told.map((l) => l.from);
  const end = told.length ? told[told.length - 1]!.to : 4;
  const ground = app.groundAt;
  const free = (x: number, z: number, r = 0.45) => app.world.collision.isFree(x, z, r);
  const random = rng([...spec.id].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7));
  const screen = past.screen;
  const { x: px, z: pz, yaw } = spec.pose;
  const f = dir(yaw);
  const r: [number, number] = [-f[1], f[0]];
  const ahead = (u: number, v = 0): [number, number] => [px + f[0] * u + r[0] * v, pz + f[1] * u + r[1] * v];
  const person = (set: LineSet, x: number, z: number, tall: number, o: LineTiming = {}) => {
    const y = ground(x, z);
    set.line([x, y + 0.02, z], [x, y + tall, z], { width: 1.7, ...o });
  };
  const story: Story = { group, told, length: end + 0.5, cues: [{ at: 0.1, cue: 'pen' }], update: () => {}, center: { x: px, z: pz } };

  if (spec.scene === 'tower') {
    const tower = past.building(ID.tower);
    const entry = app.manifest.buildings.find((b) => b.id === ID.tower)!;
    // Where it stood, faint, while it is gone.
    const echo = new LineSet();
    for (const v of entryVolumes(entry)) {
      const top = v.polygon.outer.map(([x, z]): V3 => [x, v.y1, z]);
      echo.chain(top, { tone: 0.45 }, true);
      v.polygon.outer.forEach(([x, z], i) => i % 2 === 0 && echo.line([x, ground(x, z), z], [x, v.y1, z], { tone: 0.32 }));
    }
    const ghost = echo.mesh({ screen, width: 1.4, through: true });
    const people = new LineSet();
    const [cx, cz] = [-22, 8];
    for (let i = 0; i < 260; i++) {
      const a = 180 * DEG + (random() - 0.5) * 150 * DEG;
      const d = 14 + 17 * Math.sqrt(random());
      const x = cx + d * Math.sin(a);
      const z = cz - d * Math.cos(a);
      if (!free(x, z) || Math.hypot(x - px, z - pz) < 3) continue;
      const at = T[1]! - 0.7 + random() * 1.3;
      person(people, x, z, 1.5 + random() * 0.32, { from: at, to: at + 0.35 });
    }
    const crowd = people.mesh({ screen, width: 2.4, color: GOLD });
    group.add(ghost, crowd);
    story.cues.push({ at: T[0]! + 0.9, cue: 'sink' }, { at: T[1]! - 0.7, cue: 'quiet' }, { at: T[1]! + 0.8, cue: 'rise' }, { at: T[1]! + 2.9, cue: 'thud' });
    story.length = end + 1;
    story.update = (t) => {
      const down = smooth(T[0]! + 0.9, T[1]! - 0.6, t);
      const up = clamp((t - T[1]! - 0.8) / 2.1, 0, 1);
      const back = 1 - Math.pow(1 - up, 3);
      const y = -27 * down * (1 - back);
      if (tower) {
        const tremble = down > 0 && down < 1 ? 0.05 * Math.sin(t * 47) : 0;
        tower.position.set(tremble, y, tremble * 0.6);
      }
      ghost.material.uniforms.uAlpha!.value = smooth(1, 6, -y);
      crowd.material.uniforms.uClock!.value = t;
    };
  } else if (spec.scene === 'street') {
    const way = routes('san-carlos-1994');
    const cars = new LineSet();
    const stopAt = T[1]! + 0.4;
    for (let i = 0; i < 22; i++) {
      const lane = way.lanes[i % way.lanes.length]!;
      // Half of them come toward the player, half pass from behind.
      const at = nearestOn(lane.points, px, pz) + (i % 2 ? -26 - i * 8.5 - random() * 5 : -70 + i * 7.5 + random() * 5);
      const { x, z, dir: d } = pointOn(lane.points, at);
      const shape = [SEDAN, VAN, COUPE, SEDAN][Math.floor(random() * 4)]!;
      const out = stopAt + 1.5 + random() * 0.8;
      car(cars, shape, x, ground(x, z), z, Math.atan2(d[0], -d[1]), { move: d, leave: [out, out + 0.8] });
    }
    const traffic = cars.mesh({ screen, width: 2 });
    const edges = new LineSet();
    const s0 = nearestOn(way.middle, px, pz);
    for (const curb of way.curbs) {
      const pts: V3[] = [];
      for (let s = s0 - 70; s < s0 + 330; s += 6) {
        const { x, z } = pointOn(curb, s);
        pts.push([x, ground(x, z) + 0.12, z]);
      }
      edges.chain(pts, { tone: 0.8 });
    }
    for (let s = s0 - 60; s < s0 + 200; s += 9) {
      const p0 = pointOn(way.middle, s);
      const p1 = pointOn(way.middle, s + 3);
      edges.line([p0.x, ground(p0.x, p0.z) + 0.1, p0.z], [p1.x, ground(p1.x, p1.z) + 0.1, p1.z], { tone: 0.55, leave: [stopAt + 1.5, stopAt + 3] });
    }
    const curb = edges.mesh({ screen, width: 1.6 });
    const walkers = new LineSet();
    const walk = way.walks[0]!;
    for (let i = 0; i < 260; i++) {
      const { x, z, dir: d } = pointOn(walk.points, s0 - 20 + random() * 170, (random() - 0.5) * walk.width);
      if (!free(x, z) || Math.hypot(x - px, z - pz) < 2) continue;
      const v = (random() < 0.5 ? -1 : 1) * (1 + random() * 0.5);
      const at = stopAt + 1.7 + random() * 1.6;
      person(walkers, x, z, 1.5 + random() * 0.32, { from: at, to: at + 0.4, move: random() < 0.35 ? [-d[1] * v, d[0] * v] : [d[0] * v, d[1] * v] });
    }
    const people = walkers.mesh({ screen, width: 2.4, color: GOLD });
    group.add(traffic, curb, people);
    story.length = end + 1.6;
    story.cues.push({ at: 0.7, cue: 'traffic' }, { at: stopAt, cue: 'quiet' }, { at: stopAt + 1.9, cue: 'step' });
    story.update = (t) => {
      const roll = Math.max(0, t - stopAt);
      const slow = 1.7;
      const drive = way.lanes[0]!.speed * (Math.min(t, stopAt) + (roll < slow ? roll - (roll * roll) / (2 * slow) : slow / 2));
      traffic.material.uniforms.uDrive!.value = drive;
      traffic.material.uniforms.uClock!.value = t;
      curb.material.uniforms.uClock!.value = t;
      people.material.uniforms.uClock!.value = t;
      people.material.uniforms.uDrive!.value = Math.max(0, t - stopAt - 1.7);
    };
  } else if (spec.scene === 'gym') {
    // 2,487 people were registered here (the university's count). One line for each, starting at the gymnasium.
    const door: [number, number] = [2, 182];
    const u: [number, number] = [0.857, -0.5145];
    const v: [number, number] = [0.5145, 0.857];
    const spots: { x: number; z: number; d: number }[] = [];
    for (let a = -10; a < 130; a += 1.05) {
      for (let b = -26; b < 30; b += 1.05) {
        const x = door[0] + u[0] * a + v[0] * b + (random() - 0.5) * 0.3;
        const z = door[1] + u[1] * a + v[1] * b + (random() - 0.5) * 0.3;
        if (Math.hypot(x - px, z - pz) < 1.6 || !free(x, z, 0.5)) continue;
        spots.push({ x, z, d: Math.hypot(x - door[0], z - door[1]) + random() * 2.5 });
      }
    }
    spots.sort((m, n) => m.d - n.d);
    const lines = new LineSet();
    const last = T[1]! + 2.4;
    spots.slice(0, 2487).forEach((s, i) => {
      const at = T[0]! + 0.2 + 6.2 * Math.pow(i / 2487, 0.75);
      const go = last + random() * 2.6;
      person(lines, s.x, s.z, 1.42 + random() * 0.36, { from: at, to: at + 0.5, leave: [go, go + 1.2] });
    });
    const people = lines.mesh({ screen, width: 2.3 });
    group.add(people);
    story.length = Math.max(end, last + 3.8) + 1.4;
    story.cues.length = 0;
    story.update = (t) => {
      people.material.uniforms.uClock!.value = t;
    };
  } else if (spec.scene === 'car') {
    const [cx, cz] = ahead(10.5, -0.6);
    const y = ground(cx, cz);
    const heading = yaw + 84 * DEG;
    const body = new LineSet();
    car(body, COUPE, cx, 0, cz, heading);
    const coupe = body.mesh({ screen, width: 2.6, through: true, color: GOLD });
    const hole = new LineSet();
    const deep = 2.6;
    hole.box(cx, y - deep, cz, 5.7, 2.7, deep, heading, { from: T[0]! - 0.6, to: T[0]! + 0.7, tone: 0.75 });
    const grave = hole.mesh({ screen, width: 1.8, through: true });
    const people = new LineSet();
    for (let i = 0; i < 420; i++) {
      const a = random() * 2 * Math.PI;
      const d = 5.2 + 15 * Math.sqrt(random());
      const x = cx + d * Math.cos(a);
      const z = cz + d * Math.sin(a);
      const back = (x - px) * f[0] + (z - pz) * f[1];
      if (!free(x, z) || (back < 9 && Math.abs((x - px) * r[0] + (z - pz) * r[1]) < 6) || Math.hypot(x - px, z - pz) < 2.5) continue;
      const at = T[0]! - 0.9 + random() * 1.4;
      person(people, x, z, 1.5 + random() * 0.32, { from: at, to: at + 0.35, leave: [T[1]! + 0.4 + random(), T[1]! + 2 + random()] });
    }
    const crowd = people.mesh({ screen, width: 2.3 });
    const blades = new LineSet();
    for (let i = 0; i < 3600; i++) {
      const a = random() * 2 * Math.PI;
      const d = 34 * Math.pow(random(), 0.62);
      const x = cx + d * Math.cos(a);
      const z = cz + d * Math.sin(a);
      if (!free(x, z, 0.1)) continue;
      const g = ground(x, z);
      const at = T[1]! + 0.5 + d / 8 + random() * 0.5;
      const tall = 0.18 + random() * 0.4;
      blades.line([x, g, z], [x + (random() - 0.5) * 0.22, g + tall, z + (random() - 0.5) * 0.22], { from: at, to: at + 0.7, width: 0.9, tone: 0.9 });
    }
    const grass = blades.mesh({ screen, width: 1.9, color: GREEN });
    group.add(grave, coupe, crowd, grass);
    story.center = { x: cx, z: cz };
    story.length = end + 1;
    story.cues.push({ at: T[0]! + 1.6, cue: 'sink' }, { at: T[0]! + 4.9, cue: 'thud' }, { at: T[1]! + 0.4, cue: 'grass' });
    story.update = (t) => {
      const down = smooth(T[0]! + 1.6, T[0]! + 5, t);
      coupe.position.y = y - deep * down;
      coupe.updateMatrixWorld();
      coupe.material.uniforms.uAlpha!.value = smooth(T[0]! - 0.6, T[0]! + 0.4, t) * (1 - 0.62 * smooth(T[1]!, T[1]! + 2, t));
      grave.material.uniforms.uClock!.value = t;
      grave.material.uniforms.uAlpha!.value = 1 - 0.7 * smooth(T[1]!, T[1]! + 2, t);
      crowd.material.uniforms.uClock!.value = t;
      grass.material.uniforms.uClock!.value = t;
    };
  } else if (spec.scene === 'door') {
    const speaker = ahead(13, 0.6);
    const gone: [number, number] = [T[1]! - 0.5, T[1]! + 0.5];
    const room = new LineSet();
    person(room, speaker[0], speaker[1], 1.76, { from: T[0]! - 0.4, to: T[0]! + 0.2, leave: gone, width: 2 });
    for (let row = 0; row < 5; row++) {
      const n = 9 + row * 2;
      for (let i = 0; i < n; i++) {
        const a = yaw + Math.PI + ((i + 0.5) / n - 0.5) * 1.9;
        const d = 3.4 + row * 1.25;
        const x = speaker[0] + d * Math.sin(a) + (random() - 0.5) * 0.25;
        const z = speaker[1] - d * Math.cos(a) + (random() - 0.5) * 0.25;
        if (!free(x, z, 0.3) || Math.hypot(x - px, z - pz) < 1.8) continue;
        const at = T[0]! - 0.6 + random();
        person(room, x, z, 1.12 + random() * 0.14, { from: at, to: at + 0.3, leave: gone, tone: 0.85 });
      }
    }
    const seats = room.mesh({ screen, width: 2.3 });
    // The one who stands up.
    const rise = new LineSet();
    const [sx, sz] = [speaker[0] + 5.6 * Math.sin(yaw + Math.PI + 0.42), speaker[1] - 5.6 * Math.cos(yaw + Math.PI + 0.42)];
    const asks = T[0]! + 3.4;
    person(rise, sx, sz, 1.72, { from: asks, to: asks + 0.7, leave: gone, width: 2 });
    const student = rise.mesh({ screen, width: 2.5, color: GOLD });

    const [dx, dz] = ahead(7.4);
    const y = ground(dx, dz);
    const w = 0.98;
    const h = 2.12;
    const P = (across: number, up: number, deep = 0): V3 => [dx + r[0] * across + f[0] * deep, y + up, dz + r[1] * across + f[1] * deep];
    const draw = { from: T[1]! + 0.1, to: T[1]! + 1.3 };
    const frame = new LineSet();
    frame.chain([P(-w / 2 - 0.12, 0), P(-w / 2 - 0.12, h + 0.12), P(w / 2 + 0.12, h + 0.12), P(w / 2 + 0.12, 0)], draw);
    frame.chain([P(-w / 2, 0), P(-w / 2, h), P(w / 2, h), P(w / 2, 0)], draw);
    frame.chain([P(-w, 0.02, -0.1), P(w, 0.02, -0.1), P(w, 0.02, -0.85), P(-w, 0.02, -0.85)], { ...draw, tone: 0.8 }, true);
    const house = frame.mesh({ screen, width: 2.4 });
    // The leaf turns on its left edge. Built around the hinge, then placed.
    const leaf = new LineSet();
    const L = (a: number, up: number): V3 => [a, up, 0];
    leaf.chain([L(0, 0.02), L(0, h - 0.02), L(w, h - 0.02), L(w, 0.02)], draw, true);
    for (const [y0, y1] of [[0.25, 0.95], [1.15, 1.9]] as const) leaf.chain([L(0.16, y0), L(0.16, y1), L(w - 0.16, y1), L(w - 0.16, y0)], { ...draw, tone: 0.7 }, true);
    leaf.chain([L(w - 0.1, 1.02), L(w - 0.1, 1.1), L(w - 0.17, 1.1), L(w - 0.17, 1.02)], draw, true);
    const door = leaf.mesh({ screen, width: 2.4 });
    const hinge = P(-w / 2, 0);
    door.position.set(hinge[0], hinge[1], hinge[2]);
    const warm = glow([P(-w / 2, 0), P(w / 2, 0), P(w / 2, h), P(-w / 2, h)], [0, 1, 2, 0, 2, 3], [1, 0.72, 0.36], [1, 1, 0.75, 0.75]);
    const spill = glow([P(-w / 2, 0.06), P(w / 2, 0.06), P(w * 1.9, 0.06, -5.6), P(-w * 1.9, 0.06, -5.6)], [0, 1, 2, 0, 2, 3], [1, 0.68, 0.32], [0.85, 0.85, 0, 0]);
    const host = new LineSet();
    const opens = T[1]! + 3.3;
    host.line(P(0.06, 0.02, 0.35), P(0.06, 1.67, 0.35), { from: opens + 0.5, to: opens + 1, width: 2.2 });
    const inside = host.mesh({ screen, width: 2.6, color: 0x2a1404, through: true });
    group.add(seats, student, house, door, warm, spill, inside);
    story.center = { x: dx, z: dz };
    story.length = end + 1.8;
    story.cues.push({ at: T[1]! + 1.7, cue: 'knock' }, { at: T[1]! + 2.08, cue: 'knock' }, { at: T[1]! + 2.46, cue: 'knock' }, { at: opens, cue: 'open' });
    story.update = (t) => {
      for (const m of [seats, student, house, door, inside]) m.material.uniforms.uClock!.value = t;
      const open = smooth(opens, opens + 1.5, t);
      const jolt = [1.7, 2.08, 2.46].reduce((s, k) => s + (t > T[1]! + k ? Math.exp(-(t - T[1]! - k) * 22) : 0), 0);
      // Local x runs along the wall; the leaf swings away from the visitor.
      door.rotation.y = -yaw + open * 1.75 + jolt * 0.02;
      door.updateMatrixWorld();
      warm.material.uniforms.uAlpha!.value = open * 0.95;
      spill.material.uniforms.uAlpha!.value = open * 0.6;
    };
  } else if (spec.scene === 'podium') {
    // Sizes, places and heights from docs/modeling/black-power-statue.md (lidar): what stands on this lawn today.
    const cx = 61.7;
    const cz = -27.5;
    const y = ground(cx, cz);
    const a = dir(12 * DEG);
    const b: [number, number] = [-a[1], a[0]];
    const at = (u: number, up: number, v: number): V3 => [cx + a[0] * u + b[0] * v, y + up, cz + a[1] * u + b[1] * v];
    const steps = [
      { n: '3', u: -2.12, half: 0.9, top: 0.55, size: 0.36 },
      { n: '1', u: 0, half: 1.225, top: 1.2, size: 0.66 },
      { n: '2', u: 2.12, half: 0.9, top: 0.55, size: 0.36 },
    ] as const;
    const t0 = T[0]! - 0.5;
    const set = new LineSet();
    const digits: Record<string, [number, number][]> = {
      '1': [[0.2, 0.78], [0.5, 1], [0.5, 0]],
      '2': [[0.12, 0.78], [0.3, 0.97], [0.66, 0.97], [0.86, 0.74], [0.8, 0.52], [0.1, 0], [0.9, 0]],
      '3': [[0.12, 0.9], [0.45, 1], [0.82, 0.84], [0.76, 0.58], [0.42, 0.52], [0.8, 0.44], [0.88, 0.16], [0.5, 0], [0.1, 0.1]],
    };
    const solids = steps.map((s, i) => {
      const from = t0 + i * 0.45;
      const c: [number, number][] = [[-s.half, -1], [s.half, -1], [s.half, 1], [-s.half, 1]];
      set.chain(c.map(([m, n]) => at(s.u + m, s.top, n)), { from, to: from + 1.6 }, true);
      set.chain(c.map(([m, n]) => at(s.u + m, 0.03, n)), { from, to: from + 1.6, tone: 0.8 }, true);
      for (const [m, n] of c) set.line(at(s.u + m, 0.03, n), at(s.u + m, s.top, n), { from, to: from + 1.2 });
      for (const face of [-1, 1]) {
        set.chain(digits[s.n]!.map(([p, q]) => at(s.u + face * (p - 0.5) * s.size * 0.72, s.top / 2 + (q - 0.5) * s.size, face * 1.012)), { from: from + 1.2, to: from + 2.2 });
      }
      const m = past.block(c.map(([p, q]): XZ => { const w = at(s.u + p, 0, q); return [w[0], w[2]]; }), 0, s.top);
      m.position.y = y;
      return { m, from };
    });
    const podium = set.mesh({ screen, width: 2.2, color: 0xf4f7ff });

    // Three men, three lines, as everywhere in this game. When the two raise their fists their lines grow. The third
    // line leaves when the words come to the monument, as Peter Norman asked.
    const stand = T[0]! + 1.9;
    const raise = T[0]! + 5.2;
    const men = new LineSet();
    const man = (u: number, foot: number, head: number, fist: number | null, late: number, o: LineTiming = {}) => {
      men.line(at(u, foot, 0), at(u, head, 0), { from: stand + late, to: stand + late + 1.1, width: 1.7, ...o });
      if (fist) men.line(at(u, head, 0), at(u, fist, 0), { from: raise + late, to: raise + late + 1.5, width: 1.7, ...o });
    };
    const leaves = T[1]! + 2.2;
    man(0.4, 1.2, 5.0, 6.0, 0);
    man(-2.12, 0.55, 4.4, 5.0, 0.35);
    man(2.12, 0.55, 4.25, null, 0.7, { leave: [leaves, leaves + 2.2] });
    const lines = men.mesh({ screen, width: 2.6, color: 0xffffff });

    const top = glow([at(1.24, 0.565, -1), at(3.0, 0.565, -1), at(3.0, 0.565, 1), at(1.24, 0.565, 1), at(2.12, 0.565, 0)], [0, 1, 4, 1, 2, 4, 2, 3, 4, 3, 0, 4], [0.8, 0.88, 1], [0.45, 0.45, 0.45, 0.45, 1]);
    const beam = glow([at(1.24, 0.57, 0), at(3.0, 0.57, 0), at(3.0, 4.6, 0), at(1.24, 4.6, 0), at(2.12, 0.57, -1), at(2.12, 0.57, 1), at(2.12, 4.6, 1), at(2.12, 4.6, -1)], [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7], [0.55, 0.66, 0.85], [0.6, 0.6, 0, 0, 0.6, 0.6, 0, 0]);
    group.add(...solids.map((s) => s.m), podium, lines, top, beam);
    story.center = { x: cx, z: cz };
    story.length = Infinity;
    story.cues.length = 0;
    const local = (x: number, z: number): [number, number] => [(x - cx) * a[0] + (z - cz) * a[1], (x - cx) * b[0] + (z - cz) * b[1]];
    story.lift = (x, z) => {
      const [u, v] = local(x, z);
      return 0.55 * smooth(1.2, 0.8, Math.abs(u - 2.12)) * smooth(1.3, 0.9, Math.abs(v));
    };
    story.arrived = (x, z) => {
      const [u, v] = local(x, z);
      return Math.abs(u - 2.12) < 0.85 && Math.abs(v) < 0.9;
    };
    // The steps that are taken cannot be walked through.
    story.keepOut = (x, z) => {
      const [u, v] = local(x, z);
      const r = 0.35;
      const [u0, u1] = [-3.02 - r, 1.225 + r * 0.4];
      if (u <= u0 || u >= u1 || Math.abs(v) >= 1 + r) return [x, z];
      const out = [u - u0, u1 - u, 1 + r - Math.abs(v)];
      const k = out.indexOf(Math.min(...out));
      const [nu, nv] = k === 0 ? [u0, v] : k === 1 ? [u1, v] : [u, Math.sign(v || 1) * (1 + r)];
      return [cx + a[0] * nu + b[0] * nv, cz + a[1] * nu + b[1] * nv];
    };
    story.update = (t, p) => {
      podium.material.uniforms.uClock!.value = t;
      lines.material.uniforms.uClock!.value = t;
      for (const { m, from } of solids) {
        m.scale.y = Math.max(0.001, smooth(from + 0.2, from + 1.5, t));
        m.updateMatrixWorld();
      }
      const [u, v] = local(p.x, p.z);
      const here = smooth(3, 0.8, Math.hypot(u - 2.12, v));
      const on = smooth(leaves + 0.8, leaves + 3.6, t);
      top.material.uniforms.uAlpha!.value = on * (0.6 + 0.4 * here);
      beam.material.uniforms.uAlpha!.value = on * (0.5 - 0.3 * here);
    };
  } else {
    story.length = end + 0.8;
  }
  return story;
}
