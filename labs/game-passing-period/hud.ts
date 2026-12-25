/**
 * What you hold: one sheet of paper. The front is the printed schedule, the back is the campus map. Plus a clock.
 * Plain DOM over the canvas. No instructions anywhere: a red pen circles what is next, and the folded corner of the
 * sheet shows that there is a map on the back and which key turns it over.
 */
import type { CampusMap } from './campusmap';
import { type Day, RULES, dateLabel, standing, timeLabel } from './day';
import { type LegResult, type Report } from './round';

export interface HudActions {
  toggleMap(): void;
  skip(): void;
  retake(): void;
  otherDay(): void;
  copy(): Promise<boolean>;
}

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls = '', html = ''): HTMLElementTagNameMap[K] => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html) e.innerHTML = html;
  return e;
};

/** A circle drawn by a hand in a hurry. */
const CIRCLE = '<svg class="pp-pen" viewBox="0 0 200 60" preserveAspectRatio="none" aria-hidden="true"><path pathLength="1" d="M24 14C62 1 142 0 178 12c22 8 20 28-6 36-40 12-120 11-150 1C-4 40 2 20 36 11c30-8 78-8 112-3"/></svg>';
const STRIKE = '<svg class="pp-pen pp-strike" viewBox="0 0 200 20" preserveAspectRatio="none" aria-hidden="true"><path pathLength="1" d="M2 11C50 7 120 14 198 8"/></svg>';

export const spareLabel = (spare: number): string => {
  if (spare >= 0) {
    const m = Math.floor(spare + 1e-6);
    return m === 0 ? 'just in time' : `${m} min early`;
  }
  return `${Math.ceil(-spare)} min late`;
};

export class Hud {
  readonly root = el('div', 'pp');
  private readonly clock = el('div', 'pp-clock');
  private readonly digits = el('div', 'pp-digits');
  private readonly ticks = el('div', 'pp-ticks');
  private readonly sheet = el('div', 'pp-sheet');
  private readonly rows: HTMLElement[] = [];
  private readonly map = el('div', 'pp-map');
  /** The room you are after, jotted down, so you don't have to turn the sheet back to compare. */
  private readonly slip = el('div', 'pp-slip');
  private readonly mapArt: HTMLCanvasElement;
  private readonly plate = el('div', 'pp-plate');
  private readonly stairs = el('div', 'pp-stairs');
  private readonly cup = el('div', 'pp-cup', '<i></i>');
  private readonly desk = el('div', 'pp-desk');
  private readonly deskMap = el('div', 'pp-deskmap');
  private readonly routes: SVGSVGElement;
  private readonly note = el('div', 'pp-note');
  private readonly next = el('button', 'pp-next', '<svg viewBox="0 0 40 24" aria-hidden="true"><path d="M3 3l14 9L3 21zM20 3l14 9-14 9z"/></svg>');
  private readonly report = el('div', 'pp-report');
  private readonly edge = el('div', 'pp-edge');
  private readonly sun = el('div', 'pp-sun');
  /** The clock rolling through a class: from this many minutes, since this moment. */
  private roll: { from: number; since: number } | null = null;
  private plateTimer = 0;
  private shownClock = '';
  private shownTicks = 99;
  /** Paper is a thing, not a page: it fills the same part of the view on every screen. */
  private readonly fit: () => void;

