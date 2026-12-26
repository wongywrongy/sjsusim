import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { type Heard, type TalkFile, between, pick } from './talk';

const file = JSON.parse(readFileSync('public/data/people/lines.json', 'utf8')) as TalkFile;
const quiet = file.quietMinutes * 60;
let seed = 7;
const random = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;

describe('campus lines', () => {
  it('has 8 to 10 short lines per type, and no text twice', () => {
    const seen = new Set<string>();
    for (const [id, type] of Object.entries(file.types)) {
      expect(type.lines.length, id).toBeGreaterThanOrEqual(8);
      expect(type.lines.length, id).toBeLessThanOrEqual(10);
      for (const l of type.lines) {
        for (const beat of l.say) expect(beat.length, beat).toBeLessThanOrEqual(90);
        const text = l.say.join('|');
        expect(seen.has(text), text).toBe(false);
        seen.add(text);
      }
    }
  });
  it('has unique ids, and exchanges only between types that exist', () => {
    const ids = [...Object.values(file.types).flatMap((t) => t.lines), ...file.exchanges].map((l) => l.id);
    expect(new Set(ids).size).toBe(ids.length);
    for (const e of file.exchanges) {
      expect(file.types[e.a], e.id).toBeDefined();
      expect(file.types[e.b], e.id).toBeDefined();
    }
  });
  it('never repeats a line within ten minutes, for any number of people of a type, and comes back afterwards', () => {
    for (const type of Object.values(file.types)) {
      let heard: Heard = {};
      const last = new Map<string, number>();
      let said = 0;
      for (let now = 0; now < 3600; now += 5) {
        if (now === 1800) heard = JSON.parse(JSON.stringify(heard)) as Heard; // a saved game remembers
        const line = pick(type.lines, heard, now, quiet, random());
        if (!line) continue;
        if (last.has(line.id)) expect(now - last.get(line.id)!).toBeGreaterThanOrEqual(600);
        last.set(line.id, now);
        said++;
      }
      expect(said).toBeGreaterThan(type.lines.length * 4);
    }
  });
  it('finds an exchange from either side', () => {
    expect(between(file, 'business', 'startup')).toEqual(between(file, 'startup', 'business'));
    expect(between(file, 'psych', 'couple').length).toBeGreaterThan(0);
  });
});
