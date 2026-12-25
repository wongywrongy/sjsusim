/**
 * From simulation steps to the bike that is drawn: smooth between steps, steering, small movements that sell it, and
 * the moves of getting on and off. No three.js and no player: give it the states of any body that has a bike.
 *
 *   const motion = new BikeMotion();
 *   const pose = motion.update(prev, now, alpha, dt);      once per frame; null while there is no bike to draw
 */
import { type PlayerState, wrapAngle } from '../player/state';
import { type RideState, rideSpeed, turnRate } from './state';
import { RIDE, SURFACES } from './tuning';

const L = RIDE.wheelbase;
const DEG = Math.PI / 180;
const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
export const smooth = (a: number, b: number, x: number): number => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
/** Share of the way toward a target in `dt`, with time constant `tau`. The same at any frame rate. */
export const ease = (dt: number, tau: number): number => 1 - Math.exp(-dt / tau);

/** Everything needed to draw one bike at one moment. Angles in radians, right is positive. */
export interface BikePose {
  /** Rear axle on the ground plane, and the lowest point of each wheel. */
  x: number;
  z: number;
  rearY: number;
  frontY: number;
  heading: number;
  lean: number;
  steer: number;
  /** Wheel travel in meters, and crank angle. */
  rolled: number;
  crank: number;
  /** Forward speed, m/s. */
  speed: number;
  /** 0..1: brake levers pulled, kickstand folded out. */
  brake: number;
  kickstand: number;
}

/** How a parked bike stands: on its kickstand, leaning left, bars turned a little. The model is built for this lean. */
export const PARKED = { lean: -7 * DEG, steer: -16 * DEG };

/** Seconds for the moves. The bike rolls out with the speed it had: 2 * 0.28 s matches `restPose` in physics.ts. */
const MOUNT_TIME = 0.34;
const DISMOUNT_TIME = 0.56;
/** A bike left closer than this comes to the rider from where it stands. Otherwise it swings in from behind. */
const FETCH = 3.5;

type Phase = 'none' | 'ridden' | 'parked';

export class BikeMotion {
  /** The last pose, reused every frame. */
  readonly pose: BikePose = { x: 0, z: 0, rearY: 0, frontY: 0, heading: 0, lean: 0, steer: 0, rolled: 0, crank: 0, speed: 0, brake: 0, kickstand: 0 };
  phase: Phase = 'none';
  private steer = 0;
  /** Wheel travel shown on top of the simulated travel: the roll-out after getting off. */
  private extra = 0;
  /** Where the bike came from, relative to where it should be, fading out over `moveTime`. */
  private readonly from = { ahead: 0, side: 0, rearY: 0, frontY: 0, heading: 0, lean: 0, steer: 0, kickstand: 0 };
  private moveAt = 1;
  private moveTime = 1;

  /** True while the bike is on its way to or from the rider. */
  get moving(): boolean {
    return this.moveAt < this.moveTime;
  }

  update(prev: PlayerState, now: PlayerState, alpha: number, dt: number): BikePose | null {
    const r = now.ride;
    if (!r) {
      this.phase = 'none';
      return null;
    }
    const phase: Phase = now.mode === 'ride' && !r.rest ? 'ridden' : 'parked';
    const target = phase === 'ridden' ? this.ridden(prev, now, r, alpha, dt) : this.parked(r);
    if (phase !== this.phase) {
      this.startMove(phase, target);
      this.phase = phase;
    }
    this.moveAt = Math.min(this.moveTime, this.moveAt + dt);
    return this.place(target, dt);
  }

  /** End a move at once. */
  settle(): void {
    this.moveAt = this.moveTime;
  }

  private readonly target: BikePose = { ...this.pose };

  private ridden(prev: PlayerState, now: PlayerState, r: RideState, alpha: number, dt: number): BikePose {
    const t = this.target;
    // The step before getting on has no riding pose to come from; then the bike is simply where it is.
    const p = prev.mode === 'ride' && prev.ride && !prev.ride.rest && prev.tick < now.tick ? prev.ride : r;
    const a = clamp(alpha, 0, 1);
    t.x = mix(prev.tick < now.tick ? prev.x : now.x, now.x, a);
    t.z = mix(prev.tick < now.tick ? prev.z : now.z, now.z, a);
    t.heading = p.heading + wrapAngle(r.heading - p.heading) * a;
    t.rearY = mix(p.rearY, r.rearY, a);
    t.frontY = mix(p.frontY, r.frontY, a);
    t.lean = mix(p.lean, r.lean, a);
    t.rolled = mix(p.rolled, r.rolled, a);
    t.crank = p.crank + wrapAngle(r.crank - p.crank) * a;
    const v = p === r ? rideSpeed(now) : mix(rideSpeed(prev), rideSpeed(now), a);
    t.speed = v;
    t.brake = mix(p.braking, r.braking, a);
    t.kickstand = 0;

    const turn = mix(turnRate(p), turnRate(r), a);
    const want = clamp(Math.sign(v || 1) * Math.atan2(L * turn, Math.max(Math.abs(v), 1)), -42 * DEG, 42 * DEG);
    this.steer += (want - this.steer) * ease(dt, 0.06);
    const pace = Math.abs(v);
    const pedal = mix(p.pedalling, r.pedalling, a);
    // Slow bikes weave, rough ground shakes the bars, and hard pedalling rocks the bike from side to side.
    const time = r.time - (1 - a) / 60;
    const weave = 2.4 * DEG * smooth(0.25, 0.9, pace) * (1 - smooth(1.2, 3.6, pace)) * (0.3 + 0.7 * pedal) * (Math.sin(time * 6.3) + 0.5 * Math.sin(time * 10.1 + 1));
    const down = r.frontAir === 0;
    const rough = down ? SURFACES[r.surface].rough : 0;
    const shake = 0.55 * DEG * rough * smooth(0.6, 6, pace) * Math.sin(t.rolled * 41) * Math.sin(t.rolled * 26.3 + 2);
    t.steer = this.steer + weave + shake;
    t.lean += 2.0 * DEG * pedal * Math.sin(t.crank) * Math.max(smooth(8.4, 10.5, pace), 0.55 * (1 - smooth(2.5, 5, pace)) * smooth(0.4, 1.2, pace));
    return t;
  }

