/**
 * What the new people add to a motion from clips.json: feet that stay where they stand, the weight that goes from one leg
 * to the other, breathing, arms that clear baggy clothes, and hands that are hands. No three.js, no clock, nothing random:
 * the same time gives the same pose.
 */
import { B, COUNT } from '../bones';
import { type Curl, FLAT, RELAXED, curl, handFrame } from '../hands';
import { type Clip, type Motions, type Pose, newPose, sample } from '../motion';
import { type Arr, axis, mul, normalize } from '../quat';
import type { Rig } from '../rig';
import type { Move } from '../life/moves';

/** Half closed, thumb on the side of the index finger: a runner's hand. */
const FIST: Curl = [[0.75, 1.15, 0.7], [0.85, 1.2, 0.75], [0.9, 1.25, 0.8], [0.95, 1.25, 0.8]];
const SIDES = ['l', 'r'] as const;
/** Clips whose hands hold something or point somewhere: their fingers stay as they are. */
const BUSY = /phone|text|door|reach|wave|drink|write|lamp|arms/;
/** `run_f` is how people run on campus: short steps, 2.9 m/s. `jog` and `sprint` are for somebody who is late. */
const RUN = /jog|run|sprint/;
const SEAT = /^(sit|sit_talk|sit_down|stand_up)$/;
const STAND = /^(idle|idle_b|listen|talk)$/;

/** A round of somebody who only stands: the weight goes over once and comes back, with four breaths. Slow, so few pictures a second. */
const LONG = 17, PER_SECOND = 6;

/** One stay of a foot on the ground, in rounds; it may go past 1. Where the ankle is: x, and z at round 0 if the ground moves back. */
interface Stay { from: number; to: number; x: number; z: number }
interface Steps { l: Stay[]; r: Stay[]; lift: Float32Array; speed: number }

const q = new Float64Array(4), v = new Float64Array(3);
const ease = (a: number, b: number, x: number) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

export interface Wear {
  /** How far the outside of the trousers is from the middle of the body at the height of the hands, meters. */
  hip: number;
  /** From the thigh bone up to a wrist that rests on it. */
  lap: number;
  /** Two points under each shoe at rest (body space, left): heel and toe. */
  heel: readonly [number, number, number];
  toe: readonly [number, number, number];
}

export class Acting {
  private readonly steps = new Map<string, Steps>();
  private readonly rough = newPose();
  readonly pose = newPose();

  constructor(private readonly rig: Rig, private readonly motions: Motions, private readonly wear: Wear) {}

  /** Lowest point of a shoe in the pose the rig was solved for. */
  private sole(s: 'l' | 'r'): number {
    const k = s === 'l' ? 1 : -1;
    const { heel, toe } = this.wear;
    this.rig.point(v, `foot_${s}`, heel[0] * k, heel[1], heel[2]);
    const a = v[1]!;
    this.rig.point(v, `ball_${s}`, toe[0] * k, toe[1], toe[2]);
    return Math.min(a, v[1]!);
  }

