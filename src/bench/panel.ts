/** What the benchmark shows: a sign before the run, one line between the legs, and the result. Nothing changes on screen during a leg. */
import { type Result, type Table, asText, gpuText, lapTable, mainTable, placeTable, setupLines } from './report';

const css = `
#bench { position: fixed; inset: 0; z-index: 20; overflow: auto; color: var(--text); font: 500 1rem/1.45 Barlow, "Barlow Stand-in", system-ui, sans-serif; }
#bench[data-shows=line] { inset: auto auto 1.5rem 1.5rem; padding: 0.5rem 0.875rem; border-radius: 0.25rem; background: var(--sign); }
#bench .sheet { box-sizing: border-box; min-height: 100%; padding: 2rem clamp(1.25rem, 3vw, 3rem); background: var(--sign); }
#bench[data-shows=intro] .sheet { width: min(34rem, 100vw); }
#bench h1 { margin: 0 0 0.75rem; font-size: 1.75rem; line-height: 1.15; font-weight: 600; }
#bench p { margin: 0 0 1rem; max-width: 46rem; color: var(--soft); text-wrap: pretty; }
#bench .big { display: flex; flex-wrap: wrap; gap: 0.75rem 3rem; margin: 1.25rem 0; }
#bench .big b { display: block; font-size: 2.75rem; line-height: 1.1; font-weight: 600; font-feature-settings: "tnum"; white-space: nowrap; }
#bench .big span { color: var(--soft); }
#bench .tables { display: flex; flex-wrap: wrap; gap: 1.5rem 3.5rem; margin: 1.5rem 0; }
#bench .tables > div { max-width: 100%; overflow-x: auto; }
#bench .tables div div + div { margin-top: 1.5rem; }
#bench .tables div div table { width: 100%; }
#bench table { border-collapse: collapse; font-feature-settings: "tnum"; }
#bench th, #bench td { padding: 0.25rem 0 0.25rem 1.5rem; text-align: right; font-weight: 500; white-space: nowrap; }
#bench th:first-child, #bench td:first-child { padding-left: 0; text-align: left; }
#bench thead th { color: var(--soft); border-bottom: 1px solid var(--line); }
#bench tbody td:first-child { color: var(--soft); }
#bench ul { margin: 0; padding: 0; list-style: none; color: var(--soft); font-size: 0.875rem; }
#bench .do { display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; margin: 1.25rem 0; }
#bench button { min-height: 3rem; padding: 0 1.5rem; border: 0; border-radius: 0.25rem; background: var(--sign-2); color: var(--text); font: inherit; font-weight: 600; cursor: pointer; }
#bench button.main { background: var(--you); color: var(--on-you); }
#bench button:disabled { background: var(--sign-2); color: var(--soft); cursor: default; }
#bench textarea { display: block; box-sizing: border-box; width: 100%; height: 14rem; margin-top: 1rem; font: 0.8125rem/1.4 ui-monospace, Consolas, monospace; background: var(--deep); color: var(--text); border: 1px solid var(--line); }
`;

function make<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> = {}, ...inside: (Node | string)[]): HTMLElementTagNameMap[K] {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...inside);
  return e;
}
const table = ({ head, rows }: Table): HTMLElement =>
  make('div', {}, make('table', {}, make('thead', {}, make('tr', {}, ...head.map((c) => make('th', { scope: 'col' }, c)))), make('tbody', {}, ...rows.map((r) => make('tr', {}, ...r.map((c) => make('td', {}, c)))))));

export class Panel {
  private readonly root = make('section', { id: 'bench', hidden: true });
  private readonly go = make('button', { type: 'button', className: 'main', disabled: true, onclick: () => this.on.start() }, 'Loading the campus\u2026');

  constructor(private readonly on: { start(): void; again(): void }) {
    document.head.append(make('style', {}, css));
    document.body.append(this.root);
  }

  private show(kind: string, ...inside: (Node | string)[]): void {
    this.root.dataset.shows = kind;
    this.root.replaceChildren(...inside);
    this.root.hidden = false;
  }

  intro(laps: number, minutes: number): void {
    const route = laps === 1 ? 'The camera walks a fixed 60 second route past five places, then the same route at half resolution.' : `The camera walks the same 60 second route ${laps} times, then once more at half resolution.`;
    this.show(
      'intro',
      make('div', { className: 'sheet' }, make('h1', {}, 'Benchmark'), make('p', {}, `${route} With the pauses in between it takes about ${minutes + Math.ceil(minutes * 0.3)} minutes.`), make('p', {}, 'Close other programs, make this window as large as you play in, and leave it in front until the result appears. If it is covered or left, the run does not count.'), make('div', { className: 'do' }, this.go)),
    );
  }
  ready(): void {
    this.go.disabled = false;
    this.go.textContent = 'Start';
  }
  hide(): void {
    this.root.hidden = true;
  }
  /** One line while the route waits for the next place; nothing during a leg. */
  status(text: string): void {
    if (text) this.show('line', text);
    else this.hide();
  }

  invalid(why: string): void {
    this.show('invalid', make('div', { className: 'sheet' }, make('h1', {}, 'This run is invalid'), make('p', {}, `It was stopped because ${why}. The numbers would not mean anything, so there are none.`), make('div', { className: 'do' }, this.again('Load again and repeat', true))));
  }

  result(r: Result): void {
    const text = asText(r);
    const copy = make('button', { type: 'button', className: 'main' }, 'Copy as text');
    const said = make('span', { role: 'status' });
    const sheet = make('div', { className: 'sheet' });
    copy.onclick = () => {
      const ok = () => (said.textContent = 'Copied');
      const byHand = () => {
        const box = sheet.querySelector('textarea') ?? sheet.appendChild(make('textarea', { readOnly: true, value: text }));
        box.focus();
        box.select();
        let done = false;
        try {
          done = document.execCommand('copy');
        } catch {
          /* then the player does it */
        }
        said.textContent = done ? 'Copied' : 'The browser did not allow it. The text is selected below: copy it from there.';
      };
      if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(ok, byHand);
      else byHand();
    };
    const big = (value: string, name: string) => make('div', {}, make('b', {}, value), make('span', {}, name));
    sheet.append(
      make('h1', {}, r.verdict.says),
      make('p', {}, r.verdict.why),
      make('div', { className: 'big' }, big(r.full.fps.toFixed(1), 'frames a second, average'), big(r.full.worstFps.toFixed(1), 'frames a second, worst 1%'), big(`${r.full.cpu.toFixed(1)} ms`, 'CPU a frame'), big(gpuText(r.full.gpu), 'GPU a frame')),
      make('div', { className: 'tables' }, table(mainTable(r)), make('div', {}, table(placeTable(r)), ...(r.laps.length > 1 ? [table(lapTable(r))] : []))),
      make('div', { className: 'do' }, copy, this.again('Load again and repeat', false), said),
      make('ul', {}, ...setupLines(r).map((l) => make('li', {}, l))),
    );
    this.show('result', sheet);
  }

  private again(label: string, main: boolean): HTMLButtonElement {
    return make('button', { type: 'button', className: main ? 'main' : '', onclick: () => this.on.again() }, label);
  }
}