  constructor(
    readonly day: Day,
    readonly campusMap: CampusMap,
    readonly actions: HudActions,
    touch: boolean,
  ) {
    this.root.classList.toggle('pp-touch', touch);
    for (let i = 0; i < RULES.passing; i++) this.ticks.append(el('i'));
    this.clock.append(this.digits, this.ticks);
    this.fillSheet(this.sheet);
    const corner = el('button', 'pp-corner', touch ? '' : '<b>M</b>');
    corner.setAttribute('aria-label', 'Campus map');
    this.sheet.append(corner);
    this.sheet.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      e.stopPropagation();
      this.actions.toggleMap();
    });
    this.mapArt = campusMap.canvas;
    this.map.append(this.mapArt, this.slip);
    this.map.addEventListener('pointerdown', (e) => {
      e.stopPropagation();
      this.actions.toggleMap();
    });

    this.routes = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.routes.setAttribute('viewBox', `0 0 ${campusMap.width} ${campusMap.height}`);
    this.next.setAttribute('aria-label', 'Go to the next class');
    this.next.addEventListener('pointerdown', (e) => {
      e.stopPropagation();
      this.actions.skip();
    });
    this.desk.append(this.deskMap, this.note, this.next);
    this.stairs.append(el('div', 'pp-well'), el('div', 'pp-room'));
    this.root.append(this.edge, this.sun, this.clock, this.cup, this.sheet, this.map, this.plate, this.stairs, this.desk, this.report);
    document.body.append(this.root);
    this.fit = () => document.documentElement.style.setProperty('--pp-zoom', touch ? '1' : Math.max(1, Math.min(2.2, window.innerHeight / 720)).toFixed(2));
    this.fit();
    window.addEventListener('resize', this.fit);
    this.setPhase('ready');
  }

  /** The printed side. Used for the sheet in your hand and for the start screen. */
  fillSheet(into: HTMLElement): void {
    into.append(el('header', '', `<span>Fall 2026</span><b>Class schedule</b><span>${dateLabel(this.day.key)}</span>`));
    const list = el('ol');
    for (const c of this.day.classes) {
      const li = el('li', '', `<time>${timeLabel(c.start)}</time><span>${c.course}</span><strong>${c.code} ${c.room}</strong><em></em>`);
      list.append(li);
      if (into === this.sheet) this.rows.push(li);
    }
    into.append(list);
  }

  setPhase(phase: 'ready' | 'walk' | 'stairs' | 'class' | 'over'): void {
    this.root.dataset.phase = phase;
    if (phase !== 'walk') this.showMap(false);
  }

  /** Circle the class that is next. */
  setLeg(leg: number): void {
    const c = this.day.classes[leg]!;
    this.slip.textContent = `${c.code} ${c.room}`;
    this.rows.forEach((r, i) => {
      r.classList.toggle('pp-now', i === leg);
      r.querySelector('.pp-pen:not(.pp-strike)')?.remove();
      if (i === leg) r.insertAdjacentHTML('beforeend', CIRCLE);
    });
  }

  /** Class is over: the clock runs through the hour and a quarter in a moment, and you step out into the light. */
  stepOut(from: number): void {
    this.roll = { from, since: performance.now() };
    this.sun.classList.remove('pp-show');
    void this.sun.offsetWidth; // restart the animation
    this.sun.classList.add('pp-show');
  }

  setClock(minutes: number, left: number): void {
    if (this.roll) {
      const t = (performance.now() - this.roll.since) / 750;
      if (t >= 1) this.roll = null;
      else minutes = this.roll.from + (minutes - this.roll.from) * t * (2 - t);
    }
    const label = timeLabel(minutes);
    if (label !== this.shownClock) {
      this.shownClock = label;
      this.digits.textContent = label;
    }
    const n = Math.max(0, Math.min(RULES.passing, Math.ceil(left - 1e-6)));
    if (n !== this.shownTicks) {
      this.shownTicks = n;
      [...this.ticks.children].forEach((t, i) => t.classList.toggle('pp-gone', i >= n));
      this.clock.classList.toggle('pp-soon', n <= 3 && n > 0);
      this.clock.classList.toggle('pp-late', left <= 0);
    }
  }

  /** 0..1: how hard the edge of the view closes in. */
  setDread(v: number): void {
    this.edge.style.opacity = v.toFixed(2);
  }

  showMap(up: boolean): void {
    if (up && this.mapArt.parentElement !== this.map) this.map.prepend(this.mapArt);
    this.root.classList.toggle('pp-mapup', up);
  }

  /** Read the name off the door you just tried. */
  showPlate(name: string, code: string): void {
    this.plate.innerHTML = `<b>${code}</b><span>${name}</span>`;
    this.plate.classList.remove('pp-show');
    void this.plate.offsetWidth; // restart the animation
    this.plate.classList.add('pp-show');
    window.clearTimeout(this.plateTimer);
    this.plateTimer = window.setTimeout(() => this.plate.classList.remove('pp-show'), 2600);
  }

  showStairs(floor: number, target: number, room: string): void {
    const well = this.stairs.firstElementChild as HTMLElement;
    const lo = Math.min(1, target);
    const hi = Math.max(1, target);
    well.innerHTML = '';
    for (let f = hi; f >= lo; f--) well.append(el('i', f === floor ? 'pp-here' : f === target ? 'pp-goal' : '', f === 0 ? 'B' : String(f)));
    (this.stairs.lastElementChild as HTMLElement).textContent = room;
  }

  /** The cup in your hand: how much is left, and how far along the order is. */
  setCup(full: number, order: number): void {
    const show = full > 0 || order > 0;
    this.cup.classList.toggle('pp-show', show);
    if (!show) return;
    this.cup.classList.toggle('pp-pouring', order > 0);
    this.cup.style.setProperty('--full', `${Math.round(Math.max(full, order) * 100)}%`);
  }

  /** The grade goes on the sheet, and the map comes out with the way you went and the way you could have gone. */
  seat(leg: number, r: LegResult, streak: number): void {
    const row = this.rows[leg]!;
    row.classList.add('pp-done');
    row.querySelector('.pp-pen')?.remove();
    row.insertAdjacentHTML('beforeend', STRIKE);
    row.querySelector('em')!.textContent = r.letter;
    this.showMap(false);
    this.deskMap.replaceChildren(this.mapArt, this.routes);
    const m = this.campusMap;
    const from = m.to(...r.bestLine[0]!);
    const to = m.to(...r.bestLine.at(-1)!);
    this.routes.innerHTML =
      `<path class="pp-best" d="${m.path(r.bestLine)}"/>` +
      `<path class="pp-mine" pathLength="1" d="${m.path(r.trail)}"/>` +
      `<circle cx="${from[0]}" cy="${from[1]}" r="13"/><circle class="pp-end" cx="${to[0]}" cy="${to[1]}" r="17"/>`;
    const longer = Math.round(r.meters - r.best);
    this.note.innerHTML =
      `<div class="pp-stamp ${r.points >= 4 ? 'pp-good' : r.points >= 2 ? 'pp-fair' : 'pp-bad'}">${r.letter}</div>` +
      `<p class="pp-when">${r.missed ? 'missed' : spareLabel(r.spare)}</p>` +
      `<p class="pp-ways"><i class="pp-key-mine"></i>${Math.round(r.meters)} m<br><i class="pp-key-best"></i>${Math.round(r.best)} m${longer > 12 ? ` <small>${longer} m shorter</small>` : ''}</p>` +
      (streak > 1 && r.spare >= 0 ? `<p class="pp-tally">${tally(streak)}</p>` : '');
  }

  showReport(results: LegResult[], report: Report, best: { gpa: number; spare: number } | null, streak: number, tomorrow: string, first: boolean): void {
    this.deskMap.replaceChildren();
    const rows = results.map((r) => `<li><time>${timeLabel(r.row.start)}</time><span>${r.row.course}</span><strong>${r.row.code} ${r.row.room}</strong><u>${r.missed ? 'missed' : spareLabel(r.spare)}</u><em>${r.letter}</em></li>`).join('');
    const better = best && !first && (report.gpa > best.gpa + 1e-6 || (Math.abs(report.gpa - best.gpa) < 1e-6 && report.spare > best.spare));
    this.report.innerHTML =
      `<div class="pp-card"><header><span>${dateLabel(this.day.key)}</span><b>Grades</b><span>Major: undeclared</span></header>` +
      `<ol>${rows}</ol>` +
      `<div class="pp-sum"><div class="pp-gpa"><b>${report.gpa.toFixed(2)}</b><span>GPA</span></div>` +
      `<div class="pp-facts"><p><b>${report.spare}</b> min to spare</p><p><b>${report.byHeart}</b> of 5 without the map</p><p><b>${(report.meters / 1000).toFixed(1)}</b> km on foot</p></div>` +
      `<div class="pp-stamp pp-honor ${report.gpa >= 3.65 ? 'pp-good' : report.gpa >= 2 ? 'pp-fair' : 'pp-bad'}">${standing(report.gpa)}</div></div>` +
      (best && !first ? `<p class="pp-best-line">${better ? 'New best. Before:' : 'Best so far:'} ${best.gpa.toFixed(2)}, ${best.spare} min to spare</p>` : '') +
      (streak > 0 ? `<p class="pp-tally">${tally(streak)}<span>${streak} on time in a row</span></p>` : '') +
      `<footer><span>Tomorrow ${tomorrow}</span></footer></div>`;
    const bar = el('div', 'pp-buttons');
    const button = (text: string, main: boolean, fn: (b: HTMLButtonElement) => void) => {
      const b = el('button', main ? 'pp-main' : '');
      b.textContent = text;
      b.addEventListener('click', () => fn(b));
      bar.append(b);
    };
    button('Retake', true, () => this.actions.retake());
    button('Another day', false, () => this.actions.otherDay());
    button('Copy result', false, (b) => void this.actions.copy().then((ok) => (b.textContent = ok ? 'Copied' : 'Could not copy')));
    this.report.firstElementChild!.append(bar);
    this.report.prepend(this.dayMap(results));
  }

  /** The whole day on the map: the ways you went, one after the other, and then where there was a shorter one. */
  private dayMap(results: LegResult[]): HTMLElement {
    const m = this.campusMap;
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', `0 0 ${m.width} ${m.height}`);
    const stops = results.map((r, i) => {
      const [x, y] = m.to(...r.bestLine.at(-1)!);
      return `<g><circle class="pp-end" cx="${x}" cy="${y}" r="21"/><text x="${x}" y="${y + 9}">${i + 1}</text></g>`;
    });
    svg.innerHTML =
      results.map((r) => `<path class="pp-best" d="${m.path(r.bestLine)}"/>`).join('') +
      results.map((r, i) => `<path class="pp-mine" pathLength="1" style="animation-delay:${0.5 + i * 0.6}s;animation-duration:0.6s" d="${m.path(r.trail)}"/>`).join('') +
      stops.join('');
    const box = el('div', 'pp-daymap');
    box.append(this.mapArt, svg);
    return box;
  }

  /** Put the paper back the way it was printed. */
  reset(): void {
    for (const r of this.rows) {
      r.className = '';
      r.querySelectorAll('.pp-pen').forEach((p) => p.remove());
      r.querySelector('em')!.textContent = '';
    }
    this.shownTicks = 99;
    this.setCup(0, 0);
  }

  dispose(): void {
    window.clearTimeout(this.plateTimer);
    window.removeEventListener('resize', this.fit);
    this.root.remove();
  }
}

/** Four strokes and a slash, the way people count. */
function tally(n: number): string {
  const shown = Math.min(n, 25);
  let out = '';
  for (let i = 0; i < shown; i += 5) {
    const k = Math.min(5, shown - i);
    let d = '';
    for (let j = 0; j < Math.min(4, k); j++) d += `M${6 + j * 8} ${3 + (j % 2)}L${5 + j * 8} 27`;
    if (k === 5) d += 'M1 24L36 6';
    out += `<svg viewBox="0 0 38 30" aria-hidden="true"><path d="${d}"/></svg>`;
  }
  return out;
}
