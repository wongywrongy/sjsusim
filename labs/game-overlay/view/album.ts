/** The little that is on the screen besides the world: the row of plates, the words of a story, one line about a link. */
import type { Stroke } from '../core/trace';
import { PLATE } from '../core/pose';

const CSS = `
#ov-album { position: fixed; left: 14px; bottom: 30px; display: flex; gap: 7px; align-items: flex-end; z-index: 4; pointer-events: none; transition: opacity 0.8s; }
#ov-album i { display: block; width: 58px; height: 41px; border-radius: 3px; border: 1px solid rgba(200, 235, 225, 0.34); background: rgba(8, 18, 28, 0.16); position: relative; transition: background 0.8s, border-color 0.8s, transform 0.8s cubic-bezier(.2,1.5,.4,1); }
#ov-album i.now { border-color: rgba(255, 226, 160, 0.95); }
#ov-album i.done { background: rgba(8, 20, 32, 0.72); border-color: rgba(200, 235, 225, 0.6); }
#ov-album i.land { transform: scale(1.35); }
#ov-album i.gap { margin-left: 9px; }
#ov-album svg { position: absolute; inset: 0; width: 100%; height: 100%; }
#ov-album path { fill: none; stroke: #ffe2a6; stroke-width: 1.1; vector-effect: non-scaling-stroke; stroke-linecap: round; }
#ov-album i.solemn path { stroke: #eef4ff; }
#ov-album b { position: absolute; inset: 0; display: grid; place-items: center; font: 600 15px/1 Georgia, "Times New Roman", serif; color: rgba(235, 245, 250, 0.9); text-shadow: 0 1px 3px rgba(0,0,0,.7); }
#ov-album i.later { opacity: 0.55; border-style: dashed; }
#ov-story { position: fixed; left: 50%; top: 12vh; width: min(780px, 86vw); transform: translateX(-50%); text-align: center; z-index: 5; pointer-events: none; font: 400 clamp(19px, 2.5vh + 4px, 31px)/1.42 Georgia, "Iowan Old Style", "Times New Roman", serif; color: #fff; text-shadow: 0 0 2px rgba(3, 12, 28, .95), 0 1px 12px rgba(3, 12, 28, .9), 0 0 34px rgba(3, 12, 28, .8); opacity: 0; transition: opacity 0.6s; text-wrap: balance; }
#ov-story.on { opacity: 1; }
#ov-story.low { top: auto; bottom: max(84px, 12.5vh); font-size: clamp(17px, 1.9vh + 4px, 26px); }
@media (max-width: 700px) { #ov-album { bottom: 34px; left: 8px; gap: 4px; } #ov-album i { width: 40px; height: 29px; } #ov-story.low { bottom: 92px; } }
`;

export interface Slot {
  id: string;
  kind: 'plate' | 'day' | 'own';
  solemn?: boolean;
  done: boolean;
  now?: boolean;
  label?: string;
  strokes?: Stroke[];
  later?: boolean;
}

export class Album {
  private readonly row: HTMLElement;
  private readonly story: HTMLElement;
  private text = '';
  private readonly drawn = new WeakMap<Stroke[], string>();

  constructor() {
    const style = document.createElement('style');
    style.textContent = CSS;
    document.head.append(style);
    this.row = document.createElement('div');
    this.row.id = 'ov-album';
    this.row.setAttribute('aria-hidden', 'true');
    this.story = document.createElement('div');
    this.story.id = 'ov-story';
    this.story.setAttribute('role', 'status');
    this.story.setAttribute('aria-live', 'polite');
    document.body.append(this.row, this.story);
  }

  private path(strokes: Stroke[]): string {
    let d = this.drawn.get(strokes);
    if (d !== undefined) return d;
    d = '';
    for (const s of strokes.slice(0, 46)) {
      for (let i = 0; i < s.uv.length; i += 2) d += `${i ? 'L' : 'M'}${((s.uv[i]! / PLATE.tanX + 1) * 50).toFixed(1)} ${((1 - s.uv[i + 1]! / PLATE.tanY) * 35).toFixed(1)}`;
    }
    this.drawn.set(strokes, d);
    return d;
  }

  /** `landed`: the slot a plate has just come down on. */
  show(slots: Slot[], landed?: string): void {
    let last: Slot['kind'] | null = null;
    this.row.replaceChildren(
      ...slots.map((s) => {
        const i = document.createElement('i');
        i.className = [s.done && 'done', s.now && 'now', s.solemn && 'solemn', s.later && 'later', last !== null && last !== s.kind && 'gap', s.id === landed && 'land'].filter(Boolean).join(' ');
        last = s.kind;
        if (s.strokes) i.innerHTML = `<svg viewBox="0 0 100 70" preserveAspectRatio="none"><path d="${this.path(s.strokes)}"/></svg>`;
        if (s.label) {
          const b = document.createElement('b');
          b.textContent = s.label;
          i.append(b);
        }
        return i;
      }),
    );
    if (landed) requestAnimationFrame(() => requestAnimationFrame(() => this.row.querySelector('.land')?.classList.remove('land')));
  }

  /** Words of the past stand in its empty sky; words about the player's own plate stand under the glass. */
  say(text: string | null, low = false): void {
    if ((text ?? '') === this.text) return;
    this.text = text ?? '';
    if (text) {
      this.story.textContent = text;
      this.story.classList.toggle('low', low);
    }
    this.story.classList.toggle('on', text !== null);
  }
}
