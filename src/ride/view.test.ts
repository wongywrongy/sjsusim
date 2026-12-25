/** What the rider sees: the pose of the bike and the camera, at any frame rate, without a browser. */
import { Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { PLAYER, type PlayerState, createPlayerState, wrapAngle } from '../player/state';
import { VIEW, fromTheSaddle } from './camera';
import { getOff, getOn } from './physics';
import { PARKED } from './pose';
import { isRiding, rideSpeed } from './state';
import { DEG, type Frame, Viewer, makeWorld, random, rider } from './testing';
import { RIDE } from './tuning';

const rnd = random(3);
const RATES: [string, number | (() => number)][] = [
  ['60 Hz', 60],
  ['90 Hz', 90],
  ['144 Hz', 144],
  ['30 Hz', 30],
  ['uneven frames', () => 0.005 + 0.025 * rnd()],
];

/** Speed of the eye along a direction in every frame, m/s. */
const speeds = (f: Frame[], dx: number, dz: number) => f.slice(1).map((b, i) => ((b.x - f[i]!.x) * dx + (b.z - f[i]!.z) * dz) / b.dt);
const biggest = (v: number[]) => Math.max(...v.map(Math.abs));
const changes = (v: number[]) => v.slice(1).map((b, i) => b - v[i]!);

describe('the view while riding', () => {
  it.each(RATES)('glides at %s: no stutter from the 60 Hz simulation', (_, rate) => {
    const v = new Viewer(makeWorld(), rider(makeWorld(), 0, 100, 0, 7), () => ({ moveZ: 1 }));
    v.run(1, rate);
    const f = v.run(3, rate);
    const s = speeds(f, 0, -1);
    expect(Math.min(...s)).toBeGreaterThan(7);
    expect(biggest(changes(s))).toBeLessThan(0.08);
    expect(biggest(speeds(f, 0, 0).concat(f.map((a) => a.y - f[0]!.y)))).toBeLessThan(1e-3);
    expect(biggest(f.map((a) => a.yaw))).toBeLessThan(1e-9);
  });

  it.each(RATES)('turns with the bike when the keys steer, at %s', (_, rate) => {
    const w = makeWorld();
    const s = rider(w, 0, 100, 0, 7);
    const v = new Viewer(w, s, (_s, t) => ({ moveZ: 1, moveX: t > 0.3 && t < 1.8 ? 1 : 0 }));
    const f = v.run(4, rate);
    const turned = f[f.length - 1]!.yaw;
    expect(turned).toBeGreaterThan(60 * DEG);
    // The view and the frame of the bike end up pointing the same way.
    expect(Math.abs(wrapAngle(turned - v.controller.state.ride!.heading))).toBeLessThan(1 * DEG);
    // Yaw rate has no jumps: it is the bike's own, which has weight.
    const yawRate = f.slice(1).map((b, i) => (b.yaw - f[i]!.yaw) / b.dt);
    expect(biggest(changes(yawRate))).toBeLessThan(0.4);
  });

  it('leans, widens and moves sideways within its limits, and not at all with sway off', () => {
    const w = makeWorld();
    for (const sway of [1, 0]) {
      const v = new Viewer(w, rider(w, 0, 100, 0, 10), (_s, t) => ({ moveZ: 1, run: true, moveX: Math.sin(t * 2) > 0 ? 1 : -1 }));
      v.view.sway = sway;
      v.run(3, 60);
      const f = v.run(6, 60);
      const roll = biggest(f.map((a) => a.roll)) / DEG;
      const fov = biggest(f.map((a) => a.fov));
      if (sway) {
        expect(roll).toBeGreaterThan(3);
        expect(roll).toBeLessThanOrEqual(VIEW.maxRoll + VIEW.stroke + 0.01);
        expect(fov).toBeGreaterThan(3);
        expect(fov).toBeLessThanOrEqual(VIEW.fov);
      } else {
        expect(roll).toBeLessThan(1e-6);
        expect(fov).toBeLessThan(0.01);
      }
      // The view's nod is the player's alone.
      expect(biggest(f.map((a) => a.pitch))).toBe(0);
    }
  });

  it('takes a curb softly: about its height, without a jolt or a bounce', () => {
    const w = makeWorld((_, z) => (z < 60 ? 0.14 : 0));
    const v = new Viewer(w, rider(w, 0, 75, 0, 8), () => ({ moveZ: 1 }));
    v.run(0.6, 90);
    const f = v.run(4, 90);
    const y = f.map((a) => a.y);
    expect(y[y.length - 1]! - y[0]!).toBeCloseTo(0.14, 2);
    expect(Math.max(...y) - y[y.length - 1]!).toBeLessThan(0.03);
    const vy = f.slice(1).map((b, i) => (b.y - f[i]!.y) / b.dt);
    expect(biggest(vy)).toBeLessThan(1.1);
    // The wheel jumps up in a tenth of a second. The eye must not.
    expect(biggest(changes(vy)) * 90).toBeLessThan(30);
  });

  it('sees a wall coming but is not whipped round by it', () => {
    const w = makeWorld();
    w.collision.addWall([-30, 90], [30, 30]);
    const v = new Viewer(w, rider(w, 0, 75, 0, 9), () => ({}));
    const f = v.run(4, 60);
    const yawRate = f.slice(1).map((b, i) => (b.yaw - f[i]!.yaw) / b.dt);
    expect(Math.abs(f[f.length - 1]!.yaw)).toBeGreaterThan(30 * DEG); // it did turn along the wall
    expect(biggest(yawRate)).toBeLessThan(9);
    expect(biggest(changes(yawRate))).toBeLessThan(5);
  });

  it('keeps the bars in front of the eyes in every lean', () => {
    const w = makeWorld();
    for (const sway of [1, 0]) {
      const v = new Viewer(w, rider(w, 0, 100, 0, 9), (_s, t) => ({ moveZ: 1, run: true, moveX: Math.sin(t * 1.5) > 0 ? 1 : -1 }));
      v.view.sway = sway;
      v.run(0.6, 60); // it swings in from behind first
      const bar = new Vector3();
      for (let i = 0; i < 400; i++) {
        const f = v.frame(1 / 60);
        const p = v.pose!;
        const { side, lean } = fromTheSaddle(p.lean, sway);
        const [sin, cos] = [Math.sin(p.heading), -Math.cos(p.heading)];
        // Middle of the bars: 0.72 m ahead of the rear axle, 1.02 m up the leaning bike.
        const right = side + 1.02 * Math.sin(lean);
        bar.set(p.x + sin * 0.72 - cos * right, p.rearY + 1.02 * Math.cos(lean), p.z + cos * 0.72 + sin * right);
        v.camera.position.set(f.x, f.y, f.z);
        v.camera.rotation.set(-10 * DEG, -f.yaw, -f.roll);
        v.camera.updateMatrixWorld();
        bar.project(v.camera);
        expect(Math.abs(bar.x), `${i}`).toBeLessThan(0.45);
        expect(bar.y).toBeGreaterThan(-1.1);
        expect(bar.y).toBeLessThan(-0.35);
      }
    }
  });
});

describe('getting on and off, as seen', () => {
  const later = (when: number, act: (s: PlayerState) => void) => {
    let done = false;
    return (s: PlayerState) => {
      if (done || s.tick < when) return;
      done = true;
      act(s);
    };
  };

  it.each(RATES)('the eye keeps moving at a run, on and off, at %s', (_, rate) => {
    const w = makeWorld();
    const s = createPlayerState({ x: 0, z: 100, yaw: 0, vz: -6 });
    const on = later(40, (p) => void getOn(p, w));
    const off = later(130, (p) => getOff(p, w));
    const v = new Viewer(w, s, () => ({ moveZ: 1, run: true }), (p) => {
      on(p);
      off(p);
    });
    v.run(0.3, rate);
    const f = v.run(3.4, rate);
    const forward = speeds(f, 0, -1);
    expect(Math.min(...forward)).toBeGreaterThan(4.6);
    expect(Math.max(...forward)).toBeLessThan(11);
    expect(biggest(changes(forward))).toBeLessThan(1.6);
    expect(biggest(f.map((a) => a.x))).toBeLessThan(0.02);
    const y = f.map((a) => a.y);
    expect(Math.min(...y)).toBeGreaterThan(VIEW.up - 0.01);
    expect(Math.max(...y)).toBeLessThan(PLAYER.eyeHeight + 0.01);
    expect(v.controller.state.mode).toBe('walk');
  });

  it('a parked bike comes to the rider from where it stands, and stays beside them when they get off', () => {
    const w = makeWorld();
    const s = createPlayerState({ x: 0, z: 100, yaw: 0 });
    const v = new Viewer(w, s, () => ({ moveZ: isRiding(s) ? 1 : 0 }));
    expect(v.pose).toBeNull();
    getOn(s, w);
    v.run(2, 60);
    expect(rideSpeed(s)).toBeGreaterThan(3);
    getOff(s, w);
    const path = v.run(1.5, 60).map(() => 0) && v.pose!;
    expect(v.motion.moving).toBe(false);
    expect(path.x).toBeCloseTo(s.ride!.rest!.x, 6);
    expect(path.z).toBeCloseTo(s.ride!.rest!.z, 6);
    expect(path.lean).toBeCloseTo(PARKED.lean, 6);
    expect(path.kickstand).toBe(1);

    const there = { x: path.x, z: path.z };
    s.x = there.x + 1.5;
    s.z = there.z + 0.5;
    s.vx = s.vz = 0;
    v.run(0.2, 60);
    getOn(s, w);
    v.frame(1 / 60);
    expect(v.motion.moving).toBe(true);
    expect(Math.hypot(v.pose!.x - there.x, v.pose!.z - there.z), 'starts from where it stood').toBeLessThan(0.45);
    v.run(0.5, 60);
    expect(v.motion.moving).toBe(false);
    expect(v.pose!.kickstand).toBe(0);
  });

  it('the wheels turn as far as the bike rolls, also while it rolls out', () => {
    const w = makeWorld();
    const s = rider(w, 0, 100, 0, 7);
    const v = new Viewer(w, s, () => ({}));
    getOff(s, w);
    let last = v.pose!;
    let [rolled, way] = [0, 0];
    let [r0, x0, z0] = [last.rolled, last.x, last.z];
    for (let i = 0; i < 60; i++) {
      v.frame(1 / 60);
      last = v.pose!;
      rolled += last.rolled - r0;
      way += Math.hypot(last.x - x0, last.z - z0);
      [r0, x0, z0] = [last.rolled, last.x, last.z];
    }
    expect(way).toBeGreaterThan(1);
    expect(Math.abs(rolled - way)).toBeLessThan(0.12); // it also steps aside a little
  });

  it('stands on its wheels at any time: nothing sinks or floats on flat ground', () => {
    const w = makeWorld();
    const s = createPlayerState({ x: 0, z: 100, yaw: 0, vz: -4 });
    const v = new Viewer(w, s, () => ({ moveZ: 1, run: true }), (p) => {
      if (p.tick % 50 === 20) getOn(p, w);
      if (p.tick % 50 === 45) getOff(p, w);
    });
    for (let i = 0; i < 600; i++) {
      v.frame(1 / 75);
      if (!v.pose) continue;
      expect(v.pose.rearY).toBeCloseTo(0, 6);
      expect(v.pose.frontY).toBeCloseTo(0, 6);
    }
  });
});

it('leans as far as the bike does in the simulation, and never past the limit', () => {
  const w = makeWorld();
  const v = new Viewer(w, rider(w, 0, 100, 0, 9), () => ({ moveZ: 1, moveX: 1 }));
  let most = 0;
  for (let i = 0; i < 240; i++) {
    v.frame(1 / 60);
    most = Math.max(most, v.pose!.lean);
  }
  expect(most / DEG).toBeGreaterThan(25);
  expect(most).toBeLessThanOrEqual(RIDE.maxLean + 2.1 * DEG);
});
