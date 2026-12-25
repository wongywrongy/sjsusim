import { describe, expect, it, vi } from 'vitest';
import { KEY, Save, UPGRADES, VERSION, open } from './save';
import { SettingsStore, clean, defaults } from './settings';

const shelf = (text: string | null = null) => {
  const s = { text, getItem: () => s.text, setItem: (_: string, v: string) => void (s.text = v) };
  return s;
};
const stored = (s: { text: string | null }) => JSON.parse(s.text!) as Record<string, unknown>;

describe('the saved file', () => {
  it('has one version number, settings, and progress per game', () => {
    const s = shelf();
    const save = new Save(s);
    save.settings = { fov: 75 };
    save.setProgress('first-game', { found: ['w1'] });
    save.setProgress('bike', 3);
    expect(stored(s)).toEqual({ v: VERSION, settings: { fov: 75 }, progress: { 'first-game': { found: ['w1'] }, bike: 3 } });
    expect(new Save(s).progress('first-game')).toEqual({ found: ['w1'] });
    expect(KEY).toBe('sjsu-campus');
  });

  it('has an upgrade step for every version so far', () => expect(UPGRADES).toHaveLength(VERSION - 1));

  it('brings a file of any age up to date, one step at a time, and keeps what the steps do not know', () => {
    const steps = [
      (old: Record<string, unknown>) => ({ ...old, settings: { fov: (old.settings as { view: number }).view } }),
      (old: Record<string, unknown>) => ({ ...old, progress: { bike: (old.progress as { ride: number }).ride } }),
    ];
    const old = JSON.stringify({ v: 1, settings: { view: 80 }, progress: { ride: 2 }, extra: 'kept' });
    expect(open(old, 3, steps)).toEqual({ v: 3, settings: { fov: 80 }, progress: { bike: 2 }, extra: 'kept' });
    expect(open(JSON.stringify({ v: 2, settings: { fov: 70 }, progress: { ride: 1 } }), 3, steps)).toEqual({ v: 3, settings: { fov: 70 }, progress: { bike: 1 } });
  });

  it.each([null, '', '{', '[]', '7', '{"v":"x"}', '{"v":1,"settings":[],"progress":null}'])('opens %s as an empty file', (text) => {
    expect(open(text)).toEqual({ v: VERSION, settings: {}, progress: {} });
  });

  it('reads a file from a newer release but never writes over it', () => {
    const newer = JSON.stringify({ v: VERSION + 1, settings: { fov: 80 }, progress: {}, more: 1 });
    const s = shelf(newer);
    const save = new Save(s);
    expect(save.settings).toEqual({ fov: 80 });
    save.settings = {};
    expect(s.text).toBe(newer);
  });

  it('keeps what another tab wrote in the meantime', () => {
    const s = shelf();
    const [a, b] = [new Save(s), new Save(s)];
    a.setProgress('one', 1);
    b.setProgress('two', 2);
    expect(stored(s).progress).toEqual({ one: 1, two: 2 });
  });

  it('works for as long as the page is open when the browser stores nothing', () => {
    const no = () => { throw new Error('blocked'); };
    for (const storage of [null, { getItem: no, setItem: no }]) {
      const save = new Save(storage);
      save.settings = { fov: 60 };
      save.setProgress('one', 1);
      expect(save.settings).toEqual({ fov: 60 });
      expect(save.progress('one')).toBe(1);
    }
  });
});

describe('settings', () => {
  it('tells listeners at once, stores only what was changed, and is back after a reload', () => {
    const s = shelf();
    const settings = new SettingsStore(new Save(s));
    const heard = vi.fn();
    const stop = settings.on('fov', heard);
    settings.set('fov', 75);
    stop();
    settings.set('fov', 80);
    expect(heard.mock.calls).toEqual([[65], [75]]);
    expect(stored(s).settings).toEqual({ fov: 80 });
    expect(new SettingsStore(new Save(s)).get('fov')).toBe(80);
  });

  it('keeps every value within its range and drops nonsense', () => {
    expect(clean({ fov: 500, lookSpeed: -1, hours: 'noon', quality: 'ultra', invertY: 'yes', volumes: { master: 2, steps: Number.NaN, ride: 0.4 }, unknown: 1 })).toEqual({ fov: 90, lookSpeed: 0.25, volumes: { master: 1, ride: 0.4 } });
  });

  it('multiplies the master volume in; a group nobody touched stands at full', () => {
    const settings = new SettingsStore(new Save(null));
    settings.setVolume('master', 0.5);
    settings.setVolume('steps', 0.4);
    expect(settings.volume('steps')).toBeCloseTo(0.2);
    expect(settings.volume('ride')).toBe(0.5);
    expect(settings.volume('master')).toBe(0.5);
  });

  it('resets to the defaults and says so', () => {
    const s = shelf();
    const settings = new SettingsStore(new Save(s));
    settings.set('invertY', true);
    const heard = vi.fn();
    settings.on('invertY', heard);
    settings.reset();
    expect(heard).toHaveBeenLastCalledWith(defaults().invertY);
    expect(stored(s).settings).toEqual({});
  });
});
