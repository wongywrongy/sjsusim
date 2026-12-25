/**
 * Everything you hear is made here, with a few oscillators and filtered noise. No files.
 *
 *   each new lamp   a plucked note; an unbroken chain climbs the scale
 *   a close pass    a shimmer on top
 *   a waking block  a soft chord; when all are awake, a wide one that stays
 *   the light       a low heartbeat as it runs out, a falling sigh when it dies
 *   the wheels      a low rumble and a thin hiss that follow speed, rougher on grass
 *
 * The notes are the reward, so the noise stays out of their band (200 to 2500 Hz) and well under them.
 */
const SCALE = [0, 2, 4, 7, 9]; // major pentatonic
const ROOT = 146.83; // D3
const LEVEL = 0.7;
const note = (step: number) => ROOT * Math.pow(2, (SCALE[((step % 5) + 5) % 5]! + 12 * Math.floor(step / 5)) / 12);

export class Sound {
  private ac: AudioContext | null = null;
  private out!: GainNode;
  private echo!: GainNode;
  private wheels!: { gain: GainNode; filter: BiquadFilterNode };
  private wind!: { gain: GainNode; filter: BiquadFilterNode };
  private pad: { gain: GainNode; stop(): void } | null = null;
  private beatAt = 0;
  private off = false;

  get muted(): boolean {
    return this.off;
  }
  /** Turns down the master, so held chords and wheel noise stop as well. */
  set muted(v: boolean) {
    this.off = v;
    if (this.ac) this.out.gain.setTargetAtTime(v ? 0 : LEVEL, this.ac.currentTime, 0.03);
  }

  /** Needs a click or a key first; browsers insist. */
  wake(): void {
    if (this.ac) return void this.ac.resume();
    const ac = new AudioContext();
    this.ac = ac;
    this.out = new GainNode(ac, { gain: this.off ? 0 : LEVEL });
    // The game stands still in a hidden tab, so its sound does too.
    document.addEventListener('visibilitychange', () => void (document.hidden ? ac.suspend() : ac.resume()));
    const press = new DynamicsCompressorNode(ac, { threshold: -14, ratio: 4 });
    this.out.connect(press).connect(ac.destination);
    // A cheap courtyard: one filtered echo feeding itself.
    this.echo = new GainNode(ac, { gain: 0.32 });
    const delay = new DelayNode(ac, { delayTime: 0.29, maxDelayTime: 1 });
    const back = new GainNode(ac, { gain: 0.42 });
    const soft = new BiquadFilterNode(ac, { type: 'lowpass', frequency: 1900 });
    this.echo.connect(delay).connect(soft).connect(back).connect(delay);
    soft.connect(this.out);

    const noise = ac.createBuffer(1, ac.sampleRate * 5, ac.sampleRate);
    const d = noise.getChannelData(0);
    let low = 0;
    for (let i = 0; i < d.length; i++) {
      low = low * 0.92 + (Math.random() * 2 - 1) * 0.08;
      d[i] = low * 5;
    }
    const layer = (type: BiquadFilterType, frequency: number, q: number) => {
      const src = new AudioBufferSourceNode(ac, { buffer: noise, loop: true });
      const filter = new BiquadFilterNode(ac, { type, frequency, Q: q });
      const gain = new GainNode(ac, { gain: 0 });
      src.connect(filter).connect(gain).connect(this.out);
      src.start();
      return { gain, filter };
    };
    this.wheels = layer('bandpass', 140, 0.9);
    this.wind = layer('highpass', 3600, 0.5);
  }

  private tone(freq: number, at: number, length: number, level: number, type: OscillatorType = 'sine', attack = 0.004): void {
    const ac = this.ac!;
    const o = new OscillatorNode(ac, { type, frequency: freq });
    const g = new GainNode(ac, { gain: 0 });
    g.gain.setValueAtTime(0, at);
    g.gain.linearRampToValueAtTime(level, at + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, at + length);
    o.connect(g);
    g.connect(this.out);
    g.connect(this.echo);
    o.start(at);
    o.stop(at + length + 0.05);
  }

  private get on(): boolean {
    return this.ac !== null && !this.off && this.ac.state === 'running';
  }

