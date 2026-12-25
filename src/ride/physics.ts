/**
 * How the bike moves. Pure TypeScript: the same (state, command, world) always gives the same result.
 *
 * Two movement modes for src/player/sim.ts:
 *   "ride"     on the bike
 *   "runout"   just hopped off: walking, but speed above a run is bled off by the legs instead of vanishing
 *
 * The bike is a rod between two axles, plus a circle for the frame. In one step:
 *   1. pedals, brakes, drag change the speed along the heading
 *   2. steering changes the turn rate; turn rate times speed is the lean
 *   3. the three circles move through `collision.move()`, which never lets one into a wall, and are then pulled back
 *      into a rod. What the walls took away is taken from the speed. If no legal pose is found, the bike stays put.
 *   4. each wheel rests on the ground, climbs an edge, or flies. Every meter climbed is paid from the speed.
 *
 * Energy only enters through the pedals, the hop and the rider heaving the bike over an edge (which needs pedalling).
 */
import { newMoveResult, type MoveResult } from '../player/collision';
import { type MovementMode, type PlayerWorld, getMode, registerMode } from '../player/sim';
import { FIXED_DT, PLAYER, type PlayerCommand, type PlayerState, wrapAngle } from '../player/state';
import { type OffReason, type RestPose, type RideEvent, type RideState, rideSpeed } from './state';
import { RIDE, SURFACES, type SurfaceId } from './tuning';
import { registerVehicle } from './vehicle';

const G = RIDE.gravity;
const L = RIDE.wheelbase;
const R = RIDE.wheelRadius;
const DEG = Math.PI / 180;

const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);
const toward = (v: number, to: number, by: number) => (v < to ? Math.min(to, v + by) : Math.max(to, v - by));
const smooth = (a: number, b: number, x: number) => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};

// ---------- the ground, as a wheel feels it ----------

/** A world that knows its surfaces. `surfaceAt` is optional: without it everything is concrete. */
export interface RideWorld extends PlayerWorld {
  surfaceAt?(x: number, z: number): SurfaceId;
}

const surfaceSources = new WeakMap<PlayerWorld, (x: number, z: number) => SurfaceId>();

/** Give a world its surfaces without adding a field to an object that belongs to the app shell. */
export function setSurfaces(world: PlayerWorld, surfaceAt: (x: number, z: number) => SurfaceId): void {
  surfaceSources.set(world, surfaceAt);
}

export function surfaceAt(world: RideWorld, x: number, z: number): SurfaceId {
  return (world.surfaceAt ?? surfaceSources.get(world))?.(x, z) ?? 'concrete';
}

const SAMPLES = [-0.92, -0.69, -0.46, -0.23, 0, 0.23, 0.46, 0.69, 0.92].map((k) => k * R);
const rim = (u: number) => Math.sqrt(R * R - u * u) - R;

export interface WheelRest {
  /** Height of the wheel's lowest point when it rests here. At least the ground height below the axle. */
  y: number;
  /** Highest ground under the leading and the trailing half of the wheel. */
  ahead: number;
  behind: number;
}

/**
 * Where a rigid wheel comes to rest at (x, z) when it points along (dx, dz). It meets a curb a quarter of a meter
 * before its axle does, and bridges gaps, so edges become short ramps instead of jumps.
 */
export function restWheel(world: PlayerWorld, x: number, z: number, dx: number, dz: number, out: WheelRest): WheelRest {
  let y = -Infinity;
  out.ahead = out.behind = -Infinity;
  let before = 0;
  for (let i = 0; i < SAMPLES.length; i++) {
    const u = SAMPLES[i]!;
    const g = world.groundAt(x + dx * u, z + dz * u);
    y = Math.max(y, g + rim(u));
    if (u >= 0) out.ahead = Math.max(out.ahead, g);
    if (u <= 0) out.behind = Math.max(out.behind, g);
    if (i > 0 && Math.abs(g - before) > 0.05) {
      // An edge between two samples: find it, so the wheel climbs smoothly instead of sample by sample.
      let a = SAMPLES[i - 1]!;
      let b = u;
      let ga = before;
      let gb = g;
      for (let k = 0; k < 5; k++) {
        const m = (a + b) / 2;
        const gm = world.groundAt(x + dx * m, z + dz * m);
        if (Math.abs(gm - ga) < Math.abs(gm - gb)) {
          a = m;
          ga = gm;
        } else {
          b = m;
          gb = gm;
        }
      }
      y = Math.max(y, ga > gb ? ga + rim(a) : gb + rim(b));
    }
    before = g;
  }
  out.y = y;
  return out;
}

/** Distance along (dx, dz) to the first riser of a flight of stairs: two or more steps the same way, close together. -1: none. */
export function findStairs(world: PlayerWorld, x: number, z: number, dx: number, dz: number, range: number): { up: number; down: number } {
  const out = { up: -1, down: -1 };
  let g = world.groundAt(x, z);
  let lastUp = -9;
  let lastDown = -9;
  for (let d = 0.1; d <= range + 0.8 && (out.up < 0 || out.down < 0); d += 0.1) {
    const h = world.groundAt(x + dx * d, z + dz * d);
    const jump = h - g;
    g = h;
    if (jump > 0.085) {
      if (out.up < 0 && d - lastUp < 0.8 && lastUp <= range) out.up = lastUp;
      lastUp = d;
    } else if (jump < -0.085) {
      if (out.down < 0 && d - lastDown < 0.8 && lastDown <= range) out.down = lastDown;
      lastDown = d;
    }
  }
  return out;
}

// ---------- the frame against walls ----------

interface Body {
  /** Rear axle, front axle, middle of the frame. */
  x: number;
  z: number;
  fx: number;
  fz: number;
  mx: number;
  mz: number;
}

