/**
 * Dusk Run, the rules. Plain data and one fixed step: `stepRun(run, command, world, field, dt)`.
 * No three.js, no DOM, no clocks, no randomness, so the browser, the test bots and a future server all agree.
 *
 * You ride. You carry a light, and darkness eats it, faster the faster you go. A lamp you sweep past for the first time
 * feeds it, more the closer you pass, and gives you speed. A thread of light hangs between the last lamp and you;
 * reaching the next lamp sets it for good. Lamps that already burn give nothing new, but beside them the light holds. If
 * it dies in the dark the thread is lost, and any burning lamp will light you again: a new line.
 * Lamps wake the buildings around them. When every quarter is awake Tower Hall calls, the light stops fading, and the
 * run ends at its walls.
 */
import { newMoveResult } from '../../../src/player/collision';
import type { PlayerWorld } from '../../../src/player/sim';
import { type PlayerCommand, wrapAngle } from '../../../src/player/state';
import { type Field, distToRings } from './campus';

export const TUNE = {
  // ---------- the ride ----------
  /** m/s without any flow, and what a full flow adds. */
  cruise: 7,
  flowSpeed: 5.5,
  push: 6.5,
  coast: 0.28,
  brake: 12,
  /** Sideways m/s2 the wheels hold: paving, lawn. */
  grip: 17,
  gripLawn: 11,
  maxTurn: 3.4,
  /** How fast keys turn the view, rad/s. */
  steer: 2.3,
  /** Top speed on grass, as a share. */
  lawn: 0.6,
  radius: 0.45,
  // ---------- the light ----------
  /** Seconds a full light lasts in the dark, up to cruising speed. */
  life: 9.5,
  /** Speed is wind on the flame: at full flow it burns this much faster. Danger for the quick, mercy for the slow. */
  wind: 1,
  /**
   * Burning lamps are safe ground: beside one the light jumps back up to `relight` and then fills slowly, both per
   * second. What that light carries is longer than any gap between neighbouring lamps, so nobody can be stranded.
   */
  poolRise: 2,
  poolFill: 0.3,
  /** A lamp takes the light from this far; closer than `near` is a perfect pass. */
  reach: 6.4,
  near: 1.4,
  feed: 0.3,
  feedNear: 0.55,
  relight: 0.8,
  // ---------- flow ----------
  flow: 0.05,
  flowNear: 0.11,
  /** Lost per second once nothing new has been lit for `flowHold` seconds. */
  flowFade: 0.13,
  flowHold: 2.2,
  kick: 1,
  /** How close to Tower Hall's walls the light has to come. */
  towerReach: 9,
};

export type RunEvent =
  | { type: 'lamp'; lamp: number; close: number; chain: number }
  | { type: 'near'; lamp: number }
  | { type: 'wake'; block: number }
  | { type: 'join'; block: number; joined: number }
  | { type: 'call' }
  | { type: 'out'; path: number[]; line: number }
  | { type: 'relight'; lamp: number }
  | { type: 'bump'; force: number }
  | { type: 'finish' };

/** A finished stretch of light between two lamps. `path` is x, z, x, z... as ridden. */
export interface Thread {
  line: number;
  from: number;
  to: number;
  path: number[];
  time: number;
}

export interface Run {
  /** Seconds since the first push. */
  time: number;
  started: boolean;
  x: number;
  y: number;
  z: number;
  heading: number;
  /** Where the view points: the command's yaw plus what the steering keys added. */
  aim: number;
  bias: number;
  steer: number;
  speed: number;
  /** Signed turn rate, rad/s: the view leans with it. */
  turn: number;
  /** 0..1, how hard the board is being slid round a corner. */
  slide: number;
  onLawn: boolean;

  light: number;
  flow: number;
  sinceLamp: number;
  /** Per lamp: the line that lit it, or -1. */
  lit: number[];
  litAt: number[];
  fed: number[];
  order: number[];
  /** Lines started so far minus one. 0 = still on the first line. */
  line: number;
  chain: number;
  /** The lamp the thread hangs from, or -1 while the light is out. */
  last: number;
  live: number[];
  threads: Thread[];

