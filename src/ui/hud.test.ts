import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { faceNames, hints } from './device';
import { Hud } from './hud';

let hud: Hud;
let seen: { actions: string[]; message: string | null };
beforeEach(() => {
  vi.useFakeTimers();
  hud = new Hud();
  hud.attach((actions, message) => (seen = { actions: actions.map((a) => `${a.input ?? 'use'}:${a.label}`), message }));
});
afterEach(() => void vi.useRealTimers());

describe('prompts', () => {
  it('shows any action by its label and input, and tells whoever offered it which one was taken', () => {
    const used = vi.fn();
    const door = { id: 'door:w25774831:2', label: 'Open the door' };
    hud.prompt(door, used);
    hud.prompt({ id: 'talk:ana', label: 'Talk to Ana', input: 'other' }, used);
    expect(seen.actions).toEqual(['use:Open the door', 'other:Talk to Ana']);
    expect(hud.press('use')).toBe(true);
    expect(used).toHaveBeenLastCalledWith(door);
    expect(hud.press('jump')).toBe(false);
  });

  it('gives an input to the newest action, and back to the older one after it', () => {
    hud.prompt({ id: 'sit', label: 'Sit down' });
    const gone = hud.prompt({ id: 'ride', label: 'Ride the bike' });
    expect(seen.actions).toEqual(['use:Ride the bike']);
    gone();
    expect(seen.actions).toEqual(['use:Sit down']);
  });

  it('changes a text in place, and an old "take away" does not touch the new one', () => {
    const old = hud.prompt({ id: 'door', label: 'Open the door' });
    hud.prompt({ id: 'door', label: 'Close the door' });
    old();
    expect(seen.actions).toEqual(['use:Close the door']);
  });

  it('is shown even if it was offered before there was a screen', () => {
    const early = new Hud();
    early.prompt({ id: 'a', label: 'Early' });
    const view = vi.fn();
    early.attach(view);
    expect(view).toHaveBeenCalledWith([{ id: 'a', label: 'Early' }], null);
  });
});

describe('messages', () => {
  it('come one after the other, each for its time', () => {
    hud.message('One', { seconds: 2 });
    hud.message('Two', { seconds: 3 });
    expect(seen.message).toBe('One');
    vi.advanceTimersByTime(2001);
    expect(seen.message).toBe('Two');
    vi.advanceTimersByTime(3001);
    expect(seen.message).toBeNull();
  });

  it('return to a standing message', () => {
    const stop = hud.message('Follow the lamps.', { stay: true });
    hud.message('Hello', { seconds: 1 });
    expect(seen.message).toBe('Hello');
    vi.advanceTimersByTime(1001);
    expect(seen.message).toBe('Follow the lamps.');
    stop();
    expect(seen.message).toBeNull();
  });

  it('wait while a menu is open', () => {
    hud.message('Read me', { seconds: 3 });
    vi.advanceTimersByTime(1000);
    hud.hold(true);
    vi.advanceTimersByTime(60_000);
    hud.hold(false);
    expect(seen.message).toBe('Read me');
    vi.advanceTimersByTime(1900);
    expect(seen.message).toBe('Read me');
    vi.advanceTimersByTime(200);
    expect(seen.message).toBeNull();
  });
});

describe('help', () => {
  const keys = { face: faceNames(''), walk: ['W', 'A', 'S', 'D'] };
  const text = (d: 'keys' | 'pad' | 'touch', map = true) => JSON.stringify(hints({ current: d, ...keys }, map));
  it('is about the device in use and no other', () => {
    expect(text('keys')).toMatch(/Shift.*Space.*Esc/);
    expect(text('pad')).not.toMatch(/Shift|Space|thumb/);
    expect(text('touch')).not.toMatch(/Shift|Space|\(A/);
  });
  it('leaves the map out where the game hides it', () => {
    expect(text('keys', false)).not.toContain('Map');
    expect(text('pad', false)).not.toContain('Map');
  });
  it('names the buttons as they are printed', () => {
    expect(faceNames('DualSense Wireless Controller (Vendor: 054c)')[0]).toBe('✕');
    expect(faceNames('Pro Controller (Vendor: 057e)')[0]).toBe('B');
  });
});
