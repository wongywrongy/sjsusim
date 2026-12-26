/**
 * Everything on screen that is not the world: the opening screen, the signs while walking, the pause menu.
 * The app shell makes one of these and tells it what happens; README.md lists the calls.
 *
 * The opening screen's markup is in shell.html, which index.html contains from the first byte. It never gates rendering:
 * the world draws behind it as soon as it can. Under automation (navigator.webdriver, i.e. the screenshot tools) and
 * with ?ui=0 there is no opening screen and no menu, so pictures show the world.
 */
import type { QualityLevel } from '../../shared/types';
import type { AppContext } from '../app/context';
import type { TouchStick } from '../player/input';
import { type CampusDate, TERM_DAY, campusNow } from './clock';
import { Devices, type PadFrame, hints, isKey } from './device';
import { arrow, h, icon, osmLine, sign } from './dom';
import type { MapSource } from './geo';
import { controlSign, helpList } from './help';
import { type Action, hud } from './hud';
import { Menu, type Now, type View } from './menu';
import { settings } from './settings';
import { S, en } from './strings';
import css from './ui.css?inline';

/** What the UI needs from the running game, handed over once by `connect`. */
export interface App {
  ctx: Pick<AppContext, 'camera' | 'time' | 'setTime' | 'player' | 'manifest' | 'assets' | 'params' | 'quality' | 'preset'>;
  input: { lookSpeed: number; invertY: boolean };
  setQuality(level: QualityLevel): void;
  /** The day whose sun and moon to show: today while the campus follows the clock, else the one it started with. */
  setDate?(date: CampusDate): void;
}

/** Phones and tablets start on low, everything with a mouse on medium. */
/** Desktop graphics cards that carry the high level. Everything else, laptops with shared memory included, gets medium. */
const STRONG = /RTX|GTX 1[0-9]{3}|Radeon RX|Arc\(TM\) [AB]\d|Apple M\d+ (Pro|Max|Ultra)/i;

function graphicsCard(): string {
  const gl = document.createElement('canvas').getContext('webgl2', { powerPreference: 'high-performance' });
  if (!gl) return '';
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  const name = String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  gl.getExtension('WEBGL_lose_context')?.loseContext();
  return name;
}

/** Under automation always medium, the level the budgets are measured at. */
const suits = (): QualityLevel => {
  if (matchMedia('(pointer: coarse)').matches) return 'low';
  return !navigator.webdriver && STRONG.test(graphicsCard()) ? 'high' : 'medium';
};

const el = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
/** index.html already contains the opening screen. Only a page without it (a lab) fetches a copy. */
const shell = el('open') ? '' : (await import('./shell.html?raw')).default;
const MOVE = /^(Key[WASD]|Arrow(Up|Down|Left|Right))$/;
/** System ids to words. The first match names what is being built. */
const STAGES: [RegExp, keyof typeof en][] = [[/light|sky/, 'stageLight'], [/terrain|ground/, 'stageGround'], [/tree|nature|grass|plant/, 'stageTrees'], [/audio|sound/, 'stageSound'], [/build|facade|stream|model|interior/, 'stageBuildings']];

export class UI {
  readonly canvas: HTMLCanvasElement;
  readonly settings = settings;
  /** The player wants to walk. `touch`: with a finger or a gamepad, so there is no mouse to capture. */
  onStart: ((touch: boolean) => void) | null = null;
  /** The player opened the menu. */
  onPause: (() => void) | null = null;

  private readonly interactive: boolean;
  private state: 'loading' | 'ready' | 'playing' | 'paused' = 'loading';
  private app: App | null = null;
  private readonly devices = new Devices();
  private readonly menu: Menu;
  private readonly open: HTMLElement;
  private readonly start: HTMLButtonElement;
  private stalled: ReturnType<typeof setTimeout> | undefined;
  /** Waiting for the gamepad's buttons to come up. */
  private begin: (() => void) | null = null;
  private last = 0;
  private slow = 0;
  private freedAt = -1e4;
  private firstLevel: QualityLevel = 'medium';
  private startHours = 12;
  private date = TERM_DAY;
  /** The URL set the time: what is stored waits until the player touches the clock. */
  private fixedTime = false;
  private data: Promise<MapSource> | null = null;
  private readonly hudText = h('pre', { id: 'hud', hidden: true });
  private readonly stick = h('div', { id: 'stick', hidden: true }, h('b', {}), h('i', {}));
  private readonly say = h('p', { class: 'say', role: 'status' });
  private readonly asks = h('div', { class: 'asks', role: 'status' });
  private readonly tip = h('p', { class: 'plate tip', role: 'status' });
  private readonly ghosts = h('div', { class: 'ghosts', 'aria-hidden': 'true' });
  private readonly layer: HTMLElement;