const A: MoveResult = newMoveResult();
const B: MoveResult = newMoveResult();
const M: MoveResult = newMoveResult();
const contact = { hit: false, nx: 0, nz: 0 };

/** One circle, one legal move: walls through `collision.move()`, the edge of the map as a wall. */
function go(world: PlayerWorld, x: number, z: number, tx: number, tz: number, radius: number, out: MoveResult): void {
  const b = world.bounds;
  const cx = clamp(tx, b.minX, b.maxX);
  const cz = clamp(tz, b.minZ, b.maxZ);
  world.collision.move(x, z, cx - x, cz - z, radius, out);
  if (cx !== tx || cz !== tz) {
    out.hit = true;
    out.nx = Math.sign(cx - tx);
    out.nz = cx !== tx ? 0 : Math.sign(cz - tz);
  }
  if (out.hit) {
    contact.hit = true;
    contact.nx = out.nx;
    contact.nz = out.nz;
  }
}

/** Move the whole bike from one legal pose to a wanted one, sliding along walls. `to` ends legal, or false: stay. */
function moveBody(world: PlayerWorld, from: Readonly<Body>, to: Body): boolean {
  contact.hit = false;
  contact.nx = contact.nz = 0;
  const c = world.collision;
  const b = world.bounds;
  const reach = L / 2 + RIDE.bodyRadius + Math.hypot(to.x - from.x, to.z - from.z) + Math.hypot(to.fx - from.fx, to.fz - from.fz) + 0.05;
  const inside = Math.min(to.x, to.fx) >= b.minX && Math.max(to.x, to.fx) <= b.maxX && Math.min(to.z, to.fz) >= b.minZ && Math.max(to.z, to.fz) <= b.maxZ;
  if (inside && c.distanceToWalls(to.mx, to.mz, reach) === Infinity) return true;

  go(world, from.x, from.z, to.x, to.z, RIDE.bodyRadius, A);
  go(world, from.fx, from.fz, to.fx, to.fz, RIDE.bodyRadius, B);
  let bend = 0;
  let stretch = 0;
  for (let i = 0; i < 10; i++) {
    // Keep the axles a wheelbase apart.
    let ex = B.x - A.x;
    let ez = B.z - A.z;
    let d = Math.hypot(ex, ez);
    if (d < 0.2) return false;
    const k = (0.5 * (d - L)) / d;
    if (Math.abs(d - L) > 1e-5) {
      go(world, A.x, A.z, A.x + ex * k, A.z + ez * k, RIDE.bodyRadius, A);
      go(world, B.x, B.z, B.x - ex * k, B.z - ez * k, RIDE.bodyRadius, B);
    }
    // Keep the frame between them out of corners.
    const cx = (A.x + B.x) / 2;
    const cz = (A.z + B.z) / 2;
    go(world, from.mx, from.mz, cx, cz, RIDE.middleRadius, M);
    const px = M.x - cx;
    const pz = M.z - cz;
    bend = Math.hypot(px, pz);
    if (bend > 1e-5) {
      go(world, A.x, A.z, A.x + px, A.z + pz, RIDE.bodyRadius, A);
      go(world, B.x, B.z, B.x + px, B.z + pz, RIDE.bodyRadius, B);
    }
    ex = B.x - A.x;
    ez = B.z - A.z;
    d = Math.hypot(ex, ez);
    stretch = Math.abs(d - L);
    bend = Math.hypot(M.x - (A.x + B.x) / 2, M.z - (A.z + B.z) / 2);
    if (stretch < 1e-4 && bend < 1e-4) break;
  }
  if (stretch > 0.03 || bend > 0.03) return false;
  to.x = A.x;
  to.z = A.z;
  to.fx = B.x;
  to.fz = B.z;
  to.mx = M.x;
  to.mz = M.z;
  return true;
}

/** Turning on the spot by `angle` from here: does the front wheel stay clear of walls, but for the last `spare` of it? */
function canPivot(world: PlayerWorld, x: number, z: number, heading: number, angle: number, spare = 0): boolean {
  const c = world.collision;
  if (c.distanceToWalls(x, z, L + RIDE.bodyRadius) === Infinity) return true;
  const n = Math.ceil(Math.abs(angle) / (10 * DEG));
  const last = n - Math.round(spare / (10 * DEG));
  for (let i = 1; i <= last; i++) {
    const h = heading + (angle * i) / n;
    const dx = Math.sin(h);
    const dz = -Math.cos(h);
    if (!c.isFree(x + dx * L, z + dz * L, RIDE.bodyRadius - 0.01) || !c.isFree(x + (dx * L) / 2, z + (dz * L) / 2, RIDE.middleRadius - 0.01)) return false;
  }
  return true;
}

/** Could somebody on foot get well past the bike's own length in this direction? */
function footGoes(world: PlayerWorld, x: number, z: number, yaw: number): boolean {
  const dx = Math.sin(yaw);
  const dz = -Math.cos(yaw);
  M.x = x;
  M.z = z;
  for (let i = 0; i < 12; i++) world.collision.move(M.x, M.z, dx * 0.3, dz * 0.3, PLAYER.radius, M);
  return (M.x - x) * dx + (M.z - z) * dz > 1.5;
}

// ---------- one wheel, up and down ----------

interface Wheel {
  y: number;
  v: number;
  /** Vertical speed of the ground as the wheel rolled over it; in the air, the wheel's own. */
  rate: number;
  air: number;
  /** Taken from the speed squared: positive slows the bike. */
  cost: number;
  /** Upward hit from the ground this step, m/s. */
  hit: number;
  landed: boolean;
}

