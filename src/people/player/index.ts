/**
 * The player's own body in the game: joins BodyState to the controller, the ride, doors, Dusk Run and the camera.
 * `step` moves the state, `update` draws it and, in the view from behind, places the camera.
 */
import { Quaternion, Vector3 } from 'three';
import type { AppContext } from '../../app/context';
import type { PlayerController } from '../../player/controller';
import { PLAYER, wrapAngle } from '../../player/state';
import type { InteriorSystem } from '../../interiors';
import type { RideSystem } from '../../ride';
import type { DuskRunSystem } from '../../game';
import { settings } from '../../ui/settings';
import type { PersonModel } from '../assets';
import { Figure } from '../figure';
import type { Tints } from '../material';
import type { Motions } from '../motion';
import { BikeSeat } from './bike';
import { BodyPoser } from './pose';
import { type BodyState, type Reachable, createBody, stepBody, strideAt } from './state';
import { CHASE, ChaseView } from './view';

const ease = (dt: number, time: number) => 1 - Math.exp(-dt / time);
/** Other tracks' running systems that the body has to do with. Null: not there (left out, still loading). */
export interface Around {
  ride(): RideSystem | null;
  interiors(): InteriorSystem | null;
}

export class PlayerBody {
  readonly state: BodyState = createBody();
  readonly figure: Figure;
  private readonly poser: BodyPoser;
  private readonly chase = new ChaseView();
  private seat: BikeSeat | null = null;
  private seatOf: unknown = null;
  private behind = false;
  private sway = 1;
  /** Floor under the body, eased like the walking camera eases it. */
  private y = Number.NaN;
  /** How far in front of the feet the eyes are, eased. */
  private ahead = 0.12;
  private readonly off: (() => void)[] = [];
  private pad = false;
  private lit = -1;
  /** A pose held for pictures: whatever a lab wants. */
  stage: ((s: BodyState) => void) | null = null;
  /** A camera of the lab's own, as an offset from the feet in the body's frame (right, up, ahead). Only with the view from behind. */
  lens: [number, number, number] | null = null;

