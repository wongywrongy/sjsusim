import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { BuildingEntry, Manifest, PathFeature, XZ } from '../../shared/types';
import { type MapSource, breakName, directory, distance, eighth, headingTo, inRing, onSheet, placeAt, roomFor, streetName, turn, unturn } from './geo';
import { DAY, NIGHT, ON_MARK } from './map';

const DEG = Math.PI / 180;
const read = <T>(name: string) => JSON.parse(readFileSync(new URL(`../../public/data/${name}.json`, import.meta.url), 'utf8')) as T;
const buildings = read<Manifest>('manifest').buildings;
const paths = read<PathFeature[]>('paths');
const center = (b: BuildingEntry): XZ => [b.anchor[0], b.anchor[2]];
const library = buildings.find((b) => b.id === 'w25774796')!;
const tower = buildings.find((b) => b.name === 'Tower Hall')!;

describe('which way is which', () => {
  it('headings are compass headings: -Z is north, +X is east', () => {
    expect(headingTo(0, 0, 0, -10)).toBeCloseTo(0);
    expect(headingTo(0, 0, 10, 0)).toBeCloseTo(90 * DEG);
    expect([0, 90, 180, 270, 359].map((d) => eighth(d * DEG))).toEqual([0, 2, 4, 6, 0]);
  });
  it('King Library lies west of Tower Hall, and to its left on the sheet', () => {
    expect(eighth(headingTo(...center(tower), ...center(library)))).toBeGreaterThanOrEqual(5);
    expect(turn(...center(library))[0]).toBeLessThan(turn(...center(tower))[0]);
  });
  it('the arrow for a heading points where that heading leads on the sheet', () => {
    for (const d of [0, 37, 90, 200, 300]) {
      const [u, v] = turn(Math.sin(d * DEG), -Math.cos(d * DEG));
      expect(Math.cos(Math.atan2(u, -v) - onSheet(d * DEG))).toBeCloseTo(1);
    }
  });
  it('4th Street stands upright and San Fernando Street lies flat', () => {
    const lean = (name: string) => {
      const p = paths.filter((w) => w.name === name).flatMap((w) => w.points.map(([x, z]) => turn(x, z)));
      return [Math.max(...p.map((q) => q[0])) - Math.min(...p.map((q) => q[0])), Math.max(...p.map((q) => q[1])) - Math.min(...p.map((q) => q[1]))] as const;
    };
    const [fourth, fernando] = [lean('South 4th Street'), lean('East San Fernando Street')];
    expect(fourth[1]).toBeGreaterThan(fourth[0] * 8);
    expect(fernando[0]).toBeGreaterThan(fernando[1] * 8);
  });
  it('turning goes both ways', () => {
    const [x, z] = unturn(...turn(12, -345));
    expect([x, z].map(Math.round)).toEqual([12, -345]);
  });
});

describe('names', () => {
  const src: MapSource = { buildings, areas: [], paths, points: [] };
  it('the directory has every named campus building once, by name', () => {
    const list = directory(src);
    expect(list).toHaveLength(buildings.filter((b) => b.campus && b.name).length);
    expect(list.map((s) => s.n)).toEqual(list.map((_, i) => i + 1));
    expect(list.find((s) => s.name === 'King Library')?.full).toMatch(/Martin Luther King/);
  });
  it('says where you are: inside, next to, or nowhere in particular', () => {
    const box: BuildingEntry = { ...tower, anchor: [0, 0, 0], footprint: [{ outer: [[-10, -10], [10, -10], [10, 10], [-10, 10]] }] };
    const one: MapSource = { buildings: [box], areas: [], paths: [], points: [] };
    expect(placeAt(0, 0, one)).toEqual({ name: 'Tower Hall', near: false });
    expect(placeAt(25, 0, one)).toEqual({ name: 'Tower Hall', near: true });
    expect(placeAt(90, 0, one)).toBeNull();
  });
  it('gives distances as people there do', () => {
    const unit = { feet: '{n} ft', miles: '{n} mi', meters: '{n} m' };
    expect(distance(100, 'en-US', unit)).toBe('350 ft');
    expect(distance(1000, 'en-US', unit)).toBe('0.6 mi');
    expect(distance(103, 'de-DE', unit)).toBe('100 m');
  });
  it('shortens streets as the signs do', () => expect(streetName('South 4th Street')).toBe('S 4th St'));
  it('breaks a name evenly, never inside a word', () => {
    expect(breakName('Recreation and Aquatic Center', 2, (t) => t.length)).toEqual(['Recreation and', 'Aquatic Center']);
    expect(breakName('Library', 2, (t) => t.length)).toBeNull();
  });
  it('finds room inside the walls, not in the courtyard', () => {
    const outer: XZ[] = [[0, 0], [100, 0], [100, 60], [0, 60]];
    const yard: XZ[] = [[10, 10], [90, 10], [90, 40], [10, 40]];
    const fit = roomFor([outer, yard], ['Hall'], 2, 1);
    const [w, h] = [fit.em * 2, fit.em];
    for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1], [0, 0]] as const) {
      const p = [fit.u + (u * w) / 2.01, fit.v + (v * h) / 2.01] as const;
      expect(inRing(...p, outer)).toBe(true);
      expect(inRing(...p, yard)).toBe(false);
    }
    expect(fit.em).toBeGreaterThan(14);
  });
});

const light = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a: string, b: string) => {
  const [hi, lo] = [light(a), light(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
};

describe('every text can be read on whatever it stands on', () => {
  it.each([['day', DAY], ['night', NIGHT]] as const)('on the map by %s', (when, c) => {
    const pairs = [[c.onLot, c.lot], [ON_MARK[when], c.mark], [c.onYou, c.you], ...[c.back, c.street, c.ground, c.campus].map((on) => [c.soft, on]), ...[c.lawn, c.pave, c.water].map((on) => [c.ink, on])];
    for (const [text, on] of pairs) expect(contrast(text!, on!), `${text} on ${on}`).toBeGreaterThanOrEqual(4.5);
  });

  const css = ['shell.html', 'ui.css'].map((f) => readFileSync(new URL(f, import.meta.url), 'utf8')).join('\n');
  const tokens = (selector: string) => Object.fromEntries([...css.matchAll(new RegExp(`\\n *${selector} \\{([^}]*)\\}`, 'g'))].flatMap((m) => [...m[1]!.matchAll(/--([\w-]+): (#[0-9a-f]{6})/g)].map((t) => [t[1], t[2]])));
  const day = tokens(':root') as Record<string, string>;
  const night = { ...day, ...(tokens(':root\\[data-night\\]') as Record<string, string>) };
  it.each([['day', day], ['night', night]])('on the signs by %s', (_, c) => {
    const pairs = [['text', 'sign'], ['text', 'sign-2'], ['text', 'over'], ['soft', 'sign'], ['soft', 'sign-2'], ['soft', 'over'], ['soft', 'deep'], ['on-you', 'you'], ['sign', 'text'], ['lit-soft', 'text'], ['sign', 'you']];
    for (const [text, on] of pairs) expect(contrast(c[text!]!, c[on!]!), `${text} on ${on}`).toBeGreaterThanOrEqual(4.5);
  });
});