const newWheel = (): Wheel => ({ y: 0, v: 0, rate: 0, air: 0, cost: 0, hit: 0, landed: false });

/**
 * Each wheel carries half the mass, so half the bike's energy per kilogram is ½(½v² + g·y) per wheel, and a change in
 * it comes off the square of the forward speed one to one.
 */
function stepWheel(y0: number, v0: number, rate0: number, air0: number, ground: number, dt: number, out: Wheel): void {
  const vFall = v0 - G * dt;
  const yFall = y0 + vFall * dt;
  out.hit = 0;
  out.landed = false;
  out.cost = 0;
  if (yFall > ground + (air0 > 0 ? 0 : RIDE.stick * dt * dt)) {
    out.y = yFall;
    out.v = out.rate = vFall;
    out.air = air0 + dt;
    return;
  }
  out.y = ground;
  out.air = 0;
  const u = (ground - y0) / dt;
  out.rate = u;
  if (air0 > 0) {
    // Landing: the fall is lost in tires and knees. Being lifted on top of that is paid for.
    out.landed = true;
    out.hit = Math.max(0, Math.max(0, u) - vFall);
    out.v = out.rate = 0;
    out.cost = Math.max(0, G * (ground - y0));
    return;
  }
  // Rolling. The wheel takes on the ground's upward speed over `popTime`, so a curb gives a small pop, not a launch.
  // Where the ground drops away faster than things fall, arms and legs let the wheel down: that takes no speed from the
  // bike, so stairs and curbs push it on, as they do.
  const v1 = u > v0 ? v0 + (u - v0) * (1 - Math.exp(-dt / RIDE.popTime)) : Math.max(u, vFall);
  const push = Math.max(0, u - v0);
  let gain = 0.5 * (v1 * v1 - v0 * v0);
  if (gain < 0) gain *= clamp(1 - (push - 0.3) / 0.6, 0, 1); // a smooth curve gives the energy back, a hard kink does not
  out.v = v1;
  out.hit = Math.max(push, u - rate0);
  out.cost = gain + G * (ground - y0) + RIDE.hitLoss * (u > v1 ? (u - v1) * (u - v1) : 0);
}

// ---------- one step ----------

const from: Body = { x: 0, z: 0, fx: 0, fz: 0, mx: 0, mz: 0 };
const to: Body = { x: 0, z: 0, fx: 0, fz: 0, mx: 0, mz: 0 };
const restR: WheelRest = { y: 0, ahead: 0, behind: 0 };
const restF: WheelRest = { y: 0, ahead: 0, behind: 0 };
const rear = newWheel();
const front = newWheel();
/** What `advance` found out besides the pose in `to` and the wheels. */
const result = { heading: 0, speed: 0, cost: 0, hit: false, nx: 0, nz: 0 };

/** Loudest knock of a wheel that is walked over an edge, m/s. */
const FEET_HIT = 1.2;

type Outcome = 'moved' | 'wedged' | 'ledge' | 'climb';

/**
 * Try to move at this speed and turn rate for one step. Leaves the answer in `to`, `rear`, `front` and `result`.
 * `feet`: the rider is doing something, so at a standstill the feet may walk the bike round, also uphill.
 */
function advance(r: RideState, world: PlayerWorld, speed: number, turn: number, dt: number, feet: boolean): Outcome {
  const mid = r.heading + (turn * dt) / 2;
  const h1 = r.heading + turn * dt;
  to.x = from.x + Math.sin(mid) * speed * dt;
  to.z = from.z - Math.cos(mid) * speed * dt;
  to.fx = to.x + Math.sin(h1) * L;
  to.fz = to.z - Math.cos(h1) * L;
  to.mx = (to.x + to.fx) / 2;
  to.mz = (to.z + to.fz) / 2;
  if (!moveBody(world, from, to)) return 'wedged';
  result.hit = contact.hit;
  result.nx = contact.nx;
  result.nz = contact.nz;
  result.heading = contact.hit ? Math.atan2(to.fx - to.x, -(to.fz - to.z)) : wrapAngle(h1);
  result.speed = speed;
  if (contact.hit) {
    // The speed that is left is the way actually made, never more than before.
    const m = r.heading + wrapAngle(result.heading - r.heading) / 2;
    const made = ((to.x - from.x) * Math.sin(m) - (to.z - from.z) * Math.cos(m)) / dt;
    result.speed = speed >= 0 ? clamp(made, 0, speed) : clamp(made, speed, 0);
  }

  const dx = Math.sin(result.heading);
  const dz = -Math.cos(result.heading);
  restWheel(world, to.x, to.z, dx, dz, restR);
  restWheel(world, to.fx, to.fz, dx, dz, restF);
  // A step higher than the wheels take is a wall. Look where the bike is going; sideways, at the axle.
  const top = RIDE.maxStep;
  if (restR.y - r.rearY > top || restF.y - r.frontY > top) return 'ledge';
  if (speed > 0 && (restF.ahead - r.frontY > top || restR.ahead - r.rearY > top)) return 'ledge';
  if (speed < 0 && (restF.behind - r.frontY > top || restR.behind - r.rearY > top)) return 'ledge';

  stepWheel(r.rearY, r.rearV, r.rearRate, r.rearAir, restR.y, dt, rear);
  stepWheel(r.frontY, r.frontV, r.frontRate, r.frontAir, restF.y, dt, front);
  // Turning on the spot is the rider's feet at work: it costs no speed on a slope and gives none, and a wheel that has
  // to go over an edge is put there, not thrown.
  if (speed === 0 && feet) {
    for (const w of [rear, front]) {
      if (w.air > 0) continue;
      w.v = w.rate = 0;
      w.hit = Math.min(w.hit, FEET_HIT);
    }
  }
  result.cost = speed === 0 ? (feet ? 0 : Math.max(0, rear.cost + front.cost)) : rear.cost + front.cost;
  return result.speed * result.speed < result.cost ? 'climb' : 'moved';
}