  constructor(
    private readonly ctx: AppContext,
    private readonly motions: Motions,
    model: PersonModel,
    tints: Tints,
    private readonly around: Around,
  ) {
    const { level, anisotropy } = ctx.settings;
    this.figure = new Figure(model, tints, { skip: level === 'high' ? 0 : 1, detail: level === 'low' ? 1 : 0, anisotropy });
    this.poser = new BodyPoser(motions, model.rig);
    ctx.scene.add(this.figure.group);
    this.off.push(
      settings.on('thirdPerson', (on) => this.setBehind(on)),
      settings.on('cameraSway', (on) => (this.sway = on ? 1 : 0)),
    );
    const key = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && (e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName));
      if (e.code === 'KeyV' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && !typing && this.me?.input.enabled) this.toggleView();
    };
    window.addEventListener('keydown', key);
    this.off.push(() => window.removeEventListener('keydown', key));
  }

  private get me(): PlayerController | undefined {
    return this.ctx.controller;
  }

  toggleView(): void {
    settings.set('thirdPerson', !settings.get('thirdPerson'));
  }

  private setBehind(on: boolean): void {
    if (on === this.behind) return;
    this.behind = on;
    this.chase.reset();
    const ride = this.around.ride();
    if (ride) ride.firstPerson = !on;
  }

  // ---------- what the hands could go to ----------

  private near(): Reachable | null {
    const me = this.me!;
    const p = me.state;
    const speed = Math.hypot(p.vx, p.vz);
    const [sin, cos] = [Math.sin(this.state.heading), Math.cos(this.state.heading)];
    for (const space of this.around.interiors()?.indoors?.spaces() ?? []) {
      if (speed < 0.4) break;
      const kinds = space.data.doors;
      const states = space.doorStates();
      for (let i = 0; i < states.length; i++) {
        const d = states[i]!;
        if (!d.open || Math.abs(d.y - p.y) > 1) continue;
        const [dx, dz] = [d.x - p.x, d.z - p.z];
        const ahead = dx * sin - dz * cos;
        if (ahead < 0.45 || ahead > 1.15 || Math.hypot(dx, dz) > 1.4) continue;
        if (kinds.find((k) => k.id === d.id)?.kind !== 'swing') continue;
        // The leaf is pushed near its free edge: beside the middle of the opening, at chest height.
        const across = (dx * cos + dz * sin) >= 0 ? 1 : -1;
        return { use: 'door', x: d.x + cos * across * 0.18 + sin * 0.1, y: d.y + 1.12, z: d.z + sin * across * 0.18 - cos * 0.1, hold: 0.9 };
      }
    }
    return this.lamp();
  }

  private currentGame: (() => DuskRunSystem | null) | null = null;
  private asked = false;

  /** Dusk Run: when a lamp takes the light, the hand goes up toward it. */
  private lamp(): Reachable | null {
    if (!this.asked) {
      this.asked = true;
      void import('../../game').then((m) => (this.currentGame = m.currentGame)).catch(() => {});
    }
    const game = this.currentGame?.() ?? null;
    const run = game?.state.phase === 'run' ? game.state.run : null;
    if (!run) {
      this.lit = -1;
      return null;
    }
    let last = -1;
    let id = '';
    for (const [k, l] of Object.entries(run.lamps)) if (l.by === 'me' && l.at > last) [last, id] = [l.at, k];
    if (last <= this.lit) return null;
    const first = this.lit < 0;
    this.lit = last;
    const at = game!.field?.lamps.find((l) => l.id === id);
    if (first || !at) return null;
    return { use: 'lamp', x: at.x, y: this.ctx.groundAt(at.x, at.z) + 2.6, z: at.z, hold: 0.7 };
  }

  // ---------- the frame ----------

  step(dt: number): void {
    const me = this.me;
    if (!me) return;
    const { leg } = this.figure.model.rig;
    stepBody(this.state, me.state, dt, (v) => strideAt(this.motions, v, leg), this.near());
    this.stage?.(this.state);
  }

  update(dt: number): void {
    const { ctx, figure, state: b } = this;
    const me = this.me;
    if (!me) return;
    this.gamepad(me);
    const p = me.state;
    const { camera } = ctx;
    const flying = p.mode === 'fly';
    const ride = this.around.ride();
    const riding = p.mode === 'ride';
    if (ride && ride.firstPerson === this.behind) ride.firstPerson = !this.behind;

    const at = ctx.player.position;
    this.y = Number.isFinite(this.y) && p.grounded && Math.abs(at.y - this.y) < 0.6 ? this.y + (at.y - this.y) * ease(dt, 1 / 22) : at.y;
    const own = !this.behind;
    figure.group.visible = !flying;
    if (flying) return;

    // The bike's own hold on the rider, once it is drawn.
    const rig = ride?.rig ?? null;
    if (rig !== this.seatOf) {
      this.seatOf = rig;
      this.seat = rig ? new BikeSeat(rig) : null;
    }
    const seated = b.riding > 0 && this.seat && ride?.pose;
    const pose = this.poser.update(
      b,
      { yaw: wrapAngle(p.yaw - b.heading), pitch: p.pitch, own, floor: this.floor, x: at.x, y: this.y, z: at.z, bike: seated ? this.seat!.hold(own ? this.eyeAhead(ride!.pose!, camera) : null, ride!.pose!.crank) : null },
      dt,
    );
    const eyes = pose.at('head');
    const lookYaw = wrapAngle(p.yaw - b.heading);
    figure.eyelids = own ? 0 : blinkAt(b.age);
    figure.look(Math.max(-1.1, Math.min(1.1, -lookYaw)), Math.max(-0.7, Math.min(0.7, -p.pitch * 0.7)));

    const g = figure.group;
    const [sin, cos] = [Math.sin(b.heading), Math.cos(b.heading)];
    // Through the body's own eyes, the eyes are where the camera is: the feet go back by as much as the head is ahead.
    this.ahead += (eyes[2] + 0.085 - this.ahead) * ease(dt, 0.12);
    const shift = own ? this.ahead : 0;
    foot.set(at.x - sin * shift, this.y, at.z + cos * shift);
    turn.setFromAxisAngle(UP, Math.PI - b.heading);
    if (seated) {
      this.seat!.place(sit, sitTurn);
      const r = riding || b.riding < 1 ? b.riding * b.riding * (3 - 2 * b.riding) : 1;
      foot.lerp(sit, r);
      turn.slerp(sitTurn, r);
    }
    g.position.copy(foot);
    g.quaternion.copy(turn);
    figure.headless = own;
    figure.draw();

    if (this.behind) {
      head.x = at.x;
      head.z = at.z;
      head.y = this.y + PLAYER.eyeHeight + (riding ? 0.05 : 0);
      const far = this.chase.update(dt, head, p.yaw, p.pitch, riding ? CHASE.bike : CHASE.back, ctx.query, this.ground, eye);
      camera.position.set(eye.x, eye.y, eye.z);
      camera.rotation.order = 'YXZ';
      camera.rotation.set(p.pitch, -p.yaw, 0);
      if (this.lens) {
        const [r, u, f] = this.lens;
        camera.position.set(at.x + cos * r + sin * f, this.y + u, at.z + sin * r - cos * f);
        camera.lookAt(at.x, this.y + (u > 1.4 ? 1.5 : 1), at.z);
      }
      camera.updateMatrixWorld();
      figure.shown = this.lens !== null || far > CHASE.nearest;
    } else {
      figure.shown = true;
      if (!riding && b.riding === 0) {
        // Looking down, the head goes forward and the eyes come over the feet instead of over the chest.
        const t = Math.max(0, Math.min(1, (-p.pitch - 0.3) / 0.9));
        const over = 0.12 * t * t * (3 - 2 * t);
        camera.position.x += Math.sin(p.yaw) * over;
        camera.position.z -= Math.cos(p.yaw) * over;
        camera.position.y -= over * 0.3;
        if (this.sway > 0) this.bob(camera, b);
        camera.updateMatrixWorld();
      }
    }
  }

  /** A breath of movement with each step and landing, only where the player allows camera sway. Centimeters, never a turn. */
  private bob(camera: AppContext['camera'], b: BodyState): void {
    const go = Math.min(1, b.speed / 2.4);
    const up = 0.008 * go + 0.008 * Math.max(0, Math.min(1, (b.speed - 2.4) / 3.6));
    const land = b.landed < 0.45 ? Math.min(0.07, 0.012 * b.impact) * Math.sin((Math.PI * b.landed) / 0.45) : 0;
    camera.position.y += this.sway * (up * Math.cos(4 * Math.PI * b.round) - land);
  }

  /** Meters the camera is ahead of the rear axle, along the bike. */
  private eyeAhead(pose: { x: number; z: number; heading: number }, camera: AppContext['camera']): number {
    return (camera.position.x - pose.x) * Math.sin(pose.heading) - (camera.position.z - pose.z) * Math.cos(pose.heading);
  }

  private readonly mover = { x: 0, y: 0, z: 0, radius: 0.08, height: 1.6, stepUp: 0.42 };
  private readonly floor = (x: number, z: number): number => {
    const m = this.mover;
    m.x = x;
    m.y = this.y;
    m.z = z;
    return this.ctx.query.floorAt(m);
  };
  private readonly ground = (x: number, z: number): number => {
    const m = this.mover;
    m.x = x;
    m.y = this.y;
    m.z = z;
    return this.ctx.query.floorAt(m);
  };

  private gamepad(me: PlayerController): void {
    const pads = typeof navigator.getGamepads === 'function' ? navigator.getGamepads() : [];
    const down = pads.some((q) => q?.connected && q.buttons[11]?.pressed === true);
    if (down && !this.pad && me.input.enabled) this.toggleView();
    this.pad = down;
  }

  dispose(): void {
    for (const f of this.off) f();
    const ride = this.around.ride();
    if (ride) ride.firstPerson = true;
    this.figure.dispose();
  }
}

/** Eyelids at an age in seconds: shut for a moment every three to six seconds, now and then twice. Same for everybody who asks. */
export function blinkAt(age: number, who = 0): number {
  const k = Math.floor((age + who * 1.7) / 4.3);
  const h = Math.abs(Math.sin((k + who * 13.1) * 127.1) * 43758.5453) % 1;
  const t = age + who * 1.7 - k * 4.3 - 0.4 - h * 3;
  const one = (x: number) => (x < 0 || x > 0.2 ? 0 : x < 0.07 ? x / 0.07 : x < 0.1 ? 1 : (0.2 - x) / 0.1);
  return Math.max(one(t), h > 0.75 ? one(t - 0.32) : 0);
}

const UP = new Vector3(0, 1, 0);
const foot = new Vector3(), sit = new Vector3();
const turn = new Quaternion(), sitTurn = new Quaternion();
const head = { x: 0, y: 0, z: 0 }, eye = { x: 0, y: 0, z: 0 };

