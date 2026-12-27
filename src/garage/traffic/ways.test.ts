import { readFileSync, writeFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { RoadGraph } from '../../../shared/types';
import type { CarType } from '../../cars/catalog';
import type { GarageData } from '../files';
import { type BayTable, type Path, type Street, TIGHT, Ways, meet, boxAt, sizeOf } from './ways';

const json = <T>(f: string) => JSON.parse(readFileSync(f, 'utf8')) as T;
const file = json<{ streets: Street[]; types: Record<string, Record<string, number>> }>('public/data/garage/traffic.json');
const [garage, roads] = [json<GarageData>('public/data/garage/south.json'), json<RoadGraph>('public/data/nav/roads.json')];
const TABLE = 'public/data/garage/south-bays.json';
const NOT = { side: 0, fore: 0, turn: 0 };
const sizes = [...new Set(Object.values(file.types).flatMap((k) => Object.keys(k)))].map((t) => [t, sizeOf(t as CarType)] as const);
const mine = (kind: string, t: string) => t in file.types[kind]!;

// BAYS=1 npx vitest run src/garage/traffic/ways: after the garage or a car was changed (half a minute)
if (process.env.BAYS) {
  const { bays, ...rest } = new Ways(garage, roads, file.streets).survey(sizes.map(([, s]) => s));
  writeFileSync(TABLE, `{\n${Object.entries(rest).map(([k, v]) => `"${k}": ${JSON.stringify(v)},\n`).join('')}"bays": [\n${bays.map((x) => JSON.stringify(x)).join(',\n')}\n]\n}\n`);
}
const table = json<BayTable>(TABLE), ways = new Ways(garage, roads, file.streets, table);

/** Where the poses jump, turn on the spot, or bend tighter than a car can. */
function broken(p: Path): string | null {
  for (let i = 1; i < p.n; i++) {
    const d = Math.hypot(p.u[i]! - p.u[i - 1]!, p.v[i]! - p.v[i - 1]!), a = Math.abs(((p.a[i]! - p.a[i - 1]! + 9 * Math.PI) % (2 * Math.PI)) - Math.PI);
    const at = `${i}/${p.n} (${p.u[i]!.toFixed(1)}, ${p.v[i]!.toFixed(1)}) level ${p.k[i]}`;
    // the straight streets outside have poses twice as far apart
    if (d > (p.k[i]! < 0 && p.k[i - 1]! < 0 && !p.part[i] ? 0.85 : 0.45)) return `jump of ${d.toFixed(2)} at ${at}`;
    if (a > d / (TIGHT - 0.2) + 1e-6) return `turn of ${a.toFixed(2)} in ${d.toFixed(2)} at ${at}`;
    const z = Math.abs(ways.height(p.k[i]!, p.u[i]!, p.v[i]!) - ways.height(p.k[i - 1]!, p.u[i - 1]!, p.v[i - 1]!));
    if (z > (p.k[i]! < 0 || p.k[i - 1]! < 0 ? 0.45 : 0.12)) return `step of ${z.toFixed(2)} at ${at}`;
  }
  return null;
}
const against = (p: Path, size: (typeof sizes)[number][1]): string | null => {
  for (let i = 0; i < p.n; i++) {
    if (p.k[i]! < 0) continue;
    const b = boxAt(p.u[i]!, p.v[i]!, p.a[i]!, size, 0.05, 0.05);
    for (const o of ways.solid[p.k[i]!]!) if (meet(b, o)) return `(${b.u.toFixed(1)}, ${b.v.toFixed(1)}) level ${p.k[i]} part ${p.part[i]} against (${o.u.toFixed(1)}, ${o.v.toFixed(1)})`;
  }
  return null;
};

describe('ways through South Garage', () => {
  it('has a table that is up to date', () => {
    const fresh = new Ways(garage, roads, []);
    fresh.bays.forEach((b, i) => expect([b.kind, b.gap, b.aside], b.id).toEqual([ways.bays[i]!.kind, ways.bays[i]!.gap, ways.bays[i]!.aside]));
    for (const b of fresh.bays.filter((_, i) => i % 97 === 5)) for (const [t, s] of sizes) if (mine(b.kind, t)) {
      const [p, q] = [fresh.fit(b, s), ways.fit(ways.bays[b.at]!, s)];
      if (q) expect(p, `${b.id} ${t}`).not.toBeNull();
      if (p && q) expect([p.r, p.dir, p.over, p.late], `${b.id} ${t}`).toEqual([q.r, q.dir, q.over, q.late]);
    }
  }, 30000);

  it('has a turn into nearly every bay, whoever parks beside it', () => {
    const into = ways.bays.map((b) => sizes.filter(([t, s]) => mine(b.kind, t) && ways.takes(b, s)).length);
    const none = ways.bays.filter((b, i) => !into[i]);
    console.log('nobody gets into', none.length, 'of', ways.bays.length, none.filter((b) => b.kind !== 'end').map((b) => `${b.level}${'ABCDEFGHJKLMNP'[b.row % 14]}${b.u.toFixed(0)}`).join(' '));
    expect(none.length / ways.bays.length).toBeLessThan(0.07);
  });

  it('gets into every bay and out again, on roads a car can drive', () => {
    const bad = new Set<string>(), shut: string[] = [];
    let far = 0;
    for (const b of ways.bays.filter((_, i) => i % 5 === 1)) {
      const kinds = sizes.filter(([t, s]) => mine(b.kind, t) && ways.takes(b, s));
      if (!kinds.length) continue;
      const [t, s] = kinds[b.at % kinds.length]!, can = { in: 0, out: 0 };
      for (const st of file.streets) {
        const p = st.way === 'in' ? ways.wayIn(st, b, s, NOT) : ways.wayOut(b, st, s, NOT);
        if (!p) continue;
        can[st.way]++;
        const why = broken(p) ?? (ways.touches(p, s, 0.02, b).size ? 'touches somebody' : b.at % 7 ? null : against(p, s));
        far = Math.max(far, p.s[p.n - 1]!);
        if (why) bad.add(`${st.id} ${b.id} ${t}: ${why}`);
      }
      if (!can.in || !can.out) shut.push(`${b.id} ${b.u.toFixed(0)},${b.v.toFixed(0)} ${JSON.stringify(can)}`);
    }
    const list = [...bad];
    console.log(list.length, 'bad', list.filter((_, i) => i % Math.ceil(list.length / 25) === 0).join('\n'), 'longest', far.toFixed(0), 'no way', shut.length, shut.slice(0, 12));
    expect(list.length).toBe(0);
    expect(shut.length).toBe(0);
  }, 60000);
});
