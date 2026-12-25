/**
 * Writes legs.json: how far it is from every door to every building, and which signs can be read from each arrival point.
 *
 *   npx tsx labs/game-passing-period/tools/legs.ts
 *
 * The day's schedule is built from this file, not from routes found in the browser: two browsers may round a route
 * differently, and everybody has to get the same day. Run it again when doors, footprints or arrival points change.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import type { DoorLink } from '../../../shared/types';
import { buildWorld, checkManifest } from '../../../src/app/world';
import { ARRIVALS, STANDS, canRead, resolveCampus, signsOf } from '../campus';
import { Nav } from '../nav';

const root = new URL('../../../', import.meta.url);
const { manifest } = checkManifest(JSON.parse(readFileSync(new URL('public/data/manifest.json', root), 'utf8')));
const world = buildWorld(manifest, null);
const campus = resolveCampus(manifest, world.collision, JSON.parse(readFileSync(new URL('public/data/nav/doors.json', root), 'utf8')) as DoorLink[]);
for (const p of campus.problems) console.warn('!', p);
const nav = new Nav(world.collision);
// Some doors open on a courtyard whose passage the gray footprints close. Nobody can start or finish there.
const outside = nav.flood(ARRIVALS[0]!.at);
const classes = campus.buildings
  .map((b) => ({ ...b, doors: b.doors.filter((d) => Number.isFinite(outside([d.outX, d.outZ])) || console.warn(`! closed in: ${b.code} door ${d.id}`)) }))
  .filter((b) => b.doors.length > 0);

/** Meters to the nearest door of a building, and which door that is. */
type To = [meters: number, door: number];
const nearest = (reach: (to: [number, number]) => number, b: (typeof classes)[number]): To =>
  b.doors.map((t, i): To => [Math.round(reach([t.outX, t.outZ])), i]).sort((p, q) => p[0] - q[0])[0]!;

const doors: Record<string, { at: [number, number]; to: Record<string, To> }[]> = {};
for (const b of classes) {
  doors[b.code] = b.doors.map((d) => {
    const reach = nav.flood([d.outX, d.outZ]);
    const to: Record<string, To> = {};
    for (const c of classes) if (c.code !== b.code) to[c.code] = nearest(reach, c);
    return { at: [round(d.x), round(d.z)], to };
  });
}
const arrivals = ARRIVALS.map(({ name, at }) => {
  if (!world.collision.isFree(at[0], at[1], 0.5)) console.warn(`! arrival "${name}" is inside something`);
  const reach = nav.flood(at);
  const sees: Record<string, { to: To; yaw: number }> = {};
  for (const b of classes) {
    const signs = signsOf(b, world.collision).filter((s) => canRead(world.collision, at[0], at[1], s));
    if (!signs.length) continue;
    const s = signs.sort((p, q) => Math.hypot(p.x - at[0], p.z - at[1]) - Math.hypot(q.x - at[0], q.z - at[1]))[0]!;
    sees[b.code] = {
      to: nearest(reach, b),
      yaw: Math.round((Math.atan2(s.x - at[0], -(s.z - at[1])) * 180) / Math.PI),
    };
  }
  return { name, at, sees };
});
for (const s of STANDS) if (!world.collision.isFree(s.at[0], s.at[1], 1.2)) console.warn('! coffee stand inside something:', s.at);

const lines = ['{', '  "doors": {'];
const codes = Object.keys(doors).sort();
codes.forEach((c, i) => {
  lines.push(`    "${c}": [`);
  doors[c]!.forEach((d, k) => lines.push(`      ${JSON.stringify(d)}${k < doors[c]!.length - 1 ? ',' : ''}`));
  lines.push(`    ]${i < codes.length - 1 ? ',' : ''}`);
});
lines.push('  },', '  "arrivals": [');
arrivals.forEach((a, i) => lines.push(`    ${JSON.stringify(a)}${i < arrivals.length - 1 ? ',' : ''}`));
lines.push('  ]', '}', '');
writeFileSync(new URL('../legs.json', import.meta.url), lines.join('\n'));
for (const a of arrivals) console.log(a.name.padEnd(40), Object.entries(a.sees).map(([c, s]) => `${c} ${s.to[0]} m`).join(', ') || 'sees nothing');

function round(v: number): number {
  return Math.round(v * 10) / 10;
}
