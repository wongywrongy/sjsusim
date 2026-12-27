/**
 * The people on campus: loads what they need behind the running game, a piece at a time, and joins the simulation to the
 * walkways, the signals, the players and the picture.
 */
import type { CollisionWorld } from '../../player/collision';
import type { RoadGraph } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { currentSignals } from '../../streets/signals';
import { type BodyModel, loadPerson } from '../assets';
import type { Motions } from '../motion';
import { RECIPES } from '../look/recipe';
import { Wardrobe as Pieces } from '../look/wardrobe';
import { Cast, type CharacterFile, spotsOf } from '../life/cast';
import { ClubTables, clubRings } from '../life/clubs';
import { Days, type ScheduleFile } from '../life/day';
import { type HangoutFile, Hangouts } from '../life/hangout';
import { type ClassFile, Ledger, Lessons } from '../life/lesson';
import { Life } from '../life/life';
import { RIDERS, Riders } from '../life/riders';
import { Slides } from '../life/slides';
import type { MoveFile } from '../life/moves';
import { Scene } from '../life/scene';
import { Speech } from '../life/speech';
import { Fun, type FunFile } from '../life/fun';
import { DRIVERS, Drivers } from '../life/drivers';
import { Street, type StreetFile, TROUPE } from '../life/street';
import { link } from '../../garage/traffic/link';
import { CampusTrails, cutNear, keepClear } from '../life/trails';
import { LifeView, type RoomShown, rowsOf } from '../life/view';
import { Wardrobe } from '../life/wardrobe';
import { Words } from '../life/words';
import type { TalkFile } from '../talk';
import { hud } from '../../ui/hud';
import type { ZoneFile } from '../life/zones';
import { Space } from '../../interiors/space';
import { addKit, checkInterior, checkKit } from '../../interiors/data';
import type { KitData } from '../../interiors/types';
import type { InteriorSystem } from '../../interiors';
import { cornerOn } from '../../../shared/corner';
import { type WalkFile, WalkGraph } from './graph';
import { type Door, goalsOf, phasesOf } from './goals';
import { Crowd, type CrowdPlan, type Someone } from './sim';
import { type LookPlan, type NewLook, clothesOf, dealClothes, looksOf } from '../clothes';
import type { RoomLightSource } from '../room-light';
import { CrowdView, type Shown } from './view';