  /** Goes once through a clip and notes when and where the feet stand. */
  private stepsOf(c: Clip): Steps {
    const known = this.steps.get(c.name);
    if (known) return known;
    const { rig } = this;
    const n = c.frames;
    const at = { l: new Float64Array(n * 2), r: new Float64Array(n * 2) };
    const low = new Float32Array(n);
    const speed = c.stride[2] * rig.leg;
    for (let f = 0; f < n; f++) {
      sample(this.rough, c, c.loop ? f / n : f / (n - 1));
      rig.solve(this.rough);
      for (const s of SIDES) {
        const p = rig.at(`foot_${s}`);
        at[s][f * 2] = p[0];
        at[s][f * 2 + 1] = p[2] + speed * (f / n);
      }
      low[f] = Math.min(this.sole('l'), this.sole('r'));
    }
    const out: Steps = { l: [], r: [], lift: new Float32Array(n), speed };
    const air: boolean[] = [];
    for (let f = 0; f < n; f++) air[f] = !!c.down && c.down.l[f] === '0' && c.down.r[f] === '0';
    // On the ground the lower shoe touches it. In the air: what the last and the next step needed, mixed.
    for (let f = 0; f < n; f++) {
      if (!air[f]) { out.lift[f] = -low[f]!; continue; }
      let a = 1, b = 1;
      while (air[(f - a + n * 4) % n] && a < n) a++;
      while (air[(f + b) % n] && b < n) b++;
      out.lift[f] = -(low[(f - a + n * 4) % n]! * b + low[(f + b) % n]! * a) / (a + b);
    }
    if (c.down && c.loop)
      for (const s of SIDES) {
        const d = c.down[s];
        for (let f = 0; f < n; f++) {
          if (d[f] !== '1' || d[(f + n - 1) % n] === '1') continue;
          let k = 0, x = 0, z = 0;
          while (d[(f + k) % n] === '1' && k < n) {
            const g = (f + k) % n;
            x += at[s][g * 2]!;
            z += at[s][g * 2 + 1]! + (f + k >= n ? speed : 0);
            k++;
          }
          if (k > 2) out[s].push({ from: f / n, to: (f + k - 1) / n, x: x / k, z: z / k });
        }
      }
    this.steps.set(c.name, out);
    return out;
  }

  standSeconds(name: string): number {
    return STAND.test(name) ? LONG : this.motions.clip(name).seconds;
  }
  static standFrames(motions: Motions, name: string): number {
    return STAND.test(name) ? LONG * PER_SECOND : Math.max(8, Math.round(motions.clip(name).seconds * PER_SECOND));
  }
  /** Standing about, 0 to 1 through a round that closes. */
  standing(name: string, t: number): Pose {
    const c = this.motions.clip(name), long = this.standSeconds(name);
    return this.play(name, t * Math.max(1, Math.round(long / c.seconds)), t * long);
  }

  /**
   * For a pose that life/moves.ts has put together and left the rig in: soles on the ground, feet that stay while walking,
   * free hands that hang outside the clothes with their fingers closed a little. Hands with a place to be stay there.
   */
  finish(pose: Pose, m: Move, t: number): void {
    const { rig } = this;
    const c = this.motions.clip(m.clip);
    if (m.walk) {
      const round = t + c.plant, steps = this.stepsOf(c);
      const f = (round - Math.floor(round)) * c.frames, g = Math.floor(f) % c.frames;
      pose.hips[1]! += (steps.lift[g]! * (1 - f + Math.floor(f)) + steps.lift[(g + 1) % c.frames]! * (f - Math.floor(f))) / rig.leg;
      rig.solve(pose);
      if (c.down) this.hold(steps, round - Math.floor(round), pose);
    } else if (!m.seat && !m.kneel) {
      pose.hips[1]! -= Math.min(this.sole('l'), this.sole('r')) / rig.leg;
      rig.solve(pose);
    }
    const free = SIDES.filter((s) => !m[s]);
    if (!m.upper && !BUSY.test(m.clip))
      for (const s of free) {
        curl(pose, s, RUN.test(m.clip) ? FIST : RELAXED, 0.9);
        this.thumb(s, 0.75, pose);
      }
    if (!m.seat && !/arms|text/.test(`${m.clip} ${m.upper}`)) this.arms(RUN.test(m.clip) ? 0.6 : 1, pose, free);
    rig.solve(pose);
  }

