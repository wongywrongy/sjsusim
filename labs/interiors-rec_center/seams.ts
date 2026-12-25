/**
 * Hairline gaps between floors, which a walk on a 25 cm grid steps over: npx tsx labs/interiors-rec_center/seams.ts
 * Stands a body on every free point of a 5 cm grid, storey by storey, and through every doorway in 1 cm steps, and asks where its feet end up.
 */
import { inRing } from '../../src/interiors/floors';
import { BOX, Explorer, openCenter } from './walker';

export async function seams(step = 0.05): Promise<string[]> {
  const lib = await openCenter();
  const { space, query } = lib;
  const out: string[] = [];
  const seen = new Set<string>();
  const note = (what: string, u: number, v: number, from: number, to: number) => {
    const k = `${what},${Math.round(u)},${Math.round(v)}`;
    if (!seen.has(k)) out.push(`${what} (${u.toFixed(2)}, ${v.toFixed(2)}) ${from.toFixed(2)}->${to.toFixed(2)}`);
    seen.add(k);
  };
  const body = { radius: 0.35, height: 1.8, stepUp: 0.4 };
  const ring = space.data.outline;
  // only where a walker gets to: from the paseo, as in check.ts
  const [sx, sz] = space.frame.point(-27, 47);
  const e = new Explorer(lib, { u: -27, v: 47, y: query.floorAt({ x: sx, y: 1, z: sz, ...body }) }, 0.25, undefined, BOX);
  for (const { id, h } of space.data.levels)
    for (let u = BOX.u0; u < BOX.u1; u += step)
      for (let v = BOX.v0; v < BOX.v1; v += step) {
        if (!inRing(ring, u, v) || space.roomAt(...at(u, h + 0.9, v))?.level !== id) continue;
        const [x, , z] = at(u, h, v);
        const y = query.floorAt({ x, y: h, z, ...body });
        if (Math.abs(y - h) > 0.6 && query.isFree({ x, y: h + 0.02, z, ...body, radius: 0.3 }) && !open(u, v, h) && e.near({ u, v, y: h }, 0.3) >= 0) note(`level ${h}`, u, v, h, y);
      }
  for (const d of space.data.doors) {
    if (d.kind === 'shut') continue;
    const [mu, mv] = [(d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2];
    let y = d.h;
    for (let s = -1.2; s < 1.6; s += 0.01) {
      const [u, v] = [mu + d.out[0] * s, mv + d.out[1] * s];
      const [x, , z] = at(u, 0, v);
      const to = query.floorAt({ x, y, z, ...body });
      if (Math.abs(to - y) > 0.3) note(`door ${d.id}`, u, v, y, to);
      else y = to;
    }
  }
  return out;

  function at(u: number, h: number, v: number): [number, number, number] {
    const [x, z] = space.frame.point(u, v);
    return [x, h, z];
  }
  /** Air on purpose: the openings in the second floor. Their edges have rails, which the audit walks along. */
  function open(u: number, v: number, h: number): boolean {
    return h > 1 && space.data.rooms.some((r) => r.id.endsWith('.air') && inRing(r.ring, u, v));
  }
}
if (process.argv[1]?.endsWith('seams.ts')) {
  const list = await seams();
  console.log(list.length ? `FAIL ${list.length} seams\n${list.join('\n')}` : 'ok   no seams');
  process.exitCode = list.length ? 1 : 0;
}
