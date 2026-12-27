/**
 * The pause menu: one full-screen <dialog> with the sign on the left (below on a tall screen) and the world, or the map,
 * beside it. Every control is an ordinary button, slider or checkbox, so Tab, screen readers and voice control work by
 * themselves. Up and down also go from row to row, for arrow keys and gamepads; left and right change a value.
 */
import { type CampusDate, campusNow, clockLabel, sunHours } from './clock';
import { loadCredits, renderCredits } from './credits';
import { type Act, type Devices, type Hint, type PadFrame, hints, isKey } from './device';
import { type Kid, arrow, h, icon, osmLine, sign } from './dom';
import { type MapSource, type Spot, distance, eighth, headingTo, placeAt } from './geo';
import { helpList } from './help';
import { hud } from './hud';
import { CampusMap } from './map';
import { RANGE, SOUND_GROUPS, settings } from './settings';
import { COUNTED, type Counted, RECORD, counters } from './counters';
import { S, fill } from './strings';

export type View = 'home' | 'map' | 'record' | 'settings' | 'credits';

/** What the menu shows about the game. */
export interface Now {
  x: number;
  z: number;
  yaw: number;
  hours: number;
  /** The day the sun and the moon follow. */
  date: CampusDate;
  night: boolean;
}

export interface MenuHost {
  readonly devices: Devices;
  now(): Now;
  resume(): void;
  /** The map data; `ready` is what is already there without waiting. */
  source(): Promise<MapSource>;
  ready(): MapSource;
  /** The level in use and whether it differs from the one the page was loaded with. */
  quality(): { level: string; later: boolean };
  /** The player set the time by hand (or, with null, let the clock do it). */
  setTime(hours: number | null): void;
  /** Start again at the same spot. */
  reload(): void;
}

interface Control {
  el: HTMLElement;
  refresh(): void;
}

const LOCALE = navigator.language;
const percent = (v: number) => v.toLocaleString(LOCALE, { style: 'percent', maximumFractionDigits: 0 });

function slider(label: string, [min, max]: readonly [number, number], step: number, get: () => number, set: (v: number) => void, show: (v: number) => string, more: Record<string, unknown> = {}): Control {
  const input = h('input', { type: 'range', min, max, step, 'aria-label': label, ...more });
  const out = h('span', { class: 'value', 'aria-hidden': 'true' });
  const refresh = () => {
    const v = get();
    input.value = String(v);
    input.style.setProperty('--p', String((v - min) / (max - min)));
    input.setAttribute('aria-valuetext', (out.textContent = show(v)));
  };
  input.addEventListener('input', () => {
    set(input.valueAsNumber);
    refresh();
  });
  // A thumb that lands here to scroll the list has already moved the slider when the browser takes the touch over.
  let before = 0;
  input.addEventListener('pointerdown', () => (before = get()));
  input.addEventListener('pointercancel', () => {
    set(before);
    refresh();
  });
  return { el: h('label', { class: 'row set' }, h('span', {}, label), out, input), refresh };
}

function toggle(label: string, get: () => boolean, set: (on: boolean) => void, hint?: () => string): Control {
  const input = h('input', { type: 'checkbox', role: 'switch', 'aria-label': label });
  const out = h('span', { class: 'value', 'aria-hidden': 'true' });
  const small = hint && h('small', {});
  const refresh = () => {
    input.checked = get();
    out.textContent = input.checked ? S.on : S.off;
    if (small) small.textContent = hint();
  };
  input.addEventListener('change', () => {
    set(input.checked);
    refresh();
  });
  return { el: h('label', { class: 'row set' }, h('span', {}, label, small), out, input), refresh };
}

export class Menu {
  readonly el = h('dialog', { id: 'menu' });
  view: View = 'home';
  /** The view that Back leads to; null leads out of the menu. */
  private under: View | null = null;
  /** Brings the shown values up to date. Runs once a second while the menu is open. */
  private refresh: () => void = () => {};
  private due = 0;
  /** Parts that show keys or buttons, drawn again when another device is picked up. */
  private helps: (() => void)[] = [];
  private sheet: CampusMap | null = null;
  /** Keys that move the map for as long as they are down. */
  private readonly held = new Set<string>();
  private openedAt = 0;

