/** The Interiors track's own audit on this building: npx tsx labs/interiors-rec_center/audit.ts */
import { audit } from '../../src/interiors/audit';
import { openCenter } from './walker';

const { space, query } = await openCenter();
const a = audit(space, query);
const at = (list: number[][]) => list.slice(0, 40).map((r) => `(${r.map((n) => n.toFixed(2)).join(', ')})`).join(' ');
console.log('area', JSON.stringify(a.area));
console.log('entered', a.entered.join(' '), 'of', space.data.doors.filter((d) => d.outside && space.doors[d.id]).map((d) => d.id).join(' '));
console.log('drops', a.drops.length, at(a.drops));
console.log('bare', a.bare.length, at(a.bare));
const where = new Map(space.spots().map((s) => [s.id, s]));
console.log('lost spots', a.lostSpots.length, a.lostSpots.map((id) => `${id.split(':')[1]}(${space.frame.grid(where.get(id)!.x, where.get(id)!.z).map((n) => n.toFixed(1)).join()},${where.get(id)!.y.toFixed(1)})`).join(' '));
process.exitCode = a.drops.length + a.bare.length + a.lostSpots.length ? 1 : 0;
