/**
 * The people on campus: loads what they need behind the running game, a piece at a time, and joins the simulation to the
 * walkways, the signals, the players and the picture.
 */
import type { RoadGraph } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { currentSignals } from '../../streets/signals';
import { loadPerson } from '../assets';
import type { Motions } from '../motion';
import type { PersonModel } from '../assets';
import { Cast, type CharacterFile, spotsOf } from '../life/cast';
import { Days, type ScheduleFile } from '../life/day';
import { Life } from '../life/life';
import type { MoveFile } from '../life/moves';
import { Scene } from '../life/scene';
import { Speech } from '../life/speech';
import { CampusTrails, cutNear, keepClear } from '../life/trails';
import { LifeView, type RoomShown, rowsOf } from '../life/view';
import { Words } from '../life/words';
import type { TalkFile } from '../talk';
import { hud } from '../../ui/hud';
import type { ZoneFile } from '../life/zones';
import { Space } from '../../interiors/space';
import { addKit, checkInterior, checkKit } from '../../interiors/data';
import type { InteriorSystem } from '../../interiors';
import { cornerOn } from '../../../shared/corner';
import { type WalkFile, WalkGraph } from './graph';
import { type Door, goalsOf, phasesOf } from './goals';
import { Crowd, type CrowdPlan, type Someone } from './sim';
import { type LookPlan, dealClothes } from '../clothes';
import type { RoomLightSource } from '../room-light';
import { CrowdView, type Shown } from './view';

interface CrowdFile extends CrowdPlan {
  shown: Record<'low' | 'medium' | 'high', Shown>;
  rooms: Record<'low' | 'medium' | 'high', RoomShown>;
  looks: LookPlan[];
}
/** Most of them drawn at once. More may be about: 475 belong to the food court shortly before twelve. */
const GUESTS = 420;
const rest = () => new Promise<void>((r) => setTimeout(r, 0));

export class CampusPeople {
  crowd: Crowd | null = null;
  view: CrowdView | null = null;
  /** People in places with zones: null until they are worked out, or where there are none. */
  life: Life | null = null;
  /** Characters outdoors. */
  cast: Life | null = null;
  speech: Speech | null = null;
  lifeView: LifeView | null = null;
  private words: Words | null = null;
  private lives: Life[] = [];
  /** Milliseconds of the last frames, smoothed: for the budget. */
  readonly ms = { step: 0, update: 0, life: 0, lifeView: 0 };
  private gone = false;
  private readonly players: { x: number; y: number; z: number }[] = [{ x: 0, y: 0, z: 0 }];

  constructor(
    private readonly ctx: AppContext,
    private readonly interiors: () => InteriorSystem | null = () => null,
  ) {}

  async load(motions: Motions): Promise<void> {
    const { ctx } = this;
    const [plan, walk, doors, roads] = await Promise.all([
      ctx.assets.json<CrowdFile>('data/people/crowd.json'),
      ctx.assets.json<WalkFile>('data/nav/walk.json'),
      ctx.assets.json<Door[]>('data/nav/doors.json'),
      ctx.assets.json<RoadGraph>('data/nav/roads.json'),
    ]);
    const zones = cornerOn && !new URLSearchParams(location.search).has('nolife') ? await ctx.assets.json<ZoneFile>('data/people/zones.json') : null;
    const characters = zones ? await ctx.assets.json<CharacterFile>('data/people/characters.json') : null;
    const spots = characters ? spotsOf(characters) : [];
    const graph = new WalkGraph(cutNear(walk, spots));
    phasesOf(graph, roads);
    // Work in small bites, so that nobody notices while playing.
    let from = performance.now();
    const breathe = async () => {
      if (performance.now() - from < 4) return;
      await rest();
      from = performance.now();
    };
    for (const e of graph.edges) {
      graph.measure(e, ctx.query, ctx.groundAt);
      await breathe();
      if (this.gone) return;
    }
    if (characters) keepClear(graph, spots);
    const stuck = new Set(Object.values(characters?.sites ?? {}).map((s) => s.stuck));
    const goals = goalsOf(graph, doors.filter((d) => !stuck.has(d.id)), ctx.manifest);
    const buildingOf = new Map(doors.map((d) => [graph.index.get(`door:${d.id}`) ?? -1, d.building]));
    const ways: Int16Array[] = [];
    for (const g of goals) {
      ways.push(graph.routes(g));
      await breathe();
    }
    if (this.gone || goals.length < 2) return;
    const moves = zones ? await ctx.assets.json<MoveFile>('data/people/moves.json') : null;
    const models: PersonModel[] = [];
    for (const l of plan.looks) {
      models.push(await loadPerson(ctx, l.id));
      await rest();
    }
    if (this.gone) return;
    const { level, anisotropy } = ctx.settings;
    const crowd = new Crowd(graph, goals, ways, plan, 1857);
    this.view = new CrowdView(crowd, motions, models, plan.looks, plan.shown[level], ctx.query, ctx.groundAt, { skip: level === 'high' ? 0 : level === 'medium' ? 1 : 2, anisotropy, guests: moves ? GUESTS : 0, rows: moves ? rowsOf(motions, moves, plan.looks) : 0 });
    this.crowd = crowd;
    ctx.scene.add(this.view.group);
    if (window.__stats) window.__stats.people = this.view.drawn;
    if (zones && moves && characters) {
      const places = goals.map((g) => ({ building: buildingOf.get(g)!, x: graph.x[g]!, z: graph.z[g]! }));
      const days = new Days(await ctx.assets.json<ScheduleFile>('data/people/schedule.json'), places);
      await this.settle(zones, moves, characters, days, new CampusTrails(graph, goals, ways, ctx.query, ctx.groundAt), motions, models, plan.rooms[level], breathe);
    }
  }