function emit(r: RideState, e: Omit<RideEvent, 'n' | 'surface'>): void {
  const last = r.events[r.events.length - 1];
  r.events = [...r.events.slice(-7), { n: (last?.n ?? 0) + 1, surface: r.surface, ...e }];
}

/** Watts the rider puts out at this speed. */
export function pedalPower(speed: number, sprint: boolean): number {
  const p = sprint ? RIDE.sprint : RIDE.cruise;
  return p.burst + (p.steady - p.burst) * smooth(p.from, p.to, speed);
}

export function stepRide(s: PlayerState, cmd: PlayerCommand, world: PlayerWorld, dt: number): void {
  if (!s.ride || s.ride.rest || Math.abs(Math.hypot(s.ride.fx - s.x, s.ride.fz - s.z) - L) > 0.1) {
    // Put into this mode, or moved, by someone who does not know about bikes.
    if (!getOn(s, world)) {
      s.mode = 'walk';
      getMode('walk')!.step(s, cmd, world, dt);
      return;
    }
  }
  const old = s.ride!;
  const r: RideState = { ...old };
  s.ride = r;
  s.yaw = cmd.yaw;
  s.pitch = clamp(cmd.pitch, -PLAYER.maxPitch, PLAYER.maxPitch);
  r.time += dt;

  const sinH = Math.sin(old.heading);
  const cosH = -Math.cos(old.heading);
  let v = s.vx * sinH + s.vz * cosH;
  const rearDown = old.rearAir < 0.06;
  const frontDown = old.frontAir < 0.06;
  const down = (rearDown ? 0.5 : 0) + (frontDown ? 0.5 : 0);
  const rearFeel = SURFACES[surfaceAt(world, s.x, s.z)];
  r.surface = surfaceAt(world, old.fx, old.fz);
  const frontFeel = SURFACES[r.surface];
  const grip = Math.min(rearFeel.grip, frontFeel.grip);

  let pedal = clamp(cmd.moveZ, 0, 1);
  const back = clamp(-cmd.moveZ, 0, 1);
  const key = clamp(cmd.moveX, -1, 1);

  // ---------- stairs: see them coming ----------
  if (s.tick % 4 === 0) {
    const range = clamp((v * v) / 8 + 1, 1, 10);
    const found = down > 0 && v > -0.1 ? findStairs(world, old.fx, old.fz, sinH, cosH, range) : { up: -1, down: -1 };
    r.stairsUp = found.up;
    r.stairsDown = found.down;
  } else {
    if (r.stairsUp >= 0) r.stairsUp = Math.max(0, r.stairsUp - Math.max(0, v) * dt);
    if (r.stairsDown >= 0) r.stairsDown = Math.max(0, r.stairsDown - Math.max(0, v) * dt);
  }
  let slowTo: number = RIDE.maxSpeed;
  if (r.stairsUp >= 0) slowTo = Math.min(slowTo, Math.sqrt(RIDE.stepOffSpeed ** 2 + 8 * Math.max(0, r.stairsUp - 0.4)));
  if (r.stairsDown >= 0) slowTo = Math.min(slowTo, Math.sqrt(RIDE.stairSpeed ** 2 + 8 * Math.max(0, r.stairsDown - 0.2)));

  // ---------- where to ----------
  // Pedalling or braking, the bike goes where the rider looks, like walking. Hands off, it finishes the turn it was
  // asked for and then runs straight, and the rider is free to look around.
  const steering = pedal > 0.05 || (back > 0.05 && v > 0.5);
  if (steering) r.aim = cmd.yaw;
  else if (Math.abs(key) > 0.05) r.aim = old.heading;
  let off = wrapAngle(r.aim - old.heading);
  // Against a wall, the short way round to where the rider looks may lead through it. Then turn the long way round, and
  // if that is no better, walk the bike back until there is room.
  r.swing = 0;
  let retreat = false;
  if (pedal > 0.3 && Math.abs(off) > 20 * DEG && Math.abs(v) < 1.4 && (old.wallTime < 0.5 || old.swing !== 0) && !canPivot(world, s.x, s.z, old.heading, off)) {
    const long = off - Math.sign(off) * 2 * Math.PI;
    if (canPivot(world, s.x, s.z, old.heading, long, 30 * DEG)) { // looking a little into the wall is fine: it follows it
      off = long;
      r.swing = Math.sign(long);
    } else if (canPivot(world, s.x, s.z, r.aim, 1e-6)) {
      off = 0;
      retreat = true;
      r.swing = old.swing || 1;
    }
    if (r.swing !== 0) pedal = 0;
  }
  if (steering && v > 3.4) {
    // Looking over the shoulder: ease off, so the turn gets tight.
    const behind = smooth(60 * DEG, 120 * DEG, Math.abs(off));
    pedal *= 1 - behind;
    if (behind > 0) v = Math.max(3.4, v - 3.5 * behind * dt);
  }

  // ---------- pedals, brakes, drag ----------
  if (v > slowTo) {
    pedal = 0;
    if (down > 0) v = Math.max(slowTo, v - RIDE.brake * dt);
  }
  if (pedal > 0 && rearDown) {
    if (v < 0) v = Math.min(0, v + 5 * dt);
    else {
      // On soft ground the rear wheel sinks and slips, and part of the work stays there.
      const power = pedalPower(v, cmd.run) * (0.35 + 0.65 * rearFeel.grip);
      v += Math.min(RIDE.startAccel, power / (RIDE.mass * Math.max(v, 0.1))) * pedal * dt;
    }
  }
  if (back > 0) {
    if (v > 0.1) {
      v = Math.max(0, v - RIDE.brake * back * grip * down * dt);
      r.backTime = 0;
    } else {
      r.backTime = Math.min(1, r.backTime + dt);
      if (v > 0) v = Math.max(0, v - RIDE.brake * dt);
      if (r.backTime >= RIDE.paddleDelay && down > 0) v = Math.max(Math.min(v, -RIDE.paddleSpeed * back), v - RIDE.paddleAccel * dt);
    }
  } else {
    r.backTime = 0;
    if (retreat && down > 0) v = Math.max(-RIDE.paddleSpeed, v - RIDE.paddleAccel * dt);
    else if (v < 0 && down > 0) v = Math.min(0, v + 4 * dt);
  }
  v = toward(v, 0, ((RIDE.airDrag / RIDE.mass) * v * v + ((rearFeel.roll + frontFeel.roll) / 2) * G * down) * dt);
  if (pedal === 0 && back === 0 && !retreat && Math.abs(v) < (r.swing === 0 ? 0.35 : 1.4) && down > 0) v = toward(v, 0, 2.5 * dt); // a foot goes down
  v = clamp(v, -RIDE.maxSpeed, RIDE.maxSpeed);
  const hardBrake = back > 0.8 && v > 4 && down > 0;
  if (hardBrake && old.braking < 0.5) emit(r, { kind: 'skid', speed: v, strength: v });
  r.braking = toward(old.braking, back > 0 && v > 0.1 ? back : 0, dt / 0.1);
  r.pedalling = toward(old.pedalling, pedal > 0.05 && v >= 0 ? pedal : 0, dt / 0.15);

  // ---------- steering ----------
  const pace = Math.abs(v);
  const pivot = RIDE.pivot * (1 - smooth(0, RIDE.pivotUntil, pace));
  const limit = Math.min((RIDE.carve * G * grip) / Math.max(pace, 0.5), pace / RIDE.minRadius + pivot);
  const answer = RIDE.answerSlow + (RIDE.answerFast - RIDE.answerSlow) * smooth(1, 8, pace);
  const wantKey = down > 0 ? key * limit : 0;
  const lead = off - old.viewTurn * RIDE.followLead;
  const wantView = down > 0 ? clamp(RIDE.follow * lead, -limit, limit) * (1 - Math.abs(key)) : 0;
  r.keyTurnRate += (answer * answer * (wantKey - old.keyTurn) - 2 * answer * old.keyTurnRate) * dt;
  r.keyTurn += r.keyTurnRate * dt;
  r.viewTurnRate += (answer * answer * (wantView - old.viewTurn) - 2 * answer * old.viewTurnRate) * dt;
  r.viewTurn += r.viewTurnRate * dt;
  r.knockTurn = old.knockTurn * Math.exp(-12 * dt);
  const turn = r.keyTurn + r.viewTurn + r.knockTurn;

  // ---------- hop ----------
  if (cmd.jump && !old.jumpHeld && down > 0) {
    r.rearV = Math.max(0, old.rearV) + RIDE.hopRear;
    r.frontV = Math.max(0, old.frontV) + RIDE.hopFront;
    r.rearAir = r.frontAir = Math.max(1e-3, old.rearAir);
    emit(r, { kind: 'hop', speed: v, strength: RIDE.hopRear });
  }
  r.jumpHeld = cmd.jump;

  // ---------- move ----------
  from.x = s.x;
  from.z = s.z;
  from.fx = old.fx;
  from.fz = old.fz;
  from.mx = old.mx;
  from.mz = old.mz;
  const before = v;
  let spin = turn;
  const feet = cmd.moveX !== 0 || cmd.moveZ !== 0;
  let outcome = advance(r, world, v, spin, dt, feet);
  let stopped: Outcome | null = null;
  const rise = Math.max(0, restR.y - r.rearY) + Math.max(0, restF.y - r.frontY);
  if (outcome === 'climb' && pedal > 0 && old.lifted < RIDE.maxLift && result.cost > 0) {
    // Not enough speed to roll up this edge, but the rider is pushing: heave it over at a crawl.
    r.lifted = old.lifted + rise;
    v = Math.min(Math.max(v, 0), RIDE.crawl);
    if (v < RIDE.crawl) v = Math.min(RIDE.crawl, v + 3 * dt + 0.1);
  } else if (outcome !== 'moved') {
    // It does not go this way. Turning on the spot may still work, and gets the rider out of most corners.
    stopped = outcome;
    outcome = advance(r, world, 0, feet ? spin : 0, dt, feet);
    if (!feet) spin = 0;
    if (outcome !== 'moved') {
      spin = 0;
      to.x = from.x;
      to.z = from.z;
      to.fx = from.fx;
      to.fz = from.fz;
      to.mx = from.mx;
      to.mz = from.mz;
      result.heading = old.heading;
      result.hit = false;
      restWheel(world, to.x, to.z, sinH, cosH, restR);
      restWheel(world, to.fx, to.fz, sinH, cosH, restF);
      stepWheel(r.rearY, r.rearV, r.rearRate, r.rearAir, restR.y, dt, rear);
      stepWheel(r.frontY, r.frontV, r.frontRate, r.frontAir, restF.y, dt, front);
      r.keyTurn = r.keyTurnRate = r.viewTurn = r.viewTurnRate = r.knockTurn = 0;
    }
    v = 0;
  } else {
    const sign = result.speed < 0 ? -1 : 1;
    v = sign * Math.sqrt(Math.max(0, result.speed * result.speed - result.cost));
    // A steep climb at a crawl wears the rider out like heaving does; easier ground lets the arms recover.
    if (rise > 0.4 * Math.abs(v) * dt) r.lifted = old.lifted + (v < 1.3 ? rise : 0);
    else r.lifted = Math.max(0, old.lifted - 0.4 * dt);
  }
  s.x = to.x;
  s.z = to.z;
  r.fx = to.fx;
  r.fz = to.fz;
  r.mx = to.mx;
  r.mz = to.mz;
  r.heading = result.heading;

  // ---------- walls: what they did to the heading and the speed ----------
  const planned = spin * dt;
  const turned = wrapAngle(result.heading - old.heading);
  r.carried += r.keyTurn * dt;
  if (result.hit) {
    const knock = turned - planned;
    r.knocked += knock + r.knockTurn * dt;
    if (!steering) r.aim = wrapAngle(r.aim + knock);
    const most = Math.abs(v) / L;
    r.knockTurn = clamp(r.knockTurn + knock / dt, -most, most);
    v = toward(v, 0, RIDE.scrape * dt);
  } else {
    r.knocked += r.knockTurn * dt;
  }
  const touching = result.hit || stopped === 'wedged' || stopped === 'ledge';
  if (touching) {
    const lost = Math.abs(before) - Math.abs(v);
    if (lost > 1.2) {
      emit(r, { kind: 'crash', speed: Math.abs(before), strength: lost });
      if (Math.abs(v) < 0.3 * Math.abs(before)) v = -Math.sign(before) * Math.min(RIDE.maxBounce, RIDE.bounce * lost);
    } else if (old.wallTime > 0.3 && Math.abs(before) > 0.8) {
      emit(r, { kind: 'scrape', speed: Math.abs(before), strength: Math.max(0, lost) });
    }
    r.wallTime = 0;
  } else {
    r.wallTime = Math.min(1, old.wallTime + dt);
    if (stopped === 'climb' && before > 0.5) emit(r, { kind: 'bump', speed: before, strength: before, wheel: 'front' });
  }

  // ---------- wheels ----------
  wheelEvents(r, 'front', front, old.frontAir, Math.abs(before));
  wheelEvents(r, 'rear', rear, old.rearAir, Math.abs(before));
  r.rearY = rear.y;
  r.rearV = rear.v;
  r.rearRate = rear.rate;
  r.rearAir = rear.air;
  r.frontY = front.y;
  r.frontV = front.v;
  r.frontRate = front.rate;
  r.frontAir = front.air;
  r.rolled += v * dt;
  if (r.pedalling > 0) r.crank = (r.crank + (Math.max(v, 0.6) / (cmd.run ? RIDE.sprintDevelopment : RIDE.development)) * 2 * Math.PI * dt) % (2 * Math.PI);
  if (rear.air === 0 || front.air === 0) {
    const lean = clamp(Math.atan((v * turned) / dt / G), -RIDE.maxLean, RIDE.maxLean);
    r.lean = old.lean + (lean - old.lean) * (1 - Math.exp(-dt / 0.05));
  }

  s.y = r.rearY;
  s.vx = Math.sin(r.heading) * v;
  s.vz = -Math.cos(r.heading) * v;
  s.vy = r.rearV;
  s.grounded = rear.air === 0 || front.air === 0;

  // ---------- when riding is no use: step off ----------
  const terrain = stopped === 'ledge' || stopped === 'climb';
  r.stuckTime = cmd.moveZ > 0.3 && terrain && Math.abs(v) < 0.4 ? old.stuckTime + dt : Math.max(0, old.stuckTime - dt);
  if (r.stairsUp >= 0 && r.stairsUp < 0.45 && s.grounded && (pedal > 0 || cmd.moveZ > 0 || v > 0.5) && v <= RIDE.stepOffSpeed + 0.6) getOff(s, world, 'stairs');
  else if (r.stuckTime > RIDE.giveUp) getOff(s, world, 'blocked');
  const held =
    cmd.moveZ > 0.3 && !terrain && old.wallTime < 0.5 && Math.hypot(s.x - old.jamX, s.z - old.jamZ) < 0.1 &&
    Math.abs(wrapAngle(r.heading - old.jamHeading)) < 6 * DEG && Math.abs(wrapAngle(cmd.yaw - old.jamAim)) < 10 * DEG;
  if (held) {
    r.jamTime = old.jamTime + dt;
  } else {
    r.jamTime = 0;
    r.jamX = s.x;
    r.jamZ = s.z;
    r.jamHeading = r.heading;
    r.jamAim = cmd.yaw;
  }
  if (s.mode === 'ride' && r.jamTime > RIDE.jammed) {
    if (footGoes(world, s.x, s.z, s.yaw)) getOff(s, world, 'blocked');
    else r.jamTime = 0; // nobody gets through there: it is a wall like any other
  }
}

