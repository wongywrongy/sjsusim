/**
 * The page's one AudioContext: made on the first click, tap or key, paused while the tab is hidden or the sound is
 * muted, and woken again. Everything that makes a sound goes through its mixer.
 */
import { clamp } from './math';
import { Mixer } from './mixer';
import { GROUPS, type SoundGroup } from './types';

export type Volumes = Record<SoundGroup | 'master', number>;
/** Every slider at the top. */
export const FULL: Readonly<Volumes> = { master: 1, ambience: 1, places: 1, steps: 1, ride: 1, ui: 1 };

/**
 * Events that may start sound. Which of them counts differs by browser and by finger, mouse or pen, so all of them are
 * tried until the context really runs.
 */
const GESTURES = ['pointerdown', 'pointerup', 'mousedown', 'click', 'touchend', 'keydown'] as const;

export class Output {
  ctx: AudioContext | null = null;
  mixer: Mixer | null = null;
  readonly volumes: Volumes = { ...FULL };
  muted = false;
  /** Suspended by us (hidden tab, mute), so it is ours to resume. */
  private resting = false;
  private armed = false;
  private failed = false;
  private restTimer: ReturnType<typeof setTimeout> | undefined;
  private readonly listeners = new Set<() => void>();

  /** Sound is really coming out (or would be, if anything played). */
  get running(): boolean {
    return this.ctx?.state === 'running';
  }

  /** Wait for the first gesture. Harmless to call again. */
  arm(): void {
    if (this.armed || this.running || this.failed || typeof window === 'undefined') return;
    this.armed = true;
    // Capture phase on the window: a button that stops its event does not stop this.
    for (const g of GESTURES) window.addEventListener(g, this.wake, { capture: true, passive: true });
    document.removeEventListener('visibilitychange', this.onVisibility);
    document.addEventListener('visibilitychange', this.onVisibility);
  }

  private disarm(): void {
    if (!this.armed) return;
    this.armed = false;
    for (const g of GESTURES) window.removeEventListener(g, this.wake, { capture: true });
  }

  /** Make or resume the context. Call from a gesture; also safe elsewhere. */
  readonly wake = (): void => {
    if (this.failed || this.muted) return;
    if (!this.ctx) {
      try {
        this.ctx = new AudioContext({ latencyHint: 'interactive' });
      } catch {
        // No sound device or not allowed: the game goes on in silence.
        this.failed = true;
        this.disarm();
        return;
      }
      this.mixer = new Mixer(this.ctx, this.ctx.destination);
      this.mixer.apply(this.volumes, this.muted, true);
      this.ctx.addEventListener('statechange', this.onState);
    }
    if (this.ctx.state === 'running') this.disarm();
    else if (!document.hidden) void this.ctx.resume().catch(() => {});
  };

  private readonly onState = (): void => {
    if (this.running) {
      this.disarm();
      this.resting = false;
      for (const fn of this.listeners) fn();
    } else if (!this.resting && this.ctx?.state !== 'closed') {
      // The system took the sound away (a phone call, another app). The next touch brings it back.
      this.arm();
    }
  };

  private readonly onVisibility = (): void => {
    if (document.hidden) this.rest();
    else if (this.resting && !this.muted) this.unrest();
  };

  private rest(): void {
    if (!this.ctx || !this.running) return;
    this.resting = true;
    void this.ctx.suspend().catch(() => {});
  }

  private unrest(): void {
    void this.ctx?.resume().catch(() => {});
    // If the browser wants a new gesture first, be ready for it.
    setTimeout(() => {
      if (this.ctx && !this.running && !document.hidden && !this.muted) this.arm();
    }, 300);
  }

  /** Called whenever sound starts running. */
  onRunning(fn: () => void): () => void {
    this.listeners.add(fn);
    if (this.running) fn();
    return () => this.listeners.delete(fn);
  }

  setVolumes(volumes: Partial<Record<string, number>>): void {
    for (const g of ['master', ...GROUPS] as const) {
      const v = volumes[g];
      if (typeof v === 'number' && Number.isFinite(v)) this.volumes[g] = clamp(v, 0, 1);
    }
    this.mixer?.apply(this.volumes, this.muted);
  }

  /** Fades out, then stops the context, so a muted game does no audio work at all. */
  mute(on: boolean): void {
    if (on === this.muted) return;
    this.muted = on;
    clearTimeout(this.restTimer);
    if (!this.ctx) {
      if (!on) this.arm();
      return;
    }
    if (on) {
      this.mixer?.apply(this.volumes, true);
      this.restTimer = setTimeout(() => this.rest(), 250);
    } else {
      if (!document.hidden) this.unrest();
      this.mixer?.apply(this.volumes, false);
    }
  }
}

/** The one the game uses. */
export const output = new Output();
