/**
 * Passing Period as a game system: rules (round.ts) + the player's body + scene, paper and sound.
 * main.ts adds it to the normal app; nothing in src/ knows about it.
 */
import type { AreaFeature, DoorLink, GameContext, GameSystem, PathFeature, WalkGraph, XZ } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import type { PlayerController } from '../../src/player/controller';
import { registerMode, stepPlayer, walk } from '../../src/player/sim';
import { FIXED_DT, wrapAngle } from '../../src/player/state';
import { Bot, type BotKind } from './bots';
import { type Campus, resolveCampus } from './campus';
import { CampusMap } from './campusmap';
import { Crowd, crowdRoutes } from './crowd';
import { type Day, RULES, dateLabel, daySchedule, seeded, shiftKey, timeLabel } from './day';
import { Hud } from './hud';
import { Nav, PathGraph } from './nav';
import { type Report, Round, type RoundEvent, beats, reportOf } from './round';
import { type Dressing, People, buildDressing, drawCrowd, drawGhost } from './scene';
import { Sound } from './sound';

const DEG = Math.PI / 180;

/**
 * What the game does to the player's body. The shell's walk stays the walk; this only decides how fast its time runs
 * (coffee, bumping into people), keeps you running once Shift was tapped, and holds you still while you sit in class.
 */
const body = { hold: false, pace: 1, latch: false, running: false };
registerMode({
  id: 'walk',
  enter: (s, world) => walk.enter?.(s, world),
  step(s, cmd, world, dt) {
    if (body.hold) {
      s.yaw = cmd.yaw;
      s.pitch = cmd.pitch;
      s.vx = s.vz = 0;
      return;
    }
    if (cmd.moveZ < 0.3) body.latch = false;
    else if (cmd.run) body.latch = true;
    body.running = cmd.run || body.latch;
    walk.step(s, body.running === cmd.run ? cmd : { ...cmd, run: true }, world, dt * body.pace);
  },
});

// ---------- what is remembered between visits ----------

interface SavedDay {
  first: Report;
  best: Report;
  trails: XZ[][];
}
interface Saved {
  streak: number;
  longest: number;
  days: Record<string, SavedDay>;
}
const STORE = 'passing-period:1';

function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(STORE) ?? '') as Saved;
    if (typeof s.streak === 'number' && s.days) return s;
  } catch {
    /* first visit, or storage is blocked */
  }
  return { streak: 0, longest: 0, days: {} };
}

function save(s: Saved): void {
  // Trails are the big part: keep the ghosts of the last few days only.
  const keys = Object.keys(s.days).sort();
  for (const k of keys.slice(0, -7)) s.days[k]!.trails = [];
  try {
    localStorage.setItem(STORE, JSON.stringify(s));
  } catch {
    /* full or blocked: the game works without */
  }
}

export class PassingPeriod implements GameSystem {
  readonly id = 'passing-period';
  readonly sound = new Sound();
  round!: Round;
  campus!: Campus;
  nav!: Nav;
  graph!: PathGraph;
  crowd!: Crowd;
  hud!: Hud;
  /** Scripts can stop the day from starting by itself. */
  hold = new URLSearchParams(location.search).has('hold');

  private app!: AppContext;
  private map!: CampusMap;
  private dressing!: Dressing;
  private people!: People;
  private ghost!: People;
  private controller: PlayerController | null = null;
  private saved = load();
  private touch = matchMedia('(pointer: coarse)').matches;
  private mapUp = false;
  private mapAt = 0;
  private bumpFor = 0;
  private shake = 0;
  private stepLeft = 0;
  private bob = 0;
  private fov = 0;
  private legTime = 0;
  private knowsMap = false;
  private adviser: Bot | null = null;

  constructor(public day: Day) {}