  constructor(private readonly host: MenuHost) {
    const { el } = this;
    document.body.append(el);
    // Android's back gesture and assistive tools close a dialog this way.
    el.addEventListener('cancel', (e) => {
      e.preventDefault();
      this.back();
    });
    el.addEventListener('close', () => this.host.resume());
    // The world beside the sign: a click there goes back to it.
    el.addEventListener('click', (e) => e.target === el && this.host.resume());
    el.addEventListener('keyup', (e) => this.held.delete(e.code));
    // Whoever goes from row to row sees all of the row, not only its slider.
    el.addEventListener('focusin', ({ target }) => {
      const at = target as HTMLElement;
      if (at.matches(':focus-visible, [data-device="pad"] *') && !at.closest('.stage')) (at.closest('.row') ?? at).scrollIntoView({ block: 'nearest' });
    });
  }

  get isOpen(): boolean {
    return this.el.open;
  }

  open(view: View): void {
    this.openedAt = performance.now();
    this.el.dataset.fresh = '';
    this.under = null;
    this.held.clear();
    this.show(view);
  }

  close(): void {
    if (this.el.open) this.el.close();
  }

  /** Another device is in use. */
  device(): void {
    for (const draw of this.helps) draw();
  }

  /** The game has changed what may be shown. */
  redraw(): void {
    if (this.el.open) this.show(this.view === 'map' && !hud.limits.map ? 'home' : this.view, true);
  }

  private show(view: View, again = false): void {
    const { el } = this;
    const came = el.open && !again ? this.view : null;
    this.view = el.dataset.view = view;
    this.refresh = () => {};
    this.helps = [];
    const keep = again ? this.rows().indexOf(document.activeElement as HTMLElement) : -1;
    el.replaceChildren(...{ home: () => this.home(), map: () => this.map(again), record: () => this.record(), settings: () => this.settings(), credits: () => this.credits() }[view]());
    this.refresh();
    if (!el.open) el.showModal();
    (this.rows()[keep] ?? (view === 'home' && came ? el.querySelector<HTMLElement>(`[data-to=${came}]`) : null) ?? el.querySelector<HTMLElement>('[data-first]') ?? this.rows()[0])?.focus({ preventScroll: true });
  }

  private go(view: View): void {
    delete this.el.dataset.fresh;
    this.under = this.view;
    this.show(view);
  }

  private back(): void {
    if (this.under) {
      delete this.el.dataset.fresh;
      const to = this.under;
      this.under = null;
      this.show(to);
    } else this.host.resume();
  }

  // ---------- the four views ----------

  /** The small print at the foot of a sign. */
  private foot(): HTMLElement {
    return h('footer', {}, h('small', {}, S.note));
  }

  /** The sign with a title. `body` scrolls when it is too long. */
  private slab(title: string, ...body: Kid[]): HTMLElement {
    return h('section', { class: 'slab', 'aria-label': title }, h('header', {}, h('button', { class: 'tile', type: 'button', 'aria-label': S.back, onclick: () => this.back() }, sign(arrow(-90))), h('h2', {}, title)), h('div', { class: 'body' }, ...body));
  }

  private help(lines: () => Hint[]): HTMLElement {
    const slot = h('div', {});
    const draw = () => slot.replaceChildren(...(lines().length ? [helpList(lines())] : []));
    this.helps.push(draw);
    draw();
    return slot;
  }

