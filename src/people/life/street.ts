/**
 * What happens in the streets when a player is there (docs/LIFE.md, sections 5 and 6): the edge of the map, parking officers
 * and the roadworks. This file only joins edge.ts, patrol.ts and works.ts to the game: the player, the cars, the words, the
 * screen and what is remembered.
 */
import type { XZ } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import type { CollisionWorld } from '../../player/collision';
import { registerMode } from '../../player/sim';
import { parkNear, surfaceAt } from '../../ride/physics';
import type { RideState } from '../../ride/state';
import { currentCars } from '../../streets';
import { BlackoutView } from '../../ui/blackout';
import { counters } from '../../ui/counters';
import { hud } from '../../ui/hud';
import type { Dressed } from '../clothes';
import type { Someone } from '../crowd/sim';
import type { Ground } from './cast';
import { DARK, Edge, type EdgeFile } from './edge';
import type { Life } from './life';
import { Patrol, type PatrolFile } from './patrol';
import type { Speech } from './speech';
import { type Member, Troupe, roster } from './troupe';
import { Roadworks, type WorksFile, worksRings } from './works';

export interface StreetFile {
  version: number;
  edge: EdgeFile;
  patrol: PatrolFile;
  works: WorksFile;
}
/** Room for them in the picture. */
export const TROUPE = 16;
/** Where one wakes up: Tower Lawn, looking at the tower. */
export const WAKE = { x: -22, z: 56, yaw: 20 } as const;
/** Metres round a building of the campus where nobody sells bikes. */
const QUIET = 30;
/** Metres inside the ends of the streets where the fence runs (src/streets/ends.ts). */
const INSET = 34;
/** Seconds the flyer stays after one is up again. */
const FLYER = 6;

/** Out cold: looks where they look, goes nowhere. */
registerMode({
  id: 'out',
  step(s, cmd) {
    s.yaw = cmd.yaw;
    s.pitch = cmd.pitch;
    s.vx = s.vy = s.vz = 0;
  },
});

/** Metres to the fence round the world, from the ends of the streets. Negative beyond it. */
export function fenceOf(exits: readonly { side: string; x: number; z: number }[]): (x: number, z: number) => number {
  const of = (side: string, k: 'x' | 'z', f: (...n: number[]) => number) => f(...exits.filter((e) => e.side === side).map((e) => e[k]));
  const [x0, x1, z0, z1] = [of('west', 'x', Math.min) + INSET, of('east', 'x', Math.max) - INSET, of('north', 'z', Math.min) + INSET, of('south', 'z', Math.max) - INSET];
  return (x, z) => Math.min(x - x0, x1 - x, z - z0, z1 - z);
}
/** Metres to an outline, 0 inside it. */
export function awayFrom(ring: readonly XZ[], x: number, z: number): number {
  let best = Infinity, inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, az] = ring[j]!, [bx, bz] = ring[i]!, [dx, dz] = [bx - ax, bz - az];
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
    best = Math.min(best, Math.hypot(ax + dx * t - x, az + dz * t - z));
    if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) inside = !inside;
  }
  return inside ? 0 : best;
}

export class Street {
  readonly troupe: Troupe;
  readonly edge: Edge;
  readonly patrol: Patrol;
  /** Two more, for a fountain (events.ts). */
  readonly pair: Member[];
  private readonly works: Roadworks;
  private readonly rings: string[];
  private readonly view = new BlackoutView();
  private readonly outlines: { ring: readonly XZ[]; x: number; z: number; r: number }[];
  private far: (x: number, z: number) => number = () => Infinity;
  private tick = 0;
  private quiet = false;
  private under = false;
  private flyer: { text: [string, string]; t: number } | null = null;