  constructor(opts: { ui: 'auto' | 'on' | 'off'; debug: boolean }) {
    if (!el('open')) document.body.insertAdjacentHTML('afterbegin', el('view') ? shell.replace(/<canvas[^]*?<\/canvas>/, '') : shell);
    this.canvas = el('view');
    this.open = el('open');
    this.open.before(h('style', {}, css)); // after the shell's own rules, so these win
    this.start = el('start');
    this.interactive = opts.ui === 'on' || (opts.ui === 'auto' && !navigator.webdriver);
    this.hudText.hidden = !opts.debug || opts.ui === 'off';

    const pause = h('button', { class: 'tile pause', type: 'button', 'aria-label': S.menu, onclick: () => this.pause() }, sign(icon.pause));
    this.layer = h('div', { class: 'hud', hidden: true }, this.say, this.asks, this.tip, this.ghosts, this.stick, this.interactive && pause, this.hudText, osmLine(S.osm, 'osm plate'));
    if (opts.ui === 'off') this.layer.dataset.only = 'osm';
    this.open.after(this.layer);
    this.menu = new Menu({ devices: this.devices, now: () => this.now(), resume: () => this.resume(), source: () => this.source(), ready: () => ({ buildings: this.app?.ctx.manifest.buildings ?? [], areas: [], paths: [], points: [] }), quality: () => { const { quality, preset } = this.app?.ctx ?? { quality: this.firstLevel }; return { level: preset ?? quality, later: quality !== this.firstLevel }; }, setTime: (hours) => this.setTime(hours), reload: () => this.reload() });

    this.words(S.title, S.lead);
    void document.fonts.ready.then(() => this.fitTitle());
    addEventListener('resize', () => this.fitTitle());
    this.devices.onChange = () => this.device();
    this.device();
    hud.attach((actions, message) => this.slots(actions, message));
    hud.onChange = () => {
      this.device();
      this.menu.redraw();
    };
    this.hold(this.interactive);
    this.listen();
  }

  // ---------- what the app shell calls ----------

  /** True when a person is expected to click before playing. */
  get needsStart(): boolean {
    return this.interactive;
  }

  /** True while the opening screen or the menu is up. */
  get paused(): boolean {
    return hud.paused;
  }

  /** The level to load: the URL's, or what the player chose last time, or what suits the device. */
  startQuality(fromUrl: QualityLevel | null): QualityLevel {
    return (this.firstLevel = fromUrl ?? settings.get('quality') ?? suits());
  }

  /** 0 to 1. `system` is the id of the system that is starting; the English `label` is only for code that has no id. */
  progress(fraction: number, label = '', system = ''): void {
    if (this.state !== 'loading') return; // files that a system fetches later on report here too
    const f = Math.max(0, Math.min(1, fraction));
    const stage = STAGES.find(([test]) => test.test(system))?.[1] ?? (label || system ? (f < 0.8 ? 'stageData' : 'stageBuild') : 'loading');
    this.open.style.setProperty('--n', String(f));
    this.start.style.setProperty('--p', `${f * 100}%`);
    this.label(S[stage], `${Math.floor(f * 100)}%`);
    el('open-progress').setAttribute('aria-valuenow', String(Math.floor(f * 10) * 10));
    clearTimeout(this.stalled);
    // Up to 0.8 it is all downloads, so silence means the network. After that it is work, and no such claim is made.
    if (f < 0.8) this.stalled = setTimeout(() => this.label(S.stageWaiting, `${Math.floor(f * 100)}%`), 8000);
  }

