import { Object3D } from 'three';
import { describe, expect, it } from 'vitest';
import { type Zone, addZone, watchZones } from './zones';

const zone = (id: string): Zone => ({ id, box: [0, 0, 0, 1, 1, 1], within: 10, bytes: 1, load: async () => new Object3D() });

describe('zones', () => {
  it('reach the stream system whether they come before it or after, and leave it again', () => {
    const log: string[] = [];
    const removeA = addZone(zone('a'));
    const stop = watchZones((z, added) => log.push(`${added ? '+' : '-'}${z.id}`));
    const removeB = addZone(zone('b'));
    removeA();
    removeA(); // twice does no harm
    expect(log).toEqual(['+a', '+b', '-a']);
    const again = addZone(zone('a')); // the name is free again
    removeA(); // the old handle does not take the new one away
    expect(log).toEqual(['+a', '+b', '-a', '+a']);
    stop();
    removeB();
    again();
    expect(log.length).toBe(4);
  });

  it('refuses a second zone with the same id', () => {
    const remove = addZone(zone('twin'));
    expect(() => addZone(zone('twin'))).toThrow(/twin/);
    remove();
  });
});
