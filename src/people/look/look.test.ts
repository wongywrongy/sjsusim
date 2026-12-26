import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { type ClipFile, Motions } from '../motion';
import { type JointFile, Rig } from '../rig';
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
    expect(sum[3]).toBeLessThan(620);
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
});