  /** The motion `name` at `round`, `seconds` on the person's own clock. The rig is solved for it afterwards. */
  play(name: string, round: number, seconds: number, who = 0): Pose {
    const { rig, pose } = this;
    const c = this.motions.clip(name);
    const steps = this.stepsOf(c);
    sample(pose, c, round);
    const run = RUN.test(name);

    // Hands first: they do not move anything else.
    if (!BUSY.test(name)) for (const s of SIDES) {
      const live = 0.08 * Math.sin((seconds * 4 * Math.PI) / LONG + (s === 'l' ? 0 : 2) + who);
      curl(pose, s, run ? FIST : RELAXED, run ? 0.75 : 0.95 + live * 0.5);
      this.thumb(s, run ? 0.9 : 0.75);
    } else if (/reach|door/.test(name)) for (const s of SIDES) curl(pose, s, FLAT, 0.3);

    // Height: the lower shoe is on the ground.
    const f = c.loop ? (round - Math.floor(round)) * c.frames : Math.max(0, Math.min(1, round)) * (c.frames - 1);
    const g = Math.min(c.frames - 1, Math.floor(f)), h = c.loop ? (g + 1) % c.frames : Math.min(c.frames - 1, g + 1);
    const lift = steps.lift[g]! * (1 - f + g) + steps.lift[h]! * (f - g);
    pose.hips[1]! += lift / rig.leg;
    rig.solve(pose);

    if (STAND.test(name)) this.stand(seconds, who);
    else if (c.loop && c.down) this.hold(steps, round - Math.floor(round));
    if (SEAT.test(name)) this.seat(name !== 'sit_talk');
    if (name === 'run_f') this.upright(0.10);
    this.arms(run ? 0.6 : /sit|stand_up|arms/.test(name) ? 0 : 1);
    return pose;
  }

  /** Weight on one leg, then on the other; a breath; the feet stay. */
  private stand(seconds: number, who: number): void {
    const { rig, pose } = this;
    const feet = SIDES.map((s) => rig.at(`foot_${s}`));
    // Seven to ten seconds on a leg, a second and a half to change.
    const t = seconds / 8.5 + who * 0.37;
    const k = Math.floor(t);
    const go = ease(0.82, 1, t - k);
    const side = (k % 2 ? -1 : 1) * (1 - 2 * go);
    pose.hips[0]! += (0.024 * side) / rig.leg;
    pose.hips[1]! -= 0.006 / rig.leg;
    const tilt = (bone: string, ax: number, ay: number, az: number, a: number) => {
      axis(q, 0, ax, ay, az, a);
      rig.turn(pose, bone, q);
      rig.solve(pose);
    };
    rig.solve(pose);
    // The hip over the standing leg goes up, the shoulders level out again.
    tilt('pelvis', 0, 0, 1, 0.045 * side);
    tilt('spine_02', 0, 0, 1, -0.055 * side);
    tilt('neck_01', 0, 0, 1, 0.012 * side);
    const breath = Math.sin((seconds * 8 * Math.PI) / LONG + who);
    tilt('spine_03', 1, 0, 0, -0.012 * breath);
    feet.forEach((p, i) => rig.reach(pose, i ? 'foot_r' : 'foot_l', p[0], p[1], p[2], 1));
    rig.solve(pose);
  }