function wheelEvents(r: RideState, which: 'front' | 'rear', w: Wheel, air: number, speed: number): void {
  if (w.landed) {
    if (air > 0.14) emit(r, { kind: 'land', speed, strength: w.hit, wheel: which });
    else if (w.hit > 0.9) emit(r, { kind: 'bump', speed, strength: w.hit, wheel: which });
  } else if (w.hit > 1.1) {
    emit(r, { kind: 'bump', speed, strength: w.hit, wheel: which });
  }
}

// ---------- getting on ----------

const probe: WheelRest = { y: 0, ahead: 0, behind: 0 };

/** Is there room for the bike here, with the rear axle at (x, z) and this heading? */
function fits(world: PlayerWorld, x: number, z: number, y: number, heading: number, anyGround: boolean): boolean {
  const dx = Math.sin(heading);
  const dz = -Math.cos(heading);
  const fx = x + dx * L;
  const fz = z + dz * L;
  const b = world.bounds;
  if (fx < b.minX || fx > b.maxX || fz < b.minZ || fz > b.maxZ) return false;
  const c = world.collision;
  if (!c.isFree(fx, fz, RIDE.bodyRadius) || !c.isFree(x + (dx * L) / 2, z + (dz * L) / 2, RIDE.middleRadius)) return false;
  if (anyGround) return true;
  const rise = restWheel(world, fx, fz, dx, dz, probe).y - y;
  return rise < 0.4 && rise > -0.9;
}

