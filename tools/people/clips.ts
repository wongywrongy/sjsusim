/**
 * Turns downloaded animation files (Mesh2Motion, CC0) into the motions of the game's skeleton.
 *
 *   npx tsx tools/people/clips.ts         .tmp/people/dl/anim/*.glb -> public/data/people/clips.{json,bin}
 *
 * A clip is kept as the way each limb frame turns (src/people/bones.ts), relative to the bone above it, so one clip fits
 * every body. Hip movement is in leg lengths. Speeds are measured from the foot that stands on the ground.
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { type Node, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import { B, BONES, COUNT, PARENT, type RestJoints, type V3, legOf, restFrames } from '../../src/people/bones';
import type { Pose } from '../../src/people/motion';
import { Rig } from '../../src/people/rig';
import { type Arr, mul, mulInv, nlerp, normalize, rotate } from '../../src/people/quat';

const root = join(dirname(fileURLToPath(import.meta.url)), '../..');
const from = join(root, '.tmp/people/dl/anim');
const to = join(root, 'public/data/people');
const FPS = 24;

/** name in the game: [file, loops, moves]. `moves` clips get a stride. */
const CLIPS: Record<string, [file: string, loop: boolean, moves?: boolean]> = {
  idle: ['idle-subtle', true], idle_b: ['idle-a', true], listen: ['idle-listening', true], talk: ['idle-talking', true], phone_talk: ['idle-talkingphone', true], arms_folded: ['idle-foldarms', true], lamp: ['idle-torch', true],
  walk: ['walk', true, true], walk_f: ['walk-female', true, true], walk_easy: ['walk-relaxed', true, true], walk_formal: ['walk-formal', true, true], walk_text: ['texting-walk', true, true], walk_back: ['walk-backwards', true, true],
  jog: ['jog', true, true], run_f: ['run-female', true, true], sprint: ['sprint', true, true],
  jump_start: ['jump-start', false], jump_air: ['jump-air', true], jump_land: ['jump-land', false],
  sit_down: ['sitting-enter', false], sit: ['sitting-idle', true], sit_talk: ['sitting-talking', true], sit_write: ['sitting-writing', true], stand_up: ['sitting-exit', false],
  door: ['open-door', false], reach: ['interact', false], wave: ['greeting', false], nod: ['head-nod', false], drink: ['consume', false],
};

await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });

const source = (n: string) => n;
const rest = await io.read(join(from, '_skeleton.glb'));
const restNodes = new Map(rest.getRoot().listNodes().map((n) => [n.getName(), n]));
const head = (n: string): V3 => restNodes.get(n)!.getWorldTranslation() as unknown as V3;
const joints: RestJoints = Object.fromEntries(
  BONES.map((n) => {
    const s = n.slice(-2);
    const tail = /_03_[lr]$/.test(n) ? head(`${n.slice(0, -4)}04_leaf${s}`) : head(n);
    return [n, { head: head(source(n)), tail }];
  }),
);
const F = restFrames(joints);
const LEG = legOf(joints);
const restWorld = new Float64Array(COUNT * 4);
BONES.forEach((n, i) => restNodes.get(n)!.getWorldRotation().forEach((v, k) => (restWorld[i * 4 + k] = v)));

interface Track {
  t: Float32Array;
  v: ArrayLike<number>;
  width: number;
  step: boolean;
}
function sample(tr: Track, t: number, out: number[]): void {
  const { t: ts, v, width } = tr;
  let i = 0;
  while (i < ts.length - 2 && ts[i + 1]! <= t) i++;
  const j = Math.min(i + 1, ts.length - 1);
  const f = tr.step || j === i ? 0 : Math.max(0, Math.min(1, (t - ts[i]!) / (ts[j]! - ts[i]!)));
  if (width === 4) nlerp(out, 0, Array.from({ length: 4 }, (_, k) => v[i * 4 + k]!), 0, Array.from({ length: 4 }, (_, k) => v[j * 4 + k]!), 0, f);
  else for (let k = 0; k < 3; k++) out[k] = v[i * 3 + k]! * (1 - f) + v[j * 3 + k]! * f;
}

/**
 * The performer stands with feet and arms wide apart, which looks tense on slimmer people. Standing clips bring the feet
 * together to this many meters; in all calm clips the arms hang closer by this angle.
 */
