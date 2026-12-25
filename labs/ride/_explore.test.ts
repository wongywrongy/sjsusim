import { writeFileSync } from 'node:fs';
import { it } from 'vitest';
import { stepPlayer } from '../../src/player/sim';
import { PLAYER, createPlayerState, emptyCommand, wrapAngle } from '../../src/player/state';
import { getOff, getOn, surfaceAt } from '../../src/ride';
import { rideSpeed } from '../../src/ride/state';
import { Probe } from '../../src/ride/testing';
import { loadCampus } from './campus';
import { bearing } from './pilot';

const DEG = Math.PI / 180;
it('crash', async () => {
  const out: string[] = [];
  const { world } = await loadCampus(false);
  const probe = new Probe(world);
  let n = 0;
  let stuck = 0;
  let buildings = 0;
  const ends: string[] = [];
  const worst: { what: string; away: number }[] = [];
  for (const b of world.manifest.buildings) {
    if (!b.campus) continue;
    const ring = b.footprint[0]!.outer;
    const edges = ring.map((p, i) => ({ a: p, b: ring[(i + 1) % ring.length]! })).map((e) => ({ ...e, len: Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]) })).filter((e) => e.len > 3).sort((p, q) => q.len - p.len);
    let used = 0;
    for (const e of edges) {
      if (used >= 3) break;
      const mx = (e.a[0] + e.b[0]) / 2;
      const mz = (e.a[1] + e.b[1]) / 2;
      for (const flip of [1, -1]) {
        const nx = (-(e.b[1] - e.a[1]) / e.len) * flip;
        const nz = ((e.b[0] - e.a[0]) / e.len) * flip;
        if (world.collision.solidAt(mx - nx * 0.3, mz - nz * 0.3) !== b.id) continue;
        let hits = 0;
        for (const angle of [0, 30, 60, -45]) {
          // From 12 m out, along a line that meets the middle of the wall at `angle` from square on.
          const c = Math.cos(angle * DEG);
          const s0 = Math.sin(angle * DEG);
          const ox = nx * c - nz * s0;
          const oz = nz * c + nx * s0;
          const sx = mx + ox * 12;
          const sz = mz + oz * 12;
          let clear = true;
          for (let d = 0.6 / c; d <= 12.5 && clear; d += 0.25) clear = world.collision.isFree(mx + ox * d, mz + oz * d, 0.4);
          if (!clear) continue;
          hits++;
          const yaw = bearing(-ox, -oz);
          const s = createPlayerState({ x: sx, z: sz, y: world.groundAt(sx, sz), yaw, vx: Math.sin(yaw) * 11, vz: -Math.cos(yaw) * 11 });
          if (!getOn(s, world)) { out.push(`${b.id} no room`); continue; }
          const what = `${b.id} ${b.name} at ${angle}`;
          let top = 0;
          let impact = 0;
          let hitTick = -1;
          let hitSpeed = 0;
          // Three seconds of pushing on against it.
          for (let i = 0; i < 60 * 5; i++) {
            const v0 = Math.abs(rideSpeed(s));
            stepPlayer(s, { ...emptyCommand(yaw, 0), moveZ: 1, run: true }, world);
            probe.check(s, what);
            top = Math.max(top, v0);
            if (hitTick < 0 && s.ride!.events.some((v) => v.kind === 'crash' || v.kind === 'scrape')) { hitTick = i; hitSpeed = v0; impact = s.ride!.events.at(-1)!.strength; }
          }
          const at = { x: s.x, z: s.z, mode: s.mode };
          const crashed = structuredClone(s);
          // Then turn round and leave.
          const back = wrapAngle(yaw + Math.PI);
          let left = -1;
          for (let i = 0; i < 60 * 6; i++) {
            stepPlayer(s, { ...emptyCommand(back, 0), moveZ: 1, run: true }, world);
            probe.check(s, what);
            if (left < 0 && Math.hypot(s.x - at.x, s.z - at.z) > 8) left = i / 60;
          }
          n++;
          const away = Math.hypot(s.x - at.x, s.z - at.z);
          if (left < 0) {
            // Which ways out are there from where it hit?
            const ways: string[] = [];
            let best = 0;
            for (let k = 0; k < 24; k++) {
              const q = structuredClone(crashed);
              const dir = (k * 15 - 180) * DEG;
              let far = 0;
              for (let i = 0; i < 60 * 6; i++) {
                stepPlayer(q, { ...emptyCommand(dir, 0), moveZ: 1 }, world);
                probe.check(q, what);
                far = Math.max(far, Math.hypot(q.x - at.x, q.z - at.z));
              }
              best = Math.max(best, far);
              if (far > 8) ways.push(String(k * 15 - 180));
            }
            // And on foot, straight, for comparison: is the place itself closed?
            let foot = 0;
            for (let k = 0; k < 24; k++) {
              const q = structuredClone(crashed);
              getOff(q, world);
              for (let i = 0; i < 60 * 6; i++) stepPlayer(q, { ...emptyCommand((k * 15 - 180) * DEG, 0), moveZ: 1 }, world);
              foot = Math.max(foot, Math.hypot(q.x - at.x, q.z - at.z));
            }
            const end = `heading ${(s.ride!.heading / DEG).toFixed(0)} looked ${(back / DEG).toFixed(0)} speed ${rideSpeed(s).toFixed(2)}`;
            ends.push(`${what}: ${end}, crash at ${at.x.toFixed(1)},${at.z.toFixed(1)}, ended ${s.x.toFixed(1)},${s.z.toFixed(1)}, best way out ${best.toFixed(1)} m, on foot ${foot.toFixed(1)} m, ways ${ways.length}/24: ${ways.slice(0, 12).join(' ')}`);
          }
          worst.push({ what: `${what}: hit at ${hitSpeed.toFixed(1)} m/s after ${(hitTick / 60).toFixed(2)} s, lost ${impact.toFixed(1)}, then ${at.mode}, 8 m away after ${left.toFixed(1)} s, end ${away.toFixed(1)} m ${s.mode} on ${surfaceAt(world, s.x, s.z)}`, away: left < 0 ? 0 : 1 / left });
          if (left < 0) stuck++;
        }
        if (hits) used++;
      }
    }
    if (used) buildings++;
  }
  worst.sort((p, q) => p.away - q.away);
  out.push(`${n} crashes into ${buildings} buildings, not away: ${stuck}, steps ${probe.steps}, min wall ${probe.minWall}, max speed ${probe.maxSpeed}`);
  out.push(...worst.slice(0, 40).map((w) => w.what));
  out.push('--- not away', ...ends);
  writeFileSync('.tmp/ride/campus_crash.txt', out.join('\n'));
}, 120000);