  /** The game is running. Settings take effect now and with every change. */
  connect(app: App): void {
    this.app = app;
    const { ctx, input } = app;
    this.startHours = ctx.time.hours;
    this.fixedTime = ctx.params.time !== null;
    settings.on('fov', (v) => {
      ctx.camera.fov = v;
      ctx.camera.updateProjectionMatrix();
    });
    settings.on('lookSpeed', (v) => (input.lookSpeed = v));
    settings.on('invertY', (v) => (input.invertY = v));
    let settled = false;
    const clock = () => {
      if (settled && !this.fixedTime && hud.limits.time && !settings.get('followClock')) {
        ctx.setTime(settings.get('hours') ?? this.startHours);
        this.day(TERM_DAY);
      }
      this.tellTime();
    };
    settings.on('followClock', clock);
    settings.on('hours', clock);
    settings.on('quality', (v) => {
      if (settled && (v ?? suits()) !== ctx.quality) app.setQuality(v ?? suits());
    });
    settled = true;
    clock();
  }

  /** The world can be walked: offer it, or go straight in if the player already pressed the button. */
  loaded(): void {
    clearTimeout(this.stalled);
    this.layer.hidden = false;
    if (!this.interactive) {
      this.open.hidden = true;
      this.state = 'playing';
      return;
    }
    this.state = 'ready';
    this.open.classList.add('ready');
    this.open.style.setProperty('--n', '1');
    this.start.style.setProperty('--p', '100%');
    el('open-progress').hidden = true;
    this.label(S.start, sign(arrow(0)));
  }

  /** The browser has let go of the mouse. */
  showStart(paused: boolean): void {
    if (paused) this.pause();
  }

  hideStart(): void {
    this.open.hidden = true;
    this.canvas.focus({ preventScroll: true });
  }

  setTouchHints(): void {
    /* the device in use is noticed by itself */
  }

  /** Every frame. The stick is what src/player/input.ts reads from the left thumb. */
  drawStick(s: TouchStick): void {
    this.frame();
    const active = s.active && this.state === 'playing';
    if (active) this.ghosts.querySelector('.left')?.remove();
    if (this.stick.hidden === active) this.stick.hidden = !active;
    if (!active) return;
    const [dx, dy] = [s.x - s.originX, s.y - s.originY];
    const far = Math.hypot(dx, dy);
    const k = Math.min(1, 56 / Math.max(1, far));
    this.stick.style.cssText = `left: ${s.originX}px; top: ${s.originY}px; --x: ${dx * k}px; --y: ${dy * k}px; --a: ${Math.atan2(dy, dx)}rad; --d: ${far * k}px`;
    this.stick.toggleAttribute('data-run', far > 70);
  }

  /** The debug readout. */
  setHud(text: string): void {
    if (!this.hudText.hidden && this.hudText.textContent !== text) this.hudText.textContent = text;
  }

  fatal(message: string): void {
    clearTimeout(this.stalled);
    this.state = 'loading';
    this.menu.close();
    this.layer.hidden = true;
    this.open.hidden = false;
    this.open.classList.remove('ready');
    this.open.classList.add('failed');
    el('open-lead').setAttribute('role', 'alert');
    el('start-help').replaceChildren();
    this.start.style.setProperty('--p', '100%');
    this.label(S.reload, '');
    this.words(S.fatal, message);
    this.start.onclick = () => location.reload();
  }

  /** Open the menu, or one page of it. */
  pause(view: View = 'home'): void {
    if (this.state !== 'playing' || !this.interactive || (view === 'map' && !hud.limits.map)) return;
    this.state = 'paused';
    this.begin = null;
    this.hint(false);
    this.hold(true);
    this.onPause?.();
    if (document.pointerLockElement) document.exitPointerLock();
    this.menu.open(view);
  }

  resume(): void {
    if (this.state !== 'paused') return;
    this.play();
  }

  // ---------- starting and stopping ----------

  private play(): void {
    this.state = 'playing';
    this.menu.close();
    this.hideStart();
    this.hold(false);
    if (this.devices.current === 'touch') this.guide();
    // The button that said "go" also jumps. The controls come back when it is up again.
    if (this.devices.current === 'pad') this.begin = () => this.onStart?.(true);
    else if (this.devices.current === 'touch') this.onStart?.(true);
    else this.grab();
  }

  private hold(held: boolean): void {
    this.layer.toggleAttribute('data-held', held);
    hud.hold(held);
  }

  private get mouseIsFree(): boolean {
    return this.state === 'playing' && this.devices.current === 'keys' && document.pointerLockElement !== this.canvas;
  }