  /** Work out the day of a place with zones, then let its people in. */
  private async settle(zones: ZoneFile, moves: MoveFile, characters: CharacterFile, days: Days, trails: CampusTrails, motions: Motions, models: PersonModel[], shown: RoomShown, breathe: () => Promise<void>): Promise<void> {
    const { ctx } = this;
    const [id, place] = Object.entries(zones.places)[0]!;
    const data = checkInterior(await ctx.assets.json(place.data));
    const shared = checkKit(await ctx.assets.json('data/interiors/kit.json'));
    const kit = data.kit ? addKit(shared, checkKit(await ctx.assets.json(data.kit), data.kit), data.kit) : shared;
    const talk = await ctx.assets.json<TalkFile>('data/people/lines.json');
    const scene = new Scene(new Space(data, kit, ctx.groundAt), zones, id, days, trails, characters.habits);
    await scene.play(breathe);
    const outside = new Cast(characters, days, trails, trails, new Set([place.building]));
    await outside.play(breathe);
    if (outside.blocked.length) console.info('[people] something stands where these would be:', outside.blocked.join(', '));
    // One person keeps their clothes, wherever they turn up.
    dealClothes([...scene.visits, ...outside.visits], this.view!.looks);
    await breathe();
    if (this.gone) return;
    const life = new Life(scene, moves, trails, days.file.seed, 700, 0, shown.people + 8);
    const cast = new Life(outside, moves, trails, days.file.seed, 80, 700, shown.people + 8);
    const view = new LifeView([life, cast], this.view!, moves, shown, this.crowd!.people.length, GUESTS, ctx.query);
    await view.learn(motions, models, breathe);
    if (this.gone) return view.dispose();
    this.life = life;
    this.cast = cast;
    this.lives = [life, cast];
    this.speech = new Speech(talk, days.file.seed);
    this.words = new Words(this.speech);
    this.lifeView = view;
    ctx.scene.add(view.things.group);
    if (window.__stats) (window.__stats as unknown as Record<string, unknown>).life = { drawn: view.drawn, ms: this.ms };
  }

  /** The light of the rooms people of a place are in, while one can see into them. */
  private readonly roomsOf = (life: Life): RoomLightSource | null => {
    const rooms = life.scene instanceof Scene ? this.interiors()?.visuals.get(life.scene.space.id) : undefined;
    return rooms?.group.visible ? rooms.uniforms : null;
  };

  private who(): Someone[] {
    const me = this.ctx.controller?.state;
    const p = this.players[0]!;
    if (me) [p.x, p.y, p.z] = [me.x, me.y, me.z];
    return this.players;
  }

  private readonly mayCross = (junction: string, phase: number): boolean => {
    const say = currentSignals()?.walkFor(junction, phase);
    return say === undefined || say === null || say === 'walk';
  };

  step(dt: number): void {
    const a = performance.now();
    this.crowd?.step(dt, this.ctx.time.hours, this.who(), this.mayCross);
    const b = performance.now();
    const players = this.who();
    for (const l of this.lives) l.step(dt, this.ctx.time.hours, players);
    if (!hud.paused) this.speech?.step(dt, this.lives, this.players[0]);
    this.ms.step += (b - a - this.ms.step) * 0.02;
    this.ms.life += (performance.now() - b - this.ms.life) * 0.02;
  }

  update(dt: number): void {
    if (!this.view) return;
    this.who();
    const a = performance.now();
    this.view.update(dt, this.ctx.clock.alpha, this.ctx.camera.position, this.players);
    const b = performance.now();
    this.lifeView?.update(dt, this.ctx.clock.alpha, this.ctx.camera, this.players, this.roomsOf);
    this.words?.update(this.ctx.camera, this.ctx.clock.alpha, hud.paused);
    this.ms.update += (b - a - this.ms.update) * 0.05;
    this.ms.lifeView += (performance.now() - b - this.ms.lifeView) * 0.05;
  }

  dispose(): void {
    this.gone = true;
    this.lifeView?.dispose();
    this.lifeView = null;
    this.life = this.cast = null;
    this.lives = [];
    this.words?.dispose();
    this.words = null;
    this.speech = null;
    this.view?.dispose();
    this.view = null;
    this.crowd = null;
  }
}