interface CrowdFile extends CrowdPlan {
  shown: Record<'low' | 'medium' | 'high', Shown>;
  rooms: Record<'low' | 'medium' | 'high', RoomShown>;
  looks: LookPlan[];
}
/** Most of them drawn at once. More may be about: 475 belong to the food court shortly before twelve. */
const GUESTS = 420;
/** People in one building with classes, those on their way in and out too. */
const CLASS = 150;
/** People in a place where they stay for an hour. */
const HANGOUT = 190;
/** Places for people in scenes outdoors. */
const CAST = 160;
/** Skin of each body from afar, behind glass: about the middle of its picture. */
const SKINS: Record<string, number> = { maya: 0xd3a586, jordan: 0x5e3d2b, priya: 0xa9754f, omar: 0xa9754f, leila: 0xb07d58, diego: 0xa9754f, grace: 0xd8b098, robert: 0x65422f, chloe: 0xdeb296, wei: 0xcda080, nia: 0x6b4532, sam: 0xd0a287 };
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
  private readonly lives: Life[] = [];
  private slides: Slides | null = null;
  private clubs: ClubTables | null = null;
  /** What happens in the streets: the edge of the map, parking officers, roadworks. */
  street: Street | null = null;
  /** What one can do to people, and what happens now and then. */
  fun: Fun | null = null;
  private get solid(): CollisionWorld | undefined {
    return (this.ctx as { world?: { collision?: CollisionWorld } }).world?.collision;
  }
  /** To and from their cars in the garage. */
  drivers: Drivers | null = null;
  private lessons: { play: Lessons; now: number; life: Life }[] = [];
  /** Milliseconds of the last frames, smoothed: for the budget. */
  readonly ms = { step: 0, update: 0, life: 0, lifeView: 0 };
  private gone = false;
  private readonly players: (Someone & { y: number })[] = [{ x: 0, y: 0, z: 0 }];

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
    const { level, anisotropy } = ctx.settings;
    // ?people=old: as they were before the new look. ?people=all: everybody in it, to see and measure it.
    const looks = looksOf(plan.looks, (new URLSearchParams(location.search).get('people') ?? 'some') as NewLook);
    const pieces = looks.some((l) => l.next) ? await Pieces.load(ctx, { skip: level === 'low' ? 1 : 0, anisotropy }) : null;
    const made = new Map<string, BodyModel>();
    const models: BodyModel[] = [];
    for (const l of looks) {
      const r = l.next?.recipe;
      if (r && !made.has(r)) made.set(r, pieces!.model(RECIPES[r]!));
      models.push(r ? made.get(r)! : await loadPerson(ctx, l.id));
      await rest();
    }
    if (this.gone) return;
    const crowd = new Crowd(graph, goals, ways, plan, 1857);
    this.view = new CrowdView(crowd, motions, models, looks, plan.shown[level], ctx.query, ctx.groundAt, { wardrobe: pieces, smooth: ctx.settings.antialias, skip: level === 'high' ? 0 : level === 'medium' ? 1 : 2, anisotropy, guests: moves ? GUESTS + RIDERS : 0, rows: moves ? rowsOf(motions, moves, looks) : 0 });
    this.crowd = crowd;
    ctx.scene.add(this.view.group);
    if (window.__stats) (window.__stats.people = this.view.drawn), ((window.__stats as unknown as Record<string, unknown>).next = this.view.next?.drawn);
    if (zones && moves && characters) {
      const places = goals.map((g) => ({ building: buildingOf.get(g)!, x: graph.x[g]!, z: graph.z[g]! }));
      const days = new Days(await ctx.assets.json<ScheduleFile>('data/people/schedule.json'), places);
      link.days = days;
      link.walkers = this.walkers;
      await this.settle(zones, moves, characters, days, new CampusTrails(graph, goals, ways, ctx.query, ctx.groundAt), motions, models, plan.rooms[level], breathe, (i) => buildingOf.get(goals[i]!));
    }
  }

  /** Work out the day of a place with zones, then let its people in. */
  private async settle(zones: ZoneFile, moves: MoveFile, characters: CharacterFile, days: Days, trails: CampusTrails, motions: Motions, models: BodyModel[], shown: RoomShown, breathe: () => Promise<void>, doorOf: (goal: number) => string | undefined): Promise<void> {
    const { ctx } = this;
    const classes = await ctx.assets.json<ClassFile>('data/people/classes.json');
    const hangouts = await ctx.assets.json<HangoutFile>('data/people/hangouts.json');
    const [id, place] = Object.entries(zones.places)[0]!;
    const data = checkInterior(await ctx.assets.json(place.data));
    const shared = checkKit(await ctx.assets.json('data/interiors/kit.json'));
    const kit = data.kit ? addKit(shared, checkKit(await ctx.assets.json(data.kit), data.kit), data.kit) : shared;
    const talk = await ctx.assets.json<TalkFile>('data/people/lines.json');
    const scene = new Scene(new Space(data, kit, ctx.groundAt), zones, id, days, trails, characters.habits);
    await scene.play(breathe);
    const street = await ctx.assets.json<StreetFile>('data/people/street.json');
    const { exits = [] } = await ctx.assets.json<{ exits?: { side: string; x: number; z: number }[] }>('data/backdrop/backdrop.json').catch(() => ({}) as { exits?: never[] });
    const outside = new Cast(characters, days, trails, trails, new Set([place.building]));
    await outside.play(breathe);
    if (outside.blocked.length) console.info('[people] something stands where these would be:', outside.blocked.join(', '));
    // One person keeps their clothes, wherever they turn up.
    dealClothes([...scene.visits, ...outside.visits], this.view!.looks);
    await breathe();
    if (this.gone) return;
    const life = new Life(scene, moves, trails, days.file.seed, 700, 0, shown.people + 8);
    const cast = new Life(outside, moves, trails, days.file.seed, CAST, 700, shown.people + 8);
    this.lives.push(life, cast);
    const first = 700 + CAST + TROUPE + DRIVERS;
    const view = new LifeView(this.lives, this.view!, moves, shown, this.crowd!.people.length, GUESTS, ctx.query, first + classes.buildings.length * CLASS + Object.keys(hangouts.places).length * HANGOUT);
    await view.learn(motions, models, breathe);
    if (this.gone) return view.dispose();
    this.life = life;
    this.cast = cast;
    this.speech = new Speech(talk, days.file.seed);
    this.words = new Words(this.speech);
    this.lifeView = view;
    ctx.scene.add(view.things.group);
    // The people themselves go round in circles, so they stay out of what tools read as JSON.
    if (window.__stats) (window.__stats as unknown as Record<string, unknown>).life = Object.defineProperty({ drawn: view.drawn, ms: this.ms }, 'lives', { value: this.lives });
    this.slides = new Slides(classes);
    ctx.scene.add(this.slides.mesh);
    if (characters.clubs) {
      this.clubs = new ClubTables(characters, characters.clubs, ctx.groundAt);
      ctx.scene.add(this.clubs.mesh);
      for (const r of clubRings(characters, characters.clubs)) this.solid?.addRing(r.id, r.ring);
    }
    // Whoever is in the Union or in a scene outdoors is nowhere else then, and keeps their clothes.
    const ledger = new Ledger(), wardrobe = new Wardrobe(this.view!.looks);
    wardrobe.keep([...scene.visits, ...outside.visits]);
    ledger.add([...scene.visits, ...outside.visits]);
    this.street = new Street(ctx, street, exits, trails, (list) => wardrobe.deal(list), () => this.speech, days.people + 50000, days.file.seed, this.solid);
    const troupe = new Life(this.street.troupe, moves, trails, days.file.seed, TROUPE, 700 + CAST, shown.people + 8);
    this.street.join(troupe);
    this.lives.push(troupe);
    link.say = (from, text) => this.speech?.tell(from, text);
    // the clothes they have on when they get out
    const dressOf = (who: number): number => {
      const p = { who, wear: null, among: [], dress: 0 };
      wardrobe.deal([p]);
      return p.dress;
    };
    const riders = new Riders(this.view!, this.crowd!.people.length + GUESTS, dressOf);
    link.ride = (list, dt) => riders.update(list, dt);
    link.look = (who) => {
      const { looks } = this.view!, { look, tints } = clothesOf(looks, dressOf(who)), l = looks[look]!;
      return { skin: SKINS[l.id] ?? 0xb08060, hair: l.id === 'leila' ? tints.plain : tints.hair, top: tints.top };
    };
    this.drivers = new Drivers((list) => wardrobe.deal(list), (who) => days.typeOf(who), ctx.groundAt, days.file.seed);
    const drivers = new Life(this.drivers, moves, this.drivers.trails, days.file.seed, DRIVERS, 700 + CAST + TROUPE, shown.people + 8);
    this.drivers.join(drivers);
    this.lives.push(drivers);
    this.fun = new Fun({
      ctx, crowd: this.crowd!, view: this.view!, lives: this.lives, trails, troupe: this.street.troupe, pair: this.street.pair, speech: () => this.speech, lessons: () => this.lessons, buildingOf: doorOf, classes: new Set(classes.buildings.map((b) => b.building)),
    }, await ctx.assets.json<FunFile>('data/people/fun.json'), days.file.seed);
    view.extra = (things) => this.fun?.draw(things);
    if (window.__stats) Object.defineProperty((window.__stats as unknown as Record<string, object>).life!, 'fun', { value: this.fun });
    const later = first + classes.buildings.length * CLASS;
    for (const [i, [name, p]] of Object.entries(hangouts.places).entries()) {
      const inside = p.building === scene.space.id ? scene.space : new Space(checkInterior(await ctx.assets.json(p.data)), await this.kitOf(p.data, shared), ctx.groundAt);
      await rest();
      const play = new Hangouts(inside, hangouts, name, days, trails, ledger, days.people + 20000 + i * 4000);
      await play.play(breathe);
      if (this.gone) return;
      wardrobe.deal(play.visits);
      await rest();
      this.lives.push(new Life(play, moves, trails, days.file.seed, HANGOUT, later + i * HANGOUT, shown.people + 8));
    }
    // Classes, one building after the other.
    for (const [i, b] of classes.buildings.entries()) {
      const play = new Lessons(new Space(checkInterior(await ctx.assets.json(b.data)), shared, ctx.groundAt), classes, b, days, trails, ledger, days.people + 10000 + i * 100);
      await rest();
      await play.play(breathe);
      if (this.gone) return;
      ledger.add(play.visits);
      wardrobe.deal(play.visits);
      const l = new Life(play, moves, trails, days.file.seed, CLASS, first + i * CLASS, shown.people + 8);
      this.lives.push(l);
      this.lessons.push({ play, now: 0, life: l });
      await rest();
    }
  }

  private async kitOf(path: string, shared: KitData): Promise<KitData> {
    const { kit } = checkInterior(await this.ctx.assets.json(path));
    return kit ? addKit(shared, checkKit(await this.ctx.assets.json(kit), kit), kit) : shared;
  }

  /** The light of the rooms people of a place are in, while one can see into them. */
  private readonly roomsOf = (life: Life): { light: RoomLightSource; zones: ReadonlySet<number> } | null => {
    const { building } = life.scene.stage;
    const rooms = building ? this.interiors()?.visuals.get(building) : undefined;
    if (!building || !rooms?.group.visible) return null;
    const key = rooms.stats.shown.join();
    let open = this.open.get(building);
    if (open?.key !== key || open.light !== rooms.uniforms) {
      const { zones } = (life.scene as Scene | Lessons | Hangouts).space.data;
      this.open.set(building, (open = { key, light: rooms.uniforms, zones: new Set(zones.flatMap((z, i) => (rooms.stats.shown.includes(z.id) ? [i + 1] : []))) }));
    }
    return open;
  };
  private readonly open = new Map<string, { key: string; light: RoomLightSource; zones: ReadonlySet<number> }>();

  /** Everybody on foot near a place, for the cars there. */
  private readonly walkers = (out: { x: number; y: number; z: number }[], x: number, z: number, r: number): void => {
    const near = (p: { x: number; z: number }) => Math.abs(p.x - x) < r && Math.abs(p.z - z) < r;
    for (const p of this.crowd?.people ?? []) if (p.doing !== 'inside' && near(p)) out.push({ x: p.x, y: this.ctx.groundAt(p.x, p.z), z: p.z });
    for (const l of this.lives) if (!l.scene.stage.indoors) for (const a of l.people) if (a.act >= 0 && a.seen > 0.3 && near(a)) out.push(a);
  };

  private who(): Someone[] {
    const me = this.ctx.controller?.state;
    const p = this.players[0]!;
    if (me) [p.x, p.y, p.z] = [me.x, me.y, me.z];
    return this.players;
  }
  /** Which room a player is in: decides who has to be worked out at all. */
  private readonly asked = new Set<string>();
  private room(p: Someone): Someone['room'] {
    this.asked.clear();
    for (const l of this.lives) {
      const { building, center, zoneAt } = l.scene.stage;
      if (!building || !center || this.asked.has(building) || Math.hypot(center[0] - p.x, center[1] - p.z) > 110) continue;
      this.asked.add(building);
      const zone = zoneAt(p.x, (p.y ?? 0) + 0.9, p.z);
      if (zone > 0) return { building, zone };
    }
    return null;
  }
  private tick = 0;

  private readonly mayCross = (junction: string, phase: number): boolean => {
    const say = currentSignals()?.walkFor(junction, phase);
    return say === undefined || say === null || say === 'walk';
  };

  step(dt: number): void {
    const a = performance.now();
    this.crowd?.step(dt, this.ctx.time.hours, this.who(), this.mayCross);
    const b = performance.now();
    const players = this.who();
    if (this.tick++ % 10 === 0) for (const p of players) p.room = this.room(p);
    for (const l of this.lives) l.step(dt, this.ctx.time.hours, players);
    this.drivers?.step(dt);
    if (!hud.paused) this.street?.step(dt, players[0] as Someone & { y: number });
    if (!hud.paused && this.street) this.fun?.step(dt, players[0] as Someone & { y: number }, this.street.where);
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
    this.view.flush(this.ctx.camera);
    for (const l of this.lessons) l.now = l.life.now;
    if (this.clubs) {
      const was = this.clubs.open;
      this.clubs.update(this.ctx.time.hours * 3600, this.ctx.camera.position);
      // Folded up and gone in the evening: nothing to walk into.
      if (was !== this.clubs.open) for (const id of this.clubs.ids) this.solid?.setOpen(id, !this.clubs.open);
    }
    this.street?.update(dt);
    this.fun?.update();
    this.slides?.update(this.lessons, this.lifeView?.building ?? null, this.ctx.camera.position);
    this.words?.update(this.ctx.camera, this.ctx.clock.alpha, hud.paused);
    this.ms.update += (b - a - this.ms.update) * 0.05;
    this.ms.lifeView += (performance.now() - b - this.ms.lifeView) * 0.05;
  }

  dispose(): void {
    this.gone = true;
    link.days = link.walkers = link.look = link.say = link.ride = null;
    this.drivers = null;
    this.lifeView?.dispose();
    this.lifeView = null;
    this.life = this.cast = null;
    this.lives.length = 0;
    this.lessons = [];
    this.slides?.dispose();
    this.slides = null;
    this.clubs?.dispose();
    this.clubs = null;
    this.fun?.dispose();
    this.fun = null;
    this.street?.dispose();
    this.street = null;
    this.words?.dispose();
    this.words = null;
    this.speech = null;
    this.view?.dispose();
    this.view = null;
    this.crowd = null;
  }
}