  private home(): Node[] {
    const row = (name: string, deg: number, go: () => void, more: Record<string, unknown>) => h('button', { class: 'row', type: 'button', onclick: go, ...more }, sign(arrow(deg)), name);
    const to = (view: View) => row(view === 'record' ? RECORD.title : S[view as 'map'], 90, () => this.go(view), { 'data-to': view });
    const place = h('h2', {});
    const line = h('p', {});
    let where: MapSource = this.host.ready();
    this.refresh = () => {
      const { x, z, yaw, hours } = this.host.now();
      const at = hud.limits.you ? placeAt(x, z, where) : null;
      place.textContent = at ? (at.near ? fill(S.near, { place: at.name }) : at.name) : S.onCampus;
      line.textContent = fill(S.facing, { direction: S.headings.split(',')[eighth(yaw)]!, time: clockLabel(hours, LOCALE) });
    };
    this.host.source().then((src) => {
      where = src;
      if (this.view === 'home') this.refresh();
    }, () => {});
    return [
      h('section', { class: 'slab', 'aria-label': S.paused }, h('header', { class: 'where' }, h('i', { class: 'dot' }), h('div', {}, place, line)),
        h('div', { class: 'body' },
          h('nav', { 'aria-label': S.menu }, row(S.resume, 0, () => this.host.resume(), { 'data-first': true, 'data-main': true }), hud.limits.map && to('map'), to('record'), to('settings'), to('credits')),
          this.help(() => hints(this.host.devices, hud.limits.map)),
          this.foot())),
      osmLine(S.osm, 'osm plate'),
    ];
  }

  private settings(): Node[] {
    const { host } = this;
    const free = hud.limits.time;
    const sun = sunHours(host.now().date);
    const time = slider(S.time, [0, 23.75], 0.25, () => host.now().hours, (v) => host.setTime(v), (v) => clockLabel(v, LOCALE), { class: 'day', disabled: !free, 'data-first': free, style: `--rise: ${sun.rise / 24}; --set: ${sun.set / 24}` });
    const follow = toggle(S.follow, () => settings.get('followClock'), (on) => host.setTime(on ? null : host.now().hours), () => fill(S.followNow, { time: clockLabel(campusNow().hours, LOCALE) }));
    if (!free) follow.el.querySelector('input')!.disabled = true;

    const later = h('p', { class: 'hint', role: 'status' });
    const again = h('button', { class: 'row set', type: 'button', onclick: () => host.reload() }, S.qualityNow);
    const choice = <T extends 'low' | 'medium' | 'high' | 'max' | 'auto' | 'standard' | 'sharp'>(name: 'quality' | 'textures', of: readonly T[], pick: (v: T) => void) => {
      const small = h('small', {});
      const el = h('div', { class: 'row set', role: 'radiogroup', 'aria-label': S[name] }, h('span', {}, S[name], small), h('div', { class: 'line' }, ...of.map((v) => h('label', {}, h('input', { type: 'radio', name, value: v, onchange: () => { pick(v); this.refresh(); } }), S[v]))));
      const show = (now: string, hint: string) => {
        for (const i of el.querySelectorAll('input')) i.checked = i.value === now;
        small.textContent = hint;
      };
      return { el, show };
    };
    const level = choice('quality', ['low', 'medium', 'high', 'max'], (q) => {
      settings.set('quality', q === 'max' ? 'medium' : q);
      settings.set('preset', q === 'max' ? 'max' : null);
    });
    const quality: Control = {
      el: level.el,
      refresh: () => {
        const now = host.quality();
        level.show(now.level, now.level === 'max' ? S.maxHint : '');
        later.textContent = now.later ? S.qualityLater : '';
        again.hidden = !now.later;
      },
    };

    const detail = choice('textures', ['auto', 'standard', 'sharp'], (v) => settings.set('textures', v));
    const textures: Control = {
      el: detail.el,
      refresh: () => {
        const now = settings.get('textures');
        detail.show(now, S[`${now}Hint`]);
        detail.el.hidden = !['medium', 'max'].includes(host.quality().level); // low and high have one fixed amount
      },
    };

    const own = <K extends 'fov' | 'lookSpeed'>(key: K, step: number, show: (v: number) => string) => slider(S[key], RANGE[key], step, () => settings.get(key), (v) => settings.set(key, v), show);
    const flip = (key: 'invertY' | 'cameraSway' | 'thirdPerson', label: string, hint?: () => string) => toggle(label, () => settings.get(key), (on) => settings.set(key, on), hint);
    const loud = (group: string) => slider(S[`volume_${group}` as 'volume_master'], [0, 1], 0.05, () => settings.get('volumes')[group] ?? 1, (v) => settings.setVolume(group, v), percent);
    const groups: [string, Control[]][] = [
      ['', [time, follow]],
      [S.groupPicture, [quality, textures, own('fov', 1, (v) => `${v}°`), flip('thirdPerson', S.thirdPerson), flip('cameraSway', S.sway, () => S.swayHint)]],
      [S.groupLook, [own('lookSpeed', 0.05, percent), flip('invertY', S.invertY)]],
      [S.groupSound, ['master', ...SOUND_GROUPS].map(loud)],
    ];
    const controls = groups.flatMap(([, list]) => list);
    this.refresh = () => controls.forEach((c) => c.refresh());
    const done = h('p', { class: 'hint', role: 'status' });
    const reset = h('button', { class: 'row', type: 'button', onclick: () => {
      settings.reset();
      this.refresh();
      done.textContent = S.resetDone;
    } }, S.reset);
    return [this.slab(S.settings, !free && h('p', { class: 'hint' }, S.timeLocked), ...groups.map(([name, list]) => [name && h('h3', {}, name), list.map((c) => c.el), name === S.groupPicture && [later, again]]), h('hr'), reset, done, this.foot()), osmLine(S.osm, 'osm plate')];
  }

