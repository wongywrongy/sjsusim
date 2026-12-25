/**
 * The only things drawn over the world: a small map that wakes up with the campus, a key-cap hint for somebody who has
 * not moved yet, and the end card. No words in any of them.
 */
import type { BuildingEntry, XZ } from '../../../shared/types';
import type { Field } from '../core/campus';
import type { Run } from '../core/rules';
import { LINES } from './lamps';

/** Campus streets run at compass 59.5 degrees. The map is turned so they lie flat, the way campus maps are drawn. */
const TURN = (30.5 * Math.PI) / 180;
const W = 236;
const H = 200;

export const mmss = (t: number) => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, '0')}`;

export class Hud {
  private readonly map = document.getElementById('dusk-map') as HTMLCanvasElement;
  private readonly keys = document.getElementById('dusk-keys')!;
  private readonly card = document.getElementById('dusk-card')!;
  private readonly fade = document.getElementById('dusk-fade')!;
  private readonly g: CanvasRenderingContext2D;
  private readonly base = document.createElement('canvas');
  private readonly dpr = Math.min(2, window.devicePixelRatio || 1);
  private readonly shapes: { block: number; rings: XZ[][] }[] = [];
  private readonly scale: number;
  private readonly ox: number;
  private readonly oz: number;
  private drawnAt = -1;
  private key = '';

  constructor(
    private readonly field: Field,
    buildings: BuildingEntry[],
  ) {
    const blockOf = new Map<string, number>();
    field.blocks.forEach((b, i) => b.ids.forEach((id) => (b.quarter || !blockOf.has(id)) && blockOf.set(id, i)));
    for (const b of buildings) if (b.campus && b.height > 3) this.shapes.push({ block: b.id === field.tower.id ? -2 : (blockOf.get(b.id) ?? -1), rings: b.footprint.map((p) => p.outer) });
    let x0 = Infinity;
    let x1 = -Infinity;
    let y0 = Infinity;
    let y1 = -Infinity;
    for (const l of field.lamps) {
      const [x, y] = this.turn(l.x, l.z);
      x0 = Math.min(x0, x);
      x1 = Math.max(x1, x);
      y0 = Math.min(y0, y);
      y1 = Math.max(y1, y);
    }
    this.scale = Math.min((W - 26) / (x1 - x0), (H - 26) / (y1 - y0));
    this.ox = W / 2 - ((x0 + x1) / 2) * this.scale;
    this.oz = H / 2 - ((y0 + y1) / 2) * this.scale;
    for (const c of [this.map, this.base]) {
      c.width = W * this.dpr;
      c.height = H * this.dpr;
    }
    this.g = this.map.getContext('2d')!;
  }

  private turn(x: number, z: number): [number, number] {
    return [x * Math.cos(TURN) - z * Math.sin(TURN), x * Math.sin(TURN) + z * Math.cos(TURN)];
  }
  private at(x: number, z: number): [number, number] {
    const [a, b] = this.turn(x, z);
    return [a * this.scale + this.ox, b * this.scale + this.oz];
  }

  private paintBase(r: Run): void {
    const g = this.base.getContext('2d')!;
    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    g.clearRect(0, 0, W, H);
    for (const s of this.shapes) {
      g.beginPath();
      for (const ring of s.rings) ring.forEach(([x, z], i) => (i ? g.lineTo(...this.at(x, z)) : g.moveTo(...this.at(x, z))));
      g.closePath();
      const awake = s.block >= 0 && r.wokeAt[s.block]! >= 0;
      const part = s.block >= 0 && !awake ? Math.min(1, r.count[s.block]! / this.field.blocks[s.block]!.need) : 0;
      if (s.block === -2) g.fillStyle = r.called ? '#ffd890' : `rgba(255, 216, 144, ${0.16 + 0.5 * (r.joined / this.field.quarters.length)})`;
      else g.fillStyle = awake ? '#f2ab4a' : `rgba(${150 + 90 * part}, ${170 - 10 * part}, ${205 - 110 * part}, ${0.17 + 0.22 * part})`;
      g.fill();
    }
    // Lines of light so far.
    g.lineWidth = 1.7;
    g.lineJoin = 'round';
    for (const t of r.threads) {
      g.strokeStyle = LINES[t.line % LINES.length]!;
      g.beginPath();
      for (let i = 0; i < t.path.length; i += 2) {
        const q = this.at(t.path[i]!, t.path[i + 1]!);
        if (i) g.lineTo(...q);
        else g.moveTo(...q);
      }
      g.stroke();
    }
  }

  draw(r: Run, clock: number, heading: number, hidden: boolean): void {
    this.map.style.opacity = hidden ? '0' : '1';
    if (Math.abs(clock - this.drawnAt) < 0.05 || hidden) return;
    this.drawnAt = clock;
    const key = `${r.threads.length}:${r.order.length}:${r.joined}:${r.called}:${r.time < 0.1}`;
    if (key !== this.key) {
      this.key = key;
      this.paintBase(r);
    }
    const g = this.g;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, this.map.width, this.map.height);
    g.drawImage(this.base, 0, 0);
    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    // Dark lamps: cold specks, breathing where a quarter still sleeps.
    const beat = 0.5 + 0.5 * Math.sin(clock * 2.6);
    this.field.lamps.forEach((l, i) => {
      const [x, y] = this.at(l.x, l.z);
      if (r.lit[i]! >= 0) {
        g.fillStyle = LINES[r.lit[i]! % LINES.length]!;
        g.fillRect(x - 1.3, y - 1.3, 2.6, 2.6);
        return;
      }
      const wanted = this.field.blocksOf[i]!.some((b) => this.field.blocks[b]!.quarter && r.wokeAt[b]! < 0);
      g.fillStyle = wanted ? `rgba(168, 208, 255, ${0.55 + 0.4 * beat})` : 'rgba(140, 165, 200, 0.28)';
      const s = wanted ? 1.15 : 0.8;
      g.fillRect(x - s, y - s, s * 2, s * 2);
    });
    // Tower Hall calls.
    const [tx, ty] = this.at(this.field.tower.x, this.field.tower.z);
    if (r.called && r.done < 0) {
      for (const lag of [0, 0.5]) {
        const p = (clock * 0.8 + lag) % 1;
        g.strokeStyle = `rgba(255, 246, 222, ${1 - p})`;
        g.lineWidth = 3;
        g.beginPath();
        g.arc(tx, ty, 5 + p * 34, 0, Math.PI * 2);
        g.stroke();
      }
    }
    // The rider, and how much light is left around it.
    const [x, y] = this.at(r.x, r.z);
    g.beginPath();
    g.fillStyle = r.light > 0 ? `rgba(255, 214, 140, ${0.10 + 0.22 * r.light})` : 'rgba(120, 150, 200, 0.18)';
    g.arc(x, y, 4.5 + 6 * r.light, 0, Math.PI * 2);
    g.fill();
    g.save();
    g.translate(x, y);
    g.rotate(heading + TURN);
    g.fillStyle = r.light > 0 ? '#fff6df' : '#9fb4d6';
    g.beginPath();
    g.moveTo(0, -6.2);
    g.lineTo(4, 4.6);
    g.lineTo(0, 2.4);
    g.lineTo(-4, 4.6);
    g.closePath();
    g.fill();
    g.restore();
  }

  hint(show: boolean): void {
    this.keys.classList.toggle('on', show);
  }

  /** Edges close in as the light goes. */
  fear(v: number): void {
    this.fade.style.opacity = v.toFixed(3);
  }

  finish(r: Run, best: number | null, isBest: boolean): void {
    const lines = r.line + 1;
    const strokes = Array.from({ length: Math.min(lines, 12) }, (_, i) => `<i style="background:${LINES[i % LINES.length]}"></i>`).join('');
    this.card.innerHTML =
      `<b class="${isBest ? 'top' : ''}">${mmss(r.done)}</b>` +
      `<div class="strokes ${lines === 1 ? 'one' : ''}">${strokes}</div>` +
      `<div class="row"><span class="lamp"></span>${r.order.length}<small> / ${r.lit.length}</small></div>` +
      (best !== null && !isBest ? `<div class="row best"><span class="star"></span>${mmss(best)}</div>` : '') +
      `<button id="dusk-again" aria-label="Ride again"><kbd>R</kbd><svg viewBox="0 0 24 24" width="22" height="22"><path d="M12 5a7 7 0 1 1-6.6 4.7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><path d="M12.6 1.4 8.4 5l4.2 3.6z" fill="currentColor"/></svg></button>`;
    this.card.classList.add('on');
  }
  clearCard(): void {
    this.card.classList.remove('on');
  }
}
