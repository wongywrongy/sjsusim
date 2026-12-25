/**
 * The DOM around the canvas: loading bar, click-to-start, credits, touch stick, debug readout, fatal error.
 * The markup and styles are in shell.html. index.html has them from the first byte (vite.config.ts puts them in), so
 * the loading state shows before any script has arrived; a page without them (a lab page) gets them from here.
 *
 * The start overlay never gates rendering: the world draws behind it. It is skipped entirely under automation
 * (navigator.webdriver, i.e. tools/shot.mjs) and with ?ui=0, so screenshots show the world, not a dialog.
 */
import type { TouchStick } from '../player/input';
import shell from './shell.html?raw';

const el = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

export class UI {
  readonly canvas: HTMLCanvasElement;
  /** Fired when the player clicks or taps the start overlay. `touch` tells mouse from finger. */
  onStart: ((touch: boolean) => void) | null = null;
  private readonly loading: HTMLElement;
  private readonly bar: HTMLElement;
  private readonly label: HTMLElement;
  private readonly start: HTMLButtonElement;
  private readonly hud: HTMLElement;
  private readonly stick: HTMLElement;
  private readonly knob: HTMLElement;
  private readonly interactive: boolean;
  private touchHints = false;
  private hudText = '';

  constructor(opts: { ui: 'auto' | 'on' | 'off'; debug: boolean }) {
    if (!document.getElementById('view')) document.body.insertAdjacentHTML('afterbegin', shell);
    this.canvas = el<HTMLCanvasElement>('view');
    this.loading = el('loading');
    this.bar = el('bar').firstElementChild as HTMLElement;
    this.label = el('loading-label');
    this.start = el<HTMLButtonElement>('start');
    this.hud = el('hud');
    this.stick = el('stick');
    this.knob = this.stick.firstElementChild as HTMLElement;

    this.interactive = opts.ui === 'on' || (opts.ui === 'auto' && !navigator.webdriver);
    this.hud.hidden = !(opts.debug && opts.ui !== 'off');
    this.start.addEventListener('pointerup', (e) => {
      e.preventDefault();
      this.onStart?.(e.pointerType === 'touch' || e.pointerType === 'pen');
    });
    this.start.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') this.onStart?.(false);
    });
    if (matchMedia('(pointer: coarse)').matches) this.setTouchHints();
  }

  /** True when a person is expected to click before playing. */
  get needsStart(): boolean {
    return this.interactive;
  }

  progress(fraction: number, label: string): void {
    this.bar.style.width = `${Math.round(Math.max(0, Math.min(1, fraction)) * 100)}%`;
    this.label.textContent = label;
  }

  /** The world is drawable: drop the loading screen and offer the start button. */
  loaded(): void {
    this.loading.style.opacity = '0';
    this.loading.style.pointerEvents = 'none';
    setTimeout(() => (this.loading.hidden = true), this.interactive ? 450 : 0);
    if (!this.interactive) this.loading.hidden = true;
    this.showStart(false);
  }

  showStart(paused: boolean): void {
    if (!this.interactive) return;
    el('start-action').textContent = paused ? 'Click to keep walking' : this.touchHints ? 'Tap to walk' : 'Click to walk';
    this.start.hidden = false;
  }

  hideStart(): void {
    this.start.hidden = true;
    this.canvas.focus({ preventScroll: true });
  }

  setTouchHints(): void {
    this.touchHints = true;
    el('start-action').textContent = 'Tap to walk';
    el('start-help').textContent = 'Left thumb moves (push to the edge to run) \u00b7 right thumb looks around';
  }

  drawStick(s: TouchStick): void {
    if (this.stick.hidden === s.active) this.stick.hidden = !s.active;
    if (!s.active) return;
    this.stick.style.left = `${s.originX}px`;
    this.stick.style.top = `${s.originY}px`;
    const dx = s.x - s.originX;
    const dy = s.y - s.originY;
    const k = Math.min(1, 56 / Math.max(1, Math.hypot(dx, dy)));
    this.knob.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
  }

  setHud(text: string): void {
    if (this.hud.hidden || text === this.hudText) return;
    this.hudText = text;
    this.hud.textContent = text;
  }

  fatal(message: string): void {
    this.loading.hidden = true;
    this.start.hidden = true;
    el('fatal-text').textContent = message;
    el('fatal').hidden = false;
  }
}
