/**
 * Scripted riders on the real campus: the three routes at every pace, full-speed crashes into every building, every
 * flight of stairs, riders who do anything at all, and the path of the camera. After every single step the Probe looks
 * that nobody is in a wall, under the ground or broken. Runs on the survey's ground and on the ground that is drawn.
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { stepPlayer } from '../../src/player/sim';
import { PLAYER, type PlayerCommand, type PlayerState, clonePlayerState, createPlayerState, emptyCommand, wrapAngle } from '../../src/player/state';
import { getOff, getOn, switchVehicle } from '../../src/ride';
import { rideSpeed } from '../../src/ride/state';
import { DEG, Probe, Viewer, random } from '../../src/ride/testing';
import { RIDE } from '../../src/ride/tuning';
import { type Campus, haveCampus, loadCampus } from './campus';
import { Pilot, bearing } from './pilot';
import { routeLength, routes } from './routes';

const notes: string[] = [];
const note = (line: string) => notes.push(line);

/** Building crashes are the long part, so each ground runs them in this many files at once. */
export const CRASH_PARTS = 3;

/** One share of the checks: `part` is a share of the crashes, or everything else ('rest'). Every test file runs one. */
export function campusSuite(ground: 'survey' | 'drawn', part: number | 'rest'): void {
describe.skipIf(!haveCampus())(`on the ${ground} ground`, () => {
  const drawn = ground === 'drawn';
  let campus: Campus;
  beforeAll(async () => {
    campus = await loadCampus(drawn);
  }, 120_000);
  afterAll(() => {
    mkdirSync('.tmp/ride', { recursive: true });
    writeFileSync(`.tmp/ride/campus_${ground}_${part}.txt`, notes.join('\n'));
    notes.length = 0;
  });

  const stand = (x: number, z: number, yaw: number, speed = 0): PlayerState =>
    createPlayerState({ x, z, y: campus.world.groundAt(x, z), yaw, vx: Math.sin(yaw) * speed, vz: -Math.cos(yaw) * speed });

  if (part !== 'rest') {
  it('crashes into every building at full speed and always gets away', () => {
    const { world } = campus;
    const probe = new Probe(world);
    let crashes = 0;
    let again = 0;
    let steppedOff = 0;
    let hardest = 0;
    let fewest = 24;
    const hit = new Set<string>();
    const closed: string[] = [];
    for (const [n, b] of world.manifest.buildings.filter((x) => x.campus).entries()) {
      if (n % CRASH_PARTS !== part) continue;
      const ring = b.footprint[0]!.outer;
      const edges = ring
        .map((p, i) => ({ a: p, b: ring[(i + 1) % ring.length]! }))
        .map((e) => ({ ...e, len: Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]) }))
        .filter((e) => e.len > 3)
        .sort((p, q) => q.len - p.len);
      let used = 0;
      for (const e of edges) {
        if (used >= (drawn ? 1 : 3)) break;
        const mx = (e.a[0] + e.b[0]) / 2;
        const mz = (e.a[1] + e.b[1]) / 2;
        for (const flip of [1, -1]) {
          const nx = (-(e.b[1] - e.a[1]) / e.len) * flip;
          const nz = ((e.b[0] - e.a[0]) / e.len) * flip;
          if (world.collision.solidAt(mx - nx * 0.3, mz - nz * 0.3) !== b.id) continue;
          let any = false;
          for (const angle of [0, 30, 60, -45]) {
            // From 12 m out, along a line that meets the middle of the wall at `angle` from square on.
            const c = Math.cos(angle * DEG);
            const sn = Math.sin(angle * DEG);
            const ox = nx * c - nz * sn;
            const oz = nz * c + nx * sn;
            let clear = true;
            for (let d = 0.6 / c; d <= 12.5 && clear; d += 0.25) clear = world.collision.isFree(mx + ox * d, mz + oz * d, 0.4);
            if (!clear) continue;
            const yaw = bearing(-ox, -oz);
            const s = stand(mx + ox * 12, mz + oz * 12, yaw, RIDE.maxSpeed);
            if (!getOn(s, world)) continue;
            const what = `${b.id} ${b.name ?? ''} at ${angle} deg`;
            any = true;
            crashes++;
            hit.add(b.id);
            // Five seconds of pushing on against it, then turn round and leave.
            for (let i = 0; i < 60 * 5; i++) {
              const v = rideSpeed(s);
              stepPlayer(s, { ...emptyCommand(yaw, 0), moveZ: 1, run: true }, world);
              probe.check(s, what);
              if (s.ride!.events.at(-1)?.kind === 'crash') hardest = Math.max(hardest, v);
            }
            if (s.mode !== 'ride') steppedOff++;
            const at = clonePlayerState(s);
            const leaves = (from: PlayerState, dir: number, seconds: number): boolean => {
              for (let i = 0; i < 60 * seconds; i++) {
                stepPlayer(from, { ...emptyCommand(dir, 0), moveZ: 1 }, world);
                probe.check(from, what);
                if (Math.hypot(from.x - at.x, from.z - at.z) > 8) return true;
              }
              return false;
            };
            if (leaves(s, wrapAngle(yaw + Math.PI), 6)) continue;
            // Behind it is another wall. Holding W, how many of 24 directions lead away?
            again++;
            let ways = 0;
            for (let k = 0; k < 24; k++) if (leaves(clonePlayerState(at), k * 15 * DEG - Math.PI, 7)) ways++;
            fewest = Math.min(fewest, ways);
            if (ways === 0) closed.push(`${what} at (${at.x.toFixed(1)}, ${at.z.toFixed(1)})`);
          }
          if (any) used++;
        }
      }
    }
    note(`crashes: ${crashes} into ${hit.size} buildings, hardest at ${hardest.toFixed(1)} m/s; ${again} had another wall behind, fewest ways out ${fewest} of 24; stepped off ${steppedOff}; ${probe.steps} steps checked, closest wall ${probe.minWall.toFixed(4)} m`);
    if (closed.length) note(`no way out: ${closed.join('; ')}`);
    expect(hit.size).toBeGreaterThan(40 / CRASH_PARTS);
    expect(hardest).toBeGreaterThan(9);
    expect(closed).toEqual([]);
  }, 120_000);
    return;
  }

  describe.each(['seventh', 'carlos', 'lawn'])('route %s', (id) => {
    const time: Record<string, number> = {};
    it.each(['walk', 'run', 'ride', 'sprint'])('%s', (pace) => {
      const { world, paths } = campus;
      const route = routes(paths).find((r) => r.id === id)!;
      const pilot = new Pilot(route.points, { run: pace === 'run' || pace === 'sprint', loop: route.loop });
      const [a, b] = [route.points[0]!, pilot.at(2)];
      const s = stand(a[0], a[1], bearing(b[0] - a[0], b[1] - a[1]));
      const riding = pace === 'ride' || pace === 'sprint';
      if (riding) expect(getOn(s, world)).toBe(true);
      const probe = new Probe(world);
      let ticks = 0;
      let slow = 0;
      let worst = 0;
      let beside = 0;
      let off = 0;
      while (!pilot.done && pilot.laps === 0) {
        stepPlayer(s, pilot.command(s), world);
        probe.check(s, `${id} ${pace}`);
        slow = Math.hypot(s.vx, s.vz) < 0.5 ? slow + 1 : 0;
        worst = Math.max(worst, slow);
        beside = Math.max(beside, pilot.beside);
        if (riding && s.mode !== 'ride') off++;
        if (++ticks > 60 * 400) break;
      }
      time[pace] = ticks / 60;
      note(`${id} ${pace}: ${routeLength(route.points).toFixed(0)} m in ${time[pace].toFixed(1)} s, top ${probe.maxSpeed.toFixed(1)} m/s, lean ${probe.maxLeanDeg.toFixed(0)} deg, up to ${beside.toFixed(1)} m beside the way, walls ${probe.minWall.toFixed(2)} m, longest stop ${(worst / 60).toFixed(1)} s, off the bike ${off} steps`);
      expect(ticks).toBeLessThan(60 * 400);
      expect(worst / 60).toBeLessThan(1.5);
      expect(off).toBe(0);
      expect(beside).toBeLessThan(6);
    });
    it('riding beats running, sprinting beats riding', () => {
      expect(time.ride!).toBeLessThan(time.run!);
      expect(time.sprint!).toBeLessThan(time.ride!);
    });
  });

  it('takes every flight of stairs, down and up', () => {
    const { world, paths } = campus;
    const probe = new Probe(world);
    const flights = paths.filter((p) => p.kind === 'steps');
    let rides = 0;
    const stuck: string[] = [];
    for (const f of flights) {
      const a = f.points[0]!;
      const b = f.points[f.points.length - 1]!;
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (len < 0.5) continue;
      for (const [p, q] of [[a, b], [b, a]] as const) {
        const dx = (q[0] - p[0]) / len;
        const dz = (q[1] - p[1]) / len;
        for (const speed of [3, RIDE.maxSpeed]) {
          for (const beside of [0, 0.4]) {
            const x = p[0] - dx * 6 - dz * beside;
            const z = p[1] - dz * 6 + dx * beside;
            if (!world.collision.isFree(x, z, 0.5)) continue;
            const yaw = bearing(dx, dz);
            const s = stand(x, z, yaw, speed);
            if (!getOn(s, world)) continue;
            rides++;
            const what = `${f.id} from (${p[0]}, ${p[1]}) at ${speed} m/s`;
            // Far enough past the far end, unless a wall ends the way first.
            let far = 0;
            let blocked = false;
            for (let i = 0; i < 60 * 25; i++) {
              stepPlayer(s, { ...emptyCommand(yaw, 0), moveZ: 1, run: speed > 5 }, world);
              probe.check(s, what);
              far = (s.x - p[0]) * dx + (s.z - p[1]) * dz;
              if (far > len + 2) break;
            }
            if (far <= len + 2) blocked = world.collision.distanceToWalls(s.x + dx * 0.5, s.z + dz * 0.5, 2) < 1;
            if (far <= len + 2 && !blocked) stuck.push(`${what}: ${far.toFixed(1)} of ${len.toFixed(1)} m, ${s.mode}`);
          }
        }
      }
    }
    note(`stairs: ${flights.length} flights, ${rides} runs, ${probe.steps} steps checked${stuck.length ? `, stuck: ${stuck.join('; ')}` : ''}`);
    expect(rides).toBeGreaterThan(20);
    expect(stuck).toEqual([]);
  }, 120_000);

  it('survives riders who press anything, anywhere', () => {
    const { world } = campus;
    const b = world.bounds;
    const probe = new Probe(world);
    const count = { mount: 0, dismount: 0, refused: 0, crash: 0, hop: 0 };
    const jumps: string[] = [];
    for (let k = 0; k < 40; k++) {
      const rnd = random(1000 + k);
      let x: number, z: number;
      do {
        x = b.minX + 5 + rnd() * (b.maxX - b.minX - 10);
        z = b.minZ + 5 + rnd() * (b.maxZ - b.minZ - 10);
      } while (!world.collision.isFree(x, z, PLAYER.radius));
      const s = stand(x, z, rnd() * 6.28 - 3.14);
      let cmd: PlayerCommand = emptyCommand(s.yaw, 0);
      let next = 0;
      let seen = 0;
      for (let i = 0; i < 60 * 45; i++) {
        if (i >= next) {
          next = i + 5 + Math.floor(rnd() * 90);
          const pick = (p: number) => rnd() < p;
          cmd = { ...emptyCommand(cmd.yaw + (pick(0.3) ? (rnd() - 0.5) * 6 : (rnd() - 0.5) * 0.8), (rnd() - 0.5) * 2) };
          cmd.moveZ = pick(0.75) ? 1 : pick(0.5) ? -1 : 0;
          cmd.moveX = pick(0.3) ? (pick(0.5) ? 1 : -1) : 0;
          cmd.run = pick(0.5);
          cmd.jump = pick(0.15);
          if (pick(0.25)) {
            const was = { x: s.x, z: s.z, v: Math.hypot(s.vx, s.vz), mode: s.mode };
            switchVehicle(s, world, 'ride');
            if (s.mode === was.mode) count.refused++;
            const moved = Math.hypot(s.x - was.x, s.z - was.z);
            const gained = Math.hypot(s.vx, s.vz) - was.v;
            if (moved > 1.2 || gained > 0.01) jumps.push(`tick ${s.tick}: ${was.mode} to ${s.mode} moved ${moved.toFixed(2)} m, ${gained.toFixed(2)} m/s faster`);
          }
        }
        stepPlayer(s, cmd, world);
        probe.check(s, `rider ${k}`);
        for (const e of s.ride?.events ?? []) {
          if (e.n <= seen) continue;
          seen = e.n;
          if (e.kind in count) count[e.kind as keyof typeof count]++;
        }
      }
    }
    note(`random riders: ${probe.steps} steps checked, ${probe.riding} on the bike, ${JSON.stringify(count)}, closest wall ${probe.minWall.toFixed(4)} m, top ${probe.maxSpeed.toFixed(1)} m/s${jumps.length ? `, jumps: ${jumps.slice(0, 8).join('; ')}` : ''}`);
    expect(count.mount).toBeGreaterThan(100);
    expect(jumps).toEqual([]);
  }, 120_000);

  it('gets on and off at any free spot, walking or running', () => {
    const { world } = campus;
    const b = world.bounds;
    const rnd = random(77);
    const probe = new Probe(world);
    let tried = 0;
    let refused = 0;
    let nearWall = 0;
    while (tried < 4000) {
      const x = b.minX + 5 + rnd() * (b.maxX - b.minX - 10);
      const z = b.minZ + 5 + rnd() * (b.maxZ - b.minZ - 10);
      if (!world.collision.isFree(x, z, PLAYER.radius)) continue;
      const wall = world.collision.distanceToWalls(x, z, 3);
      if (wall > 2.5 && tried % 2) continue; // half of them close to walls
      tried++;
      if (wall < 1.2) nearWall++;
      const yaw = rnd() * 6.28 - 3.14;
      const s = stand(x, z, yaw, rnd() < 0.5 ? 0 : 6);
      const speed = Math.hypot(s.vx, s.vz);
      if (!getOn(s, world)) {
        refused++;
        expect(wall, `refused at (${x}, ${z})`).toBeLessThan(RIDE.wheelbase + RIDE.bodyRadius);
        expect(s.mode).toBe('walk');
        continue;
      }
      probe.check(s, 'got on');
      stepPlayer(s, { ...emptyCommand(yaw, 0), moveZ: 1 }, world);
      probe.check(s, 'first step');
      const v = Math.hypot(s.vx, s.vz);
      // Unless it gets on right before a curb.
      let even = true;
      for (let d = -0.3; d < 1.6; d += 0.05) even &&= Math.abs(world.groundAt(x + Math.sin(yaw) * (d + 0.05), z - Math.cos(yaw) * (d + 0.05)) - world.groundAt(x + Math.sin(yaw) * d, z - Math.cos(yaw) * d)) < 0.02;
      if (wall > 2.5 && even) expect(v).toBeGreaterThan(speed * 0.97);
      getOff(s, world);
      probe.check(s, 'got off');
      expect(Math.hypot(s.vx, s.vz)).toBeLessThanOrEqual(v + 1e-9);
    }
    note(`on and off: ${tried} spots, ${nearWall} within 1.2 m of a wall, refused ${refused}`);
    expect(refused / tried).toBeLessThan(0.02);
  }, 60_000);

  it('moves the camera smoothly down 7th Street, at any frame rate', () => {
    const { world, paths } = campus;
    const route = routes(paths).find((r) => r.id === 'seventh')!;
    for (const [name, rate] of [['60 Hz', 60], ['144 Hz', 144], ['uneven', 0]] as const) {
      const rnd = random(5);
      const pilot = new Pilot(route.points, { run: true });
      const [a, b] = [route.points[0]!, pilot.at(2)];
      const s = stand(a[0], a[1], bearing(b[0] - a[0], b[1] - a[1]));
      expect(getOn(s, world)).toBe(true);
      const v = new Viewer(world, s, (p) => pilot.command(p));
      const frames = v.run(30, rate || (() => 0.008 + rnd() * 0.02));
      let low = Infinity;
      let high = 0;
      let bob = 0;
      let turn = 0;
      let roll = 0;
      let uneven = 0;
      for (let i = 2; i < frames.length; i++) {
        const [o, p, q] = [frames[i - 2]!, frames[i - 1]!, frames[i]!];
        const eye = q.y - world.groundAt(q.x, q.z);
        low = Math.min(low, eye);
        high = Math.max(high, eye);
        bob = Math.max(bob, Math.abs(q.y - p.y) / q.dt);
        turn = Math.max(turn, Math.abs(wrapAngle(q.yaw - p.yaw)) / q.dt);
        roll = Math.max(roll, Math.abs(q.roll));
        // How much the speed over the ground changes between two frames: what the eye sees as jitter.
        const v1 = Math.hypot(p.x - o.x, p.z - o.z) / p.dt;
        const v2 = Math.hypot(q.x - p.x, q.z - p.z) / q.dt;
        if (i > 40) uneven = Math.max(uneven, Math.abs(v2 - v1) * q.dt);
      }
      note(`camera, ${name}: ${frames.length} frames, eye ${low.toFixed(2)} to ${high.toFixed(2)} m above the ground, up or down at most ${bob.toFixed(2)} m/s, turning at most ${(turn / DEG).toFixed(0)} deg/s, roll at most ${(roll / DEG).toFixed(1)} deg, off an even pace by at most ${(uneven * 1000).toFixed(1)} mm in a frame`);
      expect(low).toBeGreaterThan(1.3);
      expect(high).toBeLessThan(1.9);
      expect(roll / DEG).toBeLessThan(6.5);
      expect(uneven).toBeLessThan(0.02);
    }
  }, 60_000);
});
}