  async init(ctx: GameContext): Promise<void> {
    const app = (this.app = ctx as AppContext);
    const { collision } = app.world;
    const [doors, walk, paths, areas] = await Promise.all([
      app.assets.json<DoorLink[]>('data/nav/doors.json'),
      app.assets.json<WalkGraph>('data/nav/walk.json'),
      app.assets.has('data/paths.json') ? app.assets.json<PathFeature[]>('data/paths.json') : [],
      app.assets.has('data/areas.json') ? app.assets.json<AreaFeature[]>('data/areas.json') : [],
    ]);
    this.campus = resolveCampus(ctx.manifest, collision, doors);
    for (const p of this.campus.problems) console.warn(`[passing-period] ${p}`);
    this.nav = new Nav(collision);
    this.graph = new PathGraph(walk, this.nav);
    const size = { low: 70, medium: 130, high: 170 }[ctx.quality];
    this.crowd = new Crowd(size, app.query, crowdRoutes(this.campus, this.graph, seeded('everyone else'), 260));
    this.map = new CampusMap(ctx.manifest, this.campus, paths, areas, ctx.quality === 'low' ? 1.4 : 2);
    const low = ctx.quality === 'low';
    this.dressing = buildDressing(this.campus, collision, ctx.groundAt, app.settings.anisotropy, low);
    ctx.scene.add(this.dressing.group);
    // A phone draws the nearest eighteen, without shadows: that is what the game's share of the budget holds.
    this.people = new People(ctx.scene, low ? 18 : size, ctx.groundAt, low ? 'plain' : 'shadows');
    this.ghost = new People(ctx.scene, 1, ctx.groundAt, 'ghost');
    this.fov = ctx.camera.fov;
    body.hold = true;
    this.deal(this.day);
    this.listen();
  }

  /** Lay out a day: fresh paper, fresh round, the player where the day begins. */
  deal(day: Day): void {
    this.hud?.dispose();
    this.day = day;
    this.round = new Round(day, this.campus, this.nav);
    this.hud = new Hud(
      day,
      this.map,
      {
        toggleMap: () => this.setMap(!this.mapUp),
        skip: () => this.round.skip(),
        retake: () => this.restart(this.day),
        otherDay: () => this.restart(daySchedule(shiftKey(this.day.key, -1)), true),
        copy: () => this.copyResult(),
      },
      this.touch,
    );
    dressStart(this.hud);
    this.crowd.clear();
    this.placeAtArrival();
    this.setSun();
  }

  /** Play a day (again) from the report card. */
  restart(day: Day, showSheet = false): void {
    this.deal(day);
    const input = this.controller?.input;
    if (!input) return;
    const start = document.getElementById('start');
    if (showSheet && start && !navigator.webdriver) {
      input.enabled = false;
      document.getElementById('start-action')!.textContent = this.touch ? 'Tap to walk' : 'Click to walk';
      start.hidden = false;
      return;
    }
    input.enabled = true;
    if (!this.touch) input.requestLock();
  }

  /** For scripts: a simulated player presses the buttons from now on (null gives them back). */
  autopilot(kind: BotKind | null): void {
    const input = this.controller!.input;
    if (!kind) {
      delete (input as Partial<typeof input>).poll;
      return;
    }
    const bot = new Bot(kind, this.round, this.campus, this.nav, this.graph);
    input.poll = (dt: number) => {
      const cmd = bot.command(this.controller!.state, Math.max(dt, 1 / 240));
      input.setView(cmd.yaw, cmd.pitch);
      return cmd;
    };
  }

  /** For scripts that press real keys: which way a simulated player would turn now (radians, right is positive). */
  advise(kind: BotKind): { turn: number; go: boolean } {
    if (this.adviser?.kind !== kind || this.adviser.round !== this.round) this.adviser = new Bot(kind, this.round, this.campus, this.nav, this.graph);
    const s = this.controller!.state;
    const cmd = this.adviser.command(s, 1 / 30);
    return { turn: wrapAngle(cmd.yaw - s.yaw), go: cmd.moveZ > 0.5 };
  }

