/**
 * All sound is made here with WebAudio: no files, nothing to credit. Starts with the first click or key press, as
 * browsers require. Each method is one thing the player should feel.
 *
 * Levels come from rendering every cue offline and measuring its loudest 50 ms: bells, grade stamp and heartbeat -18 dB,
 * doors and bumps -22, running steps -27, paper -28, ticks -36, voices and wind below -34. Measured, not yet heard.
 */
export class Sound {
  private ctx: AudioContext | null = null;
  private out!: GainNode;
  private white!: AudioBuffer;
  private murmur: GainNode | null = null;
  private wind: GainNode | null = null;
  private stepSide = 1;

  /** Call from a user gesture. */
  wake(): void {
    if (this.ctx) {
      if (this.ctx.state === 'suspended') void this.ctx.resume().catch(() => {});
      return;
    }
    if (typeof AudioContext === 'undefined') return;
    try {
      this.ctx = new AudioContext();
    } catch {
      return; // no audio device: the game plays on in silence
    }
    const c = this.ctx;
    const limiter = c.createDynamicsCompressor();
    limiter.threshold.value = -14;
    limiter.connect(c.destination);
    this.out = c.createGain();
    this.out.gain.value = 0.75;
    this.out.connect(limiter);
    this.white = c.createBuffer(1, c.sampleRate, c.sampleRate);
    const w = this.white.getChannelData(0);
    for (let i = 0; i < w.length; i++) w[i] = Math.random() * 2 - 1;
    this.murmur = this.loop(voices(c), 1);
    this.wind = this.loop(this.white, 420);
  }

  private loop(buffer: AudioBuffer, lowpass: number): GainNode {
    const c = this.ctx!;
    const src = c.createBufferSource();
    src.buffer = buffer;
    src.loop = true;
    const g = c.createGain();
    g.gain.value = 0;
    if (lowpass > 1) {
      const f = c.createBiquadFilter();
      f.type = 'lowpass';
      f.frequency.value = lowpass;
      src.connect(f).connect(g);
    } else src.connect(g);
    g.connect(this.out);
    src.start();
    return g;
  }

  /** People around you and air past your ears. Call every frame. */
  ambience(people: number, speed: number, quiet: boolean): void {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.murmur!.gain.setTargetAtTime(quiet ? 0 : Math.min(0.065, people * 0.0046), t, 0.3);
    this.wind!.gain.setTargetAtTime(quiet ? 0 : Math.max(0, speed - 3) * 0.04, t, 0.15);
  }

  /** A knock, scuff or rustle: filtered noise that dies away. `level` is how loud it starts, whatever the filter lets through. */
  private burst(seconds: number, frequency: number, level: number, type: 'bandpass' | 'lowpass' = 'bandpass', q = 1, pan = 0, at = 0): void {
    if (!this.ctx) return;
    const c = this.ctx;
    const t = c.currentTime + at;
    const src = c.createBufferSource();
    src.buffer = this.white;
    src.loop = true;
    const f = c.createBiquadFilter();
    f.type = type;
    f.frequency.value = frequency;
    f.Q.value = q;
    const share = Math.min(1, (type === 'lowpass' ? frequency : frequency / q) / (c.sampleRate / 2));
    const gain = level / (0.577 * Math.sqrt(share));
    const g = c.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(gain, t + 0.003);
    g.gain.exponentialRampToValueAtTime(gain * 0.003, t + seconds);
    g.gain.linearRampToValueAtTime(0, t + seconds + 0.01);
    const p = c.createStereoPanner();
    p.pan.value = pan;
    src.connect(f).connect(g).connect(p).connect(this.out);
    src.start(t, Math.random() * 0.9);
    src.stop(t + seconds + 0.02);
  }

  private tone(frequency: number, seconds: number, gain: number, type: OscillatorType = 'sine', at = 0, slide = 1): void {
    if (!this.ctx) return;
    const c = this.ctx;
    const t = c.currentTime + at;
    const o = c.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(frequency, t);
    if (slide !== 1) o.frequency.exponentialRampToValueAtTime(frequency * slide, t + seconds);
    const g = c.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(gain, t + 0.006);
    g.gain.exponentialRampToValueAtTime(0.0006, t + seconds);
    o.connect(g).connect(this.out);
    o.start(t);
    o.stop(t + seconds + 0.05);
  }

  /** Shoe on concrete: the weight landing, the sole, a little grit. Left and right. */
  step(run: boolean): void {
    this.stepSide = -this.stepSide;
    const v = 0.88 + Math.random() * 0.24;
    const pan = this.stepSide * 0.2;
    const loud = (run ? 0.6 : 0.36) * (0.85 + Math.random() * 0.3);
    this.tone(118 * v, 0.09, 0.2 * loud, 'sine', 0, 0.5);
    this.burst(0.1, 520 * v, 0.15 * loud, 'lowpass', 0.7, pan);
    this.burst(0.05, 2100 * v, 0.045 * loud, 'bandpass', 0.8, pan, 0.004);
  }

