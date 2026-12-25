import { writeFileSync } from 'node:fs';
import { it } from 'vitest';
import { stepPlayer } from '../../src/player/sim';
import { createPlayerState, emptyCommand } from '../../src/player/state';
import { getOn } from '../../src/ride';
import { rideSpeed } from '../../src/ride/state';
import { loadCampus } from './campus';

const DEG = Math.PI / 180;
it('stairs', async () => {
  const out: string[] = [];
  const { world } = await loadCampus(true);
  for (const [name, x, z, yaw] of [['long', 280.9, -202, 150], ['wide treads', 354.5, -182.7, 149]] as const) {
    const s = createPlayerState({ x, z, y: world.groundAt(x, z), yaw: yaw * DEG, vx: Math.sin(yaw * DEG) * 6, vz: -Math.cos(yaw * DEG) * 6 });
    getOn(s, world);
    out.push(name);
    for (let k = 0; k < 480; k++) {
      if (k % 6 === 0) {
        const r = s.ride!;
        out.push(`${(k / 60).toFixed(2)} ${s.mode} v ${rideSpeed(s).toFixed(2)} rear ${r.rearY.toFixed(2)}/${world.groundAt(s.x, s.z).toFixed(2)} air ${r.rearAir.toFixed(2)} front ${r.frontY.toFixed(2)}/${world.groundAt(r.fx, r.fz).toFixed(2)} air ${r.frontAir.toFixed(2)} heading ${(r.heading / DEG).toFixed(0)} stairs ${r.stairsDown.toFixed(1)} ped ${r.pedalling.toFixed(1)} wall ${r.wallTime.toFixed(2)} at ${s.x.toFixed(1)},${s.z.toFixed(1)} ${r.events.slice(-2).map((e) => e.kind + e.strength.toFixed(1)).join(' ')}`);
      }
      stepPlayer(s, { ...emptyCommand(yaw * DEG, 0), moveZ: 1 }, world);
    }
  }
  writeFileSync('.tmp/ride/stairs.txt', out.join('\n'));
}, 60000);
