import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { type ClipFile, Motions } from '../motion';
import { type JointFile, Rig } from '../rig';
import { type LookPlan, clothesOf, freeTop, looksOf } from '../clothes';
import { type MoveFile, strike } from '../life/moves';
import { newPose } from '../motion';
import { Acting } from './motion';
import { STUDENT, WEAR } from './recipe';

const bin = readFileSync('public/data/people/clips.bin');
const motions = new Motions(JSON.parse(readFileSync('public/data/people/clips.json', 'utf8')) as ClipFile, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.length) as ArrayBuffer);
const file = JSON.parse(readFileSync('public/models/people/next/pieces.json', 'utf8')) as { joints: JointFile[]; pieces: Record<string, { lods: [number, number][] }> };
const rig = new Rig(file.joints);
const acting = new Acting(rig, motions, WEAR);

/** How far a standing foot slides over the ground in one round, meters. */
function slide(name: string): number {
  const clip = motions.clip(name);
  let worst = 0;
  for (const s of ['l', 'r'] as const) {
    let first: number[] | null = null;
    const down = clip.down![s];
    for (let f = 0; f < clip.frames * 2; f++) {
      const g = f % clip.frames;
      // The first and the last frame on the ground are where the hold fades in and out.
      const inside = [-2, -1, 0, 1, 2].every((k) => down[(g + k + clip.frames * 2) % clip.frames] === '1');
      if (!inside) { first = null; continue; }
      acting.play(name, f / clip.frames, 0);
      const p = rig.at(`foot_${s}`);
      const z = p[2] + (clip.stride[2] * rig.leg * f) / clip.frames;
      if (first) worst = Math.max(worst, Math.hypot(p[0] - first[0]!, z - first[1]!));
      else first = [p[0], z];
    }
  }
  return worst;
}