/**
 * Get on, here and now, keeping the speed. The bike points where the player is moving, or looking when standing still;
 * if there is no room that way, the nearest way that has room. False if there is none: the player keeps walking.
 */
export function getOn(s: PlayerState, world: PlayerWorld): boolean {
  const speed = Math.hypot(s.vx, s.vz);
  let want = s.yaw;
  if (speed > 1) {
    const moving = Math.atan2(s.vx, -s.vz);
    if (Math.abs(wrapAngle(moving - s.yaw)) < 80 * DEG) want = moving;
  }
  if (!world.collision.isFree(s.x, s.z, RIDE.bodyRadius)) return false;
  let heading = Number.NaN;
  search: for (const anyGround of [false, true]) {
    for (let k = 0; k <= 18; k++) {
      for (const side of k === 0 || k === 18 ? [1] : [1, -1]) {
        const h = wrapAngle(want + side * k * 10 * DEG);
        if (!fits(world, s.x, s.z, s.y, h, anyGround)) continue;
        heading = h;
        break search;
      }
    }
  }
  if (Number.isNaN(heading)) return false;

  const dx = Math.sin(heading);
  const dz = -Math.cos(heading);
  const v = clamp(s.vx * dx + s.vz * dz, 0, RIDE.maxSpeed);
  const fx = s.x + dx * L;
  const fz = s.z + dz * L;
  const air = s.grounded ? 0 : FIXED_DT;
  const r: RideState = {
    id: s.ride?.id ?? 'bike',
    fx,
    fz,
    mx: s.x + (dx * L) / 2,
    mz: s.z + (dz * L) / 2,
    heading,
    keyTurn: 0,
    keyTurnRate: 0,
    viewTurn: 0,
    viewTurnRate: 0,
    knockTurn: 0,
    aim: heading,
    lean: 0,
    rearY: Math.max(s.y, restWheel(world, s.x, s.z, dx, dz, probe).y),
    rearV: s.grounded ? 0 : s.vy,
    rearRate: 0,
    rearAir: air,
    frontY: 0,
    frontV: s.grounded ? 0 : s.vy,
    frontRate: 0,
    frontAir: air,
    rolled: s.ride?.rolled ?? 0,
    crank: s.ride?.crank ?? 0,
    pedalling: 0,
    braking: 0,
    surface: surfaceAt(world, fx, fz),
    carried: 0,
    knocked: 0,
    stairsUp: -1,
    stairsDown: -1,
    backTime: 0,
    stuckTime: 0,
    lifted: 0,
    swing: 0,
    jamTime: 0,
    jamX: s.x,
    jamZ: s.z,
    jamHeading: heading,
    jamAim: heading,
    wallTime: 1,
    jumpHeld: true,
    time: 0,
    rest: null,
    events: s.ride?.events ?? [],
  };
  const frontRest = restWheel(world, fx, fz, dx, dz, probe).y;
  r.frontY = s.grounded ? frontRest : Math.max(s.y, frontRest);
  emit(r, { kind: 'mount', speed: v, strength: v });
  s.ride = r;
  s.mode = 'ride';
  s.y = r.rearY;
  s.vx = dx * v;
  s.vz = dz * v;
  return true;
}