  constructor(
    private readonly ctx: AppContext,
    file: StreetFile,
    exits: readonly { side: string; x: number; z: number }[],
    ground: Ground,
    deal: (people: Dressed[]) => void,
    private readonly speech: () => Speech | null,
    first: number,
    seed: number,
    private readonly solid: CollisionWorld | undefined,
  ) {
    if (exits.length) this.far = fenceOf(exits);
    this.troupe = new Troupe(ground);
    const crew = ['26282c', '3a3d42', '1f2a26'].map((top, i) => ({ who: first + i, type: 'crew', group: 'crew', wear: { top, plain: top } }));
    const officers = Array.from({ length: 5 }, (_, i) => ({ who: first + 20 + i, type: 'officer', group: 'officers', wear: { top: 'c9d63a', plain: 'c9d63a' } }));
    const pair = [0, 1].map((i) => ({ who: first + 40 + i, type: 'passer', group: 'pair', wear: null }));
    const all = roster([...crew, ...officers, ...pair], deal);
    this.pair = all.slice(8);
    const say = (who: { actor: Parameters<Speech['tell']>[0] | null }, text: string) => {
      const a = who.actor;
      if (a) this.speech()?.tell(a, text);
    };
    this.edge = new Edge(file.edge, this.troupe, all.slice(0, 3), {
      message: (text, seconds) => void hud.message(text, { seconds }),
      say,
      hold: (on) => this.hold(on),
      wake: () => this.wake(),
      count: () => {
        counters.add('bonked');
        if (this.ctx.controller?.state.mode === 'ride') counters.add('steals');
      },
      gentle: () => counters.gentle,
    }, seed, counters.of('bonked'));
    this.patrol = new Patrol(file.patrol, this.troupe, all.slice(3, 8), {
      say,
      ticket: (reason) => void hud.message(`Parking ticket no. ${counters.ticket(reason)}: ${reason}.`, { seconds: 6 }),
    }, seed, counters.of('tickets'));
    this.works = new Roadworks(file.works, ctx.groundAt);
    ctx.scene.add(this.works.mesh);
    const rings = worksRings(file.works);
    for (const r of rings) solid?.addRing(r.id, r.ring);
    this.rings = rings.map((r) => r.id);
    this.outlines = ctx.manifest.buildings.filter((b) => b.campus).flatMap((b) => (b.footprint as unknown as { outer: XZ[] }[]).map(({ outer }) => {
      const xs = outer.map((p) => p[0]), zs = outer.map((p) => p[1]);
      const [x, z] = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...zs) + Math.max(...zs)) / 2];
      return { ring: outer, x, z, r: Math.max(...outer.map((p) => Math.hypot(p[0] - x, p[1] - z))) };
    }));
  }

  private hold(on: boolean): void {
    const me = this.ctx.controller?.state;
    if (!me) return;
    if (on) {
      // Whoever rides has got off first: the bike stays a bike, and comes along (wake).
      me.mode = 'out';
      this.flyer = null;
    } else {
      if (me.mode === 'out') me.mode = 'walk';
      this.flyer = { text: this.edge.flyer, t: 0 };
    }
  }
  private wake(): void {
    const c = this.ctx.controller;
    if (!c) return;
    c.teleport(WAKE.x, WAKE.z);
    c.input.setView((WAKE.yaw * Math.PI) / 180, 0.95);
    // Nothing is lost: the bike stands beside them, and has not said a word.
    if ((c.state as { ride?: RideState }).ride) for (const [ahead, side] of [[2.4, 0.9], [2.4, -1.4], [3.4, 0], [-2, 1]] as const) if (parkNear(c.state, c.world, ahead, side)) break;
    c.state.mode = 'out';
  }

  /** Beside a building of the campus, or under its roof. */
  private look(x: number, z: number): void {
    let best = Infinity;
    for (const o of this.outlines) {
      if (Math.hypot(o.x - x, o.z - z) > o.r + QUIET) continue;
      best = Math.min(best, awayFrom(o.ring, x, z));
      if (best === 0) break;
    }
    this.quiet = best < QUIET;
    this.under = best === 0;
  }

  /** For whoever else has something in mind: outdoors, under a roof, and nobody after them. */
  get where(): { outdoors: boolean; under: boolean; calm: boolean } {
    return { outdoors: this.outdoors, under: this.under, calm: !['crew', 'pitch', 'dark'].includes(this.edge.mood) };
  }
  private outdoors = false;

  step(dt: number, player: (Someone & { y: number }) | undefined): void {
    const c = this.ctx.controller;
    if (this.troupe.tidy(dt)) {
      this.edge.lost();
      this.patrol.lost();
    }
    if (!c || !player || !Number.isFinite(this.troupe.now)) return;
    const { x, z, mode } = c.state;
    if (this.tick++ % 15 === 0) this.look(x, z);
    const outdoors = (this.outdoors = !player.room && !this.under && (mode === 'walk' || mode === 'ride' || mode === 'runout'));
    this.edge.step(dt, { x, z, far: this.far(x, z), open: outdoors && !this.quiet, riding: mode === 'ride' });
    // Slowly from the sky to the tower.
    const { dark } = this.edge;
    if (dark && dark.t > DARK.open) c.input.setView(c.input.yaw, Math.max(0, 0.95 * (1 - (dark.t - DARK.open) / (DARK.over - DARK.open - 0.1))));
    const rest = (c.state as { ride?: RideState }).ride?.rest;
    const bike = rest && surfaceAt(c.world, rest.x, rest.z) === 'grass' ? ([rest.x, rest.z] as const) : null;
    this.patrol.step(dt, { x, z, open: outdoors && mode === 'walk', bike }, this.cars());
  }
  /** Buildings whose cars come and go: an officer in the street leaves those alone too. */
  private street: { from: readonly unknown[]; cars: { id: string; x: number; y: number; z: number; yaw: number }[] } = { from: [], cars: [] };
  /** Those in the streets. In a garage they are safe, for now. */
  private cars(): Street['street']['cars'] {
    const from = currentCars();
    if (from !== this.street.from) this.street = { from, cars: from.filter((c) => !c.garage && !c.id.startsWith('car:stay:')) };
    return this.street.cars;
  }

  update(dt: number): void {
    this.works.update(this.ctx.camera.position);
    const { dark } = this.edge;
    if (this.flyer && !hud.paused && (this.flyer.t += dt) > FLYER) this.flyer = null;
    if (dark) {
      const open = Math.max(0, Math.min(1, (dark.t - DARK.open) / (DARK.over - DARK.open)));
      this.view.show({
        dark: dark.t < DARK.open ? Math.min(1, dark.t / 0.09) : 0,
        // Open a little, shut again, open.
        lids: dark.t < DARK.open ? 0 : 1 - Math.max(0, Math.min(1, open < 0.35 ? open : open < 0.5 ? 0.35 - (open - 0.35) * 1.6 : 0.11 + (open - 0.5) * 1.78)),
        birds: dark.t > 0.25 && dark.t < DARK.open, text: dark.t > 0.25 && dark.t < DARK.open ? dark.line : null, flyer: null,
      });
    } else this.view.show(this.flyer ? { dark: 0, lids: 0, birds: false, text: null, flyer: this.flyer.text } : null);
  }

  join(life: Life): void {
    this.troupe.join(life);
  }

  dispose(): void {
    this.view.dispose();
    this.works.dispose();
    for (const id of this.rings) this.solid?.setOpen(id, true);
    // Never leave somebody lying there.
    const me = this.ctx.controller?.state;
    if (me?.mode === 'out') me.mode = 'walk';
  }
}