  /** Browsers refuse to hide the mouse again for a second or so after Esc: ask once more then, and if they still refuse, say what to do. */
  private grab(): void {
    this.onStart?.(false);
    const wait = Math.max(0, this.freedAt + 1500 - performance.now());
    setTimeout(() => {
      if (wait && this.mouseIsFree) this.onStart?.(false);
      setTimeout(() => this.hint(this.mouseIsFree), 400);
    }, wait);
  }

  private hint(on: boolean): void {
    this.tip.textContent = on ? S.clickToLook : '';
  }

  private listen(): void {
    this.start.onclick = () => {
      this.start.dataset.armed = '1';
      if (this.state === 'ready') this.play();
      else this.label(S.armed, this.start.querySelector('b')!.textContent!);
    };
    if (!this.interactive) return;
    // Capture phase, so the key or touch that starts the walk is already the first one that walks.
    addEventListener('keydown', (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (this.state === 'paused') return this.menu.key(e);
      if (e.repeat) return;
      const onControl = e.target instanceof Element && e.target.closest('a, button') !== null;
      if (this.state === 'ready' || this.state === 'loading') {
        const go = !onControl && (e.key === 'Enter' || e.key === ' ');
        if (go) {
          e.stopImmediatePropagation(); // Space would also be the first jump
          this.start.click();
        } else if (this.state === 'ready' && MOVE.test(e.code)) this.play();
      } else if (this.state === 'playing') {
        if (e.key === 'Escape') this.pause();
        else if (isKey(e, 'm')) this.pause('map');
        else if (isKey(e, 'e')) hud.press('use');
        else if (isKey(e, 'r')) hud.press('other');
        else return;
        e.preventDefault();
      }
    }, true);
    addEventListener('pointerdown', (e) => {
      if (e.target !== this.canvas) return;
      if (this.state === 'ready') this.play();
      else if (this.mouseIsFree && e.pointerType === 'mouse' && e.button === 0) this.onStart?.(false);
    }, true);
    document.addEventListener('pointerlockchange', () => {
      if (document.pointerLockElement === this.canvas) return this.hint(false);
      this.freedAt = performance.now();
      this.pause();
    });
    document.addEventListener('visibilitychange', () => document.hidden && this.pause());
  }

  private frame(): void {
    const now = performance.now();
    const dt = Math.min(0.1, (now - this.last) / 1000);
    this.last = now;
    const pad = this.interactive ? this.devices.poll(now) : null;
    if (this.begin && !pad?.held) {
      this.begin();
      this.begin = null;
    }
    if (this.state === 'ready' && (this.start.dataset.armed || pad?.acts.length || pad?.panX || pad?.panY)) this.play();
    else if (this.state === 'paused') this.menu.frame(dt, pad);
    else if (pad && this.state === 'playing') this.padWhilePlaying(pad);
    if (now - this.slow < 250) return;
    this.slow = now;
    this.tellTime();
    const night = this.app?.ctx.time.night ?? 0;
    const root = document.documentElement;
    if (root.hasAttribute('data-night') ? night < 0.4 : night > 0.6) root.toggleAttribute('data-night');
  }

  private padWhilePlaying({ acts }: PadFrame): void {
    if (acts.includes('menu')) this.pause();
    else if (acts.includes('map')) this.pause('map');
    else for (const act of ['use', 'other'] as const) if (acts.includes(act)) hud.press(act);
  }

  // ---------- drawing ----------

  private words(title: string, lead: string): void {
    el('open-title').textContent = title;
    el('open-lead').textContent = lead;
    el('open-note').textContent = S.note;
    this.open.querySelector('.osm')!.replaceWith(osmLine(S.osm, 'osm'));
    if (this.state === 'loading' && !this.open.classList.contains('failed')) this.label(S.loading, '');
    this.fitTitle();
  }

  /** A word that is wider than the sign makes the whole title smaller. No plan rather than a tiny one. */
  private fitTitle(): void {
    const title = el('open-title');
    title.style.fontSize = '';
    for (let i = 0, px = parseFloat(getComputedStyle(title).fontSize); i < 20 && title.scrollWidth > title.clientWidth + 1; i++) title.style.fontSize = `${(px *= 0.93)}px`;
    const plan = this.open.querySelector<SVGElement>('.plan');
    if (plan) plan.style.visibility = plan.getBoundingClientRect().height < 220 ? 'hidden' : '';
  }