const STANCE = 0.21;
const TUCK = (9 * Math.PI) / 180;
const STANDING = /^(idle|idle_b|listen|talk|phone_talk|arms_folded|lamp|wave|nod|drink|reach|door)$/;
const CALM = /^(idle|idle_b|listen|talk|walk|walk_f|walk_easy|walk_formal|walk_back|nod)$/;
const mannequin = new Rig(BONES.map((n, i) => ({ name: n, parent: PARENT[i]!, head: [...joints[n]!.head] as [number, number, number], tail: [...joints[n]!.tail] as [number, number, number] })));
function calm(name: string, pose: Pose): void {
  const r = mannequin.solve(pose);
  if (CALM.test(name))
    for (const s of ['l', 'r'] as const) {
      const a = (s === 'l' ? -1 : 1) * TUCK;
      r.turn(pose, `upperarm_${s}`, [0, 0, Math.sin(a / 2), Math.cos(a / 2)]);
    }
  if (STANDING.test(name)) {
    const [l, q] = [r.at('foot_l'), r.at('foot_r')];
    const apart = l[0] - q[0], mid = (l[0] + q[0]) / 2;
    const k = Math.min(1, STANCE / Math.max(0.01, apart)) / 2;
    r.reach(pose, 'foot_l', mid + apart * k, l[1], l[2]);
    r.reach(pose, 'foot_r', mid - apart * k, q[1], q[2]);
  }
}

/**
 * The performers move like fighters in a game, with bent knees and the chest forward. People on campus walk upright: the
 * hips go up until the leg they stand on is nearly straight, the feet stay where they are, and the back comes up.
 */
const UPRIGHT = /^(idle|idle_b|listen|talk|phone_talk|arms_folded|lamp|wave|nod|drink|reach|door|walk|walk_f|walk_easy|walk_formal|walk_text|walk_back)$/;
const KNEE = (8 * Math.PI) / 180;
const LEAN = (3.5 * Math.PI) / 180;
function upright(L: Float32Array, hips: Float32Array, frames: number, loop: boolean): void {
  const r = mannequin;
  const poses: Pose[] = Array.from({ length: frames }, (_, f) => ({ q: L.subarray(f * COUNT * 4, (f + 1) * COUNT * 4), hips: hips.subarray(f * 3, f * 3 + 3) }));
  const dist = (a: V3 | number[], b: V3 | number[]) => Math.hypot(a[0]! - b[0]!, a[1]! - b[1]!, a[2]! - b[2]!);
  const legs = poses.map((p) => {
    r.solve(p);
    const neck = r.at('neck_01'), hip = r.at('pelvis');
    return { lean: Math.atan2(neck[2] - hip[2], neck[1] - hip[1]), feet: (['l', 'r'] as const).map((k) => ({ hip: r.at(`thigh_${k}`), foot: r.at(`foot_${k}`), long: dist(r.at(`thigh_${k}`), r.at(`calf_${k}`)) + dist(r.at(`calf_${k}`), r.at(`foot_${k}`)) })) };
  });
  const low = Math.min(...legs.flatMap((l) => l.feet.map((q) => q.foot[1])));
  // How far up the hips can go before the knee of a leg is this straight.
  const room = (q: (typeof legs)[0]['feet'][0], bend: number) => {
    const d = q.long * Math.cos(bend / 2);
    const flat = Math.hypot(q.hip[0] - q.foot[0], q.hip[2] - q.foot[2]);
    return Math.sqrt(Math.max(0, d * d - flat * flat)) - (q.hip[1] - q.foot[1]);
  };
  const up = legs.map((l) => {
    const on = l.feet.filter((q) => q.foot[1] < low + 0.03);
    return Math.max(-0.01, Math.min(...(on.length ? on : l.feet).map((q) => room(q, KNEE))));
  });
  const at = (i: number) => (loop ? (i + frames) % frames : Math.max(0, Math.min(frames - 1, i)));
  const W = [0.4, 0.24, 0.06];
  const smooth = up.map((_, f) => W.reduce((s, w, k) => s + w * (k ? up[at(f - k)]! + up[at(f + k)]! : up[f]!), 0));
  const lean = legs.reduce((s, l) => s + l.lean, 0) / frames;
  // The turn starts above the pelvis, so it has to be larger than what the whole back gains.
  const back = Math.max(0, lean - LEAN) * 1.5;
  // Hips of a calm walker bob by a few centimeters, not more.
  const high = poses.map((p, f) => p.hips[1]! * LEG + smooth[f]!);
  const least = Math.min(...high), flat = Math.min(1, (0.055 * LEG) / Math.max(1e-6, Math.max(...high) - least));
  poses.forEach((p, f) => {
    p.hips[1] = (least + (high[f]! - least) * flat) / LEG;
    const [a, b] = legs[f]!.feet;
    r.solve(p);
    r.reach(p, 'foot_l', a!.foot[0], a!.foot[1], a!.foot[2]);
    r.reach(p, 'foot_r', b!.foot[0], b!.foot[1], b!.foot[2]);
    if (back > 0) {
      r.solve(p).turn(p, 'spine_01', [Math.sin(-back / 2), 0, 0, Math.cos(back / 2)]);
      r.solve(p).turn(p, 'neck_01', [Math.sin(back * 0.3), 0, 0, Math.cos(back * 0.3)]);
    }
  });
}