describe('the new people', () => {
  it('has every piece of the student, lighter from version to version', () => {
    const sum = [0, 1, 2, 3].map((k) => STUDENT.pieces.reduce((n, p) => n + file.pieces[p]!.lods[k]![1] / 3, 0));
    expect(sum[0]).toBeLessThan(21000);
    expect(sum[1]).toBeLessThan(6500);
    expect(sum[2]).toBeLessThan(2150);
    expect(sum[3]).toBeLessThan(660);
  });
  it('keeps a standing foot where it is while walking', () => expect(slide('walk')).toBeLessThan(0.012));
  it('keeps both feet still while the weight shifts', () => {
    const at: number[][] = [];
    for (let t = 0; t < 40; t += 0.5) (acting.play('idle', 0.2, t), at.push([...rig.at('foot_l'), ...rig.at('foot_r')]));
    for (const p of at) p.forEach((x, i) => expect(Math.abs(x - at[0]![i]!)).toBeLessThan(0.004));
  });
  it('moves the hips from leg to leg', () => {
    const x: number[] = [];
    for (let t = 0; t < 40; t += 0.5) (acting.play('idle', 0.2, t), x.push(rig.at('pelvis')[0]));
    expect(Math.max(...x) - Math.min(...x)).toBeGreaterThan(0.035);
  });
  it('does not jump between two pictures', () => {
    for (const name of ['idle', 'walk', 'run_f', 'sit_down', 'stand_up']) {
      const clip = motions.clip(name);
      const n = Math.round(clip.seconds * 60);
      let last: number[] | null = null;
      for (let f = 0; f <= n; f++) {
        acting.play(name, f / n, f / 60);
        const now = ['foot_l', 'foot_r', 'hand_l', 'hand_r', 'head', 'pelvis'].flatMap((b) => rig.at(b));
        // 9 m/s is what a runner's foot does on its way forward.
        if (last) for (let i = 0; i < now.length; i++) expect(Math.abs(now[i]! - last[i]!), `${name} at ${f / n}, number ${i}`).toBeLessThan(name === 'run_f' ? 0.16 : 0.075);
        last = now;
      }
    }
  });
  it('sits with the feet under the knees and the hands on the thighs', () => {
    for (const r of [0, 0.3, 0.7]) {
      acting.play('sit', r, 0);
      const [l, k, h, w] = ['foot_l', 'calf_l', 'thigh_l', 'hand_l'].map((b): number[] => rig.at(b)) as [number[], number[], number[], number[]];
      expect(Math.abs(l[0]! - rig.at('foot_r')[0]!)).toBeLessThan(0.26);
      const t = (w[2]! - h[2]!) / (k[2]! - h[2]!);
      const thigh = h[1]! + (k[1]! - h[1]!) * t;
      expect(t).toBeGreaterThan(0.3);
      expect(t).toBeLessThan(0.8);
      expect(w[1]! - thigh).toBeGreaterThan(0.1);
      expect(w[1]! - thigh).toBeLessThan(0.16);
    }
  });

  // ---------- in the crowd ----------
  const moves = (JSON.parse(readFileSync('public/data/people/moves.json', 'utf8')) as MoveFile).moves;
  const plan = (JSON.parse(readFileSync('public/data/people/crowd.json', 'utf8')) as { looks: LookPlan[] }).looks;
  const BONES = ['foot_l', 'foot_r', 'hand_l', 'hand_r', 'head', 'pelvis'];
  const soles = () => {
    const out = [0, 0, 0], low: number[] = [];
    for (const [s, k] of [['l', 1], ['r', -1]] as const)
      for (const [bone, p] of [[`foot_${s}`, WEAR.heel], [`ball_${s}`, WEAR.toe]] as const) (rig.point(out, bone, p[0] * k, p[1], p[2]), low.push(out[1]!));
    return Math.min(...low);
  };
  it('changes nobody else when somebody gets the new look', () => {
    const [now, before] = [looksOf(plan, 'some'), looksOf(plan, 'old')];
    let fresh = 0;
    for (let id = 0; id < 1200; id++) {
      const a = clothesOf(now, id), b = clothesOf(before, id);
      expect(a.look).toBe(b.look);
      if (now[a.look]!.next) fresh++;
      else expect(a.tints).toEqual(b.tints);
    }
    expect(fresh).toBeGreaterThan(60);
  });
  it('finds a top nobody else in view has on, as long as there is one', () => {
    const l = looksOf(plan, 'some').find((x) => x.next)!, taken = new Set<number>();
    for (let id = 0; id < l.top.length; id++) taken.add(freeTop(l, id, parseInt(l.top[Math.floor(id / 3)]!, 16), taken));
    expect(taken.size).toBe(l.top.length);
  });
  it('comes round to where it began while standing about', () => {
    for (const name of ['idle', 'idle_b', 'phone_talk', 'arms_folded', 'listen']) {
      const at = [0, 1].map((t) => (acting.standing(name, t), BONES.flatMap((b) => rig.at(b))));
      at[0]!.forEach((x, i) => expect(Math.abs(x - at[1]![i]!), `${name}, number ${i}`).toBeLessThan(0.012));
    }
  });
  it('has its soles on the ground in everything people do on their feet', () => {
    const pose = newPose();
    for (const [name, m] of Object.entries(moves)) {
      if (m.seat || m.kneel) continue;
      for (let t = 0; t < 1; t += 0.05) {
        strike(motions, rig, m, t, pose);
        acting.finish(pose, m, t);
        expect(soles(), `${name} at ${t}`).toBeGreaterThan(-0.02);
        if (!m.walk) expect(soles(), `${name} at ${t}`).toBeLessThan(0.01);
      }
    }
  });
  it('leaves hands that are busy where they are', () => {
    const pose = newPose();
    for (const [name, m] of Object.entries(moves))
      for (let t = 0; t < 1; t += 0.1) {
        strike(motions, rig, m, t, pose);
        const hip = rig.at('pelvis'), was = (['l', 'r'] as const).map((s) => rig.at(`hand_${s}`));
        acting.finish(pose, m, t);
        const up = rig.at('pelvis')[1] - hip[1];
        (['l', 'r'] as const).forEach((s, i) => {
          if (!m[s]) return;
          const now = rig.at(`hand_${s}`);
          expect(Math.hypot(now[0] - was[i]![0], now[1] - up - was[i]![1], now[2] - was[i]![2]), `${name}, ${s} at ${t}`).toBeLessThan(0.01);
        });
      }
  });
});