  /** One campus minute gone. Quiet at first, a heartbeat at the end (high enough for laptop speakers). */
  minute(left: number): void {
    const near = Math.max(0, 1 - left / 7);
    this.tone(left % 2 ? 1240 : 1560, 0.06, 0.08 + 0.09 * near, 'triangle');
    if (left > 0 && left <= 3) {
      for (const [at, k] of [[0, 1], [0.21, 0.8]] as const) {
        this.tone(74, 0.2, 0.34 * k, 'sine', at, 0.7);
        this.tone(148, 0.13, 0.2 * k, 'triangle', at, 0.7);
      }
    }
  }

  /** A tower bell; three strokes when class starts, one when it ends. */
  bell(strokes: number): void {
    for (let s = 0; s < strokes; s++) {
      for (const [ratio, gain, len] of [[0.5, 0.16, 3.2], [1, 0.3, 2.6], [1.19, 0.14, 1.9], [1.5, 0.1, 1.5], [2, 0.16, 1.3], [2.74, 0.06, 0.8], [4.07, 0.035, 0.5]] as const) this.tone(349 * ratio, len, gain * 0.55, 'sine', s * 0.62);
      this.burst(0.05, 2600, 0.08, 'bandpass', 2, 0, s * 0.62);
    }
  }

  door(): void {
    this.burst(0.2, 260, 0.13, 'lowpass', 0.8);
    this.tone(104, 0.18, 0.22, 'sine', 0, 0.6);
    this.burst(0.1, 1500, 0.05, 'bandpass', 2, 0, 0.03);
  }

  wrong(): void {
    this.door();
    this.tone(196, 0.16, 0.14, 'triangle', 0.08);
    this.tone(147, 0.28, 0.14, 'triangle', 0.22);
  }

  /** One flight up; the pitch climbs with you. */
  floor(n: number): void {
    this.burst(0.1, 420, 0.13, 'lowpass', 0.8);
    this.tone([262, 330, 392, 494, 587, 698][Math.min(5, Math.max(0, n))]!, 0.2, 0.13, 'triangle');
  }

  /** The stamp, then a small phrase that says how it went. */
  grade(points: number, byHeart: boolean): void {
    this.burst(0.13, 300, 0.14, 'lowpass', 0.8);
    this.tone(74, 0.16, 0.36, 'sine', 0, 0.55);
    const notes = points >= 4 ? (byHeart ? [523, 659, 784, 1047, 1319] : [523, 659, 784, 1047]) : points >= 3 ? [440, 554, 659] : points > 0 ? [392, 440] : [262, 247, 196];
    notes.forEach((f, i) => this.tone(f, 0.34, 0.12, 'triangle', 0.12 + i * 0.085));
  }

  bump(): void {
    this.burst(0.16, 460, 0.17, 'lowpass', 0.8);
    this.tone(150, 0.14, 0.2, 'sine', 0, 0.6);
  }

  coffee(): void {
    this.burst(0.5, 3400, 0.05, 'bandpass', 0.7);
    for (const [f, t] of [[988, 0.32], [1319, 0.42]] as const) this.tone(f, 0.5, 0.13, 'sine', t);
  }

  paper(open: boolean): void {
    this.burst(0.13, open ? 3400 : 2500, 0.12, 'bandpass', 0.7);
    this.burst(0.11, open ? 4900 : 1800, 0.09, 'bandpass', 0.7, 0, 0.07);
  }

  pen(): void {
    for (let i = 0; i < 4; i++) this.burst(0.09, 3600 + 500 * (i % 2), 0.045, 'bandpass', 1.4, 0, 0.15 + i * 0.09);
  }

  /** The last page: a chord that opens up with the grade. */
  report(gpa: number): void {
    const chord = gpa >= 3.995 ? [262, 330, 392, 523, 659, 784] : gpa >= 3.65 ? [262, 330, 392, 523] : gpa >= 2 ? [262, 330, 440] : [220, 262, 330];
    chord.forEach((f, i) => this.tone(f, 1.8, 0.1, 'triangle', i * 0.09));
  }
}

/** Many people talking at once, no words: bands of noise that open and close at the pace of syllables. Loops. */
function voices(c: BaseAudioContext): AudioBuffer {
  const rate = 16000;
  const n = rate * 5;
  const buffer = c.createBuffer(1, n, rate);
  const d = buffer.getChannelData(0);
  const fade = rate / 4;
  for (let v = 0; v < 7; v++) {
    const w = (2 * Math.PI * (300 + v * 85)) / rate;
    const a1 = 2 * 0.982 * Math.cos(w);
    const a2 = -0.982 * 0.982;
    let y1 = 0;
    let y2 = 0;
    let gate = 0;
    let target = 0;
    let next = 0;
    for (let i = 0; i < n + fade; i++) {
      if (i >= next) {
        target = Math.random() < 0.68 ? 0.35 + Math.random() * 0.65 : 0;
        next = i + rate * (0.08 + Math.random() * 0.17);
      }
      gate += (target - gate) * 0.004;
      const y = Math.random() * 2 - 1 + a1 * y1 + a2 * y2;
      y2 = y1;
      y1 = y;
      // The end runs over into the start, so the loop has no seam.
      const k = i < fade ? i / fade : i >= n ? 1 - (i - n) / fade : 1;
      d[i % n]! += y * gate * k;
    }
  }
  let sum = 0;
  for (const x of d) sum += x * x;
  const scale = 0.2 / Math.sqrt(sum / n);
  for (let i = 0; i < n; i++) d[i]! *= scale;
  return buffer;
}