  lamp(chain: number): void {
    if (!this.on) return;
    const t = this.ac!.currentTime;
    // Climb for ten lamps, then weave up and down near the top.
    const step = chain <= 11 ? chain + 1 : 9 + [0, 1, 3, 2, 4, 3, 1, 2][chain % 8]!;
    const f = note(step);
    this.tone(f, t, 1.2, 0.26, 'triangle');
    this.tone(f * 2, t, 0.8, 0.09);
    this.tone(f * 3.01, t, 0.25, 0.05);
  }
  close(chain: number): void {
    if (!this.on) return;
    const t = this.ac!.currentTime;
    this.tone(note(chain % 5 + 12), t + 0.06, 0.5, 0.075);
    this.tone(note(chain % 5 + 14), t + 0.13, 0.9, 0.085);
  }
  wakeBlock(joined: number): void {
    if (!this.on) return;
    const t = this.ac!.currentTime;
    [0, 2, 4].forEach((k, i) => this.tone(note(joined % 5 + k) * (i ? 1 : 0.5), t + i * 0.06, 2.8, 0.15, i ? 'sine' : 'triangle', 0.1));
  }
  call(): void {
    if (!this.on) return;
    const ac = this.ac!;
    const g = new GainNode(ac, { gain: 0 });
    g.gain.linearRampToValueAtTime(0.1, ac.currentTime + 2.5);
    g.connect(this.out);
    const os = [0, 3, 5, 7, 9].map((s, i) => {
      const o = new OscillatorNode(ac, { type: i % 2 ? 'sine' : 'triangle', frequency: note(s), detune: (i - 2) * 4 });
      const own = new GainNode(ac, { gain: i ? 0.5 : 0.9 });
      o.connect(own).connect(g);
      o.start();
      return o;
    });
    this.pad = { gain: g, stop: () => os.forEach((o) => o.stop(ac.currentTime + 4)) };
  }
  finish(): void {
    if (!this.on) return;
    const t = this.ac!.currentTime;
    [0, 2, 4, 5, 7, 9, 10, 12].forEach((s, i) => this.tone(note(s), t + i * 0.13, 4.5, 0.17, 'triangle', 0.01));
    this.release(9);
  }
  /** Let the held chord go. */
  release(after = 0): void {
    if (!this.pad || !this.ac) return;
    const t = this.ac.currentTime + after;
    this.pad.gain.gain.setTargetAtTime(0, t, 1.2);
    const p = this.pad;
    setTimeout(() => p.stop(), after * 1000 + 4000);
    this.pad = null;
  }
  out_(): void {
    if (!this.on) return;
    const ac = this.ac!;
    const t = ac.currentTime;
    const o = new OscillatorNode(ac, { type: 'triangle', frequency: 330 });
    const g = new GainNode(ac, { gain: 0.22 });
    o.frequency.exponentialRampToValueAtTime(70, t + 1.1);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 1.2);
    o.connect(g).connect(this.out);
    g.connect(this.echo);
    o.start();
    o.stop(t + 1.3);
  }
  relight(): void {
    if (!this.on) return;
    const t = this.ac!.currentTime;
    this.tone(note(2), t, 1, 0.2, 'triangle');
    this.tone(note(4), t + 0.09, 1.2, 0.18, 'triangle');
  }
  bump(force: number): void {
    if (!this.on) return;
    this.tone(62, this.ac!.currentTime, 0.18, Math.min(0.4, force * 0.03), 'square');
  }

  frame(speed: number, lawn: boolean, light: number, slide: number, moving: boolean): void {
    if (!this.on) return;
    const t = this.ac!.currentTime;
    const v = moving ? Math.min(1, speed / 13) : 0;
    this.wheels.gain.gain.setTargetAtTime(v * (lawn ? 0.17 : 0.1) + slide * 0.14, t, 0.06);
    this.wheels.filter.frequency.setTargetAtTime((lawn ? 90 : 95 + speed * 6) + slide * 900, t, 0.06);
    this.wind.gain.gain.setTargetAtTime(v * v * 0.06, t, 0.2);
    // Heartbeat: quicker and louder as the light goes.
    if (moving && light > 0 && light < 0.36 && t > this.beatAt) {
      const low = 1 - light / 0.36;
      // With an overtone each, or small speakers would play nothing.
      this.tone(66, t, 0.17, 0.2 + 0.24 * low, 'triangle');
      this.tone(132, t, 0.12, 0.07 + 0.1 * low, 'triangle');
      this.tone(58, t + 0.14, 0.19, 0.13 + 0.17 * low, 'triangle');
      this.tone(116, t + 0.14, 0.12, 0.05 + 0.07 * low, 'triangle');
      this.beatAt = t + 0.78 - 0.34 * low;
    }
  }
}