// ---------- getting off ----------

const side: MoveResult = newMoveResult();
const ahead: MoveResult = newMoveResult();

/** Where the bike ends up when the rider steps off to its left: half a meter to the right, rolled on a little. */
function restPose(s: PlayerState, r: RideState, world: PlayerWorld, speed: number): RestPose {
  const dx = Math.sin(r.heading);
  const dz = -Math.cos(r.heading);
  const c = world.collision;
  const slim = 0.2;
  const roll = clamp(speed * 0.28, 0, 2.2);
  for (const step of [0.52, -0.52]) {
    c.move(s.x, s.z, -dz * step, dx * step, slim, side);
    c.move(r.fx, r.fz, -dz * step, dx * step, slim, ahead);
    if (side.hit || ahead.hit) continue;
    c.move(ahead.x, ahead.z, dx * roll, dz * roll, slim, ahead);
    const on = Math.max(0, ahead.hit ? (ahead.x - r.fx) * dx + (ahead.z - r.fz) * dz : roll);
    const x = side.x + dx * on;
    const z = side.z + dz * on;
    if (!c.isFree(x, z, slim)) continue;
    const rearY = restWheel(world, x, z, dx, dz, probe).y;
    const frontY = restWheel(world, x + dx * L, z + dz * L, dx, dz, probe).y;
    if (Math.abs(frontY - rearY) > 0.4 || Math.abs(rearY - s.y) > 0.8) continue;
    return { x, z, rearY, frontY, heading: r.heading };
  }
  return {
    x: s.x,
    z: s.z,
    rearY: restWheel(world, s.x, s.z, dx, dz, probe).y,
    frontY: restWheel(world, r.fx, r.fz, dx, dz, probe).y,
    heading: r.heading,
  };
}

