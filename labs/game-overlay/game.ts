/**
 * Overlay: find the exact place where an old drawing lies on the real campus.
 *
 *   arrive   the lines lift off the real buildings and settle on the glass
 *   seek     walk, turn, step sideways; the light on the glass leans toward the truth
 *   settle   it fits: the game closes the last bit itself
 *   hold     everything is gold for a breath
 *   past     the lines run out of the glass over the whole campus, and the story of the place draws itself
 *   close    back into the glass, onto the shelf; the next plate arrives
 *   clear    after the last one the glass is empty
 *   etch     stand still and it draws what you see
 *   keep     your own plate, with today's date on it. Walk on and ...
 *   shelve   ... it goes onto the shelf with the others
 *
 * `step` decides, sixty times a second, from the player's state alone. `update` only draws.
 */
import type { GameContext, GameSystem } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import type { Game } from '../../src/app/start';
import type { PlayerCommand, PlayerState } from '../../src/player/state';
import { type Drawing, Latch, type Reading, bestAim, makeDrawing, read, warmth } from './core/align';
import { dailyPlate } from './core/daily';
import { Help } from './core/help';
import { PLATES, type PlateSpec, drawingFor, strokesFor } from './core/plates';
import { DEG, EYE_HEIGHT, type Eye, type Pose, clamp, lerp, smooth, wrapPi } from './core/pose';
import { type Progress, dayNumber, dayOf, fresh, load, packView, save, spoken, unpackView } from './core/progress';
import { type Prism, canSee, prisms } from './core/sight';
import { type CaptureCost, capture } from './view/capture';
import { Album, type Slot } from './view/album';
import { Glass } from './view/glass';
import { Past } from './view/past';
import { Sound } from './view/sound';
import { type Story, tell } from './view/stories';

export type Phase = 'wait' | 'arrive' | 'seek' | 'settle' | 'hold' | 'past' | 'close' | 'clear' | 'etch' | 'keep' | 'shelve';

const TICK = 1 / 60;
const FLY = 2.6; // seconds for the lines to land on the glass
const GLIDE = 0.85;
const HOLD = 0.75;
const OPEN = 2.1;
const SHUT = 1.25;
const NOTES = ['tower', 'street', 'gym', 'car', 'door', 'podium'];

export class Overlay implements GameSystem {
  readonly id = 'overlay';
  phase: Phase = 'wait';
  /** Seconds in this phase. */
  t = 0;
  spec: PlateSpec | null = null;
  drawing: Drawing | null = null;
  story: Story | null = null;
  progress: Progress = fresh();
  readonly glass = new Glass();
  readonly sound = new Sound();
  readonly cost: CaptureCost = { calls: 0, triangles: 0, ms: 0 };
  readonly reading: Reading = { turnRight: 0, turnUp: 0, aim: 0, shape: 0 };
  /** Position error with the head turned as well as possible, radians; and 0..1. */
  shape = 1;
  warm = 0;
  past!: Past;
  /** Set by tests: the clock stands still so a picture shows one exact moment. */
  frozen = false;
  errors: string[] = [];

  private app!: AppContext;
  private album!: Album;
  private game: Game | null = null;
  private readonly latch = new Latch();
  private walls: Prism[] = [];
  private readonly drawings = new Map<string, Drawing>();
  private readonly loading = new Map<string, Promise<Drawing>>();
  private queue: PlateSpec[] = [];
  private day = '';
  private daily: PlateSpec | null = null;
  private clock = 0;
  private rest = 0;
  private stepped = false;
  private readonly helper = new Help();
  private seenAt = 0;
  private caught: Uint8Array = new Uint8Array(0);
  private from: Pose = { x: 0, z: 0, yaw: 0, pitch: 0 };
  private anchor: Pose = { x: 0, z: 0, yaw: 0, pitch: 0 };
  private cue = 0;
  private lifted = 0;
  private there = false;
  private landed = false;
  private readonly lastLook = { yaw: 0, pitch: 0 };
  private turning = 0;
  private still = 0;
  private walked = 0;
  private own: { drawing: Drawing; pose: Pose; code: string } | null = null;
  private etching = false;
  private pace = 1;
  private canRun = true;
  private rooted = false;
  private skip = 0;