  /** What has happened to them here. Nothing on it can be paid. */
  private record(): Node[] {
    const said = h('p', { class: 'hint', role: 'status' });
    let asked = 0;
    const rows = (Object.keys(COUNTED) as Counted[]).filter((k) => counters.of(k) > 0 || k === 'tickets' || k === 'bonked').map((k) => h('p', { class: 'row set' }, h('span', {}, COUNTED[k]), h('span', { class: 'value' }, String(counters.of(k)))));
    const { tickets } = counters;
    const knocks = toggle(RECORD.knocks, () => !counters.gentle, (on) => (counters.gentle = !on), () => RECORD.knocksHint);
    this.refresh = () => knocks.refresh();
    return [this.slab(RECORD.title, ...rows, knocks.el, h('h3', {}, RECORD.tickets), tickets.length ? h('ul', { class: 'texts' }, ...tickets.map((t) => h('li', {}, t))) : h('p', { class: 'hint' }, RECORD.none),
      tickets.length > 0 && h('button', { class: 'row', type: 'button', onclick: () => (said.textContent = RECORD.down[asked++ % RECORD.down.length]!) }, RECORD.pay), said, this.foot()), osmLine(S.osm, 'osm plate')];
  }

  private credits(): Node[] {
    const body = h('div', { class: 'texts' }, h('p', { class: 'lead' }, S.creditsLead));
    loadCredits().then((files) => body.append(...files.map(renderCredits)), () => body.append(h('p', { role: 'alert' }, S.creditsFailed)));
    return [this.slab(S.credits, body, this.foot()), osmLine(S.osm, 'osm plate')];
  }

