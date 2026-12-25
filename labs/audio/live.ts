/** A scenario played live: the game's engine on the game's audio context, fed by a scripted listener. */
import { WebBank } from '../../src/audio/bank';
import { SoundEngine } from '../../src/audio/engine';
import { gustAt } from '../../src/audio/mix';
import { Mixer } from '../../src/audio/mixer';
import { MoverList } from '../../src/audio/mover-list';
import { output } from '../../src/audio/output';
import type { Places } from '../../src/audio/places';
import { LAYERS, type LayerId, type SoundEvent, emptyFrame } from '../../src/audio/types';
import { Player, type Pose, type Scenario, moveMovers } from './scenarios';

let shared: WebBank | null = null;
export const bank = (): WebBank => (shared ??= new WebBank({ baseUrl: import.meta.env.BASE_URL, sampleRate: output.ctx?.sampleRate ?? 48000, onError: (id, e) => console.error(`${id}: ${e.message}`) }));

/** Resolves once sound runs. Call it from a click. */
export function wake(): Promise<void> {
  output.arm();
  output.wake();
  return new Promise((done) => {
    const stop = output.onRunning(() => {
      setTimeout(() => stop());
      done();
    });
  });
}

export class Live {
  readonly layers = new Set<LayerId>(LAYERS);
  readonly movers = new MoverList();
  readonly frame = emptyFrame();
  hours = 12;
  wind = 0.4;
  trafficFrom = 0;
  scenario: Scenario | null = null;
  pose: Pose | null = null;
  engine: SoundEngine | null = null;
  events: SoundEvent[] = [];
  /** Seconds since the start. */
  time = 0;
  private player: Player | null = null;
  private mixer: Mixer | null = null;
  private meter: AnalyserNode | null = null;
  private readonly samples = new Float32Array(2048);

  constructor(private readonly places: Places) {}

  async start(scenario: Scenario): Promise<void> {
    await wake();
    this.scenario = scenario;
    this.hours = scenario.hours;
    this.time = 0;
    this.movers.clear();
    this.player = new Player(scenario);
    this.build();
  }

  /** Walk (or run) from here to there. The engine keeps playing. */
  async goTo(x: number, z: number, speed: number, jump = false): Promise<void> {
    await wake();
    const from: [number, number] = jump || !this.pose ? [x, z] : [this.pose.x, this.pose.z];
    const yaw = ((this.pose?.yaw ?? 0) * 180) / Math.PI;
    this.scenario = { id: 'free', title: 'Free walk', hours: this.hours, seconds: Infinity, start: from, yaw, legs: [{ to: [x, z], speed }], note: '' };
    this.player = new Player(this.scenario);
    this.movers.clear();
    if (!this.engine) this.build();
  }

  /** A new engine on a mixer of its own, so what still rings from the last one ends with it. */
  build(): void {
    this.silence();
    const ctx = output.ctx!;
    const mixer = new Mixer(ctx, ctx.destination);
    mixer.apply(output.volumes, false, true);
    this.meter = ctx.createAnalyser();
    this.meter.fftSize = 2048;
    mixer.sum.connect(this.meter);
    bank().open();
    this.events = [];
    const s = this.scenario!;
    const only = new Set([...this.layers].filter((l) => !s.only || s.only.includes(l)));
    this.engine = new SoundEngine({ ctx, mixer, bank: bank(), places: this.places, seed: Math.floor(Math.random() * 1e6), only, onlyFixtures: s.fixture, surfaceAt: s.surface ? () => s.surface! : undefined, planeAfter: s.planeAfter, movers: this.movers, log: (e) => this.events.push(e) });
    this.engine.trafficFrom = this.trafficFrom;
    this.mixer = mixer;
  }

  volumes(): void {
    this.mixer?.apply(output.volumes, false);
  }

  private silence(): void {
    const { engine, mixer } = this;
    if (!engine || !mixer) return;
    mixer.apply({ ...output.volumes, master: 0 }, true);
    setTimeout(() => {
      engine.dispose();
      mixer.dispose();
    }, 300);
    this.engine = null;
    this.mixer = null;
  }

  stop(): void {
    this.silence();
    this.scenario = null;
    this.player = null;
    this.movers.clear();
  }

  /** Loudness of the last moment in dB, about what a meter would show. */
  level(): number {
    if (!this.meter || !this.engine) return -Infinity;
    this.meter.getFloatTimeDomainData(this.samples);
    let sum = 0;
    for (const v of this.samples) sum += v * v;
    return 10 * Math.log10(sum / this.samples.length || 1e-12);
  }

  tick(dt: number): void {
    const { engine, player, scenario, frame } = this;
    if (!engine || !player || !scenario || !output.running) return;
    this.time += dt;
    if (this.time > scenario.seconds) {
      this.stop();
      return;
    }
    const p = player.advance(dt);
    this.pose = p;
    const now = output.ctx!.currentTime;
    Object.assign(frame, { x: p.x, z: p.z, vx: p.vx, vz: p.vz, yaw: p.yaw, hours: this.hours });
    frame.wind = scenario.wind ?? gustAt(p.x, p.z, now, this.wind);
    if (scenario.movers) moveMovers(scenario.movers, this.time, this.movers);
    engine.update(dt, frame, p.ride);
    if (this.events.length > 400) this.events = this.events.filter((e) => e.end > now - 1);
  }
}
