import { writeFileSync } from 'node:fs';
import { it } from 'vitest';
import { stepPlayer } from '../../src/player/sim';
import { createPlayerState, emptyCommand } from '../../src/player/state';
import { getOn } from '../../src/ride';
import { rideSpeed } from '../../src/ride/state';
import { loadCampus } from './campus';
import { bearing } from './pilot';

const DEG = Math.PI / 180;
it('spot', async () => {
  const out: string[] = [];
  const { world } = await loadCampus(false);
  const cx = 519.8;
  const cz = 89.5;
  for (let z = cz - 3; z <= cz + 3; z += 0.2) {
    let line = `${z.toFixed(1)} `;
    for (let x = cx - 5; x <= cx + 5; x += 0.1) line += world.collision.solidAt(x, z) ? '#' : world.collision.isFree(x, z, 0.35) ? '.' : '-';
    out.push(line);
  }
  // Ride there the way the crash did.
  const b = world.manifest.buildings.find((q) => q.id === 'w25774741')!;
  const ring = b.footprint[0]!.outer;
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i]!;
    const c = ring[(i + 1) % ring.length]!;
    const len = Math.hypot(c[0] - a[0], c[1] - a[1]);
    if (len < 3) continue;
    const mx = (a[0] + c[0]) / 2;
    const mz = (a[1] + c[1]) / 2;
    for (const flip of [1, -1]) {
      const nx = (-(c[1] - a[1]) / len) * flip;
      const nz = ((c[0] - a[0]) / len) * flip;
      if (world.collision.solidAt(mx - nx * 0.3, mz - nz * 0.3) !== b.id) continue;
      const ox = nx * Math.cos(60 * DEG) - nz * Math.sin(60 * DEG);
      const oz = nz * Math.cos(60 * DEG) + nx * Math.sin(60 * DEG);
      const yaw = bearing(-ox, -oz);
      const s = createPlayerState({ x: mx + ox * 12, z: mz + oz * 12, y: world.groundAt(mx + ox * 12, mz + oz * 12), yaw, vx: Math.sin(yaw) * 11, vz: -Math.cos(yaw) * 11 });
      if (!world.collision.isFree(s.x, s.z, 0.35) || !getOn(s, world)) continue;
      for (let k = 0; k < 300; k++) stepPlayer(s, { ...emptyCommand(yaw, 0), moveZ: 1, run: true }, world);
      if (Math.hypot(s.x - cx, s.z - cz) > 1) continue;
      out.push(`start ${(mx + ox * 12).toFixed(1)},${(mz + oz * 12).toFixed(1)} yaw ${(yaw / DEG).toFixed(0)}`);
      for (let k = 0; k < 240; k++) {
        if (k % 12 === 0) out.push(`${k} ${s.mode} rear ${s.x.toFixed(3)},${s.z.toFixed(3)} front ${s.ride!.fx.toFixed(3)},${s.ride!.fz.toFixed(3)} heading ${(s.ride!.heading / DEG).toFixed(1)} v ${rideSpeed(s).toFixed(2)} swing ${s.ride!.swing} jam ${s.ride!.jamTime.toFixed(2)} stuck ${s.ride!.stuckTime.toFixed(2)} wall ${s.ride!.wallTime.toFixed(2)}`);
        stepPlayer(s, { ...emptyCommand(30 * DEG, 0), moveZ: 1, run: true }, world);
      }
    }
  }
  writeFileSync('.tmp/ride/spot.txt', out.join('\n'));
}, 60000);