  private map(again: boolean): Node[] {
    const { host } = this;
    const { you, names } = hud.limits;
    const now = host.now();
    const sheet = (this.sheet ??= new CampusMap(h('canvas', { tabindex: 0, role: 'application' })));
    sheet.canvas.setAttribute('aria-label', S.mapCanvas);
    Object.assign(sheet, { you: you ? now : null, names, night: now.night, overlay: hud.overlay, picked: null });

    const list = h('div', { class: 'list' });
    const note = h('p', { class: 'plate note', role: 'status' }, S.mapLoading);
    const tool = (name: string, picture: string, by: number) => h('button', { class: 'tile', type: 'button', 'aria-label': name, onclick: () => sheet.zoom(by) }, sign(picture));
    const moves = (): Hint[] => {
      const { current, walk } = host.devices;
      return current === 'touch' ? [] : current === 'pad' ? [[['(R'], S.mapMove], [['LT', 'RT'], S.mapZoom]] : [[walk, S.mapMove], [['+', '\u2212'], S.mapZoom]];
    };
    const stage = h('div', { class: 'stage' }, sheet.canvas, note,
      h('span', { class: 'plate north', 'aria-hidden': 'true' }, sign(arrow(CampusMap.north)), S.north),
      h('div', { class: 'edge' },
        h('div', { class: 'tools' }, tool(S.zoomIn, icon.plus, 1.4), tool(S.zoomOut, icon.minus, 1 / 1.4)),
        h('div', { class: 'bar' }, this.help(moves), osmLine(S.osm, 'osm plate'))));

    const rows = new Map<string, HTMLElement>();
    const pick = (spot: Spot | null) => {
      for (const [id, row] of rows) row.toggleAttribute('data-on', id === spot?.id);
      sheet.pick(spot);
    };
    const line = (mark: Node, title: string, small: string, more: Record<string, unknown>, end?: Kid) => h('button', { class: 'row spot', type: 'button', ...more }, mark, h('span', {}, title, small && h('small', {}, small)), end);
    const show = (src: MapSource) => {
      note.remove();
      const at = placeAt(now.x, now.z, src);
      list.replaceChildren();
      if (you) list.append(line(h('i', { class: 'dot' }), S.mapHere, at ? (at.near ? fill(S.near, { place: at.name }) : at.name) : '', { 'data-first': true, onfocus: () => pick(null), onclick: () => sheet.center(now.x, now.z, Math.max(sheet.view.s, 2)) }));
      list.append(line(sign(icon.whole), S.mapWhole, '', { 'data-first': !you, onfocus: () => pick(null), onclick: () => sheet.whole() }));
      for (const spot of names ? sheet.spots : []) {
        const turn = headingTo(now.x, now.z, spot.x, spot.z) - now.yaw;
        const far = distance(Math.hypot(spot.x - now.x, spot.z - now.z), LOCALE, { feet: S.feet, miles: S.miles, meters: S.meters });
        const row = line(h('b', {}, String(spot.n)), spot.name, spot.full, { onfocus: () => pick(spot), onclick: () => { pick(spot); sheet.center(spot.x, spot.z, Math.max(sheet.view.s, 1.8)); } },
          you && h('em', {}, sign(arrow((turn * 180) / Math.PI)), far, h('span', { class: 'unseen' }, `, ${S.directions.split(',')[eighth(turn)]}`)));
        rows.set(spot.id, row);
        list.append(row);
      }
      sheet.onPick = (spot) => {
        pick(spot);
        const row = spot && rows.get(spot.id);
        row?.scrollIntoView({ block: 'nearest' });
        row?.focus({ preventScroll: true });
      };
      if (again) sheet.draw();
      else sheet.open();
      if (this.el.querySelector('header')?.contains(document.activeElement)) list.querySelector<HTMLElement>('[data-first]')?.focus({ preventScroll: true });
    };
    sheet.covers = [...stage.querySelectorAll('.tools, .north, .help, .osm')];
    host.source().then(async (src) => {
      if (sheet.source !== src) await sheet.load(src);
      if (stage.isConnected) show(src);
    }).catch(() => {
      note.textContent = S.mapFailed;
      list.replaceChildren(h('button', { class: 'row', type: 'button', onclick: () => this.show('map') }, S.mapAgain));
    });
    return [this.slab(S.map, list), stage];
  }

  // ---------- moving through it ----------

  /** Everything that can have the focus, in order. Of a group of stops only the chosen one, as with Tab. */
  private rows(): HTMLElement[] {
    return [...this.el.querySelectorAll<HTMLInputElement>('button, input, a[href]')].filter((e) => !e.disabled && (e.type !== 'radio' || e.checked) && e.getClientRects().length > 0);
  }