  /** Feet under the hips instead of wide apart, and the hands on the thighs as soon as there is a lap. */
  private seat(hands: boolean): void {
    const { rig, pose } = this;
    const hip = rig.at('pelvis');
    for (const s of SIDES) {
      const p = rig.at(`foot_${s}`);
      rig.reach(pose, `foot_${s}`, hip[0] + (s === 'l' ? 0.115 : -0.115), p[1], p[2], 1);
    }
    rig.solve(pose);
    const lap = hands ? ease(0.80, 0.60, hip[1]) : 0;
    if (!lap) return;
    for (const s of SIDES) {
      const k = s === 'l' ? 1 : -1;
      const a = rig.at(`thigh_${s}`), b = rig.at(`calf_${s}`);
      const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]] as const;
      const long = Math.hypot(...d);
      const [x, y, z] = [d[0] / long, d[1] / long, d[2] / long];
      // Up from the thigh, square to it.
      const n = Math.hypot(-x * y, 1 - y * y, -z * y) || 1;
      const up = [(-x * y) / n, (1 - y * y) / n, (-z * y) / n] as const;
      const at = [0, 1, 2].map((i) => a[i]! + d[i]! * 0.55 + up[i]! * this.wear.lap) as [number, number, number];
      rig.reach(pose, `hand_${s}`, at[0] + 0.012 * k, at[1], at[2], lap, [0.55 * k, -0.35, -0.75]);
      rig.solve(pose);
      // Palm down, fingers toward the knee and a little inward.
      rig.aim(pose, `hand_${s}`, handFrame([x - 0.22 * k, y - 0.10, z], [-k, 0, -0.2]), lap);
    }
    rig.solve(pose);
  }

  private upright(a: number): void {
    const { rig, pose } = this;
    for (const bone of ['spine_01', 'spine_03']) {
      axis(q, 0, 1, 0, 0, -a / 2);
      rig.turn(pose, bone, q);
      rig.solve(pose);
    }
  }

  /** The head on top of the pose, radians: left and down are positive. The neck comes along part of the way. */
  look(yaw: number, pitch: number): void {
    if (!yaw && !pitch) return;
    const { rig, pose } = this;
    for (const [bone, share] of [['neck_01', 0.42], ['head', 0.58]] as const) {
      axis(q, 0, 0, 1, 0, yaw * share);
      rig.turn(pose, bone, q);
      rig.solve(pose);
      // Down is about the axis from ear to ear, which has turned already.
      axis(q, 0, Math.cos(yaw), 0, -Math.sin(yaw), pitch * share);
      rig.turn(pose, bone, q);
      rig.solve(pose);
    }
  }

  /** While a foot is down it moves back exactly as fast as the ground does. */
  private hold(steps: Steps, round: number, pose = this.pose): void {
    const { rig } = this;
    let any = false;
    for (const s of SIDES)
      for (const stay of steps[s])
        for (const r of [round, round + 1]) {
          const long = stay.to - stay.from;
          const edge = Math.min(0.045, long * 0.35);
          const much = Math.min(ease(stay.from - edge, stay.from + edge, r), 1 - ease(stay.to - edge, stay.to + edge, r));
          if (much <= 0) continue;
          const p = rig.at(`foot_${s}`);
          rig.reach(pose, `foot_${s}`, stay.x, p[1], stay.z - steps.speed * r, much);
          any = true;
        }
    if (any) rig.solve(pose);
  }

  /** Arms hang outside the hoodie and the trousers, never in them. */
  private arms(much: number, pose = this.pose, sides: readonly ('l' | 'r')[] = SIDES): void {
    if (!much) return;
    const { rig } = this;
    let any = false;
    for (const s of sides) {
      const k = s === 'l' ? 1 : -1;
      const h = rig.at(`hand_${s}`), e = rig.at(`lowerarm_${s}`), a = rig.at(`upperarm_${s}`);
      const hip = rig.at('pelvis');
      // Behind or in front of the body there is more room.
      const deep = 1 - ease(0.10, 0.24, Math.abs(h[2] - hip[2]));
      const want = this.wear.hip * (0.72 + 0.28 * deep);
      const miss = want - (h[0] - hip[0]) * k;
      if (miss <= 0 || h[1] > a[1] - 0.2) continue;
      const long = Math.max(0.3, a[1] - h[1]);
      axis(q, 0, 0, 0, 1, k * Math.min(0.35, (miss * 0.75) / long) * much);
      rig.turn(pose, `upperarm_${s}`, q);
      rig.solve(pose);
      axis(q, 0, 0, 0, 1, k * Math.min(0.25, (miss * 0.4) / Math.max(0.2, e[1] - h[1])) * much);
      rig.turn(pose, `lowerarm_${s}`, q);
      rig.solve(pose);
      any = true;
    }
    if (any) rig.solve(pose);
  }

  /** The thumb lies beside the index finger instead of standing off. */
  private thumb(s: 'l' | 'r', much: number, pose = this.pose): void {
    const k = s === 'l' ? 1 : -1;
    const bend = [0.30, 0.18, 0.22];
    for (let i = 0; i < 3; i++) {
      const b = B[`thumb_0${i + 1}_${s}`]! * 4;
      axis(q, 0, 0, 1, 0, k * -bend[i]! * much);
      mul(q, 0, pose.q as Arr, b, q, 0);
      for (let j = 0; j < 4; j++) pose.q[b + j] = q[j]!;
      normalize(pose.q as Arr, b);
    }
  }
}
export { COUNT };
