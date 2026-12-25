/** The files and the sounds made in code: complete, credited, small, clean. */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { onsetShift } from './bank';
import { cueData, makeAll, synthData } from './made';
import { safetyCurve, sliderGain } from './mixer';
import { SOUNDS, type SoundId } from './sounds.gen';
import { CUE_IDS, CUE_USE, SYNTH_RATE, type SynthId, renderCue, renderSynth } from './synth';

const IDS = Object.keys(SOUNDS) as SoundId[];
const peak = (x: Float32Array): number => x.reduce((m, v) => Math.max(m, Math.abs(v)), 0);

describe('the recordings', () => {
  it('match the table, with nothing left over, in under 4 MB', () => {
    expect(readdirSync('public/audio').sort()).toEqual(IDS.map((id) => SOUNDS[id].file.replace('audio/', '')).sort());
    let total = 0;
    for (const id of IDS) {
      const { size } = statSync(`public/${SOUNDS[id].file}`);
      expect(size).toBe(SOUNDS[id].bytes);
      total += size;
    }
    expect(total).toBeLessThan(4e6);
  });

  it('are free to use, and every one is credited in credits/audio.md', () => {
    const credits = readFileSync('credits/audio.md', 'utf8');
    for (const id of IDS) {
      expect(SOUNDS[id].credits.length).toBeGreaterThan(0);
      expect(credits).toContain(SOUNDS[id].file);
      for (const c of SOUNDS[id].credits) {
        expect(['CC0 1.0', 'Public domain', 'Synthesized']).toContain(c.license);
        expect(c.author.trim()).not.toBe('');
        expect(c.title.trim()).not.toBe('');
        expect(c.url).toMatch(/^https:\/\//);
        expect(credits).toContain(c.url);
      }
    }
  });

  it('have takes that lie inside the file, apart from each other, with a source each', () => {
    for (const id of IDS) {
      const { kind, takes, seconds, credits } = SOUNDS[id];
      expect(Boolean(takes)).toBe(kind === 'takes');
      let end = 0;
      for (const t of takes ?? []) {
        expect(t.at).toBeGreaterThan(end + 0.02);
        end = t.at + t.dur;
        expect(end).toBeLessThan(seconds);
        if (t.peak !== undefined) expect(t.peak).toBeLessThan(t.dur);
        expect(credits[t.credit]).toBeDefined();
      }
    }
  });
});

describe('the encoder delay', () => {
  const file = (first: number): Float32Array => Float32Array.from({ length: 48000 }, (_, i) => (i < first ? 0 : Math.sin(i)));
  it('is found and undone', () => {
    expect(onsetShift(file(4800 + 2257), 48000, 0.1)).toBeCloseTo(2257 / 48000, 3);
    expect(onsetShift(file(4800), 48000, 0.1)).toBeCloseTo(0, 3);
  });
  it('is not guessed when the measurement makes no sense', () => {
    expect(onsetShift(file(30000), 48000, 0.1)).toBe(0);
    expect(onsetShift(new Float32Array(48000), 48000, 0.1)).toBe(0);
  });
});

describe('the interface sounds', () => {
  it.each(CUE_IDS)('%s is short, clean and starts and ends at zero', (id) => {
    const x = renderCue(id, 48000);
    expect(x.every(Number.isFinite)).toBe(true);
    expect(x.length / 48000).toBeLessThan(4.5);
    expect(peak(x)).toBeGreaterThan(0.04);
    expect(peak(x)).toBeLessThan(0.7);
    expect(Math.abs(x[0]!)).toBeLessThan(1e-3);
    expect(Math.abs(x.at(-1)!)).toBeLessThan(1e-4);
    expect(CUE_USE[id]).toBeTruthy();
  });
});

describe('the synthesized textures', () => {
  it.each(Object.keys(SYNTH_RATE) as SynthId[])('%s is level and has no offset', (id) => {
    const x = renderSynth(id, SYNTH_RATE[id]);
    expect(x.every(Number.isFinite)).toBe(true);
    expect(peak(x)).toBeLessThan(1);
    expect(Math.abs(x.reduce((a, b) => a + b, 0) / x.length)).toBeLessThan(2e-3);
  });
});

describe('the last stage', () => {
  it('changes nothing below -3 dB and never reaches full scale', () => {
    const curve = safetyCurve();
    const at = (x: number): number => curve[Math.round(((x / 2 + 1) / 2) * (curve.length - 1))]!;
    for (const x of [-0.7, -0.3, 0, 0.2, 0.7]) expect(at(x)).toBeCloseTo(x, 3);
    expect(peak(curve)).toBeLessThan(1);
    for (let i = 1; i < curve.length; i++) expect(curve[i]!).toBeGreaterThanOrEqual(curve[i - 1]!);
    expect([sliderGain(0), sliderGain(1), sliderGain(7)]).toEqual([0, 1, 1]);
  });
});

describe('making them ahead', () => {
  it('covers everything the game may ask for, under the names it asks with', () => {
    const made = new Map([...makeAll(48000)].map((m) => [m.key, m.data]));
    expect(made.size).toBe(CUE_IDS.length + Object.keys(SYNTH_RATE).length);
    for (const id of CUE_IDS) expect(cueData(id, 48000)).toBe(made.get(`${id} 48000`));
    for (const id of Object.keys(SYNTH_RATE) as SynthId[]) expect(synthData(id)).toBe(made.get(id));
  });
});