  private act(act: Act, repeated = false): void {
    const at = document.activeElement as HTMLInputElement | null;
    if (act === 'up' || act === 'down') {
      const by = act === 'down' ? 1 : -1;
      if (this.view === 'credits') return this.scroll(by * 90);
      const rows = this.rows();
      const i = rows.indexOf(at!);
      const next = rows[i < 0 ? 0 : (i + by + rows.length) % rows.length];
      next?.focus();
    } else if (act === 'left' || act === 'right') {
      const by = act === 'right' ? 1 : -1;
      if (at?.type === 'range') {
        if (by > 0) at.stepUp();
        else at.stepDown();
        at.dispatchEvent(new Event('input', { bubbles: true }));
      } else if (at?.type === 'radio') {
        const stops = [...this.el.querySelectorAll<HTMLInputElement>('input[type=radio]')];
        const next = stops[stops.indexOf(at) + by];
        next?.focus();
        next?.click();
      } else if (at?.type === 'checkbox') {
        if (at.checked !== by > 0) at.click();
      } else if (this.view === 'credits') {
        const rows = this.rows();
        rows[(rows.indexOf(at!) + by + rows.length) % rows.length]?.focus();
      }
    } else if (repeated) return;
    else if (act === 'ok') at?.click();
    else if (act === 'back') this.back();
    else if (act === 'menu') this.host.resume();
    else if (act === 'map' && hud.limits.map) {
      if (this.view === 'map') this.host.resume();
      else this.go('map');
    }
  }

  private scroll(by: number): void {
    this.el.querySelector('.body')?.scrollBy({ top: by });
  }

  /** Keys are read from the window, so they still work if the focus got lost. */
  key(e: KeyboardEvent): void {
    const { sheet } = this;
    if (this.view === 'map' && sheet) {
      const onMap = document.activeElement === sheet.canvas;
      if (e.key === '+' || e.key === '=' || e.key === '-') {
        sheet.zoom(e.key === '-' ? 1 / 1.25 : 1.25);
        return e.preventDefault();
      }
      if (/^Key[WASD]$/.test(e.code) || (onMap && e.key.startsWith('Arrow'))) {
        this.held.add(e.code);
        return e.preventDefault();
      }
    }
    // Sliders and stops know left and right by themselves; a switch does not.
    const sides: Record<string, Act> = document.activeElement?.matches('[role="switch"]') ? { ArrowLeft: 'left', ArrowRight: 'right' } : {};
    const act = ({ ArrowUp: 'up', ArrowDown: 'down', Escape: 'back', ...sides } as Record<string, Act>)[e.key] ?? (isKey(e, 'm') ? 'map' : null);
    if (!act) return;
    e.preventDefault();
    // The Esc that let go of the mouse has just opened this menu. In some browsers the page hears of that key too.
    if (act === 'back' && performance.now() - this.openedAt < 350) return;
    this.act(act, e.repeat);
  }

  /** Every frame while it is open. */
  frame(dt: number, pad: PadFrame | null): void {
    for (const act of pad?.acts ?? []) if (this.el.open) this.act(act);
    if ((this.due -= dt) < 0) {
      this.due = 1;
      this.refresh();
    }
    if (this.view === 'map' && this.sheet?.source) {
      const held = (a: string, b: string) => (this.held.has(a) || this.held.has(b) ? 1 : 0);
      const x = held('KeyD', 'ArrowRight') - held('KeyA', 'ArrowLeft') + (pad?.panX ?? 0);
      const y = held('KeyS', 'ArrowDown') - held('KeyW', 'ArrowUp') + (pad?.panY ?? 0);
      if (x || y) this.sheet.move(-x * 700 * dt, -y * 700 * dt);
      if (pad?.zoom) this.sheet.zoom(Math.exp(pad.zoom * 1.6 * dt));
    } else if (pad?.panY) this.scroll(pad.panY * 1200 * dt);
  }
}
