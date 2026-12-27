import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { type CarType, TYPES } from '../../cars/catalog';
import type { RoadGraph } from '../../../shared/types';
import type { GarageData } from '../files';
import { DOORS, around, doorBox, doorRoom } from './door';
import type { TrafficFile } from './plan';
import type { Parked } from './sim';
import { type BayTable, Ways, meet, sizeOf } from './ways';

const json = <T>(f: string): T => JSON.parse(readFileSync(f, 'utf8')) as T;
const ways = new Ways(json<GarageData>('public/data/garage/south.json'), json<RoadGraph>('public/data/nav/roads.json'), json<TrafficFile>('public/data/garage/traffic.json').streets, json<BayTable>('public/data/garage/south-bays.json'));
const types = Object.keys(TYPES) as CarType[];
const stand = (bay: (typeof ways.bays)[number], type: CarType): Parked => {
  const lean = { side: 0, fore: 0, turn: 0 };
  return { stay: { type, lean } as Parked['stay'], bay, since: 0, ...ways.parked(bay, sizeOf(type), lean) };
};

describe('the driver gets out', () => {
  it('every hinge is where the model has it', () => {
    for (const type of types) {
      const b = readFileSync(`public/models/cars/${TYPES[type].file}.glb`), { nodes } = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)).toString()) as { nodes: { name?: string; translation?: number[] }[] };
      const [x, , z] = nodes.find((n) => n.name === 'door_L')!.translation!;
      expect(Math.abs(x! - DOORS[type][0]) + Math.abs(z! - DOORS[type][1]), type).toBeLessThan(0.02);
    }
  });
  it('and no door goes through a car, a column or a wall, on its whole way', () => {
    const rooms: Record<string, number[]> = {};
    let hits = 0;
    ways.bays.forEach((bay, i) => {
      if (ways.empty.has(bay.at)) return;
      for (let k = 0; k < 4; k++) {
        const type = types[(i * 7 + k * 4) % types.length]!, next = (by: number) => ways.bays[bay.at + by], p = stand(bay, type);
        if (!ways.takes(bay, sizeOf(type))) continue;
        const all = [p, ...[1, -1].flatMap((by) => {
          const b = next(by), t = types[(i * 5 + k * 3 + by + 1) % types.length]!;
          return b && b.row === bay.row && ways.takes(b, sizeOf(t)) ? [stand(b, t)] : [];
        })];
        const open = doorRoom(ways, p, all), list = around(ways, p, all);
        (rooms[type] ??= []).push(open);
        for (let t = 0.01; t <= open; t += 0.01) if (list.some((o) => meet(doorBox(p, t), o))) hits++;
      }
    });
    console.log(Object.entries(rooms).map(([t, r]) => `${t} ${r.length}: middle ${r.sort((a, b) => a - b)[r.length >> 1]!.toFixed(2)}, shut ${r.filter((x) => x < 0.1).length}`).join('\n'));
    expect(hits).toBe(0);
  });
});