  /**
   * For scripts: let a simulated player play on, without drawing, until `done` says so. Five classes take well under a
   * second, so a screenshot of the last leg doesn't need five minutes. Uses the same rules, body and walls as playing.
   */
  playUntil(kind: BotKind, done: (round: Round) => boolean): boolean {
    if (!this.controller) this.takeControl();
    const { controller, round } = this;
    const s = controller!.state;
    if (round.phase === 'ready') this.handle(round.begin());
    const bot = new Bot(kind, round, this.campus, this.nav, this.graph);
    for (let tick = 0; tick < 60 * 700 && round.phase !== 'over' && !done(round); tick++) {
      const cmd = bot.command(s, FIXED_DT);
      body.pace = round.pace(cmd.run);
      stepPlayer(s, cmd, this.app.world, FIXED_DT);
      if (round.phase === 'walk') this.crowd.step(FIXED_DT, s.x, s.z, 0, 0);
      this.handle(round.step(FIXED_DT, s, cmd.run));
    }
    controller!.teleport(s.x, s.z);
    controller!.setView(s.yaw, 0);
    return done(round);
  }

  update(dt: number, ctx: GameContext): void {
    if (!this.controller) this.takeControl();
    this.draw(dt, ctx);
  }

  /** One tick of 1/60 s, right after the player's: everything that moves or decides. */
  step(dt: number): void {
    if (!this.controller) this.takeControl();
    const { round, controller } = this;
    const input = controller!.input;
    const s = controller!.state;
    if (round.phase === 'ready') {
      if (!input.enabled || this.hold) return;
      this.handle(round.begin());
      return;
    }
    if (!input.enabled && round.phase !== 'over') return; // paused

    this.bumpFor = Math.max(0, this.bumpFor - dt);
    body.pace = round.pace(body.running) * (this.bumpFor > 0 ? RULES.bump.pace : 1);
    this.handle(round.step(dt, s, body.running || controller!.command.run));
    this.setSun();
    if (round.phase !== 'walk') return;

    this.legTime += dt;
    const hit = this.crowd.step(dt, s.x, s.z, s.vx, s.vz);
    if (hit) {
      this.bumpFor = RULES.bump.seconds;
      this.shake = 1;
      this.sound.bump();
    }
    const speed = Math.hypot(s.vx, s.vz) * body.pace;
    if (s.grounded && speed > 0.6) {
      this.stepLeft -= speed * dt;
      this.bob += (speed * dt) / (body.running ? 2.35 : 1.45);
      if (this.stepLeft <= 0) {
        this.stepLeft = body.running ? 1.18 : 0.74;
        this.sound.step(body.running);
      }
    }
    // Nobody has turned the sheet over yet: its corner lifts in the wind.
    const lost = !this.knowsMap && !this.mapUp && this.legTime > (round.leg === 0 ? 16 : 5) && this.legTime % 14 < 3.3;
    this.hud.root.classList.toggle('pp-hint', lost);
  }

  private handle(events: RoundEvent[]): void {
    const { hud, sound, round } = this;
    for (const e of events) {
      switch (e.type) {
        case 'leave': {
          body.hold = false;
          this.legTime = 0;
          if (e.door) {
            this.controller!.teleport(e.door.outX, e.door.outZ);
            this.controller!.setView(Math.atan2(e.door.nx, -e.door.nz), 0);
            sound.bell(1);
            hud.stepOut(round.day.classes[e.leg - 1]!.start);
          }
          hud.setPhase('walk');
          hud.setLeg(e.leg);
          sound.pen();
          this.crowd.begin(round.shortest().line, e.door, seeded(`crowd ${round.day.key} ${e.leg}`));
          break;
        }
        case 'minute':
          sound.minute(e.left);
          break;
        case 'bell':
          sound.bell(3);
          break;
        case 'wrong': {
          sound.wrong();
          hud.showPlate(e.building.name, e.building.code);
          const s = this.controller!.state;
          s.vx = e.door.nx * 4;
          s.vz = e.door.nz * 4;
          body.latch = false;
          break;
        }
        case 'enter':
          body.hold = true;
          sound.door();
          hud.setPhase('stairs');
          hud.showStairs(1, round.row.floor, `${round.row.code} ${round.row.room}`);
          break;
        case 'floor':
          sound.floor(e.floor);
          hud.showStairs(e.floor, round.row.floor, `${round.row.code} ${round.row.room}`);
          break;
        case 'ordering':
          sound.paper(true);
          break;
        case 'coffee':
          sound.coffee();
          break;
        case 'seat': {
          body.hold = true;
          const r = e.result;
          this.saved.streak = r.spare >= 0 ? this.saved.streak + 1 : 0;
          this.saved.longest = Math.max(this.saved.longest, this.saved.streak);
          save(this.saved);
          this.mapUp = false;
          hud.seat(round.leg, r, this.saved.streak);
          hud.setPhase('class');
          this.crowd.clear();
          sound.grade(r.points, r.byHeart);
          break;
        }
        case 'over':
          this.finish();
          break;
      }
    }
  }

