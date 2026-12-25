/** Where people on campus go, and when they may cross a street. */
import type { Manifest, RoadGraph } from '../../../shared/types';
import type { WalkGraph } from './graph';
import { Dice } from './sim';

export interface Door {
  id: string;
  building: string;
}

/** Most places people go to: a table of routes for each. */
const GOALS = 72;

/** The doors of campus buildings, one of every building first, in a seeded order. */
export function goalsOf(graph: WalkGraph, doors: readonly Door[], manifest: Pick<Manifest, 'buildings'>): number[] {
  const campus = new Set(manifest.buildings.filter((b) => b.campus).map((b) => b.id));
  const dice = new Dice(77);
  const by = new Map<string, number[]>();
  for (const d of doors) {
    const node = graph.index.get(`door:${d.id}`);
    if (node === undefined || !campus.has(d.building) || !graph.out[node]!.length) continue;
    by.set(d.building, [...(by.get(d.building) ?? []), node]);
  }
  const rows = [...by.values()].map((v) => ({ v, k: dice.next() })).sort((a, b) => a.k - b.k).map((r) => r.v);
  const out: number[] = [];
  for (let i = 0; out.length < GOALS && rows.some((r) => i < r.length); i++) for (const r of rows) if (i < r.length && out.length < GOALS) out.push(r[i]!);
  return out;
}

/** Crossings with a signal: people go in a phase in which no straight traffic crosses them. */
export function phasesOf(graph: WalkGraph, roads: RoadGraph): void {
  const cars = new Map<string, Set<number>>();
  for (const t of roads.turns as unknown as { crosses?: string[]; phase?: number; kind: string }[])
    if (t.kind === 'straight' && t.phase !== undefined) for (const c of t.crosses ?? []) cars.set(c, (cars.get(c) ?? new Set()).add(t.phase));
  const count = new Map(roads.junctions.map((j) => [j.id, j.control === 'signal' ? (j.phases?.length ?? 0) : 0]));
  graph.edges.forEach((e) => {
    if (!e.junction) return;
    const busy = cars.get(e.id) ?? new Set<number>();
    for (let k = 0; k < (count.get(e.junction) ?? 0); k++) if (!busy.has(k)) return void (e.phase = k);
  });
}
