/** When sound may start, and when it must stop: first click, hidden tab, mute. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Output } from './output';
import { FakeContext } from './test-context';

class FakeLive extends FakeContext {
  static made: FakeLive[] = [];
  static allow = true;
  state = 'suspended';
  private readonly onState: (() => void)[] = [];
  constructor() {
    super();
    FakeLive.made.push(this);
  }
  addEventListener(_: string, fn: () => void): void {
    this.onState.push(fn);
  }
  private go(state: string): void {
    this.state = state;
    for (const fn of this.onState) fn();
  }
  resume(): Promise<void> {
    if (FakeLive.allow) this.go('running');
    return Promise.resolve();
  }
  suspend(): Promise<void> {
    this.go('suspended');
    return Promise.resolve();
  }
}

type Listeners = Map<string, Set<() => void>>;
const target = (listeners: Listeners) => ({
  addEventListener: (name: string, fn: () => void) => void (listeners.get(name) ?? listeners.set(name, new Set()).get(name)!).add(fn),
  removeEventListener: (name: string, fn: () => void) => void listeners.get(name)?.delete(fn),
});
const fire = (listeners: Listeners, name: string): void => [...(listeners.get(name) ?? [])].forEach((fn) => fn());

let win: Listeners;
let doc: Listeners;
const page = { hidden: false };

beforeEach(() => {
  vi.useFakeTimers();
  FakeLive.made = [];
  FakeLive.allow = true;
  page.hidden = false;
  win = new Map();
  doc = new Map();
  vi.stubGlobal('window', target(win));
  vi.stubGlobal('document', Object.assign(Object.create(page) as typeof page, target(doc)));
  vi.stubGlobal('AudioContext', FakeLive);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const hide = (hidden: boolean): void => {
  page.hidden = hidden;
  fire(doc, 'visibilitychange');
};

describe('Output', () => {
  it('makes nothing before the first gesture, one context after it, and stops listening', () => {
    const out = new Output();
    out.arm();
    expect(FakeLive.made).toHaveLength(0);
    fire(win, 'pointerdown');
    fire(win, 'click');
    expect(FakeLive.made).toHaveLength(1);
    expect(out.running).toBe(true);
    expect([...win.values()].every((s) => s.size === 0)).toBe(true);
  });

  it('keeps trying while the browser refuses', () => {
    FakeLive.allow = false;
    const out = new Output();
    out.arm();
    fire(win, 'pointerdown');
    expect(out.running).toBe(false);
    FakeLive.allow = true;
    fire(win, 'click');
    expect(out.running).toBe(true);
    expect(FakeLive.made).toHaveLength(1);
  });

  it('sleeps while the tab is hidden and wakes with it', () => {
    const out = new Output();
    out.arm();
    fire(win, 'keydown');
    hide(true);
    expect(out.running).toBe(false);
    hide(false);
    expect(out.running).toBe(true);
  });

  it('stays asleep when muted, whatever the tab does', () => {
    const out = new Output();
    out.arm();
    fire(win, 'keydown');
    out.mute(true);
    vi.advanceTimersByTime(300);
    expect(out.running).toBe(false);
    hide(true);
    hide(false);
    expect(out.running).toBe(false);
    out.mute(false);
    expect(out.running).toBe(true);
  });

  it('wakes on the next touch after the system took the sound away', () => {
    const out = new Output();
    out.arm();
    fire(win, 'keydown');
    void FakeLive.made[0]!.suspend();
    expect(out.running).toBe(false);
    fire(win, 'touchend');
    expect(out.running).toBe(true);
  });

  it('keeps volumes set before there is any sound, and ignores nonsense', () => {
    const out = new Output();
    out.setVolumes({ master: 0.5, steps: 2, nonsense: 1, ride: Number.NaN });
    expect(out.volumes).toEqual({ master: 0.5, ambience: 1, places: 1, steps: 1, ride: 1, ui: 1 });
    out.arm();
    fire(win, 'click');
    expect(out.mixer!.sum.gain.value).toBeCloseTo(0.25);
  });

  it('goes on in silence where there is no sound device', () => {
    vi.stubGlobal('AudioContext', class { constructor() { throw new Error('none'); } });
    const out = new Output();
    out.arm();
    fire(win, 'click');
    expect(out.ctx).toBeNull();
    expect([...win.values()].every((s) => s.size === 0)).toBe(true);
  });
});