  /** The button's text, twice: light on the sign, and dark on the part that is filled. */
  private label(text: string, value: string | Node): void {
    const armed = this.state === 'loading' && this.start.dataset.armed && !this.open.classList.contains('failed');
    const [shown, dark] = this.start.children as unknown as [HTMLElement, HTMLElement];
    shown.firstElementChild!.textContent = armed ? S.armed : text;
    shown.lastElementChild!.replaceChildren(value);
    const copy = shown.cloneNode(true) as HTMLElement;
    for (const part of copy.children) part.removeAttribute('id');
    dark.replaceChildren(...copy.childNodes);
  }

  private device(): void {
    if (this.state === 'loading' || this.state === 'ready') el('start-help').replaceChildren(helpList(hints(this.devices, hud.limits.map)));
    this.menu.device();
    this.slots(...this.shown);
    this.hint(this.tip.textContent !== '' && this.mouseIsFree);
  }

  private shown: [Action[], string | null] = [[], null];
  private slots(actions: Action[], message: string | null): void {
    this.shown = [actions, message];
    this.say.textContent = message ?? '';
    this.asks.replaceChildren(...actions.map((a) => {
      const input = a.input ?? 'use';
      return h('button', { type: 'button', tabindex: -1, 'data-id': a.id, onclick: () => hud.press(input) }, controlSign(this.devices, input), h('span', {}, a.label));
    }));
  }

  /** The first time on a touch screen: where the thumbs go. Each sign leaves when it has been followed. */
  private guide(): void {
    this.guide = () => {};
    const { yaw } = this.now();
    const right = h('div', { class: 'plate right' }, sign(icon.drag), S.look);
    this.ghosts.append(h('div', { class: 'plate left' }, sign(icon.stick), S.walk), right);
    const began = performance.now();
    const watch = setInterval(() => {
      if (Math.abs(this.now().yaw - yaw) > 0.12) right.remove();
      if (performance.now() - began > 15_000) this.ghosts.replaceChildren();
      if (!this.ghosts.children.length) clearInterval(watch);
    }, 250);
  }

  // ---------- the game's side ----------

  private now(): Now {
    const ctx = this.app?.ctx;
    if (!ctx) return { x: 0, z: 0, yaw: 0, hours: 12, date: TERM_DAY, night: false };
    const m = ctx.camera.matrixWorld.elements;
    return { x: ctx.player.position.x, z: ctx.player.position.z, yaw: Math.atan2(-m[8]!, m[10]!), hours: ctx.time.hours, date: this.date, night: ctx.time.night > 0.5 };
  }

  private setTime(hours: number | null): void {
    this.fixedTime = false;
    if (hours !== null) settings.set('hours', hours);
    settings.set('followClock', hours === null);
  }

  /** Load the page again at the same spot, so the models and textures of another quality arrive too. */
  private reload(): void {
    const { x, z, yaw } = this.now();
    const url = new URL(location.href);
    url.searchParams.set('pos', `${x.toFixed(1)},${z.toFixed(1)}`);
    url.searchParams.set('look', `${Math.round((yaw * 180) / Math.PI)},0`);
    url.searchParams.delete('quality');
    location.href = url.href;
  }

  /** Keep the campus at the present time in San José, if that is what the player wants. */
  private tellTime(): void {
    if (!this.app || this.fixedTime || !hud.limits.time || !settings.get('followClock')) return;
    const { hours, date } = campusNow();
    this.app.ctx.setTime(hours);
    this.day(date);
  }

  private day(date: CampusDate): void {
    if (`${Object.values(date)}` === `${Object.values(this.date)}`) return;
    this.date = date;
    this.app?.setDate?.(date);
  }

  private source(): Promise<MapSource> {
    const { assets, manifest } = this.app!.ctx;
    const list = <T>(name: string) => (assets.has(`data/${name}.json`) ? assets.json<T[]>(`data/${name}.json`) : Promise.resolve([] as T[]));
    this.data ??= Promise.all([list<MapSource['areas'][0]>('areas'), list<MapSource['paths'][0]>('paths'), list<MapSource['points'][0]>('points')]).then(([areas, paths, points]) => ({ buildings: manifest.buildings, areas, paths, points }));
    this.data.catch(() => (this.data = null));
    return this.data;
  }
}