  private parked(r: RideState): BikePose {
    const t = this.target;
    const at = r.rest;
    if (at) {
      t.x = at.x;
      t.z = at.z;
      t.rearY = at.rearY;
      t.frontY = at.frontY;
      t.heading = at.heading;
    } else {
      // Taken out of the ride mode by someone who does not know about bikes (teleport, fly): it stays where it was.
      const last = this.phase === 'none' ? null : this.pose;
      t.x = last?.x ?? r.fx - Math.sin(r.heading) * L;
      t.z = last?.z ?? r.fz + Math.cos(r.heading) * L;
      t.rearY = r.rearY;
      t.frontY = r.frontY;
      t.heading = r.heading;
    }
    t.lean = PARKED.lean;
    t.steer = PARKED.steer;
    t.rolled = r.rolled;
    t.crank = r.crank;
    t.speed = 0;
    t.brake = 0;
    t.kickstand = 1;
    return t;
  }

  private startMove(phase: Phase, t: BikePose): void {
    const f = this.from;
    const last = this.pose;
    this.moveAt = 0;
    this.moveTime = phase === 'ridden' ? MOUNT_TIME : DISMOUNT_TIME;
    const sin = Math.sin(t.heading);
    const cos = -Math.cos(t.heading);
    const dx = last.x - t.x;
    const dz = last.z - t.z;
    const near = this.phase !== 'none' && Math.hypot(dx, dz) < FETCH && Math.abs(last.rearY - t.rearY) < 1.5;
    if (near) {
      f.ahead = dx * sin + dz * cos;
      f.side = -dx * cos + dz * sin;
      f.rearY = last.rearY - t.rearY;
      f.frontY = last.frontY - t.frontY;
      f.heading = wrapAngle(last.heading - t.heading);
      f.lean = last.lean - t.lean;
      f.steer = last.steer - t.steer;
      f.kickstand = last.kickstand - t.kickstand;
    } else if (phase === 'ridden') {
      f.ahead = -1.25;
      f.side = 0.22;
      f.lean = 14 * DEG;
      f.rearY = f.frontY = f.heading = f.steer = f.kickstand = 0;
    } else {
      this.moveAt = this.moveTime; // it has been standing there all along
    }
  }

  private place(t: BikePose, dt: number): BikePose {
    const o = this.pose;
    const k = this.moveTime > 0 ? clamp(this.moveAt / this.moveTime, 0, 1) : 1;
    const f = this.from;
    // `out` starts at full speed and brakes evenly, `soft` starts and ends at rest.
    const out = (1 - k) * (1 - k);
    const soft = 1 - smooth(0, 1, k);
    const late = 1 - smooth(0.35, 0.95, k);
    const off = this.phase === 'parked';
    const ahead = f.ahead * out;
    const side = f.side * (off ? soft : out);
    const sin = Math.sin(t.heading);
    const cos = -Math.cos(t.heading);
    const x = t.x + sin * ahead - cos * side;
    const z = t.z + cos * ahead + sin * side;
    if (off && k < 1 && dt > 0) {
      const made = (x - o.x) * sin + (z - o.z) * cos;
      this.extra += made;
      o.speed = made / dt;
    } else {
      o.speed = t.speed;
    }
    o.x = x;
    o.z = z;
    o.rearY = t.rearY + f.rearY * soft;
    o.frontY = t.frontY + f.frontY * soft;
    o.heading = wrapAngle(t.heading + f.heading * soft);
    o.lean = t.lean + f.lean * (off ? late : out);
    o.steer = t.steer + f.steer * (off ? late : out);
    o.kickstand = clamp(t.kickstand + f.kickstand * (off ? late : 1 - smooth(0, 0.6, k)), 0, 1);
    o.rolled = t.rolled + this.extra;
    o.crank = t.crank;
    o.brake = t.brake;
    return o;
  }
}