/** Hop off, here and now, keeping the speed. Always possible: the rider is always on a legal walking spot. */
export function getOff(s: PlayerState, world: PlayerWorld, reason: OffReason = 'key'): void {
  if (!s.ride) return;
  const v = rideSpeed(s);
  const r: RideState = { ...s.ride, pedalling: 0, braking: 0, lean: 0, keyTurn: 0, keyTurnRate: 0, viewTurn: 0, viewTurnRate: 0, knockTurn: 0 };
  emit(r, { kind: 'dismount', speed: Math.abs(v), strength: Math.abs(v), reason });
  r.rest = restPose(s, r, world, Math.max(0, v));
  s.ride = r;
  const flying = r.rearAir > 0.06;
  s.y = Math.max(s.y, world.groundAt(s.x, s.z));
  s.vy = flying ? r.rearV : 0;
  s.grounded = !flying;
  s.mode = Math.abs(v) > PLAYER.walkSpeed ? 'runout' : 'walk';
}

/**
 * Somebody took the rider off the bike without getting off: a teleport, free flight, a cutscene. The bike then stands
 * where it was last ridden. `last` is the body in its last step on the bike.
 */
export function leaveBehind(s: PlayerState, last: PlayerState, world: PlayerWorld): void {
  if (s.mode === 'ride' || !s.ride || s.ride.rest) return;
  const ghost: PlayerState = { ...last, vx: 0, vy: 0, vz: 0 };
  getOff(ghost, world);
  s.ride = ghost.ride;
}

export const ride: MovementMode = {
  id: 'ride',
  enter(s, world) {
    if (!getOn(s, world)) s.mode = 'walk';
  },
  step: stepRide,
};

// ---------- running it out ----------

const slide: MoveResult = newMoveResult();

/** Walking, except that speed above the wanted speed goes at `runOut` m/s2. Turns into "walk" by itself. */
export const runOut: MovementMode = {
  id: 'runout',
  step(s, cmd, world, dt) {
    s.yaw = cmd.yaw;
    s.pitch = clamp(cmd.pitch, -PLAYER.maxPitch, PLAYER.maxPitch);
    let mx = clamp(cmd.moveX, -1, 1);
    let mz = clamp(cmd.moveZ, -1, 1);
    const tilt = Math.hypot(mx, mz);
    if (tilt > 1) {
      mx /= tilt;
      mz /= tilt;
    }
    const pace = cmd.run ? PLAYER.runSpeed : PLAYER.walkSpeed;
    const fx = Math.sin(s.yaw);
    const fz = -Math.cos(s.yaw);
    const ex = (fx * mz - fz * mx) * pace - s.vx;
    const ez = (fz * mz + fx * mx) * pace - s.vz;
    const e = Math.hypot(ex, ez);
    const by = Math.min(1, ((s.grounded ? RIDE.runOut : 1.5) * dt) / Math.max(e, 1e-9));
    s.vx += ex * by;
    s.vz += ez * by;

    const b = world.bounds;
    const tx = clamp(s.x + s.vx * dt, b.minX, b.maxX);
    const tz = clamp(s.z + s.vz * dt, b.minZ, b.maxZ);
    world.collision.move(s.x, s.z, tx - s.x, tz - s.z, PLAYER.radius, slide);
    s.x = slide.x;
    s.z = slide.z;
    if (slide.blocked) {
      s.vx = s.vz = 0;
    } else if (slide.hit) {
      const into = s.vx * slide.nx + s.vz * slide.nz;
      if (into < 0) {
        s.vx -= into * slide.nx;
        s.vz -= into * slide.nz;
      }
    }

    const ground = world.groundAt(s.x, s.z);
    if (s.grounded) {
      if (cmd.jump) {
        s.vy = PLAYER.jumpSpeed;
        s.grounded = false;
      } else if (ground >= s.y - PLAYER.stepDown) {
        s.y = ground;
        s.vy = 0;
      } else {
        s.grounded = false;
      }
    }
    if (!s.grounded) {
      s.vy -= PLAYER.gravity * dt;
      s.y += s.vy * dt;
      if (s.y <= ground) {
        s.y = ground;
        s.vy = 0;
        s.grounded = true;
      }
    }
    if (s.y < ground) s.y = ground;
    if (Math.hypot(s.vx, s.vz) <= PLAYER.walkSpeed || e < 0.5) s.mode = 'walk';
  },
};

registerMode(ride);
registerMode(runOut);
registerVehicle({ mode: 'ride', getOn, getOff });

// ---------- a bike nobody rides yet ----------

/**
 * Stand a bike somewhere for this body to find: `side` meters to the right and `ahead` meters in front of it, pointing
 * the way it looks. False if there is no room.
 */
export function parkNear(s: PlayerState, world: PlayerWorld, ahead = 2.4, side = 0.9): boolean {
  const heading = s.yaw;
  const dx = Math.sin(heading);
  const dz = -Math.cos(heading);
  const x = s.x + dx * ahead - dz * side;
  const z = s.z + dz * ahead + dx * side;
  if (s.mode === 'ride' || Math.abs(world.groundAt(x, z) - s.y) > 0.6 || !world.collision.isFree(x, z, RIDE.bodyRadius) || !fits(world, x, z, world.groundAt(x, z), heading, false)) return false;
  // Get on there and off again: a parked bike is a ride that ended, so there is only one kind of state.
  const ghost: PlayerState = { ...s, x, z, y: world.groundAt(x, z), vx: 0, vy: 0, vz: 0, grounded: true, mode: 'walk' };
  if (!getOn(ghost, world) || !ghost.ride) return false;
  const r = ghost.ride;
  s.ride = {
    ...r,
    events: [],
    rest: { x, z, rearY: r.rearY, frontY: r.frontY, heading: r.heading },
  };
  return true;
}