const header: Record<string, unknown> = {};
const chunks: Buffer[] = [];
let at = 0;
for (const [name, [file, loop, moves]] of Object.entries(CLIPS)) {
  const doc = await io.read(join(from, `${file}.glb`));
  const anim = doc.getRoot().listAnimations()[0]!;
  const tracks = new Map<Node, Record<string, Track>>();
  let end = 0;
  for (const c of anim.listChannels()) {
    const s = c.getSampler()!;
    const t = s.getInput()!.getArray() as Float32Array;
    const o = s.getOutput()!;
    const width = o.getElementSize();
    const v = new Float32Array(o.getCount() * width);
    const el: number[] = [];
    for (let i = 0; i < o.getCount(); i++) v.set(o.getElement(i, el), i * width);
    end = Math.max(end, t[t.length - 1]!);
    const node = c.getTargetNode()!;
    tracks.set(node, { ...tracks.get(node), [c.getTargetPath()!]: { t, v, width, step: s.getInterpolation() === 'STEP' } });
  }
  const nodes = new Map(doc.getRoot().listNodes().map((n) => [n.getName(), n]));
  const frames = Math.max(2, Math.round(end * FPS)) + (loop ? 0 : 1);
  const L = new Float32Array(frames * COUNT * 4);
  const hips = new Float32Array(frames * 3);
  const feet = { l: [] as V3[], r: [] as V3[] };
  const q: number[] = [], p: number[] = [];
  for (let f = 0; f < frames; f++) {
    const time = (f / (loop ? frames : frames - 1)) * end;
    const world = new Map<Node, { q: number[]; p: number[]; s: number[] }>();
    const place = (n: Node): { q: number[]; p: number[]; s: number[] } => {
      const known = world.get(n);
      if (known) return known;
      const tr = tracks.get(n);
      const lq = [...n.getRotation()], lp = [...n.getTranslation()], ls = [...n.getScale()];
      if (tr?.rotation) sample(tr.rotation, time, lq);
      if (tr?.translation) sample(tr.translation, time, lp);
      const up = n.getParentNode();
      let w = { q: lq, p: lp, s: ls };
      if (up) {
        const u = place(up);
        const wq = [0, 0, 0, 1], wp = [0, 0, 0];
        mul(wq, 0, u.q, 0, lq, 0);
        normalize(wq, 0);
        rotate(wp, 0, u.q, 0, lp[0]! * u.s[0]!, lp[1]! * u.s[1]!, lp[2]! * u.s[2]!);
        w = { q: wq, p: [wp[0]! + u.p[0]!, wp[1]! + u.p[1]!, wp[2]! + u.p[2]!], s: [u.s[0]! * ls[0]!, u.s[1]! * ls[1]!, u.s[2]! * ls[2]!] };
      }
      world.set(n, w);
      return w;
    };
    const C = new Float64Array(COUNT * 4);
    for (let i = 0; i < COUNT; i++) {
      const w = place(nodes.get(BONES[i]!)!);
      // How it has turned since rest, then the frame it had at rest.
      const inv = [-restWorld[i * 4]!, -restWorld[i * 4 + 1]!, -restWorld[i * 4 + 2]!, restWorld[i * 4 + 3]!];
      mul(q, 0, w.q, 0, inv, 0);
      mul(C, i * 4, q, 0, F as Arr, i * 4);
      if (PARENT[i]! < 0) L.set(C.subarray(i * 4, i * 4 + 4), (f * COUNT + i) * 4);
      else mulInv(L, (f * COUNT + i) * 4, C, PARENT[i]! * 4, C, i * 4);
      if (i === 0) for (let k = 0; k < 3; k++) hips[f * 3 + k] = (w.p[k]! - joints.pelvis!.head[k]!) / LEG;
    }
    if (STANDING.test(name) || CALM.test(name)) {
      const pose: Pose = { q: L.subarray(f * COUNT * 4, (f + 1) * COUNT * 4), hips: hips.subarray(f * 3, f * 3 + 3) };
      calm(name, pose);
    }
    for (const s of ['l', 'r'] as const) feet[s].push(world.get(nodes.get(`ball_${s}`)!)!.p as unknown as V3);
    void p;
  }
  if (UPRIGHT.test(name)) upright(L, hips, frames, loop);
  // The foot on the ground goes backward as fast as the person goes forward.
  let stride: V3 | undefined;
  let down: { l: number[]; r: number[] } | undefined;
  if (moves) {
    const v = [0, 0, 0];
    let n = 0;
    down = { l: [], r: [] };
    for (const s of ['l', 'r'] as const) {
      const low = Math.min(...feet[s].map((x) => x[1]));
      for (let f = 0; f < frames; f++) {
        const a = feet[s][f]!, b = feet[s][(f + 1) % frames]!;
        const planted = a[1] < low + 0.02 && b[1] < low + 0.02;
        down[s].push(planted ? 1 : 0);
        if (!planted) continue;
        for (let k = 0; k < 3; k++) v[k]! -= b[k]! - a[k]!;
        n++;
      }
    }
    stride = v.map((x) => +(((x / Math.max(1, n)) * frames) / LEG).toFixed(4)) as unknown as V3;
  }
  // Bones that hardly move in this clip are written once.
  const still: number[] = [];
  const parts: number[] = [];
  for (let i = 0; i < COUNT; i++) {
    let same = true;
    for (let f = 1; f < frames && same; f++) {
      let d = 0;
      for (let k = 0; k < 4; k++) d += L[(f * COUNT + i) * 4 + k]! * L[i * 4 + k]!;
      same = Math.abs(d) > 0.99999;
    }
    if (same) still.push(i);
    for (let f = 0; f < (same ? 1 : frames); f++) {
      const o = (f * COUNT + i) * 4;
      const sign = L[o + 3]! < 0 ? -1 : 1;
      for (let k = 0; k < 3; k++) parts.push(Math.round(L[o + k]! * sign * 32767));
    }
  }
  for (const x of hips) parts.push(Math.max(-32767, Math.min(32767, Math.round(x * 16000))));
  const b = Buffer.from(Int16Array.from(parts).buffer);
  header[name] = { at, frames, seconds: +end.toFixed(4), loop, still, ...(stride && { stride }), ...(down && { down: { l: down.l.join(''), r: down.r.join('') } }) };
  chunks.push(b);
  at += b.length;
  console.log(name.padEnd(12), file.padEnd(18), `${frames} frames`, stride ? `stride ${stride.map((x) => (x * LEG).toFixed(2)).join(' ')} m, ${((Math.hypot(stride[0], stride[2]) * LEG) / end).toFixed(2)} m/s` : '');
}
mkdirSync(to, { recursive: true });
writeFileSync(join(to, 'clips.json'), JSON.stringify({ about: 'Made by tools/people/clips.ts from Mesh2Motion animations (CC0).', fps: FPS, bones: BONES, hips: 16000, clips: header }));
writeFileSync(join(to, 'clips.bin'), Buffer.concat(chunks));
console.log(`${Object.keys(header).length} clips, ${(at / 1e6).toFixed(2)} MB; leg ${LEG.toFixed(3)} m, B.head ${B.head}`);
