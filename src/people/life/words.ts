/** What somebody says, over their head: one line of text at a time, under every menu, and only while one could hear it. */
import { type PerspectiveCamera, Vector3 } from 'three';
import type { Actor } from './life';
import { HEARD, type Speech } from './speech';

const V = new Vector3();

export class Words {
  private readonly box = document.createElement('div');
  private readonly text = document.createElement('div');
  private readonly clock = document.createElement('div');
  private shown = '';
  private time = '';

  constructor(private readonly speech: Speech) {
    const { box, text, clock } = this;
    box.className = 'people-words';
    box.setAttribute('aria-live', 'polite');
    // Under the HUD (3), over the picture.
    box.style.cssText = 'position:fixed;left:0;top:0;z-index:2;pointer-events:none;display:none;will-change:transform;text-align:center;font:600 19px/1.25 Barlow,"Segoe UI",sans-serif;color:#fff;width:max-content;max-width:min(330px,70vw)';
    text.style.cssText = 'padding:6px 13px 7px;border-radius:13px;background:rgba(16,18,22,.74);text-wrap:balance';
    clock.style.cssText = 'display:inline-block;margin-bottom:5px;padding:2px 9px 3px;border-radius:9px;background:rgba(16,18,22,.74);font-variant-numeric:tabular-nums;font-size:17px';
    box.append(clock, text);
    document.body.append(box);
  }

  update(camera: PerspectiveCamera, alpha: number, paused: boolean): void {
    const { speech, box } = this;
    const line = paused ? null : speech.line, meter = paused ? null : speech.meter;
    const who = line?.actor ?? meter?.actor;
    const at = who ? this.place(who, camera, alpha) : null;
    if (!at) {
      if (this.shown !== '') box.style.display = 'none';
      this.shown = '';
      return;
    }
    const words = line?.text ?? '';
    const s = meter && meter.actor === who ? Math.max(0, Math.min(8, Math.floor(Math.min(speech.now, meter.stop) - meter.from))) : -1;
    const time = s < 0 ? '' : `0:0${s}`;
    if (this.shown === '') box.style.display = 'block';
    if (`${words}|` !== this.shown) {
      this.shown = `${words}|`;
      this.text.textContent = words;
      this.text.style.display = words ? '' : 'none';
    }
    if (time !== this.time) {
      this.time = time;
      this.clock.textContent = time;
    }
    this.clock.style.display = time ? 'inline-block' : 'none';
    if (meter && time) this.clock.style.color = speech.now >= meter.stop ? '#ffd35c' : '#fff';
    box.style.transform = `translate(${at[0].toFixed(1)}px,${at[1].toFixed(1)}px) translate(-50%,-100%)`;
  }

  /** Over the head, in pixels, or null when that is not in the picture. */
  private place(a: Actor, camera: PerspectiveCamera, alpha: number): [number, number] | null {
    const lerp = (p: number, q: number) => p + (q - p) * alpha;
    V.set(lerp(a.px, a.x), lerp(a.py, a.y) + 1.98 - 0.5 * a.put, lerp(a.pz, a.z));
    if (V.distanceTo(camera.position) > HEARD + 3) return null;
    V.project(camera);
    if (V.z > 1 || Math.abs(V.x) > 1.05 || V.y < -0.9) return null;
    const [w, h] = [window.innerWidth, window.innerHeight];
    // Up close the head is over the edge: the words stay in the picture, clear of the prompts at the bottom.
    return [Math.max(90, Math.min(w - 90, (0.5 + V.x / 2) * w)), Math.max(96, Math.min(h * 0.72, (0.5 - V.y / 2) * h))];
  }

  dispose(): void {
    this.box.remove();
  }
}