  init(ctx: GameContext): void {
    this.app = ctx as AppContext;
    const q = new URLSearchParams(location.search);
    const storage = safeStorage();
    if (q.has('reset')) save(storage, fresh());
    this.progress = load(storage);
    this.day = /^\d{4}-\d\d-\d\d$/.test(q.get('day') ?? '') ? q.get('day')! : dayOf(new Date());
    this.daily = dailyPlate(this.day);
    this.past = new Past(this.app);
    this.album = new Album();
    this.app.scene.add(this.glass.group, this.past.sheet);
    this.walls = prisms(this.app.manifest);

    const start = q.get('plate');
    const asked = PLATES.findIndex((p) => p.id === start);
    if (asked >= 0) this.queue = PLATES.slice(asked);
    else if (start === 'day' && this.daily) this.queue = [this.daily];
    else {
      this.queue = PLATES.filter((p) => !this.progress.found.includes(p.id));
      if (!this.queue.length && this.dayWaits()) this.queue = [this.daily!];
    }
    // A friend's plate. Somebody stood there, so there is somewhere to stand.
    const code = /(?:^#|&)v=([0-9A-Za-z-]+)/.exec(location.hash)?.[1]?.toUpperCase();
    const gift = code ? unpackView(code) : null;
    if (gift && !this.progress.own.includes(code!) && this.app.world.collision.isFree(gift.pose.x, gift.pose.z, 0.3)) {
      this.queue.unshift({ id: `gift-${code}`, year: 9999, pose: gift.pose, patience: 30, scene: 'quiet', story: [`${spoken(gift.day)}. Somebody stood exactly here, and sent you this.`] });
    }

    const wake = () => this.sound.wake();
    window.addEventListener('pointerdown', wake);
    window.addEventListener('keydown', (e) => {
      wake();
      if ((e.code === 'Space' || e.code === 'Enter') && !e.repeat && this.phase === 'past') this.skip++;
    });
    this.shelf();
  }

  // ---------- drawings ----------

  /** The lines of a plate, drawn from the live campus. Cached. */
  prepare(spec: PlateSpec): Promise<Drawing> {
    let p = this.loading.get(spec.id);
    if (!p) {
      const without = (spec.without ?? []).flatMap((id) => this.app.manifest.buildings.filter((b) => b.id === id));
      p = capture(this.app.renderer, this.app.scene, spec.pose, this.app.groundAt, without, 1000, this.cost).then((pic) => {
        const d = drawingFor(spec, pic);
        this.drawings.set(spec.id, d);
        return d;
      });
      p.catch((e: unknown) => {
        this.errors.push(String(e));
        console.error('[overlay] drawing failed:', e);
      });
      this.loading.set(spec.id, p);
    }
    return p;
  }

  // ---------- flow ----------

  private go(phase: Phase): void {
    this.phase = phase;
    this.t = 0;
  }

  private dayWaits(): boolean {
    return this.daily !== null && !this.progress.days.includes(this.day);
  }

  private next(): void {
    const spec = this.queue.shift() ?? null;
    this.spec = spec;
    this.drawing = null;
    this.story = null;
    this.own = null;
    this.still = 0;
    this.shelf();
    if (!spec) {
      this.glass.setDrawing(null);
      this.glass.state.up = 0;
      this.glass.state.alpha = this.glass.state.paneAlpha = 0;
      this.go('clear');
      return;
    }
    this.go('wait');
    void this.prepare(spec).then((d) => {
      if (this.spec !== spec) return;
      this.begin(spec, d);
      this.past.build();
      const after = this.queue[0];
      if (after) void this.prepare(after);
    });
  }

  /** Put a drawing in the player's hand. */
  begin(spec: PlateSpec, d: Drawing): void {
    this.drawing = d;
    this.glass.setDrawing(d, spec.piece, spec.id === 'car' || spec.id.startsWith('day'));
    this.caught = new Uint8Array(d.strokes.length);
    this.latch.reset();
    this.helper.reset();
    this.warm = 0;
    this.sound.setRoot(NOTES.indexOf(spec.id) * 2 + 2);
    if (!spec.solemn) this.sound.lift();
    this.go('arrive');
  }

  private shelf(landed?: string): void {
    const done = this.progress.found;
    const slots: Slot[] = PLATES.map((p) => {
      const has = done.includes(p.id);
      const d = this.drawings.get(p.id);
      return { id: p.id, kind: 'plate', done: has, now: this.spec?.id === p.id && !has, ...(p.solemn ? { solemn: true } : {}), ...(has && d ? { strokes: d.strokes } : has ? { label: String(p.year) } : {}) };
    });
    if (this.daily && done.length >= PLATES.length) {
      const has = this.progress.days.includes(this.day);
      const d = this.drawings.get(this.daily.id);
      const number = (n: number) => String(new Date(n * 86_400_000).getUTCDate());
      slots.push({ id: this.daily.id, kind: 'day', done: has, now: this.spec === this.daily && !has, ...(has && d ? { strokes: d.strokes } : { label: number(dayNumber(this.day)) }) });
      if (has) slots.push({ id: 'tomorrow', kind: 'day', done: false, later: true, label: number(dayNumber(this.day) + 1) });
    }
    for (const code of this.progress.own.slice(-3)) {
      const d = this.drawings.get(`own-${code}`);
      if (d) slots.push({ id: `own-${code}`, kind: 'own', done: true, strokes: d.strokes });
    }
    this.album.show(slots, landed);
  }

  private remember(spec: PlateSpec): void {
    const p = this.progress;
    if (PLATES.some((k) => k.id === spec.id) && !p.found.includes(spec.id)) p.found.push(spec.id);
    if (spec.id === this.daily?.id && !p.days.includes(this.day)) p.days.push(this.day);
    save(safeStorage(), p);
  }

  // ---------- deciding: one fixed tick ----------

  /** Called by the app's own 60 Hz clock. In an app without one, `update` keeps the same beat. */
  step(dt: number): void {
    this.stepped = true;
    if (this.ready() && !this.frozen) this.beat(dt);
  }

  private ready(): boolean {
    if (this.game) return true;
    if (!window.__game || !window.__ready) return false;
    this.game = window.__game;
    this.hold(this.game);
    return true;
  }

  beat(dt: number): void {
    const { controller } = this.game!;
    const s = controller.state;
    this.clock += dt;
    this.t += dt;
    const speed = Math.hypot(s.vx, s.vz);
    const turned = Math.hypot(wrapPi(s.yaw - this.lastLook.yaw), s.pitch - this.lastLook.pitch);
    this.lastLook.yaw = s.yaw;
    this.lastLook.pitch = s.pitch;
    this.turning = lerp(this.turning, turned / dt, 1 - Math.exp(-12 * dt));
    this.pace = 1;
    this.canRun = true;
    this.rooted = false;

    const d = this.drawing;
    const eye = controller.eye();
    if (d && (this.phase === 'arrive' || this.phase === 'seek' || this.phase === 'settle')) {
      read(d, eye, s.yaw, s.pitch, this.reading);
      this.shape = bestAim(d, eye, 4).shape;
      this.warm += (warmth(this.shape, d.tolerance) - this.warm) * (1 - Math.exp(-5 * dt));
      this.checkSight(d, eye);
    }

    switch (this.phase) {
      case 'wait':
        if (!this.spec && controller.input.enabled) this.next();
        break;
      case 'arrive':
        this.arrive(dt);
        break;
      case 'seek':
        this.seek(dt, s, eye, speed);
        break;
      case 'settle':
        this.settle();
        break;
      case 'hold':
        this.linger();
        break;
      case 'past':
        this.tellPast(dt, s);
        break;
      case 'close':
        this.close(dt);
        break;
      case 'shelve': {
        this.putDown(this.t / 0.55);
        if (this.t < 0.7) break;
        const code = this.own!.code;
        if (this.dayWaits()) this.queue = [this.daily!];
        this.next();
        this.shelf(`own-${code}`);
        break;
      }
      default:
        this.clearGlass(dt, s, speed);
    }
  }

  private arrive(dt: number): void {
    const g = this.glass.state;
    g.born = clamp(this.t / 0.7, 0, 1);
    g.alpha = smooth(0, 0.4, this.t);
    g.fly = 1 - clamp((this.t - 0.55) / (FLY - 0.55), 0, 1);
    g.snap = 0;
    g.paneAlpha = smooth(0.5, 1.5, this.t);
    g.up = this.t < 0.1 ? 0.35 : lerp(g.up, 1, 1 - Math.exp(-4 * dt));
    g.solemn = this.spec!.solemn ? 1 : 0;
    g.fog = 1;
    g.warm = this.warm;
    g.glint.strength = 0;
    if (this.t >= FLY) this.go('seek');
  }

  private seek(dt: number, s: PlayerState, eye: Eye, speed: number): void {
    const g = this.glass.state;
    const d = this.drawing!;
    const running = this.game!.controller.command.run && speed > 3;
    g.up += ((running ? 0.3 : 1) - g.up) * (1 - Math.exp(-(running ? 7 : 6) * dt));
    g.fly = g.snap = 0;
    g.born = g.alpha = g.paneAlpha = 1;
    g.warm = this.warm;
    this.pace = lerp(1, 0.5, smooth(0.7, 0.96, this.warm));
    const h = this.helper;
    h.step(dt, this.warm, this.spec!.pose, this.spec!.patience, s);
    g.glint.strength = h.strength;
    g.glint.x = h.x;
    g.glint.y = h.y;
    this.ringing(d, eye, s.yaw, s.pitch);
    const off = (this.reading.shape + Math.min(this.reading.aim, 20 * DEG) * 0.6) / DEG;
    this.sound.drone(off, this.warm * smooth(12 * DEG, 1 * DEG, this.reading.aim), g.up > 0.7);
    // Only what is seen through the glass can fit: running lowers it.
    if (g.up < 0.8) this.latch.reset();
    else if (this.latch.update(dt, this.reading, d.tolerance, speed, this.turning)) {
      this.from = { x: s.x, z: s.z, yaw: s.yaw, pitch: s.pitch };
      this.go('settle');
    }
  }

  private settle(): void {
    this.rooted = true;
    const g = this.glass.state;
    const k = clamp(this.t / GLIDE, 0, 1);
    const e = ease(k);
    g.warm = lerp(this.warm, 1, e);
    g.glint.strength *= 1 - e;
    g.snap = smooth(0.55, 1, k);
    this.sound.drone((1 - e) * 1.2, 1, true);
    if (k < 1) return;
    this.stand(this.spec!.pose);
    this.sound.drone(0, 0, false);
    this.sound.click(this.spec!.solemn === true);
    this.anchor = { ...this.spec!.pose };
    this.go('hold');
  }

  private linger(): void {
    this.rooted = true;
    const spec = this.spec!;
    const g = this.glass.state;
    this.game!.controller.setView(spec.pose.yaw, spec.pose.pitch);
    g.snap = g.warm = 1;
    g.paneAlpha = 1 - 0.65 * smooth(0.1, HOLD, this.t);
    if (this.t < HOLD * (spec.solemn ? 1.6 : 1)) return;
    this.story = tell(spec, this.past, this.app);
    this.past.scene.add(this.story.group);
    this.cue = this.skip = this.lifted = 0;
    this.there = false;
    this.past.grow = -0.1;
    this.sound.bloom(spec.solemn === true);
    this.go('past');
  }

  private tellPast(dt: number, s: PlayerState): void {
    const st = this.story!;
    const spec = this.spec!;
    const g = this.glass.state;
    const last = st.told[st.told.length - 1];
    if (this.skip > 0) {
      // One press moves on to the next thing that happens.
      this.skip = 0;
      const later = st.told.find((l) => l.from > this.t + 0.2);
      this.t = later ? later.from : Math.max(this.t, Number.isFinite(st.length) ? st.length : last!.to);
    }
    const slow = spec.solemn ? 1.5 : 1;
    const k = clamp(this.t / (OPEN * slow), 0, 1);
    this.past.grow = lerp(-0.1, 3.4, k * k * (0.35 + 0.65 * k));
    this.past.setYear(spec.year, clamp((this.t - 0.5) / 2.6, 0, 1));
    if (st.keepOut) [s.x, s.z] = st.keepOut(s.x, s.z);
    st.update(this.t, s);
    while (this.cue < st.cues.length && st.cues[this.cue]!.at <= this.t) this.sound.cue(st.cues[this.cue++]!.cue);
    this.album.say(st.told.find((l) => this.t >= l.from && this.t < l.to)?.text ?? null);
    g.alpha = 1 - smooth(0.5, 1.4, this.t / slow);
    g.paneAlpha = 0.35 * (1 - smooth(0, 0.7, this.t / slow));
    g.snap = 1;
    this.canRun = false;
    this.pace = 0.8;
    if (st.lift) this.lifted += (st.lift(s.x, s.z) - this.lifted) * (1 - Math.exp(-7 * dt));
    if (st.arrived?.(s.x, s.z) && !this.there) {
      this.there = true;
      this.sound.click(true);
    }
    // Most pasts close by themselves. One that waits closes when the player walks away or has long finished reading.
    const away = Math.hypot(s.x - st.center.x, s.z - st.center.z);
    const waited = !Number.isFinite(st.length) && this.t > last!.from + 2.5 && (away > 24 || (away > 5 && this.t > last!.to + 30));
    if (this.t >= st.length || waited) this.shut(s);
  }

  private shut(s: Pose): void {
    this.anchor = { x: s.x, z: s.z, yaw: s.yaw, pitch: s.pitch };
    this.album.say(null);
    this.sound.close();
    this.landed = false;
    this.remember(this.spec!);
    this.go('close');
  }

  private close(dt: number): void {
    const g = this.glass.state;
    const k = clamp(this.t / SHUT, 0, 1);
    this.past.grow = lerp(3.4, -0.4, 1 - Math.pow(1 - k, 2.2));
    this.past.setYear(this.spec!.year, 1);
    g.up = 1;
    g.snap = 0;
    g.warm = 1;
    g.alpha = smooth(0.55, 1, k);
    g.paneAlpha = smooth(0.45, 0.9, k);
    this.lifted *= Math.exp(-6 * dt);
    if (this.t > SHUT + 0.35) this.putDown((this.t - SHUT - 0.35) / 0.55);
    if (this.t > SHUT + 0.95 && !this.landed) {
      this.landed = true;
      this.past.rest();
      this.clean();
      this.shelf(this.spec!.id);
    }
    if (this.t > SHUT + 1.7) this.next();
  }

  /** From the eye down onto the shelf, `k` 0..1. */
  private putDown(k: number): void {
    const g = this.glass.state;
    const q = clamp(k, 0, 1);
    g.up = 1 - q;
    g.alpha = g.paneAlpha = 1 - smooth(0.4, 1, q);
  }

  /** The empty glass: stand still and it draws what you see. */
  private clearGlass(dt: number, s: PlayerState, speed: number): void {
    const g = this.glass.state;
    const moving = speed > 0.25 || this.turning > 8 * DEG;
    this.still = moving ? 0 : this.still + dt;
    g.solemn = g.fly = g.snap = 0;
    g.fog = 0.25;
    g.glint.strength = 0;

    if (this.phase === 'clear') {
      const running = this.game!.controller.command.run && speed > 3;
      g.warm = 0.6;
      g.up += ((running ? 0.3 : 1) - g.up) * (1 - Math.exp(-3.5 * dt));
      g.paneAlpha += (1 - g.paneAlpha) * (1 - Math.exp(-2.5 * dt));
      g.alpha = 0;
      if (this.still > 1.2 && this.t > 2.4 && !this.etching) void this.draw(s);
      else if (this.t > 40 && this.dayWaits()) {
        this.queue = [this.daily!];
        this.next();
      }
      return;
    }

    if (this.phase === 'etch') {
      const k = clamp(this.t / 2.8, 0, 1);
      g.born = k;
      g.alpha = g.up = 1;
      if (moving) {
        // Not this one, then.
        this.glass.setDrawing(null);
        this.own = null;
        this.go('clear');
        this.t = 1.2;
        return;
      }
      if (Math.floor(this.t / 0.22) !== Math.floor((this.t - dt) / 0.22)) this.sound.etch();
      if (k < 1) return;
      const { code, drawing } = this.own!;
      this.sound.setRoot(7);
      this.sound.click(false);
      this.drawings.set(`own-${code}`, drawing);
      if (!this.progress.own.includes(code)) this.progress.own.push(code);
      save(safeStorage(), this.progress);
      history.replaceState(null, '', `${location.pathname}${location.search}#v=${code}`);
      this.walked = 0;
      this.go('keep');
      return;
    }

    // keep: gold while the view still fits, and today's date under it.
    g.warm = 1;
    g.alpha = g.up = 1;
    this.album.say(this.t < 4.6 ? `${spoken(this.day)}. You stood here.` : 'The link in the address bar is this plate. Whoever opens it has to find this place.', true);
    if (speed > 0.6) this.walked += dt;
    if (this.walked < 0.7) return;
    this.album.say(null);
    this.go('shelve');
  }

  private async draw(s: PlayerState): Promise<void> {
    this.etching = true;
    try {
      const code = packView({ pose: s, day: this.day });
      const { pose } = unpackView(code)!;
      const pic = await capture(this.app.renderer, this.app.scene, pose, this.app.groundAt, [], 1000);
      const strokes = strokesFor({}, pic);
      if (this.phase !== 'clear' || this.still < 1 || strokes.length < 6) return;
      this.own = { drawing: makeDrawing(pose, pic.eye, strokes), pose, code };
      this.glass.setDrawing(this.own.drawing);
      this.sound.etch();
      this.go('etch');
    } catch (e) {
      this.errors.push(String(e));
    } finally {
      this.etching = false;
    }
  }

  private stand(p: Pose): void {
    const c = this.game!.controller;
    c.teleport(p.x, p.z);
    c.setView(p.yaw, p.pitch);
  }

  /** The player's wishes pass through here, so the game can slow a step near the spot without touching the player code. */
  private hold(game: Game): void {
    const input = game.controller.input;
    const poll = input.poll.bind(input);
    input.poll = (dt: number): PlayerCommand => {
      const c = poll(dt);
      if (this.rooted) {
        c.moveX = c.moveZ = 0;
        c.run = c.jump = false;
        return c;
      }
      if (!this.canRun) c.run = false;
      if (!c.run) {
        c.moveX *= this.pace;
        c.moveZ *= this.pace;
      }
      if (this.phase === 'past') c.jump = false;
      return c;
    };
  }

  /** Forget the story that was told. */
  clean(): void {
    if (!this.story) return;
    this.past.scene.remove(this.story.group);
    this.story.group.traverse((o) => {
      const m = o as unknown as { geometry?: { dispose(): void }; material?: { dispose(): void } };
      m.geometry?.dispose();
      m.material?.dispose();
    });
    this.past.setYear(9999, 0);
    this.story = null;
  }

  /** A few sight lines per tick: a line must not glow for an edge that is behind a building. */
  private checkSight(d: Drawing, eye: Eye): void {
    const n = d.strokes.length;
    for (let k = 0; k < Math.min(5, n); k++) {
      const i = this.seenAt++ % n;
      const s = d.strokes[i]!;
      const m = s.p.length / 3;
      let hits = 0;
      let all = 0;
      for (const j of m > 2 ? [0, Math.floor(m / 2), m - 1] : [0, 1]) {
        // Look a little inside the ends: corners often touch the next building.
        const o = j === m - 1 ? j - 1 : j;
        const w = j === m - 1 ? 0.85 : 0.15;
        const at = (c: number) => s.p[o * 3 + c]! + (s.p[o * 3 + 3 + c]! - s.p[o * 3 + c]!) * w;
        all++;
        if (canSee(this.walls, eye, at(0), at(1), at(2), 1.2)) hits++;
      }
      this.glass.seen[i] = hits / all;
    }
  }

  /** Every line that falls into place rings once. */
  private ringing(d: Drawing, eye: Eye, yaw: number, pitch: number): void {
    if (this.glass.state.up < 0.9) return;
    const sy = Math.sin(yaw);
    const cy = Math.cos(yaw);
    const sp = Math.sin(pitch);
    const cp = Math.cos(pitch);
    d.strokes.forEach((s, i) => {
      const m = Math.max(0, Math.floor(s.p.length / 6) - 1);
      const x = (s.p[m * 3]! + s.p[m * 3 + 3]!) / 2 - eye.x;
      const y = (s.p[m * 3 + 1]! + s.p[m * 3 + 4]!) / 2 - eye.y;
      const z = (s.p[m * 3 + 2]! + s.p[m * 3 + 5]!) / 2 - eye.z;
      const fwd = x * sy * cp + y * sp - z * cy * cp;
      if (fwd <= 0) return;
      const a = (x * cy + z * sy) / fwd - (s.uv[m * 2]! + s.uv[m * 2 + 2]!) / 2;
      const b = (-x * sy * sp + y * cp + z * cy * sp) / fwd - (s.uv[m * 2 + 1]! + s.uv[m * 2 + 3]!) / 2;
      const err = Math.hypot(a, b);
      if (err > 1.1 * DEG) this.caught[i] = 0;
      else if (err < 0.4 * DEG && !this.caught[i] && this.glass.seen[i]! > 0.4) {
        this.caught[i] = 1;
        if (!this.spec!.solemn) this.sound.ring(clamp((s.uv[1]! / 0.364 + 1) / 2, 0, 1));
      }
    });
  }

  // ---------- drawing ----------

  update(dt: number): void {
    if (!this.ready()) return;
    if (!this.stepped && !this.frozen) {
      for (this.rest = Math.min(this.rest + dt, 0.2); this.rest >= TICK; this.rest -= TICK) this.beat(TICK);
    }
    const cam = this.app.camera;
    const s = this.game!.controller.state;
    this.fitView();
    let look: { yaw: number; pitch: number } = s;
    if (this.phase === 'settle') look = this.glide(ease(clamp((this.t + (this.stepped ? this.app.clock.alpha * TICK : this.rest)) / GLIDE, 0, 1)));
    else if (this.phase === 'hold') look = this.glide(1);
    else if (this.lifted > 0.001) {
      cam.position.y += this.lifted;
      cam.updateMatrixWorld();
    }
    if (this.phase === 'past' || this.phase === 'close') this.past.render(this.app.renderer, cam, this.anchor, this.spec!.solemn ? 1 : 0, this.clock);
    this.glass.update(this.frozen ? 0 : dt, cam, this.app.renderer.domElement, look, this.rooted ? 0 : Math.hypot(s.vx, s.vz), this.clock);
  }

  /** The camera on its way from where it fitted to where the picture was taken. */
  private glide(e: number): { yaw: number; pitch: number } {
    const to = this.spec!.pose;
    const x = lerp(this.from.x, to.x, e);
    const z = lerp(this.from.z, to.z, e);
    const yaw = this.from.yaw + wrapPi(to.yaw - this.from.yaw) * e;
    const pitch = lerp(this.from.pitch, to.pitch, e);
    const cam = this.app.camera;
    cam.position.set(x, this.app.groundAt(x, z) + EYE_HEIGHT, z);
    cam.rotation.set(pitch, -yaw, 0);
    cam.updateMatrixWorld();
    return { yaw, pitch };
  }

  /** Portrait phones see a slimmer slice of the world; open the lens until most of the plate fits. */
  private fitView(): void {
    const cam = this.app.camera;
    const want = cam.aspect < 0.95 ? Math.min(88, (2 * Math.atan(0.56 / cam.aspect) * 180) / Math.PI) : 65;
    if (Math.abs(cam.fov - want) > 0.01) {
      cam.fov = want;
      cam.updateProjectionMatrix();
    }
  }

  dispose(): void {
    this.glass.dispose();
    this.past.rest();
  }
}

const ease = (k: number): number => k * k * (3 - 2 * k);

function safeStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}
