/**
 * All sound is made here, no files. The glass hums with two tones that beat against each other; the beating slows down
 * as the drawing comes to rest on the real thing, and every line that falls into place rings once. Ears notice a beat
 * stopping long before eyes notice half a degree.
 */
import type { Cue } from './stories';

const SCALE = [0, 2, 4, 7, 9]; // pentatonic: any two lines sound well together

export class Sound {
  private ctx: AudioContext | null = null;
  private master!: GainNode;
  private echo!: ConvolverNode;
  private hum: { a: OscillatorNode; b: OscillatorNode; c: OscillatorNode; gain: GainNode } | null = null;
  private noiseBuffer: AudioBuffer | null = null;
  private root = 220;
  private lastRing = 0;
  private bed: { stop: () => void } | null = null;
  /** For tests and screenshots: what was asked for, even without an audio device. */
  readonly log: string[] = [];

  /** Browsers only allow sound after a click or a key. */
  wake(): void {
    if (this.ctx) {
      if (this.ctx.state === 'suspended') void this.ctx.resume();
      return;
    }
    try {
      const ctx = new AudioContext();
      this.ctx = ctx;
      this.master = ctx.createGain();
      this.master.gain.value = 0.5;
      const limit = ctx.createDynamicsCompressor();
      limit.threshold.value = -14;
      this.master.connect(limit).connect(ctx.destination);
      // A small bright room.
      const len = Math.floor(ctx.sampleRate * 2.4);
      const buf = ctx.createBuffer(2, len, ctx.sampleRate);
      for (let ch = 0; ch < 2; ch++) {
        const d = buf.getChannelData(ch);
        for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3.2) * 0.5;
      }
      this.echo = ctx.createConvolver();
      this.echo.buffer = buf;
      const wet = ctx.createGain();
      wet.gain.value = 0.35;
      this.echo.connect(wet).connect(this.master);
      this.noiseBuffer = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
      const n = this.noiseBuffer.getChannelData(0);
      for (let i = 0; i < n.length; i++) n[i] = Math.random() * 2 - 1;
      const gain = ctx.createGain();
      gain.gain.value = 0;
      const tone = (type: OscillatorType, level: number) => {
        const o = ctx.createOscillator();
        o.type = type;
        const g = ctx.createGain();
        g.gain.value = level;
        o.connect(g).connect(gain);
        o.start();
        return o;
      };
      this.hum = { a: tone('sine', 0.5), b: tone('sine', 0.5), c: tone('sine', 0.12), gain };
      gain.connect(this.master);
      gain.connect(this.echo);
    } catch {
      this.ctx = null;
    }
  }

  setRoot(step: number): void {
    this.root = 196 * Math.pow(2, step / 12);
  }

  /** `off` in degrees, `heat` 0..1. Silent while cold. */
  drone(off: number, heat: number, on: boolean): void {
    const h = this.hum;
    if (!h || !this.ctx) return;
    const t = this.ctx.currentTime;
    const beat = Math.min(9, 0.25 + off * 2.4);
    h.a.frequency.setTargetAtTime(this.root, t, 0.05);
    h.b.frequency.setTargetAtTime(this.root + beat, t, 0.08);
    h.c.frequency.setTargetAtTime(this.root * 3 + beat * 1.5, t, 0.08);
    h.gain.gain.setTargetAtTime(on ? 0.16 * Math.pow(heat, 2.2) : 0, t, on ? 0.18 : 0.25);
  }

  private bell(freq: number, level: number, at = 0, long = 1.6): void {
    const c = this.ctx;
    if (!c) return;
    const t = c.currentTime + at;
    for (const [mul, amp, dur] of [[1, 1, 1], [2.76, 0.42, 0.55], [5.4, 0.2, 0.28], [8.9, 0.09, 0.16]] as const) {
      const o = c.createOscillator();
      const g = c.createGain();
      o.frequency.value = freq * mul;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(level * amp, t + 0.004);
      g.gain.exponentialRampToValueAtTime(0.0001, t + long * dur);
      o.connect(g);
      g.connect(this.master);
      g.connect(this.echo);
      o.start(t);
      o.stop(t + long * dur + 0.05);
    }
  }

  private hiss(from: number, to: number, long: number, level: number, q = 1.2, at = 0, type: BiquadFilterType = 'bandpass'): void {
    const c = this.ctx;
    if (!c || !this.noiseBuffer) return;
    const t = c.currentTime + at;
    const s = c.createBufferSource();
    s.buffer = this.noiseBuffer;
    s.loop = true;
    const f = c.createBiquadFilter();
    f.type = type;
    f.Q.value = q;
    f.frequency.setValueAtTime(from, t);
    f.frequency.exponentialRampToValueAtTime(to, t + long);
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(level, t + long * 0.35);
    g.gain.exponentialRampToValueAtTime(0.0001, t + long);
    s.connect(f).connect(g);
    g.connect(this.master);
    g.connect(this.echo);
    s.start(t);
    s.stop(t + long + 0.05);
  }

  private thump(freq: number, level: number, long = 0.35, at = 0): void {
    const c = this.ctx;
    if (!c) return;
    const t = c.currentTime + at;
    const o = c.createOscillator();
    const g = c.createGain();
    o.frequency.setValueAtTime(freq * 2.2, t);
    o.frequency.exponentialRampToValueAtTime(freq, t + 0.05);
    g.gain.setValueAtTime(level, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + long);
    o.connect(g);
    g.connect(this.master);
    g.connect(this.echo);
    o.start(t);
    o.stop(t + long + 0.05);
  }

  /** One line fell into place. `height` 0..1 on the glass picks the note. */
  ring(height: number): void {
    const now = performance.now();
    if (now - this.lastRing < 55) return;
    this.lastRing = now;
    const n = Math.round(height * 9);
    this.bell(this.root * 2 * Math.pow(2, (SCALE[n % 5]! + 12 * Math.floor(n / 5)) / 12), 0.045, 0, 1.1);
  }

  /** Everything fits. */
  click(solemn: boolean): void {
    this.log.push('click');
    if (solemn) {
      this.bell(this.root, 0.07, 0, 3.4);
      return;
    }
    this.hiss(5200, 3200, 0.05, 0.25, 2);
    this.thump(82, 0.4, 0.3);
    [0, 7, 12, 16, 19].forEach((s, i) => this.bell(this.root * Math.pow(2, s / 12), 0.1, i * 0.045, 2.6));
  }

  bloom(solemn: boolean): void {
    this.log.push('bloom');
    this.hiss(solemn ? 180 : 260, solemn ? 420 : 2600, solemn ? 2.6 : 1.7, solemn ? 0.05 : 0.12, 0.7);
  }

  close(): void {
    this.hiss(1800, 220, 1.1, 0.07, 0.7);
    this.bed?.stop();
    this.bed = null;
  }

  /** Lines leave the real buildings and settle on the glass. */
  lift(): void {
    this.log.push('lift');
    this.hiss(700, 2400, 1.3, 0.05, 1.4);
    [0, 4, 7].forEach((s, i) => this.bell(this.root * 2 * Math.pow(2, s / 12), 0.03, 0.5 + i * 0.16, 1.2));
  }

  etch(): void {
    this.hiss(3800, 5200, 0.12, 0.03, 6);
  }

  cue(c: Cue): void {
    this.log.push(c);
    if (!this.ctx || !this.noiseBuffer) return;
    switch (c) {
      case 'pen':
        this.hiss(2400, 4200, 1.4, 0.02, 4);
        break;
      case 'sink':
        this.hiss(140, 46, 3.6, 0.5, 0.8, 0, 'lowpass');
        break;
      case 'rise':
        [0, 4, 7, 12, 16, 19, 24].forEach((s, i) => this.bell(this.root * Math.pow(2, s / 12), 0.06, i * 0.24, 1.8));
        this.hiss(60, 220, 2.2, 0.35, 0.8, 0, 'lowpass');
        break;
      case 'thud':
        this.thump(46, 0.9, 0.7);
        this.hiss(300, 70, 0.7, 0.2, 0.8, 0, 'lowpass');
        break;
      case 'traffic': {
        const ctx = this.ctx;
        const s = ctx.createBufferSource();
        s.buffer = this.noiseBuffer;
        s.loop = true;
        const f = ctx.createBiquadFilter();
        f.type = 'lowpass';
        f.frequency.value = 420;
        const g = ctx.createGain();
        g.gain.value = 0.0001;
        g.gain.exponentialRampToValueAtTime(0.32, ctx.currentTime + 1);
        const l = ctx.createOscillator();
        l.frequency.value = 0.85;
        const lg = ctx.createGain();
        lg.gain.value = 0.14;
        l.connect(lg).connect(g.gain);
        s.connect(f).connect(g).connect(this.master);
        s.start();
        l.start();
        this.bed = {
          stop: () => {
            const t = ctx.currentTime;
            lg.gain.setTargetAtTime(0, t, 0.3);
            g.gain.cancelScheduledValues(t);
            g.gain.setTargetAtTime(0.0001, t, 0.55);
            f.frequency.setTargetAtTime(90, t, 0.5);
            s.stop(t + 4);
            l.stop(t + 4);
          },
        };
        break;
      }
      case 'quiet':
        this.bed?.stop();
        this.bed = null;
        break;
      case 'knock':
        this.thump(118, 0.75, 0.13);
        this.hiss(1100, 500, 0.06, 0.4, 1.5);
        break;
      case 'open':
        this.hiss(320, 520, 0.9, 0.05, 9);
        [0, 7, 12, 16].forEach((s, i) => this.bell((this.root / 2) * Math.pow(2, s / 12), 0.09, 0.45 + i * 0.13, 3));
        break;
      case 'grass':
        for (let i = 0; i < 10; i++) this.bell(this.root * 2 * Math.pow(2, (SCALE[i % 5]! + 12 * Math.floor(i / 5)) / 12), 0.022, i * 0.19, 1);
        this.hiss(3000, 6000, 3, 0.03, 0.6);
        break;
      case 'step':
        [0, 4, 7, 12].forEach((s, i) => this.bell(this.root * Math.pow(2, s / 12), 0.05, i * 0.12, 2));
        break;
      case 'earth':
        this.hiss(500, 90, 1.4, 0.2, 0.8, 0, 'lowpass');
        break;
    }
  }
}