  private finish(): void {
    const { round, saved, day } = this;
    const report = reportOf(round.results);
    const known = saved.days[day.key];
    const trails = round.results.map((r) => r.trail);
    this.hud.setPhase('over');
    this.hud.showReport(round.results, report, known?.best ?? null, saved.streak, this.teaser(), !known);
    if (!known) saved.days[day.key] = { first: report, best: report, trails };
    else if (beats(report, known.best)) Object.assign(known, { best: report, trails });
    save(saved);
    this.sound.report(report.gpa);
    const input = this.controller!.input;
    input.enabled = false;
    input.exitLock();
  }

  /** The first line of tomorrow's schedule: a building to look up on the way home. */
  private teaser(): string {
    const c = daySchedule(shiftKey(this.day.key, 1)).classes[0]!;
    return `${timeLabel(c.start)} ${c.code} ${c.room}`;
  }

  private async copyResult(): Promise<boolean> {
    const r = reportOf(this.round.results);
    const text = [
      `Passing Period, ${dateLabel(this.day.key)}`,
      this.round.results.map((l) => l.letter).join(' '),
      `GPA ${r.gpa.toFixed(2)}, ${r.spare} min to spare, ${r.byHeart} of 5 without the map`,
    ].join('\n');
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      return false;
    }
  }

  // ---------- drawing ----------

  private draw(dt: number, ctx: GameContext): void {
    const { round, hud, controller } = this;
    const s = controller!.state;
    const walking = round.phase === 'walk';
    hud.setClock(round.clock, round.left);
    hud.setCup(round.phase === 'over' ? 0 : round.coffee / RULES.coffee.lasts, round.order);
    const late = walking || round.phase === 'stairs';
    const beat = 0.75 + 0.25 * Math.sin(performance.now() / 105);
    hud.setDread(!late ? 0 : round.left <= 0 ? 0.85 : round.left < 3 ? (1 - round.left / 3) * 0.75 * beat : 0);

    const speed = walking ? Math.hypot(s.vx, s.vz) * body.pace : 0;
    this.sound.ambience(walking ? this.crowd.countNear(s.x, s.z, 16) : 0, speed, !walking || !controller!.input.enabled);

    // Running opens the view and rocks the head; coffee more so.
    const camera = ctx.camera;
    const want = 65 + Math.max(0, speed - 3) * 2.1;
    this.fov += (want - this.fov) * (1 - Math.exp(-7 * dt));
    if (Math.abs(camera.fov - this.fov) > 0.02) {
      camera.fov = this.fov;
      camera.updateProjectionMatrix();
    }
    this.shake = Math.max(0, this.shake - dt * 2.6);
    const amount = Math.min(1, speed / 6) * (s.grounded ? 1 : 0);
    const phase = this.bob * Math.PI * 2;
    camera.position.y += Math.abs(Math.sin(phase)) * 0.055 * amount - 0.02 * amount - this.shake * 0.09;
    camera.rotation.z = Math.sin(phase) * 0.0055 * amount + Math.sin(performance.now() / 24) * 0.03 * this.shake;
    camera.updateMatrixWorld();
    this.dressing.near(camera.position.x, camera.position.z);

    if (round.phase === 'ready') {
      this.people.warmUp(s.x, s.z);
      this.ghost.warmUp(s.x, s.z);
      return;
    }
    const { alpha } = this.app.clock;
    drawCrowd(this.people, this.crowd, camera, alpha);
    const trail = walking ? (this.saved.days[this.day.key]?.trails[round.leg] ?? null) : null;
    drawGhost(this.ghost, trail, round.seconds + alpha * FIXED_DT);
  }

  /** Clock time to sun: a short late-fall day, so the last class is in golden light. */
  private setSun(): void {
    const h = this.round.clock / 60;
    this.app.setTime(8 + ((h - 8.75) * 8.7) / 6.5);
  }

  private setMap(up: boolean): void {
    if (up && this.round.phase !== 'walk') return;
    if (up === this.mapUp) return;
    this.mapUp = up;
    if (up) {
      this.knowsMap = true;
      this.round.useMap();
    }
    this.sound.paper(up);
    this.hud.showMap(up);
  }

  // ---------- wiring ----------

  /** The shell's game handle exists from the first frame on, not during init. */
  private takeControl(): void {
    this.controller = window.__game.controller;
    const input = this.controller.input;
    const shellLock = input.onLockChange;
    // Letting go of the mouse for the report card is not a pause.
    input.onLockChange = (locked) => {
      if (this.round.phase !== 'over') shellLock?.(locked);
    };
    this.placeAtArrival();
  }

  private placeAtArrival(): void {
    if (!this.controller) return;
    const { at, yaw } = this.day.arrival;
    this.controller.teleport(at[0], at[1]);
    this.controller.setView(yaw * DEG, 0.02);
  }

  private listen(): void {
    const wake = () => this.sound.wake();
    window.addEventListener('pointerdown', wake);
    window.addEventListener('keydown', wake);
    window.addEventListener('keydown', (e) => {
      if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.code === 'KeyM' || e.code === 'KeyT') {
        this.mapAt = performance.now();
        this.setMap(!this.mapUp);
      } else if (this.round.phase === 'class' && ['Space', 'Enter', 'KeyW', 'ArrowUp'].includes(e.code)) this.round.skip();
      else if (this.round.phase === 'over' && e.code === 'KeyR') this.restart(this.day);
    });
    // Hold to peek, or tap to keep it up.
    window.addEventListener('keyup', (e) => {
      if ((e.code === 'KeyM' || e.code === 'KeyT') && performance.now() - this.mapAt > 260) this.setMap(false);
    });
    window.addEventListener('mousedown', (e) => {
      if (e.button === 2) this.setMap(true);
      else if (e.button === 0 && this.round.phase === 'class') this.round.skip();
    });
    window.addEventListener('mouseup', (e) => e.button === 2 && this.setMap(false));
    window.addEventListener('contextmenu', (e) => e.preventDefault());
  }
}

/** The shell's click-to-start card becomes the schedule itself: the first thing you read is what you need to know. */
function dressStart(hud: Hud): void {
  const start = document.getElementById('start');
  const card = start?.firstElementChild;
  const action = document.getElementById('start-action');
  const help = document.getElementById('start-help');
  if (!start || !card || !action || !help) return;
  start.classList.add('pp-start');
  const sheet = document.createElement('div');
  sheet.className = 'pp pp-start-sheet';
  sheet.style.position = 'relative';
  sheet.style.inset = 'auto';
  hud.fillSheet(sheet);
  card.replaceChildren(sheet, action, help);
}

export const START_VIEW = (day: Day) => `pos=${day.arrival.at[0]},${day.arrival.at[1]}&look=${day.arrival.yaw},1&time=8.2`;