  /** Per block: lamps lit, and the time it woke or -1. */
  count: number[];
  wokeAt: number[];
  joined: number;
  called: boolean;
  /** Finish time, or -1. */
  done: number;

  distance: number;
  darkTime: number;
  bumps: number;
  bestChain: number;
}

export function createRun(field: Field, groundAt: (x: number, z: number) => number): Run {
  const n = field.lamps.length;
  const { x, z, yaw } = field.start;
  return {
    time: 0, started: false, x, y: groundAt(x, z), z, heading: yaw, aim: yaw, bias: 0, steer: 0, speed: 0, turn: 0, slide: 0, onLawn: false,
    light: 1, flow: 0, sinceLamp: 0,
    lit: new Array<number>(n).fill(-1), litAt: new Array<number>(n).fill(-1), fed: new Array<number>(n).fill(0), order: [],
    line: 0, chain: 0, last: -1, live: [x, z], threads: [],
    count: new Array<number>(field.blocks.length).fill(0), wokeAt: new Array<number>(field.blocks.length).fill(-1), joined: 0, called: false, done: -1,
    distance: 0, darkTime: 0, bumps: 0, bestChain: 0,
  };
}

const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);
const smooth = (a: number, b: number, v: number) => {
  const t = clamp((v - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const hit = newMoveResult();

/** Advance one fixed step. Returns what happened, for sound and pictures. */
export function stepRun(r: Run, cmd: PlayerCommand, world: PlayerWorld, field: Field, dt: number): RunEvent[] {
  const events: RunEvent[] = [];
  if (r.done >= 0) {
    r.speed *= Math.exp(-1.6 * dt);
    ride(r, 0, 0, cmd, world, field, dt, events);
    return events;
  }
  const push = clamp(cmd.moveZ, -1, 1);
  const steer = clamp(cmd.moveX, -1, 1);
  if (!r.started && (push > 0.05 || Math.abs(steer) > 0.05)) r.started = true;
  ride(r, push, steer, cmd, world, field, dt, events);
  if (!r.started) return events;
  r.time += dt;
  carry(r, field, dt, events);
  return events;
}

// ---------- the ride: a board with momentum that goes where you look while you push ----------

function ride(r: Run, push: number, steer: number, cmd: PlayerCommand, world: PlayerWorld, field: Field, dt: number, events: RunEvent[]): void {
  const T = TUNE;
  r.onLawn = field.lawnAt(r.x, r.z) === 1;
  const grip = r.onLawn ? T.gripLawn : T.grip;

  // Keys turn the view about as fast as the wheels can follow, so the two never drift far apart.
  r.steer += (steer - r.steer) * (1 - Math.exp(-(steer === 0 ? 14 : 9) * dt));
  const keyRate = Math.min(T.steer, (grip * 1.15) / Math.max(4, r.speed));
  const ahead = wrapAngle(cmd.yaw + r.bias - r.heading);
  if (Math.abs(r.steer) > 0.001 && Math.sign(r.steer) * ahead < 1.15) r.bias = wrapAngle(r.bias + r.steer * keyRate * dt);
  r.aim = wrapAngle(cmd.yaw + r.bias);

  // Pushing (or steering by key) turns the board toward the view. Coasting leaves the view free to look around.
  const err = wrapAngle(r.aim - r.heading);
  const steering = push > 0.05 || push < -0.05 || Math.abs(r.steer) > 0.05;
  r.slide = steering ? smooth(0.5, 1.5, Math.abs(err)) * smooth(3, 7, r.speed) : 0;
  const maxTurn = Math.min(r.speed < 2.5 ? 6 : T.maxTurn, (grip / Math.max(2.4, r.speed)) * (1 + 0.95 * r.slide));
  const want = steering ? clamp(err * 7, -maxTurn, maxTurn) : 0;
  r.turn += (want - r.turn) * (1 - Math.exp(-16 * dt));
  r.heading = wrapAngle(r.heading + r.turn * dt);

  // Speed.
  const top = (T.cruise + T.flowSpeed * r.flow) * (r.onLawn ? T.lawn : 1);
  if (push < -0.05) r.speed = Math.max(0, r.speed - T.brake * -push * dt);
  else if (push > 0.05) {
    if (r.speed < top * push) r.speed = Math.min(top * push, r.speed + Math.min(T.push, (top * push - r.speed) * 1.7 + 0.6) * dt);
    else r.speed += (top * push - r.speed) * (1 - Math.exp(-(r.onLawn ? 1.9 : 0.55) * dt));
  } else r.speed *= Math.exp(-(T.coast + (r.onLawn ? 0.9 : 0)) * dt);
  r.speed = Math.max(0, r.speed - r.slide * 8.5 * dt - Math.abs(r.turn) * r.speed * 0.035 * dt);

  // Move, and slide along whatever is in the way.
  const b = world.bounds;
  const sx = Math.sin(r.heading);
  const sz = -Math.cos(r.heading);
  const tx = clamp(r.x + sx * r.speed * dt, b.minX, b.maxX);
  const tz = clamp(r.z + sz * r.speed * dt, b.minZ, b.maxZ);
  world.collision.move(r.x, r.z, tx - r.x, tz - r.z, T.radius, hit);
  if (hit.hit) {
    const into = -(sx * hit.nx + sz * hit.nz) * r.speed;
    if (into > 0.3) {
      // Turn along the wall and keep what is left; a square hit costs nearly everything. Once slow, the way along is
      // the one you look: that is how a rider gets out of a corner.
      const ax = r.speed > 3.5 ? sx : Math.sin(r.aim);
      const az = r.speed > 3.5 ? sz : -Math.cos(r.aim);
      const along = ax * -hit.nz + az * hit.nx >= 0 ? 1 : -1;
      const wx = -hit.nz * along;
      const wz = hit.nx * along;
      const keep = Math.max(0, sx * wx + sz * wz);
      if (into > 3.5) {
        r.bumps++;
        r.flow *= 0.45;
        if (r.light > 0) r.light = Math.max(0.02, r.light - 0.1);
        events.push({ type: 'bump', force: into });
      }
      r.speed *= keep * (into > 3.5 ? 0.8 : 0.97);
      r.heading = Math.atan2(wx, -wz);
    }
  }
  const moved = Math.hypot(hit.x - r.x, hit.z - r.z);
  if (hit.hit) r.speed = Math.min(r.speed, moved / dt + 0.4);
  r.distance += moved;
  r.x = hit.x;
  r.z = hit.z;

  // Lamp posts are thin but solid: slip round them.
  for (const l of field.lamps) {
    const dx = r.x - l.x;
    const dz = r.z - l.z;
    if (Math.abs(dx) > 0.62 || Math.abs(dz) > 0.62) continue;
    const d = Math.hypot(dx, dz);
    if (d >= 0.62 || d < 1e-6) continue;
    const nx = l.x + (dx / d) * 0.62;
    const nz = l.z + (dz / d) * 0.62;
    if (world.collision.isFree(nx, nz, T.radius)) {
      r.x = nx;
      r.z = nz;
    }
  }
  r.y = world.groundAt(r.x, r.z);
}

// ---------- the light ----------

function carry(r: Run, field: Field, dt: number, events: RunEvent[]): void {
  const T = TUNE;
  r.sinceLamp += dt;
  if (r.sinceLamp > T.flowHold) r.flow = Math.max(0, r.flow - T.flowFade * dt);

  // The thread: a point every 0.8 m.
  if (r.light > 0) {
    const n = r.live.length;
    if (n < 2 || Math.hypot(r.x - r.live[n - 2]!, r.z - r.live[n - 1]!) > 0.8) r.live.push(round(r.x), round(r.z));
  }

  let pool = false;
  for (let i = 0; i < field.lamps.length; i++) {
    const l = field.lamps[i]!;
    const dx = l.x - r.x;
    const dz = l.z - r.z;
    if (dx > T.reach || dx < -T.reach || dz > T.reach || dz < -T.reach) continue;
    const d = Math.hypot(dx, dz);
    if (d > T.reach) continue;
    const close = clamp((T.reach - d) / (T.reach - T.near), 0, 1);

    if (r.lit[i] === -1) {
      if (r.light <= 0) continue;
      // Caught at the edge of reach, then fed more the closer the pass gets (below).
      r.lit[i] = r.line;
      r.litAt[i] = r.time;
      r.fed[i] = 0;
      r.order.push(i);
      r.chain++;
      r.bestChain = Math.max(r.bestChain, r.chain);
      r.light = Math.min(1, r.light + T.feed);
      r.flow = Math.min(1, r.flow + T.flow);
      r.speed += T.kick * 0.5;
      r.sinceLamp = 0;
      if (r.last >= 0 || r.threads.length === 0) r.threads.push({ line: r.line, from: r.last, to: i, path: [...r.live, l.x, l.z], time: r.time });
      r.last = i;
      r.live = [l.x, l.z, round(r.x), round(r.z)];
      events.push({ type: 'lamp', lamp: i, close, chain: r.chain });
      for (const b of field.blocksOf[i]!) {
        const block = field.blocks[b]!;
        r.count[b]!++;
        if (r.count[b]! < block.need || r.wokeAt[b]! >= 0) continue;
        r.wokeAt[b] = r.time;
        events.push({ type: 'wake', block: b });
        if (!block.quarter) continue;
        r.joined++;
        events.push({ type: 'join', block: b, joined: r.joined });
        if (r.joined === field.quarters.length) {
          r.called = true;
          events.push({ type: 'call' });
        }
      }
    } else if (r.light <= 0) {
      // Out: any burning lamp gives the light back, and a new line starts here.
      r.light = T.relight;
      r.line++;
      r.chain = 0;
      r.last = i;
      r.live = [l.x, l.z, round(r.x), round(r.z)];
      r.sinceLamp = 0;
      events.push({ type: 'relight', lamp: i });
    }
    pool = true;

    // The closer, the more it gives; only for the lamp just lit, and only once.
    if (i === r.last && r.lit[i] === r.line && close > r.fed[i]! && r.time - r.litAt[i]! < 3) {
      const more = close - r.fed[i]!;
      if (close >= 0.92 && r.fed[i]! < 0.92) events.push({ type: 'near', lamp: i });
      r.fed[i] = close;
      r.light = Math.min(1, r.light + T.feedNear * more);
      r.flow = Math.min(1, r.flow + T.flowNear * more);
      r.speed += T.kick * more;
    }
  }

  if (r.called) {
    // The whole campus burns: the ride home to Tower Hall is a victory lap. Nothing drains any more.
    r.light = 1;
    r.flow = Math.min(1, r.flow + dt * 0.5);
  } else if (r.light > 0) {
    if (pool) r.light = Math.min(1, r.light + (r.light < T.relight ? T.poolRise : T.poolFill) * dt);
    else r.light -= (dt / T.life) * (1 + T.wind * clamp((r.speed - T.cruise) / T.flowSpeed, 0, 1.3));
    if (r.light <= 0) {
      r.light = 0;
      r.flow = 0;
      r.chain = 0;
      r.last = -1;
      events.push({ type: 'out', path: r.live, line: r.line });
      r.live = [];
    }
  } else r.darkTime += dt;

  if (r.called && r.light > 0 && distToRings([field.tower.ring], r.x, r.z) < T.towerReach) {
    r.done = r.time;
    r.threads.push({ line: r.line, from: r.last, to: -1, path: [...r.live, r.x, r.z], time: r.time });
    r.live = [];
    events.push({ type: 'finish' });
  }
}

const round = (v: number) => Math.round(v * 100) / 100;

/** How much of the campus burns, 0..1. */
export function litShare(r: Run): number {
  return r.order.length / r.lit.length;
}
